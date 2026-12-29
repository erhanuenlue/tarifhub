"""The unchanged positions of the Z3 training and development rows in all three language sheets.

The list diff behind the labels (``probe_records/workbook_diff.py``) reads the sheet "Deutsch" only. This
check takes every position a train or dev sentence names and V1 calls unchanged and compares its row
between the two full lists of its label in "Deutsch", "Français" and "Italiano": every column with the same
header in both lists, without the chapter and the two date columns, text NFC with folded spaces.
It writes sentence IDs, positions and column names, never a sentence or a cell.

    uv run --project services/ingestion --no-sync python tools/commentary_rag/extractor_sheet_check.py \\
        --data <V1 dataset dir> --raw <folder of build_records.py fetch> --out <report.json>
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extractor_dataset as ds

HERE = Path(__file__).resolve().parent
INPUTS = HERE / "probe_records" / "inputs.json"
SHEETS = ("Deutsch", "Français", "Italiano")
_CODE_HEADER = re.compile(r"(?:Pos\.-Nr\.|No\. pos\.)", re.IGNORECASE)
_DATE_HEADER = re.compile(r"\((?:Datum|date|data)\)")
_CODE = re.compile(r"\d{4}\.\d{2}")
ABSENT = "fehlt in beiden"


def fold(value: object) -> str:
    """A cell as text: NFC, whitespace folded, empty for None."""

    if value is None:
        return ""
    return " ".join(unicodedata.normalize("NFC", str(value)).split())


def read_workbook(
    path: Path, sheets: Sequence[str] = SHEETS
) -> dict[str, dict]:
    """Per language sheet its header and its rows by position code."""

    book = load_workbook(path, read_only=True, data_only=True)
    out = {}
    for sheet in sheets:
        header, rows = None, {}
        for cells in book[sheet].iter_rows(values_only=True):
            if header is None:
                if len(cells) > 1 and _CODE_HEADER.fullmatch(fold(cells[1])):
                    header = [fold(c) for c in cells]
                continue
            value = cells[1] if len(cells) > 1 else None
            code = f"{value:.2f}" if isinstance(value, (int, float)) else fold(value)
            if _CODE.fullmatch(code):
                rows.setdefault(code, []).append([fold(c) for c in cells])
        if header is None:
            raise ValueError(f"{path}: no header row in {sheet}")
        out[sheet] = {"header": header, "rows": rows}
    book.close()
    return out


def compare(old: dict, new: dict, code: str) -> dict[str, list[str]]:
    """Per sheet the headers of the columns that differ for ``code`` (empty: equal)."""

    out = {}
    for sheet in SHEETS:
        before, after = (
            [_columns(s[sheet]["header"], r) for r in s[sheet]["rows"].get(code, [])]
            for s in (old, new)
        )
        if not before or not after:
            out[sheet] = [
                "neu" if after else "gestrichen" if before else ABSENT
            ]
        elif len(before) != 1 or len(after) != 1:
            out[sheet] = [] if before == after else ["mehrfach geführt"]
        else:
            (a,), (b,) = before, after
            out[sheet] = [h for h in a if h in b and a[h] != b[h]]
    return out


def unchanged(items: Sequence[dict]) -> list[dict]:
    """Each position a sentence names and V1 calls unchanged, with the list pair of its label."""

    return [
        {
            "satz_id": i["sentence_id"],
            "paar": i["pair"],
            "position": code,
            "benutzt": ds.used_label(i),
        }
        for i in items
        for code in i["codes"]
        if code not in {g["position"] for g in i["gold"]}
    ]


def main(argv: list[str] | None = None) -> int:
    """CLI: compare and write the report."""

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    guard = ds.RoleGuard(ds.load_split())
    items = [
        json.loads(line)
        for role in ds.DATASET_ROLES
        for line in (args.data / f"{role}.jsonl").read_text("utf-8").splitlines()
    ]
    for item in items:
        guard.require(item["sentence_id"], ds.DATASET_ROLES)
    lists = {
        e["edition"]: e
        for e in json.loads(INPUTS.read_text(encoding="utf-8"))["full_lists"]
    }
    books: dict[str, dict] = {}
    rows = unchanged(items)
    for row in rows:
        pair = row["paar"].split("->")
        for edition in pair:
            if edition not in books:
                path = args.raw / edition / lists[edition]["name"]
                if ds.sha256_file(path) != lists[edition]["sha256"]:
                    raise ds.RecordsMismatch(f"{path} is not the pinned full list")
                books[edition] = read_workbook(path)
        differs = compare(*(books[e] for e in pair), row["position"])
        row["verschieden"] = {s: columns for s, columns in differs.items() if columns}
    report = {
        "format": "tarifhub-z3-v2-sheets/1",
        "geprueft": len(rows),
        **dict(Counter(_result(r) for r in rows)),
        "zeilen": rows,
    }
    args.out.write_text(
        json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print({k: v for k, v in report.items() if k != "zeilen"})
    return 0


def _result(row: dict) -> str:
    if not row["verschieden"]:
        return "gleich_in_allen_drei"
    absent = all(row["verschieden"].get(s) == [ABSENT] for s in SHEETS)
    return "in_keiner_liste" if absent else "verschieden"


def _columns(header: Sequence[str], row: Sequence[str]) -> dict[str, str]:
    return {
        h: row[k] if k < len(row) else ""
        for k, h in enumerate(header)
        if k and h and not _DATE_HEADER.search(h)
    }


if __name__ == "__main__":
    raise SystemExit(main())
