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

import os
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
  api\ */actions/workflows/ci.yml/runs*) kind=RUNS ;;
  api\ */compare/main...*) kind=MAIN ;;
  api\ */compare/*) kind=BASE ;;
  api\ */issues/*/timeline) kind=TIMELINE ;;
  api\ */check-suites/*/check-runs) kind=SUITE ;;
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
CI_BASE = "2" * 40  # the base commit the PR's CI run names
RUN_AT = "2026-11-29T10:00:00Z"  # when that run was created
SUITE = "5001"  # its check suite
# The guard's lookups, as its block writes them (the stub compares every argument).
RUNS_JQ = (
    '.workflow_runs[] | select(.status == "completed" and .conclusion == "success")'
    " | .created_at as $at | .check_suite_id as $suite | .pull_requests[]"
    r' | "\($at) \($suite) \(.number) \(.base.ref) \(.base.sha)"'
)
COMPARE_JQ = r'"\(.status) \(.behind_by)"'
TIMELINE_JQ = '.[] | select(.event == "base_ref_changed") | .created_at'
ROWS_JQ = r'.check_runs[] | "\(.name) \(.status) \(.conclusion)"'


def ci_run(at: str = RUN_AT, suite: str = SUITE, number: str = "74", ref: str = "main", base: str = CI_BASE) -> str:
    """One row of the CI-run lookup: created, check suite, PR number, base branch and base SHA."""
    return f"{at} {suite} {number} {ref} {base}\n"

# The jobs of ci.yml: GitHub gives the check run of each job the job's id as its name
CI_JOBS = list(ci_jobs(CI.read_text(encoding="utf-8")))
GREEN = "".join(f"{job} completed success\n" for job in CI_JOBS)
NO_SECURITY = "".join(f"{job} completed success\n" for job in CI_JOBS if job != "security")
UNSET = None  # a variable left out of the environment
STUB_ONLY = "<the stub folder alone>"  # as PATH: only the stub folder, so grep is missing
BODY_FILE = "<a squash body file>"  # as MERGE_BODY_FILE: a readable file the test writes
# A squash subject with spaces, a glob character and a PR reference, so that a split or a glob
# (the guard runs in a folder that holds bin) would show in the argument vector.
SUBJECT = "fix(skills): one subject * with spaces (#76)"
BASE = {
    "PR_NUMBER": "74",
    "CANDIDATE_SHA": CANDIDATE,
    "SELF_REVIEWED_SHA": CANDIDATE,
    "INDEPENDENT_REVIEW": "required",
    "VERDICT_SHA": CANDIDATE,
    "VERDICT": "pass",
    "STUB_HEAD": CANDIDATE + " main false",  # the PR lookup prints head, base and draft state
    "STUB_CI_RUNS": ci_run(),  # the successful ci.yml runs of the candidate
    "STUB_BASE": "ahead 0",  # the run's base compared with the candidate
    "STUB_MOVES": "",  # when the PR's base was changed
    "STUB_MAIN": "ahead 0",  # main compared with the candidate, right before the merge
    "STUB_RUNS": GREEN,  # the check runs of the run's suite
}
SKIPPED = {"INDEPENDENT_REVIEW": "skipped", "VERDICT_SHA": "", "VERDICT": ""}
SHORT = CANDIDATE[:7]
UPPER = "9" * 35 + "ABCDE"  # uppercase, no F: bash 3.2 in a UTF-8 locale takes A to E into a-f

# (name, changes to BASE, merge calls expected)
CASES = (
    ("required path, every gate on the candidate", {}, 1),
    (
        "the newest of two matching runs is the one checked",
        {"STUB_CI_RUNS": ci_run("2026-11-29T09:00:00Z", "5000") + ci_run()},
        1,
    ),
    (
        "a matching run beside runs for another PR and another base",
        {"STUB_CI_RUNS": ci_run(suite="6000", number="75") + ci_run() + ci_run(suite="6001", ref="release")},
        1,
    ),
    ("a base change before the run", {"STUB_MOVES": "2026-11-29T09:59:59Z\n"}, 1),
    ("the run's base is the candidate's own commit", {"STUB_BASE": "identical 0"}, 1),
    ("the candidate is main's tip", {"STUB_MAIN": "identical 0"}, 1),
    ("main moved on, the candidate is behind", {"STUB_MAIN": "behind 1"}, 0),
    ("main and the candidate diverged", {"STUB_MAIN": "diverged 2"}, 0),
    ("the main compare fails", {"STUB_MAIN_FAIL": "1"}, 0),
    (
        "a draft whose main moved on is marked ready, then not merged",
        {"STUB_HEAD": CANDIDATE + " main true", "STUB_MAIN": "behind 1", "STUB_AFTER_READY": "1"},
        0,
    ),
    ("no successful CI run of the candidate", {"STUB_CI_RUNS": ""}, 0),
    ("a CI run for another PR only", {"STUB_CI_RUNS": ci_run(number="75")}, 0),
    ("a CI run against another base only", {"STUB_CI_RUNS": ci_run(ref="release")}, 0),
    ("a CI run whose base is not an ancestor", {"STUB_BASE": "diverged 2"}, 0),
    ("a CI run whose base is ahead of the candidate", {"STUB_BASE": "behind 3"}, 0),
    ("the base compare fails", {"STUB_BASE_FAIL": "1"}, 0),
    ("the CI-run lookup fails", {"STUB_CI_RUNS_FAIL": "1"}, 0),
    ("a CI run without a valid creation time", {"STUB_CI_RUNS": ci_run(at="yesterday")}, 0),
    ("a CI run that names no check suite", {"STUB_CI_RUNS": ci_run(suite="none")}, 0),
    ("a CI run that names no base commit", {"STUB_CI_RUNS": ci_run(base="main")}, 0),
    ("the base changed after the run", {"STUB_MOVES": "2026-11-29T10:00:01Z\n"}, 0),
    ("the base changed in the run's second", {"STUB_MOVES": RUN_AT + "\n"}, 0),
    ("a base change at a time that is no timestamp", {"STUB_MOVES": "soon\n"}, 0),
    ("a base change at a time cut short, which sorts first", {"STUB_MOVES": "2026-11-29\n"}, 0),
    (
        "an old and a newer base change",
        {"STUB_MOVES": "2026-11-28T08:00:00Z\n2026-11-30T08:00:00Z\n"},
        0,
    ),
    ("a newer base change while the tools are missing", {"PATH": STUB_ONLY, "STUB_MOVES": "2026-11-30T08:00:00Z\n"}, 0),
    ("the timeline lookup fails", {"STUB_MOVES_FAIL": "1"}, 0),
    (
        "a failed job in the checked run while an older run is green",
        {
            "STUB_CI_RUNS": ci_run("2026-11-29T09:00:00Z", "5000") + ci_run(),
            "STUB_RUNS": NO_SECURITY + "security completed failure\n",
        },
        0,
    ),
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
    # The squash text: each of the two adds its option to the one merge call, unset or empty
    # leaves the call as it was, and a body file that is no readable file, or that gh would read
    # as an option or as standard input, is refused before any call (STUB_NO_CALL).
    ("a squash subject and body file", {"MERGE_SUBJECT": SUBJECT, "MERGE_BODY_FILE": BODY_FILE}, 1),
    ("a squash subject alone", {"MERGE_SUBJECT": SUBJECT}, 1),
    ("a squash body file alone", {"MERGE_BODY_FILE": BODY_FILE}, 1),
    ("a squash subject and body file left empty", {"MERGE_SUBJECT": "", "MERGE_BODY_FILE": ""}, 1),
    (
        "a draft with a squash subject and body file",
        {"MERGE_SUBJECT": SUBJECT, "MERGE_BODY_FILE": BODY_FILE, "STUB_HEAD": CANDIDATE + " main true"},
        1,
    ),
    ("a body file that does not exist", {"MERGE_BODY_FILE": "/nonexistent/squash-body.txt", "STUB_NO_CALL": "1"}, 0),
    ("a body file that is a folder", {"MERGE_BODY_FILE": "/", "STUB_NO_CALL": "1"}, 0),
    ("a body file named -, standard input to gh", {"MERGE_BODY_FILE": "-", "STUB_NO_CALL": "1"}, 0),
    ("a body file named like an option", {"MERGE_BODY_FILE": "--admin", "STUB_NO_CALL": "1"}, 0),
)

# (text a broken guard would lack, what replaces it, the case that must then fail)
MUTATIONS = (
    ('"$sha main true"|"$sha main false") ;;', "*) ;;", "moved head"),
    ('"$sha main true"|"$sha main false") ;;', "*) ;;", "base branch not main"),
    (' --match-head-commit "$sha"', "", "required path, every gate on the candidate"),
    (' --match-head-commit "$sha"', ' --match-head-commit "$sha" --admin', "required path, every gate on the candidate"),
    ("case $current in", 'case "ahead 0" in', "main moved on, the candidate is behind"),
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
    ('[ "$number" = "$PR_NUMBER" ] && ', "", "a CI run for another PR only"),
    (' && [ "$ref" = main ]', "", "a CI run against another base only"),
    ("| sort | tail -n 1)", "| sort | head -n 1)", "the newest of two matching runs is the one checked"),
    ("case $based in", 'case "ahead 0" in', "a CI run whose base is not an ancestor"),
    ("case $order in", 'case "" in', "the base changed after the run"),
    (' && [ "$when" != "$at" ]', "", "the base changed in the run's second"),
    ('[ "$other" = 0 ] || fail', "true || fail", "a failed check that is not a CI job"),
    ('grep -qx "$job completed success" ||', "true ||", "security job missing"),
    (".check_runs[]", ".check_runs[0]", "required path, every gate on the candidate"),
    (" --paginate", "", "required path, every gate on the candidate"),
    # An unquoted subject is split at its spaces and globbed in bash: the argument vector shows it.
    ('${MERGE_SUBJECT:+"$MERGE_SUBJECT"}', "${MERGE_SUBJECT:+$MERGE_SUBJECT}", "a squash subject and body file"),
    (
        '{ [ -f "$MERGE_BODY_FILE" ] && [ -r "$MERGE_BODY_FILE" ]; } ||',
        "true ||",
        "a body file that does not exist",
    ),
    # One argument split in two keeps "$*" as it was: only the argument vector shows it.
    (
        """--jq '"\\(.headRefOid) \\(.baseRefName) \\(.isDraft)"'""",
        """--jq '"\\(.headRefOid)' '\\(.baseRefName) \\(.isDraft)"'""",
        "required path, every gate on the candidate",
    ),
)


def guard_block(text: str, marker: str = "gh pr merge") -> str:
    """The one fenced bash block of SKILL.md that holds marker, without its list indent."""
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
    guards = [block for block in blocks if any(marker in line for line in block)]
    if len(guards) != 1:
        raise AssertionError(f"{SKILL} must hold one bash block with {marker}, it holds {len(guards)}")
    indent = min(len(line) - len(line.lstrip(" ")) for line in guards[0] if line.strip())
    return "\n".join(line[indent:] for line in guards[0]) + "\n"


def squash_options(case: dict) -> list[str]:
    """The options a case's squash subject and body file add to the merge call (none if empty)."""
    subject, body = case.get("MERGE_SUBJECT") or "", case.get("MERGE_BODY_FILE") or ""
    return [*(["--subject", subject] if subject else []), *(["--body-file", body] if body else [])]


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
        "STUB_ARGV_RUNS": argv(
            "api", f"repos/{SLUG}/actions/workflows/ci.yml/runs?head_sha={sha}&event=pull_request",
            "--paginate", "--jq", RUNS_JQ,
        ),
        "STUB_OUT_RUNS": case.get("STUB_CI_RUNS") or "",
        "STUB_FAIL_RUNS": case.get("STUB_CI_RUNS_FAIL") or "",
        "STUB_ARGV_BASE": argv("api", f"repos/{SLUG}/compare/{CI_BASE}...{sha}", "--jq", COMPARE_JQ),
        "STUB_OUT_BASE": (case.get("STUB_BASE") or "") + "\n" if case.get("STUB_BASE") else "",
        "STUB_FAIL_BASE": case.get("STUB_BASE_FAIL") or "",
        "STUB_ARGV_MAIN": argv("api", f"repos/{SLUG}/compare/main...{sha}", "--jq", COMPARE_JQ),
        "STUB_OUT_MAIN": (case.get("STUB_MAIN") or "") + "\n" if case.get("STUB_MAIN") else "",
        "STUB_FAIL_MAIN": case.get("STUB_MAIN_FAIL") or "",
        "STUB_ARGV_TIMELINE": argv(
            "api", f"repos/{SLUG}/issues/{pr}/timeline", "--paginate", "--jq", TIMELINE_JQ
        ),
        "STUB_OUT_TIMELINE": case.get("STUB_MOVES") or "",
        "STUB_FAIL_TIMELINE": case.get("STUB_MOVES_FAIL") or "",
        "STUB_ARGV_SUITE": argv(
            "api", f"repos/{SLUG}/check-suites/{SUITE}/check-runs", "--paginate", "--jq", ROWS_JQ
        ),
        "STUB_OUT_SUITE": case.get("STUB_RUNS") or "",
        "STUB_FAIL_SUITE": case.get("STUB_API_FAIL") or "",
        "STUB_ARGV_MERGE": argv(
            "pr", "merge", pr, "--repo", SLUG, "--squash", "--delete-branch",
            "--match-head-commit", sha, *squash_options(case),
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
        # The squash body file of the cases that name BODY_FILE, outside the folder the guard runs in.
        cls.texts = Path(tempfile.mkdtemp(prefix="ship-it-squash-"))
        cls.addClassCleanup(shutil.rmtree, cls.texts)
        cls.body = cls.texts / "squash-body.txt"
        cls.body.write_text("One body line.\n", encoding="utf-8")

    def resolve(self, changes: dict) -> dict:
        """BASE with a case's changes, BODY_FILE replaced by the path of the file the test wrote."""
        case = {**BASE, **changes}
        if case.get("MERGE_BODY_FILE") == BODY_FILE:
            case["MERGE_BODY_FILE"] = str(self.body)
        return case

    def run_case(
        self, shell: str, block: str, changes: dict, flags: str = "-c"
    ) -> tuple[int, list[str], str]:
        """One run of block under shell (with flags): its exit code, gh calls and stderr."""
        type(self).runs += 1
        log = self.work / f"calls-{self.runs}.log"
        log.write_text("", encoding="utf-8")
        case = self.resolve(changes)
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
        case = self.resolve(changes)
        if case.get("STUB_NO_CALL") and calls:  # refused before any lookup
            found.append(f"calls before the refusal: {calls}")
        # A draft is marked ready once, after the CI checks and right before the merge; a PR that
        # is no draft, or one a check refuses, never is.
        draft = str(case.get("STUB_HEAD") or "").endswith(" main true")
        readies = [n for n, call in enumerate(calls) if call.startswith("pr ready ")]
        attempt = bool(case.get("STUB_READY_FAIL") or case.get("STUB_AFTER_READY"))
        if len(readies) != (1 if draft and (expected or attempt) else 0):
            found.append(f"ready calls {[calls[n] for n in readies]} for a case with draft={draft}")
        elif readies:
            reads = [n for n, call in enumerate(calls) if "/check-runs" in call]
            if not reads or readies[0] < reads[-1]:
                found.append(f"the draft was marked ready before the CI checks: {calls}")
        # The last call before the merge compares main with the candidate.
        if merges and calls.index(merges[0]) > 0:
            before = calls[calls.index(merges[0]) - 1]
            if not before.startswith(f"api repos/{SLUG}/compare/main..."):
                found.append(f"the merge did not follow a compare with main: {calls}")
        if expected:
            sha = case["CANDIDATE_SHA"]
            want = " ".join(
                ["pr", "merge", "74", "--repo", SLUG, "--squash", "--delete-branch", "--match-head-commit", sha]
                + squash_options(case)
            )
            if merges != [want]:
                found.append(f"merge calls {merges}, expected [{want!r}]")
            if not any(f"check-suites/{SUITE}/check-runs" in call for call in calls):
                found.append("the check runs of the CI run's suite were not read")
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

    def test_a_body_file_gh_would_read_as_an_option_or_input_is_refused_by_its_name(self) -> None:
        # Even when a file of that name exists, gh would take it as an option or standard input.
        for name in ("-", "--admin"):
            for shell in SHELLS:
                with self.subTest(name=name, shell=shell):
                    code, calls, err = self.run_case(shell, self.block, {"MERGE_BODY_FILE": name})
                    self.assertEqual((code != 0, calls), (True, []), err)
                    self.assertIn("MERGE_BODY_FILE starts with -", err)

    def test_a_run_leaves_nothing_behind_in_the_test_folder(self) -> None:
        self.run_case("sh", self.block, {})
        self.assertEqual(sorted(path.name for path in self.work.iterdir()), ["bin"])


APP = "".join(f"line {n}\n" for n in range(1, 11))  # a code file of ten lines
# Two functions with identical lines: only the function context tells their edits apart.
FUNCS = "def first():\n    value = 0\n    return value\n\n\ndef second():\n    value = 0\n    return value\n"


def edit(text: str, number: int, new: str) -> str:
    """text with its line number replaced by new."""
    lines = text.split("\n")
    lines[number - 1] = new
    return "\n".join(lines)


class VerdictReuseTest(unittest.TestCase):
    """The verdict-reuse block of SKILL.md, unchanged, on small repositories built with the real
    Git: a PR is reviewed, main moves on, main is merged into the PR, and the block decides
    whether the verdict carries over to the new head (exit 0) or not."""

    @classmethod
    def setUpClass(cls) -> None:
        missing = [shell for shell in SHELLS if shutil.which(shell) is None]
        if missing:  # a refusal, not a skip, as for the guard
            raise RuntimeError(f"the verdict-reuse test needs bash, zsh and sh; missing: {missing}")
        cls.shells = {shell: shutil.which(shell) for shell in SHELLS}
        cls.block = guard_block(SKILL.read_text(encoding="utf-8"), "git patch-id")
        cls.work = Path(tempfile.mkdtemp(prefix="ship-it-reuse-")).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.work)
        # A Git before 2.39, whose patch-id knows no --verbatim: it rejects the option as Git does.
        real_git = shutil.which("git")
        if real_git is None:
            raise RuntimeError("the verdict-reuse test needs git")
        cls.old_git = cls.work / "old-git"
        cls.old_git.mkdir()
        (cls.old_git / "git").write_text(
            "#!/bin/sh\n"
            'for arg in "$@"; do\n'
            '  if [ "$arg" = --verbatim ]; then echo "error: unknown option" >&2; exit 129; fi\n'
            "done\n"
            f'exec "{real_git}" "$@"\n',
            encoding="utf-8",
        )
        (cls.old_git / "git").chmod(0o755)
        # An external diff driver that prints nothing, and a text conversion that hides the content.
        cls.quiet_diff = cls.work / "quiet-diff"
        cls.quiet_diff.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        cls.quiet_diff.chmod(0o755)
        cls.same_text = cls.work / "same-text"
        cls.same_text.write_text("#!/bin/sh\necho same\n", encoding="utf-8")
        cls.same_text.chmod(0o755)
        cls.attributes = cls.work / "attributes"
        cls.attributes.write_text("*.py diff=same\n", encoding="utf-8")
        cls.cases = 0
        # The repositories' git reads no inherited GIT_* variable and no user configuration.
        cls.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        cls.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")

    def git(self, repo: Path, *args: str, check: bool = True) -> str:
        identity = ["-c", "user.name=reuse-test", "-c", "user.email=reuse-test@example.invalid"]
        done = subprocess.run(
            ["git", *identity, *args],
            cwd=repo, env=self.env, capture_output=True, text=True, check=check,
        )
        return done.stdout.strip()

    def commit(self, repo: Path, files: dict[str, str], message: str) -> str:
        for rel, text in files.items():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_text(text, encoding="utf-8")
        self.git(repo, "add", "--all")
        self.git(repo, "commit", "--quiet", "-m", message)
        return self.git(repo, "rev-parse", "HEAD")

    def decide(
        self,
        pr: dict[str, str],
        main: dict[str, str],
        merge: dict[str, str] | None = None,
        verdict_sha: str = "",
        block: str = "",
        block_env: dict[str, str] | None = None,
        cwd: str = "",
    ) -> tuple[int, str]:
        """The block's exit code and stderr (the same under bash, zsh and sh) for a PR (pr: files
        it changes) reviewed against the first main, main then moved on (main: files it changes),
        main merged into the PR (a conflict resolved in the PR's favour, then merge: files the
        merge commit also changes); the block runs in the folder cwd of the checkout."""
        repo = self.new_repo()
        base = self.commit(
            repo,
            {
                "app.py": APP,
                "funcs.py": FUNCS,
                "lib/keep.txt": "kept\n",
                "data.bin": "\x00base\n",
                "docs/guide.md": "a guide\n",
                "README.md": "readme\n",
                "AGENTS.md": "rules\n",
            },
            "base",
        )
        self.git(repo, "checkout", "--quiet", "-b", "pr")
        reviewed = self.commit(repo, pr, "the change under review")
        self.git(repo, "checkout", "--quiet", "main")
        moved = self.commit(repo, main, "main moves on")
        self.git(repo, "checkout", "--quiet", "pr")
        self.git(repo, "merge", "--quiet", "--no-edit", "main", check=False)
        conflicted = self.git(repo, "diff", "--name-only", "--diff-filter=U").split()
        for rel in conflicted:  # resolved in the PR's favour
            self.git(repo, "checkout", "--ours", "--", rel)
            self.git(repo, "add", "--", rel)
        if conflicted:
            self.git(repo, "commit", "--quiet", "--no-edit")
        if merge:
            for rel, text in merge.items():
                (repo / rel).write_text(text, encoding="utf-8")
            self.git(repo, "add", "--all")
            self.git(repo, "commit", "--quiet", "--amend", "--no-edit")
        candidate = self.git(repo, "rev-parse", "HEAD")
        env = {
            **self.env,
            "VERDICT_BASE": base,
            "VERDICT_SHA": verdict_sha or reviewed,
            "MAIN_SHA": moved,
            "CANDIDATE_SHA": candidate,
            **(block_env or {}),  # configuration seen by the block's git only
        }
        return self.run_block(repo, env, block, cwd)

    def new_repo(self) -> Path:
        """A new, empty repository on main."""
        type(self).cases += 1
        repo = self.work / f"case-{self.cases}"
        repo.mkdir()
        self.git(repo, "init", "--quiet", "-b", "main")
        return repo

    def run_block(self, repo: Path, env: dict[str, str], block: str = "", cwd: str = "") -> tuple[int, str]:
        """The block's exit code and stderr in repo (or its folder cwd), the same in every shell."""
        results = {
            shell: subprocess.run(
                [path, "-c", block or self.block],
                cwd=repo / cwd, env=env, capture_output=True, text=True, check=False,
            )
            for shell, path in self.shells.items()
        }
        codes = {shell: done.returncode for shell, done in results.items()}
        self.assertEqual(len(set(codes.values())), 1, f"the shells disagree: {codes}")
        return results["sh"].returncode, results["sh"].stderr

    def test_the_block_holds_no_placeholder_the_skill_loader_replaces(self) -> None:
        for placeholder in re.findall(r"\$\d|\$ARGUMENTS|\$\{CLAUDE_[A-Z_]+\}", self.block):
            self.fail(f"the verdict-reuse block holds {placeholder}, which the skill loader substitutes")

    def test_a_docs_or_unrelated_change_on_main_carries_the_verdict(self) -> None:
        pr = {"app.py": edit(APP, 8, "line 8, changed"), "docs/guide.md": "a better guide\n", "AGENTS.md": "more rules\n"}
        for label, main in (
            ("docs on main", {"docs/news.md": "news\n"}),
            # Within three lines of the PR's change: only -U0 keeps it out of the PR's patch.
            ("a neighbouring code line on main", {"app.py": edit(APP, 6, "line 6, changed on main")}),
            ("a line inserted above the PR's lines", {"app.py": "first\n" + APP}),
        ):
            with self.subTest(main=label):
                code, err = self.decide(pr, main)
                self.assertEqual(code, 0, err)

    def test_a_docs_only_resolution_carries_the_verdict(self) -> None:
        pr = {"app.py": edit(APP, 8, "line 8, changed")}
        code, err = self.decide(pr, {"docs/news.md": "news\n"}, {"docs/guide.md": "resolved\n"})
        self.assertEqual(code, 0, err)

    def test_a_docs_only_pr_carries_the_verdict(self) -> None:
        # Two empty non-docs patches are equal: the lead reads the docs resolution in full.
        code, err = self.decide({"docs/guide.md": "a better guide\n", "README.md": "readme 2\n"}, {"docs/news.md": "n\n"})
        self.assertEqual(code, 0, err)

    def test_a_changed_non_docs_patch_needs_a_new_review(self) -> None:
        pr = {"app.py": edit(APP, 8, "line 8, changed")}
        for label, main, merge in (
            ("main changed the PR's line", {"app.py": edit(APP, 8, "line 8, main's")}, None),
            ("the merge changes code of its own", {"docs/news.md": "n\n"}, {"app.py": edit(edit(APP, 8, "line 8, changed"), 5, "line 5, merge")}),
            ("the merge changes AGENTS.md", {"docs/news.md": "n\n"}, {"AGENTS.md": "other rules\n"}),
        ):
            with self.subTest(case=label):
                code, err = self.decide(pr, main, merge)
                self.assertEqual(code, 1, err)

    def test_a_block_that_lost_a_rule_decides_otherwise(self) -> None:
        pr = {"app.py": edit(APP, 8, "line 8, changed")}
        neighbour = {"app.py": edit(APP, 6, "line 6, changed on main")}
        for removed, replacement, main, merge in (
            ("-U0", "-U3", neighbour, None),  # context lines let a neighbour change the ID
            (" ':!docs'", "", {"docs/news.md": "n\n"}, {"docs/guide.md": "resolved\n"}),
        ):
            with self.subTest(removed=removed):
                self.assertIn(removed, self.block)
                broken = self.block.replace(removed, replacement)
                self.assertEqual(self.decide(pr, main, merge)[0], 0)
                self.assertEqual(self.decide(pr, main, merge, block=broken)[0], 1)

    def test_a_merge_that_changes_binary_content_needs_a_new_review(self) -> None:
        pr = {"app.py": edit(APP, 8, "line 8, changed"), "data.bin": "\x00pr\n"}
        code, err = self.decide(pr, {"docs/news.md": "n\n"}, {"data.bin": "\x00merge\n"})
        self.assertEqual(code, 1, err)

    def test_a_merge_that_only_reindents_a_line_needs_a_new_review(self) -> None:
        # Indentation changes behaviour in Python and YAML: --verbatim keeps the whitespace that
        # --stable would strip, so a merge that only re-indents a line of the PR changes the ID.
        pr = {"app.py": edit(APP, 8, "line 8, changed")}
        code, err = self.decide(pr, {"docs/news.md": "n\n"}, {"app.py": edit(APP, 8, "    line 8, changed")})
        self.assertEqual(code, 1, err)

    def test_a_git_that_rejects_verbatim_makes_the_block_refuse(self) -> None:
        # Never two missing IDs compared: an unchanged code patch and a docs-only PR (two empty
        # diffs), both of which would otherwise carry the verdict, are refused.
        old_git = {"PATH": f"{self.old_git}{os.pathsep}{self.env['PATH']}"}
        for label, pr in (
            ("an unchanged code patch", {"app.py": edit(APP, 8, "line 8, changed")}),
            ("a docs-only PR", {"docs/guide.md": "a better guide\n"}),
        ):
            with self.subTest(case=label):
                code, err = self.decide(pr, {"docs/news.md": "n\n"}, block_env=old_git)
                self.assertEqual(code, 1, err)
                self.assertIn("has no ID", err)

    def test_a_diff_the_patch_id_cannot_read_needs_a_new_review(self) -> None:
        # The lead's Git may force colour: such a diff gives no patch ID, and two missing IDs must
        # not compare equal, for a changed patch nor, failing closed, for an unchanged one.
        colour = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "color.ui", "GIT_CONFIG_VALUE_0": "always"}
        pr = {"app.py": edit(APP, 8, "line 8, changed")}
        for label, merge in (
            ("the merge changes code of its own", {"app.py": edit(edit(APP, 8, "line 8, changed"), 5, "line 5, merge")}),
            ("the patch is unchanged", None),
        ):
            with self.subTest(case=label):
                code, err = self.decide(pr, {"docs/news.md": "n\n"}, merge, block_env=colour)
                self.assertEqual(code, 1, err)

    def test_the_reviewed_patch_is_the_diff_the_reviewer_saw(self) -> None:
        # The reviewer saw git diff <main at review> <head>. main had the PR's 1 already, so the
        # edit was not in that diff; main then went back to 0. Diffs from the merge base would
        # both show 0 to 1 and carry a verdict for an edit the reviewer never saw.
        repo = self.new_repo()
        self.commit(repo, {"app.py": "setting = 0\n"}, "base")
        self.git(repo, "checkout", "--quiet", "-b", "pr")
        reviewed = self.commit(repo, {"app.py": "setting = 1\n"}, "the PR sets 1")
        self.git(repo, "checkout", "--quiet", "main")
        at_review = self.commit(repo, {"app.py": "setting = 1\n"}, "main sets 1 as well")
        moved = self.commit(repo, {"app.py": "setting = 0\n"}, "main goes back to 0")
        self.git(repo, "checkout", "--quiet", "pr")
        self.git(repo, "merge", "--quiet", "--no-edit", "main")
        env = {
            **self.env,
            "VERDICT_BASE": at_review,
            "VERDICT_SHA": reviewed,
            "MAIN_SHA": moved,
            "CANDIDATE_SHA": self.git(repo, "rev-parse", "HEAD"),
        }
        code, err = self.run_block(repo, env)
        self.assertEqual(code, 1, err)

    def test_a_run_from_a_subfolder_compares_the_whole_checkout(self) -> None:
        pr = {"app.py": edit(APP, 8, "line 8, changed")}
        merge = {"app.py": edit(edit(APP, 8, "line 8, changed"), 5, "line 5, merge")}
        code, err = self.decide(pr, {"docs/news.md": "n\n"}, merge, cwd="lib")
        self.assertEqual(code, 1, err)

    def test_no_diff_driver_or_text_conversion_hides_a_change(self) -> None:
        pr = {"app.py": edit(APP, 8, "line 8, changed")}
        merge = {"app.py": edit(edit(APP, 8, "line 8, changed"), 5, "line 5, merge")}
        for label, config in (
            ("an external diff that prints nothing", {"diff.external": str(self.quiet_diff)}),
            (
                "a text conversion that hides the content",
                {"core.attributesFile": str(self.attributes), "diff.same.textconv": str(self.same_text)},
            ),
        ):
            with self.subTest(case=label):
                env = {"GIT_CONFIG_COUNT": str(len(config))}
                for n, (key, value) in enumerate(config.items()):
                    env[f"GIT_CONFIG_KEY_{n}"] = key
                    env[f"GIT_CONFIG_VALUE_{n}"] = value
                code, err = self.decide(pr, {"docs/news.md": "n\n"}, merge, block_env=env)
                self.assertEqual(code, 1, err)

    def test_an_edit_moved_to_another_function_needs_a_new_review(self) -> None:
        # The same assignment edit under another function header: -U0 patch IDs match, the
        # function context (-W) does not.
        in_first = FUNCS.replace("    value = 0", "    value = 1", 1)
        in_second = "".join(FUNCS.rpartition("    value = 0")[:1]) + "    value = 1" + FUNCS.rpartition("    value = 0")[2]
        code, err = self.decide({"funcs.py": in_first}, {"docs/news.md": "n\n"}, {"funcs.py": in_second})
        self.assertEqual(code, 1, err)

    def test_a_sha_that_is_no_commit_needs_a_new_review(self) -> None:
        code, err = self.decide({"app.py": edit(APP, 8, "x")}, {"docs/n.md": "n\n"}, verdict_sha="1" * 40)
        self.assertEqual(code, 1, err)


if __name__ == "__main__":
    unittest.main()
