# CAS AI Engineering: project frame

Read by any session that touches course deliverables, and the full account that `README.md` points graders to. It
records what belongs to the inherited base and what to the project work, the pull requests and evidence of each step,
and the state of the delivery. State: `main` at `45bebe0` (20 December 2026).

## Inherited base and project work, one repository

| | Inherited base (commit `530f850`) | Project work: CAS AI Engineering (DS-C-AI001, HS 2026/27) |
|---|---|---|
| Status | submitted 3 July 2026 | interim reports written; Phase 4 closed as exploratory (2026-11-29); Change Analyst on `main` (2026-12-07); Z4 run and reported (2026-12-11); the evidence answer that code builds, with the agent's search decision beside it, on the product page (2026-12-20); submission 8 January 2027 |
| Reference point | baseline commit `530f8501a288f8e99cb7480ace326d42bef9a9c8` | squash and merge commits on `main` after the baseline |
| Requirement set | historical: its evidence index and structure check, in the repository at `530f850` | the course's Moodle pages (see Delivery requirements) |

**Inherited at the baseline** (present in `530f850`): AL import from one file (`bag_eal`), the EPL source
(`bag_epl`, ADR-015), pre-freeze `ai_map`, frozen hashed versioned records, REST and FHIR queries, point-in-time and
per-record version diff, the rule-based `/explain` (no LLM, ADR-017), pgvector semantic search over the tariff records
with the multilingual-e5 embedder, read-only MCP tools, the `tools/search_eval` harness, the console and TarifIQ;
ADR-001 to ADR-019. The semantic search over the tariff data and the MCP server are part of the inherited base, not of
the project work. The presentation in `docs/presentation/` belongs to the base too and is unchanged since `530f850`.

## Contribution of the project work

Pull requests and commits on `main`, taken from `git log --first-parent 530f850..45bebe0`. Dates are the merge dates.
Each ADR's status stands in its first lines.

| Step | What | ADR | PR, commit on `main` |
|---|---|---|---|
| Data | manifest-dated, multi-edition AL import | ADR-021 | #50 `6cc68da` (2026-10-29; its workflow, skills, ADR-022 and CI parts are maintenance) |
| Data | read-only comparison of two dated editions; selected workbook texts | ADR-023, ADR-024 | #51 `b87095f`, #52 `88cd681` |
| Phase 2, RAG | BAG commentary retrieval and cited answers, outside the services | ADR-025 | #53 `79edcde` (2026-11-15) |
| Phase 3, agent | bounded evidence-seeking agent, spending protection, one-question runner, D1 live run | ADR-026 | #54 `e1f4ae9`, #55 `df5d20d`, #56 `e68d261` |
| Phase 3, evaluation | frozen E1 to E6 comparison and blinded review | ADR-026 | #57 `861994b`, #58 `05aba9b` (2026-11-22) |
| Operation | pytest-socket for the pilot, Phoenix tracing demo, layout probe | | #64 `ad736a6` |
| Phase 4, variant 2 | fine-tuning feasibility and the training-data inventories (2021 to 2025 commentaries) | | #63 `942dd37`, #66 `bd776b6`, #67 `1d6e782`, #68 `c2e7527` |
| Phase 4, variant 1 | the agent's coverage decision (condition D): frozen evaluation, books, one live repetition, exploratory closure, `fixed10` default | ADR-027, ADR-028 | #72 `140ca86`, #73 `09821ec`, #77 `676c7d3`, #78 `e797e4a`, #80 `8711f87` |
| Diagnostic | opt-in LiteParse OCR diagnostic (local, CPU) | | #74 `edbc379` |
| UC1, change brief | a deterministic brief that joins the edition comparison with verified BAG sources, no model | ADR-029 | #86, merge `0f7015c` (2026-12-07) |
| UC1, Change Analyst | read-only API, console page `/change-analyst`, a standalone container installation (removed on 13 December 2026, #173), Z1 passage index, Z3 change extractor, local models, edition import with section reading, the Z6 notebook | ADR-030 to ADR-035 | #87, merge `7364d75` (2026-12-07) |
| UC1, real installation | the 4700.00 journey with the two 2026 commentaries admitted | ADR-030 | #108, merge `8680a9d` (2026-12-07) |
| AI surfaces | the agent's withheld statements and its own search arguments on a labelled AI surface | ADR-030 | #110 `1c68eba`, #111 `f3dc22d` |
| Z4 and Z5, evaluation | evaluation lock, A/B/C run with four judges, protected run, rating criteria and the frozen primary set, curated 2027 test material, scores per family, caps and resumable stop, the report of the protected run | ADR-036 | #112 `8ec8659`, #119 `c69cbd9`, #120 `6ff4aeb`, #121 `7bcd832`, #122 `5132d57`, #123 `8eee744`, #127 `c292909` (2026-12-12) |
| Answer check | the console mock labelled as such; uncited and wrong statements withheld; follow-up searches that keep the seeded passages; the local agent answer for 4700.00; the three-position control | | #141 `8f84c6b`, #144 `4fed665`, #150 `b7dec53`, #167 `554be9c`, #171 `5068b45` (2026-12-12 to 2026-12-13) |
| Native start | the native start from a fresh clone; the earlier container packaging removed from the repository on 13 December 2026 | ADR-009 of the inherited base, ADR-030 | #166 `26cdf1d`, #173 `cd4e94b` |
| Local models | larger local models measured against Qwen3-4B (native, Ollama); a one-token count request | ADR-033 | #174 `1cb264d`, #181 `6488f1f` (2026-12-15) |
| Local route's model | the agent, the model order and the comparison path ask `qwen3.5:9b-q4_K_M` since 2026-12-24; the section reader stays on Qwen3-4B; the second check read on 45 blind verdicts | ADR-033 | #263 (2026-12-24) |
| Release gate | a source check of each statement against its passages; only confirmed statements shown; passages that match the original; facts the code confirms; a checked source place per statement; the edition date on the official line; no entry into force confirmed by code; explanations only beside their position; true reasons for a withheld statement; the decision regression; the demo core | | #177 `0f1c84d`, #183 `32b36b6`, #187 `3f9a835`, #190 `a6d4878`, #195 `19a7038`, #203 `4fa8eb1`, #206 `1b3e31a`, #210 `5f8424f`, #215 `352d7ce`, #217 `7bbc23b`, #218 `5e1f13b` (2026-12-14 to 2026-12-19) |
| Second check | a second judge measured with two models and two forms, then one variant enforced on both routes | | #193 `eba9c3c`, #196 `3b0806e` (2026-12-16, 2026-12-17) |
| Z3, LoRA experiment | the training input rebuilt from public BAG documents; the repeat run of 12 December; the author's hand check of the labels; data set V2, with the 129 labels kept after the check of all 132, compared with V1 | ADR-034 | #149 `d91006c`, #164 `8eed75c`, #222 `b211f6b`, #223 `92f1838`, #256 (2026-12-24) |
| Evidence answer and agent | the evidence answer that code builds from checked evidence and approved sentences; on the product page the agent's search decision and the model's order beside it, the model-written answer as a labelled comparison arm; the author's judgement sheet of the live runs; the entry into force through a section bridge | | #220 `c87d855`, #224 `0f6c15a`, #227 `dddb233`, #229 `45bebe0` (2026-12-20) |
| Index | the AL handbook indexed beside the commentaries, with publication dates and date filters; every indexed document dated from the BAG page | ADR-031 | #225 `ed85e83`, #226 `8c41833` (2026-12-20) |
| Notebook | Z4 and Z5 in the notebook, each output labelled with its origin and exact model; the model of every research cost row | | #228 `307f6f0`, #230 `fa901d6` (2026-12-20) |
| Evidence | Claude Opus 5.5 on the demo question 4700.00, run times and the search decision | | #172 `eddddca` (2026-12-13) |
| Submission | README with the AI declaration, base and project split, architecture drawings; this account at `main`; the changes since the interim reports | | #113 `0832318`, #129 `5a7a112`, #142 `c84e992`, #221 `2170f88` |
| Documentation | redrawn figures, arc42 chapter 3, ADR statuses, the LoRA evidence link, the pilot README | | #147 `5056fd5`, #155 `ad18224`, #165 `dbca968`, #168 `2ff3625`, #169 `53c6507` |

Preparation and maintenance, not contribution: PR #49 (ADR-020, instruction files), the journal commits and `bb151ff`
(a pre-registered measurement design) before #50; the agent setup and skills (#59, #71, #76, #81, #85, #107, #109,
#130, #131, #153, #154, #170), an image build in CI that the removal of 13 December 2026 took out again (#146), the
loopback fix of the standalone installation (#82), the gitleaks allowlist (#219), the course frame (#84) and evidence
corrections (#65, #70). Label the inherited platform first in every deliverable, then the new capability and its
measured result.

### What `530f850..45bebe0` added or changed

A static list, because `git diff 530f850..main` fails in a shallow clone and on the FFHS copy. Files per folder from
`git diff --name-status --no-renames 530f850 45bebe0`: A added, M changed, D deleted.

| Folder | A | M | D | Content |
|---|---|---|---|---|
| `tools/commentary_rag/` | 289 | | | the whole Change Analyst outside the services: retrieval, agent, change brief, evidence answer, API, provisioning, edition import, passage index, extractor, source and second check, Z4 and Z5 evaluation, their tests and public records |
| `notebooks/z6-change-analyst/` | 133 | | | the executed notebook (Z6, with Z4 and Z5), its runner and every input it reads |
| `docs/adr/` | 17 | 21 | | ADR-020 to ADR-036; status lines, cross-references and addenda of older ADRs |
| `docs/evidence/` | 578 | 1 | | one evidence page per step from 2026-11-14 to 2026-12-20, with the records, answers and screenshots beside them |
| `docs/img/` | 36 | 3 | | screenshots and rendered diagrams |
| `docs/diagrams/` | 16 | 2 | | architecture drawings of the Change Analyst |
| `docs/arc42/` | | 12 | | the architecture chapters brought to the Change Analyst |
| `docs/agents/` | 6 | | | agent documentation: environment, tools, this frame, domain and tracker rules |
| `docs/method/` | 2 | 1 | | the changes since the interim reports, a pre-registration of paired runs, one method note |
| `docs/` (other) | | 5 | | `index.md`, `summary.md`, `mkdocs.yml`, `criterion-map.md`, `report-structure.md` |
| `apps/tarifguard/` | 107 | 16 | 1 | the page `/change-analyst` with its comparison arm, components, proxy, mock fixtures and tests |
| `apps/kassenflow/`, `apps/meldepilot/` | | 8 | 2 | maintenance |
| `services/ingestion/` | 11 | 18 | 1 | manifest import, edition comparison, workbook texts |
| `services/serving/`, `services/mcp/`, `services/intelligence/` | 1 | 9 | 3 | maintenance and small extensions |
| `data/manifests/` | 8 | | | the dated BAG manifests with SHA-256 pins |
| `db/` | | 2 | | `schema.sql` and the migrations README |
| `deploy/` | | | 17 | removed on 13 December 2026 with the files of the container packaging (#173) |
| `.github/workflows/` | | 1 | | CI jobs for the pilot and the Change Analyst |
| `.claude/` | 38 | 6 | 17 | agent setup and skills (maintenance) |
| repository root, `scripts/`, `tools/` (other), `vault/` | 4 | 17 | 1 | `README.md`, `AGENTS.md`, `CLAUDE.md`, the gitleaks files, `tools/submission_check.py` and helper scripts; the root's start file of the container packaging removed on 13 December 2026 |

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
  (chapter 10 of the architecture documentation).
- Change Analyst: [change brief](../evidence/2026-11-30-change-brief.md),
  [both answer paths in the console, live](../evidence/2026-12-20-agent-live/README.md),
  [edition import, natively](../evidence/2026-12-13-demo-claude-runs.md#environment),
  [Z1 passage index](../evidence/2026-12-03-z1-passage-index.md),
  [4700.00 asked through the console](../evidence/2026-12-14-local-answer-input.md#live-two-real-questions-on-the-claude-route),
  [the local model's answers with the documented link](../evidence/2026-12-14-local-answer-input.md),
  [Claude Opus 5.5 on the demo question](../evidence/2026-12-13-demo-claude-runs.md),
  [larger local models](../evidence/2026-12-13-local-model-comparison.md),
  [the local route's change of model](../evidence/2026-12-24-local-model-switch.md).
- Z3, LoRA experiment: [the change extractor on data set V1](../evidence/2026-12-03-z3-change-extractor.md),
  [the hand check of its first 28 labels](../evidence/2026-12-20-z3-label-hand-check.md) and
  [data set V2](../evidence/2026-12-23-z3-dataset-v2.md), with the 129 labels kept after the hand check of
  all 132. Of 17 development entries the three V1 seeds find 2, 0 and 1, the three V2 seeds 0, 7 and 10. By the rule
  frozen before the training this is not decidable, because one V2 seed got worse.
- Z4 and Z5: [the protected run and the control](../evidence/2026-12-11-z4-primary-run.md). Only `gpt-6.2-astra`
  meets the thresholds of ADR-036 (kappa 0.69 against the human reference; no `ja` to 20 answers with a planted
  error). By its verdicts B 19, A 18, C 16 `ja` of 20: a description of this run, not a demonstrated difference.
  Limits: the judges are measured against one rater, 20 answers, five families; a second person gave the same verdict
  on 14 of the 20 (kappa 0.45, [second rating](../evidence/2026-12-26-second-rating/README.md)). USD 22.74.
- Release gate and checks: [calibration of the source check](../evidence/2026-12-14-claim-verifier-calibration.md),
  [what the console shows](../evidence/2026-12-15-verify-display.md),
  [the second judge](../evidence/2026-12-17-judge-v2-evaluation.md).
- Evidence answer and agent: [the evidence answer](../evidence/2026-12-20-evidence-answer.md),
  [the entry into force through a section bridge](../evidence/2026-12-20-in-force-bridge.md) and
  [the agent's live runs](../evidence/2026-12-20-agent-live/README.md): twelve answers on both routes on
  20 December 2026, judged line by line by Erhan (not blinded); the search decision is measured, not evaluated.
- Time: [by hand and with TarifHub](../evidence/2026-12-26-lookup-time.md), twelve tasks of one person on 26 December
  2026, single times only and no general claim.
- Index: [the AL handbook](../evidence/2026-12-20-index-handbook.md) and
  [the dates of every indexed document](../evidence/2026-12-20-index-dates.md).
- Z6: the executed [notebook](../../notebooks/z6-change-analyst/README.md) on cost, tokens, latency and traces, with
  Z4 and Z5 since 20 December 2026.
- Deviations from the interim reports: [changes since the interim reports](../method/changes-since-interim-reports.md).
- Books: USD 7.06 of the USD 100 limit for Phases 2 and 3; Phase 4's own books (USD 40, ADR-028) hold USD 11.78;
  the Z4 run and its control USD 22.74; the agent's live runs of 20 December 2026 USD 1.30 (measured).

## Phase 4 options

Per the course, Phase 4 is either variant 1, extend the agentic behaviour (justify, evaluate, assess), or variant 2,
fine-tune a model (justify, evaluate, assess); both end in a demo and a presentation. In the module forum the
lecturer confirmed that the two variants are alternatives (relayed by Erhan on 2026-11-22; the post itself is not
reproduced here). Variant 2 was assessed through data feasibility and not chosen; LoRA fine-tuning ran apart, as the separate Z3
experiment (ADR-034). Variant 1 was run once and closed as exploratory.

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
  independent work is confirmed in Moodle. Erhan decided on 19 December 2026 that the README declaration is also the
  submission's list of aids (Hilfsmittelverzeichnis), with a final slide in the presentation.

Delivery state, checked on 2026-12-20:

- README declaration: the first section of [`README.md`](../../README.md), directly followed by the folder structure;
  it names every AI tool with its model ID and purpose and every copied third-party file.
- Executed notebook: in this repository since #87 (`notebooks/z6-change-analyst/`), run by `ausfuehren.py` without
  a service or network; since #228 and #230 it covers Z4 and Z5 and labels every output with its origin and exact
  model.
- FFHS-Git: an interim snapshot of the project was pushed to the FFHS-Git repository on 2026-12-11 (after #129); it
  is rebuilt from `main` for the final submission with `tools/ffhs_copy.py` (#231). The lecturer's Reporter access
  and the Moodle link are not verifiable from this repository.
- Presentation PDF for PVA 5 and a demo runbook: not in this repository. An offline path exists
  (`notebooks/z6-change-analyst/daten/demo-run/` holds a recorded demo run). The evidence answer and the local route
  run live at no cost; the Claude route and the check models are paid and need a budget decision.

## Regression checks, not requirement set

`python3 tools/cas_check.py --ci` measures the inherited base's structural floor against `tools/cas_baseline.json`;
keep it green on `docs/` changes. `python3 tools/submission_check.py` fails on statements that were true once and
are stale on `main` (issue #138). Both run in CI; neither says anything about the course's requirements.
