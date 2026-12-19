"""Offline tests of the decision regression's view of what a reader sees: every export carries, per
statement, the visible answer of its mode (``shown``), and the comparison reports a changed visible
citation, anchor page or commentary link as a difference. An identity the replay does not know is
coverage, never equal. No model is called."""

from __future__ import annotations

import copy
import dataclasses
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import decision_export as de
import place_replay
import second_check_replay as scr

RUN = "ca-20261214T232220Z-a8be2e43"  # the Claude route's run of 14 December (family gate_replay)
WRONG = "2026-07-01/p4/s2.4/1"  # a passage claim 0 of RUN does not cite
BUCKETS = ("unavailable", "lost", "gained", "changed_cause")
AMENDMENT = "ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441"


def _enforced(number: int) -> tuple[place_replay.Recorded, answer_gate.Gated]:
    return next(
        (run, gated)
        for run, mode, n, gated in scr.over_every_run()
        if (run.family, run.run_id, mode, n) == ("gate_replay", RUN, "enforced", number)
    )


def _rows(run: place_replay.Recorded, gated: answer_gate.Gated) -> list[dict]:
    key = {"family": run.family, "run_id": run.run_id, "pass": 1}
    return list(de.rows(gated, de.asked_about(run), run.records, **key))


def _moved(answer: dict, only: int | None = None) -> dict:
    """The visible answer with every amendment row on page 11 and one more passage beside each
    shown statement (``only``: beside that one alone). The decisions stay as the gate made them."""
    moved = copy.deepcopy(answer)
    for claim in moved["claims"]:
        if only is None or claim["index"] == only:
            for anchor in claim["anchors"]:
                anchor["page"] = 11 if anchor["page"] != 11 else 12
            claim["citations"] = [*claim["citations"], WRONG]
    return moved


def test_what_a_reader_sees_is_read_from_the_visible_answer_not_from_the_generated_one():
    run, gated = _enforced(1)

    (first,) = [r for r in _rows(run, gated) if (r["where"], r["index"]) == ("claims", 0)]

    # the model cited two passages; beside the amendment's row on page 25 the gate shows the one
    # that prints the step (the edition the statement names counts as printed, F07) and drops the
    # other; its document is the one the run's full API record names (F17)
    assert first["citations"] == ["2026-07-01/p6/s2.5/5", "2026-07-01/p6/s2.5/4"]
    assert first["shown"]["released"] is True
    assert first["shown"]["citations"] == [
        {"passage_id": "2026-07-01/p6/s2.5/5", "edition": "2026-07-01", "document_sha256": JULY_COMMENTARY}
    ]
    assert [(link["edition"], link["page"]) for link in first["shown"]["links"]] == [("2026-07-01", 6)]
    assert first["shown"]["anchors"] == [
        {
            "position": "4700.00",
            "document_sha256": AMENDMENT,
            "edition": "2026-07-01",
            "page": 25,
            "mode": "row",
            "find": ["4700.00", "21.6", "16.6"],
        }
    ]


def test_a_moved_anchor_page_and_a_wrong_visible_passage_are_a_display_difference():
    run, gated = _enforced(1)
    before = _rows(run, gated)

    after = _rows(run, dataclasses.replace(gated, answer=_moved(gated.answer, only=0)))
    result = de.compared(before, after)

    (moved,) = result["changed_display"]
    assert (moved["where"], moved["index"]) == ("claims", 0)
    assert moved["before"]["shown"]["anchors"][0]["page"] == 25
    assert moved["shown"]["anchors"][0]["page"] == 11
    assert [c["passage_id"] for c in moved["shown"]["citations"]] == ["2026-07-01/p6/s2.5/5", WRONG]
    assert all(not result[k] for k in BUCKETS)


@pytest.fixture()
def one_run(monkeypatch):
    """Only RUN among the recorded families, and only the set S2: each path runs in seconds."""
    every = place_replay.recorded
    monkeypatch.setattr(place_replay, "recorded", lambda: [r for r in every() if r.run_id == RUN])
    monkeypatch.setattr(scr, "SETS", ("s2",))


@pytest.mark.parametrize("name", list(de.EXPORTS))
def test_a_changed_visible_answer_is_reported_in_every_export(name, one_run, monkeypatch):
    before = de.EXPORTS[name]()
    gate = answer_gate.gate

    def moved(*args, **kwargs) -> answer_gate.Gated:
        gated = gate(*args, **kwargs)
        return gated if gated.answer is None else dataclasses.replace(gated, answer=_moved(gated.answer))

    monkeypatch.setattr(answer_gate, "gate", moved)
    after = de.EXPORTS[name]()
    result = de.compared(before, after)

    released = {tuple(de.keyed([r])) for r in before if r["released"]}
    assert released
    assert {tuple(de.keyed([r])) for r in result["changed_display"]} == released
    assert all(not result[k] for k in BUCKETS)
    if name == "sets.json":
        assert {r["mode"] for r in result["changed_display"]} == {"baseline", "enforced"}


def test_an_unchanged_export_reports_no_display_difference_and_counts_what_it_cannot_know():
    rows = de.live_decisions()

    result = de.compared(rows, rows)

    cited = [r for r in rows if r["released"] and r["shown"]["citations"]]
    assert result["changed_display"] == []
    # no stored passage carries its document's hash: a shown citation is coverage, not equal
    assert result["display_unknown"]["statements"] == len(cited) > 0
    assert result["display_unknown"]["parts"] == {
        "citations.document_sha256": len(cited),
        "links.document_sha256": len(cited),
    }


def _shown(sha: str, page: int = 4) -> dict:
    return {
        "released": True,
        "text_sha256": "t",
        "citations": [{"passage_id": "p", "edition": "e", "document_sha256": sha}],
        "anchors": [],
        "links": [{"document_sha256": sha, "edition": "e", "page": page, "find_sha256": "f"}],
    }


def _row(shown) -> dict:
    row = {
        "family": "f", "run_id": "r", "where": "claims", "index": 0, "text": "t", "citations": ["p"],
        "positions": ["4700.00"], "mark": "confirmed", "released": True, "confirmed_by": "judges",
        "cause": None, "reason": None, "judged": True, "second": None,
    }  # fmt: skip
    return row if shown is None else row | {"shown": shown}


@pytest.mark.parametrize(
    ("was", "now", "outcome"),
    [
        (("a",), ("a",), "same"),
        (("a",), ("b",), "changed_display"),
        (("a",), ("a", 5), "changed_display"),
        (("?",), ("?",), "display_unknown"),
        (("?",), ("a",), "display_unknown"),
        (("a",), ("?",), "display_unknown"),
        (("?",), ("?", 5), "changed_display"),
        (None, ("a",), "display_unknown"),  # an export without the record: an older exporter
    ],
)
def test_an_unknown_identity_is_never_equal_and_a_known_difference_is_always_reported(
    was, now, outcome
):
    """«?» is the explicit unknown marker; a page that differs is a difference even beside it."""

    def made(given):
        if given is None:
            return None
        sha, *page = given
        return _shown(de.UNKNOWN if sha == "?" else sha, *page)

    result = de.compared([_row(made(was))], [_row(made(now))])

    found = {
        "changed_display": len(result["changed_display"]),
        "display_unknown": result["display_unknown"]["statements"],
    }
    expected = dict.fromkeys(found, 0) | ({outcome: 1} if outcome != "same" else {})
    assert found == expected


def test_a_decision_and_the_visible_answer_of_its_mode_must_agree():
    hidden = _shown("a") | {"released": False}

    with pytest.raises(ValueError, match="what the reader sees"):
        de.compared([_row(_shown("a"))], [_row(hidden)])


# --- the LIVE reference: the three runs of 18 December ------------------------------------------------


def test_the_live_runs_of_18_december_are_reproduced_claim_by_claim():
    found = de.reference()

    shown = [r for r in found if r["shown_recorded"]]
    assert [sum(r["run_id"] == run for r in shown) for run in dict.fromkeys(r["run_id"] for r in found)] == [1, 11, 4]
    assert all(r["equal"] for r in found)
    assert all(r["shown_replayed"] == r["shown_recorded"] for r in found)


# --------------------------------------------------------------------------- #
# F07 of the review of 352d7ce, as a test oracle over the recorded runs: the commentary citation of
# a code-confirmed statement that names its edition is shown beside its amendment page
# --------------------------------------------------------------------------- #

S25_5 = "2026-07-01/p6/s2.5/5"


def _beside_of(family: str, run: str) -> dict[int, tuple[list[str], list[tuple]]]:
    (found,) = [r for r in place_replay.recorded() if r.family == family and r.run_id.endswith(run)]
    return {
        c["index"]: (c["citations"], [(a["claim"], a["page"]) for a in c["anchors"]])
        for c in found.gated().answer["claims"]
    }


def test_the_statements_that_name_their_edition_show_their_commentary_citation():
    named = _beside_of("gate_replay", "a8be2e43")
    assert named[0] == ([S25_5], [("official_amendment", 25)])  # p6/s2.5/4 prints no step
    noted = _beside_of("calibration", "ac02f7db")
    assert noted[1] == ([S25_5], [("official_amendment", 25)])
    assert noted[2] == ([S25_5], [("official_amendment", 11)])


def test_a_statement_that_names_a_date_and_no_edition_is_unchanged():
    """12b6936e:0 says «Zum 1. Juli 2026»: a date the passage would have to print, as before."""
    assert _beside_of("calibration", "12b6936e")[0] == ([], [("official_amendment", 25)])


# --- the document of a citation, from the full API run record (F17 of the review of 352d7ce) ------

JULY_COMMENTARY = "fe1856df9f7d0023aac52e13dc61a0055a7105b4810f18cc8822366625af5105"


def test_a_citation_names_the_document_its_run_s_full_api_record_names():
    """The recorded response of a8be2e43 keeps each passage's document: the export reads it there,
    and a run whose record keeps no response stays unknown (never taken as equal)."""
    rows = {(r["family"], r["run_id"][-8:], r["where"], r["index"]): r for r in de.decisions()}
    shown = rows[("gate_replay", "a8be2e43", "claims", 0)]["shown"]
    assert shown["citations"] == [
        {"passage_id": S25_5, "edition": "2026-07-01", "document_sha256": JULY_COMMENTARY}
    ]
    assert [link["document_sha256"] for link in shown["links"]] == [JULY_COMMENTARY]
    unrecorded = [
        c["document_sha256"]
        for r in de.decisions()
        if r["family"] == "facts_runs" and r["released"]
        for c in r["shown"]["citations"]
    ]
    assert unrecorded and set(unrecorded) == {de.UNKNOWN}


def test_every_document_a_full_api_record_names_is_the_commentary_of_its_edition():
    """What the recorded responses name: the July commentary the manifest pins, for every passage."""
    named = de.api_documents()
    assert {"ca-20261214T232220Z-a8be2e43", "ca-20261215T150631Z-39b2b1c7"} <= set(named)
    assert {sha for run in named.values() for sha in run.values()} == {JULY_COMMENTARY}
