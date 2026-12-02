"""Offline test of the Z4 feasibility count from the frozen shared split (``z4_feasibility``).

The expected numbers are the split's own summary, written when it was frozen on 2026-12-02
(``split.json``, ``summary.test`` and ``sensitivity``): 5 test families, 6 labelled
sentences, 28 positions, none of them in a sentence with at most 3 codes, 2 families still
independent and unexposed when every mention links. The count reads metadata only.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_feasibility as fz
import z4_questions as zq

HERE = Path(__file__).resolve().parent


def test_the_unexposed_material_cannot_reach_eight_families() -> None:
    report = fz.feasibility()
    unexposed = report["unexposed_without_sealed"]
    assert unexposed["families"] == 5
    assert unexposed["family_ids"] == [
        "F-107c3a7400b6",
        "F-1e86224079a3",
        "F-96e484aa923f",
        "F-c39d11668e78",
        "F-f55a55111a8b",
    ]
    assert unexposed["labelled_sentences"] == 6
    assert unexposed["positions"] == 28
    assert unexposed["positions_in_sentences_with_at_most_3_codes"] == 0
    assert unexposed["codes_per_labelled_sentence"] == [4, 6]
    assert unexposed["years"] == ["2022", "2023", "2024", "2025"]
    assert unexposed["families_independent_if_every_mention_links"] == 2
    assert report["target"] == {"questions": 30, "families": 8}
    assert report["target_reachable_without_sealed"] is False
    assert report["question_bounds"]["at_most_one_per_labelled_sentence"] == 6
    assert report["retrospective_pool"] == {"dev": 4, "train": 15}


def test_a_changed_split_is_refused(tmp_path: Path) -> None:
    changed = tmp_path / "split.json"
    changed.write_bytes(zq.SPLIT_PATH.read_bytes() + b"\n")
    with pytest.raises(zq.SplitChanged):
        fz.feasibility(changed)


def test_the_committed_report_is_a_fresh_count() -> None:
    assert fz.render(fz.feasibility()) == (HERE / "z4-feasibility.json").read_bytes()
