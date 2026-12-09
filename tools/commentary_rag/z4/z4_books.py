"""Z4's own books: every generator call of the A/B/C comparison is reserved before it is sent
and settled after it, against a pot of its own (SPEZIFIKATIONEN Z4, "Bücher mit Reservierung vor
jedem bezahlten Aufruf (ADR-028-Muster, eigener Topf)").

The pattern is ADR-026's and ADR-028's, reduced to what Z4 needs: one append-only ledger,
``z4-ledger.jsonl`` (the judges' calls: ``z5-judge-ledger.jsonl``, or one ledger per provider,
``z5-judge-ledger-<provider>.jsonl``, whose pot is that provider's cap), beside the Phase 2, 3
and 4 ledgers in ``results/`` and under the same exclusive folder lock
(``generation._ledger_lock``), so a Z4 run never interleaves with another booking. Amounts are
integer micro-dollars, exact.

* The pot is configurable and pinned: the first line of a ledger (written together with its
  first reservation) holds its limit; a later session with another limit is refused
  (``limit_changed``) until ``amend_limit`` records a new limit with who decided it and why. The
  default pot is USD 0, which admits a free local call (reserved and settled at 0, so its answer
  still has a booking ID) and refuses every paid one before anything is sent.
* A cell (one question under one variant, repetition and generator) is admitted only when its
  worst case, plus whatever the caller holds back for the cells still to run (``rest_micro``),
  fits beside everything committed: settled calls at their cost, open reservations at their
  ceiling. A cell already in the ledger, finished or not, is refused (``already_booked``):
  nothing is sent twice.
* Each call is reserved under its call ID before it is sent; afterwards it is settled at the
  cost of its usage, or at its whole reservation when nothing can be priced (a call whose sending
  is unknown is kept as exposure), or released when it was never sent. A cost above the
  reservation is recorded in full and flagged.
* The ledger is read strictly: a cut or emptied file, an unknown event, a settlement without its
  reservation, a second closing event or a malformed amount is damage, and the books are
  refused as they are (``BooksDamaged``), never repaired.

Left out on purpose, compared with Phase 4's books (ADR-028): the recovery of an interrupted
cell from its saved request and response, the time-budget pin and the frozen case list. A call
interrupted on the wire stays open at its reservation and its cell is never sent again.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import generation

BOOKS = Path(__file__).resolve().parents[1] / "results"
LEDGER = "z4-ledger.jsonl"
JUDGE_LEDGER = "z5-judge-ledger.jsonl"
PROVIDER = re.compile(r"[a-z][a-z0-9]*")  # a provider's name, as its key names it
DEFAULT_LIMIT_USD = Decimal("0")
EVENTS = ("pin", "amend", "reserve", "settle", "release")
BASES = ("usage", "reservation")
MICRO = Decimal(1_000_000)


class BooksRefused(Exception):
    """The books refuse a session, a cell or a call; ``code`` names the reason."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class BooksDamaged(BooksRefused):
    """The ledger cannot be read as books: refused as it is, never repaired."""


def micro(value) -> int:
    """USD (a Decimal, an int or a decimal string; never a float) as exact micro-dollars."""

    if isinstance(value, (bool, float)):
        raise ValueError("give an amount as a Decimal, an int or a decimal string")
    try:
        amount = Decimal(value) if not isinstance(value, Decimal) else value
    except InvalidOperation as error:
        raise ValueError(f"not an amount: {value!r}") from error
    scaled = amount * MICRO
    if not amount.is_finite() or amount < 0 or scaled != scaled.to_integral_value():
        raise ValueError(
            "an amount is a finite, non-negative number of whole micro-dollars"
        )
    return int(scaled)


def usd(micro_usd: int) -> Decimal:
    """Micro-dollars as a USD Decimal, for reports."""

    return Decimal(micro_usd) / MICRO


def judge_ledger(provider: str) -> str:
    """The judges' ledger of one provider: its pot is that provider's cap, so every judge it
    bills books against the same cap, and no other provider's judge does."""

    if not isinstance(provider, str) or not PROVIDER.fullmatch(provider):
        raise ValueError(f"not a provider's name: {provider!r}")
    return f"z5-judge-ledger-{provider}.jsonl"


class Books:
    """One ledger in the books folder with the pot a caller expects it to hold."""

    def __init__(
        self,
        name: str = LEDGER,
        *,
        limit_usd=DEFAULT_LIMIT_USD,
        folder: Path | None = None,
    ) -> None:
        provider = name.removeprefix("z5-judge-ledger-").removesuffix(".jsonl")
        if name not in (LEDGER, JUDGE_LEDGER) and not (
            PROVIDER.fullmatch(provider) and name == judge_ledger(provider)
        ):
            raise ValueError(
                f"the books are {LEDGER}, {JUDGE_LEDGER} or a provider's {judge_ledger('x')}"
            )
        self.name = name
        self.folder = Path(folder) if folder is not None else BOOKS
        self.limit_micro = micro(limit_usd)

    @property
    def path(self) -> Path:
        """The ledger file."""
        return self.folder / self.name

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Hold the folder lock and the books as read; refused when locked, damaged or when the
        pinned pot differs from the one expected."""

        with generation._ledger_lock(self.path) as held:
            if not held:
                raise BooksRefused("locked")
            events = read(self.path)
            pinned = _limit(events)
            if pinned is not None and pinned != self.limit_micro:
                raise BooksRefused("limit_changed")
            yield Session(self, events)


class Session:
    """The books as one locked session sees them; every write goes through here."""

    def __init__(self, books: Books, events: list[dict]) -> None:
        self._books = books
        self._events = events

    def limit(self) -> int:
        """The pot in micro-dollars: the pinned or amended limit, or the expected one."""
        pinned = _limit(self._events)
        return self._books.limit_micro if pinned is None else pinned

    def committed(self) -> int:
        """Settled calls at their cost plus open reservations at their ceiling."""
        return _committed(self._events)

    def booked(self, cell: str) -> bool:
        """Whether the cell has any reservation, finished or not."""
        return any(e["event"] == "reserve" and e["cell"] == cell for e in self._events)

    def admit(self, cell: str, *, worst_micro: int, rest_micro: int = 0) -> None:
        """Refuse a booked cell or one whose worst case, with the rest held back, does not fit."""
        if self.booked(cell):
            raise BooksRefused("already_booked")
        if self.committed() + worst_micro + rest_micro > self.limit():
            raise BooksRefused("admission_budget")

    def reserve(  # noqa: PLR0913
        self,
        call_id: str,
        cell: str,
        *,
        reserved_micro: int,
        request_sha256: str,
        question_sha256: str,
        run_id: str,
    ) -> None:
        """Book one call before it is sent; the first reservation also pins the pot."""
        if any(
            e["event"] == "reserve" and e["call_id"] == call_id for e in self._events
        ):
            raise BooksRefused("call_id_taken")
        if self.committed() + reserved_micro > self.limit():
            raise BooksRefused("budget")
        lines = (
            []
            if self._events
            else [
                {
                    "event": "pin",
                    "ledger": self._books.name,
                    "limit_micro_usd": self._books.limit_micro,
                    "at": generation._now(),
                }
            ]
        )
        lines.append(
            {
                "event": "reserve",
                "call_id": call_id,
                "cell": cell,
                "run_id": run_id,
                "question_sha256": question_sha256,
                "request_sha256": request_sha256,
                "reserved_micro_usd": reserved_micro,
                "at": generation._now(),
            }
        )
        self._write(lines)

    def settle(
        self, call_id: str, *, cost_micro: int | None, basis: str, usage: dict | None
    ) -> int:
        """Close a sent call at its usage's cost, or at its whole reservation when nothing can
        be priced (``basis`` "reservation", ``cost_micro`` ignored); return the cost booked."""
        reserved = self._open(call_id)
        if basis not in BASES:
            raise ValueError(f"basis is one of {', '.join(BASES)}")
        cost = reserved if basis == "reservation" else cost_micro
        if not _amount(cost):
            raise ValueError(
                "a settlement needs a non-negative whole number of micro-dollars"
            )
        self._write(
            [
                {
                    "event": "settle",
                    "call_id": call_id,
                    "cost_micro_usd": cost,
                    "basis": basis,
                    "usage": usage,
                    "over_reservation": cost > reserved,
                    "at": generation._now(),
                }
            ]
        )
        return cost

    def release(self, call_id: str) -> None:
        """Close a reservation whose call was never sent."""
        self._open(call_id)
        self._write([{"event": "release", "call_id": call_id, "at": generation._now()}])

    def _open(self, call_id: str) -> int:
        open_calls = _open_reservations(self._events)
        if call_id not in open_calls:
            raise BooksRefused("not_reserved")
        return open_calls[call_id]

    def _write(self, lines: list[dict]) -> None:
        self._books.folder.mkdir(parents=True, exist_ok=True)
        with self._books.path.open("a", encoding="utf-8") as handle:
            handle.write(
                "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)
            )
        self._events.extend(lines)


def amend_limit(
    books: Books, limit_usd, *, decided_by: str, reason: str, now: str
) -> None:
    """Record a new pot for existing books, with who decided it and why (never below what is
    committed). The next session must expect the new limit."""

    new = micro(limit_usd)
    if not (
        isinstance(decided_by, str)
        and decided_by.strip()
        and isinstance(reason, str)
        and reason.strip()
    ):
        raise ValueError("an amendment names who decided it and why")
    with books.session() as session:
        if not session._events:
            raise BooksRefused("no_books")  # a new ledger pins its own limit
        if new < session.committed():
            raise BooksRefused("limit_below_committed")
        session._write(
            [
                {
                    "event": "amend",
                    "limit_micro_usd": new,
                    "decided_by": decided_by,
                    "reason": reason,
                    "at": now,
                }
            ]
        )


def held_limit(books: Books) -> int | None:
    """The limit the ledger holds, pinned or last amended, in micro-dollars; None for new
    books. Read strictly, as a session reads it."""

    return _limit(read(books.path))


def read(path: Path) -> list[dict]:
    """The ledger's events, checked; a missing ledger is new books (no events)."""

    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    if not text or not text.endswith("\n"):
        raise BooksDamaged("cut_or_empty")
    events = []
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError as error:
            raise BooksDamaged("not_json") from error
        if not isinstance(event, dict) or event.get("event") not in EVENTS:
            raise BooksDamaged("unknown_event")
        events.append(event)
    _check(events)
    return events


def _check(events: list[dict]) -> None:
    first = events[0]
    if first["event"] != "pin" or not _amount(first.get("limit_micro_usd")):
        raise BooksDamaged("no_pin")
    reserved: dict[str, int] = {}
    closed: set[str] = set()
    for event in events[1:]:
        kind = event["event"]
        call = event.get("call_id")
        if kind == "pin":
            raise BooksDamaged("second_pin")
        if kind == "amend":
            if not _amount(event.get("limit_micro_usd")) or not event.get("decided_by"):
                raise BooksDamaged("bad_amend")
        elif kind == "reserve":
            if (
                not isinstance(call, str)
                or call in reserved
                or not isinstance(event.get("cell"), str)
                or not _amount(event.get("reserved_micro_usd"))
            ):
                raise BooksDamaged("bad_reserve")
            reserved[call] = event["reserved_micro_usd"]
        elif call not in reserved or call in closed:
            raise BooksDamaged("unmatched_close")
        elif kind == "settle":
            cost = event.get("cost_micro_usd")
            basis = event.get("basis")
            if (
                not _amount(cost)
                or basis not in BASES
                or (basis == "reservation" and cost != reserved[call])
                or event.get("over_reservation") is not (cost > reserved[call])
            ):
                raise BooksDamaged("bad_settle")
            closed.add(call)
        else:  # release
            closed.add(call)


def _amount(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _limit(events: list[dict]) -> int | None:
    limit = None
    for event in events:
        if event["event"] in ("pin", "amend"):
            limit = event["limit_micro_usd"]
    return limit


def _open_reservations(events: list[dict]) -> dict[str, int]:
    closed = {e["call_id"] for e in events if e["event"] in ("settle", "release")}
    return {
        e["call_id"]: e["reserved_micro_usd"]
        for e in events
        if e["event"] == "reserve" and e["call_id"] not in closed
    }


def _committed(events: list[dict]) -> int:
    settled = sum(e["cost_micro_usd"] for e in events if e["event"] == "settle")
    return settled + sum(_open_reservations(events).values())
