"""Run tools/skills/sync_matt_skills.sh with the real git and a stub npx.

Each run builds a fixture upstream (a Git repository with the skills demo and tool) and a fixture
checkout (a git-initialised folder with the project's own skills, an older demo, a lock that
records it, and the script and the verifier copied unchanged under tools/skills), then runs the
copy by its shebang. git is a logging shim in front of the real git; the run's Git configuration
(GIT_CONFIG_GLOBAL) points https://github.com/mattpocock/skills.git at the fixture upstream, so
nothing reaches GitHub, and the search for a checkout stops at the test's temporary folder
(GIT_CEILING_DIRECTORIES). The stub npx stands in for the skills CLI: it records its arguments,
folder, home and the names of its environment variables, then writes what the CLI writes into
an empty project (each requested skill folder and a version 2 lock), or what a case prepares
instead. Everything stays in the temporary folder, removed afterwards. No test writes a .env*
file: those names exist only as Git tree entries. Standard library only:

    python3 -m unittest discover -s tools/skills -p 'test_*.py' -v
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "sync_matt_skills.sh"
VERIFIER = HERE / "verify_matt_skills.py"
URL = "https://github.com/mattpocock/skills.git"
PROJECT = ("cas-audit", "cas-status", "new-source", "ship-it", "tarifhub-evals")
PROJECT_BODY = b"the project's own skill\n"
OLD_DEMO = b"---\nname: demo\ndescription: demo as an older pin had it.\n---\n"
UPSTREAM = {
    "README.md": b"The fixture upstream of the sync test.\n",
    "skills/engineering/demo/SKILL.md": b"---\nname: demo\ndescription: d\n---\n",
    "skills/engineering/demo/references/notes.md": b"A nested file.\n",
    "skills/misc/tool/SKILL.md": b"---\nname: tool\ndescription: t\n---\n",
    "skills/misc/tool/scripts/run.sh": b"#!/bin/sh\necho tool\n",
}
EXECUTABLE = ("skills/misc/tool/scripts/run.sh",)
FOLDERS = {"demo": "skills/engineering/demo", "tool": "skills/misc/tool"}
INSTALLER = ["--yes", "skills@1.9.1", "add"]  # then the source, then OPTIONS, then the names
OPTIONS = ["-a", "claude-code", "--copy", "-y"]
# Variables the shell of the stub npx adds by itself, beside what env -i passed.
SHELL_OWN = {"PWD", "OLDPWD", "SHLVL", "_"}

GIT_SHIM = r"""#!/bin/sh
printf 'git %s\n' "$*" >> @CALLS@
printf 'git %s |%s\n' "$*" "$(env | sed -n 's/^\(GIT_[A-Za-z0-9_]*\)=.*/ \1/p' | tr -d '\n')" \
  >> @ENVLOG@
exec @GIT@ "$@"
"""

NPX = r"""#!/bin/sh
log=@NPXLOG@
printf 'cwd %s\n' "$(pwd -P)" >> "$log"
printf 'home %s\n' "$HOME" >> "$log"
printf 'entries %s\n' "$(ls -A | tr '\n' ' ')" >> "$log"
for arg in "$@"; do printf 'arg %s\n' "$arg" >> "$log"; done
env | sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/env \1/p' >> "$log"
cp -R @OUTPUT@/. .
"""

# Pins skills@1.9.1 does not take as a commit: it accepts 40 hex digits only and reads any other
# suffix after @ as a skill filter, installing from upstream's default branch. The uppercase SHA
# holds no F and runs in a UTF-8 locale, where bash 3.2 (macOS /bin/bash) matches the range a-f
# against A to E as well. An empty argument is not the default pin.
BAD_PINS = (
    ("abbreviated SHA", "bbadaa6", {}),
    ("branch name", "main", {}),
    ("uppercase SHA", "0123456789ABCDE" * 2 + "0123456789", {"LC_ALL": "en_US.UTF-8"}),
    ("empty argument", "", {}),
)


def isolated_env() -> dict[str, str]:
    """This process's environment without any GIT_* variable and without Git configuration."""
    own = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    return {**own, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def fixture_git(*args: str, cwd: Path) -> str:
    """Run git for a fixture in isolated_env(), with its own identity, and return its output."""
    done = subprocess.run(
        ["git", "-c", "user.name=sync-test", "-c", "user.email=sync-test@example.invalid", *args],
        cwd=cwd,
        env=isolated_env(),
        input="",
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout.strip()


def upstream_repo(
    folder: Path,
    files: dict[str, bytes],
    executable: tuple[str, ...] = (),
    tree_only: tuple[str, ...] = (),
    links: tuple[tuple[str, str], ...] = (),
    submodules: tuple[str, ...] = (),
) -> str:
    """A Git repository holding files (the executable ones marked), tree_only paths as empty blobs
    staged by their ids (never written), links as link entries (path, target) and submodules as
    gitlink entries, staged the same way. Returns its commit."""
    folder.mkdir(parents=True)
    for rel, data in files.items():
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_bytes(data)
    for rel in executable:
        (folder / rel).chmod(0o755)
    fixture_git("init", "--quiet", cwd=folder)
    fixture_git("add", "--all", cwd=folder)
    staged = [(rel, "100644", "") for rel in tree_only] + [(p, "120000", t) for p, t in links]
    for rel, mode, data in staged:
        blob = subprocess.run(
            ["git", "hash-object", "-w", "--stdin"],
            cwd=folder,
            env=isolated_env(),
            input=data,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        fixture_git("update-index", "--add", "--cacheinfo", f"{mode},{blob},{rel}", cwd=folder)
    for rel in submodules:
        fixture_git("update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},{rel}", cwd=folder)
    fixture_git("commit", "--quiet", "-m", "upstream", cwd=folder)
    return fixture_git("rev-parse", "HEAD", cwd=folder)


def cli_hash(folder: Path) -> str:
    """The content hash skills@1.9.1 records for a skill folder: files by relative path."""
    digest = hashlib.sha256()
    files = sorted((p.relative_to(folder).as_posix().encode(), p) for p in folder.rglob("*"))
    for rel, path in files:
        if path.is_file():
            content = path.read_bytes()
            digest.update(rel + b"\0" + str(len(content)).encode() + b"\0" + content)
    return digest.hexdigest()


def cli_output(folder: Path, upstream: Path, commit: str, folders: dict[str, str]) -> None:
    """What skills add --copy writes into an empty project: each skill folder as upstream has it
    and a version 2 lock that records it."""
    skills = {}
    for name, path in sorted(folders.items()):
        target = folder / ".claude" / "skills" / name
        shutil.copytree(upstream / path, target)
        skills[name] = {
            "source": "mattpocock/skills",
            "ref": commit,
            "commit": commit,
            "sourceType": "github",
            "skillPath": f"{path}/SKILL.md",
            "computedHash": cli_hash(target),
            "installMode": "copy",
        }
    lock = json.dumps({"version": 2, "skills": skills}, indent=2) + "\n"
    (folder / "skills-lock.json").write_text(lock, encoding="utf-8")


def checkout(root: Path, lock: tuple[str, ...] = ("demo",), marker: bool = True) -> Path:
    """A fixture checkout: the script and the verifier under tools/skills, the project's own
    skills, an older demo, and a lock that records the names in lock; git-initialised when
    marker is True."""
    (root / "tools" / "skills").mkdir(parents=True)
    for source in (SCRIPT, VERIFIER):
        shutil.copy2(source, root / "tools" / "skills" / source.name)
    for name in PROJECT:
        (root / ".claude" / "skills" / name).mkdir(parents=True)
        (root / ".claude" / "skills" / name / "SKILL.md").write_bytes(PROJECT_BODY)
    (root / ".claude" / "skills" / "demo").mkdir()
    (root / ".claude" / "skills" / "demo" / "SKILL.md").write_bytes(OLD_DEMO)
    entries = {name: {"source": "mattpocock/skills"} for name in lock}
    (root / "skills-lock.json").write_text(
        json.dumps({"version": 2, "skills": entries}), encoding="utf-8"
    )
    if marker:
        fixture_git("init", "--quiet", cwd=root)
    return root


def snapshot(root: Path) -> dict[str, tuple[str, int, bytes]]:
    """Every entry of .claude/skills and the lock, from lstat: type, executable bit, bytes."""
    found = {}
    paths = [root / "skills-lock.json"] + sorted((root / ".claude" / "skills").rglob("*"))
    for path in paths:
        info = os.lstat(path)
        rel = path.relative_to(root).as_posix()
        if stat.S_ISLNK(info.st_mode):
            found[rel] = ("link", 0, os.readlink(path).encode())
        elif stat.S_ISDIR(info.st_mode):
            found[rel] = ("dir", 0, b"")
        else:
            found[rel] = ("file", info.st_mode & stat.S_IXUSR, path.read_bytes())
    return found


class SyncTest(unittest.TestCase):
    """The sync script, unchanged, with the real git, each run in a fresh fixture."""

    @classmethod
    def setUpClass(cls) -> None:
        # Resolved, so it compares with what pwd -P prints (macOS: /private/var/...).
        cls.work = Path(tempfile.mkdtemp(prefix="sync-skills-")).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.work)
        cls.git = shutil.which("git")
        if cls.git is None:
            raise RuntimeError("the sync test needs git")
        for tool in ("bash", "python3", "env", "sed", "cp", "mktemp"):
            if shutil.which(tool, path="/usr/bin:/bin") is None:
                raise RuntimeError(f"the sync test needs {tool} in /usr/bin or /bin")
        cls.runs = 0

    def prepare(
        self,
        files: dict[str, bytes] | None = None,
        folders: dict[str, str] | None = None,
        lock: tuple[str, ...] = ("demo",),
        marker: bool = True,
        **staged: tuple,
    ) -> SimpleNamespace:
        """One run's folder: the upstream repository (files, by default UPSTREAM, and staged
        entries for upstream_repo()), the checkout, the CLI's output for folders (by default
        demo and tool), the shim and the stub. Returns its paths and the commit."""
        type(self).runs += 1
        run = SimpleNamespace(folder=self.work / f"run-{self.runs}")
        run.upstream = run.folder / "upstream"
        run.commit = upstream_repo(
            run.upstream, UPSTREAM if files is None else files, EXECUTABLE, **staged
        )
        run.root = checkout(run.folder / "root", lock, marker)
        run.output = run.folder / "output"
        run.output.mkdir()
        cli_output(run.output, run.upstream, run.commit, FOLDERS if folders is None else folders)
        run.bin, run.home, run.tmp = (run.folder / name for name in ("bin", "home", "tmp"))
        for folder in (run.bin, run.home, run.tmp):
            folder.mkdir()
        run.calls, run.envlog, run.npxlog = (run.folder / f"{name}.log" for name in ("calls", "env", "npx"))
        for log in (run.calls, run.envlog):
            log.write_text("", encoding="utf-8")
        values = {
            "@CALLS@": run.calls,
            "@ENVLOG@": run.envlog,
            "@GIT@": self.git,
            "@NPXLOG@": run.npxlog,
            "@OUTPUT@": run.output,
        }
        for name, text in (("git", GIT_SHIM), ("npx", NPX)):
            for key, value in values.items():
                text = text.replace(key, shlex.quote(str(value)))
            (run.bin / name).write_text(text, encoding="utf-8")
            (run.bin / name).chmod(0o755)
        run.gitconfig = run.folder / "gitconfig"
        run.gitconfig.write_text(
            f'[url "{run.upstream}"]\n\tinsteadOf = {URL}\n', encoding="utf-8"
        )
        return run

    def sync(
        self,
        run: SimpleNamespace,
        args: list[str] | None = None,
        env: dict[str, str] | None = None,
        cwd: Path | None = None,
        script: Path | None = None,
    ) -> tuple[int, str, str]:
        """The checkout's copy of the script (or script), from cwd (by default the checkout),
        with args (by default the run's commit): exit code, stdout, stderr."""
        done = subprocess.run(
            [str(script or run.root / "tools" / "skills" / SCRIPT.name), *(
                [run.commit] if args is None else args
            )],
            env={
                "PATH": f"{run.bin}:/usr/bin:/bin",
                "HOME": str(run.home),
                "TMPDIR": str(run.tmp),
                "GIT_CONFIG_GLOBAL": str(run.gitconfig),
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CEILING_DIRECTORIES": str(self.work),
                **(env or {}),
            },
            cwd=cwd or run.root,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        return done.returncode, done.stdout, done.stderr

    def calls(self, run: SimpleNamespace) -> list[str]:
        return run.calls.read_text(encoding="utf-8").splitlines()

    def installer(self, run: SimpleNamespace) -> SimpleNamespace | None:
        """What the stub npx recorded, or None when it never ran."""
        if not run.npxlog.exists():
            return None
        lines = run.npxlog.read_text(encoding="utf-8").splitlines()

        def values(key: str) -> list[str]:
            return [line[len(key) + 1 :] for line in lines if line.startswith(f"{key} ")]

        return SimpleNamespace(
            runs=len(values("cwd")),
            cwd=Path(values("cwd")[0]),
            home=Path(values("home")[0]),
            entries=values("entries")[0].split(),
            args=values("arg"),
            env=set(values("env")),
        )

    def assert_untouched(self, run: SimpleNamespace, before: dict, code: int, err: str) -> None:
        self.assertEqual(snapshot(run.root), before, err)
        self.assertNotEqual(code, 0, err)

    def test_a_pin_that_is_not_a_full_sha_stops_before_git_and_npx(self) -> None:
        for name, pin, env in BAD_PINS:
            with self.subTest(pin=name):
                run = self.prepare()
                code, _, err = self.sync(run, [pin], env=env)
                self.assertEqual(self.calls(run), [], "the script went on with that pin")
                self.assertEqual(code, 2, err)
                message = f"sync: pass the full 40-character commit SHA, not '{pin}'"
                self.assertIn(message, err)

    def test_the_verified_result_lands_in_the_checkout_and_nowhere_else(self) -> None:
        run = self.prepare()
        project = {name: snapshot(run.root)[f".claude/skills/{name}/SKILL.md"] for name in PROJECT}
        code, out, err = self.sync(run)
        self.assertEqual(code, 0, err)
        self.assertIn(f"installed 2 skills from mattpocock/skills@{run.commit}", out)
        cli = self.installer(run)
        self.assertEqual(cli.runs, 1)
        source = f"mattpocock/skills@{run.commit}"
        self.assertEqual(cli.args, [*INSTALLER, source, *OPTIONS, "--skill=demo", "--skill=tool"])
        # An empty git-initialised project and a home of its own, both outside the checkout.
        self.assertEqual(cli.entries, [".git"])
        self.assertNotIn(run.root, cli.cwd.parents)
        self.assertEqual(cli.home.resolve().parent, cli.cwd.parent)
        allowed = {"PATH", "HOME", "TMPDIR", "DO_NOT_TRACK", "DISABLE_TELEMETRY", "CI"}
        self.assertEqual(cli.env - SHELL_OWN, allowed)
        after = snapshot(run.root)
        for name, path in FOLDERS.items():
            for rel, data in UPSTREAM.items():
                if rel.startswith(f"{path}/"):
                    entry = after[f".claude/skills/{name}/{rel[len(path) + 1 :]}"]
                    executable = stat.S_IXUSR if rel in EXECUTABLE else 0
                    self.assertEqual(entry, ("file", executable, data), rel)
        for name in PROJECT:
            self.assertEqual(after[f".claude/skills/{name}/SKILL.md"], project[name])
        lock = (run.output / "skills-lock.json").read_bytes()
        self.assertEqual(after["skills-lock.json"][2], lock)
        calls = self.calls(run)
        self.assertIn(f"git clone --no-checkout --quiet {URL} ", "\n".join(calls) + " ")
        self.assertFalse([call for call in calls if " checkout " in f" {call} "], calls)

    def test_inherited_variables_reach_neither_git_nor_the_installer(self) -> None:
        run = self.prepare()
        decoy = run.folder / "decoy"
        decoy.mkdir()
        fixture_git("init", "--quiet", cwd=decoy)
        (decoy / "committed.txt").write_bytes(b"committed\n")
        fixture_git("add", "committed.txt", cwd=decoy)
        fixture_git("commit", "--quiet", "-m", "decoy", cwd=decoy)
        (decoy / "in-progress.txt").write_bytes(b"not for any commit\n")

        def state() -> tuple[str, ...]:
            return tuple(
                fixture_git(*args, cwd=decoy)
                for args in (("rev-parse", "HEAD"), ("status", "--porcelain"))
            )

        before = state()
        inherited = {
            "GH_HOST": "github.example.invalid",
            "GITHUB_TOKEN": "not-a-token",
            "GIT_DIR": str(decoy / ".git"),
            "GIT_WORK_TREE": str(decoy),
            "GIT_INDEX_FILE": str(decoy / ".git" / "index"),
            "GIT_CONFIG_PARAMETERS": "'core.hookspath'='/nowhere'",
        }
        code, _, err = self.sync(run, env=inherited)
        self.assertEqual(code, 0, err)
        self.assertEqual(state(), before, "a git call acted on the inherited repository")
        cli = self.installer(run)
        self.assertEqual(cli.env & set(inherited), set(), "the installer saw an inherited variable")
        seen = run.envlog.read_text(encoding="utf-8").splitlines()
        local = {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_CONFIG_PARAMETERS"}
        leaks = [
            line
            for line in seen
            if not line.startswith("git rev-parse --local-env-vars |")
            and set(line.rsplit("|", 1)[1].split()) & local
        ]
        self.assertEqual(leaks, [], "a git call saw an inherited repository variable")

    def test_the_installer_result_is_verified_before_anything_is_copied(self) -> None:
        def skipped(run: SimpleNamespace) -> None:
            shutil.rmtree(run.output / ".claude" / "skills" / "tool")
            lock = json.loads((run.output / "skills-lock.json").read_text(encoding="utf-8"))
            del lock["skills"]["tool"]
            (run.output / "skills-lock.json").write_text(json.dumps(lock), encoding="utf-8")

        def changed(run: SimpleNamespace) -> None:
            notes = run.output / ".claude" / "skills" / "demo" / "references" / "notes.md"
            notes.write_bytes(b"not what the pin holds\n")

        def unrequested(run: SimpleNamespace) -> None:
            extra = run.output / ".claude" / "skills" / "extra"
            extra.mkdir()
            (extra / "SKILL.md").write_bytes(b"---\nname: extra\n---\n")

        def linked(run: SimpleNamespace) -> None:
            notes = run.output / ".claude" / "skills" / "demo" / "references" / "notes.md"
            notes.unlink()
            notes.symlink_to(run.upstream / "skills" / "engineering" / "demo" / "references" / "notes.md")

        cases = (
            (skipped, "tool: not installed"),
            (changed, "demo/references/notes.md: bytes differ"),
            (unrequested, "other folders: ['extra'], expected []"),
            (linked, "demo: links or special files, not followed"),
        )
        for change, problem in cases:
            with self.subTest(result=change.__name__):
                run = self.prepare()
                change(run)
                before = snapshot(run.root)
                code, _, err = self.sync(run)
                self.assertEqual(code, 5, err)
                self.assertIn(problem, err)
                self.assertIn("nothing copied", err)
                self.assert_untouched(run, before, code, err)

    def test_a_refused_upstream_tree_stops_before_the_installer(self) -> None:
        def skill(path: str, name: str) -> dict[str, bytes]:
            return {**UPSTREAM, f"{path}/SKILL.md": f"---\nname: {name}\n---\n".encode()}

        cases = (
            ("dash-leading folder", skill("skills/engineering/-g", "-g"), {}, "the folder name '-g' is not plain"),
            ("uppercase folder", skill("skills/engineering/Demo2", "Demo2"), {}, "the folder name 'Demo2' is not plain"),
            ("frontmatter differs", skill("skills/engineering/release", "ship-it"), {}, "frontmatter name 'ship-it', not 'release'"),
            ("quoted name", {**UPSTREAM, "skills/engineering/quoted/SKILL.md": b'---\nname: "quoted"\n---\n'}, {}, "no plain name: line"),
            ("two skills, one name", skill("skills/misc/demo", "demo"), {}, "demo: several skills install as demo"),
            ("skill inside a skill", skill("skills/engineering/demo/inner", "inner"), {}, "a skill inside the skill skills/engineering/demo"),
            ("link under skills", UPSTREAM, {"links": (("skills/engineering/demo/alias.md", "references/notes.md"),)}, "skills/engineering/demo/alias.md: a link to"),
            ("submodule", UPSTREAM, {"submodules": ("vendor/module",)}, "vendor/module: a submodule in the upstream tree"),
        )
        for label, files, staged, problem in cases:
            with self.subTest(upstream=label):
                run = self.prepare(files, **staged)
                before = snapshot(run.root)
                code, _, err = self.sync(run)
                self.assertEqual(code, 3, err)
                self.assertIn(problem, err)
                self.assertIn("nothing installed", err)
                self.assertIsNone(self.installer(run), "the installer ran")
                self.assert_untouched(run, before, code, err)

    def test_an_env_name_in_the_upstream_tree_stops_before_anything_is_written(self) -> None:
        # Tree entries only: neither the fixture nor the sync writes a file of that name.
        for path in (".env", "skills/engineering/demo/.env.example"):
            with self.subTest(path=path):
                run = self.prepare(tree_only=(path,))
                before = snapshot(run.root)
                code, _, err = self.sync(run)
                self.assertEqual(code, 3, err)
                self.assertIn(f"{path}: a .env* name in the upstream tree; nothing read", err)
                self.assertIsNone(self.installer(run), "the installer ran")
                self.assert_untouched(run, before, code, err)
                clones = [call for call in self.calls(run) if call.startswith("git clone ")]
                self.assertEqual(len(clones), 1)
                self.assertIn("--no-checkout", clones[0].split())

    def test_a_project_skill_name_is_refused_even_when_the_lock_records_it(self) -> None:
        for name in PROJECT:
            with self.subTest(name=name):
                files = {**UPSTREAM, f"skills/misc/{name}/SKILL.md": f"---\nname: {name}\n---\n".encode()}
                run = self.prepare(files, lock=("demo", name))
                before = snapshot(run.root)
                code, _, err = self.sync(run)
                self.assertEqual(code, 3, err)
                self.assertIn(f"upstream skill '{name}' has the name of a project skill", err)
                self.assertIsNone(self.installer(run), "the installer ran")
                self.assert_untouched(run, before, code, err)

    def test_a_folder_the_lock_does_not_record_is_refused(self) -> None:
        run = self.prepare()
        (run.root / ".claude" / "skills" / "tool").mkdir()
        (run.root / ".claude" / "skills" / "tool" / "SKILL.md").write_bytes(PROJECT_BODY)
        before = snapshot(run.root)
        code, _, err = self.sync(run)
        self.assertEqual(code, 3, err)
        self.assertIn("upstream skill 'tool' would replace .claude/skills/tool", err)
        self.assertIsNone(self.installer(run), "the installer ran")
        self.assert_untouched(run, before, code, err)

    def test_a_skill_under_a_non_ascii_folder_is_installed(self) -> None:
        moved = "skills/ëngineering/demo"
        files = {
            rel.replace("skills/engineering/demo", moved): data for rel, data in UPSTREAM.items()
        }
        run = self.prepare(files, {"demo": moved, "tool": FOLDERS["tool"]})
        code, _, err = self.sync(run)
        self.assertEqual(code, 0, err)
        self.assertIn("--skill=demo", self.installer(run).args)

    def test_the_sync_installs_into_the_checkout_that_holds_it(self) -> None:
        run = self.prepare()
        other = checkout(run.folder / "other")
        code, _, err = self.sync(run, cwd=other)
        self.assertEqual(code, 0, err)
        self.assertTrue((run.root / ".claude" / "skills" / "tool" / "SKILL.md").is_file())
        self.assertFalse((other / ".claude" / "skills" / "tool").exists())

    def test_a_link_to_the_script_installs_into_the_checkout_that_holds_the_script(self) -> None:
        run = self.prepare()
        other = checkout(run.folder / "other")
        link = other / "sync-skills"
        link.symlink_to(run.root / "tools" / "skills" / SCRIPT.name)
        code, _, err = self.sync(run, cwd=other, script=link)
        self.assertEqual(code, 0, err)
        self.assertTrue((run.root / ".claude" / "skills" / "tool" / "SKILL.md").is_file())
        self.assertFalse((other / ".claude" / "skills" / "tool").exists())

    def test_a_script_outside_any_checkout_stops_before_clone_and_npx(self) -> None:
        run = self.prepare(marker=False)
        code, _, err = self.sync(run)
        self.assertEqual(code, 4, err)
        self.assertIn(
            "sync: cannot find the Git checkout that holds this script; nothing installed", err
        )
        here = run.root / "tools" / "skills"
        only = ["git rev-parse --local-env-vars", f"git -C {here} rev-parse --show-toplevel"]
        self.assertEqual(self.calls(run), only)
        self.assertIsNone(self.installer(run), "the installer ran")


if __name__ == "__main__":
    unittest.main()
