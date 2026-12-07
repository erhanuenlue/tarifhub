"""Offline regressions of the approved manifest snapshot (holdout.approve, holdout.Approved).

A product operation (an API request, a brief, an import job, a provisioning run) approves the
manifest once: the frozen split is read first, then the manifest's bytes, once, and the lock is
bound to that parse. Every reader after it uses the approved parse and entries, the edition
comparison included; the one reader that must read the manifest again by its path, the import's
child process, reads it only with the approved SHA-256 and refuses other bytes before it reads any
document. A manifest
replaced between the check and a read can then neither make an approved date name another document
nor bring replacement content in: each operation finishes on exactly the snapshot it approved, or
refuses before it reads replacement content or writes results.

Case A replaces the synthetic manifest through a deterministic seam: a function each operation
calls after its check and before the reader it guards consumes the manifest. run_question._e5 runs
between the check and the corpus read in the question path and in the brief; change_brief._stored
is the brief's first reader after its check; edition_import.import_tariffs runs after the job's
check and before its child process reads; edition_import.compare_editions and product_index.ingest
run after the child has returned. Case B gives provisioning a start manifest the full
manifest does not permit as it is (a stale selection): startup refuses it before it fetches, opens
or imports anything, and an eligible selection still starts.

The detectors are test_holdout's: its audit hook in this process and its sitecustomize hook in the
import's child process, each with a positive control seen opened. The tariff database, the store
and the runs folder are searched for what was written.

    UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run \\
        --project services/ingestion --frozen --extra ai --extra dev --extra trace \\
        python -m pytest tools/commentary_rag/test_holdout_snapshot.py -q
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_provision
import analyst_store
import change_brief
import edition_import
import holdout
import passage_index as pi
import product_index
import run_question
from test_analyst_import_api import wait_for_job
from test_change_brief import _document, record_intake
from test_corpus import make_pdf
from test_holdout import (
    EARLY,
    HELD,
    JAN,
    JUL,
    LOCKED,
    SEALED,
    SENTINEL,
    UNRELATED,
    WATCHED,
    _prefixes,
    arm,
    ask,
    bait,
    child_lines,
    child_watch,
    disarm,
    embedded_sentinel,
    holding_sentinel,
    installation,
    opened,
    outcome,
    pin_documents,
    share,
    stand_in_provisioning,
    steps_of,
    workbook,
)

from tarifhub_ingest.ingestion import manifest as manifest_io
from tarifhub_ingest.storage.db import Database
from tarifhub_ingest.storage.tariff_repository import TariffRepository

SWAP_MARK = f"{SENTINEL}SWAPPED"  # the protected commentary a replacement lists under July
REPLACEMENT = "ersatz"  # the folder of replacement content: no manifest lists it before a swap
WATCHED_TOO = {**WATCHED, REPLACEMENT: "replacement"}
CHANGED = "changed since it was approved"  # the loader's refusal of other bytes than approved
# Appended to test_holdout's child hook (child_lock): the lock in force here, in the child too
CHILD_LOCK = '''

# Appended by test_holdout_snapshot.py: the split in force in the test and its pinned document
# metadata, set in the child before the child's own code imports holdout.
if os.environ.get("HOLDOUT_TEST_SPLIT"):
    sys.path.insert(0, os.environ["HOLDOUT_TEST_TOOLS"])
    import holdout as _holdout

    _holdout.SPLIT = _holdout.Path(os.environ["HOLDOUT_TEST_SPLIT"])
    _holdout.DOCUMENTS = json.loads(os.environ["HOLDOUT_TEST_DOCUMENTS"])
    if "_intake_pins" in globals():  # the test's synthetic intake records (conftest.py)
        _holdout.DOCUMENTS.update(_intake_pins())
'''


@pytest.fixture()
def mixed(tmp_path, monkeypatch):
    """test_holdout's installation with every edition of the mixed manifest in the tariff
    database, imported before the watch is armed."""
    setup = installation(tmp_path, monkeypatch, (EARLY, HELD, JAN, JUL, SEALED))
    arm(setup.root)
    yield setup
    disarm()


@pytest.fixture()
def fresh(tmp_path, monkeypatch):
    """test_holdout's installation before July (the permitted editions before it in the tariff
    database), the import's child process watched as well."""
    setup = installation(tmp_path, monkeypatch, (EARLY, JAN))
    setup.child_log = child_watch(tmp_path, monkeypatch, setup.root)
    arm(setup.root)
    yield setup
    disarm()


# --------------------------------------------------------------------------- #
# The seam and what it swaps in
# --------------------------------------------------------------------------- #


def watch(setup: SimpleNamespace, monkeypatch, watched: dict[str, str] = WATCHED_TOO) -> None:
    """Watch `watched` (the replacement's folder too) here and in the import's child process;
    what was seen before, the test's own writes included, is dropped."""
    monkeypatch.setenv("HOLDOUT_TEST_WATCH", json.dumps(_prefixes(setup.root, watched)))
    arm(setup.root, watched)


def protected_commentary(setup: SimpleNamespace, monkeypatch) -> dict:
    """A synthetic commentary of the test family's edition, on disk in that edition's (protected)
    folder and pinned by its SHA-256 (test_holdout.pin_documents), listed by no manifest yet.
    Returns its manifest entry."""
    data = make_pdf(bait(SWAP_MARK, "1. Juli 2026"))
    entry = _document(setup.root, HELD, "commentary_pdf", "Ersatz-Kommentar.pdf", data)
    pin_documents(monkeypatch, setup.tmp, [(entry["sha256"], (HELD,))])
    return entry


def replacement(setup: SimpleNamespace, kind: str, data: bytes) -> dict:
    """A permitted synthetic document in the replacement's folder; returns its manifest entry."""
    name = "Ersatz.xlsx" if kind == "full_list_xlsx" else "Ersatz.pdf"
    return _document(setup.root, REPLACEMENT, kind, name, data)


def replaced(path: Path, edition: str, entry: dict) -> dict:
    """The manifest at `path` with `entry` instead of `edition`'s document of its kind: other
    bytes under a date the operation approved."""
    body = json.loads(path.read_text(encoding="utf-8"))
    if entry["kind"] == "commentary_pdf" and not holdout.effective_dates(entry.get("title")):
        # a permitted commentary entry states its effective date in its title (holdout.Lock.within)
        day = date.fromisoformat(edition)
        stated = f"{day.day}. {holdout._MONTHS[day.month - 1]} {day.year}"
        entry = {**entry, "title": f"Kommentar zu den Änderungen des Anhangs 3 KLV per {stated}"}
        if entry["path"].startswith(f"data/raw/bag/al/{REPLACEMENT}/"):
            # replacement content is permitted: its intake recorded it for this date
            record_intake(entry["sha256"], edition, entry["title"])
    for listed in body["editions"]:
        if listed["effective_date"] == edition:
            listed["documents"] = [
                entry if d["kind"] == entry["kind"] else d for d in listed["documents"]
            ]
    return body


def after_approval(monkeypatch, module, name: str, path: Path, body: dict) -> list[str]:
    """The seam: `module.name`, a function the operation calls after its check and before the
    reader it guards consumes the manifest, writes `body` to `path` on its first call and then
    runs as before. Returns the names of the files it replaced (empty until it has run)."""
    done: list[str] = []
    original = getattr(module, name)

    def seam(*args, **kwargs):
        if not done:
            path.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
            done.append(path.name)
        return original(*args, **kwargs)

    monkeypatch.setattr(module, name, seam)
    return done


def child_lock(setup: SimpleNamespace, monkeypatch) -> None:
    """The lock in force here in the import's child process as well. The child would otherwise
    read the repository's split and pinned metadata; appended to test_holdout's sitecustomize
    hook (child_watch), which runs before the child's own code, this points it at the same files
    as this process (read when this is called: pin first)."""
    hook = setup.tmp / "childhook" / "sitecustomize.py"
    hook.write_text(hook.read_text(encoding="utf-8") + CHILD_LOCK, encoding="utf-8")
    monkeypatch.setenv("HOLDOUT_TEST_TOOLS", str(Path(holdout.__file__).resolve().parent))
    monkeypatch.setenv("HOLDOUT_TEST_SPLIT", str(holdout.SPLIT))
    pins = {str(path): digest for path, digest in holdout.DOCUMENTS.items()}
    monkeypatch.setenv("HOLDOUT_TEST_DOCUMENTS", json.dumps(pins))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tax_points(database: Path, code: str, edition: str) -> list[Decimal]:
    """The tax points the tariff database stores for one position in one edition, by version."""
    db = Database.from_url(f"sqlite:///{database}")
    conn = db.connect(read_only=True)
    try:
        history = manifest_io._eal_history(TariffRepository(conn, db))
    finally:
        conn.close()
    return [v.tax_points for v in history.get(code, []) if v.valid_from.isoformat() == edition]


def stored(database: Path) -> list[str]:
    """The editions in a tariff database, oldest first (none when it does not exist)."""
    if not database.exists():
        return []
    return sorted(edition_import.stored_editions(f"sqlite:///{database}"))


def import_edition(setup: SimpleNamespace, edition: str) -> dict:
    """One import from the browser: the job of `edition`, to its end."""
    started = setup.api.post("/api/v1/imports", json={"edition": edition})
    assert started.status_code == 202, started.text
    return wait_for_job(setup.api)


def stored_job(setup: SimpleNamespace, edition: str) -> dict:
    """The job of `edition` started from the browser, read from the store once it has ended: the
    API serves no job of an edition the manifest in force locks."""
    started = setup.api.post("/api/v1/imports", json={"edition": edition})
    assert started.status_code == 202, started.text
    for _ in range(600):
        with analyst_store.Store(f"sqlite:///{setup.store}") as store:
            job = store.job(started.json()["job_id"])
        if job["status"] != "running":
            return job
        time.sleep(0.1)
    raise AssertionError("the import did not end")


def step(job: dict, name: str) -> dict:
    return next(s for s in job["steps"] if s["step"] == name)


# --------------------------------------------------------------------------- #
# Case A: the manifest changes between the approval and its use
# --------------------------------------------------------------------------- #


def test_the_question_corpus_is_built_from_the_entries_it_approved(mixed, monkeypatch):
    entry = protected_commentary(mixed, monkeypatch)
    body = replaced(mixed.manifest, JUL, entry)
    seam = after_approval(monkeypatch, run_question, "_e5", mixed.manifest, body)
    watch(mixed, monkeypatch)
    loaded = run_question._load(mixed.manifest, editions=[JAN, JUL])
    assert seam, "the manifest was not replaced between the check and the corpus read"
    assert opened("protected") == [], "the corpus read a document only the replacement lists"
    assert opened("control"), "July's approved commentary not seen opened: the detector is blind"
    assert opened("hook-error") == []
    documents = {d.edition: d.sha256 for d in loaded.built.documents}
    assert documents[JUL] == mixed.documents[(JUL, "commentary_pdf")]["sha256"]
    assert [p.passage_id for p in loaded.built.passages if SENTINEL in p.text] == []
    assert embedded_sentinel(mixed.e5) == []


def test_an_agent_run_finishes_on_the_manifest_it_approved(mixed, monkeypatch):
    entry = protected_commentary(mixed, monkeypatch)
    body = replaced(mixed.manifest, JUL, entry)
    seam = after_approval(monkeypatch, run_question, "_e5", mixed.manifest, body)
    watch(mixed, monkeypatch)
    response = ask(mixed, "agent", JAN, JUL)
    assert seam, "the manifest was not replaced between the check and the corpus read"
    assert opened("protected") == [], "the run read a document only the replacement lists"
    assert opened("control") and opened("hook-error") == []
    assert response.status_code == 200, response.text
    sent = json.dumps(mixed.model.requests, ensure_ascii=False)
    assert SENTINEL not in response.text + sent
    assert embedded_sentinel(mixed.e5) == []
    # the next request approves the replacement, whose July lists the protected document
    later = ask(mixed, "agent", JAN, JUL)
    assert opened("protected") == []
    assert outcome(later) == LOCKED, later.text


def test_a_brief_finishes_on_the_manifest_it_approved(mixed, monkeypatch):
    entry = protected_commentary(mixed, monkeypatch)
    approved = sha256(mixed.manifest)
    body = replaced(mixed.manifest, JUL, entry)
    seam = after_approval(monkeypatch, run_question, "_e5", mixed.manifest, body)
    watch(mixed, monkeypatch)
    response = ask(mixed, "brief", JAN, JUL)
    assert seam, "the manifest was not replaced between the brief's check and its corpus read"
    assert opened("protected") == [], "the brief read a document only the replacement lists"
    assert opened("control") and opened("hook-error") == []
    assert response.status_code == 200, response.text
    assert SENTINEL not in response.text
    sources = response.json()["brief"]["sources"]
    listed = {(s["kind"], s["edition"]): s["sha256"] for s in sources}
    assert listed[("commentary_pdf", JUL)] == mixed.documents[(JUL, "commentary_pdf")]["sha256"]
    (record,) = [json.loads(p.read_text(encoding="utf-8")) for p in mixed.runs.glob("*.json")]
    assert record["manifest_sha256"] == approved, "the run names other bytes than it approved"


def test_a_brief_whose_manifest_is_replaced_before_its_comparison_finishes_on_the_approved_one(
    mixed, monkeypatch, capsys
):
    # the comparison takes the brief's approved parse: the manifest is not read again by its path
    entry = protected_commentary(mixed, monkeypatch)
    body = replaced(mixed.manifest, JUL, entry)
    seam = after_approval(monkeypatch, change_brief, "_stored", mixed.manifest, body)
    watch(mixed, monkeypatch)
    argv = ["--manifest", str(mixed.manifest), "--from", JAN, "--to", JUL]
    argv += ["--position", "4700.00", "--format", "json"]
    code = change_brief.main(argv)
    printed = capsys.readouterr()
    assert seam, "the manifest was not replaced between the brief's check and its comparison"
    assert opened("protected") == [], "the brief read a document only the replacement lists"
    assert opened("control"), "July's approved commentary not seen opened: the detector is blind"
    assert opened("hook-error") == []
    assert code == change_brief.EXIT_OK, printed.err
    assert SENTINEL not in printed.out + printed.err
    sources = json.loads(printed.out)["sources"]
    listed = {(s["kind"], s["edition"]): s["sha256"] for s in sources}
    for kind in ("full_list_xlsx", "commentary_pdf"):
        assert listed[(kind, JUL)] == mixed.documents[(JUL, kind)]["sha256"], kind
    # the control: the next brief approves the replacement, whose July lists the protected
    # document, and is refused before it is opened
    assert change_brief.main(argv) == change_brief.EXIT_REFUSED
    assert "locked" in capsys.readouterr().err
    assert opened("protected") == []


def test_an_import_whose_manifest_changes_before_its_child_reads_it_writes_nothing(
    fresh, monkeypatch
):
    other = replacement(fresh, "full_list_xlsx", workbook(JUL, 17.0))
    body = replaced(fresh.manifest, JUL, other)
    seam = after_approval(monkeypatch, edition_import, "import_tariffs", fresh.manifest, body)
    watch(fresh, monkeypatch)
    database = fresh.root / "al.db"
    job = import_edition(fresh, JUL)
    log = fresh.child_log
    assert seam, "the manifest was not replaced between the job's check and its child's read"
    assert child_lines(log, "installed"), "the child's audit hook was not installed"
    assert child_lines(log, "replacement") == [], "the import's child read the replacement"
    assert child_lines(log, "control") == [], "the child read a document after the swap"
    assert opened("replacement") == [] and opened("protected") == []
    assert child_lines(log, "hook-error") == [] and opened("hook-error") == []
    assert (job["status"], step(job, "tariffs")["status"]) == ("failed", "failed"), steps_of(job)
    assert CHANGED in step(job, "tariffs")["detail"]
    assert stored(database) == [EARLY, JAN] and tax_points(database, "4700", JUL) == []
    assert fresh.api.get("/api/v1/comparisons").json() == []
    # the control: a job that approves the replaced manifest imports what it lists, and the
    # child's detector sees the replacement read
    again = import_edition(fresh, JUL)
    assert again["status"] == "done", steps_of(again)
    assert child_lines(log, "replacement"), "no replacement seen read: the detector is blind"
    assert tax_points(database, "4700", JUL) == [Decimal("17.0")]


@pytest.mark.parametrize("child", ["split-in-force", "repository-split"])
def test_an_import_whose_manifest_lists_a_protected_document_before_its_child_reads_it(
    fresh, monkeypatch, child
):
    # split-in-force: the child under the lock in force here, as in an installation, where both
    # read one split; repository-split: the child under another lock than its parent (the
    # repository's split, which does not pin the synthetic document): only the approved SHA-256
    # keeps the replacement out there
    entry = protected_commentary(fresh, monkeypatch)
    if child == "split-in-force":
        child_lock(fresh, monkeypatch)
    body = replaced(fresh.manifest, JUL, entry)
    seam = after_approval(monkeypatch, edition_import, "import_tariffs", fresh.manifest, body)
    watch(fresh, monkeypatch)
    job = stored_job(fresh, JUL)  # July is locked once the replacement is in force
    log = fresh.child_log
    assert seam, "the manifest was not replaced between the job's check and its child's read"
    assert child_lines(log, "installed"), "the child's audit hook was not installed"
    assert child_lines(log, "protected") == [], "the import's child read the protected document"
    assert opened("protected") == [], "the API process read the protected document"
    assert child_lines(log, "hook-error") == [] and opened("hook-error") == []
    assert (job["status"], step(job, "tariffs")["status"]) == ("failed", "failed"), steps_of(job)
    assert SENTINEL not in json.dumps(job)
    assert stored(fresh.root / "al.db") == [EARLY, JAN]
    assert holding_sentinel(fresh.root / "al.db", fresh.store) == []
    if child == "split-in-force":  # the control: the child does hold this process's lock
        with pytest.raises(edition_import.ImportFailed, match="test families"):
            edition_import.import_tariffs(fresh.manifest, editions=[HELD])


@pytest.mark.parametrize(
    "case",  # the seam's module and function, the replaced document's kind
    [
        (edition_import, "compare_editions", "full_list_xlsx"),
        (product_index, "ingest", "commentary_pdf"),
    ],
    ids=["comparison", "index"],
)
def test_an_import_finishes_on_its_approval_after_its_child_returns(fresh, monkeypatch, case):
    module, name, kind = case
    # the manifest is replaced after the child imported July: every later step (the comparison,
    # the index, the briefs, the reading) takes the job's approved parse, so the job finishes on
    # the snapshot it approved and nothing the replacement lists is read, in either process
    data = workbook(JUL, 17.0) if kind == "full_list_xlsx" else make_pdf([["Kommentar", "Ersatz"]])
    body = replaced(fresh.manifest, JUL, replacement(fresh, kind, data))
    seam = after_approval(monkeypatch, module, name, fresh.manifest, body)
    watch(fresh, monkeypatch)
    job = import_edition(fresh, JUL)
    log = fresh.child_log
    assert seam, "the manifest was not replaced after the job's child returned"
    assert opened("replacement") == [], "the job read a document only the replacement lists"
    assert child_lines(log, "replacement") == [], "the import's child read the replacement"
    assert opened("hook-error") == [] and child_lines(log, "hook-error") == []
    assert child_lines(log, "control"), "no July document seen read in the child: blind"
    assert job["status"] == "done", steps_of(job)
    assert CHANGED not in json.dumps(job)
    (listed,) = fresh.api.get("/api/v1/comparisons").json()
    with analyst_store.Store(f"sqlite:///{fresh.store}") as store:
        summary = store.comparison(listed["comparison_key"])["summary"]
    sources = {(s["kind"], s["edition"]): s["sha256"] for s in summary["sources"]}
    assert sources[(kind, JUL)] == fresh.documents[(JUL, kind)]["sha256"], sources
    # the control: a reader that approves the replaced manifest reads what it lists
    analyst_provision.originals(fresh.manifest, offline=True)
    assert opened("replacement"), "the replacement's document not seen read: the detector is blind"


def test_the_childs_import_refuses_other_bytes_than_its_parent_approved(fresh, capsys):
    # the child's own flag (--manifest-sha256): a new option, so this test has no run before it
    approved = sha256(fresh.manifest)
    argv = ["--import-only", "--manifest", str(fresh.manifest), "--edition", JUL]
    other = hashlib.sha256(b"other manifest bytes").hexdigest()
    refused = analyst_provision.main([*argv, "--manifest-sha256", other])
    printed = capsys.readouterr()
    assert opened("control") == [] and opened("protected") == []
    assert refused == analyst_provision.EXIT_FAILED and CHANGED in printed.err
    assert stored(fresh.root / "al.db") == [EARLY, JAN]
    imported = analyst_provision.main([*argv, "--manifest-sha256", approved])
    assert imported == analyst_provision.EXIT_OK, capsys.readouterr().err
    assert opened("control") and opened("protected") == []
    assert stored(fresh.root / "al.db") == [EARLY, JAN, JUL]


# --------------------------------------------------------------------------- #
# Case B: startup with a stale start selection
# --------------------------------------------------------------------------- #


def listed_edition(setup: SimpleNamespace, edition: str, *kinds: str) -> dict:
    """`edition` as the served manifest lists it, with only its documents of `kinds` (every
    document when none is named)."""
    body = json.loads(setup.manifest.read_text(encoding="utf-8"))
    entry = next(e for e in body["editions"] if e["effective_date"] == edition)
    documents = [d for d in entry["documents"] if not kinds or d["kind"] in kinds]
    return {"effective_date": edition, "documents": documents}


def start_manifest(setup: SimpleNamespace, name: str, editions: list[dict], **extra) -> Path:
    """A start manifest beside the served one, listing `editions` (and `extra` fields)."""
    body = json.loads(setup.manifest.read_text(encoding="utf-8"))
    path = setup.manifest.with_name(name)
    text = json.dumps({**body, "editions": editions, **extra}, ensure_ascii=False)
    path.write_text(text, encoding="utf-8")
    return path


def recording_download(monkeypatch) -> list[str]:
    """The download as a recording stand-in (no network): every URL it would fetch."""
    fetched: list[str] = []

    def download(url: str, target: Path, sha256: str) -> int:
        fetched.append(url)
        raise analyst_provision.ProvisionError(f"stand-in: {url} would be fetched")

    monkeypatch.setattr(analyst_provision, "download", download)
    return fetched


def provision(setup: SimpleNamespace, start: Path, record: Path) -> int:
    """Startup online (with the recording download) from the served manifest and `start`."""
    argv = ["--manifest", str(setup.manifest), "--start-manifest", str(start)]
    return analyst_provision.main([*argv, "--record", str(record)])


def test_startup_honours_the_full_manifests_decision_before_it_touches_the_workbook(
    fresh, monkeypatch, capsys
):
    # the full manifest lists, under a date the lock by date permits, a workbook and a commentary
    # of the test family's edition (pinned by its SHA-256); the start manifest lists the workbook
    # alone, which its own entries would let through
    share(fresh, monkeypatch, UNRELATED)
    database = stand_in_provisioning(fresh, monkeypatch)
    workbook_only = listed_edition(fresh, UNRELATED, "full_list_xlsx")
    start = start_manifest(fresh, "stale-start.json", [workbook_only])
    fetched = recording_download(monkeypatch)
    record = fresh.tmp / "provision.json"
    code = provision(fresh, start, record)
    printed = capsys.readouterr()
    assert opened("protected") == [], "startup opened the stale selection's workbook"
    assert opened("hook-error") == []
    assert fetched == [], "startup fetched a document"
    assert code == analyst_provision.EXIT_FAILED, printed.out
    assert UNRELATED in printed.err and SENTINEL not in printed.out + printed.err
    assert not database.exists() and not record.exists()


def test_a_start_selection_that_agrees_with_the_full_manifest_still_starts(
    fresh, monkeypatch, capsys
):
    share(fresh, monkeypatch, UNRELATED)  # the full manifest locks that date, the start skips it
    database = stand_in_provisioning(fresh, monkeypatch)
    start = start_manifest(fresh, "start.json", [listed_edition(fresh, JAN)])
    fetched = recording_download(monkeypatch)
    record = fresh.tmp / "provision.json"
    code = provision(fresh, start, record)
    printed = capsys.readouterr()
    assert code == analyst_provision.EXIT_OK, printed.err
    assert opened("protected") == [] and fetched == []
    assert opened("control"), "no July document seen hashed: the detector would be blind"
    assert stored(database) == [JAN]
    kept = json.loads(record.read_text(encoding="utf-8"))
    assert kept["manifest_sha256"] == sha256(fresh.manifest)


@pytest.mark.parametrize("stale", ["unlisted-document", "unlisted-date", "unlisted-supporting"])
def test_a_start_selection_the_full_manifest_does_not_list_is_refused(
    fresh, monkeypatch, capsys, stale
):
    database = stand_in_provisioning(fresh, monkeypatch)
    january = listed_edition(fresh, JAN)
    extra: dict = {}
    if stale == "unlisted-document":  # January's date, another workbook
        data = workbook(JAN, 30.0)
        other = _document(fresh.root, JAN, "full_list_xlsx", "Andere Liste.xlsx", data)
        editions, named = [{"effective_date": JAN, "documents": [other]}], other["path"]
    elif stale == "unlisted-date":  # a date the full manifest does not list
        day = "2026-03-03"
        book = _document(fresh.root, day, "full_list_xlsx", "Liste.xlsx", workbook(JAN, 30.0))
        editions, named = [january, {"effective_date": day, "documents": [book]}], day
    else:  # an undated supporting document the full manifest does not list
        data = make_pdf([["Handbuch zur Analysenliste", "Synthetische Ausgabe"]])
        handbook = _document(fresh.root, "supporting", "handbook_pdf", "Handbuch.pdf", data)
        editions, named = [january], handbook["path"]
        extra = {"supporting_documents": [handbook]}
    start = start_manifest(fresh, "stale-start.json", editions, **extra)
    fetched = recording_download(monkeypatch)
    record = fresh.tmp / "provision.json"
    code = provision(fresh, start, record)
    printed = capsys.readouterr()
    assert code == analyst_provision.EXIT_FAILED, printed.out
    assert named in printed.err
    assert fetched == []
    assert not database.exists() and not record.exists()


@pytest.mark.parametrize("which", ["start", "full"])
def test_startup_uses_the_manifests_it_approved(fresh, monkeypatch, capsys, which):
    database = stand_in_provisioning(fresh, monkeypatch)
    start = start_manifest(fresh, "start.json", [listed_edition(fresh, JAN)])
    approved = sha256(fresh.manifest)
    if which == "start":  # replaced between the originals and the database step
        entry = replacement(fresh, "full_list_xlsx", workbook(JAN, 30.0))
        target, seam_at = start, "e5_model"
        body = replaced(start, JAN, entry)
    else:  # replaced between the approval and the originals step
        entry = replacement(fresh, "commentary_pdf", make_pdf([["Kommentar", "Ersatz"]]))
        target, seam_at = fresh.manifest, "originals"
        body = replaced(fresh.manifest, JUL, entry)
    seam = after_approval(monkeypatch, analyst_provision, seam_at, target, body)
    watch(fresh, monkeypatch)
    fetched = recording_download(monkeypatch)
    record = fresh.tmp / "provision.json"
    code = provision(fresh, start, record)
    printed = capsys.readouterr()
    assert seam, "the manifest was not replaced after the startup's approval"
    assert opened("replacement") == [], "startup read a document only the replacement lists"
    assert opened("hook-error") == [] and fetched == []
    if which == "start":
        assert code == analyst_provision.EXIT_FAILED, printed.out
        assert CHANGED in printed.err
        assert stored(database) == [] and not record.exists()
    else:
        assert code == analyst_provision.EXIT_OK, printed.err
        assert stored(database) == [JAN]
        kept = json.loads(record.read_text(encoding="utf-8"))
        assert kept["manifest_sha256"] == approved
        july = {(o["edition"], o["kind"]): o["sha256"] for o in kept["originals"]}
        assert july[(JUL, "commentary_pdf")] == fresh.documents[(JUL, "commentary_pdf")]["sha256"]
    # the control: what the replacement lists is read once a run approves it
    analyst_provision.originals(target, offline=True)
    assert opened("replacement"), "the replacement's document not seen read: the detector is blind"


# --------------------------------------------------------------------------- #
# The product index's sources, from the approved parse
# --------------------------------------------------------------------------- #


def test_the_index_lists_the_same_sources_from_the_approved_parse(fresh):
    # product_index.ingest builds its sources from the approved parse (sources_from_parsed);
    # sources_from_manifest, which reads the file, stays the definition of what an AL manifest
    # lists, its dates included: both must list the same sources
    parsed, root = manifest_io._load(fresh.manifest)
    for kinds in (("commentary_pdf",), tuple(pi._KIND_ROLES)):
        from_file = pi.sources_from_manifest(fresh.manifest, kinds=kinds)
        assert from_file, "the manifest lists no such document: the comparison is empty"
        assert pi.sources_from_parsed(parsed, root, kinds=kinds) == from_file
