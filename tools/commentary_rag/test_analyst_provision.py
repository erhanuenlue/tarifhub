"""Offline tests for the standalone provisioning (analyst_provision.py, ADR-030).

No connection is opened: the download guard is checked before any request, the originals step
runs against a temporary repository whose files are present or missing, and the e5 step against
an empty Hugging Face cache in a temporary folder.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

import pytest
from huggingface_hub import constants

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_provision
import holdout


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


def no_split(monkeypatch, tmp_path: Path) -> None:
    """The frozen split put out of reach: a run that gets past the record check stops at the lock
    (it fails closed), so no test here reads the real split or a manifest."""
    monkeypatch.setattr(holdout, "SPLIT", tmp_path / "no-split" / "split.json")


def test_without_record_the_record_goes_to_the_system_temp_directory(
    tmp_path, monkeypatch, capsys
):
    """A native run names no --record: the record is a file in the system temp directory, whose
    folder the run prepares and checks before any step (the former default /data/provision.json
    cannot be created on a Mac, and the run failed only after its downloads)."""
    monkeypatch.delenv("TARIFHUB_ANALYST_PROVISION_RECORD", raising=False)
    temp = tmp_path / "temp"
    monkeypatch.setattr(tempfile, "tempdir", str(temp))
    no_split(monkeypatch, tmp_path)
    code = analyst_provision.main(["--offline", "--manifest", str(tmp_path / "absent.json")])
    printed = capsys.readouterr()
    assert code == analyst_provision.EXIT_FAILED, "the unreadable split did not stop the run"
    assert "cannot be written" not in printed.err
    assert temp.is_dir(), "the record's folder in the temp directory was not prepared first"
    assert list(temp.iterdir()) == [], "the check left a file behind"


@pytest.mark.parametrize("given", ["flag", "environment", "default"])
def test_an_unwritable_record_target_fails_before_any_step(tmp_path, monkeypatch, capsys, given):
    """A record that cannot be written stops the run before the lock, a manifest or a download is
    touched, with one message that names the target and the two ways to move it."""
    monkeypatch.delenv("TARIFHUB_ANALYST_PROVISION_RECORD", raising=False)
    no_split(monkeypatch, tmp_path)
    blocker = tmp_path / "a-file"  # a regular file where the record's folder would be
    blocker.write_text("not a folder\n", encoding="utf-8")
    target = blocker / "provision.json"
    argv = ["--offline", "--manifest", str(tmp_path / "absent.json")]
    if given == "flag":
        argv += ["--record", str(target)]
    elif given == "environment":
        monkeypatch.setenv("TARIFHUB_ANALYST_PROVISION_RECORD", str(target))
    else:
        monkeypatch.setattr(tempfile, "tempdir", str(blocker))
        target = blocker / "tarifhub-analyst-provision.json"
    code = analyst_provision.main(argv)
    (line,) = capsys.readouterr().err.splitlines()
    assert code == analyst_provision.EXIT_FAILED
    assert line.startswith(f"provisioning failed: the record cannot be written to {target}"), line
    assert "--record" in line and "TARIFHUB_ANALYST_PROVISION_RECORD" in line, line
