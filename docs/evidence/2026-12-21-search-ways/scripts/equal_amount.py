"""Simple search with as many passages as the agent received, from the stored runs.

The page compares the agent with the first ten passages of the simple search. The agent received
more than ten. This script counts, for every stored agent run, how many different passages it
received, and how many approved sentences the simple search finds with the same number of passages.
It reads files of docs/evidence/ only, calls no model and writes nothing.

    python3 docs/evidence/2026-12-21-search-ways/scripts/equal_amount.py [path of docs/evidence]

A sentence counts as found when every passage that holds a part of it is among the passages looked
at, as in metrics.py. Rankings beyond the tenth place are those of rankings.json (21 December).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from statistics import median

EVIDENCE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
SEARCH_WAYS = EVIDENCE / "2026-12-21-search-ways"
SWITCH = EVIDENCE / "2026-12-24-local-model-switch"
MODELS = {"claude": "Claude Opus 5.5", "local": "Qwen3-4B", "new": "Qwen3.5-9B", "old": "Qwen3-4B"}


def sentences(answer: dict) -> dict[str, frozenset[str]]:
    """The approved commentary sentences of an answer, each with the passages that hold it."""
    cards = list(answer["notices"])
    for block in [*answer["positions"], *([answer["pair"]] if answer["pair"] else [])]:
        cards += block["elements"]
    held: dict[str, frozenset[str]] = {}
    for card in cards:
        if card["kind"] == "commentary":
            passages = frozenset(part["passage_id"] for part in card["segments"])
            if not passages or held.setdefault(card["approval"], passages) != passages:
                raise SystemExit(f"{card['approval']}: no passage, or two different sets")
    return held


def found(held: dict[str, frozenset[str]], passages: list[str]) -> int:
    return sum(needed <= set(passages) for needed in held.values())


def ids(search: dict) -> list[str]:
    return [rank["passage_id"] for rank in search["ranks"]]


def count(name: str, runs: list[tuple[str, dict, dict | None]], full: dict[str, list[str]]) -> None:
    """One route: (question, answer, agent step) of every run that used the agent."""
    received, total, ten, agent, equal, better, worse = [], 0, 0, 0, 0, 0, 0
    for question, answer, step in runs:
        held, simple = sentences(answer), ids(answer["search"]["runs"][0])
        if simple != full[question][:10]:
            raise SystemExit(f"{question}: the stored first ten are not those of rankings.json")
        seen = simple + [p for search in step["searches"][1:] for p in ids(search)]
        amount = len(set(seen))
        by_agent, by_simple = found(held, seen), found(held, full[question][:amount])
        received.append(amount)
        total, ten = total + len(held), ten + found(held, simple)
        agent, equal = agent + by_agent, equal + by_simple
        better, worse = better + (by_agent > by_simple), worse + (by_agent < by_simple)
    print(
        f"{MODELS[name]}: {len(runs)} agent runs, {min(received)} to {max(received)} different passages, "
        f"median {median(received):g}\n"
        f"  simple search, first ten       {ten} of {total}\n"
        f"  agent                          {agent} of {total}\n"
        f"  simple search, as many as each {equal} of {total}\n"
        f"  runs in which the agent found more / the same / fewer: "
        f"{better} / {len(runs) - better - worse} / {worse}"
    )


def fixed(answers: dict[str, dict], full: dict[str, list[str]]) -> None:
    held = {question: sentences(answer) for question, answer in answers.items()}
    total = 3 * sum(map(len, held.values()))
    row = [f"{n}: {3 * sum(found(held[q], full[q][:n]) for q in held)}" for n in range(10, 25)]
    print(f"  simple search, first n, of {total}: " + ", ".join(row) + "\n")


def main() -> None:
    full = json.loads((SEARCH_WAYS / "rankings.json").read_text(encoding="utf-8"))
    print(f"ranked passages per question: {sorted({len(r) for r in full.values()})}\n")

    print("21 December 2026")
    runs = [
        json.loads(p.read_text("utf-8")) for p in sorted((SEARCH_WAYS / "answers").glob("S*.json"))
    ]
    for route in ("claude", "local"):
        chosen = [r for r in runs if r["route"] == route and r["way"] == "agent"]
        count(route, [(r["selection"], r["answer"], r["agent"]) for r in chosen], full)
    fixed({r["selection"]: r["answer"] for r in runs}, full)

    print("24 December 2026")
    page = json.loads((SWITCH / "runs-page.json").read_text(encoding="utf-8"))
    chosen = [r for r in page["runs"] if r["stage"] == "r3" and r["agent"] and r["order"] == "fest"]
    for arm in sorted({r["arm"] for r in chosen}):
        mine = [r for r in chosen if r["arm"] == arm]
        count(arm, [(r["selection"], page["bodies"][r["body"]], r["agent"]) for r in mine], full)
    fixed({r["selection"]: page["bodies"][r["body"]] for r in chosen}, full)


if __name__ == "__main__":
    main()
