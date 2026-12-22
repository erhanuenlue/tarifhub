"""Calibration of the source check (#176) on the development set of PR #174: a measurement, not an
evaluation result.

The development set is the 174 statements of the local model comparison of 13 and 14 December 2026
(34 runs, 23 of them with an answer), each labelled by the comparison session as true (``T``),
false in a detail (``D``) or false (``F``). The committed ``results.json`` of that comparison keys
the labels by statement ID and holds no passage text; the passages are read from the local run
records of the comparison (``passages[].text``), never copied into Git. One reader made the labels;
Erhan judged a sample of twelve blind on 14 December 2026: 6 of 12 agree exactly, in 4 of 12 the
label was too lenient.

``collect`` (paid) puts every statement of every answer to each judge, through the product's own
``claim_verifier.run_judges`` (all judges in parallel, as an answer would be checked), and keeps
the readings, the latency and the cost per run under a local folder. A budget transport books every
request against a cap per provider before it is sent and settles it at the reported usage; a
request over the cap is refused, never sent. ``report`` (offline) turns the readings into
outcomes under any thresholds, judge set and policy, without calling anyone again.

The rule, fixed before the first paid call (14 December 2026):

* The runs with an answer are split in two halves by the SHA-256 of their run ID (``halves``):
  thresholds and the default set are chosen on the first half only, and both halves are reported.
* Errors are false or false-in-a-detail statements that end confirmed, plus true statements that
  end withheld. Chosen over the statements the code checks show (what the source check decides in
  the product); every statement is reported as well.
* Threshold per judge: on the grid ``GRID``, the judge alone under the strict policy: the fewest
  errors, then the most true statements confirmed, then the value nearest 0.7.
* Default judge set: every non-empty set of the judges, each with its threshold, under the strict
  policy: the fewest errors, then the most true statements confirmed, then fewer judges, then the
  lower p95 latency per answer.
* ``report --gate`` (issue #182, offline) reads the recorded verdicts of the default set back through
  the release gate of the API (``gate_replay``): what a user would be shown of the same statements,
  with the code confirmation and the number guard. It needs no local run record and no readings.
* Since 15 December (issue #186) the judges read each passage in the envelope of the answering
  model (``claim_verifier.PASSAGE_FORMAT``). ``--format`` names what a collection sends and which
  readings a report reads: ``envelope`` (the recorded text in it) or ``text`` (the bare text of the
  readings of 14 December). Thresholds, judges, policy, labels and wording stay.
* The lenient policy (at least one judge supports and none contradicts) is reported beside the
  strict one; the choice between them stays Erhan's.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import sys
import threading
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

import claim_verifier as cv
import generation

GRID = (0.5, 0.6, 0.7, 0.8, 0.9)
LABELS = {"T": "true", "D": "false_in_a_detail", "F": "false"}
OUTCOMES = ("confirmed", "unconfirmed", "withheld")
# The six statements of PR #174 that deny the documented link of 4700.00 and 1368.00.
RELATIONSHIP_DENIALS = ("cd9863", "8f4562", "3d5fc7", "29f419", "b82bdf", "3166af")
# The greedy control answer of Qwen3.5-9B, think off (six true claims), and its two repeats.
CONTROL_RUNS = (
    "ca-20261213T214053Z-fd2ff86e",
    "ca-20261214T002929Z-75d4d358",
    "ca-20261214T003129Z-6c46af22",
)
# The false statements whose error lies in a figure, an amount or a reference number, as read from
# the notes of PR #174 by this ticket's session (not a label of the comparison): reported apart,
# because numbers and dates stay with the code checks. No statement of the set errs in a date.
FIGURE_ERRORS = ("a7a76f", "85b106", "2a5983", "7b67f0", "02c77f")


@dataclass(frozen=True)
class Statement:
    """One labelled statement of the development set, at its place in the answer."""

    id: str
    where: str
    index: int
    label: str  # T, D or F
    shown: bool  # the code checks of the run showed it (not withheld)
    text: str


@dataclass(frozen=True)
class DevRun:
    """One run of the comparison with an answer: the answer, its statements and passages."""

    run_id: str
    arm: str
    question: str
    answer: Mapping
    supplied: tuple[str, ...]
    texts: Mapping[str, str]  # what a judge gets per passage ID, from the local run record
    statements: tuple[Statement, ...]


def load(
    results: Path, runs_root: Path, fields: Mapping[str, Mapping] | None = None
) -> list[DevRun]:
    """The runs of ``results`` that have statements, joined with their local run records by run
    ID; the statements are the answer's claims and then its missing-evidence entries, in order.
    ``fields`` puts each recorded text in the judges' envelope: per passage ID the document title,
    page label and table header, which a run record does not keep (passage_replay.inputs)."""

    def sent(passage: Mapping) -> str:
        if fields is None:
            return passage["text"]
        return generation._passage({**fields[passage["passage_id"]], **passage})

    published = json.loads(Path(results).read_text(encoding="utf-8"))["runs"]
    records = {p.stem: p for p in Path(runs_root).glob("*/runs/*.json")}
    out = []
    for run in published:
        if not run["statements"]:
            continue
        record = json.loads(records[run["run_id"]].read_text(encoding="utf-8"))
        answer = record["answer"]
        places = [("claims", n, c["text"]) for n, c in enumerate(answer.get("claims") or [])]
        places += [
            ("missing_evidence", n, t) for n, t in enumerate(answer.get("missing_evidence") or [])
        ]
        if [t for *_, t in places] != [s["text"] for s in run["statements"]]:
            raise ValueError(f"{run['run_id']}: the statements do not match the run record")
        statements = tuple(
            Statement(s["id"], where, n, s["verdict"], s["check"] == "shown", s["text"])
            for (where, n, _), s in zip(places, run["statements"], strict=True)
        )
        out.append(
            DevRun(
                run["run_id"],
                run["arm"],
                run["question"],
                answer,
                tuple(record["record"].get("supplied") or ()),
                {p["passage_id"]: sent(p) for p in record["passages"]},
                statements,
            )
        )
    return out


def halves(runs: Sequence[DevRun]) -> tuple[list[DevRun], list[DevRun]]:
    """The runs in two halves by the SHA-256 of their run ID: the first chooses, both report."""
    ordered = sorted(runs, key=lambda r: hashlib.sha256(r.run_id.encode()).hexdigest())
    cut = math.ceil(len(ordered) / 2)
    return ordered[:cut], ordered[cut:]


# --- the paid collection, booked against a cap per provider ------------------------------------


class BudgetRefused(Exception):
    """A request the cap of its provider leaves no room for: never sent."""


class Budget(httpx.BaseTransport):
    """Books each request before it is sent (its ceiling: every request byte as an input token,
    plus the output allowance it asks for) and settles it at the usage the response reports. The
    ledger is a local JSON-lines file; what it already holds counts against the caps."""

    def __init__(
        self,
        inner: httpx.BaseTransport,
        caps: Mapping[str, Decimal],  # by host
        prices: Mapping[str, tuple[Decimal, Decimal]],  # by model: input, output per Mtok
        ledger: Path,
        raw: Path | None = None,
    ) -> None:
        self._inner, self._caps, self._prices = inner, dict(caps), dict(prices)
        self._ledger, self._raw = Path(ledger), raw
        self._lock = threading.Lock()
        self.spent: Counter = Counter()
        self.reserved: Counter = Counter()
        if self._ledger.exists():
            for line in self._ledger.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                self.spent[row["host"]] += Decimal(row["cost_usd"])
        self._n = sum(1 for _ in self._ledger.open()) if self._ledger.exists() else 0

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        """Book, send, settle; refused without sending when the cap leaves no room."""
        host, body = request.url.host, json.loads(request.content)
        model = body.get("model", "")
        price_in, price_out = self._prices[model]
        tokens_out = body.get("max_completion_tokens") or 0
        ceiling = (
            Decimal(len(request.content) + 2000) * price_in + Decimal(tokens_out) * price_out
        ) / 1_000_000
        with self._lock:
            if self.spent[host] + self.reserved[host] + ceiling > self._caps[host]:
                raise BudgetRefused(f"{host}: cap USD {self._caps[host]} reached")
            self.reserved[host] += ceiling
            self._n += 1
            n = self._n
        try:
            response = self._inner.handle_request(request)
            response.read()
        except Exception:
            with self._lock:  # a request that may have reached the provider stays booked
                self.reserved[host] -= ceiling
                self._book(n, host, model, ceiling, "reservation", None)
            raise
        usage = {}
        try:
            usage = response.json().get("usage") or {}
        except ValueError:
            pass
        tokens_in = usage.get("input_tokens", usage.get("prompt_tokens"))
        tokens_gen = usage.get("completion_tokens", 0)
        cost, basis = ceiling, "reservation"
        if isinstance(tokens_in, int) and isinstance(tokens_gen, int):
            cost = (Decimal(tokens_in) * price_in + Decimal(tokens_gen) * price_out) / 1_000_000
            basis = "usage"
        with self._lock:
            self.reserved[host] -= ceiling
            self._book(n, host, model, cost, basis, response.status_code)
        if self._raw is not None:
            self._raw.mkdir(parents=True, exist_ok=True)
            (self._raw / f"{n:05d}.json").write_text(
                json.dumps(
                    {
                        "request": body,
                        "status": response.status_code,
                        "response": _json_or_text(response),
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        return response

    def _book(self, n, host, model, cost, basis, status) -> None:  # noqa: PLR0913 - one row
        self.spent[host] += cost
        self._ledger.parent.mkdir(parents=True, exist_ok=True)
        with self._ledger.open("a", encoding="utf-8") as ledger:
            ledger.write(
                json.dumps(
                    {
                        "n": n,
                        "host": host,
                        "model": model,
                        "status": status,
                        "cost_usd": str(cost),
                        "basis": basis,
                    }
                )
                + "\n"
            )


def _json_or_text(response: httpx.Response):
    try:
        return response.json()
    except ValueError:
        return response.text


def collect(runs: Sequence[DevRun], judges: Sequence, out: Path) -> None:
    """Every statement of every run to every judge in parallel; one readings file per run under
    ``out`` (a run already there is not asked again)."""
    out.mkdir(parents=True, exist_ok=True)
    for run in runs:
        target = out / f"{run.run_id}.json"
        if target.exists():
            continue
        batch = cv.items(run.answer, run.supplied)
        results = cv.run_judges(judges, batch, run.texts)
        target.write_text(
            json.dumps(
                {
                    "run_id": run.run_id,
                    "wording_sha256": cv.wording_sha256(),
                    "judges": {r.judge: _plain_run(r) for r in results},
                },
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )
        print(
            run.run_id, {r.judge: (r.latency_s, r.cost_usd, r.failed) for r in results}, flush=True
        )


def _plain_run(run: cv.JudgeRun) -> dict:
    return {
        "model": run.model,
        "latency_s": run.latency_s,
        "cost_usd": run.cost_usd,
        "calls": run.calls,
        "failed": run.failed,
        "error": run.error,
        "usage": run.usage,
        "readings": {
            key: [
                {"passages": list(r.passages), "spread": r.spread, "reason": r.reason}
                for r in readings
            ]
            for key, readings in run.readings.items()
        },
    }


# --- the offline report ---------------------------------------------------------------------------


def readings_of(raw: Mapping, judge: str, key: str) -> list[cv.Reading]:
    """The readings one judge gave one statement, as the collection kept them."""
    rows = raw["judges"][judge]["readings"].get(key) or []
    return [cv.Reading(tuple(r["passages"]), r["spread"], r["reason"]) for r in rows]


def outcomes(
    runs: Sequence[DevRun],
    raw: Mapping[str, Mapping],
    thresholds: Mapping[str, float],
    policy: str = "strict",
) -> dict[str, str]:
    """Each statement's outcome under the judges of ``thresholds``, by statement ID."""
    out = {}
    for run in runs:
        for s in run.statements:
            item = next(
                i
                for i in cv.items(run.answer, run.supplied)
                if (i.where, i.index) == (s.where, s.index)
            )
            verdicts = {
                j: cv.verdict(item, readings_of(raw[run.run_id], j, item.key), t)
                for j, t in thresholds.items()
            }
            out[s.id] = cv.decide(verdicts, policy)[0]
    return out


def confusion(runs: Sequence[DevRun], outcome: Mapping[str, str], *, shown_only: bool) -> dict:
    """Outcome counts per label, the errors and the true statements confirmed."""
    table = {label: dict.fromkeys(OUTCOMES, 0) for label in LABELS}
    for s in (s for r in runs for s in r.statements if s.shown or not shown_only):
        table[s.label][outcome[s.id]] += 1
    errors = table["D"]["confirmed"] + table["F"]["confirmed"] + table["T"]["withheld"]
    return {"by_label": table, "errors": errors, "true_confirmed": table["T"]["confirmed"]}


def latency(
    runs: Sequence[DevRun],
    raw: Mapping[str, Mapping],
    judges: Sequence[str],
    *,
    most_statements: int | None = None,
) -> dict:
    """p50 and p95 (nearest rank) of the time a whole answer waits on ``judges`` in parallel."""
    waits = sorted(
        max(raw[r.run_id]["judges"][j]["latency_s"] for j in judges)
        for r in runs
        if most_statements is None or len(r.statements) <= most_statements
    )
    if not waits:
        return {"n": 0, "p50_s": None, "p95_s": None, "max_s": None}

    def rank(q: float) -> float:
        return waits[max(0, math.ceil(q * len(waits)) - 1)]

    return {"n": len(waits), "p50_s": rank(0.5), "p95_s": rank(0.95), "max_s": waits[-1]}


def choose_threshold(runs, raw, judge: str) -> float:
    """The pre-registered choice for one judge alone, on ``runs``."""

    def score(t: float):
        c = confusion(runs, outcomes(runs, raw, {judge: t}), shown_only=True)
        return (c["errors"], -c["true_confirmed"], abs(t - 0.7))

    return min(GRID, key=score)


def choose_set(runs, raw, thresholds: Mapping[str, float]) -> tuple[str, ...]:
    """The pre-registered choice of the default judge set, on ``runs``."""
    names = list(thresholds)

    def score(subset):
        c = confusion(
            runs, outcomes(runs, raw, {j: thresholds[j] for j in subset}), shown_only=True
        )
        return (c["errors"], -c["true_confirmed"], len(subset), latency(runs, raw, subset)["p95_s"])

    subsets = [s for k in range(1, len(names) + 1) for s in itertools.combinations(names, k)]
    return min(subsets, key=score)


def summary(runs, raw, thresholds: Mapping[str, float], policy: str) -> dict:
    """Everything the evidence page reports for one judge set on ``runs``."""
    outcome = outcomes(runs, raw, thresholds, policy)
    ids = {s.id for r in runs for s in r.statements}
    control = [s for r in runs if r.run_id in CONTROL_RUNS for s in r.statements]
    judges = list(thresholds)
    return {
        "judges": judges,
        "thresholds": dict(thresholds),
        "policy": policy,
        "shown": confusion(runs, outcome, shown_only=True),
        "all": confusion(runs, outcome, shown_only=False),
        "relationship_denials": {i: outcome[i] for i in RELATIONSHIP_DENIALS if i in ids},
        "figure_errors": {i: outcome[i] for i in FIGURE_ERRORS if i in ids},
        "control_true": dict(Counter(outcome[s.id] for s in control if s.label == "T")),
        "latency": latency(runs, raw, judges),
        "latency_up_to_8": latency(runs, raw, judges, most_statements=8),
        "cost_usd": round(
            sum(raw[r.run_id]["judges"][j]["cost_usd"] for r in runs for j in judges), 6
        ),
    }


def report(runs: Sequence[DevRun], raw: Mapping[str, Mapping], judges: Sequence[str]) -> dict:
    """The thresholds and the default set chosen on the first half, everything on both."""
    first, second = halves(runs)
    thresholds = {j: choose_threshold(first, raw, j) for j in judges}
    chosen = choose_set(first, raw, thresholds)
    sets = [s for k in range(1, len(judges) + 1) for s in itertools.combinations(judges, k)]
    parts = {"first": first, "second": second, "all": list(runs)}
    return {
        "halves": {"first": [r.run_id for r in first], "second": [r.run_id for r in second]},
        "thresholds": thresholds,
        "default": list(chosen),
        "sets": [
            {
                part: summary(part_runs, raw, {j: thresholds[j] for j in s}, policy)
                for part, part_runs in parts.items()
            }
            | {"set": list(s), "policy": policy}
            for s in sets
            for policy in cv.POLICIES
        ],
        "per_statement": {
            s.id: {
                "run_id": r.run_id,
                "label": s.label,
                "shown": s.shown,
                "verdicts": {j: _verdict_row(r, s, raw, j, thresholds[j]) for j in judges},
            }
            for r in runs
            for s in r.statements
        },
        "wording_sha256": sorted({raw[r.run_id]["wording_sha256"] for r in runs}),
    }


def _verdict_row(run: DevRun, s: Statement, raw, judge: str, threshold: float) -> dict:
    item = next(
        i for i in cv.items(run.answer, run.supplied) if (i.where, i.index) == (s.where, s.index)
    )
    v = cv.verdict(item, readings_of(raw[run.run_id], judge, item.key), threshold)
    probability = None if v.probability is None else round(v.probability, 4)
    return {
        "relation": v.relation,
        "probability": probability,
        "passages": list(v.passages),
        "reason": v.reason,
    }


def compact(result: Mapping) -> str:
    """The report as JSON with one line per set and per statement, so a diff reads by line."""

    def line(value) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    parts = []
    for key, value in result.items():
        if key == "sets":
            body = ",\n  ".join(line(v) for v in value)
            parts.append(f'"{key}": [\n  {body}\n ]')
        elif key == "per_statement":
            body = ",\n  ".join(f"{line(k)}: {line(v)}" for k, v in value.items())
            parts.append(f'"{key}": {{\n  {body}\n }}')
        else:
            parts.append(f'"{key}": {line(value)}')
    return "{\n " + ",\n ".join(parts) + "\n}\n"


def main(argv: Sequence[str] | None = None) -> int:
    """``collect`` (paid, capped) or ``report`` (offline)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("collect", "report"))
    parser.add_argument("--gate", action="store_true", help="report: the release gate (#182)")
    parser.add_argument("--results", type=Path, help="results.json of PR #174")
    parser.add_argument("--runs", type=Path, help="the local run records' root")
    parser.add_argument("--raw", type=Path, help="local readings folder")
    parser.add_argument("--judges", default="luna,jev,astra")
    parser.add_argument("--format", choices=("envelope", "text"), default="envelope")
    parser.add_argument("--only", help="comma list of run IDs (collect)")
    parser.add_argument("--ledger", type=Path, help="local ledger (collect)")
    parser.add_argument("--cap", action="append", default=[], help="host=USD (collect)")
    parser.add_argument("--write", type=Path, help="the report file (report)")
    args = parser.parse_args(argv)
    if args.command == "report" and args.gate:
        import gate_replay  # noqa: PLC0415 - it reads this module's halves

        return gate_replay.main(["report", *(["--write", str(args.write)] if args.write else [])])
    if not (args.results and args.runs and args.raw):
        parser.error("--results, --runs and --raw are needed (or report --gate)")
    fields, kind = None, cv.wording_sha256()[:12]
    if args.format == "envelope":
        import passage_replay  # noqa: PLC0415 - it reads the release gate, which reads this module

        fields = passage_replay.inputs()["before"]
        kind += "-" + cv.PASSAGE_FORMAT.replace("/", "-")
    runs = load(args.results, args.runs, fields)
    names = [n.strip() for n in args.judges.split(",")]
    folder = args.raw / kind
    if args.command == "collect":
        import os  # noqa: PLC0415 - only the paid command reads the keys

        config = cv.load()
        entries = {j["name"]: j for j in config["judges"]}
        caps = {host: Decimal(usd) for host, usd in (c.split("=") for c in args.cap)}
        prices = {
            cv._bare(e["model"]): (Decimal(e["input"]), Decimal(e.get("output", "0")))
            for e in entries.values()
        }
        budget = Budget(
            httpx.HTTPTransport(),
            caps,
            prices,
            args.ledger,
            raw=args.raw / "http" / kind,
        )
        client = httpx.Client(transport=budget)
        judges = [cv.build(entries[n], os.environ.get(entries[n]["key"]), client) for n in names]
        for n in names:
            print(
                f"{n}: key {'loaded (not shown)' if os.environ.get(entries[n]['key']) else 'MISSING'}"
            )
        only = set(args.only.split(",")) if args.only else None
        collect([r for r in runs if only is None or r.run_id in only], judges, folder)
        print("spent", {h: str(v) for h, v in budget.spent.items()})
        return 0
    raw = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("*.json")}
    result = report([r for r in runs if r.run_id in raw], raw, names)
    if args.write:
        import gate_replay  # noqa: PLC0415 - as above

        gate_replay.write({args.write: compact(result)})
    print(json.dumps({k: result[k] for k in ("thresholds", "default", "wording_sha256")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
