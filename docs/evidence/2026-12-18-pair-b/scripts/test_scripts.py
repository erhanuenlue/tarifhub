"""Tests of this folder's scripts on the committed runs (the correction round of the review of
3c38128..0960bab). Offline, standard library and pytest only; run from the repository root with any
Python that has pytest, for example the commentary tool's environment:

    python -m pytest -q -p no:cacheprovider docs/evidence/2026-12-18-pair-b/scripts/test_scripts.py
"""

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent
sys.path.insert(0, str(HERE))

import smoke_count  # noqa: E402


def run_of(run_id: str) -> dict:
    (file,) = [*EVIDENCE.glob(f"smoke/*/runs/{run_id}.json"), *EVIDENCE.glob(f"live/*/*/runs/{run_id}.json")]
    return json.loads(file.read_text(encoding="utf-8"))


def sheet(tmp_path: Path) -> dict:
    labels = tmp_path / "labels.json"
    labels.write_text("[]", encoding="utf-8")
    runs = [f"{f}:smoke" for f in sorted(EVIDENCE.glob("smoke/*/runs/*.json"))]
    runs += [f"{f}:live" for f in sorted(EVIDENCE.glob("live/*/*/runs/*.json"))]
    subprocess.run(
        [sys.executable, "-I", str(HERE / "build_sheet.py"), "--labels", str(labels), "--seed", "20261219",
         "--sheet", str(tmp_path / "sheet.md"), "--key", str(tmp_path / "key.json"), *runs],
        check=True, capture_output=True,
    )
    return json.loads((tmp_path / "key.json").read_text(encoding="utf-8"))


def test_every_row_carries_the_citations_the_console_showed(tmp_path: Path) -> None:
    key = sheet(tmp_path)
    for row in key["rows"]:
        shown = {c["index"]: c for c in run_of(row["run_id"])["shown"]["answer"]["claims"]}
        assert row["citations"] == shown[row["index"]]["citations"], row["row"]
    gone = [r for r in key["rows"] if r["run_id"] == "ca-20261219T002505Z-0927f707" and r["index"] == 0]
    assert gone and gone[0]["citations"] == []  # the gate took 2026-07-01/p6/s2.5/3 away


def test_every_row_names_the_gate_rule_it_was_released_by(tmp_path: Path) -> None:
    assert {r["rule"] for r in sheet(tmp_path)["rows"]} == {"answer-gate/7"}


def test_an_answer_that_shows_no_statement_is_empty() -> None:
    counts = smoke_count.count(run_of("ca-20261219T000827Z-c5ea8c08"))
    assert (counts["generated"], counts["released"], counts["empty_released"]) == (4, 0, True)


def test_a_date_its_passage_prints_in_another_form_is_not_uncited() -> None:
    first = smoke_count.count(run_of("ca-20261218T235929Z-4bf93376"))["statements"][0]
    assert "1. Februar 2026" in first["text"]
    assert first["uncited"] == []


def test_the_decision_compares_each_question_and_the_shown_answers(tmp_path: Path) -> None:
    for side in ("before", "after"):
        for route in ("claude", "local"):
            folder = tmp_path / f"g-{side}-{route}"
            folder.mkdir()
            out = subprocess.run(
                [sys.executable, "-I", str(HERE / "smoke_count.py"), str(EVIDENCE / f"smoke/{side}-{route}/tries.json"),
                 str(EVIDENCE / f"smoke/{side}-{route}/runs")],
                check=True, capture_output=True, text=True,
            ).stdout
            (folder / "counts.json").write_text(out, encoding="utf-8")
    decision = json.loads(subprocess.run(
        [sys.executable, "-I", str(HERE / "g_decision.py"), str(tmp_path)], check=True, capture_output=True, text=True,
    ).stdout)
    local = decision["routes"]["local"]["checks"]
    assert local["c_no_empty_answer"] is False  # 1474.10 after G: four statements, none shown
    assert local["e_not_fewer_or_shorter"] is False  # 4707.10 + 4707.20 after G: 5 to 2 statements
    assert decision["decision"] == "revert G"
