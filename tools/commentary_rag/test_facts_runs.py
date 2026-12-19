"""Offline tests over the live runs of issue #189: each reads back through the gate as it ran, the
decision rules count what the evidence page states, and the blind sheet gives nothing away."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import facts_runs as fr
import passage_replay
import product_evidence
from test_attribution import LOST
from test_true_reason import NEW_KEYS, as_it_ran, worded

RUNS = fr.runs()
ANSWERED = [r for r in RUNS if r["outcome"] == "answer"]
WORDINGS = json.loads((fr.EVIDENCE / "live/wordings.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("run", ANSWERED, ids=[r["run_id"][-8:] for r in ANSWERED])
def test_a_live_run_reads_back_as_it_ran(run):
    """Every field the record carries. The record of answer-gate/2 cannot have the gate's version of
    today, per claim the citations no longer shown (``dropped_citations``, issue #194) and the mode of
    the second check, which is «baseline»: none of these runs had one (#184). The code's confirmation
    has another version too (#204): its rules of today decide all of these statements as it did. What
    the attribution takes away since (#192) is ``LOST``; nothing else of those rows moved. Since #207
    and #211 each reason is worded anew and one cause has a new name (``as_it_ran``); each row says
    besides the kind of its check, the basis of its reason and, of an attribution, its rule."""
    gated = fr.replayed(run)
    ran, now = run["gate"], gated.protocol["gate"]

    assert gated.protocol["second_check"] == {"mode": "baseline"}

    assert ran["versions"] == {
        "gate": "answer-gate/2",
        "brief_confirmation": "brief-confirmation/3",
        "number_guard": "number-guard/5",
    }
    raised = {"gate": "answer-gate/7", "brief_confirmation": "brief-confirmation/4"}
    assert now["versions"] == {**ran["versions"], **raised}
    rows = list(zip(ran["statements"], now["statements"], strict=True))
    lost = {n: cause for (run_id, n), cause in LOST.items() if run_id == run["run_id"]}
    assert {n: r["cause"] for n, (_, r) in enumerate(rows) if "attribution" in r} == lost
    was = {"mark": "confirmed", "released": True, "confirmed_by": "judges", "cause": None, "reason": None}
    before = [{**new, **was} if n in lost else new for n, (_, new) in enumerate(rows)]
    assert all(
        as_it_ran(old, b) if n not in lost else {k: b[k] for k in old} == old
        for n, (b, (old, _)) in enumerate(zip(before, rows, strict=True))
    )
    assert all(worded(new) for _, new in rows)
    assert all(
        new.keys() - old.keys() - {"attribution", *NEW_KEYS}
        == ({"dropped_citations"} if old["where"] == "claims" else set())
        for old, new in rows
    )


def test_the_wording_these_runs_measured_is_recorded_with_the_rules_in_use():
    """The runs measured facts/2 12605dce2e53; the facts in use carry one sentence more since part G
    of the pair B ticket (test_answer_facts.py), their rules are still these."""
    assert fr.MEASURED == "facts/2 12605dce2e53"
    assert fr.MEASURED in WORDINGS
    assert WORDINGS[fr.MEASURED]["RULES"] == list(product_evidence.RULES)
    assert {r["facts_version"] for r in RUNS} == WORDINGS.keys() - {"_label"}


def test_no_released_statement_names_a_passage_for_a_number_it_does_not_print():
    assert [fr.foreign_numbers(run) for run in RUNS if fr.foreign_numbers(run)] == []


def test_the_wording_in_use_meets_every_rule_the_ticket_fixed_but_l3():
    """R1 to R4 on twelve runs of the demo question, L1 and L2 on the local route. L3 is missed:
    on two positions the local model cites a passage that does not exist, as it does on main."""
    counted, version = fr.rules(RUNS), fr.MEASURED
    claude, local = counted["claude, demo question"][version], counted["local"][version]

    assert (claude["runs"], local["runs"]) == (12, 4)
    assert claude["R1 of them without «Laboranalys»"] <= 2
    assert claude["R2 answers whose core sentence the code confirms"] >= 9
    assert claude["R3 statements withheld only for a source in the text"] <= 2
    released, of = claude["R4 released"]
    assert released / of >= 0.6
    assert 9 <= claude["R4 statements per answer"] <= 12.5
    assert claude["R4 invalid answers"] == 0
    assert local["L1 released statements on the step or the date, per demo run"] == [3, 3]
    assert local["L2 released with a number the named passage does not print"] == 0
    assert local["L3 not answered"] == ["ca-20261215T233834Z-1ca9e522"]
    main = json.loads((fr.EVIDENCE / "live/main-local.json").read_text(encoding="utf-8"))["runs"]
    invalid = [r for r in [*RUNS, *main] if r["outcome"] != "answer"]
    assert {(r["route"], *r["positions"], r["detail"]) for r in invalid} == {
        ("local", "4700.00", "1006.00", "citations_outside_supplied")
    }
    assert [r["run_id"][-8:] for r in invalid] == ["1ca9e522", "4c3813e4", "6f287729"]


def test_a_statement_on_the_change_gives_its_step_or_its_date_and_not_that_of_1368():
    """Read by hand from the local runs 783a302f (Aussage 1, 2, 7) and 66238444 (Aussage 5)."""
    dated = "Diese Änderung tritt per 1. Juli 2026 in Kraft."
    reason = "1368.00 wird erhöht, da die Auftragstaxe um 5 TP von 21.6 TP auf 16.6 TP reduziert wird."
    assert fr.on_the_change(fr.CORE, [])
    assert fr.on_the_change(reason, ["2026-07-01/p6/s2.5/5"])
    assert fr.on_the_change(dated, ["2026-07-01/p5/s2.4/3"])
    assert not fr.on_the_change(dated, ["2026-07-01/p7/s2.5/1"])  # the date of 1368.00


def _answer(*claims: tuple[str, str | None]) -> dict:
    """A run of the demo question with these claims, each released or held back for a cause."""
    return {
        "run_id": "invented",
        "route": "claude",
        "positions": ["4700.00"],
        "facts_version": "x",
        "outcome": "answer",
        "answer": {"claims": [{"text": text, "citations": []} for text, _ in claims]},
        "gate": {
            "statements": [
                {
                    "where": "claims",
                    "index": n,
                    "released": cause is None,
                    "mark": "unconfirmed" if cause else "confirmed",
                    "confirmed_by": None if cause else "brief" if text == fr.CORE else "judges",
                    "cause": cause,
                }
                for n, (text, cause) in enumerate(claims)
            ]
        },
    }


def test_the_rules_count_a_dropped_restriction_a_core_sentence_and_a_source_in_the_text():
    """Invented answers, so that each rule is seen to fail too."""
    kept = "Man einigte sich auf keine «fees for service» im Zusammenhang mit Laboranalysen."
    dropped = "Es wurde vereinbart, keine «fees for service» mehr zu bezahlen."
    source = "Laut Ausgabe 2026-07-01 sinkt der Tarif auf 16.6 TP."
    runs = [
        _answer((fr.CORE, None), (kept, None)),
        _answer((dropped, None), (source, "number_not_in_citation"), ("Es sind 7.", "says_nothing")),
    ]

    counted = fr.rules(runs)["claude, demo question"]["x"]

    assert counted["R1 answers that report the agreement"] == 2
    assert counted["R1 of them without «Laboranalys»"] == 1
    assert counted["R2 answers whose core sentence the code confirms"] == 1
    assert counted["R3 statements withheld only for a source in the text"] == 1
    assert counted["R4 released"] == [3, 5]
    assert counted["R4 statements per answer"] == 2.5


def test_the_blind_sheet_holds_released_statements_and_their_places_only():
    sheet = (fr.EVIDENCE / "blind-sheet.md").read_text(encoding="utf-8")

    assert sheet == fr.sheet(RUNS)
    assert not re.search(r"luna|astra|jev|bestätigt|Prüfmodell|\b0\.\d\d|judge", sheet, re.IGNORECASE)
    records = passage_replay.inputs()["after"]
    first = {}
    for run in [r for r in RUNS if r["facts_version"] == fr.MEASURED]:
        first.setdefault((run["route"], tuple(run["positions"])), run)
    assert len(first) == 6
    for run in first.values():
        for text, cited, row in fr.statements(run):
            assert (text in sheet) == row["released"]
            if row["released"]:
                assert all(f"`{p}` (S. {records[p]['page']}, Abschnitt" in sheet for p in cited)
