"""Usage of a protected Z4 run per variant and per judge model, read from its run folder.

The run folder holds the test itself (questions, answers, the blinding key), so this module
reads it under a narrow rule (Erhan, 20 December 2026) and prints counts, sums, digests and
paths only, never a row, a question, an answer, a passage or an ID:

* ``digest <run folder>``: the unchanged proof, one SHA-256 over the relative path, size and
  modification time of every file, and the file count.
* ``changed <run folder> --since <UTC time>``: how many files were modified after that time,
  which of them bear a name of the fixed list (or are a ``.DS_Store``), how many others, and the
  first and last such time to the minute; no other name.
* ``inspect <run folder>``: which names of a fixed list exist, the run ID, the number of cell
  records and their field names, the settled calls per ledger (of this run and of others) and
  whether ``report.json`` hashes to a given prefix and suffix.
* ``usage <run folder> --out <file>``: the publishable usage file. Per variant and in total the
  generator's cells, outcomes, calls, tokens, cost, latency, searches, passages supplied and
  variant C's extractor counts; per judge model its calls, tokens, cost and seconds from
  reservation to settlement. Every published field is built here; nothing is copied through,
  and the smallest unit is a whole variant: every variant must hold every planned question of
  ``run.json`` equally often (question IDs are compared in memory, only counts are printed), and
  a set other than ``dev`` at least ``MIN_CELLS`` cells per variant. Before anything is written,
  these figures are checked against a second reading:

  - generator calls, their tokens and their cost: call by call against the books; the total cost
    also against the summary;
  - cells and outcomes: in total against the summary, the outcomes per variant against the
    catalogue;
  - each judge's calls and cost, and the judges' total cost: against the summary;
  - extractor errors per variant: against the catalogue;
  - the run ID of ``run.json``: against the summary and every cell record.

  One reading only have the judges' tokens, seconds and calls without a token count and the
  generator's cache tokens (the books), the latencies, the searches, the passages supplied, the calls settled at their
  reservation and the extractor's passages, valid passages and records (the cell records), and
  the names and settings of the set, the models and the extractor (``run.json``, the judges'
  from ``summary.json``).

An error is printed by its class only (``stopped: <class>``, exit 1): its message may quote a
row of the run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

# The names a protected run folder may hold that this module looks for; no other name inside
# the folder is ever printed (matrix/calls/ and judge-calls/ are named by call ID).
NAMES = (
    "books", "error.txt", "families.local.json", "families.local.md", "judge-calls",
    "judgements.json", "key.json", "matrix", "matrix/answers.jsonl", "matrix/calls",
    "matrix/catalogue.json", "matrix/records.jsonl", "matrix/run.json", "paket",
    "paket/paket.json", "paket/paket.md", "referenz-E1.json", "register-E1.jsonl",
    "report.json", "run-state.json", "summary.json",
)  # fmt: skip
GENERATOR_LEDGER = "z4-ledger.jsonl"
LEDGERS = (
    GENERATOR_LEDGER, "z5-judge-ledger.jsonl", "z5-judge-ledger-anthropic.jsonl",
    "z5-judge-ledger-gemini.jsonl", "z5-judge-ledger-openai.jsonl",
    "z5-judge-ledger-typesafe.jsonl",
)  # fmt: skip

FORMAT = "tarifhub-z4-usage/1"
VARIANTS = ("A", "B", "C")
OUTCOMES = (  # the outcomes z4_runner gives a cell
    "answer", "deadline", "invalid_answer", "protocol_error", "provider_error", "refused",
    "spending_stop",
)  # fmt: skip
EFFORTS = ("low", "medium", "high", "xhigh", "max")
CACHE_FIELDS = ("cache_read_input_tokens", "cache_creation_input_tokens")
SETTLED = ("usage", "reservation")  # a call's basis once it is settled ("released": never sent)
TIERS = ("primary", "retrospective", "dev")
PLAIN = r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,79}"  # a model or set name
SHA256 = r"[0-9a-f]{64}"
MIN_CELLS = 20  # the smallest published unit of a protected run: a whole variant of its 20 questions
COMMIT = r"[0-9a-f]{7,40}"


class Mismatch(Exception):
    """Two readings of the same sum disagree; the message names the check and both sums."""

    def __init__(self, check: str, one, other) -> None:
        super().__init__(f"{check}: {one} against {other}")


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


class Inputs:
    """The run folder's files as ``usage`` reads them, each once, with its SHA-256."""

    def __init__(self, folder: Path) -> None:
        self.folder, self.sha256 = folder, {}

    def _text(self, name: str) -> str:
        raw = (self.folder / name).read_bytes()
        self.sha256[name] = hashlib.sha256(raw).hexdigest()
        return raw.decode("utf-8")

    def json(self, name: str) -> dict:
        """One JSON file of the folder, hashed as read."""
        return json.loads(self._text(name))

    def jsonl(self, name: str) -> list[dict]:
        """One JSON-lines file of the folder, hashed as read."""
        return [json.loads(line) for line in self._text(name).splitlines() if line]


def _plain(value, pattern: str = PLAIN) -> str:
    """A name the run gives (a model, a set, a commit), refused unless it has the expected form."""

    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError("a name of an unexpected form")
    return value


def ledgers(folder: Path) -> Iterator[tuple[str, list[dict]]]:
    """Each ledger of the fixed list that the run's books hold, with its events."""

    for name in LEDGERS:
        path = folder / "books" / name
        if path.is_file():
            yield name, jsonl(path)


def settled(events: list[dict], run_id: str) -> tuple[list[dict], int]:
    """The settled calls a ledger books for ``run_id`` (by the run ID of each reservation),
    each with its reservation's time as ``reserved_at``, and the number it books for others."""

    reserved = {e["call_id"]: e for e in events if e["event"] == "reserve"}
    mine, others = [], 0
    for event in events:
        if event["event"] != "settle":
            continue
        reservation = reserved[event["call_id"]]
        if reservation["run_id"] == run_id:
            mine.append({**event, "reserved_at": reservation["at"]})
        else:
            others += 1
    return mine, others


def inspect(folder: Path, report_sha256: str | None) -> list[str]:
    """The inspection's lines: names, counts and field names only."""

    present = [name for name in NAMES if (folder / name).exists()]
    out = [
        "present: " + ", ".join(present),
        "absent: " + ", ".join(name for name in NAMES if name not in present),
    ]
    run = json.loads((folder / "matrix" / "run.json").read_text(encoding="utf-8"))
    records = jsonl(folder / "matrix" / "records.jsonl")
    out += [
        f"run_id {run['run_id']}",
        f"records {len(records)}",
        "record fields: " + ", ".join(sorted({k for r in records for k in r})),
        "call fields: " + ", ".join(sorted({k for r in records for c in r["calls"] for k in c})),
        "extractor fields: "
        + ", ".join(sorted({k for r in records if r.get("extractor") for k in r["extractor"]})),
    ]
    for name, events in ledgers(folder):
        mine, others = settled(events, run["run_id"])
        usage = sorted({k for e in mine for k in (e.get("usage") or {})})
        out.append(
            f"ledger {name}: settled {len(mine) + others}, this run {len(mine)}, "
            f"other runs {others}"
        )
        out.append(f"ledger {name} usage fields: " + ", ".join(usage))
    books = folder / "books"
    other_files = sum(1 for p in books.iterdir() if p.name not in LEDGERS) if books.is_dir() else 0
    out.append(f"books: {other_files} other files")
    if report_sha256:
        head, tail = report_sha256.split("…")
        digest = hashlib.sha256((folder / "report.json").read_bytes()).hexdigest()
        match = digest.startswith(head) and digest.endswith(tail)
        out.append(f"report.json sha256 {report_sha256}: {'yes' if match else 'no'}")
    return out


def folder_digest(folder: Path) -> tuple[int, str]:
    """The number of files below ``folder`` and one SHA-256 over (relative path, size,
    modification time) of each, in path order; no file is opened."""

    entries = []
    for root, _dirs, files in os.walk(folder):
        for name in files:
            path = Path(root) / name
            stat = path.lstat()
            entries.append([path.relative_to(folder).as_posix(), stat.st_size, stat.st_mtime_ns])
    entries.sort()
    digest = hashlib.sha256(
        "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries).encode("utf-8")
    ).hexdigest()
    return len(entries), digest


def changed(folder: Path, since: datetime) -> list[str]:
    """Counts of the files below ``folder`` modified after ``since``; names only from NAMES."""

    total, later = 0, []
    for root, _dirs, files in os.walk(folder):
        for name in files:
            total += 1
            path = Path(root) / name
            when = datetime.fromtimestamp(path.lstat().st_mtime, UTC)
            if when > since:
                later.append((path.relative_to(folder).as_posix(), when))
    named = sorted(p for p, _ in later if p in NAMES)
    finder = sum(1 for p, _ in later if Path(p).name == ".DS_Store")
    out = [
        f"files {total}, modified after {since:%Y-%m-%dT%H:%M:%SZ}: {len(later)}",
        "of them named in the fixed list: " + (", ".join(named) or "none"),
        f"of them .DS_Store: {finder}",
        f"of them other files: {len(later) - len(named) - finder}",
    ]
    if later:
        times = sorted(w for _, w in later)
        out.append(f"modified between {times[0]:%Y-%m-%dT%H:%MZ} and {times[-1]:%Y-%m-%dT%H:%MZ}")
    return out


def spread(values: Sequence[float]) -> dict | None:
    """Median and maximum, to four places (a latency is recorded to the millisecond, the
    median of an even count halves it)."""

    return {"median": round(median(values), 4), "max": round(max(values), 4)} if values else None


def _count(values: Sequence[int | None]) -> int:
    return sum(v for v in values if v is not None)


def generator_usage(records: Sequence[Mapping], book: Mapping[str, Mapping]) -> dict:
    """One variant's (or all variants') generator usage from its cell records; the cache
    tokens come from the books, which settled each call."""

    calls = [c for r in records for c in r["calls"] if c.get("basis") in SETTLED]
    outcomes: dict[str, int] = {}
    for r in records:
        if r["outcome"] not in OUTCOMES:
            raise ValueError("unknown outcome")
        outcomes[r["outcome"]] = outcomes.get(r["outcome"], 0) + 1
    extractors = [r["extractor"] for r in records if r["extractor"] is not None]
    searches = [len(r["searches"]) for r in records]
    return {
        "cells": len(records),
        "outcomes": dict(sorted(outcomes.items())),
        "calls": len(calls),
        "calls_at_reservation": sum(c["basis"] == "reservation" for c in calls),
        "input_tokens": _count([c.get("input_tokens") for c in calls]),
        "output_tokens": _count([c.get("output_tokens") for c in calls]),
        **{
            name: _count(
                [((book.get(c["call_id"]) or {}).get("usage") or {}).get(name) for c in calls]
            )
            for name in CACHE_FIELDS
        },
        "cost_micro_usd": sum(int(c["cost_micro_usd"]) for c in calls),
        "latency_per_call_s": spread([float(c["latency_s"]) for c in calls]),
        "latency_per_cell_s": spread([float(r["latency_s"]) for r in records]),
        "searches": {"sum": sum(searches), "cells_with_search": sum(n > 0 for n in searches)},
        "passages_supplied_per_cell_median": median(
            len(r["supplied_passage_keys"]) for r in records
        ),
        "extractor": {
            "passages": sum(int(e["passages"]) for e in extractors),
            "valid": sum(int(e["valid"]) for e in extractors),
            "records": sum(int(e["records"]) for e in extractors),
            "errors": sum(len(e["errors"]) for e in extractors),
        }
        if extractors
        else None,
    }


def seconds(call: Mapping) -> float:
    """A call's seconds from its reservation to its settlement in the books."""

    start, end = (datetime.fromisoformat(call[k]) for k in ("reserved_at", "at"))
    return (end - start).total_seconds()


def judge_usage(inputs: Inputs, run_id: str, judges: Mapping[str, Mapping]) -> dict:
    """Per judge model of the run's summary, its settled calls in its provider's book: a call
    belongs to the judge whose model its call ID names."""

    calls: dict[str, list[dict]] = {name: [] for name in judges}
    for ledger in sorted({j["ledger"] for j in judges.values()}):
        if ledger not in LEDGERS:
            raise ValueError("unknown ledger")
        for call in settled(inputs.jsonl(f"books/{ledger}"), run_id)[0]:
            owners = [
                name
                for name, j in judges.items()
                if j["ledger"] == ledger and f"/{j['model']}/" in call["call_id"]
            ]
            if len(owners) != 1:
                raise ValueError("a judge call of no single judge")
            calls[owners[0]].append(call)
    out = {}
    for name in sorted(judges):
        if judges[name]["kind"] not in ("typed", "reasoning"):
            raise ValueError("unknown kind of judge")
        mine = calls[name]
        used = [c["usage"] for c in mine if isinstance(c.get("usage"), Mapping)]
        out[_plain(name)] = {
            "kind": judges[name]["kind"],
            "model": _plain(judges[name]["model"]),
            "calls": len(mine),
            "calls_without_usage": len(mine) - len(used),
            "input_tokens": _count([u.get("input_tokens") for u in used]),
            "output_tokens": _count([u.get("output_tokens") for u in used]),
            "cost_micro_usd": sum(int(c["cost_micro_usd"]) for c in mine),
            "seconds_reserved_to_settled": spread([seconds(c) for c in mine]),
        }
    return out


def _equal(check: str, one, other) -> None:
    if one != other:
        raise Mismatch(check, one, other)


def holds_every_question(records: Sequence[Mapping], planned: Sequence[str]) -> None:
    """Stops unless every variant holds every planned question, each equally often (once in a run
    without repetitions). The question IDs are compared here only; a mismatch names counts."""

    held = {v: Counter(r["question_id"] for r in records if r["variant"] == v) for v in VARIANTS}
    for v in VARIANTS:
        _equal(f"{v} planned questions it holds against all planned",
               len(held[v].keys() & set(planned)), len(planned))  # fmt: skip
    times = min(held[v][q] for v in VARIANTS for q in planned)
    for v in VARIANTS:
        _equal(f"{v} cells against {times} per planned question", held[v].total(),
               times * len(planned))  # fmt: skip


def check(doc: Mapping, records: Sequence[Mapping], book: Mapping, summary: Mapping,  # noqa: PLR0913
          catalogue: Mapping, planned: Sequence[str]) -> None:  # fmt: skip
    """The unit of publication, and the sums against a second reading: the books, the summary,
    the catalogue (the module's docstring names which figure has which)."""

    run_id = doc["run_id"]
    holds_every_question(records, planned)
    if doc["set"]["tier"] != "dev":
        smallest = min(doc["variants"][v]["cells"] for v in VARIANTS)
        if smallest < MIN_CELLS:
            raise Mismatch("cells of the smallest variant against the least a protected run "
                           "publishes", smallest, MIN_CELLS)  # fmt: skip
    _equal("run ID against the summary", run_id, summary["run_id"])
    _equal("records of another run", 0, sum(r["run_id"] != run_id for r in records))
    total = doc["variants"]["total"]
    calls = {c["call_id"]: c for r in records for c in r["calls"] if c.get("basis") in SETTLED}
    _equal("generator calls against the books", len(calls), len(book))
    _equal("generator calls missing from the books", 0, len(set(calls) - set(book)))
    _equal(
        "generator cost against the books",
        total["cost_micro_usd"],
        sum(int(e["cost_micro_usd"]) for e in book.values()),
    )
    _equal(
        "generator calls whose cost the books settled otherwise",
        0,
        sum(int(c["cost_micro_usd"]) != int(book[i]["cost_micro_usd"]) for i, c in calls.items()),
    )
    _equal(
        "generator calls whose tokens the books settled otherwise",
        0,
        sum(
            (c.get("input_tokens"), c.get("output_tokens"))
            != tuple((book[i].get("usage") or {}).get(k) for k in ("input_tokens", "output_tokens"))
            for i, c in calls.items()
        ),
    )
    _equal("generator cost against the summary", total["cost_micro_usd"],
           summary["cost"]["generator_micro_usd"])  # fmt: skip
    _equal("cells against the summary", total["cells"], summary["matrix"]["cells"])
    _equal("outcomes against the summary", total["outcomes"], summary["matrix"]["outcomes"])
    for name, judge in doc["judges"].items():
        for field, theirs in (("calls", "calls"), ("cost_micro_usd", "cost_micro_usd")):
            _equal(f"{name} {field} against the summary", judge[field],
                   summary["judges"][name][theirs])  # fmt: skip
    _equal("judges' cost against the summary", doc["judges_total"]["cost_micro_usd"],
           summary["cost"]["judges_micro_usd"])  # fmt: skip
    for v in VARIANTS:
        row = doc["variants"][v]
        _equal(f"{v} outcomes against the catalogue", row["outcomes"],
               catalogue["outcomes"].get(v, {}))  # fmt: skip
        _equal(f"{v} extractor errors against the catalogue",
               (row["extractor"] or {}).get("errors", 0),
               catalogue["extractor_errors"].get(v, 0))  # fmt: skip


def code_commit() -> str:
    """The commit of the code that computes the file: this module's checkout's HEAD."""

    head = subprocess.run(
        ["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "HEAD"],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    return _plain(head.stdout.strip(), COMMIT)


def usage(folder: Path) -> dict:
    """The publishable usage of the run in ``folder``, every field built here."""

    inputs = Inputs(folder)
    run = inputs.json("matrix/run.json")
    run_id = _plain(run["run_id"])
    records = inputs.jsonl("matrix/records.jsonl")
    book = {e["call_id"]: e for e in settled(inputs.jsonl(f"books/{GENERATOR_LEDGER}"), run_id)[0]}
    summary = inputs.json("summary.json")
    catalogue = inputs.json("matrix/catalogue.json")
    judges = judge_usage(inputs, run_id, summary["judges"])
    if run["tier"] not in TIERS:
        raise ValueError("unknown tier")
    effort = dict(run["settings"]["decoding"]["pinned"]).get("effort")
    if effort not in EFFORTS:
        raise ValueError("unknown effort")
    doc = {
        "format": FORMAT,
        "run_id": run_id,
        "set": {
            "set_id": _plain(run["set_id"]),
            "tier": run["tier"],
            "questions_sha256": _plain(run["questions_sha256"], SHA256),
        },
        "generator": {
            "model": _plain(run["generator"]["model"]),
            "effort": effort,
            "max_output_tokens": int(run["settings"]["decoding"]["max_output_tokens"]),
        },
        "extractor": _plain(run["extractor"]),
        "variants": {
            **{
                v: generator_usage([r for r in records if r["variant"] == v], book)
                for v in VARIANTS
            },
            "total": generator_usage(records, book),
        },
        "judges": judges,
        "judges_total": {
            name: sum(j[name] for j in judges.values())
            for name in ("calls", "input_tokens", "output_tokens", "cost_micro_usd")
        },
        "inputs": dict(sorted(inputs.sha256.items())),
        "code_commit": code_commit(),
        # the commit above is the branch's, which a squash merge replaces; the module's bytes
        # identify the code on main as well
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "run_code_commit": None if run["code_commit"] is None else _plain(run["code_commit"], COMMIT),
    }
    check(doc, records, book, summary, catalogue, run["questions"])
    return doc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    digest = commands.add_parser("digest", help="the unchanged proof of a run folder")
    digest.add_argument("folder", type=Path)
    since = commands.add_parser("changed", help="files of a run folder modified after a time")
    since.add_argument("folder", type=Path)
    since.add_argument("--since", required=True, help="UTC, as 2026-12-20T22:03:00Z")
    look = commands.add_parser("inspect", help="names, counts and field names of a run folder")
    look.add_argument("folder", type=Path)
    look.add_argument("--report-sha256", help="expected as <prefix>…<suffix>")
    publish = commands.add_parser("usage", help="write the publishable usage file")
    publish.add_argument("folder", type=Path)
    publish.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "digest":
            count, value = folder_digest(args.folder)
            print(f"files {count} digest {value}")
        elif args.command == "changed":
            moment = datetime.fromisoformat(args.since.replace("Z", "+00:00"))
            print("\n".join(changed(args.folder, moment)))
        elif args.command == "inspect":
            print("\n".join(inspect(args.folder, args.report_sha256)))
        elif args.command == "usage":
            if args.folder.resolve() in [args.out.resolve(), *args.out.resolve().parents]:
                print("refused: the output lies in the run folder")
                return 2
            args.out.write_text(
                json.dumps(usage(args.folder), ensure_ascii=False, indent=1) + "\n",
                encoding="utf-8",
            )
            print(f"wrote {args.out}")
    except Mismatch as error:  # names a check and two sums, nothing of a row
        print(f"stopped: mismatch: {error}")
        return 3
    except Exception as error:  # noqa: BLE001 - a message may quote a row: the class only
        print(f"stopped: {type(error).__name__}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
