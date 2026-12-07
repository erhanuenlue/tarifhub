"""The Z3 matched dev comparison: base, three adapter seeds and the regex arm on the dev families.

Reads the dev items (role guard: dev only) and each arm's recorded answers
(``<runs>/base/dev-answers.jsonl``, ``<runs>/adapter-seed-<n>/dev-answers.jsonl``), scores every arm with
the frozen metrics of :mod:`extractor_metrics` (primary sentences, enumerations and both), applies rule
H2 to the primary dev sentences for illustration only (dev is not the test), compares the arms
per independent group (family x year), and counts the kinds each arm predicted: the dev gold
holds one kind only, so an adapter that always answers the majority kind would look perfect on
``art`` there.

    python3 extractor_dev_report.py --data <dataset dir> --runs <runs dir> --out <report.json>
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extractor_dataset as ds
import extractor_metrics as em
import extractor_test_eval as te


def lenient_art(text: str) -> str:
    """A diagnostic reading, not the frozen contract: an ``art`` written as one string becomes a
    one-element list. Everything else stays as answered; non-JSON text is returned unchanged."""

    try:
        data = json.loads(text.strip())
    except json.JSONDecodeError:
        return text
    if isinstance(data, dict) and isinstance(data.get("aenderungen"), list):
        for item in data["aenderungen"]:
            if isinstance(item, dict) and isinstance(item.get("art"), str):
                item["art"] = [item["art"]]
    return json.dumps(data, ensure_ascii=False)


def load_answers(path: Path) -> list[dict]:
    """One arm's recorded answers (JSONL)."""

    return [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def build_report(
    items: Sequence[dict], runs_dir: Path, seeds: Sequence[int] = (0, 1, 2)
) -> dict:
    """Scores, H2 illustration, per-group pairs and predicted kinds for every arm."""

    guard = ds.RoleGuard(ds.load_split())
    for item in items:
        guard.require(item["sentence_id"], {"dev"})
    runs_dir = Path(runs_dir)
    arms: dict[str, list[em.Prediction]] = {}
    meta: dict[str, dict] = {}
    for name in ["base", *(f"adapter-seed-{s}" for s in seeds)]:
        answers = {
            a["sentence_id"]: a
            for a in load_answers(runs_dir / name / "dev-answers.jsonl")
        }
        arms[name] = [te.to_prediction(i, answers[i["sentence_id"]]) for i in items]
        meta[name] = _meta(runs_dir / name)
    lenient = {
        name: [
            te.to_prediction(i, a | {"text": lenient_art(a["text"])})
            for i, a in zip(items, _answers(runs_dir / name, items), strict=True)
        ]
        for name in arms
    }
    arms["regex"] = te.regex_predictions(items)
    scored = {name: _scores(items, preds) for name, preds in arms.items()}
    adapters = [scored[f"adapter-seed-{s}"]["primary"] for s in seeds]
    return {
        "items": len(items),
        "primary_items": sum(1 for i in items if i["primary"]),
        "arms": scored,
        "h2_rule_on_dev": em.decide_h2(scored["base"]["primary"], adapters)
        if len(adapters) == em.H2_SEEDS
        else None,
        "paired_by_group": _paired(scored, seeds),
        "lenient_art_diagnostic": {
            name: _scores(items, preds)["primary"] for name, preds in lenient.items()
        },
        "predicted_kinds": {
            name: dict(
                sorted(
                    Counter(
                        a
                        for p in preds
                        if p.contract_valid
                        for r in p.records
                        for a in r.art
                    ).items()
                )
            )
            for name, preds in arms.items()
        },
        "runs": meta,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI: write the dev comparison report."""

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--data", type=Path, required=True, help="dataset dir with dev.jsonl"
    )
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    items = [
        json.loads(line)
        for line in (args.data / "dev.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    report = build_report(items, args.runs)
    args.out.write_text(
        json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["h2_rule_on_dev"], ensure_ascii=False, indent=1))
    return 0


def _answers(folder: Path, items: Sequence[dict]) -> list[dict]:
    by_id = {a["sentence_id"]: a for a in load_answers(folder / "dev-answers.jsonl")}
    return [by_id[i["sentence_id"]] for i in items]


def _scores(items: Sequence[dict], predictions: Sequence[em.Prediction]) -> dict:
    by_id = {p.sentence_id: p for p in predictions}
    out = {}
    for name, keep in (
        ("primary", {True}),
        ("enumerations", {False}),
        ("all", {True, False}),
    ):
        subset = [i for i in items if i["primary"] in keep]
        out[name] = (
            em.score(subset, [by_id[i["sentence_id"]] for i in subset])
            if subset
            else None
        )
    return out


def _paired(scored: dict, seeds: Sequence[int]) -> dict:
    out = {}
    for group, base in scored["base"]["primary"]["per_group"].items():
        if not base["n_gold"]:
            continue
        adapters = [
            scored[f"adapter-seed-{s}"]["primary"]["per_group"][group] for s in seeds
        ]
        entry = {
            "n_gold": base["n_gold"],
            "base": {},
            "adapters": {},
            "adapter_mean_minus_base": {},
        }
        for key in ("field_accuracy", "macro_f1", "evidence_span_f1"):
            values = [a[key] for a in adapters]
            entry["base"][key] = base[key]
            entry["adapters"][key] = values
            entry["adapter_mean_minus_base"][key] = (
                statistics.fmean(values) - base[key]
                if base[key] is not None and None not in values
                else None
            )
        out[group] = entry
    return out


def _meta(folder: Path) -> dict:
    meta = {}
    answers_meta = folder / "dev-answers.meta.json"
    if answers_meta.exists():
        meta["generation"] = json.loads(answers_meta.read_text(encoding="utf-8"))
    train_log = folder / "train-log.json"
    if train_log.exists():
        log = json.loads(train_log.read_text(encoding="utf-8"))
        losses = log.pop("losses", {})
        meta["training"] = log | {
            "first_train_loss": (losses.get("train") or [{}])[0].get("train_loss"),
            "last_train_loss": (losses.get("train") or [{}])[-1].get("train_loss"),
            "val_loss": [v.get("val_loss") for v in losses.get("valid", [])],
        }
    return meta


if __name__ == "__main__":
    raise SystemExit(main())
