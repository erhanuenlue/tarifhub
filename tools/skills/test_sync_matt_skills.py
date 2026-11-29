"""Run tools/skills/sync_matt_skills.sh against a stubbed git and npx.

Each run copies the script unchanged into a fixture checkout (a folder with a .git marker)
and runs the copy by its shebang, with a stub git and a stub npx first on PATH and only
/usr/bin and /bin after them, so nothing reaches GitHub or npm. The stub git logs every call,
answers the four the script makes before it installs and refuses any other: the checkout
root, found as Git finds it (the nearest folder at or above the given one that holds .git,
looked up inside the test's temporary folder only), the clone, which copies a fixture
upstream, the detached checkout and the tree listing. The stub npx logs its call and, as
skills add --copy -y does, writes over the folder of each skill it is asked to install, in
the folder it runs in. Both stubs also log the names of the GIT_* variables each call sees, and
the stub git lists the repository-local ones as git rev-parse --local-env-vars does. Everything
the test writes stays in a temporary folder, removed afterwards. Standard library only:

    python3 -m unittest discover -s tools/skills -p 'test_*.py' -v
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "sync_matt_skills.sh"

GIT = r"""#!/bin/sh
printf 'git %s\n' "$*" >> "$STUB_LOG"
printf 'git %s |%s\n' "$*" "$(env | sed -n 's/^\(GIT_[A-Za-z0-9_]*\)=.*/ \1/p' | tr -d '\n')" \
  >> "$STUB_ENV_LOG"
dir=.
if [ "$1" = "-C" ]; then dir=$2; shift 2; fi
case "$*" in
  "rev-parse --local-env-vars") printf '%s\n' $STUB_LOCAL_VARS; exit 0 ;;
  "rev-parse --show-toplevel")
    top=$(cd "$dir" && pwd -P) || exit 128
    case "$top/" in "$STUB_FENCE"/*) ;; *) echo "stub: $top is outside the fixture" >&2; exit 99 ;; esac
    while [ "$top" != "$STUB_FENCE" ]; do
      if [ -e "$top/.git" ]; then printf '%s\n' "$top"; exit 0; fi
      top=$(dirname "$top")
    done
    echo "fatal: not a git repository (or any of the parent directories): .git" >&2; exit 128 ;;
  "clone --quiet https://github.com/mattpocock/skills.git "*)
    mkdir -p "$4" && cp -R "$STUB_UPSTREAM/." "$4/"; exit ;;
  "checkout --quiet --detach "*) exit 0 ;;
  "ls-tree -r --name-only HEAD skills") cd "$dir" && find skills -type f | LC_ALL=C sort; exit ;;
esac
echo "stub: unexpected call: git $*" >&2; exit 99
"""

NPX = r"""#!/bin/sh
printf 'npx %s\n' "$*" >> "$STUB_LOG"
printf 'npx %s |%s\n' "$*" "$(env | sed -n 's/^\(GIT_[A-Za-z0-9_]*\)=.*/ \1/p' | tr -d '\n')" \
  >> "$STUB_ENV_LOG"
after=
for arg in "$@"; do
  if [ -n "$after" ]; then
    mkdir -p ".claude/skills/$arg" && printf 'from upstream\n' > ".claude/skills/$arg/SKILL.md"
  fi
  if [ "$arg" = "--skill" ]; then after=1; fi
done
exit 0
"""

# What git 2.53 prints for git rev-parse --local-env-vars: the variables that tie a git call to
# one repository, as a Git hook or a wrapper can pass them on.
LOCAL_ENV_VARS = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_CONFIG",
    "GIT_CONFIG_PARAMETERS",
    "GIT_CONFIG_COUNT",
    "GIT_OBJECT_DIRECTORY",
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_GRAFT_FILE",
    "GIT_INDEX_FILE",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_REPLACE_REF_BASE",
    "GIT_PREFIX",
    "GIT_SHALLOW_FILE",
    "GIT_COMMON_DIR",
)
FULL = "3" * 39 + "c"
SHIP_IT = "skills/engineering/ship-it/SKILL.md"
FRESH = "skills/engineering/fresh/SKILL.md"
# A folder name that is no project skill, with a frontmatter name that is one once the CLI
# sanitizes it.
SHIP_UNDERSCORE_IT = "skills/engineering/ship_it/SKILL.md"
PROJECT_BODY = "the project's own skill\n"


def skill_md(name: str) -> str:
    """An upstream SKILL.md with that frontmatter name."""
    return f"---\nname: {name}\ndescription: An upstream skill of the sync test.\n---\n"


def checkout(root: Path, lock: tuple[str, ...], marker: bool = True) -> Path:
    """A fixture checkout: the project skill ship-it and a lock that records the names in lock.

    With marker, the folder holds .git, so the stub git takes it for a checkout root.
    """
    folder = root / ".claude" / "skills" / "ship-it"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(PROJECT_BODY, encoding="utf-8")
    skills = {name: {"source": "mattpocock/skills"} for name in lock}
    (root / "skills-lock.json").write_text(
        json.dumps({"version": 2, "skills": skills}), encoding="utf-8"
    )
    if marker:
        (root / ".git").mkdir()
    return root


# Pins skills@1.9.1 does not take as a commit: it accepts 40 hex digits only and reads any
# other suffix after @ as a skill filter, installing from upstream's default branch. The
# uppercase SHA holds no F and runs in a UTF-8 locale, where bash 3.2 (macOS /bin/bash)
# matches the range a-f against A to E as well.
BAD_PINS = (
    ("abbreviated SHA", "bbadaa6", {}),
    ("branch name", "main", {}),
    ("uppercase SHA", "0123456789ABCDE" * 2 + "0123456789", {"LC_ALL": "en_US.UTF-8"}),
)


class SyncTest(unittest.TestCase):
    """The sync script, unchanged, against the stubs, each run in a fresh fixture checkout."""

    @classmethod
    def setUpClass(cls) -> None:
        # Resolved, so it compares with what pwd -P prints in the stub (macOS: /private/var/...).
        cls.work = Path(tempfile.mkdtemp(prefix="sync-skills-")).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.work)
        stubs = cls.work / "bin"
        stubs.mkdir()
        for name, text in (("git", GIT), ("npx", NPX)):
            (stubs / name).write_text(text, encoding="utf-8")
            (stubs / name).chmod(0o755)
        cls.path = f"{stubs}:/usr/bin:/bin"
        for tool in ("bash", "python3"):  # what the script runs besides the stubs
            if shutil.which(tool, path=cls.path) is None:
                raise RuntimeError(f"the sync test needs {tool} in /usr/bin or /bin")
        cls.runs = 0

    def run_sync(
        self,
        args: list[str],
        upstream: dict[str, str] | None = None,
        lock: tuple[str, ...] = ("ship-it",),
        env: dict[str, str] | None = None,
        cwd: Path | None = None,
        marker: bool = True,
    ) -> tuple[int, list[str], str, Path]:
        """One run: exit code, git and npx calls, stderr, the fixture checkout.

        The checkout (see checkout(), with a .git marker unless marker is False) holds a copy
        of the script under tools/skills. upstream maps each upstream file to its text, by
        default ship-it's SKILL.md. The copy runs from cwd, by default the checkout.
        """
        type(self).runs += 1
        run = self.work / f"run-{self.runs}"
        root = checkout(run / "root", lock, marker)
        script = root / "tools" / "skills" / SCRIPT.name
        script.parent.mkdir(parents=True)
        shutil.copy2(SCRIPT, script)
        source = run / "upstream"
        for rel, text in (upstream or {SHIP_IT: skill_md("ship-it")}).items():
            (source / rel).parent.mkdir(parents=True, exist_ok=True)
            (source / rel).write_text(text, encoding="utf-8")
        (run / "tmp").mkdir()
        log = run / "calls.log"
        log.write_text("", encoding="utf-8")
        (run / "env.log").write_text("", encoding="utf-8")
        done = subprocess.run(
            [str(script), *args],
            env={
                "PATH": self.path,
                "HOME": str(run),
                "TMPDIR": str(run / "tmp"),
                "STUB_LOG": str(log),
                "STUB_FENCE": str(self.work),
                "STUB_UPSTREAM": str(source),
                "STUB_ENV_LOG": str(run / "env.log"),
                "STUB_LOCAL_VARS": " ".join(LOCAL_ENV_VARS),
                **(env or {}),
            },
            cwd=cwd or root,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        calls = log.read_text(encoding="utf-8").splitlines()
        return done.returncode, calls, done.stderr, root

    def test_a_pin_that_is_not_a_full_sha_stops_before_git_and_npx(self) -> None:
        for name, pin, env in BAD_PINS:
            with self.subTest(pin=name):
                code, calls, err, _ = self.run_sync([pin], env=env)
                self.assertEqual(calls, [], "the script went on with that pin")
                self.assertEqual(code, 2, err)
                message = f"sync: pass the full 40-character commit SHA, not '{pin}'"
                self.assertIn(message, err)

    def test_a_full_sha_reaches_git_and_npx(self) -> None:
        # The fixture's lock records ship-it, so it is an upstream skill, installed before.
        code, calls, err, root = self.run_sync([FULL])
        self.assertEqual(code, 0, err)
        here = root / "tools" / "skills"
        first = ["git rev-parse --local-env-vars", f"git -C {here} rev-parse --show-toplevel"]
        self.assertEqual(calls[:2], first)
        npx = [call for call in calls if call.startswith("npx ")]
        self.assertEqual(len(npx), 1, calls)
        self.assertIn(f" add mattpocock/skills@{FULL} ", npx[0])
        self.assertTrue(npx[0].endswith(" --skill ship-it"), npx[0])

    def test_an_upstream_name_that_is_a_project_skill_stops_before_npx(self) -> None:
        # The folder ship-it exists and the lock does not record it: a project skill.
        code, calls, err, root = self.run_sync([FULL], lock=())
        npx = [call for call in calls if call.startswith("npx ")]
        self.assertEqual(npx, [], "the installer ran over the project skill")
        self.assertEqual(code, 3, err)
        self.assertIn(
            "sync: upstream skill 'ship-it' has the name of a project skill;"
            " nothing installed",
            err,
        )
        skill = root / ".claude" / "skills" / "ship-it" / "SKILL.md"
        self.assertEqual(skill.read_text(encoding="utf-8"), PROJECT_BODY)

    def test_a_new_upstream_name_reaches_npx(self) -> None:
        # No folder and no lock entry of that name: nothing of the project's is at stake.
        upstream = {FRESH: skill_md("fresh")}
        code, calls, err, _ = self.run_sync([FULL], upstream=upstream, lock=())
        self.assertEqual(code, 0, err)
        npx = [call for call in calls if call.startswith("npx ")]
        self.assertEqual(len(npx), 1, calls)
        self.assertTrue(npx[0].endswith(" --skill fresh"), npx[0])

    def test_a_frontmatter_name_that_installs_as_a_project_skill_stops_before_npx(
        self,
    ) -> None:
        # skills@1.9.1 installs a skill under its frontmatter name, sanitized, not under its
        # folder name: ship_it named ship-it or Ship It would replace the project's ship-it.
        for name in ("ship-it", "Ship It"):
            with self.subTest(name=name):
                upstream = {SHIP_UNDERSCORE_IT: skill_md(name)}
                code, calls, err, root = self.run_sync([FULL], upstream=upstream, lock=())
                npx = [call for call in calls if call.startswith("npx ")]
                self.assertEqual(npx, [], "the installer ran over the project skill")
                self.assertEqual(code, 3, err)
                self.assertIn(
                    "sync: upstream skill 'ship-it' has the name of a project skill;"
                    f" nothing installed ({SHIP_UNDERSCORE_IT})",
                    err,
                )
                skill = root / ".claude" / "skills" / "ship-it" / "SKILL.md"
                self.assertEqual(skill.read_text(encoding="utf-8"), PROJECT_BODY)

    def test_a_name_this_check_cannot_read_as_the_cli_does_stops_before_npx(self) -> None:
        # Anything but one plain name line could hide a project skill's name from the check
        # (YAML reads the two-line name as "ship -it", which installs as ship-it): it stops.
        texts = {
            "quoted": '---\nname: "ship-it"\ndescription: d\n---\n',
            "tagged": "---\nname: !!str ship-it\ndescription: d\n---\n",
            "two lines": "---\nname: ship\n  -it\ndescription: d\n---\n",
            "indented": "---\n  name: ship-it\n  description: d\n---\n",
            "quoted key": '---\n"name": ship-it\ndescription: d\n---\n',
        }
        for label, text in texts.items():
            with self.subTest(frontmatter=label):
                upstream = {SHIP_UNDERSCORE_IT: text}
                code, calls, err, _ = self.run_sync([FULL], upstream=upstream, lock=())
                npx = [call for call in calls if call.startswith("npx ")]
                self.assertEqual(npx, [], "the installer ran on a name it could not check")
                self.assertEqual(code, 3, err)
                self.assertIn(
                    f"sync: cannot read the name in {SHIP_UNDERSCORE_IT} as the skills CLI"
                    " does; nothing installed",
                    err,
                )

    def test_the_sync_installs_into_the_checkout_that_holds_it(self) -> None:
        # Run by its path from another checkout, the script installs into its own.
        other = checkout(Path(tempfile.mkdtemp(prefix="other-", dir=self.work)), lock=())
        upstream = {FRESH: skill_md("fresh")}
        code, calls, err, root = self.run_sync(
            [FULL], upstream=upstream, lock=(), cwd=other
        )
        self.assertEqual(code, 0, err)
        installed = root / ".claude" / "skills" / "fresh" / "SKILL.md"
        self.assertTrue(installed.is_file(), calls)
        stray = other / ".claude" / "skills" / "fresh"
        self.assertFalse(stray.exists(), "installed into the checkout it was run from")

    def test_a_script_outside_any_checkout_stops_before_clone_and_npx(self) -> None:
        # No .git at or above the script: nothing to install into, so nothing else runs.
        code, calls, err, root = self.run_sync([FULL], marker=False)
        self.assertEqual(code, 4, err)
        self.assertIn(
            "sync: cannot find the Git checkout that holds this script; nothing installed",
            err,
        )
        here = root / "tools" / "skills"
        only = ["git rev-parse --local-env-vars", f"git -C {here} rev-parse --show-toplevel"]
        self.assertEqual(calls, only)

    def test_inherited_repository_variables_reach_no_git_or_npx_call(self) -> None:
        # As a Git hook or a wrapper passes them on: past the call that lists them, no git call
        # and no installer (whose own git calls inherit them) may see one.
        elsewhere = self.work / "elsewhere"
        inherited = {
            "GIT_DIR": str(elsewhere / ".git"),
            "GIT_WORK_TREE": str(elsewhere),
            "GIT_INDEX_FILE": str(elsewhere / ".git" / "index"),
            "GIT_CONFIG_PARAMETERS": "'core.hookspath'='/nowhere'",
        }
        code, _, err, root = self.run_sync([FULL], env=inherited)
        self.assertEqual(code, 0, err)
        seen = (root.parent / "env.log").read_text(encoding="utf-8").splitlines()
        self.assertTrue(any(line.startswith("npx ") for line in seen), seen)
        leaks = [
            line
            for line in seen
            if not line.startswith("git rev-parse --local-env-vars |")
            and set(line.rsplit("|", 1)[1].split()) & set(LOCAL_ENV_VARS)
        ]
        self.assertEqual(leaks, [], "a git or npx call saw an inherited repository variable")


if __name__ == "__main__":
    unittest.main()
