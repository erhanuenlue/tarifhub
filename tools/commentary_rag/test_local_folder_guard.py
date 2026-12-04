"""The pilot's tests never touch the git-ignored local/ folder, which holds local run artifacts and
derived copies of held-out material: conftest.py refuses every open, listing and file operation
under it, whether or not the folder exists."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

LOCAL = Path(__file__).resolve().parent / "local"


def test_an_open_or_a_listing_under_the_local_folder_is_refused(local_guard: list[str]) -> None:
    """Refused before the system call, and recorded, so a test that caught it still fails."""
    before = len(local_guard)
    with pytest.raises(PermissionError):
        open(LOCAL / "no-such-file", "rb")
    with pytest.raises(PermissionError):
        os.listdir(LOCAL)
    with pytest.raises(PermissionError):
        (LOCAL / "no-such-run").mkdir()
    assert local_guard[before:] == ["open", "os.listdir", "os.mkdir"]
    del local_guard[before:]


def test_a_folder_of_the_test_is_used_as_before(tmp_path: Path, local_guard: list[str]) -> None:
    """A test's own folder, even one named local, is not the repository's local/ folder."""
    before = len(local_guard)
    own = tmp_path / "local"
    own.mkdir()
    (own / "run.json").write_text("{}", encoding="utf-8")
    assert os.listdir(own) == ["run.json"]
    assert (own / "run.json").read_text(encoding="utf-8") == "{}"
    assert local_guard[before:] == []
