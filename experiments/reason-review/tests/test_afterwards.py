"""The counts of «Described afterwards», on invented judgements and answers with known results."""

import hashlib
import json
import sys

from scripted import answer, reading, verdict

from reason_review import cases, config

sys.path.insert(0, str(config.EVIDENCE))
import afterwards

UNTOUCHED = [i for i, c in cases.changes().items() if c["group"] == "untouched"]


def test_the_counts_of_each_point():
    none, elsewhere, partial, earlier, other = UNTOUCHED[1:6]
    tasks = {i: {"grund": ["S1"], "gelesen": True, "nicht_entscheidbar": False, "anderswo": ""} for i in cases.changes()}
    tasks[none]["grund"] = tasks[elsewhere]["grund"] = []
    tasks[elsewhere]["anderswo"] = "Seite 9"
    labels = {partial: {"label": "partial"}, earlier: {"label": "earlier", "sentences": ["S2"]}, other: {"label": "other"}}
    shows = {none: [[], [], ["S2"]], elsewhere: [["S1"], ["S1", "S2"], []], partial: [["S1"], ["S1"], ["S1"]], earlier: [["S1"], ["S1", "S2"], ["S2"]], other: [["S3"]] * 3}
    rows = []
    for i in UNTOUCHED:
        for n in (1, 2, 3):
            marks = shows.get(i, [["S1"]] * 3)[n - 1]
            at = {"change": i, "pass": n, "round": 1, "attempt": 1}
            rows.append(at | {"arm": "S", "role": "reader"} | answer(reading(cases.sids(i), marks)))
            rows += [at | {"arm": "SC", "role": "critic", "sid": s} | answer(verdict("weg" if s == "S2" else "bleibt")) for s in marks]
    got = afterwards.count(cases.load(), tasks, labels, rows)
    assert got["changes"] == {"without_a_reason": [none], "reason_elsewhere": [elsewhere], "partial": [partial], "earlier": [earlier]}
    s, critic = got["arms"]["S"], got["arms"]["SC"]
    assert set(got["arms"]) == {"S", "SC"}
    assert s["without_a_reason"] == {"error_free_changes": [none], "wrongly_shown": 1, "wrongly_shown_by_change": {none: ["S2"]}}
    assert s["reason_elsewhere"]["error_free_changes"] == [] and s["reason_elsewhere"]["wrongly_shown"] == 3
    assert s["partial"] == {"error_free_changes": [partial], "wrongly_shown": 0, "wrongly_shown_by_change": {}}
    assert s["earlier"] == {earlier: 2} and critic["earlier"] == {earlier: 0}
    assert critic["without_a_reason"]["wrongly_shown"] == 0


def test_the_labels_of_the_remarks_are_those_published_before_any_arm_ran():
    """Their SHA-256 stood in the pull request before the first untouched answer."""
    file = config.EVIDENCE / "remarks.json"
    assert hashlib.sha256(file.read_bytes()).hexdigest() == "6d9dcb523439c9a3df2a0823fbd361d03a38f804ed9616f4734ab0be54428a06"
    labels = json.loads(file.read_text(encoding="utf-8"))["labels"]
    tasks = json.loads((config.EVIDENCE / "judgement.json").read_text(encoding="utf-8"))["tasks"]
    remarked = {i for i in UNTOUCHED if tasks[i]["bemerkung"].strip()}
    assert set(labels) == remarked and {x["label"] for x in labels.values()} <= {"partial", "earlier", "other", "not assigned"}


def test_the_stored_counts_and_the_tables_of_the_page_are_those_the_scripts_give():
    import score
    import tables

    lines = [line for file in sorted((config.EVIDENCE / "answers").glob("*.jsonl")) for line in file.read_text(encoding="utf-8").splitlines()]
    raw = score.CASES.read_bytes()
    tasks = score.sheet(json.loads((config.EVIDENCE / "judgement.json").read_text(encoding="utf-8")), raw)
    labels = json.loads((config.EVIDENCE / "remarks.json").read_text(encoding="utf-8"))["labels"]
    counted = afterwards.count(json.loads(raw), tasks, labels, [json.loads(line) for line in lines])
    assert counted == json.loads((config.EVIDENCE / "afterwards.json").read_text(encoding="utf-8"))
    page = tables.PAGE.read_text(encoding="utf-8")
    assert [name for name, text in tables.tables().items() if text not in page] == []
