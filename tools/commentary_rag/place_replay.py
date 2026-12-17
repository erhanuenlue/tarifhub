"""Where the statements of the recorded runs stand (issue #194), offline: no model is called.

    python tools/commentary_rag/place_replay.py --against old_answer_gate.py --write places.json

Every recorded run the repository replays goes through the release gate with its own verdicts:
the live runs of ``gate_replay`` and its calibration set, the two rounds of ``passage_replay``, the
runs of ``facts_runs`` and those on the new questions (``judge_v0``). ``report`` counts per set who
released a statement, how many a code-confirmed one cites as the model wrote it and as it is shown,
and the statements without a place. ``--against`` takes another version of the gate
(``git show eba9c3c:tools/commentary_rag/answer_gate.py``) and lists every statement the two decide
differently. It prints no statement's wording: the labels of two sets are not imported yet.
"""

from __future__ import annotations

import argparse
import importlib.util
import inspect
import json
import sys
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import facts_runs
import gate_replay
import judge_v0
import passage_replay

EVIDENCE = gate_replay.EVIDENCE / "2026-12-16-source-place"
REPORT = gate_replay.MEASURED / EVIDENCE.name / "places.json"
SHEET = EVIDENCE / "blind-sheet.md"
DECISION = ("mark", "released", "confirmed_by", "cause", "reason")


@dataclass(frozen=True)
class Recorded:
    """One recorded run: the set it belongs to, what it was given, and the gate over it."""

    family: str
    run_id: str
    supplied: Sequence[str]
    records: Mapping[str, Mapping]
    gated: Callable[..., answer_gate.Gated]  # as it ran; ``second`` puts a second check on top


def recorded() -> Iterator[Recorded]:
    """Every recorded run with an answer, each with the passages it was given."""
    data, cuts = gate_replay.inputs(), passage_replay.inputs()
    for run_id, run in data["live_runs"].items():
        yield Recorded(
            "gate_replay", run_id, run["supplied"], data["records"], partial(gate_replay.live, run_id)
        )
    for run, gated in gate_replay.calibration():
        run_id = run["run_id"]
        again = partial(
            gate_replay.replay,
            gated.protocol["answer"],
            gate_replay.QUESTIONS[run["question"]],
            data["supplied"][run_id],
            gate_replay.recorded(_verdicts(gated)),
        )
        yield Recorded("calibration", run_id, data["supplied"][run_id], data["records"], again)
    for cut, runs in (
        ("before", passage_replay.recorded_runs()),
        ("after", passage_replay.live_runs()),
    ):
        for run_id, run in runs.items():
            off = run.get("off")
            again = partial(
                gate_replay.replay,
                run["answer"],
                ("4700.00",),
                run["supplied"],
                [] if off else gate_replay.recorded(run["verdicts"]),
                off,
                records=cuts[cut],
            )
            yield Recorded("passage_replay", run_id, run["supplied"], cuts[cut], again)
    for run in facts_runs.runs():
        if run["outcome"] == "answer":
            supplied = [*(pid for pid, _ in run["start"]), *run["found"]]
            yield Recorded(
                "facts_runs", run["run_id"], supplied, cuts["after"], partial(facts_runs.replayed, run)
            )
    for a in judge_v0.new_questions():
        again = partial(a.gate, gate_replay.recorded(a.verdicts))
        yield Recorded("new_questions", a.run_id, a.supplied, a.records, again)


def _verdicts(gated: answer_gate.Gated) -> dict:
    rows = gated.protocol["verification"]["source_check"].get("statements") or []
    return {f"{r['where']}:{r['index']}": r["verdicts"] for r in rows}


def counted(runs: Sequence[Recorded]) -> dict:
    """The counts of one set; a run is named only where a citation is no longer shown."""
    n, dropped = Counter(), Counter()
    for run in runs:
        gated = run.gated()
        cited = gated.protocol["answer"]["claims"]
        rows = [r for r in gated.protocol["gate"]["statements"] if r["where"] == "claims"]
        n["statements"] += len(rows)
        for c in gated.answer["claims"]:
            n["released"] += 1
            n[c["confirmed_by"]] += 1
            n["without"] += not (c["anchors"] or c["citations"])
            if c["confirmed_by"] == "brief":
                n["as cited"] += bool(cited[c["index"]]["citations"])
                n["as shown"] += bool(c["citations"])
        dropped.update({run.run_id: sum(len(r["dropped_citations"]) for r in rows)})
    return {
        "runs": len(runs),
        "statements": n["statements"],
        "released": n["released"],
        "released without a place": n["without"],
        "by the judges": n["judges"],
        "by the code": n["brief"],
        "by the code, with a cited passage": {k: n[k] for k in ("as cited", "as shown")},
        "citations dropped": {run_id: k for run_id, k in dropped.items() if k},
    }


def report() -> dict:
    """The counts per set."""
    sets: dict[str, list[Recorded]] = {}
    for run in recorded():
        sets.setdefault(run.family, []).append(run)
    return {
        "_label": "REPLAY: recorded answers and verdicts, no model called",
        "gate": answer_gate.VERSION,
        "sets": {name: counted(runs) for name, runs in sets.items()},
    }


def compared(other: Callable[..., answer_gate.Gated]) -> dict:
    """Every statement of the recorded runs that ``other`` decides differently from this gate."""

    def decisions() -> dict[tuple, dict]:
        return {
            (run.family, run.run_id, r["where"], r["index"]): {k: r[k] for k in DECISION}
            for run in recorded()
            for r in run.gated().protocol["gate"]["statements"]
        }

    own, after = answer_gate.gate, decisions()
    answer_gate.gate = _without_second(other)
    try:
        before = decisions()
    finally:
        answer_gate.gate = own
    moved = [
        {"statement": list(key), "before": before[key], "after": after[key]}
        for key in after
        if before[key] != after[key]
    ]
    return {"statements": len(after), "compared": list(DECISION), "moved": moved}


def _without_second(gate: Callable[..., answer_gate.Gated]) -> Callable[..., answer_gate.Gated]:
    """A gate from before the second check under this checkout's calls, which all name it: the
    recorded runs are read back in the mode ``baseline``, which that gate is."""
    takes = inspect.signature(gate).parameters.values()
    if any(p.name == "second" or p.kind is p.VAR_KEYWORD for p in takes):
        return gate

    def older(answer, *, second, **by):
        if second.mode != "baseline":
            raise ValueError("the other gate knows no second check")
        return gate(answer, **by)

    return older


def load(path: Path):
    """Another version of the gate, as a module of its own over this checkout's checks."""
    spec = importlib.util.spec_from_file_location("other_answer_gate", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main(argv: Sequence[str] | None = None) -> int:
    """Print the counts, or write them; with another gate also what it decides differently."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--against", type=Path, help="the other answer_gate.py")
    parser.add_argument("--write", type=Path)
    args = parser.parse_args(argv)
    gate_replay.allow(*filter(None, [args.write]))
    result = report()
    if args.against:
        other = load(args.against)
        result[f"against {other.VERSION}"] = compared(other.gate)
    text = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
    if args.write:
        gate_replay.write({args.write: text})
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
