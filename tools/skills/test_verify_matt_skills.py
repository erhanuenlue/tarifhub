"""Check verify_matt_skills.check() against a one-skill upstream repository built offline.

A temporary folder holds a Git repository with one upstream skill (SKILL.md and a nested
file) and a root that installs it beside the project skills, with its skills-lock.json entry.
check() compares the two as it compares the real tree with a clone of mattpocock/skills, but
without the network. The fixture uses the real git, and both its git and check() run without
any inherited GIT_* variable, so a GIT_DIR that a hook or a wrapper passes on never turns
their writes or reads to another repository. Everything stays in the temporary folder,
removed afterwards. A .env* name in a skill, which check() must refuse before it reads any
file, is only ever a Git tree entry or a name in a patched folder listing: the tests write no
such file. main() runs offline: its clone of GitHub is pointed at a fixture upstream.
Standard library only:

    python3 -m unittest discover -s tools/skills -p 'test_*.py' -v
"""

from __future__ import annotations

import contextlib
import hashlib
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
            skills, refused = verify.inventory(self.checkout, self.commit)
            self.assertEqual(refused, [])
            return verify.check(self.root, skills, self.commit, self.checkout)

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

    def check(self, fixture: tuple[Path, Path, str]) -> tuple[list[str], list[list[str]]]:
        """What inventory() then check() report for fixture, and the skill files each of them read
        (a name or a blob id): every file is read through read_regular() or git cat-file."""
        checkout, root, commit = fixture
        lock = {"version": 2, "skills": {"demo": lock_entry(commit)}}
        (root / "skills-lock.json").write_text(json.dumps(lock), encoding="utf-8")
        by_inventory: list[str] = []
        by_check: list[str] = []
        reads = [by_inventory]  # where the next read is recorded
        read_regular, git = verify.read_regular, verify.git

        def reading(path: Path) -> bytes:
            reads[0].append(path.name)
            return b"" if path.name.startswith(".env") else read_regular(path)

        def blobs(*args: str, cwd: Path) -> bytes:
            if args[0] == "cat-file":
                reads[0].append(f"blob {args[-1]}")
            return git(*args, cwd=cwd)

        isolated = mock.patch.dict(os.environ, isolated_env(), clear=True)
        files = mock.patch.object(verify, "read_regular", reading)
        blob_ids = mock.patch.object(verify, "git", blobs)
        quiet = contextlib.redirect_stdout(io.StringIO())
        with isolated, files, blob_ids, quiet:
            skills, found = verify.inventory(checkout, commit)
            reads[0] = by_check
            if not found:
                found = verify.check(root, skills, commit, checkout)
        return found, [by_inventory, by_check]

    def test_an_upstream_env_name_stops_check_before_any_read(self) -> None:
        found, (by_inventory, by_check) = self.check(self.listed)
        problem = f"{DEMO}/.env.example: a .env* name in the upstream tree; nothing read"
        self.assertEqual(found, [problem])
        self.assertEqual(by_inventory + by_check, [], "a file was read after a .env* name")

    def test_an_installed_env_name_stops_check_before_any_read(self) -> None:
        # The walk of the installed skill lists .env.local, a file that is never written.
        folder = self.clean[1] / ".claude" / "skills" / "demo"
        entries = verify.entries

        def listing(path: Path) -> dict[str, os.stat_result]:
            found = entries(path)
            if path == folder:
                found[".env.local"] = os.lstat(folder / "SKILL.md")  # a regular file's lstat
            return found

        with mock.patch.object(verify, "entries", listing):
            found, (_, by_check) = self.check(self.clean)
        self.assertEqual(found, ["demo/.env.local: a .env* name; no file read or hashed"])
        self.assertEqual(by_check, [], "check() read a skill file after a .env* name")


def decoy_repository(folder: Path) -> Path:
    """A repository with a commit of its own and work in progress, as a hook's GIT_DIR names it."""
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
        # Without the fixture's commit: main() fails unless it reads its own clone.
        decoy = decoy_repository(work / "decoy")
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


DEMO = "skills/engineering/demo"
DEMO_FILES = {f"{DEMO}/{rel}": data for rel, data in FILES.items()}


def upstream_repo(
    folder: Path,
    files: dict[str, bytes],
    executable: tuple[str, ...] = (),
    tree_only: tuple[str, ...] = (),
) -> str:
    """A Git repository holding files (path: bytes), the executable ones marked, and the paths in
    tree_only as tree entries only (an empty blob staged by its id): those names are never
    written. Returns its commit."""
    folder.mkdir(parents=True, exist_ok=True)
    for rel, data in files.items():
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_bytes(data)
    for rel in executable:
        (folder / rel).chmod(0o755)
    fixture_git("init", "--quiet", cwd=folder)
    fixture_git("add", "--all", cwd=folder)
    for rel in tree_only:
        blob = fixture_git("hash-object", "-w", "--stdin", cwd=folder)
        fixture_git("update-index", "--add", "--cacheinfo", f"100644,{blob},{rel}", cwd=folder)
    fixture_git(*IDENTITY, "commit", "--quiet", "-m", "upstream", cwd=folder)
    return fixture_git("rev-parse", "HEAD", cwd=folder)


def cli_hash(files: dict[str, bytes]) -> str:
    """The content hash skills@1.9.1 records for a skill folder holding files (path: bytes)."""
    digest = hashlib.sha256()
    for path, content in sorted((rel.encode(), data) for rel, data in files.items()):
        if b"\0" not in content and b"\r\n" in content:
            content = content.replace(b"\r\n", b"\n")
        digest.update(path + b"\0" + str(len(content)).encode() + b"\0" + content)
    return digest.hexdigest()


class MainTest(unittest.TestCase):
    """main() offline, as a hook or a person runs it, against a fixture built for each case: its
    clone of GitHub comes from the fixture upstream, and every git call it makes is recorded."""

    def setUp(self) -> None:
        self.work = Path(tempfile.mkdtemp(prefix="verify-main-")).resolve()
        self.addCleanup(shutil.rmtree, self.work)

    def fixture(
        self,
        upstream: dict[str, bytes] | None = None,
        executable: tuple[str, ...] = (),
        tree_only: tuple[str, ...] = (),
        version: object = 2,
    ) -> tuple[Path, Path, str]:
        """The upstream repository (by default the one demo skill) and a git-initialised root that
        installs demo as upstream has it, beside the project skills, recorded in a lock of that
        version. Returns upstream, root, commit."""
        case = Path(tempfile.mkdtemp(dir=self.work))
        files = DEMO_FILES if upstream is None else upstream
        commit = upstream_repo(case / "upstream", files, executable, tree_only)
        root = case / "root"
        demo = {rel[len(DEMO) + 1 :]: data for rel, data in files.items() if rel.startswith(f"{DEMO}/")}
        folder = root / ".claude" / "skills" / "demo"
        for rel, data in demo.items():
            (folder / rel).parent.mkdir(parents=True, exist_ok=True)
            (folder / rel).write_bytes(data)
            if f"{DEMO}/{rel}" in executable:
                (folder / rel).chmod(0o755)
        for name in verify.PROJECT:
            (root / ".claude" / "skills" / name).mkdir(parents=True)
            (root / ".claude" / "skills" / name / "SKILL.md").write_bytes(b"a project skill\n")
        entry = {
            "source": "mattpocock/skills",
            "ref": commit,
            "commit": commit,
            "sourceType": "github",
            "skillPath": f"{DEMO}/SKILL.md",
            "computedHash": cli_hash(demo),
            "installMode": "copy",
        }
        lock: dict[str, object] = {} if version is None else {"version": version}
        lock["skills"] = {"demo": entry}
        (root / "skills-lock.json").write_text(json.dumps(lock), encoding="utf-8")
        fixture_git("init", "--quiet", cwd=root)
        return case / "upstream", root, commit

    def main(self, root: Path, upstream: Path, *argv: str) -> tuple[int, str, list[tuple[str, ...]]]:
        """main() from root with argv: its exit code, its output and the git calls it made."""
        calls: list[tuple[str, ...]] = []
        git = verify.git

        def offline(*args: str, cwd: Path) -> bytes:
            calls.append(args)
            if args[0] == "clone":  # the fixture upstream stands in for GitHub
                self.assertIn(URL, args)
                args = tuple(str(upstream) if arg == URL else arg for arg in args)
            return git(*args, cwd=cwd)

        out = io.StringIO()
        environment = mock.patch.dict(os.environ, isolated_env(), clear=True)
        command = mock.patch.object(sys, "argv", ["verify_matt_skills.py", *argv])
        recorded = mock.patch.object(verify, "git", offline)
        here = os.getcwd()
        os.chdir(root)
        try:
            with environment, command, recorded, contextlib.redirect_stdout(out):
                code = verify.main()
        finally:
            os.chdir(here)
        return code, out.getvalue(), calls

    def test_the_recorded_hash_is_the_cli_hash(self) -> None:
        self.assertEqual(cli_hash(FILES), HASH)

    def test_upstream_is_read_from_git_objects_only(self) -> None:
        upstream, root, commit = self.fixture()
        code, out, calls = self.main(root, upstream, commit)
        self.assertEqual(code, 0, out)
        clones = [call for call in calls if call[0] == "clone"]
        self.assertEqual(len(clones), 1, calls)
        self.assertIn("--no-checkout", clones[0])
        self.assertEqual([call for call in calls if call[0] == "checkout"], [])

    def test_an_env_name_anywhere_upstream_stops_before_any_read(self) -> None:
        # A tree entry only: neither the fixture nor main() writes a file of that name.
        upstream, root, commit = self.fixture(tree_only=(".env",))
        code, out, calls = self.main(root, upstream, commit)
        self.assertEqual(code, 1, out)
        self.assertIn(".env: a .env* name in the upstream tree; nothing read", out)
        self.assertEqual([call for call in calls if call[0] == "cat-file"], [])

    def test_a_skill_under_a_non_ascii_folder_is_inventoried(self) -> None:
        extra = {"skills/\u00ebngineering/extra/SKILL.md": b"---\nname: extra\n---\n"}
        upstream, root, commit = self.fixture({**DEMO_FILES, **extra})
        code, out, _ = self.main(root, upstream, commit)
        self.assertEqual(code, 1, out)
        self.assertIn("extra: not installed", out)

    def test_a_skill_without_a_category_folder_is_inventoried(self) -> None:
        solo = {"skills/solo/SKILL.md": b"---\nname: solo\n---\n"}
        upstream, root, commit = self.fixture({**DEMO_FILES, **solo})
        code, out, _ = self.main(root, upstream, commit)
        self.assertEqual(code, 1, out)
        self.assertIn("solo: not installed", out)

    def test_two_skills_with_one_name_are_refused(self) -> None:
        twin = {"skills/misc/demo/SKILL.md": b"---\nname: demo\n---\n"}
        upstream, root, commit = self.fixture({**DEMO_FILES, **twin})
        code, out, _ = self.main(root, upstream, commit)
        self.assertEqual(code, 1, out)
        self.assertIn("demo: several skills install as demo", out)

    def test_the_commit_must_be_a_full_sha(self) -> None:
        # Recorded as ref and commit in the lock, the short form would otherwise match itself.
        for label in ("abbreviated SHA", "branch name"):
            with self.subTest(commit=label):
                upstream, root, commit = self.fixture()
                if label == "branch name":
                    short = fixture_git("rev-parse", "--abbrev-ref", "HEAD", cwd=upstream)
                else:
                    short = commit[:7]
                lock = json.loads((root / "skills-lock.json").read_text(encoding="utf-8"))
                lock["skills"]["demo"].update(ref=short, commit=short)
                (root / "skills-lock.json").write_text(json.dumps(lock), encoding="utf-8")
                code, out, _ = self.main(root, upstream, short)
                self.assertEqual(code, 1, out)
                self.assertIn("pass the full 40-character commit SHA", out)

    def test_the_lock_must_be_version_2(self) -> None:
        for version in (1, None):
            with self.subTest(version=version):
                upstream, root, commit = self.fixture(version=version)
                code, out, _ = self.main(root, upstream, commit)
                self.assertEqual(code, 1, out)
                self.assertIn(f"skills-lock.json: version {version!r}, expected 2", out)

    def test_links_are_mismatches_and_never_followed(self) -> None:
        def file_link(case: Path, root: Path) -> None:
            notes = root / ".claude" / "skills" / "demo" / "references" / "notes.md"
            (case / "elsewhere.md").write_bytes(notes.read_bytes())
            notes.unlink()
            notes.symlink_to(case / "elsewhere.md")

        def folder_link(case: Path, root: Path) -> None:
            (case / "elsewhere").mkdir()
            (case / "elsewhere" / "unverified.md").write_bytes(b"not upstream\n")
            (root / ".claude" / "skills" / "demo" / "alias").symlink_to(case / "elsewhere")

        def dangling_link(case: Path, root: Path) -> None:
            (root / ".claude" / "skills" / "demo" / "gone").symlink_to(case / "missing")

        def lock_link(case: Path, root: Path) -> None:
            (root / "skills-lock.json").rename(case / "lock.json")
            (root / "skills-lock.json").symlink_to(case / "lock.json")

        def skill_link(case: Path, root: Path) -> None:
            (root / ".claude" / "skills" / "demo").rename(case / "demo")
            (root / ".claude" / "skills" / "demo").symlink_to(case / "demo")

        cases = (
            (file_link, "demo: links or special files, not followed: ['references/notes.md']"),
            (folder_link, "demo: links or special files, not followed: ['alias']"),
            (dangling_link, "demo: links or special files, not followed: ['gone']"),
            (lock_link, "skills-lock.json: not a regular file; not read"),
            (skill_link, "demo: not a folder (a link or a file); not read"),
        )
        for change, problem in cases:
            with self.subTest(link=change.__name__):
                upstream, root, commit = self.fixture()
                change(root.parent, root)
                code, out, _ = self.main(root, upstream, commit)
                self.assertEqual(code, 1, out)
                self.assertIn(problem, out)

    def test_a_stray_file_beside_the_skill_folders_is_ignored(self) -> None:
        # A file is no skill: Finder's .DS_Store beside the folders must not fail the check.
        upstream, root, commit = self.fixture()
        (root / ".claude" / "skills" / ".DS_Store").write_bytes(b"\0\0\0\1Bud1")
        code, out, _ = self.main(root, upstream, commit)
        self.assertEqual(code, 0, out)

    def test_the_project_owned_plugin_is_a_project_skill(self) -> None:
        # tarifhub-evals holds a plugin (manifest, skill, agent), not upstream's layout.
        upstream, root, commit = self.fixture()
        plugin = root / ".claude" / "skills" / "tarifhub-evals"
        for rel in (".claude-plugin/plugin.json", "skills/assess-design/SKILL.md", "agents/a.md"):
            (plugin / rel).parent.mkdir(parents=True, exist_ok=True)
            (plugin / rel).write_bytes(b"the project's own plugin\n")
        code, out, _ = self.main(root, upstream, commit)
        self.assertEqual(code, 0, out)
        self.assertIn("'tarifhub-evals'", out.splitlines()[1])  # the project skills line

    def test_the_executable_bit_is_the_owner_bit_git_records(self) -> None:
        # Run by a user other than the owner, os.access says no execute; Git's bit is set.
        script = f"{DEMO}/run.sh"
        files = {**DEMO_FILES, script: b"#!/bin/sh\n"}
        upstream, root, commit = self.fixture(files, executable=(script,))
        with mock.patch.object(os, "access", return_value=False):
            code, out, _ = self.main(root, upstream, commit)
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
