"""Deterministic diff of consecutive BAG AL full lists (German sheet).

Usage: python -I workbook_diff.py <out.json> <edition>=<xlsx> ...  (in edition order)
Reads the 'Deutsch' sheet, header row with 'Pos.-Nr.' in column B within the first 10 rows.
"""

import json
import re
import sys
import unicodedata
from decimal import Decimal, InvalidOperation
from openpyxl import load_workbook

TEXT = [
    "Bezeichnung",
    "Limitationen",
    "Analysentechnik",
    "Probenmaterial",
    "Resultat",
    "Anwendungen pro Primärprobe",
    "Bemerkungen",
    "Kumulierbarkeit",
]
CODE = re.compile(r"^\d{4}\.\d{2}$")


def fold(v):
    if v is None:
        return ""
    return " ".join(unicodedata.normalize("NFC", str(v)).split())


def tp(v):
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    try:
        d = Decimal(str(v).strip().replace(",", ".")).normalize()
        return format(d, "f")
    except InvalidOperation:
        return "TEXT:" + fold(v)


def code_of(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        s = f"{v:.2f}"
    else:
        s = fold(v)
    return s if CODE.match(s) else None


def read(path):
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb["Deutsch"]
    header = None
    rows = {}
    dup = 0
    dups = set()
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        cells = list(row)
        if header is None:
            if i < 10 and len(cells) > 1 and fold(cells[1]) == "Pos.-Nr.":
                header = [fold(c) for c in cells]
            continue
        c = code_of(cells[1] if len(cells) > 1 else None)
        if c is None:
            continue
        rec = {
            h: cells[j] if j < len(cells) else None for j, h in enumerate(header) if h
        }
        if c in rows:
            dup += 1
            dups.add(c)
        rows[c] = rec
    wb.close()
    return header, rows, dup, dups


args = sys.argv[2:]
eds = [a.split("=", 1) for a in args]
read_all = {}
for ed, p in eds:
    read_all[ed] = read(p)
pairs = []
for (e0, _), (e1, _) in zip(eds, eds[1:]):
    h0, r0, d0, x0 = read_all[e0]
    h1, r1, d1, x1 = read_all[e1]
    excluded = sorted(x0 | x1)  # a code listed twice in a workbook is not compared
    added = sorted(set(r1) - set(r0))
    removed = sorted(set(r0) - set(r1))
    common = sorted((set(r0) & set(r1)) - set(excluded))
    tp_changed = []
    text_changed = {k: [] for k in TEXT}
    for c in common:
        a, b = tp(r0[c].get("TP")), tp(r1[c].get("TP"))
        if a != b:
            tp_changed.append({"code": c, "from": str(a), "to": str(b)})
        for k in TEXT:
            if k in r0[c] and k in r1[c] and fold(r0[c][k]) != fold(r1[c][k]):
                text_changed[k].append(c)
    other_cols = [
        h
        for h in h1
        if h
        and h not in TEXT
        and h
        not in (
            "Pos.-Nr.",
            "TP",
            "Kapitel / Unterkapitel",
            "Aufnahme (Datum)",
            "letzte Änderung (Datum)",
        )
    ]
    other_changed = sorted(
        {
            c
            for c in common
            for k in other_cols
            if k in r0[c] and k in r1[c] and fold(r0[c][k]) != fold(r1[c][k])
        }
    )
    any_changed = sorted(
        set(x["code"] for x in tp_changed)
        | {c for v in text_changed.values() for c in v}
        | set(other_changed)
    )
    pairs.append(
        {
            "from": e0,
            "to": e1,
            "positions_from": len(r0),
            "positions_to": len(r1),
            "duplicates": [d0, d1],
            "headers_equal": h0 == h1,
            "duplicates_excluded": excluded,
            "added": added,
            "removed": removed,
            "tp_changed": tp_changed,
            "text_changed": text_changed,
            "other_columns_changed": other_changed,
            "any_changed_common": any_changed,
            "new_tp": {c: str(tp(r1[c].get("TP"))) for c in added},
            "designation_to": {
                c: fold(r1[c].get("Bezeichnung"))
                for c in set(added)
                | set(x["code"] for x in tp_changed)
                | set(text_changed["Bezeichnung"])
                | set(text_changed["Limitationen"])
            },
            "designation_from_removed": {
                c: fold(r0[c].get("Bezeichnung")) for c in removed
            },
        }
    )
json.dump(pairs, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
print(
    json.dumps(
        [
            {
                k: (
                    len(v)
                    if isinstance(v, list)
                    else (
                        {kk: len(vv) for kk, vv in v.items()}
                        if k == "text_changed"
                        else v
                    )
                )
                for k, v in p.items()
                if k not in ("new_tp", "designation_to", "designation_from_removed")
            }
            for p in pairs
        ],
        ensure_ascii=False,
    )
)
