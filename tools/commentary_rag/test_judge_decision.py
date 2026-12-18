"""Offline tests of the evaluation page (#184): its committed figures are the code's, and the traps
of the reading (nothing to count is not a rule that is met, the two routes and the causes apart)."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import judge_decision as jd
import judge_eval as je
import judge_runs as jr


@pytest.fixture(scope="module")
def made() -> dict:
    """The whole report, computed from the tables, the raw logs and the labels."""
    return jd.report()


def test_the_committed_report_and_blocks_are_what_the_stored_files_say(made):
    stored = jd.report_file(jd.MEASURED)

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
        assert counted == {"claude": [5, 7, 5, 2, 2], "local": [15, 21, 19, 6, 3]}, variant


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


# --- the review of 352d7ce: F13 (the second judge's calls, two release columns) and F18 -------------------

# The product asks the second judge about every statement the judges of today's check release, before
# the attribution reads the answer (answer_gate.gate). sets.json of 18 December, enforced: V1b answered
# 96, 42, 72 and 30 times; the report of that day counted 87, 33, 72 and 21.
CALLS = {("s2", "claude"): 96, ("s2", "local"): 42, ("s3", "claude"): 72, ("s3", "local"): 30}
USD = {  # V1b per answer, mean and dearest, over those calls
    ("s2", "claude"): (0.4113, 0.4768),
    ("s2", "local"): (0.2068, 0.2358),
    ("s3", "claude"): (0.2312, 0.3277),
    ("s3", "local"): (0.1434, 0.2332),
}


def test_the_second_judge_is_counted_for_every_call_the_product_makes(made):
    of = {(n, r): cell for n, routes in made["added"]["V1b"].items() for r, cell in routes.items()}

    assert {k: cell["calls"] for k, cell in of.items()} == CALLS
    assert {k: (cell["answered"], cell["failed"], cell["not_recorded"]) for k, cell in of.items()} == {
        k: (n, 0, 0) for k, n in CALLS.items()
    }
    assert {k: (c["per_answer"]["usd_mean"], c["per_answer"]["usd_max"]) for k, c in of.items()} == USD


def test_the_calls_today_s_gate_does_not_show_are_withheld_by_the_attribution_or_by_the_judge(made):
    split = {"baseline": Counter(), "enforced": Counter()}
    for routes in made["added"]["V1b"].values():
        for cell in routes.values():
            for mode, causes in cell["not_shown_today"].items():
                split[mode].update(causes)

    assert split == {
        "baseline": {"unclear_reason": 15, "foreign_reason": 9, "foreign_section": 3},
        "enforced": {"judge_partly": 9, "unclear_reason": 6, "foreign_reason": 9, "foreign_section": 3},
    }


def test_a_call_that_failed_counts_and_a_call_the_log_does_not_hold_does_not(monkeypatch):
    m = jd.measured("s2")
    (first, second) = sorted(k for k in m.entries if k[:2] == ("V1b", 2))[:2]
    entry, verdict = m.entries[first]
    monkeypatch.setitem(m.entries, first, (entry | {"answer": None, "error": "timeout"}, verdict))
    monkeypatch.delitem(m.entries, second)

    cells = [jd.added("s2", "V1b", route) for route in ("claude", "local")]

    assert sum(c["failed"] for c in cells) >= 1 and sum(c["not_recorded"] for c in cells) >= 1
    assert sum(c["calls"] + c["not_recorded"] for c in cells) == 96 + 42
    assert sum(c["answered"] + c["failed"] for c in cells) == sum(c["calls"] for c in cells)


def test_the_historical_gate_and_today_s_replay_are_two_columns(made):
    local = made["false_releases_s3"]["V0"]["local"]

    # the gate of the runs (answer-gate/2) released six of them; today's gate, replayed, three
    assert local["reachable_released_recorded"]["rows"] == ["r009", "r020", "r028", "r037", "r047", "r054"]
    assert local["reachable_released_today"]["rows"] == ["r009", "r020", "r037"]
    text = jd.beyond_text(made)
    assert "the historical gate released (recorded)" in text
    assert "today's gate releases (replayed, pass 1)" in text


def test_the_decision_report_refuses_tables_that_leave_a_variant_out(tmp_path, monkeypatch):
    monkeypatch.setattr(jd, "DERIVED", jd.DERIVED)  # main sets it to its folder
    for name in ("s1", *jd.SHEETS):
        made = je.tables_in(jd.DERIVED, name)
        if name == "s2":
            made["not_complete"] = ["V2a"]
        target = je.tables_file(tmp_path, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(made), encoding="utf-8")

    with pytest.raises(SystemExit, match="V2a"):
        jd.main(["--write", str(tmp_path)])

    assert not jd.report_file(tmp_path).exists()


@pytest.mark.parametrize(
    ("log", "left_out", "says"),
    [
        ("s2", lambda e: (e["variant"], e["pass"], e["statement"]) == ("V1b", 2, "r002"), "V1b"),
        ("v0-s2", lambda e: e["pass"] == 3, "missing in pass 3"),
    ],
)
def test_the_decision_report_refuses_raw_logs_that_leave_a_call_out_beside_complete_tables(
    log, left_out, says, tmp_path, monkeypatch
):
    monkeypatch.setattr(jd, "DERIVED", jd.DERIVED)  # main sets it to its folder
    for name in ("s1", *jd.SHEETS):
        target = je.tables_file(tmp_path, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(je.tables_in(jd.DERIVED, name)), encoding="utf-8")
    every = jr.entries
    monkeypatch.setattr(
        jr, "entries", lambda name: [e for e in every(name) if name != log or not left_out(e)]
    )

    with pytest.raises(SystemExit, match=says):
        jd.main(["--write", str(tmp_path)])

    assert not jd.report_file(tmp_path).exists()
