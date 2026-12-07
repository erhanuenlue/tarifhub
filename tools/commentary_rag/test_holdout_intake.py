"""Offline regressions of the holdout's admission of a commentary (issue #103, Round 6).

A commentary is admitted to the product only when a verified intake record, bound to its exact
SHA-256 and pinned with the lock's committed document metadata (holdout.DOCUMENTS, a
commentary-source manifest), states every date it is effective on, and every one of those dates
is permitted. The served manifest's own entry (its title, its date) cannot admit a commentary: it
can only agree with the record. The decision is taken from committed metadata and the manifest's
entries before any document is opened, and it reaches every product path: provisioning, the
import and its child process, the original-file endpoint, the product index, the corpus of an
agent run, the brief, and the replay of stored and recorded output.

The tests cover four gaps of the lock at e45954e:

* a commentary listed among the manifest's supporting documents was never judged by its dates;
* a title that names a numeric date (``01.01.2027``) beside a written one lost the numeric one;
* the dates of a commentary were judged once, against the lock before it grew;
* a commentary was admitted on its manifest entry's own title.

Every document here is synthetic, written under a folder of its own and watched (``dated`` must
never be opened, ``permitted`` must be seen opened), in this process and in the import's child
process; the synthetic split of test_holdout is in force. Each refusal has a permitted control
that shows the watch sees an open.

    UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run \\
        --project services/ingestion --frozen --extra ai --extra dev --extra trace \\
        python -m pytest tools/commentary_rag/test_holdout_intake.py -q
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_provision
import edition_import
import holdout
import passage_index as pi
import product_index
from test_analyst_import_api import wait_for_job
from test_change_brief import BAG, JULY_COMMENTARY, title_stating
from test_corpus import make_pdf, title_of
from test_holdout import (
    EARLY,
    JAN,
    JUL,
    LOCKED,
    READERS,
    RECORDED_MARK,
    REFUSED,
    SEALED,
    SENTINEL,
    WATCHED,
    RecordingE5,
    _prefixes,
    arm,
    ask,
    child_lines,
    expected,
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
import test_holdout
import test_passage_index
from test_holdout_snapshot import child_lock

# the shared fixtures (pytest finds them by these names)
fresh, mixed = test_holdout.fresh, test_holdout.mixed
index_database = test_passage_index.database  # SQLite, and PostgreSQL when configured

APR = "2026-04-01"  # a synthetic edition between January and July
OCT = "2026-10-01"  # a permitted date after July
MARK = f"{SENTINEL}INTAKE"  # in every line of a document no product path may open
TITLE_START = "Kommentar zu den Änderungen des Anhangs 3 KLV vom"
AS_2026 = "(AS 2026 336 vom 24. Juni 2026)"
COMMITTED_SOURCES = "data/manifests/bag-al-commentaries-2021-2023.json"  # pinned by the lock


# --------------------------------------------------------------------------- #
# Synthetic documents, their intake records and the watch
# --------------------------------------------------------------------------- #


def pages(line: str, mark: str | None, issue: str) -> list[list[str]]:
    """A commentary titled TITLE_START + ``line`` (bytes of its own: ``issue`` names its issue
    above the title): a title page, then July's own section 2.5 (``mark`` None) or a section
    whose every line names the requested positions and carries ``mark``, so an unfiltered reader
    would take it first."""
    title = ["Bundesamt für Gesundheit BAG", f"Ausgabe {issue}", TITLE_START, line]
    if mark is None:
        return [title, *JULY_COMMENTARY[1:]]
    return [
        title,
        [
            f"2.1 Position 4700.00 Auftragstaxe {mark}",
            f"Der Tarif der Position 4700.00 Auftragstaxe wird geändert ({mark}).",
            f"Der Tarif der Position 1368.00 Neugeborenen-Screening steigt ({mark}).",
            "Seite 2 von 2",
        ],
    ]


def written(setup: SimpleNamespace, folder: str, kind: str, data: bytes) -> dict:
    """The manifest entry of a synthetic document written under data/raw/bag/al/``folder``/, a
    commentary's entry declaring the title its first page states. No intake record is made for
    it: what is verified is up to :func:`verify`."""
    digest = hashlib.sha256(data).hexdigest()
    name = f"{kind}-{digest[:8]}.{'xlsx' if kind == 'full_list_xlsx' else 'pdf'}"
    relative = f"data/raw/bag/al/{folder}/{name}"
    (setup.root / relative).parent.mkdir(parents=True, exist_ok=True)
    (setup.root / relative).write_bytes(data)
    entry = {
        "kind": kind,
        "path": relative,
        "sha256": digest,
        "source_url": f"{BAG}{folder}/{name}",
    }
    title = title_of(data) if kind == "commentary_pdf" else None
    return entry if title is None else {**entry, "title": title}


def verify(
    monkeypatch,
    setup: SimpleNamespace,
    records: list[tuple[str, tuple[str, ...]]],
    titles: dict[str, str | None] | None = None,
) -> Path:
    """The verified intake records in force: a commentary-source manifest (the form of the
    lock's pinned commentary metadata) listing each (SHA-256, effective dates) of ``records``,
    pinned by the SHA-256 of its bytes beside the metadata already in force (the synthetic
    split's, and the records of the fixture's own commentaries: conftest._synthetic_intake),
    here and in the import's child process. Each record's title states its dates, unless
    ``titles`` gives one for its SHA-256 (None: a record without a title). A later call replaces
    the earlier records. Returns the record file."""
    path = setup.tmp / "intake-records.json"
    listed = list(records)
    sources = [
        {
            "source_id": dates[0],
            "effective_dates": list(dates),
            "title": (titles or {}).get(
                sha, title_stating(dates, "Synthetischer Kommentar (Eingangsprüfung)")
            ),
            "path": f"data/raw/bag/al/{dates[0]}/Kommentar-{n}.pdf",
            "sha256": sha,
            "source_url": f"https://www.bag.admin.ch/synthetisch/{n}.pdf",
        }
        for n, (sha, dates) in enumerate(listed)
    ]
    for source in sources:
        if source["title"] is None:
            del source["title"]
    body = {"manifest_version": 1, "kind": "commentary_sources", "tariff_system": "EAL"}
    path.write_text(json.dumps({**body, "sources": sources}), encoding="utf-8")
    pins = {k: v for k, v in holdout.DOCUMENTS.items() if Path(k) != path}
    pins[path] = hashlib.sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(holdout, "DOCUMENTS", pins)
    if getattr(setup, "child_log", None) is not None:
        child_lock(setup, monkeypatch)  # the import's child under the same split and metadata
    return path


def watch(monkeypatch, setup: SimpleNamespace, folders: dict[str, str]) -> None:
    """Watch ``folders`` (under data/raw/bag/al/: label) besides the fixture's, here and in the
    import's child process."""
    watched = {**WATCHED, **folders}
    arm(setup.root, watched)
    monkeypatch.setenv("HOLDOUT_TEST_WATCH", json.dumps(_prefixes(setup.root, watched)))


def body_of(setup: SimpleNamespace) -> dict:
    return json.loads(setup.manifest.read_text(encoding="utf-8"))


def as_july_commentary(setup: SimpleNamespace, entry: dict) -> None:
    """Serve the manifest with ``entry`` as July's commentary."""
    body = body_of(setup)
    july = next(e for e in body["editions"] if e["effective_date"] == JUL)
    july["documents"] = [
        entry if d["kind"] == "commentary_pdf" else d for d in july["documents"]
    ]
    serve(setup, body)


def supporting(setup: SimpleNamespace, *entries: dict) -> None:
    """Serve the manifest with ``entries`` as its supporting documents."""
    serve(setup, {**body_of(setup), "supporting_documents": list(entries)})


def texts(*answers) -> str:
    return " ".join(a.text for a in answers)


def import_child(setup: SimpleNamespace) -> str | None:
    """The import's child process (analyst_provision.py --import-only), as an import job starts
    it, for July alone; None when it imported, else its failure."""
    try:
        edition_import.import_tariffs(setup.manifest, editions=[JUL])
    except edition_import.ImportFailed as exc:
        return str(exc)
    return None


def child_saw(setup: SimpleNamespace, label: str) -> list[str]:
    return child_lines(setup.child_log, label)


# --------------------------------------------------------------------------- #
# 1. A title's effective dates: written and numeric, every one, or undecidable
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("line", "dates"),
    [
        pytest.param(
            f"9. Juni 2026 per 1. Juli 2026 und per 01.01.2027 {AS_2026}",
            (JUL, SEALED),
            id="written-then-numeric",
        ),
        pytest.param(
            f"9. Juni 2026 per 01.01.2027 und per 1. Juli 2026 {AS_2026}",
            (SEALED, JUL),
            id="numeric-then-written",
        ),
        pytest.param(
            f"9. Juni 2026 per 01.07.2026 und per 1.10.2026 {AS_2026}",
            (JUL, OCT),
            id="two-permitted-numeric",
        ),
        pytest.param(
            f"9. Juni 2026 per 1. Juli 2026 und per 1. Oktober 2026 {AS_2026}",
            (JUL, OCT),
            id="two-permitted-written",
        ),
        pytest.param(
            f"09.06.2026 per 01.07.2026 {AS_2026}",
            (JUL,),
            id="a-numeric-decision-date-is-no-effective-date",
        ),
        pytest.param(
            "9. Juni 2026 per 1. Juli 2026 (AS 2027 5 vom 24.01.2027)",
            (JUL,),
            id="a-numeric-2027-publication-is-no-effective-date",
        ),
    ],
)
def test_a_title_yields_every_effective_date_it_names_written_or_numeric(line, dates):
    assert holdout.effective_dates(f"{TITLE_START} {line}") == dates


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(
            f"9. Juni 2026 per 1. Juli 2026 und per Januar 2027 {AS_2026}", id="no-day"
        ),
        pytest.param(
            f"9. Juni 2026 per 1. Juli 2026 und per 1.1.27 {AS_2026}", id="short-year"
        ),
        pytest.param(
            f"9. Juni 2026 per 1. Juli 2026 und ab 2027 {AS_2026}", id="a-bare-year"
        ),
        pytest.param(
            f"9. Juni 2026 per 1. Juli 2026 und per 2027-01-01 {AS_2026}", id="iso"
        ),
        pytest.param(
            f"9. Juni 2026 per 1. Juli 2026 und per 1. Jan. 2027 {AS_2026}", id="abbr"
        ),
        pytest.param(f"9. Juni 2026 per 31.06.2026 {AS_2026}", id="no-calendar-date"),
        pytest.param(
            f"9. Juni 2026 per 1. Juli 2026 und per 1.1. {AS_2026}", id="day-and-month-only"
        ),
        pytest.param(f"9. Juni 2026 per 1. und 15. Juli 2026 {AS_2026}", id="elided-month"),
        pytest.param(f"9. Juni 2026 per 1./15. Juli 2026 {AS_2026}", id="day-range"),
        pytest.param(
            f"9. Juni 2026 per 1. Jan und 1. Juli 2027 {AS_2026}", id="abbr-without-period"
        ),
    ],
)
def test_a_title_naming_a_date_that_cannot_be_read_is_undecidable_not_dateless(line):
    # None, not (): a caller must not read "nothing more" where a date could not be read
    assert holdout.effective_dates(f"{TITLE_START} {line}") is None


def test_a_title_without_any_date_states_none():
    assert holdout.effective_dates(f"{TITLE_START} ohne Datum der Gültigkeit") == ()


# --------------------------------------------------------------------------- #
# 2. A numeric second date is never lost before a document is opened
# --------------------------------------------------------------------------- #

NUMERIC_SEALED = {
    "written-first": f"9. Juni 2026 per 1. Juli 2026 und per 01.01.2027 {AS_2026}",
    "numeric-first": f"9. Juni 2026 per 01.01.2027 und per 1. Juli 2026 {AS_2026}",
}
NUMERIC_ORDERS = [pytest.param(order, id=order) for order in NUMERIC_SEALED]


def numeric_sealed(setup: SimpleNamespace, monkeypatch, order: str) -> dict:
    """July's commentary replaced by one whose title (as its entry declares it) states July and,
    numerically, the sealed slot's first date; its intake record states July only, so only the
    title's second date can lock it. Watched ``dated``. Returns its entry."""
    entry = written(
        setup,
        "numerisch",
        "commentary_pdf",
        make_pdf(pages(NUMERIC_SEALED[order], MARK, "numerisch")),
    )
    as_july_commentary(setup, entry)
    verify(monkeypatch, setup, [(entry["sha256"], (JUL,))])
    watch(monkeypatch, setup, {"numerisch": "dated"})
    return entry


@pytest.mark.parametrize("order", NUMERIC_ORDERS)
def test_provisioning_never_opens_a_commentary_whose_title_also_names_a_numeric_sealed_date(
    fresh, monkeypatch, order
):
    entry = numeric_sealed(fresh, monkeypatch, order)
    done = analyst_provision.originals(fresh.manifest, offline=True)
    assert opened("dated") == [], "provisioning hashed the commentary"
    (action,) = [o["action"] for o in done if o["sha256"] == entry["sha256"]]
    assert action == "locked"


@pytest.mark.parametrize("order", NUMERIC_ORDERS)
def test_no_request_opens_a_commentary_whose_title_also_names_a_numeric_sealed_date(
    mixed, monkeypatch, order
):
    entry = numeric_sealed(mixed, monkeypatch, order)
    answers = [
        ask(mixed, "brief", JAN, JUL),
        ask(mixed, "agent", JAN, JUL),
        mixed.api.get(f"/api/v1/sources/{entry['sha256']}"),
    ]
    assert opened("dated") == []
    assert [outcome(a) for a in answers] == [LOCKED] * 3
    assert SENTINEL not in texts(*answers)
    assert (mixed.loads, mixed.providers, mixed.model.requests) == ([], [], [])


# --------------------------------------------------------------------------- #
# 3. A supporting commentary is judged like an edition's
# --------------------------------------------------------------------------- #


def supporting_commentary(
    setup: SimpleNamespace, monkeypatch, line: str, dates: tuple[str, ...], label: str
) -> dict:
    """A commentary never seen before (synthetic bytes of its own), listed among the manifest's
    supporting documents, its title and its intake record stating ``dates``; watched ``label``.
    Returns its entry."""
    mark = MARK if label == "dated" else None
    folder = f"beilage-{label}"
    entry = written(setup, folder, "commentary_pdf", make_pdf(pages(line, mark, folder)))
    supporting(setup, entry)
    verify(monkeypatch, setup, [(entry["sha256"], dates)])
    watch(monkeypatch, setup, {folder: label})
    return entry


SEALED_LINE = f"9. Juni 2026 per 1. Januar 2027 {AS_2026}"
JULY_LINE = f"9. Juni 2026 per 1. Juli 2026 {AS_2026}"


def test_provisioning_never_opens_a_supporting_commentary_effective_in_the_sealed_slot(
    fresh, monkeypatch
):
    entry = supporting_commentary(fresh, monkeypatch, SEALED_LINE, (SEALED,), "dated")
    done = analyst_provision.originals(fresh.manifest, offline=True)
    assert opened("dated") == [], "provisioning hashed the supporting commentary"
    (listed,) = [o for o in done if o["sha256"] == entry["sha256"]]
    assert (listed["edition"], listed["action"]) == ("supporting", "locked")


def test_the_import_child_refuses_before_reading_a_supporting_commentary_of_the_sealed_slot(
    fresh, monkeypatch
):
    supporting_commentary(fresh, monkeypatch, SEALED_LINE, (SEALED,), "dated")
    failed = import_child(fresh)
    assert child_saw(fresh, "installed"), "the child ran without its watch"
    assert child_saw(fresh, "dated") == [], "the child read the supporting commentary"
    assert opened("dated") == []
    assert failed is not None and SENTINEL not in failed
    assert JUL not in edition_import.stored_editions(
        f"sqlite:///{fresh.root / 'al.db'}"
    )


def test_an_import_from_the_browser_refuses_a_manifest_with_a_sealed_supporting_commentary(
    fresh, monkeypatch
):
    supporting_commentary(fresh, monkeypatch, SEALED_LINE, (SEALED,), "dated")
    answer = fresh.api.post("/api/v1/imports", json={"edition": JUL})
    if (
        answer.status_code == 202
    ):  # accepted: what the job and its child then opened is shown
        wait_for_job(fresh.api)
    assert (opened("dated"), child_saw(fresh, "dated")) == ([], [])
    assert outcome(answer) == LOCKED, answer.text


def test_a_permitted_supporting_commentary_is_still_checked_and_imported(
    fresh, monkeypatch
):
    entry = supporting_commentary(fresh, monkeypatch, JULY_LINE, (JUL,), "permitted")
    done = analyst_provision.originals(fresh.manifest, offline=True)
    (listed,) = [o for o in done if o["sha256"] == entry["sha256"]]
    assert (listed["edition"], listed["action"]) == ("supporting", "present")
    assert opened("permitted"), "provisioning did not hash it: the watch would be blind"
    assert import_child(fresh) is None
    assert child_saw(fresh, "permitted"), (
        "the child did not verify it: its watch would be blind"
    )
    assert JUL in edition_import.stored_editions(f"sqlite:///{fresh.root / 'al.db'}")


# --------------------------------------------------------------------------- #
# 4. The lock grows by documents and by effective dates until it is stable
# --------------------------------------------------------------------------- #

APRIL_JULY = f"2. März 2026 per 1. April 2026 und per 1. Juli 2026 {AS_2026}"
JULY_SEALED = f"9. Juni 2026 per 1. Juli 2026 und per 1. Januar 2027 {AS_2026}"
JULY_APRIL = f"9. Juni 2026 per 1. Juli 2026 und per 1. April 2026 {AS_2026}"
JULY_APRIL_SEALED = (
    f"9. Juni 2026 per 1. Juli 2026, per 1. April 2026 und per 1. Januar 2027 {AS_2026}"
)
CHAINS = {
    # April also applies in July; July also applies in the sealed slot
    "chain": (APRIL_JULY, (APR, JUL), JULY_SEALED, (JUL, SEALED)),
    # April applies in July and July in April (a cycle), July also in the sealed slot
    "cycle": (APRIL_JULY, (APR, JUL), JULY_APRIL_SEALED, (JUL, APR, SEALED)),
}


def chained(
    setup: SimpleNamespace, monkeypatch, chain: str, order: str, *, sealed: bool = True
) -> tuple[dict, dict]:
    """An April edition (a workbook and a commentary also effective in July) before July, whose
    commentary is replaced by one also effective in the sealed slot (``sealed``; else in April
    only, a cycle of permitted dates); both commentaries watched ``dated`` (``permitted`` when
    nothing is sealed), each recorded at intake with the dates its title states. ``order``
    ``reversed`` lists the editions and each edition's documents in reverse. Returns the April
    and the July commentary's entries."""
    april_line, april_dates, july_line, july_dates = CHAINS[chain]
    if not sealed:
        july_line, july_dates = JULY_APRIL, (JUL, APR)
    label = "dated" if sealed else "permitted"
    mark = MARK if sealed else None
    april = written(setup, APR, "commentary_pdf", make_pdf(pages(april_line, mark, "april")))
    july = written(
        setup, "juli-neu", "commentary_pdf", make_pdf(pages(july_line, mark, "juli"))
    )
    book = written(setup, APR, "full_list_xlsx", test_holdout.workbook(JAN, 20.0))
    body = body_of(setup)
    body["editions"].append({"effective_date": APR, "documents": [book, april]})
    body["editions"].sort(key=lambda e: e["effective_date"])
    for edition in body["editions"]:
        if edition["effective_date"] == JUL:
            edition["documents"] = [
                july if d["kind"] == "commentary_pdf" else d
                for d in edition["documents"]
            ]
    if order == "reversed":
        body["editions"].reverse()
        for edition in body["editions"]:
            edition["documents"].reverse()
    serve(setup, body)
    verify(
        monkeypatch,
        setup,
        [(april["sha256"], april_dates), (july["sha256"], july_dates)],
    )
    watch(monkeypatch, setup, {APR: label, "juli-neu": label})
    return april, july


ORDERS = [pytest.param(order, id=order) for order in ("as-dated", "reversed")]


@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("chain", list(CHAINS))
def test_an_edition_whose_commentary_applies_on_a_date_locked_later_is_locked_too(
    mixed, monkeypatch, chain, order
):
    april, july = chained(mixed, monkeypatch, chain, order)
    split_lock = holdout.approve(mixed.manifest).lock
    assert {day: split_lock.reason(day) for day in (APR, JUL)} == {
        APR: "test",
        JUL: "test",
    }
    assert split_lock.reason(JAN) is None
    answers = [
        ask(mixed, "brief", JAN, APR),
        mixed.api.get(f"/api/v1/sources/{april['sha256']}"),
        mixed.api.get(f"/api/v1/sources/{july['sha256']}"),
    ]
    assert opened("dated") == []
    assert [outcome(a) for a in answers] == [LOCKED] * 3
    assert SENTINEL not in texts(*answers)
    # an edition the chain does not reach stays usable
    january = mixed.documents[(JAN, "commentary_pdf")]["sha256"]
    assert mixed.api.get(f"/api/v1/sources/{january}").status_code == 200


@pytest.mark.parametrize("order", ORDERS)
def test_provisioning_opens_nothing_of_a_chain_that_reaches_the_sealed_slot(
    fresh, monkeypatch, order
):
    april, july = chained(fresh, monkeypatch, "chain", order)
    done = analyst_provision.originals(fresh.manifest, offline=True)
    assert opened("dated") == []
    actions = {o["sha256"]: o["action"] for o in done}
    assert (actions[april["sha256"]], actions[july["sha256"]]) == ("locked", "locked")
    assert actions[fresh.documents[(JAN, "commentary_pdf")]["sha256"]] == "present"


@pytest.mark.parametrize("order", ORDERS)
def test_a_cycle_of_permitted_dates_ends_and_locks_nothing(mixed, monkeypatch, order):
    april, july = chained(mixed, monkeypatch, "cycle", order, sealed=False)
    split_lock = holdout.approve(mixed.manifest).lock
    assert [split_lock.reason(day) for day in (JAN, APR, JUL)] == [None, None, None]
    answers = [mixed.api.get(f"/api/v1/sources/{d['sha256']}") for d in (april, july)]
    assert [a.status_code for a in answers] == [200, 200]
    assert opened("permitted"), (
        "the commentaries were never seen opened: the watch is blind"
    )


# --------------------------------------------------------------------------- #
# 5. Admission needs a verified intake record of the exact bytes
# --------------------------------------------------------------------------- #

# The commentary's PDF is effective in July and in the sealed slot; its manifest entry declares
# July only. What its intake record says decides whether it is admitted.
STATES_2027 = f"9. Juni 2026 per 1. Juli 2026 und per 1. Januar 2027 {AS_2026}"
DECLARES_JULY = f"{TITLE_START} 9. Juni 2026 per 1. Juli 2026 {AS_2026}"


def unverified(setup: SimpleNamespace, monkeypatch, record: str) -> dict:
    """July's commentary replaced by one whose pages state July and the sealed slot while its
    entry declares July only, watched ``dated``, with an intake record that is ``missing``,
    names ``other-bytes`` (the same dates for another SHA-256), states ``other-dates`` (July and
    October) or ``another-date`` (October, while the manifest lists it under July), or none
    but an ``al-manifest`` pinned with the lock that lists it under July (a listing, not a
    record of its dates). Returns its entry."""
    entry = written(
        setup, "ungeprueft", "commentary_pdf", make_pdf(pages(STATES_2027, MARK, "ungeprueft"))
    )
    entry["title"] = DECLARES_JULY
    as_july_commentary(setup, entry)
    other = hashlib.sha256(b"an earlier version of the same commentary").hexdigest()
    records = {
        "missing": [],
        "other-bytes": [(other, (JUL,))],
        "other-dates": [(entry["sha256"], (JUL, OCT))],
        "another-date": [(entry["sha256"], (OCT,))],
        "al-manifest": [],
    }[record]
    if record == "al-manifest":
        listing = setup.tmp / "pinned-listing.json"
        july = {"effective_date": JUL, "documents": [entry]}
        body = {"manifest_version": 1, "tariff_system": "EAL", "editions": [july]}
        listing.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
        pins = {**holdout.DOCUMENTS, listing: hashlib.sha256(listing.read_bytes()).hexdigest()}
        monkeypatch.setattr(holdout, "DOCUMENTS", pins)
    verify(monkeypatch, setup, records)
    watch(monkeypatch, setup, {"ungeprueft": "dated"})
    return entry


UNREADABLE = f"{TITLE_START} 9. Juni 2026 per 1. Juli 2026 und per 1.1.27 {AS_2026}"


def test_a_commentary_whose_entry_names_an_unreadable_date_is_never_opened(mixed, monkeypatch):
    # its record states July only; its entry's title also names a date that cannot be read
    entry = written(mixed, "unlesbar", "commentary_pdf", make_pdf(pages(STATES_2027, MARK, "unlesbar")))
    entry["title"] = UNREADABLE
    as_july_commentary(mixed, entry)
    verify(monkeypatch, mixed, [(entry["sha256"], (JUL,))])
    watch(monkeypatch, mixed, {"unlesbar": "dated"})
    done = analyst_provision.originals(mixed.manifest, offline=True)
    (action,) = [o["action"] for o in done if o["sha256"] == entry["sha256"]]
    answer = mixed.api.get(f"/api/v1/sources/{entry['sha256']}")
    assert opened("dated") == []
    assert (action, outcome(answer)) == ("locked", LOCKED)
    assert SENTINEL not in answer.text


RECORDS = [
    pytest.param(r, id=r)
    for r in ("missing", "other-bytes", "other-dates", "another-date", "al-manifest")
]


@pytest.mark.parametrize("record", RECORDS)
def test_no_request_opens_a_commentary_without_a_matching_intake_record(
    mixed, monkeypatch, record
):
    entry = unverified(mixed, monkeypatch, record)
    answers = [
        mixed.api.get(f"/api/v1/sources/{entry['sha256']}"),
        ask(mixed, "brief", JAN, JUL),
        ask(mixed, "agent", JAN, JUL),
    ]
    assert opened("dated") == [], (
        "a request opened the commentary to decide whether it could"
    )
    assert [outcome(a) for a in answers] == [LOCKED] * 3
    assert SENTINEL not in texts(*answers)
    assert (mixed.loads, mixed.providers, mixed.model.requests) == ([], [], [])


@pytest.mark.parametrize("record", RECORDS)
def test_provisioning_and_the_import_child_never_read_a_commentary_without_a_matching_record(
    fresh, monkeypatch, record
):
    entry = unverified(fresh, monkeypatch, record)
    done = analyst_provision.originals(fresh.manifest, offline=True)
    (action,) = [o["action"] for o in done if o["sha256"] == entry["sha256"]]
    failed = import_child(fresh)
    assert opened("dated") == [] and child_saw(fresh, "dated") == []
    assert child_saw(fresh, "installed"), "the child ran without its watch"
    assert action == "locked"
    assert failed is not None and SENTINEL not in failed
    answer = fresh.api.post("/api/v1/imports", json={"edition": JUL})
    assert outcome(answer) == LOCKED, answer.text


def held(built: dict) -> set[str]:
    """The documents an ingest's current revision holds (its coverage)."""
    return {d["document_sha256"] for d in built["coverage"]["documents"]}


@pytest.mark.parametrize("record", ["missing", "other-dates"])
def test_the_product_index_never_indexes_a_commentary_without_a_matching_record(
    fresh, monkeypatch, index_database, record
):
    entry = unverified(fresh, monkeypatch, record)
    returned = returned_rows(monkeypatch)
    index = product_index.open_index(index_database, RecordingE5())
    try:
        # handed July unfiltered (as test_holdout_dates does): the index's own check refuses it
        try:
            product_index.ingest(index, fresh.manifest, [EARLY, JAN, JUL])
            refused = None
        except pi.PassageIndexError as exc:
            refused = str(exc)
        assert opened("dated") == [], "the index opened the commentary"
        assert refused is not None and f"edition {JUL}" in refused, refused
        assert "intake" in refused and "not indexed" in refused
        # handed what the import's index step hands it (the permitted editions): January
        # indexed, nothing of July
        approved = holdout.approve(fresh.manifest)
        built = product_index.ingest(index, approved, list(approved.lock.permitted([EARLY, JAN, JUL])))
        assert opened("dated") == []
        assert entry["sha256"] not in held(built)
        assert fresh.documents[(JAN, "commentary_pdf")]["sha256"] in held(built)
        assert [r[:200] for r in returned if MARK in r] == []
    finally:
        index.close()


def test_an_index_revision_built_before_a_record_was_withdrawn_returns_none_of_its_passages(
    fresh, monkeypatch, index_database
):
    entry = written(fresh, "geprueft", "commentary_pdf", make_pdf(pages(JULY_LINE, None, "geprueft")))
    as_july_commentary(fresh, entry)
    verify(monkeypatch, fresh, [(entry["sha256"], (JUL,))])
    index = product_index.open_index(index_database, RecordingE5())
    try:
        built = product_index.ingest(index, fresh.manifest, [EARLY, JAN, JUL])
        revision = built["report"]["revision"]
        assert entry["sha256"] in held(built), "not indexed while its record held"
        # July's own commentary back in the manifest (July permitted by its edition), and the
        # record of the indexed one withdrawn
        as_july_commentary(fresh, fresh.documents[(JUL, "commentary_pdf")])
        verify(monkeypatch, fresh, [])
        returned = returned_rows(monkeypatch)
        rows = product_index.records(index, revision, holdout.approve(fresh.manifest).lock)
        assert rows, "the revision returned nothing at all: the read is not shown working"
        assert {r["document_sha256"] for r in rows.values()} == {
            fresh.documents[(day, "commentary_pdf")]["sha256"] for day in (EARLY, JAN)
        }
        # its metadata is read to decide; none of its passages leaves the database
        passages = [json.loads(r) for r in returned]
        assert [r for r in passages if "text" in r and r["document_sha256"] == entry["sha256"]] == []
        assert any(r.get("document_sha256") == entry["sha256"] for r in passages)
    finally:
        index.close()


def test_a_stored_comparison_naming_a_commentary_without_a_record_is_not_served(
    mixed, monkeypatch
):
    entry = unverified(mixed, monkeypatch, "missing")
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
            "sha256": entry["sha256"],
            "dates": {"effective": JUL},
        },
    ]
    key = "c" * 64
    stored(mixed, key, JAN, JUL, sources)
    assert served(readers(mixed, key), key) == REFUSED
    assert opened("dated") == []


def test_a_recorded_answer_over_a_commentary_without_a_record_is_withheld(
    mixed, monkeypatch, capsys
):
    entry = unverified(mixed, monkeypatch, "missing")
    documents = [
        {"edition": JUL, "sha256": entry["sha256"], "dates": {"effective": JUL}}
    ]
    record_run(mixed, {"documents": documents}, RECORDED_MARK)
    watch_answers(mixed)
    response = ask(mixed, "brief", JAN, JUL)
    assert opened("dated") == [], "the brief opened the commentary to decide whether it could"
    assert outcome(response) == LOCKED  # the brief reaches the unadmitted commentary itself
    assert RECORDED_MARK not in response.text and opened("answer") == []


def test_a_recorded_answer_over_a_commentary_no_manifest_lists_needs_its_record(
    mixed, monkeypatch, capsys
):
    # the run read a commentary the manifest in force no longer lists; its own record states
    # July only, but no intake record vouches for its dates
    gone = hashlib.sha256(b"a July commentary the manifest no longer lists").hexdigest()
    documents = [
        {"edition": JUL, "sha256": gone, "dates": {"effective": JUL}, "title_dates": "read"}
    ]
    verify(monkeypatch, mixed, [])
    record_run(mixed, {"documents": documents}, RECORDED_MARK)
    watch_answers(mixed)
    answer, shown = recorded_answer(mixed, capsys)
    assert withheld(answer, shown) == expected("unverifiable")


def test_a_warm_corpus_is_not_reused_once_a_commentary_loses_its_record(
    mixed, monkeypatch
):
    entry = written(
        mixed, "geprueft", "commentary_pdf", make_pdf(pages(JULY_LINE, None, "geprueft"))
    )
    as_july_commentary(mixed, entry)
    verify(monkeypatch, mixed, [(entry["sha256"], (JUL,))])
    watch(monkeypatch, mixed, {"geprueft": "permitted"})
    first = ask(mixed, "agent", JAN, JUL)
    assert first.status_code == 200, first.text
    assert opened("permitted"), (
        "the agent's corpus never opened it: the watch would be blind"
    )
    loads = len(mixed.loads)
    verify(monkeypatch, mixed, [])  # its record withdrawn
    arm(mixed.root, {**WATCHED, "geprueft": "dated"})
    again = ask(mixed, "agent", JAN, JUL)
    assert outcome(again) == LOCKED
    assert opened("dated") == [] and len(mixed.loads) == loads


def test_a_verified_commentary_is_provisioned_imported_indexed_served_and_replayed(
    fresh, monkeypatch, index_database, capsys
):
    entry = written(fresh, "geprueft", "commentary_pdf", make_pdf(pages(JULY_LINE, None, "geprueft")))
    as_july_commentary(fresh, entry)
    verify(monkeypatch, fresh, [(entry["sha256"], (JUL,))])
    watch(monkeypatch, fresh, {"geprueft": "permitted"})
    done = analyst_provision.originals(fresh.manifest, offline=True)
    assert [o["action"] for o in done if o["sha256"] == entry["sha256"]] == ["present"]
    served_file = fresh.api.get(f"/api/v1/sources/{entry['sha256']}")
    assert served_file.status_code == 200, served_file.text
    started = fresh.api.post("/api/v1/imports", json={"edition": JUL})
    assert started.status_code == 202, started.text
    job = wait_for_job(fresh.api)
    assert job["status"] == "done", job["steps"]
    assert child_saw(fresh, "permitted"), "the child never verified it: its watch is blind"
    key = job["report"]["comparison_key"]
    answers = readers(fresh, key)
    assert {name: answers[name].status_code for name in READERS} == dict.fromkeys(READERS, 200)
    (listed,) = answers["list"].json()
    assert entry["sha256"] in {s["sha256"] for s in listed["summary"]["sources"]}
    # indexed as the import's index step hands it the permitted editions
    approved = holdout.approve(fresh.manifest)
    index = product_index.open_index(index_database, RecordingE5())
    try:
        built = product_index.ingest(index, approved, list(approved.lock.permitted([EARLY, JAN, JUL])))
        assert entry["sha256"] in held(built)
    finally:
        index.close()
    # a recorded answer whose run read it is replayed
    claim = "Die Auftragstaxe sinkt von 21.6 TP auf 16.6 TP."
    documents = [
        {
            "edition": JUL,
            "sha256": entry["sha256"],
            "dates": {"effective": JUL},
            "title_dates": "read",
        }
    ]
    record_run(fresh, {"documents": documents}, claim)
    answer, shown = recorded_answer(fresh, capsys)
    assert (answer["provenance"], answer["text_verified"]) == ("permitted", True)
    assert claim in shown
    assert opened("dated") == [] and opened("permitted")


def test_a_record_file_changed_after_its_pin_stops_every_request_unread(
    mixed, monkeypatch
):
    # the pinned bytes are the record: a record added or edited without its pin is not read
    entry = unverified(mixed, monkeypatch, "other-dates")
    path = next(
        Path(k) for k in holdout.DOCUMENTS if Path(k).name == "intake-records.json"
    )
    body = json.loads(path.read_text(encoding="utf-8"))
    body["sources"][-1]["effective_dates"] = [JUL]  # now it would agree with the entry
    path.write_text(json.dumps(body), encoding="utf-8")
    answers = [
        mixed.api.get(f"/api/v1/sources/{entry['sha256']}"),
        ask(mixed, "brief", JAN, JUL),
    ]
    assert opened("dated") == []
    assert [a.status_code for a in answers] == [503, 503]
    assert SENTINEL not in texts(*answers)


# --------------------------------------------------------------------------- #
# 6. The installation's own manifests: what intake has verified
# --------------------------------------------------------------------------- #


def test_every_committed_commentary_title_reads_as_its_recorded_dates_never_as_part_of_them():
    # an oracle independent of the parser: the committed commentary metadata the lock pins
    # (holdout.DOCUMENTS) records each commentary's dates beside its title as published
    body = json.loads((holdout.REPO / COMMITTED_SOURCES).read_text(encoding="utf-8"))
    read = [(holdout.effective_dates(s["title"]), s["effective_dates"]) for s in body["sources"]]
    assert len(read) == 10
    assert [r for r, recorded in read if r is not None and set(r) != set(recorded)] == []
    assert [recorded for r, recorded in read if r is None] == []  # none refused as unreadable
    # the two 2026 commentaries of the product manifest, as their entries' titles state them
    product = json.loads((holdout.REPO / "data/manifests/bag-al.json").read_text(encoding="utf-8"))
    titles = {
        e["effective_date"]: d["title"]
        for e in product["editions"]
        for d in e["documents"]
        if d["kind"] == "commentary_pdf"
    }
    assert {day: holdout.effective_dates(t) for day, t in titles.items()} == {
        "2026-01-01": ("2026-01-01",),
        "2026-07-01": ("2026-07-01",),
    }


# Erhan's approval as curator of 2026-12-06 covers these two records and no other: the SHA-256
# of each commentary with the one date it applies from, as his approval names them.
APPROVED_2026 = {
    "0d335bd46adec0254a91e260cebe976f86fd0cfb54bb97ea8ecf98cadfd7e4fc": ["2026-01-01"],
    "fe1856df9f7d0023aac52e13dc61a0055a7105b4810f18cc8822366625af5105": ["2026-07-01"],
}


def test_the_2026_intake_manifest_holds_exactly_the_two_approved_records():
    # the converse of the test below: every record of the manifest is one that was approved, so
    # a third record (with the pin moved to match) does not pass as part of this admission
    body = json.loads(
        (holdout.REPO / "data/manifests/bag-al-commentaries-2026.json").read_text(encoding="utf-8")
    )
    records = [(s["sha256"], s["effective_dates"]) for s in body["sources"]]
    assert len(records) == len(APPROVED_2026)  # none twice
    assert dict(records) == APPROVED_2026
    admitted = holdout.lock()
    assert {sha: list(admitted.effective(sha) or ()) for sha in APPROVED_2026} == APPROVED_2026


@pytest.mark.parametrize("name", ["bag-al.json", "bag-al-start.json"])
def test_the_committed_2026_commentaries_are_admitted_by_a_verified_intake_record(name):
    # committed metadata only: the manifest's entries, the committed split and pinned
    # metadata; no document is opened. Each 2026 commentary has a verified intake record
    # (data/manifests/bag-al-commentaries-2026.json, pinned by the lock) that states the date
    # the manifest lists it under, so none is withheld and every edition is served
    # (split/README.md, "Readiness of the real documents").
    approved = holdout.approve(holdout.REPO / "data" / "manifests" / name)
    listed = [
        (e.effective_date.isoformat(), d.sha256)
        for e in approved.manifest.editions
        for d in e.documents
        if d.kind == "commentary_pdf"
    ]
    assert listed and approved.lock.withheld == frozenset()
    assert [approved.lock.effective(sha) for _, sha in listed] == [(day,) for day, _ in listed]
    assert [approved.lock.reason(day) for day, _ in listed] == [None] * len(listed)
    assert [approved.lock.why_document(sha) for _, sha in listed] == [None] * len(listed)
