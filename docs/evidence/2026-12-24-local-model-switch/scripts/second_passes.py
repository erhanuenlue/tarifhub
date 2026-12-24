"""V1b over the judged rows, three passes, asked and logged as ``judge_runs.py`` does it.

    python second_passes.py prepare            # offline: the rows as V1b is asked them
    python second_passes.py run --limit 90     # PAID; only after the verdicts are committed
    python second_passes.py state              # calls, errors, cost; no verdict

Wording, schema, model, effort, timeout (600 s), workers (8) and retry rule are the frozen ones of 16
December: ``judge_runs.check_freeze`` refuses anything else. Every attempt is appended to ``raw/sheet.jsonl``,
a stored final answer is never asked again, and a provider without credit stops the run.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from collections.abc import Mapping, Sequence

from design import FOLDER, ROOT, SCRATCH

sys.path.insert(0, str(ROOT / "tools/commentary_rag"))

import judge_runs as jr
import judge_v2 as jv

SET, VARIANT, PASSES = "sheet", "V1b", (1, 2, 3)
STATEMENTS, ENVELOPES = FOLDER / "judged-statements.jsonl", FOLDER / "envelopes.json"
VERDICTS = FOLDER / "verdicts-erhan.json"


def configure() -> None:
    """Point the frozen runner at this measurement's set and log; its freeze record stays that of 16 December."""
    jr.RAW, jr.PAUSE = FOLDER / "raw", SCRATCH / "pause"
    jr.SETS[SET] = (ENVELOPES, STATEMENTS)


def statements(drawn: Sequence[Mapping], judged: Sequence[int]) -> list[dict]:
    """The judged rows as the runner reads a set: number, words, citations; no verdict and no group."""
    return [{"nr": r["row"], "text": r["text"], "citations": r["citations"]} for r in drawn if r["row"] in judged]


def committed() -> str:
    """The commit that holds the verdicts; refused before there is one."""
    name = VERDICTS.relative_to(ROOT).as_posix()
    commit = subprocess.run(
        ["git", "log", "-1", "--format=%H", "--", name], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()
    if not commit:
        raise SystemExit("Erhan's verdicts are not committed: V1b is not asked before")
    return commit


def answers() -> dict[tuple[int, int], jv.Verdict]:
    """(pass, row) to what the release rule makes of the logged final answer, read again and equal to the log."""
    configure()
    held, calls = jr.load_set(SET).envelopes, {c.call.id: c.call for c in jr.load_set(SET).cases}
    out = {}
    for e in jr.entries(SET):
        if not e["final"]:
            continue
        cited = {pid: held[pid] for pid in calls[e["statement"]].citations}
        text = None if e["answer"] is None else json.dumps(e["answer"])
        verdict = jv.read(text, e["error"], e["form"], cited)
        if (verdict.released, verdict.cause) != (e["released"], e["cause"]):
            raise ValueError(f"pass {e['pass']} {e['statement']}: the log disagrees")
        key = (e["pass"], int(e["statement"].removeprefix("r")))
        if key in out or e["variant"] != VARIANT:
            raise ValueError(f"{key}: a second final answer")
        out[key] = verdict
    return out


def state() -> dict:
    """What may be said without a verdict: calls, technical errors, cost, seconds, first and last call."""
    configure()
    logged = jr.entries(SET)
    finals = [e for e in logged if e["final"]]
    return {
        "final": len(finals),
        "attempts": len(logged),
        "technical_errors": dict(Counter(e["error"] for e in finals if e["error"])),
        "retried": dict(Counter(e["error"] for e in logged if not e["final"])),
        "models": sorted({e["model"] for e in finals if e["model"]}),
        "cost_usd": round(sum(e["cost_usd"] for e in logged), 4),
        "from": min((e["at"] for e in logged), default=None),
        "to": max((e["at"] for e in logged), default=None),
    }


def main(argv: Sequence[str] | None = None) -> int:
    """See the module's head."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    commands.add_parser("state")
    commands.add_parser("run").add_argument("--limit", type=float, required=True)
    args = parser.parse_args(argv)
    configure()
    if args.command == "prepare":
        import verdicts  # noqa: PLC0415

        given, _ = verdicts.split(VERDICTS.read_text(encoding="utf-8"))
        drawn = json.loads((FOLDER / "key.json").read_text(encoding="utf-8"))["rows"]
        made = statements(drawn, list(verdicts.read(given)))
        STATEMENTS.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in made), encoding="utf-8")
        result: dict = {"rows": len(made)}
    elif args.command == "state":
        result = state()
    else:
        import httpx  # noqa: PLC0415

        commit = committed()
        with jr._exclusive_cli(), httpx.Client(limits=httpx.Limits(max_connections=64)) as client:
            done = jr.run(SET, names=[VARIANT], passes=PASSES, limits={"openai": args.limit}, env=os.environ, client=client)
        result = {"verdicts": commit, "asked": done["asked"], "stopped": done["stopped"], "spent": done["spent"]["openai"]}
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
