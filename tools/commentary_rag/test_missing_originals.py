"""Provisioning when an original is missing or its download breaks off (analyst_provision.py).

No socket is opened: urllib and http.client run as they are, down to the connection, which hands
out scripted answers (``bag``). So the redirect refusal, the HTTP errors, a body shorter than its
Content-Length and a chunked body cut off are the library's own behaviour, not a stand-in's.
"""

from __future__ import annotations

import dataclasses
import hashlib
import http.client
import io
import json
import shutil
import socket
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_provision
import edition_import
import holdout
import product_index
from analyst_provision import ProvisionError
from analyst_store import Store
from test_edition_import import installation as browser  # noqa: F401 - the fixture of a job
from test_edition_import import run_job

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "services" / "ingestion" / "tests" / "fixtures" / "eal"
JAN, JUL = "2026-01-01", "2026-07-01"
HOST = "www.bag.admin.ch"
FOLDER = "data/raw/bag/al"
HANDBOOK = f"{FOLDER}/Handbuch 2.0.pdf"
HANDBOOK_BYTES = b"%PDF-1.4 the handbook, version 2.0\n" * 50
LIST_PDF = f"{FOLDER}/{JUL}/Liste.pdf"
LIST_BYTES = b"%PDF-1.4 the full list of July\n" * 50


# --------------------------------------------------------------------------- #
# The address: scripted connections below urllib and http.client
# --------------------------------------------------------------------------- #


class _Wire(io.RawIOBase):
    """What the server sent, then its end: closed, or the error the connection ends with."""

    def __init__(self, sent: bytes, end: Exception | None) -> None:
        self.left, self.end = io.BytesIO(sent), end

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        read = self.left.readinto(buffer)
        if not read and self.end is not None:
            raise self.end
        return read


class _Socket:
    """``sent`` is what the server sends, or a function that says it from the request it got."""

    def __init__(self, sent, end: Exception | None) -> None:
        self.sent, self.end, self.asked = sent, end, b""

    def sendall(self, data) -> None:
        self.asked += data

    def close(self) -> None: ...
    def makefile(self, mode: str) -> io.BufferedReader:
        sent = self.sent(self.asked) if callable(self.sent) else self.sent
        return io.BufferedReader(_Wire(sent, self.end))


def answer(body: bytes = b"", *, status: str = "200 OK", length: int | None = None, more: str = ""):
    """An HTTP answer that states ``length`` (its body's own unless given)."""
    stated = len(body) if length is None else length
    return f"HTTP/1.1 {status}\r\nContent-Length: {stated}\r\n{more}\r\n".encode() + body


def chunked(body: bytes, *, cut: int | None = None) -> bytes:
    """A chunked answer, whole or cut off after ``cut`` bytes of its body."""
    head = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n" + b"%x\r\n" % len(body)
    return head + (body + b"\r\n0\r\n\r\n" if cut is None else body[:cut])


@pytest.fixture()
def bag(monkeypatch) -> SimpleNamespace:
    """The BAG's addresses: ``answers`` maps the end of an address to its answers, one per
    connection, the last one repeated (bytes, or a function that gives them for the request; an
    error to connect with; or bytes and the error they end with). ``hosts`` and ``paths`` record every connection, ``pauses`` every wait."""
    script = SimpleNamespace(answers={}, hosts=[], paths=[], pauses=[])
    request = http.client.HTTPSConnection.request

    def requested(self, method, url, *args, **kwargs):
        script.paths.append(url)
        return request(self, method, url, *args, **kwargs)

    def connect(self) -> None:
        script.hosts.append(self.host)
        path = script.paths[-1]
        steps = next((a for end, a in script.answers.items() if path.endswith(end)), None)
        assert steps, f"no answer scripted for {path}"
        step = steps.pop(0) if len(steps) > 1 else steps[0]
        if isinstance(step, Exception):
            raise step
        sent, end = step if isinstance(step, tuple) else (step, None)
        self.sock = _Socket(sent, end)

    monkeypatch.setattr(http.client.HTTPSConnection, "request", requested)
    monkeypatch.setattr(http.client.HTTPSConnection, "connect", connect)
    monkeypatch.setattr(analyst_provision.time, "sleep", script.pauses.append)
    return script


URL = f"https://{HOST}/dam/doc.pdf"
BODY = b"the pinned bytes of an original\n" * 5000  # 160000 bytes: more than one read
PINNED = hashlib.sha256(BODY).hexdigest()

BROKEN = {
    "short body": (answer(BODY[:100_000], length=len(BODY)), "100000 of 160000 bytes"),
    "chunked body cut off": (chunked(BODY, cut=100_000), "100000 bytes"),
    "reset in the body": (
        (answer(BODY[:100_000], length=len(BODY)), ConnectionResetError(54, "Connection reset")),
        "100000 of 160000 bytes",
    ),
    "reset before an answer": ((b"", ConnectionResetError(54, "Connection reset")), "reset"),
    "closed before an answer": (b"", "closed connection"),
    "timeout in the body": (
        (answer(BODY[:100_000], length=len(BODY)), TimeoutError("The read operation timed out")),
        "100000 of 160000 bytes",
    ),
    "timeout to connect": (TimeoutError("timed out"), "timed out"),
    "refused connection": (ConnectionRefusedError(61, "Connection refused"), "refused"),
    "unknown host": (socket.gaierror(8, "nodename nor servname provided"), "nodename"),
    "HTTP 500": (answer(status="500 Internal Server Error"), "HTTP 500"),
    "HTTP 503": (answer(status="503 Service Unavailable"), "HTTP 503"),
}
FINAL = {
    "HTTP 404": (answer(status="404 Not Found"), "HTTP 404 Not Found"),
    "HTTP 403": (answer(status="403 Forbidden"), "HTTP 403 Forbidden"),
    "redirect to another host": (
        answer(status="302 Found", more="Location: https://example.org/doc.pdf\r\n"),
        "example.org",
    ),
    "redirect on the same host": (
        answer(status="301 Moved Permanently", more=f"Location: https://{HOST}/new.pdf\r\n"),
        "redirect",
    ),
    "complete other bytes": (answer(b"other bytes"), "complete file of other bytes"),
    "complete other bytes, chunked": (chunked(b"other bytes"), "complete file of other bytes"),
    "an answer that is no HTTP": (b"SSH-2.0-OpenSSH_9.9\r\n", "SSH-2.0"),
}


@pytest.mark.parametrize("how", BROKEN)
def test_a_download_that_breaks_off_is_tried_again(bag, tmp_path, how):
    target = tmp_path / "new" / "doc.pdf"
    bag.answers["doc.pdf"] = [BROKEN[how][0], answer(BODY)]
    assert analyst_provision.download(URL, target, PINNED) == len(BODY)
    assert target.read_bytes() == BODY
    assert bag.hosts == [HOST, HOST]
    assert len(bag.pauses) == 1 and 0 < bag.pauses[0] <= 10
    assert [p.name for p in target.parent.iterdir()] == ["doc.pdf"]


def test_the_server_is_not_asked_to_close_the_connection_and_so_sends_the_whole_file(bag, tmp_path):
    """The BAG's server: told that the connection ends with the answer, it closes before the last
    part of a large file is out; otherwise it sends all of it and keeps the connection open."""

    def server(asked: bytes) -> bytes:
        cut = b"connection: close" in asked.lower()
        return answer(BODY[:-1000] if cut else BODY, length=len(BODY))

    # whoever reads on after the stated length would wait until the timeout
    bag.answers["doc.pdf"] = [(server, TimeoutError("The read operation timed out"))]
    assert analyst_provision.download(URL, tmp_path / "doc.pdf", PINNED) == len(BODY)
    assert (tmp_path / "doc.pdf").read_bytes() == BODY
    assert bag.hosts == [HOST] and bag.pauses == []


@pytest.mark.parametrize("how", BROKEN)
def test_a_download_that_breaks_off_three_times_says_so_and_leaves_nothing(bag, tmp_path, how):
    sent, words = BROKEN[how]
    bag.answers["doc.pdf"] = [sent]
    with pytest.raises(ProvisionError, match="broke off") as failed:
        analyst_provision.download(URL, tmp_path / "doc.pdf", PINNED)
    assert words in str(failed.value) and "3 attempts" in str(failed.value)
    assert bag.hosts == [HOST] * 3 and len(bag.pauses) == 2
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("how", FINAL)
def test_an_answer_that_a_new_attempt_cannot_change_is_asked_for_once(bag, tmp_path, how):
    sent, words = FINAL[how]
    bag.answers["doc.pdf"] = [sent]
    with pytest.raises(ProvisionError) as failed:
        analyst_provision.download(URL, tmp_path / "doc.pdf", PINNED)
    assert words in str(failed.value) and "broke off" not in str(failed.value)
    assert bag.hosts == [HOST] and bag.pauses == []
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("whole", [answer, chunked])
def test_the_size_limit_holds_in_every_attempt_and_ends_them(bag, tmp_path, monkeypatch, whole):
    monkeypatch.setattr(analyst_provision, "MAX_BYTES", len(BODY) - 1)
    bag.answers["doc.pdf"] = [BROKEN["short body"][0], whole(BODY)]
    with pytest.raises(ProvisionError, match="larger than 159999 bytes"):
        analyst_provision.download(URL, tmp_path / "doc.pdf", PINNED)
    assert bag.hosts == [HOST, HOST]
    assert list(tmp_path.iterdir()) == []


def test_a_file_that_cannot_be_written_is_no_broken_download(bag, tmp_path):
    (tmp_path / "a-file").write_bytes(b"where the folder would be")
    bag.answers["doc.pdf"] = [answer(BODY)]
    with pytest.raises(ProvisionError, match="cannot be written"):
        analyst_provision.download(URL, tmp_path / "a-file" / "doc.pdf", PINNED)
    assert bag.pauses == []


# --------------------------------------------------------------------------- #
# Step 1 with a missing original
# --------------------------------------------------------------------------- #


def document(root: Path, kind: str, path: str, data: bytes) -> dict:
    """``data`` on disk at ``path``, and its manifest entry."""
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_bytes(data)
    url = f"https://{HOST}/dam/{path.rsplit('/', 1)[1].replace(' ', '%20')}"
    return {
        "kind": kind,
        "path": path,
        "sha256": hashlib.sha256(data).hexdigest(),
        "source_url": url,
    }


@pytest.fixture()
def installation(tmp_path, monkeypatch) -> SimpleNamespace:
    """A repository with both 2026 editions and the handbook on disk, the start manifest with
    January alone, and databases of its own; the e5 step stood in."""
    for name in ("ANTHROPIC_API_KEY", "TARIFHUB_ANALYST_START_MANIFEST"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TARIFHUB_EMBEDDINGS", "stub")
    monkeypatch.setattr(
        analyst_provision, "e5_model", lambda *, offline: {"model": "stand-in", "downloaded": 0}
    )
    root = tmp_path / "repository"
    editions = []
    for day, name in ((JAN, "1. Januar 2026"), (JUL, "1. Juli 2026")):
        data = (FIXTURES / f"Analysenliste per {name}_fixture.xlsx").read_bytes()
        book = document(root, "full_list_xlsx", f"{FOLDER}/{day}/Liste.xlsx", data)
        editions.append({"effective_date": day, "documents": [book]})
    editions[1]["documents"].append(document(root, "full_list_pdf", LIST_PDF, LIST_BYTES))
    body = {
        "manifest_version": 1,
        "tariff_system": "EAL",
        "editions": editions,
        "supporting_documents": [document(root, "handbook_pdf", HANDBOOK, HANDBOOK_BYTES)],
    }
    setup = SimpleNamespace(root=root, tmp=tmp_path, body=body, handbook=root / HANDBOOK)
    setup.manifest = root / "data" / "manifests" / "bag-al.json"
    setup.start = setup.manifest.with_name("bag-al-start.json")
    setup.manifest.parent.mkdir(parents=True)
    serve(setup)
    return setup


def serve(setup: SimpleNamespace) -> None:
    """Write ``setup.body`` as the manifest, and its first edition as the start manifest."""
    first = {**setup.body, "editions": setup.body["editions"][:1]}
    for path, body in ((setup.manifest, setup.body), (setup.start, first)):
        path.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")


def entry(setup: SimpleNamespace, path: str) -> dict:
    listed = [d for e in setup.body["editions"] for d in e["documents"]]
    return next(d for d in [*listed, *setup.body["supporting_documents"]] if d["path"] == path)


def provision(setup: SimpleNamespace, monkeypatch, name: str = "run", *more: str) -> int:
    """The provisioning step into a database and a record named after the run."""
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{setup.tmp / name}.db")
    argv = ["--manifest", str(setup.manifest), "--start-manifest", str(setup.start)]
    return analyst_provision.main([*argv, "--record", str(setup.tmp / f"{name}.json"), *more])


def stored(database: Path) -> tuple[list[dict], list[dict]]:
    """Every tariff and audit row of a database, but for its time."""
    conn = sqlite3.connect(database)
    conn.row_factory = sqlite3.Row
    try:
        return tuple(
            [
                {c: row[c] for c in row.keys() if c != time}
                for row in conn.execute(f"SELECT * FROM {table} ORDER BY id")
            ]
            for table, time in (("tariff", "created_at"), ("audit_log", "event_time"))
        )
    finally:
        conn.close()


NOT_TO_BE_HAD = {name: FINAL[name] for name in FINAL if name.startswith(("HTTP 404", "redirect"))}
NOT_TO_BE_HAD |= {"complete other bytes": FINAL["complete other bytes"]}
NOT_TO_BE_HAD |= {name: BROKEN[name] for name in ("unknown host", "short body", "HTTP 503")}


@pytest.mark.parametrize("how", NOT_TO_BE_HAD)
def test_provisioning_goes_on_without_a_handbook_that_cannot_be_had(
    bag, installation, monkeypatch, capsys, how
):
    assert provision(installation, monkeypatch, "with") == analyst_provision.EXIT_OK
    assert capsys.readouterr().err == ""
    installation.handbook.unlink()
    sent, words = NOT_TO_BE_HAD[how]
    bag.answers["Handbuch%202.0.pdf"] = [sent]

    code = provision(installation, monkeypatch, "without")

    printed = capsys.readouterr()
    assert code == analyst_provision.EXIT_OK, printed.err
    listed = entry(installation, HANDBOOK)
    for said in (HANDBOOK, listed["source_url"], words, "does not read this file"):
        assert said in printed.err
    assert [p.name for p in installation.handbook.parent.iterdir() if p.is_file()] == []
    record = json.loads((installation.tmp / "without.json").read_text(encoding="utf-8"))
    actions = [(o["path"], o["action"], o["bytes"]) for o in record["originals"]]
    assert actions[-1] == (HANDBOOK, "absent", None)
    assert {action for _, action, _ in actions[:-1]} == {"present"}
    (summary,) = printed.out.splitlines()
    assert json.loads(summary)["absent"] == [HANDBOOK] and json.loads(summary)["downloaded"] == 0
    # the database is the one a run with the handbook writes
    assert stored(installation.tmp / "without.db") == stored(installation.tmp / "with.db")


def test_a_handbook_the_address_still_gives_is_fetched_as_before(
    bag, installation, monkeypatch, capsys
):
    installation.handbook.unlink()
    bag.answers["Handbuch%202.0.pdf"] = [answer(HANDBOOK_BYTES)]
    assert provision(installation, monkeypatch) == analyst_provision.EXIT_OK
    printed = capsys.readouterr()
    assert installation.handbook.read_bytes() == HANDBOOK_BYTES and printed.err == ""
    assert json.loads(printed.out)["absent"] == [] and json.loads(printed.out)["downloaded"] == 1


def test_offline_an_absent_handbook_is_passed_over_and_any_other_original_is_not(
    bag, installation, monkeypatch, capsys
):
    installation.handbook.unlink()
    assert provision(installation, monkeypatch, "run", "--offline") == analyst_provision.EXIT_OK
    printed = capsys.readouterr()
    assert HANDBOOK in printed.err and "--offline forbids a download" in printed.err
    assert json.loads(printed.out)["absent"] == [HANDBOOK]

    (installation.root / LIST_PDF).unlink()
    code = provision(installation, monkeypatch, "other", "--offline")
    printed = capsys.readouterr()
    assert code == analyst_provision.EXIT_FAILED
    listed = entry(installation, LIST_PDF)
    for said in (LIST_PDF, listed["source_url"], "--offline forbids a download", listed["sha256"]):
        assert said in printed.err
    assert not (installation.tmp / "other.db").exists()
    assert bag.hosts == [], "--offline opened a connection"


@pytest.mark.parametrize("offline", [False, True], ids=["online", "offline"])
@pytest.mark.parametrize("there", ["other bytes", "folder", "link to nothing"])
def test_a_handbook_that_is_there_but_not_the_pinned_file_refuses_the_run(  # noqa: PLR0913 - fixtures and cases
    bag, installation, monkeypatch, capsys, there, offline
):
    path = installation.handbook
    path.unlink()
    if there == "other bytes":
        path.write_bytes(b"other bytes")
    elif there == "folder":
        path.mkdir()
    else:
        path.symlink_to(path.with_name("nowhere.pdf"))
    bag.answers["Handbuch%202.0.pdf"] = [answer(status="404 Not Found")]

    code = provision(installation, monkeypatch, "run", *["--offline"] * offline)

    printed = capsys.readouterr()
    assert code == analyst_provision.EXIT_FAILED, printed.out
    assert HANDBOOK in printed.err and "remove or replace the file at this path" in printed.err
    assert ("--offline forbids" if offline else "HTTP 404 Not Found") in printed.err
    assert path.is_symlink() or path.exists()
    assert there != "other bytes" or path.read_bytes() == b"other bytes"
    assert not (installation.tmp / "run.db").exists()
    assert bag.hosts == ([] if offline else [HOST])


def test_other_bytes_of_the_handbook_are_replaced_when_the_address_gives_it(
    bag, installation, monkeypatch, capsys
):
    installation.handbook.write_bytes(b"other bytes")
    bag.answers["Handbuch%202.0.pdf"] = [answer(HANDBOOK_BYTES)]
    assert provision(installation, monkeypatch) == analyst_provision.EXIT_OK
    assert installation.handbook.read_bytes() == HANDBOOK_BYTES
    assert json.loads(capsys.readouterr().out)["absent"] == []


@pytest.mark.parametrize("offline", [False, True], ids=["online", "offline"])
@pytest.mark.parametrize(
    ("placement", "kind"),
    [
        ("edition", "handbook_pdf"),
        ("supporting", "full_list_pdf"),
        ("supporting", "amendment_pdf"),
    ],
)
def test_only_a_supporting_handbook_may_be_absent(  # noqa: PLR0913 - fixtures and cases
    bag, installation, monkeypatch, capsys, placement, kind, offline
):
    moved = {**installation.body["supporting_documents"].pop(), "kind": kind}
    if placement == "edition":
        installation.body["editions"][1]["documents"].append(moved)
    else:
        installation.body["supporting_documents"] = [moved]
    serve(installation)
    installation.handbook.unlink()
    bag.answers["Handbuch%202.0.pdf"] = [answer(status="404 Not Found")]
    code = provision(installation, monkeypatch, "run", *["--offline"] * offline)
    assert code == analyst_provision.EXIT_FAILED
    assert HANDBOOK in capsys.readouterr().err
    assert not (installation.tmp / "run.db").exists()


def test_a_locked_handbook_is_neither_looked_for_nor_fetched(
    bag, installation, monkeypatch, capsys
):
    """The lock comes from a genuine approval: a supporting document it protects locks every
    edition (holdout.Lock.within), so the step lists all as locked, and no run gets to an import."""
    installation.handbook.unlink()
    unlocked = holdout.lock
    locked = frozenset({entry(installation, HANDBOOK)["sha256"]})

    def lock(*args, **kwargs):
        read = unlocked(*args, **kwargs)
        return dataclasses.replace(read, protected=read.protected | locked)

    def looked_for(root, listed):
        raise AssertionError(f"{listed.path} was looked for")

    monkeypatch.setattr(holdout, "lock", lock)
    monkeypatch.setattr(analyst_provision.manifest_io, "handbook_absent", looked_for)
    done = analyst_provision.originals(installation.manifest, offline=False)
    assert {(o["action"], o["bytes"]) for o in done} == {("locked", None)} and len(done) == 4
    assert capsys.readouterr().err == ""

    assert provision(installation, monkeypatch) == analyst_provision.EXIT_FAILED
    argv = ["--import-only", "--manifest", str(installation.manifest)]
    for selected in ([], ["--edition", JUL]):
        assert analyst_provision.main([*argv, *selected]) == analyst_provision.EXIT_FAILED
    assert capsys.readouterr().err.count("lock") >= 3
    assert bag.hosts == [] and not (installation.tmp / "run.db").exists()


@pytest.mark.parametrize("offline", [False, True], ids=["online", "offline"])
@pytest.mark.parametrize("path", [LIST_PDF, HANDBOOK])
def test_an_original_that_cannot_be_read_stops_the_run_and_says_what_to_do(  # noqa: PLR0913
    bag, installation, monkeypatch, capsys, path, offline
):
    (installation.root / path).chmod(0)
    try:
        code = provision(installation, monkeypatch, "run", *["--offline"] * offline)
    finally:
        (installation.root / path).chmod(0o644)
    printed = capsys.readouterr()
    assert code == analyst_provision.EXIT_FAILED, printed.out
    listed = entry(installation, path)
    way_out = "remove or replace the file" if path == HANDBOOK else "put a copy of the file"
    for said in (path, listed["source_url"], "cannot be read: Permission denied", listed["sha256"]):
        assert said in printed.err
    assert f"{way_out} at this path and run this step again" in printed.err
    assert bag.hosts == [] and not (installation.tmp / "run.db").exists()


@pytest.mark.parametrize("how", ["HTTP 404", "complete other bytes", "short body", "unknown host"])
def test_another_original_that_cannot_be_had_stops_the_run_and_says_what_to_do(
    bag, installation, monkeypatch, capsys, how
):
    january, july = (f"{FOLDER}/{day}/Liste.xlsx" for day in (JAN, JUL))
    kept = {path: (installation.root / path).read_bytes() for path in (january, july)}
    shutil.rmtree(installation.root / "data" / "raw")
    sent, words = {**FINAL, **BROKEN}[how]
    bag.answers["Liste.xlsx"] = [answer(kept[january]), answer(kept[july])]
    bag.answers["Liste.pdf"] = [sent]

    code = provision(installation, monkeypatch)

    printed = capsys.readouterr()
    assert code == analyst_provision.EXIT_FAILED and printed.out == ""
    listed = entry(installation, LIST_PDF)
    for said in (LIST_PDF, listed["source_url"], words, listed["sha256"]):
        assert said in printed.err
    assert "put a copy of the file at this path and run this step again" in printed.err
    assert "a file with another SHA-256 is refused" in printed.err
    assert not (installation.tmp / "run.db").exists()
    # what was fetched before stays, nothing partial does, and nothing after it was asked for
    left = {p.relative_to(installation.root).as_posix() for p in installation.root.rglob("*.*")}
    assert {p for p in left if p.startswith("data/raw") and not p.endswith(JUL)} == {january, july}
    assert not any("Handbuch" in path for path in bag.paths)

    # the way out: the file put at its path, and the next run goes on from there
    (installation.root / LIST_PDF).write_bytes(LIST_BYTES)
    bag.paths.clear()
    bag.answers["Handbuch%202.0.pdf"] = [answer(HANDBOOK_BYTES)]
    assert provision(installation, monkeypatch) == analyst_provision.EXIT_OK
    assert [path.rsplit("/", 1)[1] for path in bag.paths] == ["Handbuch%202.0.pdf"]


def test_another_original_with_other_bytes_says_that_the_file_is_not_the_pinned_one(
    bag, installation, monkeypatch, capsys
):
    (installation.root / LIST_PDF).write_bytes(b"other bytes")
    bag.answers["Liste.pdf"] = [answer(status="404 Not Found")]
    assert provision(installation, monkeypatch) == analyst_provision.EXIT_FAILED
    printed = capsys.readouterr()
    assert "is not the pinned file or cannot be read" in printed.err and LIST_PDF in printed.err
    assert (installation.root / LIST_PDF).read_bytes() == b"other bytes"


# --------------------------------------------------------------------------- #
# The import of an edition with the handbook gone
# --------------------------------------------------------------------------- #


def test_the_imports_child_reports_the_absent_handbook_on_stderr_alone(
    installation, monkeypatch, capfd
):
    """The import the browser starts: a real child process. Its stderr carries the notice, the
    last line of its stdout stays the JSON the job reads, and what the job keeps names neither the
    notice nor the file."""
    seen: list = []
    run = edition_import.subprocess.run

    def recording(*args, **kwargs):
        seen.append(run(*args, **kwargs))
        return seen[-1]

    monkeypatch.setattr(edition_import.subprocess, "run", recording)
    results = []
    for name in ("with", "without"):
        if name == "without":
            installation.handbook.unlink()
        assert provision(installation, monkeypatch, name, "--offline") == analyst_provision.EXIT_OK
        approved = holdout.approve(installation.manifest)
        results.append(edition_import.import_tariffs(approved, editions=[JUL]))
    quiet, noticed = seen
    assert quiet.stderr == "" and HANDBOOK in noticed.stderr
    assert "does not read it" in noticed.stderr and "Handbuch" not in noticed.stdout
    assert json.loads(noticed.stdout.splitlines()[-1]) == results[1]
    assert [e["action"] for e in results[1]["database"]] == ["imported"]
    assert results[0]["database"] == results[1]["database"]
    assert stored(installation.tmp / "with.db") == stored(installation.tmp / "without.db")


def test_an_import_job_ends_without_the_handbook_and_its_record_says_nothing_of_it(
    browser,  # noqa: F811 - the fixture imported above
):
    body = json.loads(browser["manifest"].read_text(encoding="utf-8"))
    body["supporting_documents"] = [
        document(browser["root"], "handbook_pdf", HANDBOOK, HANDBOOK_BYTES)
    ]
    browser["manifest"].write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    (browser["root"] / HANDBOOK).unlink()
    store = Store(f"sqlite:///{browser['tmp'] / 'store.db'}")
    index = product_index.open_index(f"sqlite:///{browser['tmp'] / 'index.db'}", browser["e5"])

    run_job(browser, store, index)

    (job,) = store.jobs()
    assert [s["status"] for s in job["steps"]] == ["done"] * len(edition_import.STEPS), job
    for kept in (job, edition_import.public_job(job)):
        text = json.dumps(kept, ensure_ascii=False, default=str)
        assert HANDBOOK not in text and "notice" not in text


def test_an_import_refuses_a_handbook_of_other_bytes_and_writes_nothing(
    installation, monkeypatch
):
    assert provision(installation, monkeypatch, "run", "--offline") == analyst_provision.EXIT_OK
    before = stored(installation.tmp / "run.db")
    installation.handbook.write_bytes(b"other bytes")
    with pytest.raises(edition_import.ImportFailed, match="sha256 mismatch"):
        edition_import.import_tariffs(installation.manifest, editions=[JUL])
    assert stored(installation.tmp / "run.db") == before
