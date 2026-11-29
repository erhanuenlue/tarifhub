"""Run tools/skills/sync_matt_skills.sh against a stubbed git and npx.

The script runs unchanged, by its shebang, with a stub git and a stub npx first on PATH and
only /usr/bin and /bin after them, so nothing reaches GitHub or npm. The stub git logs every
call, answers the four the script makes before it installs (the checkout root, which is a
fixture folder, the clone, the detached checkout and the tree listing) and refuses any other.
The stub npx logs its call and, as skills add --copy -y does, writes over the folder of each
skill it is asked to install. Everything the test writes stays in a temporary folder, removed
afterwards. Standard library only:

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
if [ "$1" = "-C" ]; then shift 2; fi
case "$*" in
  "rev-parse --show-toplevel") printf '%s\n' "$STUB_ROOT"; exit 0 ;;
  "clone --quiet https://github.com/mattpocock/skills.git "*) exit 0 ;;
  "checkout --quiet --detach "*) exit 0 ;;
  "ls-tree -r --name-only HEAD skills") printf '%s\n' "$STUB_TREE"; exit 0 ;;
esac
echo "stub: unexpected call: git $*" >&2; exit 99
"""

NPX = r"""#!/bin/sh
printf 'npx %s\n' "$*" >> "$STUB_LOG"
after=
for arg in "$@"; do
  if [ -n "$after" ]; then
    mkdir -p ".claude/skills/$arg" && printf 'from upstream\n' > ".claude/skills/$arg/SKILL.md"
  fi
  if [ "$arg" = "--skill" ]; then after=1; fi
done
exit 0
"""

FULL = "3" * 39 + "c"
SHIP_IT = "skills/engineering/ship-it/SKILL.md"
PROJECT_BODY = "the project's own skill\n"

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
    """The sync script, unchanged, against the stubs, each run in a fresh fixture root."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.work = Path(tempfile.mkdtemp(prefix="sync-skills-"))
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
        tree: str = SHIP_IT,
        lock: tuple[str, ...] = ("ship-it",),
        env: dict[str, str] | None = None,
    ) -> tuple[int, list[str], str, Path]:
        """One run: exit code, git and npx calls, stderr, the fixture root.

        The root holds the folder .claude/skills/ship-it and a skills-lock.json that records
        the names in lock; tree is what the upstream tree listing prints.
        """
        type(self).runs += 1
        run = self.work / f"run-{self.runs}"
        root = run / "root"
        folder = root / ".claude" / "skills" / "ship-it"
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(PROJECT_BODY, encoding="utf-8")
        skills = {name: {"source": "mattpocock/skills"} for name in lock}
        (root / "skills-lock.json").write_text(
            json.dumps({"version": 2, "skills": skills}), encoding="utf-8"
        )
        (run / "tmp").mkdir()
        log = run / "calls.log"
        log.write_text("", encoding="utf-8")
        done = subprocess.run(
            [str(SCRIPT), *args],
            env={
                "PATH": self.path,
                "HOME": str(run),
                "TMPDIR": str(run / "tmp"),
                "STUB_LOG": str(log),
                "STUB_ROOT": str(root),
                "STUB_TREE": tree,
                **(env or {}),
            },
            cwd=root,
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
        code, calls, err, _ = self.run_sync([FULL])
        self.assertEqual(code, 0, err)
        self.assertEqual(calls[0], "git rev-parse --show-toplevel")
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
        tree = "skills/engineering/fresh/SKILL.md"
        code, calls, err, _ = self.run_sync([FULL], tree=tree, lock=())
        self.assertEqual(code, 0, err)
        npx = [call for call in calls if call.startswith("npx ")]
        self.assertEqual(len(npx), 1, calls)
        self.assertTrue(npx[0].endswith(" --skill fresh"), npx[0])


if __name__ == "__main__":
    unittest.main()
