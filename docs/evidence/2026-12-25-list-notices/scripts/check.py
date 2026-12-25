"""The workbook against the PDF of the July list: all 1280 positions, the 174 changed ones through the API, and the controls.

    python <this file> run <results.json>    compare, open every place, spoil every text; exit 1 at any deviation
    python <this file> record                the recorded pages and rows of the tests, and the console's fixtures

``run`` compares what the product finds (tools/commentary_rag/list_check.py) with erwartet.json beside this folder. That file was made
outside this repository by a script that reads ``pdftotext -layout``; the product reads the word boxes of ``pdftotext -bbox`` and
never sees it. A deviation is reported with both sides: look at the printed page and name the cause, never adjust the rule.

Run it from the repository root with the commentary venv, the checked originals under data/raw/ and TARIFHUB_ANALYST_STORE_URL and
TARIFHUB_DB_URL set to a copy of the stored comparison. No model, key or network is used and nothing is written but the named files.
"""

from __future__ import annotations

import collections
import functools
import hashlib
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / "tools" / "commentary_rag"))

import analyst_api  # noqa: E402
import list_check as lc  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"
END = "2026-07-01"
PAIRS = [["1368.00", "4700.00"], ["1012.00", "1745.00"]]
CLIENT = TestClient(analyst_api.app)
PAGES = REPO / "tools" / "commentary_rag" / "list_check_pages.json"
CONSOLE = REPO / "apps" / "tarifguard" / "tests" / "fixtures" / "list-check.json"
# the recorded positions: two of the prepared answers, one place, two columns, two places on one page, places on two pages, words
# only the workbook holds, words only the PDF holds, another word, and one that says the same over a page break
RECORDED = ["1006.00", "1368.00", "4700.00", "3349.00", "3403.00", "3451.00", "3517.10", "6206.60", "6247.60", "6299.56"]


def get(address: str, **asked: object) -> dict:
    """One answer of the API."""
    reply = CLIENT.get(f"/api/v1/{address}", params=asked)
    reply.raise_for_status()
    return reply.json()


@functools.cache
def both() -> tuple[dict, lc.PrintedList, tuple[lc.File, lc.File]]:
    """The rows of the workbook in the BAG notation, the entries of the PDF, and the two files, read as the API reads them."""
    approved = analyst_api.DOCUMENTS.approve()
    files = analyst_api._EvidenceFiles(approved)
    book, pdf = (lc.File(kind, END, *files.document(kind, END)) for kind in ("full_list_xlsx", "full_list_pdf"))
    printed, rows = analyst_api._printed_list(approved, pdf.sha256), analyst_api._evidence_rows(approved)
    held = {position: rows(book.sha256, position) for position in analyst_api._workbook_codes(analyst_api.DOCUMENTS.verified(book.sha256)[0])}
    return held, printed, (book, pdf)


def opened(position: str, column: dict) -> list[str]:
    """What does not open as it should: the cell with its text, and each place of the PDF with its mark on exactly its words."""
    problems, printed = [], both()[1]
    (cell,) = column["workbook"]["places"]
    ref = cell["source"]
    view = get(f"sources/{ref['document_sha256']}/cells", position=position, cell=ref["cells"])
    raw = next((c["raw"] for c in view["cells"] if c["cell"] == ref["cells"][0]), None)
    if (raw or "") != column["workbook"]["text"]:
        problems.append(f"{position} {column['column']}: the cell opens with another text")
    words = printed.entries[position].columns[column["column"]].words
    differ, at = set(), 0
    for part in column["pdf"]["whole"]:
        if part["differs"]:
            differ |= {(w.page, w.word) for w in words if at <= w.span[0] < at + len(part["text"])}
        at += len(part["text"])
    seen = set()
    for one in column["pdf"]["places"]:
        ref = one["source"]
        view = get(f"sources/{ref['document_sha256']}/pages/{ref['page']}", mode="text", find=ref["find"], occurrence=ref["occurrence"])
        boxes = [(b["x0"] * view["width"], b["y0"] * view["height"], b["x1"] * view["width"], b["y1"] * view["height"]) for b in view["boxes"]]
        shown = " ".join("".join(p["text"] for p in w) for w in one["windows"]).split()
        mine = [w for w in words if w.page == ref["page"] and any(all(abs(a - b) < 0.01 for a, b in zip(w.word[1:], box, strict=True)) for box in boxes)]
        if not view["found"] or len(mine) != len(boxes) or [w.word[0] for w in mine] != [s for s in shown if re.search(r"\w", s)]:
            problems.append(f"{position} {column['column']}, page {ref['page']}: the mark is not on the place shown")
        seen |= {(w.page, w.word) for w in mine}
    if missing := {w for w in differ if re.search(r"\w", w[1][0])} - seen:
        problems.append(f"{position} {column['column']}: {len(missing)} differing words carry no mark")
    return problems


def spoiled(rows: dict, printed: lc.PrintedList) -> dict:
    """Every text the PDF prints in a compared column, with one thing changed in memory: a letter has to show, the rest may not."""
    counts = collections.Counter()
    for position, entry in printed.entries.items():
        for name in lc.COLUMNS:
            text, book = entry.columns[name].text, rows[position][name][1] or ""
            at = next((i for i, c in enumerate(text) if c.isalpha()), None)
            if at is None:
                continue
            before = lc.differing(book, text)
            letter = text[:at] + ("x" if text[at].casefold() != "x" else "y") + text[at + 1 :]
            counts["a letter changed: a difference", lc.differing(book, letter) is not None and lc.differing(text, letter) is not None] += 1
            for what, same in {
                "a space": text[: at + 1] + " " + text[at + 1 :], "a line break": text[: at + 1] + "\n" + text[at + 1 :],
                "a comma": text[: at + 1] + "," + text[at + 1 :], "a capital letter": text[:at] + text[at].swapcase() + text[at + 1 :],
            }.items():
                counts[f"{what}: no difference more or less", lc.differing(text, same) is None and (lc.differing(book, same) is None) == (before is None)] += 1
    return {what: {"tried": counts[what, True] + counts[what, False], "as expected": counts[what, True]} for what, _ in counts}


def run(target: Path) -> int:
    """The three checks; the results are counts and places, both texts of a cell stand in erwartet.json."""
    wanted = json.loads((HERE.parent / "erwartet.json").read_text(encoding="utf-8"))["positionen"]
    rows, printed, files = both()
    found = {p: lc.check(p, printed, rows.get(p), files, analyst_api._marks) for p in sorted(rows)}
    mine = {(p, c["column"]): c for p, f in found.items() for c in f["columns"]}
    theirs = {(p, u["spalte"]): u for p, held in wanted.items() for u in held["unterschiede"]}
    pool = ProcessPoolExecutor(4)  # opening a cell reads the whole workbook again, as it does for a reader
    openings = [pool.submit(opened, key[0], mine[key]) for key in sorted(mine)]
    problems = [f"only the product: {k}" for k in mine.keys() - theirs.keys()] + [f"only the second opinion: {k}" for k in theirs.keys() - mine.keys()]
    for key in mine.keys() & theirs.keys():
        one, other = mine[key], theirs[key]
        if one["workbook"]["text"] != other["excel"] and lc.differing(one["workbook"]["text"], other["excel"]):
            problems.append(f"{key}: the two readings of the workbook differ")
        if lc.differing(one["pdf"]["text"], other["pdf"]):
            problems.append(f"{key}: the two readings of the PDF differ")
        if other["seite"] not in [p["source"]["page"] for p in one["pdf"]["places"]]:
            problems.append(f"{key}: another page")
    tariffs = [(lc._tariff(rows[p][lc.TARIFF][1]), lc._to_decimal(printed.entries[p].columns[lc.TARIFF].text)) for p in rows]

    changed = [p["code"] for g in get(f"comparisons/{COMPARISON}/questions")["groups"] for p in g["positions"]]
    shown = {}
    for asked in [[p] for p in changed] + PAIRS:
        body = get(f"comparisons/{COMPARISON}/list-check", position=asked)
        if [f["position"] for f in body["positions"]] != asked or any(f != found[f["position"]] for f in body["positions"]):
            problems.append(f"{asked}: the API says something else")
        shown["+".join(asked)] = [f["position"] for f in body["positions"] if f["columns"] or f["state"] != lc.COMPARED]
    with_notice = sorted(q for q, held in shown.items() if held)
    if with_notice != sorted(p for p, held in wanted.items() if held["unter_den_174"]):
        problems.append("the notices do not stand at exactly the positions of the second opinion")
    general = get(f"comparisons/{COMPARISON}/list-check")["general_change"]
    controls = spoiled(rows, printed)
    problems += [problem for one in openings for problem in one.result()]
    pool.shutdown()
    problems += [f"control {what}" for what, c in controls.items() if c["tried"] != c["as expected"]]
    results = {
        "what": f"workbook against PDF of the list of {END}, by tools/commentary_rag/list_check.py",
        "files": {f.kind: f.sha256 for f in files},
        "positions": len(rows),
        "compared": sum(f["state"] == lc.COMPARED for f in found.values()),
        "tax_points": {"compared": sum(None not in t for t in tariffs), "equal": sum(a == b and a is not None for a, b in tariffs)},
        "positions_that_differ": len({p for p, _ in mine}),
        "cells_that_differ": len(mine),
        "by_column": dict(collections.Counter(c for _, c in mine).most_common()),
        "places_opened": {"cells": len(mine), "pages": sum(len(c["pdf"]["places"]) for c in mine.values())},
        "asked_through_the_api": {"questions": len(shown), "with_a_notice": len(with_notice)},
        "general_change": [general[k]["source"]["page"] for k in ("before", "after", "commentary")] if general else None,
        "controls": controls,
        "deviations_from_the_second_opinion": sorted(problems),
        "cells": [
            {
                "position": p, "column": c, "changed_in_july": p in changed,
                "cell": one["workbook"]["places"][0]["source"]["cells"][0], "pages": [s["source"]["page"] for s in one["pdf"]["places"]],
                "only_in_the_workbook": [x["text"] for x in one["workbook"]["whole"] if x["differs"]],
                "only_in_the_pdf": [x["text"] for x in one["pdf"]["whole"] if x["differs"]],
            }
            for (p, c), one in sorted(mine.items())
        ],
    }
    target.write_text(json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in results.items() if k != "cells"}, ensure_ascii=False, indent=1))
    return 1 if problems or not general else 0


def record() -> int:
    """The pages of the recorded positions as poppler reads them, their rows, and the three pages of the general change."""
    rows, printed, files = both()
    approved = analyst_api._EvidenceFiles(analyst_api.DOCUMENTS.approve())
    starts = {p: min(c.page for c in e.columns.values()) for p, e in printed.entries.items()}
    order = sorted(set(starts.values())) + [len(printed.pages) + 1]
    pages = sorted({n for p in RECORDED for n in range(starts[p], order[order.index(starts[p]) + 1])})
    general = {}
    for kind, edition, page, _, _ in lc.GENERAL:
        sha = approved.document(kind, edition)[0]
        general[f"{kind}/{edition}"] = {"sha256": sha, "page": page, "words": approved.words(sha, page)}
    body = {
        "what": "Recorded from the BAG's originals of 1 July 2026 (public) by docs/evidence/2026-12-25-list-notices/scripts/check.py",
        "files": {f.kind: {"sha256": f.sha256, "url": f.url} for f in files},
        "pages": {str(n): [[w[0], *(round(v, 2) for v in w[1:])] for w in printed.pages[n - 1]] for n in pages},
        "rows": {p: {c: list(rows[p][c]) for c in (lc.TARIFF, *lc.COLUMNS)} for p in RECORDED},
        "general": general,
    }
    write(PAGES, body)
    asked = sorted({m[1] for f in CONSOLE.parent.glob("evidence/changed-*.json") if (m := re.search(r"(\d{4}\.\d{2})", f.name))} | set(sum(PAIRS, [])))
    held = {p: get(f"comparisons/{COMPARISON}/list-check", position=[p])["positions"][0] for p in asked}  # what its mock has an answer to
    whole = get(f"comparisons/{COMPARISON}/list-check")
    del whole["comparison_key"]  # the mock and the tests put in the comparison they are asked for
    write(CONSOLE, {"_provenance": f"{body['what']} record, through GET /api/v1/comparisons/<key>/list-check", "body": whole, "positions": held})
    return 0


def write(target: Path, body: dict) -> None:
    """One line per page, row or position, so that a change can be read."""
    lines = []
    for name, held in body.items():
        if isinstance(held, dict) and all(isinstance(v, (dict, list)) for v in held.values()):
            inner = ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in held.items())
            lines.append(f" {json.dumps(name)}: {{\n{inner}\n }}")
        else:
            lines.append(f" {json.dumps(name)}: {json.dumps(held, ensure_ascii=False)}")
    text = "{\n" + ",\n".join(lines) + "\n}\n"
    if json.loads(text) != body:
        raise SystemExit(f"{target.name}: not written as it is")
    target.write_text(text, encoding="utf-8")
    print(f"{target.relative_to(REPO)}: {len(text) // 1024} KB, sha256 {hashlib.sha256(text.encode()).hexdigest()[:12]}")


if __name__ == "__main__":
    command, *names = sys.argv[1:] or [""]
    if command == "run" and len(names) == 1:
        raise SystemExit(run(Path(names[0])))
    if command == "record" and not names:
        raise SystemExit(record())
    print(__doc__)
    raise SystemExit(2)
