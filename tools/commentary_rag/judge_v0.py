"""Today's source check (V0: luna and astra at low effort, strict) over the statements of the second
judge's measurement (#184). The check itself is the product's, unchanged.

    python tools/commentary_rag/judge_v0.py run s1 --limit 180      # PAID, three passes
    python tools/commentary_rag/judge_v0.py run s2 --limit 180      # PAID, passes 2 and 3

Today's judges read an answer as a whole, so a statement is judged inside the answer it came from:
an altered or corrected one in the place of its original (as ``gate_replay`` does with its
mutations), over the passages that run was given. ``labels.json`` and the sheets' keys are read for
that place only (run and index). The batch is the product's (``claim_verifier.items``): what the
code checks withheld is not asked, except the statement under measurement itself.

``raw/v0-<set>.jsonl`` holds one line per answer and pass with every judge's verdict per statement;
the gate's decision is computed from it offline (``rows``). For the statements of the two sheets
the verdicts of the live run are pass 1.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import threading
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cache
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import claim_verifier as cv
import facts_runs
import gate_replay
import generation
import judge_runs as jr
import judge_v2 as jv
import passage_replay
import second_check

PLACES = jr.EVIDENCE / "s1-places.json"  # where each statement of S1 stands, without its label
PAIRS = {  # each corrected statement and the original whose place it takes
    "cp1c": "d078",
    "cp2c": "d001",
    "cp3c": "d045",
    "cp4c": "d012",
    "cp7c": "d046",
    "cp8c": "d024",
}
KEYS = {
    "s2": jr.BUNDLE / "sheets/facts-guard-mixed-key.json",
    "s3": jr.EVIDENCE / "new-questions-key.json",
}
NEW_RUNS = jr.EVIDENCE / "new-questions-runs.json"
BRIEFS = jr.EVIDENCE / "store/briefs.json"
WORKERS = 4


@dataclass(frozen=True)
class Answer:
    """One answer as the gate reads it, and which of its claims are under measurement."""

    id: str  # the run, or the altered statement that stands in the run's answer
    run_id: str
    answer: dict
    judged: Mapping[str, int]  # statement ID -> index of the claim
    supplied: Sequence[str]
    records: Mapping[str, Mapping]
    positions: Sequence[Mapping]  # what the answer was asked about
    gate: Callable[..., answer_gate.Gated]  # under judges; V0 is today's gate, no second check
    verdicts: Mapping | None = None  # the live run's own, where it was judged live

    def held(self) -> set[tuple[str, int]]:
        """What the code checks withhold before any judge is asked."""
        checked = self.gate([]).protocol["verification"]
        return {(w["where"], w["index"]) for w in checked["withheld"]}


def _old(run_id: str, answer: dict, codes, supplied, records, **more) -> Answer:
    """An answer about the positions ``gate_replay`` holds the briefs of."""

    def gate(judges, second=second_check.BASELINE):
        return gate_replay.replay(answer, codes, supplied, judges, records=records, second=second)

    items = [gate_replay.inputs()["positions"][c]["item"] for c in codes]
    own, judged = more.pop("id", run_id), more.pop("judged")
    return Answer(own, run_id, answer, judged, supplied, records, items, gate, **more)


@cache
def _origins() -> dict[str, tuple]:
    """Every recorded run a development statement came from: its answer, positions, supplied
    passages and the cut of the commentary it read."""
    cuts = passage_replay.inputs()
    out = {
        run_id: (run["answer"], ("4700.00",), run["supplied"], cuts[cut])
        for cut, runs in (
            ("before", passage_replay.recorded_runs()),
            ("after", passage_replay.live_runs()),
        )
        for run_id, run in runs.items()
    }
    for run, gated in gate_replay.calibration(records=cuts["before"]):
        supplied = [
            p for p in gate_replay.inputs()["supplied"][run["run_id"]] if p in cuts["before"]
        ]
        codes = gate_replay.QUESTIONS[run["question"]]
        out[run["run_id"]] = (gated.protocol["answer"], codes, supplied, cuts["before"])
    return out


def development() -> list[Answer]:
    """The answers of S1: each origin answer once for the statements written in it, and one answer
    more for every altered or corrected statement."""
    places = json.loads(PLACES.read_text(encoding="utf-8"))["places"]
    places |= {sid: {**places[of], "altered": True} for sid, of in PAIRS.items()}
    whole: dict[str, dict[str, int]] = {}
    for sid, place in places.items():
        if not place["altered"]:
            whole.setdefault(place["run"], {})[sid] = place["index"]
    out = [_old(run_id, *_origins()[run_id], judged=judged) for run_id, judged in whole.items()]
    for case in jr.load_set("s1").cases:
        place = places[case.call.id]
        if place["altered"]:
            answer, *given = _origins()[place["run"]]
            answer = copy.deepcopy(answer)
            answer["claims"][place["index"]] = {
                "text": case.call.text,
                "citations": [pid.partition("#")[0] for pid in case.call.citations],
            }
            judged = {case.call.id: place["index"]}
            out.append(_old(place["run"], answer, *given, judged=judged, id=case.call.id))
    return out


def members(name: str) -> dict[str, list[dict]]:
    """The places of each sheet row: ``{row ID: [{run, index}]}`` from the sheet's key."""
    key = json.loads(KEYS[name].read_text(encoding="utf-8"))
    runs = {r["run_id"]: r for r in (facts_runs.runs() if name == "s2" else new_runs())}
    out = {}
    for row in key["rows"]:
        places = []
        for run_id in dict.fromkeys(m["run"] for m in row["members"]):
            claims = runs[run_id]["answer"]["claims"]
            places += [
                {"run": run_id, "index": n, "route": runs[run_id]["route"]}
                for n, c in enumerate(claims)
                if c["text"] == row["text"]
                and c["citations"] == row["citations"]
                and (name == "s3" or runs[run_id]["gate"]["statements"][n]["released"])
            ]
        out[f"r{row['nr']:03d}"] = places
    return out


def new_runs() -> list[dict]:
    """The exported live runs of the five new questions."""
    return json.loads(NEW_RUNS.read_text(encoding="utf-8"))["runs"]


def _judged_of(name: str) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for row, places in members(name).items():
        for n, place in enumerate(places):
            out.setdefault(place["run"], {})[f"{row}.{n}"] = place["index"]
    return out


def _given(run: Mapping) -> list[str]:
    return [*(pid for pid, _ in run["start"]), *run["found"]]


def first_sheet() -> list[Answer]:
    """The answers the statements of S2 stand in, with the verdicts of their live runs."""
    records, judged = passage_replay.inputs()["after"], _judged_of("s2")
    return [
        _old(
            run["run_id"],
            run["answer"],
            run["positions"],
            _given(run),
            records,
            judged=judged[run["run_id"]],
            verdicts=run["verdicts"],
        )
        for run in facts_runs.runs()
        if run["run_id"] in judged
    ]


def new_questions() -> list[Answer]:
    """The answers of the new questions' runs, over the briefs of the session's own store."""
    records, judged = passage_replay.inputs()["after"], _judged_of("s3")
    briefs = json.loads(BRIEFS.read_text(encoding="utf-8"))
    out = []
    for run in new_runs():
        if run["outcome"] != "answer":
            continue
        answer, supplied = run["answer"], _given(run)
        chosen = {code: briefs[code] for code in run["positions"]}

        def gate(
            judges,
            second=second_check.BASELINE,
            answer=answer,
            supplied=supplied,
            chosen=chosen,
        ):
            return answer_gate.gate(
                answer,
                positions=[b["item"] for b in chosen.values()],
                records=records,
                supplied=supplied,
                excerpts={c: [tuple(x) for x in b["excerpts"]] for c, b in chosen.items()},
                anchors=[a for b in chosen.values() for a in b["anchors"]],
                editions=gate_replay.inputs()["editions"],
                earlier=gate_replay.inputs()["earlier"],
                judges=judges,
                second=second,
            )

        run_id, own = run["run_id"], judged.get(run["run_id"], {})
        given = (supplied, records, [b["item"] for b in chosen.values()])
        out.append(Answer(run_id, run_id, answer, own, *given, gate, run["verdicts"]))
    return out


SETS = {"s1": development, "s2": first_sheet, "s3": new_questions}


# --- the judges and their verdicts --------------------------------------------------------------------


def judge(answer: Answer, judges: Sequence[cv.Judge]) -> tuple[dict, list[cv.JudgeRun]]:
    """Every judge's verdict per statement of the batch, as the product records them."""
    skip = answer.held() - {("claims", n) for n in answer.judged.values()}
    batch = cv.items(answer.answer, answer.supplied, frozenset(skip))
    cited = {pid for i in batch for group in i.groups for pid in group}
    texts = {pid: generation._passage(answer.records[pid]) for pid in cited}
    ran = cv.run_judges(judges, batch, texts)
    return {
        item.key: {
            j.name: cv._row(cv.verdict(item, r.readings.get(item.key), j.threshold))
            for j, r in zip(judges, ran, strict=True)
        }
        for item in batch
    }, ran


def confirmed(verdicts: Mapping[str, Mapping]) -> bool:
    """V0's decision on a statement alone: both judges confirm it."""
    return decided(verdicts)[0]


def decided(verdicts: Mapping[str, Mapping]) -> tuple[bool, str | None]:
    """V0's decision on a statement alone, with the gate's cause of a withheld one."""
    read = {
        n: cv.Verdict(v["relation"], v["probability"], (), v["reason"]) for n, v in verdicts.items()
    }
    outcome, cause = cv.decide(read)
    return outcome == "confirmed", "source_contradicts" if outcome == "withheld" else cause


def rows(answer: Answer, verdicts: Mapping[str, Mapping]) -> list[dict]:
    """The gate's decision per statement under recorded verdicts; nothing is asked."""
    return answer.gate(gate_replay.recorded(verdicts)).protocol["gate"]["statements"]


class _Agreeing:
    """Confirms everything: what the gate decides with it is the code checks' decision alone."""

    timeout_s = 5.0

    def __init__(self, name: str) -> None:
        self.name, self.model, self.threshold = name, "none", 0.9

    def judge(self, items, texts) -> cv.JudgeRun:
        """Full support for every claim."""
        spread = {"supports": 1.0, "contradicts": 0.0, "says_nothing": 0.0}
        readings = {i.key: [cv.Reading(g, spread, None) for g in i.groups] for i in items}
        return cv.JudgeRun(self.name, self.model, readings, calls=1)


def agreeing() -> list[_Agreeing]:
    """In the place of both judges: the gate without a source check that withholds."""
    return [_Agreeing(name) for name in gate_replay.JUDGES]


# --- the run ----------------------------------------------------------------------------------------------


def live(answer: Answer) -> dict:
    """The live run's own verdicts as pass 1, in the shape of a log entry."""
    return {
        "pass": 1,
        "answer": answer.id,
        "judged": dict(answer.judged),
        "verdicts": answer.verdicts,
    }


def passes(name: str) -> list[dict]:
    """Every final entry of a set, pass 1 of a sheet from its live runs."""
    first = [live(a) for a in SETS[name]() if a.verdicts is not None]
    return first + [e for e in jr.entries(f"v0-{name}") if e["final"]]


def dearest() -> float:
    """The most today's check can cost for one answer: the whole output limit where output is
    charged, and more input than any answer sends, in as many requests as a judge sends at most."""
    of = {j["name"]: j for j in cv.load()["judges"]}
    luna, astra = of["luna"], of["astra"]
    once = 40_000 * float(astra["input"]) + astra["max_output_tokens"] * float(astra["output"])
    return (once + 40 * 20_000 * float(luna["input"])) / 1_000_000


def run(  # noqa: PLR0913 - what to ask, whom, and within which limit, by keyword
    name: str,
    *,
    judges: Sequence[cv.Judge],
    passes: Sequence[int],
    limit: float,
    refused: Mapping | None = None,
    workers: int = WORKERS,
    simulated: bool = False,
) -> dict:
    """Judge every answer of a set that is open and log it. An answer starts only while the dearest
    it can cost still fits the limit, beside the dearest of every answer in flight. ``refused`` is
    filled by the HTTP client when a provider answers 402 or 429: the replay then stops, and an
    answer in flight stays open only if one of its own judges failed."""
    commit, freeze = jr.code_commit(), jr.check_freeze()
    run_id = f"v0-{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:8]}"
    refused = {} if refused is None else refused
    log = jr.RAW / f"v0-{name}.jsonl"
    stored = {
        (e["answer"], e["pass"], e["answer_sha256"]) for e in jr.entries(f"v0-{name}") if e["final"]
    }
    lock, state = threading.Lock(), {"asked": 0, "stopped": None}
    state["spent"] = jr.spent(at_most=True)["openai"]

    def one(job: tuple[Answer, int]) -> None:
        answer, number = job
        with lock:
            if state["spent"] + dearest() > limit:
                state["stopped"] = state["stopped"] or "limit"
            if state["stopped"]:
                return
            state["spent"] += dearest()
        started = time.monotonic()
        verdicts, ran = judge(answer, judges)
        failed = any(r.failed or not r.calls for r in ran)
        entry = {
            "run_id": run_id,
            "at": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "set": name,
            "pass": number,
            "variant": "V0",
            "provider": "openai",
            "answer": answer.id,
            "answer_sha256": jv.sha256(answer.answer),
            "run": answer.run_id,
            "judged": dict(answer.judged),
            "wording_sha256": cv.wording_sha256(),
            "judges": {
                r.judge: {
                    "model": r.model,
                    "calls": r.calls,
                    "failed": r.failed or not r.calls,
                    "error": r.error,
                    "latency_s": r.latency_s,
                    "cost_usd": r.cost_usd,
                }
                for r in ran
            },
            "verdicts": verdicts,
            "final": not (refused and failed),
            "cost_usd": round(sum(r.cost_usd for r in ran), 6),
            "latency_s": round(time.monotonic() - started, 3),
            "commit": commit,
            "freeze_sha256": freeze,
            "simulated": simulated,
        }
        with lock:
            jr.RAW.mkdir(parents=True, exist_ok=True)
            with log.open("a", encoding="utf-8") as file:
                file.write(json.dumps(entry, ensure_ascii=False) + "\n")
            # a failed judge may have been charged without saying how much: it stays at the dearest
            state["spent"] += entry["cost_usd"] - (0 if failed else dearest())
            state["asked"] += 1
            if refused:
                state["stopped"] = f"HTTP {refused['status']}"

    open_jobs = [
        (answer, number)
        for number in passes
        for answer in SETS[name]()
        if (answer.id, number, jv.sha256(answer.answer)) not in stored
    ]
    with ThreadPoolExecutor(workers) as pool:
        for future in [pool.submit(one, job) for job in open_jobs]:
            future.result()
    return {"run_id": run_id, "open_before": len(open_jobs), **state}


def main(argv: Sequence[str] | None = None) -> int:
    """The one command is paid and needs its limit."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    paid = commands.add_parser("run")
    paid.add_argument("set", choices=tuple(SETS))
    paid.add_argument("--limit", type=float, required=True, metavar="USD")
    args = parser.parse_args(argv)
    refused: dict[str, int] = {}

    def watch(response: httpx.Response) -> None:
        if response.status_code in (402, 429):
            refused["status"] = response.status_code

    config = cv.load()
    with httpx.Client(event_hooks={"response": [watch]}) as client:
        result = run(
            args.set,
            judges=[
                cv.build(j, os.environ[j["key"]], client)
                for j in config["judges"]
                if j["name"] in config["default"]
            ],
            passes=jr.PASSES if args.set == "s1" else jr.PASSES[1:],
            limit=args.limit,
            refused=refused,
        )
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
