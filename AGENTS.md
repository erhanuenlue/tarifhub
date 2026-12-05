# TarifHub project instructions

TarifHub serves Swiss ambulatory tariffs. Its inherited platform runs from pre-freeze ingestion (L0) through deterministic serving and MCP (L1), TarifIQ rules (L2) and client apps (L3). The current CAS AI Engineering project adds the Change Analyst, including edition comparison, commentary retrieval, evidence-backed explanations and their evaluation.

For course work, read `docs/agents/cas-ai-engineering.md` for requirements and the contribution boundary. Use the current milestone and its evidence for delivery status. The earlier CAS AI-Assisted Software Engineering capstone was submitted on 3 July 2026 at `530f850`. Its `docs/cas/` anchors, `docs/criterion-map.md`, `vault/` and `tools/cas_check.py` are historical grading evidence. Preserve pre-submission history and past journal entries. Other pre-submission files may evolve under today's rules. In reports, distinguish inherited capabilities, maintenance, current AIE work and measured outcomes.

## Evaluation data and secrets

Treat real holdout content as sealed during development and review. Reproduce holdout defects with generated synthetic files, identities and manifests. Inspect the policy, code and explicitly allowed non-content metadata. Do not open, rank, send to a model or log real held-out texts, cases, labels or answers, including through helpers, imports or delegated tools. A real holdout evaluation or live provider call needs its own explicit authorization and scope. If a referenced file falls outside the allowed inputs, state the evidence gap and work from a synthetic fixture. These restrictions apply to public checkouts and apply before running any test or helper. If a customary check would open real holdout content, report it as blocked and identify the unaffected checks you ran. The `.env*` rules under Environment apply in every harness.

## The one inviolable rule

**No AI computes or mutates a billing value at serve time.** The pre-freeze AI mapping step may suggest schema-constrained non-billing fields. The search, explanation and Change Analyst paths may produce labelled evidence and narrative while official values come from deterministic records and source data. Frozen records have a SHA-256 `record_hash` over canonical fields (`versioning/freeze_record.py`). Changes insert a new version (`storage/tariff_repository.py`). The audit logger is INSERT-only by construction, without a database trigger.

Boundary tests (all run in CI's per-service suites; red = CI fails, ADR-010. Ingestion's determinism test and the serving twin additionally re-run in a named, log-visible CI step):
- `services/ingestion/tests/test_determinism_boundary.py` and `services/intelligence/tests/test_determinism_boundary.py`
- `services/serving/tests/test_serving_boundary.py` (the serving twin)
- siblings `test_value_path_boundary.py` and `test_review_boundary.py` (ingestion) extend the same guard

Every agent respects this freeze line. The Edit/Write hook at `.claude/hooks/guard_frozen.sh` implements part of it for Claude. Its binding in `.claude/settings.json` does not cover shell writes or other harnesses.
- `services/ingestion/**/versioning/` and `services/ingestion/**/audit/`
- applied (existing) `db/migrations/*.sql`: the hook blocks Edit/Write on any existing migration file; new migrations must be forward-only `NNN_<description>.sql` (the hook enforces the name)
- files named `test_determinism_boundary.py` or `test_serving_boundary.py` in any directory

Consequences:
- Before editing and before completion inspect committed, staged, unstaged and untracked paths. Compare the full stack to the current verified main reference, and for a stacked PR inspect its actual base separately. Use `git diff --no-renames --name-status <main-ref>...HEAD` and `git status --porcelain=v1 --no-renames --untracked-files=all`. Disabling rename detection exposes both the old and new path. For automated checks use NUL-delimited output. A correctly named new forward-only migration is allowed; an edit, removal or move of an existing migration crosses the freeze line.
- New boundary tests must NOT reuse the frozen basenames; name them `test_<service>_boundary.py` (e.g. `test_value_path_boundary.py`).
- If a protected path must change, tell Erhan why. He can edit it himself or explicitly lift the guard for the named change. Until then, treat it as blocked. Merge approval alone never lifts the guard.

## Layout

```
services/ingestion/      L0: adapters → parsers → map_raw → ai_map → validate → score → flag → freeze
                         (review is post-freeze: console approve/correct re-freezes a successor version)
services/serving/        L1 TarifCore: REST + FHIR R4, point-in-time + diff, pgvector search (read-only)
services/mcp/            L1 TarifMCP: search_tariffs, get_tariff, explain_record (read-only proxies)
services/intelligence/   L2 TarifIQ: combinability rules + TARMED-TARDOC crosswalk + rule validation
                         (deterministic, offline; AI suggestion seam stubbed)
apps/tarifguard/         L3 TarifGuard Console: master-detail + review form + labelled AI explain panel
                         + coding-check and Change Analyst pages, through scoped server-side BFF routes
apps/kassenflow/         L3 Next.js stub (out of scope, ADR-013): future-work scaffolding, not wired
apps/meldepilot/         L3 Next.js stub (out of scope, ADR-013): future-work scaffolding, not wired
db/                      schema.sql + migrations (Postgres 16 + pgvector). Schema change = edit schema.sql
                         + add a NEW forward-only migrations/NNN_*.sql (applied ones are frozen, never
                         edited) + update the inline _SQLITE_SCHEMA offline mirror in
                         services/ingestion/src/tarifhub_ingest/storage/db.py (the mirror lives there, not in db/)
deploy/                  docker-compose.yml (wired review-loop + batch stack) + docker-compose.e5.yml
                         (real-e5 vector recording) + helm/ (k3d, the CAS K8s proof); the root
                         docker-compose.yml is the light read-side dev stack
docs/                    arc42/ (13 chapters, MkDocs Material) + adr/ (current register and legacy/)
                         + method/ + evidence/ + historical criterion-map.md
tools/                   cas_check.py (CI ratchet) + switch_model.sh (main-model pin) + bench/search_latency.py
                         + search_eval/ (latency + quality harnesses: use these for any search
                         performance question before hand-rolling measurement) + commentary_rag/ (BAG
                         commentary retrieval, cited answers, Change Analyst API, intake and evaluation).
                         Historical: curate.sh, loop.sh, shipboard/, hooks/ (do not install legacy hooks)
notebooks/               executed course notebooks with the public inputs they read (z6-change-analyst: Z6)
vault/                   earlier-CAS evidence: daily/ journal, decision-matrix.md, fazit-notes.md (preserved)
aise-harness/, prompts/, knowledge/, docs/cockpit/, scripts/setup-claude-code.sh
                         earlier-CAS harness tour, session prompts, knowledge vault, cockpit spec and
                         tooling installer: historical, not instructions
```

## Stack

Python 3.12, FastAPI and Pydantic v2 implement the canonical `TariffRecord`. The stack includes PostgreSQL 16 with pgvector, multilingual-e5-large (1024 dimensions), Next.js App Router, Docker and Helm/k3d. The core services and separate Change Analyst have different AI boundaries (ADR-005, ADR-025, ADR-030, ADR-033). Check `.github/workflows/ci.yml` and `.github/workflows/docs.yml` for current build and deployment jobs. Serving exports OpenTelemetry traces and a search duration histogram when `OTEL_EXPORTER_OTLP_ENDPOINT` is set (ADR-011).

Use the current register in `docs/arc42/09-architecture-decisions.md`, with three-digit ADRs under `docs/adr/`. Earlier seat/model ADRs describe their period. Current Claude and reviewer settings live under `CLAUDE.md` and `.claude/`. Never cite a legacy ADR number as a current decision. Resolve historical numbering via `docs/adr/legacy/README.md`.

## Commands

Run each example independently from the repository root. Substitute the actual service directory for `<svc>`.

```bash
cd services/<svc> && uv sync --frozen --extra dev
                                         # Each service has its own lockfile and test environment.
cd services/<svc> && uv run --no-sync pytest -q
                                         # offline: SQLite mirror + stub embedder, no containers; --no-sync or
                                         # the implicit re-sync may drop the dev extra
cd services/<svc> && uvx ruff check .    # CI lints each service from its own directory.
uvx ruff check --config services/ingestion/pyproject.toml tools/commentary_rag
                                         # Pilot lint command, run from the repo root.
                                         # Limit --fix to touched paths. Never run 'ruff format .':
                                         # it would also touch frozen boundary tests. CI does not gate format.
mkdocs build -f docs/mkdocs.yml --strict # the CI docs gate (mkdocs<2 pinned); 'mkdocs serve' is preview only.
                                         # Use the CI-compatible install if mkdocs is missing:
                                         # Missing? uv tool install 'mkdocs<2' --with 'mkdocs-material>=9,<10' \
                                         #   --with 'mkdocs-enumerate-headings-plugin<1'
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai --extra dev --extra trace python -m pytest tools/commentary_rag -q
                                         # the commentary pilot's offline suite (ADR-025, CI job commentary-rag):
                                         # needs poppler's pdftotext; the separate venv keeps the ai (and trace)
                                         # extras out of the ingestion venv. It refuses to start without anthropic, pytest-socket
                                         # or pdftotext, and blocks Python sockets (Unix ones excepted) in each test
python3 tools/cas_check.py --ci          # Historical AISE structural regression against
                                         # tools/cas_baseline.json. Run for docs changes.
docker compose up -d db                  # dev Postgres+pgvector (named volume), not a test database: the PG
                                         # test legs stay SKIPPED until TARIFHUB_PG_TEST_URL names a disposable
                                         # one (see Environment). Like EVERY Compose command on either file it
                                         # needs TARIFHUB_PG_PASSWORD and TARIFHUB_MINIO_ROOT_PASSWORD set; the
                                         # deploy file reads deploy/.env unless you pass --env-file .env
cd apps/tarifguard && npm ci && npm run dev
                                         # Console on :3000. npm test = Vitest + Playwright smoke.
                                         # Playwright smoke. CI additionally gates npm run lint AND npm run build
                                         # (Playwright browsers: npx playwright install --with-deps chromium, once)
```

Command gotchas (each one has burned a session):
- Keep the service development environments dev-only. After recording with `--extra ai`, re-sync the affected service with `uv sync --frozen --extra dev`. Keep the commentary pilot in its separate `UV_PROJECT_ENVIRONMENT` (`ai`, `dev`, `trace`); CI uses a separate runner. No image installs the `ai` extra.
- Always supply both Compose passwords for the root and deploy stacks, including overlays and commands such as `ps`. Compose interpolates all services. For `deploy/docker-compose.yml` use `--env-file .env` from the repo root or exported env. Existing volumes retain the password used at initialization.
- Compose does not export variables to the invoking shell. Host-side commands constructing a Postgres URL require exported `TARIFHUB_PG_*`; check for missing values without printing credentials.
- Derive published test counts from fresh JUnit output (for example `--junitxml=out.xml`) and read the suite attributes. A green summary or an older report is insufficient evidence of coverage.

## Environment

Env-only config. Core set below; the full per-service inventory with defaults is each service's `src/*/config.py` (BaseSettings) and `services/ingestion/README.md`.

- `TARIFHUB_DB_URL` defaults to `sqlite:///./tarifhub_dev.db` relative to the host process. Root and deploy Compose construct their own Postgres URLs from the `TARIFHUB_PG_*` components; the batch uses SQLite unless the e5 overlay selects Postgres.
- Local stacks require `TARIFHUB_PG_PASSWORD` and `TARIFHUB_MINIO_ROOT_PASSWORD`. `TARIFHUB_PG_USER`, `TARIFHUB_PG_DB` and the MinIO user default to `tarifhub`. The unescaped Postgres user, password and database name accept only letters, digits and underscores. `openssl rand -hex 16` generates an acceptable password. MinIO requires a user of at least 3 characters and a password of at least 8. The published ports bind to loopback, with the network-isolation caveat for Docker versions older than 28 in arc42 §7.
- Root Compose only: `TARIFHUB_COMPOSE_SERVING_URL` and `TARIFHUB_COMPOSE_TARIFIQ_URL` override the container service addresses for the apps. The host's `SERVING_BASE_URL` does not override these.
- `TARIFHUB_REVIEW_THRESHOLD`: default 0.85; confidence below it, or any validation failure, stamps `requires_review` on the record. The record still freezes and is stored (review is post-freeze); a console approve/correct decision then re-freezes an immutable successor version.
- `TARIFHUB_EMBEDDINGS`: `stub|e5`, default stub (16-dim, fits only the SQLite mirror); `e5` needs the ai extra and is required for Postgres pgvector writes. Read by ingestion AND serving search via the shared embedder.
- `TARIFHUB_PG_TEST_URL`: unset = the Postgres parity/integration test legs skip silently; set it to enable them, only ever to a disposable database (CI's service container; locally the tmpfs stack of `deploy/docker-compose.verify.yml`, commands in its header). Never point it at a development stack's `tarifhub-db`: the legs create and drop scratch databases on that server, and `services/ingestion/tests/test_audit_pg_roundtrip.py` writes into the database the URL names.
- `ANTHROPIC_API_KEY`: unset = `ai_map` returns the deterministic `map_raw` result (`mappers/tariff_mapper.py`); the offline tests rely on this fallback.
- `OTEL_EXPORTER_OTLP_ENDPOINT`: opt-in serving telemetry; unset = true no-op.
- `SERVING_BASE_URL`: L1 base URL for the console BFF (REQUIRED there, `apps/tarifguard/lib/api.ts` throws without it), MCP and TarifIQ (default `http://localhost:8000` for those two). TarifIQ also accepts `TARIFIQ_SERVING_BASE_URL`, which takes precedence.
- `INGEST_BASE_URL`: console review proxy target (ingestion review API); unset = the console serves a bundled demo queue and review decisions are NOT persisted.
- `TARIFIQ_OFFLINE`: default true (bundled frozen tables, hermetic tests); truthy values are 1/true/yes/on. Set `0` plus a reachable `SERVING_BASE_URL` to read live frozen records.

No AI reads or writes a `.env*` file at any depth, including `.env.example`. Claude's settings deny these reads and writes. The rule applies to Git diffs, shell commands and every harness, too. If a change is needed, give Erhan the exact command. He may explicitly authorize staging and committing his completed edit. In an authorized live run let the existing loader supply the environment (for example `uv run --env-file ../../.env ...` from the service); check presence only.

## Conventions

- Ground claims about code in sources inspected for this task. Read authorized referenced material, respecting access and evaluation boundaries. Report a gap when evidence is unavailable.
- Fixing a defect: reproduce it, name the domain rule it breaks, check the repository and established solutions for code that already expresses that rule, then integrate the smallest fix that enforces it and automate its regression (a test that fails without the fix). Build a project-specific tool only when the same gap recurs.
- Git writes require Erhan's explicit authorization in this session for the relevant steps (commit, push, PR, mark ready, merge). A draft-only task ends in draft. Preserve a branch still used as the base of another open PR. New work uses a scoped branch and Conventional Commits. For release use `.claude/skills/ship-it/SKILL.md`: squash only the authorized candidate into `main` after current CI (including security), a clean tree and every required review. Open P1/P2 findings and determinism violations block merge. Resolve or have Erhan disposition other findings. Stacked PRs can be reviewed against their actual base; this release procedure lands only to `main`. Never force-push, rewrite history or change/recreate the public repo.
- Public docs, `vault/` and `LEARNINGS.md` cite squash commits on main. Check ancestry against current main. When attributing a SHA to a particular PR, also match the merged PR's `mergeCommit.oid`. An ancestry check alone cannot establish that association.
- GitHub skips Actions when `[skip ci]`/`[ci skip]` appears ANYWHERE in the head commit message (title or body): never quote the bracketed token in a commit you push, and never end a push sequence on such a commit. `ci.yml` has no `workflow_dispatch`.
- Quality before cost: keep the owner-selected model, reasoning effort and required independent reviews; no automatic downgrade or fallback. Claude configuration belongs in `CLAUDE.md` and `.claude/`, including the independent Codex profile in `.claude/agents/codex-reviewer.md`. Sonnet and Haiku are excluded. Non-Claude agents must not modify `.claude/settings.json` or `.claude/agents/*`. Use the approved harness profile and report anything you could not run.
- The canonical model's field set is **locked, additive-only** (ADR-003). A breaking change needs a new ADR before code. Any NEW content field must also enter `HASHED_FIELDS` in `versioning/freeze_record.py`, which is below the freeze line: a canonical-field addition is therefore ALWAYS a frozen-path change. Flag it to Erhan at plan time; never ship a content field absent from the hash tuple (records differing only in that field would collide as unchanged content).
- German is the canonical designation language; FR/IT optional (enforced in `models/tariff_model.py`: `de` required, `fr`/`it` Optional).
- **Documentation style (owner law, 13 Jun): no em-dashes in any documentation or report text.** Use commas, colons, periods or parentheses; rewrite the sentence rather than substituting a hyphen.
- Any new non-chapter page added to `nav` in `docs/mkdocs.yml` MUST also be added to the enumerate-headings `exclude` list in the same change, or it silently shifts every arc42 chapter number. Verify with the `--strict` build.
- Console scope: ADR-013 covers the inherited surfaces including coding-check. ADR-030 extends it with the Change Analyst and its bounded BFF API. For edition import and commentary reading, apply the accepted decisions in the amendment to ADR-035; ADR-035 as a whole remains Proposed at this revision. Check the relevant ADRs when changing the API or demo. Keep AI-generated material visibly distinct from frozen tariff values. The inherited console constraints on patient data, auth and benchmarking still apply.
- **No Java, no JVM, anywhere: owner's decision, final.** The stack is Python + TypeScript (console) only. Never propose Quarkus/Java components for any reason.
- A merged change that decides something architectural → 5-line ADR in `docs/adr/` (register numbering, never legacy).
- Skill conventions: `docs/agents/issue-tracker.md` (issue tracker and labels) and `docs/agents/domain.md` (vocabulary and ADRs) are authoritative for the skills in `.claude/skills/`; read the relevant one before running a skill.

## Definition of done (all agents, any harness)

Run the checks that apply before calling any work finished; report each result honestly (failing test = say so with output; skipped step = say so and why):

1. For touched services run their offline pytest suites. For `tools/commentary_rag/` run the pilot suite from Commands, verify all test files were collected with zero skips, and run its Ruff command. For `.claude/skills/ship-it/` or `tools/skills/` run `python3 -m unittest discover -s tools/skills -p 'test_*.py'`.
2. `uvx ruff check .` inside each touched service dir, clean (never `ruff format .`, see Commands).
3. If `docs/` changed: `mkdocs build -f docs/mkdocs.yml --strict` green AND `python3 tools/cas_check.py --ci` green (ratchet). If `apps/tarifguard/` changed: `npm run lint && npm run build && npm test` (all three are CI gates).
4. Check the full change set against the freeze line as described above. Report any explicitly approved exception against the exact paths.
5. List changed paths first. Review the full authorized diff. When data-access limits exclude content, state the exclusions and keep whole-diff approval outstanding. Any `services/` diff: check the determinism boundary (checklist in `.claude/agents/determinism-auditor.md`). A diff touching secrets, input parsing, the de-identification seam or anything internet-facing: security review (focus list in `.claude/agents/security-reviewer.md`). An independent review by a second model family when it adds value (from Claude: Codex, read-only commands in `.claude/agents/codex-reviewer.md`). Claude does them inline by default and runs them as the agents in `.claude/agents/` only when Erhan has authorized delegation for the task (CLAUDE.md); other harnesses do them inline and say which they skipped.
6. Architecture and documentation impact: assess every change for its effect on the architecture and its documentation, update the affected arc42 chapters, their diagrams and the relevant ADRs in the same change, and state the documentation impact briefly in the PR description (what was updated, or why nothing needed to be).
7. Report: changed files, the checks actually run with their results, anything skipped and why.
8. Commit, push, PR and merge only on Erhan's explicit request; a merged architectural decision gets an ADR (both in Conventions).
9. When the request says `/ship-it`, use the repository skill `.claude/skills/ship-it/SKILL.md` from the active Git root. It governs candidate identity, review evidence, CI and the merge guard. Separate authorization applies to each release action.

Reusing results: a check result already obtained may stand in for a re-run only while its tested content, the relevant configuration, dependencies and environment, and its coverage all still apply; name each reused result and why it still applies. Re-run the affected checks after a relevant change, a failure or an unresolved concern. Reuse never waives a required check: CI must pass on the latest pushed revision before any merge, and the determinism-boundary check and any required security review must cover the diff as it will land. Postgres legs run only against a disposable database (`TARIFHUB_PG_TEST_URL` under Environment).
