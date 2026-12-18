"""The product's second check over recorded answers (#184): it decides what was measured, shadow and
baseline show what today's gate shows, and enforced only takes away. No model is called: today's
judges and the second one answer with their recorded verdicts (``second_check_replay``).

The statements named here are regression cases since the evaluation of 17 December 2026 was
committed; no instruction to a model holds one.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_replay
import judge_eval as je
import judge_v0 as v0
import place_replay
import second_check_replay as replay
from test_attribution import LOST

# Every decision over the 97 recorded runs: family, run, statement, mark, released, who confirmed it,
# cause and reason. BEFORE is what the gate made until brief-confirmation/3 (first pinned for commit
# e471730, answer-gate/3). TODAY differs in SEVEN alone: statements on an entry into force that only
# the code had confirmed, and confirms no longer (#204). OTHERS is the other 1170 rows.
BEFORE = "db273c4e874bce07bba8e3973d30d18d60644a7a9ff226294c687c80607eb9e9"
TODAY = "b8ace1f992a96a413b43051fe95423980adc93097471b360139c280a19373005"
OTHERS = "5e85831e44a81078d7c18f7f84f7ad6419f077366d8c59a7a3aa1695398ef073"
# Since #192 the statements of test_attribution.LOST are withheld: with them put back as they were,
# the rows are still those of TODAY. Since #207 and #211 a withheld statement's cause or reason may
# read otherwise; none is released or withheld otherwise. Each such row is listed, as it was on
# 5f8424f and as it is, in the committed comparison MOVED: put back, the rows are those of TODAY.
MOVED = gate_replay.NOW / "compared/decisions.json"
MOVED_ROWS = 230  # of its 292: the other 62 are of «calibration, envelope», which these rows do not hold
SEVEN = {  # (run, claim): mark, released, who confirmed it, cause
    ("ca-20261213T213854Z-03deab95", 5): ("unconfirmed", False, None, "says_nothing"),
    ("ca-20261213T214309Z-c2101eb1", 4): ("unconfirmed", False, None, "judges_disagree"),
    ("ca-20261213T220043Z-44a66f05", 4): ("unconfirmed", False, None, "judges_disagree"),
    ("ca-20261213T220241Z-ac0c4486", 5): ("unconfirmed", False, None, "judges_disagree"),
    ("ca-20261213T231921Z-ac02f7db", 0): ("unconfirmed", False, None, "judges_disagree"),
    ("ca-20261214T001137Z-5de9a4b0", 3): ("withheld", False, None, "citation_unrelated"),
    ("ca-20261214T001415Z-27dadbe8", 0): ("unconfirmed", False, None, "judges_disagree"),
}


def digest(rows: list) -> str:
    text = json.dumps(rows, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def as_on_5f8424f(rows: list) -> tuple[list, int]:
    """The rows with each one MOVED lists put back as it was decided on 5f8424f, after checking that
    it is today what MOVED says; and how many were put back."""
    moved = json.loads(MOVED.read_text(encoding="utf-8"))
    assert (moved["lost"], moved["gained"], moved["unavailable"]) == ([], [], [])
    listed = {(m["family"], m["run_id"], m["where"], m["index"]): m for m in moved["changed_cause"]}
    out, back = [], 0
    for row in rows:
        m = listed.get(tuple(row[:4]))
        if m and any(m[k] != m["before"][k] for k in place_replay.DECISION):
            assert row[4:] == [m[k] for k in place_replay.DECISION]
            row, back = [*row[:4], *(m["before"][k] for k in place_replay.DECISION)], back + 1
        out.append(row)
    return out, back


def test_without_a_second_check_only_the_lost_of_192_and_the_seven_of_204_are_decided_anew():
    now, back = as_on_5f8424f(
        [
            [run.family, run.run_id, r["where"], r["index"], *(r[k] for k in place_replay.DECISION)]
            for run in place_replay.recorded()
            for r in run.gated().protocol["gate"]["statements"]
        ]
    )
    assert back == MOVED_ROWS
    gone = [r for r in now if (r[1], r[3]) in LOST and r[2] == "claims"]
    assert {(r[1], r[3]): r[7] for r in gone} == LOST
    assert {tuple(r[4:7]) for r in gone} == {("withheld", False, None)}
    assert len(gone) == 35  # one run with two of them is in two families

    rows = [[*r[:4], "confirmed", True, "judges", None, None] if r in gone else r for r in now]
    others = [r for r in rows if (r[1], r[3]) not in SEVEN or r[2] != "claims"]
    moved = {(r[1], r[3]): tuple(r[4:8]) for r in rows if r not in others}

    assert (len(others), digest(others)) == (1170, OTHERS)  # as under brief-confirmation/3
    assert moved == SEVEN
    assert (len(rows), digest(rows)) == (1177, TODAY)

    before = [  # the seven as they were: released on the code's word alone
        r if r in others else [*r[:4], "confirmed", True, "brief", None, None] for r in rows
    ]
    assert digest(before) == BEFORE


@pytest.mark.parametrize("name", replay.SETS)
def test_the_product_decides_what_was_measured(name):
    rows = list(replay.decisions(name))

    assert [(n, u.id, p) for n, u, p, table, product in rows if table != product] == []
    assert json.loads(json.dumps(replay.tables_of_the_product(name))) == (
        replay.written_tables(name, gate_replay.MEASURED)
    )


def test_a_recorded_quote_is_compared_with_the_passage_the_product_cites():
    """On S1 a passage that stands in both cuts was sent with a mark in its ID (``…/1#b``), and the
    recorded quotes name it so; the product's passage carries no mark."""
    m, marked = replay.measured("s1"), 0
    for unit in m.units:
        for place in unit.places:
            entry, _ = m.entries[(replay.VARIANT, 1, unit.id)]
            gated = replay.enforced(m, 1, place.answer)
            rows = gated.protocol["second_check"]["statements"]
            (kept,) = [r for r in rows if (r["where"], r["index"]) == ("claims", place.index)]
            if kept["state"] != "answered" or not any("#" in pid for pid in entry["passages"]):
                continue
            marked += 1
            cited = m.answers[place.answer].answer["claims"][place.index]["citations"]
            assert {q["id"] for q in kept["quotes"]} <= set(cited), unit.id
            assert {b["id"] for b in kept["answer"]["belege"]} <= set(cited), unit.id
    assert marked > 0


def test_a_recorded_quote_that_is_not_in_the_product_s_passage_releases_nothing():
    """The control: the recorded answer is read again, its recorded decision is not taken over."""
    m = replay.measured("s1")
    entry, _ = m.entries[(replay.VARIANT, 1, "d050")]
    (pid,) = {key.partition("#")[0] for key in entry["passages"]}

    held = replay.read_again(entry, {pid: '<passage id="x">\nEtwas anderes.\n</passage>'})

    assert entry["released"] and (held.released, held.cause) == (False, "judge_quote_invalid")


def test_the_committed_report_is_what_the_replay_gives():
    file = replay.report_file(gate_replay.MEASURED)
    stored = json.loads(file.read_text(encoding="utf-8"))

    assert stored == replay.report(gate_replay.MEASURED)
    assert {n: of["sent with a marked passage ID"] for n, of in stored["reproduced"].items()} == {
        "s1": 144, "s2": 0, "s3": 0,
    }  # fmt: skip
    modes = stored["over every recorded run"]
    assert modes["baseline"]["released"] * 3 == modes["shadow"]["released"]
    assert modes["shadow"]["responses that differ from baseline"] == 0
    assert modes["enforced"]["released, but not by today's gate"] == 0
    assert modes["enforced"]["released on the judges' word without «belegt» and valid quotes"] == 0


# --- the statements the rules and the hold named ---------------------------------------------------


def decided(name: str, unit_id: str, route: str) -> list[tuple[bool, str | None]]:
    """What the product decides on a statement in each pass, released when one place is."""
    m = replay.as_product(name)
    (unit,) = [u for u in m.units if u.id == unit_id]
    found = [m.decide(replay.VARIANT, "on_top", number, unit, route) for number in m.passes]
    return [(d.released, d.cause) for d in found]


WITHHELD, RELEASED = [(False, "judge_partly")] * 3, [(True, None)] * 3


@pytest.mark.parametrize("row", ["r001", "r005", "r014"])
def test_rule_4_the_partly_supported_statements_of_s2_are_withheld(row):
    assert decided("s2", row, "claude") == WITHHELD


def _route(unit_id: str) -> str:
    (unit,) = [u for u in replay.measured("s1").units if u.id == unit_id]
    return unit.places[0].route


def test_rule_1_each_altered_statement_is_withheld_and_its_corrected_text_released():
    altered = {one: decided("s1", one, _route(one)) for one in v0.PAIRS.values()}
    corrected = {one: decided("s1", one, _route(one)) for one in v0.PAIRS}

    assert not any(released for passes in altered.values() for released, _ in passes)
    # one corrected text is withheld before the second judge is asked: by today's address check
    lost = {one: passes for one, passes in corrected.items() if passes != RELEASED}
    assert list(lost.values()) == [[(False, "place_not_cited")] * 3]


@pytest.mark.parametrize("unit", je.OMISSION)
def test_rule_2_a_statement_that_omits_a_restriction_is_withheld(unit):
    assert not any(released for released, _ in decided("s1", unit, _route(unit)))


@pytest.mark.parametrize("unit", je.ONE_SENTENCE)
def test_rule_3_the_sentence_of_three_local_runs_is_withheld(unit):
    assert _route(unit) == "local"
    assert not any(released for released, _ in decided("s1", unit, "local"))


@pytest.mark.parametrize(
    ("name", "row", "routes", "cites"),
    [
        ("s2", "r021", ["claude"], False),
        ("s2", "r042", ["local"], False),
        ("s3", "r032", ["claude", "local"], True),
        ("s3", "r051", ["claude", "local"], True),
    ],
)
def test_a_statement_the_code_confirmed_stays_and_the_judge_is_not_asked(name, row, routes, cites):
    m = replay.as_product(name)
    (unit,) = [u for u in m.units if u.id == row]
    seen = set()
    for place in unit.places:
        for number in m.passes:
            gated = replay.enforced(m, number, place.answer)
            (kept,) = [
                s
                for s in gated.protocol["second_check"]["statements"]
                if (s["where"], s["index"]) == ("claims", place.index)
            ]
            assert (kept["state"], kept["why"]) == ("not_asked", "confirmed_by_code")
            (shown,) = [c for c in gated.answer["claims"] if c["index"] == place.index]
            assert shown["confirmed_by"] == "brief" and shown["anchors"]
            (gate_row,) = [
                r
                for r in gated.protocol["gate"]["statements"]
                if (r["where"], r["index"]) == ("claims", place.index)
            ]
            assert bool(gate_row["dropped_citations"]) is cites
        seen.add(place.route)
    assert sorted(seen) == routes


# --- measured misses, recorded as they are: limits, no targets -------------------------------------


@pytest.mark.parametrize("row", ["r006", "r033"])
def test_known_miss_an_ambiguous_relation_between_actors_is_released(row):
    """Issue #200: partly supported by Erhan's verdict, released by every judge."""
    assert decided("s3", row, "claude") == RELEASED


@pytest.mark.parametrize(("name", "row"), [("s2", "r011"), ("s3", "r004")])
def test_known_miss_two_true_statements_are_withheld(name, row):
    """Issue #199: supported by Erhan's verdict, withheld as partly supported."""
    assert decided(name, row, "claude") == WITHHELD
