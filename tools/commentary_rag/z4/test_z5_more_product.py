"""The runner of the product's own answers (z5_more_product.py) on a fake product: no API, no model."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import claim_verifier
import generation
import second_check
import section_reader
import z5_more as zm
import z5_more_product as zp
from test_z5_more import _until, another_session

PASSAGE = "2026-07-01/p3/s2.1/3"
SELECTIONS = [{"id": f"p{n:02d}", "route": "local", "positions": ["1234.00"], "designation": "Erfunden"} for n in (1, 2, 3)]


def _protocol(*statements: dict, answer: dict | None = None) -> dict:
    """An invented run record: per statement what each check said."""
    first, second, rows, claims = [], [], [], []
    for n, s in enumerate(statements):
        claims.append({"text": s.get("text", f"Satz {n}."), "citations": s.get("citations", [PASSAGE])})
        relation = s.get("relation", "supports")
        if s.get("judged", True):
            first.append({"where": "claims", "index": n, "outcome": s.get("outcome", "confirmed"), "verdicts": {
                "luna": {"relation": relation, "reason": None if relation else "timeout"}}})  # fmt: skip
        if state := s.get("second", "answered"):
            second.append({"where": "claims", "index": n, "state": state, "error": None if state != "failed" else "busy",
                           "answer": {"urteil": s.get("verdict", "belegt")} if state == "answered" else None})  # fmt: skip
        rows.append({"where": "claims", "index": n, "released": s.get("released", True), "cause": None,
                     "confirmed_by": s.get("by", "judges")})  # fmt: skip
    return {
        "outcome": "answer", "question": "Was ändert sich?", "editions": ["2026-07-01"], "calls": [],
        "answer": answer or {"status": "answered", "claims": claims, "missing_evidence": []},
        "verification": {"source_check": {"statements": first, "cost_usd": 0.01}},
        "second_check": {"statements": second, "cost_usd": 0.02}, "gate": {"statements": rows},
    }  # fmt: skip


def _run(record: dict | None, status: int = 200, route: str = "local", positions=("1234.00",)) -> dict:
    return {"status": status, "error": None, "record": record, "seconds": 1.0, "route": route, "positions": list(positions)}


@pytest.fixture(autouse=True)
def _own_copy(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(zm, "COPY", tmp_path / "copy")


def test_a_technical_failure_is_asked_once_more_at_the_end_and_a_result_never(tmp_path: Path) -> None:
    script = {
        "p01": [_run(None, 503), _run(_protocol({}))],
        "p02": [_run({**_protocol(), "outcome": "invalid_answer"})],  # a result, whatever it says
        "p03": [_run({**_protocol(), "outcome": "provider_error"}), _run(None, 503)],
    }
    asked = []

    def one(selection):
        asked.append(selection["id"])
        return script[selection["id"]].pop(0)

    zp.ask(SELECTIONS, one, tmp_path, say=lambda *a, **k: None)
    assert asked == ["p01", "p02", "p03", "p01", "p03"]
    zp.ask(SELECTIONS, one, tmp_path, say=lambda *a, **k: None)  # nothing is open any more
    assert len(asked) == 5
    done = zp.results(tmp_path, SELECTIONS)
    assert [zp.technical(done[i]) for i in ("p01", "p02", "p03")] == [None, None, "HTTP 503"]
    assert (tmp_path / "copy/product/p01.try1.json").is_file()


def test_an_answer_the_product_kept_is_not_asked_again_after_an_interruption(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    runs.mkdir()
    asked = []

    def killed(selection):
        asked.append(selection["id"])
        record = {**_protocol({}), "kind": "agent", "run_id": f"run-{len(asked)}", "elapsed_ms": 1000,
                  "created_at": "2099-01-01T00:00:00+00:00", "question": f"Was ändert sich bei {selection['positions'][0]}?"}  # fmt: skip
        (runs / f"run-{len(asked)}.json").write_text(json.dumps(record))
        if len(asked) == 1:
            raise KeyboardInterrupt  # the product answered, this process ended before it wrote the try
        return _run(record)

    with pytest.raises(KeyboardInterrupt):
        zp.ask(SELECTIONS[:1], killed, tmp_path, runs=runs, say=lambda *a, **k: None)
    zp.ask(SELECTIONS[:2], killed, tmp_path, runs=runs, say=lambda *a, **k: None)
    assert asked == ["p01", "p02"]
    done = zp.results(tmp_path, SELECTIONS[:2])
    assert done["p01"]["recovered"] and done["p01"]["record"]["run_id"] == "run-1"


PRODUCT_AT_WORK = """
import contextlib, json, sys, time
from pathlib import Path
sys.path[:0] = [sys.argv[1], str(Path(sys.argv[1]).parent)]
import z5_more as zm, z5_more_product as zp
folder = Path(sys.argv[2])
zm.FILES, zm.RUN, zm.COPY, zp.FOLDER = folder, folder / "run", folder / "copy", folder / "run/product"
zm.SHARED_LOCK, zp.comparison = folder / "shared.lock", lambda client: "c"

@contextlib.contextmanager
def api(route, runs):
    (folder / f"api-{route}").write_text("")
    yield None, 0

def ask_one(client, selection, key, runs):
    (folder / "asks").write_text("")
    while not (folder / "go").exists():
        time.sleep(0.01)
    return {"status": 200, "error": None, "record": {"outcome": "answer"}, "seconds": 1.0}

zp.api, zp.ask_one = api, ask_one
sys.exit(zp.main(["ask", "--route", sys.argv[3]]))
"""


@pytest.mark.parametrize("second", ["claude", "local"])
def test_one_process_asks_the_product_whatever_its_route(tmp_path: Path, second: str) -> None:
    (tmp_path / "auswahlen-p.json").write_text(json.dumps([
        {"id": "p01", "route": r, "positions": ["1"], "designation": "x", "reserve": False} for r in ("claude", "local")]))  # fmt: skip
    folder = tmp_path / "run/product"
    folder.mkdir(parents=True)
    for route in ("claude", "local"):  # both probes have passed
        (folder / f"probe-{route}.try1.json").write_text(json.dumps(_run(_protocol({}))))

    def start(route: str) -> subprocess.Popen:
        return subprocess.Popen([sys.executable, "-c", PRODUCT_AT_WORK, str(Path(__file__).parent), str(tmp_path), route],
                                stdout=subprocess.PIPE)  # fmt: skip

    first = start("claude")
    try:
        _until(tmp_path / "asks")
        (tmp_path / "api-claude").unlink()
        other = start(second)
        out, _ = other.communicate(timeout=30)
        assert other.returncode == 2 and b"another process is at work with product" in out
        assert not list(tmp_path.glob("api-*"))  # refused before its API started
        assert not list(folder.glob("p01.*.json"))
    finally:
        (tmp_path / "go").write_text("")
        assert first.wait(30) == 0
    assert (folder / "p01.try1.json").is_file()


def test_a_probe_takes_no_position_of_the_measurement(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(zm, "FILES", tmp_path)
    for name in zp.MEASURED:
        (tmp_path / name).write_text('[{"id": "p01", "route": "local", "reserve": false, "positions": ["1234.00"]}]')
    assert zp.main(["ask", "--route", "local", "--probe", "1234.00"]) == 2
    assert "part of the measurement" in capsys.readouterr().out


def test_the_questions_to_the_local_product_share_a_block_and_leave_the_pause_to_others(tmp_path: Path, monkeypatch) -> None:
    chosen = [{**SELECTIONS[0], "id": f"p{n:02d}"} for n in range(1, 6)]
    with another_session(tmp_path, monkeypatch) as (at_a_question, seen):

        def one(selection):
            at_a_question()
            return _run(_protocol({}))

        blocks = zm.Blocks()
        zp.ask(chosen, one, tmp_path / "product", lock=blocks, say=lambda *a, **k: None)
        blocks.release()
    assert seen == [False, False, False, True, True]
    assert set(zp.results(tmp_path / "product", chosen)) == {s["id"] for s in chosen}


def test_a_run_that_is_not_finished_gives_no_results(tmp_path: Path) -> None:
    zp.ask(SELECTIONS, lambda s: _run(None, 503), tmp_path, minutes=0, say=lambda *a, **k: None)
    with pytest.raises(zm.Refused, match="p01 is not finished"):
        zp.results(tmp_path, SELECTIONS)


def test_the_question_is_posted_as_the_page_posts_it_and_the_record_kept_whole(tmp_path: Path) -> None:
    sent = []
    record = _protocol({"released": False})
    (tmp_path / "run-1.json").write_text(json.dumps(record))

    def product(request):
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"run_id": "run-1"})

    client = httpx.Client(base_url="http://product", transport=httpx.MockTransport(product))
    kept = zp.ask_one(client, SELECTIONS[0], "c0df", tmp_path)
    assert sent == [("/api/v1/agent-runs", {
        "positions": ["1234.00"], "from": "2026-01-01", "to": "2026-07-01", "brief_run_id": None,
        "comparison": "c0df"})]  # fmt: skip
    assert kept["record"] == record and zp.technical(kept) is None


def test_no_answer_from_the_product_is_a_technical_failure(tmp_path: Path) -> None:
    def broken(request):
        raise httpx.ReadTimeout("no reply")

    client = httpx.Client(base_url="http://product", transport=httpx.MockTransport(broken))
    assert zp.technical(zp.ask_one(client, SELECTIONS[0], "c", tmp_path)) == "ReadTimeout"
    client = httpx.Client(base_url="http://product", transport=httpx.MockTransport(
        lambda r: httpx.Response(409, json={"title": "Vergleich veraltet"})))  # fmt: skip
    assert zp.technical(zp.ask_one(client, SELECTIONS[0], "c", tmp_path)) == "HTTP 409: Vergleich veraltet"


def test_the_api_gets_its_defaults_and_only_the_keys_of_its_route(tmp_path: Path) -> None:
    env = {"PATH": "x", "TARIFHUB_ANTHROPIC_KEY": "a", "OPENAI_API_KEY": "o", "TYPESAFE_API_KEY": "t",
           "GEMINI_API_KEY": "g", "TARIFHUB_ANALYST_THINK": "true"}  # fmt: skip
    local = zp.environment("local", tmp_path, env)
    assert "ANTHROPIC_API_KEY" not in local and "TARIFHUB_ANTHROPIC_KEY" not in local
    assert "GEMINI_API_KEY" not in local and "TARIFHUB_ANALYST_THINK" not in local
    claude = zp.environment("claude", tmp_path, env)
    assert claude["ANTHROPIC_API_KEY"] == "a" and claude["TARIFHUB_ANALYST_PROVIDER"] == "claude"
    assert {k for k in claude if k.startswith("TARIFHUB_ANALYST")} == {
        "TARIFHUB_ANALYST_STORE_URL", "TARIFHUB_ANALYST_RUNS", "TARIFHUB_ANALYST_PROVIDER",
        "TARIFHUB_ANALYST_LIMIT_USD"}  # fmt: skip
    with pytest.raises(zm.Refused, match="TARIFHUB_ANTHROPIC_KEY"):
        zp.environment("claude", tmp_path, {"OPENAI_API_KEY": "o"})
    with pytest.raises(zm.Refused, match="OPENAI_API_KEY"):
        zp.environment("local", tmp_path, {})


def test_every_statement_has_its_checks_also_the_withheld_ones() -> None:
    read = zp.readings(_protocol(
        {}, {"outcome": "withheld", "relation": "contradicts", "second": None, "released": False, "by": None},
        {"judged": False, "second": None, "by": "brief"}, {"verdict": "teilweise", "released": False, "by": None},
    ))  # fmt: skip
    assert [(r["first_check"], r["second_check"], r["code_confirmed"], r["shown_today"], r["no_reply"]) for r in read] == [
        ("supported", "belegt", False, True, None), ("contradicted", None, False, False, None),
        (None, None, True, True, None), ("supported", "teilweise", False, False, None)]  # fmt: skip


def test_a_check_without_a_reply_is_named_and_the_second_try_counts_for_it_alone() -> None:
    first = zp.readings(_protocol({"relation": None, "outcome": "unconfirmed", "released": False}, {}, {"second": "failed"}))
    assert [r["no_reply"] for r in first] == ["luna: timeout", None, "second check: busy"]
    again = zp.readings(_protocol({}, {"verdict": "teilweise", "released": False}, {"second": "failed"}))
    read = zp.merged(first, again)
    assert [r["no_reply"] for r in read] == [None, None, "second check: busy"]
    assert [r["shown_today"] for r in read] == [True, True, True]  # the second statement keeps its first reading
    assert [r["repeated"] for r in read] == [True, False, True]


def _case(name: str) -> dict:
    return {"id": name, "route": "local", "position": "1234.00", "designation": "Erfunden", "edition": "2026-07-01"}


def test_the_same_statement_stands_once_per_route_and_the_main_answer_first() -> None:
    same = {"text": "Gleich.", "citations": [PASSAGE]}
    answers = {"main-a": {"claims": [same, {"text": "Ohne Beleg.", "citations": []}, {"text": "Eigen.", "citations": [PASSAGE]}]}}
    checked = {"main-a": zp.readings(_protocol({}, {}, {}))}
    runs = {
        "p01": _run(_protocol({"text": "Gleich."}, {"text": "Neu."}, {"text": "Nackt.", "citations": []})),
        "p02": _run(_protocol({"text": "Neu."})),
        "p03": _run(_protocol({"text": "Neu."}), route="claude"),
        "p04": _run({**_protocol(), "answer": None}),
        "p05": _run(_protocol({"text": "Neu."}), positions=("1234.00", "5678.00")),
    }
    rows, listed, dropped = zp.statements(
        {"cases": [_case("a")]}, answers, checked, runs, {"1234.00": "Erfunden", "5678.00": "Auch"}, frozenset({PASSAGE}))  # fmt: skip
    assert [(r["id"], [c["text"] for c in r["claims"]]) for r in rows] == [
        ("p01", ["Neu."]), ("p03", ["Neu."]), ("p05", ["Neu."])]  # fmt: skip
    assert [(s["id"], s["group"], s["sheet"], s["also"]) for s in listed] == [
        ("main-a-1", "search", {"answer": "main-a", "claim": 0}, ["p01-1"]),
        ("main-a-3", "search", {"answer": "main-a", "claim": 2}, []),
        ("p01-2", "p", {"answer": "p01", "claim": 0}, ["p02-1"]),
        ("p03-1", "p", {"answer": "p03", "claim": 0}, []),
        ("p05-1", "p", {"answer": "p05", "claim": 0}, []),
    ]  # fmt: skip
    assert dropped == {"without a citation": 2, "the same statement again": 2, "a run without an answer": 1,
                       "a run without a statement to rate": 1}  # fmt: skip
    assert not any(word in json.dumps(rows) for word in ("claude", "local", "supported", "belegt"))


def test_a_citation_the_sheet_cannot_show_stops_the_build() -> None:
    runs = {"p01": _run(_protocol({"citations": ["elsewhere"]}))}
    with pytest.raises(zm.Refused, match="cites a passage"):
        zp.statements({"cases": []}, {}, {}, runs, {"1234.00": "x"}, frozenset({PASSAGE}))




def test_the_real_gate_takes_an_answer_without_a_brief() -> None:
    """The gate of the product runs on a search question as it is; without a judge nothing is shown."""
    texts = json.loads(zm.TEXTS.read_text(encoding="utf-8"))["editions"]["2026-07-01"]["product_passages"]
    passages = {p["id"]: {**p, "passage_id": p["id"], "edition": "2026-07-01", "page_label": str(p["page"]),
                          "section_title": "", "document_title": ""} for p in texts}  # fmt: skip
    kept = {"passages": passages, "rankings": {"a": [PASSAGE]}}
    one = zm.Asked("main-a", "Frage?", ("2026-07-01",), "local")
    answer = {"status": "answered", "missing_evidence": ["Der Tarif."], "claims": [
        {"text": "Die Position 1474.10 kann nicht mehr für PlGF verrechnet werden.", "citations": [PASSAGE]},
        {"text": "Ohne Beleg.", "citations": []}]}  # fmt: skip
    protocol = zp.through_gate(answer, one, "1474.10", kept, [], second_check.BASELINE)
    read = zp.readings(protocol)
    assert [r["shown_today"] for r in read] == [False, False] and not any(r["code_confirmed"] for r in read)


def test_the_counts_hold_calls_failures_and_cost_and_nothing_of_what_the_checks_decided(tmp_path: Path) -> None:
    run = tmp_path / "run"
    record = {**_protocol({}, {"released": False}), "provider": {"model": "m"}, "cost_usd": 0.5,
              "calls": [{"usage": {"input_tokens": 7, "output_tokens": 3}}]}  # fmt: skip
    script = {"p01": [_run(None, 503), _run(record)], "p02": [_run(record)], "p03": [_run(record)]}
    zp.ask(SELECTIONS, lambda s: script[s["id"]].pop(0) | {"id": s["id"]}, run / "product", say=lambda *a, **k: None)
    ledger = zm.Ledger("main-checks.jsonl", run=run, copy=tmp_path / "copy")
    ledger.keep({"answer": "main-a", "readings": zp.readings(record), "protocols": [record]})
    found = zp.counts(run)
    assert found["local"]["selections"] == 3 and found["local"]["tries"] == 4
    assert found["local"]["technical_failures"] == {"HTTP 503": 1} and found["local"]["statements"] == 6
    assert found["local"]["input_tokens"] == 21 and found["claude"]["tries"] == 0
    assert found["checks of the main answers"]["statements"] == 2
    assert zp.spent(run) == pytest.approx(3 * 0.53 + 0.03)
    assert "shown" not in json.dumps(found) and "withheld" not in json.dumps(found)


def test_an_explanation_is_read_with_the_asked_position(monkeypatch) -> None:
    """The gate alone does not know which position was asked about: its last step is made again with it."""
    text = "Die Kosten sind nicht mehr gedeckt, weil der Tarif linear gekürzt wurde."
    passage = {"passage_id": "a", "edition": "2026-07-01", "page": 3, "page_label": "3", "section": "2.5", "text": text,
               "section_title": "Position 1368.00 «Neugeborenen-Screening»", "document_title": "", "context": None}  # fmt: skip
    kept = {"passages": {"a": passage, "b": {**passage, "edition": "2022-07-01"}}, "rankings": {"a": ["a"]}}
    row = {"where": "claims", "index": 0, "mark": "withheld", "released": False, "confirmed_by": None,
           "cause": "unclear_reason", "reason": "x", "brief": {"positions": []}, "diagnosis": {},
           "attribution": {"released_before": "judges", "subject": [], "sections": {}}}  # fmt: skip
    seen = {}

    def gate(answer, **given):
        seen.update(given)
        return answer_gate.Gated(None, {}, {"gate": {"statements": [dict(row)]}})

    monkeypatch.setattr(answer_gate, "gate", gate)
    answer = {"claims": [{"text": text, "citations": ["a"]}]}
    one = zm.Asked("main-a", "Frage?", ("2026-07-01",), "local")
    own = zp.through_gate(answer, one, "1368.00", kept, [], None)["gate"]["statements"][0]
    assert own["released"] and own["confirmed_by"] == "judges" and own["cause"] is None
    assert set(seen["records"]) == {"a"}  # the asked commentary alone
    other = zp.through_gate(answer, one, "1779.00", kept, [], None)["gate"]["statements"][0]
    assert not other["released"] and other["cause"] == "foreign_reason"


def _commentaries() -> tuple[dict, dict]:
    """Every passage of the six commentaries as a kept ranking holds them, and the headings of their
    chapters as the pinned PDFs print them."""

    texts = json.loads(zm.TEXTS.read_text(encoding="utf-8"))["editions"]
    passages, printed = {}, {}
    for edition, text in texts.items():
        titles = {s["number"]: s["title"] for s in text["sections"]}
        for p in text["product_passages"]:
            passages[p["id"]] = {
                "passage_id": p["id"], "edition": edition, "page_label": str(p["page"]), "document_title": "Kommentar",
                "section_title": titles.get(p["section"]), **{k: p[k] for k in ("page", "section", "text", "context")}}  # fmt: skip
        chapter = "3. Redaktionelle Anpassungen" if edition in ("2022-07-01", "2026-01-01") else "3. Abgelehnte Anträge"
        printed[text["source_sha256"]] = [
            section_reader.Heading(3, "2", "2. Inhaltliche Änderungen"), section_reader.Heading(4, "3", chapter)]  # fmt: skip
    return {"passages": passages, "rankings": {"a": ["2024-07-01/p5/s3.1/3", "2024-07-01/p3/s2.1/1"]}}, printed


def test_exactly_14_passages_name_the_chapter_of_refused_applications() -> None:
    kept, printed = _commentaries()
    before = json.dumps(kept)
    given = zp.as_a_model_gets_them(kept, printed)
    assert json.dumps(kept) == before  # the passages the 161 requests are built from stay as they are
    assert [sum(k.startswith(e) for k in given["refused"]) for e in ("2024", "2025", "2026-07")] == [7, 4, 3]
    assert len(given["refused"]) == 14
    for k in given["refused"]:
        assert given["passages"][k]["section_title"] == f"Abgelehnte Anträge: {kept['passages'][k]['section_title']}"
        assert given["passages"][k]["text"] == kept["passages"][k]["text"]
    others = set(kept["passages"]) - set(given["refused"])
    assert all(given["passages"][k]["section_title"] == kept["passages"][k]["section_title"] for k in others)


def test_passages_without_that_chapter_are_refused_and_not_passed_over_in_silence() -> None:
    kept, printed = _commentaries()
    with pytest.raises(zm.Refused, match="0 passages name the chapter of refused applications, not 14"):
        zp.as_a_model_gets_them(kept, {"another document": headings for headings in printed.values()})


class _Reads:
    """A judge of the source check that confirms everything and keeps the texts it was given."""

    name, model, threshold, timeout_s = "luna", "stub/luna", 0.9, 5.0

    def __init__(self) -> None:
        self.texts: dict[str, str] = {}

    def judge(self, items, texts):
        """Every statement is supported."""
        self.texts = dict(texts)
        sure = {r: float(r == "supports") for r in claim_verifier.RELATIONS}
        readings = {i.key: [claim_verifier.Reading(g, sure, None) for g in i.groups] for i in items}
        return claim_verifier.JudgeRun(self.name, self.model, readings, 0.1, 0.001, calls=1, failed=0)


def test_both_judges_read_the_chapter_in_the_passage_they_are_given() -> None:
    kept, printed = _commentaries()
    first, seen = _Reads(), {}

    def ask(calls, envelopes):
        seen.update(envelopes)
        return {}

    one = zm.Asked("main-a", "Frage?", ("2024-07-01",), "local")
    refused, plain = kept["rankings"]["a"]
    answer = {"status": "answered", "missing_evidence": [], "claims": [
        {"text": "Der Antrag zu Ferritin im Praxislaboratorium betrifft die Grundversorgung.", "citations": [refused]},
        {"text": "Das Screening erkennt Immundefekte früh.", "citations": [plain]}]}  # fmt: skip
    given = zp.as_a_model_gets_them(kept, printed)
    zp.through_gate(answer, one, "1314.00", given, [first], second_check.SecondCheck("enforced", ask))
    for texts in (first.texts, seen):
        assert 'abschnittstitel="Abgelehnte Anträge: ' in texts[refused]
        assert "Abgelehnte Anträge" not in texts[plain]
        assert texts[refused] == generation._passage(given["passages"][refused])


def test_checks_made_without_the_chapter_are_set_aside_and_only_those(tmp_path: Path) -> None:
    ledger = zm.Ledger("main-checks.jsonl", run=tmp_path / "run", copy=tmp_path / "copy")
    rows = [{"answer": "main-a", "n": 1}, {"answer": "main-b", "n": 2}, {"answer": "main-c", "chapter_named": True}]
    for row in rows:
        ledger.keep(row)
    kept = {"refused": ["r"], "rankings": {"a": ["x", "r"], "b": ["x", *"0123456789", "r"], "c": ["r"]}}
    wanted = [zm.Asked(f"main-{n}", "?", ("2024-07-01",), "local") for n in "abc"]
    assert zp.set_aside(ledger, kept, wanted) == 1  # for b it is no passage of the ten
    assert ledger.rows == rows[1:]
    for folder in ("run", "copy"):
        assert zm.rj.zp.read_jsonl(tmp_path / folder / zp.ASIDE) == rows[:1]
        assert zm.rj.zp.read_jsonl(tmp_path / folder / "main-checks.jsonl") == rows[1:]
    assert zp.set_aside(ledger, kept, wanted) == 0
