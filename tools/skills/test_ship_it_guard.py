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
the block. The stub also refuses a call whose argument vector (the count and every argument, so
one argument split in two shows) is not the one the test derives for the case, so a changed --jq
query or a dropped --paginate fails the cases that expect a merge.
The CI jobs the block requires are the job ids of .github/workflows/ci.yml, read from that file:
a change to those jobs goes with a change to the block, and a test compares the two lists.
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
CI = REPO / ".github" / "workflows" / "ci.yml"
SHELLS = ("bash", "zsh", "sh")
SLUG = "erhanuenlue/tarifhub"

# A stand-in gh: logs its arguments, names the kind of each call, refuses one whose argument
# vector is not the one derived for that kind (STUB_ARGV_<KIND>), fails it on request
# (STUB_FAIL_<KIND>) and otherwise prints the answer the case sets (STUB_OUT_<KIND>); a merge is
# only simulated. Any other call is refused.
STUB = r"""#!/bin/sh
printf '%s\n' "$*" >> "$STUB_LOG"
sep=$(printf '\037')
argv=$#
for arg in "$@"; do argv="$argv$sep$arg"; done
case "$1 $2" in
  "pr view") kind=VIEW ;;
  "pr ready") kind=READY ;;
  "pr merge") kind=MERGE ;;
  api\ */commits/*/check-runs) kind=CHECKS ;;
  *) printf 'stub: unexpected call: gh %s\n' "$*" >&2; exit 99 ;;
esac
eval "want=\${STUB_ARGV_$kind-} out=\${STUB_OUT_$kind-} broken=\${STUB_FAIL_$kind-}"
[ "$argv" = "$want" ] || { printf 'stub: unexpected %s call: gh %s\n' "$kind" "$*" >&2; exit 98; }
if [ -n "$broken" ]; then echo "stub: HTTP 502" >&2; exit 1; fi
printf '%s' "$out"
"""


def argv(*args: str) -> str:
    """An argument vector as the stub writes it: the count, then each argument, \\037 between."""
    return "\037".join([str(len(args)), *args])


def ci_jobs(text: str) -> dict[str, list[str]]:
    """The jobs of a workflow file in file order, each with the job-level keys it sets."""
    lines = text.split("\n")
    jobs: dict[str, list[str]] = {}
    for line in lines[lines.index("jobs:") + 1 :]:
        if line[:1] not in ("", " ", "#"):  # the next top-level key ends the jobs
            break
        job = re.fullmatch(r"  ([A-Za-z0-9_-]+):\s*", line)
        key = re.match(r"    ([A-Za-z0-9_-]+):", line)
        if job:
            jobs[job.group(1)] = []
        elif key and jobs:
            jobs[list(jobs)[-1]].append(key.group(1))
    return jobs


CANDIDATE = "9" * 39 + "a"
OTHER = "1" * 40
# The jobs of ci.yml: GitHub gives the check run of each job the job's id as its name
CI_JOBS = list(ci_jobs(CI.read_text(encoding="utf-8")))
GREEN = "".join(f"{job} completed success\n" for job in CI_JOBS)
NO_SECURITY = "".join(f"{job} completed success\n" for job in CI_JOBS if job != "security")
UNSET = None  # a variable left out of the environment
STUB_ONLY = "<the stub folder alone>"  # as PATH: only the stub folder, so grep is missing
BASE = {
    "PR_NUMBER": "74",
    "CANDIDATE_SHA": CANDIDATE,
    "SELF_REVIEWED_SHA": CANDIDATE,
    "INDEPENDENT_REVIEW": "required",
    "VERDICT_SHA": CANDIDATE,
    "VERDICT": "pass",
    "STUB_HEAD": CANDIDATE + " main false",  # the PR lookup prints head, base and draft state
    "STUB_RUNS": GREEN,
}
SKIPPED = {"INDEPENDENT_REVIEW": "skipped", "VERDICT_SHA": "", "VERDICT": ""}
SHORT = CANDIDATE[:7]
UPPER = "9" * 35 + "ABCDE"  # uppercase, no F: bash 3.2 in a UTF-8 locale takes A to E into a-f

# (name, changes to BASE, merge calls expected)
CASES = (
    ("required path, every gate on the candidate", {}, 1),
    ("review recorded as skipped, no verdict", SKIPPED, 1),
    (
        "review recorded as skipped, verdict variables unset",
        {"INDEPENDENT_REVIEW": "skipped", "VERDICT_SHA": UNSET, "VERDICT": UNSET},
        1,
    ),
    ("optional review that ran, passing verdict on the candidate", {"INDEPENDENT_REVIEW": "ran"}, 1),
    (
        "an extra green check beside the CI jobs",
        {"STUB_RUNS": GREEN + "lint completed success\n"},
        1,
    ),
    ("a draft PR is marked ready, then merged", {"STUB_HEAD": CANDIDATE + " main true"}, 1),
    ("moved head", {"STUB_HEAD": OTHER + " main false"}, 0),
    ("a draft with a moved head is never marked ready", {"STUB_HEAD": OTHER + " main true"}, 0),
    (
        "a draft with a failed CI job is never marked ready",
        {"STUB_HEAD": CANDIDATE + " main true", "STUB_RUNS": NO_SECURITY + "security completed failure\n"},
        0,
    ),
    ("marking the draft ready fails", {"STUB_HEAD": CANDIDATE + " main true", "STUB_READY_FAIL": "1"}, 0),
    ("draft state neither true nor false", {"STUB_HEAD": CANDIDATE + " main maybe"}, 0),
    ("base branch not main", {"STUB_HEAD": CANDIDATE + " release false"}, 0),
    ("missing SHA (unset)", {"CANDIDATE_SHA": UNSET}, 0),
    (
        "missing SHA (empty), head also empty",
        {"CANDIDATE_SHA": "", "SELF_REVIEWED_SHA": "", "VERDICT_SHA": "", "STUB_HEAD": " main false"},
        0,
    ),
    (
        "abbreviated SHA",
        {
            "CANDIDATE_SHA": SHORT,
            "SELF_REVIEWED_SHA": SHORT,
            "VERDICT_SHA": SHORT,
            "STUB_HEAD": SHORT + " main false",
        },
        0,
    ),
    ("SHA with a second line", {"CANDIDATE_SHA": CANDIDATE + "\n" + CANDIDATE}, 0),
    (
        "uppercase SHA in a UTF-8 locale",
        {
            "CANDIDATE_SHA": UPPER,
            "SELF_REVIEWED_SHA": UPPER,
            "VERDICT_SHA": UPPER,
            "STUB_HEAD": UPPER + " main false",
            "LC_ALL": "en_US.UTF-8",
        },
        0,
    ),
    ("failed head lookup", {"STUB_VIEW_FAIL": "1"}, 0),
    ("head lookup prints nothing", {"STUB_HEAD": ""}, 0),
    ("missing required verdict", {"VERDICT_SHA": "", "VERDICT": ""}, 0),
    ("required verdict for another SHA", {"VERDICT_SHA": OTHER}, 0),
    ("required verdict not passing", {"VERDICT": "findings"}, 0),
    ("self-review of another SHA", {"SELF_REVIEWED_SHA": OTHER}, 0),
    ("no self-review", {"SELF_REVIEWED_SHA": UNSET}, 0),
    ("review state missing", {"INDEPENDENT_REVIEW": UNSET}, 0),
    ("review state invalid", {"INDEPENDENT_REVIEW": "yes"}, 0),
    # A missing verdict is no skip: only a review recorded as skipped goes without one.
    ("the old optional state without a verdict", {**SKIPPED, "INDEPENDENT_REVIEW": "optional"}, 0),
    ("a review that ran without a recorded verdict", {**SKIPPED, "INDEPENDENT_REVIEW": "ran"}, 0),
    ("a review recorded as skipped that has a verdict", {"INDEPENDENT_REVIEW": "skipped"}, 0),
    ("PR number missing", {"PR_NUMBER": ""}, 0),
    ("no check run on the candidate", {"STUB_RUNS": ""}, 0),
    ("one green row only", {"STUB_RUNS": "python completed success\n"}, 0),
    ("security job missing", {"STUB_RUNS": NO_SECURITY}, 0),
    (
        "security job missing, a green check of another name instead",
        {"STUB_RUNS": NO_SECURITY + "codeql-security completed success\n"},
        0,
    ),
    ("a failed check run", {"STUB_RUNS": NO_SECURITY + "security completed failure\n"}, 0),
    ("a pending check run", {"STUB_RUNS": NO_SECURITY + "security in_progress null\n"}, 0),
    ("a skipped check run", {"STUB_RUNS": NO_SECURITY + "security completed skipped\n"}, 0),
    ("a failed check that is not a CI job", {"STUB_RUNS": GREEN + "lint completed failure\n"}, 0),
    (
        "a failed check run while grep is missing",
        {"PATH": STUB_ONLY, "STUB_RUNS": NO_SECURITY + "security completed failure\n"},
        0,
    ),
    ("every check green while grep is missing", {"PATH": STUB_ONLY}, 0),
    ("check-run lookup fails", {"STUB_API_FAIL": "1"}, 0),
    ("review skipped, moved head", {**SKIPPED, "STUB_HEAD": OTHER + " main false"}, 0),
    ("review skipped, failed lookup", {**SKIPPED, "STUB_VIEW_FAIL": "1"}, 0),
    ("review that ran, verdict for another SHA", {"INDEPENDENT_REVIEW": "ran", "VERDICT_SHA": OTHER}, 0),
    ("review that ran, verdict not passing", {"INDEPENDENT_REVIEW": "ran", "VERDICT": "findings"}, 0),
    ("review that ran, verdict without a SHA", {"INDEPENDENT_REVIEW": "ran", "VERDICT_SHA": ""}, 0),
)

# (text a broken guard would lack, what replaces it, the case that must then fail)
MUTATIONS = (
    ('"$sha main true"|"$sha main false") ;;', "*) ;;", "moved head"),
    ('"$sha main true"|"$sha main false") ;;', "*) ;;", "base branch not main"),
    (' --match-head-commit "$sha"', "", "required path, every gate on the candidate"),
    # Marking ready before the checks, or a PR that is no draft: both show in the ready calls.
    (
        'fail "PR $PR_NUMBER could not be read"',
        'fail "PR $PR_NUMBER could not be read"; gh pr ready "$PR_NUMBER" --repo "$repo"',
        "a draft with a moved head is never marked ready",
    ),
    ('if [ "$pr" = "$sha main true" ]; then', "if true; then", "required path, every gate on the candidate"),
    ('[ "${VERDICT_SHA:-}" = "$sha" ] && ', "", "required verdict for another SHA"),
    ('[ "${VERDICT_SHA:-}" = "$sha" ] && ', "", "review that ran, verdict for another SHA"),
    (
        'skipped) [ -z "${VERDICT_SHA:-}${VERDICT:-}" ] ||',
        "skipped) true ||",
        "a review recorded as skipped that has a verdict",
    ),
    ('[ "${SELF_REVIEWED_SHA:-}" = "$sha" ] || fail', "true || fail", "self-review of another SHA"),
    ('[ "$other" = 0 ] || fail', "true || fail", "a failed check that is not a CI job"),
    ('grep -qx "$job completed success" ||', "true ||", "security job missing"),
    (".check_runs[]", ".check_runs[0]", "required path, every gate on the candidate"),
    (" --paginate", "", "required path, every gate on the candidate"),
    # One argument split in two keeps "$*" as it was: only the argument vector shows it.
    (
        """--jq '"\\(.headRefOid) \\(.baseRefName) \\(.isDraft)"'""",
        """--jq '"\\(.headRefOid)' '\\(.baseRefName) \\(.isDraft)"'""",
        "required path, every gate on the candidate",
    ),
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


def stub_env(case: dict) -> dict[str, str]:
    """What the stub accepts and answers in case: the argument vector of each call the guard may
    make, and the answers and failures the case sets."""
    pr, sha = case["PR_NUMBER"], case["CANDIDATE_SHA"]
    head = case.get("STUB_HEAD") or ""
    return {
        "STUB_ARGV_VIEW": argv(
            "pr", "view", pr, "--repo", SLUG, "--json", "headRefOid,baseRefName,isDraft",
            "--jq", r'"\(.headRefOid) \(.baseRefName) \(.isDraft)"',
        ),
        "STUB_ARGV_READY": argv("pr", "ready", pr, "--repo", SLUG),
        "STUB_FAIL_READY": case.get("STUB_READY_FAIL") or "",
        "STUB_OUT_VIEW": head + "\n" if head else "",
        "STUB_FAIL_VIEW": case.get("STUB_VIEW_FAIL") or "",
        "STUB_ARGV_CHECKS": argv(
            "api", f"repos/{SLUG}/commits/{sha}/check-runs", "--paginate",
            "--jq", r'.check_runs[] | "\(.name) \(.status) \(.conclusion)"',
        ),
        "STUB_OUT_CHECKS": case.get("STUB_RUNS") or "",
        "STUB_FAIL_CHECKS": case.get("STUB_API_FAIL") or "",
        "STUB_ARGV_MERGE": argv(
            "pr", "merge", pr, "--repo", SLUG, "--squash", "--delete-branch",
            "--match-head-commit", sha,
        ),
        "STUB_OUT_MERGE": "stub: merged (simulated)\n",
    }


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

    def run_case(
        self, shell: str, block: str, changes: dict, flags: str = "-c"
    ) -> tuple[int, list[str], str]:
        """One run of block under shell (with flags): its exit code, gh calls and stderr."""
        type(self).runs += 1
        log = self.work / f"calls-{self.runs}.log"
        log.write_text("", encoding="utf-8")
        case = {**BASE, **changes}
        env = {"PATH": self.path, "HOME": str(self.work), "STUB_LOG": str(log)}
        for name, value in case.items():
            if value is not UNSET and not name.startswith("STUB_"):
                env[name] = value
        env.update(stub_env({key: "" if value is UNSET else value for key, value in case.items()}))
        if env["PATH"] == STUB_ONLY:
            env["PATH"] = str(self.work / "bin")
        done = subprocess.run(
            [self.shells[shell], flags, block],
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

    def problems(
        self, shell: str, block: str, changes: dict, expected: int, flags: str = "-c"
    ) -> list[str]:
        """What is wrong with one run, measured against the merge calls it should make."""
        code, calls, err = self.run_case(shell, block, changes, flags)
        merges = [call for call in calls if call.startswith("pr merge ")]
        found = []
        if len(merges) != expected:
            found.append(f"{len(merges)} merge calls, expected {expected}: {err.strip()}")
        if "stub: unexpected" in err:  # a call the guard should not make, or not in this form
            found.append(f"the stub refused a call: {err.strip()}")
        # A draft is marked ready once, after the CI checks and right before the merge; a PR that
        # is no draft, or one a check refuses, never is.
        case = {**BASE, **changes}
        draft = str(case.get("STUB_HEAD") or "").endswith(" main true")
        readies = [n for n, call in enumerate(calls) if call.startswith("pr ready ")]
        attempt = bool(case.get("STUB_READY_FAIL"))
        if len(readies) != (1 if draft and (expected or attempt) else 0):
            found.append(f"ready calls {[calls[n] for n in readies]} for a case with draft={draft}")
        elif readies and expected:
            reads = [n for n, call in enumerate(calls) if "/check-runs" in call]
            if not reads or readies[0] < reads[-1] or calls[readies[0] + 1 :][:1] != merges[:1]:
                found.append(f"the draft was marked ready out of order: {calls}")
        if expected:
            sha = case["CANDIDATE_SHA"]
            want = f"pr merge 74 --repo {SLUG} --squash --delete-branch --match-head-commit {sha}"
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

    def test_an_all_green_candidate_merges_under_errexit(self) -> None:
        # A caller's shell may run with set -e: a lookup that counts no bad row is no error.
        for shell in SHELLS:
            with self.subTest(shell=shell):
                self.assertEqual(self.problems(shell, self.block, {}, 1, flags="-ec"), [])

    def test_the_block_requires_each_ci_job_by_the_name_of_its_check_run(self) -> None:
        jobs = ci_jobs(CI.read_text(encoding="utf-8"))
        loops = re.findall(r"^[ \t]*for job in (.+); do[ \t]*$", self.block, re.MULTILINE)
        self.assertEqual(len(loops), 1, "the guard block must hold one 'for job in ...; do' line")
        self.assertEqual(sorted(loops[0].split()), sorted(jobs), "block and ci.yml name other jobs")
        renamed = [job for job, keys in jobs.items() if "name" in keys]
        self.assertEqual(renamed, [], "a job-level name: gives the job's check run another name")

    def test_a_guard_that_lost_a_check_fails_its_case(self) -> None:
        cases = {name: (changes, expected) for name, changes, expected in CASES}
        for removed, replacement, name in MUTATIONS:
            with self.subTest(removed=removed, case=name):
                self.assertIn(removed, self.block, "the mutation names text the block lacks")
                broken = self.block.replace(removed, replacement)
                changes, expected = cases[name]
                self.assertNotEqual(self.problems("bash", broken, changes, expected), [])

    def test_a_run_leaves_nothing_behind_in_the_test_folder(self) -> None:
        self.run_case("sh", self.block, {})
        self.assertEqual(sorted(path.name for path in self.work.iterdir()), ["bin"])


if __name__ == "__main__":
    unittest.main()
