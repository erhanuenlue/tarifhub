"""Offline tests for the check of the unchanged positions over the three language sheets."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extractor_sheet_check as sc

HEADERS = {
    "Deutsch": ("Kapitel", "Pos.-Nr.", "TP", "Limitationen", "letzte Änderung (Datum)"),
    "Français": ("Chapitre", "No. Pos.", "PT", "Limitation", "Dernière modification (date)"),
    "Italiano": ("Capitoli", "No. pos.", "PT", "Limitazioni", "Ultima modifica (data)"),
}


def workbook(path: Path, cells: dict[str, dict[str, tuple]]) -> Path:
    wb = Workbook()
    wb.remove(wb.active)
    for sheet, header in HEADERS.items():
        ws = wb.create_sheet(sheet)
        ws.append(["Titel"])
        ws.append(list(header))
        for code, (tp, text, day) in cells[sheet].items():
            ws.append(["1", float(code), tp, text, day])
    wb.save(path)
    return path


@pytest.fixture
def lists(tmp_path: Path) -> tuple[Path, Path]:
    old = {s: {"1111.10": (5, "a", 1), "2222.20": (7, "b", 1)} for s in HEADERS}
    new = {s: dict(rows) for s, rows in old.items()}
    new["Deutsch"]["1111.10"] = (5, "a ", 2)  # a date and a space are no change
    new["Italiano"]["2222.20"] = (7, "b corretto", 1)
    return workbook(tmp_path / "old.xlsx", old), workbook(tmp_path / "new.xlsx", new)


def test_a_change_in_one_language_is_found(lists: tuple[Path, Path]) -> None:
    old, new = (sc.read_workbook(p) for p in lists)
    assert sc.compare(old, new, "1111.10") == {
        "Deutsch": [],
        "Français": [],
        "Italiano": [],
    }
    assert sc.compare(old, new, "2222.20") == {
        "Deutsch": [],
        "Français": [],
        "Italiano": ["Limitazioni"],
    }


def test_a_position_only_one_list_holds_is_named(lists: tuple[Path, Path]) -> None:
    old, new = (sc.read_workbook(p) for p in lists)
    del old["Français"]["rows"]["1111.10"]
    assert sc.compare(old, new, "1111.10")["Français"] == ["neu"]
    assert sc.compare(new, old, "1111.10")["Français"] == ["gestrichen"]
    del new["Français"]["rows"]["1111.10"]
    assert sc.compare(old, new, "1111.10")["Français"] == ["fehlt in beiden"]


def test_only_named_unchanged_positions_of_train_and_dev_are_checked() -> None:
    items = [
        {
            "sentence_id": "x/p1/n1",
            "pair": "2022-02-01->2022-08-01",
            "codes": ["1111.10", "2222.20"],
            "gold": [{"position": "2222.20"}],
            "role": "train",
            "primary": True,
        }
    ]
    assert sc.unchanged(items) == [
        {
            "satz_id": "x/p1/n1",
            "paar": "2022-02-01->2022-08-01",
            "position": "1111.10",
            "benutzt": True,
        }
    ]
