"""Offline checks of the frozen shared split in this folder: hashes, rebuild and rule.

They read only the files vendored here (no BAG document, model or network):

    uv run --project services/ingestion --frozen --extra ai --extra dev \\
        python -m pytest tools/commentary_rag/split -q
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import freeze_split as fs

HERE = fs.HERE


def _load(name: str) -> dict:
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def test_frozen_files_still_hash_to_the_freeze_record() -> None:
    record = _load(fs.FREEZE)
    assert set(record["files"]) == {fs.SPLIT, fs.SCRIPT, fs.RECORDS_META}
    for name, digest in record["files"].items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest, name
    split = _load(fs.SPLIT)
    assert split["inputs"]["records_meta_sha256"] == record["files"][fs.RECORDS_META]
    assert record["upstream"]["records"]["sha256"] == fs.RECORDS_UPSTREAM_SHA256


def test_split_rebuilds_byte_identical_from_the_vendored_inputs() -> None:
    assert fs.render(fs.build_split(HERE)) == (HERE / fs.SPLIT).read_bytes()
    assert fs.verify(HERE) == []


def test_roles_follow_the_rule_from_the_family_table_alone() -> None:
    split = _load(fs.SPLIT)
    roles = fs.assign(split["families"], split["rule"]["seed"])
    assert roles == {fam["family_id"]: fam["role"] for fam in split["families"]}
    dev = [fam for fam in split["families"] if fam["role"] == "dev"]
    target = split["summary"]["dev_target_positions_max3"]
    assert 0 < sum(fam["counts"]["positions_max3"] for fam in dev) <= target


def test_holdout_is_unexposed_and_2027_is_a_bare_slot() -> None:
    split = _load(fs.SPLIT)
    for fam in split["families"]:
        unexposed = fam["exposure"]["status"] == "unexposed-per-ledger"
        assert (fam["role"] == "test") == (fam["pool"] and unexposed), fam["family_id"]
        assert (fam["holdout_tier"] == "primary") == (fam["role"] == "test")
        assert "2027" not in fam["years"]
    assert split["reserved"] == [
        {
            "slot": "sealed-2027",
            "role": "test",
            "holdout_tier": "primary",
            "status": fs.SEALED_SLOT,
        }
    ]


def test_no_ledger_entry_exposes_a_test_family() -> None:
    split = _load(fs.SPLIT)
    tests = [fam for fam in split["families"] if fam["role"] == "test"]
    sentences = {sid for fam in tests for sid in fam["sentence_ids"]}
    sections = {key for fam in tests for key in fam["sections"]}
    for entry in _load(fs.LEDGER)["entries"]:
        assert not sentences & set(entry.get("sentence_ids", [])), entry["at"]
        assert not sections & set(entry.get("sections", [])), entry["at"]
