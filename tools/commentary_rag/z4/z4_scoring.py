"""The Z4 scores of an answer, computed in code from a typed judge's judgements (``z5_typed``).

A judge supplies small judgements; every count, comparison and verdict here is code, so each rule
can be read and tested. Per answer (``score``):

* **Statement fulfilment**: the required statements the answer states. An answer without a claim
  states none (decided here, not asked).
* **Citation recall**: the required statements the cited passages state. An answer that cites
  nothing has none (decided here).
* **Citation precision**: the (claim, cited passage) pairs where the passage supports the claim.
  A claim that cites nothing has no pair; it is counted apart (``uncited_claims``, decided here).
* **Temporal error**: per claim, the edition the judge read out of it is compared here with the
  editions of the question. A claim that names no edition is not compared; a claim whose edition
  is unsettled is counted as undecided, never as right or wrong.
* **Abstention**: whether the answer abstains, against whether the question expects it:
  ``correct_abstention``, ``missed_abstention`` (it answers where nothing can be answered),
  ``false_abstention`` (it declines although the material answers) or ``answered``.

A judgement in the review band (``pruefen``) or a missing one (``kein_urteil``, also for a
question that was never asked) is counted under its own name: never as a yes, never as a no.

The overall verdict of a typed judge follows one table (``_verdict``): an answer the judge gave
no judgement on at all (its requests failed or never ran) is ``kein_urteil``; an unsettled
abstention is ``pruefen``; where an abstention is expected the answer is ``ja`` if it abstains, else ``nein``;
a false abstention is ``nein``; otherwise no statement fulfilled is ``nein``, some are
``teilweise``, all are ``ja`` unless a citation does not support its claim, a claim cites
nothing or a claim names an edition outside the question (``teilweise``); an unsettled input that could change the verdict
gives ``pruefen``. The score for ranking (AUROC) is the mean raw probability of the statement
questions, or the abstention probability where an abstention is expected.

``summarise`` sums the counts per variant. A rate is yes over all, so an undecided judgement
lowers it; the undecided count stands next to every rate.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

YES, PARTIAL, NO, REVIEW, NONE = "ja", "teilweise", "nein", "pruefen", "kein_urteil"
VERDICTS = (YES, NO, REVIEW, NONE)
OUTCOMES = (
    "answered",
    "correct_abstention",
    "missed_abstention",
    "false_abstention",
    "undecided",
)


def score(
    items: Sequence[Mapping],
    rows: Sequence[Mapping],
    *,
    abstention_expected: Mapping[str, bool],
) -> dict[str, dict]:
    """The scores of every answer from one judge's judgement rows, by answer ID."""

    by_key = {row["key"]: row for row in rows}
    judged = {row["answer_id"] for row in rows if row["verdict"] != NONE}
    scored = {}
    for item in items:
        aid = item["answer_id"]
        answer = _answer(item, by_key, bool(abstention_expected.get(aid, False)))
        scored[aid] = answer if aid in judged else {**answer, "verdict": NONE}
    return scored


def summarise(scored: Mapping[str, Mapping], variant_of: Mapping[str, str]) -> dict:
    """The counts and rates per variant, summed over its answers."""

    out = {}
    for variant in sorted(set(variant_of.values())):
        answers = [row for aid, row in scored.items() if variant_of[aid] == variant]
        temporal = {
            key: sum(a["temporal"][key] for a in answers)
            for key in ("ok", "error", "undecided")
        }
        compared = temporal["ok"] + temporal["error"]
        out[variant] = {
            "answers": len(answers),
            "statement_fulfilment": _rate(answers, "statements"),
            "citation_recall": _rate(answers, "recall"),
            "citation_precision": _rate(answers, "precision"),
            "temporal_error": {
                "rate": temporal["error"] / compared if compared else None,
                "error": temporal["error"],
                "compared": compared,
                "undecided": temporal["undecided"],
            },
            "abstention": {
                outcome: sum(a["abstention"]["outcome"] == outcome for a in answers)
                for outcome in OUTCOMES
            },
            "verdicts": {
                verdict: sum(a["verdict"] == verdict for a in answers)
                for verdict in (YES, PARTIAL, NO, REVIEW, NONE)
            },
        }
    return out


def _answer(item: Mapping, by_key: Mapping[str, Mapping], expected: bool) -> dict:
    aid, claims = item["answer_id"], item["answer"]["claims"]
    statement_ids = [s["id"] for s in item["required_statements"]]

    def row(metric: str, *about: str) -> Mapping:
        return by_key.get("|".join((aid, metric, *about)), {})

    def verdict(metric: str, *about: str) -> str:
        return row(metric, *about).get("verdict", NONE)

    stated = [verdict("statement", sid) if claims else NO for sid in statement_ids]
    cited = any(claim["citations"] for claim in claims)
    recalled = [verdict("recall", sid) if cited else NO for sid in statement_ids]
    supported = [
        verdict("precision", str(n), key)
        for n, claim in enumerate(claims, start=1)
        for key in claim["citations"]
    ]
    temporal = {"claims": len(claims), "ok": 0, "error": 0, "not_named": 0, "undecided": 0}
    for n in range(1, len(claims) + 1):
        temporal[_edition(row("edition_named", str(n)), row("edition", str(n)), item)] += 1
    abstains = verdict("abstention")
    abstention = {
        "expected": expected,
        "verdict": abstains,
        "outcome": _outcome(abstains, expected),
    }
    statements, precision = _tally(stated), _tally(supported)
    uncited = sum(not claim["citations"] for claim in claims)
    if expected:
        number = row("abstention").get("probability")
    else:
        given = [row("statement", sid).get("probability") for sid in statement_ids]
        number = _mean([0.0] * len(statement_ids) if not claims else given)
    return {
        "answer_id": aid,
        "statements": statements,
        "recall": _tally(recalled),
        "precision": precision,
        "uncited_claims": uncited,
        "temporal": temporal,
        "abstention": abstention,
        "verdict": _verdict(statements, precision, temporal, abstention, uncited),
        "score": number,
    }


def _edition(named: Mapping, edition: Mapping, item: Mapping) -> str:
    """One claim's edition against the question's: ok, error, not_named or undecided."""

    if named.get("verdict") == NO:
        return "not_named"
    if named.get("verdict") == YES and edition.get("verdict") == YES:
        return "ok" if edition.get("choice") in item["editions"] else "error"
    return "undecided"


def _outcome(abstains: str, expected: bool) -> str:
    if abstains == YES:
        return "correct_abstention" if expected else "false_abstention"
    if abstains == NO:
        return "missed_abstention" if expected else "answered"
    return "undecided"


def _verdict(
    statements: Mapping,
    precision: Mapping,
    temporal: Mapping,
    abstention: Mapping,
    uncited: int,
) -> str:
    """The overall verdict of a typed judge for one answer (the table in the module text)."""

    outcome = abstention["outcome"]
    if outcome == "undecided":
        return REVIEW
    if abstention["expected"]:
        return YES if outcome == "correct_abstention" else NO
    if outcome == "false_abstention":
        return NO
    if statements[REVIEW] + statements[NONE] or not statements["total"]:
        return REVIEW
    if statements[YES] == 0:
        return NO
    if statements[YES] < statements["total"]:
        return PARTIAL
    if precision[NO] or temporal["error"] or uncited:
        return PARTIAL
    if precision[REVIEW] + precision[NONE] + temporal["undecided"]:
        return REVIEW
    return YES


def _tally(verdicts: Sequence[str]) -> dict:
    return {"total": len(verdicts)} | {v: verdicts.count(v) for v in VERDICTS}


def _rate(answers: Sequence[Mapping], field: str) -> dict:
    total = sum(a[field]["total"] for a in answers)
    yes = sum(a[field][YES] for a in answers)
    return {
        "rate": yes / total if total else None,
        "ja": yes,
        "total": total,
        "undecided": sum(a[field][REVIEW] + a[field][NONE] for a in answers),
    }


def _mean(numbers: Sequence) -> float | None:
    if not numbers or any(number is None for number in numbers):
        return None
    return sum(numbers) / len(numbers)
