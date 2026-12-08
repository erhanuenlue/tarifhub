"""Agreement measures of the Z5 rating: every judge against the one human reference, and the
judges among themselves (ADR-036), ported from probe P15 with two corrections.

* ``cohen_kappa`` and ``raw_agreement`` between two label sequences (unweighted kappa; undefined,
  None, when the expected agreement is 1, that is when both use one and the same category only).
* ``judge_against_reference``: kappa and raw agreement of a judge against the reference. A
  missing judgement (invalid judge output) is its own category, ``kein_urteil``, so it counts as
  a disagreement and lowers both measures (P15 had no such case).
* ``false_acceptance``: among the answers the reference rejected ("nein"), the share the judge
  did not reject; a missing judgement is not an acceptance (P15 counted anything other than
  "nein" as accepted, so it would have counted one). Undefined (None) when none was rejected.
* ``auroc``: for a judge that returns probabilities, the share of (positive, negative) answer
  pairs its score puts in the right order, a tie counting half. An answer without a score is
  left out and counted. Undefined (None) when the reference holds one class only.
* ``judge_decision``: the thresholds a judge is reported against: kappa against the reference at
  least 0.6 and false acceptance at most 0.2; an undefined measure does not meet them.

"teilweise" counts as acceptance in ``false_acceptance``, as in P15 (open decision for Erhan).
Standard library only.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence

NO_JUDGEMENT = "kein_urteil"
KAPPA_MIN = 0.6
FALSE_ACCEPTANCE_MAX = 0.2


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


def judge_against_reference(judge: Mapping, agreed: Mapping) -> dict:
    """Kappa and raw agreement of the judge against the reference; a missing judgement (None)
    is the category ``kein_urteil``."""

    if set(judge) != set(agreed):
        raise ValueError("the judge and the reference cover different items")
    keys = sorted(agreed)
    judged = [NO_JUDGEMENT if judge[k] is None else judge[k] for k in keys]
    human = [agreed[k] for k in keys]
    return {
        "kappa": cohen_kappa(judged, human),
        "raw_agreement": raw_agreement(judged, human),
        "n": len(keys),
        "no_judgement": sum(judge[k] is None for k in keys),
    }


def auroc(scores: Mapping, positive: Mapping) -> dict:
    """The area under the ROC curve of a judge's scores against a two-class reference: the
    share of (positive, negative) pairs with the positive scored higher, a tie counting half."""

    if set(scores) != set(positive):
        raise ValueError("the scores and the reference cover different answers")
    scored = [k for k in sorted(scores) if scores[k] is not None]
    high = [scores[k] for k in scored if positive[k]]
    low = [scores[k] for k in scored if not positive[k]]
    pairs = len(high) * len(low)
    ordered = sum((x > y) + 0.5 * (x == y) for x in high for y in low)
    return {
        "value": ordered / pairs if pairs else None,
        "n": len(scored),
        "positives": len(high),
        "negatives": len(low),
        "no_score": len(scores) - len(scored),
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
    """Whether the judge meets the thresholds it is reported against."""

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
