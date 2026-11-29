"""Run the merge guard of /ship-it, as its SKILL.md documents it, against a stubbed gh.

The guard is the one fenced bash block of .claude/skills/ship-it/SKILL.md that calls
gh pr merge. It is read from that file and run unchanged under bash, zsh and sh, with a stub gh
first on PATH that records every call and answers from environment variables, so nothing reaches
GitHub. A case passes when the guard makes exactly the merge calls it expects: one, bound to the
candidate with --match-head-commit after the check runs of that SHA were read, when every
applicable gate holds; none, with a non-zero exit, otherwise. Mutated copies of the block (in
memory only) show that the cases notice a guard that lost a check. Everything the test writes
stays in a temporary directory, removed afterwards. Standard library only:

    python3 -m unittest discover -s tools/skills -p 'test_*.py' -v

A change to the guard block and a change to this test go together: the mutations name text of
the block.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / ".claude" / "skills" / "ship-it" / "SKILL.md"
SHELLS = ("bash", "zsh", "sh")

# A stand-in gh: logs its arguments, prints the head and check runs the case sets, simulates a
# merge, and refuses any other call.
STUB = r"""#!/bin/sh
printf '%s\n' "$*" >> "$STUB_LOG"
case "$1" in
  pr)
    case "$2" in
      view) if [ -n "$STUB_VIEW_FAIL" ]; then echo "stub: HTTP 502" >&2; exit 1; fi
            if [ -n "$STUB_HEAD" ]; then printf '%s\n' "$STUB_HEAD"; fi; exit 0 ;;
      merge) echo "stub: merged (simulated)"; exit 0 ;;
    esac ;;
  api) if [ -n "$STUB_API_FAIL" ]; then echo "stub: HTTP 500" >&2; exit 1; fi
       printf '%s' "$STUB_RUNS"; exit 0 ;;
esac
echo "stub: unexpected call: gh $*" >&2; exit 99
"""

CANDIDATE = "9" * 39 + "a"
OTHER = "1" * 40
GREEN = "completed success\n" * 9
UNSET = None  # a variable left out of the environment
STUB_ONLY = "<the stub folder alone>"  # as PATH: only the stub folder, so grep is missing
BASE = {
    "PR_NUMBER": "74",
    "CANDIDATE_SHA": CANDIDATE,
    "SELF_REVIEWED_SHA": CANDIDATE,
    "INDEPENDENT_REVIEW": "required",
    "VERDICT_SHA": CANDIDATE,
    "VERDICT": "pass",
    "STUB_HEAD": CANDIDATE,
    "STUB_RUNS": GREEN,
}
NO_VERDICT = {"INDEPENDENT_REVIEW": "optional", "VERDICT_SHA": "", "VERDICT": ""}
SHORT = CANDIDATE[:7]

# (name, changes to BASE, merge calls expected)
CASES = (
    ("required path, every gate on the candidate", {}, 1),
    ("optional path, no verdict", NO_VERDICT, 1),
    (
        "optional path, verdict variables unset",
        {"INDEPENDENT_REVIEW": "optional", "VERDICT_SHA": UNSET, "VERDICT": UNSET},
        1,
    ),
    ("moved head", {"STUB_HEAD": OTHER}, 0),
    ("missing SHA (unset)", {"CANDIDATE_SHA": UNSET}, 0),
    (
        "missing SHA (empty), head also empty",
        {"CANDIDATE_SHA": "", "SELF_REVIEWED_SHA": "", "VERDICT_SHA": "", "STUB_HEAD": ""},
        0,
    ),
    (
        "abbreviated SHA",
        {
            "CANDIDATE_SHA": SHORT,
            "SELF_REVIEWED_SHA": SHORT,
            "VERDICT_SHA": SHORT,
            "STUB_HEAD": SHORT,
        },
        0,
    ),
    ("SHA with a second line", {"CANDIDATE_SHA": CANDIDATE + "\n" + CANDIDATE}, 0),
    ("failed head lookup", {"STUB_VIEW_FAIL": "1"}, 0),
    ("head lookup prints nothing", {"STUB_HEAD": ""}, 0),
    ("missing required verdict", {"VERDICT_SHA": "", "VERDICT": ""}, 0),
    ("required verdict for another SHA", {"VERDICT_SHA": OTHER}, 0),
    ("required verdict not passing", {"VERDICT": "findings"}, 0),
    ("self-review of another SHA", {"SELF_REVIEWED_SHA": OTHER}, 0),
    ("no self-review", {"SELF_REVIEWED_SHA": UNSET}, 0),
    ("review path missing", {"INDEPENDENT_REVIEW": UNSET}, 0),
    ("review path invalid", {"INDEPENDENT_REVIEW": "yes"}, 0),
    ("PR number missing", {"PR_NUMBER": ""}, 0),
    ("no check run on the candidate", {"STUB_RUNS": ""}, 0),
    ("one green row only", {"STUB_RUNS": "completed success\n"}, 0),
    ("a failed check run", {"STUB_RUNS": "completed success\n" * 8 + "completed failure\n"}, 0),
    ("a pending check run", {"STUB_RUNS": "completed success\n" * 8 + "in_progress null\n"}, 0),
    ("a skipped check run", {"STUB_RUNS": "completed success\n" * 8 + "completed skipped\n"}, 0),
    (
        "a failed check run while grep is missing",
        {"PATH": STUB_ONLY, "STUB_RUNS": "completed success\n" * 8 + "completed failure\n"},
        0,
    ),
    ("check-run lookup fails", {"STUB_API_FAIL": "1"}, 0),
    ("optional path, moved head", {**NO_VERDICT, "STUB_HEAD": OTHER}, 0),
    ("optional path, failed lookup", {**NO_VERDICT, "STUB_VIEW_FAIL": "1"}, 0),
    (
        "optional path, verdict for another SHA",
        {"INDEPENDENT_REVIEW": "optional", "VERDICT_SHA": OTHER},
        0,
    ),
    (
        "optional path, verdict not passing",
        {"INDEPENDENT_REVIEW": "optional", "VERDICT": "findings"},
        0,
    ),
)

# (text a broken guard would lack, what replaces it, the case that must then fail)
MUTATIONS = (
    ('[ "$pr_head" = "$sha" ] || fail', "true || fail", "moved head"),
    (' --match-head-commit "$sha"', "", "required path, every gate on the candidate"),
    ('[ "${VERDICT_SHA:-}" = "$sha" ] && ', "", "required verdict for another SHA"),
    ('[ "${SELF_REVIEWED_SHA:-}" = "$sha" ] || fail', "true || fail", "self-review of another SHA"),
    ("grep -qvx 'completed success'", "false", "a failed check run"),
)


def guard_block(text: str) -> str:
    """The one fenced bash block of SKILL.md that calls gh pr merge, without its list indent."""
    blocks: list[list[str]] = []
    current: list[str] | None = None
    for line in text.split("\n"):
        if current is None and re.fullmatch(r"\s*\x60{3}bash\s*", line):
            current = []
        elif current is not None and re.fullmatch(r"\s*\x60{3}\s*", line):
            blocks.append(current)
            current = None
        elif current is not None:
            current.append(line)
    guards = [block for block in blocks if any("gh pr merge" in line for line in block)]
    if len(guards) != 1:
        raise AssertionError(f"{SKILL} must hold one guard block, it holds {len(guards)}")
    indent = min(len(line) - len(line.lstrip(" ")) for line in guards[0] if line.strip())
    return "\n".join(line[indent:] for line in guards[0]) + "\n"


class MergeGuardTest(unittest.TestCase):
    """The documented guard, unchanged, against the stub under every shell."""

    @classmethod
    def setUpClass(cls) -> None:
        missing = [shell for shell in SHELLS if shutil.which(shell) is None]
        if missing:  # a refusal, not a skip: the guard must hold in each of them
            raise RuntimeError(f"the guard test needs bash, zsh and sh; missing: {missing}")
        cls.shells = {shell: shutil.which(shell) for shell in SHELLS}
        cls.block = guard_block(SKILL.read_text(encoding="utf-8"))
        cls.work = Path(tempfile.mkdtemp(prefix="ship-it-guard-"))
        cls.addClassCleanup(shutil.rmtree, cls.work)
        stub = cls.work / "bin"
        stub.mkdir()
        (stub / "gh").write_text(STUB, encoding="utf-8")
        (stub / "gh").chmod(0o755)
        cls.path = f"{stub}:/usr/bin:/bin"
        cls.runs = 0

    def run_case(self, shell: str, block: str, changes: dict) -> tuple[int, list[str], str]:
        """One run of block under shell: its exit code, the gh calls it made, its stderr."""
        type(self).runs += 1
        log = self.work / f"calls-{self.runs}.log"
        log.write_text("", encoding="utf-8")
        env = {"PATH": self.path, "HOME": str(self.work), "STUB_LOG": str(log)}
        for name, value in {**BASE, **changes}.items():
            if value is not UNSET:
                env[name] = value
        if env["PATH"] == STUB_ONLY:
            env["PATH"] = str(self.work / "bin")
        done = subprocess.run(
            [self.shells[shell], "-c", block],
            env=env,
            cwd=self.work,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        calls = log.read_text(encoding="utf-8").splitlines()
        log.unlink()
        return done.returncode, calls, done.stderr

    def problems(self, shell: str, block: str, changes: dict, expected: int) -> list[str]:
        """What is wrong with one run, measured against the merge calls it should make."""
        code, calls, err = self.run_case(shell, block, changes)
        merges = [call for call in calls if call.startswith("pr merge ")]
        found = []
        if len(merges) != expected:
            found.append(f"{len(merges)} merge calls, expected {expected}: {err.strip()}")
        if expected:
            sha = {**BASE, **changes}["CANDIDATE_SHA"]
            want = f"pr merge 74 --squash --delete-branch --match-head-commit {sha}"
            if merges != [want]:
                found.append(f"merge calls {merges}, expected [{want!r}]")
            if not any(f"commits/{sha}/check-runs" in call for call in calls):
                found.append("the check runs of the candidate were not read")
            if code != 0:
                found.append(f"exit {code}: {err.strip()}")
        elif code == 0:
            found.append("exit 0 without a merge")
        return found

    def test_the_block_holds_no_placeholder_the_skill_loader_replaces(self) -> None:
        for placeholder in re.findall(r"\$\d|\$ARGUMENTS|\$\{CLAUDE_[A-Z_]+\}", self.block):
            self.fail(f"the guard block holds {placeholder}, which the skill loader substitutes")
        self.assertIn('--match-head-commit "$sha"', self.block)

    def test_each_case_makes_the_expected_merge_calls_in_every_shell(self) -> None:
        for shell in SHELLS:
            for name, changes, expected in CASES:
                with self.subTest(shell=shell, case=name):
                    self.assertEqual(self.problems(shell, self.block, changes, expected), [])

    def test_a_guard_that_lost_a_check_fails_its_case(self) -> None:
        cases = {name: (changes, expected) for name, changes, expected in CASES}
        for removed, replacement, name in MUTATIONS:
            with self.subTest(removed=removed):
                self.assertIn(removed, self.block, "the mutation names text the block lacks")
                broken = self.block.replace(removed, replacement)
                changes, expected = cases[name]
                self.assertNotEqual(self.problems("bash", broken, changes, expected), [])

    def test_a_run_leaves_nothing_behind_in_the_test_folder(self) -> None:
        self.run_case("sh", self.block, {})
        self.assertEqual(sorted(path.name for path in self.work.iterdir()), ["bin"])


if __name__ == "__main__":
    unittest.main()
