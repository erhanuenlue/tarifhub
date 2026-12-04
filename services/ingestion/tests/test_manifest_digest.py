"""The manifest loader's digest (offline: temp DBs, committed fixtures).

The loader reads a manifest's bytes once and returns, with its parse, the SHA-256 of exactly the
bytes it parsed. Given the SHA-256 a caller approved the manifest by, it refuses other bytes
before it parses them, so before any document is read; ``import_manifest`` and
``compare_editions`` pass that SHA-256 on to their one load. A manifest replaced after a caller
approved it (the Change Analyst checks its frozen holdout on that parse,
tools/commentary_rag/holdout.py) is then neither imported nor compared.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from test_manifest_import import _JAN, _JUL, _stage, _write_manifest, _write_text

from tarifhub_ingest.ingestion import manifest as manifest_io
from tarifhub_ingest.ingestion.edition_comparison import EditionComparisonError, compare_editions
from tarifhub_ingest.ingestion.manifest import ManifestError, import_manifest
from tarifhub_ingest.storage.tariff_repository import TariffRepository

CHANGED = "changed since it was approved"


@pytest.fixture()
def store(engine, monkeypatch):
    """Repository, connection and database on an isolated, schema-initialised DB, no API key."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    conn = engine.db.connect()
    try:
        yield TariffRepository(conn, engine.db), conn, engine.db
    finally:
        conn.close()


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_the_loader_returns_the_sha256_of_the_bytes_it_parsed(tmp_path):
    manifest = _write_manifest(tmp_path, [_stage(tmp_path, _JAN)])
    parsed, root, digest = manifest_io._load_with_digest(manifest)
    assert digest == _digest(manifest)
    assert (parsed, root) == manifest_io._load(manifest)
    again = manifest_io._load_with_digest(manifest, expected_sha256=digest)
    assert again == (parsed, root, digest)


def test_other_bytes_than_the_approved_ones_are_refused_before_they_are_parsed(tmp_path):
    manifest = _write_text(tmp_path, "{ no JSON")  # parsing would refuse it as well
    approved = hashlib.sha256(b"the bytes a caller approved").hexdigest()
    with pytest.raises(ManifestError, match=CHANGED) as refused:
        manifest_io._load(manifest, expected_sha256=approved)
    assert "Invalid JSON" not in str(refused.value)
    with pytest.raises(ManifestError, match="Invalid JSON"):  # the control: without a digest
        manifest_io._load(manifest)


def test_an_import_refuses_a_manifest_changed_since_its_approval_before_any_document(
    tmp_path, store
):
    repo, conn, db = store
    january = _stage(tmp_path, _JAN)
    manifest = _write_manifest(tmp_path, [january])
    approved = _digest(manifest)
    _write_manifest(tmp_path, [january, _stage(tmp_path, _JUL)])  # replaced after the approval
    (tmp_path / january["documents"][0]["path"]).unlink()  # a document read would now fail
    with pytest.raises(ManifestError, match=CHANGED) as refused:
        import_manifest(manifest, conn, db, manifest_sha256=approved)
    assert "file not found" not in str(refused.value)
    assert repo.list_all() == []


def test_an_import_with_the_approved_sha256_imports(tmp_path, store):
    repo, conn, db = store
    manifest = _write_manifest(tmp_path, [_stage(tmp_path, _JAN), _stage(tmp_path, _JUL)])
    report = import_manifest(manifest, conn, db, manifest_sha256=_digest(manifest))
    assert [o.effective_date for o in report.editions] == [_JAN, _JUL]
    assert {r.valid_from for r in repo.list_all()} == {_JAN, _JUL}


def test_a_comparison_refuses_a_manifest_changed_since_its_approval(tmp_path, store):
    _, conn, db = store
    manifest = _write_manifest(tmp_path, [_stage(tmp_path, _JAN), _stage(tmp_path, _JUL)])
    import_manifest(manifest, conn, db)
    approved = _digest(manifest)
    span = {"from_date": _JAN, "to_date": _JUL}
    result = compare_editions(manifest, conn, db, **span, manifest_sha256=approved)
    assert [p.tariff_code for p in result.changed] == ["1368", "4700"]
    body = json.loads(manifest.read_text(encoding="utf-8"))
    manifest.write_text(json.dumps(body, indent=1), encoding="utf-8")  # same entries, other bytes
    with pytest.raises(EditionComparisonError, match=CHANGED):
        compare_editions(manifest, conn, db, **span, manifest_sha256=approved)
    assert compare_editions(manifest, conn, db, **span).changed == result.changed  # the control
