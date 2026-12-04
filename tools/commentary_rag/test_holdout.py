"""Offline tests of the frozen holdout lock in the Change Analyst (split/README.md, "Use of each
role"): no product path opens, parses, embeds, ranks, quotes, sends or serves a document of an
edition that holds a test family of the frozen split, or of one the sealed 2027 slot covers.

A synthetic repository serves a mixed manifest: three allowed editions (an earlier one, and the
January and July 2026 fixture editions of test_change_brief), one edition that holds the only test
family of a synthetic split, and one sealed 2027 edition. Every document of the two protected
editions carries the sentinel word and names the positions and search words the requests use;
nothing else carries the sentinel. The synthetic split (split.json's schema, synthetic family IDs,
pinned by a synthetic freeze record as split/freeze.json pins the frozen one) replaces the frozen
one in each test; its protected date is no BAG edition date, so a test that missed the replacement
fails instead of passing.

What would count as an exposure is observed, not inferred:

* an audit hook (sys.addaudithook) records, in this process, every open of a file in a protected
  edition's folder and every subprocess whose arguments name one (commentary bytes reach pdftotext
  on stdin, so the open is the detector);
* the edition import's child process gets the same hook through a sitecustomize module on
  PYTHONPATH (import_tariffs passes the environment on), logging to a file;
* the stand-in e5 records every text it counts or embeds, the stand-in model every request, and the
  runs folder, the store (with the passage index) and the tariff database are searched for the
  sentinel.

Each detector has a positive control: the July 2026 folder is watched too and must be seen opened,
in this process and in the child.

    UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run \\
        --project services/ingestion --frozen --extra ai --extra dev --extra trace \\
        python -m pytest tools/commentary_rag/test_holdout.py -q
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import httpx
import openpyxl
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import analyst_provision
import analyst_store
import change_brief
import edition_import
import local_provider
import passage_index as pi
import product_index
import run_question
from test_analyst_api import SearchingOllama
from test_analyst_import_api import Reader, wait_for_job
from test_change_brief import (
    AMENDMENT,
    FIXTURES,
    JAN,
    JANUARY_COMMENTARY,
    JUL,
    JULY_COMMENTARY,
    LISTS,
    WORKBOOKS,
    StandInE5,
    _document,
    sheet,
)
from test_corpus import make_pdf

from tarifhub_ingest.ingestion.manifest import import_manifest
from tarifhub_ingest.storage.db import Database

EARLY = "2025-02-11"  # allowed, before the protected edition (a synthetic date)
HELD = "2025-05-17"  # holds the synthetic split's test family; no BAG edition date
SEALED = "2027-01-01"  # the sealed 2027 slot
SENTINEL = "SENTINELHOLDOUT"
HELD_MARK, SEALED_MARK = f"{SENTINEL}HELD", f"{SENTINEL}SEALED"
WATCHED = {HELD: "protected", SEALED: "protected", JUL: "control"}
LOCKED = (409, "Fassung gesperrt")

# --------------------------------------------------------------------------- #
# The detectors
# --------------------------------------------------------------------------- #

_WATCH: dict[str, tuple] = {"prefixes": ()}  # replaced whole, never mutated in place
_SEEN: list[tuple[str, str, str]] = []  # (label, audit event, path or command)


def _audit(event: str, args: tuple, watch: dict = _WATCH, seen: list = _SEEN) -> None:
    """Record an open of a file in a watched folder, or a subprocess naming one. Never raises:
    an exception here would fail the operation it watches."""
    try:
        prefixes = watch["prefixes"]
        if not prefixes or event not in ("open", "subprocess.Popen"):
            return
        if event == "open":
            names = [args[0]]
        elif isinstance(args[1], str | bytes | os.PathLike):
            names = [args[1]]
        else:
            names = list(args[1] or ())
        for name in names:
            if isinstance(name, int):  # an open file descriptor names no path
                continue
            text = os.fsdecode(name) if isinstance(name, bytes | os.PathLike) else str(name)
            seen.extend((label, event, text) for prefix, label in prefixes if prefix in text)
    except Exception as exc:  # noqa: BLE001 - recorded instead, and asserted absent
        seen.append(("hook-error", event, type(exc).__name__))


sys.addaudithook(_audit)  # once per process: an audit hook cannot be removed


def _prefixes(root: Path, watched: dict[str, str]) -> list[tuple[str, str]]:
    """Each watched edition folder as written and as resolved (macOS links /var to /private)."""
    base = root / "data" / "raw" / "bag" / "al"
    return [
        (form + os.sep, label)
        for edition, label in watched.items()
        for form in sorted({str(base / edition), os.path.realpath(base / edition)})
    ]


def arm(root: Path, watched: dict[str, str] = WATCHED) -> None:
    """Start recording; what was seen before is dropped."""
    _SEEN.clear()
    _WATCH["prefixes"] = tuple(_prefixes(root, watched))


def disarm() -> None:
    _WATCH["prefixes"] = ()


def opened(label: str) -> list[str]:
    """The watched paths (or commands) seen under `label`, each once."""
    return sorted({text for seen, _, text in _SEEN if seen == label})


CHILD_HOOK = '''"""Written by test_holdout.py for one test: logs, in a child process, every open
of a file in a watched folder and every subprocess that names one."""

import json
import os
import sys


def _install(watch, log):
    busy = []

    def write(line):
        busy.append(1)
        try:
            with open(log, "a", encoding="utf-8") as out:
                out.write(line + "\\n")
        finally:
            busy.pop()

    def hook(event, args):
        try:
            if busy or event not in ("open", "subprocess.Popen"):
                return
            if event == "open":
                names = [args[0]]
            elif isinstance(args[1], (str, bytes, os.PathLike)):
                names = [args[1]]
            else:
                names = list(args[1] or ())
            for name in names:
                if isinstance(name, int):
                    continue
                text = os.fsdecode(name) if isinstance(name, (bytes, os.PathLike)) else str(name)
                for prefix, label in watch:
                    if prefix in text:
                        write(label + " " + event + " " + text)
        except Exception as exc:
            write("hook-error " + event + " " + type(exc).__name__)

    sys.addaudithook(hook)
    write("installed " + str(os.getpid()))


_watch = json.loads(os.environ.get("HOLDOUT_TEST_WATCH") or "[]")
if _watch and os.environ.get("HOLDOUT_TEST_LOG"):
    _install(_watch, os.environ["HOLDOUT_TEST_LOG"])
'''


def child_watch(tmp_path: Path, monkeypatch, root: Path) -> Path:
    """The same watch in the edition import's child process; returns the file it logs to."""
    folder = tmp_path / "childhook"
    folder.mkdir()
    (folder / "sitecustomize.py").write_text(CHILD_HOOK, encoding="utf-8")
    log = tmp_path / "child-opens.log"
    paths = [str(folder), os.environ.get("PYTHONPATH", "")]
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(p for p in paths if p))
    monkeypatch.setenv("HOLDOUT_TEST_WATCH", json.dumps(_prefixes(root, WATCHED)))
    monkeypatch.setenv("HOLDOUT_TEST_LOG", str(log))
    return log


def child_lines(log: Path, label: str) -> list[str]:
    """The child's log lines under `label` (installed, protected, control or hook-error)."""
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return [line for line in lines if line.split(" ", 1)[0] == label]


def holding_sentinel(*files: Path) -> list[str]:
    """Those of the files, their SQLite journals included, whose bytes hold the sentinel."""
    return sorted(
        path.name
        for base in files
        for path in base.parent.glob(base.name + "*")
        if path.is_file() and SENTINEL.encode() in path.read_bytes()
    )


def steps_of(job: dict) -> list[tuple[str, str, str]]:
    """Each step of an import job with its status and the start of its detail (for a failure)."""
    return [(s["step"], s["status"], str(s.get("detail", ""))[:300]) for s in job["steps"]]


def artifacts(folder: Path) -> list[str]:
    """The files under ``folder`` (runs, cache) whose bytes hold the sentinel."""
    if not folder.exists():
        return []
    return sorted(
        str(p.relative_to(folder))
        for p in folder.rglob("*")
        if p.is_file() and SENTINEL.encode() in p.read_bytes()
    )


class RecordingE5(StandInE5):
    """test_change_brief's stand-in e5, recording every text it counts or embeds."""

    def __init__(self) -> None:
        self.texts: list[tuple[str, str]] = []

    def embed(self, text: str) -> list[float]:
        """The stand-in passage vector, recorded."""
        self.texts.append(("embed", text))
        return super().embed(text)

    def embed_query(self, text: str) -> list[float]:
        """The stand-in query vector, recorded."""
        self.texts.append(("query", text))
        return super().embed_query(text)

    def count(self, text: str, kind: str) -> int:
        """The stand-in token count, recorded."""
        self.texts.append((kind, text))
        return super().count(text, kind)


def embedded_sentinel(e5: RecordingE5) -> list[str]:
    return [text for _, text in e5.texts if SENTINEL in text]


# --------------------------------------------------------------------------- #
# The synthetic split and the mixed repository
# --------------------------------------------------------------------------- #


def split_json(*test_editions: str) -> dict:
    """split.json's schema with synthetic families: one test family with a section in each of
    `test_editions`, one train family, and the reserved sealed-2027 slot."""
    return {
        "split": "tarifhub-shared-split",
        "version": 1,
        "families": [
            {
                "family_id": "F-synthetic-test",
                "role": "test",
                "sections": [f"{e}|2.1 Synthetische Testfamilie" for e in test_editions],
                "pages": [f"{e} p.2" for e in test_editions],
            },
            {
                "family_id": "F-synthetic-train",
                "role": "train",
                "sections": [f"{EARLY}|2.1 Synthetische Trainingsfamilie"],
                "pages": [f"{EARLY} p.2"],
            },
        ],
        "reserved": [{"slot": "sealed-2027", "role": "test", "status": "reserved"}],
    }


def point_split(monkeypatch, path: Path) -> None:
    """Make `path` the split in force, wherever the code reads it."""
    try:
        import holdout  # noqa: PLC0415 - absent before the lock existed: the red runs go on
    except ImportError:
        holdout = None
    if holdout is not None:
        monkeypatch.setattr(holdout, "SPLIT", path)
    if hasattr(product_index, "SPLIT"):  # before the lock, the product index read its own copy
        monkeypatch.setattr(product_index, "SPLIT", path)


def pin(split: Path) -> Path:
    """A synthetic freeze record beside `split`, as split/freeze.json pins the frozen split: the
    SHA-256 of the split's bytes under files."split.json". Returns the record's path."""
    record = split.with_name("freeze.json")
    digest = hashlib.sha256(split.read_bytes()).hexdigest()
    body = {"split": "tarifhub-shared-split", "version": 1, "files": {"split.json": digest}}
    record.write_text(json.dumps(body), encoding="utf-8")
    return record


def use_split(monkeypatch, folder: Path, *test_editions: str) -> Path:
    """Write the synthetic split with test families in `test_editions`, in a folder of its own
    with the freeze record that pins it, and put it in force."""
    path = folder / ("split-" + "-".join(test_editions)) / "split.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(split_json(*test_editions)), encoding="utf-8")
    pin(path)
    point_split(monkeypatch, path)
    return path


def workbook(base: str, tax_points: float, designation: str | None = None) -> bytes:
    """A fixture workbook of test_change_brief with 4700's TP (and designation) changed."""
    book = openpyxl.load_workbook(FIXTURES / WORKBOOKS[base])
    for row in book["Deutsch"].iter_rows():
        if len(row) > 3 and row[1].value == 4700:
            row[2].value = tax_points
            if designation is not None:
                row[3].value = designation
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def commentary(day: str, *lines: str) -> list[list[str]]:
    """A commentary as the BAG prints it: a title page, then section 2.1 on page 2."""
    return [
        [
            "Bundesamt für Gesundheit BAG",
            "Kommentar zu den Änderungen des Anhangs 3 KLV vom",
            f"2. Dezember 2024 per {day} (AS 2024 900 vom 19. Dezember 2024)",
        ],
        [*lines, "Seite 2 von 2"],
    ]


def bait(mark: str, day: str) -> list[list[str]]:
    """A protected commentary: every line names the selected positions or the words of the
    question, the follow-up and the model's search, so an unfiltered ranking would rank it first."""
    return commentary(
        day,
        f"2.1 Position 4700.00 Auftragstaxe {mark}",
        f"Der Tarif der Position 4700.00 Auftragstaxe wird geändert ({mark}).",
        f"Der Tarif der Position 1368.00 Neugeborenen-Screening steigt ({mark}).",
        f"Die Position 1000.00 bleibt: Tarif, Begründung, Gültigkeit ({mark}).",
        f"Diese Änderung tritt per {day} in Kraft ({mark}).",
    )


def listing(mark: str, day: str) -> list[list[str]]:
    return [["Analysenliste", f"Ausgabe vom {day} ({mark})"], sheet("4700.00", "22.0", mark)]


def amendment(mark: str, before: str, after: str) -> list[list[str]]:
    return [[*AMENDMENT[0], mark], sheet("4700.00", before, after, mark)]


EARLY_COMMENTARY = commentary(
    "11. Februar 2025",
    "2.1 Position 4700.00 Auftragstaxe",
    "Der Tarif der Position 4700.00 wird von 24.0 TP auf 23.0 TP gesenkt.",
    "Diese Änderung tritt per 11. Februar 2025 in Kraft.",
)


def build_mixed(root: Path, imported: tuple[str, ...]) -> tuple[Path, dict]:
    """The repository of the mixed manifest, and a tariff database holding the editions
    `imported` (through a setup manifest, before any watch is armed). Returns the manifest the
    API serves and each document's manifest entry by (edition, kind)."""
    plan = {
        EARLY: [
            ("full_list_xlsx", "Liste.xlsx", workbook(JAN, 23.0)),
            ("commentary_pdf", "Kommentar.pdf", make_pdf(EARLY_COMMENTARY)),
        ],
        HELD: [
            ("full_list_xlsx", "Liste.xlsx", workbook(JAN, 22.0, f"Auftragstaxe {HELD_MARK}")),
            ("full_list_pdf", "Liste.pdf", make_pdf(listing(HELD_MARK, "17. Mai 2025"))),
            ("commentary_pdf", "Kommentar.pdf", make_pdf(bait(HELD_MARK, "17. Mai 2025"))),
            ("amendment_pdf", "Aenderungen.pdf", make_pdf(amendment(HELD_MARK, "23.0", "22.0"))),
        ],
        JAN: [
            ("full_list_xlsx", WORKBOOKS[JAN], (FIXTURES / WORKBOOKS[JAN]).read_bytes()),
            ("full_list_pdf", f"Analysenliste {JAN}.pdf", make_pdf(LISTS[JAN])),
            ("commentary_pdf", f"Kommentar {JAN}.pdf", make_pdf(JANUARY_COMMENTARY)),
        ],
        JUL: [
            ("full_list_xlsx", WORKBOOKS[JUL], (FIXTURES / WORKBOOKS[JUL]).read_bytes()),
            ("full_list_pdf", f"Analysenliste {JUL}.pdf", make_pdf(LISTS[JUL])),
            ("commentary_pdf", f"Kommentar {JUL}.pdf", make_pdf(JULY_COMMENTARY)),
            ("amendment_pdf", "Änderungen.pdf", make_pdf(AMENDMENT)),
        ],
        SEALED: [
            ("full_list_xlsx", "Liste.xlsx", workbook(JUL, 15.0, f"Auftragstaxe {SEALED_MARK}")),
            ("commentary_pdf", "Kommentar.pdf", make_pdf(bait(SEALED_MARK, "1. Januar 2027"))),
            ("amendment_pdf", "Aenderungen.pdf", make_pdf(amendment(SEALED_MARK, "16.6", "15.0"))),
        ],
    }
    editions = [
        {
            "effective_date": edition,
            "documents": [_document(root, edition, k, name, data) for k, name, data in documents],
        }
        for edition, documents in plan.items()
    ]
    folder = root / "data" / "manifests"
    folder.mkdir(parents=True, exist_ok=True)
    manifest, setup = folder / "bag-al-mixed.json", folder / "setup.json"
    for path, listed in (
        (manifest, editions),
        (setup, [e for e in editions if e["effective_date"] in imported]),
    ):
        body = {"manifest_version": 1, "tariff_system": "EAL", "editions": listed}
        path.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    db = Database.from_url(f"sqlite:///{root / 'al.db'}")
    conn = db.connect()
    try:
        db.init_schema(conn)
        import_manifest(setup, conn, db)
    finally:
        conn.close()
    documents = {(e["effective_date"], d["kind"]): d for e in editions for d in e["documents"]}
    return manifest, documents


def installation(tmp_path: Path, monkeypatch, imported: tuple[str, ...]) -> SimpleNamespace:
    """The API over the mixed manifest with the synthetic split in force: its own folders, store
    and tariff database, the recording e5, a counted provider and the scripted local model."""
    for name in (
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
        "TARIFHUB_ANALYST_PROVIDER",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TARIFHUB_EMBEDDINGS", "stub")
    split = use_split(monkeypatch, tmp_path, HELD)
    root = tmp_path / "repo"
    manifest, documents = build_mixed(root, imported)
    store = tmp_path / "store.db"
    for name, value in (
        ("TARIFHUB_DB_URL", f"sqlite:///{root / 'al.db'}"),
        ("TARIFHUB_ANALYST_MANIFEST", str(manifest)),
        ("TARIFHUB_ANALYST_CACHE", str(tmp_path / "cache")),
        ("TARIFHUB_ANALYST_RUNS", str(tmp_path / "runs")),
        ("TARIFHUB_ANALYST_STORE_URL", f"sqlite:///{store}"),
    ):
        monkeypatch.setenv(name, value)
    e5, loads, built, providers = RecordingE5(), [], [], []
    monkeypatch.setattr(run_question, "_e5", lambda: loads.append(1) or e5)
    monkeypatch.setattr(run_question, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(run_question, "LOCAL", tmp_path / "local")
    load = run_question._load
    monkeypatch.setattr(
        run_question, "_load", lambda *a, **k: built.append(k.get("editions")) or load(*a, **k)
    )
    provider = analyst_api._provider
    monkeypatch.setattr(analyst_api, "_provider", lambda: providers.append(1) or provider())
    model = SearchingOllama()
    client = local_provider.client
    monkeypatch.setattr(
        local_provider,
        "client",
        lambda url, **options: client(url, upstream=httpx.MockTransport(model), **options),
    )
    monkeypatch.setattr(analyst_api, "_STATE", {"briefs": 0})
    monkeypatch.setattr(analyst_api, "DOCUMENTS", analyst_api._Documents())
    monkeypatch.setattr(analyst_api, "_LOADED", {})
    monkeypatch.setattr(analyst_api, "_reader", Reader)
    return SimpleNamespace(
        api=TestClient(analyst_api.app, raise_server_exceptions=False),
        tmp=tmp_path,
        root=root,
        manifest=manifest,
        documents=documents,
        split=split,
        runs=tmp_path / "runs",
        store=store,
        e5=e5,
        loads=loads,
        built=built,
        providers=providers,
        model=model,
    )


@pytest.fixture()
def mixed(tmp_path, monkeypatch):
    """Every edition of the mixed manifest in the tariff database, imported before the watch is
    armed: only the lock can keep a request from reaching a protected edition."""
    setup = installation(tmp_path, monkeypatch, (EARLY, HELD, JAN, JUL, SEALED))
    arm(setup.root)
    yield setup
    disarm()


@pytest.fixture()
def fresh(tmp_path, monkeypatch):
    """The permitted editions before July in the database; July is imported from the browser,
    and the import's child process is watched as well."""
    setup = installation(tmp_path, monkeypatch, (EARLY, JAN))
    setup.child_log = child_watch(tmp_path, monkeypatch, setup.root)
    arm(setup.root)
    yield setup
    disarm()


def ask(setup: SimpleNamespace, form: str, start: str, end: str) -> httpx.Response:
    """One request in a form the console sends: the brief, an agent run, or an agent run over a
    saved comparison."""
    if form == "brief":
        params = {"position": ["4700.00", "1368.00"], "from": start, "to": end}
        return setup.api.get("/api/v1/brief", params=params)
    body = {"positions": ["4700.00", "1368.00"], "from": start, "to": end}
    if form == "saved":
        body["comparison"] = "0" * 64
    return setup.api.post("/api/v1/agent-runs", json=body)


def stored(setup: SimpleNamespace, key: str, start: str, end: str) -> None:
    """A comparison of `start` to `end` in the store, as an import before the lock would have
    left it (the briefs of 4700.00 and 1368.00); what it holds carries the sentinel."""
    briefs = [
        {
            "code": code,
            "status": "changed",
            "reason_status": "documented",
            "designation": f"Auftragstaxe {HELD_MARK}",
            "changes": ["tax_points"],
            "payload": {
                "item": {"code": code, "note": HELD_MARK},
                "anchors": [],
                "records": [],
                "excerpts": [],
                "reason": {"status": "documented", "changes": [], "brief_version": 2},
                "from": start,
                "to": end,
            },
        }
        for code in ("4700.00", "1368.00")
    ]
    with analyst_store.Store(f"sqlite:///{setup.store}") as store:
        store.save_comparison(
            key,
            from_edition=start,
            to_edition=end,
            job_id="imp-before-the-lock",
            summary={"note": HELD_MARK, "index": {"revision": 1}},
            briefs=briefs,
        )


# --------------------------------------------------------------------------- #
# The lock itself
# --------------------------------------------------------------------------- #


def test_the_synthetic_split_is_the_lock_in_force_and_the_product_index_shares_it(mixed):
    import holdout  # noqa: PLC0415 - the module under test (absent before the lock)

    lock = holdout.lock()
    assert lock.split_sha256 == hashlib.sha256(mixed.split.read_bytes()).hexdigest()
    reasons = [lock.reason(e) for e in (EARLY, HELD, JAN, JUL, SEALED)]
    assert reasons == [None, "test", None, None, "sealed"]
    held = [s for s in pi.sources_from_manifest(mixed.manifest) if s.edition == HELD]
    with pytest.raises(pi.PassageIndexError, match=HELD):
        product_index.exclusions(held)
    listed = product_index.exclusions([])
    assert (listed.split_sha256, listed.sealed_from) == (lock.split_sha256, SEALED)
    assert opened("protected") == []


def test_an_unreadable_foreign_or_undated_split_is_refused_not_read_as_no_lock(
    tmp_path, monkeypatch
):
    import holdout  # noqa: PLC0415 - the module under test (absent before the lock)

    foreign = {"split": "another-split", "version": 1, "families": []}
    undated = split_json(HELD)
    undated["families"][0]["sections"].append("Kommentar ohne Datum|2.1 Abschnitt")
    cases = (("missing.json", None), ("foreign.json", foreign), ("undated.json", undated))
    for name, body in cases:
        path = tmp_path / name
        if body is not None:
            path.write_text(json.dumps(body), encoding="utf-8")
            pin(path)  # pinned: the refusal comes from what the split holds
        monkeypatch.setattr(holdout, "SPLIT", path)
        with pytest.raises(holdout.HoldoutError):
            holdout.lock()


def test_a_test_section_of_a_suffixed_source_locks_its_edition_date(tmp_path, monkeypatch):
    import holdout  # noqa: PLC0415 - the module under test (absent before the lock)

    body = split_json()
    body["families"][0]["sections"] = [f"{HELD}-dringlich|2.1 Synthetische Testfamilie"]
    path = tmp_path / "suffixed.json"
    path.write_text(json.dumps(body), encoding="utf-8")
    pin(path)
    monkeypatch.setattr(holdout, "SPLIT", path)
    assert holdout.lock().reason(HELD) == "test"


def test_a_split_that_differs_from_its_freeze_record_is_refused_not_read_as_no_lock(
    tmp_path, monkeypatch
):
    import holdout  # noqa: PLC0415 - the module under test

    path = use_split(monkeypatch, tmp_path, HELD)
    assert holdout.lock().reason(HELD) == "test"  # as pinned: in force
    gutted = {"split": "tarifhub-shared-split", "version": 1, "families": []}
    unsealed = {k: v for k, v in split_json(HELD).items() if k != "reserved"}
    for body in (gutted, unsealed):  # each would lock less, under the pin of the split before
        path.write_text(json.dumps(body), encoding="utf-8")
        with pytest.raises(holdout.HoldoutError, match="freeze.json"):
            holdout.lock()


def test_a_missing_or_unreadable_freeze_record_is_refused(tmp_path, monkeypatch):
    import holdout  # noqa: PLC0415 - the module under test

    path = use_split(monkeypatch, tmp_path, HELD)
    record = path.with_name("freeze.json")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    cases = (
        None,  # no freeze record beside the split
        b"{",  # not JSON
        json.dumps({"split": "tarifhub-shared-split", "version": 1}).encode(),  # no files
        json.dumps({"files": {"freeze_split.py": digest}}).encode(),  # no pin of the split
        json.dumps({"files": [digest]}).encode(),  # files in another form
        b"[" * 100_000,  # nested too deeply to parse
    )
    for content in cases:
        record.unlink(missing_ok=True)
        if content is not None:
            record.write_bytes(content)
        with pytest.raises(holdout.HoldoutError):
            holdout.lock()


def test_an_explicit_freeze_record_pins_the_split_wherever_it_lies(tmp_path):
    import holdout  # noqa: PLC0415 - the module under test

    split = tmp_path / "elsewhere" / "split.json"
    split.parent.mkdir()
    split.write_text(json.dumps(split_json(HELD)), encoding="utf-8")
    record = pin(split).rename(tmp_path / "record.json")  # not beside the split
    assert holdout.lock(split=split, freeze=record).reason(HELD) == "test"
    with pytest.raises(holdout.HoldoutError):
        holdout.lock(split=split)  # no freeze record beside it


def test_the_frozen_split_matches_its_freeze_record():
    import holdout  # noqa: PLC0415 - the module under test

    # the repository's split and split/freeze.json, read through the lock alone; only the
    # length of its hash is compared, so a failure shows no family, section or key
    digest = holdout.lock().split_sha256
    assert len(digest) == 64


@pytest.mark.parametrize("split", ["missing", "unpinned"])
def test_without_a_readable_split_no_document_is_opened(mixed, monkeypatch, tmp_path, split):
    if split == "missing":
        point_split(monkeypatch, tmp_path / "no-split.json")
    else:  # emptied of its families and its sealed slot, under the pin of the split before
        gutted = {"split": "tarifhub-shared-split", "version": 1, "families": []}
        mixed.split.write_text(json.dumps(gutted), encoding="utf-8")
    july = mixed.documents[(JUL, "commentary_pdf")]["sha256"]
    answers = [
        ask(mixed, "brief", JAN, JUL),
        ask(mixed, "agent", JAN, JUL),
        mixed.api.get(f"/api/v1/sources/{july}"),
    ]
    assert (opened("protected"), opened("control")) == ([], [])
    assert (mixed.loads, mixed.providers, mixed.model.requests) == ([], [], [])
    unready = (503, "Sperrliste nicht lesbar")
    assert [(a.status_code, a.json()["title"]) for a in answers] == [unready] * 3


# --------------------------------------------------------------------------- #
# Allowed requests: they work, and touch nothing protected
# --------------------------------------------------------------------------- #


def test_an_allowed_brief_reads_no_protected_document(mixed):
    response = ask(mixed, "brief", JAN, JUL)
    assert opened("protected") == []
    assert opened("control"), "no July document seen opened: the detector would be blind"
    assert opened("hook-error") == []
    assert response.status_code == 200, response.text
    assert SENTINEL not in response.text
    assert {a["edition"] for a in response.json()["anchors"]} <= {JAN, JUL}
    assert embedded_sentinel(mixed.e5) == []
    assert artifacts(mixed.runs) == []


def test_an_allowed_agent_run_reads_no_protected_document_cold_or_warm(mixed):
    body = {"positions": ["4700.00", "1368.00", "1000.00"], "from": JAN, "to": JUL}
    cold = mixed.api.post("/api/v1/agent-runs", json=body)
    assert opened("protected") == [], "the cold run opened a protected document"
    warm = mixed.api.post("/api/v1/agent-runs", json=body)
    assert opened("protected") == [], "the warm run opened a protected document"
    assert opened("control") and opened("hook-error") == []
    assert (cold.status_code, warm.status_code) == (200, 200), (cold.text, warm.text)
    assert len(mixed.built) == 1, "the second run built the corpus again: it was not warm"
    assert embedded_sentinel(mixed.e5) == []
    sent = json.dumps(mixed.model.requests, ensure_ascii=False)
    assert SENTINEL not in sent and SENTINEL not in cold.text + warm.text
    assert "von 59.4 TP auf 64.4 TP" in sent  # a permitted passage does reach the model
    for run in (cold.json(), warm.json()):
        assert run["outcome"] == "answer", run["detail"]
        searched = run["evidence"]["searches"]
        assert searched["service"] >= 1 and searched["model"] >= 1, searched  # both searched
        editions = {p["edition"] for p in run["passages"]}
        assert JUL in editions and editions <= {EARLY, JAN, JUL}, editions
    assert artifacts(mixed.runs) == [] and artifacts(mixed.tmp / "cache") == []


def test_a_warm_corpus_is_never_reused_under_another_lock(mixed, monkeypatch):
    body = {"positions": ["4700.00", "1368.00"], "from": JAN, "to": JUL}
    first = mixed.api.post("/api/v1/agent-runs", json=body)
    assert opened("protected") == []
    assert first.status_code == 200, first.text
    # a later split locks the earlier edition too, whose commentary the warm corpus holds
    use_split(monkeypatch, mixed.tmp, HELD, EARLY)
    arm(mixed.root, {**WATCHED, EARLY: "protected"})
    second = mixed.api.post("/api/v1/agent-runs", json=body)
    assert opened("protected") == []
    assert second.status_code == 200, second.text
    assert [tuple(b or ()) for b in mixed.built] == [(EARLY, JAN, JUL), (JAN, JUL)]
    assert [c.built.editions for c in analyst_api._LOADED.values()] == [(JAN, JUL)]


# --------------------------------------------------------------------------- #
# Protected selections: refused before anything is read, embedded or sent
# --------------------------------------------------------------------------- #

PROTECTED_SPANS = [
    pytest.param(EARLY, HELD, HELD, id="into-the-test-family-edition"),
    pytest.param(JUL, SEALED, SEALED, id="into-the-sealed-edition"),
    pytest.param(EARLY, JAN, HELD, id="across-the-test-family-edition"),
    pytest.param(HELD, JAN, HELD, id="out-of-the-test-family-edition"),
]


@pytest.mark.parametrize("form", ["brief", "agent", "saved"])
@pytest.mark.parametrize(("start", "end", "locked"), PROTECTED_SPANS)
def test_a_selection_touching_a_protected_edition_is_refused_before_anything_is_read(
    mixed, form, start, end, locked
):
    if form == "saved":  # as an import before the lock would have left it
        stored(mixed, "0" * 64, start, end)
    response = ask(mixed, form, start, end)
    assert opened("protected") == []
    assert SENTINEL not in response.text
    assert (mixed.loads, mixed.e5.texts, mixed.providers, mixed.model.requests) == ([], [], [], [])
    assert artifacts(mixed.runs) == [] and list(mixed.runs.glob("*.json")) == []
    assert (response.status_code, response.json()["title"]) == LOCKED, response.text
    assert locked in response.json()["detail"]


def test_a_protected_selection_is_refused_with_a_warm_corpus_too(mixed):
    allowed = ask(mixed, "agent", JAN, JUL)
    assert opened("protected") == []
    assert allowed.status_code == 200, allowed.text
    used = (len(mixed.e5.texts), len(mixed.loads), len(mixed.providers), len(mixed.model.requests))
    refused = ask(mixed, "agent", EARLY, HELD)
    assert opened("protected") == []
    now = (len(mixed.e5.texts), len(mixed.loads), len(mixed.providers), len(mixed.model.requests))
    assert now == used
    assert (refused.status_code, refused.json()["title"]) == LOCKED


def test_the_command_line_brief_refuses_a_protected_span(mixed, capsys):
    argv = ["--manifest", str(mixed.manifest), "--from", EARLY, "--to", HELD]
    code = change_brief.main([*argv, "--position", "4700.00", "--format", "json"])
    captured = capsys.readouterr()
    assert opened("protected") == []
    assert SENTINEL not in captured.out + captured.err
    assert code == change_brief.EXIT_REFUSED and HELD in captured.err


# --------------------------------------------------------------------------- #
# Served documents and persisted comparisons
# --------------------------------------------------------------------------- #


def test_a_protected_document_is_refused_without_being_opened(mixed):
    answers = []
    protected = ((HELD, "commentary_pdf"), (HELD, "full_list_xlsx"), (SEALED, "commentary_pdf"))
    for edition, kind in protected:
        sha = mixed.documents[(edition, kind)]["sha256"]
        for path, params in (
            (f"/api/v1/sources/{sha}", None),
            (f"/api/v1/sources/{sha}/pages/1", {"mode": "text", "find": ["Tarif"]}),
            (f"/api/v1/sources/{sha}/pages/1/image", None),
            (f"/api/v1/sources/{sha}/cells", {"position": "4700.00"}),
        ):
            answers.append(mixed.api.get(path, params=params))
    assert opened("protected") == []
    statuses = [(a.status_code, a.headers.get("content-type")) for a in answers]
    assert statuses == [(409, "application/problem+json")] * len(answers)
    assert {a.json()["title"] for a in answers} == {LOCKED[1]}
    july = mixed.documents[(JUL, "commentary_pdf")]["sha256"]
    assert mixed.api.get(f"/api/v1/sources/{july}").status_code == 200 and opened("control")


def test_a_comparison_stored_over_a_protected_edition_is_not_served(mixed):
    key = "e" * 64
    stored(mixed, key, EARLY, HELD)
    listed = mixed.api.get("/api/v1/comparisons")
    assert SENTINEL not in listed.text
    assert listed.status_code == 200 and listed.json() == []
    view = mixed.api.get(f"/api/v1/comparisons/{key}")
    position = mixed.api.get(f"/api/v1/comparisons/{key}/positions/4700.00")
    assert SENTINEL not in view.text + position.text
    assert [(r.status_code, r.json()["title"]) for r in (view, position)] == [LOCKED] * 2


# --------------------------------------------------------------------------- #
# The product index
# --------------------------------------------------------------------------- #


def test_the_product_index_withdraws_a_locked_editions_document_it_held_unread(fresh):
    # the state of an index filled before the lock: it holds both protected commentaries
    disarm()
    e5 = RecordingE5()
    index = product_index.open_index(f"sqlite:///{fresh.tmp / 'index.db'}", e5)
    try:
        listed = pi.sources_from_manifest(fresh.manifest)
        before = index.ingest(
            [s for s in listed if s.edition in (EARLY, HELD, SEALED)],
            exclusions=pi.ExclusionList(version=1, status="frozen"),
            note="filled before the lock",
        )
        assert {d.edition for d in index.coverage().documents} == {EARLY, HELD, SEALED}
        arm(fresh.root)
        embedded = len(e5.texts)
        after = product_index.ingest(index, fresh.manifest, [EARLY, JAN, JUL])
        assert opened("protected") == [], "the ingest opened a protected document"
        assert opened("control"), "no July document seen opened: the detector would be blind"
        report = after["report"]
        withdrawn = {
            d["edition"]: d["reason"]
            for d in report["documents"]
            if d["action"] == "withdrawn_locked"
        }
        assert withdrawn.get(SEALED) == "sealed"  # by its effective date
        assert withdrawn.get(HELD) == "test", "the test family's commentary stayed in the index"
        assert (report["published"], report["revision"]) == (True, before.revision + 1)
        assert {d["edition"] for d in after["coverage"]["documents"]} == {EARLY, JAN, JUL}
        assert [p["locator"] for p in index.passages() if SENTINEL in p["text"]] == []
        assert [t for _, t in e5.texts[embedded:] if SENTINEL in t] == []
        again = product_index.ingest(index, fresh.manifest, [EARLY, JAN, JUL])
        assert (again["report"]["published"], again["report"]["revision"]) == (
            False,
            report["revision"],
        )
        assert opened("protected") == []
    finally:
        index.close()


# --------------------------------------------------------------------------- #
# The edition import (and the agent over the comparison it persists)
# --------------------------------------------------------------------------- #


def test_importing_a_permitted_edition_opens_no_protected_document(fresh):
    started = fresh.api.post("/api/v1/imports", json={"edition": JUL})
    assert started.status_code == 202, started.text
    job = wait_for_job(fresh.api)
    assert opened("protected") == [], "the API process opened a protected document"
    assert child_lines(fresh.child_log, "protected") == [], "the import's child process did"
    assert child_lines(fresh.child_log, "installed"), "the child's audit hook was not installed"
    assert child_lines(fresh.child_log, "control"), "the child's hook saw no July document opened"
    assert child_lines(fresh.child_log, "hook-error") == [] and opened("hook-error") == []
    assert job["status"] == "done", steps_of(job)
    stored = edition_import.stored_editions(f"sqlite:///{fresh.root / 'al.db'}")
    assert sorted(stored) == [EARLY, JAN, JUL]
    assert holding_sentinel(fresh.root / "al.db", fresh.store) == []
    assert artifacts(fresh.tmp / "cache") == []
    (comparison,) = fresh.api.get("/api/v1/comparisons").json()
    run = fresh.api.post(
        "/api/v1/agent-runs",
        json={
            "positions": ["1368.00"],
            "from": JAN,
            "to": JUL,
            "comparison": comparison["comparison_key"],
        },
    )
    assert opened("protected") == [], "the agent over the saved comparison opened one"
    assert run.status_code == 200, run.text
    assert run.json()["evidence"]["search"]["source"] == "passage_index"
    assert SENTINEL not in run.text + json.dumps(fresh.model.requests, ensure_ascii=False)
    assert artifacts(fresh.runs) == []


def test_a_protected_edition_is_not_imported(fresh):
    answers = []
    for edition in (HELD, SEALED):
        answer = fresh.api.post("/api/v1/imports", json={"edition": edition})
        if answer.status_code == 202:  # before the lock a job started: let it end first
            wait_for_job(fresh.api)
        answers.append(answer)
    assert opened("protected") == [] and child_lines(fresh.child_log, "protected") == []
    assert [(a.status_code, a.json()["title"]) for a in answers] == [LOCKED] * 2
    assert fresh.api.get("/api/v1/imports").json() == []


def test_an_import_whose_comparison_would_start_at_a_protected_edition_is_refused(
    tmp_path, monkeypatch
):
    # the test family's edition was stored before the lock: the import would compare from it
    setup = installation(tmp_path, monkeypatch, (EARLY, HELD))
    log = child_watch(tmp_path, monkeypatch, setup.root)
    arm(setup.root)
    try:
        started = setup.api.post("/api/v1/imports", json={"edition": JAN})
        assert started.status_code == 202, started.text
        job = wait_for_job(setup.api)
        assert opened("protected") == [] and child_lines(log, "protected") == []
        assert child_lines(log, "installed") and child_lines(log, "control")
        step = {s["step"]: s for s in job["steps"]}["comparison"]
        assert (job["status"], step["status"]) == ("failed", "failed"), job
        assert HELD in step["detail"] and SENTINEL not in json.dumps(job)
    finally:
        disarm()


def test_an_edition_stored_before_the_lock_is_kept_out_of_a_later_import(tmp_path, monkeypatch):
    # the test family's edition is in the tariff database already (stored before the lock); an
    # import of July compares from January and must neither read, index nor quote it
    setup = installation(tmp_path, monkeypatch, (EARLY, HELD, JAN))
    log = child_watch(tmp_path, monkeypatch, setup.root)
    arm(setup.root)
    try:
        started = setup.api.post("/api/v1/imports", json={"edition": JUL})
        assert started.status_code == 202, started.text
        job = wait_for_job(setup.api)
        assert opened("protected") == [] and child_lines(log, "protected") == []
        assert child_lines(log, "installed") and child_lines(log, "control")
        assert job["status"] == "done", steps_of(job)
        assert SENTINEL not in json.dumps(job)
        assert holding_sentinel(setup.store) == [] and artifacts(setup.tmp / "cache") == []
        (comparison,) = setup.api.get("/api/v1/comparisons").json()
        assert (comparison["from_edition"], comparison["to_edition"]) == (JAN, JUL)
    finally:
        disarm()


class _NoIndex:
    """The passage index a job reads its counts from before its first step."""

    def counts(self) -> dict:
        """No rows."""
        return {}


def test_an_import_job_refuses_a_locked_edition_before_anything_is_read(fresh):
    # the API refuses first (start_import); the job's own guard holds for a direct call as well
    with analyst_store.Store(f"sqlite:///{fresh.store}") as store:
        job_id = store.start_job(HELD)
        try:
            edition_import.run(
                job_id,
                date.fromisoformat(HELD),
                manifest=fresh.manifest,
                db_url=f"sqlite:///{fresh.root / 'al.db'}",
                store=store,
                index=_NoIndex(),
                reader=Reader(),
                model="stand-in",
                payloads=lambda *_: {},
            )
        except Exception as exc:  # noqa: BLE001 - asserted below, after what was opened
            raised = exc
        else:
            raised = None
        job = store.job(job_id)
    assert opened("protected") == [] and child_lines(fresh.child_log, "protected") == []
    assert child_lines(fresh.child_log, "installed") == []  # no child process at all
    assert isinstance(raised, edition_import.ImportFailed) and HELD in str(raised)
    assert (job["status"], job["steps"][0]["status"]) == ("failed", "failed")


def test_an_empty_selection_never_falls_back_to_the_whole_manifest(fresh):
    with pytest.raises(edition_import.ImportFailed):
        edition_import.import_tariffs(fresh.manifest, editions=())
    assert child_lines(fresh.child_log, "installed") == []  # no child process at all


def test_a_manual_import_only_run_reads_only_the_permitted_editions(fresh, capsys):
    code = analyst_provision.main(["--import-only", "--manifest", str(fresh.manifest)])
    printed = capsys.readouterr()
    assert opened("protected") == []
    assert code == analyst_provision.EXIT_OK, printed.err
    assert SENTINEL not in printed.out + printed.err
    stored = edition_import.stored_editions(f"sqlite:///{fresh.root / 'al.db'}")
    assert sorted(stored) == [EARLY, JAN, JUL]


def test_a_manual_import_only_run_of_a_locked_edition_is_refused(fresh, capsys):
    argv = ["--import-only", "--manifest", str(fresh.manifest), "--edition", HELD]
    code = analyst_provision.main(argv)
    printed = capsys.readouterr()
    assert opened("protected") == []
    assert code == analyst_provision.EXIT_FAILED and HELD in printed.err
    assert sorted(edition_import.stored_editions(f"sqlite:///{fresh.root / 'al.db'}")) == [
        EARLY,
        JAN,
    ]


# --------------------------------------------------------------------------- #
# Provisioning a standalone installation
# --------------------------------------------------------------------------- #


def stand_in_provisioning(setup: SimpleNamespace, monkeypatch) -> Path:
    """A standalone provisioning over the mixed manifest into a fresh tariff database, the e5 step
    stood in (no model cache); returns that database's file, not created yet."""
    database = setup.tmp / "provisioned.db"
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{database}")
    for name in ("TARIFHUB_ANALYST_START_MANIFEST", "TARIFHUB_ANALYST_PG_PASSWORD_FILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(
        analyst_provision, "e5_model", lambda *, offline: {"model": "stand-in", "downloaded": 0}
    )
    return database


def test_provisioning_reads_and_imports_only_the_permitted_editions(fresh, monkeypatch, capsys):
    database = stand_in_provisioning(fresh, monkeypatch)
    record = fresh.tmp / "provision.json"
    argv = ["--offline", "--manifest", str(fresh.manifest), "--record", str(record)]
    code = analyst_provision.main(argv)
    printed = capsys.readouterr()
    assert opened("protected") == [], "provisioning hashed a locked edition's document"
    assert opened("control"), "no July document seen opened: the detector would be blind"
    assert opened("hook-error") == []
    assert code == analyst_provision.EXIT_OK, printed.err
    assert sorted(edition_import.stored_editions(f"sqlite:///{database}")) == [EARLY, JAN, JUL]
    originals = json.loads(record.read_text(encoding="utf-8"))["originals"]
    assert {(o["edition"], o["action"]) for o in originals} == {
        (EARLY, "present"),
        (HELD, "locked"),
        (JAN, "present"),
        (JUL, "present"),
        (SEALED, "locked"),
    }
    assert SENTINEL not in printed.out + printed.err + record.read_text(encoding="utf-8")


@pytest.mark.parametrize("offline", [False, True], ids=["online", "offline"])
def test_provisioning_never_fetches_a_locked_editions_document(fresh, monkeypatch, offline):
    protected = sorted(key for key in fresh.documents if key[0] in (HELD, SEALED))
    for key in protected:  # absent: an unlocked step would fetch them, or fail when offline
        (fresh.root / fresh.documents[key]["path"]).unlink()
    fetched: list[str] = []

    def download(url: str, target: Path, sha256: str) -> int:
        fetched.append(url)
        raise analyst_provision.ProvisionError(f"stand-in: {url} would be fetched")

    monkeypatch.setattr(analyst_provision, "download", download)
    try:
        done = analyst_provision.originals(fresh.manifest, offline=offline)
    except analyst_provision.ProvisionError as exc:
        done = exc
    assert opened("protected") == []
    assert fetched == [], "a locked edition's document was fetched"
    assert not isinstance(done, Exception), done
    assert sorted((o["edition"], o["kind"]) for o in done if o["action"] == "locked") == protected
    assert {o["action"] for o in done if o["edition"] not in (HELD, SEALED)} == {"present"}


def test_provisioning_still_checks_an_undated_supporting_document(fresh):
    # undated: no edition the holdout could lock (as a string, "supporting" sorts above 2027)
    data = make_pdf([["Handbuch zur Analysenliste", "Synthetische Ausgabe"]])
    handbook = _document(fresh.root, "supporting", "handbook_pdf", "Handbuch.pdf", data)
    body = json.loads(fresh.manifest.read_text(encoding="utf-8"))
    fresh.manifest.write_text(
        json.dumps({**body, "supporting_documents": [handbook]}, ensure_ascii=False),
        encoding="utf-8",
    )
    done = analyst_provision.originals(fresh.manifest, offline=True)
    supporting = [(o["kind"], o["action"]) for o in done if o["edition"] == "supporting"]
    assert supporting == [("handbook_pdf", "present")]


def test_a_start_manifest_of_locked_editions_only_fails_and_imports_nothing(
    fresh, monkeypatch, capsys
):
    database = stand_in_provisioning(fresh, monkeypatch)
    body = json.loads(fresh.manifest.read_text(encoding="utf-8"))
    body["editions"] = [e for e in body["editions"] if e["effective_date"] in (HELD, SEALED)]
    start = fresh.manifest.with_name("locked-start.json")
    start.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    record = fresh.tmp / "provision.json"
    argv = ["--offline", "--manifest", str(fresh.manifest), "--start-manifest", str(start)]
    code = analyst_provision.main([*argv, "--record", str(record)])
    printed = capsys.readouterr()
    assert opened("protected") == [], "a locked edition's document was read"
    assert code == analyst_provision.EXIT_FAILED, printed.out
    assert start.name in printed.err and SENTINEL not in printed.err
    assert not database.exists() and not record.exists()  # nothing imported, nothing recorded


def test_an_import_job_of_a_locked_edition_is_not_served(mixed):
    with analyst_store.Store(f"sqlite:///{mixed.store}") as store:  # both stored before the lock
        for edition, mark in ((JAN, "zugelassen"), (HELD, HELD_MARK)):
            job_id = store.start_job(edition)
            reading = {
                "step": "reading",
                "label": "Kommentar abschnittsweise lesen",
                "status": "done",
                "counts": {"current": f"{edition}|2.1 {mark}", "failed": [f"2.1 {mark}"]},
            }
            store.update_job(job_id, [reading], status="done", report={"edition": edition})
    listed = mixed.api.get("/api/v1/imports")
    latest = mixed.api.get("/api/v1/imports/latest")
    assert SENTINEL not in listed.text + latest.text
    assert [j["edition"] for j in listed.json()] == [JAN]
    assert (latest.status_code, latest.json()["edition"]) == (200, JAN)
