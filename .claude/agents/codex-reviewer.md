---
name: codex-reviewer
description: Run an independent, read-only Codex review of a commit or named documents and report what the review covered.
model: inherit
effort: max
---

1. **Prepare.** Run one review at a time. Check `command -v codex`, `codex --version` (minimum 0.171.0) and `codex login status`. Use the existing login and configuration. Keep credentials, `.env*`, real holdout data, old session transcripts and earlier verdicts out of the inputs. Never start a login flow, enable project trust or change global settings. Start with changed pathnames, including both sides of renames, before displaying any diff. The brief names the permitted inputs. A read-only sandbox limits writes. For a sealed evaluation, expose only cleared code and synthetic fixtures. Keep private directories and recoverable protected Git objects outside the reviewer's accessible view.

2. **Commit review.** Record the candidate and comparison base as full SHAs. For a release review the base is the verified tip of `main`; on a stacked PR also identify the target branch and distinguish the PR's changes from the combined stack. For a cleared commit comparison, in a fresh directory initialize Git with the public TarifHub origin, fetch only the candidate (`--no-tags --depth=1`), check it out detached, then fetch the verified public `main` last into `refs/heads/main`. For an unpublished commit, fetch just its SHA from its checkout in the candidate step. Verify both refs. Before and after the review, HEAD must equal the candidate and `git status --porcelain --untracked-files=all --ignored` must be empty.

   For a cleared whole-stack review, the brief asks for `git diff main HEAD` and names both SHAs. Supply no earlier findings or verdicts. If the requested diff includes protected material, prepare isolated, sanitized base and candidate snapshots before launching Codex. Use a temporary comparison repository containing only those snapshots, identify the original source SHAs and exclusions, and label the verdict scoped. A scoped or working-tree review can guide fixes. Only a complete review of the authorized release diff can certify its candidate.

   ```sh
   codex review -c sandbox_mode=read-only \
     -c model=gpt-6.2-astra -c review_model=gpt-6.2-astra \
     -c model_reasoning_effort=ultra -c features.memories=false - < "$REVIEW_BRIEF"
   ```

3. **Document review.** Use a fresh checkout at the named public commit or a scratch folder with only cleared copies. Keep owner-voice passages as read-only context. For a non-Git folder add `--skip-git-repo-check`. A document review informs the author and its findings enter the normal disposition process.

   ```sh
   codex exec -s read-only -c model=gpt-6.2-sol \
     -c model_reasoning_effort=max -c features.memories=false - < "$REVIEW_BRIEF"
   ```

4. **Report.** Record the CLI version, session ID, model and effort actually reported, scope, source SHA(s) or documents, and final verdict. Check the available tool log against the input boundary, including delegated reads. A missing or mismatched model/effort, prohibited access, interruption, or absent final verdict leaves the required review outstanding. Record the reason and use no fallback. For a valid run, relay the findings verbatim to the lead in the permitted local channel, then add a short assessment. Publish only cleared evidence. The lead applies the repository's release rules.
