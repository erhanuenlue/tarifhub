"""How far code alone gets: the class of position_tie.py beside the author's judgements. Offline, no model.

    scripts/analyst python docs/evidence/2026-12-29-position-check/scripts/tie_counts.py            # writes tie-counts.json
    scripts/analyst python docs/evidence/2026-12-29-position-check/scripts/tie_counts.py --check    # exit 1 when it differs

It reads four things the repository already holds: the 71 shown statements of 18 December with the author's verdicts, his
second reading of 26 December with the whole page at hand, the shown statements of the runs of 24 December (counted only,
none is quoted or used as a development case) and his evidence sentences of the search questions in six commentaries.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
EVIDENCE = FOLDER.parent
SEARCH = EVIDENCE / "2026-12-25-search-questions"
sys.path[:0] = [str(EVIDENCE.parents[1] / "tools/commentary_rag"), str(EVIDENCE / "2026-12-26-position-link/scripts")]

import position_tie  # noqa: E402 - after the path
import recount  # noqa: E402 - the readers of the author's sheet and of the runs


def _class(cited: list[str], positions: list[str]) -> str:
    if not cited:
        return "no passage"
    return position_tie.together(cited, [recount.POSITIONS[p] for p in positions], recount.RECORDS).kind


def _rows(found: Counter, *names: str) -> list[dict]:
    return [dict(zip(names, key, strict=True)) | {"statements": n} for key, n in sorted(found.items())]


def _second_reading() -> dict[str, str]:
    folder = EVIDENCE / "2026-12-26-forty-sentences"
    sentences = json.loads((folder / "schluessel.json").read_text(encoding="utf-8"))["saetze"]
    answers = json.loads((folder / "export.json").read_text(encoding="utf-8"))["answers"]
    return {of["quelle"]: answers[s]["urteil"] for s, of in sentences.items()}


def _evidence_sentences() -> tuple[Counter, list[dict]]:
    """The class of every sentence the author marked as evidence for a question with a position, and those without a
    tie: there «none» would withhold wrongly."""
    editions = json.loads((SEARCH / "texts.json").read_text(encoding="utf-8"))["editions"]
    records = {
        p["id"]: {"edition": e, "section": p["section"], "text": p["text"]}
        for e, v in editions.items() for p in v["product_passages"]
    }  # fmt: skip
    letters = {i: re.sub(r"\W+", "", r["text"]) for i, r in records.items()}
    found, untied = Counter(), []
    for name in ("set-a.json", "set-b.json"):
        for q in json.loads((SEARCH / name).read_text(encoding="utf-8"))["questions"]:
            for e in q["evidence"] if q["position"] else ():
                begins = re.sub(r"\W+", "", e["text"])[:60]
                at = next((i for i, r in records.items() if r["edition"] == q["edition"] and begins in letters[i]), None)
                if at is None:
                    found["not found",] += 1
                    continue
                kind = position_tie.tie([at], {"bag_code": q["position"], "designation": q["designation"]}, records).kind
                found[kind,] += 1
                if kind == "none":
                    untied.append({"question": q["id"], "position": q["position"], "passage": at, "sentence": e["text"]})
    return found, untied


def counts() -> dict:
    sheet = (EVIDENCE / "2026-12-18-pair-b/label-sheet-erhan.md").read_text(encoding="utf-8")
    second = _second_reading()
    first, again = Counter(), Counter()
    for row, (verdict, positions, cited) in zip(re.findall(r"\n## (Z\d+)", sheet), recount.judged(), strict=True):
        kind = _class(cited, positions)
        first[kind, verdict] += 1
        if row in second:
            again[kind, verdict, second[row]] += 1
    shown = Counter(
        (arm, _class(cited, positions))
        for arm, shown, positions, cited in recount.switched()
        if shown and cited and all(c in recount.RECORDS for c in cited)
    )
    sentences, untied = _evidence_sentences()
    return {
        "entry_14": _rows(first, "class", "verdict"),
        "second_reading": _rows(again, "class", "first", "second"),
        "shown_on_24_december": _rows(shown, "model", "class"),
        "evidence_sentences": _rows(sentences, "class"),
        "evidence_sentences_without_a_tie": untied,
    }


def main() -> int:
    text = json.dumps(counts(), ensure_ascii=False, indent=1) + "\n"
    target = FOLDER / "tie-counts.json"
    if sys.argv[1:] == ["--check"]:
        return int(text != target.read_text(encoding="utf-8"))
    target.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
