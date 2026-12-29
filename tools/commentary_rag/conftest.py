"""The pilot suite needs the ingestion ``ai`` extra (the ``anthropic`` client), the ``dev``
extra's ``pytest-socket`` and poppler's ``pdftotext``. Without one of them, the run stops with
this message instead of skipping tests. Each test runs with pytest-socket's block on: creating a
Python socket other than a Unix socket raises ``SocketBlockedError``, so a test that tries to
reach the network fails instead of connecting."""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

# The git-ignored local/ folder holds local run artifacts, not tests: collection never descends into it.
collect_ignore = ["local"]

# Those artifacts include derived copies of held-out material, so no test touches that folder
# either: an audit hook refuses an open, a listing, a change of directory or a file operation
# under it before the system call, and records the event, so that a test whose code caught the
# refusal still fails.
LOCAL = Path(__file__).resolve().parent / "local"
# local/ as written and under its resolved parent: resolving local/ itself would stat it
_LOCAL = {str(LOCAL), os.path.join(os.path.realpath(LOCAL.parent), LOCAL.name)}
_REFUSED = frozenset(
    {
        "open",
        "os.listdir",
        "os.scandir",
        "os.chdir",
        "os.mkdir",
        "os.remove",
        "os.rename",
        "os.rmdir",
        "glob.glob",
        "glob.glob/2",
        "shutil.copytree",
        "shutil.rmtree",
    }
)
_reached: list[str] = []


def _refuse_local(event: str, args: tuple) -> None:
    """Refuse an operation under local/ (an audit hook: it runs before the system call)."""
    if event not in _REFUSED:
        return
    for arg in args[:2]:
        if isinstance(arg, str | bytes | os.PathLike):
            written = os.path.abspath(os.fsdecode(arg))  # no file system access
            # a path written under local/ is refused before anything resolves (and stats) it
            for path in (written, None):
                path = path or os.path.realpath(written)
                if any(path == root or path.startswith(root + os.sep) for root in _LOCAL):
                    _reached.append(event)
                    raise PermissionError(
                        f"the pilot's tests do not touch {LOCAL.name}/ ({event})"
                    )


sys.addaudithook(_refuse_local)


def pytest_configure(config: pytest.Config) -> None:
    """Refuse the whole run when a dependency of the pilot's tests is missing."""
    missing = []
    if importlib.util.find_spec("anthropic") is None:
        missing.append("the anthropic client (sync services/ingestion with --extra ai --extra dev)")
    if importlib.util.find_spec("pytest_socket") is None:
        missing.append("pytest-socket (sync services/ingestion with --extra ai --extra dev)")
    if shutil.which("pdftotext") is None:
        missing.append("poppler's pdftotext (brew install poppler, apt-get install poppler-utils)")
    if missing:
        raise pytest.UsageError("tools/commentary_rag tests need " + " and ".join(missing))


@pytest.fixture(autouse=True)
def _block_network() -> Iterator[None]:
    """Block new Python sockets, Unix sockets excepted, for one test and lift the block after it.

    pytest-socket is imported here, not at the top, so that a missing package reaches the
    refusal above instead of failing the import of this file.
    """
    import pytest_socket  # noqa: PLC0415

    pytest_socket.disable_socket(allow_unix_socket=True)
    yield
    pytest_socket.enable_socket()


@pytest.fixture(autouse=True)
def _no_judge_keys(monkeypatch) -> None:
    """No judge key and no switch of a check from the shell: the source check stays off unless a
    test configures it and the second check is in its committed mode without a key, so no test can
    reach a judge's provider; the import reads with the reader import_reader.json names."""
    for name in (
        "TARIFHUB_ANALYST_IMPORT_READER",
        "OPENAI_API_KEY",
        "TYPESAFE_API_KEY",
        "GEMINI_API_KEY",
        "TARIFHUB_ANALYST_VERIFIER",
        "TARIFHUB_ANALYST_SECOND_CHECK",
        "TARIFHUB_ANALYST_POSITION_CHECK",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def _local_untouched() -> Iterator[None]:
    """Fail a test that reached into local/, also one whose code caught the refusal."""
    start = len(_reached)
    yield
    reached = _reached[start:]
    del _reached[start:]
    assert not reached, f"the test reached into tools/commentary_rag/local/: {reached}"


@pytest.fixture()
def local_guard() -> list[str]:
    """The operations under local/ the guard has refused (its own test reads and clears them)."""
    return _reached


# A synthetic intake for each test. The holdout admits a commentary only on a verified intake
# record bound to its SHA-256 and pinned with the lock's committed metadata (holdout.DOCUMENTS).
# test_change_brief._document records each synthetic commentary it writes (the dates its title
# page states) as one pinned file in a folder of the test's own, in force in this process; this
# module, put first on the PYTHONPATH of every child process a test starts, puts the same records
# in force there (the edition import's child would otherwise read the repository's metadata only).
INTAKE_HOOK = """# Written by conftest.py for one test: the test's synthetic intake records in force here.
import hashlib as _hashlib
import os as _os
import sys as _sys
from pathlib import Path as _Path


def _intake_pins():
    folder = _Path(_os.environ["HOLDOUT_TEST_INTAKE"])
    return {
        str(path): _hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(folder.glob("*.json"))
    }


if _os.environ.get("HOLDOUT_TEST_INTAKE"):
    _sys.path.insert(0, _os.environ["HOLDOUT_TEST_TOOLS"])
    import holdout as _intake_holdout

    _intake_holdout.DOCUMENTS = {**_intake_holdout.DOCUMENTS, **_intake_pins()}
"""


@pytest.fixture(autouse=True)
def _synthetic_intake(tmp_path_factory, monkeypatch) -> Iterator[None]:
    """The test's synthetic intake records in force, here and in its child processes."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import holdout  # noqa: PLC0415 - the module under test

    folder = tmp_path_factory.mktemp("intake")
    hook = tmp_path_factory.mktemp("intakehook")
    (hook / "sitecustomize.py").write_text(INTAKE_HOOK, encoding="utf-8")
    monkeypatch.setattr(holdout, "DOCUMENTS", dict(holdout.DOCUMENTS))  # records added in place
    monkeypatch.setenv("HOLDOUT_TEST_INTAKE", str(folder))
    monkeypatch.setenv("HOLDOUT_TEST_INTAKE_HOOK", str(hook / "sitecustomize.py"))
    monkeypatch.setenv("HOLDOUT_TEST_TOOLS", here)
    paths = [str(hook), os.environ.get("PYTHONPATH", "")]
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(p for p in paths if p))
    yield
