"""Check verify_matt_skills.check() against a one-skill upstream repository built offline.

A temporary folder holds a Git repository with one upstream skill (SKILL.md and a nested
file) and a root that installs it beside the project skills, with its skills-lock.json entry.
check() compares the two as it compares the real tree with a clone of mattpocock/skills, but
without the network. The fixture uses the real git, and both its git and check() run without
any inherited GIT_* variable, so a GIT_DIR that a hook or a wrapper passes on never turns
their writes or reads to another repository. Everything stays in the temporary folder,
removed afterwards. A .env* name in a skill, which check() must refuse before it reads any
file, is only ever a Git tree entry or a name in a patched folder listing: the tests write no
such file. main() runs once, offline: its clone of GitHub is pointed at the fixture upstream.
Standard library only:

    python3 -m unittest discover -s tools/skills -p 'test_*.py' -v
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_SPEC = importlib.util.spec_from_file_location(
    "verify_matt_skills", Path(__file__).resolve().parent / "verify_matt_skills.py"
)
verify = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(verify)

FILES = {
    "SKILL.md": b"---\nname: demo\ndescription: The one upstream skill of the verifier"
    b" test.\n---\n\nA fixture, not a skill to use.\n",
    "references/notes.md": b"A nested file, so the hash covers a sub-folder.\n",
}
# The hash skills@1.9.1 records for exactly these files, from its computeSkillFolderHash.
HASH = "f1944c64a7fad431db984c9bae22ba8189c03d5fe336a40bac528586382009d9"
URL = "https://github.com/mattpocock/skills.git"  # what main() clones; no test reaches it

# Fixture commits carry their own identity, since CI runners have none.
IDENTITY = (
    "-c",
    "user.name=verify-test",
    "-c",
    "user.email=verify-test@example.invalid",
)


def isolated_env() -> dict[str, str]:
    """This process's environment without any GIT_* variable and without Git configuration.

    GIT_DIR, GIT_WORK_TREE and GIT_INDEX_FILE, as a Git hook or a wrapper passes them on, make
    git use that repository and index in whatever folder it runs; they go, with the other
    repository-local variables (git rev-parse --local-env-vars) and every other GIT_* one.
    No user or system configuration is read: no signing, no hooks.
    """
    own = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    return {**own, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def fixture_git(*args: str, cwd: Path) -> str:
    """Run git for the fixture in isolated_env() and return its output."""
    done = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=isolated_env(),
        input="",
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout.strip()


def build(work: Path, listed: str = "") -> tuple[Path, Path, str]:
    """An upstream repository with one skill and a root that installs it: checkout, root, commit.

    listed adds a file of that name to the upstream skill as a tree entry only (an empty blob
    staged by its id), so no file of that name is written anywhere.
    """
    checkout = work / "upstream"
    root = work / "root"
    installed = root / ".claude" / "skills"
    for folder in (checkout / "skills" / "engineering" / "demo", installed / "demo"):
        for rel, data in FILES.items():
            (folder / rel).parent.mkdir(parents=True, exist_ok=True)
            (folder / rel).write_bytes(data)
    for name in verify.PROJECT:  # check() expects exactly these beside upstream's
        (installed / name).mkdir()
        (installed / name / "SKILL.md").write_text("a project skill\n", encoding="utf-8")
    fixture_git("init", "--quiet", cwd=checkout)
    fixture_git("add", "--all", cwd=checkout)
    if listed:
        blob = fixture_git("hash-object", "-w", "--stdin", cwd=checkout)
        entry = f"100644,{blob},skills/engineering/demo/{listed}"
        fixture_git("update-index", "--add", "--cacheinfo", entry, cwd=checkout)
    fixture_git(*IDENTITY, "commit", "--quiet", "-m", "one skill", cwd=checkout)
    return checkout, root, fixture_git("rev-parse", "HEAD", cwd=checkout)


def lock_entry(commit: str) -> dict[str, str]:
    """The lock entry the CLI writes for the one skill at commit."""
    return {
        "source": "mattpocock/skills",
        "ref": commit,
        "commit": commit,
        "sourceType": "github",
        "skillPath": "skills/engineering/demo/SKILL.md",
        "computedHash": HASH,
        "installMode": "copy",
    }


class LockEntryTest(unittest.TestCase):
    """The lock entry of the one skill, as the CLI writes it and with one field changed."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.work = Path(tempfile.mkdtemp(prefix="verify-skills-"))
        cls.addClassCleanup(shutil.rmtree, cls.work)
        cls.checkout, cls.root, cls.commit = build(cls.work)
        cls.entry = lock_entry(cls.commit)

    def problems(self, entry: dict[str, str]) -> list[str]:
        """What check() reports with entry as the skill's lock entry."""
        lock = {"version": 2, "skills": {"demo": entry}}
        (self.root / "skills-lock.json").write_text(json.dumps(lock), encoding="utf-8")
        # check() runs git itself: in isolated_env() too, so it reads the fixture's repository.
        isolated = mock.patch.dict(os.environ, isolated_env(), clear=True)
        with isolated, contextlib.redirect_stdout(io.StringIO()):
            return verify.check(self.root, self.checkout, self.commit)

    def test_the_entry_the_cli_writes_matches(self) -> None:
        self.assertEqual(self.problems(self.entry), [])

    def test_a_changed_field_is_one_problem(self) -> None:
        for field, value in (
            ("source", "someone-else/skills"),
            ("ref", "main"),
            ("sourceType", "local"),
            ("computedHash", "0" * 64),
        ):
            with self.subTest(field=field):
                found = self.problems({**self.entry, field: value})
                self.assertEqual(len(found), 1, found)
                self.assertTrue(found[0].startswith("demo: lock entry "), found)

    def test_a_skill_name_filter_is_one_problem(self) -> None:
        found = self.problems({**self.entry, "skillName": "demo"})
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("demo: lock entry "), found)


class DeniedNameTest(unittest.TestCase):
    """A .env* name in the upstream skill or under the installed one: check() reports it and
    reads no skill file, neither from a folder nor as a Git blob (AGENTS.md, Environment)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.work = Path(tempfile.mkdtemp(prefix="verify-denied-"))
        cls.addClassCleanup(shutil.rmtree, cls.work)
        cls.listed = build(cls.work / "listed", listed=".env.example")
        cls.clean = build(cls.work / "clean")

    def check(self, fixture: tuple[Path, Path, str]) -> tuple[list[str], list[str]]:
        """What check() reports for fixture, and each skill file it read (name or blob id)."""
        checkout, root, commit = fixture
        lock = {"version": 2, "skills": {"demo": lock_entry(commit)}}
        (root / "skills-lock.json").write_text(json.dumps(lock), encoding="utf-8")
        reads: list[str] = []
        read_bytes, git = Path.read_bytes, verify.git

        def reading(path: Path) -> bytes:
            reads.append(path.name)
            return b"" if path.name.startswith(".env") else read_bytes(path)

        def blobs(*args: str, cwd: Path) -> bytes:
            if args[0] == "cat-file":
                reads.append(f"blob {args[-1]}")
            return git(*args, cwd=cwd)

        isolated = mock.patch.dict(os.environ, isolated_env(), clear=True)
        files = mock.patch.object(Path, "read_bytes", reading)
        blob_ids = mock.patch.object(verify, "git", blobs)
        quiet = contextlib.redirect_stdout(io.StringIO())
        with isolated, files, blob_ids, quiet:
            return verify.check(root, checkout, commit), reads

    def test_an_upstream_env_name_stops_check_before_any_read(self) -> None:
        found, reads = self.check(self.listed)
        self.assertEqual(found, ["demo/.env.example: a .env* name; no file read or hashed"])
        self.assertEqual(reads, [], "check() read skill files after a .env* name")

    def test_an_installed_env_name_stops_check_before_any_read(self) -> None:
        # The walk of the installed skill lists .env.local, a file that is never written.
        folder = self.clean[1] / ".claude" / "skills" / "demo"
        env_file = folder / ".env.local"
        rglob, is_file = Path.rglob, Path.is_file

        def listing(path: Path, *args, **kwargs):
            yield from rglob(path, *args, **kwargs)
            if path == folder:
                yield env_file

        def file(path: Path, *args, **kwargs) -> bool:
            return path == env_file or is_file(path, *args, **kwargs)

        listed = mock.patch.object(Path, "rglob", listing)
        with listed, mock.patch.object(Path, "is_file", file):
            found, reads = self.check(self.clean)
        self.assertEqual(found, ["demo/.env.local: a .env* name; no file read or hashed"])
        self.assertEqual(reads, [], "check() read skill files after a .env* name")


def decoy_repository(folder: Path, origin: Path | None = None) -> Path:
    """A repository with a commit of its own and work in progress, as a hook's GIT_DIR names it.

    With origin it starts as a clone of origin, so it holds origin's commits as well.
    """
    if origin:
        fixture_git("clone", "--quiet", str(origin), str(folder), cwd=folder.parent)
    else:
        folder.mkdir()
        fixture_git("init", "--quiet", cwd=folder)
    (folder / "committed.txt").write_text("committed\n", encoding="utf-8")
    fixture_git("add", "committed.txt", cwd=folder)
    fixture_git(*IDENTITY, "commit", "--quiet", "-m", "decoy", cwd=folder)
    # Work in progress that nothing here may stage or commit.
    (folder / "in-progress.txt").write_text("not for any commit\n", encoding="utf-8")
    return folder


def repository_state(repo: Path) -> tuple[str, str, str]:
    """HEAD, its branch (HEAD when detached) and the status of repo."""
    return (
        fixture_git("rev-parse", "HEAD", cwd=repo),
        fixture_git("rev-parse", "--abbrev-ref", "HEAD", cwd=repo),
        fixture_git("status", "--porcelain", cwd=repo),
    )


class InheritedGitPathsTest(unittest.TestCase):
    """The fixture and main() under GIT_DIR, GIT_WORK_TREE or GIT_INDEX_FILE that name another
    repository, as a Git hook or a wrapper passes them on."""

    def test_the_fixture_leaves_an_inherited_repository_alone(self) -> None:
        work = Path(tempfile.mkdtemp(prefix="verify-inherited-")).resolve()
        self.addCleanup(shutil.rmtree, work)
        decoy = decoy_repository(work / "decoy")
        before = repository_state(decoy)
        inherited = {
            **isolated_env(),
            "GIT_DIR": str(decoy / ".git"),
            "GIT_WORK_TREE": str(decoy),
            "GIT_INDEX_FILE": str(decoy / ".git" / "index"),
        }
        done = subprocess.run(
            [sys.executable, "-m", "unittest", "test_verify_matt_skills.LockEntryTest"],
            cwd=Path(__file__).resolve().parent,
            env=inherited,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        after = repository_state(decoy)
        self.assertEqual(after, before, "the fixture wrote into the inherited repository")
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_main_leaves_an_inherited_repository_alone(self) -> None:
        # Run from a hook that names its repository with GIT_DIR and GIT_INDEX_FILE, main()'s own
        # git calls, the detached checkout in its temporary clone among them, must stay off it.
        work = Path(tempfile.mkdtemp(prefix="verify-main-")).resolve()
        self.addCleanup(shutil.rmtree, work)
        checkout, root, commit = build(work)
        lock = {"version": 2, "skills": {"demo": lock_entry(commit)}}
        (root / "skills-lock.json").write_text(json.dumps(lock), encoding="utf-8")
        fixture_git("init", "--quiet", cwd=root)  # main() finds the root with rev-parse
        decoy = decoy_repository(work / "decoy", origin=checkout)  # it holds that commit too
        before = repository_state(decoy)
        git = verify.git

        def offline(*args: str, cwd: Path) -> bytes:
            if args[0] == "clone":  # the fixture upstream stands in for GitHub
                self.assertIn(URL, args)
                args = tuple(str(checkout) if arg == URL else arg for arg in args)
            return git(*args, cwd=cwd)

        inherited = {
            **isolated_env(),
            "GIT_DIR": str(decoy / ".git"),
            "GIT_INDEX_FILE": str(decoy / ".git" / "index"),
        }
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(root)
        out = io.StringIO()
        environment = mock.patch.dict(os.environ, inherited, clear=True)
        argv = mock.patch.object(sys, "argv", ["verify_matt_skills.py", commit])
        cloned = mock.patch.object(verify, "git", offline)
        with environment, argv, cloned, contextlib.redirect_stdout(out):
            code = verify.main()
        after = repository_state(decoy)
        self.assertEqual(after, before, "main() wrote into the inherited repository")
        self.assertEqual(code, 0, out.getvalue())


if __name__ == "__main__":
    unittest.main()
