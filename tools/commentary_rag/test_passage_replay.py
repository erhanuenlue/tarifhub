"""Offline tests for passage_replay: the recorded runs over the product's own passages (#186).

The inputs are committed (both cuts of the two non-sealed commentaries), so these run everywhere;
originals_check.py checks the cut itself against the originals.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import claim_calibration
import claim_verifier as cv
import gate_replay
import generation
import passage_replay as pr
import product_evidence

RUNS = pr.recorded_runs()


def test_the_old_cut_is_what_the_recorded_runs_were_given():
    before = pr.inputs()["before"]
    given = gate_replay.inputs()["passages"]
    assert given and {pid: p["text"] for pid, p in given.items()} == {
        pid: before[pid]["text"] for pid in given
    }


@pytest.mark.parametrize("run_id", RUNS)
def test_every_recorded_run_would_start_with_the_reasons_and_the_date(run_id):
    row = pr.replay(RUNS[run_id])
    assert row["date_supplied"] == row["continuation_supplied"] == [False, True]
    after = [pid for pid, _ in row["start_after"]]
    assert after.index(pr.STARTS) == after.index(pr.CONTINUED) + 1
    assert row["62xx_in_2.4"][1] == []
    assert row["e5_tokens"][1] < row["e5_tokens"][0]


def test_the_new_texts_change_no_recorded_release():
    """The recorded verdicts over the texts cut again: what the code checks decide stays."""
    assert len(RUNS) == 9
    for run in RUNS.values():
        row = pr.replay(run)
        assert row["released"]["after"] == row["released"]["before"]


def test_the_guard_refuses_the_footnote_s_position_in_a_passage_of_2_4():
    guard = pr.footnote_guard()
    plain, true = pr.PLAIN_CLAIM["text"], pr.TRUE_CLAIM["text"]
    assert guard["before"][plain] == []  # the reproduction: nothing but the judges stood between
    assert guard["after"][plain] == ["6203.56"]
    assert guard["before"][true] == guard["after"][true] == []  # the control


def test_what_erhan_judged_lost_marker_digits_and_nothing_else():
    judged = pr.judged_alone(RUNS)
    assert judged["statements"] == 25
    assert judged["words_lost"] == ["2", "3", "4"]


def test_the_calibration_sends_each_recorded_text_in_the_envelope(tmp_path):
    """``load`` with the fields of the old cut: the recorded text, the document's title, its page
    label and its table header; without them the bare text, as on 14 December."""
    pid = "2026-07-01/p5/s2.4/1"
    fields = pr.inputs()["before"]
    run_id = "ca-20261214T000000Z-00000000"
    statement = {"id": "x", "text": "Vitamin D sinkt.", "verdict": "T", "check": "shown"}
    results = tmp_path / "results.json"
    results.write_text(
        json.dumps(
            {"runs": [{"run_id": run_id, "arm": "A", "question": "Q1", "statements": [statement]}]}
        )
    )
    passage = {"passage_id": pid, "text": "Wie aufgezeichnet.", "page": 5, "edition": "2026-07-01"}
    record = {
        "answer": {"claims": [{"text": statement["text"], "citations": [pid]}]},
        "record": {"supplied": [pid]},
        "passages": [passage],
    }
    (tmp_path / "A" / "runs").mkdir(parents=True)
    (tmp_path / "A" / "runs" / f"{run_id}.json").write_text(json.dumps(record))

    (run,) = claim_calibration.load(results, tmp_path, fields)
    assert run.texts[pid] == generation._passage({**fields[pid], "text": "Wie aufgezeichnet."})
    assert fields[pid]["document_title"] in run.texts[pid]
    (bare,) = claim_calibration.load(results, tmp_path)
    assert bare.texts[pid] == "Wie aufgezeichnet."


def test_the_footnote_question_sends_the_old_input_and_the_new_one():
    class Silent:
        name, model, threshold, timeout_s = "luna", "stub/luna", 0.9, 5.0

        def judge(self, items, texts):
            return cv.JudgeRun(self.name, self.model, {}, calls=1)

    (pid,) = pr.PLAIN_CLAIM["citations"]
    old = pr.footnote_claim([Silent()], "before", envelope=False)
    new = pr.footnote_claim([Silent()], "after", envelope=True)
    assert "6203.56" in old["sent"][pid] and not old["sent"][pid].startswith("<passage")
    assert "6203.56" not in new["sent"][pid] and new["sent"][pid].startswith("<passage")
    assert old["released"] == new["released"] == dict.fromkeys(
        ("Aussage 1", "Aussage 2", "Aussage 3"), False
    )


def test_the_console_s_mock_run_is_what_the_api_sent_live():
    """The gate, read back over the committed passages, gives the response of the live run."""
    live = json.loads((pr.EVIDENCE / "live/responses.json").read_text(encoding="utf-8"))["runs"]
    sent, mock = live[pr.CONSOLE_RUN], pr.console_run()
    assert mock["answer"] == sent["answer"]
    assert mock["verification"] == sent["verification"]
    after = pr.inputs()["after"]
    assert {p["passage_id"]: p["text"] for p in sent["passages"]} == {
        p["passage_id"]: after[p["passage_id"]]["text"] for p in sent["passages"]
    }


QUESTIONS = {  # docs/evidence/2026-12-13-local-model-comparison
    "Q1": ("4700.00",),
    "Q2": ("4700.00", "1368.00"),
    "Q3": ("4700.00", "1368.00", "6107.35"),
}


def test_the_facts_beside_the_question_are_those_of_every_recorded_run():
    """The facts quote the sentences that link two selected positions from the passages of the
    start, so a new selection must keep those passages."""
    recorded, cuts = gate_replay.inputs(), pr.inputs()
    asked = json.loads(gate_replay.LABELS.read_text(encoding="utf-8"))["runs"]
    asked = {r["run_id"]: QUESTIONS[r["question"]] for r in asked}

    def facts(codes, ids, records) -> str:
        positions = [recorded["positions"][c] for c in codes]
        excerpts = {
            c: [tuple(x) for x in p["excerpts"]] for c, p in zip(codes, positions, strict=True)
        }
        supplied = [records[pid] for pid in ids]
        items = [p["item"] for p in positions]
        return product_evidence.facts(items, excerpts, [], passages=supplied)

    for run_id, supplied in recorded["supplied"].items():
        codes = asked[run_id]
        before = facts(codes, supplied[: product_evidence.MAX_INITIAL], cuts["before"])
        chosen = [pid for pid, _ in pr.start(codes, pr.READING_13)]
        assert facts(codes, chosen, cuts["after"]) == before, (run_id, chosen)
    assert len(recorded["supplied"]) == 23


@pytest.mark.parametrize("reading", [pr.READING, pr.READING_13], ids=["15 December", "13 December"])
def test_the_start_of_three_positions_tears_no_page_break_and_holds_every_date(reading):
    ids = [pid for pid, _ in pr.start(QUESTIONS["Q3"], reading)]
    open_end = "2026-07-01/p6/s2.5/5"
    assert ids[ids.index(open_end) + 1] == pr.STARTS  # the date of 1368.00, with its beginning
    assert {pr.DATE, "2026-07-01/p8/s4.1/1"} <= set(ids) and len(ids) == 5
