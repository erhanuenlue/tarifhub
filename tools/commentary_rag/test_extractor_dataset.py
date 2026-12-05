"""Offline tests for the Z3 dataset: frozen split, role guard, gold rules and reproducibility.

Fixtures are synthetic records keyed on real sentence IDs of the vendored split, so the role
guard is tested against the frozen family assignment. Only train-family sentences carry real
text (M3, M5 and M8 of the P13 dev set, now train); dev, test and 2026 IDs carry placeholder
text, so no held-out sentence is in this file.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import extractor_dataset as ds

M3 = (
    "Die Position 1734.01 bleibt noch bis zum 31. Dezember 2024 für den Ausschluss eines "
    "Myokardinfarkts ohne ST-Streckenhebung zu 29.1 Taxpunkten verrechenbar, jedoch nur bei "
    "Symptomen, die seit mehr als 6 Stunden auftreten, dies in Verbindung mit einem völlig normalen "
    "Elektrokardiogramm (EKG) und einem schwachen Verdacht auf einen akuten Myokardinfarkt."
)
M5 = (
    "2.4 Position 1749.00 «Vitamin B12 bzw. Cobalamin»: Evaluation von Einschränkungen zur "
    "Kostenübernahme Die Anzahl der Bestimmungen des Vitamin B12 Spiegels in der Schweiz ist, ohne "
    "klar erkennbare Änderung der medizinischen Notwendigkeit, stark angestiegen."
)
M8 = "Die Position 1562.00 «Metanephrin plus Normetanephrin, frei und konjugiert» ist veraltet."

TRAIN_M3, TRAIN_M5, TRAIN_M8 = (
    "2023-11-01/p4/n32",
    "2023-01-01/p4/n27",
    "2022-07-01/p4/n23",
)
DEV_ID = "2022-07-01/p6/n56"  # family F-8504b30e3477
TEST_ID = "2023-01-01/p5/n47"  # family F-107c3a7400b6, primary holdout
EXCLUDED_ID = "2026-07-01/p3/n23"  # a 2026 family


def row(
    sentence_id: str,
    sentence: str,
    code: str,
    labels: list,
    *,
    source: str | None = None,
) -> dict:
    """One probe record (sentence x code) in the shape of finetune-probe/derived/records.json."""

    source = source or sentence_id.split("/", maxsplit=1)[0]
    return {
        "source": source,
        "pair": f"x->{source[:10]}",
        "page": 4,
        "section": "2.1 Abschnitt",
        "code": code,
        "codes_in_sentence": 1,
        "labels": labels,
        "regex_pairs": [],
        "sentence_chars": len(sentence),
        "sentence_id": sentence_id,
        "sentence": sentence,
        "own_sheet": True,
    }


def fixture_records() -> list[dict]:
    dev_text = "Die Limitation der Position 1234.56 wird angepasst, da neue Leitlinien vorliegen."
    return [
        row(
            TRAIN_M3,
            M3,
            "1734.01",
            [
                ["tp_change", "43.7", "29.1"],
                ["text_limitationen", None, None],
                ["text_other", None, None],
            ],
        ),
        row(TRAIN_M5, M5, "1749.00", [], source="2023-01-01"),
        row(TRAIN_M8, M8, "1562.00", [["removed_position", None, None]]),
        row(DEV_ID, dev_text, "1234.56", [["text_limitationen", None, None]]),
        row(
            TEST_ID,
            "Platzhalter 1111.11 eines Testsatzes.",
            "1111.11",
            [["text_other", None, None]],
        ),
        row(
            EXCLUDED_ID,
            "Platzhalter 2222.22 von 2026.",
            "2222.22",
            [["tp_change", "1", "2"]],
        ),
    ]


@pytest.fixture(scope="module")
def guard() -> ds.RoleGuard:
    return ds.RoleGuard(ds.load_split())


def test_split_is_the_frozen_one() -> None:
    assert hashlib.sha256((ds.SPLIT_DIR / "split.json").read_bytes()).hexdigest() == (
        "01c8f767473fe89994a57cd65c19ab1fe2d69d378b11b4cf52d17f3fc8fa1e7c"
    )
    assert (
        ds.SPLIT_SHA256
        == "01c8f767473fe89994a57cd65c19ab1fe2d69d378b11b4cf52d17f3fc8fa1e7c"
    )


def test_a_tampered_split_is_refused(tmp_path: Path) -> None:
    shutil.copy(ds.SPLIT_DIR / "split.json", tmp_path / "split.json")
    data = (tmp_path / "split.json").read_bytes()
    (tmp_path / "split.json").write_bytes(data.replace(b'"dev"', b'"train"', 1))
    with pytest.raises(ds.SplitMismatch):
        ds.load_split(tmp_path)


def test_records_must_be_the_pinned_probe_records(tmp_path: Path) -> None:
    path = tmp_path / "records.json"
    path.write_text(json.dumps(fixture_records()), encoding="utf-8")
    with pytest.raises(ds.RecordsMismatch):
        ds.load_records(path)


def test_role_guard_follows_the_frozen_families(guard: ds.RoleGuard) -> None:
    assert (
        guard.role(TRAIN_M3) == "train" and guard.family(TRAIN_M3) == "F-0a8b8a068359"
    )
    assert guard.role(DEV_ID) == "dev"
    assert guard.role(TEST_ID) == "test"
    assert guard.role(EXCLUDED_ID) == "excluded"
    assert guard.role("2099-01-01/p1/n1") == "unassigned"
    assert guard.require(DEV_ID, {"train", "dev"}) == "F-8504b30e3477"
    for sentence_id in (TEST_ID, EXCLUDED_ID, "2099-01-01/p1/n1"):
        with pytest.raises(ds.RoleRefused):
            guard.require(sentence_id, {"train", "dev"})


def test_test_and_2026_sentences_never_reach_the_dataset(guard: ds.RoleGuard) -> None:
    items = ds.build_items(fixture_records(), guard, ("train", "dev"))
    ids = {item["sentence_id"] for item in items}
    assert ids == {TRAIN_M3, TRAIN_M5, TRAIN_M8, DEV_ID}
    assert {item["role"] for item in items} == {"train", "dev"}
    with pytest.raises(ds.RoleRefused):
        ds.build_items(fixture_records(), guard, ("train", "test"))
    with pytest.raises(ds.RoleRefused):
        ds.build_items(fixture_records(), guard, ("excluded",))


def test_records_after_2026_are_refused(guard: ds.RoleGuard) -> None:
    sealed = row("2027-01-01/p1/n1", "Platzhalter 3333.33.", "3333.33", [])
    with pytest.raises(ds.SealedRecord):
        ds.build_items([*fixture_records(), sealed], guard, ("train",))


def test_m3_calibration_numbers_only_as_stated(guard: ds.RoleGuard) -> None:
    (item,) = [
        i
        for i in ds.build_items(fixture_records(), guard, ("train",))
        if i["sentence_id"] == TRAIN_M3
    ]
    (gold,) = item["gold"]
    assert gold["position"] == "1734.01" and gold["art"] == ["tarif", "text"]
    assert gold["gueltig_ab"] == "2023-11-01"
    assert (gold["tp_alt"], gold["tp_neu"]) == (None, "29.1")  # 43.7 only in the diff
    assert M3[slice(*gold["beleg"])] == (
        "Die Position 1734.01 bleibt noch bis zum 31. Dezember 2024 für den Ausschluss eines "
        "Myokardinfarkts ohne ST-Streckenhebung zu 29.1 Taxpunkten verrechenbar"
    )
    assert gold["begruendung"] is None
    (source,) = item["provenance"]
    assert source["tp_alt"] == "nur im Diff" and source["tp_neu"] == "im Satz"
    assert source["art"] == "Diff" and source["gueltig_ab"] == "Fassung"
    assert source["art_im_satz"] == {"tarif": True, "text": False}


def test_m8_calibration_removal_from_the_diff_reason_from_the_sentence(
    guard: ds.RoleGuard,
) -> None:
    (item,) = [
        i
        for i in ds.build_items(fixture_records(), guard, ("train",))
        if i["sentence_id"] == TRAIN_M8
    ]
    (gold,) = item["gold"]
    assert (
        gold["art"] == ["gestrichen"]
        and gold["tp_alt"] is None
        and gold["tp_neu"] is None
    )
    assert M8[slice(*gold["beleg"])] == M8
    assert "ist veraltet" in M8[slice(*gold["begruendung"])]
    assert item["provenance"][0]["art_im_satz"] == {"gestrichen": False}


def test_a_named_unchanged_position_is_a_negative(guard: ds.RoleGuard) -> None:
    (item,) = [
        i
        for i in ds.build_items(fixture_records(), guard, ("train",))
        if i["sentence_id"] == TRAIN_M5
    ]
    assert (
        item["negative"]
        and item["gold"] == []
        and item["target"] == '{"aenderungen":[]}'
    )


def test_an_inseparable_label_drops_the_sentence(guard: ds.RoleGuard) -> None:
    records = fixture_records()
    records[2] = row(
        TRAIN_M8, M8, "1562.00", [["text_other", None, None, "nicht trennbar"]]
    )
    items = ds.build_items(records, guard, ("train",))
    assert TRAIN_M8 not in {i["sentence_id"] for i in items}
    assert ds.counts(items, records, guard)["train"]["inseparable_sentences"] == 1


def test_target_is_the_rendered_gold(guard: ds.RoleGuard) -> None:
    for item in ds.build_items(fixture_records(), guard, ("train", "dev")):
        records = [ce.ChangeRecord.from_json(g) for g in item["gold"]]
        assert item["target"] == ce.target_json(records)


@pytest.mark.parametrize(
    ("sentence", "code", "expected"),
    [
        (
            "Die Position 1234.56 wird gestrichen, weil sie veraltet ist.",
            "1234.56",
            "Die Position 1234.56 wird gestrichen",
        ),
        (
            "Positionen 1234.56 und 1234.57 «Name, lang»: Verlängerung der Evaluation, danach Ende.",
            "1234.57",
            "Positionen 1234.56 und 1234.57 «Name, lang»: Verlängerung der Evaluation",
        ),
        (
            "Basierend auf dem Tarif für 1234.56 sowie anderem, wird für 1234.56 der Tarif erhöht.",
            "1234.56",
            "wird für 1234.56 der Tarif erhöht.",
        ),
        (
            "Für Laboratorien (Position 1234.56, siehe oben) gilt Neues.",
            "1234.56",
            "Für Laboratorien (Position 1234.56, siehe oben) gilt Neues.",
        ),
    ],
)
def test_evidence_span_rule(sentence: str, code: str, expected: str) -> None:
    assert sentence[slice(*ds.evidence_span(sentence, code))] == expected


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        (
            "Die Position 1234.56 wird gestrichen, weil sie veraltet ist.",
            "weil sie veraltet ist.",
        ),
        (
            "Um eine Fehlverrechnung zu verhindern, wird 1234.56 angepasst.",
            "Um eine Fehlverrechnung zu verhindern",
        ),
        ("Der Tarif von 1234.56 wird um 5 TP gesenkt.", None),
        ("Sie wird daher aus der Position 1234.56 gestrichen.", None),
        ("Die Position 1234.56 ist veraltet.", "Die Position 1234.56 ist veraltet."),
        (
            "Da es Geräte gibt, werden die Positionen 1234.56 angepasst.",
            "Da es Geräte gibt",
        ),
    ],
)
def test_reason_span_rule(sentence: str, expected: str | None) -> None:
    span = ds.reason_span(sentence)
    assert (sentence[slice(*span)] if span else None) == expected


def test_dataset_is_byte_identical_on_two_runs(
    guard: ds.RoleGuard, tmp_path: Path
) -> None:
    first = ds.write_dataset(fixture_records(), guard, tmp_path / "a", ("train", "dev"))
    second = ds.write_dataset(
        fixture_records(), guard, tmp_path / "b", ("train", "dev")
    )
    assert first == second
    assert sorted(first) == ["counts.json", "dev.jsonl", "train.jsonl"]
    for name in first:
        assert (tmp_path / "a" / name).read_bytes() == (
            tmp_path / "b" / name
        ).read_bytes()


def test_counts_group_related_revisions_by_family_and_year(guard: ds.RoleGuard) -> None:
    records = fixture_records()
    items = ds.build_items(records, guard, ("train", "dev"))
    train = ds.counts(items, records, guard)["train"]
    # M3 (2023) and M8 (2022) are different families; M5 is a third family, a negative
    assert train["sentences"] == 3 and train["negative_sentences"] == 1
    assert train["gold_entries"] == 2 and train["records"] == 2
    assert (
        train["independent_groups"] == 2
    )  # groups with gold: F-0a8b..|2023, F-aae6..|2022
    assert train["support"] == {"tarif": 1, "neu": 0, "gestrichen": 1, "text": 1}
    assert train["tp_values"] == {"im Satz": 1, "nur im Diff": 1}


def test_check_sheet_marks_nothing_checked_and_samples_by_hash(
    guard: ds.RoleGuard,
) -> None:
    items = ds.build_items(fixture_records(), guard, ("train", "dev"))
    rows = ds.check_sheet_rows(items)
    # one row per (sentence, named code): the labels M3, M8 and dev, and the negative M5
    assert [(r["satz_id"], r["label"]) for r in rows] == [  # sorted by sentence ID
        (TRAIN_M8, "Aenderung"),
        (DEV_ID, "Aenderung"),
        (TRAIN_M5, "keine Aenderung"),
        (TRAIN_M3, "Aenderung"),
    ]
    assert all(r["geprueft_von"] == "" and r["urteil"] == "" for r in rows)
    assert (
        sum(r["stichprobe_20_prozent"] == "ja" for r in rows) == 2
    )  # ceil(20 % of 3), of 1
    sampled = {r["label"] for r in rows if r["stichprobe_20_prozent"] == "ja"}
    assert sampled == {"Aenderung", "keine Aenderung"}
    assert ds.check_sheet_rows(items) == rows
    assert all(r["rolle"] in {"train", "dev"} for r in rows)


def test_only_used_labels_go_to_the_check_sheet() -> None:
    assert ds.used_label({"role": "train", "primary": True})
    assert not ds.used_label(
        {"role": "train", "primary": False}
    )  # train enumerations unused
    assert ds.used_label({"role": "dev", "primary": False})
