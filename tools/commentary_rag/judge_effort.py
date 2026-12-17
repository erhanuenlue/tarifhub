"""What the calls of the second judge took (#184): reasoning and output tokens, seconds, answers cut
off at the limit, and the runs of the Google arm by how many calls ran side by side. Computed
offline from the raw logs as two blocks of Markdown. No decision rule stands here.

    python tools/commentary_rag/judge_effort.py --write <folder of the measurement>

Tokens and cut-off answers of a sheet are read only once its labels exist. The stages of
concurrency cover every set: of a sealed one they read times, tokens and technical errors alone.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_replay
import judge_eval as je
import judge_runs as jr
import judge_tables
import judge_v2 as jv

SETS = ("s1", "s2", "s3")
TECHNICAL = (
    "run_id", "at", "variant", "provider", "pass", "statement", "attempt", "final", "error",
    "tokens", "latency_s",
)  # fmt: skip
PAIR = ("V2a", "V2b")
SHOWN = ("d057",)  # shown in every pass, beside every statement with a cut-off answer


def calls(name: str) -> list[dict]:
    """The final entries of a set's variants, with their technical fields alone."""
    every = jv.variants()
    return [
        {k: e[k] for k in TECHNICAL}
        for e in jr.entries(name)
        if e["final"] and e["variant"] in every
    ]


def spread(values: Sequence[float]) -> dict:
    """Median, 90th and 95th percentile and maximum; a percentile is a value that occurs (nearest
    rank)."""
    ordered = sorted(values)

    def rank(share: float) -> float:
        return ordered[math.ceil(round(share * len(ordered), 6)) - 1]

    return {
        "n": len(ordered),
        "median": median(ordered),
        "p90": rank(0.9),
        "p95": rank(0.95),
        "max": ordered[-1],
    }


def _seconds(entries: Sequence[Mapping]) -> list[float]:
    """The latency of the calls that no pause overlapped."""
    return [e["latency_s"] for e in entries if not je._held(e)]


# --- tokens and answers cut off -----------------------------------------------------------------------


def effort(name: str) -> dict:
    """Per variant the tokens, seconds and cut-off answers of an open set; V2a against V2b on the
    same statement and pass; every pass of the statements that were cut off. The corrected
    statements of S1 stand outside, as the plan says."""
    if je.sealed(name):
        raise SystemExit(f"{name} is sealed until its labels exist")
    of: dict[str, list[dict]] = defaultdict(list)
    for e in calls(name):
        if e["tokens"].get("output") is not None and not je._corrected(name, e["statement"]):
            of[e["variant"]].append(e)
    cut = {e["statement"] for es in of.values() for e in es if e["error"] == "truncated"}
    return {
        "set": name,
        "variants": {v: _variant(v, of[v]) for v in jv.variants() if v in of},
        "pairs": [_pair(of)] if all(v in of for v in PAIR) else [],
        "traces": _traces(name, {*cut, *SHOWN}),
    }


def _variant(variant: str, entries: Sequence[Mapping]) -> dict:
    half = jv.variants()[variant].max_output_tokens / 2
    by_pass: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for e in entries:
        by_pass[str(e["pass"])][0] += e["error"] == "truncated"
        by_pass[str(e["pass"])][1] += 1
    return {
        "reasoning": spread([e["tokens"]["reasoning"] or 0 for e in entries]),
        "output": spread([e["tokens"]["output"] for e in entries]),
        "seconds": spread(_seconds(entries)),
        "cut_off": dict(sorted(by_pass.items())),
        "above_half": sum(e["tokens"]["output"] > half for e in entries),
    }


def _pair(of: Mapping[str, Sequence[Mapping]]) -> dict:
    left, right = ({(e["statement"], e["pass"]): e for e in of[v]} for v in PAIR)
    both = [(left[k], right[k]) for k in left if k in right]
    tokens = [(a["tokens"]["reasoning"], b["tokens"]["reasoning"]) for a, b in both]
    cut = [(a["error"] == "truncated", b["error"] == "truncated") for a, b in both]
    return {
        "pair": list(PAIR),
        "n": len(both),
        "b_more": sum(b > a for a, b in tokens),
        "median_difference": median(b - a for a, b in tokens),
        "median_ratio": round(median(b / a for a, b in tokens if a), 2),
        "cut_off": {
            "both": cut.count((True, True)),
            "only_a": cut.count((True, False)),
            "only_b": cut.count((False, True)),
        },
    }


def _traces(name: str, statements: set[str]) -> dict:
    """Every pass of a statement in both forms, with the overall verdict or the technical error."""
    out: dict = defaultdict(lambda: defaultdict(list))
    for e in jr.entries(name):
        if e["final"] and e["variant"] in PAIR and e["statement"] in statements:
            out[e["statement"]][e["variant"]].append(
                {
                    "pass": e["pass"],
                    "reasoning": e["tokens"].get("reasoning"),
                    "output": e["tokens"].get("output"),
                    "seconds": None if je._held(e) else e["latency_s"],
                    "result": e["error"] or e["answer"]["urteil"],
                }
            )
    return {
        s: {v: sorted(ps, key=lambda p: p["pass"]) for v, ps in sorted(of.items())}
        for s, of in sorted(out.items())
    }


# --- the stages of concurrency --------------------------------------------------------------------------


def stages() -> dict:
    """The recorded runs that asked Google, the Google arm's latency by how many calls ran side by
    side, and the technical error of every lost call. They describe the runs, so every call counts,
    those on the corrected statements of S1 too."""
    file = jr.RAW / "runs.json"
    recorded = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    runs = {run: r for run, r in recorded.items() if r.get("asked", {}).get("google")}
    before = jv.load()["providers"]["google"]["workers"]  # the runs before the record
    by: dict = defaultdict(lambda: defaultdict(list))
    lost: dict[str, list[str]] = {run: [] for run in runs}
    for name in SETS:
        for e in calls(name):
            if e["provider"] != "google":
                continue
            if e["error"] in jr.LOST or e["tokens"].get("output") is None:  # as the runner counts
                lost.setdefault(e["run_id"], []).append(e["error"])
                continue
            workers = runs[e["run_id"]]["workers"]["google"] if e["run_id"] in runs else before
            by[workers][e["variant"]].append(e)
    return {
        "runs": runs,
        "latency": {
            str(workers): {v: _latency(es) for v, es in sorted(of.items())}
            for workers, of in sorted(by.items())
        },
        "lost": lost,
    }


def _latency(entries: Sequence[Mapping]) -> dict:
    timed = [e for e in entries if not je._held(e)]
    return {
        "seconds": spread(_seconds(entries)),
        "tokens_per_second": round(
            median(e["tokens"]["output"] / e["latency_s"] for e in timed), 1
        ),
    }


# --- as text -----------------------------------------------------------------------------------------


def _n(value: float | None) -> str:
    """A token count with its thousands, seconds with one decimal."""
    if value is None:
        return "paused"
    return f"{value:,.0f}" if value >= 1000 or value == int(value) else f"{value:,.1f}"


def effort_text() -> str:
    """The tables of every open set; a sealed one is named and has none."""
    opened = [effort(name) for name in SETS if not je.sealed(name)]
    every = [(made["set"].upper(), v, of) for made in opened for v, of in made["variants"].items()]
    parts = [
        judge_tables.table(
            ("Set", "Variant", "Per call", "Calls", "Median", "P90", "P95", "Max"),
            [
                (name, v, title, of[key]["n"], *(_n(of[key][k]) for k in ("median", "p90", "p95", "max")))
                for name, v, of in every
                for key, title in (
                    ("reasoning", "reasoning tokens"),
                    ("output", "output tokens, reasoning included"),
                    ("seconds", "seconds"),
                )
            ],
        ),
        judge_tables.table(
            ("Set", "Variant", "Cut off, per pass", "Cut off, all passes", "Above half the limit"),
            [_cut_off_row(*row) for row in every],
        ),
        judge_tables.table(
            ("Set", "Same statement and pass", "V2b reasons longer", "Median difference, tokens",
             "Median ratio V2b / V2a", "Cut off: both, only V2a, only V2b"),
            [
                (made["set"].upper(), p["n"], f"{p['b_more']} of {p['n']}", _n(p["median_difference"]),
                 p["median_ratio"], ", ".join(str(p["cut_off"][k]) for k in ("both", "only_a", "only_b")))
                for made in opened
                for p in made["pairs"]
            ],
        ),
        judge_tables.table(
            ("Set", "Statement", "Variant", "Reasoning tokens, passes 1 / 2 / 3", "Seconds", "Result"),
            [
                (made["set"].upper(), statement, v,
                 *(" / ".join(_n(p[k]) for p in ps) for k in ("reasoning", "seconds")),
                 " / ".join(p["result"] for p in ps))
                for made in opened
                for statement, of in made["traces"].items()
                for v, ps in of.items()
            ],
        ),
    ]  # fmt: skip
    closed = [
        f"{name.upper()} is sealed: no figure of this section until Erhan's verdicts on it exist."
        for name in SETS
        if je.sealed(name)
    ]
    return "\n\n".join([*parts, *closed]) + "\n"


def _cut_off_row(name: str, variant: str, of: Mapping) -> tuple:
    cells = of["cut_off"].values()
    whole = je.proportion(sum(k for k, _ in cells), sum(n for _, n in cells))
    return (
        name,
        variant,
        judge_tables.passes([f"{k} of {n}" for k, n in cells]),
        judge_tables.counts([whole]),
        f"{of['above_half']} of {of['output']['n']}",
    )


def stages_text() -> str:
    """The recorded runs, the latency per stage, and the lost calls."""
    made = stages()
    parts = [
        judge_tables.table(
            ("Run", "Set", "Passes", "Workers", "Start gap, s", "Hold, s", "From (UTC)", "To (UTC)",
             "Asked", "Lost", "Holds", "Stopped", "Calls per minute"),
            [_run_row(run, r) for run, r in made["runs"].items()],
        ),
        judge_tables.table(
            ("Side by side", "Variant", "Calls", "Seconds, median", "Seconds, P90", "Output tokens per second, median"),
            [
                (workers, v, of["seconds"]["n"], _n(of["seconds"]["median"]), _n(of["seconds"]["p90"]),
                 of["tokens_per_second"])
                for workers, variants in made["latency"].items()
                for v, of in variants.items()
            ],
        ),
        judge_tables.table(
            ("Run", "Technical error of its lost calls"),
            [(run, ", ".join(errors) or "none") for run, errors in made["lost"].items()],
        ),
    ]  # fmt: skip
    return "\n\n".join(parts) + "\n"


def _run_row(run: str, r: Mapping) -> tuple:
    began, ended = (datetime.fromisoformat(r[k]) for k in ("from", "to"))
    asked, lost, holds = (r[k].get("google", 0) for k in ("asked", "lost", "holds"))
    minutes = (ended - began).total_seconds() / 60
    return (
        run,
        r["set"].upper(),
        ", ".join(map(str, r["passes"])),
        r["workers"]["google"],
        _n(r["google_start_gap_s"]),
        _n(r["hold_after_failed_attempt_s"]),
        f"{began:%H:%M:%S}",
        f"{ended:%H:%M:%S}",
        asked,
        lost,
        holds,
        r["stopped"].get("google", "no"),
        round(asked / minutes, 1),
    )


def text() -> str:
    """Both blocks as the logs give them."""
    made = {"concurrency": stages_text(), "effort": effort_text()}
    return je.blocks("Calls, tokens and runs", made)


def main(argv: Sequence[str] | None = None) -> int:
    """Print both blocks, or write them into a measurement's folder."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", type=Path, metavar="FOLDER", help="the measurement's folder")
    args = parser.parse_args(argv)
    if not args.write:
        print(text(), end="")
        return 0
    target = args.write / jr.EVIDENCE.name / "effort.md"
    gate_replay.allow(target)
    gate_replay.write({target: text()})
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
