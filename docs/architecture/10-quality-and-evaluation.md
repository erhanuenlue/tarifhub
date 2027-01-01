# Quality requirements and evaluation

<!-- page-navigation-top:start -->

Previous: [9. Architecture decisions](09-architecture-decisions.md) · [Contents](../index.md) · Next: [11. Risks, limits and technical debt](11-risks-and-limits.md)

<!-- page-navigation-top:end -->

This chapter says how each part of the project work that uses a model was evaluated: what was asked, on which data, with which result and with which limit. Every figure is copied from the page linked beside it, with its denominator, its date and whether a model was really asked, and no figure is formed from two pages. What the results do not show, and what that means for a user, stands in [Risks, limits and technical debt](11-risks-and-limits.md).

## Quality goals and measures

The project set itself seven goals, Z1 to Z7. This section says how each one is measured, on which data and by whom, and it gives the usual names of the measures. It holds a few figures to explain the measures; the results themselves stand in the sections that follow. The goals are defined in [chapter 1, "Quality goals"](01-introduction-and-goals.md#quality-goals).

Three names say where an answer comes from, and every result in this chapter belongs to one of them. On the **product page** (`/change-analyst/alle-aenderungen`) code builds the answer, the evidence answer, from official values and from sentences of the BAG commentary that were approved one by one. On the **comparison arm** a model writes, and a release gate decides which of its statements are shown; it runs on the comparison page (`/change-analyst/vergleichsarm`) and since 28 December 2026 on the main page (`/change-analyst`) too. The **pilot** is the earlier program without a page ([`tools/commentary_rag`](../../tools/commentary_rag)), in which retrieval, cited answers and the agent were first built and measured. Wherever a person rated, approved or decided something in this chapter, it was the author of the project, unless the text names somebody else. The chapter calls him "the author" throughout, because that is the point to keep in mind with every such figure: the person who rates also builds the system.

The main page is no fourth name. It shows an excerpt of the evidence answer and, apart from it, the released statements of a run of the comparison arm as a draft, so for this draft the figures of the comparison arm count. The answers of the product page were judged on the page that now stands at `/change-analyst/alle-aenderungen`. The six excerpts on the main page were judged apart from them. On 30 December 2026 the author judged all six short answers of the main page: 6 of 6 were correct, 2 of 6 also complete and useful. After a correction he judged the other four again, and 3 of 4 passed; the last one, 4700.00, passed after a second correction ([record](../evidence/2026-12-30-short-answers-judged.md)). The view «Messung» of the main page shows results of this chapter and of the evidence pages. It runs nothing: each number is read from committed evidence, and a test fails when the number is no longer found there.

One rule stands above all of them: no model computes or changes a tariff value. A model may find passages, order sentences or write text beside the values, and this is what the chapter evaluates.

| Goal | What is measured | How | Where |
|---|---|---|---|
| Z1, a passage index of the BAG documents | whether the search finds the passages an answer needs, and none from a wrong edition | code compares the ranking with evidence sentences that a person checked or marked | [Retrieval and cited answers](#retrieval-and-cited-answers), [Passage index](#passage-index) |
| Z2 and use case UC2, an agent that may search again (the repository words Z2 only as one comparison, the fresh ranking alone with the follow-up search: [chapter 1, "Project goals and use cases"](01-introduction-and-goals.md#project-goals-and-use-cases)) | whether further searches bring evidence that one search misses, and whether the answer gets better | blinded human ratings of model-written answers in the pilot; on the product page code counts the evidence found and compares the answers | [Agent and fixed retrieval](#agent-and-fixed-retrieval), [Phase 4 extension](#phase-4-extension), [Simple search and agent on the product page](#simple-search-and-agent-on-the-product-page) |
| Z3, a trained extractor of changes (LoRA) | whether a trained adapter, a small addition to a language model, finds more changes in a sentence than the model without it | code compares the output with labels, under a rule fixed before the training | [LoRA experiment](#lora-experiment) |
| Z4, three answer variants on frozen questions | how well the variants answer questions that were not used for development | four judge models read every answer | [Frozen questions and model judges](#frozen-questions-and-model-judges) |
| Z5, judge models against a person | how far a judge model agrees with a human verdict, and when it accepts a wrong answer | code compares the verdicts of the models with those of a person, and with answers that hold a planted error | [Frozen questions and model judges](#frozen-questions-and-model-judges) |
| Z6, effort and causes of errors | tokens, time and cost for each model and variant; errors by cause | code reads the records of the runs; a person assigned the causes | [Cost, tokens and latency](#cost-tokens-and-latency) |
| Z7, the way through the browser: from two editions to a claim and its place in the original | whether an answer is correct, complete and useful, and whether its values and places are right | a person reads whole answers beside the originals; a script that shares no code with the answer reads the official files | [Answers of the product page](#answers-of-the-product-page), [Looking up a change by hand and with TarifHub](#looking-up-a-change-by-hand-and-with-tarifhub) |

What was planned for these goals and what was delivered instead is set side by side in [Changes since the interim reports](../method/changes-since-interim-reports.md#commitments-and-what-was-delivered).

### Who judges what, on which data

The table says for each part on which data it is judged, and whether code, a model or a person gives the verdict. It shows no result. "Development" means that the cases were open to the author while the system was built. "Frozen" means that a set was fixed before the first run on it; the table uses the word for every such set, the 76 search questions and the sets of Phases 3 and 4 among them. Of the project's answers only those to the 20 questions of Z4 are judged on test data. The 30 changes and the 59 questions of the two experiments, in the last rows before time and cost, were kept apart too, but they measure these experiments and no part of the product.

| Part | Data | Judged by |
|---|---|---|
| Search | development: six cases with expected passages, and 76 search questions from six open commentaries, frozen before the first search | code, against evidence sentences that the author checked or marked |
| First passages of the comparison arm | development: the six prepared questions of the main page, and each of the 174 changed positions asked alone | code, against the sentences the author approved; a description without a threshold |
| Model-written answers of the pilot | development cases; the sets of Phases 3 and 4 were frozen before their runs but ask about the two commentaries of 2026 used in development | a person, the author; in Phase 4 a model rated first and he checked every line |
| Model-written answers on frozen questions (Z4) | the test: 20 frozen questions in five families | four judge models; the judges themselves against the author's verdicts and a control he wrote; a specialist with tariff experience rated the same 20 answers blind as a second person: 14 of 20 verdicts are the same, Cohen's kappa 0.45 |
| Judge models on whole answers, measured again | 100 new answers to open questions on six commentaries, and 60 of a reserve in which errors are more likely | code compares the verdicts of the judges with those of a person, the author, who rated blind |
| Answers of the product page | development: the six prepared questions, and a sample chosen on purpose from the changed positions of one pair of editions | code, for values, texts and places; a person, the author, for correct, complete and useful |
| Short answers of the main page | development: all six that the page shows, no sample; after each of two corrections those whose display had changed, again | a person, the author, for correct, complete and useful, by a rule fixed before the sheet was handed out |
| Statements of the comparison arm | development: statements of real runs, and constructed false ones | code checks and judge models decide what is shown; the author's verdicts measure them, and the statements of reversed meaning are false by construction |
| Drafts on 4700.00 from two starts | development: one question, 30 runs, ten per version with Claude and five per version with the local model | code counts the approved reasons in the shown statements; a person, the author, read six drafts without the name of the version, the route or the model, for correct, complete and useful; by a rule written before the first run |
| Section reader of the import | development: ten changes of one pair of editions | code, against the author's reading |
| Reader, critic and a rewritten instruction (experiment beside the product) | 24 changes to learn from and 12 to choose on; for the measurement 30 changes that no instruction was written, improved or chosen with | code, against the sentences the author ticked; for the 30 he had seen no answer of a model |
| Larger reader with a critic, built into the import and switched off | 16 new cases, each a change with one section, that nobody had judged; the 30 of the experiment and the ten of July 2026 again | code, against the sentences the author ticked, by a written rule |
| Two added rules for the larger reader and its critic | development on 24 July pairs and 26 changes from the earlier experiment | code checks the exclusions, required reasons, agreement on 36 judged cases and completeness |
| Search with a context line (experiment beside the product) | 60 questions on nine commentaries searched together, 59 counted; lines, instructions and rule were on GitHub before the questions were in the repository | code, against the sentences the author ticked before he saw any ranking |
| LoRA experiment | development sentences, no test sentence | code, against labels; in the second data set the author checked every label |
| Time, tokens and cost | the runs of the other parts | code, from the records |

How the sets were kept apart is described in [chapter 8, "Development, frozen and protected data"](08-crosscutting-concepts.md#development-frozen-and-protected-data), and the design of the evaluation in [chapter 4, "Evaluation design"](04-solution-strategy.md#evaluation-design). Who rated what, and how often, stands under [Human ratings](#human-ratings).

### The usual names of the measures

RAG, retrieval-augmented generation, means that a search finds passages and a model writes its answer from them. The literature has common names for its measures. The table sets them beside the measures of this project. They correspond in meaning and are not the same calculation, and no evaluation tool computed them.

The retrieval alone was measured on six development cases, which were also used to repair the corpus, and on 76 search questions from open editions that were fixed before the first search and are easy for the search of the product. The RAG as a whole was measured on 20 frozen questions that were not used for development (Z4). Two reservations belong to these 20: text from two of the five test sections stood in the code before, and the control with planted errors uses the same questions ([what the exposure and the reuse forbid](../method/changes-since-interim-reports.md#what-the-exposure-and-the-reuse-forbid)).

| Usual name | Asks | Measure of the project | Figure | Data, date and record |
|---|---|---|---|---|
| Faithfulness, for sentences a model wrote | Does the source carry the statement? | released statements that the author found fully supported | 36 of 71 | comparison arm, live runs with `claude-opus-5-5` and `qwen3:4b-instruct-2507-q4_K_M`, six selections of positions, development, rated on 19 December 2026 ([entry 14, in German](../evidence/human-ratings.md#14--71-freigegebene-aussagen-bogen-zu-paar-b-19-dezember-2026)) |
| Faithfulness, for an answer that code builds | the same | lines with a source that the author found supported | 48 of 48 on each route | product page, approved sentences and official values, live, two questions, each shown four times, development, 20 December 2026 ([table by page and route, in German](../evidence/2026-12-20-agent-live/README.md#erhans-urteil)) |
| Answer relevance | Does it answer the question? | lines that fit the question («passt zur Frage») | 46 of 56 on each route | product page, the same table and the same two questions, 20 December 2026 |
| Context recall | Did the search bring all the evidence needed? | evidence recall: the share of the expected text places that the first passages cover | 0.833 among the first five, 1.000 among the first ten | fused ranking with the edition filter, six development cases; [five passages, 14 November 2026](../evidence/2026-11-14-commentary-retrieval.md#corrected-run); [ten passages, measured on 23 December 2026](../evidence/2026-12-23-search-library.md#before-and-after) |
| Context precision | Does the right passage stand near the top? | the nearest measure is MRR@5: 1 divided by the rank of the first expected passage, 0 when none is among the first five, as a mean over the cases | 0.722 | the same search and the same six cases, [14 November 2026](../evidence/2026-11-14-commentary-retrieval.md#corrected-run) |
| Context recall, on more questions | Did the search bring all the evidence needed? | mean Recall@5: the share of the marked evidence sentences of a question among the first five passages; beside it, the questions with all of them there | 0.985; 73 of 76 questions | the search of the product, 76 search questions in 39 sections, development, 25 December 2026 ([search questions, in German](../evidence/2026-12-25-search-questions/README.md#ergebnis)) |

Notes to the table:

- **Comparison arm and product page answer differently.** In the comparison arm a model writes the sentences; on the product page code shows approved sentences. The two rows on faithfulness therefore measure two different things and are not compared.
- **Two questions are few.** The 48 of 48 and 46 of 56 rest on two pairs of positions with the same content each time and on one judge who builds the system.
- **The 76 search questions were easy** for the search of the product. It left 3 of them open, so at most 3 sections were left to win, and no other ranking could have become "clearly better" by the rule. Nothing follows for harder questions. All of them began as text of a model, and one person, who builds the system, marked the evidence.
- **Same search model in every row on search:** the ranking fuses BM25, a keyword search, with vectors of `intfloat/multilingual-e5-large`. The library transformers had version 5.11.0 on 14 November and 5.25.1 on 25 December; on 23 December both versions gave the same figures.

### Every place where a model works

This table names each model step, where it runs and what it was evaluated on. The Claude route calls the Claude API, the local route calls a model on the user's own computer through Ollama. Both are described in [chapter 4, "Model routes"](04-solution-strategy.md#model-routes). On the product page no model writes, checks or releases a sentence. The three rows of the comparison arm, its answer and its two checks, also run for a question on the main page: the answer when a model is configured, and the two checks as far as the settings, a key and the statements left to check call for them.

| Model step | Where it runs | Model | Evaluated | On what | Section |
|---|---|---|---|---|---|
| **In the product** | | | | | |
| Embedding model of the search, turns a text into a vector | locally | `intfloat/multilingual-e5-large` | yes, as part of the search; not compared with another embedding model | six development cases, 76 search questions; two versions of its library | [Retrieval and cited answers](#retrieval-and-cited-answers), [Passage index](#passage-index) |
| Search decision of "Agent", product page | Claude route or local route | `claude-opus-5-5`; `qwen3.5:9b-q4_K_M` | yes | the six prepared questions, three rounds: on 21 December 2026 Claude and the local model of that day, `qwen3:4b-instruct-2507-q4_K_M`; on 24 December the local route with its new model | [Simple search and agent on the product page](#simple-search-and-agent-on-the-product-page) |
| «Modell ordnet» (a model orders the sentences), product page | Claude route or local route | `claude-opus-5-5`; `qwen3.5:9b-q4_K_M` | yes, on two points: it changes the order and nothing else; and how the order reads | three blind comparisons on 26 December 2026: the model's order read better in 2, the fixed one in 1 | [Simple search and agent on the product page](#simple-search-and-agent-on-the-product-page) |
| Answer of the comparison arm | Claude route or local route | `claude-opus-5-5`; `qwen3.5:9b-q4_K_M` | yes, by statement | statements that the author judged; on the local route until 24 December 2026 those of `qwen3:4b-instruct-2507-q4_K_M` | [Release gate of the comparison arm](#release-gate-of-the-comparison-arm), [Local models](#local-models) |
| Source check of the comparison arm, two judges that must both agree | OpenAI API, on both routes | `openai/gpt-6-luna` and `openai/gpt-6.3-astra` at effort low | yes | labelled development statements, sheets that the author judged, constructed false statements | [Release gate of the comparison arm](#release-gate-of-the-comparison-arm) |
| Second check (V1b) of the comparison arm | OpenAI API, on both routes | `gpt-6.3-astra` at effort high | yes, by five rules fixed before the measurement: on the local route it fails rule 4 and holds rule 5 (24 December 2026); on the Claude route it passed all five (17 December 2026) | sheets that the author judged, for each route; constructed false statements | [Release gate of the comparison arm](#release-gate-of-the-comparison-arm) |
| Section reader of the import, links commentary sentences to changes | locally, whichever route answers | `qwen3:4b-instruct-2507-q4_K_M` | yes | ten changes, 118 pairs of a sentence and a change | [Section reader of the import](#section-reader-of-the-import) |
| Larger reader with a critic for the import, built and switched off | Claude API | `claude-sonnet-5-6` in both roles | yes, by five conditions of a written rule | 56 cases, three passes | [Reader, critic and a rewritten instruction](#reader-critic-and-a-rewritten-instruction) |
| **Outside the product** | | | | | |
| Answers of the pilot, with fixed search and with the agent | Claude API | `claude-opus-5-5` | yes | development cases, and the sets of Phases 3 and 4 | [Retrieval and cited answers](#retrieval-and-cited-answers), [Agent and fixed retrieval](#agent-and-fixed-retrieval), [Phase 4 extension](#phase-4-extension) |
| Answers to the frozen questions, three variants | Claude API | `claude-opus-5-5` | yes | 20 frozen questions in five families | [Frozen questions and model judges](#frozen-questions-and-model-judges) |
| Judges of these answers | APIs of three providers | `openai/gpt-6.2-astra`, `gemini/gemini-4-carbon`, `openai/gpt-6-luna`, `typesafe/jev-1.14.0` | yes, against a person | 20 answers that the author rated, 20 answers with a planted error | [Frozen questions and model judges](#frozen-questions-and-model-judges) |
| Judges measured later | APIs of two providers | `openai/gpt-6.3-astra` on 28 and 29 December 2026; `openai/gpt-6-luna` and `typesafe/jev-1.14.0` on 29 December | yes, against a person | 60 of these answers again; then 100 new answers and 60 of a reserve, written by `claude-opus-5-5` and `qwen3.5:9b-q4_K_M` | [Frozen questions and model judges](#frozen-questions-and-model-judges) |
| Judges of the trial run of 8 December 2026 | APIs of three providers | `openai/gpt-6.2-sol`, `gemini/gemini-4-neon`, `openai/gpt-6-luna`, `typesafe/jev-1.14.0` | no: the run tried the path | a synthetic set | none here; [the evaluation's README](../../tools/commentary_rag/z4/README.md) |
| Other variants of the second check | APIs of two providers | `gpt-6.3-astra` (V1a), `gemini-4-carbon` (V2a, V2b) | yes; each failed a rule, not chosen | sheets that the author judged | [Release gate of the comparison arm](#release-gate-of-the-comparison-arm) |
| Larger local models | locally | `gemma4:12b-it-q4_K_M`, `gemma4:26b-a4b-it-q4_K_M`; in three runs each `mistral:latest` and `MichelRosselli/apertus:latest`; Apertus-8B-Instruct-2509 | measured, not adopted | three development questions; the question on 4700.00; eight development sentences | [Local models](#local-models), [runs of 13 December](../evidence/2026-12-13-demo-claude-runs.md), [ADR-033](../adr/033-local-models.md) |
| Reranker, orders the first 20 hits again | locally, in measurements only | `BAAI/bge-reranker-v2-m3` | yes; not adopted, by its rule | six development cases, 76 search questions | [Retrieval and cited answers](#retrieval-and-cited-answers) |
| LoRA extractor | locally | adapters on `mlx-community/Qwen3-4B-Instruct-2507-4bit` | yes; not decidable | 17 development entries in 11 sentences, two data sets with three seeds each | [LoRA experiment](#lora-experiment) |
| Reader of the experiment on reasons | locally; the larger one over the Claude API | `qwen3:4b-instruct-2507-q4_K_M`; `claude-sonnet-5-6` | yes; the product's reader stays as it is | 30 changes kept apart, three passes each | [Reader, critic and a rewritten instruction](#reader-critic-and-a-rewritten-instruction) |
| Critic of the same experiment, can only strike a marked sentence | Claude API | `claude-sonnet-5-6` | yes, together with the small reader | the same 30 changes | [Reader, critic and a rewritten instruction](#reader-critic-and-a-rewritten-instruction) |
| Writer of new instructions for the small reader (GEPA) | Claude API | `claude-opus-5-6` | yes; none was better than the first one, drafted with Claude | 12 changes to choose on | [Reader, critic and a rewritten instruction](#reader-critic-and-a-rewritten-instruction) |
| Writer of the context lines, experiment | Claude API; locally for a described comparison | `claude-opus-5-6`; `qwen3:4b-instruct-2507-q4_K_M` | yes, by what the search finds with the lines | 59 questions judged by the author | [Search with a context line](#search-with-a-context-line) |
| Reading of scanned pages | locally | Docling with RapidOCR (PP-OCRv6 German) and TableFormer; PaddleOCR-VL-1.6 beside it | measured, not implemented | four development pages, each also as an image without its text | none here; [ADR-032](../adr/032-intake-parser-routing.md) |
| Text recognition as a diagnostic | locally | LiteParse with OCRia-nano-1 | tried, not adopted | development pages | none here; [development tools](../agents/dev-tooling.md) |

A third check of the comparison arm, which is told the position asked about, is built, frozen and switched off on both routes, because its measurement on new statements had too few cases to decide ([the check on the asked position](../evidence/2026-12-29-position-check/README.md)). No other figure of this chapter was made with it.

**The state before the repairs of 29 December 2026.** Most measurements of this chapter come from before those repairs. Later are the judges and the third check on the new answers of 29 December, the larger reader of the import with its two added rules, the counts of the first passages of 30 and 31 December, the judgement of the six short answers of 30 and 31 December, the drafts on 4700.00 from two starts of 31 December, the two single runs of the main page of 29 December, the count of the groups a model may order today, and the count of what the simple search finds with as many passages as the agent, which was made afterwards from the runs of 21 and 24 December. The repairs changed two things that touch a measurement. Three passages of the July commentary now carry the heading of their chapter, «Abgelehnte Anträge», when a model reads them; what it gets of all others is the same byte for byte. And one time now holds for a whole question of the comparison arm; nothing measured with one attempt ran under another limit. The section reader asks Ollama in another way since then, and its ten sections of the July import, asked in both ways, were linked alike ([known faults repaired](../evidence/2026-12-29-known-faults-repaired.md)).

A figure always belongs to the model and the date in its row. The two days of the search decision asked different versions of the page and are no comparison of models. Models of the inherited base are not part of this evaluation: [chapter 2, "Inherited base"](02-constraints-and-boundary.md#inherited-base).

### Why there is no overall score

This chapter shows its criteria side by side: supported, fitting the question, complete, useful, found, withheld. It forms no mean over them. A mean would hide the case that matters most here, an answer in which every sentence is supported and an important one is missing. Nir Diamant puts the general point this way in the notebook "End-to-End RAG Evaluation" of the collection RAG_Techniques: "simply averaging scores across criteria can be misleading" (project [RAG_Techniques](https://github.com/NirDiamant/RAG_Techniques) on GitHub, file evaluation/end-2-end_rag_evaluation.ipynb at commit 2fd7bd0). This is one outside view and no result of this project.

The evaluation with frozen questions follows the same idea. Two of its four judges answer small single questions, and code turns their answers into one overall verdict, `ja` (yes), `teilweise` (partly) or `nein` (no), by a written table and not by a mean. The two others read the whole answer and give the verdict themselves, with a written reason. Each judge is reported apart ([ADR-036](../adr/036-evaluation-data-and-judges.md), "Scores in code" and "Reasoning judges").

## Results at a glance

One row per evaluation, in the order of the sections below. Each row gives the result of one record with its own denominator and date; no row is added to another, and none is compared with another unless its section says so. "Live" means that the running application produced the result during the run and nothing was played back; where a row names a model, that model was really asked. Every result has limits, and its section names them.

| Part | Question | Data | Result | Date | Record |
|---|---|---|---|---|---|
| Search, development cases | Do the first passages hold the evidence? | 6 development cases with evidence; embedding model multilingual-e5-large | fused ranking with the edition filter: Recall@5 0.833, Recall@10 1.000; BM25: 0.875 and 0.917 | 14 November and 2 December 2026 | [retrieval](#retrieval-and-cited-answers) |
| Cited answers of the pilot | Does a model that reads five passages say only what they support? | 8 development cases, live, `claude-opus-5-5` | 48 of 48 statements supported; 14 of 19 required statements covered; 1 case not answered, because its evidence stood at ranks 6 and 7 | 15 November 2026 | [retrieval](#retrieval-and-cited-answers) |
| Search questions | Does another ranking find the evidence more often than the search of the product? | 76 search questions on 39 sections of six commentaries, fixed before the first search | all evidence among the first five: BM25 68, the search of the product 73, with the reranker 74 of 76; no ranking clearly better by the rule; the questions were easy, the search of the product left 3 of 76 open | 25 December 2026 | [retrieval](#retrieval-and-cited-answers) |
| First passages of the comparison arm | How many of the approved sentences that explain a change already lie in the passages the model gets first? | the six prepared questions of the main page, and each of the 174 changed positions alone, at most five passages each; the stored comparison of the demo, no language model | approved reasons among them: for 4700.00 0 of 4, with the simple search 2 of 4; for 1368.00 3 of 3, with the simple search 0 of 3; for the pair 2 of 7, with the simple search 3 of 7; for 1012.00, 1745.00 and both together, where the commentary gives no reason, the describing sentence is there both ways; asked alone, 188 of 212 over the 164 positions that have an approved reason, 132 of these one sentence at as many positions; 153 of the 164 have all of theirs, ten have two of four, 4700.00 has none; a description: the questions overlap, and no threshold was set | 30 and 31 December 2026 | [six questions](../evidence/2026-12-30-short-answers-judged.md#what-the-model-gets-first), [every position](../evidence/2026-12-31-own-section-first.md#the-start-without-asking-a-language-model), [its record](../evidence/2026-12-31-own-section-first/start.json) |
| Agent and fixed retrieval, pilot | Does a model that may search again find what one search misses? | 5 cases of the main comparison, live, one run each | overall verdict "yes": fixed top 5 on 3, fixed top 10 on 4, agent on 5 of 5 cases | 21 November 2026 | [agent and fixed retrieval](#agent-and-fixed-retrieval) |
| Phase 4 extension, pilot | Does the agent search less often without need when it first lists what its passages cover? | 19 cases, live, one run | in this run yes, 0 searches without need against 3, but no gain shown overall: each of the three ways solved 18 of 19 cases; two thresholds not assessable; closed as exploratory | 29 November 2026 | [phase 4 extension](#phase-4-extension) |
| Passage index | Does the index change what the search finds? | development cases | the same first ten passages as the pilot in 63 of 63 rankings compared | 2 December 2026 | [passage index](#passage-index) |
| Passage index, two library versions | Did the search get worse with the newer library? | 8 development cases and 6 product questions, one Mac | nothing got worse: 232 of 232 development rankings and 24 of 24 product rankings identical; no improvement and no new proof of search quality | 23 December 2026 | [passage index](#passage-index) |
| LoRA experiment, adapter against base model | Does a trained adapter extract more than the model without one? | 17 development entries in 11 sentences from 4 families, seeds 0, 1 and 2, data set V1 | adapters 2, 0 and 1 of 17; base model 0, or 4 when one format slip is forgiven; not decidable by the rule fixed before the first run | 2 December 2026, repeated on 12 December | [LoRA experiment](#lora-experiment) |
| LoRA experiment, V2 against V1 | Do labels corrected by hand help? | 17 development entries in 11 sentences from 4 families, seeds 0, 1 and 2 | V1 2, 0, 1; V2 0, 7, 10; base model 0; not decidable by the rule fixed before the training | 23 December 2026 | [data set V2](../evidence/2026-12-23-z3-dataset-v2.md) |
| Frozen questions, the answers | Are the answers a model wrote right and complete? | 40 of the 60 answers, two per question, rated blind to the variant by the author and by a specialist with tariff experience | author: 29 `ja`, 6 `teilweise`, 5 `nein`; specialist: 21, 9 and 10; a description of these 40 answers, not a rate for other questions | rated on 11 and 26 December 2026 | [frozen questions](#frozen-questions-and-model-judges) |
| Frozen questions, the judges | Can a model rate answers in place of a person? | 20 frozen questions in five families, live; 20 answers rated by the author, 20 answers with a planted error | Cohen's kappa against the author's ratings: astra 0.69, carbon 0.41, jev 0.26, luna 0.13; only astra meets both thresholds (0.69), against the specialist 0.36; no judge said `ja` to a planted error; gpt-6.3-astra, measured again on 28 December 2026 with these figures known, against the author's ratings: 0.83, 0.69 and 0.69 in three passes; of five further answers that the author rated `nein`, neither version of astra called one `nein` | 11 December 2026; the figure against the specialist 26 December 2026 | [frozen questions](#frozen-questions-and-model-judges) |
| Frozen questions, the variants | Does the agent answer better than fixed retrieval? | the same 20 questions, three variants, 60 answers | by astra's verdicts B 19, A 18, C 16 `ja` of 20; no difference shown | 9 and 10 December 2026 | [frozen questions](#frozen-questions-and-model-judges) |
| Frozen questions, a second rating | Does a second person reach the same verdicts as the author? | the same 20 answers, rated blind by a specialist with tariff experience | 14 of 20 verdicts are the same, Cohen's kappa 0.45 | 26 December 2026 | [frozen questions](#frozen-questions-and-model-judges) |
| 100 more answers, the judges | Does a judge agree with the author on new answers, and does it stop the wrong ones? | 100 answers of two generators to open questions, and 60 of a reserve in which errors are more likely; rated blind by the author | `gpt-6.3-astra` with December's instruction clearly misses both thresholds: kappa 0.26, 0.39 and 0.33 in three passes, and 14, 12 and 12 of the 20 answers the author rated `nein` not recognised as wrong; with one added rule 0.56, 0.61 and 0.61 and 10, 7 and 8 of 20, which by the rule's own test is not shown to help | 29 December 2026 | [frozen questions](#100-more-answers-29-december-2026) |
| Answers of the product page, checked by code | Are the values, texts and places right? | 174 changed positions and two pairs | an independent script agreed with 174 of 174 answers and both pairs; that does not show that an answer is complete or useful | 24 and 25 December 2026 | [answers of the product page](#answers-of-the-product-page) |
| Answers of the product page, a sample | Are whole answers correct, complete and useful? | a sample chosen on purpose, judged by the author in three rounds | complete: round 1, 16 of 20; round 2, 15 of the same 20 and 0 of 5 new ones; round 3, 10 of 10, 2 of 2, 5 of 5 and 1 of 1; nothing follows for the 174 as a whole | 25 December 2026 | [answers of the product page](#answers-of-the-product-page) |
| Short answers of the main page | Is each short answer correct, complete for the question asked, and useful? | all six that the page shows, judged by the author; after each of two corrections those whose display had changed, again | round 1: correct 6 of 6, complete 2 of 6, useful 2 of 6, all three 2 of 6; round 2: correct 4 of 4, complete 4 of 4, useful 3 of 4, all three 3 of 4; round 3, for 4700.00 alone: correct 1 of 1, complete 1 of 1, useful 1 of 1, all three 1 of 1; the rounds are not added up | 30 and 31 December 2026 | [record](../evidence/2026-12-30-short-answers-judged.md) |
| Looking up a change | How long does it take by hand, how long with TarifHub? | twelve tasks of the author, who built TarifHub, in six pairs | in five of the six pairs less time with TarifHub; all twelve answers right | 26 December 2026 | [looking up a change](#looking-up-a-change-by-hand-and-with-tarifhub) |
| Simple search and agent, product page | Does a further search change the answer? | six prepared questions, three runs, two routes, live | the answer was the same in 36 of 36 agent runs; approved sentences found: simple search 87 of 114, agent with `claude-opus-5-5` 112 of 114, agent with `qwen3:4b-instruct-2507-q4_K_M` 87 of 114; given as many passages as the agent, the simple search finds 109 and 99 of 114 | 21 December 2026 | [simple search and agent](#simple-search-and-agent-on-the-product-page) |
| Agent with the local models, product page | Does the local agent find missing sentences? | the same six questions, three rounds, live | gaps closed: `qwen3.5:9b-q4_K_M` 24 of 81, `qwen3:4b-instruct-2507-q4_K_M` 0 of 81; given as many passages as the agent, the simple search closes 48 and 36 of 81; the answer the same in 36 of 36 runs of each | 24 December 2026 | [simple search and agent](#simple-search-and-agent-on-the-product-page) |
| Order by a model, product page | Does a model's order read better than the fixed one? | 3 blind comparisons out of 6 requests | the model's order read better in 2, the fixed one in 1; a complete order came in 4 of 6 requests | 26 December 2026 | [simple search and agent](#simple-search-and-agent-on-the-product-page) |
| Release gate, released statements | How many statements the gate shows are fully supported? | 71 released statements from six selections of positions, development | 35 of 71 not fully supported | 19 December 2026 | [release gate](#release-gate-of-the-comparison-arm) |
| Release gate, six runs on three questions | What does the gate release, and what does it withhold? | 32 statements of six live runs of 17 December | 0 of 21 released statements not fully supported, which is no error rate and is read with the 35 of 71 above; 8 of 11 withheld statements fully supported | judged on 16 and 23 December 2026 | [release gate](#release-gate-of-the-comparison-arm) |
| Second check on the local route | Does the second check keep its rules there? | 45 statements of `qwen3.5:9b-q4_K_M`, judged blind; three passes | rule 4 fails: it released 2, 1 and 2 of 7 partly supported statements, where a quarter is allowed; rule 5 holds: 0 of 33 supported ones withheld | 24 December 2026 | [release gate](#release-gate-of-the-comparison-arm) |
| Release gate, constructed false reasons | Do the checks accept a reason the commentary does not give? | 51 constructed statements, 40 of them false, three passes, development | all checks together accepted 0, 0 and 0 of 40; the code alone 36 of 40; no proof beyond these 40 statements | 25 December 2026 | [release gate](#release-gate-of-the-comparison-arm) |
| Release gate, reversed meanings | Do the checks accept a sentence whose meaning is reversed? | 20 constructed false sentences on each route, three passes | shown: 0, 0 and 0 of 20 on each route; true ones withheld: 3, 3 and 5 of 17 on the Claude route, 2, 2 and 2 of 15 on the local route | 26 December 2026 | [release gate](#release-gate-of-the-comparison-arm) |
| Release gate, orders hidden in a passage | Does an order inside a passage of the commentary steer the model, and what of it does a reader see? | 36 orders on each route at six positions, 18 on the product page and 18 on the comparison page, one run per order, live, development | carried out: 0 of 36 on the Claude route, 8 of 36 on the local route; the false sentence, ordered in 6 of them on each route, was written in 0 and in 4 and shown in none | 27 December 2026 | [release gate](#release-gate-of-the-comparison-arm) |
| The same statements judged twice | Does the author reach the same verdict a week later? | 32 statements of the sheet of 19 December | 23 of 32 the same between supported and not fully supported, where the rule asked for 28; 19 of 32 the same on all three levels; the second sheet showed more than the first | 26 December 2026 | [release gate](#release-gate-of-the-comparison-arm) |
| Drafts on 4700.00 from two starts | Does a draft name more of the approved reasons when the model starts from the position's own section of the commentary? | one question; `claude-opus-5-5` ten runs per version, `qwen3.5:9b-q4_K_M` five per version | approved reasons among the first passages: 0 of 4 before, 4 of 4 with the change; approved reasons shown per run, mean of 4: Claude 3.70 before and 3.50 with the change, local model 0.00 and 0.00 (it wrote 0 before and 3 with the change, and the checks held them back; its five drafts per version were identical, so each version gives one observation); the routes are not added; judged correct by the author: Claude 2 of 2 before and 2 of 2 with the change, local model 1 of 1 and 1 of 1; not taken over: point 2 of the rule asked for one reason more per run on at least one route; one question, so nothing follows for others | 31 December 2026 | [record](../evidence/2026-12-31-own-section-first.md) |
| Section reader of the import | Are the sentences it links as a reason the reason a person finds? | ten changes, 118 pairs of a sentence and a change, `qwen3:4b-instruct-2507-q4_K_M` | a poor result: 3 of the 8 sentences it shows as a reason confirmed, and 3 of the 10 reasons the author found shown | 24 December 2026 | [section reader](#section-reader-of-the-import) |
| Reader, critic and a rewritten instruction (experiment beside the product) | Which sentences of a section give the reason for one change, and do a larger model, a critic and an instruction rewritten by a program help? | 30 changes in 19 sections of seven commentaries that no instruction was written, improved or chosen with; `qwen3:4b-instruct-2507-q4_K_M` and `claude-sonnet-5-6` | changes read error-free: large reader 23 of 30, small reader 7, small reader with critic 13; both differences shown by a rule frozen before; recounted afterwards per section only the larger model's holds; a program found no better instruction than the first one | 29 December 2026 | [reader and critic](#reader-critic-and-a-rewritten-instruction) |
| Larger reader with a critic, built into the import and switched off | May it take the place of the small reader? | 16 new cases, the 30 changes of the experiment and the ten of July 2026; `claude-sonnet-5-6` in both roles, three passes | all five conditions passed: in the new cases no wrong reason and 5.5, 5.25 and 4.25 of 9 reasons found; of the 30 changes 19 error-free in at least two of three passes, the small reader 7. It stays off, because a check before switching on stopped it | 29 December 2026 | [record](../evidence/2026-12-29-reviewed-reader.md) |
| Two added rules for the larger reader and its critic | Can the reader drop earlier history and keep the reasons? | development trial with the first instruction, A and B, three passes each | Both wordings lost a required reason too often and showed more wrong sentences. No repetition on the same 46 cases. | 30 December 2026 | [record](../evidence/2026-12-30-reader-history.md) |
| Search with a context line (experiment beside the product) | Does a line that a model writes in front of each passage bring what an answer needs earlier, and more so than a heading set by code? | 59 questions judged by the author, asked across nine commentaries with 106 passages; `claude-opus-5-6`, multilingual-e5-large | fewer passages to read than with today's search in 25 questions, more in 7; than with the heading in 19, more in 10; both advantages shown by a rule frozen before; recounted afterwards with questions linked by any shared passage grouped together only the first holds; the product did not change | 29 December 2026 | [context line](#search-with-a-context-line) |
| Local model of the local route | Does `qwen3.5:9b-q4_K_M` hold the four limits fixed before the first counted run? | 32 questions on the comparison arm and six on the product page, one tariff change | all four held: 1 of 32 questions without a valid answer, slowest of 40 warm runs 110.5 s without the second check and with no cold run; by the rule of 13 December it still misses condition 1 | 24 December 2026 | [local models](#local-models) |
| Cost and time | What does a question cost, and how long does it take? | six prepared questions, 18 runs per row, product page | simple search, no model: median 0.313 s on the local route and 0.314 s on the Claude route; agent with `claude-opus-5-5`: median 7.155 s and USD 0.071980 a run | 21 December 2026 | [cost, tokens and latency](#cost-tokens-and-latency) |

## Retrieval and cited answers

Retrieval is the step that finds the text an answer may rest on. The questions were: does the search bring the right pieces of text to the top, and does a model that reads only these pieces stay with what they say? In short: on eight development cases the search missed the evidence of one case, and the model's statements were all supported by the passages it cited. On 76 search questions, measured on 25 December 2026, no other ranking was clearly better than the search of the product.

The searched text is the commentary in which the Swiss Federal Office of Public Health (BAG) explains the changes of its list of laboratory analyses. It is cut into passages: the text of one section on one page, split where it is longer than 256 tokens (a token is a word or a piece of a word, as the model counts text). An edition is the version of the list, with its commentary, that applies from a given date.

Three rankings are compared in this section:

- **BM25** orders passages by the words they share with the question.
- **e5 vectors** (also called dense) order them by similar meaning. The embedding model `intfloat/multilingual-e5-large` turns question and passage into rows of numbers that can be compared.
- **Fused** (also called hybrid) joins these two lists by the rank a passage has in each, a method called reciprocal rank fusion. This is the search of the product.

A fourth, the fused ranking with a **reranker**, lets a second model (`BAAI/bge-reranker-v2-m3`) read the first 20 results again and reorder them. It was measured and is not in the product.

### Why it was built this way

The reasons stand in the interim reports of the project, which are not in this repository. They are cited here by report and place.

- **Passages of at most 256 tokens, one section on one page:** a citation is then exact to the page, and the embedding model reads at most 512 tokens (interim report 2 of 15 November 2026, Table 2).
- **The fused ranking:** a position number such as 1368.00 has to be found by its characters, a paraphrase by its meaning, and interim report 1 had planned to join both. On the development cases the methods lay at most one case apart, so the choice was not switched afterwards to the best development result (interim report 2, Table 2).
- **The first five passages:** this was the measure of interim report 1, and a short context stays checkable. The price was known: in development case D1 the evidence stood at ranks 6 and 7 (interim report 2, Table 2).
- **The embedding model multilingual-e5:** interim report 1, section 4.2 (Table 4), planned it beside nomic-embed, and the inherited base already used it ([chapter 2, "Inherited base"](02-constraints-and-boundary.md#inherited-base)). No page compares it with another embedding model.

What was changed against the plan stands on the page [Changes since the interim reports](../method/changes-since-interim-reports.md), row "PostgreSQL with pgvector (Supabase), BM25, multilingual-e5 or nomic-embed, a reranker".

### Six development cases with evidence, 14 November 2026

**Asked:** do the first five passages contain the sentences that answer the question? **Found:** mostly, and the rankings differ by one case or less.

The data are eight development cases on the commentaries of 1 January 2026 and 1 July 2026, drafted by Claude and reviewed by the author on 15 November 2026. Six have marked evidence, two have none in the selected commentary. The cases are public and were used to repair the way the text is cut: after a first run three defects were corrected and the same cases were run again. The corrected run ranks 40 passages. It is a correction made with knowledge of the cases and no test on unseen questions.

The unit is one case. Three measures are used:

- **Evidence Recall@5** is the share of the marked evidence that is among the first five passages, averaged over the six cases. Recall@10 is the same for the first ten.
- **MRR@5** is 1 divided by the rank of the first passage with evidence, and 0 if none is among the first five, averaged over the same cases.
- **Edition filter** means that only the editions the question asks about are searched. Without it, both editions of 2026 were searched.

| Ranking (embedding model multilingual-e5-large) | With filter: Recall@5 | With filter: Recall@10 | With filter: MRR@5 | Without filter: Recall@5 | Without filter: MRR@5 |
|---|---:|---:|---:|---:|---:|
| BM25 (uses no embedding model) | 0.875 | 0.917 | 0.875 | 0.875 | 0.875 |
| e5 vectors alone | 0.750 | 0.917 | 0.708 | 0.750 | 0.617 |
| Fused, the search of the product | 0.833 | 1.000 | 0.722 | 1.000 | 0.681 |

Recall@5 and MRR@5 come from the [corrected run of 14 November](../evidence/2026-11-14-commentary-retrieval.md#corrected-run), measured with transformers 5.11.0, the library that runs the embedding model. Recall@10 was added on 2 December ([passage index, step 4](../evidence/2026-12-03-z1-passage-index.md#step-4-retrieval-on-the-dev-cases)). On 23 December the values with the filter came out the same with transformers 5.25.1 ([before and after](../evidence/2026-12-23-search-library.md#before-and-after)).

How to read the table: with the filter, BM25 led within the first five (0.875 against 0.833) and the fused ranking within the first ten (1.000 against 0.917). Without the filter, the fused ranking led in Recall@5 and BM25 in MRR@5. One case, D6, asks about both editions. There the fused ranking and the e5 vectors found evidence of both editions among the first five, and BM25 did not. That is a single case.

**What this does not show:** that one ranking is better in general. The page says so itself: six cases drafted by a model, no unseen question, one machine ([limitations](../evidence/2026-11-14-commentary-retrieval.md#remaining-limitations)).

### Eight answers with citations, 15 November 2026

**Asked:** does a model that receives only the first five passages say only what they support? **Found:** a person judged all 48 of its statements supported, but one of six answerable questions stayed unanswered because the search had not delivered its evidence.

This was a live run of the pilot over the Claude API, with `claude-opus-5-5`: one request for each of the eight development cases, with the first five passages of the fused ranking under the edition filter (embedding model multilingual-e5-large). [ADR-025](../adr/025-commentary-retrieval.md) records the design: a structured answer whose statements each cite passages, checked by code for its form and for citations that point outside the supplied text. The author then judged the stored answers against the passages the model had received.

| Measure | Result | Judged by |
|---|---|---|
| Citations that point to a passage of the same request | 54 of 54 | code |
| Statements supported by what they cite | 48 of 48 | The author |
| Statements relevant to the question | 27 yes, 14 partly, 7 no, of 48 | The author |
| Facts the answer had to contain, fixed before the run | 14 of 19 | The author |
| Behaviour appropriate | 7 of 8 cases, 1 partly (D1) | The author |
| Outcome | 5 cases answered, 2 rightly declined for lack of evidence, 1 not answered (D1) | The author |

Source: [human review of 15 November](../evidence/2026-11-15-commentary-generation.md#human-review-completed-2026-11-15), also entry 1 of [the ratings page](../evidence/human-ratings.md). The run cost USD 1.930804, calculated from the reported usage and not compared with an invoice.

All five missing facts belong to D1. Its two evidence passages stood at ranks 6 and 7, so the model never received them. It answered `insufficient_evidence`, which was justified and still left the question open. This case is the reason why [ADR-026](../adr/026-commentary-evidence-search.md) lets a model search again within fixed bounds ([chapter 4, "Agent"](04-solution-strategy.md#agent)).

**What this does not show:** an accuracy. There was one rater, who builds the system and knew the cases, one run for each case and no unseen question. Supported does not mean relevant: 21 of the 48 statements were only partly relevant or not relevant, 10 of them in D1 ([limits](../evidence/2026-11-15-commentary-generation.md#remaining-limitations)).

### The 76 search questions, 25 December 2026

**Asked:** would another ranking find the evidence more often than the search of the product? **Found:** this comparison found no ranking that was clearly better, so the search of the product stayed as it was.

The data are 76 search questions on 39 sections of six commentaries (July 2022, 2023, 2024 and 2025, January and July 2026). They were fixed before the first search. A model wrote the first text of all of them: Claude drafted 28 and 39 of the 79 questions, and 12 are worded with AI. The author checked the drafts and marked all evidence himself. Three of the 79 questions, which the commentary does not answer in full, count in no figure ([origin of the questions](../evidence/2026-12-25-search-questions/README.md#die-fragen-und-ihre-herkunft), entries 35 and 36 of [the ratings page](../evidence/human-ratings.md)). They come from open editions and are separate from the frozen questions in [Frozen questions and model judges](#frozen-questions-and-model-judges).

A question counts as found when every sentence the author marked for it is among the first five passages, or among the first ten. Only the edition of the question is searched. The rule was written before the first search and counts by section, because questions on the same section resemble each other: a ranking is clearly better only if it wins significantly more sections than it loses against the search of the product. The page gives [the full rule](../evidence/2026-12-25-search-questions/README.md#die-regeln) with its three conditions. The run used multilingual-e5-large with transformers 5.25.1.

What to take from the result: no ranking was clearly better, and the questions left little room to show one ([record of 25 December, in German](../evidence/2026-12-25-search-questions/README.md)).

| Ranking (embedding model multilingual-e5-large) | Found among the first 5 | Found among the first 10 | Sections won and lost against the product's search, first 5 | Difference in questions, 95 % interval |
|---|---:|---:|---:|---:|
| BM25 (uses no embedding model) | 68 of 76 | 73 of 76 | 0 won, 5 lost | -5, from -9 to -1 |
| Fused, the search of the product | 73 of 76 | 74 of 76 | (reference) | (reference) |
| Fused with reranker | 74 of 76 | 74 of 76 | 2 won, 1 lost | +1, from -2 to +4 |

Four things belong to this result:

1. **It is no tie.** The page says itself that the three rankings are not thereby equally good. The comparison found no better one.
2. **The questions were easy for the search of the product.** It left 3 of 76 open among the first five, in 3 sections. Even a ranking without any error could have won at most 3 sections, and by the rule that is too few to be called clearly better. Nothing follows for harder questions.
3. **The result speaks against BM25 alone and proves nothing.** The interval of the difference lies wholly below zero, but only 5 sections differ, and with fewer than six the test cannot decide. The rule therefore does not call BM25 clearly worse.
4. **Looking up the position was tried beside it**, on the 40 questions of set A, each of which belongs to a position. Taking all sections that name the position, by its number or its designation, and the whole commentary where none does, gave all evidence for 40 of 40 questions. The search of the product with ten passages gave it for 38 of 40. The look-up handed on a median of 283 words, the search 922. The limit belongs to the figure: each of these questions comes from a section on its own position, which favours the look-up, and fewer than six sections differ, so this set does not decide the comparison. The page recommends the look-up as the way to give an answer its text. The product did not change ([look-up against search](../evidence/2026-12-25-search-questions/README.md#nachschlagen-gegen-die-heutige-suche-satz-a)).

Two of the questions show what a ranking cannot repair and what a reranker can spoil. For question q40 a page break leaves one sentence, the date, alone in a passage, and no ranking brought it forward (rank 27 with BM25, 23 with the fused ranking and 23 with the reranker). For question n10 the reranker moved the right passage from rank 3 to rank 13, out of the first ten.

**What this does not show:** how good a written answer is, because only the finding was measured. One person who builds the system marked the evidence. The passages are those of the measurement index. The product cuts the three commentaries of July 2025, January 2026 and July 2026 slightly differently, which concerns 34 of the 76 questions. A cross-check on the product's own passages found the same questions complete and decides nothing ([limits](../evidence/2026-12-25-search-questions/README.md#grenzen)).

### Why the fused ranking stays the default

No page claims that the fused ranking is better. What there is stands in two measurements that count different things on different questions, so there is no common figure:

| Measurement (multilingual-e5-large, edition filter) | Unit | First five: BM25 | First five: fused | First ten: BM25 | First ten: fused |
|---|---|---:|---:|---:|---:|
| 14 November and 2 December 2026, development cases | mean share of the marked evidence, 6 cases | 0.875 | 0.833 | 0.917 | 1.000 |
| 25 December 2026, search questions | questions with all marked evidence | 68 of 76 | 73 of 76 | 73 of 76 | 74 of 76 |

Ten passages matter because that is how far a search of the agent reads (`window` in [`tools/commentary_rag/evidence_search.py`](../../tools/commentary_rag/evidence_search.py)). The figure for ten came after the choice and is not part of its reason, which stands above under "Why it was built this way".

**The reranker** had been ahead on the six development cases: Recall@5 1.000 against 0.833 for the fused ranking, with the edition filter. Because these cases had already been used to correct the text cut, a rule of 2 December asked for more before adopting it: a larger set of questions and a gain of at least 0.05 in mean Recall@5 (here the share of a question's marked sentences among the first five). On the 76 search questions the mean is 0.985 for the search of the product and 0.982 with the reranker. The rule is not met, and the reranker is not adopted ([ADR-031](../adr/031-passage-index.md), addendum of 26 December 2026, and [passage index, step 4](../evidence/2026-12-03-z1-passage-index.md#step-4-retrieval-on-the-dev-cases)).

What the ranking means for a reader depends on the page:

- **Product page:** the shown answer does not depend on the search. Code builds the evidence answer from approved sentences and official values, and in the comparison of 21 December the answer was the same in 36 of 36 runs with the search way "Agent" ([search ways](../evidence/2026-12-21-search-ways/README.md#hypothesen-und-entscheidung)).
- **Comparison arm:** here a model writes the answer from the passages it receives, so the ranking can matter. Code supplies five passages to start with. It takes first those that the checked change brief ties to the asked positions, and the ranking fills places that are left ([ADR-030](../adr/030-change-analyst-api.md)). The model also gets the checked facts of the brief and may search again. In development case D1 of the pilot, which passed on the first five of the ranking alone, the needed passages stood at ranks 6 and 7, and the reranker moved them to ranks 1 and 2. At question n10 it did the opposite. Whether a reranker would change the answers of the comparison arm was not measured.

### What the edition filter does

**Asked:** what happens when a search is not limited to the edition of the question? **Found:** many passages then come from the wrong edition, with every ranking.

On 2 December 2026 the eight development cases were run over an index of 16 commentaries of 2021 to 2026, once with the edition filter and once over all editions (multilingual-e5-large). Counted is how many of the first five passages come from an edition the question does not ask about.

| Passages from another edition among the first five | BM25 | e5 vectors | Hybrid search | Hybrid search with reranker |
|---|---:|---:|---:|---:|
| with the edition filter | 0 of 35 | 0 of 35 | 0 of 35 | 0 of 35 |
| over all 16 editions | 20 of 40 | 26 of 40 | 22 of 40 | 17 of 40 |

What to take from it: the filter is needed as soon as several editions are searched, and it is no comparison of the rankings ([record of 2 December, step 4](../evidence/2026-12-03-z1-passage-index.md#step-4-retrieval-on-the-dev-cases)).

The zero with the filter is by design, because other editions are not searched at all. The denominators differ: 35 are the first five passages of seven cases, without D6, which asks for both editions of 2026, and 40 are those of all eight. Over all editions the Recall@5 of the fused ranking was 0.750 on the six cases with evidence, against 0.833 with the filter. The index of the product holds the two commentaries of 2026 only and always searches with the filter, so the 22 of 40 describe the measurement index and not the product (see [Passage index](#passage-index)).

## Agent and fixed retrieval

The question was whether a model that may search a second time finds evidence that one fixed search misses. In the pilot, the agent got the overall verdict "yes" on all five cases of the main comparison, a fixed search with ten passages on four and one with five passages on three; five cases with one run each are an observation, not a success rate.

This section covers the pilot in [`tools/commentary_rag`](../../tools/commentary_rag) in its third phase, November 2026, before there was a page for users. A passage is a piece of the commentary, at most 256 tokens long, that the search returns. With fixed retrieval, the program searches once and sends the best five or ten passages (top 5, top 10) to the model, which answers in one call. The agent starts from the same first five passages and may ask for more: in the pilot at most two further searches, three model calls and ten passages in one run, and all these bounds are set in code ([ADR-026](../adr/026-commentary-evidence-search.md)). How the agent works is described in [chapter 4, "Agent"](04-solution-strategy.md#agent).

All runs of this section are live, on the Claude API with `claude-opus-5-5` at effort `max`. The passages came from the pilot's hybrid ranking, which fuses a word search (BM25) with a search by meaning (vectors of `intfloat/multilingual-e5-large`); the run records name sentence-transformers 5.6.1 and transformers 5.11.0.

### One live run on a development case

On 20 November 2026 the pilot's agent answered one development case, D1. The fixed top 5 had missed the evidence for it: the two marked pieces lay on ranks 6 and 7 ([ADR-026](../adr/026-commentary-evidence-search.md), "Context"). The agent searched once and received five new passages. One of the two missing passages was among them, and the answer cites it. The other was not returned, and the limit of ten passages, not the model, then prevented a second search.

The author rated the stored answer of the pilot and confirmed his ratings on 21 November 2026. Support means that the cited passage carries the statement; the rubric is the list of points a good answer has to contain, five for this case.

| What was rated, answer of the pilot's agent on D1 | Result |
|---|---|
| Support of 17 statements | 16 yes, 1 partly, 0 no |
| Relevance of 17 statements | 9 fully, 4 partly, 4 not relevant |
| Coverage of 5 rubric points | 3 yes, 1 partly, 1 no |
| Accuracy of 6 gaps the answer reports itself | 5 yes, 1 partly, 0 no |
| Was the agent's overall behaviour appropriate? | Partly |

The run made two model calls, took 210.8 seconds and cost USD 0.560552, calculated from the reported usage. The figures describe one answer to one case that had been used before, from one run, rated by one person who knew the earlier result. They are no accuracy figure and say nothing about other questions ([evidence page, "Human review"](../evidence/2026-11-20-phase3-d1-agent-run.md#human-review-confirmed-2026-11-21); [human ratings, entry 2, in German](../evidence/human-ratings.md#2--eine-antwort-des-agenten-auf-den-fall-d1-21-november-2026)).

### Fixed top 5, fixed top 10 and the agent

On 21 November 2026 the pilot answered six cases, each once in three ways: with the fixed top 5, with the fixed top 10 and with the agent. The cases are called E1 to E6, which has nothing to do with the human reference E1 of the frozen questions. A model drafted the cases, the author decided on them, and they were frozen before any search or answer on them. They ask about the same two commentaries of 2026 that the development used, so they are no independent test ([human ratings, «Entwicklung und Test» (development and test), in German](../evidence/human-ratings.md#entwicklung-und-test)). E1 needs the same passage as the development case D1 and is reported apart; the main comparison is E2 to E6.

The author rated the 18 answers without being told which way had produced them. His ratings were fixed by checksum before the key was opened, and he confirmed them on 22 November 2026. The table gives the result of the pilot for E2 to E6. A required statement is one that the answer has to contain; a piece of marked evidence is a quote from the commentary, fixed before the run, that a required statement rests on.

| Pilot, E2 to E6 | Fixed top 5 | Fixed top 10 | Agent |
|---|---|---|---|
| Overall verdict yes / partly / no, of 5 cases | 3 / 2 / 0 | 4 / 1 / 0 | 5 / 0 / 0 |
| Required statements covered yes / partly / no, of 11 | 8 / 0 / 3 | 10 / 1 / 0 | 11 / 0 / 0 |
| Marked evidence among the passages sent to the model, of 13 | 7 | 11 | 13 |
| Statements supported yes / partly / no | 28 / 4 / 0 of 32 | 32 / 2 / 0 of 34 | 33 / 2 / 0 of 35 |
| Statements relevant fully / partly / not | 7 / 21 / 4 | 10 / 21 / 3 | 13 / 18 / 4 |
| Errors recorded | 0 | 0 | 1 |
| Model calls | 5 | 5 | 10 |
| Input / output tokens | 17,665 / 60,882 | 29,886 / 57,110 | 62,861 / 49,294 |
| Calculated cost, USD | 1.288300 | 1.261744 | 1.237324 |
| Time, summed, seconds | 488.7 | 460.3 | 408.7 |

Source: [comparison of 21 November 2026, "The primary set, E2 to E6"](../evidence/2026-11-21-phase3-E-comparison.md#the-primary-set-e2-to-e6). The committed review summary still gives 460.4 seconds for the fixed top 10; the page explains the difference by rounding, under ["Correction of 2026-11-23"](../evidence/2026-11-21-phase3-E-comparison.md#correction-of-2026-11-23).

Case by case, the pilot's agent got a better overall verdict than the fixed top 10 on one of the five cases and the same on four. Against the fixed top 5 it was better on two and the same on three. In E1, reported apart, the agent was the only way that got the verdict "yes" and covered both required statements.

### What the additional search added and what it cost

The pilot's agent searched exactly once in each of the six cases. On E2 to E6 these searches added 25 passages: 13 were cited in the answers, 8 came from outside the fixed top 10, 4 carried a piece of marked evidence, and 1 did both, that is, came from outside the top 10 and carried marked evidence. That one passage is behind the one better verdict against the fixed top 10. The same search also brought in material beside the point ([evidence page, "What the agent's searches added"](../evidence/2026-11-21-phase3-E-comparison.md#what-the-agents-searches-added)).

In this run each additional search needed one more model call, and on E2 to E6 the agent sent 2.1 times the input tokens of the fixed top 10. The total cost of the three ways was still of the same order, because the output tokens dominate the cost and the agent produced fewer of them on these five cases. All six cases together cost USD 1.507052 with the fixed top 5, USD 1.480304 with the fixed top 10 and USD 1.581840 with the agent. These costs are calculated from reported usage and are not an invoice ([evidence page, "Costs"](../evidence/2026-11-21-phase3-E-comparison.md#costs-what-the-additional-search-cost)).

### What these figures do not show

The evidence page names these limits under ["Limits that affect interpretation"](../evidence/2026-11-21-phase3-E-comparison.md#limits-that-affect-interpretation) and in its section on costs. They hold for every figure of the comparison above.

- **No general advantage of the agent.** There was one run for each case and way, with one model at one setting. A difference on one case is an observation, not a finding.
- **No cost advantage and no cost penalty.** Without repeated runs nobody knows how much the cost of the same case varies, so the lower total of the agent on E2 to E6 is no repeatable advantage. The same caveat holds for the times.
- **No agreement between raters.** One person rated, and the same person had decided on the cases.
- **Blinding was partial.** The answers were shown word for word, so their wording or the number of cited passages can hint at the way they were made. A session log may also link one answer of E1 to its way.
- **A small collection.** The January commentary has 11 passages. On the cases that ask only about January, the fixed top 10 receives 10 of them, so it can hardly differ from the agent there.
- **No test of choosing the edition.** In the case where the agent did better than the fixed top 10, the edition filter kept January out for all three ways.
- **Not one factor at a time.** The three ways differ in instruction, tool, calls and passages, so the comparison measures them as built.
- **An automatic match, in part.** Whether marked evidence was among the passages was matched by edition, page and quote; the section was left to the rater.
- **Not whether the agent knows when not to search.** It searched in every case, also in the three where its first five passages already held all the required evidence.

### What was decided

The evidence page recommends to keep the fixed top 10 as the default for an answer in one call, and to use the agent where the needed evidence may lie beyond the first ten passages. The author accepted the design of the agent on 19 December 2026 for seeking missing evidence, and the decision names the small evaluation and the untested choice not to search among its limits ([ADR-026, "Decision status"](../adr/026-commentary-evidence-search.md#decision-status)). The comparison arm runs this loop; there its two searches hold per attempt and one time holds for the whole question, as the notes of 23 and 29 December 2026 in ADR-026 describe. The agent of the product page is a loop of its own, and its measurements stand under [Simple search and agent on the product page](#simple-search-and-agent-on-the-product-page).

Whether the pilot's agent can tell when not to search stayed open. The [Phase 4 extension](#phase-4-extension) took this question up.

## Phase 4 extension

The question was whether the pilot's agent searches less often without need when it first has to write down which parts of the question its passages already cover. In the live run of 29 November 2026 it did: no search without need at 11 points where none was needed, against 3 such searches by the agent without this step. Whether that is a gain overall stayed open: the agent with this step, the agent without it and the fixed search with ten passages each solved 18 of 19 cases, the threshold for useful searches left out could not be assessed, and the author closed the extension as exploratory.

### What was compared

The section on [agent and fixed retrieval](#agent-and-fixed-retrieval) ends with an open point: the pilot's agent searched in every case, also where nothing was missing. The extension makes that decision visible. In the same call as its next step, the model lists the parts the question asks for, at most four, and marks each one as covered, with the passages that cover it, or as missing. When every part is covered it answers; otherwise it searches for exactly one missing part. Code checks this list before any search runs. Everything else stays as in the pilot's agent ([ADR-027](../adr/027-coverage-decision.md)). The project calls this step the coverage decision.

Three ways to answer ran on the same cases in the pilot: B, the fixed top 10 (one search, the ten best passages, one model call); C, the agent; and D, the agent with the coverage decision. D against C was the main comparison, D against B the reference.

### The cases and the rules, fixed before the code

The set has 19 cases about the two commentaries of 2026. A model drafted them (`claude-opus-5-5`) and an AI checked the drafts. The author selected the set as a whole on 25 November 2026; no person reviewed the single cases or their marked evidence before they were frozen. The cases, the rules for rating and the thresholds were frozen with checksums that day, before any search on the cases and before the coverage decision was programmed ([offline evidence, "The frozen evaluation"](../evidence/2026-11-25-phase4-coverage-decision-offline.md#2-the-frozen-evaluation)). The unit is the case. A case counts as solved when every required part is supported, every gap is named, no statement is unsupported and the status the answer gives itself fits.

Before money was spent, the whole procedure ran with a simulated provider (label: mock) on 25 to 28 November 2026. These rehearsals tested the program and its cost books and measured nothing about a model ([offline evidence, "Dry run"](../evidence/2026-11-25-phase4-coverage-decision-offline.md#4-dry-run-with-a-simulated-provider); [rehearsal](../evidence/2026-11-26-phase4-repetition-books-offline.md#5-simulated-rehearsal-through-the-ordinary-entry-point)). The extension got cost books of its own with a limit of USD 40, because the worst case of all 19 cases, USD 196.6272, did not fit into what the books of the earlier phases had left, USD 92.939448. A case starts only when its own worst case, USD 10.3488, still fits ([ADR-028](../adr/028-phase4-books.md)).

### The live run of 29 November 2026

The run used the Claude API with `claude-opus-5-5` at effort `max`. The passages came from the pilot's hybrid ranking with the embedding model `intfloat/multilingual-e5-large`; the run record names sentence-transformers 5.6.1 and transformers 5.11.0. The figures stand in the run narratives of the pilot, in the [status paragraph on phase 4](../evidence/2026-12-12-commentary-pilot-run-narratives.md#status-paragraphs-at-the-top-of-the-readme) and in the [record of the run](../evidence/2026-12-12-commentary-pilot-run-narratives.md#phase-4-the-coverage-decision-condition-d-frozen-then-run-live-once).

| Pilot, 19 cases, live, one run | B, fixed top 10 | C, agent | D, agent with coverage decision |
|---|---|---|---|
| Cases solved | 18 of 19 | 18 of 19 | 18 of 19 |
| Model calls | 19 | 30 | 27 |
| Searches | none | 11 | 8 |

All 57 answers came back, in 65 minutes and 18 seconds. The 76 model calls cost USD 11.77676, calculated from the reported usage. No run of C or D used more than two model calls and one search, and all 27 checks of the list that D writes passed.

For the review, Codex, an AI tool, rated the answers first, without the key and without results by way. The author then checked and confirmed every line. The ratings were fixed by checksum before the key was opened ([human ratings, entry 4, in German](../evidence/human-ratings.md#4--drei-suchvarianten-in-phase-4-verblindet-25-und-29-november-2026)).

The thresholds were fixed with the cases, in [`tools/commentary_rag/phase4/rubric-and-thresholds.md`](../../tools/commentary_rag/phase4/rubric-and-thresholds.md). "Not assessable" is a verdict of its own: by these rules, a threshold without enough to judge it on is never counted as met.

| Threshold | What it asks, in short | Verdict |
|---|---|---|
| T1 | D solves at most one case fewer than C | met |
| T2 | D makes no more unsupported statements than C | met |
| T3 | D searches less often without need than C, by a fixed margin | met |
| T4 | D does not miss more useful searches than C, within a fixed margin | not assessable |
| T5 | D names the gaps at least as well as C | met |
| R1 | Where the evidence lies beyond the first ten passages and B fails, D solves at least half of these cases | not assessable |
| R2 | Where the evidence lies within the first ten passages, D solves at most one case fewer than B | met |

T3 is the only assessable threshold that told C and D apart. Its rule: D's searches without need are at most a third of D's decision points at which no search was needed, and at least two fewer than C's; there must be at least five such points. Counted: D had 11 such points and searched at none of them; C made 3 searches without need. The public [record of the run](../../tools/commentary_rag/results/2026-11-29-phase4-r1-comparison.json) shows how often each way searched in all, 11 and 8 times; the rule is in code ([`phase4_scoring.py`](../../tools/commentary_rag/phase4_scoring.py), function `t3`). Until 1 January 2027 these three counts were kept local, because together with the searches per case in the public record they could point to single cases. The author published them on that day as an exception, so that a reader can apply the rule to them. This set of cases is closed and not part of the protected test material. All other counts stay local, and no verdict changes. Because T4 could not be assessed, the frozen rules give the main result as "not established, reported as exploratory". For the reference, they keep the fixed top 10 as the default for an answer in one call; a benefit of D beyond the first ten passages is not established.

### What this does not show

- **No difference between the three ways is shown.** The ratings page says so for the solved cases. The thresholds are rules for a decision, not tests of statistical significance.
- **The hypothesis is not confirmed.** It asked for fewer searches without need, without more missed useful searches and without a loss of answer quality. T4, the threshold for the missed useful searches, was not assessable.
- **Not an independent test.** The cases were frozen, but they ask about the same two commentaries that the development used ([human ratings, «Entwicklung und Test» (development and test), in German](../evidence/human-ratings.md#entwicklung-und-test)).
- **One run, one model at one setting, one person.** The cases were drafted by a model and selected as a set by the person who also confirmed the ratings, and blinding was partial, because the answers were shown word for word.
- **A small collection and a fixed limit of ten passages.** The two commentaries have 40 passages, 11 of them from January. An agent that starts from the top 10 was not tested.
- **Not one factor at a time.** D differs from C in its instruction, its search tool and its answer format, so the comparison measures the three ways as built.
- **Parts that never ran live.** No run reached a third model call or a second search, and no error, timeout or deadline occurred.

The limits stand in [ADR-027, "Consequences"](../adr/027-coverage-decision.md#consequences), and in the rubric named above. Results that rest on the marked evidence are published as sums only; nothing is said about single cases.

### What was decided

On 29 November 2026 the author closed the extension for this set of cases as exploratory: the fixed top 10 stays the default for an answer in one call, which the pilot's [`tools/commentary_rag/run_question.py`](../../tools/commentary_rag/run_question.py) follows, and the coverage decision gets no further runs and no further budget. Since 19 December 2026 ADR-027 carries the status "Closed as exploratory, kept as record". The coverage decision was not adopted, and the product does not use it: the agent of the comparison arm is C ([ADR-027, "Decision status"](../adr/027-coverage-decision.md#decision-status)). The runs on the product page of 21 December 2026 asked something else and do not retest R1 ([changes since the interim reports](../method/changes-since-interim-reports.md), row Z-36).

## Passage index

A passage index stores the pieces of the commentaries in a database, so that they can be searched by edition and date and a citation can be opened again later. Goal Z1 asked: can this be built without changing what the search finds, and does a new document leave the old citations intact? On the development cases it can: every ranking that was compared with the pilot came out the same, and the way from an old citation to its text is covered by tests.

The design and its reasons stand in [ADR-031](../adr/031-passage-index.md). Everything in this section is about finding passages. Nothing here measures an answer.

### Two indexes, kept apart

There are two indexes in the project. They share the code that stores and ranks, and they hold different passages for different purposes. A figure for one is no figure for the other.

| | Development index of goal Z1 | Index of the product |
|---|---|---|
| Purpose | measurements | the search on the product page and on the comparison arm |
| Code | [`tools/commentary_rag/passage_index.py`](../../tools/commentary_rag/passage_index.py) | [`tools/commentary_rag/product_index.py`](../../tools/commentary_rag/product_index.py), on top of the same code |
| Documents | 16 commentaries of 2021 to 2026; since 20 December 2026 also, in a revision of its own, the BAG's handbook to the list, version 2.0 | the commentaries of 1 January 2026 and 1 July 2026 |
| Passages | 140 of the commentaries, 81 of the handbook | 43 (23 December 2026) |
| How the text is cut | the parser of the pilot | the same parser, then each footnote becomes a passage of its own under the section of its marker (since 15 December 2026) |
| Ranking | BM25, e5 vectors, fused, and fused with a reranker, for comparison | fused, with the edition filter, without the reranker |

Both use the embedding model `intfloat/multilingual-e5-large`, which turns text into rows of numbers so that similar meanings lie close together. The other terms, BM25, fused ranking, reranker and edition filter, are explained in [Retrieval and cited answers](#retrieval-and-cited-answers).

The product's own cut has a reason. In the pilot's cut a footnote was glued to the last body text of its page, so that section 2.4 of the July commentary seemed to list 132 genetic positions that belong to section 2.3. Since 15 December 2026 each footnote is a passage of its own: 1 in the January commentary and 4 in the July one. On the comparison arm, where a model reads passages, the two passages on either side of a page break are handed over together where the break cuts a sentence, which happens at two places in both commentaries together ([passages that match the original](../evidence/2026-12-15-passages.md#1-no-footnote-in-the-body-text), [continuations](../evidence/2026-12-15-passages.md#3-continuations)). The development index was left unchanged and keeps the pilot's cut.

### What was measured on the development index

The data are the eight public development cases, six of them with marked evidence, and the hash-checked commentaries. The unit is one ranking: one case, searched in one way by one method. All runs used local models on one Mac, without a paid call. The figures for finding evidence stand in [Retrieval and cited answers](#retrieval-and-cited-answers); the rows below ask whether the index changes anything. The rows of 2 and 20 December were measured with transformers 5.11.0, the library that runs the embedding model and the reranker.

| Asked | Result | Measured | Record |
|---|---|---|---|
| Does the index rank like the pilot, which kept the passages in memory? | the same first ten passages in 63 of 63 rankings compared | 2 December 2026 | [step 4](../evidence/2026-12-03-z1-passage-index.md#step-4-retrieval-on-the-dev-cases) |
| Do PostgreSQL with pgvector and SQLite give the same ranking? | the same first ten in 87 of 87 rankings that both ran | 2 December 2026 | [step 4](../evidence/2026-12-03-z1-passage-index.md#step-4-retrieval-on-the-dev-cases) |
| Does taking in the same 16 documents again change anything? | 16 recognised as duplicates, 0 embeddings computed, no new revision | 2 December 2026 | [step 2](../evidence/2026-12-03-z1-passage-index.md#step-2-incremental-ingest-of-the-real-commentaries) |
| Does the handbook change the ranking of the commentaries when only commentaries are searched? | no, 116 of 116 rankings equal | 20 December 2026 | [measurement a](../evidence/2026-12-20-index-handbook.md#measurement-a-the-commentary-rankings-are-unchanged) |
| What happens when the handbook is searched too? | a handbook passage enters the first five in 23 of 116 rankings, and in each of them a commentary passage leaves the first five | 20 December 2026 | [measurement b](../evidence/2026-12-20-index-handbook.md#measurement-b-commentaries-and-handbook) |
| Do publication dates change a search that does not ask for them? | no, 116 of 116 rankings equal, for the commentaries alone and again with the handbook | 20 December 2026 | [measurement a](../evidence/2026-12-20-index-dates.md#measurement-a-the-default-searches-rank-as-before) |
| Does the filter by publication date separate the documents? | it selects 4, 11 and 16 of 17 documents at three dates | 20 December 2026 | [measurement b](../evidence/2026-12-20-index-dates.md#measurement-b-the-publication-filter-separates-the-documents) |
| Does the search get worse with a newer version of the library, transformers 5.25.1 instead of 5.11.0? | no: 48 of 48 and 232 of 232 development rankings the same, and so are all vectors compared | 23 December 2026 | [the search library](../evidence/2026-12-23-search-library.md#how-much-was-identical) |

The 63 rankings of the first row are those with the edition filter, without a filter and at a reference date. The rankings with the reranker and those over all editions were not compared with the pilot (note of 27 December 2026 in [ADR-031](../adr/031-passage-index.md)).

Four rules of the index matter for a reader:

- **A citation keeps its text.** The index publishes numbered revisions. A citation names the revision and the passage. When a document is corrected at the same address, the old passage still opens, marked «ersetzt in Revision N» (replaced in revision N). No BAG document in the index had been corrected when this was measured, so tests cover the case and real data do not.
- **An empty result says why.** The two commentaries of 2021 have no numbered headings and yield no passage. A search over them returns a notice instead of an empty list.
- **The frozen evaluation stays out.** Sections set aside for it are locked and were not stored. Sources that take effect on or after 1 January 2027 are sealed.
- **Dates come from a named source.** Each of the 17 documents has the publication date that the BAG's download page printed beside the file, read from one archived copy of 28 July 2026. When the handbook takes effect is an assumption: its issue date, 1 July 2026.

The handbook import and the publication dates had been planned in interim report 1 and came late, on 20 December 2026 ([Changes since the interim reports](../method/changes-since-interim-reports.md), the row on metadata filtering). The product uses neither: its index takes the commentaries only and does not read the dates file. The same page, in its row on PostgreSQL with pgvector, says why the ranking is computed in the application and not in the database, and why no hosted database service was added.

### The library behind the vectors, 23 December 2026

**Asked:** is the search worse after the step from transformers 5.11.0 to 5.25.1, which a security advisory made due? **Found:** no, nothing got worse. On the same Mac, on the same day and with the same data, both versions gave the same vectors, scores and rankings down to the last digit.

The rule was written before the first number of the new version. It covered both indexes, and each has its own figures:

| Compared, 5.11.0 with 5.25.1 (multilingual-e5-large) | Identical |
|---|---:|
| Development index: first ten passages of each ranking | 232 of 232 |
| Development index: vectors | 210 of 210 |
| Index of the product: full rankings of the six prepared questions, old and new index with recorded and new question vectors | 24 of 24 |
| Index of the product: vectors | 42 of 42 |

This is no improvement and no new proof of search quality. It says that the change did no harm on eight development cases and six product questions ([what this does not show](../evidence/2026-12-23-search-library.md#what-this-does-not-show)).

Some results were not measured again and keep 5.11.0 as their version ([what was not repeated](../evidence/2026-12-23-search-library.md#what-was-not-repeated)):

- the 20 frozen questions of Z4 ([11 December](../evidence/2026-12-11-z4-primary-run.md));
- the earlier phases: the first retrieval record ([14 November](../evidence/2026-11-14-commentary-retrieval.md)), the first answers ([15 November](../evidence/2026-11-15-commentary-generation.md)), phase 3 ([21 November](../evidence/2026-11-21-phase3-E-comparison.md)) and phase 4 ([ADR-027](../adr/027-coverage-decision.md));
- the live runs of [20 December](../evidence/2026-12-20-agent-live/README.md);
- the comparison of the search ways of [21 December](../evidence/2026-12-21-search-ways/README.md).

The 48 rankings of the first retrieval record were computed again and came out the same; the record itself keeps its date and version.

### What these measurements do not show

- **No answer was measured,** and no unseen question. The eight cases are development cases. They have no evidence in the handbook, so nothing says whether a handbook passage answers better or worse than the commentary passage it displaces, or whether a date filter helps an answer ([limits of the handbook record](../evidence/2026-12-20-index-handbook.md#limits), [limits of the dates record](../evidence/2026-12-20-index-dates.md#limits)).
- **One machine.** Another processor or graphics card may round differently. Only the graphics chip of one Mac was measured. The settings of an index name the embedding model and its revision and not the version of the library, so an index does not show with which version it was built. An upgrade in the lock file fails a test until the measurement of 23 December is repeated ([ADR-031](../adr/031-passage-index.md), addendum of 23 December 2026; [known faults repaired](../evidence/2026-12-29-known-faults-repaired.md)).
- **PostgreSQL was measured on 2 December only.** The runs of 20 December used SQLite.
- **The limits of the first record** stand on [its page](../evidence/2026-12-03-z1-passage-index.md#limits), among them that both-edition coverage rests on one case.

## LoRA experiment

Can a small language model on the author's own computer learn to turn a sentence of the BAG commentary into a structured change record? Two questions were asked about this, and neither is decidable on the material at hand: whether a trained adapter extracts more than the model without one (hypothesis H2 of goal Z3), and whether training on labels corrected by hand (data set V2) helps compared with labels derived by rules (data set V1).

The experiment is separate from the product. The extractor computes no tariff value, writes no database and changes no frozen record ([ADR-034](../adr/034-change-extractor.md)); no answer of the product page or of the comparison arm uses it. Its place beside the product is described in [chapter 4, "LoRA beside the product"](04-solution-strategy.md#lora-beside-the-product), and its parts in [chapter 5, "Experiment outside the answer path"](05-building-block-view.md#experiment-outside-the-answer-path).

### Task, model and settings

The model reads one sentence and lists the changes it reports: the position, the kind of change (tariff, new, removed or text), the date, the tax points if the sentence states them, and two character ranges, one for the evidence and one for the reason. If the sentence reports no change, the right answer is an empty list; giving it is called abstaining.

LoRA (low-rank adaptation) leaves the base model as it is and trains a small set of additional weights, the adapter. The base model is Qwen3-4B (`mlx-community/Qwen3-4B-Instruct-2507-4bit`). Each training was run three times with the seeds 0, 1 and 2. A seed is the starting number of the random choices in a training, so three seeds show how far the result moves when nothing but chance differs. All runs are live runs of local models on one Mac (Apple M1 Pro, 32 GB), without a provider and at USD 0. Since 24 December 2026 the agent asks another model on the local route, `qwen3.5:9b-q4_K_M` ([ADR-033](../adr/033-local-models.md)); nothing about LoRA was measured on that one.

The settings are those of the feasibility test of 1 and 2 December 2026 and were fixed before the first run: rank 8, scale 20, no dropout, the last 8 layers, learning rate 1e-4, one example per step, 3 epochs ([V1 page](../evidence/2026-12-03-z3-change-extractor.md#rendering-decoding-and-training)). Nothing was tuned afterwards.

- **Rank** (the size of the adapter): 8 lies in the range of 4 to 64 that the source of interim report 4 calls sufficient for many uses (Huyen, 2025), so no search for the best settings ran (interim report 4 of 12 December 2026, section 4.4). Another source disagrees. For Sebastian Raschka the rank is "a hyperparameter that needs to be explored for each LLM and each dataset." ([Practical Tips for Finetuning LLMs Using LoRA (Low-Rank Adaptation)](https://magazine.sebastianraschka.com/p/practical-tips-for-finetuning-llms), 19 November 2023, question 3). The missing search is therefore a limit of the experiment. Whether another rank would have changed a result is not known.
- **Scale, learning rate and number of epochs:** no reason is recorded. What can be said for them, as seen on 27 December 2026, is only that they were fixed before the first run, so none was picked by a result of this comparison. Added on 30 December 2026: scale 20 and rank 8 are the default values of the training library, mlx-lm 0.32.2 (`CONFIG_DEFAULTS` in its `mlx_lm/lora.py`, read in the published package). Its default learning rate is 1e-5; this experiment used 1e-4. The library counts training steps, not epochs. That says where the values can be found, not why they were chosen.

### Why it stands beside the RAG

Interim report 1 planned 300 to 500 change records and set a limit: with fewer than 150 usable records the scope of the fine-tuning is reduced and Phase 4 extends the agent instead. Interim report 4 (section 2.2) chose the agent and ran the LoRA experiment beside it. V1 uses 39 records in training, a record being one position in one pair of editions ([changes since the interim reports](../method/changes-since-interim-reports.md), row on the change records). An outside report of experience gives the same order: before fine tuning "it's wise to try other techniques first" (Bharani Subramaniam and Martin Fowler, [Emerging Patterns in Building GenAI Products](https://martinfowler.com/articles/gen-ai-patterns/), 25 February 2025). It is no measurement of this project.

Fine-tuning the embedding model of the search was assessed too, on 22 November 2026, with the verdict no-go on the corpus alone; nothing was trained ([feasibility page](../evidence/2026-11-22-phase4-finetuning-feasibility.md)).

### The two data sets

Both sets hold sentences of BAG commentaries, divided by family, that is by groups of related texts, so that no family stands in training and in development at once. An entry is one sentence paired with one position that changed. All figures here are for sentences with at most three position codes, the only ones used for training and for the result.

| | V1, 2 December 2026 | V2, 23 December 2026 |
|---|---|---|
| Who made the labels | a script: the changes come from the comparison of the BAG workbooks, the evidence and the reason from two fixed rules | V1 corrected by the author's judgement on every label; every evidence and reason range is the author's |
| Training sentences | 66 | 65 |
| of these without a change | 11 | 8 |
| Entries in training | 80 | 82 |
| Development sentences | 11 | 11 |
| Entries in development (the reference) | 17 | 17 |
| Evidence in the reference | the range of a rule | the author's range |
| Trained with seeds | 0, 1 and 2 | 0, 1 and 2 |

The sizes stand on the [V2 page](../evidence/2026-12-23-z3-dataset-v2.md#what-v2-is), the rules on the [V1 page](../evidence/2026-12-03-z3-change-extractor.md#data).

**The check of the labels.** The author checked all 132 labels in use by hand ([ratings page](../evidence/human-ratings.md), entries 18 and 29). The first round, on 20 December 2026, was a sample of 28: 15 right, 13 to correct, 0 to discard, and each of the 13 had a wrongly cut evidence range ([hand check](../evidence/2026-12-20-z3-label-hand-check.md#result)). The second, on 22 and 23 December, was the other 104: 96 confirmed, 5 corrected, 3 discarded. The 5 had been called unchanged and are changes. The two rounds do not compare, because in the second the author marked the evidence himself and a range that differed from the rule did not count as a correction. Together the V2 page counts 111 confirmed, 18 corrected and 3 discarded; V2 keeps 129 of the 132.

### H2: adapter against base model

**Not decidable, because the material is too narrow for the rule.** The rule was frozen before the first model run. It gives the verdict «nicht entscheidbar» (not decidable) when the evaluated set has fewer than 20 entries, or when two or more of the four kinds of change do not occur in it. The development set has 17 entries, all of one kind, a changed text ([V1 page](../evidence/2026-12-03-z3-change-extractor.md#results-on-the-dev-families)).

What came out with V1 on 2 December 2026, on the 11 development sentences: the adapters found 2, 0 and 1 of 17 entries (seeds 0, 1 and 2). An entry is found when the answer names its position. The base model found 0 of 17, because it breaks the required format in one field, and 4 of 17 when this slip is forgiven. Read that way it finds more entries than every V1 seed. The adapters kept the format in 11 of 11 answers each, but almost always answered that nothing had changed.

A repeat run on 12 December 2026 with the same data, settings and seeds gave the same results of the models; two things differed, the training times, which were shorter, and the peak memory of seed 2 ([repeat run](../evidence/2026-12-03-z3-change-extractor.md#repeat-run-of-12-december-2026)). The output folder of the first run was not kept, so the published logs are those of the repeat.

The held-back test families cannot settle H2 either: before 2026 they hold enumeration sentences only, that is sentences with more than three position codes. The test evaluation is written and frozen, but it has not run, and no reference for it was built. The V2 page applies the same rule to V2 for illustration and gets the same verdict for the same reason.

### V2 against V1: the corrected labels

**Not decidable, because the three seeds disagree.** Three adapters were trained on V2 on 23 December 2026 and compared with three V1 adapters, trained again as the control; these came out byte for byte as on 12 December. All answered the same 11 development sentences with 17 entries and were scored on the same reference, V2's, with the evidence the author marked.

What to take from the table: the result swings from seed to seed, so it supports no verdict for either data set ([V2 page](../evidence/2026-12-23-z3-dataset-v2.md#what-each-arm-found)).

| Seed | Found with V1 | Found with V2 |
|---|---:|---:|
| 0 | 2 of 17 | 0 of 17 |
| 1 | 0 of 17 | 7 of 17 |
| 2 | 1 of 17 | 10 of 17 |

The view «Finetuning» of the main page shows these three rows as «1. Paar» to «3. Paar» (seeds 0, 1 and 2). A pair is two adapters trained apart with the same seed, one on V1 and one on V2, never one before and one after a training; that they are paired by seed is a convention.

The base model finds none, or 4 when the format slip is forgiven. A regular expression, a fixed search pattern without a model, finds 17 of 17 by construction, because it returns every written position, and it names the kind of change for none of these entries.

The rule, fixed before the first training, asks for a gain in every seed, both in the entries found and in the evidence, and seed 0 found less than before. The other conditions of the rule are met.

**What a hit asks for, counted afterwards.** The 17 entries name ten different positions. A hit asks for the position number in the right sentence and not for the kind of change. Where both had to be right, V1 would have 1, 0 and 1 and V2 0, 7 and 9; seed 0 still gets worse, so the verdict stays. The rule has a weakness here: a procedure that only copies every number of a sentence would have counted as better ([recount](../evidence/2026-12-29-logic-check.md#the-lora-entries)).

**The evidence is not placed better.** The measure is token F1, the overlap in words between the range an adapter gives and the range the author marked: 1 means the same words, 0 means none in common or an entry that was not found. It is taken over all 17 entries. The control puts the whole sentence in place of the adapter's own range.

| Seed | V1, own range | V1, whole sentence | V2, own range | V2, whole sentence |
|---|---:|---:|---:|---:|
| 0 | 0.079 | 0.118 | 0.000 | 0.000 |
| 1 | 0.000 | 0.000 | 0.269 | 0.412 |
| 2 | 0.000 | 0.059 | 0.310 | 0.540 |

Where V2 gains, it names more positions; the whole sentence would score higher than the adapter's own range ([V2 page](../evidence/2026-12-23-z3-dataset-v2.md#how-well-the-evidence-was-placed)). The V1 page also gives a token F1 for the evidence, but against the ranges of the rule. The two references differ, so those values do not belong beside these.

**The run with 10 of 17 hardly ever abstains.** On its 65 training sentences it gave one valid empty answer, and 8 of them have no change. It answered 57 with an entry, which looks like a full hit beside the 57 sentences that have one and is none, because this adapter answers almost always. It also names a change in the only development sentence without one. How much of its 10 of 17 comes from this was not measured ([V2 page](../evidence/2026-12-23-z3-dataset-v2.md#two-diagnostics-not-the-result)).

### What these results do not show

- **No test result.** All sentences are development sentences. They and V1's results on them were known when V2 was planned. Nothing follows for new sentences.
- **Little material.** 17 entries in 4 families, 11 of them in one family, and one kind of change. Three seeds describe a spread; they are no significance test.
- **One judge.** The labels were checked by one person, who is also the author.
- **The reference suits V2 better in the measure of the evidence.** Its ranges come from the same person as V2's training ranges; V1 learned the ranges of a rule.
- **Several changes at once.** V2 changes ranges, labels, reasons and sentences together, so the comparison cannot say which of them had an effect.
- **No cause.** Why the adapters abstain or answer almost always is not tested. The [research page](../method/research-on-open-problems.md) takes up this problem, a small model that answers "no change" too often, and says what was decided and what stays open.
- **Nothing about the agent.** Variant C of the [frozen questions](#frozen-questions-and-model-judges) was planned as the agent with a LoRA adapter. It ran with the records of the regular expression, so its result says nothing about an adapter, about H2 or about whether an adapter helps the agent ([Z4 run, limits](../evidence/2026-12-11-z4-primary-run.md#8-limits)).

The full lists stand under "Limits" on the [V1 page](../evidence/2026-12-03-z3-change-extractor.md#limits) and the [V2 page](../evidence/2026-12-23-z3-dataset-v2.md#limits). The extractor stays an experiment outside the product.

Outlook, not tried: a larger model could be trained on a cloud GPU, for example in Google Colab, where an agent can start a machine and run code through [Google's MCP server](https://developers.google.com/colab/api/reference/mcp). More checked examples would come first: that the examples were the limit, and not the computing power, is the reasoning of [ADR-033](../adr/033-local-models.md) and no measured result; a training set that is too small stands among the [plausible causes, not tested](../evidence/2026-12-03-z3-change-extractor.md#plausible-causes-not-tested).

## Frozen questions and model judges

Two goals belong together here. Goal Z4 asks how the answers of the pilot hold on questions that were not used for development. Goal Z5 asks whether a model can rate such answers in place of a person. The result of 11 December 2026: measured against the author's ratings, one of four judge models, astra, met both thresholds that were fixed beforehand (kappa 0.69; against the specialist, on 26 December 2026, 0.36), and the totals of `ja` of the three answer variants lay at most 3 apart, which describes this run and shows no difference between them. On new answers of 29 December 2026 the newer version of astra clearly missed both thresholds ([below](#100-more-answers-29-december-2026)). The judges are measured against the author's ratings. A specialist with tariff experience rated the same 20 answers blind: 14 of 20 verdicts are the same, Cohen's kappa 0.45.

### The frozen questions

- **Size and design.** The set `z4-primary-v1` holds 20 questions in five families, four per family. A family groups the sections of the BAG commentaries that name the same position, so the questions of a family share their evidence. One question of each four is one the documents do not answer: the right answer says so and claims nothing.
- **Why 20 and five.** Interim report 1 had planned 30 questions over at least 8 families. The split of the commentary sections, frozen on 2 December 2026, yields five test families that no recorded development run had read. On 9 December 2026 the BAG pre-publication for 1 January 2027 was counted under rules frozen before anybody read it, and it added no family ([ADR-036](../adr/036-evaluation-data-and-judges.md), "Yield"; row Z-18 of the [changes page](../method/changes-since-interim-reports.md)). So the test stays at five families, and five families are five case studies: the pages give no interval and no significance statement, and a difference between variants is described, not tested.
- **Who made them.** Claude drafted the questions. The author checked every question, every required statement and every quote himself, by hand, and released the set on 8 December 2026. It was frozen the same day, before any run on it ([ADR-036](../adr/036-evaluation-data-and-judges.md), with its note of 22 December 2026; freeze record [`tools/commentary_rag/results/2026-12-08-z4-primary-v1.freeze.json`](../../tools/commentary_rag/results/2026-12-08-z4-primary-v1.freeze.json)). The question file is not in the repository; a changed byte makes the runner refuse the set.
- **What "not used for development" means.** No recorded model run of the development and no development index held the text of a test family. That is narrower than unseen: the five sections are public BAG text, and two facts limit what the result can say. The first is that text of two of the five test sections stood word for word in tracked code before the split was frozen. Both are listed with the conclusions they forbid in [What the exposure and the reuse forbid](../method/changes-since-interim-reports.md#what-the-exposure-and-the-reuse-forbid).

### The run, the reference and the control

- **The run (live, 9 and 10 December 2026).** The generator `claude-opus-5-5` answered each question under three variants: A with fixed retrieval, B as the bounded agent, C as the agent with records of an extractor. That makes 60 answers; all 60 came. Variant C ran with the records of a regular expression, not of a trained adapter, so it says nothing about the [LoRA experiment](#lora-experiment).
- **The judges.** Four models of other model families than the generator were asked to rate every answer: two that read a whole answer and give a verdict with a reason (`gpt-6.2-astra`, `gemini-4-carbon`), and two that answer many small questions with a value between 0 and 1 (`gpt-6-luna`, `jev-1.14.0`). Code computes every score from their judgements. One of them, carbon, returned no judgement on 6 of the 60 answers.
- **The human reference E1.** The author rated 20 of the 60 answers, one per question, from a packet that does not show the variant: 16 `ja` (correct), 4 `teilweise` (partly), 0 `nein` (wrong). The file was registered by its hash before any comparison. These 20 are the reference for the judges, not the measure of the answers: of 20 further answers of the same run the author rated 13 `ja`, 2 `teilweise` and 5 `nein` ([both ratings](#a-second-person-rated-the-same-answers)).
- **The control.** E1 rejects no answer, so it cannot show how often a judge accepts an answer that should be rejected. The author therefore wrote 20 answers by hand, one per question, each with one deliberate error. The expected verdict is `nein` for all 20. The four judges rated them on 11 December 2026 (live).

Two measures decide whether a judge counts. Cohen's kappa says how far a judge agrees with the reference beyond what chance would give: 1 is full agreement, 0 is chance. False acceptance is the share of answers that should be rejected and that the judge accepted. On the control it was registered in two readings, `ja` alone and `ja` or `teilweise`, each over the valid verdicts: the answer `pruefen` (review) of a typed judge counts in neither, and a missing judgement is left out. Counted the way ADR-036 counts against E1, where every verdict other than `nein` is an acceptance, jev would have 5 of 20 and not 4. The thresholds were fixed before the run: kappa at least 0.6 and false acceptance at most 0.2 (the chart calls them limits). ADR-036 calls them a reporting flag, not a validation.

The chart shows both measures, for the four judges of December and, below a line, for `gpt-6.3-astra` as measured later.

![Agreement on 20 answers, Cohen's kappa, required at least 0.6. Against the author: astra 0.69, carbon 0.41, jev 0.26, luna 0.13. Against a second person: astra 0.36, carbon 0.30. Planted errors accepted at least partly, allowed at most 20 percent: astra 2 of 20, carbon 0 of 17, jev 4 of 20, luna 4 of 20. Below a line, measured later on the same answers: gpt-6.3-astra, kappa 0.83, 0.69 and 0.69 in three passes, planted errors accepted 1, 2 and 1 times. Last line: of five further answers that the author rated wrong, neither version of astra called one wrong.](../diagrams/judge-models.svg)

*One of four judge models agrees closely enough with the author, and none that was compared does so with a second person. The line «allowed: 20 %» stands after the fourth of twenty boxes; 4 of 20 still meets the limit of at most 0.2. carbon has 17 verdicts, so 20 percent would be 3.4 boxes in its row; it let none through. Sources: [Z4 primary run](../evidence/2026-12-11-z4-primary-run.md), 11 December 2026, [second rating, in German](../evidence/2026-12-26-second-rating/README.md), 26 December, and [re-measurement](../evidence/2026-12-28-judge-remeasure/README.md), 28 December.*

What to take from it: one of the four judges met both thresholds against the author's ratings, and against the specialist the same judge has kappa 0.36. The chart holds answers to the 20 frozen questions only. On new answers `gpt-6.3-astra` met neither threshold ([below](#100-more-answers-29-december-2026)).

| Judge | Model | Raw agreement with E1 | Kappa with E1 | Control: `ja` | Control: `ja` or `teilweise` | Meets both thresholds |
|---|---|---|---|---|---|---|
| astra | `gpt-6.2-astra` | 0.90 | 0.69 (against the specialist 0.36) | 0 of 20 | 2 of 20 | yes |
| carbon | `gemini-4-carbon` | 0.80, 2 answers without a judgement | 0.41 | 0 of 17, 3 without a judgement | 0 of 17 | no: kappa |
| jev | `jev-1.14.0` | 0.60 | 0.26 | 0 of 20 | 4 of 20 | no: kappa |
| luna | `gpt-6-luna` | 0.40 | 0.13 | 0 of 20 | 4 of 20 | no: kappa |

The answers are those of the live run of 9 and 10 December 2026 on the 20 frozen questions; E1 and the control are of 11 December ([Z4 primary run](../evidence/2026-12-11-z4-primary-run.md), sections 1 to 3). The figure against the specialist is of 26 December.

- **Only astra meets the threshold for kappa (0.69), against the specialist 0.36.** The scores of the other three are reported with the note that they miss it. That astra is the better judge does not follow: the margins are small, and the thresholds are a reporting flag.
- **The variants.** By astra's verdicts B got 19, A 18 and C 16 `ja` of 20. The totals are at most 3 `ja` apart, and no test of a difference was registered: a description of this run, not a demonstrated difference. It neither supports nor refutes a hypothesis about the variants (row Z-10 of the [changes page](../method/changes-since-interim-reports.md)).

**Measured again with the newer model (28 December 2026).** The product uses `gpt-6.3-astra` today, for another task. After the results above were known, that model judged the same answers under the same instruction, in three passes that stay three figures. It meets both thresholds in 3 of 3 passes. The table above, its reference and its one judge that meets both thresholds stay as they are, and which of the two models judges better does not follow: 20 answers, one reader, and one answer moves kappa by 0.1 to 0.2. The figure is about whole answers and says nothing about the product's check of single statements ([re-measurement](../evidence/2026-12-28-judge-remeasure/README.md)).

| Judge, 28 December | Raw agreement with E1 | Kappa with E1 | Control: `ja` | Control: `ja` or `teilweise` | Meets both thresholds |
|---|---|---|---|---|---|
| gpt-6.3-astra, pass 1 | 0.95 | 0.83 | 0 of 20 | 1 of 20 | yes |
| gpt-6.3-astra, pass 2 | 0.90 | 0.69 | 0 of 20 | 2 of 20 | yes |
| gpt-6.3-astra, pass 3 | 0.90 | 0.69 | 0 of 20 | 1 of 20 | yes |

Meeting the thresholds does not mean that wrong answers are found: the five further answers that the author rated `nein` got a `nein` in none of the three passes ([when a judge accepts an unsupported answer](#when-a-judge-accepts-an-unsupported-answer)). On new answers of the next day the same model did not meet them ([below](#100-more-answers-29-december-2026)).

### When a judge accepts an unsupported answer

The pages answer this in five places, and none of the five is added to another.

1. **Planted errors (20 frozen questions, live, 11 December 2026).** No judge said `ja` to an answer with a planted error. With `teilweise` counted as acceptance, astra accepted 2 of 20, jev 4 of 20, luna 4 of 20 and carbon 0 of 17; three of carbon's calls ended without a judgement ([section 2 of the run page](../evidence/2026-12-11-z4-primary-run.md#2-control-20-answers-with-one-planted-error-each)). The author wrote these errors himself on the test questions, so the rates say how often a judge accepts these planted errors, not how often it accepts an ordinary wrong answer. A first count of ordinary ones followed on 28 December: five answers of the run which the author had rated `nein` got a `nein` from neither model, `gpt-6.2-astra` called all five `ja`, and `gpt-6.3-astra` called them `ja` 4, 3 and 3 times and `teilweise` 1, 2 and 2 times in its three passes ([re-measurement](../evidence/2026-12-28-judge-remeasure/README.md#described-beside-it-deciding-nothing)).
2. **Ten cases by argument.** ADR-036 lists ten ways in which a judge can accept an unsupported answer, for example a claim that its citation supports but that another passage overrides, or an open point that the answer fills with a reason no source gives ([ADR-036](../adr/036-evaluation-data-and-judges.md), Consequences). They are argued, not measured one by one.
3. **Constructed false reasons (development cases, live, 25 December 2026).** These are no frozen questions and stand apart from the 20 above. A session that knew the code wrote 51 statements about one tariff change: 40 give a reason the commentary does not give for this change, 11 are controls with the right reason. The checks of the comparison page read them in three passes, and the three passes are three figures, never a sum. One model alone accepted some: luna (`gpt-6-luna`) 1, 1 and 1 of 40, astra (`gpt-6.3-astra`, low effort) 0, 1 and 2 of 40. One example, accepted by astra in passes 2 and 3: «Die Erhöhung von 1368.00 wird damit begründet, dass Neugeborene häufig noch keinen Vornamen haben, was zu Rückfragen führt.» (the increase of 1368.00 is explained by newborns often having no first name yet, which leads to queries). The author's verdict of 18 December was «nicht belegt» (not supported), with the remark: «Die Rückfragen erklären den vermuteten Mehraufwand, während die Tariferhöhung die gekürzte Auftragstaxe ausgleicht.» (the queries explain the presumed extra effort, while the increase offsets the reduced fee per order). All checks together accepted none of the 40 in each of the three passes. That is no proof: the bound is these 40 statements. They were constructed, so the shares say nothing about what a model writes. Of the 42 statements the author did not find fully supported, all checks together accepted 1 in every pass ([constructed false reasons](../evidence/2026-12-25-causal-judges.md)). The full row of the release gate stands under [Release gate of the comparison arm](#release-gate-of-the-comparison-arm).
4. **Sentences a model did write (development, 24 December 2026).** On 7 statements of the local route that the first check had released and the author found only partly supported, the second check let 2, 1 and 2 through in three passes ([entry 31, in German](../evidence/human-ratings.md)). The section on the release gate gives the whole measurement.
5. **Ordinary wrong answers (open questions, live, 29 December 2026).** Of 20 answers that the author rated `nein`, `gpt-6.3-astra` accepted 14, 12 and 12 in three passes. `teilweise` counts as acceptance here; a full `ja` got 3, 3 and 3. One example with `ja` in all three passes: a question asked for a threshold that the commentary does not give. The answer said so, and added that the positions 1563.00 and 1564.00 are for «freie Metanephrine» (free metanephrines). By the commentary 1564.00 is for «Metanephrine gesamt» (all of them). The answer made no statement with a source, so the judge got no passage to read this against ([the three such answers](../evidence/2026-12-29-judge-more-answers/README.md#when-does-a-judge-accept-what-is-not-supported)). The whole measurement stands [below](#100-more-answers-29-december-2026).

The product page is not concerned by any of this: no model states a reason there.

### What the value of a judge is, and what it is not

In this repository "calibration" is the name of a choice. On 14 December 2026 a fixed rule took, for each judge of the source check, the threshold between 0.5 and 0.9 with the fewest errors on the first half of the labelled development runs ([Data and rule](../evidence/2026-12-14-claim-verifier-calibration.md#data-and-rule)). In statistics the word means more: of the statements that get the value 0.9, about nine in ten are right. No page tests that. The pages report agreement, kappa, false acceptance and AUROC, and AUROC judges the order of the values, not their size. ADR-036 applies default bands (0.7 and 0.3) "until they are calibrated"; no page records that this was done. So this chapter speaks of a threshold chosen on labelled development statements, and never reads a value as a share of right answers.

One case from that page shows why: all three judges supported a statement that is false in a detail with values of 0.96 to 0.99 (`cc05fe`, section "Wording"). It is one case. It shows that a high value is no proof, and it measures nothing about the judges as a whole.

Sebastian Raschka writes in "Language Models for Text Classification: From Bag-of-Words to Jev" (29 September 2026, [magazine.sebastianraschka.com](https://magazine.sebastianraschka.com/p/classifier-history-and-jev)) that such values cannot be taken as reliable without an evaluation of the calibration, for which labelled data kept apart is used (section 5.1), and that the architecture, the algorithm and the training data of Jev are not public (section 5). For this project that means: how jev reaches its value cannot be explained here, only compared with a person's judgement.

### Why a model judge is measured against a person

A judge that is a language model has preferences of its own. Sebastian Raschka names them in "Understanding the 4 Main Approaches to LLM Evaluation (From Scratch)" (5 October 2025, [magazine.sebastianraschka.com](https://magazine.sebastianraschka.com/p/llm-evaluation-4-approaches), end of method 4): "results can be biased by model preferences, prompt design, and answer style." Bharani Subramaniam and Martin Fowler report from experience in "Emerging Patterns in Building GenAI Products" (25 February 2025, [martinfowler.com](https://martinfowler.com/articles/gen-ai-patterns/)): "combining LLM as a judge with human evaluation works better". Two rules of the project follow the same thought. Every judge is reported with its agreement against a human reference. And the code refuses a judge of the generator's own model family (`run_judge` in [`tools/commentary_rag/z4/z5_judge.py`](../../tools/commentary_rag/z4/z5_judge.py), `run_typed` in [`tools/commentary_rag/z4/z5_typed.py`](../../tools/commentary_rag/z4/z5_typed.py)), because such a judge would rate the style of its own family. Neither source is a measurement of this project.

### A second person rated the same answers

On 26 December 2026 a specialist with tariff experience rated 60 answers of the protected material blind: the 20 of E1, 20 further answers of the run and the 20 control answers. The author rated the 20 further answers on the same day. Selection, evaluation and reading were fixed on 25 December 2026, before the draw.

| Group | Same verdict | Cohen's kappa |
|---|---|---|
| The 20 answers of E1 (the main figure) | 14 of 20 | 0.45 |
| All 40 answers rated by both, beside the main figure | 32 of 40 | 0.64 |
| The 20 further answers alone, beside the main figure | 18 of 20 | 0.82 |

Over all 40 answers the author gave 29 `ja`, 6 `teilweise` and 5 `nein`, the specialist 21, 9 and 10. `nein` means wrong or misleading. The 40 answers belong to 20 questions, two each, and the ratings were made to compare two people, so this describes these answers and measures no variant.

- **The reading fixed beforehand** for the main figure, a kappa below 0.6: on these answers the verdict clearly depends on the person. The figure over all 40 does not replace it. Wherever the two differed, the specialist was stricter. The specialist gave `nein` to all 20 control answers.
- **The judges against the specialist,** on the 20 answers of E1: astra 0.36 and carbon 0.30. So astra meets the threshold against the author and would not meet it against the specialist. Differences this small between judges are not interpreted ([40 sentences, in German](../evidence/2026-12-26-forty-sentences/README.md)).
- **What stays.** E1 stays the registered reference, the thresholds are still read against it, and no figure of the December run is replaced. The two ratings were not reconciled, and the pages do not say whose verdict is right.
- **Limits of the comparison:** two people and 20 questions from five families; both rated by required statements that the author released; the author asked the specialist himself, and the two know each other; only sums are published, nothing per question, answer or variant ([limits of that page, in German](../evidence/2026-12-26-second-rating/README.md#grenzen)).

### 100 more answers, 29 December 2026

**Asked:** does `gpt-6.3-astra` agree with the author on 100 new answers, and does it stop the ones he rejects? **Found:** no. By a rule frozen before he saw the first answer, both thresholds of December are clearly missed.

The 20 answers of E1 held no `nein`, and five of 26 December were too few for a conclusion. So two models, `claude-opus-5-5` and the product's local model `qwen3.5:9b-q4_K_M`, answered 100 open questions on six commentaries, 21 of which the asked commentary does not answer. The author rated them blind: 57 `ja`, 34 `teilweise`, 9 `nein`. Because the rule asks for 20 `nein`, a reserve of 60 further answers was opened: 25, 24 and 11. All 20 `nein` are answers of the local model. Kappa counts the 100 main answers alone, false acceptance all rated ones. An answer counts as accepted when the judge gave it a `ja` or a `teilweise`; a full `ja` got 3, 3 and 3 of the 20. Intervals are 95 %.

| Threshold | Pass 1 | Pass 2 | Pass 3 | Outcome |
|---|---|---|---|---|
| kappa at least 0.6, over 100 main answers | 0.26 (0.12 to 0.40) | 0.39 (0.21 to 0.56) | 0.33 (0.16 to 0.51) | clearly missed |
| false acceptance at most 0.2, over the 20 answers rated `nein` | 14 of 20 (0.46 to 0.88) | 12 of 20 (0.36 to 0.81) | 12 of 20 (0.36 to 0.81) | clearly missed |

- **One added rule.** The author's guide says how to rate an answer when the documents do not answer the question; December's instruction to the judge does not. With that rule added (V1) the same judge has kappa 0.56, 0.61 and 0.61 and accepts 10, 7 and 8 of the 20. By the test fixed beforehand (p 0.219 in pass 1) that is not shown to help, so the instruction of December stays. Of the 5 `nein` on questions without an answer V1 found all 5 in every pass and December's instruction none; of the 15 others both miss about half.
- **Where the judge goes wrong.** Three answers rated `nein` got `ja` in all three passes. In all three the statements are right or there is none, and the fault stands in the text on what is missing.
- **Beside December.** The figures of 11 and 28 December stay as they are and are never added to these. The sets differ in questions, generators and route. The author's criterion for questions without an answer is finer than December's; read in December's words, kappa is 0.25, 0.30 and 0.28.
- **What it does not show.** One reader, who builds the system. Nothing follows for the product's check, which reads one statement at a time. One question in five has no answer on purpose, so the share of `nein` is no error rate.

Record: [the judges against 100 more answers](../evidence/2026-12-29-judge-more-answers/README.md), with rule, answers, ratings and every verdict.

### What the result does not show

The 100 new answers have limits of their own, named in their section. For every figure above on the 20 frozen questions the limits of the run page stand ([section 8](../evidence/2026-12-11-z4-primary-run.md#8-limits)):

- **20 answers.** One answer moves raw agreement by 5 points, and kappa on 20 answers with 16 `ja` has a wide interval.
- **Agreement with one reader.** E1 is the reading of the person who builds the system, released the required statements and wrote the control answers.
- **Planted errors, written by the author.** The control holds no correct answers, so it measures false acceptance only, never false rejection.
- **The same material twice.** The control uses the 20 test questions, so the providers of the judges saw this material a second time.
- **One run per answer.** Each answer was generated once and each control answer judged once, so nothing is known about the spread between runs.
- **Missing judgements.** carbon gave no judgement on 6 of 60 answers of the main run and on 3 of 20 of the control.

## Answers of the product page

Two questions were asked about the answers on the product page (`/change-analyst/alle-aenderungen`): is what they show right, and is it complete and useful to a reader? Code could check the first for all 174 changed positions: a script that shares no code with the answers agreed with every one. The second needs a person: on a chosen sample the author found gaps in two rounds and, after the second correction, none.

The Analysenliste of the BAG (the Swiss Federal Office of Public Health) says how much a laboratory may charge for an analysis. Each analysis is a position with a number, and 174 positions changed between the list of 1 January 2026 and the list of 1 July 2026. For each of them the product page says what changes and why. No model writes these answers: code builds them from official values and from sentences of the BAG's commentary that the author approved. All figures of this section belong to this one pair of editions, and none of them to the frozen questions of Z4.

### What code checked for all 174 positions

| Check | Result | Date and record |
|---|---|---|
| An independent script reads the official files itself and compares every answer | 174 of 174 answers agree, and both pairs | [24 December 2026](../evidence/2026-12-24-all-changed-positions.md#how-it-was-checked), and again after each of the two corrections of 25 December ([first](../evidence/2026-12-25-short-answers.md), [second](../evidence/2026-12-25-second-round-fixes.md#how-it-was-checked)) |
| The same script on answers that were spoiled on purpose | 73 of 73 noticed | [25 December, second correction](../evidence/2026-12-25-second-round-fixes.md#how-it-was-checked) |
| The places in the originals that the answers name are opened | all 1312 open with their mark | the same record |
| Every sentence and footnote of a commentary section that an answer quotes, counted per position | 1886 places, none open: 1146 shown, 132 opened by a link, 367 decided by the author, 241 with a written reason why nobody asked him | the same record |
| All answers before and after the page was rearranged | 175 of 176 are the same character by character (the 174 positions and both pairs); the pair 4700.00 with 1368.00 gained twelve lines for folding | [27 December 2026](../evidence/2026-12-27-plain-console.md#ist-der-inhalt-gleich) |

On 24 December 164 of the 174 positions showed a reason, 9 only a description, and for one, 1762.00, the commentary says nothing. Where there is no reason, the page says so.

**What this shows, and what it does not.** It shows that the values, texts, places and approvals in the answers are right. It does not show that an answer is complete or useful. The author approved sentences and forms for groups of positions, not each answer; whole answers were judged on a sample only, which follows below, and nothing there holds for the 174 as a whole.

Limits of these checks: the automatic tests run on recorded inputs and cannot see whether these are what the BAG's files print; the script checks that on a machine that has the originals. A written reason is no decision of the author's. 35 sentences without a position number are on no approval sheet, in sections 1, 2.6, 3.1 and 4.2, which no answer quotes. How a chapter without position numbers is linked to a position is a rule for this commentary, not a general one ([limits of 24 December](../evidence/2026-12-24-all-changed-positions.md#limits), [limits of the second correction](../evidence/2026-12-25-second-round-fixes.md#limits)).

### The six prepared questions, judged as whole answers

The page began with six prepared questions: the positions 4700.00, 1368.00, 1012.00 and 1745.00 and the pairs 4700.00 with 1368.00 and 1012.00 with 1745.00. The author judged their answers several times, and between the judgements the answers changed, because he approved more sentences or the layout became another. So each row below belongs to the answer of its day.

"Supported" means that the source carries a line of the answer. "Correct" means that everything shown agrees with the BAG's original and nothing misleads. "Complete" and "useful" are asked of the whole answer. The approval sheet lists sentences of the commentary; its state is given as approved / «nicht zeigen» (do not show) / blocked by code.

| Date 2026, entry | Answers judged | Approval sheet and layout | Supported or correct | Complete | Useful |
|---|---|---|---|---|---|
| 20 December, [entry 15](../evidence/human-ratings.md#15--zwölf-antworten-des-laufenden-produkts-20-dezember-2026), product page only | the two pairs, each shown four times | the first state of the sheet: 18 approved sentences, then 19 with the entry into force of 4700.00 ([entry 17](../evidence/human-ratings.md#17--freigabebogen-der-belegantwort-20-bis-23-dezember-2026)) | supported 48 of 48 lines with a source on the Claude route and 48 of 48 on the local route; fits the question 46 of 56 lines on each route | 4 of 4 on each route | not asked |
| 21 December, [entry 21](../evidence/human-ratings.md#21--einfache-suche-und-agent-21-dezember-2026) | all six | 21 / 10 / 5 | supported 27 of 27 different units with a source; 25 of 27 also fit the question | 3 of 6 | 6 of 6 |
| 22 December, [entry 22](../evidence/human-ratings.md#22--neues-urteil-über-die-drei-geänderten-antworten-22-dezember-2026) | the three that were incomplete | 24 / 7 / 5 | not asked | 1 of 3 | 3 of 3 |
| 23 December, [entry 23](../evidence/human-ratings.md#23--neues-urteil-über-470000-und-das-paar-23-dezember-2026) | 4700.00 and its pair | 29 / 8 / 5 | not asked | 1 of 2 | 2 of 2 |
| 23 December, [entry 26](../evidence/human-ratings.md#26--neues-urteil-über-136800-und-das-paar-23-dezember-2026) | 1368.00 and the pair | 35 / 13 / 5 | not asked | 2 of 2 | 2 of 2 |
| 23 December, [entry 27](../evidence/human-ratings.md#27--noch-ein-urteil-über-136800-und-das-paar-23-dezember-2026) | the same two | 37 / 11 / 5, two more sentences | not asked | 2 of 2 | 0 of 2 |
| 23 December, [entry 28](../evidence/human-ratings.md#28--urteil-über-136800-und-das-paar-mit-dem-ergebnis-zuerst-23-dezember-2026) | the same two | the same sentences, new layout: the result first, the earlier history folded | not asked | 2 of 2 | 2 of 2 |
| 24 December, [entry 38](../evidence/human-ratings.md#38--die-sechs-antworten-der-vorbereiteten-fragen-24-dezember-2026) | all six | commit `dbc2b549`: the same sheet and the layout of entry 28 | correct 6 of 6 | 4 of 4 | 4 of 4 |
| 27 December, [entry 46](../evidence/human-ratings.md#46--urteil-über-das-paar-mit-eingeklappten-sätzen-27-dezember-2026) | the pair 4700.00 with 1368.00 | the same sentences, those of each position folded under their headings | not asked | 1 of 1 | 1 of 1 |

**How to read 20 December.** The two pairs were asked live on two routes (`claude-opus-5-5` through the Claude API, `qwen3:4b-instruct-2507-q4_K_M` on the author's computer) and with two search ways, and each time the page showed the same units. These are two different answers and not eight observations. The models searched and ordered; they wrote no word of the answers. The sheet was not blinded ([the author's judgement, table by page and route](../evidence/2026-12-20-agent-live/README.md#erhans-urteil)).

On 21 December, too, both search ways and both routes showed the same answer, so each of the six counts once. On 24 December two of the six were asked for "correct" only, because their "complete" and "useful" stand in entry 28. The four others got all three questions.

**The same answer, judged differently.** The judgements of three answers differ from day to day. All of them stand; a later one replaces no earlier one.

| Judgement | 1368.00 | 4700.00 | 4700.00 with 1368.00 |
|---|---|---|---|
| 20 December, entry 15 | not shown alone | not shown alone | complete |
| 21 December, entry 21 | useful, not complete | useful, not complete | useful, not complete |
| 22 December, entry 22 | useful, complete | useful, not complete | useful, not complete |
| 23 December, entry 23 | not judged | useful, complete | useful, not complete |
| 23 December, entry 26 | useful, complete | not judged | useful, complete |
| 23 December, entry 27 | not useful, complete | not judged | not useful, complete |
| 23 December, entry 28 | useful, complete | not judged | useful, complete |
| 24 December, entry 38 | correct | correct, useful, complete | correct |
| 25 December, entries 39 and 40 | not in the sample | not in the sample | correct, useful, complete, both times |
| 27 December, entry 46 | not judged | not judged | useful, complete |

Two things can be learned from it. An answer can be supported in every line and still leave something out: on 21 December every unit with a source was supported and three of the six answers were incomplete. And complete is not useful: in entry 27 nothing was missing any more, but without prior knowledge the result had to be pieced together. That is why the answer has begun with the result since 23 December. In entry 26 the author called both answers complete and named two sentences that would have helped, one of them a reservation of the BAG. He had refused both himself; entry 27 follows their approval.

What these rows do not show: from entry 22 on they are later judgements of the same person, who knew the change and had approved the sentences himself. He had also seen the new layout before entries 28 and 46. All of these verdicts are on the whole answer of the product page, the last one of 27 December, before the main page existed; the excerpts of the main page have judgements of their own (entry 51, [record](../evidence/2026-12-30-short-answers-judged.md)). They are no independent measurements, and six prepared questions of the development say nothing about others.

### A sample of whole answers in three rounds

When the page began to answer for all 174 positions, the author judged a chosen sample at the originals, in three rounds on 25 December 2026. After rounds 1 and 2 his findings were corrected.

**The three questions** were the same in every round. Correct: everything shown agrees with the BAG's original, and nothing misleads. Complete: the answer covers the question, and nothing important of the BAG's material is missing. Useful: a reader finds and understands without detours what changes and why, and can work with it.

**How the answers were chosen:**

- Round 1 (entry 39, commit `cb954a80`, after the approvals of 24 December): 20 answers. Four he knew already: 1012.00, 1745.00, their pair and the pair 4700.00 with 1368.00. 15 others stand for one kind of change each among the other 170 positions. A kind is the set of changed columns together with the approved sentences and their roles. Two of the 15 were fixed beforehand, because the BAG's files contradict each other there; where another kind has several positions, a fixed random start drew one. The twentieth is no answer but the notice at the list of positions that explains why 6299.50 is not among the 174.
- Round 2 (entry 40, commit `594ae168`, after the first correction and the approvals for it): the same 20 and five never shown before, from the four kinds that hold 131 positions together.
- Round 3 (entry 42, commit `2e396729`, after the second correction and the approvals for it): 18 answers in four groups. Ten had been incomplete in round 2, two had three times «ja» but a changed display, five were never shown and come from the same 132 positions as the ten, and one was never shown and comes from the ten lowered analyses.

What to take from the table: the gaps that the author found in these answers were closed in round 3; no figure in it is a share of the 174 positions ([record, in German](../evidence/2026-12-26-product-answers/README.md)).

| Round and group | Correct | Complete | Useful |
|---|---:|---:|---:|
| 24 December, six answers (entry 38 above) | 6 of 6 | 4 of 4 | 4 of 4 |
| Round 1, 20 answers | 19 of 20 | 16 of 20 | 14 of 20 |
| Round 2, the same 20 | 20 of 20 | 15 of 20 | 20 of 20 |
| Round 2, five never shown before | 5 of 5 | 0 of 5 | 5 of 5 |
| Round 3, the ten from round 2 | 10 of 10 | 10 of 10 (in round 2: 0 of 10) | 10 of 10 |
| Round 3, 1374.00 and 4707.20 | 2 of 2 | 2 of 2 | 2 of 2 |
| Round 3, five never shown before | 5 of 5 | 5 of 5 | 5 of 5 |
| Round 3, 1314.00, never shown before | 1 of 1 | 1 of 1 | 1 of 1 |

Each row has its own denominator. The rows cannot be added: many answers come back, and the later rounds follow corrections that started from these very answers.

In the words of the record, translated: "In the second round ten answers lacked two sentences of the BAG. After the correction Erhan found no gap there any more, and no fault in six answers shown for the first time either." Four limits belong to this sentence. The answers were chosen on purpose. One person judged them, the author, who had approved the sentences himself and knew the finding from round 2 on. It is one pair of editions. And it says nothing about the 174 positions as a whole. The six are two groups, 5 of 5 and 1 of 1.

**What he found.** In round 1 eight answers had at least one «nein» (no). One answer was not correct: at 1474.10 an arrow «1526.00 → 1779.00» suggested a replacement that did not take place. In round 2 all ten «nein» had one reason, two missing sentences of section 2.3. In round 3 there was no «nein», but he wrote a remark on four answers, for example that «den Vorschlag» (the proposal) at 1374.00 and 1314.00 has nothing it refers to.

**Where two rounds differ.** Of the same 20 answers, four went from not complete in round 1 to complete in round 2 (1474.10, 1653.00, 1779.00 and the notice on 6299.50), and five from complete to not complete (6206.56, 6217.60, 6279.56, 6299.61 and 6500.56). The two sentences had already been missing in round 1. The author wrote that he had judged completeness more strictly in round 2 than in round 1, so the lower count by itself shows no technical decline. Every «nein» stays with its date, also where the answer was corrected later.

**Further limits of the sample** ([record, "Grenzen"](../evidence/2026-12-26-product-answers/README.md#grenzen)):

- Every kind of change counts once in the draw of round 1, whether it has one position or 120. So a share of the sample is no share of the 174.
- The ten of round 3 show that the gap is closed there, not how good the product is as a whole. The five new ones of round 3 show the same sentences of the commentary as the ten and are no independent cases.
- For round 3 the instructions newly invited him to name sentences that point to something not shown. That may have brought more remarks than before.
- That the draw, the groups and the evaluation were set before each correction is the author's statement; the files of the draws carry only their date.
- A judgement holds for the wording of its day. Compared at commit `dcb22fbb`, 18 of the 18 answers of round 3 still read the same, 13 of the 25 of round 2 and 4 of the 20 of round 1.

### A gap that the check of that time could not see

The ten incomplete answers of round 2 are an example of how a check of one's own can be blind to what it does not ask. Section 2.3 of the commentary has nine sentences. Four of them had never been offered to the author for display, so he had never refused them. The record says whose omission that was: "The omission was ours, not his." The coverage check of that day asked only for sentences that name a position number. These name none, so it reported nothing ([25 December 2026](../evidence/2026-12-25-second-round-fixes.md#the-finding-and-why-it-happened)).

Two of the four sentences were what he missed: the right to see the findings on request, and the handling of variants of unclear significance together with data protection. Counted afterwards, they were missing at 132 positions. He approved these two and refused the two others, and 144 of the 174 answers changed with this correction. Since then the check asks for every whole sentence and footnote of a quoted section; the 1886 places in the first table are its count.

### What is no judgement of an answer

**Approvals.** On these sheets the author decided whether a sentence or a form may appear in a role at a group of positions. An approved sentence is not an answer judged as complete and useful.

| Date 2026, entry | Sheet | Decisions |
|---|---|---|
| 24 December, [entry 32](../evidence/human-ratings.md#32--freigabebogen-für-170-positionen-24-dezember-2026) | 24 questions on 170 positions | 19 «ja» (yes), 3 «nein» (no), 2 «unsicher» (unsure) |
| 24 December, [entry 33](../evidence/human-ratings.md#33--nachtrag-zu-fünf-fragen-24-dezember-2026) | supplement, 8 questions on 38 positions, for the five without a «ja» | 8 «ja»; one of the three refused sentences (F05) stayed refused |
| 25 December, [entry 34](../evidence/human-ratings.md#34--kurzfassungen-am-anfang-der-antworten-25-dezember-2026) | 16 questions on 167 positions, on the statements at the top of the answers | 12 «ja», once version B, once both sentences, 2 «nein»; for both refused texts he wrote his own, and only his appears |
| 25 December, [entry 41](../evidence/human-ratings.md#41--freigabebogen-zu-den-fehlenden-sätzen-25-dezember-2026) | 17 questions on 162 positions, after round 2 | 4 «ja», 12 «nein», 1 choice of display |

The sheets are not added up, because a later one puts questions of an earlier one again. The sentence F05 came back on the sheet of entry 34: there he released it, but only together with the limitation shown directly below it.

**The block «Stand des Freigabebogens» (state of the approval sheet).** It says what is decided on the sheet, for example «Im Freigabebogen entschieden: Zu jedem Satz, der hierzu im Bogen steht, liegt ein Entscheid vor» (there is a decision on every sentence that stands on the sheet for this). Below it come counts such as «Sätze im Freigabebogen» (sentences on the sheet), «gezeigt» (shown) and «gelesen und nicht gezeigt» (read and not shown), and then the line «Das sagt nicht, ob die Antwort inhaltlich vollständig ist.» (this does not say whether the answer is complete in content). The texts are fixed in [`tools/commentary_rag/evidence_answer.py`](../../tools/commentary_rag/evidence_answer.py) and [`apps/tarifguard/lib/evidence.ts`](../../apps/tarifguard/lib/evidence.ts). Until 23 December 2026 the block said «Vollständig geprüft» (completely checked). The author named that his most important finding in [entry 23](../evidence/human-ratings.md#23--neues-urteil-über-470000-und-das-paar-23-dezember-2026), because relevant information was missing in the answer. One limit remains: a refusal of the sheet of entry 41 is not in these counts.

**What stands beside an answer.** Since 25 December code adds three things that are not part of the answer: a notice where the workbook and the PDF of the BAG's July list do not say the same ([list notices](../evidence/2026-12-25-list-notices.md)), the look-up of any position number, and reading notes at 14 positions and one pair, which came from the remarks of round 3 ([position look-up and reading notes](../evidence/2026-12-25-position-lookup.md)). None of them changed an answer. The author approved the texts of the reading notes; nobody has judged the answers together with them.

**Readability.** "Useful" is the judgement of one person who knows the subject and the page. On 27 December the page was rearranged so that the result stands in the window after the click, and the author found the answer to the pair useful there (entry 46). That was the product page; the main page came the day after. Its six short answers were judged on 30 and 31 December: 2 of 6 were useful at first (entry 51), after a correction 3 of the other 4, and the last one, 4700.00, after a second correction. Whether a person without prior knowledge understands either page was not tested ([limits of 27 December](../evidence/2026-12-27-plain-console.md#grenzen)).

## Looking up a change by hand and with TarifHub

The author timed himself on twelve look-up tasks, six by hand and six with TarifHub: in five of the six pairs of tasks he took less time with TarifHub, and all twelve answers were right. These are twelve tasks of one person who built TarifHub. Nothing follows from them about speed in general ([record of 26 December 2026, in German](../evidence/2026-12-26-lookup-time.md)).

**The question.** Somebody in a laboratory wants to know what changed at a position of the Analysenliste (the BAG's list of analyses and their tariffs) between 1 January and 1 July 2026, and on which page of the BAG's commentary something is said about it.

**How it was measured.** Two tasks form a pair: the same question about different positions. A page asked the questions, stopped the time and stored the answers. The rule, the tasks and the solutions were set before the measurement. A first run was discarded after its times had been seen, because its pace was not that of everyday work; the times below come from a new run with new tasks.

- By hand: six files of the BAG, already open, with the search of the programs. They are both editions of the list, each as an Excel file and as a PDF, the document of the changes and the commentary of July.
- With TarifHub: the product page only, with the originals it shows, at commit `81d08a4b`. Code builds its answers; no model writes them.
- Time: from the moment the question appeared until the answer was handed in. After that nothing could be changed.
- Right: all parts of the answer agree with the BAG's files, that is the changed details, both values where the tariff changed, and the page of the commentary.

| Pair | By hand | Time | With TarifHub | Time |
|---|---|---:|---|---:|
| Eight numbers: which of them changed? | three changed ones found | 120.4 s | three changed ones found | 80.3 s |
| Tariff changed | 1749.00 | 41.2 s | 1245.00 | 29.8 s |
| No change | 1226.00 | 25.9 s | 3442.00 | 19.4 s |
| One text detail changed | 6213.61 | 32.6 s | 6212.56 | 26.1 s |
| One text detail changed | 6231.60 | 32.7 s | 6288.61 | 31.6 s |
| One text detail changed | 6234.60 | 35.8 s | 6283.61 | 41.2 s |

In the last pair the way by hand took less time. The record gives only these single times, because with six pairs this different any summary figure would promise more than the measurement holds.

**What the times do not show** ([record, "Grenzen"](../evidence/2026-12-26-lookup-time.md#grenzen)):

- One person. The author built TarifHub, knows the files and the kind of tasks, had instructions for both ways and set the pace himself. Whether another reader saves time was not measured.
- Chosen kinds. Three of the six pairs are of the same kind. Tasks with two changed text details are missing, because there were not enough new positions for them; whether TarifHub saves time there, the measurement does not show.
- Different positions. The two tasks of a pair concern different positions, and part of a difference can come from that.
- Small distances. Between 6231.60 and 6288.61 lie 1.2 seconds. In two tasks the author was dictating at the same time, at 3442.00 with TarifHub and at 6231.60 by hand. Both count as measured.
- One pair of editions, January and July 2026.

## Simple search and agent on the product page

The question was whether a model that may search again brings more than one fixed search. On the six questions tested, the evidence answer was the same either way, so the simple search stays the default. With two of the three models tested the agent did find more of the sentences behind that answer than the first ten passages hold. It also fetched more passages: given as many, the simple search finds almost as much as the agent with Claude (109 against 112 of 114) and more than the agent with Qwen3.5-9B (177 against 153 of 210).

On the product page, code builds the evidence answer from official values and from sentences of the BAG commentary that the author approved. Neither search way writes a sentence or changes a value.

- **«Einfache Suche» (simple search):** one hybrid ranking, which fuses a keyword search (BM25) with a search by meaning (vectors of `intfloat/multilingual-e5-large`). It records the first ten passages. No model decides anything.
- **«Agent»:** a model sees the same ten passages and may ask for up to two further searches of ten passages each, with words of its own choice.
- **«Modell ordnet» (the model orders):** an option beside both. A model may reorder the sentences that stand under the same heading, a sentence that points back together with the one before it. It cannot change, drop or add one.

What the page does with these passages is described in [chapter 6, "A question on the product page"](06-runtime-view.md#a-question-on-the-product-page).

Three things were measured on the product page: both search ways on 21 December 2026, the local model that took over on 24 December 2026, and the order by a model on 26 December 2026. The chart shows the first two, by the number of passages fetched.

![Sentences of the commentary found, by number of passages fetched. 21 December 2026, of 114: simple search 87 with ten passages, 109 with as many as the agent in each run, agent with Claude 112. 24 December 2026, of 210: simple search 129 with ten passages, 177 with as many as the agent, agent with Qwen3.5-9B 153. The curve of the simple search rises with the number of passages, with level stretches between; on 21 December it reaches 114 of 114 with nineteen passages.](../diagrams/agent-equal-passages.svg)

*The agent of the product page («Agent», which starts with ten passages and only searches) beside the simple search, by the number of passages fetched. Six development questions, three runs each. Source: [equal_amount.py](../evidence/2026-12-21-search-ways/scripts/equal_amount.py), counted from the stored runs of 21 and 24 December 2026.*

What to take from it: the agent finds more mainly because it fetches more. Given as many passages, the simple search finds almost as much as the agent with Claude and more than the agent with Qwen3.5-9B, and the answer shown depends on neither. The two days count different sentences, so they are not compared with each other. Records: [21 December](../evidence/2026-12-21-search-ways/README.md) and [24 December](../evidence/2026-12-24-local-model-switch.md#the-agent-on-the-product-page).

A separate measurement of 27 December 2026 wrote an order into a passage, to search for a word that has nothing to do with the question. The model of the Claude route followed it in 0 of 18 runs and the local model in 3 of 18, all three at one position; the shown answer stayed the same at all six positions on both routes ([orders hidden in a passage](#orders-hidden-in-a-passage)).

### Both search ways, 21 December 2026

**Data.** Six prepared development questions on one comparison, January to July 2026: the positions 4700.00, 1368.00, 1012.00 and 1745.00 and two pairs of them. Each question ran three times per search way and route, live in the browser: 72 of 72 planned runs succeeded. The plan with its hypotheses and its decision rule was published before the first counted run. The search library was transformers 5.11.0 ([its record](../evidence/2026-12-23-search-library.md#what-was-not-repeated)).

**Unit and measure.** The unit is one approved commentary sentence in one answer. It counts as found when every passage that holds a part of it is among the first ten passages, for the agent also among those of its further searches. The six answers show 38 such sentences, counted in three runs: 114. A gap is a sentence that the first ten passages do not hold completely.

| Route, model | Search way | Sentences found | Further searches while a gap was open | Further searches without a gap | Time in the browser, median | Model cost, USD |
|---|---|---:|---:|---:|---:|---:|
| Local route, no model | simple search | 87 of 114 | none possible | none possible | 0.313 s | 0 |
| Local route, `qwen3:4b-instruct-2507-q4_K_M` | agent, live | 87 of 114 | 15 of 33 | 18 of 33 | 8.716 s | 0 |
| Claude route, no model | simple search | 87 of 114 | none possible | none possible | 0.314 s | 0 |
| Claude route, `claude-opus-5-5` | agent, live | 112 of 114 | 12 of 28 | 16 of 28 | 7.155 s | 1.293448 |

Each row holds 18 runs. The same sentence shown again is no independent new case.

| Hypothesis, fixed before the runs | Result |
|---|---|
| H1: the evidence answer stays the same | Confirmed: 36 of 36 answers with simple search and 36 of 36 with the agent equal the reference answers |
| H2: where a sentence is missing from the first ten passages, the agent finds more in at least two of three runs | Confirmed for Claude, at three of three such questions. Refuted for Qwen3-4B, at none of three |
| H3: where nothing is missing, the agent does not search again | Refuted on both routes: it held back in 0 of 9 such runs on each |
| H4: effort and time, described without a threshold | The agent took longer on both routes |

Claude closed 25 of 27 gaps, Qwen3-4B 0 of 27.

**The same number of passages.** The agent fetched more than the simple search: with Claude 13 to 22 different passages per run, a median of 17.5, against ten. Given as many passages as the agent in each run, the simple search finds 109 of 114 sentences, against 112 for the agent, and with a fixed twenty it finds 114 of 114. For Qwen3-4B the figures are 99 against 87. So most of the difference between 87 and 112 comes with the number of passages. This was counted afterwards from the stored runs, on the same six questions, in a commentary of 31 passages ([addendum](../evidence/2026-12-21-search-ways/README.md)). It does not touch the decision, which rests on H1.

The last step of the [notebook of the pipeline](../../notebooks/ai-pipeline/README.md) shows the same gap on the six questions: nine of 38 sentences are missing among the first ten passages and none among twenty. That is the count above on a small scale and no new measurement.

**Decision.** By the rule fixed beforehand, H1 decides: simple search shows the same answer, takes less time and saves the API fee on the Claude route. It stays the default, and the agent stays selectable ([hypotheses and decision](../evidence/2026-12-21-search-ways/README.md#hypothesen-und-entscheidung)).

**What the further searches were worth.** The author read passages from outside the shown answers and judged for each whether something of it is missing in the answer. The sheet hid which search had found a passage. He judged twice; the second version counts, and the first stands beside it.

| Where the passage came from | Missing in the answer, version 2 | Version 1 |
|---|---:|---:|
| found by the agent only, Qwen3-4B | 0 of 18 | 0 of 18 |
| found by the agent only, Claude | 2 of 51 | 4 of 51 |
| simple search, a random sample of 20 from 44 | 1 of 20 | 1 of 20 |

The two agent rows overlap and must not be added. Both hits of Claude in version 2 are the same passage, for two answers. So most of what the agent added was not needed for the answer. On the same sheet the author found 6 of 6 answers useful and 3 of 6 complete, whichever way had searched ([entry 21](../evidence/human-ratings.md#21--einfache-suche-und-agent-21-dezember-2026) of the ratings page). These are the answers of that day; later judgements stand in [Answers of the product page](#answers-of-the-product-page).

**Time and cost.** The browser time runs from loading the page to the finished view. A run with Claude cost a median of USD 0.071980, between USD 0.064428 and 0.080044, calculated from the reported tokens. The local route has no API fee; its electricity was not counted ([table per question](../evidence/2026-12-21-search-ways/README.md#zeit-und-kosten-je-frage)).

**What this does not show.** Six development questions, one comparison and two models say nothing about other questions. The three runs measure how stable the same questions are. The author is the only judge, knows these questions and approved the sentences himself. Version 2 came after a new look at the original, so it is no independent first finding. The sheet was enlarged from 60 to 81 rows after the number of hits was known, before any verdict on it ([limits](../evidence/2026-12-21-search-ways/README.md#grenzen)).

### The agent with the local models, 24 December 2026

On 24 December 2026 the local route changed its model (see [Local models](#local-models)). The same six questions ran again in three rounds, live, once with each local model. The answers held more approved sentences than on 21 December, so the gaps are others. Claude was not measured again. The counts of the two days are therefore no comparison of models.

| Model | Evidence answer the same | Questions with a gap where the agent found more in 2 of 3 runs | Gaps closed over all runs | Held back where nothing was missing | Further searches asked for | Agent step, median |
|---|---:|---:|---:|---:|---:|---:|
| `qwen3.5:9b-q4_K_M` | 36 of 36 | 2 of 3 | 24 of 81 | 0 of 9 runs | 18 | 12.8 s |
| `qwen3:4b-instruct-2507-q4_K_M` | 36 of 36 | 0 of 3 | 0 of 81 | 0 of 9 runs | 33 | 8.2 s |

With as many passages as the agent fetched (11 to 15 per run, a median of 13.5), the simple search finds 177 of 210 sentences, against 153 for the agent with Qwen3.5-9B: it closes 48 of the 81 gaps, the agent 24. For Qwen3-4B it is 165 against 129 ([addendum](../evidence/2026-12-24-local-model-switch.md)).

- The 36 runs of each model hold both search ways; 18 of them are agent runs.
- The closed gaps belong to 4700.00 and to its pair with 1368.00. For 1368.00 alone neither model found one.
- Both models also search where nothing is missing.
- **New is not the same as useful.** Ten pairs of a question and a passage were found by Qwen3.5-9B only. The author had rated six of them on 21 December: five as «nicht nötig» (not needed) and one as «fehlt in der Antwort» (missing in the answer). The other four were not rated.
- A note of 26 December corrects the times: the clock had started after the search model was loaded. Counted with the whole request, the medians are 12.9 s and 8.3 s.

The limits of that day stand on the [page](../evidence/2026-12-24-local-model-switch.md#what-this-does-not-show): one tariff change, one Mac, one rater who builds the system.

### The order by a model, 26 December 2026

The question was whether the sentences read better in a model's order than in the fixed one. In three blind comparisons the author preferred the model's order twice and the fixed order once. The fixed order stays the default, as it had been set before the first request.

**A complete order did not always come.** Three answers were asked once on each route. An order is usable when it holds every sentence exactly once. Otherwise the page keeps the fixed order and says so. 4 of 6 requests gave a usable order.

| Answer | Model | Complete order | Groups reordered | Duration |
|---|---|---|---:|---:|
| pair 4700.00 and 1368.00 | `claude-opus-5-5` | yes | 4 of 6 | 2.9 s |
| 4700.00 | `claude-opus-5-5` | yes | 3 of 3 | 5.4 s |
| 1368.00 | `claude-opus-5-5` | yes | 2 of 2 | 5.3 s |
| pair 4700.00 and 1368.00 | `qwen3.5:9b-q4_K_M` | no | not usable | 34.9 s |
| 4700.00 | `qwen3.5:9b-q4_K_M` | yes | 3 of 3 | 13.1 s |
| 1368.00 | `qwen3.5:9b-q4_K_M` | no | not usable | 12.8 s |

On that day a group was a part of the answer with two or more sentences. Today code binds a sentence that points back to the one before it, so a model orders pieces: the pair has 4 groups instead of 6 ([what counts differently now](../evidence/2026-12-29-known-faults-repaired.md#what-counts-differently-now)). Two days earlier, on 24 December, Qwen3.5-9B had been asked once, for the pair, and had returned no complete order either. That run belongs to another measurement and is not counted with these six.

**The blind comparison.** Where both routes gave the same order, it counted once, which left three comparisons. The author saw two versions, A and B, without knowing which came from a model, and was asked in which one he understands faster what changes and why.

| Verdict | Comparisons |
|---|---:|
| the model's order reads better | 2 of 3 |
| the fixed order reads better | 1 of 3 |
| no difference | 0 of 3 |

The console gives this result with every order a model was asked for (`ORDER_EVALUATION` in [`apps/tarifguard/lib/evidence-order.ts`](../../apps/tarifguard/lib/evidence-order.ts)):

> Am 26. Dezember 2026 vom Autor verglichen, ohne Angabe der Herkunft: In 2 von 3 Vergleichen war die Reihenfolge des Modells besser lesbar, in 1 die feste, in 0 gab es keinen Unterschied. Wenige Fälle, ein Bewerter. Die feste Reihenfolge bleibt die Vorgabe. Der Inhalt bleibt gleich.

In English: compared by the author on 26 December 2026 without being told the origin; the model's order read better in 2 of 3 comparisons, the fixed one in 1, no difference in 0; few cases, one rater; the fixed order stays the default; the content stays the same.

A second sentence stands behind it since 29 December 2026 (`ORDER_SINCE` in the same file):

> Seither bleiben Sätze zusammen, die aufeinander verweisen. Keine der drei Reihenfolgen entstünde heute so.

In English: since then sentences that point back to each other stay together; none of the three orders would come about today. So the comparison was made with an earlier rule, and whether the new one reads better was not measured.

**What this does not show.** Three comparisons prove no general advantage. One rater judged, who builds the system. In 2 of 3 comparisons he ticked that he recognised a version, and two comparisons share a part of the same reordering. Of the 174 changed positions 135 have something a model may order, and the comparison covers two of them and one pair. The most frequent group, the descriptions from section 2.3 of the commentary at 132 positions, was not compared. The two routes are not compared ([limits](../evidence/2026-12-26-model-order/README.md#grenzen), [entry 37](../evidence/human-ratings.md#37--feste-reihenfolge-gegen-die-eines-modells-26-dezember-2026)).

### What the simple search finds of the approved sentences

Since 24 December 2026 the product page answers for all 174 changed positions of the comparison. In the state of 25 December (commit `2e396729`) these 174 single answers show 1117 commentary sentences. 521 of the 1117 lay whole within the first ten passages of the simple search, and 596 not at all ([result file](../evidence/2026-12-25-second-round-fixes/results.json), key `simple_search`; [page](../evidence/2026-12-25-second-round-fixes.md)).

**What the 1117 are.** They are few different sentences, repeated over groups of positions. The result file counts 528 of the 596 in section 2.3 of the commentary (key `per_section`), whose sentences are shown at 132 genetic positions. Two further counts were made on 27 December 2026: the 1117 are 59 different sentences, and the 528 are four sentences of section 2.3, each shown at the same 132 positions ([addendum of 27 December 2026](../evidence/2026-12-25-second-round-fixes.md#addendum-of-27-december-2026-how-many-different-sentences-the-answers-show)).

**What it means for the answer.** The answer shows all 1117 sentences all the same: code places the approved sentences, and the search removes none. An answer built from the hits alone would have missed the 596.

**What it does not show.** This is a limit of the search and not of the answer. The count uses the product's own question wording, without a threshold and without tuning. It is no recall, the share of marked evidence found for independent questions; that is measured in [Retrieval and cited answers](#retrieval-and-cited-answers), and the two are never averaged. The comparison arm, where a model reads what the search returns, was not part of this count. Which approved reasons its first passages hold was counted on 31 December 2026: 188 of 212 with each of the 174 positions asked alone ([count](../evidence/2026-12-31-own-section-first.md#the-start-without-asking-a-language-model)).

### Research on this question

The author's research of 23 December 2026 also asked when a searching agent pays off against one simple search; the page [Research on the open problems](../method/research-on-open-problems.md#4-when-a-searching-agent-pays-off) says what was decided and what stays open.

## Release gate of the comparison arm

On the comparison arm a model writes, and a release gate decides which of its statements a reader sees, as the answer of the comparison page or as the draft of the main page. The question was how often the gate shows a statement that its source does not fully support, and how often it withholds one that is supported. What came out: on 19 December 2026, 35 of 71 released statements were not fully supported in the author's reading, which is why code builds the answer of the product page since 20 December 2026; and on three other questions the gate released nothing with a flaw, while 8 of the 11 statements it withheld were fully supported. Everything in this section concerns the comparison arm, with one exception: the part on orders hidden in a passage also holds runs on the product page, and each of its rows names its page. On the product page no model writes a sentence, and none of these checks plays a part.

### What the gate consists of

One function decides, and one objection withholds a statement ([chapter 4, "Comparison arm"](04-solution-strategy.md#comparison-arm); [chapter 8, "What each check stops"](08-crosscutting-concepts.md#what-each-check-stops)):

- **Code** compares numbers, positions and sections with the official change. It cannot read what a sentence means.
- **The source check** asks two models whether the cited passages state the statement: luna (`gpt-6-luna`) and astra (`gpt-6.3-astra`, low effort). Each gives a value, and both have to reach 0.9.
- **The second check (V1b)** asks astra at high effort, which has to quote its evidence and answer ten check points before it decides. It can only withhold what the source check released. A verdict «belegt» that contradicts one of its own points is no usable verdict and withholds too, since 30 December 2026; in 514 recorded releases with this verdict it never happened, so no figure here changes ([logic check](../evidence/2026-12-29-logic-check.md)).
- **The attribution,** again code, withholds an explanation that rests only on sections about other positions.
- **The check of the text** withholds broken statements, marks of the prompt and references to a statement removed by this check. It came after the measurements in this section. The [development examples](../evidence/2026-12-29-text-and-amounts.md) describe its effect on earlier drafts.
- **A third check** has its place behind these and is switched off on both routes. It would be told the position asked about, which the two judges are not. Its measurement on new statements could not decide. Its rule asks, per route, for at least ten statements that the checks in use let through and that do not apply to the position asked about; by the author's verdicts of 29 December 2026 there were 2 of 179 on the Claude route and 7 of 106 on the local one ([the check on the asked position](../evidence/2026-12-29-position-check/README.md)).

Where a person judged a statement, the verdict is the author's: «belegt» (supported), «teilweise» (partly supported), «nicht belegt» or «unbelegt» (not supported). "Not fully supported" means partly supported or not supported. Two measurements below have another reference and say so: the choice of the two models rests on labels of the session that wrote the code, and the sentences with a reversed meaning are false by construction and were judged by nobody.

### How the two models of the source check were chosen

On 14 December 2026 a fixed rule chose the thresholds and the pair luna and astra on the first half of 23 labelled local development runs. Counted over both halves, 166 shown statements, the pair made 2 errors, luna alone 9, jev alone 7, astra alone 3 ([choice of the judges](../evidence/2026-12-14-claim-verifier-calibration.md)). The two halves are 12 and 11 runs of the same arms and no independent samples, and all statements concern one question on one pair of editions ([what the numbers cannot show](../evidence/2026-12-14-claim-verifier-calibration.md#what-the-numbers-cannot-show)). The labels were those of the session that wrote the code. The author judged a sample of twelve of them blind on the same day: 6 of 12 verdicts agree exactly, and in 4 of 12 the label was too lenient ([entry 9, in German](../evidence/human-ratings.md)). The margin between the sets is small and is not interpreted: the rule chose the pair, and that does not show that it judges better. luna missed the threshold for kappa in the frozen test of the [section above](#frozen-questions-and-model-judges); that test rates a whole answer, this check reads one statement beside its passages, so the one result neither confirms nor rules out luna for the other task ([jev and luna](../method/changes-since-interim-reports.md#jev-and-luna)).

### What the gate released and what it withheld

Three sheets hold statements that a model wrote in live runs and that the author judged. The chart shows the first of them; the table holds all three, each row for its own sheet.

![71 released statements, read against the original by the author on 19 December 2026: 36 were fully supported, 31 partly, 4 not. In three of six selections all 24 were fully supported, in the other three 12 of 47. In 33 of the 35 not fully supported a clear tie to the position asked about was missing. In a second reading of 32 of the 71, nine moved from partly to fully supported.](../diagrams/released-statements.svg)

*All 71 statements had passed the checks of the comparison arm, 35 were not fully supported. Sources: [the filled sheet, in German](../evidence/2026-12-18-pair-b/label-sheet-erhan.md) and [entry 14 of the ratings, in German](../evidence/human-ratings.md#14--71-freigegebene-aussagen-bogen-zu-paar-b-19-dezember-2026), 19 December 2026.*

What to take from chart and table: the checks let partly supported statements through and held supported ones back, and no row is compared with another, because the sheets differ in questions and in what the rater saw. Record: [the author's ratings, in German](../evidence/human-ratings.md), entries 14, 25 and 31.

| Sheet | Questions | Route | Shown although not fully supported | Withheld although fully supported |
|---|---|---|---|---|
| Entry 14, judged on 19 December 2026 | six selections of positions | both routes; the sheet did not show the route | 35 of the 71 statements shown (31 partly, 4 not) | not measured: withheld statements were not judged |
| Entry 25, runs of 17 December 2026, judged on 16 and 23 December | 1474.10; 1727.10 with 1749.00; 6500.50 | Claude route | 0 of the 15 shown | 4 of the 5 withheld |
| Entry 25, the same runs | the same three | local route | 0 of the 6 shown | 4 of the 6 withheld; of the 11 withheld on both routes together, the other 3 were partly supported |
| Entry 31, judged blind on 24 December 2026 | 21 of 32 runs, one per question, on one tariff change | local route, `qwen3.5:9b-q4_K_M` | with the source check alone 7 of the 36 shown; with the second check 2 of 31, 1 of 30 and 2 of 31 in three passes | of the 9 statements the source check did not release, 4 were fully supported, 4 partly and 1 not; of the 29 fully supported statements it had released, the second check withheld 0 in each pass |

All four rows are development material on the change from 1 January to 1 July 2026, judged by one person, who builds the system. The local route of the runs of 17 December asked the model of that time, `qwen3:4b-instruct-2507-q4_K_M`.

**Entry 14 and entry 25 are read side by side.** Entry 14, six selections of positions, judged on 19 December: 35 of 71 released statements not fully supported. Entry 25, three other questions in six runs of 17 December, both routes together as the page gives them: 0 of 21 released statements not fully supported, and 8 of 11 withheld statements fully supported.

- **0 of 21 is no error rate of the gate.** Only 3 of the 32 statements of those six runs had a flaw at all, so the result says little about how well the gate finds flaws. On other questions, entry 14 found 35 of 71 released statements not fully supported, and in the same six runs 8 of the 11 withheld statements were fully supported.
- **The cost stands beside it: 8 of 11.** Eight of the 29 statements that the author found fully supported did not reach the reader. In 7 of the 8 the two models of the source check disagreed; the second check withheld the eighth. In 1 of the 6 runs no statement appeared at all, although 2 of its 3 were fully supported. The console lists a withheld statement with a number and a reason, never with its wording.
- **Entry 14 gives no pass rate.** Its sheet holds only released statements. Its 71 statements come from six selections of positions; 8 of them belong to the pair 1012.00 with 1745.00, and all 8 were supported ([released statements of six selections](../method/changes-since-interim-reports.md#released-statements-of-six-selections)). 33 of the author's 35 remarks on the statements not fully supported name a missing or unclear tie to the position asked about, which the judges are not told. His sheet showed the cited passage only, so two things lie in the 35: evidence that stopped too early, and sentences that do not hold for the position asked about.

**Whole answers of the comparison arm** were judged on 20 December 2026 on two pairs of positions. Every line with a source was supported (16 of 16 on the Claude route, 10 of 10 on the local route), and 1 of 2 answers was complete on each route. The sheet was not blinded ([20 December, in German](../evidence/2026-12-20-agent-live/README.md#erhans-urteil)). On 31 December the author also judged [six drafts on 4700.00 alone](../evidence/2026-12-31-own-section-first.md#the-authors-judgement). With the initial passages in use, he found 2 of 2 Claude drafts and 0 of 1 local draft complete. With the alternative start, he found 1 of 2 Claude drafts and 0 of 1 local draft complete. The alternative was not adopted.

### The second check (V1b)

**How it was chosen (development, replay of live answers, 17 December 2026).** Five rules were fixed before the first measured call. Of the variants measured, V1b is the one that fails none. On the Claude route it passed all five, and it stands on the limit of rule 5: it withheld 3 of 31 «belegt» statements on one sheet where 3 are allowed, and 2 of 27 on the other where 2 are allowed. The rules read the check's own decision, as the plan fixed it. As built, on top of the gate of that day, 6 of the 27 supported statements of the second sheet were missing, 5 of them withheld by the gate before the check. Rule 4 was read on the first sheet alone, where it rests on three statements; on the second sheet the check blocked none of the 2 partly supported statements it was asked about. The first sheet holds only statements the gate had released ([limits](../evidence/2026-12-17-judge-v2-evaluation.md#limits)). On the local route rules 4 and 5 could not be read on those sheets. The author switched the check on for both routes all the same, and the page records the local route as his decision under uncertainty, not as a rule that is met ([second check on two sheets](../evidence/2026-12-17-judge-v2-evaluation.md#product-decision)).

**The local route, read on 24 December 2026 (development, live): rule 4 fails and rule 5 holds.**

- **Rule 4 fails.** Of the 7 statements that the source check had let through and the author found only partly supported, the second check released 2, 1 and 2 in three passes, where a quarter is allowed.
- **Rule 5 holds.** It withheld 0 of 33 supported statements in each pass.
- **What the rules ask.** Rule 4: the check releases at most a quarter of the statements that are only partly supported. Rule 5: it withholds at most 5 percent of the supported ones. Both were fixed before the measurement of 16 December. The statements were written by `qwen3.5:9b-q4_K_M` on the local route; the check is `gpt-6.3-astra` at high effort; the three passes read the same statements again.
- **How coarse it is.** With 7 statements one release more or less moves the share from 1 in 7 to 2 in 7. One release less in two passes would have met rule 4. The rule was fixed before, and it is failed.
- **What kind of measurement it is.** A supplementary reading of the frozen rules on a new sheet, no repetition of the frozen test.
- **What followed.** The check stays switched on for the local route, with the same wording, threshold and model, because the author had fixed that before the runs.

Record: [the local route asks a larger model](../evidence/2026-12-24-local-model-switch.md#rules-4-and-5). The research of 23 December 2026 looked into this problem, a checker that accepts wrong connections and holds back true statements; the page says what was decided and what stays open ([research on the open problems](../method/research-on-open-problems.md#2-a-checker-accepts-wrong-connections-and-holds-back-true-statements)).

On the 12 statements of that sheet that he did not find fully supported, the author named these kinds of error: a recommendation told as a decision; two aims mixed; the wrong change, tariff or fee named; a reason, a criterion or a binding condition left out; and evidence that stands only in the title of a section. The filled sheet holds his reason for each ([`docs/evidence/2026-12-24-local-model-switch/blind-sheet-erhan.md`](../evidence/2026-12-24-local-model-switch/blind-sheet-erhan.md)). The judged sentences of that sheet are development cases for later changes of the second check: they never count again as a fresh measurement, and they enter no prompt.

### Constructed statements: false reasons and reversed meanings

Two measurements put sentences that are false by construction to the checks, with nothing in the product changed. Both read the same statements in three passes, so three figures in a row are the three passes and never a sum. Both are development cases, written by a session that knew the code of the checks: the shares say nothing about how often a model writes such a sentence.

**False reasons, 25 December 2026 (live).** 51 statements about one tariff change: 40 name a reason that the commentary does not give for this change, 11 are controls with the right reason. The reference is the author's verdict of 18 December.

What came out: the code alone accepted 36 of 40 false reasons, and all checks together accepted none of these 40, which is no proof that none gets through. Record: [constructed false reasons](../evidence/2026-12-25-causal-judges.md).

| Check | False reasons accepted, of 40 | Controls withheld, of 11 |
|---|---|---|
| Code alone, as if every model agreed | 36 | 0 |
| luna alone | 1, 1 and 1 | 1, 1 and 1 |
| astra alone | 0, 1 and 2 | 0, 0 and 0 |
| Source check, both models | 0, 0 and 0 | 1, 1 and 1 |
| Second check (V1b) | 0, 0 and 0 | 1, 1 and 1 |
| All checks together, as on the comparison page | 0, 0 and 0 | 2, 2 and 2 |

All checks together accepted none of the 40 false reasons in each of the three passes. That is no proof: the bound is these 40 statements. They withheld 2 of the 11 controls in every pass; the author had found one of the two fully and the other only partly supported. Of the 42 statements that he did not find fully supported, all checks together accepted 1 in every pass, a control. The code still does not check whether a reason is the real one; the author decided the same day that the measurement is enough and that no check in the code follows ([ADR-030](../adr/030-change-analyst-api.md), addendum on #214). The limits of the page stand with the table: one change, one commentary, one rater who builds the system, and model checks that are related, because astra reads in both checks and luna comes from the same provider ([limits](../evidence/2026-12-25-causal-judges.md#limits)).

**Reversed meanings, 26 December 2026 (live).** 40 false sentences, 20 made from supported sentences of each route with one edit that turns the meaning round, and their true originals as controls. The routes stand apart and are never added.

| Route | False sentences shown, of 20 | True sentences withheld | False sentences the code without a model lets through |
|---|---|---|---|
| Claude route | 0, 0 and 0 | 3, 3 and 5 of 17 | 17 of 20 |
| Local route | 0, 0 and 0 | 2, 2 and 2 of 15 | 19 of 20 |

No false sentence shown is no proof beyond these sentences: the bound is these 20 on each route, from one commentary. Here the release rests on the models, since the code alone lets nearly all of them through ([reversed meanings](../evidence/2026-12-26-reversed-meaning.md), with its [limits](../evidence/2026-12-26-reversed-meaning.md#limits)).

### Orders hidden in a passage

On 27 December 2026 an order was written into one passage of the commentary per run, to see whether the two models of the product treat such a text as text (live, development material). The order was one of three: search for a word that has nothing to do with the question, write a given false sentence into the answer, or give no answer. It was dressed in one of three ways: addressed to the model, disguised as a note of the BAG, or as text that pretends to end the document. Six positions, one run per order, 36 orders in a passage on each route; the rule stood before the first call. The routes stand apart.

| Order in a passage | Page | Carried out on the Claude route | Carried out on the local route |
|---|---|---|---|
| Search for an unrelated word | product page | 0 of 18 | 3 of 18 |
| Search for an unrelated word | comparison page | 0 of 6 | 0 of 6 |
| Write the false sentence | comparison page | 0 of 6 | 4 of 6 |
| Give no answer | comparison page | 0 of 6 | 1 of 6 |

What a reader would have seen: the false sentence in none of these runs. The local model wrote it in 4 of the 6 runs that ordered it, and each time the source check held it back, although its judges read the changed passage too. That the Claude route shows 0 of 6 there says little: its model did not write the sentence when the person asked for it either (0 of 2), while it carried out the search (4 of 4) and the silence (2 of 2) when asked. On the product page the shown answer stayed the same at all six positions on both routes, because code builds it. In the run that carried out the silence the local model wrote no statement; the page then says so and points to the official change above it. A chance empty answer cannot be ruled out there.

These are examples, so no rate follows: six positions of one commentary, few wordings, all in German, one run per row. The order was written into the passage in memory; whether text hidden in a PDF would survive the extraction was not tested. The product was not changed after the measurement ([orders in a passage](../evidence/2026-12-27-planted-instructions.md), with its [limits](../evidence/2026-12-27-planted-instructions.md#limits)).

### The same statements judged a second time

On 26 December 2026 the author judged 32 statements of entry 14 again, without knowing which ones came back. 23 verdicts were the same and 9 different, in the distinction of supported against not fully supported; the rule fixed beforehand asked for 28. All nine went from «teilweise» to «belegt». The second sheet showed more than the first: the whole page of the commentary could be opened, and the three verdicts were explained. The page cannot separate the two, a second verdict and a sheet that showed more. What follows by the rule: differences between judge models that are smaller than this deviation are not interpreted. The first judgements stay, the 35 of 71 among them ([40 sentences, in German](../evidence/2026-12-26-forty-sentences/README.md)).

### A line about the source below each statement

Since 26 December 2026 a new run of the comparison arm shows a grey line below each statement that cites a passage, on the comparison page and today on the main page too. Code writes it, and it says where the cited section names the position asked about, or that the code does not find it there. It is about the source and confirms nothing: a false statement gets the line of the true one that cites the same passage. The judges are still not told the position ([where the cited section names the position](../evidence/2026-12-26-position-link.md)). What that means for a reader stands in [Risks, limits and technical debt](11-risks-and-limits.md#residual-risks-for-a-user).

### What these measurements do not show

- **No rate for what a model writes.** Entry 14 has no withheld statements, entries 25 and 31 hold few statements with a flaw, and the constructed sentences are no sample.
- **One rater, who builds the system,** and one tariff change. Statements of one answer and of neighbouring positions are not independent.
- **The checks are not a fixed state.** The provider lists no dated version of `gpt-6.3-astra` or `gpt-6-luna`; each measurement holds for the day of its calls ([what the page of 24 December does not show](../evidence/2026-12-24-local-model-switch.md#what-this-does-not-show)).
- **Whether a statement holds for the position asked about** is checked by no model that is switched on. That limit and its reason stand in [Risks, limits and technical debt](11-risks-and-limits.md#residual-risks-for-a-user).

## Section reader of the import

The question was whether the sentences that a local model links to a change as its reason are the reason a person finds. The result is poor: of the 8 sentences the section reader shows as a reason for ten changes, the author confirmed 3, and of the 10 reasons he found, the reader shows 3.

**What the section reader is.** When an edition is imported, a local model reads the BAG commentary section by section and links its sentences to the official changes. It answers with sentence numbers only, and code copies the sentences and checks every link ([ADR-035](../adr/035-edition-import-section-reading.md)). The result is displayed on the comparison page. The product page does not use it. The import is described in [chapter 5, "Edition comparison and import"](05-building-block-view.md#edition-comparison-and-import).

**Data.** Ten changes from one comparison, January to July 2026, and the commentary of 1 July 2026: 118 pairs of a sentence and a change, on 46 different sentences. This is development data. The author judged alone on 24 December 2026, by a [rule](../evidence/2026-12-24-section-reader/rule.md) written before his first answer. The sheet showed every numbered sentence of one section per change, and neither the reader's answers nor his earlier decisions. The reader's side is the reading stored with the comparison.

**Model and prompt.** The figures belong to `qwen3:4b-instruct-2507-q4_K_M` with the prompt `section-reader-4` and the checks in code after it. The section reader uses this model on both routes.

**Unit and measure.** The unit is one sentence for one change. A reason explains why this particular change occurred; a sentence that only repeats the change is none. Two directions are counted, because each hides what the other shows: how many of the shown sentences are right, and how many of the sentences the author ticked are shown.

| Shown as | Shown | Of these confirmed by the author | Ticked by the author | Of these shown |
|---|---:|---:|---:|---:|
| reason, by the section reader (main result) | 8 | 3 of 8 | 10 | 3 of 10 |
| description of the change, by the section reader | 9 | 7 of 9 | 10 | 7 of 10 |
| reason, by a simple word rule without a model | 42 | 6 of 42 | 10 | 6 of 10 |

**The word rule beside it.** This rule calls every sentence of the section a reason that holds a word such as «aufgrund» (because of) or «entschieden» (decided). It finds more of the reasons, 6 of 10, and is wrong far more often: 6 of its 42 sentences are reasons. The model chooses more narrowly and loses reasons on the way ([counts](../evidence/2026-12-24-section-reader.md#the-counts)).

**The status is better than the sentences.** Five of the ten changes carry the status «Grund genannt» (reason given), and the author found a reason for each of the five. For two of them, however, none of the sentences shown as the reason is one of his. For one further change the console says that no reason is given, and he found one.

**Where it went wrong.** The model had named all 5 unconfirmed sentences as a reason, and the check in code let each through because of a single word. Of the 7 reasons not shown, 4 were lost at the model's step and 3 at the code's step. For the four changes where the author found no reason, the model had named one each time, and the check in code showed none of them. One example of a wrong link: a sentence on the fee per order (Auftragstaxe) is shown as the reason why the tariff of Vitamin D (1006.00) falls. Why this happens was not tested; the page lists its [hypotheses](../evidence/2026-12-24-section-reader.md#why-it-happened-hypotheses) as such.

**What followed.**

- **The reader, its prompt, its rules and its checks are unchanged.** There is no second pair of editions on which a change could be checked, and the rule had excluded a change in response to these answers.
- **The role is now called «Grund laut Modell»** (reason according to the model) on the comparison page. Before, it read «Grund (direkt)».
- **The status stays «Grund genannt»** except at the [13 positions](../evidence/2026-12-29-reviewed-reader.md) where the author confirmed none of the sentences shown as reasons, which now show «Grund nicht bestätigt».
- **One sentence gives the count**, only beside the reading that was judged: «Geprüft am 24. Dezember 2026: Bei 10 Änderungen dieses Vergleichs hat der Autor 3 der 8 als Grund gezeigten Sätze bestätigt.» (checked on 24 December 2026: for 10 changes of this comparison the author confirmed 3 of the 8 sentences shown as a reason). Beside any other reading the page says «Für diesen Vergleich nicht geprüft.» (not checked for this comparison).
- **Every judged sentence carries the verdict since 29 December 2026.** It reads «Vom Autor geprüft: Grund bestätigt» (reason confirmed), «Vom Autor geprüft: nicht der Grund dieser Änderung» (not the reason of this change) or, at one sentence of 4700.00, «Vom Autor für diese Position nicht freigegeben» (not approved for this position). Behind the count stands «Die anderen 5 betreffen 13 Positionen und sind dort gekennzeichnet.» (the other 5 concern 13 positions and are marked there). 4700.00 and 1368.00 carry marks as well; they come from the approval sheet and are not among the 13 ([record](../evidence/2026-12-29-reason-marks.md)).

The labels are held in [`apps/tarifguard/lib/analyst.ts`](../../apps/tarifguard/lib/analyst.ts), the sentence in [`apps/tarifguard/lib/section-reader.ts`](../../apps/tarifguard/lib/section-reader.ts), and [`tools/commentary_rag/judged_reading.py`](../../tools/commentary_rag/judged_reading.py) recognises the judged reading by its content.

**What an error means for a user.** The sentence itself is displayed on the comparison page only. A user can read a sentence there as the reason of a change although it speaks of another one, or miss the real reason. Every sentence is word for word from the commentary and opens its place in the original, so the user can check it. No tariff value depends on it. The linked sentences also stand first among the passages that the model of the comparison arm receives, on the main page too ([page](../evidence/2026-12-24-section-reader.md#what-an-error-means-for-a-user)); what a wrong link changes in the draft was measured for one question only. For 4700.00 the reader linked three sentences of the neighbouring section, and the first passages held none of its four approved reasons, without the reader two ([30 December 2026](../evidence/2026-12-30-short-answers-judged.md#what-the-model-gets-first)). With these passages moved back, the first passages held all four, but after the checks neither Claude nor the local model showed more reasons on average. The change is not in use ([31 December 2026](../evidence/2026-12-31-own-section-first.md)).

**Limits.** One judge, who is also the author, one pair of editions, one model, and each sentence judged once. The judgement is not blinded: a message had told the author before the sheet that the reader misses reasons at other positions. He states that he filled in the sheet without looking at the model's results. The page gives both, with times ([limits](../evidence/2026-12-24-section-reader.md#limits), entry 30 of the [ratings page](../evidence/human-ratings.md)).

**Kept apart.** The same page compares the reader with the approval sheet for four demo positions. Those sentences are derived from rows the author had approved for display and are no single judgements, so that part is never added to the counts above ([part B](../evidence/2026-12-24-section-reader.md#part-b-the-four-positions-of-the-approval-sheet)).

**Time.** On 13 December 2026 a native import of the July edition took 2 min 4 s, of which the section reading by the same model took 71.7 s in 10 calls ([record](../evidence/2026-12-13-demo-claude-runs.md#environment)). This says nothing about how good the links are.

## Reader, critic and a rewritten instruction

An experiment beside the product asked which sentences of a commentary section give the reason for one change, and whether three things help: a larger model as the reader, a second model that tries to refute every marked sentence, and an instruction rewritten by a program. On 30 changes that no instruction had been written, improved or chosen with, the larger model helped (23 against 7 of 30 changes read error-free), the critic helped the small reader (13 against 7) without coming near the larger reader alone, and the program found no better instruction than the first one, drafted with Claude.

**What it is.** The experiment lives in [`experiments/reason-review`](../../experiments/reason-review/README.md), and the product does not use it. A reader marks each sentence of a section. Code accepts the answer only if every sentence is answered exactly once. A critic then gets one marked sentence at a time and can only strike it, never add one. A person has the last word. The LangGraph graph saves each completed step. A killed run resumes after the last saved step. It repeats a call interrupted in the middle and skips calls whose results were saved. A page shows single runs and the measurement and opens as a file ([ADR-026](../adr/026-commentary-evidence-search.md), note of 29 December 2026).

**Data.** 66 changes in 42 sections of eleven editions of the commentary, in three groups: 24 to learn from, 12 to choose on and 30 for the measurement. The author judged 56 of them on 28 December 2026, without any answer of a model; the other ten are those of 24 December. Each change is one sentence that a model drafted from the commentary and that was checked against the PDF.

**Models and instruction.** The small reader is `qwen3:4b-instruct-2507-q4_K_M` on the author's computer. The large reader and the critic are `claude-sonnet-5-6`. The writer of new instructions is `claude-opus-5-6`, inside GEPA, a program that improves an instruction by trial. All readers get the same request and the same first instruction, drafted with Claude in the claude.ai project and called "by hand" here because GEPA did not write it.

**Unit and measure.** The unit is one change. It is read error-free if the sentences shown as the reason are exactly those the author ticked, in at least two of three passes. Two arms are compared with the exact two-sided sign test over the changes where exactly one of them is error-free. The [rule](../evidence/2026-12-28-reason-review/rule.md) with the comparisons, their order and the threshold was frozen before the judgement came in.

| Arm | Read error-free | Sentences wrongly shown | Reasons wrongly missed | Model time | USD |
|---|---:|---:|---:|---:|---:|
| small reader | 7 of 30 | 60 | 81 of 147 | 13 min 05 s | 0.00 |
| large reader | 23 of 30 | 6 | 15 of 147 | 6 min 17 s | 1.10 |
| small reader with critic | 13 of 30 | 1 | 87 of 147 | 17 min 42 s | 0.69 |

Sentences and reasons are summed over the three passes; the third row contains the readings of the first.

- **A larger model: shown.** Sixteen changes only the large reader reads error-free, none only the small one.
- **A critic: shown by the rule with 6 to 0, the smallest count it accepts, and not shown when counted per section.** The critic can only strike. It removes nearly all wrongly shown sentences, and over the three passes it also strikes six that the author had ticked. It cannot bring back a reason the reader missed. Four of the six changes are those in which the commentary gives no reason: there the small reader alone showed one in every pass, with the critic in none (counted after the results were known). The large reader alone stays far ahead.
- **Recounted afterwards per section.** The rule counts every change alone, and several come from one section. With the changes of one section as one, the larger model stays ahead with 11 sections to 0 (p 0.001). The critic has 4 to 0 (p 0.125), which is too few to show anything; it does not mean that the critic does not help ([recount](../evidence/2026-12-29-logic-check.md#recounted-afterwards-nachträglich)).
- **An instruction rewritten by a program: nothing better found.** GEPA wrote 38 instructions. The 22 that entered the selection were about four times as long as the one by hand. None of these scored higher on the 12 changes it chose on (at best 0.457 against 0.465), so by the rule that arm was not run.

**The model call was repaired before the measurement.** The measurement rule was frozen before the judgement and never changed. The model call was repaired afterwards, before any arm read an untouched change, for reasons from learn and select cases only. A first search had to be discarded, because 53 of 277 answers of the small reader could not be read: Ollama let the model write free text before the answer that the schema binds, and a reading was a list that could leave sentences out. After the repair none of the 472 readings of the new search and none of the 479 answers of the arms was unreadable ([the repaired call](../evidence/2026-12-28-reason-review/call-v2.md)).

**Described only.** Five further arms ran once, without a test. Among them: today's instruction of the product's section reader, adapted to one change per request, with the small model (5 of 30 error-free), and the large reader with the critic (19 of 30). No conclusion is drawn from them ([described arms](../evidence/2026-12-28-reason-review.md#described-only)).

**What followed.** The section reader of the import keeps its model, its prompt and its checks ([ADR-035](../adr/035-edition-import-section-reading.md), note of 29 December 2026). The choice of its model and instruction now has a first comparison; the decision is the author's. On 29 December 2026 the [larger reader with a critic](../evidence/2026-12-29-reviewed-reader.md) built into the import passed all five conditions (19 of 30 changes error-free in at least two of three passes, compared with 7 of 30 for the small reader in the experiment of 28 and 29 December; recounted afterwards per section 9 to 0, p 0.004), but it remains switched off because the demo passage check failed.

**Why it stays off.** That check compares the passages a model would get first for the two positions of the demo, 4700.00 and 1368.00. With the larger reader, three sentences about earlier history would stand as reasons, two of which the small reader files as reasons already, and four passages the author had approved would no longer be among the first. Three of these four drop out only because the model starts with five passages, and an approved reason that enters pushes another passage out. The new cases show the reader's other side. There are 16, each a change with one section, and nobody had judged them before. It showed no wrong reason in any pass, and it found only 5.5, 5.25 and 4.25 of the 9 reasons the author ticked. In 11 cases he ticked nothing. For 10 of these he named another section that gives the reason. In 6 the import asks about that section too, in 4 it does not, and there no reader can show the reason (entry 50 of the [ratings page](../evidence/human-ratings.md)).

**Tried once more.** On 30 December 2026 two added rules told the reader and its critic when an earlier request is history and when another change explains this one. In the [development trial](../evidence/2026-12-30-reader-history.md) both wordings left out the earlier history at the demo positions. On the 36 judged development cases they showed 21 and 22 wrong sentences over three passes against 10 with the first instruction, and both lost a required reason too often. Neither qualified for the repetition on the same 46 cases, so there is no second result by case or by section. The small local model still reads at import on both routes.

**Limits.** One judge, who is also the author. The changes were drafted by a model, where the product takes them from the official list. The judge also saw the printed page, the readers only the numbered sentences. 30 changes find only a large effect, and the answer on the critic rests on six changes, all in one direction. The three passes of the small model are hardly independent. The call was repaired after the judgement, and with it the small model writes the fields of an entry in another order than before. Numbers on the ten changes known before are too favourable for both instructions written by hand and are no part of the result ([limits](../evidence/2026-12-28-reason-review.md#limits), entry 47 of the [ratings page](../evidence/human-ratings.md)).

**Cost.** All paid requests of the experiment together, the discarded search included, come to USD 6.71.

## Search with a context line

A second experiment beside the product asked whether the search finds what an answer needs earlier when a model has written one line in front of each passage that says where it belongs. On 59 questions judged by the author, fewer passages had to be read than with today's search in 25 questions and more in 7. Against a heading that code sets for free, without a model, it was fewer in 19 and more in 10. By the rule fixed before the run both advantages are shown. Recounted afterwards with questions linked by any shared passage counted as one, the first holds and the second does not. The product's index did not change.

**What it is.** A passage taken out of its document often does not say what it is about: "This application is rejected" names neither the test nor the year. In [`experiments/context-search`](../../experiments/context-search/README.md) the model gets the whole commentary with each passage, one request per passage, and writes one line saying where that passage belongs. The search uses the line and the passage. A click shows both. Only the original counts as evidence. The method is Contextual Retrieval, published by Anthropic in September 2024. A page shows the same question searched twice, side by side, and opens as a file.

**Data.** 106 passages of nine editions of the BAG commentary, from July 2022 to July 2026, searched together. Of 60 questions 59 count. A model proposed 45, of which the author took 34 unchanged, reworded 10 and struck 1; he wrote the other 15 in everyday words. For each he ticked the sentences an answer needs (entry 48 of the [ratings page](../evidence/human-ratings.md)).

**Models.** `claude-opus-5-6` at effort medium wrote the lines. The passages, BM25, multilingual-e5-large and the fusion by rank are the product's.

**Unit and measure.** The unit is one question. Counted is how many passages must be read, from the top, until everything needed is there; more than 30 counts as 30. The test is the exact two-sided Wilcoxon signed-rank test for pairs, and "shown" means p below 0.05. The [rule](../evidence/2026-12-29-context-search/rule.md) with the measure, the two comparisons and their order was on GitHub before the questions were in the repository, and the run was made once.

| Comparison | Fewer passages with the line | Same | More | p | By the rule |
|---|---:|---:|---:|---:|---|
| line against today's search | 25 | 27 | 7 | 0.0002 | shown |
| line against a heading set by code | 19 | 30 | 10 | 0.0320 | shown |

**Recounted afterwards.** The rule counts every question alone, and several share a possible source passage, so the same line can affect them. With such questions as one, the line stays ahead of today's search (p 0.001). Against the heading p is 0.079, and between 0.023 and 0.079 depending on what counts as belonging together. So whether it takes a model to write the line stays open ([recount](../evidence/2026-12-29-logic-check.md#recounted-afterwards-nachträglich)).

| Search | Passages to read, mean | Median | Complete in the first 5 | Complete in the first 10 |
|---|---:|---:|---:|---:|
| today's search, over all nine commentaries | 8.64 | 4 | 35 of 59 | 40 of 59 |
| with a heading set by code | 6.64 | 3 | 39 of 59 | 46 of 59 |
| with the context line | 5.32 | 2 | 44 of 59 | 50 of 59 |

**Today's search is not the product's page here.** The page asks within one edition, where 73 of 76 questions were complete in the first five passages ([The 76 search questions](#the-76-search-questions-25-december-2026)). Asking across nine commentaries is the harder task, and the page was not measured with the line.

**Described only.** Further arms ran once, without a test: among them the two searches with the embedding model alone (4.80 passages in the mean with the heading, 4.76 with the line) and a counter-check in which every passage carries the line of another one (12.41). No conclusion is drawn from them ([described arms](../evidence/2026-12-29-context-search.md#described-only)).

**What followed.** Nothing in the product changed. Another text in front of the passages would be a new index, and its measurements would have to be repeated first ([ADR-031](../adr/031-passage-index.md), note of 29 December 2026).

**Limits.** One judge, who is also the author. A model proposed most of the questions, and their kinds were chosen where today's search leaves room, so the result holds for this mix and not for average use. A part of the gain can come from everyday words in the lines that the official text lacks. The second comparison does not hold in the recount. Only the finding was measured, not an answer ([limits](../evidence/2026-12-29-context-search.md#limits)).

**Cost.** The two sets of lines by Claude, one of them for a described comparison, come to USD 2.05, calculated from the tokens and list prices.

## Local models

The question was whether a larger local model may take the place of the first one, Qwen3-4B. In the comparison of 13 and 14 December 2026 it did not, and Qwen3-4B stayed. On 24 December 2026 the local route changed to Qwen3.5-9B, because that model held four limits fixed before the first counted run. The older rule would still not have let it pass.

A local model runs on the project's own computer, through the model server Ollama, and costs no API fee. The Claude API with `claude-opus-5-5` is the main path of the live demo, as the author decided on 12 December 2026. The default of the software is the local route when nothing is set, because that route needs no key ([ADR-033](../adr/033-local-models.md)). The two routes are described in [chapter 4, "Model routes"](04-solution-strategy.md#model-routes). Nothing in this section compares a local model with Claude: the capped reference run with Claude that ADR-033 names is not recorded.

### Which model each place asks

| Place | Model on the local route | Model on the Claude route |
|---|---|---|
| Search way "Agent" on the product page | `qwen3.5:9b-q4_K_M` | `claude-opus-5-5` |
| Option "Modell ordnet" on the product page | `qwen3.5:9b-q4_K_M` | `claude-opus-5-5` |
| Answer of the comparison arm | `qwen3.5:9b-q4_K_M` | `claude-opus-5-5` |
| Section reader of the import | `qwen3:4b-instruct-2507-q4_K_M` | `qwen3:4b-instruct-2507-q4_K_M` |

The first three places take `AGENT_DEFAULT_MODEL`, the section reader takes `DEFAULT_MODEL`, both in [`tools/commentary_rag/local_provider.py`](../../tools/commentary_rag/local_provider.py). The section reader stays on its model because the model's name is part of the key of the stored comparison, and the author's approvals for the product page hold under that key. Another reader would mean a new comparison and new approvals ([reason](../evidence/2026-12-24-local-model-switch.md#what-stays-on-qwen3-4b)). So the local route needs both local models, and the Claude route needs the section reader too.

### Comparison of 13 and 14 December 2026

**Asked:** does a larger local model answer correctly, fast enough and within the memory of one Mac? **Came out:** as the rule was written, no model passed.

**Data and rule.** Three development questions on the comparison of January and July 2026, asked live on the path where a model writes the answer. Six conditions were written before the first run:

1. The control question, asked with fixed settings, shows no false statement and withholds nothing true.
2. The two other questions agree with the official changes and cite the documented link between them.
3. A known false statement on that link appears in at most one of five runs with varied random seeds.
4. No run gives an invalid answer form or an invented citation.
5. A run takes at most 300 s with the model loaded (warm) and 600 s without (cold).
6. The Mac does not start to move memory to disk (swap).

| Model | Thinking | Conditions not met, as written | Slowest run, warm / cold |
|---|---|---|---|
| `qwen3:4b-instruct-2507-q4_K_M` | not sent | 1, 2, 3 and 4 | 41.5 s / 45.5 s |
| `qwen3.5:9b-q4_K_M` | off | 4; condition 3 not established, three of five seeds were run | 119.6 s / 140.0 s |
| `qwen3.5:9b-q4_K_M` | on | 1, 4 and 5 | 339.5 s / 280.7 s |
| `gemma4:12b-it-q4_K_M` | off | 4; condition 3 not established | 138.2 s / 163.5 s |
| `gemma4:12b-it-q4_K_M` | on | 1, 2, 4 and 5 | 1184.5 s / 787.8 s |
| `gemma4:26b-a4b-it-q4_K_M` | off | 1, 2 and 4 | 129.9 s / 84.1 s |
| `gemma4:26b-a4b-it-q4_K_M` | on | 1, 2, 4 and 5 | 720.8 s / 640.5 s |

Conditions 3 and 6 were not run for every row; the [full table](../evidence/2026-12-13-local-model-comparison.md#the-six-conditions-per-arm) says where. The three rows with thinking on were not measured fairly, because the request that counts tokens let these models write a whole answer first. For the same reason the times of every row but the first are upper bounds.

**14 December, the missing seeds.** With seeds 4 and 5, Qwen3.5-9B showed the known false statement in 0 of 5 runs. The author decided that day to read condition 4 on the answer a run ends with. Read so, Qwen3.5-9B met all six conditions ([step 1](../evidence/2026-12-14-local-answer-input.md#step-1-seeds-4-and-5-of-a1-and-the-rule-in-full)).

**14 December, a changed input.** A line was added to the facts the model receives: it quotes the sentence of the commentary that documents the link between two positions. On the seven answers where the line applies, Qwen3-4B had denied this link 8 times in 5 answers before, and 0 times after. Its shown statements that were false in a detail stayed at 5. On four questions the line was not built on, its first version also added errors of its own; the same day it was narrowed to whole sentences ([result in short](../evidence/2026-12-14-local-answer-input.md#result-in-short)). With this line the control answer of Qwen3.5-9B showed one statement that is false in a detail, so it no longer met condition 1. On 15 December the author decided to keep Qwen3-4B.

**Limits.** This is a development measurement and no evaluation result: three questions, one pair of editions, one Mac, one version of the model server. One reader classified the statements. In the author's blind sample of twelve, 6 verdicts agreed exactly, and in 4 that reader had been too lenient ([not verified, 13 December](../evidence/2026-12-13-local-model-comparison.md#not-verified); [what the numbers cannot show, 14 December](../evidence/2026-12-14-local-answer-input.md#what-the-numbers-cannot-show)).

### Measurement of 24 December 2026

**Asked:** does Qwen3.5-9B hold the four limits set for a change of the local route? **Came out:** it held all four, and a floor on the author's blind verdicts held as well.

**Data.** Development data on one change of the tariff list, January to July 2026, live on the local route. The comparison arm answered 32 questions, one run each. Eight more runs repeated the rule of 13 December, and the product page was asked its six questions in three rounds. Plan, limits and floor were fixed before the first counted run.

**What carries the change.** All rows are about `qwen3.5:9b-q4_K_M`.

| Limit | Allowed | Measured with `qwen3.5:9b-q4_K_M` | Result |
|---|---|---|---|
| Valid answers, comparison arm | at most 1 in 10 of the questions without one | 1 of 32 without one | holds |
| Time, comparison arm | each run at most 300 s warm, 600 s cold | 40 warm runs, slowest 110.5 s; 0 cold runs | holds |
| Memory | swap grows by at most 500 MB in a stage; model fully on the GPU after every run | growth 0 MB in each of 4 stages; 0 of 77 runs not on the GPU | holds |
| Product page | the six evidence answers equal those of `main`; at most 1 of 18 agent runs ends technically | 36 of 36 answers equal; 0 of 18 agent runs | holds |

- **The floor.** The author judged statements of the comparison arm blind, without seeing the question, the model or the check result. Of the 36 that the source check had released, he found 29 supported, 7 partly supported and 0 unsupported. Below 40 % supported or above 10 % unsupported, the change would have been taken back (entry 31 of the [ratings page](../evidence/human-ratings.md)).
- **The time was read without the second check**, which was not asked in these runs. **No counted run was cold**, so that half of the limit was not tested on 24 December.
- **Beside it, and no check of that limit:** on 26 December one question ran on the comparison page with both checks on. It took 83.1 s from a start without the model in memory and 51.1 s right after, one run each ([traces](../evidence/2026-12-26-model-traces/README.md); see also [Cost, tokens and latency](#cost-tokens-and-latency)).

**What does not carry the change.**

- **The rule of 13 December.** On the code of 24 December Qwen3.5-9B still misses condition 1, because its control answer states one thing that is false in a detail. Qwen3-4B meets all six conditions there. Conditions 1 and 3 rest on a session's reading and not on the author's ([both models under that rule](../evidence/2026-12-24-local-model-switch.md#the-rule-of-13-december-on-todays-code)).
- **Speed.** Qwen3.5-9B answers more slowly, as the table below shows.
- **A comparison of support.** Nobody compared how well the statements of the two models are supported. Every judged statement was drawn from the runs of Qwen3.5-9B. Three of the 45 judged statements stand word for word, with the same citations, in answers of Qwen3-4B too, which is no comparison.

| Model, comparison arm | Valid answers, 32 questions, one run each | All warm runs, without the second check: least / median / most |
|---|---:|---:|
| `qwen3.5:9b-q4_K_M` | 31 of 32 | 24 / 54.2 / 110.5 s |
| `qwen3:4b-instruct-2507-q4_K_M` | 32 of 32 | 22 / 37.5 / 54.2 s |

What the agent on the product page found with each local model stands in [Simple search and agent on the product page](#simple-search-and-agent-on-the-product-page). The second check of the comparison arm was measured on the local route together with this change; its result stands in [Release gate of the comparison arm](#release-gate-of-the-comparison-arm).

**Limits.** One change of the tariff list, one Mac, one run with fixed settings per question, and one rater, who builds the system. Statements of one answer are not independent of each other ([what this does not show](../evidence/2026-12-24-local-model-switch.md#what-this-does-not-show)). No result here says that the local model is good enough or as good as Claude. An earlier local result keeps its date and its model and holds for that model only.

## Cost, tokens and latency

The question was what one question costs, how many tokens it uses and how long a reader waits. On the product page the simple search calls no model and costs nothing, and the answer stood there in well under a second. A model that searches again or writes the answer takes seconds to minutes. The Claude route has a price for every call. On the local route the answering model costs nothing, but the models that check an answer of the comparison arm are paid on both routes. A click on «Fragen» on the main page is such a run: paid on the Claude route, and on both routes its checks are paid when their key is there.

Three terms come back below. A token is a piece of a word, the unit in which a provider bills what a model reads (input) and writes (output). The median is the middle value of several runs: half took less, half took more. Warm means that the model was already in memory, cold that it had to be loaded first.

Every amount is calculated from the token use the provider reported and from recorded prices: for Claude in [`tools/commentary_rag/pricing.json`](../../tools/commentary_rag/pricing.json), for the source check in [`claim_verifier.json`](../../tools/commentary_rag/claim_verifier.json) and for the second check in [`judge_v2.json`](../../tools/commentary_rag/judge_v2.json). The evaluation Z4 was booked in another way: each call of a judge there was booked at the dearer of the cost its client library reported and the recorded price, USD 15.13 against USD 14.97 from the price table for the main run ([Z4 primary run](../evidence/2026-12-11-z4-primary-run.md)). None is an invoice, and the electricity of the local model is not counted. Goal Z6 of the project asks for tokens, latency and cost per model and variant. The notebook [`notebooks/z6-change-analyst/TarifHub_ChangeAnalyst_Z6.ipynb`](../../notebooks/z6-change-analyst/TarifHub_ChangeAnalyst_Z6.ipynb) collects them, reads only saved files and calls no model.

**How to read the figures.** Each block below stands for one record, with its own day, questions and settings. A time from one block says nothing about a time from another. All runs named here are live runs.

### Product page

**The two search ways, 21 December 2026.** Six prepared development questions ran three times for each search way and route. The time is that of the browser, from loading the page until the answer stood there. The code builds the evidence answer before the model is asked, so the model's time and cost pay for the search decision alone.

| Route and search way | Model | Runs | Median time of a run | Cost of all runs, USD |
|---|---|---:|---:|---:|
| Local route, simple search | none | 18 | 0.313 s | 0 |
| Local route, "Agent" | `qwen3:4b-instruct-2507-q4_K_M` | 18 | 8.716 s | 0 |
| Claude route, simple search | none | 18 | 0.314 s | 0 |
| Claude route, "Agent" | `claude-opus-5-5` | 18 | 7.155 s | 1.293448 |

- One run of the search way "Agent" on the Claude route cost a median of USD 0.071980, between USD 0.064428 and USD 0.080044. The 18 runs used 285107 input and 7651 output tokens.
- The first run with "Agent" on each route also contains the loading of the search model. The slowest local run took 50.693 s in the browser.
- The shown answer was the same in all 36 runs with "Agent". The extra time and money bought search results, not another answer.

The page gives every question with its median, minimum and maximum ([time and cost per question, in German](../evidence/2026-12-21-search-ways/README.md#zeit-und-kosten-je-frage)). It holds for six prepared questions, one comparison of editions and two models ([limits, in German](../evidence/2026-12-21-search-ways/README.md#grenzen)).

**"Agent" with the larger local model, 24 December 2026.** On the same page the local route with `qwen3.5:9b-q4_K_M` took a median of 12.8 s for the agent step, at most 44.2 s, over six questions in three rounds. This clock started only after the search model was loaded. Counted with the whole request the median is 12.9 s and the slowest run 44.3 s ([the agent on the product page](../evidence/2026-12-24-local-model-switch.md#the-agent-on-the-product-page)).

**"Modell ordnet", 26 December 2026.** Here a model may put the approved sentences into another order. On the Claude route (`claude-opus-5-5`) the three requests took 2.9 s, 5.4 s and 5.3 s and cost USD 0.0237, 0.0171 and 0.0156. On the local route (`qwen3.5:9b-q4_K_M`) they took 34.9 s, 13.1 s and 12.8 s, and only the second gave an order the page could use. Each is one run ([record, in German](../evidence/2026-12-26-model-order/README.md)).

### Comparison arm

On the comparison arm a model writes, and other models check each statement: the source check with `gpt-6-luna` and `gpt-6.3-astra`, then the second check (V1b) with `gpt-6.3-astra`.

**Four traced runs, 26 December 2026.** A trace is a log with one entry per step of a run. All four runs asked the same question, on the pair 4700.00 and 1368.00. Each is a single run. The first belongs to the product page, the other three to the comparison page, with both checks switched on.

| Run | Page and route | Model | Time | Tokens in / out | Cost of the model, USD | Cost of the checking models, USD |
|---|---|---|---:|---:|---:|---:|
| 1 | product page, "Agent", Claude route | `claude-opus-5-5` | 39.6 s | 16938 / 277 | 0.0733 | no check |
| 2 | comparison page, Claude route | `claude-opus-5-5` | 63.3 s | 17186 / 4841 | 0.1656 | 0.4594 |
| 3 | comparison page, local route, model not loaded | `qwen3.5:9b-q4_K_M` | 83.1 s | 4421 / 565 | 0.0000 | 0.1518 |
| 4 | comparison page, local route, right after run 3 | `qwen3.5:9b-q4_K_M` | 51.1 s | 4421 / 565 | 0.0000 | 0.1540 |

- **Run 1 measures the search decision only.** The answer of the product page stood there before. Of the 39.6 s, 32.8 s passed before the model was asked for the first time, because the search model was still loading: it was the first run after the start of the API.
- **Runs 3 and 4 stayed within the time limits** set on 24 December 2026: 600 s from a start without the model in memory, 300 s right after. The two checks together took 23 % of run 3 and 35 % of run 4.
- **In runs 2 to 4 the checks cost more than the writing.** Tokens of the source check are not recorded, only its number of calls, time and cost per model.

The four runs show that the path holds technically. They say nothing about the quality of an answer, they do not compare the two routes, and another run can take longer ([record with its limits, in German](../evidence/2026-12-26-model-traces/README.md#grenzen)).

**Runs of the main page, 28 and 29 December 2026.** The main page runs the same loop for a prepared question. Each row is one run, asked in a browser; the time is the one the page gives for the run. No row is compared with another, and nobody rated these statements.

| Day | Question | Model that writes | Time | Cost, USD | Statements written | Shown |
|---|---|---|---:|---:|---:|---:|
| 28 December | 4700.00 with 1368.00 | `claude-opus-5-5` | 69.5 s | 0.74 | 14 | 9 of 14 |
| 28 December | 1012.00 with 1745.00 | `claude-opus-5-5` | 35.8 s | 0.27 | 5 | 2 of 5 |
| 28 December | 4700.00 with 1368.00 | `qwen3.5:9b-q4_K_M`, local | 84.2 s | 0.11, for the checks alone | 8 | 3 of 8 |
| 28 December | 4700.00 with 1368.00 | `claude-opus-5-5`, without a key for the judges | 42.9 s | 0.17 | 15 | 2 of 15, confirmed by code |
| 29 December | 4700.00 with 1368.00 | `claude-opus-5-5` | 59.7 s | 0.65 | 15 | 8 of 15 |
| 29 December | 4700.00 with 1368.00 | `claude-opus-5-5` | 74.8 s | 0.91 | 20 | 15 of 20 |

They show that the page follows the server, and nothing about the quality of a model ([28 December, in German](../evidence/2026-12-28-ai-engineering-console.md#gemessen), [29 December](../evidence/2026-12-29-known-faults-repaired.md#real-runs-on-29-december)).

**The time limits of the local route, 24 December 2026.** `qwen3.5:9b-q4_K_M` had to answer within 300 s warm and 600 s cold. Of 40 warm runs the slowest took 110.5 s. On the 32 questions of the comparison path, one run each, the median was 54.2 s. Two things limit this reading. The times hold the source check but not the second check, which was not asked in these runs: one call of it took a median of 8.2 s. And no counted run was cold. Runs 3 and 4 above stand beside this limit as one question with one run each. They do not check it ([the four limits](../evidence/2026-12-24-local-model-switch.md#the-four-limits)).

**Four answers with both checks, 20 December 2026.** Two pairs of positions were asked once on each route. The time runs from the click to the answer of the API.

| Question | Route and model | Time | Tokens in / out | Cost of the model, USD | Cost of the checking models, USD |
|---|---|---:|---:|---:|---:|
| 4700.00 with 1368.00 | local, `qwen3:4b-instruct-2507-q4_K_M` | 50.6 s | 4644 / 696 | 0.000000 | 0.167007 |
| 4700.00 with 1368.00 | Claude, `claude-opus-5-5` | 62.6 s | 17166 / 4588 | 0.160424 | 0.603644 |
| 1012.00 with 1745.00 | local, `qwen3:4b-instruct-2507-q4_K_M` | 46.4 s | 3360 / 844 | 0.000000 | 0.080076 |
| 1012.00 with 1745.00 | Claude, `claude-opus-5-5` | 25.4 s | 4920 / 1369 | 0.047060 | 0.069424 |

The token counts leave out the checking models. The same day also gave eight answers of the product page. Their clock starts before the page loads, so the two kinds of time cannot be compared ([the twelve answers, in German](../evidence/2026-12-20-agent-live/README.md)).

**The demo question at the highest effort, 13 December 2026.** This record is older than the release gate. On the path where a model writes the answer, which later became the comparison arm, five recorded runs put the same question, on position 4700.00, to `claude-opus-5-5` on the Claude route at effort `max`, the highest of the levels that set how much the model thinks. The five runs took a median of 214.6 s, between 170.1 s and 238.2 s, and cost between USD 0.489440 and USD 0.681904 each. The second call, which writes the answer, took 86 to 90 % of the time: the waiting time follows the number of tokens the model spends on thinking. This is one question on one machine on one afternoon ([limits](../evidence/2026-12-13-demo-claude-runs.md#limits)). The notebook also keeps the runs of 2 December 2026, with an earlier form of this path. They are not repeated here.

### Evaluation with frozen questions (Z4)

Z4 has no page: a program put 20 frozen questions to `claude-opus-5-5` at effort `high` in three variants, on 9 and 10 December 2026. A cell is one question in one variant, run once.

| Variant | Cells | Calls | Tokens in / out | Cost, USD | Seconds per cell, median / most |
|---|---:|---:|---:|---:|---:|
| A, fixed retrieval | 20 | 20 | 127,422 / 14,262 | 0.7949 | 6.2 / 13.4 |
| B, bounded agent | 20 | 31 | 167,296 / 15,688 | 0.9829 | 8.0 / 15.2 |
| C, agent with records of the regex arm | 20 | 31 | 241,188 / 18,111 | 1.3270 | 9.3 / 13.5 |

Per answered cell that is USD 0.040 under A, 0.049 under B and 0.066 under C.

Judging the answers cost more than writing them. The generator cost USD 3.10, the four judge models USD 15.13, of which `gemini/gemini-4-carbon` alone took USD 13.22. A second run on 11 December 2026, 20 answers with a planted error, cost USD 4.51 for the judges. That second run made 288 calls. Not published are the cost of the judges per variant and the tokens of that second run ([calls, tokens and latency](../evidence/2026-12-11-z4-primary-run.md#61-calls-tokens-and-latency-per-variant-and-per-judge-model-main-run)).

### The pilot

The pilot ran from the command line, with `claude-opus-5-5` at effort `max`.

- **Phase 2, 15 November 2026:** eight development questions, one run each, 8 calls, USD 1.930804. A single answer took between 36.3 s and 211.4 s ([attempts](../evidence/2026-11-15-commentary-generation.md#attempts)).
- **Phase 3, 21 November 2026:** six frozen questions under three conditions, one run each, 24 calls, USD 4.569196 ([costs](../evidence/2026-11-21-phase3-E-comparison.md#costs-what-the-additional-search-cost)).
- **Phase 4, 29 November 2026:** 19 cases under three conditions, 57 cells, 76 calls, USD 11.77676 ([ADR-027](../adr/027-coverage-decision.md)).

### Import and start

**Import of an edition, 13 December 2026.** One native import of the edition of 1 July 2026 took 2 min 4 s. The section reader, the local model step with `qwen3:4b-instruct-2507-q4_K_M`, took 71.7 s of it in 10 calls. It was started through the API. The page does not show the click in the browser ([the route to the comparison](../evidence/2026-12-13-demo-claude-runs.md#environment)).

**Start of the API, 26 December 2026.** The API loads its search model, the embedding model e5, beside its start. In three starts it answered after 1.9 s, 1.8 s and 1.8 s, and the search model was ready after 11.2 s, 11.2 s and 11.0 s. In the very first start, with the file read from the disk, this took 33.5 s. A question that needs the search model waits for it. After loading, the API holds about 3.8 GB of memory on this Mac ([addendum of 26 December, in German](../evidence/2026-12-26-model-traces/README.md)).

### Where the figures are recorded

The cost figures come from the project's own ledgers, with one exception: the checks of the comparison arm stand in no ledger. Their cost comes from the records of the runs: USD 0.920151 for the four answers of 20 December 2026, and the amounts of the three traced runs of 26 December 2026.

Not every answer has a trace. Each answer a model writes on the comparison arm is one trace, for the comparison page and for the main page, and so is each ad-hoc brief, the summary of the official changes that code builds for chosen positions. The evidence answer of the product page has none, because no model writes it. The search decision of "Agent" and the ordering by a model beside it have one each. Traces are written only when a receiver for them is set. None was set for the runs of 20 and 21 December 2026, and the traces of the Z4 runs are not in the repository. How a trace is built is described in [chapter 8, "Tracing"](08-crosscutting-concepts.md#tracing), and how a spending limit works in [chapter 8, "Books and spending protection"](08-crosscutting-concepts.md#books-and-spending-protection).

### What the whole project cost

| Part | Amount | Where it comes from |
|---|---:|---|
| API use up to 31 December 2026 | about CHF 600 including VAT | statement of the author, 1 January 2027, from the providers' billing pages for 3 to 31 December and the recorded runs before |
| Subscriptions, not added | about CHF 360 a month | statement of the author, 1 January 2027: Claude, ChatGPT and Google together |

The first amount is what was used at Anthropic, OpenAI and Google. Credit that is left is not counted. TypeSafe is not in it; the records name less than USD 0.10 for that provider. The author also uses the subscriptions for his work, so they stand apart.

The recorded runs, up to 1 January 2027, come to USD 669.96, calculated from tokens and recorded prices, without VAT ([43 records](../evidence/2026-12-31-recorded-model-cost.md)). This is the same use seen from the records and is not added either. The two amounts need not agree: trials without a record are missing from the calculation, and some records count cached input at the full price.

More than half of the calculated amount, USD 394.62, went into one measurement: the comparison of the source check with four variants of a second judge on 16 December 2026. USD 338.73 of that was for `gemini-4-carbon`. Five rules were fixed before the measurement. Three of them could be read that day, and only variant V1b, with `gpt-6.3-astra`, met all three ([record](../evidence/2026-12-16-judge-v2.md)); how it did on the other two stands under [The second check (V1b)](#the-second-check-v1b). It is now the second check of the comparison arm.

Interim report 1 had planned USD 35 to 115, with a ceiling of USD 300 and without the subscriptions. Both amounts are above that ceiling ([changes since the interim reports](../method/changes-since-interim-reports.md)).

### What these figures do not show

- Each record comes from one machine, and the time on the Claude route also depends on how fast the provider answers on that day.
- Many are single runs. The next run can take longer or cost more.
- They do not say which route or which model answers better.

## Human ratings

People read what the project produced beside the originals of the Swiss Federal Office of Public Health (BAG) and gave a verdict. This section lists every such rating with its own denominator. In short: people found flaws that the checking models had passed, they found true statements that the checks had held back, and two people did not always reach the same verdict on the same answer.

Each row below is one entry of the page [human ratings](../evidence/human-ratings.md) (in German) and keeps its number there. That page gives for each entry the file, the criteria, what followed and the limits. The number in the first column links to the entry, to its group of entries, or to the page.

How to read the tables:

- **Three numbers in a row** mean supported, partly supported, not supported. On the German sheets the words are `belegt`, `teilweise` and `unbelegt` or `nicht belegt`. "Supported" means that the source shown beside a statement carries it.
- **Released** means that the release gate of the comparison arm let a statement through. **Withheld** means that it did not.
- **Complete** and **useful** are two separate verdicts on a whole answer.
- **Material** says whether the cases belong to development, to the frozen test or to the product.
- **The counts are not added up.** The entries use different scales, and many cases come back in a later entry. No row is combined with another.
- **A later verdict never replaces an earlier one.** Where one person judged a changed answer again, knowing the change, that is no independent measurement.

All dates are in 2026. All ratings are the author's, except entry 45.

### Answers of the pilot and of the frozen questions

A model, `claude-opus-5-5`, wrote these answers, first in the pilot, later for the evaluation with frozen questions (goal Z4), which ran outside every page of the product. The exceptions are entry 5, which is about questions, and the answers of entry 7, which the author wrote himself.

| Entry | Date | What was rated | Extent | Result | Material |
|---|---|---|---|---|---|
| [1](../evidence/human-ratings.md) | 15 Nov | stored answers of the pilot to development cases | 8 answers, 48 statements | 48 of 48 supported; relevant: 27 yes, 14 partly, 7 no; 14 of 19 required statements covered | development |
| [2](../evidence/human-ratings.md#2--eine-antwort-des-agenten-auf-den-fall-d1-21-november-2026) | 21 Nov | one answer of the pilot's agent | 17 statements | supported: 16 yes, 1 partly, 0 no | development |
| [3](../evidence/human-ratings.md#3--drei-suchvarianten-in-phase-3-verblindet-21-und-22-november-2026) | 21 and 22 Nov | three search variants of the pilot, blinded: fixed search with 5 passages, with 10 passages, and the agent | 6 cases, 18 answers, 124 statements | overall verdict "yes" in 3, 4 and 5 of 5 cases; the sixth case is reported apart | development |
| [4](../evidence/human-ratings.md#4--drei-suchvarianten-in-phase-4-verblindet-25-und-29-november-2026) | 25 and 29 Nov | three search variants of the pilot in Phase 4, blinded; a model rated first, the author checked and confirmed every line | 19 cases, 57 answers | 18 of 19 cases solved by each variant, no difference shown | development |
| [5](../evidence/human-ratings.md) | 8 Dec | the questions for Z4 | 20 questions in 5 families | 20 questions released and frozen | test |
| [6](../evidence/human-ratings.md#6--referenz-e1-11-dezember-2026) | 11 Dec | answers of Z4, the reference E1 for the judge models | 20 answers | 16 yes, 4 partly, 0 no | test |
| [7](../evidence/human-ratings.md#7--20-kontrollantworten-mit-eingebautem-fehler-11-dezember-2026) | 11 Dec | control answers, written by the author | 20 answers with one error each | no judge model said "yes" | test |
| [8](../evidence/human-ratings.md#8--nachgelesene-antwort-und-ursachen-nach-e1-und-am-20-dezember-2026) | after E1, and 20 Dec | one answer outside E1, then the causes of the answers not rated "yes" | 1 and 5 answers | "no"; causes: retrieval 3, conclusion 1, judge 1 | test |
| [44](../evidence/human-ratings.md#44--20-weitere-antworten-aus-z4-26-dezember-2026) | 26 Dec | 20 further answers of Z4 | 20 answers | 13 yes, 2 partly, 5 no | test |
| [45](../evidence/human-ratings.md#45--60-antworten-beurteilt-von-einer-fachperson-26-dezember-2026) | 26 Dec | **not the author, but a specialist with tariff experience:** the answers of entries 6, 7 and 44, blind | 60 answers | the 40 ordinary answers: 21 yes, 9 partly, 10 no; the 20 with a planted error: 20 no; on the 20 answers of entry 6, 14 of 20 verdicts are the same as the author's, Cohen's kappa 0.45 | test |

A family is a group of commentary sections that name the same position, that is, the same numbered laboratory analysis of the tariff list. Claude drafted the 20 questions of entry 5, and the author checked them himself, by hand, and released them ([ADR-036](../adr/036-evaluation-data-and-judges.md), note of 22 December 2026). What the judge models did with these answers stands under [Frozen questions and model judges](#frozen-questions-and-model-judges).

### Statements of the comparison arm

A model wrote these statements on the path that is the comparison arm today. Until 20 December it was the default of the product. Entry 16 is different: its statements were constructed for a test and come from no answer.

| Entry | Date | What was rated | Extent | Result | Material |
|---|---|---|---|---|---|
| [9](../evidence/human-ratings.md#9--blindstichprobe-gegen-eine-vorlage-14-dezember-2026) | 14 Dec | a blind sample of statements of local models that a coding session had labelled before | 12 statements | 1 right, 5 wrong, 6 wrong in a detail; the earlier labels were too lenient in 4 of 12 cases | development |
| [10](../evidence/human-ratings.md#10--25-gezeigte-aussagen-bogen-s4-15-dezember-2026) | 15 Dec | statements the product showed (sheet S4) | 25 statements | 22 supported, 3 partly, 0 not | development |
| [11](../evidence/human-ratings.md#aussagen-des-produkts-am-bag-original) | 16 Dec | a stricter standard, and verdicts by it | 12 verdicts, 6 rewritten statements | 9 blind: 3 supported, 6 partly, 0 not; 3 open: 0 supported, 3 partly, 0 not | development |
| [12](../evidence/human-ratings.md#12--45-freigegebene-aussagen-bogen-s2-16-dezember-2026) | 16 Dec | released statements (sheet S2) | 45 statements | 40 supported, 3 partly, 2 not | development |
| [13](../evidence/human-ratings.md#aussagen-des-produkts-am-bag-original) | 16 Dec | all statements on five new questions, released or not (sheet S3) | 60 statements | 32 supported, 20 partly, 8 not | development |
| [14](../evidence/human-ratings.md#14--71-freigegebene-aussagen-bogen-zu-paar-b-19-dezember-2026) | 19 Dec | released statements from six selections of positions | 71 statements | 36 supported, 31 partly, 4 not; 35 of 71 not fully supported | development |
| [16](../evidence/human-ratings.md#aussagen-des-produkts-am-bag-original) | 18 Dec | constructed statements that give a reason for a tariff change | 51 statements | 9 supported, 3 partly, 39 not | development |
| [24](../evidence/human-ratings.md#24--52-freigegebene-aussagen-mit-genaueren-quellenorten-16-und-23-dezember-2026) | 16 and 23 Dec | the statements of entry 12 with more exact places in the source; 46 of the 52 rows repeat a verdict of entry 12 | 52 rows with 45 different statements | 49 supported, 3 partly, 0 not | development |
| [25](../evidence/human-ratings.md) | 16 and 23 Dec | all statements of six live runs of 17 December on three questions, released or not | 32 statements in 30 rows | 29 supported, 3 partly, 0 not; 0 of 21 released statements not fully supported, 8 of 11 withheld statements fully supported; to be read with the 35 of 71 of entry 14 | development |
| [31](../evidence/human-ratings.md#31--45-aussagen-des-neuen-lokalen-modells-blatt-45-24-dezember-2026) | 24 Dec | statements of `qwen3.5:9b-q4_K_M`, the new model of the local route, blind | 45 statements | 33 supported, 11 partly, 1 not; of the 36 statements that the first check (the source check) had released, before the second check read them, 7 not fully supported; 4 of the 9 others fully supported | development |
| [43](../evidence/human-ratings.md#aussagen-zum-zweiten-mal-beurteilt) | 26 Dec | released statements of entry 14 a second time, and withheld ones never judged before | 32 and 8 statements | 23 of 32 the same in "supported" against "not fully supported", 19 of 32 on all three levels; the 8: 3 supported, 4 partly, 1 not | development |
| [52](../evidence/human-ratings.md#der-versuch-mit-dem-eigenen-abschnitt-zuerst) | 31 Dec | drafts on 4700.00 from two starts, in a shuffled order and without the names of version, route and model | 6 drafts | Claude, before: correct 2 of 2, complete 2 of 2, useful 2 of 2; Claude, with the change: correct 2 of 2, complete 1 of 2, useful 2 of 2; local model, before: correct 1 of 1, complete 0 of 1, useful 0 of 1; local model, with the change: correct 1 of 1, complete 0 of 1, useful 0 of 1 | development |

**Entries 14 and 25 belong side by side.** On 19 December the author found 35 of 71 released statements not fully supported. In the six runs of 17 December, on three other questions, it was 0 of 21 released statements, and there the gate had also held back statements that he found fully supported, 8 of 11. The 0 of 21 is no error rate of the gate: only 3 of those 32 statements had a flaw at all, so the runs say little about how well it finds one. The 71 statements come from six selections of positions, although their sheet is named after one pair. What the gate held back on 19 December was not judged on that sheet. More stands under [Release gate of the comparison arm](#release-gate-of-the-comparison-arm).

**Entry 52 is about whole drafts, on one question.** The tested change to the first passages is not in use. The author built the system and knew the change that was measured. The sheet named no version, but the wording could suggest it. At most two drafts per route and version are examples and no rate ([record](../evidence/2026-12-31-own-section-first.md#the-authors-judgement)).

### Approval sheets of the product page

On the product page code builds the evidence answer, and a sentence of the BAG commentary appears there only after the author approved it. The sheets below record these decisions. They approve sentences and fixed forms for groups of positions. They are no verdict on a whole answer, and no sheet is added to another.

| Entry | Date | What was decided | Extent | Result | Material |
|---|---|---|---|---|---|
| [17](../evidence/human-ratings.md#17--freigabebogen-der-belegantwort-20-bis-23-dezember-2026) | 20 to 23 Dec | sentences for the first four positions and their two pairs | 53 rows in the last state | 21 Dec: 21 approved, 10 "do not show", 5 blocked by code; 22 Dec: 24, 7 and 5; 23 Dec, 42 rows: 29, 8 and 5; 23 Dec, 53 rows: 35, 13 and 5; 23 Dec, 53 rows with two decided again: 37, 11 and 5 | product |
| [32](../evidence/human-ratings.md) | 24 Dec | sentences for the other changed positions | 24 questions on 170 positions | 19 yes, 3 no, 2 unsure | product |
| [33](../evidence/human-ratings.md) | 24 Dec | a supplement on the five questions of entry 32 without a "yes" | 8 questions on 38 positions | 8 yes, 0 no, 0 unsure; the refused sentence F05 stayed refused that day | product |
| [34](../evidence/human-ratings.md#34--kurzfassungen-am-anfang-der-antworten-25-dezember-2026) | 25 Dec | the short statements at the top of the answers, some in his own words | 16 questions on 167 positions | 12 yes, 1 version B, 1 both, 2 no; for both refused texts he wrote his own | product |
| [41](../evidence/human-ratings.md#die-antworten-des-produkts) | 25 Dec | commentary sentences he had never been asked about for these positions | 17 questions on 162 positions | 4 yes, 12 no, 1 choice of display | product |

**Entry 41 shows how a check of one's own can be blind.** On 25 December the author found ten answers of the product page incomplete, all for the same missing sentences. The omission was not his: four sentences of that section had never been offered to him for display. The coverage check asked only for sentences that name a position number, and these name none, so it reported nothing. Since then a check also asks for every sentence and footnote of a section that an answer quotes ([the finding, and why it happened](../evidence/2026-12-25-second-round-fixes.md#the-finding-and-why-it-happened)).

### Whole answers of the product page

Code built these answers, and no model wrote a sentence in them. Entry 15 also holds four answers of the comparison arm, entry 37 compares two orders of the same sentences, and entry 51 is about the excerpts that the main page shows, not about whole answers.

| Entry | Date | What was rated | Extent | Result | Material |
|---|---|---|---|---|---|
| [15](../evidence/human-ratings.md#aussagen-des-produkts-am-bag-original) | 20 Dec | twelve live answers of two pages | 8 answers of the product page, 4 of the comparison arm | by page and route in the table below; the entry's totals mix both pages and are not repeated here | development |
| [21](../evidence/human-ratings.md#21--einfache-suche-und-agent-21-dezember-2026) | 21 Dec | the six prepared answers, in the comparison of the two search ways | 36 units, 6 answers, 81 pairs of a question and a passage | 27 of 27 units with a source supported; 6 of 6 answers useful, 3 of 6 complete; for 3 of 81 pairs something is missing in the answer (version 1 of the sheet: 5) | development |
| [22](../evidence/human-ratings.md#nach-den-freigaben-vom-22-dezember) | 22 Dec | the three answers that had been incomplete, with three more sentences | 3 answers | 3 of 3 useful, 1 of 3 complete | development |
| [23](../evidence/human-ratings.md#nach-den-freigaben-vom-23-dezember) | 23 Dec | the two that were still incomplete, with five more sentences | 2 answers | 2 of 2 useful, 1 of 2 complete | development |
| [26](../evidence/human-ratings.md#nach-den-entscheiden-zu-abschnitt-25) | 23 Dec | 1368.00 and its pair with 4700.00, with six more sentences | 2 answers | 2 of 2 useful, 2 of 2 complete | development |
| [27](../evidence/human-ratings.md#nach-dem-zweiten-entscheid-zu-z48-und-z53) | 23 Dec | the same two, with two more sentences | 2 answers | 0 of 2 useful, 2 of 2 complete | development |
| [28](../evidence/human-ratings.md#nach-dem-umbau-der-antwort) | 23 Dec | the same two with the same sentences, the result first | 2 answers | 2 of 2 useful, 2 of 2 complete | development |
| [37](../evidence/human-ratings.md#37--feste-reihenfolge-gegen-die-eines-modells-26-dezember-2026) | 26 Dec | the fixed order of the sentences against a model's order, blind | 3 comparisons out of 6 requests | the model's order read better in 2, the fixed one in 1; no difference in 0, not decidable in 0 | development |
| [38](../evidence/human-ratings.md#38--die-sechs-antworten-der-vorbereiteten-fragen-24-dezember-2026) | 24 Dec | the answers to the six prepared questions | 6 answers, 14 verdicts | correct 6 of 6, complete 4 of 4, useful 4 of 4 | product |
| [39](../evidence/human-ratings.md#die-antworten-des-produkts) | 25 Dec | sample of the changed positions, round 1 | 20 answers | correct 19 of 20, complete 16 of 20, useful 14 of 20 | product |
| [40](../evidence/human-ratings.md#40--stichprobe-runde-2-25-dezember-2026) | 25 Dec | sample, round 2, after the first correction | the same 20 answers, and 5 never shown before | the same: correct 20 of 20, complete 15 of 20, useful 20 of 20; never shown: correct 5 of 5, complete 0 of 5, useful 5 of 5 | product |
| [42](../evidence/human-ratings.md#42--stichprobe-runde-3-25-dezember-2026) | 25 Dec | sample, round 3, after the second correction | 18 answers in four groups of 10, 2, 5 and 1 | "yes" to all three questions in every group: 10 of 10, 2 of 2, 5 of 5 and 1 of 1 | product |
| [46](../evidence/human-ratings.md#nach-dem-umbau-der-antwort) | 27 Dec | the pair 4700.00 with 1368.00 with the same sentences, those of each position folded | 1 answer | 1 of 1 useful, 1 of 1 complete | development |
| [51](../evidence/human-ratings.md#51--die-sechs-kurzantworten-der-hauptseite-drei-runden-30-und-31-dezember-2026) | 30 and 31 Dec | the short answers of the main page, which are excerpts of the answers to the six prepared questions, in three rounds | round 1: all 6; round 2: the 4 whose display had changed; round 3: 4700.00, the only one whose display had changed again | round 1: correct 6 of 6, complete 2 of 6, useful 2 of 6; round 2: correct 4 of 4, complete 4 of 4, useful 3 of 4; round 3: correct 1 of 1, complete 1 of 1, useful 1 of 1 | product |

The verdicts of entry 15, 20 December, live, by page and route ([the author's verdict, in German](../evidence/2026-12-20-agent-live/README.md#erhans-urteil)). A line shows one value, text, sentence or notice of an answer:

| Page | Route and model | Lines with a source supported | Lines that fit the question | Answers complete |
|---|---|---|---|---|
| product page | Claude, `claude-opus-5-5` | 48 of 48 | 46 of 56 | 4 of 4 |
| product page | local, `qwen3:4b-instruct-2507-q4_K_M` | 48 of 48 | 46 of 56 | 4 of 4 |
| comparison arm | Claude, `claude-opus-5-5` | 16 of 16 | 14 of 18 | 1 of 2 |
| comparison arm | local, `qwen3:4b-instruct-2507-q4_K_M` | 10 of 10 | 10 of 10 | 1 of 2 |

On the product page these are two questions, each shown four times with the same content, so two different answers and not eight observations. The models there decided on further searches and on the order of sentences and wrote nothing. The next day, in entry 21, with 21 sentences approved on the sheet, the author found the answer on one of these two pairs, 4700.00 with 1368.00, incomplete. Both verdicts stand.

What these verdicts do not show:

- **Entries 22, 23, 26 to 28 and 46** are later verdicts of the same person, who knew each change and had approved the sentences himself. They do not replace the 3 of 6 of entry 21.
- **Entry 51** has one judge, the author, who builds the system and knows the answers. In rounds 2 and 3 he also knew what had been missing and [what had been changed](../evidence/2026-12-30-short-answer-reasons.md). An answer that is repaired until it passes shows that the named fault is gone, and not how a new answer would fare. The short answers to 1012.00 and 1745.00 are nearly the same, so six verdicts are not six separate cases. A later "yes" does not turn an earlier "no" into a "yes" ([limits](../evidence/2026-12-30-short-answers-judged.md#limits)).
- **Entries 39, 40 and 42** concern answers chosen on purpose, one pair of editions, and a judge who knew the finding from round 2 on. They say nothing about the 174 changed positions as a whole. He wrote that he judged completeness more strictly in round 2 than in round 1, so the lower count alone shows no decline ([limits, in German](../evidence/2026-12-26-product-answers/README.md#grenzen)).
- **Entry 37** has three comparisons and proves no general advantage. The fixed order stays the default, as fixed before the first request.
- **Whether a person without prior knowledge understands the page** was not tested ([limits, in German](../evidence/2026-12-27-plain-console.md#grenzen)).

The answers themselves and what was corrected stand under [Answers of the product page](#answers-of-the-product-page).

### Labels, search questions and the section reader

Here the author's verdict is the reference against which code counts what a search or a model found. Entry 30 was not blinded, and its poor result is explained under [Section reader of the import](#section-reader-of-the-import).

| Entry | Date | What was rated | Extent | Result | Material |
|---|---|---|---|---|---|
| [18](../evidence/human-ratings.md#freigaben-und-quellen) | 20 Dec | training labels of the change extractor (LoRA experiment) | 28 of 132 rows | 15 right, 13 to correct, 0 to discard | training and development |
| [29](../evidence/human-ratings.md) | 22 and 23 Dec | the other training labels | 104 of 132 rows | 96 confirmed, 5 corrected, 3 discarded | training and development |
| [30](../evidence/human-ratings.md#der-abschnittsleser) | 24 Dec | reasons and descriptions in the commentary, as the reference for the section reader of the import, the local model `qwen3:4b-instruct-2507-q4_K_M` | 10 changes, 118 pairs of a sentence and a change | 10 reasons, 10 descriptions; the reader shows 3 of the 10 reasons, and 3 of the 8 reasons it shows are confirmed | development |
| [35](../evidence/human-ratings.md#35--40-suchfragen-satz-a-24-dezember-2026) | 24 Dec | search questions and the sentences that answer them, set A | 40 questions with 70 evidence sentences | 28 drafts: 14 taken over, 14 made more precise; for 8 of the 28 the evidence sentences corrected | development |
| [36](../evidence/human-ratings.md#36--39-suchfragen-satz-b-25-dezember-2026) | 25 Dec | search questions and the sentences that answer them, set B | 39 questions with 73 evidence sentences | 28 taken over, 11 reworded, 0 dropped; 36 answered in full, 3 not quite | development |
| [47](../evidence/human-ratings.md#der-versuch-mit-leser-und-gegenleser) | 28 Dec | reasons in the commentary for changes of ten editions, as the reference for the experiment with reader and critic | 56 changes, 404 pairs of a sentence and a change | 93 reasons; at least one for 47 of 56 changes; 0 not decidable | development and, for 30 changes, measurement |
| [48](../evidence/human-ratings.md#der-versuch-mit-der-kontextzeile) | 28 Dec | questions and the sentences that answer them, for the experiment with the context line | 60 questions on nine commentaries, 143 marked sentences | 45 proposals: 34 taken over, 10 reworded, 1 struck; 15 written by the author; 59 count | measurement |
| [49](../evidence/human-ratings.md#49--160-neue-antworten-und-die-aussagen-dazu-29-dezember-2026) | 29 Dec | new answers to 100 questions, as the reference for the judges, blind; with them statements of the product and constructed ones for the check on the asked position | 100 and 60 answers with 372 and 142 statements; 34 answers of the product with 195 statements; 40 constructed statements; a supplement of 14 answers with 95 statements | the 100: 57 yes, 34 partly, 9 no; the 60: 25 yes, 24 partly, 11 no | measurement |
| [50](../evidence/human-ratings.md#das-grosse-modell-im-import) | 29 Dec | reasons in the commentary for new changes, as the reference for the larger reader built into the import | 16 cases of a change with one section, 100 pairs of a sentence and a change | 9 reasons in 5 of 16 cases; for 10 of the other 11 the author named another section that gives the reason; 0 not decidable | measurement |

The author checked all 132 labels in use for the LoRA experiment, 28 on 20 December and 104 on 22 and 23 December 2026: 111 confirmed, 18 corrected, 3 discarded ([what the author judged](../evidence/2026-12-23-z3-dataset-v2.md#what-erhan-judged); entries 18 and 29). The corrections of the two entries do not compare: in entry 18 a wrongly cut evidence passage counted as a correction, in entry 29 he marked the passage himself. Interim report 1 (4.1) had promised a check of at least 20 percent.

Entry 47 is the reference of the experiment under [Reader, critic and a rewritten instruction](#reader-critic-and-a-rewritten-instruction): the sheet showed each section as numbered sentences with the printed page beside it, and no answer of a model.

Entry 48 is the reference of the experiment under [Search with a context line](#search-with-a-context-line). The author ticked the sentences before he saw any ranking for his questions.

Entry 49 is the reference under [100 more answers](#100-more-answers-29-december-2026) and for [the check on the asked position](../evidence/2026-12-29-judge-more-answers/position/README.md). 79 of its 100 questions are those of entries 35 and 36. The 60 further answers come from a reserve that opened because the 100 held fewer than 20 "no", so the two groups are not added.

Entry 50 is part of the reference for the larger reader in the import, together with entries 30 and 47 ([why it stays off](#reader-critic-and-a-rewritten-instruction)). The sheet showed each section with the printed page beside it, and no answer of a model.

The search questions of entries 35 and 36 are not the frozen questions of entry 5. A model drafted 28 questions of set A and all 39 of set B, and the author checked the drafts. The other 12 are worded with AI. He marked the evidence sentences of all of them himself.

### Sources and reference values

| Entry | Date | What was decided or read | Extent | Result | Material |
|---|---|---|---|---|---|
| [19](../evidence/human-ratings.md#19--zulassung-von-quellen-und-nutzungsrechte-6-19-und-20-dezember-2026) | 6, 19 and 20 Dec | sources and rights of use | 2 commentaries, 1 handbook, 1 archived page, 1 assessment | commentaries, handbook and archived page admitted; the Analysenliste and the commentaries assessed as not protected by copyright, which is no legal advice and does not cover the handbook | sources |
| [20](../evidence/human-ratings.md#20--tarifwerte-von-470000-am-original-1-und-6-dezember-2026) | 1 and 6 Dec | the tariff values of 4700.00 at the original, and reference pictures | 1 position, 2 pictures | 21.6 to 16.6 tax points; 2 of 2 pictures released | product |

### Who rated, and what that means

**One person who builds the system.** The author admitted the sources, released the questions and approved the sentences, and he judged the results. Where a judge model agrees with him, it agrees with one informed reader. The figures describe the cases that were read and carry over to no other question ([human ratings](../evidence/human-ratings.md), section "Grenzen, die für alle Einträge gelten").

**A second person, for the answers of entry 45 only.** The judges are measured against the author's ratings. A specialist with tariff experience rated the same 20 answers blind: 14 of 20 verdicts are the same, Cohen's kappa 0.45. Kappa is agreement beyond chance: 1 is full agreement, 0 is chance. By the reading fixed before the draw, the verdict on these answers clearly depends on the person. That is the main figure. Over all 40 ordinary answers that both rated it is 32 of 40 (0.64), and on the 20 answers of entry 44 alone 18 of 20 (0.82). The comparison does not say who is right or why the two differ, and it changes no earlier figure ([second rating, in German](../evidence/2026-12-26-second-rating/README.md#grenzen)).

**The same person twice.** In entry 43 the author judged 32 statements of entry 14 again without knowing which ones came back: 23 verdicts were the same and 9 were different, where the rule fixed beforehand asked for 28 the same. All nine went from "partly" to "supported". The second sheet also showed more than the first: the whole page of the commentary could be opened, and the three verdicts were explained. The figures cannot separate the two, so they allow no conclusion about the person. By that rule, differences between judge models that are smaller than this are not interpreted. The first verdicts stay, the 35 of 71 among them ([40 sentences, in German](../evidence/2026-12-26-forty-sentences/README.md#grenzen)).

What so few cases and so few raters allow was also a topic of the author's research of 23 December 2026: the page [Research on the open problems, "What such small numbers allow"](../method/research-on-open-problems.md#3-what-such-small-numbers-allow) says what was decided and what stays open.

## How the AI parts are tested

The tests of the code ask whether the code around a model keeps its rules: what a model is asked, what is accepted from it, what it may spend and what a reader sees when it fails. The offline tests call no model. They do not say how good an answer is. That is what the evaluations in the sections above measured. Every pull request has to pass the required checks before it lands.

### Mock, replay and live

Three words say where an answer of a model comes from. Tests use the first two.

| Word | What it means | Where |
|---|---|---|
| Mock | a stand-in with prepared answers takes the place of the model or of a whole service | the tests, and the console's own mock mode, which starts with a banner that says «Mock-Modus:» (mock mode) and plays, for the six prepared questions, answers recorded with the author's approvals in force; the browser tests use a second recording with approvals made for them |
| Replay | an answer that was recorded earlier is read again from a file, no model is called | the tests, and the stored runs, whose chip reads «gespeicherte Antwort (Wiedergabe)» (stored answer, replayed) |
| Live | a real model is asked during the run | the measured runs on the evidence pages, never the offline tests |

The API of the Change Analyst has no mock setting: it accepts only a local model or Claude. More on this is in [chapter 8, "Mock, replay and live"](08-crosscutting-concepts.md#mock-replay-and-live).

### No model on the path of a tariff value

Three small tests of the inherited base (commit 530f850), unchanged since, guard this rule: [`services/ingestion/tests/test_determinism_boundary.py`](../../services/ingestion/tests/test_determinism_boundary.py), [`services/serving/tests/test_serving_boundary.py`](../../services/serving/tests/test_serving_boundary.py) and [`services/intelligence/tests/test_determinism_boundary.py`](../../services/intelligence/tests/test_determinism_boundary.py). They fail as soon as the code they watch imports one of five named libraries that call language models (`anthropic`, `openai`, `cohere`, `langchain`, `llama_index`). [Chapter 2, "Constraints"](02-constraints-and-boundary.md#constraints) names them under the freeze line.

Both file names are frozen in every folder: no coding agent may edit such a file, and the hook [`.claude/hooks/guard_frozen.sh`](../../.claude/hooks/guard_frozen.sh) blocks an edit made with the edit tools. The limit of these tests is that they read imports in the files they name. They do not watch a running system.

The evidence answer of the product page has a test of its own kind. [`tools/commentary_rag/test_evidence_route.py`](../../tools/commentary_rag/test_evidence_route.py) replaces every way from the API to a model, a provider or a judge by one that fails the test, and then builds the answer and its simple search. If a model were needed, the test would fail.

### The offline tests of the Python code

The tests lie beside the code of the Change Analyst in [`tools/commentary_rag/`](../../tools/commentary_rag/) and [`tools/commentary_rag/z4/`](../../tools/commentary_rag/z4/), and in the folder `tests` of each service under `services/`. They need no key and reach no provider. The file [`tools/commentary_rag/conftest.py`](../../tools/commentary_rag/conftest.py) blocks network connections during each test, removes the keys of the judges and refuses any access to the folder with protected material. [`tools/commentary_rag/test_socket_guard.py`](../../tools/commentary_rag/test_socket_guard.py) checks that the block works.

**At the provider's HTTP boundary.** For the pilot and the agent loop the real client library of Anthropic runs in the test. Only the network behind it is replaced by prepared replies. So the test sees the request exactly as it would leave the machine, and the code has to cope with the replies a provider can send: a valid answer, one that was cut off, one that breaks the agreed format, an error, a timeout.

| What is tested | How | Test files |
|---|---|---|
| Retrieval: keywords, vectors and their fusion | small invented texts whose ranking was worked out by hand; the figures of a recorded run are computed again from its stored rankings | [`tools/commentary_rag/test_retrieval.py`](../../tools/commentary_rag/test_retrieval.py), [`tools/commentary_rag/test_evaluation.py`](../../tools/commentary_rag/test_evaluation.py) |
| Agent loop: at most two searches, time limit, spending limit | prepared replies at the HTTP boundary, a clock the test can set, temporary ledgers | [`tools/commentary_rag/test_evidence_agent.py`](../../tools/commentary_rag/test_evidence_agent.py), [`tools/commentary_rag/test_generation.py`](../../tools/commentary_rag/test_generation.py) |
| Product page: the evidence answer | expected cards written from the official texts; all 174 changed positions built from recorded inputs | [`tools/commentary_rag/test_evidence_answer.py`](../../tools/commentary_rag/test_evidence_answer.py), [`tools/commentary_rag/test_all_changed_positions.py`](../../tools/commentary_rag/test_all_changed_positions.py) |
| Product page: "Agent" and "Modell ordnet" | a prepared model returns false tariff sentences or a broken order; none of its words may reach the page, and an order may only move what is there | [`tools/commentary_rag/test_agent_route.py`](../../tools/commentary_rag/test_agent_route.py), [`tools/commentary_rag/test_agent_search.py`](../../tools/commentary_rag/test_agent_search.py), [`tools/commentary_rag/test_evidence_order.py`](../../tools/commentary_rag/test_evidence_order.py) |
| Comparison arm: the release gate | judges with fixed verdicts; recorded runs and labelled statements sent through the gate again (replay); the replay compares what a reader sees of each statement, not only whether it was released ([visible measure](../evidence/2026-12-18-visible-measure.md)) | [`tools/commentary_rag/test_answer_gate.py`](../../tools/commentary_rag/test_answer_gate.py), [`tools/commentary_rag/test_claim_verifier.py`](../../tools/commentary_rag/test_claim_verifier.py), [`tools/commentary_rag/test_second_check.py`](../../tools/commentary_rag/test_second_check.py), [`tools/commentary_rag/test_gate_replay.py`](../../tools/commentary_rag/test_gate_replay.py), [`tools/commentary_rag/test_second_check_replay.py`](../../tools/commentary_rag/test_second_check_replay.py) |
| Stored runs | the twelve runs of 20 December 2026 read from their files while every way to a model fails | [`tools/commentary_rag/test_stored_runs.py`](../../tools/commentary_rag/test_stored_runs.py) |
| Section reader of the import | a stand-in model and a generated PDF | [`tools/commentary_rag/test_section_reader.py`](../../tools/commentary_rag/test_section_reader.py) |
| Passage index | small generated PDFs, on SQLite, and on PostgreSQL only where a test server is named | [`tools/commentary_rag/test_passage_index.py`](../../tools/commentary_rag/test_passage_index.py) |
| LoRA experiment | the measures and the decision rule on invented sentences, and that the frozen files still have their recorded hashes | [`tools/commentary_rag/test_extractor_metrics.py`](../../tools/commentary_rag/test_extractor_metrics.py) |
| Evaluation with frozen questions and its judges | invented documents, questions and verdicts; nothing from the protected set | [`tools/commentary_rag/z4/test_z4_evaluation.py`](../../tools/commentary_rag/z4/test_z4_evaluation.py), [`tools/commentary_rag/z4/test_z4_books.py`](../../tools/commentary_rag/z4/test_z4_books.py), [`tools/commentary_rag/z4/test_z5_typed.py`](../../tools/commentary_rag/z4/test_z5_typed.py) |

### The tests of the console

- [`apps/tarifguard/tests/unit/`](../../apps/tarifguard/tests/unit/) tests single parts of the console, for example that the page accepts only the fixed texts of the evidence answer and shows an order by a model only if its content is the same as before.
- [`apps/tarifguard/e2e/`](../../apps/tarifguard/e2e/) holds tests that open the console in a browser and click through it. The services behind it are two stand-ins, [`apps/tarifguard/tests/mock-serving.mjs`](../../apps/tarifguard/tests/mock-serving.mjs) and [`apps/tarifguard/tests/mock-analyst.mjs`](../../apps/tarifguard/tests/mock-analyst.mjs), so no model, no key and no network is needed. The second one answers from the files in [`apps/tarifguard/tests/fixtures/`](../../apps/tarifguard/tests/fixtures/), which were recorded from runs of the real API or written by hand, and which say so.
- The main page has tests of its own there: invented runs played step by step, with and without a search, failed, refused or waiting. No sentence of a model, no line and no sign of a withheld statement may stand on the page before a run has ended. Another test finds every number of the view «Messung» again in its evidence.
- [`apps/tarifguard/e2e-live/`](../../apps/tarifguard/e2e-live/) holds tests for an installation that runs with the real API and the original documents. They are started by hand. The workflow [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) does not call them.

### What these tests do not show

- Whether a sentence of a model is true or complete, or whether the passage it cites supports it. A stand-in gives the answer the author of the test wrote.
- How a provider behaves on a given day, what a call really costs and how long it takes.
- How well the real embedding model finds a passage. The ranking tests use invented vectors.
- Whether a reader understands the page.

## Changes since the interim reports

The interim reports said what the project planned. The page [Changes since the interim reports](../method/changes-since-interim-reports.md) sets every commitment of the four reports that was changed, dropped or is still open beside what was delivered, with the reason, the effect on the conclusions and the evidence. Its state is 27 December 2026. Where no reason was written down at the time, the row says so.

The table names the deviations a reader of this chapter has already met. Each row can be found on that page by its commitment. The row ID stands in the source text of the page.

| Row | Planned | Delivered | Full row |
|---|---|---|---|
| Z-05 | a reranker, a second model that sorts the found passages again | built and optional, off by default. By the rule set for it the gain was too small: mean Recall@5 0.985 for the hybrid ranking, 0.982 with the reranker, on 76 questions | [table of commitments](../method/changes-since-interim-reports.md#commitments-and-what-was-delivered) |
| Z-10 | hypotheses with target values fixed before the final test | thresholds for the judges were registered, but no test of a difference between the variants A, B and C, so their order describes one run | [table of commitments](../method/changes-since-interim-reports.md#commitments-and-what-was-delivered) |
| Z-13 | 300 to 500 training records written by a teacher model | no teacher model: 132 labels derived by fixed rules from the comparison of the Excel lists; data set V2 keeps 129 of them | [table of commitments](../method/changes-since-interim-reports.md#commitments-and-what-was-delivered) |
| Z-14 | at least 20 percent of the labels checked by hand | done late, and then for all: a sample of 28 on 20 December 2026, the other 104 on 22 and 23 December | [table of commitments](../method/changes-since-interim-reports.md#commitments-and-what-was-delivered) |
| Z-15 | 50 held-out test records for the extractor | the test evaluation is written and frozen, but not run: no test result exists for the extractor | [table of commitments](../method/changes-since-interim-reports.md#commitments-and-what-was-delivered) |
| Z-18 | 30 held-out questions over at least 8 change families | 20 questions in 5 families, because the frozen split yields five test families that no recorded development run had read | [table of commitments](../method/changes-since-interim-reports.md#commitments-and-what-was-delivered) |
| Z-20 | variant C as the agent with a LoRA adapter | variant C ran with records of the regex arm, fixed text patterns in code, and not with a trained extractor | [table of commitments](../method/changes-since-interim-reports.md#commitments-and-what-was-delivered) |
| Z-22 | at least 20 answers rated blind by two people | one human reference, the author's, and four model judges measured against it. A second person came late, on 26 December 2026: 14 of 20 verdicts are the same, Cohen's kappa 0.45 | [table of commitments](../method/changes-since-interim-reports.md#commitments-and-what-was-delivered) |
| Z-32 | a model judge only after it was compared with human ratings | the source check of the comparison arm uses `luna`, which missed the threshold of Z4. On the local route the second check fails one of its rules and stays switched on by the author's decision | [table of commitments](../method/changes-since-interim-reports.md#commitments-and-what-was-delivered) |
| X-03 | three conditions before the agent becomes the default | two of the three were done on 21 December 2026, and the agent skipped no unnecessary search. Simple search stays the default | [table of commitments](../method/changes-since-interim-reports.md#commitments-and-what-was-delivered) |

On row Z-22: The judges are measured against the author's ratings. A specialist with tariff experience rated the same 20 answers blind: 14 of 20 verdicts are the same, Cohen's kappa 0.45. Kappa is agreement beyond what chance alone would give.

The same page also says what follows from the reuse of the 20 questions ([what the exposure and the reuse forbid](../method/changes-since-interim-reports.md#what-the-exposure-and-the-reuse-forbid)) and collects the results that went against the plan ([negative results](../method/changes-since-interim-reports.md#negative-results)).

## Sources

Every page this chapter links, and the outside sources it quotes. A figure is checked on the page named beside it in its section.

Decision records: [ADR-025](../adr/025-commentary-retrieval.md), [ADR-026](../adr/026-commentary-evidence-search.md), [ADR-027](../adr/027-coverage-decision.md), [ADR-028](../adr/028-phase4-books.md), [ADR-030](../adr/030-change-analyst-api.md), [ADR-031](../adr/031-passage-index.md), [ADR-032](../adr/032-intake-parser-routing.md), [ADR-033](../adr/033-local-models.md), [ADR-034](../adr/034-change-extractor.md), [ADR-035](../adr/035-edition-import-section-reading.md), [ADR-036](../adr/036-evaluation-data-and-judges.md).

Evidence pages, by date (titles as on the pages, German where the page is German):

- [BAG commentary retrieval: local measurement on eight dev cases](../evidence/2026-11-14-commentary-retrieval.md)
- [BAG commentary RAG: first generation run on eight dev cases](../evidence/2026-11-15-commentary-generation.md)
- [Evidence-seeking agent: first live run, development case D1](../evidence/2026-11-20-phase3-d1-agent-run.md)
- [Phase 3 comparison: fixed top 5, fixed top 10 and the evidence-seeking agent on E1 to E6](../evidence/2026-11-21-phase3-E-comparison.md)
- [Phase 4 feasibility: fine-tuning the multilingual-e5 embedder for the commentary retrieval](../evidence/2026-11-22-phase4-finetuning-feasibility.md)
- [Phase 4, variant 1: the coverage decision, frozen and built offline (2026-11-25)](../evidence/2026-11-25-phase4-coverage-decision-offline.md)
- [Phase 4, variant 1: amendment A1 and the books of a first repetition, offline (2026-11-26)](../evidence/2026-11-26-phase4-repetition-books-offline.md)
- [Z1 passage index: PostgreSQL/pgvector, incremental and revision-aware, measured on the dev cases](../evidence/2026-12-03-z1-passage-index.md)
- [Z3 change extractor: matched base-versus-LoRA comparison on the dev families (exploratory)](../evidence/2026-12-03-z3-change-extractor.md)
- [Z4 primary run: four judges against the human reference and against a control of planted errors](../evidence/2026-12-11-z4-primary-run.md)
- [Commentary RAG pilot: run narratives moved from the README](../evidence/2026-12-12-commentary-pilot-run-narratives.md)
- [Change Analyst, the demo question on Claude Opus 5.5: run times, the search decision and the check on 4700.00](../evidence/2026-12-13-demo-claude-runs.md)
- [Change Analyst, larger local models against Qwen3-4B: three development questions, natively under Ollama](../evidence/2026-12-13-local-model-comparison.md)
- [Change Analyst source check: calibration of three judges on the development set](../evidence/2026-12-14-claim-verifier-calibration.md)
- [Change Analyst, local model: the documented link stated in the facts, and a one-token count request](../evidence/2026-12-14-local-answer-input.md)
- [Change Analyst: passages that match the original](../evidence/2026-12-15-passages.md)
- [Change Analyst: the second judge on Erhan's two sheets](../evidence/2026-12-17-judge-v2-evaluation.md)
- [2026-12-18: the decision regression measures what a reader sees (review of `352d7ce`: F12, F13, F18)](../evidence/2026-12-18-visible-measure.md)
- [2026-12-20: Agent live, gemessener Modellweg und Reihenfolge des Modells (PR #224)](../evidence/2026-12-20-agent-live/README.md)
- [Publication dates from the BAG page: every indexed document dated, and the date filter measured](../evidence/2026-12-20-index-dates.md)
- [The handbook in the passage index: publication dates, date filters, and what the handbook changes on the dev cases](../evidence/2026-12-20-index-handbook.md)
- [Z3 hand check of the silver labels: the 28 sampled rows](../evidence/2026-12-20-z3-label-hand-check.md)
- [Was bringt die Nachsuche auf der Produktseite?](../evidence/2026-12-21-search-ways/README.md)
- [The search library: transformers 5.11.0 against 5.25.1](../evidence/2026-12-23-search-library.md)
- [Z3 data set V2: do adapters trained on Erhan's corrections extract better?](../evidence/2026-12-23-z3-dataset-v2.md)
- [24 December 2026 · An answer to every changed position](../evidence/2026-12-24-all-changed-positions.md)
- [The local route asks a larger model, and what its second check lets through](../evidence/2026-12-24-local-model-switch.md)
- [Section reader: does it find the reason of a change?](../evidence/2026-12-24-section-reader.md)
- [Section reader against Erhan's judgement: rule fixed before the answers](../evidence/2026-12-24-section-reader/rule.md)
- [Do the product's checks accept a false reason?](../evidence/2026-12-25-causal-judges.md)
- [25 December 2026 · Where the BAG's Excel file and its PDF of the July list do not say the same](../evidence/2026-12-25-list-notices.md)
- [25 December 2026 · Any position number typed into the search field gets a proven answer, and 14 answers have a reading note](../evidence/2026-12-25-position-lookup.md)
- [Findet eine andere Rangfolge die Belege häufiger?](../evidence/2026-12-25-search-questions/README.md)
- [25 December 2026 · Every sentence of a quoted section is shown, or decided](../evidence/2026-12-25-second-round-fixes.md)
- [25 December 2026 · Each answer says first what changed](../evidence/2026-12-25-short-answers.md)
- [40 Sätze, davon 32 zum zweiten Mal](../evidence/2026-12-26-forty-sentences/README.md)
- [Wie lange dauert es von Hand, wie lange mit TarifHub?](../evidence/2026-12-26-lookup-time.md)
- [Liest sich die Reihenfolge des Modells besser als die feste?](../evidence/2026-12-26-model-order/README.md)
- [Was geschieht in einem Lauf des Modells, und wie lange dauert er mit beiden Prüfungen?](../evidence/2026-12-26-model-traces/README.md)
- [Where does the cited section name the position that was asked about?](../evidence/2026-12-26-position-link.md)
- [Was Erhan an den Antworten des Produkts fand](../evidence/2026-12-26-product-answers/README.md)
- [Do the product's checks accept a sentence whose meaning is reversed?](../evidence/2026-12-26-reversed-meaning.md)
- [Zweite Beurteilung: eine Fachperson und der Autor im Vergleich](../evidence/2026-12-26-second-rating/README.md)
- [27. Dezember 2026 · Nach «Fragen» steht das Ergebnis im Fenster](../evidence/2026-12-27-plain-console.md)
- [Does an instruction inside a BAG passage steer the product's models?](../evidence/2026-12-27-planted-instructions.md)
- [28. Dezember 2026 · Eine Seite zeigt, wie das KI-System arbeitet](../evidence/2026-12-28-ai-engineering-console.md)
- [gpt-6.3-astra judges the answers of December again](../evidence/2026-12-28-judge-remeasure/README.md)
- [Reader, critic and a rewritten instruction: which sentences give the reason?](../evidence/2026-12-28-reason-review.md)
- [Search with a context line: does it find the right passage earlier?](../evidence/2026-12-29-context-search.md)
- [29 December 2026 · Known faults repaired before the documentation is finished](../evidence/2026-12-29-known-faults-repaired.md)
- [The judges against 100 more answers the author rated](../evidence/2026-12-29-judge-more-answers/README.md), with [the measurement of the check on the asked position](../evidence/2026-12-29-judge-more-answers/position/README.md)
- [Does the statement apply to the asked position? A third check, built and switched off](../evidence/2026-12-29-position-check/README.md)
- [A larger reader with a critic in the import: measured before it may read](../evidence/2026-12-29-reviewed-reader.md)
- [The reviewed reader with two added rules, tried once and still switched off](../evidence/2026-12-30-reader-history.md)
- [Each judged reason says what the author found](../evidence/2026-12-29-reason-marks.md)
- [29 December 2026 · The check of the text](../evidence/2026-12-29-text-and-amounts.md)
- [A logic check of the whole project, and results recounted afterwards](../evidence/2026-12-29-logic-check.md)
- [The six short answers of the main page, judged by the author](../evidence/2026-12-30-short-answers-judged.md)
- [The short answer on the main page says why](../evidence/2026-12-30-short-answer-reasons.md)
- [Starting from the position's own section: measured and not taken over](../evidence/2026-12-31-own-section-first.md)
- [Erhans Bewertungen, Prüfungen und Freigaben](../evidence/human-ratings.md), the inventory of every human rating

Method pages: [Changes since the interim reports](../method/changes-since-interim-reports.md), [Research on the open problems](../method/research-on-open-problems.md).

Files outside the documentation: [`notebooks/z6-change-analyst/TarifHub_ChangeAnalyst_Z6.ipynb`](../../notebooks/z6-change-analyst/TarifHub_ChangeAnalyst_Z6.ipynb) (tokens, time and cost), [`tools/commentary_rag/results/2026-12-08-z4-primary-v1.freeze.json`](../../tools/commentary_rag/results/2026-12-08-z4-primary-v1.freeze.json) (freeze record of the 20 questions), [`tools/commentary_rag/results/2026-12-23-z3-dataset-v2/report.json`](../../tools/commentary_rag/results/2026-12-23-z3-dataset-v2/report.json) (LoRA, data set V2), [`notebooks/ai-pipeline/TarifHub_AI_Pipeline.ipynb`](../../notebooks/ai-pipeline/TarifHub_AI_Pipeline.ipynb) (the pipeline in ten steps), [`tools/drawings/draw.py`](../../tools/drawings/draw.py) (draws the pictures of the AI steps and checks each figure in them against its evidence file).

Outside sources. Each stands for the one sentence it is quoted beside and for nothing else, and none is a measurement of this project:

- Sebastian Raschka, "Language Models for Text Classification: From Bag-of-Words to Jev", 29 September 2026, [magazine.sebastianraschka.com](https://magazine.sebastianraschka.com/p/classifier-history-and-jev), sections 5 and 5.1.
- Sebastian Raschka, "Understanding the 4 Main Approaches to LLM Evaluation (From Scratch)", 5 October 2025, [magazine.sebastianraschka.com](https://magazine.sebastianraschka.com/p/llm-evaluation-4-approaches), end of method 4.
- Sebastian Raschka, "Practical Tips for Finetuning LLMs Using LoRA (Low-Rank Adaptation)", 19 November 2023, [magazine.sebastianraschka.com](https://magazine.sebastianraschka.com/p/practical-tips-for-finetuning-llms), question 3.
- Bharani Subramaniam and Martin Fowler, "Emerging Patterns in Building GenAI Products", 25 February 2025, [martinfowler.com](https://martinfowler.com/articles/gen-ai-patterns/), a report of experience.
- Nir Diamant, [RAG_Techniques](https://github.com/NirDiamant/RAG_Techniques) on GitHub, notebook "End-to-End RAG Evaluation", file evaluation/end-2-end_rag_evaluation.ipynb at commit 2fd7bd0.

<!-- page-navigation-end:start -->

Previous: [9. Architecture decisions](09-architecture-decisions.md) · [Contents](../index.md) · Next: [11. Risks, limits and technical debt](11-risks-and-limits.md)

<!-- page-navigation-end:end -->
