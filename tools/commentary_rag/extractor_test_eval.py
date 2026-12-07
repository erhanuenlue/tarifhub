"""The frozen Z3 test evaluation: base, three adapter seeds and the regex arm on the test families.

Written and frozen before the first Z3 model run (2026-12-02) and not run during development:
no model sees a test-family sentence before the one test run. It refuses to start unless

* ``--run-frozen-test`` is given (the one test run, after Erhan's go and the hand check of every
  test gold span, ZB1),
* the split hashes to the frozen value (:func:`extractor_dataset.load_split`), and
* this file, ``extractor_metrics.py``, the system prompt and the chat template hash to the values in
  ``extractor_h2_freeze.json``.

It then builds the items of the test families from the pinned probe records (role ``test`` only),
sizes the token cap at twice the longest test answer, generates with the base and each adapter
through the same rendering and greedy decoding (:mod:`extractor_mlx`), runs the regex arm, scores
every arm with the frozen metrics, primary sentences (at most 3 codes) and enumerations apart,
and applies decision rule H2 to the primary sentences. The sealed 2027 material is not read
here; it enters only after its curation under frozen rules (split README).

    python3 extractor_test_eval.py --records <records.json> --model <mlx model dir> \\
        --adapters <seed0> <seed1> <seed2> --out <dir> --run-frozen-test
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import extractor_dataset as ds
import extractor_metrics as em

HERE = Path(__file__).resolve().parent
FROZEN_FILES = ("extractor_metrics.py", "extractor_test_eval.py")
CURATED_TIER = "sealed-2027"
CURATED_KEYS = (
    "sentence_id",
    "group",
    "edition",
    "sentence",
    "codes",
    "primary",
    "gold",
    "target",
)

Generate = Callable[[str, "Path | None", list[dict], int], list[dict]]


class FreezeMismatch(RuntimeError):
    """A frozen definition changed after the freeze record: no test evaluation."""


def freeze_digests() -> dict:
    """The current hashes of everything the freeze record pins."""

    return {
        "files": {
            name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
            for name in FROZEN_FILES
        },
        "prompt_sha256": hashlib.sha256(ce.SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
        "template_sha256": ce.template_sha256(),
        "split_sha256": ds.SPLIT_SHA256,
    }


def verify_freeze(freeze_file: Path = em.FREEZE_FILE) -> dict:
    """The freeze record, refused unless every pinned hash still holds."""

    record = json.loads(Path(freeze_file).read_text(encoding="utf-8"))
    current = freeze_digests()
    for key, value in current.items():
        if record.get(key) != value:
            raise FreezeMismatch(f"{key} differs from the freeze record {freeze_file}")
    return record


def to_prediction(item: dict, raw: dict) -> em.Prediction:
    """A generated answer read under the contract; a cap hit (``finish_reason`` length) fails."""

    parsed = ce.parse_output(
        raw["text"], item["sentence"], truncated=raw.get("finish_reason") == "length"
    )
    return em.Prediction(
        sentence_id=item["sentence_id"],
        records=parsed.records,
        json_valid=parsed.json_valid,
        contract_valid=parsed.contract_valid,
        truncated=parsed.error is not None and "truncated" in parsed.error,
        error=parsed.error,
        wall_s=raw.get("wall_s"),
    )


def regex_predictions(items: Sequence[dict]) -> list[em.Prediction]:
    """The regex arm's predictions."""

    return [
        em.Prediction(
            sentence_id=i["sentence_id"],
            records=ce.regex_extract(i["sentence"], i["edition"]),
        )
        for i in items
    ]


def run(  # noqa: PLR0913 - the run's inputs, its output folder and the generator seam
    records: Sequence[dict],
    split_dir: Path,
    adapters: Sequence[str | Path],
    model: str,
    out_dir: Path,
    *,
    generate: Generate | None = None,
    curated: Sequence[dict] = (),
) -> dict:
    """The test evaluation; returns and writes ``test-result.json``.

    ``curated`` holds the sealed-2027 items once an independent curator has prepared them under
    frozen rules: dataset-shaped items tagged ``holdout_tier: sealed-2027``, none from a split
    family. They are scored with the test-family items.
    """

    freeze = verify_freeze()
    guard = ds.RoleGuard(ds.load_split(split_dir))
    items = ds.build_items(records, guard, ("test",), frozen_test=True)
    items += _curated(curated, guard)
    max_tokens = ce.max_new_tokens(i["target"] for i in items)
    generate = generate or _mlx_generate
    arms: dict[str, list[em.Prediction]] = {}
    raw_base = generate(model, None, items, max_tokens)
    arms["base"] = [to_prediction(i, r) for i, r in zip(items, raw_base, strict=True)]
    for seed, adapter in enumerate(adapters):
        raw = generate(model, Path(adapter), items, max_tokens)
        arms[f"adapter-seed-{seed}"] = [
            to_prediction(i, r) for i, r in zip(items, raw, strict=True)
        ]
    arms["regex"] = regex_predictions(items)
    scored = {name: _split_scores(items, preds) for name, preds in arms.items()}
    h2 = _h2(scored, len(adapters))
    result = {
        "roles": ["test"],
        "items": len(items),
        "max_tokens": max_tokens,
        "freeze": freeze,
        "arms": scored,
        "h2": h2,
    }
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "test-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return result


def main(argv: list[str] | None = None) -> int:
    """CLI; without ``--run-frozen-test`` it refuses before reading anything."""

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--split-dir", type=Path, default=ds.SPLIT_DIR)
    parser.add_argument("--model", required=True)
    parser.add_argument("--adapters", nargs=3, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--curated-items", type=Path, help="JSONL of curated sealed-2027 items"
    )
    parser.add_argument("--run-frozen-test", action="store_true")
    args = parser.parse_args(argv)
    if not args.run_frozen_test:
        print(
            "refused: the frozen test run needs --run-frozen-test (one run, after Erhan's go "
            "and the hand check of every test gold span)",
            file=sys.stderr,
        )
        return 2
    curated = (
        [
            json.loads(line)
            for line in args.curated_items.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if args.curated_items
        else []
    )
    result = run(
        ds.load_records(args.records),
        args.split_dir,
        args.adapters,
        args.model,
        args.out,
        curated=curated,
    )
    print(json.dumps(result["h2"], ensure_ascii=False, indent=1))
    return 0


def _h2(scored: dict, n_adapters: int) -> dict:
    """H2 on the primary sentences; without any (enumerations only) it is not decidable."""

    if scored["base"]["primary"] is None:
        return {
            "verdict": "nicht entscheidbar",
            "rule": em.RULE_H2,
            "reason": "no primary test sentence (at most 3 codes): enumerations only",
        }
    return em.decide_h2(
        scored["base"]["primary"],
        [scored[f"adapter-seed-{s}"]["primary"] for s in range(n_adapters)],
    )


def _curated(curated: Sequence[dict], guard: ds.RoleGuard) -> list[dict]:
    out = []
    for item in curated:
        missing = [k for k in CURATED_KEYS if k not in item]
        if missing or item.get("holdout_tier") != CURATED_TIER:
            raise ds.RoleRefused(
                f"curated item {item.get('sentence_id')}: missing "
                f"{missing or ['holdout_tier ' + CURATED_TIER]}"
            )
        if guard.role(item["sentence_id"]) != "unassigned":
            raise ds.RoleRefused(
                f"curated item {item['sentence_id']} is a split-family sentence"
            )
        out.append(item | {"role": "test"})
    return out


def _split_scores(items: Sequence[dict], predictions: Sequence[em.Prediction]) -> dict:
    by_id = {p.sentence_id: p for p in predictions}
    out = {}
    for name, keep in (("primary", True), ("enumerations", False)):
        subset = [i for i in items if i["primary"] is keep]
        out[name] = (
            em.score(subset, [by_id[i["sentence_id"]] for i in subset])
            if subset
            else None
        )
    return out


def _mlx_generate(
    model: str, adapter: Path | None, items: list[dict], max_tokens: int
) -> list[dict]:
    import extractor_mlx  # noqa: PLC0415 - mlx exists only in the Apple-silicon scratch env

    return extractor_mlx.generate_items(model, adapter, items, max_tokens)


if __name__ == "__main__":
    raise SystemExit(main())
