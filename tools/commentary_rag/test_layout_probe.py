"""Offline tests for layout_probe.py, the pdfplumber layout diagnostic: which commentary it opens.

The probe itself needs pdfplumber, which is in no environment of this repository, and a checkout
with the git-ignored BAG PDFs; these tests cover only the choice of the document, on an invented
manifest and invented bytes.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import holdout
import layout_probe

PDF = b"%PDF-1.7\n% invented bytes: nothing parses them here\n"
SEALED = "2027-01-01"  # the split's reserved slot: from here on a commentary is Z4 test material


def tree(tmp_path: Path, edition: str, *, write: bool = True) -> Path:
    """A root with one commentary PDF (unless ``write`` is false) and its manifest."""
    relative = f"data/raw/{edition}/commentary.pdf"
    if write:
        (tmp_path / relative).parent.mkdir(parents=True)
        (tmp_path / relative).write_bytes(PDF)
    document = {
        "kind": "commentary_pdf",
        "path": relative,
        "sha256": hashlib.sha256(PDF).hexdigest(),
    }
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"editions": [{"effective_date": edition, "documents": [document]}]}),
        encoding="utf-8",
    )
    return manifest


def test_an_edition_before_2027_is_read_once_and_checked_against_its_manifest_entry(tmp_path):
    manifest = tree(tmp_path, "2026-07-01")

    path, digest, content = layout_probe.verified_pdf(manifest, tmp_path, "2026-07-01")

    assert (path, content) == ("data/raw/2026-07-01/commentary.pdf", PDF)
    assert digest == hashlib.sha256(PDF).hexdigest()


def test_a_commentary_effective_from_2027_is_test_material_and_is_not_opened(tmp_path):
    # the manifest pins a PDF that is not there: a missing-file error would mean it was opened
    manifest = tree(tmp_path, SEALED, write=False)

    with pytest.raises(layout_probe.ProbeError, match="test material"):
        layout_probe.verified_pdf(manifest, tmp_path, SEALED)

    assert layout_probe.SEALED_FROM == holdout.SEALED_FROM == SEALED
