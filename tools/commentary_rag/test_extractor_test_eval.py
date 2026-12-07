"""Offline tests for the frozen Z3 test evaluation (never run on the test families here).

The script is exercised with placeholder sentences keyed on test-family IDs and a scripted
generator, so its guards and its wiring are tested without a model and without test text.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import extractor_dataset as ds
import extractor_metrics as em
import extractor_test_eval as te

TEST_IDS = ("2023-01-01/p5/n47", "2022-01-01/p4/n33", "2025-01-01/p3/n9")
TRAIN_ID = "2023-11-01/p4/n32"


def placeholder(sentence_id: str, code: str, labels: list) -> dict:
    sentence = f"Platzhalter: die Position {code} wird angepasst."
    return {
        "source": sentence_id[:10],
        "pair": f"x->{sentence_id[:10]}",
        "page": 1,
        "section": "1 Abschnitt",
        "code": code,
        "codes_in_sentence": 1,
        "labels": labels,
        "regex_pairs": [],
        "sentence_chars": len(sentence),
        "sentence_id": sentence_id,
        "sentence": sentence,
        "own_sheet": True,
    }


def fixture() -> list[dict]:
    return [
        placeholder(TEST_IDS[0], "1111.11", [["text_other", None, None]]),
        placeholder(TEST_IDS[1], "2222.22", [["new_position", None, "5"]]),
        placeholder(TEST_IDS[2], "3333.33", []),
        placeholder(TRAIN_ID, "4444.44", [["text_other", None, None]]),
    ]


def scripted(
    model: str, adapter: Path | None, items: list[dict], max_tokens: int
) -> list[dict]:
    """A stand-in generator: the base answers nothing, every adapter answers the gold."""

    del model, max_tokens
    return [
        {
            "sentence_id": i["sentence_id"],
            "text": i["target"] if adapter is not None else '{"aenderungen":[]}',
            "finish_reason": "stop",
            "generation_tokens": 3,
            "wall_s": 0.1,
        }
        for i in items
    ]


def test_the_test_run_needs_the_explicit_flag(capsys: pytest.CaptureFixture) -> None:
    assert (
        te.main(
            [
                "--records",
                "x",
                "--model",
                "m",
                "--adapters",
                "a",
                "b",
                "c",
                "--out",
                "o",
            ]
        )
        == 2
    )
    assert "--run-frozen-test" in capsys.readouterr().err


def test_freeze_mismatch_refuses(tmp_path: Path) -> None:
    record = json.loads(em.FREEZE_FILE.read_text(encoding="utf-8"))
    record["files"]["extractor_metrics.py"] = "0" * 64
    (tmp_path / "freeze.json").write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(te.FreezeMismatch):
        te.verify_freeze(tmp_path / "freeze.json")
    assert te.verify_freeze()["frozen_before"] == "the first Z3 model run"


def test_a_tampered_split_refuses_the_run(tmp_path: Path) -> None:
    shutil.copy(ds.SPLIT_DIR / "split.json", tmp_path / "split.json")
    (tmp_path / "split.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ds.SplitMismatch):
        te.run(
            fixture(),
            tmp_path,
            ["a", "b", "c"],
            "m",
            tmp_path / "out",
            generate=scripted,
        )


def test_the_run_scores_test_items_only_and_applies_h2(tmp_path: Path) -> None:
    result = te.run(
        fixture(),
        ds.SPLIT_DIR,
        ["a0", "a1", "a2"],
        "model",
        tmp_path / "out",
        generate=scripted,
    )
    assert result["items"] == 3 and result["roles"] == ["test"]
    assert set(result["arms"]) == {
        "base",
        "adapter-seed-0",
        "adapter-seed-1",
        "adapter-seed-2",
        "regex",
    }
    primary = result["arms"]["adapter-seed-0"]["primary"]
    assert primary["n_gold"] == 2 and primary["field_accuracy"]["overall"] == 1.0
    assert result["arms"]["base"]["primary"]["abstention"]["abstained"] == 1
    assert result["h2"]["verdict"] == "nicht entscheidbar"  # 2 gold entries, below 20
    assert result["max_tokens"] == ce.max_new_tokens(
        [
            i["target"]
            for i in ds.build_items(
                fixture(), ds.RoleGuard(ds.load_split()), ("test",), frozen_test=True
            )
        ]
    )
    written = json.loads(
        (tmp_path / "out" / "test-result.json").read_text(encoding="utf-8")
    )
    assert written["h2"]["verdict"] == "nicht entscheidbar"


def test_a_truncated_answer_becomes_a_failure() -> None:
    item = {"sentence_id": "s", "sentence": "Die Position 1111.11 wird angepasst."}
    raw = {
        "sentence_id": "s",
        "text": '{"aenderungen":[]}',
        "finish_reason": "length",
        "wall_s": 1.0,
    }
    prediction = te.to_prediction(item, raw)
    assert (
        prediction.truncated
        and not prediction.contract_valid
        and prediction.records == ()
    )


def test_enumeration_only_test_families_leave_h2_not_decidable(tmp_path: Path) -> None:
    records = [r | {"codes_in_sentence": 4} for r in fixture()]
    result = te.run(
        records, ds.SPLIT_DIR, ["a0", "a1", "a2"], "model", tmp_path, generate=scripted
    )
    assert result["arms"]["base"]["primary"] is None
    assert result["arms"]["base"]["enumerations"]["n_gold"] == 2
    assert result["h2"]["verdict"] == "nicht entscheidbar"
    assert "enumerations only" in result["h2"]["reason"]


def curated_item(sentence_id: str) -> dict:
    gold = ce.ChangeRecord(
        "5555.55", ("tarif",), "2027-01-01", None, None, (0, 10), None
    )
    return {
        "sentence_id": sentence_id,
        "group": "kuratiert|2027",
        "edition": "2027-01-01",
        "sentence": "Platzhalter 5555.55 kuratiert.",
        "codes": ["5555.55"],
        "primary": True,
        "gold": [gold.to_json()],
        "target": ce.target_json([gold]),
        "holdout_tier": "sealed-2027",
    }


def test_curated_items_join_the_test_but_never_from_a_split_family(
    tmp_path: Path,
) -> None:
    result = te.run(
        fixture(),
        ds.SPLIT_DIR,
        ["a0", "a1", "a2"],
        "model",
        tmp_path,
        generate=scripted,
        curated=[curated_item("kuratiert/1")],
    )
    assert result["items"] == 4
    with pytest.raises(ds.RoleRefused, match="split-family"):
        te.run(
            fixture(),
            ds.SPLIT_DIR,
            ["a0", "a1", "a2"],
            "model",
            tmp_path,
            generate=scripted,
            curated=[curated_item(TRAIN_ID)],
        )
    untagged = curated_item("kuratiert/2")
    del untagged["holdout_tier"]
    with pytest.raises(ds.RoleRefused, match="holdout_tier"):
        te.run(
            fixture(),
            ds.SPLIT_DIR,
            ["a0", "a1", "a2"],
            "model",
            tmp_path,
            generate=scripted,
            curated=[untagged],
        )
