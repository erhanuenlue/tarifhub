"""One pass of the check over a list of statements, for the development and for the measurement.

The ledger is a file of JSON lines. Its first line says what the pass is about. Each request that comes back is written
the moment it arrives, before anything reads it: the raw reply, or the error. A statement with a reply is never asked
again, so a pass that stopped goes on where it was.

What is booked follows from the lines in their order, the order the calls ended in. A whole reply is booked at once,
whatever it says, and so is a time-out. A call that ends in an HTTP or connection error after the retry rule waits: the
next reply or time-out of another call books it, and so does the end of the pass. Five of them in a row stop the pass; none
of the five is booked, nor what fails behind them on its way, and the next start asks them anew. A call that waits to be
sent once more when the pass stops is not sent; the next start sends the rest of its requests.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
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
    """The lines of one pass, and what they come to. The state follows from the lines in their order alone, so a pass that
    is read again stands where it stood, whatever moment its process ended at."""

    def __init__(self, path: Path, about: Mapping) -> None:
        self.path, self._lock = path, threading.Lock()
        self.replies: dict[str, list[dict]] = {}  # every request of a statement since it was last asked anew
        self.settled: dict[str, dict] = {}  # the line that counts for a statement
        self.failing: dict[str, dict] = {}  # errors in a row that nothing has ended yet, in their order
        self.reached: str | None = None  # when the fifth of them came: nothing more is sent
        self.every: list[dict] = []  # all requests, also of calls that were asked anew
        self.stops: list[dict] = []
        self.starts: list[dict] = []
        if path.exists():
            whole = path.read_bytes()
            kept = whole[: whole.rfind(b"\n") + 1]
            if kept != whole:  # the process ended inside its last line: that reply is lost and is asked for again
                path.write_bytes(kept)
        if path.exists() and path.stat().st_size:
            head, *rows = map(json.loads, path.read_bytes().decode("utf-8").splitlines())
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
        elif "stopped" in row:  # none of these is booked: they are asked anew
            self.stops.append(row)
            for name in row["not_booked"]:
                self.failing.pop(name, None)
                self.replies.pop(name, None)
            self.reached = None
        elif "closed" in row:  # the pass is through, and too few failed at its end to stop it
            self._book()
        else:
            self.every.append(row)
            self.replies.setdefault(row["id"], []).append(row)
            if again(row):
                return
            if row["error"] in UNANSWERED:
                self.failing[row["id"]] = row
                if len(self.failing) >= IN_A_ROW and self.reached is None:
                    self.reached = row["at"]
                return
            if self.reached is None:
                self._book()
            self.settled.setdefault(row["id"], row)

    def _book(self) -> None:
        for name, row in self.failing.items():
            self.settled.setdefault(name, row)
        self.failing.clear()

    def _write(self, row: Mapping) -> None:
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            os.fsync(file.fileno())

    def add(self, row: dict) -> None:
        """Write a line and know it, one at a time: the order of the lines is the order the calls ended in."""
        with self._lock:
            self._write(row)
            self._read(row)

    def stop(self) -> None:
        """Say that five errors in a row stopped the pass, and which calls are not booked."""
        first = next(iter(self.failing.values()))
        self.add({"stopped": self.reached, "not_booked": list(self.failing), "error": first["error"]})

    def final(self, name: str) -> pc.Reply | None:
        """The reply that counts for a statement: its first whole one, or the error it was booked with."""
        return _reply(self.settled[name]) if name in self.settled else None


class _Stopped(Exception):
    """The pass stopped while a call waited to be sent once more: what is left of it is for the next start."""


def again(row: Mapping) -> bool:
    """Whether the retry rule sends the request of this line once more."""
    return row["error"] in ("rate_limited", "busy", "connection") and row["number"] <= pc.load()["retry"]["at_most"]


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
    sleep: Callable[[float], object] = time.sleep,
) -> Pass:
    """Ask what has no reply yet, ``WORKERS`` at a time, and read the pass."""
    for p in prepared:
        for row in ledger.replies.get(p.case.id, ()):
            if row["request_sha256"] != p.sha256:
                raise SystemExit(f"{p.case.id}: the ledger holds a reply to another request")
    if ledger.reached:  # the process ended before it could say so
        ledger.stop()
    todo = [p for p in prepared if p.kind != "none" and p.case.id not in ledger.settled and p.case.id not in ledger.failing]

    def one(p: pc.Prepared) -> None:
        if ledger.reached or not may_go_on():
            return
        about = {"id": p.case.id, "request_sha256": p.sha256}

        def keep(reply: pc.Reply) -> None:
            ledger.add({**about, **asdict(reply)})

        def pause(seconds: float) -> None:
            sleep(seconds)
            if ledger.reached:
                raise _Stopped

        with contextlib.suppress(_Stopped):
            if earlier := ledger.replies.get(p.case.id):  # the pass ended between two requests of one call
                _go_on(p, earlier[-1]["number"], key, client, keep, pause)
            else:
                pc.ask(p, key, client, keep=keep, sleep=pause)

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        list(pool.map(one, todo))
    if ledger.reached:
        ledger.stop()
        return result(prepared, asked, ledger, stopped=True)
    if ledger.failing and all(p.case.id in ledger.settled or p.case.id in ledger.failing for p in todo):
        ledger.add({"closed": now()})
    return result(prepared, asked, ledger)


def _go_on(  # noqa: PLR0913 - what is left of one call
    p: pc.Prepared, sent: int, key: str, client: httpx.Client, keep: Callable[[pc.Reply], None], sleep: Callable[[float], object]
) -> None:
    """The requests the retry rule still allows after ``sent`` of them, with its waits."""
    for number, seconds in enumerate(pc.load()["retry"]["wait_s"][sent - 1 :], start=sent + 1):
        sleep(seconds)
        reply, repeat = pc._once(p.body, key, client, number, pc.judge().timeout_s)
        keep(reply)
        if not repeat:
            return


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
