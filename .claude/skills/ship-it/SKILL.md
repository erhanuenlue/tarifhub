---
name: ship-it
description: Land a finished tarifhub change: confirm scope, run the applicable checks, review the change, handle PR and CI only when Erhan explicitly asks, report. Invoke when work is ready to land or a prompt ends with "then /ship-it"; `/ship-it source-only` only reports which SKILL.md was loaded.
allowed-tools: Bash, Read, Grep, Glob
---

This is TarifHub's release procedure, the repository file `.claude/skills/ship-it/SKILL.md`. The skill loader read it from `${CLAUDE_SKILL_DIR}/SKILL.md`, with the arguments `$ARGUMENTS` (empty for a release). Read directly instead of through the loader, both placeholders stay as written: that read is the direct-file fallback.

**Source check, read-only.** When the arguments are exactly `source-only`, reply with the loaded path, `${CLAUDE_SKILL_DIR}/SKILL.md`, and stop: no step below, no command, no file written.

**Before acting on release authority** (commit, push, PR, merge), confirm that the loaded path is `.claude/skills/ship-it/SKILL.md` under the current Git root (`git rev-parse --show-toplevel`). When it is another file, or the loader cannot establish the source, read that repository file directly, follow it, and say that the direct-file fallback was used. Never substitute a global, bundled or plugin shipping procedure (Claude Code's `/ship` among them).

Ship the current change. Commit, push, open a PR or merge only when Erhan has explicitly asked for that step in this session; without that request, stop after step 6 and leave the working tree as it is. The tools granted above cover reading and the shell; an edit, a delegation or a release step asks as usual.

1. **Confirm scope.** Name the outcome the change is meant to deliver, the evidence that would prove it and any open decision that could change its scope. List what it touches: `git status --porcelain` and `git diff --name-only main...HEAD`. Anything beyond the request, or an unclear request, is a question for Erhan before you go on.
2. **Run the applicable checks.** The AGENTS.md definition of done is the source: read it and run what applies to the touched paths. A result already obtained counts only under its reuse rule; name each reused result and why it still applies. Start containers only when the change alters runtime behaviour the offline suites cannot show, or when Erhan asks. Quote failures verbatim.
3. **Review the change.** Read the full diff. Confirm that neither listing from step 1 contains a freeze-line path. For a `services/` diff, work through the determinism-boundary checklist (`.claude/agents/determinism-auditor.md`); for secrets, input parsing, the de-identification seam or internet-facing code, the security focus list (`.claude/agents/security-reviewer.md`). Dispatch a reviewer agent only when Erhan has authorized delegation for this task (CLAUDE.md) and block on its result.
4. **Independent review, when it adds value or Erhan requires it.** Use the commands in `.claude/agents/codex-reviewer.md`, one run at a time, on the exact pushed head: read its SHA back from GitHub, clone the repository afresh into a new folder with no earlier review output beside it, check out that SHA with `main` at the PR's base, and run the native review there (`codex review --base main`), adding `-c features.memories=false` so that Codex's memory of earlier sessions stays out. Give no earlier verdict, transcript or brief. Record the model and effort the run reports, its session, its final verdict and the reviewed SHA. A run that reports another model, stops early, or read earlier session material does not count. Any change to the head means a new review of the new head.
5. **Act on findings together.** Before editing, assess every new finding against the outcome from step 1: for each, the supported scenario it affects, the observable consequence and the evidence (a test, a reproduction, the source). Fix the genuine blockers in one batch, test-first where behaviour changes. A fix that would widen the supported use case or harden beyond it is a scope decision: name it and get Erhan's decision before implementing it. The disposition of a finding is his. No mandatory gate is dropped to close a finding.
6. **PR and CI, only on explicit request.** Branch first if on `main` (`feat/…|fix/…`), make small Conventional Commits, open the PR with `gh pr create` (Matt's `pr` skill can help write the description; this skill owns the release), then `gh pr checks --watch`; the determinism-boundary step must show in the CI log.
7. **Merge, only when Erhan asked for it** and every merge condition in the AGENTS.md Git convention holds. Re-check each immediately before merging: clean tree, branch current with `main`, no freeze-line path, CI green on the head (security included), every finding resolved or dispositioned by Erhan, and the head unchanged since the review:

   ```bash
   head=$(gh pr view <number> --json headRefOid --jq .headRefOid)
   [ "$head" = "$reviewed_sha" ] || { echo "head moved to $head since the review of $reviewed_sha"; exit 1; }
   gh pr merge <number> --squash --delete-branch --match-head-commit "$reviewed_sha"
   ```

   A moved head stops the release: check and review the new head first. After the merge, confirm the squash commit on `main` (`git diff <reviewed_sha> <squash_sha>` is empty), follow main CI to the end and, when `docs/` changed, the docs workflow and its Pages deployment.
8. **Report.** Files changed; checks run with their results; results reused and why they still apply; checks skipped and why; each review run with its model, effort, verdict and SHA; findings and what happened to each; remaining risks; git state (uncommitted, committed, pushed, PR open, merged).

If a step fails and one fix attempt does not resolve it, stop and report instead of looping.
