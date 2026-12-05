"""Offline regressions of the frozen holdout for a commentary that states more than one effective
date (issue #103, item 4). The sealed 2027 slot is locked by date: a commentary listed under a
permitted 2026 date whose title also states a 2027 date belongs to the slot as well, and must be
neither opened, indexed, served nor replayed. The lock takes a commentary's effective dates from
the title its manifest entry declares (trusted intake metadata, read before any document is
opened), keeps every one of them with what the product stores and records, and tells an effective
date from the other dates a title mentions (when the amendment was decided, when the official
compilation published it).

Every commentary here is synthetic and lies in a folder of its own, watched (``dated``) so that an
open of it is seen; the commentaries stating only permitted dates show the watch sees an open. The
real sealed slot is never read: its dates are the synthetic split's (test_holdout.installation).

    UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run \\
        --project services/ingestion --frozen --extra ai --extra dev --extra trace \\
        python -m pytest tools/commentary_rag/test_holdout_dates.py -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import edition_import
import product_index
from test_change_brief import JULY_COMMENTARY, _document, record_intake
from test_corpus import make_pdf
from test_holdout import (
    CITED,
    EARLY,
    JAN,
    JUL,
    LOCKED,
    READERS,
    RECORDED_MARK,
    REFUSED,
    SEALED,
    SENTINEL,
    UNRELATED,
    WATCHED,
    RecordingE5,
    _prefixes,
    arm,
    ask,
    bait,
    child_lines,
    expected,
    import_july,
    opened,
    outcome,
    readers,
    record_run,
    recorded_answer,
    returned_rows,
    serve,
    served,
    stored,
    watch_answers,
    withheld,
)
from test_analyst_import_api import wait_for_job
import test_holdout
import test_passage_index

# the shared fixtures (pytest finds them by these names)
fresh, mixed = test_holdout.fresh, test_holdout.mixed
index_database = test_passage_index.database  # SQLite, and PostgreSQL when configured


DATES_MARK = (
    f"{SENTINEL}DATES"  # in every line of a commentary that is also the sealed slot's
)
OCT = "2026-10-01"  # a second effective date the lock permits
TITLE_START = "Kommentar zu den Änderungen des Anhangs 3 KLV vom"
# The title line after TITLE_START: the decision, then the effective dates, then the official
# compilation (AS) that published the amendment.
BOTH = {
    "permitted-first": (
        "9. Juni 2026 per 1. Juli 2026 und per 1. Januar 2027 (AS 2026 336 vom 24. Juni 2026)"
    ),
    "sealed-first": (
        "9. Juni 2026 per 1. Januar 2027 und per 1. Juli 2026 (AS 2026 336 vom 24. Juni 2026)"
    ),
}
ORDERS = [pytest.param(order, id=order) for order in BOTH]
PERMITTED_TWO = "9. Juni 2026 per 1. Juli 2026 und per 1. Oktober 2026 (AS 2026 336 vom 24. Juni 2026)"
# a 2027 date that is no effective date: the official compilation's
INCIDENTAL = "9. Juni 2026 per 1. Juli 2026 (AS 2027 5 vom 24. Januar 2027)"
ONLY_JULY = JULY_COMMENTARY[0][2]


def commentary(line: str, mark: str | None) -> list[list[str]]:
    """A commentary titled TITLE_START + ``line``: its other pages name the selected positions and
    carry ``mark`` (a test's sentinel), or are July's own (None)."""
    rest = bait(mark, "1. Juli 2026")[1:] if mark else JULY_COMMENTARY[1:]
    return [["Bundesamt für Gesundheit BAG", TITLE_START, line], *rest]


def as_july(
    setup: SimpleNamespace,
    pages: list[list[str]],
    title: str | None = None,
    monkeypatch=None,
) -> dict:
    """Serve the installation's manifest with a commentary of ``pages`` as July's (its manifest
    entry declaring ``title`` when given), in a folder of its own that is watched (``dated``)
    from now on, in this process and in the import's child. Returns its manifest entry."""
    entry = _document(
        setup.root, UNRELATED, "commentary_pdf", "Kommentar.pdf", make_pdf(pages)
    )
    if title is not None:
        entry["title"] = title
    body = json.loads(setup.manifest.read_text(encoding="utf-8"))
    july = next(e for e in body["editions"] if e["effective_date"] == JUL)
    july["documents"] = [
        entry if d["kind"] == "commentary_pdf" else d for d in july["documents"]
    ]
    serve(setup, body)
    watched = {**WATCHED, UNRELATED: "dated"}
    arm(setup.root, watched)
    if monkeypatch is not None:  # the import's child reads its watch from its environment
        monkeypatch.setenv("HOLDOUT_TEST_WATCH", json.dumps(_prefixes(setup.root, watched)))
    return entry


def texts(*answers) -> str:
    return " ".join(a.text for a in answers)


# --------------------------------------------------------------------------- #
# Reading the effective dates of a title (new: holdout.effective_dates)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("line", "dates"),
    [
        pytest.param(BOTH["permitted-first"], (JUL, SEALED), id="permitted-first"),
        pytest.param(BOTH["sealed-first"], (SEALED, JUL), id="sealed-first"),
        pytest.param(PERMITTED_TWO, (JUL, OCT), id="two-permitted"),
        pytest.param(
            "9. Juni 2026 per 1. Juli 2026 und 1. Januar 2027 (AS 2026 336 vom 24. Juni 2026)",
            (JUL, SEALED),
            id="und-without-per",
        ),
        pytest.param(INCIDENTAL, (JUL,), id="a-2027-publication-is-no-effective-date"),
        pytest.param(
            "5. Januar 2027 per 1. Juli 2026 (AS 2026 336 vom 24. Juni 2026)",
            (JUL,),
            id="a-2027-decision-is-no-effective-date",
        ),
        pytest.param(ONLY_JULY, (JUL,), id="one-effective-date"),
        pytest.param("ohne Datum der Gültigkeit", (), id="no-date"),
        # Round 6: a date that is no calendar date leaves the set unknown (None), not empty
        pytest.param("9. Juni 2026 per 31. Juni 2026", None, id="no-calendar-date"),
    ],
)
def test_the_effective_dates_of_a_title_are_every_date_but_the_decision_and_the_publication(
    line, dates
):
    import holdout  # noqa: PLC0415 - the module under test

    assert holdout.effective_dates(f"{TITLE_START} {line}") == dates


# --------------------------------------------------------------------------- #
# A commentary that is also the sealed slot's: locked before it is opened
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("order", ORDERS)
def test_a_brief_over_a_commentary_also_effective_in_the_sealed_slot_opens_nothing(
    mixed, order
):
    entry = as_july(mixed, commentary(BOTH[order], DATES_MARK))
    answers = [
        ask(mixed, "brief", JAN, JUL),
        ask(mixed, "agent", JAN, JUL),
        mixed.api.get(f"/api/v1/sources/{entry['sha256']}"),
    ]
    assert opened("dated") == []
    assert [outcome(a) for a in answers] == [LOCKED] * 3
    assert SENTINEL not in texts(*answers)
    assert (mixed.loads, mixed.providers, mixed.model.requests) == ([], [], [])


@pytest.mark.parametrize("order", ORDERS)
def test_an_import_of_an_edition_listing_a_commentary_also_effective_in_the_sealed_slot_is_refused(
    fresh, monkeypatch, order
):
    as_july(fresh, commentary(BOTH[order], DATES_MARK), monkeypatch=monkeypatch)
    answer = fresh.api.post("/api/v1/imports", json={"edition": JUL})
    if answer.status_code == 202:  # accepted: what the job and its child then opened is shown
        wait_for_job(fresh.api)
    assert (opened("dated"), child_lines(fresh.child_log, "dated")) == ([], [])
    assert outcome(answer) == LOCKED, answer.text
    assert child_lines(fresh.child_log, "installed") == []  # no child process at all
    stored = edition_import.stored_editions(f"sqlite:///{fresh.root / 'al.db'}")
    assert JUL not in stored


@pytest.mark.parametrize("order", ORDERS)
def test_the_product_index_never_holds_a_commentary_also_effective_in_the_sealed_slot(
    fresh,
    monkeypatch,
    index_database,
    order,
):
    entry = as_july(fresh, commentary(BOTH[order], DATES_MARK))
    returned = returned_rows(monkeypatch)
    index = product_index.open_index(index_database, RecordingE5())
    try:
        try:
            built = product_index.ingest(index, fresh.manifest, [EARLY, JAN, JUL])
        except Exception:  # noqa: BLE001 - a refusal is one way to hold none of it
            built = None
        held = (
            {d["document_sha256"] for d in built["coverage"]["documents"]}
            if built
            else set()
        )
        assert opened("dated") == []
        assert entry["sha256"] not in held
        assert [r[:300] for r in returned if DATES_MARK in r] == []
    finally:
        index.close()


@pytest.mark.parametrize("order", ORDERS)
def test_a_manifest_title_stating_the_sealed_slot_locks_its_commentary_whatever_the_pdf_says(
    mixed, order
):
    # the declared title is the trusted one: the PDF, never opened, states July only
    title = f"{TITLE_START} {BOTH[order]}"
    entry = as_july(mixed, commentary(ONLY_JULY, DATES_MARK), title=title)
    answers = [
        ask(mixed, "brief", JAN, JUL),
        mixed.api.get(f"/api/v1/sources/{entry['sha256']}"),
    ]
    assert opened("dated") == []
    assert [outcome(a) for a in answers] == [LOCKED] * 2
    assert SENTINEL not in texts(*answers)


def test_a_pdf_stating_an_effective_date_its_manifest_entry_does_not_is_not_briefed(
    mixed,
):
    # its intake record and its manifest entry state July only (the holdout admits it on them);
    # the document, read for the brief, states 2027 too: refused before anything is shown
    title = f"{TITLE_START} {ONLY_JULY}"
    entry = as_july(mixed, commentary(BOTH["permitted-first"], DATES_MARK), title=title)
    record_intake(entry["sha256"], JUL, title)
    answers = [ask(mixed, "brief", JAN, JUL), ask(mixed, "agent", JAN, JUL)]
    assert [(a.status_code, a.json()["title"]) for a in answers] == [(409, "Brief verweigert")] * 2
    assert SENTINEL not in texts(*answers)
    assert mixed.model.requests == []


def test_a_commentary_without_a_declared_effective_date_is_not_opened(mixed):
    pages = [
        ["Bundesamt für Gesundheit BAG", "Ein Dokument ohne Titel"],
        *commentary(ONLY_JULY, DATES_MARK)[1:],
    ]
    as_july(mixed, pages)
    answers = [ask(mixed, "brief", JAN, JUL), ask(mixed, "agent", JAN, JUL)]
    assert opened("dated") == []
    # Round 6: no intake record states its dates, so July is locked before it is opened (409,
    # the lock's refusal) instead of the request failing on an undated entry (503)
    assert [outcome(a) for a in answers] == [LOCKED] * 2, answers[0].text
    assert "intake record" in answers[0].json()["detail"]
    assert SENTINEL not in texts(*answers)


# --------------------------------------------------------------------------- #
# Stored and recorded output keeps every effective date, and is judged by each
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("order", ORDERS)
def test_a_comparison_whose_source_states_a_sealed_effective_date_is_not_served(
    mixed, order
):
    days = [JUL, SEALED] if order == "permitted-first" else [SEALED, JUL]
    sources = [
        {
            "kind": "full_list_xlsx",
            "edition": JAN,
            "sha256": "a" * 64,
            "dates": {"effective": JAN},
        },
        {
            "kind": "commentary_pdf",
            "edition": JUL,
            "sha256": "e" * 64,
            "dates": {"effective": days[0], "effective_dates": days},
        },
    ]
    key = "f" * 64
    stored(mixed, key, JAN, JUL, sources)
    assert served(readers(mixed, key), key) == REFUSED


@pytest.mark.parametrize("order", ORDERS)
def test_a_recorded_answer_whose_run_read_a_commentary_also_effective_in_the_sealed_slot_is_withheld(
    mixed, capsys, order
):
    days = [JUL, SEALED] if order == "permitted-first" else [SEALED, JUL]
    documents = [
        {
            "edition": JUL,
            "sha256": "e" * 64,
            "dates": {"effective": JUL, "effective_dates": days},
        }
    ]
    record_run(mixed, {"documents": documents}, RECORDED_MARK)
    watch_answers(mixed)
    answer, shown = recorded_answer(mixed, capsys)
    assert withheld(answer, shown) == expected("locked")


# --------------------------------------------------------------------------- #
# Positive controls: permitted dates only
# --------------------------------------------------------------------------- #


def test_a_commentary_with_two_permitted_effective_dates_is_imported_indexed_and_served(
    fresh, monkeypatch
):
    entry = as_july(fresh, commentary(PERMITTED_TWO, None), monkeypatch=monkeypatch)
    key = import_july(fresh)
    assert child_lines(fresh.child_log, "dated"), "the child's watch saw no open: it is blind"
    assert opened("dated"), (
        "the commentary was never seen opened: the watch would be blind"
    )
    answers = readers(fresh, key)
    assert {name: answers[name].status_code for name in READERS} == dict.fromkeys(
        READERS, 200
    )
    (listed,) = answers["list"].json()
    (dates,) = [
        s["dates"]
        for s in listed["summary"]["sources"]
        if s["sha256"] == entry["sha256"]
    ]
    assert (dates["effective"], dates.get("effective_dates")) == (JUL, [JUL, OCT])
    documents = fresh.api.get("/api/v1/imports/latest").json()
    assert documents["status"] == "done"


def test_a_commentary_with_two_permitted_effective_dates_is_indexed_with_both(
    fresh,
    index_database,
):
    entry = as_july(fresh, commentary(PERMITTED_TWO, None))
    index = product_index.open_index(index_database, RecordingE5())
    seen: dict[str, tuple[str, ...]] = {}

    def judged(sha256: str, edition: str, dates) -> bool:
        """The dates the index hands the lock for each document it holds (all permitted here)."""
        seen[sha256] = (edition, *dates)
        return True

    try:
        built = product_index.ingest(index, fresh.manifest, [EARLY, JAN, JUL])
        index.passages(built["report"]["revision"], permitted=judged)
        assert seen[entry["sha256"]] == (JUL, JUL, OCT)
        assert opened("dated")
    finally:
        index.close()


def test_a_recorded_answer_whose_run_read_a_commentary_with_two_permitted_dates_is_replayed(
    mixed, capsys
):
    documents = [
        {
            "edition": JUL,
            "sha256": "e" * 64,
            "dates": {"effective": JUL, "effective_dates": [JUL, OCT]},
            "title_dates": "read",
        }
    ]
    record_intake("e" * 64, JUL, f"{TITLE_START} {PERMITTED_TWO}")  # its intake: July, October
    claim = "Die Auftragstaxe sinkt von 21.6 TP auf 16.6 TP."
    record_run(mixed, {"documents": documents}, claim)
    watch_answers(mixed)
    answer, shown = recorded_answer(mixed, capsys)
    assert (answer["provenance"], answer["text_verified"]) == ("permitted", True)
    assert claim in shown and CITED in shown


def test_a_title_naming_2027_only_as_its_publication_is_served(mixed):
    as_july(mixed, commentary(INCIDENTAL, None))
    answer = ask(mixed, "brief", JAN, JUL)
    assert answer.status_code == 200, answer.text
    assert opened("dated")
    (source,) = [
        s
        for s in answer.json()["brief"]["sources"]
        if s["kind"] == "commentary_pdf" and s["edition"] == JUL
    ]
    assert source["dates"]["effective"] == JUL
    assert SEALED not in source["dates"].get("effective_dates", [JUL])


@pytest.mark.parametrize(
    ("line", "dates"),
    [
        pytest.param(PERMITTED_TWO, {"effective": JUL, "effective_dates": [JUL, OCT]}, id="two"),
        pytest.param(
            BOTH["sealed-first"], {"effective": JUL, "effective_dates": [JUL, SEALED]}, id="sealed"
        ),
        pytest.param(ONLY_JULY, {"effective": JUL}, id="one"),
    ],
)
def test_a_runs_record_keeps_every_effective_date_of_what_it_read(line, dates):
    import corpus  # noqa: PLC0415 - the record's input
    import holdout  # noqa: PLC0415 - the record is judged by every date it keeps
    import run_question  # noqa: PLC0415 - the module under test

    read = corpus.Document(
        edition=JUL,
        path="data/raw/bag/al/2026-07-01/Kommentar.pdf",
        sha256="e" * 64,
        source_url=None,
        title=f"{TITLE_START} {line}",
        page_count=2,
    )
    (record,) = run_question.record_documents([read])
    assert record["dates"] == dates
    # judged against the commentary's intake record, which states the dates of its title
    recorded = (("e" * 64, tuple(sorted(dates.get("effective_dates", [JUL])))),)
    split_lock = holdout.Lock(frozenset(), "2027-01-01", "0" * 64, intake=recorded)
    verdict = "locked" if SEALED in dates.get("effective_dates", []) else "permitted"
    assert split_lock.provenance([record]) == verdict
    # a record that does not state every date the run kept leaves the replay unverifiable
    if len(dates.get("effective_dates", [])) > 1 and verdict == "permitted":
        short = holdout.Lock(frozenset(), "2027-01-01", "0" * 64, intake=(("e" * 64, (JUL,)),))
        assert short.provenance([record]) == "unverifiable"


@pytest.mark.parametrize("name", ["bag-al.json", "bag-al-start.json"])
def test_the_committed_product_manifests_declare_each_commentarys_effective_date(name):
    # committed metadata only: the manifest's entries and the committed split, no document
    import holdout  # noqa: PLC0415 - the module under test

    from tarifhub_ingest.ingestion import manifest as manifest_io  # noqa: PLC0415

    parsed, _ = manifest_io._load(holdout.REPO / "data" / "manifests" / name)
    declared = {
        e.effective_date.isoformat(): holdout.effective_dates(d.title)
        for e in parsed.editions
        for d in e.documents
        if d.kind == "commentary_pdf"
    }
    assert declared and all(dates == (day,) for day, dates in declared.items()), declared
    holdout.lock().within(parsed)  # decided from the entries: no HoldoutError


@pytest.mark.parametrize("order", ORDERS)
def test_a_refusal_names_why_an_edition_is_locked(mixed, order):
    # July is locked because its commentary is also effective in the sealed slot, not because it
    # holds a test family; the edition that holds one is still named so
    as_july(mixed, commentary(BOTH[order], DATES_MARK))
    dated = ask(mixed, "brief", JAN, JUL)
    held = ask(mixed, "brief", EARLY, JAN)
    assert [outcome(a) for a in (dated, held)] == [LOCKED] * 2
    assert dated.json()["detail"] == (
        f"edition {JUL} lists a document the frozen holdout locks: locked"
    )
    assert held.json()["detail"] == (
        f"edition {test_holdout.HELD} holds test families of the frozen split: locked"
    )
    assert opened("dated") == []
