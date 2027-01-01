# Commentary RAG pilot: run narratives moved from the README

These blocks were moved on 2026-12-12 from `tools/commentary_rag/README.md`, where they recorded runs, reviews and
results of the pilot by date. The text is as it was, under the README heading it stood under (the status paragraphs
at the top of the README had none, so they stand under a heading of this page; a note of this page precedes the old
start lines of the Change Analyst API, which no longer start it). Only link targets changed where this
location required it: a link into `docs/` now points there from here, and a target outside `docs/` (a file of
`tools/commentary_rag/`, such as `results/`, `phase4/` or `split/`) is written as code. Where the text says "above",
"below" or "this README", or names a README section (Generation, One question, Comparing the three conditions,
Phase 4), it means `tools/commentary_rag/README.md`, which keeps the commands and the current reference.

## Status paragraphs at the top of the README

**Status after the run (2026-11-15, 00:33 CET):** retrieval is measured (below); its
pre-generation rerun reproduced the saved run exactly. The first generation run
(`2026-11-15-generation`, 2026-11-15 00:21 to 00:33 CET) produced eight schema-valid answers on
first attempts for a calculated $1.93; every citation lies in its own context, D1 abstained on its
retrieval miss and U1/U2 abstained as expected
(`docs/evidence/2026-11-15-commentary-generation.md`). These were deterministic checks on
AI-drafted dev cases; semantic support, the rubric and the cases then awaited Erhan's review.

**Human review (completed 2026-11-15):** Erhan Ünlü reviewed the eight stored answers against the
passages and metadata the generator received, the rubric and both commentaries (one reviewer, not
blinded). He judged all 48 structured claims supported by what they cite, but 27 of them fully
relevant to their question (14 partly, 7 not); 14 of the 19 required rubric claims are covered and
the 5 missing ones are all D1's, so D1 stays an end-to-end failure although its abstention was
justified (overall partly appropriate); U1 and U2 abstained appropriately. Aggregates, method and limitations:
`results/2026-11-15-human-review-summary.json`; detailed ratings stay local. This describes one run
on eight dev cases with no held-out test, not an accuracy figure.

**Seeking missing evidence (UC2), offline increments (2026-11-15, 16 and 18):**
`evidence_search.py` is the commentary search of the evidence-seeking agent (ADR-026, proposed),
one read-only search whose bounds are code; `evidence_agent.py` is the agent's loop for one
question, with per-call spending protection; `run_question.py` is the one-question runner that
ranks a question afresh and hands it to the loop once. All three are tested offline, against a
mocked provider with temporary ledgers, and the deadline is cooperative, not a hard limit. Its
books: USD 100 is one aggregate limit for Phase 2 and Phase 3 together;
`results/generation-ledger.jsonl` stays byte-identical and
counts with all it committed (USD 1.930804, SHA-256
`e0d031ac4b648f5cd1e086c85ae55c3778254b1b70afcc5a9be461a8a4cf5caa`), and all later spending goes
to one active ledger beside it, `results/phase3-ledger.jsonl`. The
hash is pinned in the agent's code, not chosen by a caller. The comparison with fixed top-5 and
top-10 contexts is built and tested offline since 2026-11-21 and ran live once that day (below):
all three conditions use the agent's accounting path, and the Phase 2 runner must not be used
during Phase 3 to bypass it.

**First live run (2026-11-20, dev case D1, code of `main` at `df5d20d`):** one authorised
invocation of `run_question.py run` (evidence:
[`docs/evidence/2026-11-20-phase3-d1-agent-run.md`](../evidence/2026-11-20-phase3-d1-agent-run.md),
public record `results/2026-11-20-question-D1.json`). Two
calls, both priced from their usage within their reservations (USD 0.560552 calculated, nothing
left reserved, USD 2.491356 committed in all), one search, ten passages supplied, so the passage
cap left no second search; a structurally accepted `partial` answer that cites one of D1's two
previously missing passages (`2026-07-01/p6/s2.5/5`; `2026-07-01/p7/s2.5/1` was not retrieved,
its rank for the agent's query unknown). The live provider contract is verified only for what
that run exercised; no error, timeout or deadline path has run live. One development
observation, not an evaluation. No earlier record changed.

**Human review of the D1 run (confirmed 2026-11-21):** Erhan Ünlü rated the stored answer in a
local worksheet (one reviewer, not blinded). Claims: support 16 yes, 1 partly, 0 no; relevance 9
fully, 4 partly, 4 not. Rubric: 3 of 5 items covered, 1 partly, 1 not. Reported gaps: 5 accurate,
1 partly; 3 fully relevant, 1 partly, 2 not. `partial` judged appropriate; the agent's overall
behaviour partly appropriate. The answer covered both tariff changes and how they offset each
other, the effective date only partly, and missed the evaluation through 30 June 2028 and the
recalculation under transAL-2, whose passage the agent never received. Scoped to this one dev
case; details on the evidence page, ratings and notes local.

**Phase 3 comparison, offline increment (2026-11-21):** `run_comparison.py` runs each question
under three conditions through the agent's one accounting path: A (`fixed5`), the Phase 2 request
with the hybrid top 5; B (`fixed10`), the same request with the top 10; C (`agent`), the
evidence-seeking agent from the top 5. Each cell (case and condition) is its own identity in the
books, and one case ID names one question over one edition selection. Built and tested offline
(mocked provider, temporary ledgers), then run live once on 2026-11-21 (next paragraph). Its
evaluation set is six cases, E1 to E6, AI-drafted,
decided by Erhan and frozen on 2026-11-21 before any retrieval or generation on them (hashes in
`results/2026-11-21-phase3-E-freeze.json`; questions,
gold evidence and rubric kept local). Its offline plan for these cases is
`results/2026-11-21-comparison-plan.json`: 18 cells,
a worst case of USD 44.352 against USD 97.508644 of headroom (a bound) and about USD 6.29 estimated
(from development cases, not a bound). Details under "Comparing the three conditions" below.

**Phase 3 comparison, live run and blinded review (run 2026-11-21, ratings confirmed
2026-11-22):** one authorised invocation of `run_comparison.py run` on E1 to E6 with the code of
`main` at `861994b` (evidence:
[`docs/evidence/2026-11-21-phase3-E-comparison.md`](../evidence/2026-11-21-phase3-E-comparison.md),
public record `results/2026-11-21-phase3-E-comparison.json`,
review summary `results/2026-11-22-phase3-E-review-summary.json`).
18 of 18 cells answered; 24 calls, each reserved and settled from usage within its reservation,
USD 4.569196 calculated, USD 7.060552 committed in all, nothing outstanding. Erhan rated the 18
answers blinded (neutral IDs, conditions withheld); his ratings were fixed by hash
(`results/2026-11-22-phase3-E-review-lock.json`)
before the key was opened. Primary set E2 to E6 (E1 apart, D1 overlap): overall verdict `yes` on
3 of 5 cases for A, 4 of 5 for B and 5 of 5 for C; required claims covered 8, 10 (plus 1 partly)
and 11 of 11; gold evidence items in context 7, 11 and 13 of 13. C changed the verdict against B
on one case, E2, through the one passage its search added from outside the fixed top 10 that
carries required evidence; B and C reached the same overall verdict and required-claim coverage on
E3 to E6, and on E4 to E6 A already sufficed. Calculated cost on E2 to E6: A 1.288300, B 1.261744,
C 1.237324 USD; C made one more call per case and sent 2.1 times B's input; output tokens dominate
every cell's cost, and one run per cell establishes no repeatable cost difference.
On E1, C alone covered both required claims. One run per cell, six cases, one reviewer: an
observation on this set, not an accuracy figure.

**Phase 4, live repetition 1 and blinded review (run and ratings 2026-11-29):** one authorised
invocation of `run_comparison.py run --design phase4` on the 19 frozen cases with the code of
`main` at `09821ec`, 600 s per cell (public record
`results/2026-11-29-phase4-r1-comparison.json`,
books `results/phase4-ledger.jsonl`). 19 of 19 cases and 57 of 57
cells answered; 76 calls (B 19, C 30, D 27), each settled from usage within its reservation;
USD 11.77676 calculated of the USD 40 limit, nothing outstanding. Codex pre-rated the blinded
packet (neutral IDs, verbatim answers, the frozen parts and the cited passages; no key, no results
by condition), Erhan checked and confirmed every line, and the ratings were fixed by SHA-256 before
the key was opened. B, C and D each solved 18 of 19 cases; T3 is the only
assessable decision threshold that distinguished C from D. T1, T2, T3 and T5 are met, T4 and R1
are not assessable in this run, R2 is met: the primary outcome is not established, reported as
exploratory, and the frozen reference outcome keeps the fixed top 10 as the default for a
single-call answer. That is the study's recommendation; the one-question runner
(`run_question.py`, below) now follows it as its default condition, `fixed10`, while the Phase 2
pipeline (`run_generation.py`, Generation above) still sends the top 5, as ADR-025 specifies.
Erhan closed
Phase 4 for this case set on
2026-11-29: ADR-027 stays proposed, and no further runs or budget go to D. Aggregates only; the
rating tallies, the search-measure counts and the case-level results stay local. *Note of 1 January 2027: the three counts behind T3 are published as an exception ([chapter 10](../architecture/10-quality-and-evaluation.md#phase-4-extension)).* Details under
"Phase 4" below and in
[chapter 10 of the architecture documentation](../architecture/10-quality-and-evaluation.md#phase-4-extension).

## Change Analyst API (ADR-030): the brief in the browser

The start lines below predate the native start of #166: they set no `TARIFHUB_ANALYST_STORE_URL` and run no
provisioning step, so on a fresh clone the API would answer 503 "Speicher nicht eingerichtet". The current start is
in [`docs/agents/change-analyst.md`](../agents/change-analyst.md#start), section "Start".

```bash
# Native, from the repository root, with the database of the change brief (see above):
TARIFHUB_DB_URL="sqlite:///${TMPDIR:-/tmp}/tarifhub-al.db" HF_HUB_OFFLINE=1 \
  UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" \
  uv run --project services/ingestion --frozen --offline --extra ai --extra dev --extra trace \
  uvicorn analyst_api:app --app-dir tools/commentary_rag --host 127.0.0.1 --port 8090
# The console, pointed at it (any SERVING_BASE_URL; only the Change Analyst page uses this API):
cd apps/tarifguard && ANALYST_BASE_URL=http://127.0.0.1:8090 SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev
# open http://127.0.0.1:3000/change-analyst

# Standalone: provisions the public originals, the database and e5 into volumes, no home folder
# (the 2026 commentaries are admitted by their verified intake records since 2026-12-06: split/README.md):
# (one start command of the installation removed on 13 Dec 2026)   # http://127.0.0.1:3300/change-analyst

# The live browser test against a running console (real API, real originals):
cd apps/tarifguard && ANALYST_E2E_URL=http://127.0.0.1:3000 npx playwright test -c playwright.analyst.config.ts
```

## Comparing the three conditions (Phase 3)

**Proposed plan (2026-11-21, offline):**
`results/2026-11-21-comparison-plan.json`, made by `plan`
against the recorded books for the six cases E1 to E6 from their IDs and editions, before they were
frozen (their editions did not change; see the evaluation set below). Neither their questions nor
their gold evidence or rubric are committed, and no retrieval or generation has been run on them. 18 cells in the order E1 A, B, C, then E2
and so on; none is in the books, so every case pairs as `new`. The plan was made from the code of
this branch (its `planned.git_head`) and states the assumptions of its bounds: the 80,000-token
input cap, the 10 % margin at the dearest input rate (8 USD per million), the 32,000-token output
allowance at 20 USD per million, the 1.1 US multiplier and the prices of `pricing.json`.

| Figure | USD | Kind |
|---|---|---|
| Committed when planned (Phase 2 1.930804 + D1 0.560552) | 2.491356 | recorded |
| Headroom under the limit of 100 | 97.508644 | recorded |
| One call at the 80,000-token input cap | 1.4784 | bound |
| One case (A + B + C admissions) | 7.392 | bound |
| The matrix's worst case (6 cases) | 44.352 | bound: the admission check, not an expected cost |
| Headroom after the worst case | 53.156644 | bound |
| Estimate per cell: A, B, C | 0.24135, 0.24647, 0.560552 | ESTIMATE |
| Estimate for the matrix | about 6.29 | ESTIMATE |

The estimates are calculated costs of earlier usage settlements, not bounds or invoices: A from
Phase 2's eight fixed top-5 requests, C from the one D1 agent run, and B, never observed, as A plus
five passages' input (1,280 tokens at 4 USD per million). They come from development cases and say
nothing firm about E1 to E6.

**Evaluation set (frozen 2026-11-21):** six cases, AI-drafted by Claude from the text of the two
commentaries without any retrieval or generation on them, decided by Erhan on 2026-11-21 (questions,
required and optional elements, expected statuses and reporting rules; he also ruled on the one
source conflict the verifier raised), checked by a fresh verifier agent that did not draft them,
and frozen the same day, before this comparison. They are not called held-out or blind: the
drafter knew D1's retrieval ranks, and E1 reuses D1's evidence passage. Three local files, never
committed: the runner input (each case's ID, question and editions, the only file `run` reads), the
private gold evidence and the private rubric. The
freeze record (`results/2026-11-21-phase3-E-freeze.json`) holds their SHA-256 and each question's
SHA-256 as every reservation of its cells records it, so the books of a later run can be matched
to the frozen set. Scoring rules: required claims are scored and optional material never is; the
required-evidence denominator holds the supports of the required claims only, so Evidence Recall is
N/A for a case without them; check terms are aids, never a verdict; section anchors are
checked by a person, since coverage matches edition, page and quote. Reporting: E1 apart from E2 to
E6 (D1 overlap); for E4 and E5, single-edition January questions, B receives 10 of the January
commentary's 11 passages; E2's edition filter keeps January out of every condition, so E2 does not
test edition selection.

**Live run and blinded review (2026-11-21, ratings confirmed 2026-11-22):** the run matched the
plan's order and bounds; the estimate (about 6.29) was above the calculated USD 4.569196. Every C
cell searched once, after its first call, and that search filled the ten-passage budget, so no C
cell made a third call. The review packet showed each answer under a neutral ID with the frozen
rubric and the text of the passages it cites; how it was produced, counts, costs and timings
were withheld. Erhan's marks were transferred into a structured ratings file that reproduces his
completed packet line for line, the hashes were committed before the key was opened, and a local
script repeated every check (18 IDs once each, one answer per condition per case, under every ID
the status, claims with citations and named gaps of the cell the key names, each saved answer
hashing to the public record) before joining ratings and key. Results by case and condition, the
searches followed from passage to cited claim to covered rubric item, the cost reconciliation,
the limits and the recommendation are on the
[evidence page](../evidence/2026-11-21-phase3-E-comparison.md).

## Phase 4: the coverage decision (condition D), frozen, then run live once

**Dry run (2026-11-25, simulated):** the ordinary entry point with a scripted provider (no key, no
provider call), the real corpus and cached e5 model, the frozen runner input and a scratch copy of
the books: the 19-case matrix was refused before the model loaded; three batches of 8, 8 and 3
cases in the frozen order were admitted and ran 57 cells (88 simulated calls, each settled from its
simulated usage in the scratch books); the real books and `results/` stayed byte-identical; the
public records held no passage ID, and the scorer, merging the three batches, found all 19 cases
complete and no trace anomaly. Simulated
answers and costs measure nothing about the model; the scored measures depend on the private gold
and stay local.

**Rehearsal (2026-11-26, simulated) of Phase 4's books:** the same entry point and inputs with
disposable books: one repetition in one invocation (57 cells, 77 simulated calls, each sent and
booked once; the scorer found all 19 cases complete), a concurrent invocation refused by the lock
with nothing counted, sent, booked or written, an interruption while a call was on the wire resumed
under a new tag without sending any call again (the interrupted call kept open, its case
incomplete), a stop before the first case that no longer fit under expensive scripted usage, an
exact fit admitted and one micro-dollar short refused before the model loaded; the repository's
`results/` stayed byte-identical with no Phase 4 ledger
([evidence](../evidence/2026-11-26-phase4-repetition-books-offline.md)).

**Rehearsal (2026-11-27, simulated) of the approved fixes:** the same entry point, inputs and
disposable books on the fixed code: the scenarios above with the same results; an interruption while
a C call 2 was on the wire kept that cell as run with its open call unconfirmed, and the restart
completed the repetition without sending any call again; while a Phase 4 run loaded the model, a
Phase 3 and a second Phase 4 invocation under its tag were refused before loading anything, and
while a Phase 3 invocation loaded, a Phase 4 invocation under its tag was refused (the Phase 3
invocation, interrupted before its first cell, gave its claim back); a replay failure in C of one
case and in D of another each stopped the run with the cell recorded as run, its search kept, and
two restarts completed the repetition with no call sent twice ([evidence](../evidence/2026-11-26-phase4-repetition-books-offline.md#8-the-fixes-of-2026-11-27)).

**Live repetition 1 (2026-11-29), on Erhan's authorisation (cap USD 40):** before it ran, the code
was `main` at `09821ec` with a clean tree, every file and source-document hash of the freeze record
held (among them the runner input, the private cases, both rubrics, the condition contract and both
commentary PDFs; its code hashes describe the code at the freeze, `8aacf99`, not the run's
`09821ec`), the Phase 2 and 3 books matched the freeze, no
Phase 4 ledger or run folder existed, and the offline `plan` showed 57 cells and USD 40 of
headroom. From the repository root, with the key from the root `.env` through uv and the workspace
header off as in the earlier live runs (the machine was kept awake with `caffeinate`):

```bash
HF_HUB_OFFLINE=1 UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" \
  env ANTHROPIC_WORKSPACE_ID= uv run --project services/ingestion --frozen --offline \
  --extra ai --extra dev --env-file .env \
  python tools/commentary_rag/run_comparison.py run --design phase4 \
  --cases tools/commentary_rag/local/2026-11-25-phase4-freeze/runner/cases.json \
  --time-budget-s 600 --tag 2026-11-29-phase4-r1
```

One invocation ran all 57 cells in the frozen order, exit 0, in 65 min 18 s (the comparison
runner's recorded interval, `started_at` 12:25:46 to `finished_at` 13:31:04 UTC in the public record): every case admitted in
turn, 76 calls each counted, reserved, sent and settled from usage within its reservation, every
one returned by `claude-opus-5-5`; USD 11.77676 committed, nothing retained, released or open; no
cell aborted; every C and D cell made at most two calls and one search, and all 27 of D's coverage
checks passed. The scorer found the repetition complete with no trace anomaly. Both outputs are
committed (`676c7d3`), so the ledger in Git is the source to restore a lost working copy from. The
blinded review and its outcome are summarised at the top of this README and in
[chapter 10 of the architecture documentation](../architecture/10-quality-and-evaluation.md#phase-4-extension);
the review packet, the blinding key, the ratings and the case-level scoring stay local. No further
Phase 4 run is authorised.

Added on 27 December 2026: words naming the tooling of an installation removed on 13 December 2026 were replaced in 1 line of this page, and two links to the documentation of the inherited base became plain text. Nothing measured changed. Commit `49531197` holds the page before the edit.
