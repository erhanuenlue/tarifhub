"""Offline tests for the Z3 dev comparison report (scripted answers, synthetic dev items)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import extractor_dataset as ds
import extractor_dev_report as dr

DEV_IDS = ("2022-07-01/p6/n56", "2025-01-01/p3/n15", "2022-07-01/p5/n34")


def item(sentence_id: str, gold: list[ce.ChangeRecord], group: str) -> dict:
    sentence = "Die Position 1234.56 wird angepasst, da es nötig ist."
    return {
        "sentence_id": sentence_id,
        "family_id": group.split("|", maxsplit=1)[0],
        "role": "dev",
        "group": group,
        "edition": "2022-07-01",
        "sentence": sentence,
        "codes": ["1234.56"],
        "primary": True,
        "negative": not gold,
        "gold": [g.to_json() for g in gold],
        "provenance": [],
        "target": ce.target_json(gold),
    }


GOLD = ce.ChangeRecord(
    "1234.56", ("text",), "2022-07-01", None, None, (0, 35), (37, 52)
)
ITEMS = [
    item(DEV_IDS[0], [GOLD], "F-8504b30e3477|2022"),
    item(DEV_IDS[1], [GOLD], "F-ef8e42c180d9|2025"),
    item(DEV_IDS[2], [], "F-f5a014432ede|2022"),
]


def write_answers(path: Path, texts: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(
            json.dumps(
                {
                    "sentence_id": i["sentence_id"],
                    "text": t,
                    "finish_reason": "stop",
                    "wall_s": 0.5,
                }
            )
            + "\n"
            for i, t in zip(ITEMS, texts, strict=True)
        ),
        encoding="utf-8",
    )


def test_report_compares_base_adapters_and_regex(tmp_path: Path) -> None:
    empty = '{"aenderungen":[]}'
    write_answers(tmp_path / "base" / "dev-answers.jsonl", [empty, "kaputt", empty])
    for seed in range(3):
        write_answers(
            tmp_path / f"adapter-seed-{seed}" / "dev-answers.jsonl",
            [ITEMS[0]["target"], ITEMS[1]["target"], empty],
        )
    report = dr.build_report(ITEMS, tmp_path, seeds=(0, 1, 2))
    primary = report["arms"]["adapter-seed-1"]["primary"]
    assert primary["field_accuracy"]["overall"] == 1.0 and primary["n_gold"] == 2
    assert report["arms"]["base"]["primary"]["validity"]["contract_valid"] == 2
    assert report["arms"]["regex"]["primary"]["position"]["recall"] == 1.0
    assert report["h2_rule_on_dev"]["verdict"] == "nicht entscheidbar"
    groups = report["paired_by_group"]
    assert (
        groups["F-8504b30e3477|2022"]["adapter_mean_minus_base"]["field_accuracy"]
        == 1.0
    )
    assert report["predicted_kinds"]["adapter-seed-0"] == {"text": 2}
    assert report["predicted_kinds"]["base"] == {}


def test_report_refuses_a_non_dev_item(tmp_path: Path) -> None:
    train = item("2023-11-01/p4/n32", [GOLD], "F-0a8b8a068359|2023")
    with pytest.raises(ds.RoleRefused):
        dr.build_report([*ITEMS, train], tmp_path, seeds=(0, 1, 2))


def test_lenient_reading_only_wraps_a_string_art() -> None:
    text = (
        '{"aenderungen":[{"position":"1234.56","art":"text","gueltig_ab":"2022-07-01",'
        '"tp_alt":null,"tp_neu":null,"beleg":[0,35],"begruendung":null}]}'
    )
    assert json.loads(dr.lenient_art(text))["aenderungen"][0]["art"] == ["text"]
    assert dr.lenient_art("kein JSON") == "kein JSON"
    assert json.loads(dr.lenient_art('{"aenderungen":[]}')) == {"aenderungen": []}


def test_report_carries_the_lenient_diagnostic_apart(tmp_path: Path) -> None:
    string_art = ITEMS[0]["target"].replace('["text"]', '"text"')
    empty = '{"aenderungen":[]}'
    write_answers(tmp_path / "base" / "dev-answers.jsonl", [string_art, empty, empty])
    for seed in range(3):
        write_answers(
            tmp_path / f"adapter-seed-{seed}" / "dev-answers.jsonl",
            [empty, empty, empty],
        )
    report = dr.build_report(ITEMS, tmp_path, seeds=(0, 1, 2))
    assert (
        report["arms"]["base"]["primary"]["validity"]["contract_valid"] == 2
    )  # strict, frozen
    lenient = report["lenient_art_diagnostic"]["base"]
    assert (
        lenient["validity"]["contract_valid"] == 3
        and lenient["position"]["matched"] == 1
    )
