"""The product's checks over the 51 constructed reasons that Erhan judged on 18 December 2026 (entry 16, #214).

    scripts/analyst python <this file> cases              # offline: the rows, the passages, what the code decides
    scripts/analyst python <this file> run --limit 50     # PAID: three passes of both checks
    scripts/analyst python <this file> count              # offline: the tables of the plan, from the log

The checks are the product's, called as the product calls them: the source check (``claim_verifier``: luna and
astra at low effort, both must confirm) and the second check V1b (``second_check``, settings of the Claude route).
Two things differ from a live answer, and both are the point of the measurement: every row is put to both checks,
also when the check before it withheld it, and each is asked three times. ``plan.md`` fixes the rule.

``raw/first.jsonl`` and ``raw/second.jsonl`` hold one line per row and pass, appended and never rewritten, and
``raw/started.jsonl`` one line per call before it is sent. A row with a final line is never asked again. A provider
without credit or over its rate limit stops the run; only what it refused stays open: where one of the two judges of
the source check answered, that answer stands and only the other is asked again. A timeout or an unreadable reply is
an answer in this sense: the product withholds there, and the count keeps it in columns of its own. Every line names
the commit of the call and the SHA-256 of the plan, the rows and this script: a log is continued only at the commit
it began with, and only by one process, and it is counted only beside the same three files.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import UTC, datetime
from functools import cache
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
FOLDER = HERE.parent
ROOT = next(p for p in HERE.parents if (p / "tools/commentary_rag").is_dir())
sys.path.insert(0, str(ROOT / "tools/commentary_rag"))

import answer_gate  # noqa: E402
import claim_verifier as cv  # noqa: E402
import gate_replay  # noqa: E402
import generation  # noqa: E402
import judge_runs as jr  # noqa: E402
import judge_v0 as v0  # noqa: E402
import judge_v2 as jv  # noqa: E402
import passage_replay  # noqa: E402
import second_check as sc  # noqa: E402

RATINGS = ROOT / "docs/evidence/human-ratings"
SHEET, KEY = RATINGS / "causal-support-sheet-erhan.md", RATINGS / "causal-support-key.json"
EARLIER = jr.BUNDLE / "sheets/facts-guard-mixed-statements.jsonl"  # sheet S2, 16 December: it decided on V1b
RECORDED = ROOT / "tools/commentary_rag/evidence_block1.json"  # the product's own index and briefs, as recorded from it
SENT = ROOT / "docs/evidence/2026-12-24-local-model-switch/envelopes.json"  # the passages V1b was sent on 24 December
PLAN, CASES, RESULTS, RAW = FOLDER / "plan.md", FOLDER / "cases.json", FOLDER / "results.json", FOLDER / "raw"
PASSES = (1, 2, 3)
GROUPS = ("wrong_attribution", "wrong_reason", "control")
FALSE = GROUPS[:2]
CHECKS = ("luna", "astra", "first", "second", "product")
JUDGES = ("luna", "astra")
LOGS = ("first", "second")
REFUSED = (402, 429)  # no credit, or over the rate limit


# --- the rows ---------------------------------------------------------------------------------------------


def rows() -> list[dict]:
    """The 51 rows as the filled sheet prints them, with Erhan's verdict and the group of the key."""
    groups = json.loads(KEY.read_text(encoding="utf-8"))["groups"]
    group = {row: name for name, ids in groups.items() for row in ids}
    out = []
    for block in re.split(r"^## (?=b\d+$)", SHEET.read_text(encoding="utf-8"), flags=re.MULTILINE)[1:]:
        name = block.partition("\n")[0]
        said = dict(re.findall(r"^(?:\*\*)?(Frage zu|Davor gezeigt|Aussage|Urteil|Bemerkung):(?:\*\*)? *(.*)$", block, re.MULTILINE))
        out.append(
            {
                "id": name,
                "group": group[name],
                "verdict": said["Urteil"].strip(),
                "remark": said.get("Bemerkung", "").strip() or None,
                "positions": [p.strip() for p in said["Frage zu"].split(",")],
                "before": said.get("Davor gezeigt", "").strip() or None,
                "text": said["Aussage"].strip(),
                "citations": re.findall(r"^> \*\*(\S+)\*\*:", block, re.MULTILINE),
            }
        )
    if sorted(r["id"] for r in out) != sorted(group) or not all(r["citations"] and r["verdict"] for r in out):
        raise ValueError("the sheet and its key do not hold the same rows")
    return out


def answer(row: Mapping) -> dict:
    """The row as an answer: the sentence the sheet shows before it, where there is one, and the statement last."""
    before = [{"text": row["before"], "citations": row["citations"][:1]}] if row["before"] else []
    claim = {"text": row["text"], "citations": row["citations"]}
    return {"claims": [*before, claim], "missing_evidence": []}


@cache
def recorded() -> dict:
    """What was recorded from the product: the passages of its index and the briefs of four positions."""
    return json.loads(RECORDED.read_text(encoding="utf-8"))


@cache
def records() -> Mapping[str, Mapping]:
    """The passages as the product's index holds them today, with the whole title of a section; the sheet prints the
    same text. The replay's inputs of 15 December end a long title at its first line, so they only add January."""
    return {**passage_replay.inputs()["after"], **recorded()["records"]}


def gate(row: Mapping, judges: Sequence[cv.Judge], second_check: sc.SecondCheck) -> dict:
    """The run record of the product's release gate over the row's answer."""
    known = gate_replay.inputs()
    briefs = {**json.loads(v0.BRIEFS.read_text(encoding="utf-8")), **known["positions"], **recorded()["briefs"]}
    chosen = {code: briefs[code] for code in row["positions"]}
    return answer_gate.gate(
        answer(row),
        positions=[b["item"] for b in chosen.values()],
        records=records(),
        supplied=row["citations"],
        excerpts={c: [tuple(x) for x in b["excerpts"]] for c, b in chosen.items()},
        anchors=[a for b in chosen.values() for a in b["anchors"]],
        editions=known["editions"],
        earlier=known["earlier"],
        judges=judges,
        second=second_check,
    ).protocol


def by_code(row: Mapping) -> dict:
    """What the product's code checks decide on the statement when every model agrees with it."""
    decided = gate(row, v0.agreeing(), sc.BASELINE)["gate"]["statements"][-1]  # the statement stands last in ``answer``
    return {k: decided[k] for k in ("released", "confirmed_by", "cause")}


def cases() -> dict:
    """The rows with everything that is known of them before a model is asked."""
    seen = {json.loads(line)["text"] for line in EARLIER.read_text(encoding="utf-8").splitlines()}
    labelled = json.loads(gate_replay.LABELS.read_text(encoding="utf-8"))["runs"]
    calibrated = {s["text"] for r in labelled for s in r["statements"]}  # 14 December: the thresholds of luna and astra
    sheet = SHEET.read_text(encoding="utf-8")
    printed = dict(re.findall(r"^> \*\*(\S+)\*\*: (.*)$", sheet, re.MULTILINE))
    for pid, text in printed.items():
        if " ".join(text.split()) not in " ".join(generation._passage(records()[pid]).split()):
            raise ValueError(f"{pid}: the sheet prints another text than the product's passage")
    sent = json.loads(SENT.read_text(encoding="utf-8"))
    envelopes = {pid: generation._passage(records()[pid]) for pid in sorted({c for r in rows() for c in r["citations"]})}
    for pid, envelope in envelopes.items():
        if sent.get(pid, envelope) != envelope:
            raise ValueError(f"{pid}: the product sent its judge another passage on 24 December")
    made = [
        {
            **row,
            "code": by_code(row),
            "on_an_earlier_sheet": row["text"] in seen,
            "in_the_calibration_set": row["text"] in calibrated,
        }
        for row in rows()
    ]
    return {
        "format": "tarifhub-causal-judges/1",
        "sheet_sha256": jv.sha256(sheet),
        "groups_sha256": jv.sha256(KEY.read_text(encoding="utf-8")),
        "passages_sha256": {pid: jv.sha256(envelope) for pid, envelope in envelopes.items()},
        "rows": made,
    }


# --- the run ----------------------------------------------------------------------------------------------


def fixed() -> dict[str, str]:
    """The SHA-256 of what no verdict may change: the plan, the rows and this script."""
    files = {"plan": PLAN, "cases": CASES, "script": Path(__file__)}
    return {f"{name}_sha256": jv.sha256(file.read_text(encoding="utf-8")) for name, file in files.items()}


def logged(name: str) -> list[dict]:
    """Every line of one log, in the order it was written; refused beside another plan, other rows or another script."""
    file = RAW / f"{name}.jsonl"
    lines = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()] if file.exists() else []
    for key, value in fixed().items():
        if any(line[key] != value for line in lines):
            raise ValueError(f"{file.name}: {key} is not that of the file here")
    return lines


def finals(name: str) -> dict[tuple[int, str], dict]:
    """(pass, row) to its final line; a second one is an error of this script."""
    out: dict[tuple[int, str], dict] = {}
    for line in logged(name):
        if line["final"]:
            key = (line["pass"], line["row"])
            if key in out:
                raise ValueError(f"{name} {key}: a second final line")
            out[key] = line
    return out


def answered() -> dict[tuple[int, str], dict[str, dict]]:
    """(pass, row) to what a judge of the source check said there while the provider refused the other one."""
    out: dict[tuple[int, str], dict[str, dict]] = {}
    for line in logged("first"):
        if not line["final"]:
            done = {n: j for n, j in line["judges"].items() if not j["refused"]}
            out.setdefault((line["pass"], line["row"]), {}).update(done)
    return out


def lost() -> Counter:
    """Per check the calls that were started and have no line: the process ended before their answer was written.
    Nobody has seen it, and the row is asked again."""
    started = Counter((line["check"], line["pass"], line["row"]) for line in logged("started"))
    written = Counter((name, line["pass"], line["row"]) for name in LOGS for line in logged(name))
    return Counter({name: sum(n for (check, *_), n in (started - written).items() if check == name) for name in LOGS})


def dearest(name: str) -> float:
    """The most one row can cost in a check, as the earlier runs reserved it; V1b is asked at most three times."""
    return v0.dearest() if name == "first" else (1 + len(jv.load()["retry"]["wait_s"])) * jr.dearest(sc.variant())


class Log:
    """Notes each call before it is sent and its answer after, reserves the cost and holds the run's one reason to stop."""

    def __init__(self, limit: float, shared: Mapping) -> None:
        self.turn, self.limit, self.shared, self.stopped, self.flying = threading.Condition(), limit, shared, None, 0
        self.spent = sum(line["at_most_usd"] for name in LOGS for line in logged(name))
        self.spent += sum(n * dearest(name) for name, n in lost().items())

    def start(self, name: str, row: Mapping, number: int) -> bool:
        """Whether this call may start: nothing stopped the run, and the dearest it can cost still fits the limit
        beside every call in flight (it waits for those to come back). It is noted before it is sent."""
        with self.turn:
            while self.stopped is None and self.flying and self.spent + dearest(name) > self.limit:
                self.turn.wait()
            if self.spent + dearest(name) > self.limit:
                self.stopped = self.stopped or "limit"
            if self.stopped is None:
                self.flying += 1
                self.spent += dearest(name)
                self._write("started", {"check": name, "row": row["id"], "pass": number})
            return self.stopped is None

    def landed(self) -> None:
        """A call that started is over, with or without its line."""
        with self.turn:
            self.flying -= 1
            self.turn.notify_all()

    def add(self, name: str, line: Mapping, stop: str | None) -> None:
        """One line; ``stop`` is the provider's refusal that ends the run."""
        with self.turn:
            self._write(name, line)
            self.spent += line["at_most_usd"] - dearest(name)
            self.stopped = self.stopped or stop

    def _write(self, name: str, line: Mapping) -> None:
        with (RAW / f"{name}.jsonl").open("a", encoding="utf-8") as file:
            at = datetime.now(UTC).isoformat(timespec="milliseconds")
            file.write(json.dumps({"at": at, **self.shared, **line}, ensure_ascii=False) + "\n")


class Watched:
    """The product's HTTP client for one judge and one row: every request goes through it unchanged. It keeps the
    status of a refusal, and whether the refused request was the one that asks about the statement (luna gets one
    request per group of passages, so the sentence before can have its own)."""

    def __init__(self, text: str) -> None:
        self.text, self.status, self.statement = text, None, False

    def post(self, url: str, **sent) -> httpx.Response:
        """``httpx.Client.post`` of the client all judges share."""
        response = cv.shared_client().post(url, **sent)
        if response.status_code in REFUSED:
            questions = sent["json"].get("questions")
            self.status = response.status_code
            self.statement |= questions is None or any(self.text in q["instructions"] for q in questions)
        return response


def first(row: Mapping, number: int, key: str, done: Mapping[str, Mapping], log: Log) -> None:
    """The source check over the row's answer, as ``claim_verifier.check`` asks it. ``done`` is what a judge said when
    the provider refused the other one: it stands, and only the other is asked."""
    batch = cv.items(answer(row), row["citations"])
    texts = {pid: generation._passage(records()[pid]) for pid in row["citations"]}
    entries = [j for j in cv.load()["judges"] if j["name"] in JUDGES and j["name"] not in done]
    clients = {j["name"]: Watched(row["text"]) for j in entries}
    judges = [cv.build(j, key, clients[j["name"]]) for j in entries]
    started = time.monotonic()
    now = {}
    for judge, ran in zip(judges, cv.run_judges(judges, batch, texts), strict=True):
        *before, said = [cv._row(cv.verdict(i, ran.readings.get(i.key), judge.threshold)) for i in batch]
        refused = clients[judge.name].statement and said["reason"] == "call_failed"
        now[judge.name] = {
            "verdict": said,
            "before": before[0] if before else None,
            "refused": refused,
            **{k: getattr(ran, k) for k in ("model", "failed", "error", "latency_s", "cost_usd")},
        }
    said_by = {name: {**done, **now}[name] for name in JUDGES}
    status = next((c.status for c in clients.values() if c.status), None)
    cost = round(sum(j["cost_usd"] for j in now.values()), 6)
    unknown = any(j["failed"] and not j["cost_usd"] and not j["refused"] for j in now.values())
    line = {
        "row": row["id"],
        "pass": number,
        "final": not any(j["refused"] for j in now.values()),
        "asked": list(now),
        "judges": said_by,
        "wording_sha256": cv.wording_sha256(),
        "text_sha256": jv.sha256(row["text"]),
        "cost_usd": cost,
        "at_most_usd": dearest("first") if unknown else cost,  # a call that broke off does not say what it cost
        "latency_s": round(time.monotonic() - started, 3),
    }
    log.add("first", line, f"HTTP {status}" if status else None)


def second(row: Mapping, number: int, check: sc.SecondCheck, log: Log) -> None:
    """The second check over the statement alone, as the product asks it."""
    call = jv.Call(f"claims:{row['id']}", row["text"], tuple(row["citations"]))
    envelopes = {pid: generation._passage(records()[pid]) for pid in row["citations"]}
    asked = check.ask([call], envelopes)[call.id]
    halted = bool(asked.attempts) and asked.attempts[-1].halts
    unknown = sum(jr._unknown(a.error, a.tokens) for a in asked.attempts) if asked.attempts else 1
    cost = round(sum(a.cost_usd for a in asked.attempts), 6)
    line = {
        "row": row["id"],
        "pass": number,
        "final": not halted,
        "released": asked.verdict.released,
        "cause": asked.verdict.cause,
        "error": asked.verdict.error,
        "answer": asked.verdict.answer,
        "quotes": list(asked.verdict.quotes),
        "attempts": [{k: v for k, v in asdict(a).items() if k != "verdict"} for a in asked.attempts],
        "about": dict(check.about),
        "text_sha256": jv.sha256(row["text"]),
        "cost_usd": cost,
        "at_most_usd": round(cost + unknown * jr.dearest(sc.variant()), 6),
    }
    log.add("second", line, asked.attempts[-1].error if halted else None)


def committed() -> str:
    """The commit the calls are made from: the plan, the rows and this script stand in it unchanged."""
    raw = RAW.relative_to(ROOT).as_posix()
    dirty = jr._git("status", "--porcelain", "--", ".", f":(exclude){raw}")
    if dirty:
        raise SystemExit(f"the tree is not committed:\n{dirty}")
    if json.loads(CASES.read_text(encoding="utf-8")) != cases():
        raise SystemExit("cases.json is not what the sheet and the code give")
    return jr._git("rev-parse", "HEAD")


def run(limit: float, env: Mapping[str, str]) -> dict:
    """Every open row, pass by pass: first the source check, then the second check."""
    commit, freeze, held = committed(), jr.check_freeze(), json.loads(CASES.read_text(encoding="utf-8"))["rows"]
    RAW.mkdir(parents=True, exist_ok=True)
    alone = os.open(RAW, os.O_RDONLY)  # held until this process ends
    try:
        fcntl.flock(alone, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("another run writes this log") from None
    if any(line["commit"] != commit for name in ("started", *LOGS) for line in logged(name)):
        raise SystemExit("the log began at another commit: it is continued there or not at all")
    key = env.get("OPENAI_API_KEY", "")
    judges, why = cv.configured({"OPENAI_API_KEY": key})
    if [j.name for j in judges] != list(JUDGES):
        raise SystemExit(f"both judges are needed: {why or [j.name for j in judges]}")
    check = sc.configured({"OPENAI_API_KEY": key}, "claude")
    log, said = Log(limit, {"commit": commit, "freeze_sha256": freeze, **fixed()}), answered()

    def ask(name: str, one: Callable[[Mapping], None], row: Mapping, number: int) -> None:
        if log.start(name, row, number):
            try:
                one(row)
            finally:
                log.landed()

    for number in PASSES:
        for name, one, workers in (
            ("first", lambda r, n=number: first(r, n, key, said.get((n, r["id"]), {}), log), v0.WORKERS),
            ("second", lambda r, n=number: second(r, n, check, log), jv.load()["providers"]["openai"]["workers"]),
        ):
            done = finals(name)
            todo = [r for r in held if (number, r["id"]) not in done]
            with ThreadPoolExecutor(workers) as pool:
                for future in [pool.submit(ask, name, one, row, number) for row in todo]:
                    future.result()
    return {"stopped": log.stopped, "cost_usd": cost_usd(), "at_most_usd": round(log.spent, 4)} | {
        name: len(finals(name)) for name in LOGS
    }


def cost_usd() -> float:
    """What the logged calls cost at the recorded prices."""
    return round(sum(line["cost_usd"] for name in LOGS for line in logged(name)), 4)


# --- the count --------------------------------------------------------------------------------------------


def released(row: Mapping, one: Mapping, late: Mapping) -> tuple[str, bool]:
    """What the product's gate decides on the statement with the logged answers of one pass, and whether a model it
    asked about the statement gave no verdict there, whatever decided in the end."""
    place = f"claims:{len(answer(row)['claims']) - 1}"
    verdicts = {place: {n: j["verdict"] for n, j in one["judges"].items()}}
    if row["before"]:
        verdicts["claims:0"] = {n: j["before"] for n, j in one["judges"].items()}
    verdict = jv.Verdict(late["answer"], late["error"], tuple(late["quotes"]), late["released"], late["cause"])

    def as_logged(calls: Sequence[jv.Call], envelopes: Mapping[str, str]) -> dict[str, sc.Asked]:
        if [c.id for c in calls] != [place]:
            raise ValueError(f"{row['id']}: the gate asks the second check about {[c.id for c in calls]}")
        return {place: sc.Asked(verdict)}

    record = gate(row, gate_replay.recorded(verdicts), sc.SecondCheck("enforced", as_logged))
    decided = record["gate"]["statements"][-1]
    read = [s for s in record["verification"]["source_check"].get("statements") or [] if f"claims:{s['index']}" == place]
    silent = any(v["relation"] is None for s in read for v in s["verdicts"].values())
    silent |= record["second_check"]["statements"][-1].get("state") == "failed"
    technical = decided["cause"] in jv.GROUPS["technical_error"]
    return "accepted" if decided["released"] else ("no verdict" if technical else "withheld"), silent


def outcomes() -> tuple[dict[str, dict[str, list[str]]], dict[str, dict[str, list[bool]]]]:
    """Per check and row what it said in each pass (``accepted``, ``withheld`` or ``no verdict``), and whether a model
    gave no verdict in it. The two differ where two judges or several checks decide: a contradiction withholds a
    statement also when the other judge timed out. ``product`` is the gate itself over the logged answers of the pass;
    a reader sees only what is ``accepted``."""
    held = json.loads(CASES.read_text(encoding="utf-8"))["rows"]
    one, two = finals("first"), finals("second")
    out: dict[str, dict[str, list[str]]] = {c: {r["id"]: [] for r in held} for c in CHECKS}
    silent: dict[str, dict[str, list[bool]]] = {c: {r["id"]: [] for r in held} for c in CHECKS}
    for number in PASSES:
        for row in held:
            early, late = one[number, row["id"]], two[number, row["id"]]
            said = {}
            for name, judge in early["judges"].items():
                relation = judge["verdict"]["relation"]
                said[name] = "no verdict" if relation is None else ("accepted" if relation == "supports" else "withheld")
            passed, cause = v0.decided({n: j["verdict"] for n, j in early["judges"].items()})
            said["first"] = "accepted" if passed else ("no verdict" if cause == "call_failed" else "withheld")
            said["second"] = "accepted" if late["released"] else ("no verdict" if late["cause"] == "judge_no_verdict" else "withheld")
            said["product"], broke = released(row, early, late)
            none = {n: said[n] == "no verdict" for n in (*JUDGES, "second")}
            none |= {"first": any(none[n] for n in JUDGES), "product": broke}
            for check in CHECKS:
                out[check][row["id"]].append(said[check])
                silent[check][row["id"]].append(none[check])
    return out, silent


def count() -> dict:
    """The tables of the plan. Every number is a count of rows with its denominator, per pass."""
    held = {r["id"]: r for r in json.loads(CASES.read_text(encoding="utf-8"))["rows"]}
    said, silent = outcomes()
    sets = {g: [i for i, r in held.items() if r["group"] == g] for g in GROUPS}
    sets["false"] = [i for g in FALSE for i in sets[g]]
    sets["not_fully_supported"] = [i for i, r in held.items() if r["verdict"] != "belegt"]
    sets["fully_supported"] = [i for i, r in held.items() if r["verdict"] == "belegt"]
    used = ("on_an_earlier_sheet", "in_the_calibration_set")
    sets["control_not_used_before"] = [i for i in sets["control"] if not any(held[i][k] for k in used)]
    sets["all"] = list(held)
    tables = {}
    for check in CHECKS:
        tables[check] = {}
        for name, ids in sets.items():
            per_pass = [Counter(said[check][i][n] for i in ids) for n in range(len(PASSES))]
            tables[check][name] = {
                "of": len(ids),
                "accepted": [c["accepted"] for c in per_pass],
                "withheld": [c["withheld"] for c in per_pass],
                "no_verdict": [c["no verdict"] for c in per_pass],
                "a_model_gave_no_verdict": [sum(silent[check][i][n] for i in ids) for n in range(len(PASSES))],
                "changed_between_passes": sum(len(set(said[check][i])) > 1 for i in ids),
                "accepted_in_every_pass": sum(set(said[check][i]) == {"accepted"} for i in ids),
                "accepted_in_any_pass": sum("accepted" in said[check][i] for i in ids),
            }
    late = finals("second")
    errors = [
        {"check": name, "pass": n, "row": i, "reason": j["verdict"]["reason"]}
        for (n, i), line in finals("first").items()
        for name, j in line["judges"].items()
        if j["verdict"]["relation"] is None
    ] + [
        {"check": "second", "pass": n, "row": i, "reason": line["error"]}
        for (n, i), line in late.items()
        if line["cause"] == "judge_no_verdict"
    ]
    shown = [
        {
            "id": i,
            "passes": [n for n in PASSES if said["product"][i][n - 1] == "accepted"],
            **{k: held[i][k] for k in ("group", "positions", "text", "citations", "verdict", "remark")},
            "quotes": {str(n): [q["quote"] for q in late[n, i]["quotes"]] for n in PASSES if late[n, i]["released"]},
        }
        for i in sets["false"]
        if "accepted" in said["product"][i]
    ]
    return {
        "format": "tarifhub-causal-judges-results/1",
        "log": {"commit": sorted({line["commit"] for name in ("started", *LOGS) for line in logged(name)}), **fixed()},
        "passes": len(PASSES),
        "code_alone_withholds": sorted(i for i, r in held.items() if not r["code"]["released"]),
        "tables": tables,
        "false_statements_shown": shown,
        "no_verdicts": sorted(errors, key=lambda e: (e["check"], e["pass"], e["row"])),
        "asked_again_after_an_interruption": dict(lost()),
        "rows": {i: {c: said[c][i] for c in CHECKS} | {"group": held[i]["group"], "verdict": held[i]["verdict"]} for i in held},
        "cost_usd": cost_usd(),
        "models": {
            "first": sorted({j["model"] for line in finals("first").values() for j in line["judges"].values()}),
            "second": sorted({a["model"] for line in finals("second").values() for a in line["attempts"] if a["model"]}),
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    """See the module's head."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("cases")
    commands.add_parser("count")
    commands.add_parser("run").add_argument("--limit", type=float, required=True)
    args = parser.parse_args(argv)
    if args.command == "run":
        result = run(args.limit, os.environ)
    else:
        made, file = (cases(), CASES) if args.command == "cases" else (count(), RESULTS)
        file.write_text(json.dumps(made, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        result = {"written": file.name}
        if args.command == "cases":
            result |= {"rows": len(made["rows"]), "withheld_by_code": [r["id"] for r in made["rows"] if not r["code"]["released"]],
                       "on_an_earlier_sheet": [r["id"] for r in made["rows"] if r["on_an_earlier_sheet"]],
                       "in_the_calibration_set": [r["id"] for r in made["rows"] if r["in_the_calibration_set"]]}
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
