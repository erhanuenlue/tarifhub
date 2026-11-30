---
name: ship-it
description: Land a finished tarifhub change on one candidate commit: confirm scope, run the applicable checks and a self-review on it, push and open the PR only when Erhan explicitly asks, follow CI and any required independent review on that commit, then merge only through the guard bound to it. Invoke when work is ready to land or a prompt ends with "then /ship-it"; `/ship-it source-only` only reports which SKILL.md was loaded.
allowed-tools: Read, Grep, Glob
---

This is TarifHub's release procedure, the repository file `.claude/skills/ship-it/SKILL.md`. The skill loader read it from `${CLAUDE_SKILL_DIR}/SKILL.md`, with the arguments `$ARGUMENTS` (empty for a release). Read directly instead of through the loader, both placeholders stay as written: that read is the direct-file fallback.

**Source check, read-only.** When the arguments are exactly `source-only`, reply with the loaded path, `${CLAUDE_SKILL_DIR}/SKILL.md`, and stop: no step below, no command, no file written.

**Before acting on release authority** (commit, push, PR, merge), confirm that the loaded path is `.claude/skills/ship-it/SKILL.md` under the current Git root (`git rev-parse --show-toplevel`). When it is another file, or the loader cannot establish the source, read that repository file directly, follow it, and say that the direct-file fallback was used. Never substitute a global, bundled or plugin shipping procedure (Claude Code's `/ship` among them).

Ship the current change. Commit, push, open a PR or merge only when Erhan has explicitly asked for that step in this session; without that request, make no release write (steps 4 and 8), leave the working tree as it is and go from step 3 to the report (step 9). When the candidate is already the pushed head of a PR, steps 5 and 6 and the assessment in step 7 still apply first: they only read, so an independent review that applies, or that Erhan asked for, is not skipped. The tools granted above only read: every shell command, edit, delegation and release step asks as usual.

Every gate below names one **candidate**: a commit, never a working tree, given by its full 40-character SHA. A gate passed on another commit does not count for it, and any change to the commit (a fix, a rebase, a new push) makes a new candidate on which every gate from step 2 on is passed again.

1. **Confirm scope.** Name the outcome the change is meant to deliver, the evidence that would prove it and any open decision that could change its scope. From any checkout, a fresh clone included (it has no local `main`): `git fetch origin +refs/heads/main:refs/remotes/origin/main`, then `git status --porcelain` and `git diff --name-only origin/main...HEAD` list what it touches. Anything beyond the request, or an unclear request, is a question for Erhan before you go on.
2. **Fix the candidate, then run the applicable checks on it.** An uncommitted change is committed only when Erhan asked for a commit, and never on `main`: on `main`, create the branch first (`feat/…|fix/…`), then make small Conventional Commits. When he did not ask for a commit, run the checks on the working tree, report and stop, since there is no candidate. With a clean tree, `CANDIDATE_SHA=$(git rev-parse HEAD)` is the candidate. Run the AGENTS.md definition of done items that apply to the touched paths on that tree. A result already obtained counts only under its reuse rule; name each reused result and why it still applies. Start containers only when the change alters runtime behaviour the offline suites cannot show, or when Erhan asks. Quote failures verbatim.
3. **Self-review the candidate.** Read `git diff origin/main...$CANDIDATE_SHA` in full. Confirm that neither listing from step 1 contains a freeze-line path. For a `services/` diff, work through the determinism-boundary checklist (`.claude/agents/determinism-auditor.md`); for secrets, input parsing, the de-identification seam or internet-facing code, the security focus list (`.claude/agents/security-reviewer.md`). Dispatch a reviewer agent only when Erhan has authorized delegation for this task (CLAUDE.md) and block on its result. When `git status --porcelain` is still empty and `git rev-parse HEAD` still prints the candidate, record `SELF_REVIEWED_SHA=$CANDIDATE_SHA`.
4. **Push and open the PR, only on explicit request.** Push the candidate, the commit that passed steps 2 and 3, and nothing newer (`git rev-parse HEAD` still prints `$SELF_REVIEWED_SHA`; a later commit is a new candidate, step 2), and open the PR with `gh pr create` (Matt's `pr` skill can help write the description; this skill owns the release). Read the head back from GitHub (`gh pr view <number> --json headRefOid --jq .headRefOid`): when it is not the candidate, that commit is a new candidate (step 2).
5. **CI on the candidate.** `gh pr checks <number> --watch`; the determinism-boundary step must show in the CI log. CI covers the candidate only through the `ci.yml` run that tested it for this PR against `main`: the newest successful pull_request run of that SHA whose `pull_requests` entry has the PR's number and base `main`, with each of the nine jobs of `.github/workflows/ci.yml` a completed success among the check runs of that run's check suite and no other row failed, and no change of the PR's base after the run was created. A retarget starts no CI run, so after one only a new head (a new candidate) can pass. The guard in step 8 checks exactly this.
6. **Independent review: required, ran or skipped.** Record `INDEPENDENT_REVIEW=required` when Erhan requires the review, or when it applies (a value-path, security-sensitive or wide-reaching change, or a second model family adds value) and he has not explicitly waived it in this session. Otherwise the review is optional: record `INDEPENDENT_REVIEW=ran` when one runs anyway, or `INDEPENDENT_REVIEW=skipped` when none runs. A skip is a record made on purpose, never the absence of one: a review that ran without a recorded verdict is no skip, and the guard refuses it. Use the commands in `.claude/agents/codex-reviewer.md`, one run at a time, on the candidate as pushed: in a new folder with no earlier review output beside it, fetch only `main` and the candidate (`git init`, `git remote add origin https://github.com/erhanuenlue/tarifhub.git`, `git fetch --depth 1 origin <candidate>`, `git checkout --detach <candidate>`, then `git fetch --depth 1 origin main:refs/heads/main`: detach first, because Git refuses to fetch into the branch a new repository has checked out), so that the branch's earlier commit messages stay out, and check that `git rev-parse HEAD` prints the candidate and `git status --porcelain --untracked-files=all` prints nothing. Run the brief form with `-c features.memories=false` added, so that Codex's memory of earlier sessions stays out; the brief names `git diff main HEAD` with both SHAs, gives no earlier verdict, transcript or finding, and lists any read-only material placed beside the clone (a pinned dependency's files, check results the read-only sandbox cannot produce). Record the model and effort the run reports, its session, its final verdict and the reviewed SHA. A run counts only when it reports `gpt-6.2-sol` at `max`, completes its review, and read no earlier session or review material (check the commands in its log). Only a counted run on the candidate whose findings are all resolved or dispositioned by Erhan gives `VERDICT_SHA=$CANDIDATE_SHA` and `VERDICT=pass`; a review that ran although it was optional (`ran`) needs the same passing verdict before a merge. Record with each verdict its base, `VERDICT_BASE`: the `main` commit of the review clone (`git rev-parse main` there).

   **Updating the branch keeps a verdict only for an unchanged patch.** Merge `main` into a PR branch only immediately before that PR's own merge (a merge queue of one). The merge makes a new head, a new candidate, and a counted verdict carries over to it only when the PR's non-docs patch is unchanged. Run this block in a checkout that holds all four commits, with `VERDICT_BASE` and `VERDICT_SHA` from the verdict's record, `MAIN_SHA` the `main` commit merged in and `CANDIDATE_SHA` the new head:

   ```bash
   (
     fail() { echo "verdict reuse: $*; the new head needs its own review" >&2; exit 1; }
     for commit in "${VERDICT_BASE:-}" "${VERDICT_SHA:-}" "${MAIN_SHA:-}" "${CANDIDATE_SHA:-}"; do
       git cat-file -e "$commit^{commit}" 2>/dev/null || fail "'$commit' is not a commit here"
     done
     old=$(git diff -U0 "$VERDICT_BASE...$VERDICT_SHA" -- . ':!docs' ':!*README*') ||
       fail "the reviewed diff could not be made"
     new=$(git diff -U0 "$MAIN_SHA...$CANDIDATE_SHA" -- . ':!docs' ':!*README*') ||
       fail "the new diff could not be made"
     old_id=$(printf '%s\n' "$old" | git patch-id --stable) || fail "the reviewed patch has no ID"
     new_id=$(printf '%s\n' "$new" | git patch-id --stable) || fail "the new patch has no ID"
     [ "${old_id%% *}" = "${new_id%% *}" ] || fail "the non-docs patch changed"
     echo "verdict reuse: the non-docs patch is unchanged"
   )
   ```

   Exit 0 means that both diffs, with `docs/` and every README left out (AGENTS.md, CLAUDE.md, `.claude/`, code, tests and YAML stay in), have the same `git patch-id --stable`: without context lines (`-U0`) a neighbour's change cannot alter the ID, and a patch ID ignores line numbers. It also ignores whitespace, which `--stable` strips: a merge that only re-indents a line of the PR keeps the ID, even where indentation changes behaviour (Python, YAML), a known limit. A changed binary file changes the ID. Two empty diffs (a docs-only change) count as equal. Then read the docs side of the merge in full, wait for CI on the new head (step 5), and record `VERDICT_SHA=$CANDIDATE_SHA` with `VERDICT=pass` and `VERDICT_BASE=$MAIN_SHA` as a verdict reused from the reviewed head under the AGENTS.md reuse rule, naming both heads in the report; a later update compares against that base. Any other exit: the new head needs its own counted review. `tools/skills/test_ship_it_guard.py` runs this block, read from this file, under bash, zsh and sh on small repositories built with the real Git, and pins the whitespace limit.
7. **Act on findings together.** Before editing, assess every new finding against the outcome from step 1: for each, the supported scenario it affects, the observable consequence and the evidence (a test, a reproduction, the source). Fix the genuine blockers in one batch, test-first where behaviour changes; the fix is a new candidate (step 2). A fix that would widen the supported use case or harden beyond it is a scope decision: name it and get Erhan's decision before implementing it. The disposition of a finding is his. No mandatory gate is dropped to close a finding.
8. **Merge, only when Erhan asked for it**, and only through the guard below, which also marks a draft PR ready, and only after its checks of the PR and the candidate. Do not mark it ready yourself. Re-check, immediately before, the merge conditions of the AGENTS.md Git convention that the guard does not read: a clean tree, no freeze-line path, every finding resolved or dispositioned by Erhan, and no merge hold (below) on the PR. The guard checks itself that the candidate is current with `main`, and GitHub enforces it as well: `main` requires the nine `ci.yml` jobs as status checks in strict mode (the branch up to date with `main`), for administrators too, with no force push and no deletion (read back on 2026-11-29). Strict required checks bind to the head SHA, so a retarget that keeps the head is caught by the guard's timeline check, not by GitHub. Then run the guard as one Bash command: assign `PR_NUMBER`, `CANDIDATE_SHA`, `SELF_REVIEWED_SHA`, `INDEPENDENT_REVIEW`, `VERDICT_SHA` and `VERDICT` from the records of steps 2 to 6 (an empty value for a record that does not exist), followed by this block unchanged:

   ```bash
   (
     fail() { echo "merge guard: $*; no merge" >&2; exit 1; }
     repo=erhanuenlue/tarifhub
     sha=${CANDIDATE_SHA:-}
     case $sha in ''|*[!0123456789abcdef]*) fail "CANDIDATE_SHA is not a full commit SHA" ;; esac
     [ ${#sha} -eq 40 ] || fail "CANDIDATE_SHA is not a full commit SHA"
     case ${PR_NUMBER:-} in ''|*[!0-9]*) fail "PR_NUMBER is not a pull request number" ;; esac
     [ "${SELF_REVIEWED_SHA:-}" = "$sha" ] || fail "the local checks and self-review do not cover $sha"
     case ${INDEPENDENT_REVIEW:-} in
       required|ran) { [ "${VERDICT_SHA:-}" = "$sha" ] && [ "${VERDICT:-}" = pass ]; } ||
                       fail "no counted, passing independent verdict for $sha" ;;
       skipped) [ -z "${VERDICT_SHA:-}${VERDICT:-}" ] ||
                  fail "a review recorded as skipped has a verdict" ;;
       *) fail "INDEPENDENT_REVIEW is not required, ran or skipped" ;;
     esac
     pr=$(gh pr view "$PR_NUMBER" --repo "$repo" --json headRefOid,baseRefName,isDraft \
       --jq '"\(.headRefOid) \(.baseRefName) \(.isDraft)"') || fail "PR $PR_NUMBER could not be read"
     case $pr in
       "$sha main true"|"$sha main false") ;;
       *) fail "PR $PR_NUMBER has head, base and draft state '${pr:-unknown}', not '$sha main'" ;;
     esac
     # CI is the newest successful ci.yml run of this head for this PR against main.
     runs=$(gh api "repos/$repo/actions/workflows/ci.yml/runs?head_sha=$sha&event=pull_request" --paginate \
       --jq '.workflow_runs[] | select(.status == "completed" and .conclusion == "success") | .created_at as $at | .check_suite_id as $suite | .pull_requests[] | "\($at) \($suite) \(.number) \(.base.ref) \(.base.sha)"') ||
       fail "the CI runs of $sha could not be read"
     run=$(printf '%s\n' "$runs" | while read -r at suite number ref base; do
             if [ "$number" = "$PR_NUMBER" ] && [ "$ref" = main ]; then echo "$at $suite $base"; fi
           done | sort | tail -n 1)
     at=${run%% *} rest=${run#* }
     suite=${rest%% *} base=${rest#* }
     case $at in
       [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z) ;;
       *) fail "no successful ci.yml run of $sha for PR $PR_NUMBER against main" ;;
     esac
     case $suite in ''|*[!0-9]*) fail "the CI run of $sha names no check suite" ;; esac
     case $base in ''|*[!0123456789abcdef]*) fail "the CI run of $sha names no base commit" ;; esac
     [ ${#base} -eq 40 ] || fail "the CI run of $sha names no base commit"
     based=$(gh api "repos/$repo/compare/$base...$sha" --jq '"\(.status) \(.behind_by)"') ||
       fail "the CI run's base $base and $sha could not be compared"
     case $based in
       "ahead 0"|"identical 0") ;;
       *) fail "the CI run's base $base is not an ancestor of $sha ('${based:-unknown}')" ;;
     esac
     # A retarget starts no CI run: every base change must be provably older than the run.
     moves=$(gh api "repos/$repo/issues/$PR_NUMBER/timeline" --paginate \
       --jq '.[] | select(.event == "base_ref_changed") | .created_at') ||
       fail "the timeline of PR $PR_NUMBER could not be read"
     order=$(printf '%s\n' "$moves" | while read -r when; do
               [ -n "$when" ] || continue
               case $when in  # (pattern) form: bash 3.2 misreads a bare one inside $(...)
                 ([0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z) ;;
                 (*) echo newer; continue ;;
               esac
               first=$(printf '%s\n%s\n' "$at" "$when" | sort | head -n 1)
               if [ "$first" = "$when" ] && [ "$when" != "$at" ]; then echo older; else echo newer; fi
             done)
     case $order in *newer*) fail "the base of PR $PR_NUMBER changed after the CI run of $sha" ;; esac
     rows=$(gh api "repos/$repo/check-suites/$suite/check-runs" --paginate \
       --jq '.check_runs[] | "\(.name) \(.status) \(.conclusion)"') ||
       fail "the check runs of suite $suite could not be read"
     [ -n "$rows" ] || fail "no check run in suite $suite of $sha"
     # grep -c exits 1 when it counts no row, which is no error here; 2 or more is one.
     other=$(printf '%s\n' "$rows" | grep -cv ' completed success$') || [ $? -eq 1 ] ||
       fail "the check runs of suite $suite could not be checked"
     [ "$other" = 0 ] || fail "a check run in suite $suite is not a completed success"
     for job in python python-parity commentary-rag console cockpit security docs structure-floor images; do
       printf '%s\n' "$rows" | grep -qx "$job completed success" ||
         fail "CI job $job has no completed success in suite $suite"
     done
     if [ "$pr" = "$sha main true" ]; then
       gh pr ready "$PR_NUMBER" --repo "$repo" || fail "PR $PR_NUMBER could not be marked ready"
     fi
     # Last, right before the merge: the candidate holds all of main.
     current=$(gh api "repos/$repo/compare/main...$sha" --jq '"\(.status) \(.behind_by)"') ||
       fail "main and $sha could not be compared"
     case $current in
       "ahead 0"|"identical 0") ;;
       *) fail "$sha is not current with main ('${current:-unknown}')" ;;
     esac
     gh pr merge "$PR_NUMBER" --repo "$repo" --squash --delete-branch --match-head-commit "$sha"
   )
   ```

   The guard makes one merge call, bound to the candidate by `--match-head-commit` and never with `--admin`, or none. In order, as late as each can be: the records (a full SHA, a self-review and a verdict for the candidate in a valid review state); the PR (head, base `main`, draft state); the CI run that tested the candidate for this PR against `main` (the newest successful `ci.yml` pull_request run of the head SHA whose `pull_requests` entry has this number and base `main`), whose base commit must be an ancestor of the candidate; the PR timeline, where every `base_ref_changed` event must be provably older than that run's `created_at` (never `run_started_at` or `updated_at`: a re-run keeps `created_at` and tests no new base, and a run's `pull_requests[].base.sha` follows the PR's current base, so it cannot show a retarget; both measured by the lead on 2026-11-29); the nine jobs, each a completed success among the check runs of that run's check suite, with no other row failed; then a draft is marked ready; last, `main...candidate` must compare as `ahead 0` or `identical 0`. A missing or malformed value, a failed lookup, a missing tool or a check that cannot be made ends it before `gh pr merge`, and a head that moves after its check makes GitHub refuse the merge. `tools/skills/test_ship_it_guard.py` runs this block, read from this file, unchanged under bash, zsh and sh against a stubbed `gh` (CI job `structure-floor`): a change to the block goes with a change to that test. The job names in the block are the job ids of `.github/workflows/ci.yml`, and the test compares the two: a change to the CI jobs goes with a change to the block. The SHA check lists the hex digits instead of the range `0-9a-f`: in a UTF-8 locale, bash 3.2 (macOS `/bin/bash` and `/bin/sh`) takes `A` to `E` into that range as well, and only a run of the test on macOS shows the difference. A moved head stops the release: the new head is a new candidate (step 2). After the merge, confirm the squash commit on `main` (`git diff $CANDIDATE_SHA <squash_sha>` is empty), follow main CI to the end and, when `docs/` changed, the docs workflow and its Pages deployment.
9. **Report.** Files changed; the candidate SHA; checks run with their results; results reused and why they still apply; checks skipped and why; each review run with its model, effort, session, verdict and SHA; findings and what happened to each; remaining risks; git state (uncommitted, committed, pushed, PR open, merged).

If a step fails and one fix attempt does not resolve it, stop and report instead of looping.
