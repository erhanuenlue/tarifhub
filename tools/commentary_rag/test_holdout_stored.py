"""Offline regressions of output stored before the lock changed (issue #103, Round 7).

What the product stored earlier (a product index revision, an import's comparison, a run's record)
is judged by the same rule as fresh output, decided from metadata before any of its text is read:

* the product index decides which documents it may read from their hash, edition and dates
  before it reads one of their page rows, and a page row holds a fixed code, never the words of
  a heading (a commentary indexed while permitted and locked later has none of its words read by
  a search or by the next ingest).
* a run's record keeps whether it could read each commentary's title dates, and a recorded
  answer whose record says it could not, or does not say (a record written before Round 7), is
  withheld unread;
* an agent run over a persisted comparison checks each commentary it searches against its own
  title (read from its bytes) and its intake record, as a fresh brief does, before any model
  request.

The synthetic split of test_holdout is in force; the index is a SQLite file (and PostgreSQL when
TARIFHUB_PG_TEST_URL names a disposable server); every row the index's database returns is
recorded (test_holdout.returned_rows).

    UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run \\
        --project services/ingestion --frozen --extra ai --extra dev --extra trace \\
        python -m pytest tools/commentary_rag/test_holdout_stored.py -q
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_store
import change_brief
import corpus
import holdout
import passage_index as pi
import product_index
import run_question
from test_corpus import make_pdf
from test_holdout import (
    EARLY,
    JAN,
    JUL,
    RECORDED_MARK,
    SENTINEL,
    RecordingE5,
    expected,
    import_july,
    outcome,
    record_run,
    recorded_answer,
    returned_rows,
    watch_answers,
    withheld,
)
import test_holdout
import test_passage_index
from test_holdout_intake import (
    AS_2026,
    JULY_LINE,
    OCT,
    TITLE_START,
    as_july_commentary,
    pages,
    verify,
    written,
)

# the shared fixtures (pytest finds them by these names)
fresh, mixed = test_holdout.fresh, test_holdout.mixed
index_database = test_passage_index.database  # SQLite, and PostgreSQL when configured

MARK = f"{SENTINEL}HEADING"  # in one heading only, at the foot of a page without text

# a July commentary whose page 3 holds only a heading at its foot (corpus: "heading without text
# on this page"), the heading carrying the mark; no passage holds it
HEADED = [
    ["Kommentar zu den Änderungen per 1. Juli 2026"],
    [
        "2.1 Position 4700.00 Auftragstaxe",
        "Die Auftragstaxe wird angepasst.",
        "Seite 2 von 4",
    ],
    ["3.", f"Abgelehnte Anträge {MARK}", "Seite 3 von 4"],
    ["3.1 Position 1368.00", "Der Antrag wurde abgelehnt.", "Seite 4 von 4"],
]


def indexed_then_locked(
    setup: SimpleNamespace, monkeypatch, url: str
) -> tuple[pi.PassageIndex, dict, int]:
    """July's commentary (HEADED) indexed while its intake record admits it, then its record
    withdrawn: the index's current revision still holds it, unread since. Returns the index, the
    commentary's entry and the revision."""
    entry = written(setup, "kopf", "commentary_pdf", make_pdf(HEADED))
    entry["title"] = HEADED[0][0]
    as_july_commentary(setup, entry)
    verify(monkeypatch, setup, [(entry["sha256"], (JUL,))])
    index = product_index.open_index(url, RecordingE5())
    built = product_index.ingest(
        index, holdout.approve(setup.manifest), [EARLY, JAN, JUL]
    )
    assert entry["sha256"] in {
        d["document_sha256"] for d in built["coverage"]["documents"]
    }
    verify(monkeypatch, setup, [])  # its record withdrawn: the commentary is locked now
    assert holdout.approve(setup.manifest).lock.reason(JUL) == "test"
    return index, entry, built["report"]["revision"]


def legacy_status(index: pi.PassageIndex, sha256: str) -> None:
    """The page row of the heading as an index before Round 7 stored it: the heading's words."""
    index._db.execute(
        "UPDATE {p}page SET status = %s WHERE document_sha256 = %s AND page = %s",
        (f"heading without text on this page: 3. Abgelehnte Anträge {MARK}", sha256, 3),
    )


def test_a_page_row_holds_a_code_never_a_headings_words(
    mixed, monkeypatch, index_database
):
    entry = written(mixed, "kopf", "commentary_pdf", make_pdf(HEADED))
    entry["title"] = HEADED[0][0]
    as_july_commentary(mixed, entry)
    verify(monkeypatch, mixed, [(entry["sha256"], (JUL,))])
    index = product_index.open_index(index_database, RecordingE5())
    try:
        built = product_index.ingest(
            index, holdout.approve(mixed.manifest), [EARLY, JAN, JUL]
        )
        statuses = [
            r["status"]
            for r in index._db.rows(
                "SELECT status FROM {p}page WHERE document_sha256 = %s",
                (entry["sha256"],),
            )
        ]
        assert statuses, "no page row stored: the check would be blind"
        assert [s for s in statuses if MARK in s] == []
        (july,) = [
            d
            for d in built["coverage"]["documents"]
            if d["document_sha256"] == entry["sha256"]
        ]
        assert july["pages_without_passages"].get(
            "heading without text on this page"
        ) == [3]
    finally:
        index.close()


@pytest.mark.parametrize("stored", ["as-stored", "legacy-words"])
def test_a_search_reads_no_page_row_of_a_commentary_locked_since_it_was_indexed(
    mixed, monkeypatch, index_database, stored
):
    index, entry, revision = indexed_then_locked(mixed, monkeypatch, index_database)
    try:
        if stored == "legacy-words":
            legacy_status(index, entry["sha256"])
        rows = returned_rows(monkeypatch)
        split_lock = holdout.approve(mixed.manifest).lock
        hits = product_index.IndexRetriever(index, revision, lock=split_lock).rank(
            "Abgelehnte Anträge Auftragstaxe", method="bm25", editions=[EARLY, JAN, JUL]
        )
        records = product_index.records(index, revision, lock=split_lock)
        assert rows, "no row returned: the detector would be blind"
        assert [r for r in rows if MARK in r] == [], "a search read the locked heading"
        assert all(not h.passage_id.startswith(f"{JUL}/") for h in hits)
        assert all(r["edition"] != JUL for r in records.values())
    finally:
        index.close()


@pytest.mark.parametrize("stored", ["as-stored", "legacy-words"])
def test_the_next_ingest_withdraws_it_without_reading_its_page_rows(
    mixed, monkeypatch, index_database, stored
):
    index, entry, revision = indexed_then_locked(mixed, monkeypatch, index_database)
    try:
        if stored == "legacy-words":
            legacy_status(index, entry["sha256"])
        rows = returned_rows(monkeypatch)
        after = product_index.ingest(
            index, holdout.approve(mixed.manifest), [EARLY, JAN]
        )
        assert rows, "no row returned: the detector would be blind"
        assert [r for r in rows if MARK in r] == [], (
            "the ingest read the locked heading"
        )
        withdrawn = [
            d["document_sha256"]
            for d in after["report"]["documents"]
            if d["action"] == "withdrawn_locked"
        ]
        assert withdrawn == [entry["sha256"]]
        assert MARK not in str(after)
    finally:
        index.close()


TITLE_MARK = f"{SENTINEL}TITELZEILE"  # in the commentary's title line only
TITLED_HEADED = [[f"Kommentar zu den Änderungen per 1. Juli 2026 {TITLE_MARK}"], *HEADED[1:]]


@pytest.mark.parametrize("declared", [False, True], ids=["read-from-its-bytes", "declared"])
@pytest.mark.parametrize("path", ["search", "ingest"])
def test_no_read_after_its_withdrawal_returns_a_commentarys_stored_title(
    mixed, monkeypatch, index_database, declared, path
):
    entry = written(mixed, "titel", "commentary_pdf", make_pdf(TITLED_HEADED))
    if not declared:
        entry.pop("title", None)  # the index keeps the title it reads from the checked bytes
    as_july_commentary(mixed, entry)
    verify(monkeypatch, mixed, [(entry["sha256"], (JUL,))])
    index = product_index.open_index(index_database, RecordingE5())
    try:
        built = product_index.ingest(index, holdout.approve(mixed.manifest), [EARLY, JAN, JUL])
        revision = built["report"]["revision"]
        (kept,) = index._db.rows(
            "SELECT title FROM {p}document WHERE document_sha256 = %s", (entry["sha256"],)
        )
        assert TITLE_MARK in (kept["title"] or ""), "the index kept no title: a blind detector"
        verify(monkeypatch, mixed, [])  # its record withdrawn: the commentary is locked now
        rows = returned_rows(monkeypatch)
        split_lock = holdout.approve(mixed.manifest).lock
        if path == "search":
            product_index.IndexRetriever(index, revision, lock=split_lock).rank(
                "Auftragstaxe", method="bm25", editions=[EARLY, JAN, JUL]
            )
            product_index.records(index, revision, lock=split_lock)
            product_index.title_refusal(index, revision, split_lock, {}, [EARLY, JAN, JUL])
        else:
            product_index.ingest(index, holdout.approve(mixed.manifest), [EARLY, JAN])
        assert rows, "no row returned: the detector would be blind"
        assert [r for r in rows if TITLE_MARK in r] == [], "a read returned a locked title"
    finally:
        index.close()


def test_coverage_shows_a_legacy_rows_code_not_its_words(
    mixed, monkeypatch, index_database
):
    # an admitted commentary whose row an earlier index stored with the heading's words
    entry = written(mixed, "kopf", "commentary_pdf", make_pdf(HEADED))
    entry["title"] = HEADED[0][0]
    as_july_commentary(mixed, entry)
    verify(monkeypatch, mixed, [(entry["sha256"], (JUL,))])
    index = product_index.open_index(index_database, RecordingE5())
    try:
        product_index.ingest(index, holdout.approve(mixed.manifest), [EARLY, JAN, JUL])
        legacy_status(index, entry["sha256"])
        (july,) = [
            d
            for d in index.coverage().documents
            if d.document_sha256 == entry["sha256"]
        ]
        assert july.pages_without_passages.get("heading without text on this page") == [
            3
        ]
        assert MARK not in july.model_dump_json()
    finally:
        index.close()


# --------------------------------------------------------------------------- #
# A run's record keeps whether its commentaries' titles could be read
# --------------------------------------------------------------------------- #

UNREAD_LINE = f"9. Juni 2026 per 1. und 15. Juli 2026 {AS_2026}"  # "1." has no month: undecidable
TWO_LINE = f"9. Juni 2026 per 1. Juli 2026 und per 1. Oktober 2026 {AS_2026}"
SHA = "e" * 64


def read_as(title: str | None) -> dict:
    """The record a run keeps of one July commentary (SHA) whose own title is ``title``."""
    document = corpus.Document(
        edition=JUL,
        path="data/raw/bag/al/2026-07-01/Kommentar.pdf",
        sha256=SHA,
        source_url=None,
        title=title,
        page_count=2,
    )
    (record,) = run_question.record_documents([document])
    return record


JULY_ONLY = holdout.Lock(frozenset(), "2027-01-01", "0" * 64, intake=((SHA, (JUL,)),))


def test_a_run_record_keeps_that_a_title_could_not_be_read_and_is_not_replayed():
    assert holdout.effective_dates(f"{TITLE_START} {UNREAD_LINE}") is None
    record = read_as(f"{TITLE_START} {UNREAD_LINE}")
    assert record["title_dates"] == "unreadable"
    assert JULY_ONLY.provenance([record]) == "unverifiable"


def test_a_run_record_whose_title_was_read_is_still_replayed():
    record = read_as(f"{TITLE_START} {JULY_LINE}")
    assert (record["title_dates"], record["dates"]) == ("read", {"effective": JUL})
    assert JULY_ONLY.provenance([record]) == "permitted"


# as a run recorded it before Round 7: an unreadable title left the edition alone, unsaid
LEGACY = {"edition": JUL, "sha256": SHA, "dates": {"effective": JUL}}


@pytest.mark.parametrize(
    ("titles", "verdict"),
    [
        pytest.param(None, "unverifiable", id="no-title-read-now"),
        pytest.param({}, "unverifiable", id="its-commentary-not-read-now"),
        pytest.param({SHA: None}, "unverifiable", id="no-title-found-now"),
        pytest.param({SHA: f"{TITLE_START} {UNREAD_LINE}"}, "unverifiable", id="unreadable-now"),
        pytest.param({SHA: f"{TITLE_START} {TWO_LINE}"}, "unverifiable", id="a-date-unrecorded"),
        pytest.param({SHA: f"{TITLE_START} {JULY_LINE}"}, "permitted", id="read-and-recorded"),
    ],
)
def test_a_run_record_that_does_not_say_whether_a_title_was_read_is_judged_by_it_now(
    titles, verdict
):
    assert JULY_ONLY.provenance([LEGACY], titles) == verdict


def test_a_run_records_own_word_stands_whatever_the_title_reads_now():
    agreeing = {SHA: f"{TITLE_START} {JULY_LINE}"}
    assert JULY_ONLY.provenance([{**LEGACY, "title_dates": "unreadable"}], agreeing) == (
        "unverifiable"
    )
    assert JULY_ONLY.provenance([{**LEGACY, "title_dates": "?"}], agreeing) == "unverifiable"


def test_a_recorded_answer_from_before_round_7_is_replayed_when_its_title_reads_now(
    mixed, capsys
):
    july = mixed.documents[(JUL, "commentary_pdf")]  # its title states July, as its record
    legacy = {
        "edition": JUL,
        "sha256": july["sha256"],
        "source_url": july["source_url"],
        "page_count": 2,
        "dates": {"effective": JUL},
    }
    manifest = hashlib.sha256(mixed.manifest.read_bytes()).hexdigest()
    record_run(mixed, {"manifest": {"sha256": manifest}, "documents": [legacy]}, RECORDED_MARK)
    watch_answers(mixed)
    answer, shown = recorded_answer(mixed, capsys)
    assert (answer["provenance"], answer["text_verified"]) == ("permitted", True)
    assert RECORDED_MARK in shown


@pytest.mark.parametrize(
    ("line", "verdict"),
    [
        pytest.param(UNREAD_LINE, "unverifiable", id="unreadable"),
        pytest.param(JULY_LINE, "permitted", id="read"),
    ],
)
def test_a_recorded_answer_is_replayed_only_when_its_run_read_each_titles_dates(
    mixed, monkeypatch, capsys, line, verdict
):
    sha = hashlib.sha256(f"Kommentar {line}".encode()).hexdigest()
    verify(monkeypatch, mixed, [(sha, (JUL,))])  # its intake record: July only
    document = corpus.Document(
        edition=JUL,
        path="data/raw/bag/al/2026-07-01/Kommentar.pdf",
        sha256=sha,
        source_url=None,
        title=f"{TITLE_START} {line}",
        page_count=2,
    )
    manifest = hashlib.sha256(mixed.manifest.read_bytes()).hexdigest()
    corpus_record = {
        "manifest": {"sha256": manifest},
        "documents": run_question.record_documents([document]),
    }
    record_run(mixed, corpus_record, RECORDED_MARK)
    watch_answers(mixed)
    answer, shown = recorded_answer(mixed, capsys)
    if verdict == "unverifiable":
        assert withheld(answer, shown) == expected("unverifiable")
    else:
        assert (answer["provenance"], answer["text_verified"]) == ("permitted", True)
        assert RECORDED_MARK in shown


# --------------------------------------------------------------------------- #
# The persisted agent checks the titles of what it searches, as a fresh brief does
# --------------------------------------------------------------------------- #

TITLED = f"{SENTINEL}TITLE"  # in every section line of the commentary below
RUN = {"positions": ["4700.00", "1368.00"], "from": JAN, "to": JUL}


def stored_before_the_title_check(
    setup: SimpleNamespace,
    monkeypatch,
    recorded: tuple[str, ...],
    data: bytes | None = None,
) -> tuple[str, str]:
    """July's commentary (``data``; by default one whose own title states July and October), its
    entry declaring no title and its intake record stating ``recorded``, imported as an import
    did before the brief compared a commentary's own title with its record (Round 6): the
    comparison and its index revision persisted. Returns the comparison's key and the
    commentary's SHA-256."""
    data = data or make_pdf(pages(TWO_LINE, TITLED, "zwei-daten"))
    entry = written(setup, "zwei-daten", "commentary_pdf", data)
    entry.pop("title", None)  # nothing declared: the lock admits it on its record alone
    as_july_commentary(setup, entry)
    verify(monkeypatch, setup, [(entry["sha256"], recorded)])
    with monkeypatch.context() as earlier:
        earlier.setattr(
            change_brief, "_every_effective", lambda document, title, dates, lock: dates
        )
        return import_july(setup), entry["sha256"]


def reissued(setup: SimpleNamespace, monkeypatch, stored: tuple[str, tuple[str, ...]]) -> None:
    """The manifest since corrected: July's commentary reissued (other bytes, a title stating
    July alone, its record July), so the manifest in force no longer lists the commentary the
    stored comparison was built from, whose own record (``stored``: SHA-256, dates) is kept."""
    entry = written(setup, "berichtigt", "commentary_pdf", make_pdf(pages(JULY_LINE, None, "neu")))
    as_july_commentary(setup, entry)
    verify(monkeypatch, setup, [stored, (entry["sha256"], (JUL,))])


def agent_over(setup: SimpleNamespace, key: str) -> tuple[tuple[int, str | None], str]:
    """An agent run over the stored comparison ``key``: its outcome, and what reached the model
    and the answer."""
    asked = len(setup.model.requests)
    persisted = setup.api.post("/api/v1/agent-runs", json={**RUN, "comparison": key})
    sent = json.dumps(setup.model.requests[asked:], ensure_ascii=False)
    return outcome(persisted), sent + persisted.text


def test_the_persisted_agent_refuses_a_commentary_whose_title_states_a_date_its_record_does_not(
    fresh, monkeypatch
):
    key, _ = stored_before_the_title_check(fresh, monkeypatch, (JUL,))
    asked = len(fresh.model.requests)
    anew = fresh.api.post("/api/v1/agent-runs", json=RUN)
    persisted = fresh.api.post("/api/v1/agent-runs", json={**RUN, "comparison": key})
    assert outcome(anew) == (409, "Brief verweigert")  # the fresh path's decision
    assert outcome(persisted) == outcome(anew), persisted.text
    sent = json.dumps(fresh.model.requests[asked:], ensure_ascii=False)
    assert TITLED not in sent + persisted.text


def test_the_persisted_agent_still_runs_when_the_record_states_every_date_of_the_title(
    fresh, monkeypatch
):
    key, _ = stored_before_the_title_check(fresh, monkeypatch, (JUL, OCT))
    persisted = fresh.api.post("/api/v1/agent-runs", json={**RUN, "comparison": key})
    assert persisted.status_code == 200, persisted.text
    assert persisted.json()["evidence"]["search"]["source"] == "passage_index"


# a commentary the manifest in force no longer lists: the persisted run checks the title the
# index read from its checked bytes when it indexed it (a declared title only withholds)


def test_the_persisted_agent_checks_a_commentary_no_longer_listed_by_the_title_it_indexed(
    fresh, monkeypatch
):
    key, sha = stored_before_the_title_check(fresh, monkeypatch, (JUL,))
    reissued(fresh, monkeypatch, (sha, (JUL,)))
    answered, let_out = agent_over(fresh, key)
    assert answered == (409, "Brief verweigert"), let_out
    assert TITLED not in let_out


def test_a_commentary_no_longer_listed_whose_indexed_title_agrees_passes_the_title_check(
    fresh, monkeypatch
):
    key, sha = stored_before_the_title_check(fresh, monkeypatch, (JUL, OCT))
    reissued(fresh, monkeypatch, (sha, (JUL, OCT)))
    answered, let_out = agent_over(fresh, key)
    # past the title check, the passages name a document the installation no longer serves: the
    # run is refused as stale before any model call (F17 of the review of 352d7ce)
    assert answered == (409, "Passagen veraltet"), let_out
    assert let_out.startswith("[]"), let_out


def test_a_commentary_no_longer_listed_whose_title_the_index_never_kept_is_refused(
    fresh, monkeypatch
):
    key, sha = stored_before_the_title_check(fresh, monkeypatch, (JUL, OCT))
    reissued(fresh, monkeypatch, (sha, (JUL, OCT)))
    index = product_index.open_index(analyst_store.url_from_environment(), RecordingE5())
    # as an index before Round 7 stored a product commentary: no title at all
    index._db.execute(
        "UPDATE {p}document SET title = NULL WHERE document_sha256 = %s", (sha,)
    )
    index.close()
    answered, let_out = agent_over(fresh, key)
    assert answered == (409, "Brief verweigert"), let_out
    assert TITLED not in let_out


# a commentary whose first page names no title: no title can be checked, on either path

UNTITLED = [
    ["Bundesamt für Gesundheit BAG", "Ausgabe ohne Titel", "Änderungen der Analysenliste"],
    pages(JULY_LINE, TITLED, "ohne-titel")[1],
]


def test_a_commentary_whose_title_cannot_be_found_is_refused_fresh_and_persisted(
    fresh, monkeypatch
):
    key, _ = stored_before_the_title_check(fresh, monkeypatch, (JUL,), make_pdf(UNTITLED))
    asked = len(fresh.model.requests)
    anew = fresh.api.post("/api/v1/agent-runs", json=RUN)
    assert outcome(anew) == (409, "Brief verweigert"), anew.text
    answered, let_out = agent_over(fresh, key)
    assert answered == (409, "Brief verweigert"), let_out
    sent = json.dumps(fresh.model.requests[asked:], ensure_ascii=False)
    assert TITLED not in sent + anew.text + let_out


def test_no_title_states_nothing_the_record_holds_and_is_never_read_as_read():
    assert JULY_ONLY.states(SHA, None) is False
    record = read_as(None)
    assert record["title_dates"] == "unreadable"
    assert JULY_ONLY.provenance([record]) == "unverifiable"
