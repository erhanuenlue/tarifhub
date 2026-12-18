"""The console fixture holds what the analyst's code gives today (F09 of the review of 352d7ce)."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_console_fixture as bcf

DEADLINE = "nennt eine Frist oder Evaluation («bis 30. Juni 2028»)"
IN_FORCE = "sagt, ab wann die Änderung gilt"


def _validity(fixture: dict, code: str) -> list[tuple[str, str]]:
    return [
        (q["sid"], q["rule"])
        for change in fixture["positions"][code]["reason"]["changes"]
        for q in change.get("validity") or []
    ]


def test_the_committed_fixture_holds_the_rules_the_code_gives_today(capsys) -> None:
    assert bcf.main(["rules", "--check"]) == 0, capsys.readouterr().out
    fixture = json.loads(bcf.COMPARISON.read_text(encoding="utf-8"))
    assert _validity(fixture, "1368.00") == [("S21", DEADLINE), ("S22", IN_FORCE)]
    assert _validity(fixture, "4700.00") == [("S22", IN_FORCE)]  # the control
    generated = fixture["_generated"]
    assert generated["by"] == "tools/commentary_rag/build_console_fixture.py"
    assert generated["command"].endswith("build_console_fixture.py rules")
    assert len(generated["revision"]) == 40
    assert {(c["position"], c["sid"], c["before"], c["after"]) for c in generated["changed"]} == {
        ("1368.00", "S21", IN_FORCE, DEADLINE)
    }


def test_a_stale_rule_is_reported_by_check_and_derived_again_by_a_run(tmp_path) -> None:
    fixture = json.loads(bcf.COMPARISON.read_text(encoding="utf-8"))
    fixture.pop("_generated", None)
    for change in fixture["positions"]["1368.00"]["reason"]["changes"]:
        for q in change.get("validity") or []:
            q["rule"] = IN_FORCE  # what section_reader gave every validity sentence until F09
    path = tmp_path / "analyst-comparison.json"
    path.write_text(bcf.dumped(fixture), encoding="utf-8")
    before = path.read_bytes()
    assert bcf.main(["rules", "--check", "--fixture", str(path)]) == 1
    assert path.read_bytes() == before  # --check writes nothing
    assert bcf.main(["rules", "--fixture", str(path)]) == 0
    written = json.loads(path.read_text(encoding="utf-8"))
    assert _validity(written, "1368.00") == [("S21", DEADLINE), ("S22", IN_FORCE)]
    assert bcf.main(["rules", "--check", "--fixture", str(path)]) == 0  # a second run: nothing


def test_the_dates_fixture_is_what_its_generator_writes(tmp_path) -> None:
    assert bcf.main(["dates", "--check"]) == 0  # the committed file: the gate's output today
    stale = tmp_path / "analyst-dates.json"
    stale.write_text(bcf.DATES.read_text(encoding="utf-8").replace("answer-gate/7", "answer-gate/6"))
    assert bcf.main(["dates", "--check", "--fixture", str(stale)]) == 1
    assert bcf.main(["dates", "--fixture", str(stale)]) == 0
    assert stale.read_bytes() == bcf.DATES.read_bytes()


def test_a_validity_sentence_no_pattern_matches_is_refused(tmp_path) -> None:
    fixture = json.loads(bcf.COMPARISON.read_text(encoding="utf-8"))
    (change,) = fixture["positions"]["4700.00"]["reason"]["changes"][:1]
    change["validity"][0]["text"] = "Der Tarif wird angepasst."
    path = tmp_path / "analyst-comparison.json"
    path.write_text(bcf.dumped(fixture), encoding="utf-8")
    assert bcf.main(["rules", "--fixture", str(path)]) == 2


# --- pages: the occurrence fixture (F05 of the review of 352d7ce) ---------------------------------

SENTENCE = "Diese Änderungen treten per 1. Juli 2026 in Kraft."


def _occurrence() -> dict:
    return json.loads(bcf.OCCURRENCE.read_text(encoding="utf-8"))


def _key() -> str:
    return json.loads(bcf.COMPARISON.read_text(encoding="utf-8"))["view"]["comparison"][
        "comparison_key"
    ]


def _api(fixture: dict, **changed):
    """An Analyst API that answers what the fixture records it answered (its own key, its views),
    with ``changed`` page views by occurrence."""
    own = fixture["_generated"]["api"]["comparison_key"]
    asked = []

    def get(path: str, params: dict | None = None) -> dict:
        asked.append((path, params))
        if path == "health":
            return {k: fixture["_generated"]["api"][k] for k in ("api_version", "manifest_sha256")}
        if path == "comparisons":
            return [{"comparison_key": own, "from_edition": "2026-01-01",
                     "to_edition": "2026-07-01", "current": True}]  # fmt: skip
        parts = path.split("/")
        if parts[0] == "comparisons":
            assert parts[1] == own
            return {**fixture["positions"][parts[3]], "comparison_key": own}
        sha, page = parts[1], int(parts[3])
        occurrence = (params or {}).get("occurrence")
        for entry in fixture["pages"]:
            if (entry["sha256"], entry["page"], entry["find"], entry["occurrence"]) == (
                sha, page, params["find"], occurrence,
            ):  # fmt: skip
                return changed.get(f"o{occurrence}", entry["view"])
        raise AssertionError(f"not recorded: {path} {params}")

    return get, asked


def test_the_committed_occurrence_fixture_is_what_its_api_answered() -> None:
    fixture = _occurrence()
    get, asked = _api(fixture)
    made = bcf.occurrence_pages(get, _key())
    assert bcf._same(made, fixture)
    marks = {
        (code, a["page"], a["occurrence"])
        for code, view in fixture["positions"].items()
        for a in view["anchors"]
        if a["claim"] == "in_force" and a["text"] == SENTENCE
    }
    assert marks == {("1012.00", 4, 0), ("6203.56", 4, 1)}
    views = {e["occurrence"]: e["view"] for e in fixture["pages"]}
    assert (views[0]["found"], views[1]["found"], views[2]["found"]) == (True, True, False)
    assert views[2]["boxes"] == []
    lines = {o: min(round(b["y0"] * v["height"], 1) for b in v["boxes"]) for o, v in views.items() if v["boxes"]}
    assert lines == {0: 64.4, 1: 307.5}
    # the console's own query: mode, the words, the occurrence the brief counted
    assert ("sources", 1, "text", [SENTENCE]) in [
        (p.split("/")[0], q["occurrence"], q["mode"], q["find"])
        for p, q in asked
        if q and "occurrence" in q
    ]
    assert {v["comparison_key"] for v in fixture["positions"].values()} == {_key()}


def test_a_counted_occurrence_the_api_does_not_mark_is_refused() -> None:
    fixture = _occurrence()
    get, _ = _api(fixture, o1={**fixture["pages"][1]["view"], "found": False, "boxes": []})
    try:
        bcf.occurrence_pages(get, _key())
    except bcf.FixtureError as exc:
        assert "6203.56: page 4 does not mark its quote" in str(exc)
    else:
        raise AssertionError("not refused")


def test_an_occurrence_beyond_the_page_that_the_api_finds_is_refused() -> None:
    fixture = _occurrence()
    get, _ = _api(fixture, o2=fixture["pages"][1]["view"])
    try:
        bcf.occurrence_pages(get, _key())
    except bcf.FixtureError as exc:
        assert "page 4 holds occurrence 2" in str(exc)
    else:
        raise AssertionError("not refused")


# --- demo: the offline gate's runs and pages (Z2 of the review of 352d7ce) -----------------------


def _demo() -> dict:
    return json.loads(bcf.DEMO.read_text(encoding="utf-8"))


def _demo_api(fixture: dict, unmarked: str | None = None):
    """An Analyst API that answers the demo fixture's own views; the view of the passage
    ``unmarked`` finds nothing."""
    own = fixture["_generated"]["api"]["comparison_key"]

    def get(path: str, params: dict | None = None) -> dict:
        if path == "health":
            return {k: fixture["_generated"]["api"][k] for k in ("api_version", "manifest_sha256")}
        if path == "comparisons":
            return [{"comparison_key": own, "from_edition": "2026-01-01",
                     "to_edition": "2026-07-01", "current": True}]  # fmt: skip
        parts = path.split("/")
        if parts[0] == "comparisons":
            return {**fixture["positions"][parts[3]], "comparison_key": own}
        sha, page = parts[1], int(parts[3])
        for entry in fixture["pages"]:
            if (entry["sha256"], entry["page"], entry["mode"], entry["find"]) == (
                sha, page, params["mode"], params["find"],
            ):  # fmt: skip
                if unmarked is not None and entry["find"] == [unmarked]:
                    return {**entry["view"], "found": False, "boxes": []}
                return entry["view"]
        raise AssertionError(f"not recorded: {path} {params}")

    return get


def _records(fixture: dict) -> list:
    """The API run records the fixture was made from, as its command names them (committed)."""
    return [bcf.ROOT / name for name in re.findall(r"--record (\S+)", fixture["_generated"]["command"])]


def test_the_committed_demo_fixture_is_what_its_api_answered() -> None:
    fixture = _demo()
    records = _records(fixture)
    assert records and all(r.is_file() for r in records)  # the LIVE run of pair A, committed
    made = bcf.demo_fixture(
        _demo_api(fixture), lambda sha: True, records, bcf.API
    )
    assert bcf._same(made, fixture)
    # as the LIVE gate asked them: pair A and pair B
    assert set(fixture["runs"]) == {"run_2", "live_4700.00_1368.00", "live_1012.00_1745.00"}
    # the current brief of every position the runs ask about, also of those another fixture holds
    # in an earlier form (analyst-comparison.json: briefs of version 2)
    asked = {code for run in fixture["runs"].values() for code in run["positions"]}
    assert set(fixture["positions"]) == asked == {"4700.00", "1368.00", "1012.00", "1745.00"}
    for run in fixture["runs"].values():
        released = [s["index"] for s in run["record"]["statements"] if s["where"] == "claims" and s["released"]]
        assert released == [c["index"] for c in run["response"]["answer"]["claims"]]
        # every place a released statement opens has the API's own view, found and marked
        places = bcf._places(run["response"])
        assert len(places) == sum(len(c["anchors"]) + len(c["citations"]) for c in run["response"]["answer"]["claims"])
    # pair B's LIVE run released none of its statements; pair A's released some
    assert not fixture["runs"]["live_1012.00_1745.00"]["response"]["answer"]["claims"]
    assert fixture["runs"]["live_4700.00_1368.00"]["response"]["answer"]["claims"]
    # every place of a brief the console opens beside the answer (the amendment's row, the
    # commentary's sentences, the in-force sentence at the occurrence its brief counted) has the
    # API's own view of it
    for code, brief in fixture["positions"].items():
        shown = [a for a in brief["anchors"] if a["claim"] in bcf.BRIEF_CLAIMS]
        assert {a["claim"] for a in shown} == set(bcf.BRIEF_CLAIMS), code
        for a in shown:
            assert any(
                (e["sha256"], e["page"], e["mode"], e["find"], e["occurrence"])
                == (a["document_sha256"], a["page"], a["mode"], a["find"], a.get("occurrence"))
                for e in fixture["pages"]
            ), (code, a["claim"], a["page"])
    # every passage a statement of a LIVE run cites, released or withheld, has the API's view as a
    # citation opens it (its text, no occurrence): the mark the strict check compares (S)
    for path in records:
        raw = json.loads(path.read_text(encoding="utf-8"))
        cut = {p["passage_id"]: p for p in raw["passages"]}
        for claim in raw["answer"]["claims"]:
            for pid in claim["citations"]:
                p = cut[pid]
                assert any(
                    (e["sha256"], e["page"], e["mode"], e["find"], e["occurrence"])
                    == (p["document_sha256"], p["page"], "text", [p["text"]], None)
                    for e in fixture["pages"]
                ), (path.name, pid)
    assert all(e["view"]["found"] and e["view"]["boxes"] for e in fixture["pages"])
    generated = fixture["_generated"]
    assert generated["command"].endswith(
        "build_console_fixture.py demo --api " + bcf.API + "".join(
            " --record " + str(r.relative_to(bcf.ROOT)) for r in records
        )
    )


def test_a_citation_the_api_does_not_mark_refuses_the_demo_fixture() -> None:
    fixture = _demo()
    run = fixture["runs"]["run_2"]["response"]
    cited = run["answer"]["claims"][-1]["citations"][0]
    text = next(p["text"] for p in run["passages"] if p["passage_id"] == cited)
    try:
        bcf.demo_fixture(_demo_api(fixture, unmarked=text), lambda sha: True, [], bcf.API)
    except bcf.FixtureError as exc:
        assert f"{cited}: page" in str(exc) and "does not mark it" in str(exc)
    else:
        raise AssertionError("not refused")


def test_a_brief_place_the_api_does_not_mark_refuses_the_demo_fixture() -> None:
    fixture = _demo()
    records = _records(fixture)
    try:
        bcf.demo_fixture(_demo_api(fixture, unmarked=SENTENCE), lambda sha: True, records, bcf.API)
    except bcf.FixtureError as exc:
        assert "1012.00, in_force: page 4 does not mark it" in str(exc)
    else:
        raise AssertionError("not refused")


def test_a_document_the_api_does_not_serve_refuses_the_demo_fixture() -> None:
    fixture = _demo()
    try:
        bcf.demo_fixture(_demo_api(fixture), lambda sha: False, [], bcf.API)
    except bcf.FixtureError as exc:
        assert "the API does not serve" in str(exc)
    else:
        raise AssertionError("not refused")
