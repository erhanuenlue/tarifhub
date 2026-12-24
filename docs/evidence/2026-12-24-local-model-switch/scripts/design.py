"""What the plan fixes, as data: questions, arms, limits, draws and readings. ``plan.md`` says why; nothing
here changes after the freeze."""

from __future__ import annotations

import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
FOLDER = HERE.parent
ROOT = FOLDER.parents[2]
EVIDENCE = FOLDER.parent
SCRATCH = ROOT / ".scratch/switch"  # books, stores, raw records; not in the repository

COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"
DATES = ("2026-01-01", "2026-07-01")

# --- arms: NEW is the default of the branch without a setting; OLD is what main asks ---------------------
ARMS = {
    "new": {"model": "qwen3.5:9b-q4_K_M", "env": {}, "temperature": 1.0},
    "old": {
        "model": "qwen3:4b-instruct-2507-q4_K_M",
        "env": {"TARIFHUB_ANALYST_AGENT_MODEL": "qwen3:4b-instruct-2507-q4_K_M"},
        "temperature": 0.7,
    },
}
READER = "ollama/qwen3:4b-instruct-2507-q4_K_M"

# --- R1: the comparison path, one greedy run per question; the list holds only what passed the protection check
QUESTIONS: list[list[str]] = json.loads((FOLDER / "questions.json").read_text(encoding="utf-8"))
DROPPED = 1  # how many of the listed questions did not pass or have no stored brief

# --- R2: the rule of 13 December 2026
CONTROL = {"Q1": ["4700.00"], "Q2": ["4700.00", "1368.00"], "Q3": ["4700.00", "1368.00", "6107.35"]}
SEEDS = (1, 2, 3, 4, 5)

# --- R3: the product page, the order of 21 December (seed and rule of its register.py)
SELECTIONS = ("pair-a", "pair-b", "4700.00", "1368.00", "1012.00", "1745.00")
PAGE_SEED = 20261221
ORDERED = "pair-a"  # the question of the one run with «Modell ordnet»

# --- limits for the switch, read from NEW alone
MOST_WITHOUT_ANSWER = (1, 10)  # L1: at most one in ten
WARM_S, COLD_S = 300, 600  # L2: as the API reports it
SWAP_GROWTH_MB = 500  # L3
TECHNICAL_AGENT_RUNS = 1  # L4: at most, of 18
DEMO_MEDIAN_S = 60  # beside the limits: above it the page says the live demo does not show the local route

# --- the sheet
DRAW_SEED, ORDER_SEED = 20261224, 20261225
PART_1 = {1: 36, 2: 9}  # rows per group
PART_2 = 15
ENOUGH = 20  # «belegt» rows: below it after part 1, part 2 is judged; the frozen ONLY_FEW of rule 5
FLOOR_SUPPORTED, FLOOR_UNSUPPORTED = 0.40, 0.10  # of the judged rows of group 1
RETRY_AFTER_S = 60  # a technical failure is repeated once, after a minute


def r1(arm: str) -> list[dict]:
    """The runs of R1 in the order they are asked."""
    return [
        {"id": f"{arm}-r1-{n:02}", "arm": arm, "stage": "r1", "question": codes, "seed": None}
        for n, codes in enumerate(QUESTIONS, start=1)
    ]


def r2(arm: str) -> list[dict]:
    """The three greedy runs and the control's five seeds."""
    greedy = [
        {"id": f"{arm}-r2-{q.lower()}", "arm": arm, "stage": "r2", "question": codes, "seed": None}
        for q, codes in CONTROL.items()
    ]
    return greedy + [
        {"id": f"{arm}-r2-q3-s{s}", "arm": arm, "stage": "r2", "question": CONTROL["Q3"], "seed": s}
        for s in SEEDS
    ]


def r3(arm: str) -> list[dict]:
    """The journeys of one arm: per round the six questions shuffled, the simple search first except in round
    2 (as register.py of 21 December ordered its local route), and last the run with «Modell ordnet»."""
    rng, cells = random.Random(PAGE_SEED), []
    for number in (1, 2, 3):
        questions = list(SELECTIONS)
        rng.shuffle(questions)
        for q in questions:
            for way in ("agent", "einfach") if number == 2 else ("einfach", "agent"):
                cells.append({"selection": q, "way": way, "order": "fest", "round": number})
    cells.append({"selection": ORDERED, "way": "einfach", "order": "modell", "round": 0})
    return [{"id": f"{arm}-r3-{n:02}", "arm": arm, "stage": "r3", **c} for n, c in enumerate(cells, start=1)]
