"""Offline tests of the evaluation page (#184): its committed figures are the code's, and the traps
of the reading (nothing to count is not a rule that is met, the two routes and the causes apart)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_replay
import judge_decision as jd


@pytest.fixture(scope="module")
def made() -> dict:
    """The whole report, computed from the tables, the raw logs and the labels."""
    return jd.report()


def test_the_committed_report_and_blocks_are_what_the_stored_files_say(made):
    stored = jd.report_file(gate_replay.MEASURED)

    assert json.loads(stored.read_text(encoding="utf-8")) == json.loads(json.dumps(made))
    assert stored.with_suffix(".md").read_text(encoding="utf-8") == jd.text(made)


def test_a_rule_over_no_statement_or_without_a_reading_is_never_passed():
    assert jd._ruling([True, True, True], 0) == jd.UNREAD
    assert jd._ruling([None, None, None], 11) == jd.UNREAD
    assert jd._ruling([True, False, True], 31) == jd.FAILED
    assert jd._ruling([True, True, True], 31) == jd.PASSED


def test_a_denominator_that_differs_between_the_passes_is_shown_for_each():
    """Today's live run put fewer statements to its judges than the two passes after it."""
    differ, same = [[0, 3], [0, 5], [0, 5]], [[3, 31], [3, 31], [1, 31]]
    assert jd._cell({"withheld": differ, "ruling": jd.UNREAD}) == (
        f"0 of 3 / 0 of 5 / 0 of 5: {jd.UNREAD}"
    )
    assert jd._cell({"withheld": same, "ruling": jd.PASSED}) == f"3 / 3 / 1 of 31: {jd.PASSED}"


def test_a_statement_without_a_citation_has_no_own_decision_of_today_s_check_either(made):
    """measurement-plan.md, "Decisions and readings"; on S3 the live run asked two fewer."""
    counted = {
        (name, route): [(c["k"], c["n"]) for c in of["false_releases"]]
        for name, routes in made["v0_cited"].items()
        for route, of in routes.items()
    }
    assert counted == {
        ("s2", "claude"): [(3, 3)] * 3,
        ("s2", "local"): [(0, 0)] * 3,
        ("s3", "claude"): [(2, 5), (2, 7), (2, 7)],
        ("s3", "local"): [(6, 17), (7, 21), (7, 21)],
    }
    assert "| S2 | Local | V0 | 0 of 0 |" in jd.statements_text(made)


def test_only_one_variant_fails_no_rule_and_nothing_is_passed_on_the_local_route(made):
    of = made["conclusion"]
    assert [v for v in of if not of[v]["claude"]["failed"]] == ["V1b"]
    assert of["V1b"]["claude"] == {"failed": [], "not_readable": []}
    assert of["V1b"]["local"] == {"failed": [], "not_readable": ["4 s2", "5 s2", "5 s3"]}


def test_the_denominators_beyond_the_rules_are_kept_apart(made):
    for variant, routes in made["false_releases_s3"].items():
        counted = {r: [of[k]["n"] for k in of] for r, of in routes.items()}
        assert counted == {"claude": [5, 7, 5, 2], "local": [15, 21, 19, 3]}, variant


def test_the_pair_starts_from_what_today_shows_and_each_statement_has_one_outcome(made):
    kinds = ("semantic", "evidence", "technical", "confirmed", "not_asked")
    for variant, sheets in made["pair"].items():
        for name, routes in sheets.items():
            for route, of in routes.items():
                for rows in of.values():
                    for n, shown in enumerate(rows["shown_today"]["passes"]):
                        parts = [i for k in kinds for i in rows[k]["passes"][n]]
                        assert sorted(parts) == shown, (variant, name, route, n)
    start = {
        r: [len(of[k]["shown_today"]["every"]) for k in ("supported", "insufficient")]
        for r, of in made["pair"]["V1b"]["s2"].items()
    }
    # 31 on the Claude route until #192: r017, r025 and r040 have no other place (the local statements
    # of run 783a302f stand a second time, in an answer on 1368.00)
    assert start == {"claude": [28, 4], "local": [11, 1]}


def test_code_confirmed_and_uncited_rows_are_never_asked(made):
    for variant, sheets in made["pair"].items():
        for route in ("claude", "local"):
            asked = sheets["s3"][route]["insufficient"]
            assert asked["not_asked"]["every"] == ["r032", "r051"], variant
        assert sheets["s2"]["claude"]["insufficient"]["not_asked"]["every"] == ["r021"]
        assert sheets["s2"]["local"]["insufficient"]["not_asked"]["every"] == ["r042"]


def test_every_row_of_the_filled_sheets_has_a_note_or_an_empty_one():
    assert len(jd.reasons("s2")) == 45 and len(jd.reasons("s3")) == 60
