"""Positions named by number in BAG commentary sentences, joined with the workbook diff labels.

Usage: python3 -I commentary_mentions.py <workbook-diff.json> <out.json> <source_id>=<pair_to>=<pdf> ...
Regexes _ANY_CODE and _PAIR copied verbatim from tools/commentary_rag/change_brief.py at bce31b8.
"""

import json
import re
import subprocess
import sys
import unicodedata
from collections import defaultdict

_ANY_CODE = re.compile(r"(?<![\d.])(\d{4}\.\d{2})(?!\d)")
_NUMBER = r"\d+(?:[.,]\d+)?"
_PAIR = re.compile(
    rf"\bvon ({_NUMBER}) (?:TP |Taxpunkten? )?auf ({_NUMBER}) (?:TP|Taxpunkte)\b"
)
MONTHS = (
    "Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember"
)
HEAD = re.compile(
    rf"^\s*(\d(?:\.\d{{1,2}})?)\.?\s+(?!(?:{MONTHS})\b)([A-ZÄÖÜ«„\"].{{2,}})$"
)
LONE = re.compile(r"^\s*(\d\.\d{1,2}\.?|\d\.)\s*$")
ABBR = (
    "Nr.",
    "Pos.",
    "Abs.",
    "Art.",
    "z.B.",
    "bzw.",
    "ca.",
    "Bst.",
    "lit.",
    "u.a.",
    "inkl.",
    "d.h.",
    "resp.",
    "vgl.",
    "S.",
    "Ziff.",
    "Kap.",
    "al.",
    "Dr.",
    "Prof.",
    "evtl.",
    "sog.",
    "usw.",
    "etc.",
    "Anh.",
    "gem.",
    "Fr.",
    "CHF.",
    "min.",
    "max.",
)


def norm(t):
    return " ".join(unicodedata.normalize("NFC", t).split())


def pages_of(path):
    r = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", path, "-"], capture_output=True, check=True
    )
    pages = r.stdout.decode("utf-8").split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    return pages


def sentences(text):
    out, start = [], 0
    for m in re.finditer(r"[.!?](?=\s+[A-ZÄÖÜ«„\"(])", text):
        end = m.end()
        before = text[start:end]
        last = before.split(" ")[-1]
        if (
            last in ABBR
            or re.fullmatch(r"\d{1,2}\.", last)
            or re.fullmatch(r"[A-Za-z]\.", last)
        ):
            continue
        out.append(text[start:end].strip())
        start = end
    tail = text[start:].strip()
    if tail:
        out.append(tail)
    return out


diff = {p["to"]: p for p in json.load(open(sys.argv[1]))}


def labels(pair, code):
    kinds = []
    tp = {x["code"]: x for x in pair["tp_changed"]}
    if code in tp:
        kinds.append(("tp_change", tp[code]["from"], tp[code]["to"]))
    if code in pair["added"]:
        kinds.append(("new_position", None, pair["new_tp"].get(code)))
    if code in pair["removed"]:
        kinds.append(("removed_position", None, None))
    tc = pair["text_changed"]
    if code in tc["Bezeichnung"]:
        kinds.append(("text_bezeichnung", None, None))
    if code in tc["Limitationen"]:
        kinds.append(("text_limitationen", None, None))
    if any(code in tc[k] for k in tc if k not in ("Bezeichnung", "Limitationen")):
        kinds.append(("text_other", None, None))
    if code in pair["other_columns_changed"]:
        kinds.append(("other_columns", None, None))
    return kinds


records = []
docs = []
for arg in sys.argv[3:]:
    sid, pair_to, path = arg.split("=", 2)
    pair = diff[pair_to]
    pages = pages_of(path)
    section = "0 (vor erstem Abschnitt)"
    unnumbered = True
    sent_count = 0
    for pno, page in enumerate(pages, start=1):
        blocks = defaultdict(list)
        order = []
        lines = page.split("\n")
        if sum(1 for x in lines if re.search(r"\.{5,}", x)) >= 2:
            sent_count += len(sentences(norm(page)))
            section = "0 (vor erstem Abschnitt)"
            continue
        for i, line in enumerate(lines):
            m = HEAD.match(line)
            if m and len(line) < 130:
                section = f"{m[1]} {norm(m[2])[:90]}"
                unnumbered = False
            else:
                lone = LONE.match(line)
                if lone:
                    nxt = next((x for x in lines[i + 1 : i + 4] if x.strip()), "")
                    if (
                        nxt
                        and len(nxt) < 130
                        and re.match(r"[A-ZÄÖÜ«„\"]", nxt.strip())
                        and not LONE.match(nxt)
                    ):
                        section = f"{lone[1].rstrip('.')} {norm(nxt)[:90]}"
                        unnumbered = False
            if section not in blocks:
                order.append(section)
            blocks[section].append(line)
        for sec in order:
            for s in sentences(norm("\n".join(blocks[sec]))):
                sent_count += 1
                codes = sorted(set(_ANY_CODE.findall(s)))
                if not codes:
                    continue
                pairs = [(a, b) for a, b in _PAIR.findall(s)]
                for c in codes:
                    records.append(
                        {
                            "source": sid,
                            "pair": f"{pair['from']}->{pair['to']}",
                            "page": pno,
                            "section": sec,
                            "code": c,
                            "codes_in_sentence": len(codes),
                            "labels": labels(pair, c),
                            "regex_pairs": pairs,
                            "sentence_chars": len(s),
                            "sentence_id": f"{sid}/p{pno}/n{sent_count}",
                            "sentence": s,
                        }
                    )
    docs.append(
        {
            "source": sid,
            "pair": f"{pair['from']}->{pair['to']}",
            "pages": len(pages),
            "sentences": sent_count,
            "numbered_headings": not unnumbered,
        }
    )
json.dump(
    {"docs": docs, "mentions": records},
    open(sys.argv[2], "w"),
    ensure_ascii=False,
    indent=1,
)
print(json.dumps(docs, ensure_ascii=False))
