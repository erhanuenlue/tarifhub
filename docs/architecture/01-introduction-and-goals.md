# Introduction and goals

<!-- page-navigation-top:start -->

Previous: [TarifHub: documentation of the project work](../index.md) · [Contents](../index.md) · Next: [2. Constraints and inherited base](02-constraints-and-boundary.md)

<!-- page-navigation-top:end -->

This chapter says what the Change Analyst does for a user, which qualities drive its design and which goals the project work set itself. It also shows in which phases the work was done and where the topics of the module appear in it. Every later chapter builds on the words introduced here; [chapter 12](12-glossary.md) explains each of them.

## The user's task

In Switzerland, laboratory analyses are billed from one official list, the Analysenliste (`README.md`, "What it does"). The Federal Office of Public Health (BAG) publishes it in dated editions. Each entry of the list is a position with a number such as 4700.00, a name and a tariff in tax points; one tax point (Taxpunkt, TP) is one franc for every position in the editions of 1 January 2026 and 1 July 2026 ([chapter 12](12-glossary.md#words-of-the-tariff) has the source).

With each edition the BAG publishes four kinds of document: the list as a workbook and as a PDF, an amendment that prints the changed positions, and a commentary that explains the changes. A person who wants to know what changed for one position, and why, has to compare two lists, find the row in the amendment and read the commentary. The commentary often gives the reason in a sentence that does not name the position.

The Change Analyst does this work for a user and shows where each piece comes from:

- **What changed.** The official values and texts of both editions for the position asked about. Code compares the editions; no language model takes part ([ADR-023](../adr/023-al-edition-comparison.md), [ADR-029](../adr/029-change-brief.md)).
- **What the BAG says about it.** Sentences of the commentary, quoted word for word, each under a role such as reason, description or entry into force.
- **Where to check it.** Each value and each sentence opens the BAG original at the marked page or cell. The original is served only after its SHA-256 matched the manifest ([ADR-030](../adr/030-change-analyst-api.md)).
- **Where the evidence ends.** Where the commentary gives no reason, or no approved sentence exists, a fixed notice says so ([ADR-037](../adr/037-evidence-answer.md)).

One example runs through this documentation. In the edition of 1 July 2026 the tariff of position 4700.00 falls from 21.6 to 16.6 tax points and the tariff of position 1368.00 rises from 59.4 to 64.4; section 2.5 of the commentary on that edition connects the two ([ADR-030](../adr/030-change-analyst-api.md), values read from the originals by hand on 1 December 2026).

**The product goal: no unsupported claim reaches the user, on every route and with every model.** The Change Analyst pursues this goal in two ways, on two pages, and the chapters never mix them. How far each way gets is a result and stands in [chapter 10](10-quality-and-evaluation.md):

- On the product page `/change-analyst` code builds the answer, the evidence answer, from stored and checked evidence and from commentary sentences that the author approved one by one. No model writes, checks or releases anything in it ([ADR-037](../adr/037-evidence-answer.md)). It answers for each of the 174 positions that changed between the editions of 1 January and 1 July 2026, and for two pairs of positions.
- On the comparison page `/change-analyst/vergleichsarm` a model writes the answer, and a release gate shows only the statements its checks confirm. This is the earlier answer path, kept as the comparison arm ([ADR-026](../adr/026-commentary-evidence-search.md), [ADR-030](../adr/030-change-analyst-api.md)).

[Chapter 4](04-solution-strategy.md#answer-of-the-product-page) says why the product page changed from the second way to the first, and [chapter 6](06-runtime-view.md) shows both step by step.

## Quality goals

The table lists the goals that drive the design. Each row says what the goal means in this project and which section of [chapter 10](10-quality-and-evaluation.md) measures it. What was not reached stands in [chapter 11](11-risks-and-limits.md).

| Goal | What it means here | Measured in |
|---|---|---|
| Supported answers | No statement reaches the user without evidence a reader can open. On the product page code builds the answer from approved sentences; on the comparison arm the release gate withholds what it cannot confirm. | [Chapter 10, "Answers of the product page"](10-quality-and-evaluation.md#answers-of-the-product-page) and [chapter 10, "Release gate of the comparison arm"](10-quality-and-evaluation.md#release-gate-of-the-comparison-arm) |
| Checkable sources | Each value and sentence opens its original at the marked place, from a file whose SHA-256 matched the manifest. | [Chapter 10, "Answers of the product page"](10-quality-and-evaluation.md#answers-of-the-product-page) |
| Deterministic tariff values | No model computes or changes a tariff value. Values come from the frozen records through the edition comparison by code ([chapter 8](08-crosscutting-concepts.md#no-model-on-the-value-path)). | [Chapter 10, "How the AI parts are tested"](10-quality-and-evaluation.md#how-the-ai-parts-are-tested) |
| Evidence that is found | The search over the commentary passages finds the sentences a question needs. | [Chapter 10, "Retrieval and cited answers"](10-quality-and-evaluation.md#retrieval-and-cited-answers) and [chapter 10, "Passage index"](10-quality-and-evaluation.md#passage-index) |
| A bounded agent | A model may decide to search again, at most twice (on the comparison arm: per attempt), within limits that code enforces and books that cap the spending. | [Chapter 10, "Agent and fixed retrieval"](10-quality-and-evaluation.md#agent-and-fixed-retrieval), [chapter 10, "Simple search and agent on the product page"](10-quality-and-evaluation.md#simple-search-and-agent-on-the-product-page) and [chapter 10, "Cost, tokens and latency"](10-quality-and-evaluation.md#cost-tokens-and-latency) |
| A route without a key | The Change Analyst starts and answers on one Mac with a local model, without a key and without cost. | [Chapter 10, "Local models"](10-quality-and-evaluation.md#local-models) |
| Evaluation apart from development | Test questions are frozen before a run, test material stays locked out of development, and model judges are measured against human ratings. | [Chapter 10, "Frozen questions and model judges"](10-quality-and-evaluation.md#frozen-questions-and-model-judges) and [chapter 10, "Human ratings"](10-quality-and-evaluation.md#human-ratings) |
| The result first | An answer begins with what changed, and the history stands folded below it. Whether a person without prior knowledge understands the page was not tested. | [Chapter 10, "Answers of the product page"](10-quality-and-evaluation.md#answers-of-the-product-page) and [chapter 10, "Looking up a change by hand and with TarifHub"](10-quality-and-evaluation.md#looking-up-a-change-by-hand-and-with-tarifhub) |

## Project goals and use cases

The project work set itself seven goals, Z1 to Z7, and two use cases, UC1 and UC2, in interim report 1. The interim reports are not part of the repository. The table gives each goal in the words with which the repository records it, where it was delivered, and whether it changed. Every change with its reason stands in [Changes since the interim reports](../method/changes-since-interim-reports.md).

| Goal | What the repository records under it | Delivered | Changed |
|---|---|---|---|
| Z1 | The intake "must read every eligible file into citable units without letting a parser decide a billing value" ([ADR-032](../adr/032-intake-parser-routing.md)); the passage index ([ADR-031](../adr/031-passage-index.md)). | [chapter 5](05-building-block-view.md#stores-and-manifests), [evidence](../evidence/2026-12-03-z1-passage-index.md) | Yes: the parser routing of ADR-032 was measured on four pages and not implemented; the handbook and the publication dates came on 20 December 2026 (rows Z-02, Z-04, Z-05). |
| Z2 | Named in one place: [ADR-030](../adr/030-change-analyst-api.md) calls the answer from the fresh ranking alone, with the follow-up search, "the comparison of goal Z2". | The request field `evidence: "search_only"` of the comparison arm ([ADR-030](../adr/030-change-analyst-api.md)) | The repository does not word this goal further. |
| Z3 | Whether a LoRA adapter improves structured extraction over the same base model (hypothesis H2, [ADR-034](../adr/034-change-extractor.md)). | An experiment outside the answer path: [chapter 4](04-solution-strategy.md#lora-beside-the-product), [chapter 10, "LoRA experiment"](10-quality-and-evaluation.md#lora-experiment) | Yes: no teacher model, fewer records than planned, H2 not decidable on this material (rows Z-13 to Z-15). |
| Z4 | "30 held-out questions over at least 8 change families", for three variants of the Change Analyst; "a deterministic run plus a variance sample". | [ADR-036](../adr/036-evaluation-data-and-judges.md), [chapter 10, "Frozen questions and model judges"](10-quality-and-evaluation.md#frozen-questions-and-model-judges) | Yes: 20 questions in 5 families; variant C ran with records of the regex arm (rows Z-18, Z-20, Z-21). |
| Z5 | "at least 20 answers rated blind by two people; Cohen's kappa; an LLM judge against human ratings". | [ADR-036](../adr/036-evaluation-data-and-judges.md), [chapter 10, "Human ratings"](10-quality-and-evaluation.md#human-ratings) | Yes: one human reference, the author's; a second person rated the same 20 answers only on 26 December 2026 (row Z-22). |
| Z6 | "Tokens, Latenz, Kosten je Modell und Variante; Fehlerkatalog nach Ursache; ausgeführtes Notebook". | The executed notebook in `notebooks/z6-change-analyst/`, [chapter 10, "Cost, tokens and latency"](10-quality-and-evaluation.md#cost-tokens-and-latency) | Delivered late, on 20 December 2026, with parts still open (row Z-25). |
| Z7 | A browser journey: "a person selects two editions of the Analysenliste and some positions, reads one brief and opens, from each claim, the right version and page of the BAG original" ([ADR-030](../adr/030-change-analyst-api.md)). | The console pages: [chapter 5](05-building-block-view.md#api-and-console), [chapter 6](06-runtime-view.md) | The answer of the product page is built by code since 20 December 2026 ([ADR-037](../adr/037-evidence-answer.md)). |
| UC1 | "one change brief for selected positions and two editions: the deterministic values before and after, the documented reason, the date from which the change applies, the open questions and a link to the BAG document, edition and page" ([ADR-029](../adr/029-change-brief.md)). | The change brief, the API and the console pages: [chapter 6](06-runtime-view.md#change-brief-for-two-editions) | No. |
| UC2 | Seeking missing evidence: an agent recognises "a gap in the evidence", runs "at most two further search rounds with read-only tools under a guardrail" and returns "either a completed answer or a precisely named evidence gap" ([ADR-026](../adr/026-commentary-evidence-search.md)). | The bounded agent: [chapter 4](04-solution-strategy.md#agent), [chapter 6](06-runtime-view.md#search-loops-and-their-limits) | An own loop with one search tool took the place of a framework and further tools (row Z-06). On the product page the agent decides only about searching. |

The rows named in the last column are rows of [Changes since the interim reports](../method/changes-since-interim-reports.md). The quotations of Z4, Z5 and Z6 come from that page, which cites interim report 1 by section.

## Stakeholders

| Who | What they need |
|---|---|
| A user of the tariff (the prompts and the rating guide of the project call this person a tariff analyst) | To see what changed for a position between two editions, to read what the BAG says about it, and to open each original. They must be able to tell an official value from a commentary sentence and from the output of a model. |
| The author, Erhan | He builds the system, approves each commentary sentence the product page shows, and rates answers. That one person does all three is a limit of the evidence; [chapter 11, "Limits of the evidence"](11-risks-and-limits.md#limits-of-the-evidence) states it. |
| A specialist with tariff experience | Rated 20 answers of the Z4 evaluation blind on 26 December 2026, as a second person beside the author ([second rating, in German](../evidence/2026-12-26-second-rating/README.md)). |
| The BAG | Publishes the originals. It takes no part in the project; the Change Analyst reads its public documents and changes none. |
| A reader of this documentation | May know nothing about tariffs. Needs to follow how an answer comes about, why it was decided so, and to find every record. |
| A person who starts the Change Analyst | Needs the steps, the routes and the variable names: [chapter 7](07-deployment-view.md). |

## Phases of the work

The work ran in four phases. Each has its own evaluation, and each stands in this documentation where the table says. The pull requests and commits of the steps are listed in [the project frame](../agents/cas-ai-engineering.md), whose list was last brought to the state of 20 December 2026.

| Phase | What was built | How it was evaluated | Where to read |
|---|---|---|---|
| 1. Goal, data and use cases | The goals Z1 to Z7 and the use cases; the import of dated editions from a manifest ([ADR-021](../adr/021-al-manifest-import.md)); the edition comparison and the workbook texts ([ADR-023](../adr/023-al-edition-comparison.md), [ADR-024](../adr/024-al-workbook-text.md)). | The comparison of the two editions of 2026, recorded with its counts ([edition comparison](../evidence/2026-10-30-al-edition-comparison.md), [workbook texts](../evidence/2026-10-30-al-workbook-text.md)). | this chapter, [chapter 3](03-context-and-scope.md), [chapter 4](04-solution-strategy.md#comparison-and-change-brief) |
| 2. Retrieval | Passages of the BAG commentaries, ranked by hybrid search, and cited answers of a model ([ADR-025](../adr/025-commentary-retrieval.md)). | Eight development cases, with the author's review of every answer ([retrieval](../evidence/2026-11-14-commentary-retrieval.md), [generation](../evidence/2026-11-15-commentary-generation.md)). | [chapter 4](04-solution-strategy.md#retrieval), [chapter 10, "Retrieval and cited answers"](10-quality-and-evaluation.md#retrieval-and-cited-answers) |
| 3. Agent | An agent that seeks missing evidence with one search tool, bounded in code, with spending protection ([ADR-026](../adr/026-commentary-evidence-search.md)). | Six frozen cases under three conditions, rated blind by the author ([comparison](../evidence/2026-11-21-phase3-E-comparison.md)). | [chapter 4](04-solution-strategy.md#agent), [chapter 10, "Agent and fixed retrieval"](10-quality-and-evaluation.md#agent-and-fixed-retrieval) |
| 4. Extension and experiments | An explicit coverage decision of the agent, explored and closed ([ADR-027](../adr/027-coverage-decision.md), [ADR-028](../adr/028-phase4-books.md)); the Change Analyst with its change brief, API, console pages and edition import ([ADR-029](../adr/029-change-brief.md) to [ADR-035](../adr/035-edition-import-section-reading.md)); the evidence answer ([ADR-037](../adr/037-evidence-answer.md)); beside the product, a LoRA experiment ([ADR-034](../adr/034-change-extractor.md)) and the evaluation on frozen questions ([ADR-036](../adr/036-evaluation-data-and-judges.md)). | One live repetition of the extension; a protected run on 20 frozen questions with four model judges and a human reference; the author's judgements of the product's answers. | [chapter 4](04-solution-strategy.md), [chapter 10, "Phase 4 extension"](10-quality-and-evaluation.md#phase-4-extension), [chapter 10, "LoRA experiment"](10-quality-and-evaluation.md#lora-experiment), [chapter 10, "Frozen questions and model judges"](10-quality-and-evaluation.md#frozen-questions-and-model-judges) and [chapter 10, "Answers of the product page"](10-quality-and-evaluation.md#answers-of-the-product-page) |

## Concepts of the module in this project

The topics below come from the module plan of the CAS AI Engineering (12 June 2025, section "Lerninhalte"), which is not in the repository. They stand in its order. The table says where each topic appears in this project or that it is not used, and names the record. Where the repository records no reason for a choice, the row says so. Usual names that the project's own pages do not use are marked as this chapter's classification.

| Concept | In this project | Record |
|---|---|---|
| Prompt engineering: zero-shot | Every prompt is zero-shot: none holds a worked example. On the local route a request may add the answer's schema, or an empty example of its form, to the system prompt, never a solved case. | The prompts in `tools/commentary_rag/generation.py`, `tools/commentary_rag/evidence_agent.py`, `tools/commentary_rag/agent_search.py`, `tools/commentary_rag/evidence_order.py`, `tools/commentary_rag/section_reader.py` and `tools/commentary_rag/change_extractor.py`; `tools/commentary_rag/local_provider.py` |
| Prompt engineering: chain of thought | No prompt that writes an answer asks for it. The requests to Claude let the model think on its own (`thinking` in `tools/commentary_rag/generation.py`). The nearest to it are two judges: the second check of the comparison arm names fixed steps before its verdict (copy the sentences, list their limits, ten checks, then the verdict), and the reasoning judge of Z5 writes its reasons before its verdicts. | [form_b_addendum.txt](../evidence/2026-12-16-judge-v2/bundle/wording/form_b_addendum.txt), `tools/commentary_rag/z4/z5_judge.py` |
| Prompt engineering: patterns | A narrow task and reader, a closed list of sources, passages marked as untrusted data, an explicit way to abstain, an answer schema. | `SYSTEM_PROMPT` and `ANSWER_SCHEMA` in `tools/commentary_rag/generation.py` |
| No-code GPTs | Not used. | |
| Retrieval models | BM25 and multilingual-e5, fused by rank. | [ADR-025](../adr/025-commentary-retrieval.md) |
| Chunking | One section on one page, at most 256 tokens; repaired after an error analysis, with figures before and after. | [retrieval](../evidence/2026-11-14-commentary-retrieval.md) |
| Evaluation of the retrieval | Development cases and, later, 76 search questions. | [retrieval](../evidence/2026-11-14-commentary-retrieval.md), [search questions, in German](../evidence/2026-12-25-search-questions/README.md); [chapter 10, "Retrieval and cited answers"](10-quality-and-evaluation.md#retrieval-and-cited-answers) |
| Generation models | Claude (`claude-opus-5-5`) and, on the local route, `qwen3.5:9b-q4_K_M`. | [ADR-025](../adr/025-commentary-retrieval.md), [ADR-033](../adr/033-local-models.md) |
| Prompt augmentation | Passages with identifier, edition and page as marked data; on the comparison arm also the checked facts of the change brief. | [ADR-030](../adr/030-change-analyst-api.md) |
| Evaluation of the whole RAG | 20 frozen questions, four judges measured against the author's ratings, and the same 20 answers rated by a second person. | [Z4 run](../evidence/2026-12-11-z4-primary-run.md), [second rating, in German](../evidence/2026-12-26-second-rating/README.md) |
| Beyond the basic pattern | The edition filter, the fused ranking and the agent's follow-up search; a reranker was measured and is not in use. Usual names, as this chapter's classification: metadata filtering (the edition filter), hybrid retrieval (the fused ranking), query rewriting in a loose sense (the agent's follow-up search), contextual chunk headers (the title of the section goes with every passage, the title of the chapter does not; [chapter 11](11-risks-and-limits.md) holds that limit), and parent-child retrieval as the nearest name for the import, which reads whole sections. | [ADR-025](../adr/025-commentary-retrieval.md), [ADR-026](../adr/026-commentary-evidence-search.md), [ADR-031](../adr/031-passage-index.md), [ADR-035](../adr/035-edition-import-section-reading.md) |
| Vector stores | First in memory, then PostgreSQL with pgvector, each with its reason. Similarity: cosine. HNSW is not used for the passages, because a few hundred are ranked exactly. | [ADR-025](../adr/025-commentary-retrieval.md) and [ADR-031](../adr/031-passage-index.md), Alternatives and Consequences |
| Foundations of generative AI | The project trains no architecture of its own. The difference between retrieval and chat models shows in the design: e5 finds, a chat model writes or decides, and each is evaluated on its own. | [chapter 4](04-solution-strategy.md) |
| Model merging | Not used. Fusing the LoRA adapter into its own base model for the export is not a merge of models. | [ADR-034](../adr/034-change-extractor.md) |
| Fine-tuning of the retrieval model | Assessed on 22 and 23 November 2026 and not done, because the material is too small: 40 passages, and with all commentaries of 2021 to 2025 44 eligible ones where 100 were proposed. | [feasibility](../evidence/2026-11-22-phase4-finetuning-feasibility.md), [older commentaries](../evidence/2026-11-23-phase4-older-commentaries-inventory.md), [training data](../evidence/2026-11-23-phase4-training-data-inventory.md) |
| Fine-tuning of a chat model with LoRA | The separate experiment Z3. | [ADR-034](../adr/034-change-extractor.md) |
| Quantisation | 4 bit, for the local models and for the base model of the training. | [ADR-033](../adr/033-local-models.md) |
| Synthetic training data | Not used: records written by a teacher model "add no independent evidence beyond the families of the split and need a paid budget". | [ADR-034](../adr/034-change-extractor.md), Alternatives |
| Agents | One agent with one tool. Its loop follows the ReAct pattern in substance: the model names what is missing, searches, reads the result and answers, with at most two searches per attempt. ADR-026 does not use that name; the classification is this chapter's. Several agents are not used. | [ADR-026](../adr/026-commentary-evidence-search.md), Alternatives |
| Tools: LangGraph, LlamaIndex | Not used: "new dependencies and orchestration for one tool and two rounds". | [ADR-026](../adr/026-commentary-evidence-search.md), Alternatives; row Z-06 of [Changes since the interim reports](../method/changes-since-interim-reports.md) |
| Tools: LangSmith | Not used. Traces go through OpenTelemetry in the form Phoenix shows. No reason against LangSmith is recorded. | [ADR-030](../adr/030-change-analyst-api.md) |
| Tools: RAGAS, TrueLens | Not used; no reason is recorded. Today's view (27 December 2026): the project measures against a human reference and shows when a judge accepts too much. | [ADR-036](../adr/036-evaluation-data-and-judges.md) |

## Sources

- Decisions: [ADR-021](../adr/021-al-manifest-import.md), [ADR-023](../adr/023-al-edition-comparison.md), [ADR-024](../adr/024-al-workbook-text.md), [ADR-025](../adr/025-commentary-retrieval.md), [ADR-026](../adr/026-commentary-evidence-search.md), [ADR-027](../adr/027-coverage-decision.md), [ADR-028](../adr/028-phase4-books.md), [ADR-029](../adr/029-change-brief.md), [ADR-030](../adr/030-change-analyst-api.md), [ADR-031](../adr/031-passage-index.md), [ADR-032](../adr/032-intake-parser-routing.md), [ADR-033](../adr/033-local-models.md), [ADR-034](../adr/034-change-extractor.md), [ADR-035](../adr/035-edition-import-section-reading.md), [ADR-036](../adr/036-evaluation-data-and-judges.md), [ADR-037](../adr/037-evidence-answer.md)
- Goals and what changed: [Changes since the interim reports](../method/changes-since-interim-reports.md)
- Steps, pull requests and evidence: [the project frame](../agents/cas-ai-engineering.md)
- Evidence named in this chapter: [edition comparison](../evidence/2026-10-30-al-edition-comparison.md), [workbook texts](../evidence/2026-10-30-al-workbook-text.md), [retrieval](../evidence/2026-11-14-commentary-retrieval.md), [generation](../evidence/2026-11-15-commentary-generation.md), [Phase 3 comparison](../evidence/2026-11-21-phase3-E-comparison.md), [fine-tuning feasibility](../evidence/2026-11-22-phase4-finetuning-feasibility.md), [Z1 passage index](../evidence/2026-12-03-z1-passage-index.md), [Z4 run](../evidence/2026-12-11-z4-primary-run.md), [second rating, in German](../evidence/2026-12-26-second-rating/README.md)

<!-- page-navigation-end:start -->

Previous: [TarifHub: documentation of the project work](../index.md) · [Contents](../index.md) · Next: [2. Constraints and inherited base](02-constraints-and-boundary.md)

<!-- page-navigation-end:end -->
