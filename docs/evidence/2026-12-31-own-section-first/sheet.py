"""The author's sheet: up to six drafts on 4700.00 in a shuffled order, without the name of the arm, the route or the model.

    scripts/analyst python docs/evidence/2026-12-31-own-section-first/sheet.py <commentary of 1 July 2026.pdf> <out.html>

Which drafts stand on it is fixed in rule.md. The page is one file that opens without a network, keeps every answer in the
browser and gives them back as one text. sheet.json, written beside this program, says which answer is which run; nobody
shows it to the author before he has judged. Asks no model.
"""

from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from count import ARMS, EDITION, counted  # noqa: E402

COMMENTARY = "fe1856df9f7d0023aac52e13dc61a0055a7105b4810f18cc8822366625af5105"
ROUNDS_JUDGED = {"claude": 2, "local": 1}


def chosen(folder: Path = HERE) -> list[dict]:
    """The drafts to judge: per route the first rounds in which both arms brought a shown statement, then those in
    which only ``with_rule`` did, shuffled by a digest."""
    picked = []
    for route, rounds in ROUNDS_JUDGED.items():
        arms = counted(json.loads((folder / f"runs-{route}.json").read_text(encoding="utf-8"))["runs"])
        pairs = [[r for r in pair if r.get("shown")] for pair in zip(*(arms[arm] for arm in ARMS), strict=True)]
        both = [pair for pair in pairs if len(pair) == len(ARMS)]
        alone = [pair for pair in pairs if [r["arm"] for r in pair] == ["with_rule"]]  # nothing was shown before: nothing was wrong either
        picked += [{"route": route, **run} for pair in (both + alone)[:rounds] for run in pair]
    picked.sort(key=lambda r: hashlib.sha256(r["run_id"].encode()).hexdigest())
    return [{"id": f"E{n}", **run} for n, run in enumerate(picked, start=1)]


def pages(pdf: Path, wanted: list[int]) -> dict[int, str]:
    """These pages of the commentary as pictures inside the page."""
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != COMMENTARY:
        raise SystemExit(f"STOP: {pdf} is not the commentary of 1 July 2026")
    out = {}
    with tempfile.TemporaryDirectory() as folder:
        for page in wanted:
            stem = Path(folder) / str(page)
            subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", "120", "-jpeg", "-singlefile", str(pdf), str(stem)], check=True)
            out[page] = "data:image/jpeg;base64," + base64.b64encode(stem.with_suffix(".jpg").read_bytes()).decode()
    return out


def main() -> None:
    pdf, out = Path(sys.argv[1]), Path(sys.argv[2])
    sys.path.insert(0, str(HERE.parents[2] / "tools/commentary_rag"))
    import passage_replay  # noqa: PLC0415 - found only after the line above

    texts = passage_replay.inputs()["after"]
    answers = chosen()
    if not answers:
        raise SystemExit("STOP: no round in which the version with the change brought a shown statement")
    tasks = [
        {
            "id": a["id"],
            "statements": [
                {
                    "text": s["text"],
                    "places": [
                        {
                            "page": texts[c]["page"],
                            "section": texts[c]["section"],
                            "title": texts[c]["section_title"],
                            "text": texts[c]["text"],
                        }
                        for c in s["citations"]
                        if c.startswith(EDITION) and c in texts
                    ],
                }
                for s in a["shown"]
            ],
        }
        for a in answers
    ]
    content = json.dumps(tasks, ensure_ascii=False, sort_keys=True)
    sheet = "entwurf1-" + hashlib.sha256(content.encode()).hexdigest()[:12]
    named = sorted({p["page"] for t in tasks for s in t["statements"] for p in s["places"]} | {4, 5, 6})
    data = json.dumps({"sheet": sheet, "tasks": tasks, "pages": pages(pdf, named)}, ensure_ascii=False).replace("<", "\\u003c")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text((HERE / "sheet.html").read_text(encoding="utf-8").replace("@@DATA@@", data), encoding="utf-8")
    key = {"sheet": sheet, "answers": [{k: a[k] for k in ("id", "route", "arm", "round", "attempt", "run_id")} for a in answers]}
    (HERE / "sheet.json").write_text(json.dumps(key, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{sheet}: {len(answers)} drafts, {out}")


if __name__ == "__main__":
    main()
