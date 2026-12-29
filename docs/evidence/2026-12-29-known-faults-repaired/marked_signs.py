"""Where the viewer marks the signs that stand alone, on the two BAG editions of 2026. No model is asked.

    scripts/analyst python docs/evidence/2026-12-29-known-faults-repaired/marked_signs.py

It needs the checked originals and prints counts alone: every place of the PDF the list check opens, and every passage of the
two commentaries. ``sources`` is the SHA-256 over all sources of the list check: the same before and after the correction
(run the script in a worktree of cc96e0c7 for the earlier state).
"""

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "commentary_rag"))

import analyst_api  # noqa: E402
import list_check  # noqa: E402

PASSAGES = ROOT / "docs/evidence/2026-12-25-search-questions/texts.json"


def original(edition: str, kind: str) -> tuple[bytes, dict]:
    """The bytes of one document of the manifest, held against its SHA-256."""
    editions = json.loads((ROOT / "data/manifests/bag-al.json").read_text("utf-8"))["editions"]
    (document,) = [d for e in editions if e["effective_date"] == edition for d in e["documents"] if d["kind"] == kind]
    data = (ROOT / document["path"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != document["sha256"]:
        raise SystemExit(f"{document['path']}: not the bytes the manifest pins")
    return data, document


def alone(words: list[str]) -> list[str]:
    """The signs among them that stand alone."""
    return [w for w in words if not re.search(r"\w", w)]


def places() -> dict:
    """The places of the list's PDF: each opens with exactly the words and signs its window shows."""
    (book, _), (pdf, held) = original("2026-07-01", "full_list_xlsx"), original("2026-07-01", "full_list_pdf")
    rows, printed = analyst_api._sheet_rows(book), list_check.read(pdf)
    files = tuple(list_check.File(kind, "2026-07-01", held["sha256"], None) for kind in ("full_list_xlsx", "full_list_pdf"))
    sources, exact, signs = [], 0, 0
    for position in sorted(rows):
        for column in list_check.check(position, printed, rows[position], files, analyst_api._marks)["columns"]:
            words = printed.entries[position].columns[column["column"]].words
            for one in column["pdf"]["places"]:
                source = one["source"]
                sources.append(source)
                _, boxes = analyst_api.mark_text(printed.pages[source["page"] - 1], source["find"][0], occurrence=source["occurrence"])
                shown = " ".join("".join(p["text"] for p in window) for window in one["windows"]).split()
                marked = [w.word[0] for w in words if w.page == source["page"] and w.word[1:] in boxes]
                exact += marked == shown and len(boxes) == len(shown)
                signs += bool(alone(shown))
    digest = hashlib.sha256(json.dumps(sources, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return {"places": len(sources), "with a sign that stands alone": signs, "marked exactly": exact, "sources": digest}


def passages() -> dict:
    """The passages of both commentaries: the signs of each that stand alone, and those of them the viewer marks."""
    count = {"passages": 0, "with a sign that stands alone": 0, "every sign marked": 0}
    held = json.loads(PASSAGES.read_text("utf-8"))["editions"]
    for edition in ("2026-01-01", "2026-07-01"):
        data, pages = original(edition, "commentary_pdf")[0], {}
        for passage in held[edition]["product_passages"]:
            page = pages.setdefault(passage["page"], analyst_api.page_words(data, passage["page"])[2])
            _, boxes = analyst_api.mark_text(page, passage["text"])
            wanted = sorted(alone(passage["text"].split()))
            count["passages"] += 1
            count["with a sign that stands alone"] += bool(wanted)
            count["every sign marked"] += bool(wanted) and wanted == sorted(alone([w[0] for w in page if w[1:] in boxes]))
    return count


if __name__ == "__main__":
    print(json.dumps({"list": places(), "commentaries": passages()}, ensure_ascii=False, indent=1))
