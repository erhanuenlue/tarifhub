"""An absent handbook is the one listed document an import goes on without (ADR-021, note of
2026-12-23).

The rule holds for one place: an entry of kind ``handbook_pdf`` among the manifest's
``supporting_documents``, with nothing at its path. The import reads that file only to hash it, and
the BAG has taken it off its page. Every other missing document, and a handbook that is there but
is not the pinned file, refuses the batch before any write.
"""

from __future__ import annotations

import json
import os
import unicodedata
from pathlib import Path

import pytest
from test_manifest_import import (
    _JAN,
    _JUL,
    _audit_count,
    _stage,
    _stage_pdf,
    _write_manifest,
)

from tarifhub_ingest import cli
from tarifhub_ingest.ingestion.manifest import ManifestError, import_manifest
from tarifhub_ingest.storage.db import Database
from tarifhub_ingest.storage.tariff_repository import TariffRepository

_NAME = "Anh. 3_Handbuch_LA_V2.0_2026.pdf"


@pytest.fixture()
def store(engine, monkeypatch):
    """Repository, connection and database on an isolated, schema-initialised DB, no API key."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    conn = engine.db.connect()
    try:
        yield TariffRepository(conn, engine.db), conn, engine.db
    finally:
        conn.close()


def _imported(root: Path, *, handbook: bool) -> tuple[list[dict], list[dict], tuple]:
    """Both editions imported into a database of their own, with or without the handbook on disk:
    every tariff and every audit row as stored but for its time, and the report's absent documents."""
    pdf = _stage_pdf(root, _NAME, "handbook_pdf")
    if not handbook:
        (root / pdf["path"]).unlink()
    editions = [_stage(root, _JAN), _stage(root, _JUL)]
    manifest = _write_manifest(root, editions, supporting_documents=[pdf])
    db = Database.from_url(f"sqlite:///{root / 'al.db'}")
    conn = db.connect()
    try:
        db.init_schema(conn)
        report = import_manifest(manifest, conn, db)

        def rows(table: str, time: str) -> list[dict]:
            stored = conn.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
            return [{c: row[c] for c in row.keys() if c != time} for row in stored]

        return rows("tariff", "created_at"), rows("audit_log", "event_time"), report.absent
    finally:
        conn.close()


def test_an_absent_handbook_changes_no_tariff_and_no_audit_row(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    tariffs, audit, absent = _imported(tmp_path / "with", handbook=True)
    assert len(tariffs) > 4 and audit and absent == ()
    without = _imported(tmp_path / "without", handbook=False)
    assert without[:2] == (tariffs, audit)
    assert [(d.kind, Path(d.path).name) for d in without[2]] == [("handbook_pdf", _NAME)]


@pytest.mark.parametrize(
    ("placement", "kind"),
    [
        ("edition", "handbook_pdf"),
        ("edition", "full_list_pdf"),
        ("edition", "amendment_pdf"),
        ("edition", "commentary_pdf"),
        ("supporting", "full_list_pdf"),
        ("supporting", "amendment_pdf"),
        ("supporting", "commentary_pdf"),
    ],
)
def test_any_other_missing_document_still_refuses_the_import(tmp_path, store, placement, kind):
    repo, conn, db = store
    january = _stage(tmp_path, _JAN)
    pdf = _stage_pdf(tmp_path, f"{kind}.pdf", kind)
    (tmp_path / pdf["path"]).unlink()
    extra = {"supporting_documents": [pdf]} if placement == "supporting" else {}
    if placement == "edition":
        january["documents"].append(pdf)
    manifest = _write_manifest(tmp_path, [january], **extra)
    audit_before = _audit_count(conn)

    with pytest.raises(ManifestError, match="not found"):
        import_manifest(manifest, conn, db)

    assert (repo.list_all(), _audit_count(conn)) == ([], audit_before)


def _other_bytes(path: Path) -> None:
    path.write_bytes(b"other bytes")


def _unreadable(path: Path) -> None:
    path.chmod(0)


def _unreadable_folder(path: Path) -> None:
    path.parent.chmod(0)


def _folder_in_its_place(path: Path) -> None:
    path.unlink()
    path.mkdir()


def _link_to_nothing(path: Path) -> None:
    path.unlink()
    path.symlink_to(path.with_name("nowhere.pdf"))


def _link_out_of_the_root(path: Path) -> None:
    outside = path.parents[5] / "outside.pdf"  # beside the repository, with the pinned bytes
    path.replace(outside)
    path.symlink_to(outside)


def _link_out_of_the_root_to_nothing(path: Path) -> None:
    path.unlink()
    path.symlink_to(path.parents[5] / "gone.pdf")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (_other_bytes, "sha256 mismatch"),
        (_unreadable, "PermissionError"),
        (_unreadable_folder, "PermissionError"),
        (_folder_in_its_place, "not found"),
        (_link_to_nothing, "not found"),
        (_link_out_of_the_root, "outside the repository root"),
        (_link_out_of_the_root_to_nothing, "outside the repository root"),
    ],
)
def test_a_handbook_that_is_there_but_not_the_pinned_file_refuses_the_import(
    tmp_path, store, change, message
):
    repo, conn, db = store
    if change in (_unreadable, _unreadable_folder) and os.geteuid() == 0:
        pytest.skip("root reads every file, whatever its permissions")
    root = tmp_path / "repository"
    pdf = _stage_pdf(root, _NAME, "handbook_pdf")
    manifest = _write_manifest(root, [_stage(root, _JAN)], supporting_documents=[pdf])
    path = root / pdf["path"]
    audit_before = _audit_count(conn)
    change(path)
    try:
        with pytest.raises(ManifestError, match=message) as refused:
            import_manifest(manifest, conn, db)
    finally:
        path.parent.chmod(0o755)
        if path.is_file() and not path.is_symlink():
            path.chmod(0o644)
    assert pdf["path"] in str(refused.value)
    assert (repo.list_all(), _audit_count(conn)) == ([], audit_before)


def test_a_handbook_stored_twice_under_names_that_differ_only_in_normalisation_is_refused(
    tmp_path, store
):
    repo, conn, db = store
    name = unicodedata.normalize("NFC", "Handbuch für Anträge.pdf")
    pdf = _stage_pdf(tmp_path, name, "handbook_pdf")
    folder = (tmp_path / pdf["path"]).parent
    (folder / unicodedata.normalize("NFD", name)).write_bytes(b"its twin")
    if len(list(folder.iterdir())) == 1:
        pytest.skip("this file system maps both names to one file")
    manifest = _write_manifest(tmp_path, [_stage(tmp_path, _JAN)], supporting_documents=[pdf])

    with pytest.raises(ManifestError, match="normalisation"):
        import_manifest(manifest, conn, db)

    assert repo.list_all() == []


def test_a_handbook_whose_name_differs_in_case_only_is_not_absent(tmp_path, store):
    repo, conn, db = store
    pdf = _stage_pdf(tmp_path, _NAME, "handbook_pdf")
    path = tmp_path / pdf["path"]
    path.rename(path.with_name(_NAME.lower()))
    if not path.exists():
        pytest.skip("this file system tells the two names apart: the handbook is absent")
    manifest = _write_manifest(tmp_path, [_stage(tmp_path, _JAN)], supporting_documents=[pdf])

    with pytest.raises(ManifestError, match="not found"):
        import_manifest(manifest, conn, db)

    assert repo.list_all() == []


def test_an_import_of_selected_editions_reports_the_absent_handbook_too(tmp_path, store):
    repo, conn, db = store
    pdf = _stage_pdf(tmp_path, _NAME, "handbook_pdf")
    (tmp_path / pdf["path"]).unlink()
    editions = [_stage(tmp_path, _JAN), _stage(tmp_path, _JUL)]
    manifest = _write_manifest(tmp_path, editions, supporting_documents=[pdf])

    report = import_manifest(manifest, conn, db, editions=[_JAN])

    assert [d.path for d in report.absent] == [pdf["path"]]
    assert {r.valid_from for r in repo.list_all()} == {_JAN}


def test_the_command_line_reports_an_absent_handbook_on_stderr_and_exits_0(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'al.db'}")
    pdf = _stage_pdf(tmp_path, _NAME, "handbook_pdf")
    manifest = _write_manifest(tmp_path, [_stage(tmp_path, _JAN)], supporting_documents=[pdf])
    assert cli.main(["--manifest", str(manifest)]) == 0
    assert capsys.readouterr().err == ""  # nothing to report while the file is there
    (tmp_path / pdf["path"]).unlink()

    assert cli.main(["--manifest", str(manifest)]) == 0

    printed = capsys.readouterr()
    assert pdf["path"] in printed.err and "does not read" in printed.err
    (line,) = printed.out.splitlines()  # stdout stays the report's one line of JSON
    assert set(json.loads(line)) == {"manifest", "editions"}
