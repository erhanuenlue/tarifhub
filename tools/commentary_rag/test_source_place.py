"""Offline tests of issue #194 over the recorded runs: every statement the gate shows has a checked
source place, the two rows Erhan judged against «keine» name theirs, and no recorded decision moved.

The runs are committed records (``facts_runs``, ``passage_replay``, ``gate_replay``, ``judge_v0``)
read back with their own verdicts; no model is called. Of the new questions' runs only counts and run
IDs are used here: their sheet is judged and its labels are not imported yet.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import facts_runs as fr
import gate_replay
import judge_v2
import passage_replay
import place_replay
import product_evidence
from test_attribution import LOST
from test_true_reason import RENAMED, as_it_ran

DECIDED = ("mark", "released", "confirmed_by", "cause")
WORDED_ANEW = 210  # withheld before and after, with a reason of #207 (answer-gate/6)

RUNS = {r["run_id"]: r for r in fr.runs()}
ROW_3_2 = ("ca-20261215T233231Z-f1a3372b", 1, "Die Position 1006.00 sinkt von 47.7 TP auf 38.2 TP.", 4)
ROW_4_1 = ("ca-20261215T233703Z-783a302f", 0, "Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP.", 25)
ROWS = pytest.mark.parametrize("judged", [ROW_3_2, ROW_4_1], ids=["row 3.2", "row 4.1"])
AMENDMENT = "ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441"


def decided(gated, index: int) -> tuple[dict, dict | None]:
    """The gate's row of a claim, and the claim as it is shown (None when it is not)."""
    row = gated.protocol["gate"]["statements"][index]
    return row, next((c for c in gated.answer["claims"] if c["index"] == index), None)


# --- the two rows judged against «keine» ----------------------------------------------------------


@ROWS
def test_the_row_judged_against_no_place_is_released_on_its_amendment_row(judged):
    run_id, index, text, page = judged
    row, shown = decided(fr.replayed(RUNS[run_id]), index)

    assert RUNS[run_id]["answer"]["claims"][index] == {"text": text, "citations": []}
    assert (row["released"], row["confirmed_by"], shown["text"]) == (True, "brief", text)
    assert [(a["page"], a["document_sha256"], a["edition"]) for a in shown["anchors"]] == [
        (page, AMENDMENT, "2026-07-01")
    ]


@ROWS
@pytest.mark.parametrize("lost", ["the anchor", "document_sha256", "page"])
def test_without_its_amendment_place_the_row_is_not_shown(judged, lost, monkeypatch):
    """It falls to the judges' path, cites nothing there and is withheld."""
    run_id, index, *_ = judged
    data = copy.deepcopy(gate_replay.inputs())
    for held in data["positions"].values():
        official = [a for a in held["anchors"] if a["claim"] == "official_amendment"]
        if lost == "the anchor":
            held["anchors"] = [a for a in held["anchors"] if a not in official]
        else:
            for a in official:
                a[lost] = None
    monkeypatch.setattr(gate_replay, "inputs", lambda: data)

    row, shown = decided(fr.replayed(RUNS[run_id]), index)

    assert shown is None
    assert (row["released"], row["mark"], row["cause"]) == (False, "withheld", "uncited")


def test_the_passage_beside_1006_that_does_not_print_its_step_is_no_source():
    """Run 1687d9df: the judges did not object, the code confirmed, and the passage is another's."""
    run = RUNS["ca-20261215T231142Z-1687d9df"]
    row, shown = decided(fr.replayed(run), 1)

    assert run["answer"]["claims"][1]["citations"] == ["2026-07-01/p5/s2.4/1"]
    assert (shown["citations"], [a["page"] for a in shown["anchors"]]) == ([], [4])
    assert [(d["passage_id"], d["numbers"]) for d in row["dropped_citations"]] == [
        ("2026-07-01/p5/s2.4/1", ["47.7", "38.2"])
    ]


# --- the property over every recorded run ---------------------------------------------------------

RECORDED = list(place_replay.recorded())
GROUPS = re.compile(r"\d+(?:[.,]\d+)*")
EDITION = "2026-07-01", "1. Juli 2026"  # the one date a statement writes otherwise than a passage


def test_a_recorded_statement_that_cites_only_a_passage_the_run_was_not_given_has_no_place():
    """The code check holds this one back already, for a passage of another change."""
    run = copy.deepcopy(fr.runs()[4])
    other = "2026-07-01/p3/s1/1"
    assert other not in [*(pid for pid, _ in run["start"]), *run["found"]]
    run["answer"]["claims"][2]["citations"] = [other]

    row, shown = decided(fr.replayed(run), 2)

    assert shown is None
    assert (row["mark"], row["cause"]) == ("withheld", "no_checked_place")


def test_every_recorded_run_is_read():
    assert Counter(r.family for r in RECORDED) == {
        "gate_replay": 2,
        "calibration": 23,
        "passage_replay": 9 + 14,
        "facts_runs": 39,
        "new_questions": 10,
    }


@pytest.mark.parametrize("run", RECORDED, ids=lambda r: f"{r.family}-{r.run_id[-8:]}")
def test_every_shown_statement_has_a_checked_place_and_no_other(run):
    """Read here on its own: the digit groups of a statement against those of the passage's text."""
    for c in run.gated().answer["claims"]:
        if c["confirmed_by"] == "judges":
            assert c["citations"] and set(c["citations"]) <= set(run.supplied) & run.records.keys()
            continue
        assert c["anchors"] and c["confirmed_by"] == "brief"
        for a in c["anchors"]:
            assert a["claim"] == "official_amendment" and a["edition"] and a["page"]
            assert re.fullmatch(r"[0-9a-f]{64}", a["document_sha256"])
        for pid in c["citations"]:
            printed = set(GROUPS.findall(run.records[pid]["text"]))
            assert pid in run.supplied
            # F07: the edition a confirmed statement names («Ausgabe 2026-07-01») is printed by a
            # passage of that edition, read from its record
            text = c["text"].replace(f"Ausgabe {run.records[pid]['edition']}", "Ausgabe")
            assert set(GROUPS.findall(text.replace(*EDITION))) <= printed


def test_the_live_runs_of_15_december_are_read_as_they_ran():
    """One of them ran without a judge: it is read without one too. Since #192 two runs lose four
    statements of the judges' path (test_attribution.LOST)."""
    ran = json.loads((passage_replay.LIVE / "protocols.json").read_text(encoding="utf-8"))["runs"]
    read = {r.run_id: r for r in RECORDED if r.run_id in ran}
    assert len(read) == len(ran) == 7
    for run_id, run in read.items():
        again = run.gated().protocol
        assert again["verification"]["source_check"]["status"] == ran[run_id]["source_check"]["status"]
        now, then = (
            [{k: s[k] for k in place_replay.DECISION} | {"basis": s.get("basis")} for s in of["gate"]["statements"]]
            for of in (again, ran[run_id])
        )
        pairs = list(enumerate(zip(now, then, strict=True)))
        moved = {(run_id, n) for n, (one, two) in pairs if not as_it_ran(_decided(two), one)}
        assert moved == {of for of in LOST if of[0] == run_id}


def _decided(row: dict) -> dict:
    """A recorded row as it ran, without what only today's gate states."""
    return {k: row[k] for k in place_replay.DECISION}


def test_what_the_replay_counts():
    """Before: what the model cited. The 41 facts-guard runs and the ten on new questions were
    counted on eba9c3c; of the latter only numbers and run IDs may be stated. Until #192 the first
    released 20 more on the judges' word, the second 3 (test_attribution.LOST)."""
    made = place_replay.report()["sets"]

    assert made["facts_runs"] == {
        "runs": 39,
        "statements": 461,
        "released": 403,
        "released without a place": 0,
        "by the judges": 360,
        "by the code": 43,
        "by the code, with a cited passage": {"as cited": 32, "as shown": 31},
        "citations dropped": {"ca-20261215T231142Z-1687d9df": 1},
    }
    assert made["new_questions"] == {
        "runs": 10,
        "statements": 63,
        "released": 35,
        "released without a place": 0,
        "by the judges": 31,
        "by the code": 4,
        "by the code, with a cited passage": {"as cited": 4, "as shown": 0},
        "citations dropped": {
            "ca-20261216T103604Z-e19167ce": 2,
            "ca-20261216T103939Z-140b31a2": 2,
        },
    }


def test_a_gate_that_decides_otherwise_is_seen():
    """The comparison of two gates (``--against``) has to be able to find a difference."""
    gate = answer_gate.gate

    same = place_replay.compared(gate)
    other = place_replay.compared(lambda answer, **by: gate(answer, **by | {"judges": []}))

    assert same["statements"] == other["statements"] == 1177
    assert same["moved"] == [] and len(other["moved"]) > 300
    assert answer_gate.gate is gate


def test_the_new_cause_belongs_to_a_mismatch_of_the_citation():
    assert judge_v2.group("no_checked_place") == "citation_mismatch"


# --- the sheet a person judges ----------------------------------------------------------------------


def _rows(sheet: str) -> dict[str, list[str]]:
    """Number to the cells of a sheet's statement row."""
    cells = [[c.strip() for c in line.split(" | ")] for line in sheet.splitlines()]
    return {c[0].lstrip("| "): c[1:] for c in cells if re.match(r"\| \d+\.\d+$", c[0])}


def test_the_new_sheet_names_a_place_for_every_statement_released_when_it_was_made(monkeypatch):
    """It was made before the attribution (#192), whose losses it still holds."""
    monkeypatch.setattr(answer_gate.attribution, "withheld", lambda *_: {})
    sheet = fr.sheet_with_places(list(RUNS.values()))
    rows, judged = _rows(sheet), _rows(fr.sheet(list(RUNS.values())))

    assert sheet == place_replay.SHEET.read_text(encoding="utf-8")
    assert len(rows) == 52 and [r[0] for r in rows.values()] == [r[0] for r in judged.values()]
    assert [nr for nr, r in judged.items() if r[1] == "keine"] == ["3.2", "4.1"]  # the defect
    assert all("S. " in r[1] and r[1] != "keine" for r in rows.values())
    for nr, position, page in (("3.2", "1006.00", 4), ("4.1", "4700.00", 25)):
        assert rows[nr][1] == (
            f"[Änderungsdokument, Ausgabe 2026-07-01, S. {page}, Zeile der Position {position}]"
            "(https://www.bag.admin.ch/dam/de/sd-web/FZbkfHKvmCuc/"
            f"Anhang%203%20KLV%20AL%20%C3%84nderungen_01.07.2026.pdf#page={page})"
        )


def test_the_new_sheet_says_what_to_judge_against_and_gives_nothing_away():
    sheet = place_replay.SHEET.read_text(encoding="utf-8")
    intro = sheet.split("## 1.")[0]

    assert "Quellenorten ihrer eigenen Zeile" in intro and "Änderungsdokument" in intro
    assert not re.search(
        r"luna|astra|jev|bestätigt|Prüfmodell|\b0\.\d\d|judge|brief|\bCode\b", sheet, re.IGNORECASE
    )


def test_an_amendment_without_a_url_is_named_without_a_link():
    row = {"edition": "2026-07-01", "page": 4, "position": "1006.00", "bag_url": None}

    assert fr.shown_places({"citations": [], "anchors": [row]}, {}) == [
        "Änderungsdokument, Ausgabe 2026-07-01, S. 4, Zeile der Position 1006.00"
    ]


# --- what this issue leaves as it was -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "sha256"),
    [
        ("blind-sheet.md", "8c4ddf85beb263a69236eb9cf38ac46e89ff4af1eb2a4ad9b119b2d5df8c9c9e"),
        ("live/runs.json", "66a261828659509b2bee673812776f9aa3240a3d03809ae6dd8053577ab44aa9"),
    ],
    ids=["the sheet Erhan judged", "the runs as they ran"],
)
def test_the_judged_sheet_and_the_recorded_runs_stay_as_they_are(name, sha256):
    assert hashlib.sha256((fr.EVIDENCE / name).read_bytes()).hexdigest() == sha256


def test_the_facts_sent_to_the_model_are_those_of_before():
    """This issue sent the facts of before (facts/2 12605dce2e53): their texts are still those, and
    the facts in use add only the one sentence of part G of the pair B ticket."""
    pe = product_evidence
    before = "\n".join([pe.ONLY_PASSAGES, pe.NOT_A_GAP, pe.FIXED_FORM, pe.CITE_THE_DATE, *pe.RULES])
    version = lambda said: "facts/2 " + hashlib.sha256(said.encode()).hexdigest()[:12]  # noqa: E731
    assert version(before) == "facts/2 12605dce2e53"
    assert pe.facts_version() == version(before + "\n" + pe.CITED_ONLY)


def test_the_committed_report_is_what_the_replay_gives():
    stored = json.loads(place_replay.REPORT.read_text(encoding="utf-8"))

    assert stored["sets"] == place_replay.report()["sets"]
    moved = stored["against answer-gate/2"]["moved"]
    # since #207 a withheld statement's reason is worded anew and one cause has a new name: what is
    # decided anew against answer-gate/2 is still the attribution's (#192, #211 adds none)
    anew = [
        m
        for m in moved
        if any(RENAMED.get(m["before"][k], m["before"][k]) != m["after"][k] for k in DECIDED)
    ]
    assert {tuple(m["statement"][1::2]): m["after"]["cause"] for m in anew} == LOST
    assert len(anew) == 35  # one run with two of them is in two families
    worded_anew = [m for m in moved if m not in anew]
    assert all(m["before"]["reason"] != m["after"]["reason"] for m in worded_anew)
    assert len(worded_anew) == WORDED_ANEW
