# CAS AI Engineering: project frame

Read by any session that touches course deliverables, and the full account that `README.md` points graders to. It
records what belongs to the inherited base and what to this project, the pull requests and evidence of each step,
and the state of the delivery. State: `main` at `c292909` (12 December 2026), with the submission docs of issue #138.

## Inherited base and this project, one repository

| | Inherited base (commit `530f850`) | This project: CAS AI Engineering (DS-C-AI001, HS 2026/27) |
|---|---|---|
| Status | submitted 3 July 2026 | interim reports written; Phase 4 closed as exploratory (2026-11-29); Change Analyst on `main` (2026-12-07); Z4 run and reported (2026-12-11); submission 8 January 2027 |
| Reference point | baseline commit `530f8501a288f8e99cb7480ace326d42bef9a9c8` | squash and merge commits on `main` after the baseline |
| Requirement set | historical: its evidence index and structure check, in the repository at `530f850` | the course's Moodle pages (see Delivery requirements) |

**Inherited at the baseline** (present in `530f850`): AL import from one file (`bag_eal`), the EPL source
(`bag_epl`, ADR-015), pre-freeze `ai_map`, frozen hashed versioned records, REST and FHIR queries, point-in-time and
per-record version diff, the rule-based `/explain` (no LLM, ADR-017), pgvector semantic search with the
multilingual-e5 embedder, read-only MCP tools, the `tools/search_eval` harness, the console and TarifIQ; ADR-001 to
ADR-019. The presentation in `docs/presentation/` belongs to the base too.

## Contribution of this project

Pull requests and commits on `main`, taken from `git log --first-parent 530f850..c292909`. Dates are the merge dates.

| Step | What | ADR | PR, commit on `main` |
|---|---|---|---|
| Data | manifest-dated, multi-edition AL import | ADR-021 | #50 `6cc68da` (2026-10-29; its workflow, skills, ADR-022 and CI parts are maintenance) |
| Data | read-only comparison of two dated editions; selected workbook texts | ADR-023, ADR-024 | #51 `b87095f`, #52 `88cd681` |
| Phase 2, RAG | BAG commentary retrieval and cited answers, outside the services | ADR-025 (accepted) | #53 `79edcde` (2026-11-15) |
| Phase 3, agent | bounded evidence-seeking agent, spending protection, one-question runner, D1 live run | ADR-026 (proposed, evaluated) | #54 `e1f4ae9`, #55 `df5d20d`, #56 `e68d261` |
| Phase 3, evaluation | frozen E1 to E6 comparison and blinded review | ADR-026 | #57 `861994b`, #58 `05aba9b` (2026-11-22) |
| Operation | pytest-socket for the pilot, Phoenix tracing demo, layout probe | | #64 `ad736a6` |
| Phase 4, variant 2 | fine-tuning feasibility and the training-data inventories (2021 to 2025 commentaries) | | #63 `942dd37`, #66 `bd776b6`, #67 `1d6e782`, #68 `c2e7527` |
| Phase 4, variant 1 | the agent's coverage decision (condition D): frozen evaluation, books, one live repetition, exploratory closure, `fixed10` default | ADR-027 (proposed), ADR-028 | #72 `140ca86`, #73 `09821ec`, #77 `676c7d3`, #78 `e797e4a`, #80 `8711f87` |
| Diagnostic | opt-in LiteParse OCR diagnostic (local, CPU) | | #74 `edbc379` |
| UC1, change brief | a deterministic brief that joins the edition comparison with verified BAG sources, no model | ADR-029 (accepted) | #86, merge `0f7015c` (2026-12-07) |
| UC1, Change Analyst | read-only API, console page `/change-analyst`, standalone Compose installation, Z1 passage index, Z3 change extractor, local models, edition import with section reading, the Z6 notebook | ADR-032 to ADR-034 (proposed); ADR-030, ADR-031 and ADR-035 (accepted) | #87, merge `7364d75` (2026-12-07) |
| UC1, real installation | the 4700.00 journey with the two 2026 commentaries admitted | ADR-030 | #108, merge `8680a9d` (2026-12-07) |
| AI surfaces | the agent's withheld statements and its own search arguments on a labelled AI surface | ADR-030 | #110 `1c68eba`, #111 `f3dc22d` |
| Z4 and Z5, evaluation | evaluation lock, A/B/C run with four judges, protected run, rating criteria and the frozen primary set, curated 2027 test material, scores per family, caps and resumable stop, the report of the protected run | ADR-036 (proposed) | #112 `8ec8659`, #119 `c69cbd9`, #120 `6ff4aeb`, #121 `7bcd832`, #122 `5132d57`, #123 `8eee744`, #127 `c292909` (2026-12-12) |
| Submission | README with the AI declaration, base and project split, architecture drawings | | #113 `0832318`, #129 `5a7a112` |

Preparation and maintenance, not contribution: PR #49 (ADR-020, instruction files), the journal commits and `bb151ff`
(a pre-registered measurement design) before #50; the agent setup and skills (#59, #71, #76, #81, #85, #107, #109,
#130, #131), the Compose loopback fix (#82), the course frame (#84) and evidence corrections (#65, #70). Label the
inherited platform first in every deliverable, then the new capability and its measured result.

### What `530f850..c292909` added or changed

A static list, because `git diff 530f850..main` fails in a shallow clone and on the FFHS copy. Files per folder:
A added, M changed, D deleted.

| Folder | A | M | D | Content |
|---|---|---|---|---|
| `tools/commentary_rag/` | 189 | | | the whole Change Analyst outside the services: retrieval, agent, change brief, API, provisioning, edition import, passage index, extractor, Z4 and Z5 evaluation, their tests and public records |
| `notebooks/z6-change-analyst/` | 127 | | | the executed Z6 notebook, its runner and every input it reads |
| `docs/adr/` | 17 | 21 | | ADR-020 to ADR-036 and the register; status lines and cross-references of older ADRs |
| `docs/evidence/` | 21 | 1 | | one evidence page per step from 2026-11-14 to 2026-12-11 |
| `docs/img/` | 36 | 3 | | screenshots and rendered diagrams |
| `docs/diagrams/` | 10 | 2 | | architecture drawings of the Change Analyst |
| `docs/arc42/` | | 12 | | the architecture chapters brought to the Change Analyst |
| `docs/agents/` | 6 | | | agent documentation: environment, tools, this frame, domain and tracker rules |
| `docs/` (other) | 1 | 4 | | `method/`, `index.md`, `summary.md`, `mkdocs.yml` |
| `apps/tarifguard/` | 36 | 13 | | the page `/change-analyst`, its components, proxy and tests |
| `apps/kassenflow/`, `apps/meldepilot/` | 2 | 4 | | maintenance |
| `services/ingestion/` | 12 | 17 | | manifest import, edition comparison, workbook texts |
| `services/serving/`, `services/mcp/`, `services/intelligence/` | 4 | 8 | | maintenance and small extensions |
| `data/manifests/` | 6 | | | the dated BAG manifests with SHA-256 pins |
| `deploy/` | 4 | 3 | | the standalone Change Analyst (`docker-compose.analyst.yml`, `analyst/`), the verification stack |
| `.github/workflows/` | | 1 | | CI jobs for the pilot and the Change Analyst |
| `.claude/` | 38 | 6 | 17 | agent setup and skills (maintenance) |
| repository root, `scripts/`, `tools/` (other), `vault/` | 2 | 13 | | `README.md`, `AGENTS.md`, `CLAUDE.md` and helper scripts |

On 13 Dec 2026 the Dockerfiles, the Compose files and the Helm chart were removed from the repository (see the ADR-009 addendum); the rows above describe the state at c292909.

## Evidence

- Phase 2: [retrieval](../evidence/2026-11-14-commentary-retrieval.md) and
  [generation](../evidence/2026-11-15-commentary-generation.md), Erhan's review of the eight dev cases.
- Phase 3: [D1 live run](../evidence/2026-11-20-phase3-d1-agent-run.md) and the
  [E1 to E6 comparison](../evidence/2026-11-21-phase3-E-comparison.md): on E2 to E6 the overall verdict was `yes` for
  the agent on 5 of 5 cases, for fixed top 10 on 4 and for fixed top 5 on 3; E1 reported apart; one run per cell, one
  reviewer, partial blinding.
- Phase 4, variant 2: [fine-tuning feasibility](../evidence/2026-11-22-phase4-finetuning-feasibility.md) (no-go on
  the current corpus) and the [training-data inventory](../evidence/2026-11-23-phase4-training-data-inventory.md)
  with the [older commentaries](../evidence/2026-11-23-phase4-older-commentaries-inventory.md); not taken further.
- Phase 4, variant 1: the coverage decision (condition D, ADR-027), its evaluation frozen on 2026-11-25 before the
  code ([offline evidence](../evidence/2026-11-25-phase4-coverage-decision-offline.md),
  [books](../evidence/2026-11-26-phase4-repetition-books-offline.md)). One live repetition on 2026-11-29 (19 cases,
  USD 11.78): B, C and D each solved 18 of 19, the primary outcome is not established, closed as exploratory
  ([§10](../arc42/10-quality-requirements.md#commentary-rag-pilot-recorded-evaluation)).
- Change Analyst: [change brief](../evidence/2026-11-30-change-brief.md),
  [API and console](../evidence/2026-12-02-change-analyst.md),
  [edition import](../evidence/2026-12-03-change-analyst-import.md),
  [Z1 passage index](../evidence/2026-12-03-z1-passage-index.md),
  [Z3 change extractor](../evidence/2026-12-03-z3-change-extractor.md),
  [4700.00 on a real installation](../evidence/2026-12-06-change-analyst-4700-real.md).
- Z4 and Z5: [the protected run and the control](../evidence/2026-12-11-z4-primary-run.md). Only `gpt-6.2-astra`
  meets the thresholds of ADR-036 (kappa 0.69 against the human reference; no `ja` to 20 answers with a planted
  error). By its verdicts B 19, A 18, C 16 `ja` of 20: a description of this run, not a demonstrated difference.
  Limits: one rater, 20 answers, five families. USD 22.74.
- Z6: the executed [notebook](https://github.com/erhanuenlue/tarifhub/tree/main/notebooks/z6-change-analyst) on
  cost, tokens, latency and traces.
- Books: USD 7.06 of the USD 100 limit for Phases 2 and 3; Phase 4's own books (USD 40, ADR-028) hold USD 11.78;
  the Z4 run and its control USD 22.74.

## Phase 4 options

Per the course, Phase 4 is either variant 1, extend the agentic behaviour (justify, evaluate, assess), or variant 2,
fine-tune a model (justify, evaluate, assess); both end in a demo and a presentation. In the module forum the
lecturer confirmed that the two variants are alternatives (relayed by Erhan on 2026-11-22; the post itself is not
reproduced here). Variant 2 was assessed through data feasibility and not taken further; variant 1 was run once and
closed as exploratory.

## Delivery requirements

Source: a local extract of the course's Moodle pages dated 2026-10-06, not re-verified since; check Moodle before
relying on a date or a rule.

- **Presentation and demo in PVA 5.** Graded: presentation and demo in the last PVA, and the structure and
  traceability of the source code on FFHS-Git. The presentation is a PDF in the course's results database before
  PVA 5. File numbering follows Erhan's reading of 7 December 2026: `1_` is the topic submission, `2_` to
  `4_Nachname_Vorname.pdf` are the interim reports, and the presentation is uploaded separately; the extract words
  the numbering differently, and only the live Moodle page settles it.
- **Code on FFHS-Git:** the commented source code in a repository on `git.ffhs.ch`, the lecturer with at least
  Reporter access, and a clickable link to it in Moodle. Formal criteria whose violation the extract rates as grade
  1: code in the FFHS-Git repository; a project directory whose `README.md` opens with an honest declaration of AI
  use and third-party code; own code only; easy to find; a Jupyter notebook with Markdown explanations and executed
  cells.
- **Every PDF:** a complete list of sources and of AI tools (tool, purpose, affected parts); the declaration of
  independent work is confirmed in Moodle.

Delivery state, checked on 2026-12-12:

- README declaration: at the top of [`README.md`](https://github.com/erhanuenlue/tarifhub#tools-used-and-third-party-code),
  before the badges.
- Executed notebook: in this repository since #87 (`notebooks/z6-change-analyst/`), run by `ausfuehren.py` without
  a service or network; it covers Z6 and states the Z4 result in its summary.
- FFHS-Git: an interim snapshot of the project was pushed to the FFHS-Git repository on 2026-12-11 (after #129); it
  is rebuilt from `main` for the final submission. The lecturer's Reporter access and the Moodle link are not
  verifiable from this repository.
- Presentation PDF for PVA 5 and a demo runbook: not in this repository. An offline path exists
  (`notebooks/z6-change-analyst/daten/demo-run/` holds a recorded demo run); a live demo needs a budget decision.

## Regression checks, not requirement set

`python3 tools/cas_check.py --ci` measures the inherited base's structural floor against `tools/cas_baseline.json`;
keep it green on `docs/` changes. `python3 tools/submission_check.py` fails on statements that were true once and
are stale on `main` (issue #138). Both run in CI; neither says anything about the course's requirements.
