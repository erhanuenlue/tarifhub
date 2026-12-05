"""Offline regressions of what the holdout trusts before a document is opened (issue #103, Round 7).

The lock decides from committed, pinned metadata alone, and what it cannot read it withholds:

* a title's dates: once its effective dates, its decision date, its publication in the official
  compilation and the annex it comments are read, nothing of a date may be left in it, no digit
  and no month in any form (``ab 01 / 01 / 27``); a title with such a rest is undecidable;
* the pinned graph: a pinned document effective on a locked date is protected, and each of its
  dates is locked, until neither changes (a commentary effective in February and March beside the
  test edition's commentary effective in January and February locks March too), before the lock
  binds any manifest;
* a pinned intake record: it admits its commentary only when its own title states exactly the
  dates it records, and every date it records is a calendar date; a record whose title states
  another date (or none it can read, or none at all) admits nothing, whatever a manifest's entry
  declares or omits.

Every document here is synthetic, the synthetic split of test_holdout is in force, and each
refusal is checked through the product's own paths (the original-file route, the brief, the
agent run, provisioning) with the watch of test_holdout and a permitted control seen opened.

    UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run \\
        --project services/ingestion --frozen --extra ai --extra dev --extra trace \\
        python -m pytest tools/commentary_rag/test_holdout_trust.py -q
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_provision
import holdout
from test_corpus import make_pdf
from test_holdout import (
    ALIAS,
    HELD,
    JAN,
    JUL,
    LOCKED,
    SEALED,
    SENTINEL,
    UNRELATED,
    ask,
    opened,
    outcome,
    pin_documents,
    placeholder,
    use_split,
)
import test_holdout
from test_holdout_intake import (
    AS_2026,
    JULY_LINE,
    MARK,
    STATES_2027,
    TITLE_START,
    as_july_commentary,
    pages,
    texts,
    verify,
    watch,
    written,
)

# the shared fixtures (pytest finds them by these names)
fresh, mixed = test_holdout.fresh, test_holdout.mixed

APR = "2026-04-01"  # a synthetic date between January and July


# --------------------------------------------------------------------------- #
# 1. Nothing of a date is left in a title once its dates are read
# --------------------------------------------------------------------------- #

# a second date in a form the parser does not read: each leaves digits (or a month) behind
UNREAD_FORMS = [
    pytest.param("ab 01 / 01 / 27", id="spaced-slashes"),
    pytest.param("ab 1 . 1 . 27", id="spaced-periods"),
    pytest.param("ab 01-01-27", id="hyphens"),
    pytest.param("ab 01_01_27", id="underscores"),
    pytest.param("ab 1 1 27", id="spaces"),
    pytest.param("ab 1/1", id="day-and-month"),
    pytest.param("ab zweitausendsiebenundzwanzig", id="a-spelled-year"),
]


@pytest.mark.parametrize("rest", UNREAD_FORMS)
def test_a_title_whose_rest_still_names_a_date_is_undecidable(rest):
    title = f"{TITLE_START} 9. Juni 2026 per 1. Juli 2026 und {rest} {AS_2026}"
    assert holdout.effective_dates(title) is None
    # as Codex read it, without the decision date or a publication
    assert holdout.effective_dates(f"Kommentar per 1. Juli 2026 und {rest}") is None


@pytest.mark.parametrize(
    ("title", "dates"),
    [
        # the annex a commentary comments is no date
        pytest.param(
            f"{TITLE_START} 9. Juni 2026 per 1. Juli 2026 {AS_2026}", (JUL,), id="annex"
        ),
        pytest.param(
            "Kommentar zu Anhang 3 KLV per 1. Januar 2026",
            ("2026-01-01",),
            id="annex-nominative",
        ),
        pytest.param("Kommentar zu den Änderungen der AL", (), id="no-date"),
    ],
)
def test_what_a_title_names_besides_its_dates_is_still_read(title, dates):
    assert holdout.effective_dates(title) == dates


def test_an_annex_number_does_not_hide_a_date():
    # only "Anhang <one digit>" is read as the annex; a longer number is left, and refuses
    assert holdout.effective_dates("Kommentar zu Anhang 27 per 1. Juli 2026") is None


@pytest.mark.parametrize("rest", UNREAD_FORMS[:3])
def test_a_commentary_whose_title_names_an_unread_date_is_never_opened(
    mixed, monkeypatch, rest
):
    # the record states July only, as the title's readable dates do; only the rest names 2027
    entry = written(
        mixed,
        "unlesbar",
        "commentary_pdf",
        make_pdf(pages(STATES_2027, MARK, "unlesbar")),
    )
    entry["title"] = f"{TITLE_START} 9. Juni 2026 per 1. Juli 2026 und {rest} {AS_2026}"
    as_july_commentary(mixed, entry)
    verify(monkeypatch, mixed, [(entry["sha256"], (JUL,))])
    watch(monkeypatch, mixed, {"unlesbar": "dated"})
    done = analyst_provision.originals(mixed.manifest, offline=True)
    (action,) = [o["action"] for o in done if o["sha256"] == entry["sha256"]]
    answers = [
        mixed.api.get(f"/api/v1/sources/{entry['sha256']}"),
        ask(mixed, "brief", JAN, JUL),
        ask(mixed, "agent", JAN, JUL),
    ]
    assert opened("dated") == [], "a product path opened the commentary"
    assert action == "locked"
    assert [outcome(a) for a in answers] == [LOCKED] * 3
    assert SENTINEL not in texts(*answers)


def test_a_commentary_whose_title_reads_whole_is_still_opened(mixed, monkeypatch):
    # control: the same commentary with a title the parser reads whole, recorded as it states
    entry = written(
        mixed,
        "lesbar",
        "commentary_pdf",
        make_pdf(pages(JULY_LINE, None, "lesbar")),
    )
    entry["title"] = f"{TITLE_START} 9. Juni 2026 per 1. Juli 2026 {AS_2026}"
    as_july_commentary(mixed, entry)
    verify(monkeypatch, mixed, [(entry["sha256"], (JUL,))])
    watch(monkeypatch, mixed, {"lesbar": "permitted"})
    answer = mixed.api.get(f"/api/v1/sources/{entry['sha256']}")
    assert answer.status_code == 200, answer.text
    assert opened("permitted"), "the route never opened it: the watch would be blind"


# --------------------------------------------------------------------------- #
# 2. The pinned graph closes to a fixed point before any manifest is bound
# --------------------------------------------------------------------------- #

FIRST = hashlib.sha256(
    b"the test edition's commentary, also effective on the alias"
).hexdigest()
SECOND = hashlib.sha256(
    b"a commentary effective on the alias and on a later date"
).hexdigest()
THIRD = hashlib.sha256(
    b"a commentary effective on that later date and on another"
).hexdigest()


@pytest.mark.parametrize("order", ["as-linked", "reversed"])
def test_the_pinned_graph_is_closed_whatever_the_order_it_is_listed_in(
    tmp_path, monkeypatch, order
):
    use_split(monkeypatch, tmp_path, HELD)
    listed = [
        (placeholder(HELD), (HELD,)),
        (FIRST, (HELD, ALIAS)),
        (SECOND, (ALIAS, UNRELATED)),
        (THIRD, (UNRELATED, APR)),
    ]
    pin_documents(
        monkeypatch, tmp_path, listed if order == "as-linked" else listed[::-1]
    )
    lock = holdout.lock()
    assert [lock.reason(day) for day in (HELD, ALIAS, UNRELATED, APR)] == ["test"] * 4
    assert all(lock.protects(sha) for sha in (FIRST, SECOND, THIRD))
    assert (
        lock.reason(JAN) is None and lock.reason(JUL) is None
    )  # dates the graph never reaches


def test_a_pinned_document_effective_in_the_sealed_slot_locks_its_other_dates(
    tmp_path, monkeypatch
):
    use_split(monkeypatch, tmp_path, HELD)
    pin_documents(
        monkeypatch,
        tmp_path,
        [(placeholder(HELD), (HELD,)), (SECOND, (UNRELATED, SEALED))],
    )
    lock = holdout.lock()
    assert lock.reason(UNRELATED) == "test" and lock.protects(SECOND)


def test_a_pinned_graph_that_reaches_no_locked_date_locks_nothing_more(
    tmp_path, monkeypatch
):
    # control: documents linked to each other but to no locked date stay permitted
    use_split(monkeypatch, tmp_path, HELD)
    pin_documents(
        monkeypatch,
        tmp_path,
        [
            (placeholder(HELD), (HELD,)),
            (SECOND, (ALIAS, UNRELATED)),
            (THIRD, (UNRELATED, APR)),
        ],
    )
    lock = holdout.lock()
    assert [lock.reason(day) for day in (ALIAS, UNRELATED, APR)] == [None] * 3
    assert not lock.protects(SECOND) and not lock.protects(THIRD)


def linked_to_july(setup: SimpleNamespace, monkeypatch, *, linked: bool) -> dict:
    """The test edition's pinned commentary also effective in April, and (``linked``) a second
    pinned commentary effective in April and July that no manifest lists: only the pinned graph
    links July to the test edition. July's own commentary is watched ``control``. Returns July's
    commentary entry."""
    listed = [(placeholder(HELD), (HELD,)), (FIRST, (HELD, APR))]
    if linked:
        listed.append((SECOND, (APR, JUL)))
    pin_documents(monkeypatch, setup.split.parent, listed)
    return setup.documents[(JUL, "commentary_pdf")]


def test_a_date_the_pinned_graph_links_to_a_test_edition_is_locked_on_every_path(
    mixed, monkeypatch
):
    july = linked_to_july(mixed, monkeypatch, linked=True)
    done = analyst_provision.originals(mixed.manifest, offline=True)
    actions = {o["sha256"]: o["action"] for o in done}
    answers = [
        mixed.api.get(f"/api/v1/sources/{july['sha256']}"),
        ask(mixed, "brief", JAN, JUL),
        ask(mixed, "agent", JAN, JUL),
    ]
    assert opened("control") == [], "a product path opened July's commentary"
    assert actions[july["sha256"]] == "locked"
    assert [outcome(a) for a in answers] == [LOCKED] * 3
    assert (mixed.loads, mixed.providers, mixed.model.requests) == ([], [], [])


def test_without_the_link_july_stays_permitted(mixed, monkeypatch):
    # control: the same graph without the second commentary
    july = linked_to_july(mixed, monkeypatch, linked=False)
    answer = mixed.api.get(f"/api/v1/sources/{july['sha256']}")
    assert answer.status_code == 200, answer.text
    assert opened("control"), "the route never opened it: the watch would be blind"


# --------------------------------------------------------------------------- #
# 3. A pinned intake record admits only what its own title states
# --------------------------------------------------------------------------- #

RECORD_TITLES = {
    # the title states July and the sealed slot; the record lists July only
    "states-another-date": (
        f"{TITLE_START} 9. Juni 2026 per 1. Juli 2026 und per 1. Januar 2027 {AS_2026}"
    ),
    "unreadable": f"{TITLE_START} 9. Juni 2026 per 1. Juli 2026 und per 1.1.27 {AS_2026}",
    "states-no-date": "Synthetischer Kommentar ohne Datum",
    "no-title": None,
}
RECORDS = [pytest.param(name, id=name) for name in RECORD_TITLES]
AGREES = f"{TITLE_START} 9. Juni 2026 per 1. Juli 2026 {AS_2026}"


def recorded_as_july(setup: SimpleNamespace, monkeypatch, record: str) -> dict:
    """July's commentary replaced by one whose pages state July and the sealed slot; its entry
    declares no title, and its pinned intake record lists July only under the title
    RECORD_TITLES[record] (``agrees``: a title stating July, over a commentary of July alone).
    Watched ``dated`` (``permitted`` for ``agrees``). Returns its entry."""
    agrees = record == "agrees"
    line, mark = (JULY_LINE, None) if agrees else (STATES_2027, MARK)
    entry = written(setup, "eintrag", "commentary_pdf", make_pdf(pages(line, mark, "eintrag")))
    entry.pop("title", None)  # the entry's title is optional: here the record alone decides
    as_july_commentary(setup, entry)
    title = AGREES if agrees else RECORD_TITLES[record]
    verify(monkeypatch, setup, [(entry["sha256"], (JUL,))], titles={entry["sha256"]: title})
    watch(monkeypatch, setup, {"eintrag": "permitted" if agrees else "dated"})
    return entry


@pytest.mark.parametrize("record", RECORDS)
def test_a_record_that_contradicts_its_own_title_admits_nothing(mixed, monkeypatch, record):
    entry = recorded_as_july(mixed, monkeypatch, record)
    done = analyst_provision.originals(mixed.manifest, offline=True)
    (action,) = [o["action"] for o in done if o["sha256"] == entry["sha256"]]
    answers = [
        mixed.api.get(f"/api/v1/sources/{entry['sha256']}"),
        ask(mixed, "brief", JAN, JUL),
        ask(mixed, "agent", JAN, JUL),
    ]
    assert opened("dated") == [], "a product path opened the commentary"
    assert action == "locked"
    assert [outcome(a) for a in answers] == [LOCKED] * 3
    assert SENTINEL not in texts(*answers)
    assert (mixed.loads, mixed.providers, mixed.model.requests) == ([], [], [])
    assert holdout.lock().effective(entry["sha256"]) is None


def test_a_record_whose_title_states_its_dates_still_admits_its_commentary(mixed, monkeypatch):
    # control: the same entry without a title, its record's title stating July
    entry = recorded_as_july(mixed, monkeypatch, "agrees")
    assert holdout.lock().effective(entry["sha256"]) == (JUL,)
    answer = mixed.api.get(f"/api/v1/sources/{entry['sha256']}")
    assert answer.status_code == 200, answer.text
    assert opened("permitted"), "the route never opened it: the watch would be blind"


@pytest.mark.parametrize("day", ["2026-02-30", "2026-13-01", "2026-00-10"])
def test_pinned_metadata_with_a_date_that_is_no_calendar_date_is_refused(
    tmp_path, monkeypatch, day
):
    use_split(monkeypatch, tmp_path, HELD)
    pin_documents(monkeypatch, tmp_path, [(placeholder(HELD), (HELD,)), (SECOND, (day,))])
    with pytest.raises(holdout.HoldoutError):
        holdout.lock()
