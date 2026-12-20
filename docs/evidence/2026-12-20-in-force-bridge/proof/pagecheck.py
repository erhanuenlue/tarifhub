"""Where the page's words stop spelling the stored text of Z04 and Z10, from the recorded inputs only
(tools/commentary_rag/evidence_block1.json): the longest start of the stored words the page spells,
and the words of both after it.

    python docs/evidence/2026-12-20-in-force-bridge/proof/pagecheck.py
"""

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "tools" / "commentary_rag"))

import evidence_cut as ec  # noqa: E402


def walked(page: list[str], i: int, wanted: list[str], n: int) -> int:
    """The page index after the first n wanted words, read from page index i."""
    for j in range(n):
        word = page[i]
        joins = word.endswith("-") and i + 1 < len(page)
        i += 2 if joins and wanted[j] in (word[:-1] + page[i + 1], word + page[i + 1]) else 1
    return i


def main() -> int:
    inputs = json.loads((REPO / "tools/commentary_rag/evidence_block1.json").read_text(encoding="utf-8"))
    state = json.loads(
        (REPO / "docs/evidence/2026-12-20-evidence-answer/sheet-state.json").read_text(encoding="utf-8")
    )
    for row_id in ("Z04", "Z10"):
        row = next(r for r in state["rows"] if r["row_id"] == row_id)
        for s in row["segments"]:
            text = inputs["records"][s["passage_id"]]["text"][s["start"] : s["end"]]
            page = [w for line in inputs["lines"][f"{s['document_sha256']}/{s['page']}"] for w in line]
            wanted = text.split()
            best, at = 0, 0
            for i in range(len(page)):
                for n in range(len(wanted), best, -1):
                    if ec._match(page, i, wanted[:n], 0):
                        best, at = n, i
                        break
            k = walked(page, at, wanted, best)
            print(row_id, f"S. {s['page']}", f"page spells {best} of {len(wanted)} stored words")
            print("   stored next:", wanted[best - 2 : best + 3])
            print("   page next:  ", page[k - 2 : k + 4])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
