---
name: ship-it
description: Land a finished tarifhub change on one candidate commit: confirm scope, run the applicable checks and a self-review on it, push and open the PR only when Erhan explicitly asks, follow CI and any required independent review on that commit, then merge only through the guard bound to it. Invoke when work is ready to land or a prompt ends with "then /ship-it"; `/ship-it source-only` only reports which SKILL.md was loaded.
allowed-tools: Read, Grep, Glob
---

This is TarifHub's release procedure, the repository file `.claude/skills/ship-it/SKILL.md`. The skill loader read it from `${CLAUDE_SKILL_DIR}/SKILL.md`, with the arguments `$ARGUMENTS` (empty for a release). Read directly instead of through the loader, both placeholders stay as written: that read is the direct-file fallback.

**Source check, read-only.** When the arguments are exactly `source-only`, reply with the loaded path, `${CLAUDE_SKILL_DIR}/SKILL.md`, and stop: no step below, no command, no file written.

**Before acting on release authority** (commit, push, PR, merge), confirm that the loaded path is `.claude/skills/ship-it/SKILL.md` under the current Git root (`git rev-parse --show-toplevel`). When it is another file, or the loader cannot establish the source, read that repository file directly, follow it, and say that the direct-file fallback was used. Never substitute a global, bundled or plugin shipping procedure (Claude Code's `/ship` among them).

Ship the current change. Commit, push, open a PR or merge only when Erhan has explicitly asked for that step in this session. Without that request, make no release write (steps 4 and 8) and leave the working tree as it is, but skip no review that applies, or that Erhan asked for, before the report (step 9): a candidate that is already the pushed head of a PR gets steps 5 and 6 and the assessment in step 7, which only read; a committed candidate not yet pushed gets the self-review of step 3 and any independent review that applies, run on its commit (step 6; `.claude/agents/codex-reviewer.md`, item 2, says how a commit not yet pushed reaches the review clone); uncommitted work has no candidate and gets a review of the working tree with step 3's checklists, over `git diff --merge-base origin/main` in full (commits ahead of `main`, staged and unstaged changes) and every untracked file that `git status --porcelain --untracked-files=all` lists, which is never recorded as approval of a commit. The tools granted above only read: every shell command, edit, delegation and release step asks as usual.

Every gate below names one **candidate**: a commit, never a working tree, given by its full 40-character SHA. A gate passed on another commit does not count for it, and any change to the commit (a fix, a rebase, a new push) makes a new candidate on which every gate from step 2 on is passed again.

1. **Confirm scope.** Name the outcome the change is meant to deliver, the evidence that would prove it and any open decision that could change its scope. From any checkout, a fresh clone included (it has no local `main`): `git fetch origin +refs/heads/main:refs/remotes/origin/main`, then `git status --porcelain` and `git diff --name-only origin/main...HEAD` list what it touches. Anything beyond the request, or an unclear request, is a question for Erhan before you go on.
2. **Fix the candidate, then run the applicable checks on it.** An uncommitted change is committed only when Erhan asked for a commit, and never on `main`: on `main`, create the branch first (`feat/…|fix/…`), then make small Conventional Commits. When he did not ask for a commit, run the checks and the working-tree review (above) on the working tree, report and stop, since there is no candidate. With a clean tree, `CANDIDATE_SHA=$(git rev-parse HEAD)` is the candidate. Run the AGENTS.md definition of done items that apply to the touched paths on that tree. A result already obtained counts only under its reuse rule; name each reused result and why it still applies. Start containers only when the change alters runtime behaviour the offline suites cannot show, or when Erhan asks. Quote failures verbatim, fix and re-run; a fix to a commit makes a new candidate.
3. **Self-review the candidate.** Read `git diff origin/main...$CANDIDATE_SHA` in full. Confirm that neither listing from step 1 contains a freeze-line path. For a `services/` diff, work through the determinism-boundary checklist (`.claude/agents/determinism-auditor.md`); for secrets, input parsing, the de-identification seam or internet-facing code, the security focus list (`.claude/agents/security-reviewer.md`). Dispatch a reviewer agent only when Erhan has authorized delegation for this task (CLAUDE.md) and a fresh context adds something concrete; give it step 2's results to reuse instead of re-running them, and block on its result. When `git status --porcelain` is still empty and `git rev-parse HEAD` still prints the candidate, record `SELF_REVIEWED_SHA=$CANDIDATE_SHA`.
4. **Push and open the PR, only on explicit request.** Push the candidate, the commit that passed steps 2 and 3, and nothing newer (`git rev-parse HEAD` still prints `$SELF_REVIEWED_SHA`; a later commit is a new candidate, step 2), and open the PR with `gh pr create` (what and why, checks run, review notes; Matt's `pr` skill can help write the description; this skill owns the release), with `--draft` and after the publication check of the merge hold (below) whenever a hold could apply. Read the head back from GitHub (`gh pr view <number> --json headRefOid --jq .headRefOid`): when it is not the candidate, that commit is a new candidate (step 2).
5. **CI on the candidate.** `gh pr checks <number> --watch`; the determinism-boundary step must show in the CI log. CI covers the candidate only through the `ci.yml` run that tested it for this PR against `main`: the newest successful pull_request run of that SHA on the PR's head branch whose `pull_requests` entry has the PR's number and base `main`, on a branch that carries no other PR, open or closed, that could have triggered it; with each of the nine jobs of `.github/workflows/ci.yml` a completed success among the check runs of that run's check suite and no other row failed; and with no change of the PR's base after the run was created. A retarget starts no CI run, and a re-run keeps the creation time of the run it repeats, so after a retarget only a run created after it can pass: one started by a new push or by closing and reopening the PR (a reopen tests the same head against the new base). The guard in step 8 checks exactly this.
6. **Independent review: required, ran or skipped.** Record `INDEPENDENT_REVIEW=required` when Erhan requires the review, or when it applies (a value-path, security-sensitive or wide-reaching change, or a second model family adds value) and he has not explicitly waived it in this session (a general request to merge is no waiver). Otherwise the review is optional: record `INDEPENDENT_REVIEW=ran` when one runs anyway, or `INDEPENDENT_REVIEW=skipped` with `SKIP_SHA=$CANDIDATE_SHA` when none runs: a skip, like a verdict, holds for one candidate only. A skip is a record made on purpose, never the absence of one: a review that ran without a recorded verdict is no skip, and the guard refuses it. Run it as `.claude/agents/codex-reviewer.md` says, one run at a time, on the candidate: its item 2 is the one place for the review clone (a fresh clone of the public repository that holds only `main` and the candidate, checked before and after the run), the brief and its read limit, and its item 4 says when a run counts. Record the model and effort the run reports, its session, its final verdict and the reviewed SHA. Only a counted run on the candidate whose findings are all resolved or dispositioned by Erhan gives `VERDICT_SHA=$CANDIDATE_SHA` and `VERDICT=pass`; a review that ran although it was optional (`ran`) needs the same passing verdict before a merge. Record with each verdict its base, `VERDICT_BASE`: the `main` commit of the review clone (`git rev-parse main` there).

   **Updating the branch keeps a verdict only for an unchanged patch.** Merge `main` into a PR branch only immediately before that PR's own merge (a merge queue of one). The merge makes a new head, a new candidate, and a counted verdict carries over to it only when the PR's non-docs patch is unchanged. Run this block in a checkout that holds all four commits, with `VERDICT_BASE` and `VERDICT_SHA` from the verdict's record, `MAIN_SHA` the `main` commit merged in and `CANDIDATE_SHA` the new head:

   ```bash
   (
     fail() { echo "verdict reuse: $*; the new head needs its own review" >&2; exit 1; }
     top=$(git rev-parse --show-toplevel) || fail "this is no Git checkout"
     cd "$top" || fail "the root of the checkout could not be entered"
     for commit in "${VERDICT_BASE:-}" "${VERDICT_SHA:-}" "${MAIN_SHA:-}" "${CANDIDATE_SHA:-}"; do
       git cat-file -e "$commit^{commit}" 2>/dev/null || fail "'$commit' is not a commit here"
     done
     # Two dots from the recorded main: the reviewed patch is the diff the reviewer saw. Git's own
     # diff, from the root, without an external driver or a text conversion; -W adds the whole
     # function as context, so an edit moved to another function changes that fingerprint.
     old=$(git diff --no-ext-diff --no-textconv -U0 "$VERDICT_BASE" "$VERDICT_SHA" -- . ':!docs' ':!*README*') ||
       fail "the reviewed diff could not be made"
     new=$(git diff --no-ext-diff --no-textconv -U0 "$MAIN_SHA" "$CANDIDATE_SHA" -- . ':!docs' ':!*README*') ||
       fail "the new diff could not be made"
     old_w=$(git diff --no-ext-diff --no-textconv -U0 -W "$VERDICT_BASE" "$VERDICT_SHA" -- . ':!docs' ':!*README*') ||
       fail "the reviewed diff could not be made"
     new_w=$(git diff --no-ext-diff --no-textconv -U0 -W "$MAIN_SHA" "$CANDIDATE_SHA" -- . ':!docs' ':!*README*') ||
       fail "the new diff could not be made"
     old_id=$(printf '%s\n' "$old" | git patch-id --verbatim) || fail "the reviewed patch has no ID"
     new_id=$(printf '%s\n' "$new" | git patch-id --verbatim) || fail "the new patch has no ID"
     old_w_id=$(printf '%s\n' "$old_w" | git patch-id --verbatim) || fail "the reviewed patch has no ID"
     new_w_id=$(printf '%s\n' "$new_w" | git patch-id --verbatim) || fail "the new patch has no ID"
     # A diff that git patch-id cannot read (forced colour) gives no ID at all.
     { [ -z "$old" ] || [ -n "$old_id" ]; } && { [ -z "$new" ] || [ -n "$new_id" ]; } &&
       { [ -z "$old_w" ] || [ -n "$old_w_id" ]; } && { [ -z "$new_w" ] || [ -n "$new_w_id" ]; } ||
       fail "a diff gives no patch ID"
     { [ "${old_id%% *}" = "${new_id%% *}" ] && [ "${old_w_id%% *}" = "${new_w_id%% *}" ]; } ||
       fail "the non-docs patch changed"
     echo "verdict reuse: the non-docs patch is unchanged"
   )
   ```

   Exit 0 means that two fingerprints are equal for the reviewed diff, from `VERDICT_BASE` to `VERDICT_SHA` with two dots (the diff the reviewer saw), and for the new diff, from `MAIN_SHA` to `CANDIDATE_SHA`, with `docs/` and every README left out (AGENTS.md, CLAUDE.md, `.claude/`, code, tests and YAML stay in). The first is the `git patch-id --verbatim` of the diff without context lines (`-U0`), so a neighbour's change cannot alter it and line numbers do not count; the second is that of the diff with the whole function as context (`-W`), so an edit moved to another function changes it. The block compares from the root of the checkout, wherever it runs, with Git's own diff (`--no-ext-diff --no-textconv`: no external driver, no text conversion). `--verbatim` (Git 2.39 or later) keeps the whitespace that `--stable` would strip, because indentation changes behaviour in Python and YAML: a merge that only re-indents a line of the PR changes the ID. A Git that rejects the option makes the block refuse. A changed binary file changes the ID (git 2.53.0). The function context makes reuse refuse more often: without a diff attribute (this repository sets none), Git takes a line that starts at the left margin with a letter, `_` or `$` as the start of a function, so the context is a whole top-level function or class in Python and the whole `jobs:` block of `.github/workflows/ci.yml`, and a change by `main` anywhere in it needs a new review. Two empty diffs (a docs-only change) count as equal; a diff that is not empty but gives no ID (Git configured to force colour) makes the block refuse, so run it with colour off. Only the independent verdict carries over: steps 2 and 3 run on the new head (the guard needs its `SELF_REVIEWED_SHA`), CI passes on it (step 5), and the determinism-boundary check and any required security review cover its diff as it will land (the AGENTS.md reuse rule). Read the docs side of the merge in full, then record `VERDICT_SHA=$CANDIDATE_SHA` with `VERDICT=pass` and `VERDICT_BASE=$MAIN_SHA` as a verdict reused from the reviewed head under the AGENTS.md reuse rule, naming both heads in the report; a later update compares against that base. Any other exit: the new head needs its own counted review. `tools/skills/test_ship_it_guard.py` runs this block, read from this file, under bash, zsh and sh on small repositories built with the real Git.
7. **Act on findings together.** Before editing, assess every new finding against the outcome from step 1: for each, the supported scenario it affects, the observable consequence and the evidence (a test, a reproduction, the source). Fix the genuine blockers in one batch, test-first where behaviour changes; the fix is a new candidate (step 2). A fix that would widen the supported use case or harden beyond it is a scope decision: name it and get Erhan's decision before implementing it. The disposition of a finding is his. No mandatory gate is dropped to close a finding. **Closing rule:** one counted run on the final candidate, one fix batch, then one counted run on the new candidate with a brief scoped to the delta and the gates it affects (`.claude/agents/codex-reviewer.md`, item 2). What that run still finds goes to Erhan, who dispositions each finding by the supported scenario it affects and its observable consequence; a further fix round runs only on his decision. A P1 or a determinism violation is never dispositioned away: it blocks until fixed, and its fix is a new candidate that needs its own counted review.
8. **Merge, only when Erhan asked for it**, and only through the guard below. Re-check, immediately before, the merge conditions of the AGENTS.md Git convention that the guard does not read: a clean tree, no freeze-line path, every finding resolved or dispositioned by Erhan, and no merge hold (below) on the PR. Do not retarget a PR under release: from its push (step 4) to its merge, its base stays `main`. GitHub enforces part of the rest: `main` requires the nine `ci.yml` jobs as status checks in strict mode (the branch up to date with `main`), for administrators too, with no force push and no deletion (read back on 2026-11-29). Strict required checks bind to the head SHA, so they say nothing about a retarget that keeps the head; the guard's reads of the timeline and of the PR narrow that gap, and the paragraph after the guard says what is left.

   **Ready step.** A draft PR is marked ready only with this block, run as one Bash command with `PR_NUMBER` and `CANDIDATE_SHA` assigned, and only right after re-reading the hold record (the merge hold below): the block reads the PR, not the hold, and it is never run for a held PR. A hold raised after that re-read, or not yet recorded, is not seen by the block; the merge hold below lists what is left. It marks the PR ready only when it is a draft whose head is the candidate and whose base is `main`, and leaves a PR that is already ready as it is.

   ```bash
   (
     fail() { echo "ready step: $*; not marked ready" >&2; exit 1; }
     repo=erhanuenlue/tarifhub
     sha=${CANDIDATE_SHA:-}
     case $sha in ''|*[!0123456789abcdef]*) fail "CANDIDATE_SHA is not a full commit SHA" ;; esac
     [ ${#sha} -eq 40 ] || fail "CANDIDATE_SHA is not a full commit SHA"
     case ${PR_NUMBER:-} in ''|*[!0-9]*) fail "PR_NUMBER is not a pull request number" ;; esac
     pr=$(gh pr view "$PR_NUMBER" --repo "$repo" --json headRefOid,headRefName,baseRefName,isDraft \
       --jq '"\(.headRefOid) \(.headRefName) \(.baseRefName) \(.isDraft)"') || fail "PR $PR_NUMBER could not be read"
     case $pr in
       "$sha "*" main false") echo "ready step: PR $PR_NUMBER is ready already" ;;
       "$sha "*" main true") gh pr ready "$PR_NUMBER" --repo "$repo" || fail "PR $PR_NUMBER could not be marked ready" ;;
       *) fail "PR $PR_NUMBER has head, branch, base and draft state '${pr:-unknown}', not '$sha <branch> main'" ;;
     esac
   )
   ```

   **Guard.** Then run the guard as one Bash command: assign `PR_NUMBER`, `CANDIDATE_SHA`, `SELF_REVIEWED_SHA`, `INDEPENDENT_REVIEW`, `VERDICT_SHA`, `VERDICT` and `SKIP_SHA` from the records of steps 2 to 6 (an empty value for a record that does not exist). Optionally assign `MERGE_SUBJECT`, the squash commit's subject, and `MERGE_BODY_FILE`, a file holding its body: the guard then adds `--subject` and `--body-file` to its one merge call, and before any call it refuses a body file that is not a readable file or whose name starts with `-`. Unset or empty, the call is as before and GitHub writes the default squash text (here the commit or PR title and the PR's commit messages, read back on 2026-11-30). Before the guard, check the squash text that will land for the skip-ci token and for private paths: the subject and the file when set, and for each half left unset GitHub's default. That pre-check is yours; the guard passes the text on unread. Then follow with this block unchanged:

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
       skipped) [ -z "${VERDICT_SHA:-}${VERDICT:-}" ] || fail "a review recorded as skipped has a verdict"
                [ "${SKIP_SHA:-}" = "$sha" ] || fail "the review skip is not recorded for $sha" ;;
       *) fail "INDEPENDENT_REVIEW is not required, ran or skipped" ;;
     esac
     case ${MERGE_BODY_FILE:-} in
       '') ;;
       -*) fail "MERGE_BODY_FILE starts with -, which gh reads as an option or as standard input" ;;
       *) { [ -f "$MERGE_BODY_FILE" ] && [ -r "$MERGE_BODY_FILE" ]; } || fail "MERGE_BODY_FILE is no readable file" ;;
     esac
     # The PR: the candidate as head, its head branch, base main, no draft (the ready step is before).
     view() {
       gh pr view "$PR_NUMBER" --repo "$repo" --json headRefOid,headRefName,baseRefName,isDraft \
         --jq '"\(.headRefOid) \(.headRefName) \(.baseRefName) \(.isDraft)"'
     }
     pr=$(view) || fail "PR $PR_NUMBER could not be read"
     branch=${pr#"$sha "}
     branch=${branch%" main false"}
     case $branch in ''|*[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/-]*) fail "PR $PR_NUMBER has head, branch, base and draft state '${pr:-unknown}', not '$sha <branch> main false'" ;; esac
     [ "$pr" = "$sha $branch main false" ] || fail "PR $PR_NUMBER has head, branch, base and draft state '$pr', not '$sha <branch> main false'"
     # Every PR of that branch, open or closed, is this one: a run of the branch was triggered by it.
     prs=$(gh pr list --repo "$repo" --head "$branch" --state all --json number --jq '.[].number') ||
       fail "the PRs of branch $branch could not be listed"
     [ "$prs" = "$PR_NUMBER" ] || fail "branch $branch has a PR other than $PR_NUMBER"
     # CI is the newest successful ci.yml run of this head on that branch, for this PR against main.
     runs=$(gh api "repos/$repo/actions/workflows/ci.yml/runs?head_sha=$sha&event=pull_request" --paginate \
       --jq '.workflow_runs[] | select(.status == "completed" and .conclusion == "success") | .created_at as $at | .check_suite_id as $suite | .head_branch as $head | .pull_requests[] | "\($at) \($suite) \($head) \(.number) \(.base.ref) \(.base.sha)"') ||
       fail "the CI runs of $sha could not be read"
     run=$(printf '%s\n' "$runs" | while read -r at suite head number ref base; do
             if [ "$head" = "$branch" ] && [ "$number" = "$PR_NUMBER" ] && [ "$ref" = main ]; then echo "$at $suite $base"; fi
           done | sort | tail -n 1)
     at=${run%% *}
     rest=${run#* }
     suite=${rest%% *}
     base=${rest#* }
     case $at in
       [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z) ;;
       *) fail "no successful ci.yml run of $sha on $branch for PR $PR_NUMBER against main" ;;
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
     # A retarget starts no CI run: every base change must be provably older than the run. One
     # "at <time>" line per change, so a change without a time stays a line, and counts as newer.
     timeline() {
       gh api "repos/$repo/issues/$PR_NUMBER/timeline" --paginate \
         --jq '.[] | select(.event == "base_ref_changed") | "at \(.created_at)"'
     }
     moves=$(timeline) || fail "the timeline of PR $PR_NUMBER could not be read"
     order=$(printf '%s\n' "$moves" | while read -r tag when; do
               [ -n "$tag$when" ] || continue  # the one empty line of a timeline without a change
               case $tag:$when in  # (pattern) form: bash 3.2 misreads a bare one inside $(...)
                 (at:[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z) ;;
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
     # Last, as close to the merge call as the shell allows: the candidate holds all of main, no
     # base change came in, and the PR reads as at first (head, branch, base main, no draft).
     current=$(gh api "repos/$repo/compare/main...$sha" --jq '"\(.status) \(.behind_by)"') ||
       fail "main and $sha could not be compared"
     case $current in
       "ahead 0"|"identical 0") ;;
       *) fail "$sha is not current with main ('${current:-unknown}')" ;;
     esac
     again=$(timeline) || fail "the timeline of PR $PR_NUMBER could not be read again"
     [ "$again" = "$moves" ] || fail "the base of PR $PR_NUMBER changed during the guard"
     final=$(view) || fail "PR $PR_NUMBER could not be read again"
     [ "$final" = "$pr" ] || fail "PR $PR_NUMBER changed during the guard ('${final:-unknown}')"
     gh pr merge "$PR_NUMBER" --repo "$repo" --squash --delete-branch --match-head-commit "$sha" \
       ${MERGE_SUBJECT:+--subject} ${MERGE_SUBJECT:+"$MERGE_SUBJECT"} \
       ${MERGE_BODY_FILE:+--body-file} ${MERGE_BODY_FILE:+"$MERGE_BODY_FILE"}
   )
   ```

   The guard makes one merge call, bound to the candidate by `--match-head-commit` and never with `--admin`, with the squash subject and body file when they are set, or none; it never marks a PR ready. In order, as late as each can be: the records (a full SHA, a self-review and a review decision for the candidate in a valid review state, a usable body file when one is named); the PR (head, head branch, base `main`, no draft); the head branch's PRs (this one alone, open or closed, so no other PR of the branch can have triggered the run); the CI run that tested the candidate for this PR against `main` (the newest successful `ci.yml` pull_request run of the head SHA on that branch whose `pull_requests` entry has this number and base `main`), whose base commit must be an ancestor of the candidate; the PR timeline, where every `base_ref_changed` event must be provably older than that run's `created_at`, a record without a valid time counting as newer (never `run_started_at` or `updated_at`: a re-run keeps `created_at` and tests no new base, and a run's `pull_requests[].base.sha` follows the PR's current base, so it cannot show a retarget; both measured by the lead on 2026-11-29); the nine jobs, each a completed success among the check runs of that run's check suite, with no other row failed; last, as close to the merge call as the shell allows, `main...candidate` must compare as `ahead 0` or `identical 0`, the timeline must be unchanged and the PR must read as it did at first. What is left: GitHub's merge call pins the head (`--match-head-commit`), not the base, so a retarget or a conversion to draft between that last read and the merge call is not seen; changing a PR's base needs write access, and this procedure forbids retargeting a PR under release. A missing or malformed value, a failed lookup, a failing tool or a check that cannot be made ends it before `gh pr merge`, and a head that moves after its check makes GitHub refuse the merge. A guard that refuses leaves the PR as the ready step left it, ready: when the release stops there, convert it back to draft (`gh pr ready <number> --repo erhanuenlue/tarifhub --undo`). `tools/skills/test_ship_it_guard.py` runs the ready step and the guard, read from this file, unchanged under bash, zsh and sh against a stubbed `gh` (CI job `structure-floor`): a change to either block goes with a change to that test. The job names in the block are the job ids of `.github/workflows/ci.yml`, and the test compares the two: a change to the CI jobs goes with a change to the block. The SHA check lists the hex digits instead of the range `0-9a-f`: in a UTF-8 locale, bash 3.2 (macOS `/bin/bash` and `/bin/sh`) takes `A` to `E` into that range as well, and only a run of the test on macOS shows the difference. A moved head stops the release: the new head is a new candidate (step 2). After the merge, confirm the squash commit on `main` (`git diff $CANDIDATE_SHA <squash_sha>` is empty), follow main CI to the end and, when `docs/` changed, the docs workflow and its Pages deployment.
9. **Report.** Files changed; the candidate SHA; checks run with their results; results reused and why they still apply; checks skipped and why; each review run with its model, effort, session, verdict and SHA; findings and what happened to each; remaining risks; git state (uncommitted, committed, pushed, PR open, merged).

**Merge hold for an escalated P1.** From the moment a P1 review finding whose detail must stay private is escalated (to the lead, who records it and gives it to Erhan for his decision):

- **Affected PRs.** Every PR that affects the finding, or could expose the same information, is held: open it as a draft, convert one that is already open at once (`gh pr ready <number> --repo erhanuenlue/tarifhub --undo`), confirm that auto-merge is off (`gh pr view <number> --repo erhanuenlue/tarifhub --json autoMergeRequest` shows `null`), and never mark it ready or merge it. Whoever raises the P1 converts the PRs it knows to be affected at once where it can (converting to draft is always allowed); otherwise Erhan, notified when it is raised, or the lead, when it records the hold, does. The ready step of step 8 is never run for a held PR, and the lead runs it only right after re-reading the hold record. Once a PR is ready, converting it to draft stops a release in flight: the guard refuses a draft at its first read of the PR and again right before its merge call. What is left: a PR that is still a draft gives no such signal, so a hold raised after the lead's re-read of the record, or raised but not yet recorded, is not seen by the ready step, which then marks the PR ready, and the guard can merge it; a conversion after the guard's last read is not seen; and a PR that nobody converts is not stopped by the guard, which sees a hold only as a draft. Only Erhan's explicit decision on that specific finding releases it; a notification, his silence, a general authorization to merge, a new revision or a narrower clean review does not.
- **Unclear PRs.** A PR whose independence is unclear is held as a precaution, or split: in draft (converted at once if already open) with auto-merge off. It leaves that hold once the lead has established, for its current diff, that it does not affect the finding and has written down why (privately when the reason would reveal the finding); it then merges under the normal conditions. Check again after every new commit. While a hold is pending, every PR, including one that was never a draft, has this written reason before it is marked ready or merged.
- **Publication.** A draft is public. Before every push, PR creation or update, check whether the change, read together with what is already public, could expose the finding; if it could, keep it local or split out a part that cannot. The same check applies to everything a reviewer receives (brief, diff and any copied files): what cannot be shared is not shared, and a review that cannot see the exact change counts as not run. Both checks stay in force after Erhan's decision for as long as the private record keeps the finding's disclosure restriction (AGENTS.md, disclosure check for a private P1).
- **One lead, one record.** The hold carries across sessions and handoffs until Erhan decides. The single lead is the publication authority, and the hold's one authoritative record is the lead's git-ignored memory index in the primary checkout (`.claude/agent-memory/lead-engineer/MEMORY.md`). Whoever finds a P1 whose detail must stay private (a reviewer, a worker, another session) escalates it privately to the lead and, when raising it, notifies Erhan privately of the same escalation, so that he holds every escalation from the start; when no lead session can be reached, the escalation goes to Erhan alone. The escalation is pending from the moment it is raised and counts as delivered only when the lead acknowledges it; until then the sender treats the hold as pending and shares nothing the finding affects. The lead records the hold before the affected work goes on, acknowledges the escalation only once it is recorded, and gives Erhan the decision. A P1 binds from its escalation, not from its recording: until the record holds it, every session, the lead included, acts as a session without the record for it. On a lead handoff, or while two lead sessions overlap, the incoming lead reconciles outstanding escalations (including any review the outgoing lead started whose result it has not handled) with Erhan and with the outgoing lead; when the outgoing lead cannot be reached, it reconciles with Erhan alone and records that the outgoing lead was unreachable. Until then it acts as a session without the record, so affected publication resumes only once any escalation found is recorded: a timestamp on the record does not show that an escalation was received. A session that cannot read that file (another harness, another checkout or clone, a session that is not the lead) cannot know whether a hold is pending: before any public write to the repository or its issues (push, PR creation or edit, comment, marking ready, merge), it asks Erhan, and goes on only when he confirms that no pending hold covers that exact content. Converting a PR to draft or turning auto-merge off is always allowed, since it only restricts. Release ends the merge hold, not the privacy of the finding: the private record keeps the decision, its date and the finding's disclosure restriction. After release, content that passes the publication check, a remediation of the finding included, may be published, and content that could reveal the finding's private detail, on its own or by inference together with what is already public, stays withheld; a session without the record also asks, before a reviewer handoff as well as a public write, whether the content could reveal a released finding's private detail.
- **Privacy.** The finding's private detail (the case, the relationship and how to derive it) stays out of public issues, commits, PRs and reviewer prompts, before and after his decision; public text names a hold or its outcome only in neutral words. Independent reviews run from a fresh clone of the public repository, which holds no git-ignored file, or, for a document review, from a scratch folder that holds only cleared copies (`.claude/agents/codex-reviewer.md`, items 2 and 3). The brief tells the reviewer to read nothing outside it; Codex's read-only sandbox blocks writes, not reads elsewhere on the host, so that limit rests on the instruction (no isolation at the operating-system level is built).
- **Enforcement** of a hold is this procedure, `.claude/agents/lead-engineer.md` and the merge conditions in AGENTS.md, not GitHub. The settings read back on 2026-11-30 (on `main`, the nine `ci.yml` jobs required in strict mode, for administrators too, no force push, no deletion and no required review; the repository's auto-merge setting off) know nothing of a hold, and the guard of step 8 sees a hold only as a draft. GitHub refuses to merge a draft, but anyone with write access can mark it ready.

If a step fails and one fix attempt does not resolve it, stop and report instead of looping.
