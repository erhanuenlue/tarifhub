"""Offline tests of Z4's own books (``z4_books``): a pinned pot, admission by worst case,
reservation before a call, settlement after it, and strict reading.

Every ledger lives in a temporary folder; amounts are integer micro-dollars, worked out by hand.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_books as zb

HERE = Path(__file__).resolve().parent
CELL = "abc/Q1/A/r1/toy-model"


def _books(tmp_path: Path, limit: str = "0") -> zb.Books:
    return zb.Books(limit_usd=Decimal(limit), folder=tmp_path)


def _lines(books: zb.Books) -> list[dict]:
    return [
        json.loads(line) for line in books.path.read_text(encoding="utf-8").splitlines()
    ]


def _book_and_settle(books: zb.Books, cell: str, reserved: int, cost: int) -> None:
    with books.session() as s:
        s.admit(cell, worst_micro=reserved)
        s.reserve(
            f"{cell}/call1",
            cell,
            reserved_micro=reserved,
            request_sha256="r" * 64,
            question_sha256="q" * 64,
            run_id="run-1",
        )
        s.settle(
            f"{cell}/call1",
            cost_micro=cost,
            basis="usage",
            usage={"input_tokens": 10, "output_tokens": 5},
        )


def test_the_committed_ledger_sits_beside_the_other_books() -> None:
    assert zb.BOOKS == HERE.parent / "results"
    assert zb.Books().path == HERE.parent / "results" / "z4-ledger.jsonl"
    assert zb.Books(zb.JUDGE_LEDGER).path.name == "z5-judge-ledger.jsonl"
    assert zb.Books().limit_micro == 0  # the default pot refuses every paid call


def test_the_pin_is_written_with_the_first_reservation(tmp_path: Path) -> None:
    books = _books(tmp_path, "5")
    with books.session() as s:
        s.admit(CELL, worst_micro=0)
    assert not books.path.exists()  # an admission alone writes nothing
    _book_and_settle(books, CELL, reserved=300, cost=120)
    pin, reserve, settle = _lines(books)
    assert pin["event"] == "pin" and pin["limit_micro_usd"] == 5_000_000
    assert reserve["event"] == "reserve" and reserve["reserved_micro_usd"] == 300
    assert reserve["cell"] == CELL and reserve["run_id"] == "run-1"
    assert settle == {
        **settle,
        "event": "settle",
        "cost_micro_usd": 120,
        "basis": "usage",
        "over_reservation": False,
    }
    with books.session() as s:
        assert s.committed() == 120


def test_the_default_pot_admits_free_calls_and_refuses_any_paid_worst_case(
    tmp_path: Path,
) -> None:
    books = _books(tmp_path)  # USD 0
    with books.session() as s:
        s.admit(CELL, worst_micro=0)
        with pytest.raises(zb.BooksRefused) as refused:
            s.admit("other/Q2/A/r1/m", worst_micro=1)
    assert refused.value.code == "admission_budget"


def test_the_admission_boundary_is_exact(tmp_path: Path) -> None:
    books = _books(tmp_path, "5")
    _book_and_settle(books, CELL, reserved=4_000_000, cost=4_000_000)
    with books.session() as s:
        s.admit(
            "c2", worst_micro=600_000, rest_micro=400_000
        )  # 4 + 0.6 + 0.4 = 5: fits
        with pytest.raises(zb.BooksRefused) as refused:
            s.admit("c2", worst_micro=600_001, rest_micro=400_000)
    assert refused.value.code == "admission_budget"


def test_open_reservations_count_at_their_ceiling_and_releases_count_nothing(
    tmp_path: Path,
) -> None:
    books = _books(tmp_path, "1")
    with books.session() as s:
        s.admit("c1", worst_micro=700)
        s.reserve(
            "c1/call1",
            "c1",
            reserved_micro=700,
            request_sha256="r" * 64,
            question_sha256="q" * 64,
            run_id="run-1",
        )
        s.admit("c2", worst_micro=200)
        s.reserve(
            "c2/call1",
            "c2",
            reserved_micro=200,
            request_sha256="r" * 64,
            question_sha256="q" * 64,
            run_id="run-1",
        )
        s.release("c2/call1")
        assert s.committed() == 700  # c1 open at its reservation, c2 released unsent
        with pytest.raises(zb.BooksRefused):
            s.reserve(
                "c3/call1",
                "c3",
                reserved_micro=999_301,
                request_sha256="r" * 64,
                question_sha256="q" * 64,
                run_id="run-1",
            )


def test_a_booked_cell_is_never_admitted_again(tmp_path: Path) -> None:
    books = _books(tmp_path, "1")
    with books.session() as s:
        s.admit("open", worst_micro=10)
        s.reserve(
            "open/call1",
            "open",
            reserved_micro=10,
            request_sha256="r" * 64,
            question_sha256="q" * 64,
            run_id="run-1",
        )
    _book_and_settle(books, "done", reserved=10, cost=3)
    with books.session() as s:
        for cell in ("open", "done"):
            with pytest.raises(zb.BooksRefused) as refused:
                s.admit(cell, worst_micro=0)
            assert refused.value.code == "already_booked"


def test_a_cost_above_its_reservation_is_recorded_in_full(tmp_path: Path) -> None:
    books = _books(tmp_path, "1")
    _book_and_settle(books, CELL, reserved=100, cost=150)
    assert _lines(books)[-1]["over_reservation"] is True
    with books.session() as s:
        assert s.committed() == 150


def test_another_pot_is_refused_until_it_is_amended(tmp_path: Path) -> None:
    _book_and_settle(_books(tmp_path), CELL, reserved=0, cost=0)  # pinned at USD 0
    with pytest.raises(zb.BooksRefused) as refused, _books(tmp_path, "5").session():
        pass
    assert refused.value.code == "limit_changed"
    zb.amend_limit(
        _books(tmp_path),
        Decimal("5"),
        decided_by="Erhan",
        reason="Z4 Claude run",
        now="2026-12-10T09:00:00Z",
    )
    with _books(tmp_path, "5").session() as s:
        assert s.limit() == 5_000_000
    _book_and_settle(_books(tmp_path, "5"), "c2", reserved=2_000_000, cost=2_000_000)
    with pytest.raises(zb.BooksRefused) as below:
        zb.amend_limit(
            _books(tmp_path, "5"),
            Decimal("1"),
            decided_by="Erhan",
            reason="lower",
            now="2026-12-10T09:00:00Z",
        )
    assert below.value.code == "limit_below_committed"


@pytest.mark.parametrize(
    "damage",
    [
        "not json",
        json.dumps({"event": "reserve", "call_id": "c/call1"}),  # no pin first
        "PIN\n"
        + json.dumps(
            {
                "event": "settle",
                "call_id": "x/call1",
                "cost_micro_usd": 1,
                "basis": "usage",
                "usage": {},
                "over_reservation": False,
            }
        ),
        "PIN\n" + json.dumps({"event": "teleport"}),
        "PIN\nRESERVE\n"
        + json.dumps({"event": "release", "call_id": "c/call1"})
        + "\n"
        + json.dumps({"event": "release", "call_id": "c/call1"}),
        "PIN\nRESERVE\n"
        + json.dumps(
            {
                "event": "settle",
                "call_id": "c/call1",
                "cost_micro_usd": 5,
                "basis": "reservation",
                "usage": None,
                "over_reservation": False,
            }
        ),
        "PIN\nRESERVE\nRESERVE",
        "PIN\n"
        + json.dumps(
            {
                "event": "amend",
                "limit_micro_usd": True,
                "decided_by": "E",
                "reason": "r",
                "at": "t",
            }
        ),
    ],
)
def test_damaged_books_are_refused_as_they_are(tmp_path: Path, damage: str) -> None:
    pin = json.dumps(
        {"event": "pin", "ledger": zb.LEDGER, "limit_micro_usd": 0, "at": "t"}
    )
    reserve = json.dumps(
        {
            "event": "reserve",
            "call_id": "c/call1",
            "cell": "c",
            "run_id": "r",
            "question_sha256": "q",
            "request_sha256": "r",
            "reserved_micro_usd": 10,
            "at": "t",
        }
    )
    books = _books(tmp_path)
    text = damage.replace("PIN", pin).replace("RESERVE", reserve) + "\n"
    books.path.write_text(text, encoding="utf-8")
    with pytest.raises(zb.BooksDamaged), books.session():
        pass
    assert (
        books.path.read_text(encoding="utf-8") == text
    )  # refused as they are, not repaired


def test_a_second_session_is_refused_while_one_holds_the_lock(tmp_path: Path) -> None:
    books = _books(tmp_path)
    with books.session():
        with pytest.raises(zb.BooksRefused) as refused, _books(tmp_path).session():
            pass
    assert refused.value.code == "locked"


def test_amounts_convert_exactly_and_refuse_fractions_of_a_micro_dollar() -> None:
    assert zb.micro(Decimal("0.000001")) == 1
    assert zb.micro("200") == 200_000_000
    assert zb.usd(1_234_567) == Decimal("1.234567")
    with pytest.raises(ValueError):
        zb.micro(Decimal("0.0000001"))
    with pytest.raises(ValueError):
        zb.micro(Decimal("-1"))
