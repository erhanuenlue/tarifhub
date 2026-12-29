"""One pass of the check over a list of statements, for the development and for the measurement.

The ledger is a file of JSON lines. Its first line says what the pass is about. Each request that comes back is written
the moment it arrives, before anything reads it: the raw reply, or the error. A statement with a reply is never asked
again, so a pass that stopped goes on where it was. A call that ends in an error after the retry rule is booked in a
line of its own, but only when it is clear that the provider answers others: five such calls in a row stop the pass, none
of the five is booked, nor what fails behind them on its way, and the next start asks them again. A time-out is booked at
once and ends such a row.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import httpx

FOLDER = Path(__file__).resolve().parents[1]
EVIDENCE = FOLDER.parent
ROOT = EVIDENCE.parents[1]
sys.path.insert(0, str(ROOT / "tools/commentary_rag"))

import passage_links  # noqa: E402 - after the path
import position_check as pc  # noqa: E402
import section_reader  # noqa: E402

CASES = FOLDER / "dev-cases.json"
REQUESTS = FOLDER / "requests.json"
IN_A_ROW = 5
WORKERS = 8
UNANSWERED = ("connection", "rate_limited", "busy", "no_credit", "call_failed")  # an HTTP or connection error


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


_CHAPTER = re.compile(r"(?<![\d.])(\d+)\. Abgelehnte Anträge(?= )")  # as the first passage below it prints it


def commentary() -> dict[str, dict]:
    """Every passage of the six commentaries as texts.json holds them, with the title of its section, and a chapter of
    refused applications named as the product names it to a model. The product reads that heading from the BAG's
    document; here it stands in the text of the chapter's first passage."""
    path = EVIDENCE / "2026-12-25-search-questions/texts.json"
    out, printed = {}, {}
    for edition, of in json.loads(path.read_text(encoding="utf-8"))["editions"].items():
        titles = {s["number"]: s["title"] for s in of["sections"]}
        printed[of["source_sha256"]] = [
            section_reader.Heading(p["page"], m[1], m[0]) for p in of["product_passages"] for m in _CHAPTER.finditer(p["text"])
        ]
        for p in of["product_passages"]:
            out[p["id"]] = {
                "edition": edition, "page": p["page"], "section": p["section"], "context": p["context"],
                "section_title": titles.get(p["section"]), "text": p["text"], "document_sha256": of["source_sha256"],
            }  # fmt: skip
    return dict(passage_links.under_refused(out, printed))


def development(asked: pc.Question) -> list[pc.Prepared]:
    """The 103 known statements as requests, by the one function of the product."""
    known = json.loads(CASES.read_text(encoding="utf-8"))
    names, records = known["designations"], commentary()
    return [
        pc.prepare(
            pc.Case(r["id"], r["text"], tuple(r["citations"]), tuple((p, names[p]) for p in r["positions"])), records, asked
        )
        for r in known["cases"]
    ]


def request_changed(asked: pc.Question) -> str | None:
    """The first known statement whose class or request is not the recorded one. It notices a change in any module the
    request is built with, also in one no freeze lists."""
    held = json.loads(REQUESTS.read_text(encoding="utf-8"))
    for p in development(asked):
        kind = p.kind if p.case.citations else "no passage"
        if (held[p.case.id]["class"], held[p.case.id]["request"][asked.id]) != (kind, p.sha256):
            return p.case.id
    return None


class Ledger:
    """The lines of one pass."""

    def __init__(self, path: Path, about: Mapping) -> None:
        self.path, self._lock = path, threading.Lock()
        self.replies: dict[str, list[dict]] = {}
        self.booked: dict[str, dict] = {}
        self.stops: list[dict] = []
        self.starts: list[dict] = []
        if path.exists():
            whole, _, torn = path.read_text(encoding="utf-8").rpartition("\n")
            if torn:  # the process ended inside its last line: that reply is lost and is asked for again
                path.write_text(whole + "\n" if whole else "", encoding="utf-8")
        if path.exists() and path.stat().st_size:
            head, *rows = map(json.loads, path.read_text(encoding="utf-8").splitlines())
            if {k: head.get(k) for k in about} != dict(about):
                raise SystemExit(f"{path.name} belongs to another pass: nothing was asked")
            for row in rows:
                self._read(row)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._write({**about, "started": now()})

    def _read(self, row: dict) -> None:
        if "begun" in row:
            self.starts.append(row)
        elif "stopped" in row:
            self.stops.append(row)
        elif "booked" in row:
            self.booked[row["id"]] = row
        else:
            self.replies.setdefault(row["id"], []).append(row)

    def _write(self, row: Mapping) -> None:
        with self._lock, self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            os.fsync(file.fileno())

    def add(self, row: dict) -> None:
        """Write a line and know it."""
        self._write(row)
        with self._lock:
            self._read(row)

    def final(self, name: str) -> pc.Reply | None:
        """The reply that counts for a statement: the first whole one, or the error it was booked with."""
        for row in self.replies.get(name, ()):
            if row["status"] == 200:
                return _reply(row)
        return _reply(self.replies[name][-1]) if name in self.booked else None

    def spent(self, envelopes: Mapping[str, Mapping[str, str]], asked: pc.Question) -> float:
        """The calculated cost of every reply in this ledger, in USD."""
        return sum(
            pc.read(_reply(r), envelopes.get(name, {}), asked).cost_usd for name, rows in self.replies.items() for r in rows
        )


def _reply(row: Mapping) -> pc.Reply:
    return pc.Reply(**{k: row[k] for k in ("number", "at", "seconds", "status", "error", "raw")})


@dataclass
class Pass:
    """What a pass came to."""

    readings: dict[str, pc.Reading] = field(default_factory=dict)
    complete: bool = False
    stopped: bool = False


def run(  # noqa: PLR0913 - a list, a wording, a ledger and who is asked
    prepared: Sequence[pc.Prepared],
    asked: pc.Question,
    ledger: Ledger,
    key: str,
    client: httpx.Client,
    *,
    may_go_on: Callable[[], bool] = lambda: True,
    sleep: Callable[[float], object] | None = None,
) -> Pass:
    """Ask what has no reply yet, ``WORKERS`` at a time, and read the pass."""
    for p in prepared:
        for row in ledger.replies.get(p.case.id, ()):
            if row["request_sha256"] != p.sha256:
                raise SystemExit(f"{p.case.id}: the ledger holds a reply to another request")
    todo = [p for p in prepared if p.kind != "none" and ledger.final(p.case.id) is None]
    stop, waiting, row_of_errors, stopped = threading.Event(), {}, [], None

    def one(p: pc.Prepared) -> pc.Reply | None:
        if stop.is_set():
            return None
        more = {} if sleep is None else {"sleep": sleep}
        about = {"id": p.case.id, "request_sha256": p.sha256}
        return pc.ask(p, key, client, keep=lambda r: ledger.add({**about, **asdict(r)}), **more)[-1]

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        rest = iter(todo)
        while True:
            while len(waiting) < WORKERS and not stop.is_set() and (p := next(rest, None)) is not None:
                waiting[pool.submit(one, p)] = p
            if not waiting:
                break
            for call in wait(waiting, return_when=FIRST_COMPLETED).done:
                p, reply = waiting.pop(call), call.result()
                if reply is None:
                    continue
                if reply.error in UNANSWERED:
                    row_of_errors.append((p.case.id, reply.error))
                    if len(row_of_errors) >= IN_A_ROW and not stop.is_set():
                        stop.set()
                        stopped = now()
                    continue
                if not stop.is_set():
                    _book(ledger, row_of_errors)
                if reply.error is not None:
                    _book(ledger, [(p.case.id, reply.error)])
            if not may_go_on():
                stop.set()
    if stopped:
        ledger.add({"stopped": stopped, "not_booked": [name for name, _ in row_of_errors], "error": row_of_errors[0][1]})
    elif not stop.is_set():
        _book(ledger, row_of_errors)
    return result(prepared, asked, ledger, stopped=stop.is_set())


def _book(ledger: Ledger, errors: list[tuple[str, str]]) -> None:
    for name, error in errors:
        ledger.add({"booked": now(), "id": name, "error": error})
    errors.clear()


def result(prepared: Sequence[pc.Prepared], asked: pc.Question, ledger: Ledger, *, stopped: bool = False) -> Pass:
    """The reading of every statement that has one, from the ledger alone."""
    found = Pass(stopped=stopped)
    for p in prepared:
        if p.kind == "none":
            found.readings[p.case.id] = pc.BY_CODE
        elif (reply := ledger.final(p.case.id)) is not None:
            found.readings[p.case.id] = pc.read(reply, p.envelopes, asked)
    found.complete = len(found.readings) == len(prepared)
    return found
