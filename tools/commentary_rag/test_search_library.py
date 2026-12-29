"""The libraries behind the vectors are the measured ones.

An index names its model and settings, not the library that computed its vectors: after an upgrade it would open without a
word, and its passage vectors would be compared with question vectors of the other version. The environment is installed from
the lock file alone, so the upgrade is seen here first. This test then fails until the comparison is repeated with
docs/evidence/2026-12-23-search-library/scripts and its record named below (docs/adr/031-passage-index.md, 23 and 29 December).
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MEASURED = ROOT / "docs/evidence/2026-12-23-search-library/record.json"
LOCK = ROOT / "services/ingestion/uv.lock"
LIBRARIES = ("transformers", "tokenizers", "sentence-transformers", "torch")


def locked(text: str) -> dict[str, set[str]]:
    """Every version the lock holds of each library: more than one where a platform has its own."""
    packages = tomllib.loads(text)["package"]
    return {name: {p["version"].partition("+")[0] for p in packages if p["name"] == name} for name in LIBRARIES}


def unmeasured(text: str) -> dict[str, set[str]]:
    """The locked versions the measurement did not compare with the vectors in use."""
    measured = json.loads(MEASURED.read_text("utf-8"))["environments"]["after"]["packages"]
    return {name: versions for name, versions in locked(text).items() if versions != {measured[name]}}


def test_the_locked_search_libraries_are_the_measured_ones() -> None:
    assert unmeasured(LOCK.read_text("utf-8")) == {}, (
        "The vectors of a stored index come from other library versions. Repeat the measurement of "
        "docs/evidence/2026-12-23-search-library.md with the old and the new version before this lock lands."
    )


@pytest.mark.parametrize("name", LIBRARIES)
def test_an_upgrade_of_one_library_is_noticed(name: str) -> None:
    text = LOCK.read_text("utf-8")
    (version,) = locked(text)[name]
    upgraded = text.replace(f'name = "{name}"\nversion = "{version}', f'name = "{name}"\nversion = "{version}9')
    assert unmeasured(upgraded) == {name: {version + "9"}}
