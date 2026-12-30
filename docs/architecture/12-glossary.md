# Glossary

<!-- page-navigation-top:start -->

Previous: [11. Risks, limits and technical debt](11-risks-and-limits.md) · [Contents](../index.md) · Next: [Decision register](../adr/README.md)

<!-- page-navigation-top:end -->

This chapter explains the words the other chapters use, for a reader who has never seen a tariff. The first table holds the words of the project, the second the words of the tariff; a reader new to the subject starts with five rows of the second: Analysenliste, position, tax point, edition and commentary. A German word in «guillemets» is the text the console or its code shows.

## Words of the project

| Term | In the console (German) | Meaning | Read more |
|---|---|---|---|
| agent | «Agent» | A mode in which a language model decides whether to search the commentary again, and with which words, at most twice (on the comparison arm per attempt). There are two. The agent of the comparison arm, which also runs on the main page, starts with at most five passages chosen by code and also writes. The agent of the product page, the choice «Agent», starts with the ten passages of the simple search and only searches. The usual term is tool use after ReAct. | [Search loops and their limits](06-runtime-view.md#search-loops-and-their-limits), [ADR-026](../adr/026-commentary-evidence-search.md) |
| approval, approval sheet | «Freigabebogen» | An approval is the author's yes to one sentence at its place, as evidence for one position or for a group of positions. The approval sheet is the form on which he decided. The approvals file is the JSON the answer reads. | [What an approval binds](08-crosscutting-concepts.md#what-an-approval-binds), [ADR-037](../adr/037-evidence-answer.md) |
| attribution | | A check near the end of the release gate. Code withholds an explanation whose passages belong to another position than the one it is about. | [What each check stops](08-crosscutting-concepts.md#what-each-check-stops), [ADR-030](../adr/030-change-analyst-api.md) |
| BM25 | | A ranking by keywords. It keeps a position number such as 1368.00 as one term. | [Retrieval](04-solution-strategy.md#retrieval), [ADR-025](../adr/025-commentary-retrieval.md) |
| books | «Kostenbücher» | The cost ledgers, one file each, with a limit fixed in the file. A paid call of the agent is booked before it is sent, and one that does not fit the limit is refused. | [Books and spending protection](08-crosscutting-concepts.md#books-and-spending-protection), [ADR-026](../adr/026-commentary-evidence-search.md) |
| Change Analyst | «Change Analyst» | The product of the project work: a tool, an API and console pages that say what changed between two editions of the Analysenliste and what the BAG says about it. | [The user's task](01-introduction-and-goals.md#the-users-task) |
| change brief | | One overview of chosen positions in two editions: values before and after, the BAG's documents with page, the commentary sentences that name the position, and the open points. No generative model takes part. | [Change brief for two editions](06-runtime-view.md#change-brief-for-two-editions), [ADR-029](../adr/029-change-brief.md) |
| change extractor | | A model step that turns one commentary sentence into records of a change (position, kind, date, values). It is an experiment outside the value path. | [Experiment outside the answer path](05-building-block-view.md#experiment-outside-the-answer-path), [ADR-034](../adr/034-change-extractor.md) |
| Cohen's kappa | | A measure of how far two raters agree beyond what chance alone would give. For a judge of Z4 a kappa of at least 0.6 against the human reference is the threshold, used as a reporting flag and not as a validation. | [Evaluation design](04-solution-strategy.md#evaluation-design), [ADR-036](../adr/036-evaluation-data-and-judges.md) |
| comparison arm | «Modell schreibt (Vergleichsweg)» | The answer path in which a model writes the answer and the release gate shows only confirmed statements. Until 20 December 2026 it was the path of the product. Two pages show it today: the comparison page, and the main page for its six prepared questions. | [A question on the comparison arm](06-runtime-view.md#a-question-on-the-comparison-arm), [ADR-037](../adr/037-evidence-answer.md) |
| comparison page | «Modell schreibt (Vergleichsweg)» | The page `/change-analyst/vergleichsarm`, on which the comparison arm runs for any position of an imported comparison. | [Comparison arm](05-building-block-view.md#comparison-arm) |
| condition D | | An extension of the agent that had to list what its passages cover before it searched or answered. It was explored in one live run and closed; the product does not use it. | [ADR-027](../adr/027-coverage-decision.md) |
| confirmed, withheld | «bestätigt», «Nicht übernommen» | On the comparison arm: a statement the release gate shows is confirmed, by the judges or by code. Every other statement is withheld; the page gives its number and a reason, never its wording. The main page says «bestanden» for a confirmed one. Confirmed is not a proof. | [What each check stops](08-crosscutting-concepts.md#what-each-check-stops) |
| control with planted errors | | 20 answers the author wrote with one planted error each, to measure how often a judge accepts a wrong answer. It ran on 11 December 2026 on the questions of the test set. | [ADR-036](../adr/036-evaluation-data-and-judges.md), [Changes since the interim reports](../method/changes-since-interim-reports.md) |
| development data | | Questions, cases and sentences used while building. A result on them is no result of a test. | [Development, frozen and protected data](08-crosscutting-concepts.md#development-frozen-and-protected-data) |
| draft | «Entwurf» | The statements a model wrote for a question, each with the passages it names. The main page shows only those the release gate let through, on a surface labelled «KI-Text, kein Abrechnungswert», and never calls them an answer. The usual term of the step is generation. | [A question on the main page](06-runtime-view.md#a-question-on-the-main-page), [ADR-037](../adr/037-evidence-answer.md) |
| edition comparison | | Code that lists the positions added, removed or changed between two editions, from frozen records and the workbooks. | [Edition comparison and import](05-building-block-view.md#edition-comparison-and-import), [ADR-023](../adr/023-al-edition-comparison.md) |
| edition filter | | The rule that a search ranks only passages of the editions selected for the question. | [Retrieval](04-solution-strategy.md#retrieval), [ADR-025](../adr/025-commentary-retrieval.md) |
| evidence answer | «Belegantwort» | What the product page shows, and the main page as an excerpt. Code builds it from the tax points of both frozen records, the official texts before and after, and commentary sentences the author approved. No model writes, checks or releases anything in it. | [A question on the product page](06-runtime-view.md#a-question-on-the-product-page), [ADR-037](../adr/037-evidence-answer.md) |
| fail closed | | Refuse instead of guessing: where a check cannot run or a file does not match, nothing is shown as confirmed. | [Fail closed](08-crosscutting-concepts.md#fail-closed) |
| false acceptance | | The share of answers the reference rejected that a judge did not reject. | [ADR-036](../adr/036-evaluation-data-and-judges.md) |
| family, test family | | A family groups commentary sections that name a common position, so that one year of a family cannot land in the test and another in development. The test families were set aside before the first test run. | [Development, frozen and protected data](08-crosscutting-concepts.md#development-frozen-and-protected-data), [ADR-036](../adr/036-evaluation-data-and-judges.md) |
| fixed notice | | A sentence with fixed wording that stands where evidence or an approval is missing, for example «Kein freigegebener Grund vorhanden». | [Evidence model](08-crosscutting-concepts.md#evidence-model) |
| fixed order | «Feste Reihenfolge» | The order of the sentences as code sets it. It is the default of the product page. | [A question on the product page](06-runtime-view.md#a-question-on-the-product-page) |
| freeze line | | The list of paths that no change may touch: the versioning and audit code of the import, applied database migrations and two boundary tests. The list stands in [`AGENTS.md`](../../AGENTS.md). | [Constraints](02-constraints-and-boundary.md#constraints) |
| frozen | | Fixed by SHA-256 before a run, so that a later change is noticed. Said of the split into families, a question set or a rule. | [Development, frozen and protected data](08-crosscutting-concepts.md#development-frozen-and-protected-data) |
| frozen record | | A versioned record of one position with its `record_hash` in the tariff store, which is part of the inherited base. It is never rewritten. | [Evidence model](08-crosscutting-concepts.md#evidence-model), [ADR-021](../adr/021-al-manifest-import.md) |
| fused ranking (RRF) | | Two rankings joined by the rank of each passage: reciprocal rank fusion. | [Retrieval](04-solution-strategy.md#retrieval), [ADR-025](../adr/025-commentary-retrieval.md) |
| H2 | | The hypothesis of goal Z3: does a LoRA adapter improve the extraction of changes over the same base model? It is not decidable on the material so far. | [LoRA beside the product](04-solution-strategy.md#lora-beside-the-product), [ADR-034](../adr/034-change-extractor.md) |
| holdout lock | «Fassung gesperrt» | Code that keeps test material out of the product. An edition that holds a test family, or that takes effect from 1 January 2027 on, is refused before one of its documents is opened. | [Development, frozen and protected data](08-crosscutting-concepts.md#development-frozen-and-protected-data), [ADR-030](../adr/030-change-analyst-api.md) |
| human reference (E1) | | The author's ratings of 20 answers of Z4, one per question. The judges are measured against them. (Another E1 is a question of the comparison in ADR-026.) | [Evaluation design](04-solution-strategy.md#evaluation-design), [ADR-036](../adr/036-evaluation-data-and-judges.md) |
| hybrid search | | The search by keywords (BM25) and by meaning (multilingual-e5) together, joined by the fused ranking. | [Retrieval](04-solution-strategy.md#retrieval), [ADR-025](../adr/025-commentary-retrieval.md) |
| inherited base | | What the project work is built on (commit 530f850). [Chapter 2](02-constraints-and-boundary.md) says what was taken over and where the boundary lies. | [Inherited base](02-constraints-and-boundary.md#inherited-base) |
| interim report | | One of four reports, ZB1 to ZB4, that planned and reported the project. They are not in the repository; a page compares them with what was delivered. | [Changes since the interim reports](../method/changes-since-interim-reports.md) |
| invariant | | The one rule above all: no AI computes or mutates a billing value at serve time. | [No model on the value path](08-crosscutting-concepts.md#no-model-on-the-value-path) |
| judges | «Prüfmodelle» | Models that check or score what another model wrote. Four scored the protected run of Z4: two typed judges, luna (`openai/gpt-6-luna`) and jev (`typesafe/jev-1.14.0`), give probabilities for small questions; two reasoning judges, astra (`openai/gpt-6.2-astra`) and carbon (`gemini/gemini-4-carbon`), read a whole answer. The checks of the comparison arm use luna and another version of astra (`openai/gpt-6.3-astra`, set in [`tools/commentary_rag/claim_verifier.json`](../../tools/commentary_rag/claim_verifier.json)). On 28 December 2026 that version judged the same 20 whole answers as astra on 11 December: kappa 0.83, 0.69 and 0.69 against the author in three passes. Neither version called one of five further answers wrong that the author had rated `nein`. On 29 December 2026 the same version, on 100 new answers and a reserve of 60, clearly missed both thresholds: kappa 0.26, 0.39 and 0.33 against the author, and 14, 12 and 12 of 20 answers rated `nein` accepted ([record](../evidence/2026-12-29-judge-more-answers/README.md)). This says nothing about its work in the checks, where it reads one statement at a time. | [Evaluation design](04-solution-strategy.md#evaluation-design), [ADR-036](../adr/036-evaluation-data-and-judges.md) |
| link | «Zuordnung und Suche» | How a commentary sentence is tied to a position. There are eight kinds, a to h (table below). The code calls a link a bridge. | [Evidence model](08-crosscutting-concepts.md#evidence-model) |
| list notice, position look-up | | Two things that code builds beside an evidence answer and never in it. A list notice shows where the workbook and the list PDF of the later edition word a position differently. The position look-up says what the official files prove of any position number. | [A question on the product page](06-runtime-view.md#a-question-on-the-product-page), [ADR-030](../adr/030-change-analyst-api.md) |
| live | «LIVE» | The label of an answer or run that was produced by this very request. | [Mock, replay and live](08-crosscutting-concepts.md#mock-replay-and-live) |
| loopback | | The address 127.0.0.1, which only the same computer can reach. | [Keys and loopback](08-crosscutting-concepts.md#keys-and-loopback) |
| LoRA | | A way of fine-tuning: an adapter is trained for an existing base model. Used in the experiment of goal Z3 only. | [LoRA beside the product](04-solution-strategy.md#lora-beside-the-product), [ADR-034](../adr/034-change-extractor.md) |
| main page | «Change Analyst» | The page `/change-analyst`, which shows the steps of the AI system in three views («Vorbereitung», «Frage», «Messung») and an excerpt of the evidence answer. It has stood there since 28 December 2026; before, the product page did. | [A question on the main page](06-runtime-view.md#a-question-on-the-main-page), [Main page](05-building-block-view.md#main-page) |
| manifest | | A JSON file that dates the editions and pins each original by path, SHA-256 and BAG address, for example [`data/manifests/bag-al.json`](../../data/manifests/bag-al.json). | [Stores and manifests](05-building-block-view.md#stores-and-manifests), [ADR-021](../adr/021-al-manifest-import.md) |
| mock | «Mock-Modus:», «MOCK» | The console with stored test data. No model, no key and no Change Analyst API runs. | [Mock, replay and live](08-crosscutting-concepts.md#mock-replay-and-live) |
| model order | «Modell ordnet» | A model may reorder commentary sentences that stand under the same role of one position, or of the part on both positions. Code binds a sentence that points back to the one before it, so what moves is a piece of one or more sentences. It changes no text and drops nothing. | [A question on the product page](06-runtime-view.md#a-question-on-the-product-page), [ADR-037](../adr/037-evidence-answer.md) |
| multilingual-e5 | | The embedding model `intfloat/multilingual-e5-large`. It turns a text into numbers, so that passages can be ranked by meaning. | [Retrieval](04-solution-strategy.md#retrieval), [ADR-025](../adr/025-commentary-retrieval.md), [2026-11-14](../evidence/2026-11-14-commentary-retrieval.md) |
| notebook of the pipeline | | A Jupyter notebook that follows one question from the PDF to the answer in ten steps, on the project's own code and with the stored outputs of a real run. | [README of the notebook](../../notebooks/ai-pipeline/README.md), [The steps at a glance](06-runtime-view.md#the-steps-at-a-glance) |
| number guard | | A check of the release gate: every number, date and position number in a statement the judges confirm must be printed in the text of a passage it cites. One number needs no print: the section number in the one form "Abschnitt 2.4", and only where the statement begins with one of three fixed sentences, followed only by words from a fixed list; code compares it with the sections of the cited passages. | [What each check stops](08-crosscutting-concepts.md#what-each-check-stops), [ADR-030](../adr/030-change-analyst-api.md) |
| Ollama | | The program that serves the local models on the same machine. | [Three routes](07-deployment-view.md#three-routes), [ADR-033](../adr/033-local-models.md) |
| original | «Original öffnen (lokal, hash-geprüft)» | A file of the BAG that a manifest pins. It is opened only after its SHA-256 matched. | [First start and BAG originals](07-deployment-view.md#first-start-and-bag-originals) |
| passage | | A piece of the commentary that a search can find: the text of one section on one page, at most 256 tokens. One exception: in the index of the product a footnote is a passage of its own and can be longer. The usual name is chunk. | [Retrieval](04-solution-strategy.md#retrieval), [2026-11-14](../evidence/2026-11-14-commentary-retrieval.md) |
| passage index | | The store of passages that a search reads. There are two: the product index holds the commentaries of the editions the product compares, the development index of goal Z1 holds the 16 commentaries from 2021 to July 2026, without the locked test sections, and the handbook. | [Stores and manifests](05-building-block-view.md#stores-and-manifests), [ADR-031](../adr/031-passage-index.md) |
| prepared questions | | The six questions the main page offers and that stand first on the product page: the positions 4700.00, 1368.00, 1012.00 and 1745.00 and the pairs 4700.00 with 1368.00 and 1012.00 with 1745.00. | [A question on the product page](06-runtime-view.md#a-question-on-the-product-page), [ADR-037](../adr/037-evidence-answer.md) |
| problem (RFC 7807) | | The form of every refusal of the API: a status, a fixed title and a reason. | [Interfaces](03-context-and-scope.md#interfaces), [ADR-030](../adr/030-change-analyst-api.md) |
| product page | «Alle 174 Änderungen» | The page `/change-analyst/alle-aenderungen`, which shows the whole evidence answer. Until 28 December 2026 it stood at `/change-analyst`; what was measured or judged "on the product page" before was measured there. The note of that day in ADR-037 calls the page at `/change-analyst` by the old name. | [Product page](05-building-block-view.md#product-page) |
| progress message | | What the server says about a run that is going on: its steps, search words, passages and counts, never a statement or a verdict. | [A question on the main page](06-runtime-view.md#a-question-on-the-main-page), [ADR-030](../adr/030-change-analyst-api.md) |
| project work | | Everything built after the inherited base, from commit 530f850 on. | [How to check the boundary](02-constraints-and-boundary.md#how-to-check-the-boundary) |
| protected run | | The run of Z4 on the test families, on 9 and 10 December 2026. Its question file stays local; its freeze record and its figures are published. | [Evaluation run](06-runtime-view.md#evaluation-run), [ADR-036](../adr/036-evaluation-data-and-judges.md) |
| reading note | | A short text beside the answers of 14 positions and of one pair, never in them. It says what a quoted sentence of the BAG refers to where the answer does not show it. | [Product page](05-building-block-view.md#product-page), [ADR-030](../adr/030-change-analyst-api.md) |
| Recall@5, Recall@10, MRR@5 | | Measures of a search on questions with known evidence. Recall@5 is the share of a case's expected text places that the first five results cover, Recall@10 the first ten. MRR@5 is 1 divided by the rank of the first expected passage, and 0 when none is among the first five. | [Retrieval](04-solution-strategy.md#retrieval), [2026-12-23](../evidence/2026-12-23-search-library.md) |
| release gate | | The one function through which an answer of the comparison arm leaves the API (`answer_gate.gate`). Its checks, in their order: confirmation by code, the code checks, the source check, the checked place, the number guard, the second check, the attribution, and the checks of the text and its amounts. The last two skip statements confirmed against the brief and can withhold a correct statement that gives an amount in an unfamiliar form. A third check is built and switched off. | [What each check stops](08-crosscutting-concepts.md#what-each-check-stops), [ADR-030](../adr/030-change-analyst-api.md) |
| replay | «GESPEICHERT», «Wiedergabe» | An answer or run read from a stored file and labelled so. Nothing is produced anew. | [Mock, replay and live](08-crosscutting-concepts.md#mock-replay-and-live) |
| reranker | | A second model that sorts the first hits again. It was measured and is not in use. | [Retrieval](04-solution-strategy.md#retrieval), [ADR-031](../adr/031-passage-index.md) |
| revision | | A numbered state. Of an evidence answer: revision 1 is the answer, revision 2 adds the ranks of the search, revision 3 the order of a model; the content stays the same. Of the passage index: a snapshot, so that a citation names a revision and a passage. | [A question on the product page](06-runtime-view.md#a-question-on-the-product-page), [ADR-031](../adr/031-passage-index.md) |
| role | headings: table below | What an approved sentence is for a change: its reason, a description, its entry into force and so on. | [Evidence model](08-crosscutting-concepts.md#evidence-model), [ADR-037](../adr/037-evidence-answer.md) |
| route A, route B, route C | | The three ways to start. Route A asks a local model through Ollama, route B asks Claude through the API, route C is the console's mock. | [Three routes](07-deployment-view.md#three-routes) |
| run record | | One JSON file per change brief and per answer of the comparison arm, for a run of the main page too. For such an answer it also keeps what the reader does not see: the raw answer and every verdict. An evidence answer of the product page writes none. | [API and console](05-building-block-view.md#api-and-console), [ADR-030](../adr/030-change-analyst-api.md) |
| search decision | «Suchentscheid des Agenten» | What the page shows of the agent on the product page: whether and with which result a model searched again, as identifiers, counters and fixed texts. | [A question on the product page](06-runtime-view.md#a-question-on-the-product-page) |
| search questions | | The 76 questions of 25 December 2026 with which three rankings were compared. They come from open editions and are not the 20 frozen questions of Z4. | [Retrieval](04-solution-strategy.md#retrieval), [2026-12-25, in German](../evidence/2026-12-25-search-questions/README.md) |
| second check | | One more model, asked after the judges of the source check, about each statement the gate would show on their word (variant V1b). It can only withhold. | [What each check stops](08-crosscutting-concepts.md#what-each-check-stops), [ADR-030](../adr/030-change-analyst-api.md) |
| second rating | | The ratings of 26 December 2026 by a specialist with tariff experience, blind, of the same 20 answers as the human reference and of further answers. | [Second rating](../evidence/2026-12-26-second-rating/README.md), [ADR-036](../adr/036-evaluation-data-and-judges.md) |
| section reader | «Grund laut Modell» | The local model step of the import that links commentary sentences to changes. It answers with sentence numbers only. Its links are displayed on the comparison page, not in the answers of the product page; they also stand first among the passages a model gets on the comparison arm. | [Edition import from the browser](06-runtime-view.md#edition-import-from-the-browser), [ADR-035](../adr/035-edition-import-section-reading.md) |
| SHA-256 | | A fingerprint of a file's bytes. Two files with the same SHA-256 are taken as the same file; one changed byte gives another value. | [BAG sources](03-context-and-scope.md#bag-sources), [ADR-021](../adr/021-al-manifest-import.md) |
| simple search | «Einfache Suche» | One hybrid search that ranks ten passages, with no further search. No model runs. It is the default of the product page and decides nothing that is shown. | [A question on the product page](06-runtime-view.md#a-question-on-the-product-page), [ADR-037](../adr/037-evidence-answer.md) |
| source check | | The part of the release gate in which judges read a statement beside the passages it cites. A statement is confirmed this way only when every judge finds it supported. | [What each check stops](08-crosscutting-concepts.md#what-each-check-stops), [2026-12-14](../evidence/2026-12-14-claim-verifier-calibration.md) |
| state of the approval sheet | «Stand des Freigabebogens» | A block of the product page that says whether every sentence on the sheet for this question has a decision. It does not say that the answer is complete. | [A question on the product page](06-runtime-view.md#a-question-on-the-product-page) |
| statement | «Aussage» | What a model asserts on the comparison arm, on the comparison page or on the main page, with the passages it cites. An answer holds several statements, and each is checked on its own. | [A question on the comparison arm](06-runtime-view.md#a-question-on-the-comparison-arm) |
| statement form | «Auf einen Blick» | A short statement in a fixed form at the top of the evidence answer. Code fills it from the cards of the same answer. The list of forms is closed. | [Evidence model](08-crosscutting-concepts.md#evidence-model), [2026-12-25](../evidence/2026-12-25-short-answers.md) |
| stored run | «GESPEICHERT» | One of the twelve live runs of 20 December 2026, read again from committed files without a model. The main page opens one of them, V02. | [Mock, replay and live](08-crosscutting-concepts.md#mock-replay-and-live), [2026-12-20](../evidence/2026-12-20-agent-live/README.md) |
| third check | | A check that is told the position asked about, which the two judges are not. It is built, frozen and switched off on both routes, because its measurement on new statements had too few cases to decide. | [The check on the asked position](../evidence/2026-12-29-position-check/README.md), [its measurement](../evidence/2026-12-29-judge-more-answers/position/README.md), [Residual risks for a user](11-risks-and-limits.md#residual-risks-for-a-user) |
| trace | | The record of the steps of one run as spans (OpenTelemetry). It is written only when an address for it is set. | [Tracing](08-crosscutting-concepts.md#tracing), [ADR-030](../adr/030-change-analyst-api.md) |
| UC1 | | Use case 1: one change brief for selected positions and two editions. | [Project goals and use cases](01-introduction-and-goals.md#project-goals-and-use-cases), [ADR-029](../adr/029-change-brief.md) |
| UC2 | | Use case 2: seeking missing evidence. An agent recognises a gap, searches at most twice more and returns a completed answer or a named gap. | [Project goals and use cases](01-introduction-and-goals.md#project-goals-and-use-cases), [ADR-026](../adr/026-commentary-evidence-search.md) |
| UC3 | | Use case 3: checking the reference date and the source role. It was delivered as rules in code, not as a function of its own, and was not measured as a use case of its own. | [Project goals and use cases](01-introduction-and-goals.md#project-goals-and-use-cases), [Changes since the interim reports](../method/changes-since-interim-reports.md) |
| variant A, variant B, variant C | | The three ways of answering that Z4 compares: A fixed retrieval, B the bounded agent, C the agent with extractor records. In the protected run these records came from fixed text patterns, not from a trained model. | [Evaluation design](04-solution-strategy.md#evaluation-design), [ADR-036](../adr/036-evaluation-data-and-judges.md) |
| Z1 | | The goal of the passage index and the intake of BAG files. | [ADR-031](../adr/031-passage-index.md), [ADR-032](../adr/032-intake-parser-routing.md) |
| Z2 | | The repository does not word this goal. It records under it one comparison: the fresh ranking alone, with the follow-up search. | [ADR-030](../adr/030-change-analyst-api.md) |
| Z3 | | The goal of the change extractor, a base model against the same model with LoRA. | [ADR-034](../adr/034-change-extractor.md) |
| Z4 | | The evaluation of answers: three variants on frozen questions. | [ADR-036](../adr/036-evaluation-data-and-judges.md) |
| Z5 | | The rating of these answers: model judges measured against human ratings. | [ADR-036](../adr/036-evaluation-data-and-judges.md), [Changes since the interim reports](../method/changes-since-interim-reports.md) |
| Z6 | | Tokens, latency and cost per model and variant, an error catalogue by cause, and an executed notebook. | [Changes since the interim reports](../method/changes-since-interim-reports.md) |
| Z7 | | A journey in the browser: select two editions and some positions, read one brief, and open the right page of the right original from it. | [ADR-030](../adr/030-change-analyst-api.md) |

### The words of the main page

Each step of the main page carries its German name and the term that is usual for it.

| On the page | Its term there | What it is | Read more |
|---|---|---|---|
| view «Vorbereitung» | Chunking, Embedding, Index | how a PDF becomes searchable, once per edition | [steps 1 to 4](06-runtime-view.md#the-steps-at-a-glance) |
| «Dokument» | Parsing | the text of each page, read from the checked PDF | [BAG sources](03-context-and-scope.md#bag-sources) |
| «Stellen» | Chunking | the passages | [Retrieval](04-solution-strategy.md#retrieval) |
| «Vektoren» | Embedding | the numbers a search model makes of each passage | [Retrieval](04-solution-strategy.md#retrieval) |
| «Index» | Vektorindex und BM25 | where passages and vectors lie, searched by word and by meaning | [Stores and manifests](05-building-block-view.md#stores-and-manifests) |
| view «Frage» | Retrieval, Agent, Generation, Prüfung | one prepared question on its way through five steps | [A question on the main page](06-runtime-view.md#a-question-on-the-main-page) |
| «Suche» | Retrieval | code picks the first passages, at most five | [the five steps](06-runtime-view.md#the-five-steps) |
| «Agent» | Tool Use nach ReAct | a language model decides whether to search further | [Agent](04-solution-strategy.md#agent) |
| «Entwurf» | Generation | the statements the model writes, with the passages it names | [the five steps](06-runtime-view.md#the-five-steps) |
| «Prüfung» | LLM-as-a-Judge | code and judge models check each statement | [What each check stops](08-crosscutting-concepts.md#what-each-check-stops) |
| «Antwort» | Ohne Sprachmodell | an excerpt of the evidence answer, built by code | [Answer of the product page](04-solution-strategy.md#answer-of-the-product-page) |
| view «Messung» | Evaluation je Schritt, Finetuning | what each step was measured to do, from committed results | [Results at a glance](10-quality-and-evaluation.md#results-at-a-glance) |
| «Finetuning» | LoRA-Experiment | the experiment beside the product; «1. Paar» to «3. Paar» are its three pairs of adapters | [LoRA experiment](10-quality-and-evaluation.md#lora-experiment) |

### The eight kinds of link

A link says why a sentence belongs to a position. Code proves it again from the sources for every answer; if it no longer holds, the sentence is not shown. The table words the kinds as the page of 24 December 2026 does; in the code d also accepts the position's name, and e also the name or the position's own correction. The kinds f, g and h are rules for the commentary of 1 July 2026, not a general way ([24 December 2026](../evidence/2026-12-24-all-changed-positions.md)).

| Kind | What a reader can check |
|---|---|
| a | The number of the position stands in the sentence. |
| b | The title of the section names the number. |
| c | The name of the position stands in the sentence. |
| d | The sentence beside it names the number. |
| e | Another sentence or a table of the section names it, and the title names no position. |
| f | A footnote in the section's title lists the number. |
| g | The sentence names the correction that is the position's change. |
| h | Another sentence names it, and the title names another position. |

### The roles of a sentence

The headings are those of `ROLE_HEADINGS` in [`tools/commentary_rag/evidence_answer.py`](../../tools/commentary_rag/evidence_answer.py).

| Role in the code | Heading on the product page | Meaning |
|---|---|---|
| `grund` | «Grund der Änderung» | the reason of the change |
| `beschreibung` | «So beschreibt der Kommentar die Änderung» | a sentence that only describes the change |
| `redaktionell` | «Redaktioneller Hinweis des Kommentars» | an editorial note of the commentary |
| `inkrafttreten` | «Inkrafttreten» | the entry into force |
| `folge` | «Folge und weiteres Vorgehen laut Kommentar» | what follows, according to the commentary |
| `zusammenhang` | «Zusammenhang der beiden Positionen» | how the two positions of a pair belong together |
| `vorgeschichte` | «Vorgeschichte laut Kommentar, kein aktueller Entscheid» | the earlier history, not a decision of this edition |

## Words of the tariff

| Term | German | Meaning | Where the repository says it |
|---|---|---|---|
| tax point | Taxpunkt, TP | The unit in which the Analysenliste gives the tariff of a position. One tax point is 1 franc for every position: "Für alle Analysenpositionen gilt ein Taxpunktwert von 1 Franken." (section 3, p. 5, in the editions of 1 January 2026 and of 1 July 2026). | Both list PDFs are pinned in [`data/manifests/bag-al.json`](../../data/manifests/bag-al.json); the product page says «Ein Taxpunkt (TP) ist ein Franken.» |
| amendment | Änderungsdokument | The BAG's document of the changes of one edition. It prints the old tax points struck through beside the new ones. | [ADR-029](../adr/029-change-brief.md), [ADR-032](../adr/032-intake-parser-routing.md) |
| Analysenliste (the list) | Analysenliste, AL | The official Swiss list of laboratory analyses, Annex 3 of the ordinance KLV (Krankenpflege-Leistungsverordnung). The console says of it: «Die Analysenliste sagt, welche Laboranalysen die Grundversicherung bezahlt und wie viel ein Labor dafür höchstens verrechnen darf.» | [2026-12-03, "Usage rights of the BAG texts"](../evidence/2026-12-03-z3-change-extractor.md#usage-rights-of-the-bag-texts) |
| Auftragstaxe | «Auftragstaxe» | The name of position 4700.00. It changed from 21.6 to 16.6 tax points between the editions of 1 January and 1 July 2026. The product page explains it in one sentence of the project's own: the amount a laboratory bills once per order and day, in addition to the analyses. | [2026-11-30](../evidence/2026-11-30-change-brief.md) |
| BAG | Bundesamt für Gesundheit | The Federal Office of Public Health. It publishes the list, its amendments, the commentaries and the handbook. | [BAG sources](03-context-and-scope.md#bag-sources) |
| «Bemerkungen» | «Bemerkungen» | The column of remarks in the workbook. | [ADR-024](../adr/024-al-workbook-text.md), [ADR-023](../adr/023-al-edition-comparison.md) |
| commentary | Kommentar | The BAG's published explanation of the changes of one edition. Its title names the dates of decision, publication and effect. It is an explanation and never the source of a tariff value. | [ADR-029](../adr/029-change-brief.md), [ADR-030](../adr/030-change-analyst-api.md) |
| edition | Fassung | A dated version of the list, named by the date from which it applies, for example the edition of 1 July 2026. | [ADR-021](../adr/021-al-manifest-import.md) |
| entry into force | Inkrafttreten | The date from which a change applies. For one position only the commentary states it. The date of an edition is its reference date («Stichtag der Fassung») and does not say it for a single position. | [Change Analyst: commands](../agents/change-analyst.md), section "What bestätigt means, and the release gate" |
| handbook | Handbuch zur Analysenliste | The BAG's handbook on the list, version 2.0. It belongs to no edition. The product does not read it. | [2026-12-20](../evidence/2026-12-20-index-handbook.md), [ADR-021](../adr/021-al-manifest-import.md) |
| «Kumulierbarkeit» | «Kumulierbarkeit» | The column on cumulability in the workbook. | [ADR-024](../adr/024-al-workbook-text.md), [ADR-023](../adr/023-al-edition-comparison.md) |
| «Limitationen» | «Limitationen» | The column of limitations in the workbook. Its text can change while the tax points stay the same, as at 6107.35. | [ADR-024](../adr/024-al-workbook-text.md), [ADR-030](../adr/030-change-analyst-api.md) |
| list PDF | «Analysenliste (PDF)» | The list of one edition as a PDF. Workbook and list PDF of July 2026 have equal tax points at all 1280 positions, but their wording differs at 76. | [2026-12-25](../evidence/2026-12-25-list-notices.md) |
| position | Position | One entry of the list. The BAG writes its number as NNNN.NN, for example 4700.00; the workbook stores `4700`. | [ADR-029](../adr/029-change-brief.md), [ADR-021](../adr/021-al-manifest-import.md) |
| section, footnote | Abschnitt, Fussnote | The commentary is divided into numbered sections, for example 2.5. A footnote can carry evidence of its own: footnote 1 on page 4 of the July 2026 commentary lists 132 positions. | [2026-12-24](../evidence/2026-12-24-all-changed-positions.md) |
| workbook | «Analysenliste (Arbeitsmappe)» | The list of one edition as an Excel file. The tariff values are read from it. | [ADR-021](../adr/021-al-manifest-import.md), [ADR-024](../adr/024-al-workbook-text.md) |

## Sources

- Decision records: [ADR-021](../adr/021-al-manifest-import.md), [ADR-023](../adr/023-al-edition-comparison.md), [ADR-024](../adr/024-al-workbook-text.md), [ADR-025](../adr/025-commentary-retrieval.md), [ADR-026](../adr/026-commentary-evidence-search.md), [ADR-027](../adr/027-coverage-decision.md), [ADR-029](../adr/029-change-brief.md), [ADR-030](../adr/030-change-analyst-api.md), [ADR-031](../adr/031-passage-index.md), [ADR-032](../adr/032-intake-parser-routing.md), [ADR-034](../adr/034-change-extractor.md), [ADR-035](../adr/035-edition-import-section-reading.md), [ADR-036](../adr/036-evaluation-data-and-judges.md), [ADR-037](../adr/037-evidence-answer.md)
- [Start, routes, release gate and evidence answer of the Change Analyst](../agents/change-analyst.md)
- [Changes since the interim reports](../method/changes-since-interim-reports.md), for the goals Z4 to Z6
- [Retrieval over the commentary, 14 November 2026](../evidence/2026-11-14-commentary-retrieval.md)
- [The change brief, 30 November 2026](../evidence/2026-11-30-change-brief.md)
- [The passage index, 3 December 2026](../evidence/2026-12-03-z1-passage-index.md)
- [The change extractor and the usage rights of the BAG texts, 3 December 2026](../evidence/2026-12-03-z3-change-extractor.md)
- [The protected run of Z4, 11 December 2026](../evidence/2026-12-11-z4-primary-run.md)
- [The source check, 14 December 2026](../evidence/2026-12-14-claim-verifier-calibration.md)
- [The twelve live runs, 20 December 2026](../evidence/2026-12-20-agent-live/README.md), in German
- [The handbook in the passage index, 20 December 2026](../evidence/2026-12-20-index-handbook.md)
- [All changed positions and the kinds of link, 24 December 2026](../evidence/2026-12-24-all-changed-positions.md)
- [What changed, said first, 25 December 2026](../evidence/2026-12-25-short-answers.md)
- [The main page, 28 December 2026](../evidence/2026-12-28-ai-engineering-console.md), in German
- [The judges against 100 more answers, 29 December 2026](../evidence/2026-12-29-judge-more-answers/README.md)
- [The check on the asked position, 29 December 2026](../evidence/2026-12-29-position-check/README.md)
- [Workbook and list PDF compared, 25 December 2026](../evidence/2026-12-25-list-notices.md)
- [The second rating, 26 December 2026](../evidence/2026-12-26-second-rating/README.md), in German
- In the repository: [`data/manifests/bag-al.json`](../../data/manifests/bag-al.json), [`tools/commentary_rag/evidence_answer.py`](../../tools/commentary_rag/evidence_answer.py), [`tools/commentary_rag/claim_verifier.json`](../../tools/commentary_rag/claim_verifier.json), [`tools/commentary_rag/split/README.md`](../../tools/commentary_rag/split/README.md), [`AGENTS.md`](../../AGENTS.md)

<!-- page-navigation-end:start -->

Previous: [11. Risks, limits and technical debt](11-risks-and-limits.md) · [Contents](../index.md) · Next: [Decision register](../adr/README.md)

<!-- page-navigation-end:end -->
