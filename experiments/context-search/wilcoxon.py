"""Exact two-sided Wilcoxon signed-rank test, standard library only, checked on the trial of 28 December 2026.

Zero differences are left out, equal sizes share their mean rank. The null distribution is counted over all signs, so ties need
no approximation. ``places`` are «how many passages must be read until everything needed is there», more than 30 counts as 30.
"""
import json
import sys
from fractions import Fraction
from pathlib import Path

CAP = 30


def wilcoxon(differences):
    """p of the exact two-sided test, and the sums of ranks of the positive and the negative differences."""
    sizes = sorted(abs(d) for d in differences if d)
    if not sizes:
        return Fraction(1), Fraction(0), Fraction(0)
    twice = {s: 2 * sizes.index(s) + sizes.count(s) + 1 for s in set(sizes)}  # twice the mean rank: a whole number
    plus = sum(twice[abs(d)] for d in differences if d > 0)
    minus = sum(twice[abs(d)] for d in differences if d < 0)
    ways = {0: 1}
    for size in sizes:
        step = twice[size]
        grown = dict(ways)
        for total, count in ways.items():
            grown[total + step] = grown.get(total + step, 0) + count
        ways = grown
    tail = sum(count for total, count in ways.items() if total <= min(plus, minus))
    return min(Fraction(1), Fraction(2 * tail, 2 ** len(sizes))), Fraction(plus, 2), Fraction(minus, 2)


def compare(before, after):
    pairs = [(min(CAP, before[q]), min(CAP, after[q])) for q in sorted(before)]
    d = [a - b for a, b in pairs]
    p, _, _ = wilcoxon(d)
    return {"better": sum(x > 0 for x in d), "worse": sum(x < 0 for x in d), "equal": d.count(0), "p": round(float(p), 4)}


if __name__ == "__main__":
    trial = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print("line against today   ", compare(trial["today"], trial["line"]))
    print("line against heading ", compare(trial["heading"], trial["line"]))
    print("heading against today", compare(trial["today"], trial["heading"]))
