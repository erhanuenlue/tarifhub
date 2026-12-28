"""What the page shows without a server: page/stored.js, written from the stored files.

    python3 .scratch/60/allein.py scripts/analyst python experiments/context-search/page_data.py practice   rank the 48 practice questions
    python3 experiments/context-search/page_data.py build                                                   write page/stored.js

Until the judged questions are in, the page shows the practice questions; after the run it shows the measured ones, with the
numbers of results.json. Nothing here is part of the measurement.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from common import DATA, EVIDENCE, HERE, load, passages, save

sys.path.insert(0, str(EVIDENCE))

from score import counts, read_until, selections

STORED = HERE / "page/stored.js"
SIDES = {"today": "T", "line": "K"}


def practice() -> None:
    """Both searches for the practice questions, and how many tokens e5 reads with the line in front."""
    import arms  # noqa: PLC0415 - only this step needs e5

    bench, number = arms.Bench(), {p["id"]: n for n, p in enumerate(passages())}
    questions = load(DATA / "dev-questions.json")["questions"]
    body = {
        "what": "the 48 practice questions of a model on the page, searched today's way and with the line; no evidence",
        "date": datetime.now(UTC).astimezone().date().isoformat(),
        "tokens": {t.passage_id: bench.count_passage(t.indexed_text) for t in arms.texts(arms.fronts("line"))},
        "rankings": {q["id"]: {side: [number[pid] for pid in bench.rank(arm, q["question"])] for side, arm in SIDES.items()} for q in questions},
    }
    save(DATA / "practice.json", body)


def needed(ranking: list[str], choices: list) -> list[str]:
    """The passages that make the answer whole first in this ranking: the best selection, each sentence at its best place."""
    at = {pid: n for n, pid in enumerate(ranking)}

    def last(place: list[str]) -> int:
        return max(at[pid] for pid in place)

    best = min(choices, key=lambda selection: max(min(last(place) for place in sentence) for sentence in selection))
    return sorted({pid for sentence in best for pid in min(sentence, key=last)}, key=at.__getitem__)


def question(qid: str, text: str, choices: list, rankings: dict[str, list[int]], ids: list[str], **more) -> dict:
    """One question as the page reads it: both rankings, how many passages were read, which were needed."""
    named = {side: [ids[n] for n in ranking] for side, ranking in rankings.items()}
    return {
        "id": qid,
        "text": text,
        **rankings,
        "read": {side: read_until(ranking, choices) for side, ranking in named.items()},
        "needed": {side: [ids.index(pid) for pid in needed(ranking, choices)] for side, ranking in named.items()},
        **more,
    }


def practice_questions(ids: list[str]) -> list[dict]:
    held = load(DATA / "practice.json")["rankings"]
    return [question(q["id"], q["question"], q["selections"], held[q["id"]], ids) for q in load(DATA / "dev-questions.json")["questions"]]


def measured_questions(rankings: dict, export: dict) -> list[dict]:
    places, held = load(DATA / "places.json"), {}
    for row in rankings["rows"]:
        held.setdefault(row["question"], {})[row["arm"]] = row["ranking"]
    return [
        question(
            qid,
            task["frage"].strip(),
            [[places[sentence] for sentence in chosen] for chosen in selections(task)],
            {side: held[qid][arm] for side, arm in SIDES.items()},
            rankings["passages"],
            self_written=not task["vorschlag"],
        )
        for qid, task in export["tasks"].items()
        if counts(task)
    ]


def build(evidence: Path = EVIDENCE) -> dict:
    """Everything the page shows, from the stored files alone."""
    choice, shown = load(DATA / "choice.json")["chosen"], load(DATA / "practice.json")
    lines, headings, held = load(DATA / f"lines-{choice}.json")["lines"], load(DATA / "headings.json"), passages()
    measured = (evidence / "results.json").exists()
    rankings = load(evidence / "rankings.json") if measured else None
    results = load(evidence / "results.json") if measured else None
    return {
        "stage": "measured" if measured else "practice",
        "date": rankings["started"][:10] if measured else shown["date"],
        "documents": {edition: d["source_url"] for edition, d in load(DATA / "documents.json").items()},
        "instruction": (DATA / {"ours": "line-instruction.txt", "published": "published-instruction.txt"}[choice]).read_text(encoding="utf-8").strip(),
        "most_words": 90 if choice == "ours" else None,
        "passages": [
            {
                **{k: p[k] for k in ("id", "edition", "page", "section", "text")},
                "line": lines[p["id"]]["line"],
                "heading": headings[p["id"]],
                "tokens": shown["tokens"][p["id"]],
                "foreign": lines[p["id"]]["foreign_numbers"],
                "written": {k: lines[p["id"]]["attempts"][-1][k] for k in ("model", "seconds")},
            }
            for p in held
        ],
        "questions": measured_questions(rankings, load(evidence / "export.json")) if measured else practice_questions([p["id"] for p in held]),
        "results": {k: v for k, v in results.items() if k != "questions"} if measured else None,
    }


def script(body: dict) -> str:
    return "// Written by page_data.py build from the stored files; do not edit.\nwindow.STORED = " + json.dumps(body, ensure_ascii=False, separators=(",", ":")) + ";\n"


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["practice"]:
            practice()
        case ["build"]:
            STORED.write_text(script(build()), encoding="utf-8")
            print(STORED.name, STORED.stat().st_size // 1000, "kB")
        case _:
            raise SystemExit(__doc__)
