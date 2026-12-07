"""Frozen metric definitions and decision rule H2 of the Z3 change extractor.

Frozen before the first Z3 model run on 2026-12-02: ``extractor_h2_freeze.json`` records the
SHA-256 of this file, of ``extractor_test_eval.py``, of the system prompt and of the chat template;
the tests and the test-evaluation script check them. Changing a definition after a model run
needs a new freeze record and must be reported.

Units (fine-tuning specification of 1 December 2026, "Metriken"). For each sentence s, G(s) are
its gold records and P(s) the predicted ones. An answer that is not valid under the contract
(invalid JSON, wrong shape, truncated at the token cap) gives P(s) = {} and counts as a failure;
there is no substitute value. Gold g and prediction q match when their positions are equal
(both are NNNN.NN by contract); a position repeated in P(s) is a false positive from its second
occurrence on. G and P are the unions over all sentences.

* Position finding: recall = matched g / |G|; precision = matched q / |P|.
* Field accuracy for f in (art, gueltig_ab, tp_alt, tp_neu): g with a matched q and f(q) = f(g),
  divided by |G|; art as a set, TP values as decimals, null equal to null, dates as ISO text; an
  unmatched g is wrong in every field. ``overall`` = hits over the four fields / (4 |G|).
  ``gueltig_ab`` is supplied by the input (the edition date) and also reported apart:
  ``without_input_field`` = hits over art, tp_alt and tp_neu / (3 |G|).
* Change-type F1 per kind c: TP_c = matched pairs with c in art(g) and in art(q); FN_c = gold
  with c minus TP_c; FP_c = predictions with c (matched or not) minus TP_c;
  F1_c = 2 TP_c / (2 TP_c + FP_c + FN_c). Macro-F1 = mean of F1_c over the kinds with at least
  one gold record; a kind without gold is listed, never averaged.
* Evidence-span F1: token F1 between the predicted and the gold ``beleg`` text. Tokens: NFC,
  case-folded, split at whitespace, punctuation stripped at token edges; overlap as a multiset;
  F1 = 2 |overlap| / (|predicted| + |gold|). Mean over G; 0 without a matched q or with an
  invalid predicted span.
* Reason: presence accuracy over G (both null or both set; unmatched is wrong); span F1 over
  the gold records with a reason; invented reasons = matched q with a reason where g has none.
* Additional measures: JSON and contract validity, truncations, evidence fidelity (share of q
  whose span is valid and contains its position code), mean offset error in characters over
  matched pairs with valid spans, invented positions (q whose code the sentence does not
  write), unsupported numbers (predicted TP values the sentence does not write as a token),
  abstention on negative sentences (contract-valid empty answers / sentences without gold),
  runtime per sentence. Every figure comes with its count.

Decision rule H2 (SPEZIFIKATIONEN.md Z3 and ZIELANPASSUNG.md section 3, frozen here): with three
adapter seeds against the base on identical inputs, H2 is "gestuetzt" (supported) when the mean
difference adapter minus base is at least 0.05 in macro-F1 and in overall field accuracy, every
seed's difference is positive in both, and no seed's contract-valid rate is below the base's;
"widerlegt" (refuted) when the mean difference is negative in both; otherwise "unentschieden".
It is "nicht entscheidbar" when the evaluated set has fewer than 20 gold entries or two or more
of the four kinds have no gold. Validity in this rule is contract validity, the stricter of the
two reported rates.
"""

from __future__ import annotations

import statistics
import sys
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce

HERE = Path(__file__).resolve().parent
FREEZE_FILE = HERE / "extractor_h2_freeze.json"
SCORED_FIELDS = ("art", "gueltig_ab", "tp_alt", "tp_neu")
INPUT_FIELDS = ("gueltig_ab",)
H2_MIN_DELTA = 0.05
H2_MIN_GOLD = 20
H2_MAX_KINDS_WITHOUT_GOLD = 1
H2_SEEDS = 3
RULE_H2 = (
    "gestuetzt: mean(adapter - base) >= 0.05 in macro-F1 and in overall field accuracy, every "
    "seed's difference > 0 in both, no seed's contract-valid rate below the base's; widerlegt: "
    "mean difference < 0 in both; otherwise unentschieden; nicht entscheidbar: fewer than 20 gold "
    "entries or two or more kinds without gold."
)


@dataclass(frozen=True)
class Prediction:
    """One arm's answer for one sentence, as read by :func:`change_extractor.parse_output`."""

    sentence_id: str
    records: tuple[ce.ChangeRecord, ...]
    json_valid: bool = True
    contract_valid: bool = True
    truncated: bool = False
    error: str | None = None
    wall_s: float | None = None


def tokens(text: str) -> list[str]:
    """The evidence-span tokens of a text."""

    out = []
    for raw in unicodedata.normalize("NFC", text).casefold().split():
        token = raw
        while token and unicodedata.category(token[0]).startswith("P"):
            token = token[1:]
        while token and unicodedata.category(token[-1]).startswith("P"):
            token = token[:-1]
        if token:
            out.append(token)
    return out


def token_f1(predicted: str, gold: str) -> float:
    """Token F1 between two texts (1.0 when both have no tokens)."""

    p, g = Counter(tokens(predicted)), Counter(tokens(gold))
    if not p and not g:
        return 1.0
    overlap = sum((p & g).values())
    return 2 * overlap / (sum(p.values()) + sum(g.values()))


def score(items: Sequence[dict], predictions: Sequence[Prediction]) -> dict:
    """All metrics of one arm over ``items`` (gold items as the dataset writes them)."""

    by_id = _index(items, predictions)
    pairs, unmatched_pred, per_item = [], [], []
    for item in items:
        prediction = by_id[item["sentence_id"]]
        records = prediction.records if prediction.contract_valid else ()
        gold = [ce.ChangeRecord.from_json(g) for g in item["gold"]]
        matched, extra = _match(gold, records)
        pairs.extend((item, g, q) for g, q in matched)
        unmatched_pred.extend((item, q) for q in extra)
        per_item.append((item, prediction, gold, matched, records))
    gold_all = [(item, g) for item, _, gold, _, _ in per_item for g in gold]
    pred_all = [(item, q) for item, _, _, _, records in per_item for q in records]
    return {
        "n_sentences": len(items),
        "n_gold": len(gold_all),
        "n_pred": len(pred_all),
        "validity": _validity(predictions),
        "position": _position(gold_all, pred_all, pairs),
        "field_accuracy": _field_accuracy(gold_all, pairs),
        "art_by_cue": _art_by_cue(items, pairs),
        "change_type": _change_type(gold_all, pred_all, pairs),
        "evidence_span_f1": _span_f1(gold_all, pairs, "beleg"),
        "evidence_fidelity": _fidelity(pred_all),
        "offset_error": _offset_error(pairs),
        "reason": _reason(gold_all, pairs),
        "invented_positions": _invented(pred_all),
        "unsupported_numbers": sum(
            1
            for item, q in pred_all
            for value in (q.tp_alt, q.tp_neu)
            if value is not None and not ce.is_stated(value, item["sentence"])
        ),
        "abstention": _abstention(per_item),
        "runtime": _runtime(predictions),
        "per_group": _per_group(items, by_id),
    }


def decide_h2(base: dict, adapters: Sequence[dict]) -> dict:
    """Decision rule H2 for the base's and the three adapter seeds' :func:`score` results."""

    if len(adapters) != H2_SEEDS:
        raise ValueError(f"H2 needs three adapter seeds, got {len(adapters)}")
    macro = [
        a["change_type"]["macro_f1"] - base["change_type"]["macro_f1"] for a in adapters
    ]
    field = [
        a["field_accuracy"]["overall"] - base["field_accuracy"]["overall"]
        for a in adapters
    ]
    result = {
        "rule": RULE_H2,
        "deltas": {"macro_f1": macro, "field_accuracy": field},
        "mean_delta": {
            "macro_f1": statistics.fmean(macro),
            "field_accuracy": statistics.fmean(field),
        },
        "n_gold": base["n_gold"],
        "kinds_without_gold": base["change_type"]["classes_without_gold"],
    }
    if (
        base["n_gold"] < H2_MIN_GOLD
        or len(base["change_type"]["classes_without_gold"]) > H2_MAX_KINDS_WITHOUT_GOLD
    ):
        return result | {
            "verdict": "nicht entscheidbar",
            "reason": "fewer than 20 gold entries or two or more kinds without gold",
        }
    valid = all(
        a["validity"]["contract_valid_rate"] >= base["validity"]["contract_valid_rate"]
        for a in adapters
    )
    means = result["mean_delta"]
    if (
        means["macro_f1"] >= H2_MIN_DELTA
        and means["field_accuracy"] >= H2_MIN_DELTA
        and all(d > 0 for d in macro + field)
        and valid
    ):
        return result | {
            "verdict": "gestuetzt",
            "reason": "all conditions of the rule hold",
        }
    if means["macro_f1"] < 0 and means["field_accuracy"] < 0:
        return result | {
            "verdict": "widerlegt",
            "reason": "adapter worse on both measures",
        }
    return result | {
        "verdict": "unentschieden",
        "reason": "neither supported nor refuted",
    }


def _index(
    items: Sequence[dict], predictions: Sequence[Prediction]
) -> dict[str, Prediction]:
    ids = {item["sentence_id"] for item in items}
    by_id: dict[str, Prediction] = {}
    for p in predictions:
        if p.sentence_id not in ids:
            raise ValueError(f"prediction for unknown sentence {p.sentence_id}")
        if p.sentence_id in by_id:
            raise ValueError(f"two predictions for {p.sentence_id}")
        by_id[p.sentence_id] = p
    missing = sorted(ids - set(by_id))
    if missing:
        raise ValueError(f"predictions missing for {missing}")
    return by_id


def _match(
    gold: Sequence[ce.ChangeRecord], predicted: Sequence[ce.ChangeRecord]
) -> tuple:
    first: dict[str, ce.ChangeRecord] = {}
    extra = []
    for q in predicted:
        if q.position in first:
            extra.append(q)
        else:
            first[q.position] = q
    gold_positions = {g.position for g in gold}
    extra.extend(q for position, q in first.items() if position not in gold_positions)
    matched = [(g, first[g.position]) for g in gold if g.position in first]
    return matched, extra


def _equal(field: str, g: ce.ChangeRecord, q: ce.ChangeRecord) -> bool:
    a, b = getattr(g, field), getattr(q, field)
    if field == "art":
        return set(a) == set(b)
    if field in ("tp_alt", "tp_neu"):
        if a is None or b is None:
            return a is None and b is None
        return Decimal(a) == Decimal(b)
    return a == b


def _rate(hits: int, n: int) -> float | None:
    return hits / n if n else None


def _validity(predictions: Sequence[Prediction]) -> dict:
    n = len(predictions)
    json_valid = sum(p.json_valid for p in predictions)
    contract_valid = sum(p.contract_valid for p in predictions)
    return {
        "n": n,
        "json_valid": json_valid,
        "contract_valid": contract_valid,
        "json_failures": n - json_valid,
        "contract_failures": n - contract_valid,
        "truncated": sum(p.truncated for p in predictions),
        "json_valid_rate": _rate(json_valid, n),
        "contract_valid_rate": _rate(contract_valid, n),
    }


def _position(gold_all: list, pred_all: list, pairs: list) -> dict:
    return {
        "matched": len(pairs),
        "n_gold": len(gold_all),
        "n_pred": len(pred_all),
        "recall": _rate(len(pairs), len(gold_all)),
        "precision": _rate(len(pairs), len(pred_all)),
    }


def _field_accuracy(gold_all: list, pairs: list) -> dict:
    n = len(gold_all)
    out = {}
    for field in SCORED_FIELDS:
        hits = sum(_equal(field, g, q) for _, g, q in pairs)
        out[field] = {"hits": hits, "n": n, "value": _rate(hits, n)}
    for field in ("tp_alt", "tp_neu"):
        stated = [(g, q) for _, g, q in pairs if getattr(g, field) is not None]
        support = sum(1 for _, g in gold_all if getattr(g, field) is not None)
        out[field] |= {
            "support_non_null": support,
            "hits_non_null": sum(_equal(field, g, q) for g, q in stated),
        }
    total = sum(out[f]["hits"] for f in SCORED_FIELDS)
    extracted = [f for f in SCORED_FIELDS if f not in INPUT_FIELDS]
    out["overall"] = _rate(total, len(SCORED_FIELDS) * n) or 0.0
    out["without_input_field"] = (
        _rate(sum(out[f]["hits"] for f in extracted), len(extracted) * n) or 0.0
    )
    out["input_fields"] = list(INPUT_FIELDS)
    return out


def _art_by_cue(items: Sequence[dict], pairs: list) -> dict:
    """Art accuracy split by whether the sentence carries a cue word for every gold kind."""

    cue: dict[tuple[str, str], bool] = {}
    counts = {"cued": [0, 0], "not_cued": [0, 0]}
    for item in items:
        for g, source in zip(item["gold"], item.get("provenance", []), strict=False):
            cue[(item["sentence_id"], g["position"])] = all(
                source["art_im_satz"].values()
            )
    for item in items:
        for g in item["gold"]:
            key = (
                "cued" if cue.get((item["sentence_id"], g["position"])) else "not_cued"
            )
            counts[key][1] += 1
    for item, g, q in pairs:
        key = "cued" if cue.get((item["sentence_id"], g.position)) else "not_cued"
        counts[key][0] += _equal("art", g, q)
    return {
        k: {"hits": h, "n": n, "value": _rate(h, n)} for k, (h, n) in counts.items()
    }


def _change_type(gold_all: list, pred_all: list, pairs: list) -> dict:
    per_class = {}
    for kind in ce.ARTEN:
        support = sum(1 for _, g in gold_all if kind in g.art)
        tp = sum(1 for _, g, q in pairs if kind in g.art and kind in q.art)
        fp = sum(1 for _, q in pred_all if kind in q.art) - tp
        fn = support - tp
        f1 = (
            None
            if support == 0
            else (2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 1.0)
        )
        per_class[kind] = {"tp": tp, "fp": fp, "fn": fn, "support": support, "f1": f1}
    with_gold = [k for k in ce.ARTEN if per_class[k]["support"]]
    macro = (
        statistics.fmean(per_class[k]["f1"] for k in with_gold) if with_gold else None
    )
    return {
        "per_class": per_class,
        "macro_f1": macro,
        "classes_with_gold": with_gold,
        "classes_without_gold": [k for k in ce.ARTEN if k not in with_gold],
    }


def _span_text(item: dict, span: tuple[int, int] | None) -> str | None:
    return None if span is None else item["sentence"][span[0] : span[1]]


def _span_f1(gold_all: list, pairs: list, field: str) -> dict:
    scores = {id(g): 0.0 for _, g in gold_all}
    for item, g, q in pairs:
        predicted = _span_text(item, getattr(q, field))
        gold = _span_text(item, getattr(g, field))
        if predicted is not None and gold is not None:
            scores[id(g)] = token_f1(predicted, gold)
    values = list(scores.values())
    return {"mean": statistics.fmean(values) if values else None, "n": len(values)}


def _fidelity(pred_all: list) -> dict:
    faithful = sum(
        1
        for item, q in pred_all
        if q.beleg is not None
        and q.position in item["sentence"][q.beleg[0] : q.beleg[1]]
    )
    return {
        "faithful": faithful,
        "n": len(pred_all),
        "rate": _rate(faithful, len(pred_all)),
    }


def _offset_error(pairs: list) -> dict:
    errors = [
        abs(q.beleg[0] - g.beleg[0]) + abs(q.beleg[1] - g.beleg[1])
        for _, g, q in pairs
        if q.beleg is not None and g.beleg is not None
    ]
    return {
        "mean_chars": statistics.fmean(errors) if errors else None,
        "n": len(errors),
    }


def _reason(gold_all: list, pairs: list) -> dict:
    by_gold = {id(g): (item, q) for item, g, q in pairs}
    presence = 0
    span_scores = []
    for item, g in gold_all:
        match = by_gold.get(id(g))
        q = match[1] if match else None
        if q is not None and (g.begruendung is None) == (q.begruendung is None):
            presence += 1
        if g.begruendung is not None:
            predicted = _span_text(item, q.begruendung) if q is not None else None
            span_scores.append(
                0.0
                if predicted is None
                else token_f1(predicted, _span_text(item, g.begruendung))
            )
    return {
        "gold_with_reason": len(span_scores),
        "presence_accuracy": _rate(presence, len(gold_all)),
        "presence_hits": presence,
        "n": len(gold_all),
        "span_f1": statistics.fmean(span_scores) if span_scores else None,
        "invented": sum(
            1
            for _, g, q in pairs
            if g.begruendung is None and q.begruendung is not None
        ),
    }


def _invented(pred_all: list) -> dict:
    count = sum(
        1
        for item, q in pred_all
        if q.position not in {c for c, _, _ in ce.mentions(item["sentence"])}
    )
    return {"count": count, "share_of_predictions": _rate(count, len(pred_all))}


def _abstention(per_item: list) -> dict:
    negatives = [
        (item, p, records) for item, p, gold, _, records in per_item if not gold
    ]
    abstained = sum(
        1 for _, p, records in negatives if p.contract_valid and not records
    )
    return {
        "negative_sentences": len(negatives),
        "abstained": abstained,
        "rate": _rate(abstained, len(negatives)),
    }


def _runtime(predictions: Sequence[Prediction]) -> dict:
    walls = [p.wall_s for p in predictions if p.wall_s is not None]
    if not walls:
        return {"n": 0}
    return {
        "n": len(walls),
        "mean_s": statistics.fmean(walls),
        "median_s": statistics.median(walls),
        "max_s": max(walls),
        "total_s": sum(walls),
    }


def _per_group(items: Sequence[dict], by_id: dict[str, Prediction]) -> dict:
    groups: dict[str, list[dict]] = defaultdict(list)
    for item in items:
        groups[item["group"]].append(item)
    out = {}
    for group, members in sorted(groups.items()):
        n_gold = sum(len(i["gold"]) for i in members)
        if not n_gold:
            out[group] = {
                "n_sentences": len(members),
                "n_gold": 0,
                "field_accuracy": None,
                "macro_f1": None,
                "evidence_span_f1": None,
            }
            continue
        sub = score_core(members, [by_id[i["sentence_id"]] for i in members])
        out[group] = {
            "n_sentences": len(members),
            "n_gold": n_gold,
            "field_accuracy": sub["field_accuracy"]["overall"],
            "macro_f1": sub["change_type"]["macro_f1"],
            "evidence_span_f1": sub["evidence_span_f1"]["mean"],
        }
    return out


def score_core(items: Sequence[dict], predictions: Sequence[Prediction]) -> dict:
    """Field accuracy, change-type F1 and evidence-span F1 alone (the per-group figures)."""

    by_id = _index(items, predictions)
    pairs, gold_all, pred_all = [], [], []
    for item in items:
        prediction = by_id[item["sentence_id"]]
        records = prediction.records if prediction.contract_valid else ()
        gold = [ce.ChangeRecord.from_json(g) for g in item["gold"]]
        matched, _ = _match(gold, records)
        pairs.extend((item, g, q) for g, q in matched)
        gold_all.extend((item, g) for g in gold)
        pred_all.extend((item, q) for q in records)
    return {
        "field_accuracy": _field_accuracy(gold_all, pairs),
        "change_type": _change_type(gold_all, pred_all, pairs),
        "evidence_span_f1": _span_f1(gold_all, pairs, "beleg"),
    }
