"""Check verify_matt_skills.check() against a one-skill upstream repository built offline.

A temporary folder holds a Git repository with one upstream skill (SKILL.md and a nested
file) and a root that installs it beside the project skills, with its skills-lock.json entry.
check() compares the two as it compares the real tree with a clone of mattpocock/skills, but
without the network. Everything stays in the temporary folder, removed afterwards. Standard
library only:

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
import tempfile
import unittest
from pathlib import Path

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

# Fixture commits carry their own identity, since CI runners have none, and read no user or
# system Git configuration (no signing, no hooks).
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
IDENTITY = (
    "-c",
    "user.name=verify-test",
    "-c",
    "user.email=verify-test@example.invalid",
)


def fixture_git(*args: str, cwd: Path) -> str:
    """Run git for the fixture and return its output."""
    done = subprocess.run(
        ["git", *args], cwd=cwd, env=GIT_ENV, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


class LockEntryTest(unittest.TestCase):
    """The lock entry of the one skill, as the CLI writes it and with one field changed."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.work = Path(tempfile.mkdtemp(prefix="verify-skills-"))
        cls.addClassCleanup(shutil.rmtree, cls.work)
        cls.checkout = cls.work / "upstream"
        cls.root = cls.work / "root"
        installed = cls.root / ".claude" / "skills"
        for folder in (
            cls.checkout / "skills" / "engineering" / "demo",
            installed / "demo",
        ):
            for rel, data in FILES.items():
                (folder / rel).parent.mkdir(parents=True, exist_ok=True)
                (folder / rel).write_bytes(data)
        for name in verify.PROJECT:  # check() expects exactly these beside upstream's
            (installed / name).mkdir()
            (installed / name / "SKILL.md").write_text(
                "a project skill\n", encoding="utf-8"
            )
        fixture_git("init", "--quiet", cwd=cls.checkout)
        fixture_git("add", "--all", cwd=cls.checkout)
        fixture_git(*IDENTITY, "commit", "--quiet", "-m", "one skill", cwd=cls.checkout)
        cls.commit = fixture_git("rev-parse", "HEAD", cwd=cls.checkout)
        cls.entry = {
            "source": "mattpocock/skills",
            "ref": cls.commit,
            "commit": cls.commit,
            "sourceType": "github",
            "skillPath": "skills/engineering/demo/SKILL.md",
            "computedHash": HASH,
            "installMode": "copy",
        }

    def problems(self, entry: dict[str, str]) -> list[str]:
        """What check() reports with entry as the skill's lock entry."""
        lock = {"version": 2, "skills": {"demo": entry}}
        (self.root / "skills-lock.json").write_text(json.dumps(lock), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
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


if __name__ == "__main__":
    unittest.main()
