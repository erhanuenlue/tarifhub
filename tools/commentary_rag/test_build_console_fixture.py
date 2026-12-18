"""The console fixture holds what the analyst's code gives today (F09 of the review of 352d7ce)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_console_fixture as bcf

DEADLINE = "nennt eine Frist oder Evaluation («bis 30. Juni 2028»)"
IN_FORCE = "sagt, ab wann die Änderung gilt"


def _validity(fixture: dict, code: str) -> list[tuple[str, str]]:
    return [
        (q["sid"], q["rule"])
        for change in fixture["positions"][code]["reason"]["changes"]
        for q in change.get("validity") or []
    ]


def test_the_committed_fixture_holds_the_rules_the_code_gives_today(capsys) -> None:
    assert bcf.main(["rules", "--check"]) == 0, capsys.readouterr().out
    fixture = json.loads(bcf.COMPARISON.read_text(encoding="utf-8"))
    assert _validity(fixture, "1368.00") == [("S21", DEADLINE), ("S22", IN_FORCE)]
    assert _validity(fixture, "4700.00") == [("S22", IN_FORCE)]  # the control
    generated = fixture["_generated"]
    assert generated["by"] == "tools/commentary_rag/build_console_fixture.py"
    assert generated["command"].endswith("build_console_fixture.py rules")
    assert len(generated["revision"]) == 40
    assert {(c["position"], c["sid"], c["before"], c["after"]) for c in generated["changed"]} == {
        ("1368.00", "S21", IN_FORCE, DEADLINE)
    }


def test_a_stale_rule_is_reported_by_check_and_derived_again_by_a_run(tmp_path) -> None:
    fixture = json.loads(bcf.COMPARISON.read_text(encoding="utf-8"))
    fixture.pop("_generated", None)
    for change in fixture["positions"]["1368.00"]["reason"]["changes"]:
        for q in change.get("validity") or []:
            q["rule"] = IN_FORCE  # what section_reader gave every validity sentence until F09
    path = tmp_path / "analyst-comparison.json"
    path.write_text(bcf.dumped(fixture), encoding="utf-8")
    before = path.read_bytes()
    assert bcf.main(["rules", "--check", "--fixture", str(path)]) == 1
    assert path.read_bytes() == before  # --check writes nothing
    assert bcf.main(["rules", "--fixture", str(path)]) == 0
    written = json.loads(path.read_text(encoding="utf-8"))
    assert _validity(written, "1368.00") == [("S21", DEADLINE), ("S22", IN_FORCE)]
    assert bcf.main(["rules", "--check", "--fixture", str(path)]) == 0  # a second run: nothing


def test_the_dates_fixture_is_what_its_generator_writes(tmp_path) -> None:
    assert bcf.main(["dates", "--check"]) == 0  # the committed file: the gate's output today
    stale = tmp_path / "analyst-dates.json"
    stale.write_text(bcf.DATES.read_text(encoding="utf-8").replace("answer-gate/7", "answer-gate/6"))
    assert bcf.main(["dates", "--check", "--fixture", str(stale)]) == 1
    assert bcf.main(["dates", "--fixture", str(stale)]) == 0
    assert stale.read_bytes() == bcf.DATES.read_bytes()


def test_a_validity_sentence_no_pattern_matches_is_refused(tmp_path) -> None:
    fixture = json.loads(bcf.COMPARISON.read_text(encoding="utf-8"))
    (change,) = fixture["positions"]["4700.00"]["reason"]["changes"][:1]
    change["validity"][0]["text"] = "Der Tarif wird angepasst."
    path = tmp_path / "analyst-comparison.json"
    path.write_text(bcf.dumped(fixture), encoding="utf-8")
    assert bcf.main(["rules", "--fixture", str(path)]) == 2
