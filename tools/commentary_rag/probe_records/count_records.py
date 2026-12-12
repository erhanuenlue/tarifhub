"""Gate commentary mentions on amendment membership and count extractor records.

Usage: python3 -I count_records.py <derived dir>
Reads workbook-diff.json, commentary-mentions.json, amendment-sheets.json; writes records.json, counts.json.
"""

# ruff: noqa: E731, E741
import json
import re
import sys
from collections import defaultdict
from decimal import Decimal

D = sys.argv[1]
diff = {p["to"]: p for p in json.load(open(f"{D}/workbook-diff.json"))}
cm = json.load(open(f"{D}/commentary-mentions.json"))
sheets = json.load(open(f"{D}/amendment-sheets.json"))


def folder(path):
    return path.split("raw/")[1].split("/")[0]


sheet_codes = defaultdict(dict)  # amendment folder -> code -> values
for doc in sheets:
    for s in doc["sheets"]:
        sheet_codes[folder(doc["path"])].setdefault(s["code"], s["values"])

AMEND = {  # commentary source -> amendment folders of that edition
    "2021-02-01": ["2021-02-01"],
    "2021-07-01": ["2021-07-01"],
    "2022-01-01": ["2022-01-01", "2022-02-01"],
    "2022-07-01": ["2022-07-01"],
    "2022-08-01": ["2022-08-01"],
    "2023-01-01": ["2023-01-01"],
    "2023-01-01-urgent": ["2023-01-01-urgent"],
    "2023-03-01": ["2023-03-01"],
    "2023-07-01": ["2023-07-01"],
    "2023-11-01": ["2023-11-01"],
    "2024-01-01": ["2024-01-01"],
    "2024-07-01": ["2024-07-01"],
    "2025-01-01": ["2025-01-01"],
    "2025-07-01": ["2025-07-01"],
    "2026-01-01": ["2026-01-01"],
    "2026-07-01": ["2026-07-01"],
}
SHARED = {
    "2022-07-01": ["2022-08-01"],
    "2023-01-01": ["2023-01-01-urgent"],
    "2023-01-01-urgent": ["2023-01-01"],
}
TOC = re.compile(r"\.{5,}|Inhaltsverzeichnis")


def dec(x):
    return Decimal(str(x).replace(",", "."))


records, dropped = [], defaultdict(int)
for m in cm["mentions"]:
    if TOC.search(m["sentence"]):
        dropped["toc"] += 1
        continue
    src, code = m["source"], m["code"]
    own = [sheet_codes[f].get(code) for f in AMEND[src] if code in sheet_codes[f]]
    others = [f for f in SHARED.get(src, []) if code in sheet_codes[f]]
    kept, note = [], []
    for kind, a, b in m["labels"]:
        if kind == "removed_position":
            kept.append([kind, a, b])
            note.append("removed: not gated")
            continue
        if not own:
            dropped["label_without_own_sheet"] += 1
            continue
        if src == "2022-07-01" and kind == "tp_change":
            vals = own[0]
            if len(vals) == 1 and dec(vals[0]) == dec(a):
                dropped["tp_change_of_2022_08_cut"] += 1
                continue
        if others:
            kept.append([kind, a, b, "nicht trennbar"])
            continue
        kept.append([kind, a, b])
    rec = dict(m)
    rec["labels"] = kept
    rec["own_sheet"] = bool(own)
    records.append(rec)


def coarse(kind):
    return (
        "text_change" if kind.startswith("text_") or kind == "other_columns" else kind
    )


test = lambda s: s.startswith("2026")
lab = [
    r for r in records if any(len(l) == 3 for l in r["labels"])
]  # at least one separable label
test_codes = {r["code"] for r in lab if test(r["source"])}


def units(rs):
    return {
        "records": len(rs),
        "positions": len({(r["source"], r["code"]) for r in rs}),
        "sentences": len({r["sentence_id"] for r in rs}),
        "codes": len({r["code"] for r in rs}),
    }


out = {"dropped": dict(dropped)}
out["all"] = units(lab)
out["train"] = units([r for r in lab if not test(r["source"])])
out["test"] = units([r for r in lab if test(r["source"])])
out["train_no_2026_codes"] = units(
    [r for r in lab if not test(r["source"]) and r["code"] not in test_codes]
)
out["train_max3_codes"] = units(
    [r for r in lab if not test(r["source"]) and r["codes_in_sentence"] <= 3]
)
out["test_max3_codes"] = units(
    [r for r in lab if test(r["source"]) and r["codes_in_sentence"] <= 3]
)
out["train_no_2026_codes_max3"] = units(
    [
        r
        for r in lab
        if not test(r["source"])
        and r["code"] not in test_codes
        and r["codes_in_sentence"] <= 3
    ]
)
out["named_unchanged_or_unseparable"] = units(
    [r for r in records if not any(len(l) == 3 for l in r["labels"])]
)

per_source, per_family = {}, {}
for key, fn in (
    ("source", lambda r: r["source"]),
    (
        "family",
        lambda r: (
            r["source"],
            r["section"] if not r["section"].startswith("0 ") else "nicht gegliedert",
        ),
    ),
):
    groups = defaultdict(list)
    for r in lab:
        groups[fn(r)].append(r)
    table = {}
    for g, rs in sorted(groups.items()):
        kinds = defaultdict(set)
        for r in rs:
            for l in r["labels"]:
                if len(l) == 3:
                    kinds[coarse(l[0])].add(r["code"])
        u = units(rs)
        u["kinds_positions"] = {k: len(v) for k, v in sorted(kinds.items())}
        u["positions_without_2026_codes"] = len(
            {(r["source"], r["code"]) for r in rs if r["code"] not in test_codes}
        )
        u["max_codes_per_sentence"] = max(r["codes_in_sentence"] for r in rs)
        table[" / ".join(g) if isinstance(g, tuple) else g] = u
    out["per_" + key] = table

# regex baseline (_PAIR) on the same sentences
tp = [r for r in lab if any(l[0] == "tp_change" and len(l) == 3 for l in r["labels"])]
hit = exact_single = none = wrong = 0
for r in tp:
    l = next(l for l in r["labels"] if l[0] == "tp_change")
    pairs = [(dec(a), dec(b)) for a, b in r["regex_pairs"]]
    if not pairs:
        none += 1
    elif (dec(l[1]), dec(l[2])) in pairs:
        hit += 1
        if len(pairs) == 1 and r["codes_in_sentence"] == 1:
            exact_single += 1
    else:
        wrong += 1
sent_pairs = {r["sentence_id"]: r["regex_pairs"] for r in records if r["regex_pairs"]}
tp_sents = {r["sentence_id"] for r in tp}
out["regex_baseline"] = {
    "tp_change_records": len(tp),
    "tp_change_positions": len({(r["source"], r["code"]) for r in tp}),
    "tp_positions_train": len(
        {(r["source"], r["code"]) for r in tp if not test(r["source"])}
    ),
    "tp_positions_test": len(
        {(r["source"], r["code"]) for r in tp if test(r["source"])}
    ),
    "pair_found_and_correct": hit,
    "pair_correct_single_code_single_pair": exact_single,
    "no_pair_in_sentence": none,
    "pair_found_but_wrong": wrong,
    "sentences_with_pair": len(sent_pairs),
    "sentences_with_pair_but_no_tp_record": len(set(sent_pairs) - tp_sents),
}
json.dump(records, open(f"{D}/records.json", "w"), ensure_ascii=False, indent=1)
json.dump(out, open(f"{D}/counts.json", "w"), ensure_ascii=False, indent=1)
print(
    json.dumps(
        {k: v for k, v in out.items() if not k.startswith("per_")},
        ensure_ascii=False,
        indent=1,
    )
)
