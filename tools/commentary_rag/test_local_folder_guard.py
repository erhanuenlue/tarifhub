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


def test_a_path_written_under_the_local_folder_is_refused_before_it_is_resolved(
    local_guard: list[str], monkeypatch
) -> None:
    """The guard compares the path as written first: refusing it stats nothing under local/ (a
    resolved path would be stat'ed component by component; os.stat and os.lstat have no audit
    event, so they are wrapped here)."""
    seen: list[str] = []
    for name in ("stat", "lstat"):
        real = getattr(os, name)

        def probe(path, *args, _real=real, _name=name, **kwargs):
            if isinstance(path, str | bytes | os.PathLike):
                text = os.path.abspath(os.fsdecode(path))
                if text == str(LOCAL) or text.startswith(str(LOCAL) + os.sep):
                    seen.append(f"os.{_name}")
            return _real(path, *args, **kwargs)

        monkeypatch.setattr(os, name, probe)
    before = len(local_guard)
    with pytest.raises(PermissionError):
        open(LOCAL / "deeper" / "no-such-file", "rb")
    refused_with = list(seen)
    assert local_guard[before:] == ["open"]
    del local_guard[before:]
    os.path.realpath(LOCAL / "deeper")  # the probe's control: resolving the path stats local/
    assert seen[len(refused_with) :], "the probe saw no stat under local/: it would be blind"
    assert refused_with == []
