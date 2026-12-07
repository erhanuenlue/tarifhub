"""The manifest import of selected editions (``import_manifest(..., editions=...)``).

The Change Analyst's edition import (tools/commentary_rag/edition_import.py) imports only the
editions the frozen holdout permits (tools/commentary_rag/holdout.py): another edition's
documents must then be neither opened nor hashed, while the selected ones are imported exactly
as before. An unselected edition here lists a document that is not on disk, so reading it would
refuse the batch.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from test_manifest_import import _JAN, _JUL, _history, _stage, _write_manifest

from tarifhub_ingest.ingestion.manifest import ManifestError, import_manifest
from tarifhub_ingest.storage.tariff_repository import TariffRepository

_APRIL = date(2026, 4, 1)  # a synthetic edition between the two fixtures


@pytest.fixture()
def store(engine, monkeypatch):
    """Repository, connection and database on an isolated, schema-initialised DB, no API key."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    conn = engine.db.connect()
    try:
        yield TariffRepository(conn, engine.db), conn, engine.db
    finally:
        conn.close()


def _absent() -> dict:
    """A manifest edition whose only document is not on disk (and pins no real hash)."""
    return {
        "effective_date": _APRIL.isoformat(),
        "documents": [
            {
                "kind": "full_list_xlsx",
                "path": f"data/raw/bag/al/{_APRIL.isoformat()}/Analysenliste.xlsx",
                "sha256": "0" * 64,
                "source_url": "https://www.bag.admin.ch/dam/de/sd-web/fixture/al.xlsx",
            }
        ],
    }


def test_an_unselected_edition_is_never_read_and_the_selected_ones_import_as_before(
    tmp_path, store
):
    repo, conn, db = store
    manifest = _write_manifest(
        tmp_path, [_stage(tmp_path, _JAN), _absent(), _stage(tmp_path, _JUL)]
    )
    with pytest.raises(ManifestError, match=_APRIL.isoformat()):
        import_manifest(manifest, conn, db)  # the control: the whole manifest reads it

    report = import_manifest(manifest, conn, db, editions=[_JUL, _JAN])

    assert [o.effective_date for o in report.editions] == [_JAN, _JUL]
    assert _history(repo, "4700") == [
        (1, _JAN, "BAG AL 2026-01-01", Decimal("21.6")),
        (2, _JUL, "BAG AL 2026-07-01", Decimal("16.6")),
    ]


@pytest.mark.parametrize(
    ("selected", "message"),
    [([_JAN, _APRIL], _APRIL.isoformat()), ([], "no edition selected")],
    ids=["unlisted", "empty"],
)
def test_a_selection_the_manifest_cannot_serve_is_refused_before_any_write(
    tmp_path, store, selected, message
):
    repo, conn, db = store
    manifest = _write_manifest(tmp_path, [_stage(tmp_path, _JAN), _stage(tmp_path, _JUL)])

    with pytest.raises(ManifestError, match=message):
        import_manifest(manifest, conn, db, editions=selected)

    assert repo.list_all() == []
