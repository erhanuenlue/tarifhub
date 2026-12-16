"""The measurement run of the second judge (#184): every statement of a set through every variant,
three independent passes, each raw answer stored once.

    python tools/commentary_rag/judge_runs.py smoke --limit openai=20 google=10       # PAID
    python tools/commentary_rag/judge_runs.py project --sets s1 s2 --rows s3=95       # offline
    python tools/commentary_rag/judge_runs.py freeze                                  # offline
    python tools/commentary_rag/judge_runs.py run s1 --limit openai=180 google=66     # PAID
    python tools/commentary_rag/judge_runs.py state                                   # offline

``raw/<set>.jsonl`` holds one line per attempt, appended and never rewritten. A stored final answer
for (variant, pass, statement, hashes of its text and passages) is never asked for again, so a run
that stopped goes on where it was; every decision rule is computed offline from this log
(``judge_eval.py``). A provider that runs out of credit, stays over its rate limit or reaches the
``--limit`` of this session stops alone, and the calls it did not answer stay open. So does every
provider once the file ``PAUSE`` exists: calls in flight finish and are stored, no new one starts.

How many calls run side by side is no part of the freeze: it changes when a call starts, never what
is asked or how an answer is read. ``--google-workers`` sets it for a run of Google's variants,
with a least gap between two starts; ``raw/runs.json`` keeps each run's settings by its ID. Such a
run stops Google once a call is lost (``LOST``: the line, the servers, a refused request, another
model): that call stays the final technical error the retry rule makes it, and no further call is
started into the same failure. It also holds new calls back while a failed attempt waits for its
retry and 90 s beyond (``--hold-after-failed-attempt-s``).

The sets are read from files without a label: the statements of the bundle, the rows of the two
sheets as data, and the passages' envelopes. A measured run starts only from a committed tree and
under the committed freeze record.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import math
import os
import subprocess
import sys
import threading
import uuid
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic, sleep

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

import judge_v2 as jv

ROOT = jv.ROOT
EVIDENCE = ROOT / "docs/evidence/2026-12-16-judge-v2"
BUNDLE = EVIDENCE / "bundle"
RAW = EVIDENCE / "raw"
FREEZE = EVIDENCE / "freeze.json"
PLAN = EVIDENCE / "measurement-plan.md"
PAUSE = ROOT / ".scratch/judge-v2/pause"  # while this file exists, no new call starts
STORE = EVIDENCE / "store/passages.json"  # the envelopes of the session's own store
SETS = {  # the files a set is read from; the first holds the passages
    "smoke": (BUNDLE / "devset/passages.json", BUNDLE / "devset/statements.jsonl"),
    "smoke_stream": (BUNDLE / "devset/passages.json", BUNDLE / "devset/statements.jsonl"),
    "s1": (
        BUNDLE / "devset/passages.json",
        BUNDLE / "devset/statements.jsonl",
        BUNDLE / "devset/pair_texts.jsonl",
    ),
    "s2": (STORE, BUNDLE / "sheets/facts-guard-mixed-statements.jsonl"),
    "s3": (STORE, EVIDENCE / "new-questions-statements.jsonl"),
}
SMOKE = {  # checks of the calls, no pass of a measurement
    "smoke": tuple(f"d{n:03d}" for n in range(1, 11)),
    "smoke_stream": ("d001", "d003"),  # Google's streamed answers; d003 was cut off at 32,000
}
PASSES = (1, 2, 3)
# Final errors that say nothing about the statement: the line, the provider's servers, a refused
# request, an answer of another model. Under ``--google-workers`` the first one stops the provider.
LOST = ("busy", "connection", "timeout", "call_failed", "model_mismatch")
LOOK_S = 0.5  # how often a held job looks at ``PAUSE`` and at what stopped the provider


def _lost(attempt: jv.Attempt) -> bool:
    """Whether a final attempt failed for a reason that says nothing about the statement: an error
    of ``LOST``, or any error of a reply that never came back whole (it names no output tokens:
    a stream that broke inside an event reads as ``invalid_output``, like an answer that fits no
    schema, but that one came back with its tokens)."""
    return attempt.error in LOST or (
        attempt.error is not None and attempt.tokens.get("output") is None
    )


@dataclass(frozen=True)
class Case:
    """One statement to judge, with the route that wrote it where its file names one."""

    call: jv.Call
    route: str | None


@dataclass(frozen=True)
class Set:
    """A statement set: the statements that cite a passage, and the envelopes they cite."""

    name: str
    cases: Sequence[Case]
    envelopes: Mapping[str, str]


def load_set(name: str) -> Set:
    """The statements of a set. One without a citation has nothing to be judged against and is
    not asked."""
    passages, *files = SETS[name]
    rows = [
        json.loads(line) for file in files for line in file.read_text(encoding="utf-8").splitlines()
    ]
    cases = [
        Case(
            jv.Call(r.get("id") or f"r{r['nr']:03d}", r["text"], tuple(r["citations"])),
            r.get("route"),
        )
        for r in rows
        if r["citations"]
    ]
    held = json.loads(passages.read_text(encoding="utf-8"))
    if name in SMOKE:
        cases = [c for c in cases if c.call.id in SMOKE[name]]
    return Set(name, cases, held)


# --- the raw log ------------------------------------------------------------------------------------


def entries(name: str) -> list[dict]:
    """Every logged attempt of a set, in the order it was written."""
    file = RAW / f"{name}.jsonl"
    if not file.exists():
        return []
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]


def _key(variant: str, number: int, case: Case, envelopes: Mapping[str, str]) -> tuple:
    return (
        variant,
        number,
        case.call.id,
        jv.sha256(case.call.text),
        *_hashes(case, envelopes).items(),
    )


def _hashes(case: Case, envelopes: Mapping[str, str]) -> dict[str, str]:
    return {pid: jv.sha256(envelopes[pid]) for pid in dict.fromkeys(case.call.citations)}


def _stored(name: str) -> set[tuple]:
    return {
        (e["variant"], e["pass"], e["statement"], e["text_sha256"], *e["passages"].items())
        for e in entries(name)
        if e["final"]
    }


def missing(name: str, names: Sequence[str], passes: Sequence[int]) -> list[tuple[str, int, Case]]:
    """The calls of a set that have no final entry yet, pass by pass."""
    chosen, stored = load_set(name), _stored(name)
    return [
        (variant, number, case)
        for number in passes
        for case in chosen.cases
        for variant in names
        if _key(variant, number, case, chosen.envelopes) not in stored
    ]


def spent(*, at_most: bool = False) -> dict[str, float]:
    """The calculated cost per provider over every log of this ticket, today's check included;
    with ``at_most``, a call that broke off without its tokens counts at the dearest it can be."""
    total: dict[str, float] = defaultdict(float)
    every = jv.variants()
    for file in sorted(RAW.glob("*.jsonl")):
        for line in file.read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            total[entry.get("provider", "openai")] += entry["cost_usd"]
            if at_most and entry["variant"] in every and _unknown(entry["error"], entry["tokens"]):
                total[entry["provider"]] += dearest(every[entry["variant"]])
    return {name: round(total[name], 4) for name in jv.load()["providers"]}


def _unknown(error: str | None, tokens: Mapping) -> bool:
    """Whether a call may have been charged without saying how much."""
    refused = ("rate_limited", "busy", "no_credit", "call_failed")
    return tokens.get("output") is None and error not in refused


def dearest(variant: jv.Variant) -> float:
    """The most one call can cost: the whole output limit, and more input than any call sends."""
    return jv.cost(variant, {"input": 20_000, "output": variant.max_output_tokens})


# --- the run ----------------------------------------------------------------------------------------


def code_commit() -> str:
    """The commit the calls are made from; refused while anything but the raw logs differs."""
    raw = RAW.relative_to(ROOT).as_posix()
    dirty = _git("status", "--porcelain", "--", ".", f":(exclude){raw}")
    if dirty:
        raise SystemExit(f"the tree is not committed:\n{dirty}")
    return _git("rev-parse", "HEAD")


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


def run(  # noqa: PLR0913 - what to ask, whom, and within which limits, by keyword
    name: str,
    *,
    names: Sequence[str],
    passes: Sequence[int],
    limits: Mapping[str, float],
    env: Mapping[str, str],
    client: httpx.Client,
    workers: int | None = None,
    google_start_gap_s: float = 0.0,
    stop_after_lost: int | None = None,
    hold_after_failed_attempt_s: float = 0.0,
    simulated: bool = False,
) -> dict:
    """Ask every open call of a set and log each attempt; both providers at the same time, each
    with its own number of calls in parallel.

    With ``hold_after_failed_attempt_s`` no new Google job starts from a failed attempt that will be
    retried (HTTP 429, 5xx, a connection error) until that many seconds after its wait. The retry
    itself comes when the frozen rule says. The hold is a moment in time, so nothing has to release
    it. It cannot protect a call in flight, and a job admitted before the first failure came back is
    in flight too: an outage reaches up to ``workers`` calls. A read timeout, a refused request and
    another model are final at once and start no hold; ``stop_after_lost`` covers them."""
    commit = code_commit()
    freeze = None if name in SMOKE else check_freeze()
    chosen, every = load_set(name), jv.variants()
    run_id = f"jr-{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:8]}"
    lock, stopped, asked, lost = threading.Lock(), {}, Counter(), Counter()
    total = Counter(spent(at_most=True))  # with the dearest of every call still in flight
    RAW.mkdir(parents=True, exist_ok=True)

    google_lane = threading.Lock()
    next_start = 0.0
    held_until: list[float] = []  # one moment per hold; no new Google job starts before the last

    def wait_and_hold(seconds: float) -> None:
        # Without the lock: a job being admitted may hold it, and must see this failure. The list
        # only grows, and an append is atomic.
        held_until.append(monotonic() + seconds + hold_after_failed_attempt_s)
        sleep(seconds)

    def one(job: tuple[str, int, Case]) -> None:
        nonlocal next_start
        variant, number, case = every[job[0]], job[1], job[2]
        google = variant.provider == "google"
        if google and (google_start_gap_s or hold_after_failed_attempt_s):
            # Pace and hold new jobs only. The original retry policy stays inside jv.ask.
            # Never hold the budget/log lock while waiting for admission.
            with google_lane:
                while True:
                    with lock:
                        if PAUSE.exists():
                            stopped.setdefault(variant.provider, "paused")
                        if variant.provider in stopped:
                            return
                    # The last look before a start: a hold may begin while a job waits out the gap.
                    wait = max([next_start, *held_until]) - monotonic()
                    if wait > 0:
                        sleep(min(wait, LOOK_S) if hold_after_failed_attempt_s else wait)
                    if wait <= 0 or not hold_after_failed_attempt_s:
                        break
                next_start = monotonic() + google_start_gap_s
        with lock:
            if total[variant.provider] + dearest(variant) > limits[variant.provider]:
                stopped.setdefault(variant.provider, "limit")
            if PAUSE.exists():
                stopped.setdefault(variant.provider, "paused")
            if variant.provider in stopped:
                return
            total[variant.provider] += dearest(variant)
        between = wait_and_hold if google and hold_after_failed_attempt_s else sleep
        attempts = jv.ask(
            variant, env[variant.key], client, case.call, chosen.envelopes, sleep=between
        )
        shared = {
            "run_id": run_id,
            "set": name,
            "pass": number,
            **_question(variant, case, chosen.envelopes),
            "commit": commit,
            "freeze_sha256": freeze,
            "simulated": simulated,
        }
        with lock, (RAW / f"{name}.jsonl").open("a", encoding="utf-8") as log:
            for attempt in attempts:
                log.write(json.dumps(shared | _came_back(attempt), ensure_ascii=False) + "\n")
                unknown = _unknown(attempt.error, attempt.tokens)
                total[variant.provider] += dearest(variant) if unknown else attempt.cost_usd
            total[variant.provider] -= dearest(variant)
            asked[variant.provider] += 1
            if attempts[-1].halts:
                stopped.setdefault(variant.provider, attempts[-1].error)
            elif _lost(attempts[-1]):
                lost[variant.provider] += 1
                if stop_after_lost and lost[variant.provider] >= stop_after_lost:
                    stopped.setdefault(variant.provider, "calls_lost")

    jobs = defaultdict(list)
    for job in missing(name, names, passes):
        jobs[every[job[0]].provider].append(job)
    side_by_side = {p: workers or jv.load()["providers"][p]["workers"] for p in jobs}
    settings = {
        "set": name,
        "variants": list(names),
        "passes": list(passes),
        "workers": side_by_side,
        "google_start_gap_s": google_start_gap_s,
        "stop_after_lost": stop_after_lost,
        "hold_after_failed_attempt_s": hold_after_failed_attempt_s,
        "commit": commit,
        "freeze_sha256": freeze,
        "simulated": simulated,
        "from": _now(),
    }
    _record(run_id, settings)
    pools = [(ThreadPoolExecutor(side_by_side[provider]), todo) for provider, todo in jobs.items()]
    futures = [pool.submit(one, job) for pool, todo in pools for job in todo]
    for pool, _ in pools:
        pool.shutdown(wait=True)
    for future in futures:
        future.result()  # an error in this code is raised, never logged as a verdict
    holds = {"google": len(held_until)} if held_until else {}
    counts = {"asked": dict(asked), "lost": dict(lost), "holds": holds, "stopped": stopped}
    _record(run_id, {"to": _now()} | counts)
    return {
        "run_id": run_id,
        "asked": sum(asked.values()),
        "lost": dict(lost),
        "holds": holds,
        "stopped": stopped,
        "spent": spent(),
        "spent_at_most": spent(at_most=True),
    }


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _record(run_id: str, more: Mapping) -> None:
    """A run's settings and outcome by its ID, beside the log: the entries name the run, and this
    file says with how many calls side by side it ran. Written at its start and at its end."""
    file = RAW / "runs.json"
    runs = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    runs[run_id] = runs.get(run_id, {}) | more
    file.write_text(json.dumps(runs, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _question(variant: jv.Variant, case: Case, envelopes: Mapping[str, str]) -> dict:
    """What was asked, by hash: no statement, no passage."""
    return {
        "variant": variant.name,
        "provider": variant.provider,
        "requested_model": variant.model,
        "api": variant.api,
        "level": variant.level,
        "form": variant.form,
        "system_sha256": jv.sha256(jv.system_text(variant.form)),
        "schema_sha256": jv.sha256(jv.schema(variant.form)),
        "statement": case.call.id,
        "text_sha256": jv.sha256(case.call.text),
        "route": case.route,
        "passages": _hashes(case, envelopes),
    }


def _came_back(attempt: jv.Attempt) -> dict:
    """What came back, and what the code made of it."""
    verdict = attempt.verdict
    return {
        "at": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "attempt": attempt.number,
        "final": attempt.final,
        "halts": attempt.halts,
        "error": attempt.error,
        "detail": attempt.detail,
        "http_status": attempt.status,
        "model": attempt.model,
        "reply_id": attempt.reply_id,
        "answer": verdict.answer if verdict else None,
        "quotes": list(verdict.quotes) if verdict else [],
        "released": verdict.released if verdict else False,
        "cause": verdict.cause if verdict else None,
        "tokens": attempt.tokens,
        "cost_usd": attempt.cost_usd,
        "latency_s": attempt.latency_s,
    }


# --- the freeze ---------------------------------------------------------------------------------------


def frozen() -> dict:
    """What is fixed before the first measured call."""
    config = jv.load()
    return {
        "format": "tarifhub-judge-v2-freeze/1",
        "system_sha256": {f: jv.sha256(jv.system_text(f)) for f in jv.FORMS},
        "schema_sha256": {f: jv.sha256(jv.schema(f)) for f in jv.FORMS},
        "user_message": jv.USER_MESSAGE,
        "user_message_sha256": jv.sha256(jv.USER_MESSAGE),
        "providers": {
            name: {
                k: p[k]
                for k in (
                    "model",
                    "level",
                    "api",
                    "max_output_tokens",
                    "timeout_s",
                    "input",
                    "output",
                )
            }
            for name, p in config["providers"].items()
        },
        "variants": config["variants"],
        "passes": list(PASSES),
        "store": False,
        "temperature": "the provider's default, not sent",
        "retry": config["retry"],
        "release_rule": "released only if urteil is «belegt», belege has at least one entry, every "
        "entry names a cited passage and its quote is non-empty and stands in that passage's text "
        "(verbatim or after corpus.normalize on both sides, as text or in the escaped form of the "
        "envelope), and no technical error occurred; the same for both forms",
        "plan": PLAN.name,
        "plan_sha256": jv.sha256(PLAN.read_text(encoding="utf-8")),
    }


def check_freeze() -> str:
    """The SHA-256 of the committed freeze record; refused when what is in force differs."""
    text = FREEZE.read_text(encoding="utf-8")
    stored, now = json.loads(text), frozen()
    changed = [k for k in {**stored, **now} if stored.get(k) != now.get(k)]
    if changed:
        raise SystemExit(f"changed since the freeze: {', '.join(changed)}")
    return jv.sha256(text)


# --- what the log says about the calls, never about the statements --------------------------------------


def state(name: str) -> dict:
    """Calls, technical errors, quotes' outcomes aside, cost and latency per variant: what may be
    said of a sealed set too. No verdict is read."""
    out = {}
    for variant in jv.variants():
        logged = [e for e in entries(name) if e["variant"] == variant]
        finals = [e for e in logged if e["final"]]
        seconds = [e["latency_s"] for e in finals]
        out[variant] = {
            "final": len(finals),
            "attempts": len(logged),
            "technical_errors": dict(Counter(e["error"] for e in finals if e["error"])),
            "retried": dict(Counter(e["error"] for e in logged if not e["final"])),
            "models": sorted({e["model"] for e in finals if e["model"]}),
            "cost_usd": round(sum(e["cost_usd"] for e in logged), 4),
            "cost_per_call": _mean([e["cost_usd"] for e in finals]),
            "seconds_mean": _mean(seconds),
            "seconds_max": max(seconds, default=None),
            "output_tokens_max": max(
                (e["tokens"].get("output") or 0 for e in finals), default=None
            ),
        }
    return out


def _mean(values: Sequence[float]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def _checked(variant: str) -> dict[str, float]:
    """What a variant's call cost per statement of the checks, the latest one where it was asked
    again."""
    logged = [e for name in SMOKE for e in entries(name) if e["variant"] == variant and e["final"]]
    return {e["statement"]: e["cost_usd"] for e in logged}


def project(rows: Mapping[str, int]) -> dict:
    """The cost of the matrix per provider, from the mean cost of a smoke call per variant and the
    number of statements per set, and the same at the dearest smoke call."""
    out = {}
    for provider in jv.load()["providers"]:
        of = [v for v in jv.variants().values() if v.provider == provider]
        costs = {v.name: list(_checked(v.name).values()) for v in of}
        calls = {name: number * len(PASSES) for name, number in rows.items()}
        out[provider] = {
            "calls": {name: n * len(of) for name, n in calls.items()},
            "usd": {
                name: round(sum(n * sum(c) / len(c) for c in costs.values()), 2)
                for name, n in calls.items()
            },
            "usd_at_the_dearest_call": round(
                sum(n * max(c) for n in calls.values() for c in costs.values()), 2
            ),
        }
        out[provider]["total_usd"] = round(sum(out[provider]["usd"].values()), 2)
    return out


def _pairs(values: Sequence[str], kind: type) -> dict:
    return {name: kind(value) for name, _, value in (v.partition("=") for v in values)}


@contextmanager
def _exclusive_cli() -> Iterator[None]:
    """Keep paid CLI jobs sharing the same raw log directory mutually exclusive on macOS/Linux."""
    RAW.mkdir(parents=True, exist_ok=True)
    fd = os.open(RAW, os.O_RDONLY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise SystemExit("A paid judge runner is already using this log directory.") from exc
        yield
    finally:
        os.close(fd)


def main(argv: Sequence[str] | None = None) -> int:
    """The paid commands need ``--limit`` per provider; the others read files."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("smoke", "run"):
        paid = commands.add_parser(command)
        if command == "run":
            paid.add_argument("set", choices=("s1", "s2", "s3"))
            paid.add_argument("--passes", type=int, nargs="+", default=list(PASSES))
            paid.add_argument("--google-workers", type=int, help="Google-only run, 1 to 32 workers")
            paid.add_argument(
                "--google-start-gap-s",
                type=float,
                help="Minimum gap between new Google jobs (defaults to 2 s with --google-workers)",
            )
            paid.add_argument(
                "--stop-after-lost",
                type=int,
                help="Stop Google after this many lost calls, see _lost (defaults to 1 with "
                "--google-workers)",
            )
            paid.add_argument(
                "--hold-after-failed-attempt-s",
                type=float,
                help="Start no new Google job until this long after a failed attempt's wait "
                "(defaults to 90 s with --google-workers, 0 switches it off)",
            )
        else:
            paid.add_argument("set", choices=tuple(SMOKE), nargs="?", default="smoke")
            paid.set_defaults(passes=[1])
        paid.add_argument("--variants", nargs="+", default=list(jv.variants()))
        paid.add_argument("--limit", nargs="+", required=True, metavar="PROVIDER=USD")
    projected = commands.add_parser("project")
    projected.add_argument("--sets", nargs="+", default=["s1"])
    projected.add_argument("--rows", nargs="*", default=[], metavar="SET=ROWS")
    commands.add_parser("freeze")
    commands.add_parser("state")
    args = parser.parse_args(argv)
    if args.command in ("smoke", "run"):
        workers = getattr(args, "google_workers", None)
        gap = getattr(args, "google_start_gap_s", None)
        lost = getattr(args, "stop_after_lost", None)
        hold = getattr(args, "hold_after_failed_attempt_s", None)
        if workers is None:
            if gap is not None or lost is not None or hold is not None:
                parser.error(
                    "--google-start-gap-s, --stop-after-lost and --hold-after-failed-attempt-s "
                    "require --google-workers"
                )
            gap = hold = 0.0
        else:
            if not 1 <= workers <= 32 or not set(args.variants) <= {"V2a", "V2b"}:
                parser.error("Use 1 to 32 workers and only --variants V2a and/or V2b")
            if len(args.variants) != len(set(args.variants)) or len(args.passes) != len(
                set(args.passes)
            ):
                parser.error("Duplicate variants or passes would submit duplicate jobs")
            if not set(args.passes) <= set(PASSES):
                parser.error("Unknown pass number")
            gap = 2.0 if gap is None else gap
            if not math.isfinite(gap) or gap <= 0:
                parser.error("The Google start gap must be finite and positive")
            lost = 1 if lost is None else lost
            if lost < 1:
                parser.error("--stop-after-lost needs at least 1")
            hold = 90.0 if hold is None else hold
            if not math.isfinite(hold) or hold < 0:
                parser.error("--hold-after-failed-attempt-s must be finite and not negative")
        with _exclusive_cli(), httpx.Client(limits=httpx.Limits(max_connections=64)) as client:
            result = run(
                args.set,
                names=args.variants,
                passes=args.passes,
                limits=_pairs(args.limit, float),
                env=os.environ,
                client=client,
                workers=workers,
                google_start_gap_s=gap,
                stop_after_lost=lost,
                hold_after_failed_attempt_s=hold,
            )
    elif args.command == "project":
        counted = {name: len(load_set(name).cases) for name in args.sets}
        result = project(counted | _pairs(args.rows, int))
    elif args.command == "freeze":
        result = frozen()
        FREEZE.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    else:
        result = {"spent": spent()} | {name: state(name) for name in SETS if entries(name)}
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
