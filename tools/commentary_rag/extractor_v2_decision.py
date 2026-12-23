"""The comparison of the V1 and the V2 adapters and the rule that decides it, frozen before training.

Question: do LoRA adapters trained on the data set Erhan corrected by hand (V2) extract better than the
adapters of V1? Both versions are trained with the same code, settings and seeds; only the training
files differ. Every arm answers the same development sentences and is scored on the same reference,
the development entries of V2 with Erhan's evidence spans.

``extractor_v2_freeze.json`` pins this file, the rules, the marks, the ledger, the run script, the frozen
metrics and the dataset files by SHA-256; a changed one is refused (:func:`verify_freeze`). The
report it writes holds counts, scores, sentence IDs and offsets, never a sentence or an answer.

    python3 extractor_v2_decision.py --v1 <V1 dir> --v2 <V2 dir>          # checks the inputs alone
    python3 extractor_v2_decision.py --v1 <V1 dir> --v2 <V2 dir> --runs <runs dir> --out <report.json>

``<runs>`` holds ``base/`` and ``v1/adapter-seed-<n>/``, ``v2/adapter-seed-<n>/`` for seeds 0, 1 and 2, each
with ``dev-answers.jsonl`` and ``spans.jsonl``, the adapters also with ``train-answers.jsonl``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
from collections.abc import Mapping, Sequence
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import extractor_dataset as ds
import extractor_dev_report as dr
import extractor_metrics as em
import extractor_rules_v2 as rules
import extractor_test_eval as te

HERE = Path(__file__).resolve().parent
FREEZE_FILE = HERE / "extractor_v2_freeze.json"
FROZEN = (
    "extractor_v2_decision.py",
    "extractor_v2_runs.py",
    "extractor_dataset_v2.py",
    "extractor_rules_v2.py",
    "extractor_v2_marks.json",
    "extractor_v2_rows.json",
    "extractor_metrics.py",
)
RUN_SCRIPT = "results/2026-12-23-z3-dataset-v2/run.sh"
DATA_SHA256 = {
    "v1": {
        "counts.json": "cb616ca9e1ec70137adea259977445188105b7bbc4ffe9423c0947f0f26c40fc",
        "dev.jsonl": "ec19f0fdea62766c67dedfcc018737523e7c0904afc7fb01cccc0b943016456c",
        "train.jsonl": "74d949b3e15a6780f563a83d9bde191856b82f5b34bfe7370df2a2ffe2d689d1",
    },
    "v2": {
        "counts.json": "dc62b3190a518cecc4ad6b18587bee7e2406c6a105374743e2e801b31f648073",
        "dev.jsonl": "f6e05e83ddb769a2c0667c9cb9b0545588efa530706f115d5ce7a1777c95d263",
        "train.jsonl": "457b5a37815147a6f72d79eb0a3dd6dc78a751e5b1ce32d700439ba1066e2445",
    },
}
SEEDS = (0, 1, 2)
VERSIONS = ("v1", "v2")
MIN_GAIN = Fraction(1, 20)
MIN_FAMILIES = 2
FIRST_CHARS = 100
DIGITS = 12  # a mean F1 is a float: differences are compared after rounding to 12 decimals

HYPOTHESIS = (
    "With Erhan's corrections as the only change of the training data, the adapters find more of "
    "the changes and place their evidence better."
)
REFERENCE = (
    "The primary development sentences (at most three codes) of V2, that is Erhan's spans, for every "
    "arm: 11 sentences, 17 gold entries, 4 families."
)
MEASURES = (
    "Both from extractor_metrics.py as frozen: (1) found entries = matched gold entries / gold "
    "entries; (2) evidence-span F1 over the same gold entries, an unmatched entry counts 0. "
    "Difference per seed: V2 seed n minus V1 seed n."
)
RULE = (
    "besser: in both measures every seed's difference is above 0 and the mean difference is at "
    "least 0.05, no V2 seed has fewer contract-valid answers than the V1 seed of the same number, "
    "and the additional found entries (found by V2 seed n and not by V1 seed n, the three seeds "
    "pooled) come from at least two of the four development families. nicht besser: the mean "
    "difference is 0 or below in at least one of the two measures. nicht entscheidbar: everything "
    "else."
)
SPAN_RULE = (
    "Diagnostic 7b alone, never the result: the V2 adapters learned the spans if their mean F1 is "
    "at least 0.05 above V1's, every seed's difference is above 0 and the mean is above the "
    "whole-sentence control; otherwise they did not. Over the 17 primary gold entries."
)

_NUMBERS = re.compile(r"\s*(\d+)\s*,\s*(\d+)\s*\]")
_EVIDENCE = '"beleg":['
Key = tuple[str, str]


class FreezeMismatch(RuntimeError):
    """A frozen file or dataset changed: no comparison."""


def verify_freeze(freeze_file: Path = FREEZE_FILE) -> dict:
    """The freeze record, refused unless every file it pins still has its SHA-256."""

    record = json.loads(Path(freeze_file).read_text(encoding="utf-8"))
    for name, digest in record["files"].items():
        if ds.sha256_file(HERE / name) != digest:
            raise FreezeMismatch(f"{name} differs from the freeze record")
    current = {
        "prompt_sha256": hashlib.sha256(ce.SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
        "template_sha256": ce.template_sha256(),
        "split_sha256": ds.sha256_file(ds.SPLIT_DIR / "split.json"),
        "data": DATA_SHA256,
    }
    for key, value in current.items():
        if record[key] != value:
            raise FreezeMismatch(f"{key} differs from the freeze record")
    return record


def load_data(folder: Path, version: str, role: str) -> list[dict]:
    """The items of one role, refused unless all three files of the dataset are the frozen ones;
    every item passes the role guard."""

    for name, digest in DATA_SHA256[version].items():
        if ds.sha256_file(Path(folder) / name) != digest:
            raise FreezeMismatch(f"{name} is not the frozen {version} file")
    guard = ds.RoleGuard(ds.load_split())
    items = dr.load_answers(Path(folder) / f"{role}.jsonl")
    for item in items:
        guard.require(item["sentence_id"], {role})
    return items


def check_inputs(v1_dir: Path, v2_dir: Path) -> dict:
    """Everything the runs use, checked before the first of them: the frozen files, the unchanged
    code of training and generation, and all files of both datasets."""

    record = verify_freeze()
    for name, digest in record["code_at_run"].items():
        if ds.sha256_file(HERE / name) != digest:
            raise FreezeMismatch(f"{name} differs from the freeze record")
    for version, folder in zip(VERSIONS, (v1_dir, v2_dir), strict=True):
        for role in ds.DATASET_ROLES:
            load_data(folder, version, role)
    return record


def decide(
    v1: Sequence[Mapping], v2: Sequence[Mapping], families: Mapping[Key, str]
) -> dict:
    """:data:`RULE` on the three seeds of both versions, as :func:`arm_facts` describes them."""

    if len(v1) != len(SEEDS) or len(v2) != len(SEEDS):
        raise ValueError("the rule needs three seeds of each version")
    n = {a["eintraege"] for a in (*v1, *v2)}
    if len(n) != 1:
        raise ValueError("both versions need the same reference")
    (total,) = n
    found = [
        Fraction(b["gefunden"] - a["gefunden"], total)
        for a, b in zip(v1, v2, strict=True)
    ]
    spans = [
        round(b["beleg_f1"] - a["beleg_f1"], DIGITS) for a, b in zip(v1, v2, strict=True)
    ]
    means = {
        "gefunden": sum(found) / len(found),
        "beleg_f1": Fraction(str(round(statistics.fmean(spans), DIGITS))),
    }
    extra = set().union(
        *(b["schluessel"] - a["schluessel"] for a, b in zip(v1, v2, strict=True))
    )
    extra_families = sorted({families[k] for k in extra})
    conditions = {
        "jeder_seed_besser": all(d > 0 for d in (*found, *spans)),
        "mittel_mindestens_0.05": all(m >= MIN_GAIN for m in means.values()),
        "nicht_weniger_gueltige_antworten": all(
            b["gueltig"] >= a["gueltig"] for a, b in zip(v1, v2, strict=True)
        ),
        "zusaetzliche_aus_zwei_familien": len(extra_families) >= MIN_FAMILIES,
    }
    if all(conditions.values()):
        verdict = "besser"
    elif any(m <= 0 for m in means.values()):
        verdict = "nicht besser"
    else:
        verdict = "nicht entscheidbar"
    return {
        "urteil": verdict,
        "regel": RULE,
        "differenz_je_seed": {
            "gefunden": [float(d) for d in found],
            "beleg_f1": spans,
        },
        "mittlere_differenz": {k: float(m) for k, m in means.items()},
        "bedingungen": conditions,
        "zusaetzliche_eintraege": len(extra),
        "familien_der_zusaetzlichen": extra_families,
    }


def spans_learned(
    v1: Sequence[float], v2: Sequence[float], whole_sentence: float
) -> dict:
    """:data:`SPAN_RULE` on the mean F1 of the three seeds of both versions."""

    differences = [round(b - a, DIGITS) for a, b in zip(v1, v2, strict=True)]
    mean = round(statistics.fmean(differences), DIGITS)
    level = round(statistics.fmean(v2) - whole_sentence, DIGITS)
    return {
        "gelernt": mean >= float(MIN_GAIN)
        and all(d > 0 for d in differences)
        and level > 0,
        "regel": SPAN_RULE,
        "differenz_je_seed": differences,
        "mittlere_differenz": mean,
        "mittel_v2_minus_ganzer_satz": level,
    }


def predictions(
    items: Sequence[dict], answers: Mapping[str, dict], *, lenient: bool = False
) -> list[em.Prediction]:
    """The recorded answers read under the contract; ``lenient`` forgives ``art`` as a string."""

    out = []
    for item in items:
        raw = answers[item["sentence_id"]]
        if lenient:
            raw = raw | {"text": dr.lenient_art(raw["text"])}
        out.append(te.to_prediction(item, raw))
    return out


def arm_facts(items: Sequence[dict], preds: Sequence[em.Prediction]) -> dict:
    """What the rule reads of one arm, and its evidence F1 with the controls in place of its spans:
    the same found entries with the whole sentence and with the first 100 characters."""

    score = em.score(items, preds)
    named = {
        p.sentence_id: {r.position for r in p.records} if p.contract_valid else set()
        for p in preds
    }
    keys = {
        (i["sentence_id"], g["position"])
        for i in items
        for g in i["gold"]
        if g["position"] in named[i["sentence_id"]]
    }
    controls = {
        name: statistics.fmean(
            _f1(i, span, g) if (i["sentence_id"], g["position"]) in keys else 0.0
            for i in items
            for g in i["gold"]
            for span in [control(i, g)]
        )
        for name, control in _CONTROLS.items()
        if name in {"ganzer_satz", "erste_100"}
    }
    return {
        "gefunden": score["position"]["matched"],
        "eintraege": score["n_gold"],
        "ausgegeben": score["n_pred"],
        "beleg_f1": score["evidence_span_f1"]["mean"],
        "beleg_f1_ganzer_satz": controls["ganzer_satz"],
        "beleg_f1_erste_100": controls["erste_100"],
        "gueltig": score["validity"]["contract_valid"],
        "saetze": score["n_sentences"],
        "schluessel": keys,
    }


def span_prefixes(item: dict) -> list[str]:
    """Per gold entry, in the order of the target: the correct answer up to its two numbers.

    The prefix of a later entry holds the spans of the entries before it.
    """

    out, at = [], 0
    for _ in item["gold"]:
        at = item["target"].index(_EVIDENCE, at) + len(_EVIDENCE)
        out.append(item["target"][:at])
    return out


def read_span(text: str, sentence: str) -> tuple[int, int] | None:
    """The two written numbers, or None when they are no span of the sentence (the contract's test)."""

    match = _NUMBERS.match(text)
    if match is None:
        return None
    start, end = int(match[1]), int(match[2])
    return (start, end) if 0 <= start < end <= len(sentence) else None


def score_spans(items: Sequence[dict], answers: Sequence[dict]) -> dict:
    """Mean token F1 of the written spans over all gold entries, and over the first entry of each
    sentence alone (whose prefix shows no span of his)."""

    by_key = {(a["sentence_id"], a["index"]): a["text"] for a in answers}
    scores, first, valid, equal = [], [], 0, 0
    for item in items:
        for index, gold in enumerate(item["gold"]):
            span = read_span(by_key[(item["sentence_id"], index)], item["sentence"])
            valid += span is not None
            equal += span == tuple(gold["beleg"])
            scores.append(_f1(item, span, gold))
            if index == 0:
                first.append(scores[-1])
    return {
        "n": len(scores),
        "f1": statistics.fmean(scores),
        "gueltig": valid,
        "gleich": equal,
        "n_erste": len(first),
        "f1_erste": statistics.fmean(first),
    }


def span_controls(items: Sequence[dict]) -> dict:
    """The same F1 for spans no model wrote: whole sentence, first 100 characters, both rules E."""

    out = {}
    for name, control in _CONTROLS.items():
        pairs = [(i, g, k) for i in items for k, g in enumerate(i["gold"])]
        scores = [_f1(i, control(i, g), g) for i, g, _ in pairs]
        first = [s for s, (_, _, k) in zip(scores, pairs, strict=True) if k == 0]
        out[name] = {
            "f1": statistics.fmean(scores),
            "f1_erste": statistics.fmean(first),
            "gleich": sum(tuple(control(i, g)) == tuple(g["beleg"]) for i, g, _ in pairs),
        }
    return out


def training_facts(items: Sequence[dict], answers: Mapping[str, dict]) -> dict:
    """How many training sentences an adapter answers with a record and how many entries it finds."""

    preds = predictions(items, answers)
    score = em.score(items, preds)
    return {
        "saetze": len(items),
        "mit_eintrag": sum(bool(p.contract_valid and p.records) for p in preds),
        "ziele_mit_eintrag": sum(bool(i["gold"]) for i in items),
        "gefunden": score["position"]["matched"],
        "eintraege": score["n_gold"],
        "ungueltig": score["validity"]["contract_failures"],
    }


def build_report(v1_dir: Path, v2_dir: Path, runs: Path) -> dict:
    """The whole comparison from the recorded answers."""

    freeze = verify_freeze()
    data = {
        v: {r: load_data(d, v, r) for r in ds.DATASET_ROLES}
        for v, d in zip(VERSIONS, (v1_dir, v2_dir), strict=True)
    }
    reference = data["v2"]["dev"]
    primary = [i for i in reference if i["primary"]]
    enumerations = [i for i in reference if not i["primary"]]
    folders = {"base": Path(runs) / "base"} | {
        f"{v}-seed-{s}": Path(runs) / v / f"adapter-seed-{s}"
        for v in VERSIONS
        for s in SEEDS
    }
    answers = {n: _by_id(f / "dev-answers.jsonl") for n, f in folders.items()}
    facts = {n: arm_facts(primary, predictions(primary, a)) for n, a in answers.items()}
    facts["regex"] = arm_facts(primary, te.regex_predictions(primary))
    scores = {n: em.score(primary, predictions(primary, a)) for n, a in answers.items()}
    families = {
        (i["sentence_id"], g["position"]): i["family_id"]
        for i in primary
        for g in i["gold"]
    }
    seeds = {v: [facts[f"{v}-seed-{s}"] for s in SEEDS] for v in VERSIONS}
    return {
        "format": "tarifhub-z3-v2-report/1",
        "frozen_at": freeze["frozen_at"],
        "referenz": {
            "saetze": len(primary),
            "eintraege": len(families),
            "eintraege_je_familie": _count(families.values()),
        },
        "entscheid": decide(seeds["v1"], seeds["v2"], families),
        "arme": {n: _public(f) for n, f in facts.items()},
        "art_vergeben": {
            n: _public(arm_facts(primary, predictions(primary, a, lenient=True)))
            for n, a in answers.items()
        },
        "aufzaehlungen": {
            n: _public(arm_facts(enumerations, predictions(enumerations, a)))
            for n, a in answers.items()
        },
        "kontrollen_beleg": span_controls(primary),
        "h2_zur_illustration": {
            v: em.decide_h2(scores["base"], [scores[f"{v}-seed-{s}"] for s in SEEDS])
            for v in VERSIONS
        },
        "bewertung": scores,
        "diagnose_training": _training(data, folders),
        "diagnose_spannen": _spans(primary, enumerations, folders),
    }


def main(argv: list[str] | None = None) -> int:
    """CLI: check the inputs, or write the comparison and print the verdict."""

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--v1", type=Path, required=True, help="V1 dataset dir")
    parser.add_argument("--v2", type=Path, required=True, help="V2 dataset dir")
    parser.add_argument("--runs", type=Path, help="without it the inputs are checked")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if (args.runs is None) != (args.out is None):
        parser.error("--runs and --out go together")
    if args.runs is None:
        record = check_inputs(args.v1, args.v2)
        print(f"inputs as frozen at {record['frozen_at']}")
        return 0
    report = build_report(args.v1, args.v2, args.runs)
    args.out.write_text(
        json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["entscheid"], ensure_ascii=False, indent=1))
    return 0


def _training(data: dict, folders: Mapping[str, Path]) -> dict:
    """Diagnostic 7a: the 64 sentences both versions share, on V2's targets, and each own set."""

    own = {v: [i for i in data[v]["train"] if i["primary"]] for v in VERSIONS}
    v1_text = {i["sentence_id"]: i["sentence"] for i in own["v1"]}
    shared = [i for i in own["v2"] if v1_text.get(i["sentence_id"]) == i["sentence"]]
    out = {}
    for name, folder in folders.items():
        if name == "base":
            continue
        answers = _by_id(folder / "train-answers.jsonl")
        out[name] = {
            "gemeinsame_saetze": training_facts(shared, answers),
            "eigene_daten": training_facts(own[name[:2]], answers),
        }
    return out


def _spans(
    primary: Sequence[dict], enumerations: Sequence[dict], folders: Mapping[str, Path]
) -> dict:
    """Diagnostic 7b: the two numbers alone, without the chance to abstain."""

    written = {n: dr.load_answers(f / "spans.jsonl") for n, f in folders.items()}
    arms = {n: score_spans(primary, a) for n, a in written.items()}
    controls = span_controls(primary)
    means = {v: [arms[f"{v}-seed-{s}"]["f1"] for s in SEEDS] for v in VERSIONS}
    return {
        "arme": arms,
        "kontrollen": controls,
        "aufzaehlungen": {n: score_spans(enumerations, a) for n, a in written.items()},
        "kontrollen_aufzaehlungen": span_controls(enumerations),
        "regel": spans_learned(means["v1"], means["v2"], controls["ganzer_satz"]["f1"]),
    }


_CONTROLS = {
    "ganzer_satz": lambda i, _: (0, len(i["sentence"])),
    "erste_100": lambda i, _: (0, min(FIRST_CHARS, len(i["sentence"]))),
    "regel_v1": lambda i, g: ds.evidence_span(i["sentence"], g["position"]),
    "regel_neu": lambda i, g: rules.evidence_span(i["sentence"], g["position"]),
}


def _f1(item: dict, span: Sequence[int] | None, gold: dict) -> float:
    if span is None:
        return 0.0
    sentence = item["sentence"]
    return em.token_f1(sentence[slice(*span)], sentence[slice(*gold["beleg"])])


def _by_id(path: Path) -> dict[str, dict]:
    return {a["sentence_id"]: a for a in dr.load_answers(path)}


def _public(facts: Mapping) -> dict:
    found = [list(k) for k in sorted(facts["schluessel"])]
    return {k: v for k, v in facts.items() if k != "schluessel"} | {"treffer": found}


def _count(values: object) -> dict[str, int]:
    out: dict[str, int] = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return dict(sorted(out.items()))


if __name__ == "__main__":
    raise SystemExit(main())
