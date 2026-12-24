"""The measuring code on invented runs, a stubbed OpenAI and invented verdicts. Offline.

    scripts/analyst python -m pytest docs/evidence/2026-12-24-local-model-switch/scripts -q
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import design
import earlier
import evaluate
import measure
import memory
import reading
import runs as harness
import servers
import sheet
import verdicts

sys.path.insert(0, str(design.ROOT / "tools/commentary_rag"))

import claim_verifier as cv
import judge_eval as je

PID = "2026-07-01/p4/s2.4/1"
PASSAGE = {"passage_id": PID, "edition": "2026-07-01", "page": 4, "section": "2.4", "section_title": "Titel", "text": "Die Taxe sinkt."}


# --- the harness, with a stubbed OpenAI ------------------------------------------------------------------


class OpenAI:
    """The two endpoints of V0 and the probe: per run of the comparison path one entry of ``script``, each
    «ok», «error» (HTTP 500), or the code of a 429; the probe answers what ``probes`` holds."""

    def __init__(self, script: list[str], probes: list[str | None] = ()) -> None:
        self.script, self.probes, self.answers, self.probed = list(script), list(probes), 0, 0
        self.client = httpx.Client(transport=httpx.MockTransport(self.reply))

    def reply(self, request: httpx.Request) -> httpx.Response:
        """The scripted answer of this run or probe."""
        body = json.loads(request.content)
        if body == harness.PROBE:
            self.probed += 1
            code = self.probes.pop(0)
            return httpx.Response(429 if code else 200, json={"error": {"code": code, "message": "secret words"}} if code else {})
        what = self.script[self.answers]
        if what != "ok" and request.url.path.endswith("decisions"):  # luna alone fails
            return httpx.Response(500 if what == "error" else 429, json={"error": {"code": what, "message": "secret words"}})
        if request.url.path.endswith("decisions"):
            answers = [{"type": "choice", "name": q["name"], "probabilities": [
                {"value": r, "probability": 0.98 if r == "supports" else 0.01} for r in cv.RELATIONS]} for q in body["questions"]]
            return httpx.Response(200, json={"model": "gpt-6-luna", "answers": answers, "usage": {"input_tokens": 9}})
        rows = [{"id": "claims:0", "relation": "supports", "passage_id": PID, "probability": 0.97}]
        return httpx.Response(200, json={
            "model": "gpt-6.3-astra", "usage": {"prompt_tokens": 9, "completion_tokens": 9},
            "choices": [{"finish_reason": "stop", "message": {"content": json.dumps({"verdicts": rows})}}]})

    def ask(self, cell: dict) -> dict:
        """One run of the comparison path whose answer V0 reads through this stub."""
        judges = [cv.build(e, "key", self.client) for e in cv.load()["judges"] if e["name"] in ("luna", "astra")]
        answer = {"claims": [{"text": "Die Taxe sinkt.", "citations": [PID]}], "missing_evidence": []}
        checked = cv.check(answer, {"status": "consistent", "withheld": [], "checks": []}, records={PID: PASSAGE},
                           supplied=[PID], judges=judges)
        self.answers += 1
        record = {"outcome": "answer", "verification": checked, "cell": cell["id"]}
        return {"status": 200, "record": record, **harness.read(200, record)}


CELLS = [{"id": f"new-r1-0{n}"} for n in (1, 2, 3)]


def go(openai: OpenAI, folder: Path, slept: list | None = None) -> int:
    clock = SimpleNamespace(at=1000.0)

    def sleep(seconds: float) -> None:
        clock.at += seconds
        (slept if slept is not None else []).append(seconds)

    return harness.go(CELLS, openai.ask, folder=folder, probe=lambda: harness.probe("key", openai.client),
                      sleep=sleep, now=lambda: clock.at, say=lambda _: None)


def test_a_judge_that_fails_once_repeats_the_run_after_a_minute_and_both_are_kept(tmp_path):
    openai, slept = OpenAI(["ok", "error", "ok", "ok"], ["rate_limit_exceeded"]), []
    assert go(openai, tmp_path, slept) == 4
    first, second = harness.tries(tmp_path, CELLS[1])
    assert (first["technical"], first["judge_failed"], first["halt"]) == (True, True, None)
    assert first["record"]["outcome"] == "answer"  # a valid answer: only the judge's reply says it
    assert first["probe"] == {"status": 429, "code": "rate_limit_exceeded"}
    assert (second["technical"], second["judge_failed"]) == (False, False)
    assert slept == [60.0]
    assert [len(harness.tries(tmp_path, c)) for c in CELLS] == [1, 2, 1]


def test_a_judge_that_fails_twice_ends_the_run_and_a_restart_asks_nothing(tmp_path):
    openai = OpenAI(["error", "error", "ok", "ok"], ["slow_down", None])
    go(openai, tmp_path)
    tried = harness.tries(tmp_path, CELLS[0])
    assert [t["judge_failed"] for t in tried] == [True, True] and not harness.is_open(tried)
    assert openai.answers == 4 and openai.probed == 2
    assert go(OpenAI([]), tmp_path) == 0  # started again: every run is kept


@pytest.mark.parametrize("code", sorted(harness.STOPS))
def test_the_credit_gone_in_mid_run_stops_at_once_and_a_restart_goes_on_with_the_open_runs(tmp_path, code):
    openai = OpenAI(["ok", code], [code])
    with pytest.raises(harness.Halt, match=code):
        go(openai, tmp_path)
    assert openai.answers == 2  # the third run was not asked
    assert harness.is_open(harness.tries(tmp_path, CELLS[1]))
    kept = (tmp_path / "new-r1-02.try1.json").read_text("utf-8")
    assert "secret words" not in kept
    again = OpenAI(["error", "ok", "ok"], ["slow_down"])  # the credit is back; the stop took no try away
    assert go(again, tmp_path) == 3
    assert [len(harness.tries(tmp_path, c)) for c in CELLS] == [1, 3, 1]
    assert [bool(t["halt"]) for t in harness.tries(tmp_path, CELLS[1])] == [True, False, False]
    assert not harness.is_open(harness.tries(tmp_path, CELLS[1]))


@pytest.mark.parametrize("code", ["rate_limit_exceeded", "slow_down", "server_is_overloaded", None])
def test_no_other_code_stops_the_paid_calls(tmp_path, code):
    go(OpenAI(["error", "ok", "ok", "ok"], [code]), tmp_path)
    assert not any(harness.is_open(harness.tries(tmp_path, c)) for c in CELLS)


@pytest.mark.parametrize(
    ("status", "outcome", "technical"),
    [(200, "answer", False), (200, "invalid_answer", False), (200, "incomplete_generation", False), (200, "deadline", False),
     (200, "provider_error", True), (200, "refused", True), (503, None, True), (0, None, True)],
)  # fmt: skip
def test_only_a_technical_failure_is_repeated(status, outcome, technical):
    record = outcome and {"outcome": outcome, "verification": {"source_check": {"status": "not_checked", "judges": []}}}
    assert harness.read(status, record)["technical"] is technical


def test_a_statement_without_a_reading_is_a_failed_judge_and_a_refusal_is_an_answer():
    def record(reason):
        said = {"luna": {"relation": None, "reason": reason}, "astra": {"relation": "supports", "reason": None}}
        source = {"judges": [{"name": "luna", "failed": 0, "error": None}, {"name": "astra", "failed": 0, "error": None}],
                  "statements": [{"where": "claims", "index": 0, "outcome": "unconfirmed", "verdicts": said}]}  # fmt: skip
        return {"outcome": "answer", "verification": {"source_check": source}}

    assert harness.judge_failed(record("no_answer")) and not harness.judge_failed(record("refusal"))


def test_a_run_that_was_started_and_not_kept_is_asked_again(tmp_path):
    (tmp_path / "new-r1-01.try1.started").write_text("x")
    assert harness.is_open(harness.tries(tmp_path, CELLS[0]))


# --- the sheet ------------------------------------------------------------------------------------------------


def run(name: str, rows: list[tuple], judge_failed: bool = False) -> dict:
    """An invented run: (words, citations, who confirmed it, released, withheld by the attribution)."""
    claims = [{"text": r[0], "citations": r[1]} for r in rows]
    gate = []
    for n, r in enumerate(rows):
        row = {"where": "claims", "index": n, "released": r[3], "confirmed_by": r[2] if r[3] else None, "cause": None if r[3] else "x"}
        gate.append(row | ({"attribution": {"released_before": r[2]}} if len(r) > 4 else {}))
    return {"id": name, "judge_failed": judge_failed, "answer": {"claims": claims}, "gate": {"statements": gate}}


def test_who_is_eligible_and_in_which_group():
    found = sheet.eligible([
        run("a", [("eins", [PID], "judges", True), ("zwei", [PID], "brief", True), ("drei", [], "judges", False),
                  ("vier", [PID], None, False), ("fünf", [PID, PID], "judges", False, "attribution"),
                  ("sechs", [PID], "brief", False, "attribution"), ("alt  |", [PID], "judges", True)]),
        run("b", [("eins", [PID], None, False), ("vier", [PID], None, False)]),
        run("c", [("sieben", [PID], "judges", True)], judge_failed=True),
    ], {("alt /", frozenset({PID})): [12]})  # fmt: skip
    assert [r["text"] for r in found["groups"][1]] == ["eins"]  # released in one of its places
    assert [r["text"] for r in found["groups"][2]] == ["fünf", "vier"]
    assert [(p["run"], p["index"]) for p in found["groups"][1][0]["places"]] == [("a", 0), ("b", 0)]
    assert found["left_out"] == {"without a citation": 1, "confirmed by code": 2, "judged before": 1, "a judge of V0 failed twice": 1}
    assert found["places"] == 5


def groups(one: int, two: int) -> dict:
    return {g: [{"text": f"{g}-{n:03}", "citations": [PID], "group": g, "places": []} for n in range(size)] for g, size in ((1, one), (2, two))}


@pytest.mark.parametrize(
    ("one", "two", "first", "second"),
    [
        (100, 50, (36, 9), (15, 0)),
        (60, 5, (40, 5), (15, 0)),  # what group 2 lacks comes from group 1
        (20, 60, (20, 25), (0, 15)),  # and the other way round
        (45, 30, (36, 9), (9, 6)),
        (12, 8, (12, 8), (0, 0)),  # fewer statements: a shorter sheet
        (0, 0, (0, 0), (0, 0)),
    ],
)
def test_the_draws(one, two, first, second):
    drawn = sheet.draw(groups(one, two))
    assert [r["row"] for r in drawn] == list(range(1, len(drawn) + 1))
    assert [r["part"] for r in drawn] == sorted(r["part"] for r in drawn)
    of = Counter((r["part"], r["group"]) for r in drawn)
    assert (of[1, 1], of[1, 2]) == first and (of[2, 1], of[2, 2]) == second
    assert len({r["text"] for r in drawn}) == len(drawn)
    assert drawn == sheet.draw(groups(one, two))  # the seeds alone decide
    if one == 100:
        assert [r["group"] for r in drawn[:45]] != sorted(r["group"] for r in drawn[:45])  # mixed


def made(texts: list[str]) -> tuple:
    digest = next(iter(sheet.documents()))
    passages = {PID: {**PASSAGE, "document_sha256": digest, "how": "brief", "rank": 1, "context": None}}
    runs = [run("new-r1-01", [(t, [PID], "judges", True) for t in texts])]
    key = sheet.draw(sheet.eligible(runs, {})["groups"])
    data = sheet.as_json(key, passages)
    return data, sheet.as_markdown(data), key, runs


def test_the_two_files_hold_the_fields_asked_for_and_nothing_else():
    data, markdown, key, runs = made(["Die Taxe sinkt.", "Rund CHF 5 weniger."])
    assert sheet.problems(data, markdown, key, runs) == []
    assert list(data) == ["sheet", "rows"] and data["sheet"] == "45"
    assert list(data["rows"][0]) == ["row", "part", "statement", "passages"]
    assert list(data["rows"][0]["passages"][0]) == list(sheet.PASSAGE)
    assert data["rows"][0]["passages"][0]["url"].startswith("https://www.bag.admin.ch/")
    assert data["rows"][0]["passages"][0]["document"].endswith(".pdf")


def test_the_check_of_the_sheet_finds_what_must_not_be_there():
    data, markdown, key, runs = made(["Die Taxe sinkt.", "Rund CHF 5 weniger."])
    changed = json.loads(json.dumps(data))
    changed["rows"][0]["group"] = 1
    assert "another field" in " ".join(sheet.problems(changed, markdown, key, runs))
    changed = json.loads(json.dumps(data))
    changed["rows"].reverse()
    assert "the order of the rows" in sheet.problems(changed, sheet.as_markdown(changed), key, runs)
    changed = json.loads(json.dumps(data))
    changed["rows"][0]["statement"] += " "
    assert "not the statement of the runs" in " ".join(sheet.problems(changed, sheet.as_markdown(changed), key, runs))
    assert "do not say the same" in " ".join(sheet.problems(data, markdown + "x", key, runs))
    row, start = data["rows"][0], markdown.index("## Teil 1")
    told = markdown[:start] + "Anzahl der Zeilen: 2\n" + markdown[start:]
    assert sheet.problems(data, told, key, runs) == ["the two files do not say the same"] and row["row"] == 1
    data, markdown, key, runs = made(["Laut Qwen sinkt die Taxe."])
    assert "names of a model" in " ".join(sheet.problems(data, markdown, key, runs))


def test_every_earlier_sheet_is_read_whole():
    counts = {n: len(list(entry())) for n, entry in earlier.ENTRIES.items()}
    assert counts == {9: 12, 10: 25, 11: 32, 12: 45, 13: 60, 14: 71, 15: 18, 16: 51, 24: 52, 25: 30}


# --- Erhan's text ------------------------------------------------------------------------------------------------


def blank(first: int = 3, second: int = 2) -> bytes:
    rows = [{"row": n, "part": 1 if n <= first else 2, "statement": f"Satz {n}", "passages": []} for n in range(1, first + second + 1)]
    return json.dumps({"sheet": "45", "rows": rows}).encode()


def export(rows: list, sheet_bytes: bytes, **other) -> dict:
    compact = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode()
    return {"sheet": "45", "sheet_sha256": hashlib.sha256(sheet_bytes).hexdigest(), "judge": "Erhan", "exported": "2026-12-26",
            "answers_sha256": hashlib.sha256(compact).hexdigest(), "rows": rows} | other  # fmt: skip


def test_the_export_is_checked_before_a_verdict_is_read():
    data = blank()
    good = [[1, "belegt", ""], [2, "teilweise", "«x» | y\nz"], [3, "unbelegt", "ä"]]
    whole = [*good, [4, "belegt", ""], [5, "belegt", ""]]
    assert verdicts.problems(export(good, data), data) == []  # part 1 alone
    assert verdicts.problems(export(whole, data), data) == []  # both parts
    assert "sheet_sha256" in verdicts.problems(export(good, b"other"), data)[0]
    assert "answers_sha256" in verdicts.problems(export(good, data, answers_sha256="0"), data)[0]
    assert verdicts.problems(export(good[:2], data), data) == ["rows without a verdict: 3"]
    assert verdicts.problems(export(whole[:4], data), data) == ["rows without a verdict: 5"]
    assert verdicts.problems(export([*good[:2], [3, "", ""]], data), data) == ["rows without a verdict: 3"]
    assert verdicts.problems(export([*good, good[0]], data), data) == ["rows twice: 1"]
    assert "the sheet does not have: 9" in " ".join(verdicts.problems(export([*good, [9, "belegt", ""]], data), data))
    given, below = verdicts.split(json.dumps(export(good, data), ensure_ascii=False) + "\n\nMit dem Werkzeug X.\n")
    assert given["rows"] == good and below == "Mit dem Werkzeug X."


def test_the_filled_copy_keeps_a_reason_character_for_character():
    given = export([[1, "belegt", ""], [2, "teilweise", "«x» | y\n  *z*"], [3, "unbelegt", "ä"]], blank())
    text = verdicts.filled(json.loads(blank()), verdicts.read(given), given["exported"])
    assert "«x» | y\n  *z*\n" in text and text.count("Urteil: nicht beurteilt") == 2


# --- rules 4 and 5, the floor --------------------------------------------------------------------------------------


def judged(belegt=(0, 0), teilweise=(0, 0), unbelegt=(0, 0)) -> list[dict]:
    """Rows by verdict, each (in group 1, in group 2)."""
    out = []
    for verdict, sizes in (("belegt", belegt), ("teilweise", teilweise), ("unbelegt", unbelegt)):
        out += [{"group": g, "verdict": verdict} for g, size in zip((1, 2), sizes, strict=True) for _ in range(size)]
    return [{"row": n, **r} for n, r in enumerate(out, start=1)]


def decided(rows: list[dict], released: dict[str, tuple], withheld: dict[str, tuple]) -> dict:
    """V1b's decisions: of each verdict how many are released (or withheld) per pass, the first ones by row."""
    out = {}
    for n in (1, 2, 3):
        for verdict in ("belegt", "teilweise", "unbelegt"):
            of = [r["row"] for r in rows if r["verdict"] == verdict]
            let = released[verdict][n - 1] if verdict in released else len(of) - withheld.get(verdict, (0, 0, 0))[n - 1]
            for place, row in enumerate(of):
                out[n, row] = SimpleNamespace(released=place < let, cause=None if place < let else "judge_partly")
    return out


def test_both_rules_hold():
    rows = judged(belegt=(30, 10), teilweise=(8, 5), unbelegt=(1, 1))
    found = evaluate.rules(rows, decided(rows, {"teilweise": (2, 1, 0), "unbelegt": (0, 0, 0)}, {"belegt": (2, 1, 0)}))
    assert found["4"]["holds"] is True and found["5"]["holds"] is True
    assert [p["released"] for p in found["4"]["passes"]] == [[2, 8], [1, 8], [0, 8]]  # group 1 alone
    assert [p["withheld"] for p in found["5"]["passes"]] == [[2, 40], [1, 40], [0, 40]]  # both groups


def test_rule_4_fails_when_it_fails_in_one_pass_only():
    rows = judged(belegt=(30, 0), teilweise=(8, 0))
    found = evaluate.rules(rows, decided(rows, {"teilweise": (2, 3, 2)}, {}))
    assert [p["holds"] for p in found["4"]["passes"]] == [True, False, True] and found["4"]["holds"] is False


def test_rule_5_fails():
    rows = judged(belegt=(30, 10), teilweise=(4, 0))
    found = evaluate.rules(rows, decided(rows, {"teilweise": (0, 0, 0)}, {"belegt": (3, 0, 0)}))
    assert found["5"]["holds"] is False and found["4"]["holds"] is True


@pytest.mark.parametrize(("lost", "holds"), [(1, True), (2, False)])
def test_twenty_supported_rows_bear_one_withheld_and_not_two(lost, holds):
    rows = judged(belegt=(15, 5), teilweise=(4, 0))
    found = evaluate.rules(rows, decided(rows, {"teilweise": (0, 0, 0)}, {"belegt": (lost, 0, 0)}))
    assert found["5"]["holds"] is holds and found["5"]["of"] == 20


@pytest.mark.parametrize(("second", "needed", "readable"), [(0, True, None), (1, True, True)])
def test_nineteen_supported_rows_after_part_1_need_part_2(second, needed, readable):
    data = json.loads(blank(first=25, second=5))
    given = {n: {"verdict": "belegt" if n <= 19 else "teilweise", "reason": ""} for n in range(1, 26)}
    if second:
        given |= {n: {"verdict": "belegt", "reason": ""} for n in range(26, 31)}
    part = verdicts.part_2(data, given)
    assert (part["supported_in_part_1"], part["needed"], part["judged"]) == (19, needed, bool(second))
    rows = [{"row": n, "group": 1, **v} for n, v in given.items()]
    found = evaluate.rules(rows, decided(rows, {"teilweise": (0, 0, 0)}, {}))
    assert found["5"]["holds"] is readable  # below 20: not readable
    assert verdicts.part_2(data, {**given, 20: {"verdict": "belegt", "reason": ""}})["needed"] is False


def test_without_a_partly_supported_row_rule_4_is_not_readable():
    rows = judged(belegt=(25, 0), teilweise=(0, 3), unbelegt=(2, 0))
    found = evaluate.rules(rows, decided(rows, {"teilweise": (0, 0, 0), "unbelegt": (0, 0, 0)}, {}))
    assert found["4"]["holds"] is None and found["4"]["of"] == 0 and found["5"]["holds"] is True


def test_a_missing_decision_is_an_error_and_never_a_number():
    rows = judged(belegt=(25, 0), teilweise=(4, 0))
    released = decided(rows, {"teilweise": (0, 0, 0)}, {})
    del released[2, 1]
    with pytest.raises(KeyError):
        evaluate.rules(rows, released)


@pytest.mark.parametrize(
    ("belegt", "teilweise", "unbelegt", "holds"),
    [(16, 20, 4, True), (15, 21, 4, False), (18, 18, 4, True), (18, 17, 5, False), (0, 0, 0, False)],
)
def test_each_floor_just_held_and_just_missed(belegt, teilweise, unbelegt, holds):
    rows = judged(belegt=(belegt, 9), teilweise=(teilweise, 0), unbelegt=(unbelegt, 9))  # group 2 does not count
    assert evaluate.floor(rows)["holds"] is holds


def test_what_a_reader_sees():
    rows = judged(belegt=(10, 3), teilweise=(4, 2), unbelegt=(2, 1))
    released = decided(rows, {"teilweise": (1, 0, 0), "unbelegt": (1, 0, 0)}, {"belegt": (0, 0, 0)})
    found = evaluate.for_a_reader(rows, released)
    assert found["not_fully_supported_shown_by_v0_alone"] == [6, 16]
    assert found["shown_by_v0_and_v1b"][1] == [2, 12] and found["shown_by_v0_and_v1b"][2] == [0, 10]
    assert found["supported_lost_to_v1b"][1] == [0, 10] and len(found["unsupported_through"][1]) == 1
    assert found["supported_withheld_by_v0"] == [3, 6]


@pytest.mark.parametrize("name", ["s2", "s3"])
@pytest.mark.parametrize("route", ["claude", "local"])
def test_the_code_reproduces_the_recorded_figures_of_v1b(name, route):
    """The labels and V1b's log of 16 December through this module's rules give the recorded tables."""
    measured = je.Measured(name, je.units(name))
    chosen = [u for u in measured.units if measured.decide("V1b", "own", 1, u, route)]
    word = {v: k for k, v in je.VERDICTS.items()}
    rows = [{"row": int(u.id[1:]), "group": 1, "verdict": word[u.label]} for u in chosen]
    released = {(n, int(u.id[1:])): measured.decide("V1b", "own", n, u, route) for n in (1, 2, 3) for u in chosen}
    found = evaluate.rules(rows, released)
    recorded = json.loads((je.jr.EVIDENCE / f"tables-{name}.json").read_text("utf-8"))["rules"]["V1b"]["own"]
    for n in range(3):
        there = recorded[n][route]
        mine = found["5"]["passes"][n]
        assert mine["withheld"] == there["5"]["withheld"]
        if route == "local" or mine["withheld"][1] < 20:  # the Claude route's threshold is another
            assert mine["holds"] == there["5"]["holds"]
        if name == "s2":
            assert found["4"]["passes"][n]["released"] == there["4"]["released"]
    if name == "s3" and route == "local":  # human-ratings.md, entry 13
        weak = [r["row"] for r in rows if r["verdict"] != "belegt"]
        assert [sum(released[n, r].released for r in weak) for n in (1, 2, 3)] == [1, 1, 0] and len(weak) == 21


# --- the limits ----------------------------------------------------------------------------------------------------


def tried(outcome="answer", elapsed=80.0, cold=False, processor="100% GPU", technical=False) -> dict:
    model = {"seconds": elapsed / 2, "shapes": []}
    return {"halt": None, "technical": technical, "judge_failed": False, "cold": cold, "seconds": elapsed,
            "ollama_ps": [{"name": design.ARMS["new"]["model"], "processor": processor}],
            "record": {"outcome": outcome, "elapsed_s": elapsed, "model": model}}  # fmt: skip


def bundle(*tries: list[dict]) -> dict:
    return {"runs": [{"id": f"new-r1-{n:02}", "arm": "new", "tries": t} for n, t in enumerate(tries, start=1)]}


def test_limit_1_bears_one_in_ten():
    good, bad = [tried()], [tried("invalid_answer")]
    assert evaluate.limit_1(bundle(*[good] * 29, *[bad] * 3))["holds"] is True
    assert evaluate.limit_1(bundle(*[good] * 28, *[bad] * 4))["holds"] is False
    twice = [tried("provider_error", technical=True), tried()]
    assert evaluate.limit_1(bundle(twice))["without_answer"] == 0  # the repetition counts


def test_limit_2_reads_warm_and_cold_apart():
    empty = {"runs": []}
    assert evaluate.limit_2(bundle([tried(elapsed=300)], [tried(elapsed=600, cold=True)]), empty)["holds"] is True
    assert evaluate.limit_2(bundle([tried(elapsed=300.1)]), empty)["holds"] is False
    assert evaluate.limit_2(bundle([tried(elapsed=600.1, cold=True)]), empty)["holds"] is False


def samples(*stages: tuple[str, list[float]]) -> list[dict]:
    out = []
    for stage, swap in stages:
        when = ["before", *["during"] * (len(swap) - 2), "after"]
        out += [{"stage": stage, "part": "1", "when": w, "swap_mb": s, "free_mb": 9, "available_mb": 9} for w, s in zip(when, swap, strict=True)]
    return out


def test_limit_3_reads_the_highest_swap_of_a_stage_and_the_gpu():
    fresh, page = {"ollama_ps": [{"processor": "100% GPU"}]}, {"runs": []}
    calm = [("r4", [0, 0, 0]), ("new-r1", [0, 500, 10]), ("new-r2", [10, 10, 10]), ("new-r3", [10, 10, 10]), ("old-r1", [0, 900, 0])]
    one = bundle([tried()])
    assert evaluate.limit_3(one, page, page, samples(*calm), fresh)["holds"] is True
    assert evaluate.limit_3(one, page, page, samples(*calm[:1], ("new-r1", [0, 501, 0]), *calm[2:]), fresh)["holds"] is False
    assert evaluate.limit_3(one, page, page, samples(*calm[1:]), fresh)["holds"] is False  # a stage is missing
    slow = bundle([tried(processor="20%/80% CPU/GPU")])
    assert evaluate.limit_3(slow, page, page, samples(*calm), fresh)["holds"] is False


def journeys(technical: int = 0, other: str | None = None) -> tuple[dict, dict]:
    body = {"schema": "evidence-answer/1", "positions": []}
    main = {"answers": {q: {**body, "answer_id": "ea-1", "created_at": "x", "q": q} for q in design.SELECTIONS}}
    bodies = {q: {**body, "q": q} for q in design.SELECTIONS} | {"other": {**body, "q": "x"}}
    rows = []
    for n, c in enumerate(design.r3("new")):
        agent = {"technical": False} if c["way"] == "agent" else None
        rows.append({**c, "technical": False, "body": "other" if other == c["id"] else c["selection"], "agent": agent, "n": n})
    for r in [r for r in rows if r["agent"]][:technical]:
        r["agent"] = {"technical": True}
    return {"runs": rows, "bodies": bodies}, main


def test_limit_4_bears_one_technical_end_and_no_other_character():
    assert evaluate.limit_4(*journeys())["holds"] is True
    assert evaluate.limit_4(*journeys(technical=1))["holds"] is True
    assert evaluate.limit_4(*journeys(technical=2))["holds"] is False
    found = evaluate.limit_4(*journeys(other="new-r3-05"))
    assert found["holds"] is False and found["other_than_main"] == ["new-r3-05"]


# --- the page's metrics on the stored journeys of 21 December -----------------------------------------------------


def test_the_page_metrics_give_the_recorded_figures_of_21_december():
    """Its 36 local journeys, read as this measurement keeps them, give the page's figures for Qwen3-4B."""
    folder = design.EVIDENCE / "2026-12-21-search-ways/answers"
    page = {"runs": [], "bodies": {}, "views": {}}
    for n in range(1, 37):
        r = json.loads((folder / f"S{n:02}.json").read_text("utf-8"))
        name = f"S{n:02}"
        page["bodies"][r["selection"]] = {k: v for k, v in r["answer"].items() if k not in ("answer_id", "created_at")}
        page["views"][r["selection"]] = r["state"]["units"]
        page["runs"].append({**{k: r[k] for k in ("selection", "way", "round", "order", "agent", "server_ms", "elapsed_ms")}, "id": name,
                             "arm": "old", "technical": False, "body": r["selection"], "view": r["selection"]})  # fmt: skip
    found = evaluate.page_metrics(page, "old")
    assert found["H1"] == {"holds": True, "same": 36, "of": 36}
    assert (found["H2"]["met"], found["H2"]["questions"], found["H3"]["met"], found["H3"]["without_a_search"]) == (0, 3, 0, 0)
    agent = found["agent"]
    assert (agent["fully_found"], agent["sentences"], agent["necessary"], agent["unnecessary"]) == (87, 114, 15, 18)
    assert (agent["input_tokens"]["total"], agent["output_tokens"]["total"]) == (177495, 2298)
    assert round(agent["client_ms"]["median"]) == 8716


def test_erhans_marks_of_21_december_are_read():
    assert Counter(evaluate.rated().values()) == {"nicht nötig": 78, "fehlt in der Antwort": 3}


# --- the small readers -----------------------------------------------------------------------------------------------


def test_what_macos_and_ollama_print_is_read():
    assert memory.swap_mb("vm.swapusage: total = 1024,00M  used = 404,56M  free = 619,44M  (encrypted)") == 404.56
    assert memory.swap_mb("total = 2.00G  used = 1.50G  free = 0.50G") == 1536.0
    said = ("NAME                 ID              SIZE      PROCESSOR          CONTEXT    RUNNER    UNTIL\n"
            "qwen3.5:9b-q4_K_M    56671c2ab938    5.1 GB    20%/80% CPU/GPU    16384      mlx       4 minutes from now\n")  # fmt: skip
    assert servers.ps_rows(said) == [{"name": "qwen3.5:9b-q4_K_M", "size": "5.1 GB", "processor": "20%/80% CPU/GPU", "context": "16384"}]
    helpers = "  2048 /Applications/Foo.app/Contents/MacOS/Foo\n 1024 /Applications/Foo.app/X/Foo Helper.app/Y/Foo Helper\n 512 node\n"
    assert measure.programs(helpers) == [{"name": "Foo", "mb": 3}, {"name": "node", "mb": 0}]


def test_the_api_gets_no_setting_for_the_new_arm_and_one_for_the_old(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setenv("TARIFHUB_ANALYST_THINK", "true")  # a setting of the caller does not pass
    common = {"PROVIDER": "local", "SECOND_CHECK": "baseline"}
    new, old = (servers.api_env(arm, tmp_path) for arm in ("new", "old"))
    assert servers.settings(new) == common and "ANTHROPIC_API_KEY" not in new
    assert servers.settings(old) == common | {"AGENT_MODEL": design.ARMS["old"]["model"]}
    seeded = servers.settings(servers.api_env("new", tmp_path, seed=3))
    assert seeded == common | {"TEMPERATURE": "1.0", "SEED": "3"}


def test_the_plan_s_runs():
    assert [len(f("new")) for f in (design.r1, design.r2, design.r3)] == [len(design.QUESTIONS), 8, 37]
    assert len({c["id"] for arm in design.ARMS for f in (design.r1, design.r2, design.r3) for c in f(arm)}) == 2 * (len(design.QUESTIONS) + 45)
    assert random.Random(design.DRAW_SEED).random() != random.Random(design.ORDER_SEED).random()


# --- the session's reading of R2 ----------------------------------------------------------------------------------


def test_conditions_1_and_3_are_read_from_a_sheet_that_hides_the_arm():
    def answer(name: str, claims: list[str], held: list | None = None) -> dict:
        record = {"outcome": "answer", "answer": {"claims": [{"text": c, "citations": [PID]} for c in claims], "missing_evidence": []},
                  "check": {"withheld_by_code": held or []}}  # fmt: skip
        return {"id": name, "arm": name[:3], "tries": [{"halt": None, "record": record}]}

    seeds = [answer(f"new-r2-q3-s{n}", ["denies"] if n < 3 else ["true"]) for n in design.SEEDS]
    old = [answer(f"old-r2-q3-s{n}", ["denies"] if n == 1 else ["true"]) for n in design.SEEDS]
    held = [{"where": "claims", "index": 0, "kind": "value"}]
    rule = {"runs": [answer("new-r2-q3", ["true"]), *seeds, answer("old-r2-q3", ["true"], held), *old]}
    open_ = reading.sheet(rule)
    assert len(open_) == 2 and "new" not in json.dumps(open_) and "old" not in json.dumps(open_)
    for row in open_.values():
        row |= {"verdict": "T" if row["text"] == "true" else "F", "denies": row["text"] == "denies"}
    found = reading.result(rule, open_)
    assert (found["new"]["1"]["holds"], found["new"]["3"]["holds"]) == (True, False)  # in two seeds
    assert (found["old"]["1"]["holds"], found["old"]["3"]["holds"]) == (False, True)  # a true one withheld
