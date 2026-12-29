"""The line below a shown statement: where the cited section names the asked position (position_link.py).

The passages are the committed cut of the two commentaries of 2026 (passage_replay.inputs) and the positions' own
records are the recorded briefs of the 174 changed positions (evidence_changed.json), so nothing here needs an original.
"""

from __future__ import annotations

import ast
import copy
import inspect
import json
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import evidence_fixtures
import gate_replay
import passage_replay
import position_link
from test_analyst_api import api  # noqa: F401 - the shared API fixture
from test_analyst_gate_api import _ask
from test_answer_gate import Judge
from test_change_brief import env  # noqa: F401 - the shared repository fixture

RECORDS = passage_replay.inputs()["after"]
BRIEFS = evidence_fixtures.restored(json.loads(evidence_fixtures.CHANGED.read_text(encoding="utf-8")))["briefs"]
MEANING = evidence_fixtures.CHANGED_APPROVALS.parents[1] / "2026-12-26-reversed-meaning"
SAID = "Zur Quelle, nicht zur Aussage: "


def lines(citations: list[str], *codes: str, records: dict = RECORDS) -> list[dict]:
    """The lines for passages of July («p4/s2.4/1»; an ID with its edition stays) and these positions."""
    cited = [c if c.startswith("2026-") else f"2026-07-01/{c}" for c in citations]
    return position_link.links(cited, [BRIEFS[c]["item"] if c in BRIEFS else {"bag_code": c} for c in codes], records)


def texts(citations: list[str], *codes: str, records: dict = RECORDS) -> list[str]:
    found = [line["text"] for line in lines(citations, *codes, records=records)]
    assert all(text.startswith(SAID) for text in found)
    return [text.removeprefix(SAID) for text in found]


def with_text(pid: str, text: str) -> dict:
    """The commentary with one passage's text replaced."""
    return {**RECORDS, pid: {**RECORDS[pid], "text": text}}


# --- the eight kinds, word for word ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "cited", "code", "said"),
    [
        ("number", "p3/s2.2/1", "1012.00", "Abschnitt 2.2 (S. 3) nennt 1012.00 an der zitierten Stelle."),
        ("name", "p4/s2.4/1", "4700.00", "Abschnitt 2.4 (S. 4) nennt 4700.00 an der zitierten Stelle, mit dem Namen «Auftragstaxe»."),
        ("heading", "p4/s2.2/1", "1012.00", "Abschnitt 2.2 nennt 1012.00 im Titel, nicht an der zitierten Stelle (S. 4)."),
        ("footnote", "p4/s2.3/1", "6234.56", "Abschnitt 2.3 nennt 6234.56 in Fussnote 1 (S. 4), nicht an der zitierten Stelle (S. 4)."),
        ("section", "p4/s2.4/1", "1006.00", "Abschnitt 2.4 nennt 1006.00 an einer anderen Stelle (S. 5), nicht an der zitierten (S. 4)."),
        (
            "section", "p5/s2.4/3", "4700.00",
            "Abschnitt 2.4 nennt 4700.00 an einer anderen Stelle (S. 4, mit dem Namen «Auftragstaxe»), nicht an der zitierten (S. 5).",
        ),
        (
            "other_heading", "p7/s2.5/1", "4700.00",
            "Abschnitt 2.5 nennt 4700.00 an einer anderen Stelle (S. 6), nicht an der zitierten (S. 7). Der Titel nennt 1368.00, nicht 4700.00.",
        ),
        (
            "correction", "p8/s4.1/1", "6107.35",
            "Die zitierte Stelle in Abschnitt 4.1 (S. 8) nennt 6107.35 nicht, beschreibt aber die Korrektur von «11.11» zu «811.11», "
            "die in der Spalte «Limitationen» von 6107.35 steht.",
        ),
        ("none", "p7/s2.6/1", "4700.00", "In Abschnitt 2.6 (S. 7) findet der Code 4700.00 nicht."),
    ],
)  # fmt: skip
def test_each_kind_says_its_approved_words(kind, cited, code, said):
    assert lines([cited], code) == [
        {"positions": [code], "kind": kind, "passage_id": f"2026-07-01/{cited}", "text": SAID + said}
    ]


def test_every_line_begins_with_what_it_is_not_about():
    """Every position beside every passage: one line, one of the eight kinds, the same first words, no word of a confirmation."""
    kinds = set()
    for code in BRIEFS:
        for pid in (p for p in RECORDS if p.startswith("2026-07-01/")):
            (line,) = lines([pid], code)
            kinds.add(line["kind"])
            assert line["text"].startswith(SAID) and "#" not in line["text"]
            assert not re.search(r"bestätig|belegt|geprüft|stimmt|richtig|korrekt", line["text"])
    assert kinds == set(position_link.KINDS)


# --- what counts as the position ------------------------------------------------------------------------


@pytest.mark.parametrize("amount", ["zu 1012.00 TP", "zu 1012.00 Taxpunkten", "CHF 1012.00", "um 1012.00 %"])
def test_an_amount_in_the_form_of_a_position_is_not_the_position(amount):
    pid = "2026-07-01/p7/s2.6/1"
    assert texts([pid], "1012.00", records=with_text(pid, f"Der Betrag beläuft sich auf {amount} im Jahr."))[0].endswith(" nicht.")
    assert " nennt 1012.00 " in texts([pid], "1012.00", records=with_text(pid, "Das betrifft 1012.00 und 1013.00."))[0]


@pytest.mark.parametrize("longer", ["11012.00", "1012.001", "3.1012.00", "1'1012.00"])
def test_a_number_inside_a_longer_one_is_not_the_position(longer):
    pid = "2026-07-01/p7/s2.6/1"
    assert texts([pid], "1012.00", records=with_text(pid, f"Die Nummer {longer} steht im Handbuch."))[0].endswith(" nicht.")


def test_a_number_right_behind_an_abbreviation_is_the_position():
    pid = "2026-07-01/p7/s2.6/1"
    assert " nennt 1012.00 " in texts([pid], "1012.00", records=with_text(pid, "Siehe Pos.1012.00."))[0]


def test_the_disease_a_position_is_called_after_is_not_the_position():
    """The workbook calls 6234.56 «Adrenogenitales Syndrom»; section 2.5 lists the disease the newborn screening looks for."""
    assert BRIEFS["6234.56"]["item"]["designation"].startswith("Adrenogenitales Syndrom")
    assert "Adrenogenitales Syndrom" in RECORDS["2026-07-01/p6/s2.5/1"]["text"]
    assert texts(["p6/s2.5/1"], "6234.56") == ["In Abschnitt 2.5 (S. 6) findet der Code 6234.56 nicht."]


def test_a_name_counts_only_where_the_same_commentary_ties_it_to_the_number():
    """January's commentary never says that the «Auftragstaxe» is 4700.00; July's does, of its own text."""
    january = "2026-01-01/p5/s3.2/1"
    assert texts([january], "4700.00", records=with_text(january, "Die Auftragstaxe bleibt.")) == [
        "In Abschnitt 3.2 (S. 5) findet der Code 4700.00 nicht."
    ]


def test_the_section_is_the_section_of_that_edition():
    """Section 2.2 of January is about 1619.00, section 2.2 of July about seven others."""
    assert texts(["2026-01-01/p3/s2.2/1"], "1619.00") == ["Abschnitt 2.2 (S. 3) nennt 1619.00 an der zitierten Stelle."]
    assert texts(["p3/s2.2/1"], "1619.00") == ["In Abschnitt 2.2 (S. 3) findet der Code 1619.00 nicht."]
    assert texts(["2026-01-01/p3/s2.2/1"], "1012.00") == ["In Abschnitt 2.2 (S. 3) findet der Code 1012.00 nicht."]


def test_the_correction_counts_only_for_a_position_whose_own_change_it_is():
    assert texts(["p8/s4.1/1"], "1012.00") == ["In Abschnitt 4.1 (S. 8) findet der Code 1012.00 nicht."]
    other = copy.deepcopy(BRIEFS["6107.35"]["item"])
    other["text_changes"][0]["to_text"] += " Neu gilt eine Altersgrenze."
    (line,) = position_link.links(["2026-07-01/p8/s4.1/1"], [other], RECORDS)
    assert line["kind"] == "none"


# --- several passages, several positions -----------------------------------------------------------------


def test_of_several_cited_passages_the_nearest_link_counts():
    near = ["Abschnitt 2.4 (S. 4) nennt 4700.00 an der zitierten Stelle, mit dem Namen «Auftragstaxe»."]
    assert texts(["p5/s2.4/3", "p4/s2.4/1"], "4700.00") == near == texts(["p4/s2.4/1", "p5/s2.4/3"], "4700.00")
    # the number goes before the name, whichever is cited first
    assert texts(["p4/s2.4/1", "p6/s2.5/5"], "4700.00") == ["Abschnitt 2.5 (S. 6) nennt 4700.00 an der zitierten Stelle."]
    # and a footnote that lists the position before a correction that does not name it
    assert [line["kind"] for line in lines(["p8/s4.1/1", "p4/s2.3/1"], "6206.56")] == ["footnote"]


def test_a_cited_section_that_names_no_asked_position_gets_its_own_line():
    assert texts(["p7/s2.6/1", "p4/s2.4/1"], "4700.00") == [
        "Abschnitt 2.4 (S. 4) nennt 4700.00 an der zitierten Stelle, mit dem Namen «Auftragstaxe».",
        "In Abschnitt 2.6 (S. 7) findet der Code 4700.00 nicht.",
    ]
    # one line for a section, however many of its passages are cited
    assert len(lines(["p7/s3.1/1", "p7/s3.1/2", "p8/s3.1/1"], "4700.00")) == 1


def test_of_a_pair_one_position_is_found_and_the_other_is_not():
    assert texts(["p3/s2.2/1"], "1012.00", "4700.00") == [
        "Abschnitt 2.2 (S. 3) nennt 1012.00 an der zitierten Stelle.",
        "In Abschnitt 2.2 (S. 3) findet der Code 4700.00 nicht.",
    ]


def test_the_line_of_a_silent_section_names_every_asked_position_it_does_not_hold():
    """1779.00 stands in neither section, 1006.00 in one: the silent section is said to hold neither, the other not to hold 1779.00."""
    assert texts(["p7/s2.6/1", "p5/s2.4/1"], "1006.00", "1779.00") == [
        "Abschnitt 2.4 (S. 5) nennt 1006.00 an der zitierten Stelle.",
        "In Abschnitt 2.4 (S. 5) findet der Code 1779.00 nicht.",
        "In Abschnitt 2.6 (S. 7) findet der Code 1006.00 und 1779.00 nicht.",
    ]


def test_positions_with_the_same_link_share_one_line():
    assert texts(["p3/s2.2/1"], "1012.00", "1745.00") == ["Abschnitt 2.2 (S. 3) nennt 1012.00 und 1745.00 an der zitierten Stelle."]
    assert texts(["p7/s2.6/1"], "1012.00", "1013.00", "1745.00") == [
        "In Abschnitt 2.6 (S. 7) findet der Code 1012.00, 1013.00 und 1745.00 nicht."
    ]
    assert lines(["p7/s2.6/1"], "1012.00", "1745.00")[0]["positions"] == ["1012.00", "1745.00"]


def test_a_statement_without_a_passage_gets_no_line():
    assert lines([], "4700.00") == []
    asked = [BRIEFS["4700.00"]["item"]]
    claims = [
        {"index": 0, "text": "Ohne Stelle.", "citations": []},
        {"index": 3, "text": "Mit Stelle.", "citations": ["2026-07-01/p4/s2.4/1"]},
    ]
    assert [row["index"] for row in position_link.of_answer({"claims": claims}, asked, RECORDS)] == [3]
    assert position_link.of_answer(None, asked, RECORDS) == []


# --- the line says nothing of the statement ----------------------------------------------------------------


def test_no_reading_takes_the_statements_text():
    for reading in (position_link.links, position_link.link):
        assert not {"text", "claim", "statement", "answer"} & set(inspect.signature(reading).parameters)


def test_a_false_statement_gets_exactly_the_line_of_the_true_one_it_was_made_from():
    """The 40 false statements of the measurement of reversed meanings: the same passages, the opposite words, the same lines."""
    rows = json.loads((MEANING / "cases.json").read_text(encoding="utf-8"))["rows"]
    true = {row["from"]: row for row in rows if row["group"] == "control"}
    false = [row for row in rows if row["group"] != "control"]
    assert (len(false), len(true)) == (40, 32)
    linked = 0
    for row in false:
        original = true[row["from"]]
        assert row["text"] != original["text"] and row["citations"] == original["citations"]
        asked = [BRIEFS[p]["item"] for p in row["positions"]]
        ours, theirs = (
            position_link.of_answer({"claims": [{"index": 0, "text": r["text"], "citations": r["citations"]}]}, asked, RECORDS)
            for r in (row, original)
        )
        assert ours == theirs != []
        linked += any(line["kind"] != "none" for line in ours[0]["lines"])
    assert linked == 39  # so a line that names a link confirms nothing


def test_the_gate_and_the_judges_do_not_know_the_line():
    folder = Path(__file__).resolve().parent
    for name in ("answer_gate", "attribution", "brief_confirmation", "claim_verifier", "evidence_answer", "number_guard", "product_evidence",
                 "second_check", "stored_runs"):  # fmt: skip
        tree = ast.parse((folder / f"{name}.py").read_text(encoding="utf-8"))
        assert "position_link" not in {a.name for n in ast.walk(tree) if isinstance(n, ast.Import | ast.ImportFrom) for a in n.names}


def test_the_reading_changes_nothing_it_is_given():
    gated = passage_replay.console_run()["answer"]
    asked = [gate_replay.inputs()["positions"]["4700.00"]["item"]]
    before = copy.deepcopy((gated, asked, RECORDS))
    assert position_link.of_answer(gated, asked, RECORDS)
    assert (gated, asked, RECORDS) == before


# --- the response -----------------------------------------------------------------------------------------


def test_a_fresh_run_carries_the_lines_of_what_the_gate_released_and_nothing_else_changes(api, monkeypatch, tmp_path):  # noqa: F811
    """One question asked twice, with the reading and with a stand-in that reads nothing: the answer, its checks and the
    protocol on disk are the same."""

    def asked(read) -> tuple[dict, dict]:
        with monkeypatch.context() as patched:
            patched.setattr(position_link, "of_answer", read)
            run, _ = _ask(api, patched, [Judge("luna"), Judge("astra")])
        return run, json.loads((tmp_path / "runs" / f"{run['run_id']}.json").read_text("utf-8"))

    (run, record), (without, kept) = asked(position_link.of_answer), asked(lambda *_: [])
    # statement 2 is shown beside the amendment and cites no passage any more: no line
    assert [(c["index"], bool(c["citations"])) for c in run["answer"]["claims"]] == [(1, False), (2, True), (4, True)]
    assert [row["index"] for row in run["position_links"]] == [2, 4] and without["position_links"] == []
    assert record["position_links"] == run["position_links"]
    assert record["shown"] == {"answer": run["answer"], "verification": run["verification"]}
    # what differs between two runs of the same question: its ID, its clock and the lines
    assert {k for k in run if run[k] != without[k]} <= {"run_id", "created_at", "elapsed_ms", "verification", "position_links"}
    for body in (run, without, record, kept, record["shown"], kept["shown"]):
        body["verification"]["source_check"].pop("latency_s")
    protocol = ("answer", "status", "verification", "gate", "second_check", "shown")
    assert {k: record[k] for k in protocol} == {k: kept[k] for k in protocol}
    assert run["verification"] == without["verification"]


def test_the_lines_of_a_fresh_run_are_read_over_the_whole_commentary(api, monkeypatch):  # noqa: F811
    seen = {}
    read = position_link.of_answer

    def kept(answer, positions, records):
        seen.update(answer=answer, positions=[p["bag_code"] for p in positions], records=set(records))
        return read(answer, positions, records)

    monkeypatch.setattr(position_link, "of_answer", kept)
    run, _ = _ask(api, monkeypatch, [Judge("luna"), Judge("astra")])
    supplied = {p["passage_id"] for p in run["passages"]}
    assert seen["positions"] == ["4700.00", "1368.00"] and seen["answer"] == run["answer"]
    assert supplied < seen["records"]  # more than the run was given


def test_a_stored_run_is_not_given_the_field():
    assert "position_links" not in analyst_api.AgentRunResponse.model_fields
    assert "position_links" in analyst_api.FreshAgentRun.model_fields


def test_the_main_page_s_test_run_carries_the_service_s_own_lines():
    """The console's scripted run is made from the stored run V02, which has no lines: these are the ones the service gives
    for the passages V02 cites (written by WRITE_SOURCE_LINES=1)."""
    fixtures = gate_replay.CONSOLE.parent
    claims = json.loads((fixtures / "stored-runs/V02.json").read_text(encoding="utf-8"))["served"]["run"]["answer"]["claims"]
    found = {" ".join(c["citations"]): lines(c["citations"], "4700.00", "1368.00") for c in claims if c["citations"]}
    file = fixtures / "analyst-source-lines.json"
    if os.environ.get("WRITE_SOURCE_LINES") == "1":
        said = "Written by tools/commentary_rag/test_position_link.py with WRITE_SOURCE_LINES=1: position_link.links for the passages each statement of the stored run V02 cites, no model."
        file.write_text(json.dumps({"_provenance": said, "lines": found}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    assert json.loads(file.read_text(encoding="utf-8"))["lines"] == found
    assert len(found) >= 6 and {line["kind"] for own in found.values() for line in own} >= {"number", "name", "none", "other_heading"}


def test_only_the_replay_over_the_whole_commentary_shows_lines():
    fixture = json.loads(gate_replay.CONSOLE.read_text(encoding="utf-8"))
    assert [name for name, run in fixture.items() if isinstance(run, dict) and "position_links" in run] == ["passages"]
    asked = [gate_replay.inputs()["positions"]["4700.00"]["item"]]
    assert fixture["passages"]["position_links"] == position_link.of_answer(fixture["passages"]["answer"], asked, RECORDS)
    # over a part of section 2.5, the line would say that the position is not there
    pid = "2026-07-01/p7/s2.5/1"
    assert [line["kind"] for line in lines([pid], "4700.00")] == ["other_heading"]
    assert [line["kind"] for line in lines([pid], "4700.00", records={pid: RECORDS[pid]})] == ["none"]
