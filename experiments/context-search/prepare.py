"""What is done once before the freeze, both with e5.

    python3 .scratch/60/allein.py scripts/analyst python experiments/context-search/prepare.py december   T against 25 December
    python3 .scratch/60/allein.py scripts/analyst python experiments/context-search/prepare.py choose     which instruction becomes K
"""

from __future__ import annotations

import statistics
import sys

import arms
from common import DATA, EVIDENCE, ROOT, load, save, sha256

sys.path.insert(0, str(EVIDENCE))

from score import read_until  # the number is defined in one place

DECEMBER = ROOT / "docs/evidence/2026-12-25-search-questions/rankings.json"


def december() -> None:
    """T, asked as on 25 December: the stored query in its own edition, all 79 questions of the form «main»."""
    bench, rows = arms.Bench(), []
    for stored in load(DECEMBER)["rows"]:
        if stored["form"] == "main" and stored["arm"] == "H":
            found = bench.retriever("nothing").rank(stored["query"], method="hybrid", editions=[stored["edition"]])
            ids = [hit.passage_id for hit in found]
            rows.append({"question": stored["question"], "first_ten_equal": ids[:10] == stored["ranking"][:10], "all_equal": ids == stored["ranking"]})
    body = {
        "what": "arm T against arm H of rankings.json of 25 December 2026, form main, each stored query in its own edition",
        "rankings_sha256": sha256(DECEMBER),
        "questions": len(rows),
        "first_ten_equal": sum(r["first_ten_equal"] for r in rows),
        "all_equal": sum(r["all_equal"] for r in rows),
        "different": [r["question"] for r in rows if not r["all_equal"]],
        "environment": bench.environment,
    }
    save(DATA / "december-check.json", body)
    print(body["questions"], "questions, first ten equal in", body["first_ten_equal"], ", whole ranking equal in", body["all_equal"])


def choose() -> None:
    """The one choice on the development questions: the instruction with the lower mean becomes K, on a tie ours."""
    if (DATA / "choice.json").exists():
        raise SystemExit("refused: the choice is made")
    questions, bench = load(DATA / "dev-questions.json")["questions"], arms.Bench()
    complete = {name: len(arms.lines(name)) == len(arms.passages()) for name in ("ours", "published")}
    if not complete["ours"]:
        raise SystemExit("stop: our instruction left a passage without a line")
    numbers = {}
    for name in ("ours", "published"):
        if complete[name]:
            search = arms.Retriever(arms.texts(arms.lines(name)), bench.embedder)
            numbers[name] = {
                q["id"]: read_until([h.passage_id for h in search.rank(q["question"], method="hybrid", editions=search.editions)], q["selections"])
                for q in questions
            }
    means = {name: statistics.mean(found.values()) for name, found in numbers.items()}
    published = "published" in means and means["published"] < means["ours"]
    save(
        DATA / "choice.json",
        {
            "what": "which instruction writes the lines of K: the lower mean of passages read on the 48 development questions, on a tie ours",
            "chosen": "published" if published else "ours",
            "complete": complete,
            "means": means,
            "passages_read": numbers,
            "environment": bench.environment,
        },
    )
    print(means, "->", "published" if published else "ours")


if __name__ == "__main__":
    steps = {"december": december, "choose": choose}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        raise SystemExit(__doc__)
    steps[sys.argv[1]]()
