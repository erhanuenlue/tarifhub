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

import answer_gate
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
    """The gate, read back over the committed passages, releases and holds back what the live run
    did, for the same causes. Since #207 the judges' reason and the two counts say what was checked:
    the run's «Die Prüfmodelle sind sich nicht einig» was said of a judge below its threshold too."""
    sent, mock = json.loads(pr.CONSOLE_RUN.read_text(encoding="utf-8")), pr.console_run()
    assert mock["answer"] == sent["answer"] and sent["answer"]["claims"]
    ran = sent["verification"]["source_check"]
    assert ran["versions"]["gate"] == "answer-gate/2"  # as it ran; #194, #184, #192, #207, F07 raised it
    ran["versions"]["gate"] = "answer-gate/7"
    assert ran["versions"]["brief_confirmation"] == "brief-confirmation/3"  # #204 raised it
    ran["versions"]["brief_confirmation"] = "brief-confirmation/4"
    silent = dict.fromkeys(("status", "asked", "withheld", "latency_s", "cost_usd"))
    assert mock["verification"].pop("second_check") == {"mode": "baseline", **silent}
    said = sent["verification"]
    assert [r["reason"] for r in said["not_released"]] == [
        "Die Prüfmodelle sind sich nicht einig, ob die zitierte Passage die Aussage trägt"
    ] * 2
    for row in said["not_released"]:
        row["reason"] = answer_gate.REASONS["judges_disagree"]
    said["summary"] = said["summary"].replace("belegt und", "geprüft und")
    said["missing_evidence"]["note"] = (
        "4 Hinweise des Modells auf fehlende Belege wurden nicht übernommen"
    )
    assert mock["verification"] == said
    after = pr.inputs()["after"]
    assert {p["passage_id"]: p["text"] for p in sent["passages"]} == {
        p["passage_id"]: after[p["passage_id"]]["text"] for p in sent["passages"]
    }


# --- a passage's header is no evidence (Erhan's decision of 2026-12-15) ---------------------------

LIVE = pr.live_runs()
SINCE = ("ca-20261215T205112Z-b6a6df9b", "ca-20261215T205212Z-bbbc924d")  # run with the rule
LOCAL = [r for r, run in LIVE.items() if run["route"].startswith("local") and r not in SINCE]
P5 = "2026-07-01/p5/s2.4"
HEADER_ONLY = {  # fresh development cases: the number stands in no cited text, only in the header
    "1006.00, the table": (
        "1006.00",
        "Vitamin D (Position 1006.00) wird per 1. Juli 2026 um 20 % gekürzt.",
        [f"{P5}/1"],
        "1. Juli 2026",
    ),
    "1245.00, the reasons": (
        "1245.00",
        "Ab 1. Juli 2026 werden die Skaleneffekte bei den umsatzstärksten automatisierten Analysen "
        "abgebildet.",
        [f"{P5}/2"],
        "1. Juli 2026",
    ),
    "3489.00, January": (
        "1006.00",
        "Die Dermatophyten-PCR liefert seit 1. Januar 2026 Resultate innert 24-48h.",
        ["2026-01-01/p4/s2.3/1"],
        "1. Januar 2026",
    ),
    "1749.00, a year": (
        "1749.00",
        "Laut dem Kommentar von 2026 nahmen die Laboranalysen der Privatlaboratorien von 2019 bis "
        "2023 um 22,0 % zu.",
        [f"{P5}/2"],
        "2026",
    ),
    "the title's number": (
        "1749.00",
        "Die Skaleneffekte werden gemäss AS 2025 851 bei den umsatzstärksten Analysen abgebildet.",
        ["2026-01-01/p4/s2.3/1"],
        "2025 · 851",
    ),
}
IN_THE_BODY = {  # the controls: the same kind of statement, the date printed in a cited text
    "1006.00, the date's passage cited too": (
        "1006.00",
        HEADER_ONLY["1006.00, the table"][1],
        [f"{P5}/1", f"{P5}/3"],
        "judges",
    ),
    "1619.00, January": (
        "1006.00",
        "Der Tarif der Position 1619.00 (Procalcitonin) beträgt ab 1. Januar 2026 neu 63.3 TP.",
        ["2026-01-01/p3/s2.2/1"],
        "judges",
    ),
    "1006.00, confirmed by the code": (
        "1006.00",
        "Der Tarif der Position 1006.00 sinkt per 1. Juli 2026 von 47.7 TP auf 38.2 TP.",
        [f"{P5}/1"],
        "brief",
    ),
}


def _supported(code: str, text: str, cited: list[str]):
    """The gate on one statement that both judges support with certainty."""
    yes = {"relation": "supports", "probability": 1.0}
    return gate_replay.replay(
        {"claims": [{"text": text, "citations": cited}], "missing_evidence": []},
        [code],
        cited,
        gate_replay.recorded({"claims:0": dict.fromkeys(gate_replay.JUDGES, yes)}),
        records=pr.inputs()["after"],
    )


def _gated(run):
    return gate_replay.replay(
        run["answer"],
        ("4700.00",),
        run["supplied"],
        gate_replay.recorded(run["verdicts"]),
        records=pr.inputs()["after"],
    )


@pytest.mark.parametrize("run_id", LOCAL)
def test_the_date_of_the_title_is_not_released_as_stated_by_the_passage(run_id):
    """The local model's statement 1: "... per 1. Juli 2026 in Kraft tritt. Dies wird in der Passage
    mit der ID 2026-07-01/p6/s2.5/5 direkt genannt." Both judges support it; the page does not."""
    run = LIVE[run_id]
    assert run["released"] == ["Aussage 1"]  # what the user saw
    gated = _gated(run)
    first = gated.protocol["gate"]["statements"][0]
    assert (first["released"], first["cause"]) == (False, "number_not_in_citation")
    assert first["numbers"] == ["1. Juli 2026"]
    assert gated.answer["claims"] == []


@pytest.mark.parametrize("run_id", SINCE)
def test_the_live_runs_with_the_rule_read_back_as_they_ran(run_id):
    rows = _gated(LIVE[run_id]).protocol["gate"]["statements"]
    assert [r["name"] for r in rows if r["released"]] == LIVE[run_id]["released"]


@pytest.mark.parametrize(("code", "text", "cited", "lost"), HEADER_ONLY.values(), ids=HEADER_ONLY)
def test_a_number_of_the_header_alone_is_not_released(code, text, cited, lost):
    gated = _supported(code, text, cited)
    assert gated.answer["claims"] == []
    (row,) = gated.verification["not_released"]
    assert (row["cause"], row["reason"].split(": ")[1]) == ("number_not_in_citation", lost)


@pytest.mark.parametrize(("code", "text", "cited", "by"), IN_THE_BODY.values(), ids=IN_THE_BODY)
def test_a_date_of_a_cited_text_or_of_the_confirmed_official_line_is_released(code, text, cited, by):
    (shown,) = _supported(code, text, cited).answer["claims"]
    assert (shown["text"], shown["confirmed_by"]) == (text, by)


QUESTIONS = {  # docs/evidence/2026-12-13-local-model-comparison
    "Q1": ("4700.00",),
    "Q2": ("4700.00", "1368.00"),
    "Q3": ("4700.00", "1368.00", "6107.35"),
}


def test_the_links_the_facts_quote_are_those_of_every_recorded_run():
    """The facts quote the sentences that link two selected positions from the passages of the
    start, so a new selection must keep those passages. A recorded run keeps the facts it was
    given: only the links are read again, over the passages it had and over the new cut."""
    recorded, cuts = gate_replay.inputs(), pr.inputs()
    asked = json.loads(gate_replay.LABELS.read_text(encoding="utf-8"))["runs"]
    asked = {r["run_id"]: QUESTIONS[r["question"]] for r in asked}

    def links(codes, ids, records) -> list[str]:
        items = [recorded["positions"][c]["item"] for c in codes]
        return product_evidence._documented_links(items, [records[pid] for pid in ids])

    seen = 0
    for run_id, supplied in recorded["supplied"].items():
        codes = asked[run_id]
        before = links(codes, supplied[: product_evidence.MAX_INITIAL], cuts["before"])
        chosen = [pid for pid, _ in pr.start(codes, pr.READING_13)]
        assert links(codes, chosen, cuts["after"]) == before, (run_id, chosen)
        seen += bool(before)
    assert (len(recorded["supplied"]), seen > 10) == (23, True)


@pytest.mark.parametrize("reading", [pr.READING, pr.READING_13], ids=["15 December", "13 December"])
def test_the_start_of_three_positions_tears_no_page_break_and_holds_every_date(reading):
    ids = [pid for pid, _ in pr.start(QUESTIONS["Q3"], reading)]
    open_end = "2026-07-01/p6/s2.5/5"
    assert ids[ids.index(open_end) + 1] == pr.STARTS  # the date of 1368.00, with its beginning
    assert {pr.DATE, "2026-07-01/p8/s4.1/1"} <= set(ids) and len(ids) == 5


def test_the_committed_report_is_what_the_command_writes(tmp_path, capsys):
    written = tmp_path / "results.json"

    assert pr.main(["report", "--write", str(written)]) == 0

    stored = gate_replay.MEASURED / "2026-12-15-passages/results.json"
    assert written.read_bytes() == stored.read_bytes()
