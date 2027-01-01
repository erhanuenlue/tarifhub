# CAS AI Engineering: the steps of the project work

What belongs to the inherited base and what to the project work, and for each step the pull requests, decisions and
evidence. The short version stands in [`README.md`](../../README.md). State: `main` at `b9dcd117` (1 January 2027) and #314, the
pull request this page landed with.

## Inherited base and project work, one repository

| | Inherited base (commit 530f850) | Project work |
|---|---|---|
| State | 3 July 2026 | Phase 4 closed as exploratory (2026-11-29); Change Analyst on `main` (2026-12-07); Z4 run and reported (2026-12-11); the answer that code builds on the product page (2026-12-20), for all 174 changed positions since 2026-12-24; a second person's rating of the same 20 answers of Z4 (2026-12-26); the main page that shows the AI steps (2026-12-28); the architecture in twelve chapters and the slides (2026-12-27, 2026-12-29) |
| Reference point | commit `530f8501a288f8e99cb7480ace326d42bef9a9c8` | squash and merge commits on `main` after it |

**Inherited** (present in `530f850`): AL import from one file (`bag_eal`), the EPL source
(`bag_epl`, ADR-015), pre-freeze `ai_map`, frozen hashed versioned records, REST and FHIR queries, point-in-time and
per-record version diff, the rule-based `/explain` (no LLM, ADR-017), pgvector semantic search over the tariff records
with the multilingual-e5 embedder, read-only MCP tools, the `tools/search_eval` harness, the console and TarifIQ;
ADR-001 to ADR-019. The semantic search over the tariff data and the MCP server are part of the inherited base, not of
the project work.

## Contribution of the project work

Pull requests and commits on `main`, taken from `git log --first-parent 530f850..27d8a6ca`. Dates are the merge dates.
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
| Z4 and Z5, evaluation | evaluation lock, A/B/C run with four judges, protected run, rating criteria and the frozen primary set, curated 2027 test material, scores per family, caps and resumable stop, the report of the protected run; usage per variant and judge model and a catalogue of errors by cause; a second person's rating of the same 20 answers | ADR-036 | #112 `8ec8659`, #119 `c69cbd9`, #120 `6ff4aeb`, #121 `7bcd832`, #122 `5132d57`, #123 `8eee744`, #127 `c292909` (2026-12-12), #233 `06582839` (2026-12-21), #277 `49531197` (2026-12-26) |
| Answer check | the console mock labelled as such; uncited and wrong statements withheld; follow-up searches that keep the seeded passages; the local agent answer for 4700.00; the three-position control | | #141 `8f84c6b`, #144 `4fed665`, #150 `b7dec53`, #167 `554be9c`, #171 `5068b45` (2026-12-12 to 2026-12-13) |
| Native start | the native start from a fresh clone; the earlier container packaging removed from the repository on 13 December 2026; a checked and repairable environment per checkout; provisioning without the handbook, with a named way out for a missing original | ADR-009 of the inherited base, ADR-030, ADR-021 | #166 `26cdf1d`, #173 `cd4e94b`, #235 `b969dd68` (2026-12-21), #260 `0c6f767c` (2026-12-23) |
| Local models | larger local models measured against Qwen3-4B (native, Ollama); a one-token count request | ADR-033 | #174 `1cb264d`, #181 `6488f1f` (2026-12-15) |
| Local route's model | the agent, the model order and the comparison path ask `qwen3.5:9b-q4_K_M` since 2026-12-24; the section reader stays on Qwen3-4B; the second check read on 45 blind verdicts | ADR-033 | #263 `b936361b` (2026-12-24) |
| Release gate | a source check of each statement against its passages; only confirmed statements shown; passages that match the original; facts the code confirms; a checked source place per statement; the edition date on the official line; no entry into force confirmed by code; explanations only beside their position; true reasons for a withheld statement; the decision regression; the demo core | | #177 `0f1c84d`, #183 `32b36b6`, #187 `3f9a835`, #190 `a6d4878`, #195 `19a7038`, #203 `4fa8eb1`, #206 `1b3e31a`, #210 `5f8424f`, #215 `352d7ce`, #217 `7bbc23b`, #218 `5e1f13b` (2026-12-14 to 2026-12-19) |
| Second check | a second judge measured with two models and two forms, then one variant enforced on both routes | | #193 `eba9c3c`, #196 `3b0806e` (2026-12-16, 2026-12-17) |
| Checks under test | do the checks accept a false reason, or a sentence whose meaning is reversed; below each statement a line that says where its source names the position | | #267 `ac3781f9` (2026-12-25), #274 `1cb6d2ed`, #275 `dcb22fbb` (2026-12-26) |
| Section reader | the reasons the import links, measured against Erhan's reading of ten changes | ADR-035 | #262 `81a1162d` (2026-12-24) |
| Z3, LoRA experiment | the training input rebuilt from public BAG documents; the repeat run of 12 December; the author's hand check of the labels; data set V2, with the 129 labels kept after the check of all 132, compared with V1 | ADR-034 | #149 `d91006c`, #164 `8eed75c`, #222 `b211f6b`, #223 `92f1838`, #256 `dbc2b549` (2026-12-24) |
| Evidence answer and agent | the evidence answer that code builds from checked evidence and approved sentences; on the product page the agent's search decision and the model's order beside it, the model-written answer as a labelled comparison arm; the author's judgement sheet of the live runs; the entry into force through a section bridge | ADR-037 | #220 `c87d855`, #224 `0f6c15a`, #227 `dddb233`, #229 `45bebe0` (2026-12-20) |
| Answer, completed | the twelve runs of 20 December as stored runs in the console; footnote marks checked on the page; missing sentences of the commentary put to Erhan and added; the result first, in short statements | ADR-037 | #234 `3b8ad912`, #238 `2c1e933a` (2026-12-21), #246 `d2b3be0e` (2026-12-22), #250 `d9a55dfc`, #258 `3a349737`, #259 `57e1e0a9`, #261 `a33395a7` (2026-12-23) |
| All 174 changed positions | an answer to every changed position; what changed at its top; every sentence of a quoted section shown or decided; notices where workbook and PDF differ; a proven sentence for any position number; reading notes | ADR-037, ADR-030 | #264 `cb954a80` (2026-12-24), #265 `594ae168`, #269 `2e396729`, #270 `e0a12908`, #271 `f2cc4f22` (2026-12-25), #272 `81d08a4b` (2026-12-26) |
| Search and order on the product page | simple search against the agent, three rounds on two routes; the model's order against the fixed one, compared blind; four runs call by call | ADR-026, ADR-037 | #239 `0d3828cb` (2026-12-21), #273 `469cf1f0` (2026-12-26) |
| Search questions | 76 frozen questions, three rankings, the search stays; the search library measured in two versions | ADR-031 | #253 `ae75e0e2` (2026-12-23), #268 `21174626` (2026-12-25) |
| Ratings | every rating, check and approval of Erhan in one inventory; the last two open sheets; the answers of the product page in three rounds; 40 statements, 32 of them a second time; twelve look-ups timed | | #241 `b3eaebab` (2026-12-22), #255 `347367ef` (2026-12-23), #276 `67d0af99`, #277 `49531197` (2026-12-26) |
| Agent loops | an audit of the loops against the provider's guides; searches of every attempt recorded, one text per refusal, a failed search may repeat | ADR-026 | #249 `1064ef6c` (2026-12-22), #254 `8516d0d5` (2026-12-23) |
| Console | unreachable tariff data explained; narrow screens; the page goes to its answer and says who built it | ADR-037 | #237 `c40bfc3b` (2026-12-21), #252 `d293a128` (2026-12-23), #279 `e493352e` (2026-12-27) |
| Index | the AL handbook indexed beside the commentaries, with publication dates and date filters; every indexed document dated from the BAG page | ADR-031 | #225 `ed85e83`, #226 `8c41833` (2026-12-20) |
| Notebook | Z4 and Z5 in the notebook, each output labelled with its origin and exact model; the model of every research cost row; the twelve live runs and the comparison of the search ways | | #228 `307f6f0`, #230 `fa901d6` (2026-12-20), #236 `31d5f73d` (2026-12-21), #240 `20ede78b` (2026-12-22) |
| Evidence | Claude Opus 5.5 on the demo question 4700.00, run times and the search decision | | #172 `eddddca` (2026-12-13) |
| README and boundary | README with the AI declaration, base and project split, architecture drawings; this account; the changes since the interim reports; the tool that builds the folder handed in, with `ABGRENZUNG.md` | | #113 `0832318`, #129 `5a7a112`, #142 `c84e992`, #221 `2170f88`, #231 `73a22c46` (2026-12-20), #232 `255984ea` (2026-12-21), #242 `b0db9e8f` (2026-12-22) |
| Documentation | redrawn figures, arc42 chapter 3, ADR statuses, the LoRA evidence link, the pilot README | | #147 `5056fd5`, #155 `ad18224`, #165 `dbca968`, #168 `2ff3625`, #169 `53c6507` |
| Decision records | ADR-037 written down, the statuses of ADR-034 and ADR-036, dated corrections on evidence pages | ADR-034, ADR-036, ADR-037 | #278 `b1190db9` (2026-12-27) |
| Main page | one page shows preparation, question and measurement of the AI steps | ADR-030, ADR-037 | #291 `d547198f` (2026-12-28) |
| Short answers of the main page | which approved sentences code shows there; the author's ratings, three rounds of 30 and 31 December | ADR-037 | #309 `c4c682ff`, the ratings with #311 `02a8c881` (2026-12-31) |
| Notebook of the pipeline | one executed notebook takes a question from the PDF to the answer; its corrections came with the pictures | | #290 `40690cf0` (2026-12-28), #298 `73e25d14` (2026-12-29) |
| Known faults | 20 faults repaired, each with a test; small repairs, and training records without the known causes of wrong labels | ADR-034 | #297 `6925c886`, #300 `f3ad6cac` (2026-12-29) |
| Check of the text | a statement whose text is broken off is withheld, and what refers back to it | ADR-030 | #305 `4287f49f` (2026-12-30) |
| Third check | a check that is told the asked position, built, frozen and switched off | ADR-036 | #295 `e4ff9477` (2026-12-29), its measurement with #304 `81aec54a` |
| Reasons on the comparison page | beside every judged reason what the author found | ADR-035 | #296 `16d0805e` (2026-12-29) |
| Second reader of the import | a larger reader with a critic, built, measured and switched off; one development trial of two revised instructions | ADR-035 | #303 `446a0d81` (2026-12-29), #308 `35653bca` (2026-12-30) |
| Orders inside a passage | do the product's models follow an order in a commentary passage | ADR-026 | #288 `1d80d216` (2026-12-27) |
| Judges, measured again | one judge on December's answers again; the judges on 100 new answers the author rated; the result in pages and slides | ADR-036 | #293 `cc96e0c7` (2026-12-28), #304 `81aec54a` (2026-12-29), #306 `26c62a05` (2026-12-30) |
| First passages | starting from the position's own section: measured, not taken over | ADR-026 | #310 `361a09d8` (2026-12-31) |
| Experiments beside the product | a reader and a critic for reasons; a line of context for the search | | #292 `3df41d11`, #294 `fd6d360a` (2026-12-29) |
| Logic check | four faults found by a check of the whole project, corrected | ADR-026, ADR-031 | #307 `4c23b0e5` (2026-12-30) |
| Documentation of 27 December 2026 | architecture chapters of the project work, evaluation and limits; README and project pages; the folder handed in; navigation and site; the way of the project; drawings; the chapters joined | | #280 `a23dac3b`, #281 `55379a1a`, #283 `0b1e015f`, #284 `09840294`, #285 `65c709c2`, #286 `74fb8285`, #287 `7d48327c`, #289 `34a68a2e` (2026-12-27) |
| Documentation since | six pictures drawn and checked by scripts; the AI steps first; the new beginning of README.md; corrections after the independent checks; the declaration, the folder's view in GitLab and the console's test tools; two presentations made separately, a last check of the folder and its corrections | | #298 `73e25d14`, #299 `df540ded`, #302 `6ecd452d` (2026-12-29), #311 `02a8c881` (2026-12-31), #312 `27d8a6ca`, #313 `b9dcd117` (2027-01-01), #314 |
| Slides | the final presentation with script, question list and a source for every figure; rebuilt around the AI steps; drawn anew with the appendix | | #282 `529ef646` (2026-12-27), #301 `0f5e724f` (2026-12-29), #313 `b9dcd117` (2027-01-01) |

Preparation and maintenance, not contribution: PR #49 (ADR-020, instruction files), the journal commits and `bb151ff`
(a pre-registered measurement design) before #50; the agent setup and skills (#59, #71, #76, #81, #85, #107, #109,
#130, #131, #153, #154, #170), an image build in CI that the removal of 13 December 2026 took out again (#146), the
loopback fix of the standalone installation (#82), the gitleaks allowlist (#219), the first version of this page (#84),
evidence corrections (#65, #70), findings of code reviews and small leftovers (#245, #247, #248), an exception and
updates for packages (#244, #251) and faster checks in CI (#266).

Which files came, changed or went per folder: [`ABGRENZUNG.md`](../../ABGRENZUNG.md) (German), counted by a script.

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
  ([chapter 10 of the architecture documentation](../architecture/10-quality-and-evaluation.md#phase-4-extension)).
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
  meets the thresholds of ADR-036 (kappa 0.69 against the human reference, the author's ratings, and 0.36 against the
  second person; no `ja` to 20 answers with a planted error). By its verdicts B 19, A 18, C 16 `ja` of 20: a description of this run, not a demonstrated difference.
  Limits: the judges are measured against one rater, 20 answers, five families; a second person gave the same verdict
  on 14 of the 20 (kappa 0.45, [second rating](../evidence/2026-12-26-second-rating/README.md)). USD 22.74.
- Release gate and checks: [how the thresholds of the source check were chosen](../evidence/2026-12-14-claim-verifier-calibration.md),
  [what the console shows](../evidence/2026-12-15-verify-display.md),
  [the second judge](../evidence/2026-12-17-judge-v2-evaluation.md),
  [false reasons](../evidence/2026-12-25-causal-judges.md),
  [reversed meaning](../evidence/2026-12-26-reversed-meaning.md),
  [where the source names the position](../evidence/2026-12-26-position-link.md) and
  [the same rater twice](../evidence/2026-12-26-forty-sentences/README.md).
- Evidence answer and agent: [the evidence answer](../evidence/2026-12-20-evidence-answer.md),
  [the entry into force through a section bridge](../evidence/2026-12-20-in-force-bridge.md) and
  [the agent's live runs](../evidence/2026-12-20-agent-live/README.md): twelve answers on both routes on
  20 December 2026, judged line by line by Erhan (not blinded).
- All changed positions: [an answer to each of the 174](../evidence/2026-12-24-all-changed-positions.md),
  [what changed, first](../evidence/2026-12-25-short-answers.md),
  [every sentence of a quoted section](../evidence/2026-12-25-second-round-fixes.md),
  [where the BAG's two files differ](../evidence/2026-12-25-list-notices.md),
  [any position number](../evidence/2026-12-25-position-lookup.md) and
  [the page goes to its answer](../evidence/2026-12-27-plain-console.md).
- Ratings of whole answers: [a chosen sample in three rounds](../evidence/2026-12-26-product-answers/README.md), one
  rater, who wrote the system; all ratings: [inventory](../evidence/human-ratings.md).
- Search ways and order: [simple search and agent](../evidence/2026-12-21-search-ways/README.md) and
  [the model's order](../evidence/2026-12-26-model-order/README.md), on the prepared questions only.
- Search: [76 search questions](../evidence/2026-12-25-search-questions/README.md) and
  [the search library](../evidence/2026-12-23-search-library.md).
- Import: [the section reader against Erhan's reading](../evidence/2026-12-24-section-reader.md), 3 of 8 shown reasons
  confirmed.
- Operation: [four runs call by call](../evidence/2026-12-26-model-traces/README.md).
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

Two variants stood open for Phase 4: extend the agent, or fine-tune a model. The extension was built, as an explicit
coverage decision of the agent (condition D, [ADR-027](../adr/027-coverage-decision.md)); fine-tuning an embedding model
was not, because the corpus gave 44 suitable passages where 100 had been proposed
([feasibility](../evidence/2026-11-22-phase4-finetuning-feasibility.md),
[older commentaries](../evidence/2026-11-23-phase4-older-commentaries-inventory.md)). The LoRA experiment Z3 ran beside it
([ADR-034](../adr/034-change-extractor.md)).
