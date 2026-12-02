"""Offline tests for the standalone provisioning (analyst_provision.py, ADR-030, proposed).

No connection is opened: the download guard is checked before any request, the originals step
runs against a temporary repository whose files are present or missing, and the e5 step against
an empty Hugging Face cache in a temporary folder.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from huggingface_hub import constants

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_provision


def repo(tmp_path: Path, present: bool) -> Path:
    """A repository with one edition of one document, present (with its bytes) or not."""
    data = b"a stand-in workbook\n"
    relative = "data/raw/bag/al/2026-07-01/Liste.xlsx"
    if present:
        (tmp_path / relative).parent.mkdir(parents=True)
        (tmp_path / relative).write_bytes(data)
    manifest = tmp_path / "data" / "manifests" / "bag-al.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(
        json.dumps(
            {
                "manifest_version": 1,
                "tariff_system": "EAL",
                "editions": [
                    {
                        "effective_date": "2026-07-01",
                        "documents": [
                            {
                                "kind": "full_list_xlsx",
                                "path": relative,
                                "sha256": hashlib.sha256(data).hexdigest(),
                                "source_url": "https://www.bag.admin.ch/dam/Liste.xlsx",
                            }
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return manifest


@pytest.mark.parametrize(
    "url",
    [
        "http://www.bag.admin.ch/dam/doc.pdf",
        "https://example.org/doc.pdf",
        "https://bag.admin.ch.example.org/doc.pdf",
        "file:///etc/passwd",
    ],
)
def test_only_https_on_the_bag_domain_is_ever_fetched(tmp_path, url):
    with pytest.raises(
        analyst_provision.ProvisionError, match="only https on bag.admin.ch"
    ):
        analyst_provision.download(url, tmp_path / "x.pdf", "0" * 64)
    assert not (tmp_path / "x.pdf").exists()


def test_a_present_original_with_its_hash_is_kept_and_not_fetched(tmp_path):
    (done,) = analyst_provision.originals(repo(tmp_path, present=True), offline=True)
    assert (done["action"], done["edition"], done["kind"]) == (
        "present",
        "2026-07-01",
        "full_list_xlsx",
    )


def test_offline_a_missing_or_changed_original_fails_without_a_download(tmp_path):
    manifest = repo(tmp_path, present=False)
    with pytest.raises(
        analyst_provision.ProvisionError, match="--offline forbids a download"
    ):
        analyst_provision.originals(manifest, offline=True)
    changed = repo(tmp_path / "changed", present=True)
    (changed.parents[2] / "data/raw/bag/al/2026-07-01/Liste.xlsx").write_bytes(
        b"other bytes"
    )
    with pytest.raises(
        analyst_provision.ProvisionError, match="--offline forbids a download"
    ):
        analyst_provision.originals(changed, offline=True)


def test_offline_a_missing_e5_model_fails_and_nothing_is_written(tmp_path, monkeypatch):
    monkeypatch.setattr(constants, "HF_HUB_CACHE", str(tmp_path / "hub"))
    with pytest.raises(
        analyst_provision.ProvisionError, match="e5 is not provisioned as pinned"
    ):
        analyst_provision.e5_model(offline=True)
    assert not (tmp_path / "hub").exists()
