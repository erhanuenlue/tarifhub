"""Agreement measures of the Z5 human rating and the judge (SPEZIFIKATIONEN Z5, "Metriken"),
ported from probe P15 with two corrections the specification requires.

* ``cohen_kappa`` and ``raw_agreement`` between two raters (unweighted kappa; undefined, None,
  when the expected agreement is 1, that is when both use one and the same category only).
* ``consensus``: the raters' equal judgements, and for every disagreement the documented
  adjudication (Erhan or a third person). A disagreement without one refuses the consensus
  (``Unadjudicated``): never an average, never a guess. An adjudication of a judgement the
  raters agreed on is refused as well.
* ``judge_against_consensus``: kappa and raw agreement of the judge against the consensus. A
  missing judgement (invalid judge output) is its own category, ``kein_urteil``, so it counts as
  a disagreement and lowers both measures (P15 had no such case).
* ``false_acceptance``: among the answers the humans rejected (consensus "nein"), the share the
  judge did not reject; a missing judgement is not an acceptance (P15 counted anything other than
  "nein" as accepted, so it would have counted one). Undefined (None) when humans rejected none.
* ``judge_decision``: the rule frozen in the specification: the judge may be reported as an
  auxiliary measure only when, on the test answers, kappa against the consensus is at least 0.6
  and false acceptance at most 0.2; an undefined measure fails the rule.

"teilweise" counts as acceptance in ``false_acceptance``, as in P15 (open decision for Erhan).
Standard library only.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence

NO_JUDGEMENT = "kein_urteil"
KAPPA_MIN = 0.6
FALSE_ACCEPTANCE_MAX = 0.2


class Unadjudicated(ValueError):
    """Disagreements without a documented adjudication; ``keys`` names them, sorted."""

    def __init__(self, keys: list) -> None:
        super().__init__(f"{len(keys)} disagreement(s) without adjudication: refused")
        self.keys = keys


def cohen_kappa(a: Sequence, b: Sequence) -> float | None:
    """Unweighted Cohen's kappa of two equally long, non-empty label sequences."""

    _paired(a, b)
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    first, second = Counter(a), Counter(b)
    expected = sum(first[label] * second[label] for label in set(a) | set(b)) / (n * n)
    if expected == 1:
        return None
    return (observed - expected) / (1 - expected)


def raw_agreement(a: Sequence, b: Sequence) -> float:
    """The share of equal labels."""

    _paired(a, b)
    return sum(x == y for x, y in zip(a, b, strict=True)) / len(a)


def consensus(first: Mapping, second: Mapping, adjudication: Mapping) -> dict:
    """Equal judgements as they are; every disagreement by its documented adjudication."""

    if set(first) != set(second):
        raise ValueError("the two raters judged different items")
    disagreements = sorted(k for k in first if first[k] != second[k])
    stray = sorted(set(adjudication) - set(disagreements))
    if stray:
        raise ValueError(f"adjudication of items the raters agreed on: {stray}")
    missing = [k for k in disagreements if k not in adjudication]
    if missing:
        raise Unadjudicated(missing)
    return {
        k: (first[k] if first[k] == second[k] else adjudication[k])
        for k in sorted(first)
    }


def judge_against_consensus(judge: Mapping, agreed: Mapping) -> dict:
    """Kappa and raw agreement of the judge against the consensus; a missing judgement (None)
    is the category ``kein_urteil``."""

    if set(judge) != set(agreed):
        raise ValueError("the judge and the consensus cover different items")
    keys = sorted(agreed)
    judged = [NO_JUDGEMENT if judge[k] is None else judge[k] for k in keys]
    human = [agreed[k] for k in keys]
    return {
        "kappa": cohen_kappa(judged, human),
        "raw_agreement": raw_agreement(judged, human),
        "n": len(keys),
        "no_judgement": sum(judge[k] is None for k in keys),
    }


def false_acceptance(judge: Mapping, human: Mapping, *, reject: str = "nein") -> dict:
    """The share of human-rejected answers the judge accepted (did not reject and did judge)."""

    if set(judge) != set(human):
        raise ValueError("the judge and the humans cover different answers")
    rejected = [k for k in sorted(human) if human[k] == reject]
    accepted = sum(1 for k in rejected if judge[k] is not None and judge[k] != reject)
    return {
        "value": accepted / len(rejected) if rejected else None,
        "rejected_by_humans": len(rejected),
        "accepted_by_judge": accepted,
        "no_judgement": sum(1 for k in rejected if judge[k] is None),
    }


def judge_decision(
    kappa: float | None,
    false_acceptance_rate: float | None,
    *,
    kappa_min: float = KAPPA_MIN,
    fa_max: float = FALSE_ACCEPTANCE_MAX,
) -> dict:
    """Whether the judge may be reported as an auxiliary measure (frozen rule)."""

    reasons = []
    if kappa is None:
        reasons.append("kappa_undefined")
    elif kappa < kappa_min:
        reasons.append("kappa_below_threshold")
    if false_acceptance_rate is None:
        reasons.append("false_acceptance_undefined")
    elif false_acceptance_rate > fa_max:
        reasons.append("false_acceptance_above_threshold")
    return {
        "reliable": not reasons,
        "reasons": reasons,
        "thresholds": {"kappa_min": kappa_min, "false_acceptance_max": fa_max},
    }


def _paired(a: Sequence, b: Sequence) -> None:
    if len(a) != len(b) or not a:
        raise ValueError("two equally long, non-empty label sequences are needed")
