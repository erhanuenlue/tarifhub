"""Probe: do amendment PDFs carry position sheets in the form change_brief._sheet reads?

Regexes copied verbatim from tools/commentary_rag/change_brief.py at bce31b8.
Usage: python3 -I probe_sheets.py <pdf> [<pdf> ...]  -> JSON on stdout
"""

import json
import re
import subprocess
import sys
import unicodedata

_SHEET = re.compile(r"Pos\. ?Nr\. (?:(\d{4}\.\d{2}) TP|TP (\d{4}\.\d{2})) ")
_SHEET_MARK = "Limitationen"
_NUMERIC = re.compile(r"\d[\d.,']*")
_TP_VALUE = re.compile(r"\d+(?:\.\d{1,2})?")
_ANY_CODE = re.compile(r"(?<![\d.])(\d{4}\.\d{2})(?!\d)")


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def pages_of(path):
    data = open(path, "rb").read()
    r = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", "-", "-"],
        input=data,
        capture_output=True,
        check=False,
    )
    pages = r.stdout.decode("utf-8").split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    return pages


out = []
for path in sys.argv[1:]:
    pages = pages_of(path)
    sheets = []
    mark_pages = 0
    code_pages = 0
    for n, text in enumerate(pages, start=1):
        flat = normalize(text)
        if _ANY_CODE.search(flat):
            code_pages += 1
        if _SHEET_MARK not in flat:
            continue
        mark_pages += 1
        for m in _SHEET.finditer(flat):
            code = m[1] or m[2]
            values = []
            for token in flat[m.end() :].split(" "):
                if not _NUMERIC.fullmatch(token):
                    break
                values.append(token)
            readable = 1 <= len(values) <= 2 and all(
                _TP_VALUE.fullmatch(v) for v in values
            )
            sheets.append(
                {"page": n, "code": code, "values": values, "readable": readable}
            )
    # also: "first match per page" as _sheet sees it
    first_per_page = {}
    for s in sheets:
        first_per_page.setdefault(s["page"], s)
    out.append(
        {
            "path": path,
            "pages": len(pages),
            "pages_with_code": code_pages,
            "pages_with_Limitationen": mark_pages,
            "sheets": sheets,
            "first_sheet_per_page": len(first_per_page),
        }
    )
json.dump(out, sys.stdout, ensure_ascii=False)
