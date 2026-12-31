"""The programs of this measurement: the patterns on the stored drafts of December, the decision, the runner, the sheet.

    scripts/analyst python -m pytest docs/evidence/2026-12-31-own-section-first -q
"""

from __future__ import annotations

import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / "tools/commentary_rag")]

import count  # noqa: E402
import live  # noqa: E402
import sheet  # noqa: E402

P1, P2, P3 = (f"2026-07-01/{p}" for p in ("p4/s2.4/1", "p4/s2.4/2", "p5/s2.4/2"))
SAID = {
    "Z37": {"text": "Der Runde Tisch und die FAMH haben vereinbart, dass keine «fees for service» mehr bezahlt werden.", "citations": [P1]},
    "Z38": {"text": "So sollen Fehlanreize beseitigt werden.", "citations": [P1]},
    "Z02": {"text": "Das EDI setzt den Vorschlag verursachergerechter um.", "citations": [P2]},
    "Z04": {"text": "Bei rund der Hälfte der Auftragstaxen wurden CHF 8 bis 10 vergütet.", "citations": [P3]},
}
BEFORE, WITH = ["2026-07-01/p6/s2.5/3"], [P1]


def test_the_patterns_find_all_four_reasons_in_december_with_claude_and_none_with_the_local_model():
    import passage_replay  # noqa: PLC0415 - needed by this test alone

    found = {run: len(count.named(r["answer"]["claims"])) for run, r in passage_replay.recorded_runs().items()}
    assert sorted(found.values()) == [0] * 4 + [4] * 5


@pytest.mark.parametrize("row", count.REASONS)
def test_a_reason_counts_only_with_its_content_and_its_passage(row):
    assert count.named([SAID[row]]) == [row]
    assert count.named([{**SAID[row], "citations": ["2026-07-01/p6/s2.5/5"]}]) == []
    assert count.named([{**SAID[row], "text": "Der Tarif sinkt um 5 TP."}]) == []


def test_that_the_waiver_must_not_raise_payments_is_history_and_no_reason():
    told = "Die Auftragstaxe soll sinken, damit der Verzicht auf «fees for service» nicht zu höheren Entschädigungen führt."
    assert count.named([{"text": told, "citations": [P1]}]) == []


def test_the_permutation_test_is_exact():
    assert count.permutation([0] * 5, [4] * 5) == pytest.approx(2 / 252)
    assert count.permutation([4] * 10, [4] * 10) == 1.0
    assert count.permutation([0, 1], [1, 2]) == pytest.approx(4 / 6)


def run(number: int, arm: str, rows: tuple[str, ...], **more) -> dict:
    """One kept run that names these reasons."""
    said = [SAID[r] for r in rows] or [{"text": "Der Tarif sinkt.", "citations": [P1]}]
    shown = more.pop("shown", said)
    return {"round": number, "arm": arm, "attempt": 1, "technical": [], "run_id": f"{arm}-{number}-{more.get('attempt', 1)}",
            "written": [*said, {"text": f"Satz {number}.", "citations": []}], "shown": shown, "seconds": 1.0, "cost_usd": 0.1, "searches": [], **more}  # fmt: skip


ALL = tuple(count.REASONS)


@pytest.fixture()
def folder(tmp_path):
    """A complete measurement: nothing changes with Claude, everything with the local model."""

    def write(claude=(ALL, ALL), local=((), ALL), start_changed=("4700.00",), extra=()) -> Path:
        for route, both in (("claude", claude), ("local", local)):
            runs = [run(n, arm, rows) for n in range(1, count.ROUNDS[route] + 1) for arm, rows in zip(count.ARMS, both, strict=True)]
            runs += [r for r in extra if r["route"] == route]
            (tmp_path / f"runs-{route}.json").write_text(json.dumps({"route": route, "runs": runs}))
        start = {
            "summary": {"positions": 174, "tasks_changed": list(start_changed), "fewer_with_rule": []},
            "questions": {"4700.00": {"before": {"whole": [], "passages": BEFORE}, "with_rule": {"whole": sorted(ALL), "passages": WITH}}},
        }
        (tmp_path / "start.json").write_text(json.dumps(start))
        return tmp_path

    return write


def judge(at: Path, wrong: tuple[tuple[str, str], ...] = ()) -> None:
    """The sheet of these runs and a judgement: yes to everything but these (route, arm)."""
    picked = sheet.chosen(at)
    (at / "sheet.json").write_text(json.dumps({"sheet": "s", "answers": picked}))
    said = {a["id"]: {"korrekt": "nein" if (a["route"], a["arm"]) in wrong else "ja", "vollstaendig": "ja", "brauchbar": "offen"} for a in picked}
    (at / "judgement.json").write_text(json.dumps({"sheet": "s", "antworten": said}))


def test_a_gain_on_one_route_and_no_harm_takes_the_change_over(folder):
    at = folder()
    assert count.result(at)["decision"].startswith("open")
    judge(at)
    made = count.result(at)
    assert made["decision"] == "take over"
    assert made["routes"]["local"]["gain"] == 4 and made["routes"]["claude"]["p"] == 1
    assert made["judgement"]["claude"]["before"] == {"answers": 2, "korrekt": 2, "vollstaendig": 2, "brauchbar": 0}


@pytest.mark.parametrize(
    ("measured", "wrong", "point"),
    [
        ({"local": ((), ())}, (), "2"),  # no gain anywhere
        ({"claude": (ALL, ALL[:3])}, (), "3"),  # a loss with Claude
        ({"start_changed": ("1012.00", "4700.00")}, (), "1"),
        ({}, (("local", "with_rule"),), "4"),
    ],
)
def test_each_point_alone_leaves_the_code_as_it_is(folder, measured, wrong, point):
    at = folder(**measured)
    judge(at, wrong)
    made = count.result(at)
    assert made["decision"] == "leave as it is"
    assert [name[0] for name, held in made["points"].items() if not held] == [point]


@pytest.mark.parametrize(("rows", "decision"), [(ALL, "take over"), ((), "leave as it is")])
def test_answers_that_repeat_each_other_are_one_observation_and_get_no_p(folder, rows, decision):
    at = folder(local=((), rows))
    kept = json.loads((at / "runs-local.json").read_text())
    for r in kept["runs"]:
        r["written"] = r["shown"]
    (at / "runs-local.json").write_text(json.dumps(kept))
    judge(at)
    made = count.result(at)
    assert made["routes"]["local"]["p"] is None and made["decision"] == decision
    assert "no test, one observation per version" in count.tables(made)


def test_a_start_that_changes_elsewhere_ends_the_measurement_before_any_run(folder):
    at = folder(start_changed=("1012.00", "4700.00"))
    for route in count.ROUNDS:
        (at / f"runs-{route}.json").unlink()
    assert count.result(at) == {"points": {"1 the start changes only where it should": False}, "decision": "leave as it is"}


def test_the_tables_of_the_page_come_from_the_count(folder):
    at = folder()
    judge(at)
    shown = count.tables(count.result(at)).splitlines()
    assert shown[0] == "|  | Claude, before | Claude, with the change | local, before | local, with the change |"
    assert "| Mean | **4.00** | **4.00** | **0.00** | **4.00** |" in shown
    assert "local: difference of the means +4.00, p = 0.00794. Broken attempts: 0 before, 0 with the change." in shown
    assert shown[-1] == "| local, with the change | 1 of 1 | 1 of 1 | 0 of 1 |"
    assert len({line.count("|") for line in shown if line.startswith("| ") and "drafts" not in line.lower()}) == 2


def test_an_answer_that_was_wrong_before_too_is_no_harm(folder):
    at = folder()
    judge(at, (("local", "with_rule"), ("local", "before")))
    assert count.result(at)["decision"] == "take over"


def test_the_last_attempt_counts_and_broken_ones_are_told(folder):
    at = folder()
    path = at / "runs-claude.json"
    kept = json.loads(path.read_text())
    kept["runs"] = [r for r in kept["runs"] if (r["round"], r["arm"]) != (3, "with_rule")]
    kept["runs"] += [run(3, "with_rule", (), attempt=n, shown=[], technical=["check astra failed"]) for n in range(1, 6)]
    path.write_text(json.dumps(kept))
    made = count.result(at)["routes"]["claude"]
    assert made["broken_attempts"] == {"before": 0, "with_rule": 5}
    assert made["with_rule"]["reasons_shown"] == [4, 4, 0, 4, 4, 4, 4, 4, 4, 4]
    assert made["with_rule"]["runs_without_a_shown_statement"] == 1


def test_an_unfinished_measurement_is_not_counted(folder):
    at = folder()
    kept = json.loads((at / "runs-local.json").read_text())
    (at / "runs-local.json").write_text(json.dumps({**kept, "runs": kept["runs"][:-1]}))
    with pytest.raises(SystemExit, match="not complete"):
        count.result(at)


def test_the_sheet_takes_the_first_rounds_with_both_arms_and_names_none(folder):
    at = folder(extra=[run(1, "before", (), attempt=2, shown=[], route="claude")])
    picked = sheet.chosen(at)
    assert sorted((a["route"], a["round"], a["arm"]) for a in picked) == [
        ("claude", 2, "before"), ("claude", 2, "with_rule"), ("claude", 3, "before"), ("claude", 3, "with_rule"),
        ("local", 1, "before"), ("local", 1, "with_rule"),
    ]  # fmt: skip
    assert [a["id"] for a in picked] == ["E1", "E2", "E3", "E4", "E5", "E6"]


# --- the runner, against two small stand-ins of the API ---


class Stub(HTTPServer):
    """An API that writes a run record per question; ``script`` names what goes wrong, by the number of the question."""

    def __init__(self, folder: Path, started: list[str], script: dict[int, str] | None = None, model: str = "claude-opus-5-5"):
        self.folder, self.started, self.script, self.model, self.asked = folder, started, script or {}, model, []
        folder.mkdir()
        super().__init__(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        """Where it answers."""
        return f"http://127.0.0.1:{self.server_port}"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        """One question."""
        api = self.server
        api.asked.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
        number = len(api.asked)
        wrong = api.script.get(number)
        run_id = f"{api.folder.name}-{number}"
        if wrong in ("500", "503"):
            return self.reply(int(wrong), {"title": "Claude nicht freigegeben"})
        judges = [
            {"name": "luna", "model": "openai/gpt-6-luna", "calls": 1, "failed": int(wrong == "judge"), "cost_usd": 0.01},
            {"name": "astra", "model": "openai/gpt-6.3-astra", "calls": 1, "failed": 0, "cost_usd": 0},
        ]
        record = {
            "run_id": run_id, "created_at": "2026-12-31T10:00:00+00:00", "outcome": wrong if wrong in ("provider_error", "refused", "deadline") else "answer",
            "provider": {"route": "claude", "model": api.model}, "answer": {"claims": [SAID["Z38"], SAID["Z04"]]},
            "passages": [{"passage_id": p, "how": "brief"} for p in api.started] + [{"passage_id": P3, "how": "search"}],
            "searches": [{"arguments": {"query": "Auftragstaxe Grund", "seeking": "a sentence"}}],
            "gate": {"statements": [{"where": "claims", "index": 0, "released": True, "cause": None}, {"where": "claims", "index": 1, "released": False, "cause": "judges"}]},
            "shown": {"answer": {"claims": [SAID["Z38"]]}},
            "verification": {"source_check": {"status": "off" if wrong == "unchecked" else "ran", "judges": [] if wrong == "unchecked" else judges, "cost_usd": 0.01}},
            "second_check": {"mode": "enforced", "variant": "V1b", "model": "gpt-6.3-astra", "cost_usd": 0.02},
            "position_check": {"mode": "baseline"},
            "cost_usd": 0.3, "elapsed_ms": 1500, "calls": [] if wrong == "refused" else [{"usage": {"input_tokens": 5, "output_tokens": 7}}],
        }  # fmt: skip
        (api.folder / f"{run_id}.json").write_text(json.dumps(record))
        return self.reply(200, {"run_id": run_id})

    def reply(self, status: int, body: dict) -> None:
        """Send this answer."""
        text = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    def log_message(self, *_args):
        """Quiet."""


@pytest.fixture()
def bench(tmp_path, monkeypatch):
    """Two stand-ins, the starts of part A and a short measurement of two rounds."""
    monkeypatch.setattr(live, "expected_starts", lambda: {"before": BEFORE, "with_rule": WITH})
    monkeypatch.setitem(live.ROUNDS, "claude", 2)
    monkeypatch.setattr(live, "PAUSE_S", 0)

    def start(before=None, with_rule=None, **more):
        a = Stub(tmp_path / "a", more.get("start_a", BEFORE), before, **({"model": more["model"]} if "model" in more else {}))
        b = Stub(tmp_path / "b", WITH, with_rule)
        out = tmp_path / "runs-claude.json"
        ask = lambda *extra: live.main(["claude", "--before", a.url, str(a.folder), "--with-rule", b.url, str(b.folder), "--key", "k", "--out", str(out), *extra])  # noqa: E731
        return a, b, out, ask

    return start


def test_the_arms_take_turns_and_every_run_is_kept_once(bench):
    a, b, out, ask = bench()
    ask()
    runs = json.loads(out.read_text())["runs"]
    assert [(r["round"], r["arm"]) for r in runs] == [(1, "before"), (1, "with_rule"), (2, "with_rule"), (2, "before")]
    assert a.asked[0] == {"positions": ["4700.00"], "from": "2026-01-01", "to": "2026-07-01", "comparison": "k"}
    ask()  # started again: nothing is asked twice
    assert (len(a.asked), len(b.asked)) == (2, 2)
    first = runs[0]
    assert (first["started"], first["found"], first["searches"]) == (BEFORE, [P3], ["Auftragstaxe Grund"])
    assert [w["shown"] for w in first["written"]] == [True, False] and first["shown"] == [SAID["Z38"]]
    assert first["cost_usd"] == pytest.approx(0.33) and first["seconds"] == 1.5


@pytest.mark.parametrize("wrong", ["500", "provider_error", "judge"])
def test_a_broken_run_is_repeated_and_every_attempt_stays(bench, wrong):
    a, _, out, ask = bench(before={1: wrong, 2: wrong})
    ask()
    own = [r for r in json.loads(out.read_text())["runs"] if (r["round"], r["arm"]) == (1, "before")]
    assert [(r["attempt"], bool(r["technical"])) for r in own] == [(1, True), (2, True), (3, False)]
    assert len(a.asked) == 4


def test_three_broken_attempts_in_a_row_stop_the_program_and_the_fifth_counts(bench):
    a, _, out, ask = bench(before=dict.fromkeys(range(1, 6), "judge"))
    with pytest.raises(SystemExit, match="3 attempts in a row broke, the last one: check luna failed"):
        ask()
    assert len(a.asked) == 3
    ask()  # started again: two more attempts, then the round is over
    own = [r for r in json.loads(out.read_text())["runs"] if (r["round"], r["arm"]) == (1, "before")]
    assert [r["attempt"] for r in own] == [1, 2, 3, 4, 5] and all(r["technical"] for r in own)
    assert count.counted(own)["before"] == own[-1:]


def test_an_answer_whose_time_ran_out_counts_and_is_not_repeated(bench):
    a, _, out, ask = bench(before={1: "deadline"})
    ask()
    assert len(a.asked) == 2 and not any(r["technical"] for r in json.loads(out.read_text())["runs"])


@pytest.mark.parametrize(
    ("setting", "told"),
    [
        ({"before": {1: "503"}}, "asks no model"),
        ({"before": {1: "refused"}}, "asks no model"),
        ({"before": {1: "unchecked"}}, "without the checking models"),
        ({"start_a": WITH}, "is not the arm"),
        ({"model": "another"}, "not with claude-opus-5-5"),
    ],
)
def test_a_wrong_setting_stops_before_a_run_is_kept(bench, setting, told):
    _, _, out, ask = bench(**setting)
    with pytest.raises(SystemExit, match=re.escape(told)):
        ask()
    if told == "asks no model":
        assert not out.exists()
    else:
        data = json.loads(out.read_text())
        assert not data["runs"] and len(data["setup_errors"]) == 1


def test_it_pauses_between_two_rounds_and_goes_on(bench):
    a, _, out, ask = bench()
    ask("--seconds", "-1")
    assert not out.exists()
    ask()
    assert len(json.loads(out.read_text())["runs"]) == 4 and len(a.asked) == 2


def test_no_interface_is_no_run(tmp_path):
    with pytest.raises(SystemExit, match="no interface"):
        live.post("http://127.0.0.1:9", {})


@pytest.mark.parametrize("why", ["no answer", "no statement left after the code checks"])
def test_a_run_that_no_judge_was_asked_about_counts(bench, monkeypatch, why):
    def silent(self, status, body, reply=Handler.reply):
        file = self.server.folder / f"{body.get('run_id')}.json"
        if len(self.server.asked) == 1 and file.is_file():
            record = json.loads(file.read_text())
            record["verification"]["source_check"] = {"status": "not_checked", "reason": why, "judges": []}
            record["shown"] = None
            file.write_text(json.dumps(record))
        reply(self, status, body)

    monkeypatch.setattr(Handler, "reply", silent)
    a, _, out, ask = bench()
    ask()
    runs = json.loads(out.read_text())["runs"]
    assert len(a.asked) == 2 and len(runs) == 4 and runs[0]["shown"] == [] and not runs[0]["technical"]


@pytest.mark.parametrize("told", [
    "Der Verzicht auf «fees for service» soll keine höhere Vergütung der Laboratorien zur Folge haben.",
    "Die Vereinbarung über den Verzicht auf «fees for service» darf nicht zu einer Erhöhung der Vergütung führen.",
])  # fmt: skip
def test_the_history_counts_in_no_wording(told):
    assert count.named([{"text": told, "citations": [P1]}]) == []


@pytest.mark.parametrize("told", [
    "Laboratorien zahlen Ärzten ab dem 1. Juli 2026 keine Vergütungen («fees for service») mehr.",
    "Die Zahlungen der Laboratorien an Ärztinnen und Ärzte («fees for service») entfallen ab dem 1. Juli 2026.",
    "Runder Tisch und FAMH einigten sich, auf die Bezahlung von «fees for service» zu verzichten.",
])  # fmt: skip
def test_the_waiver_counts_in_ordinary_words(told):
    assert count.named([{"text": told, "citations": [P1]}]) == ["Z37"]


def test_the_cut_alone_is_not_the_reason_for_it():
    assert count.named([{"text": "Nach Anhörung der EAMGK-AL senkt das EDI die Auftragstaxe um CHF 5, das spart rund CHF 42,5 Millionen.", "citations": [P2]}]) == []


def shown_by(at, route: str, arm: str, rows: list[tuple[str, ...]]) -> None:
    """Every run of this arm wrote the same, and the checks let these reasons through."""
    path = at / f"runs-{route}.json"
    kept = json.loads(path.read_text())
    for r, own in zip([r for r in kept["runs"] if r["arm"] == arm], rows, strict=True):
        r["written"], r["shown"] = [SAID[x] for x in ALL], [SAID[x] for x in own]
    path.write_text(json.dumps(kept))


def test_equal_answers_the_checks_treat_differently_are_tested(folder):
    at = folder()
    shown_by(at, "local", "before", [()] * 5)
    shown_by(at, "local", "with_rule", [ALL, (), ALL, (), ()])
    made = count.result(at)["routes"]["local"]
    assert made["gain"] == 1.6 and made["p"] == pytest.approx(0.44444, abs=1e-5) and not made["benefit"]


def test_a_gain_of_exactly_one_is_one(folder):
    at = folder()
    shown_by(at, "claude", "before", [ALL[:1]] * 4 + [()] * 6)
    shown_by(at, "claude", "with_rule", [ALL[:2]] * 4 + [ALL[:1]] * 6)  # means 1.4 and 0.4
    assert count.result(at)["routes"]["claude"]["benefit"]


def test_a_route_that_showed_nothing_before_is_judged_too(folder):
    at = folder()
    shown_by(at, "local", "before", [()] * 5)
    assert [(a["arm"], a["round"]) for a in sheet.chosen(at) if a["route"] == "local"] == [("with_rule", 1)]
    judge(at)
    made = count.result(at)
    assert made["decision"] == "take over" and "| local, before | 0 of" not in count.tables(made)
    judge(at, (("local", "with_rule"),))
    assert count.result(at)["decision"] == "leave as it is"


def test_without_a_draft_to_judge_the_code_stays(folder):
    at = folder()
    for route, rounds in count.ROUNDS.items():
        shown_by(at, route, "with_rule", [()] * rounds)
    assert sheet.chosen(at) == []
    assert count.result(at)["decision"] == "leave as it is"


def test_what_it_prints_does_not_tell_the_drafts_apart(bench, capsys):
    bench()[-1]()
    lines = capsys.readouterr().out.splitlines()
    assert lines[:3] == ["round 1 before attempt 1: answer", "round 1 with_rule attempt 1: answer", "round 1: 2 of 2 runs brought a shown statement, USD 0.66"]
    assert not [x for x in lines if "attempt" in x and ("USD" in x or "shown" in x)]


def test_a_change_of_gate_reason_is_not_a_different_draft(folder):
    at = folder()
    path = at / "runs-local.json"
    kept = json.loads(path.read_text())
    for r in kept["runs"]:
        r["written"] = [*r["shown"], {**SAID["Z02"], "shown": False, "cause": "judges" if r["round"] == 1 else "numbers"}]
    path.write_text(json.dumps(kept))
    local = count.result(at)["routes"]["local"]
    assert local["before"]["different_answers"] == 1 and local["p"] is None


def test_equal_numbers_of_different_reasons_still_need_the_test(folder):
    at = folder()
    shown_by(at, "local", "before", [ALL[:1], *[ALL[1:2]] * 4])
    shown_by(at, "local", "with_rule", [ALL[:2]] * 5)
    assert count.result(at)["routes"]["local"]["p"] == pytest.approx(2 / 252, abs=1e-5)


def test_a_last_broken_attempt_before_the_fifth_is_not_a_finished_round(folder):
    at = folder()
    path = at / "runs-local.json"
    kept = json.loads(path.read_text())
    kept["runs"][-1]["technical"] = ["http 500"]
    path.write_text(json.dumps(kept))
    for read in (count.result, sheet.chosen):
        with pytest.raises(SystemExit, match="not complete"):
            read(at)


def test_after_an_interruption_the_stored_answer_is_not_asked_twice(bench, monkeypatch):
    a, b, out, ask = bench()
    original = live.post

    def interrupted(*args):
        original(*args)
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(live, "post", interrupted)
        with pytest.raises(KeyboardInterrupt):
            ask()
    ask()
    assert (len(a.asked), len(b.asked)) == (2, 2)
    assert json.loads(out.read_text())["runs"][0]["run_id"] == "a-1"


def test_a_reader_can_open_the_official_page_even_without_a_commentary_citation():
    anchor = {"claim": "official_amendment", "edition": "2026-07-01", "page": 3, "document_sha256": "ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441"}
    claim = {"text": "Der Tarif sinkt.", "citations": [], "anchors": [anchor]}
    record = {"run_id": "id", "created_at": "now", "provider": {}, "outcome": "answer", "passages": [], "shown": {"answer": {"claims": [claim]}}}
    shown = live.extract(record)["shown"]
    assert shown == [claim]
    assert sheet.statement(shown[0], {})["amendments"] == [3]


@pytest.mark.parametrize("change", ["missing judge", "second switched off", "model changed"])
def test_the_product_checks_must_match(bench, monkeypatch, change):
    def altered(self, status, body, reply=Handler.reply):
        file = self.server.folder / f"{body['run_id']}.json"
        record = json.loads(file.read_text())
        if change == "missing judge":
            record["verification"]["source_check"]["judges"].pop()
        elif change == "second switched off":
            record["second_check"] = {"mode": "baseline"}
        else:
            record["second_check"]["model"] = "another"
        file.write_text(json.dumps(record))
        reply(self, status, body)

    monkeypatch.setattr(Handler, "reply", altered)
    a, _, _, ask = bench()
    with pytest.raises(SystemExit, match="checking models"):
        ask()
    assert len(a.asked) == 1


def test_a_pending_record_does_not_turn_a_200_into_a_repeat(bench, monkeypatch):
    a, _, out, ask = bench()
    first = a.folder / "a-1.json"
    delayed = a.folder / "delayed"

    def late(self, status, body, reply=Handler.reply):
        if body["run_id"] == "a-1":
            first.rename(delayed)
        reply(self, status, body)

    monkeypatch.setattr(Handler, "reply", late)
    with pytest.raises(SystemExit, match="record"):
        ask()
    delayed.rename(first)
    ask()
    assert len(a.asked) == 2 and json.loads(out.read_text())["runs"][0]["run_id"] == "a-1"


def test_undecided_correctness_and_a_route_without_a_judged_answer(folder):
    at = folder(claude=((), ALL))
    for arm in count.ARMS:
        shown_by(at, "local", arm, [()] * 5)
    judge(at)
    made = count.result(at)
    assert list(made["judgement"]) == ["claude"] and made["decision"] == "take over"
    changed = next(a for a in sheet.chosen(at) if a["arm"] == "with_rule")
    path = at / "judgement.json"
    data = json.loads(path.read_text())
    data["antworten"][changed["id"]]["korrekt"] = "offen"
    path.write_text(json.dumps(data))
    assert count.result(at)["decision"] == "leave as it is"


def test_a_pause_does_not_erase_consecutive_failures(bench):
    a, b, out, ask = bench(with_rule={1: "judge"})
    # Round 1 ended on the fifth broken attempt, two failures since the last stop.
    history = [run(1, "before", ALL)] + [run(1, "with_rule", (), attempt=i, technical=["http 500"]) for i in range(1, 6)]
    out.write_text(json.dumps({"route": "claude", "runs": history}))
    with pytest.raises(SystemExit, match="3 attempts in a row"):
        ask()
    assert (len(a.asked), len(b.asked)) == (0, 1)


def test_the_sheet_rejects_a_missing_pair(folder):
    at = folder()
    path = at / "runs-local.json"
    kept = json.loads(path.read_text())
    kept["runs"] = kept["runs"][:-2]
    path.write_text(json.dumps(kept))
    with pytest.raises(SystemExit, match="not complete"):
        sheet.chosen(at)


def test_a_response_recorded_by_the_api_is_kept_when_the_connection_breaks(bench, monkeypatch):
    a, _, out, ask = bench()
    original = live.post

    def broken(*args):
        status, reply = original(*args)
        if reply["run_id"] == "a-1":
            return 0, {"detail": "IncompleteRead"}
        return status, reply

    monkeypatch.setattr(live, "post", broken)
    ask()
    first = json.loads(out.read_text())["runs"][0]
    assert first["technical"] == ["http 0"] and first["run_id"] == "a-1"
    assert first["shown"] == [] and first["undelivered"] == [SAID["Z38"]]
    assert first["cost_usd"] == pytest.approx(0.33) and len(a.asked) == 3


def test_a_setup_stop_keeps_the_rejected_record_but_can_resume_after_repair(bench):
    a, _, out, ask = bench(model="different")
    with pytest.raises(SystemExit, match="not with"):
        ask()
    a.model = "claude-opus-5-5"
    ask()
    kept = json.loads(out.read_text())
    assert kept["setup_errors"][0]["run_id"] == "a-1"
    assert kept["runs"][0]["run_id"] == "a-2" and len(kept["runs"]) == 4


def test_a_refusal_after_a_paid_call_is_not_a_refusal_to_start(bench, monkeypatch):
    def after_thinking(self, status, body, reply=Handler.reply):
        file = self.server.folder / f"{body['run_id']}.json"
        if body["run_id"] == "a-1":
            record = json.loads(file.read_text())
            record.update(outcome="refused", detail="admission_budget", answer=None, shown=None)
            file.write_text(json.dumps(record))
        reply(self, status, body)

    monkeypatch.setattr(Handler, "reply", after_thinking)
    a, _, out, ask = bench()
    ask()
    first = json.loads(out.read_text())["runs"][0]
    assert first["outcome"] == "refused" and not first["technical"] and not first["shown"] and len(a.asked) == 2


def test_a_third_check_would_change_the_experiment(bench, monkeypatch):
    def altered(self, status, body, reply=Handler.reply):
        file = self.server.folder / f"{body['run_id']}.json"
        record = json.loads(file.read_text())
        record["position_check"] = {"mode": "enforced", "cost_usd": 0.02}
        file.write_text(json.dumps(record))
        reply(self, status, body)

    monkeypatch.setattr(Handler, "reply", altered)
    _, _, _, ask = bench()
    with pytest.raises(SystemExit, match="checking models"):
        ask()


@pytest.mark.parametrize("setting", ["think", "temperature", "max_output", "num_ctx", "seed", "schema_hint"])
def test_the_same_local_settings_are_required_on_both_arms(setting):
    provider = {"route": "local", "model": "qwen3.5:9b-q4_K_M", "think": False, "temperature": 0, "max_output": 8192,
                "num_ctx": 16384, "seed": 0, "schema_hint": "schema"}
    assert live.matches_provider(provider, "local")
    assert not live.matches_provider({**provider, setting: "changed"}, "local")


def test_the_product_note_belongs_with_its_shown_statement():
    line = "Zur Quelle, nicht zur Aussage: Abschnitt 2.4 (S. 4) nennt 4700.00 an der zitierten Stelle."
    record = {"run_id": "id", "created_at": "now", "provider": {}, "outcome": "answer", "passages": [],
              "position_links": [{"index": 4, "lines": [{"text": line}]}],
              "shown": {"answer": {"claims": [{"index": 4, **SAID["Z37"]}]}}}
    claim = live.extract(record)["shown"][0]
    texts = {P1: {"text": "Wortlaut", "section": "2.4", "section_title": "Auftragstaxe", "page": 4}}
    assert sheet.statement(claim, texts)["notes"] == [line]
    assert count.named([claim]) == ["Z37"]


def test_total_cost_includes_broken_attempts_but_the_score_does_not(folder):
    at = folder()
    path = at / "runs-claude.json"
    kept = json.loads(path.read_text())
    kept["runs"][:1] = [run(1, "before", (), technical=["http 0"], cost_usd=0.4), run(1, "before", ALL, attempt=2)]
    path.write_text(json.dumps(kept))
    made = count.result(at)
    arm = made["routes"]["claude"]["before"]
    assert arm["cost_usd"] == 1.0 and arm["reasons_shown"] == [4] * 10
    assert arm["all_attempts_usd"] == 1.4 and made["total_usd"] == 3.4
    assert "Cost including earlier attempts, USD" in count.tables(made)
