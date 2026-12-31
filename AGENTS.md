# TarifHub

- Swiss ambulatory tariff data platform: sources are harmonised into frozen, versioned records and served deterministically.
- Current work: the CAS AI Engineering project, the Change Analyst with its evaluation.
- Inherited base: the platform submitted on 3 Jul 2026 (tip `530f850`). Its records are history, left as they are.

## Invariant

**No AI computes or mutates a billing value at serve time.** AI may run only (a) pre-freeze in `ai_map` (non-billing fields,
schema-constrained structured output) and (b) in explain/search seams that never alter values.

The freeze line is this list: paths no agent may edit, in any harness. `.claude/hooks/guard_frozen.sh` enforces it.

- `services/ingestion/**/versioning/` and `services/ingestion/**/audit/`
- applied (existing) `db/migrations/*.sql`: the hook blocks Edit/Write on any existing migration file; new migrations must be
  forward-only `NNN_<description>.sql` (the hook enforces the name)
- the basenames `tests/test_determinism_boundary.py` and `tests/test_serving_boundary.py` in ANY directory

The hook sees only Edit and Write calls: a Bash write or another harness passes it, and the ban still binds. Before you finish,
check `git diff --name-only main...HEAD` and `git status --porcelain` against the list. A change that needs a frozen path goes
to Erhan first; every new canonical content field does, through `HASHED_FIELDS` in `versioning/freeze_record.py`.

## Commands

```bash
cd services/<svc> && uv sync --frozen --extra dev   # once per service; plain `uv sync` drops pytest and ruff
cd services/<svc> && uv run --no-sync pytest -q     # offline suite: SQLite mirror, stub embedder, no containers
cd services/<svc> && uvx ruff check .               # the CI lint gate; fix with `--fix <touched paths>`
scripts/analyst python -m pytest tools/commentary_rag -n 4 --dist loadfile -q   # commentary tool: own venv, needs pdftotext
cd apps/tarifguard && npm ci && npm run lint && npm run build && npm test   # console: all three are CI gates
mkdocs build -f docs/mkdocs.yml --strict && python3 tools/cas_check.py --ci # when docs/ changed (cas_check.py: on GitHub only)
```

## Hard rules

- Never read or write a `.env*` file: variable names are in `docs/agents/environment.md`, and Erhan runs any `.env*` change. Tracked `.env.example` files are public templates present in every clone.
- Never open, print or summarise holdout content, the 2027 test material or anything under `tools/commentary_rag/local/`; the 2027 test material (its pinned documents and the count's local per-family detail) is read only by the count script, the drafting session of a curated set, the author's review of that set, and the protected build and run for a frozen primary set that declares curated families.
- No private-gold details (case identities, record relationships, passage or family level facts) in any public text or reviewer brief.
- Never format the whole repository: lint and fix only the paths you touched (`ruff format .` would rewrite frozen tests).
- Every paid model call needs Erhan's budget decision first.
- Report to Erhan in German with Swiss spelling (ss, no ß); code, commits, PR and issue text stay English. Documentation and report text carries no em-dash: use a comma, a colon, a period or parentheses.

`.claude/settings.json` (on GitHub only) denies `Read` and `Edit` (so also Write and NotebookEdit) on `.env*` and `tools/commentary_rag/local/**`. It also denies force, delete and `main` pushes, `gh pr merge --admin` and any `gh api` call on branch protection or rulesets,
and asks Erhan only before `gh pr close` and `reopen`. A shell command can still reach those paths: the rules bind in every tool and harness.

## Workflow

One ticket, one branch cut from `main`, one small draft PR against `main`. Plan first, then test-first where behaviour changes, then verify, then open the PR, then land it (Landing).
When nothing needs Erhan, keep going; do not stop to ask. A question that needs many ADR or evidence files goes to a subagent that returns only the conclusion.
If Erhan corrects the same point twice, stop, name the one AGENTS.md line that would have prevented it, and suggest `/clear` with a sharper prompt.

## Review

- Routine tickets: tests or a visual check. No independent review.
- Changes to tariff values, source admission, holdout isolation, evaluation logic or CI security: one read-only Codex review of the ticket diff against the ticket's acceptance criteria.
- The reviewer reports only defects that break an acceptance criterion or an invariant (AI on the value path, holdout content exposed, a secret in the repo).
  It skips style, hardening and inputs the pinned project data cannot produce.
- A finding is a blocker only with a reproduction on the pinned data or a failing test. Erhan decides severity, not the reviewer.
- One correction round, then one recheck of the correction only. Test and check code written for the ticket is not reviewed again.
- Whatever remains goes to Erhan as one list in the PR body and the closing report. He sorts each item: blocker, issue
  for later, or documented limit. Only a P1 with a reproduction keeps the PR from landing. No further round.

## Landing

A session lands only the PR of its own branch, from its own worktree, with these commands as written, bare, one per call: `gh pr ready`,
`gh pr update-branch`, `gh pr checks --watch --required`, `gh pr merge --squash --delete-branch`. Land only when every required check
passed on the last push, no P1 with a reproduction is open (Review) and the diff changes no tariff value, holdout or 2027 material
without Erhan's yes for this ticket. Paid runs, FFHS submissions and source approvals stay Erhan's: leave the PR a draft and report.
Merge only once `gh pr checks --required` lists `console` and `commentary-rag` as passed; if one is missing, run the watch again.
If main moved and the merge is rejected, repeat `update-branch` and the check watch, at most three rounds, then stop and report.
Never pass a PR number, `--admin` or `--repo`; never merge, close or approve another PR; never touch branch protection.
A pull request that lands on its own rewrites `ABGRENZUNG.md` with the command named at its head as its last commit; of several that
run side by side, only the last one does.

## Definition of done

1. The ticket's acceptance evidence exists.
2. Tests for the touched service pass locally.
3. CI is green and the PR is landed (Landing), or stopped with the reason.
4. Docs change only when behaviour or architecture changed.
5. An ADR only when the decision is hard to reverse, surprising without context and a real trade-off.
6. A closing report: Blocked on me / Changed / Found / Evidence (command and result) / Not verified.
7. When a ticket exists, its last action is one issue comment: Done / Next / Blocked.

## Pointers

- `docs/adr/`: the decided architecture (register `NNN-slug.md`). Read the ADR before changing a design it decided.
- `docs/architecture/`: the architecture of the project work in twelve chapters; `12-glossary.md` is the vocabulary,
  read wherever a skill says `GLOSSARY.md`. `docs/arc42/` holds the chapters of the inherited base, unchanged; what
  they say about the project work is an older state that nobody keeps up.
- A change that adds a measured result or a rating updates in the same pull request its section in
  `docs/architecture/10-quality-and-evaluation.md` and the limit it touches in `11-risks-and-limits.md`, keeps the
  earlier result with its date, and runs `python3 tools/docs_navigation.py` and
  `uv run --python 3.12 --no-project --with-requirements tools/drawings/requirements.txt python tools/drawings/draw.py --check`;
  a picture is drawn from its evidence file, never by hand (`docs/agents/dev-tooling.md`, "Drawings of the AI steps").
- `docs/agents/*.md`: environment variables, development tools, the project frame, and the domain and tracker rules skills follow.
- Issue tracker: GitHub Issues in `erhanuenlue/tarifhub` through `gh`, as `docs/agents/issue-tracker.md` describes.
