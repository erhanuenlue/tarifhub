# Runtime view

<!-- page-navigation-top:start -->

Previous: [5. Building block view](05-building-block-view.md) · [Contents](../index.md) · Next: [7. Deployment view](07-deployment-view.md)

<!-- page-navigation-top:end -->

This chapter follows the Change Analyst at work: how a change brief is built, how an answer comes about on each of its two pages, where a model may search and how often, how a new edition is imported from the browser, and how an evaluation run proceeds. The two answer paths are told apart in every section: on the product page code builds the answer, on the comparison arm a model writes it.

## Change brief for two editions

The change brief is the base of everything else. It states for selected positions and two editions what changed and where the BAG says so, and no language model takes part; the search model only ranks passages for it ([ADR-029](../adr/029-change-brief.md), [ADR-030](../adr/030-change-analyst-api.md)).

1. **Request.** The console asks the API for a brief: positions in the BAG's notation and two edition dates (`GET /api/v1/brief`).
2. **Lock.** Before any document is opened, the API checks the edition dates against the holdout lock. An edition that holds test material is refused with «Fassung gesperrt» ([chapter 8](08-crosscutting-concepts.md#development-frozen-and-protected-data)).
3. **Originals.** Each BAG document the brief needs is read from the local copy and its SHA-256 is compared with the manifest. If the bytes differ, the brief is refused («Brief verweigert»). When a reader later opens an original whose bytes have changed, the API answers «Quelle weicht ab» and gives no link.
4. **Values.** Code compares the frozen records of the two editions on a read-only connection to the tariff store, which is part of the inherited base. The changed texts of the selected workbook columns come from the verified workbooks.
5. **Official checks.** The amendment and the list PDF are read at the position's row and compared with the frozen values. A disagreement is reported as a conflict; nothing is resolved by the code.
6. **Commentary.** Every heading and sentence of the commentary that names the position is quoted word for word and checked to stand on its page; a heading printed over two lines is read whole, and a deadline is named as a deadline and not as the date of a change ([demo core](../evidence/2026-12-18-demo-core.md)). A mention is not a reason: where the commentary gives none, the reason stays open.
7. **Answer.** The API returns the brief with a run ID and one anchor per claim: the hash of the document that states it, its role and edition, the page and the words to mark. It writes one run record.

From an anchor the console opens the original: a page as an image with the marked place, or a workbook row with each cell's stored text beside its value. The link reads «Original öffnen (lokal, hash-geprüft)».

## A question on the product page

On the product page `/change-analyst` the reader asks about one changed position, or a pair of positions, of one prepared comparison: the editions of 1 January and 1 July 2026. Code builds the answer, the evidence answer. No model writes, checks or releases anything in it ([ADR-037](../adr/037-evidence-answer.md)). The steps below show the path from the selection to the answer, with the two things a model may do beside it.

![The answer is built by code, not written by a model](../diagrams/answer-path.svg)

*On the product page /change-analyst, code builds the answer from the stored comparison, sentences the author approved and the official originals. The search record, the agent and the model order stand beside it and change no sentence. State of 27 December 2026.*

### From the selection to the answer

1. **Selection.** Six prepared questions stand first: the positions 4700.00, 1368.00, 1012.00 and 1745.00 and the pairs 4700.00 with 1368.00 and 1012.00 with 1745.00. Directly under them stand the search way («Suchweg») and the button «Fragen». Below the button the reader can pick any changed position of the comparison; the list comes from the API, grouped by what changed (`GET /api/v1/comparisons/{key}/questions`). No field takes a question in free text.
2. **Revision 1: the answer.** A click on «Fragen» asks the API for the evidence answer (`POST /api/v1/evidence-answers`, with the comparison and one or two positions). Code builds it from the stored comparison, its index revision and the checked originals:
    - the tax points of the frozen records of both editions, each with its version and `record_hash` (a position that is new in the list has one record, of the later edition);
    - the official texts before and after;
    - the commentary sentences that have an approval in the approvals files, each under its role;
    - a fixed notice where evidence or an approval is missing.
3. **Proof for every sentence, every time.** A sentence is shown only while its approval still holds: the stored text and place must match the hash the author approved, the link between the sentence and the position is proven again from the sources, and an approval of the second file is bound to the content of the change. If one of these fails, the sentence goes ([chapter 8](08-crosscutting-concepts.md#what-an-approval-binds)).
4. **The statements at the top.** By rule, the server derives short statements in fixed forms from the cards of the same answer, for example that the tariff rises or falls and from which value to which. The console draws them and computes nothing. Server and console hold the same closed list of forms and refuse any other text ([chapter 8](08-crosscutting-concepts.md#evidence-model)).
5. **Display.** The page shows revision 1 at once and goes to the answer by itself, once per question.
6. **Revision 2: the simple search.** The page then asks for the simple search (`POST /api/v1/evidence-answers/{answer_id}/search`). It adds one hybrid ranking of ten passages for the question. The vector of the question was recorded once, so no embedding model runs for it. The ranking decides nothing that is shown: beside each approved sentence the page only says whether its passage was among the ten.

With the default settings, «Einfache Suche» and «Feste Reihenfolge», the path ends here, and no model was called.

### With «Agent»: a model decides whether to search again

When the reader chooses «Agent», the API asks a model after the answer is built (`POST /api/v1/evidence-answers/{answer_id}/agent`). The model is the one of the route the API runs on, the Claude API or the local model; the page chooses none.

- **What the model receives:** the question, the editions and the ten passages of the simple search.
- **What it may return:** at most two search requests through the one tool `search_commentary`, each with search words, or the end.
- **What code does:** it runs each valid request against the index and refuses an invalid or repeated one, or one for another edition, with a fixed status.
- **What the page shows:** revision 2 unchanged, and beside it, under «Suchentscheid des Agenten», the facts of the search: identifiers, counters, ranks, usage, cost and fixed status texts. No word the model wrote reaches the page. The sentence «Hier arbeitet ein Sprachmodell (KI).» stands only where a model was asked.

The answer stands before the model is asked, so no search result decides what is shown ([agent live, in German](../evidence/2026-12-20-agent-live/README.md), table "Was das Modell zur Laufzeit tut").

### With «Modell ordnet»: a model may reorder sentences

When the reader chooses «Modell ordnet», the page asks for revision 3 after the search (`POST /api/v1/evidence-answers/{answer_id}/order`). The model receives the identifiers and approved texts of each group of two or more sentences that stand under the same role of one position. It may return a new order of these identifiers and nothing else. Code accepts only a complete reordering of a group; anything else keeps the fixed order, with a fixed status. The content of the answer is the same either way, and the page says where the order came from.

### What the reader sees, in this order

Since 27 December 2026 the page reads from the result to the detail ([plain console, in German](../evidence/2026-12-27-plain-console.md), [the result first, in German](../evidence/2026-12-23-reader-first.md)). Two pictures of that day show it: [the window after the click on «Fragen»](../evidence/2026-12-27-plain-console/nachher.webp) and [the folded sentences of each position](../evidence/2026-12-27-plain-console/positionen.webp).

1. **Who built the answer.** Above every evidence answer: «Diese Antwort baut Code, kein Sprachmodell (KI), aus amtlichen Werten und Sätzen des BAG. Ein Taxpunkt (TP) ist ein Franken.» Below it stands why code builds it (35 of 71 released statements of a model were not fully supported, [chapter 4](04-solution-strategy.md#answer-of-the-product-page)) and, only with «Agent», what the model decides.
2. **«Auf einen Blick».** The official values and the short statements in fixed forms, each with its evidence. For a pair, both values stand side by side.
3. **For a pair: «Beide Positionen».** How the two positions belong together.
4. **Each position.** Its values, its texts and its commentary sentences by role. The reasons of a changed value begin with the sentence that names the position and both its values, where the commentary has one.
5. **«Stand des Freigabebogens».** What is decided on the approval sheet for this question. It says nothing about whether the answer is complete; that is a separate judgement ([chapter 8](08-crosscutting-concepts.md#what-an-approval-binds)).

Folded until the reader opens them: the earlier history of a block, per sentence «Zuordnung und Suche» (how the sentence is linked to the position, and whether the search found it), and the evidence of the statements at the top. In the pair 4700.00 with 1368.00 alone, the sentences of each position are folded as well, under their headings with their number. Always in sight: values, texts, notices, the version and the `record_hash`. The source of a sentence stands with the sentence, so it is folded where the sentence is. No sentence and no source was dropped by the folding: 175 of 176 answers are the same character by character as before it, and the pair gained twelve lines.

The author judged that pair again on 27 December 2026 and found it complete and useful (entry 46 of [the ratings](../evidence/human-ratings.md)): the same person, who knew the change, and no independent measurement. Whether a person without prior knowledge understands the page was not tested.

### After the answer

Once the answer is on screen, the page asks in two requests of its own what a quoted sentence refers to where the answer does not show it (the reading notes) and whether the workbook and the PDF of the later edition say the same of the positions asked (the list check). Neither enters the answer, and the answer never waits for them ([list notices](../evidence/2026-12-25-list-notices.md), [position look-up](../evidence/2026-12-25-position-lookup.md)).

A position number that is not among the changed ones gets no evidence answer. The page looks it up in the official files of both editions and says what they prove, for example that the position is unchanged.

## A question on the comparison arm

On the comparison page `/change-analyst/vergleichsarm` the reader asks about one position of an imported comparison, or two together. Here a model writes the answer, and the release gate shows only the statements its checks confirm ([ADR-026](../adr/026-commentary-evidence-search.md), [ADR-030](../adr/030-change-analyst-api.md)). This is the earlier answer path, labelled «Modell schreibt (Vergleichsweg)».

![A model writes, the gate shows only what is confirmed](../diagrams/comparison-arm.svg)

*On the comparison page /change-analyst/vergleichsarm a model writes the answer from checked facts and the first passages. The release gate then checks each statement in up to five steps, shows what is confirmed and names the rest without its wording. State of 27 December 2026.*

1. **Request.** The console starts a run (`POST /api/v1/agent-runs`). The provider is set on the server; the browser cannot choose it.
2. **Lock and currency.** The holdout lock is checked as for a brief. A comparison of an earlier index is refused with «Vergleich veraltet», and passages that name a document the manifest no longer serves with «Passagen veraltet», both before any model call.
3. **Evidence for the model.** The service, not the model, chooses the first passages: those the change brief anchors to each position, at most five. For a position that no passage names, the service runs a follow-up search of its own. The checked official changes stand beside the question as facts.
4. **Admission.** On the Claude route the worst case of one attempt must fit the limit of the books before anything is sent ([chapter 8](08-crosscutting-concepts.md#books-and-spending-protection)). The local route has no cost.
5. **The loop.** The model may search with `search_commentary` and then answers with statements and their citations. An answer is accepted only when it matches the schema and cites only passages the model was given. The limits of this loop stand in the next section.
6. **The release gate.** Every statement passes the checks in this order ([`tools/commentary_rag/answer_gate.py`](../../tools/commentary_rag/answer_gate.py)). The drawing above joins these seven steps in five boxes: steps 1 and 2 stand in "Code checks", steps 4 and 5 in "Numbers and places".
    1. *Confirmation by code.* A statement whose every sentence has one of a few fixed forms and states only facts of the change brief is confirmed by code against the brief. It then needs no judge's support.
    2. *Code checks.* A statement in concrete conflict with what the brief has verified, for example a denied change, is withheld. So is, without any conflict, a statement whose tax-point step or date the code cannot assign to one position and edition (kind `uncheckable`).
    3. *Source check.* Every statement the code checks left goes to the judges with its cited passages, also one that code confirmed; a statement that cites nothing is read with all passages the model was given. A statement that code did not confirm is confirmed only when every judge finds it supported. A judge that reads a statement as contradicted withholds it, also one that code confirmed. Without a key for the judges, only what code confirmed is shown.
    4. *Checked place.* A statement needs a place that code checked and a reader can open: a passage the model was given, or the row of the amendment.
    5. *Number guard.* For a statement confirmed by the judges, every number, date and position number must be printed in the text of a passage it cites; for one confirmed by code the official line counts as well. One number needs no print: the section number in the one form "Abschnitt 2.4", which code compares with the sections of the cited passages.
    6. *Second check.* A stronger model reads every statement confirmed by the judges that is still to be shown. It can only withhold.
    7. *Attribution.* Read in the order a reader sees them, an explanation stays only beside the position its passage is about.
7. **Response.** The API returns the confirmed statements, each with who confirmed it and its places, and for each other statement a mark and a plain reason, never its wording. The run record keeps everything, the raw answer included.
8. **Display.** The first line, «Amtliche Änderung», comes from the brief and needs neither a model nor a key; it names the date of the edition also when only the text of a position changed ([official date](../evidence/2026-12-17-official-date.md)). The confirmed statements stand on the labelled AI surface as «bestätigt (Prüfmodelle)» or as confirmed by code with the page of the amendment. The others are listed under «Nicht übernommen».
9. **A line about the source.** Below each shown statement of a new run that cites a commentary passage, a grey line by code begins «Zur Quelle, nicht zur Aussage:» and says where the cited section names the position asked about, or that the code does not find it there. It is read after the gate and confirms nothing: a false statement gets the same line as a true one that cites the same passage. The judges are not told the position ([position link](../evidence/2026-12-26-position-link.md)).

The gate fails closed: when a check is switched off, fails or does not answer, the statements it would have confirmed are not shown, and a notice says so. [Chapter 8](08-crosscutting-concepts.md#what-each-check-stops) says what each check stops and gives its cause codes. "Confirmed" is not a proof: the judges can agree on a wrong statement.

## Search loops and their limits

A model may search in two places, and the limits differ. On the comparison arm they hold per attempt.

![The agent may search again, but at most twice](../diagrams/search-loop.svg)

*The agent reads the first passages, decides whether evidence is missing and may ask code for another search, at most twice. The table says how the loop ends and which limits hold on the comparison page and on the product page. State of 27 December 2026.*

| | Product page, «Einfache Suche» | Product page, «Agent» | Comparison arm |
|---|---|---|---|
| Who decides to search | code, once | a model | the service first, then a model |
| What a search is | one hybrid ranking of ten passages | the same ranking with the model's words; it reports passages among the best ten that the model has not received | the same ranking; at most five new passages per search |
| How many searches | one | at most two further searches for each question | at most two per attempt, the service's own follow-up searches included |
| Passages for the model | none: no model | the ten of the simple search, then what its searches add | five to start with, at most ten distinct ones per attempt |
| Calls of the model | none | within the search decision; a separate step for the model order | at most three per attempt |
| Deadline | none | 600 seconds for each run of a model step, the search decision and the ordering each on its own | 600 seconds per attempt, checked between the steps |
| Asked a second time | no | no | on the Claude route once, when the first answer was lost to thinking; the local route asks once |
| What it changes | nothing that is shown | nothing that is shown | the passages the model may cite |

**The second attempt on the comparison arm.** Since 15 December 2026 the Claude route asks a question once more, at a lower effort, when the answer of the first attempt was lost to thinking. No other outcome is asked again, and there is no third attempt. The second attempt starts with a new deadline of 600 seconds and with its own searches; it does not receive the passages the first one found. The service's own follow-up searches run once, before the attempts, and count in the two searches of each. For one question this makes at most two deadlines, 1,200 seconds together and more by the operations still in progress when they pass, at most four searches, the service's included, and at most six calls of the model ([ADR-026](../adr/026-commentary-evidence-search.md), note of 23 December 2026; [audit, in German](../evidence/2026-12-22-harness-audit.md), B1). Both attempts are booked, and the comparison page lists each with its effort, outcome, cost and searches.

**The console can stop first.** The console waits 900 seconds for an answer. An answer that comes later has its calls booked and is not shown. This follows from the code; no test runs it.

**The deadline is cooperative.** It is checked before and after each step and cannot interrupt a request already sent, so a run can pass its deadline by the operation in progress ([ADR-026](../adr/026-commentary-evidence-search.md), Consequences).

## Edition import from the browser

An installation starts with the edition of 1 January 2026. The edition of 1 July 2026 is imported from the comparison page, and everything after the click runs by itself ([ADR-035](../adr/035-edition-import-section-reading.md)).

1. **Start.** The console starts a job (`POST /api/v1/imports`) and follows its steps. One job runs at a time. An edition that the holdout lock does not permit is refused before anything is read.
2. **Records.** The import of [ADR-021](../adr/021-al-manifest-import.md) runs in a child process that gets no `ANTHROPIC_API_KEY` and a stand-in for the embedding model, so the AI step of the import cannot run. Tariff values change only here, through the import and the freeze of the inherited base.
3. **Comparison.** Code compares the two editions; the changed, added, removed and text-changed positions are the affected positions.
4. **Index.** The commentaries of the stored editions go into the product index.
5. **Briefs.** The change brief is built once for every affected position.
6. **Section reading.** A local model, the section reader, reads the commentary section by section. It receives the numbered sentences of a section and the groups of positions with the same official change, and answers with sentence numbers only: which sentences state a change and which give its reason. Code takes every quote from the numbered sentences, so a quote is always verbatim.
7. **Grounding.** Code checks every link before it counts. A text change, for example, needs a sentence with a distinctive word of its edit; a sentence that names only other positions never counts.
8. **Storage.** The reasons are stored with each position's brief in one transaction, under the key of the comparison.

After a complete import, a second import on unchanged files adds no record, passage, reading or model call; it adds only its own job. A failed reading is never stored as a result and is read again.

**How long it takes.** For the native import of the edition of 1 July 2026 the record gives 2 min 4 s, of which 71.7 s for the reading of its sections in 10 calls (13 December 2026, [demo runs](../evidence/2026-12-13-demo-claude-runs.md), "Environment"). That record does not time the click in the browser.

**How good the reading is.** The reasons the section reader shows were compared with the author's judgement of ten changes on 24 December 2026, by a rule written before he judged. Of the 8 sentences the reader shows as a reason he confirmed 3, and of the 10 reasons he found it shows 3. This is a poor result. Its limits: ten changes judged by the author alone, one pair of editions, one model (`qwen3:4b-instruct-2507-q4_K_M` with the prompt `section-reader-4`), not blinded ([section reader](../evidence/2026-12-24-section-reader.md)). The reader is unchanged, because there is no second pair of editions to check a change on. On the comparison page the role is therefore called «Grund laut Modell», the status stays «Grund genannt», and one sentence gives the 3 of 8 beside the reading that was judged.

What this means for a user: an error of the reader shows on the comparison page only, every sentence is verbatim and opens its place in the original, and no tariff value depends on it. The linked sentences also stand first among the passages the model of the comparison arm receives; what a wrong link changes there is not measured. The answers of the product page do not use this reader. [Chapter 10, "Section reader of the import"](10-quality-and-evaluation.md#section-reader-of-the-import) has the measurement.

## Evaluation run

The evaluation of the three variants of the Change Analyst (goal Z4) and of its judges (goal Z5) runs outside the product, from the command line, under rules that keep test material apart ([ADR-036](../adr/036-evaluation-data-and-judges.md)). Three runs with models have taken place, from 8 to 11 December 2026 ([`tools/commentary_rag/z4/README.md`](../../tools/commentary_rag/z4/README.md)): a smoke run on invented material, the protected run on the frozen questions, and a control with planted errors.

1. **Freeze.** The question set is frozen by the SHA-256 of its bytes together with the hash of the family split. A changed set does not run. The question file stays local; only its freeze record is published.
2. **Index.** An evaluation index is built once from frozen settings. Only this build may read the locked sections of the test families; the product and every development run stay locked out.
3. **Answers.** For each question the generator, `claude-opus-5-5`, answers under each variant: variant A with fixed retrieval, variant B with the bounded agent, variant C with the agent and extractor records. One pinned model, no fallback, no retry.
4. **Books.** The generator and the judges of each provider book into a ledger of their own with a cap. A call that does not fit is refused unsent.
5. **Judges.** Four model judges of other families than the generator read every accepted answer. Two answer small typed questions with a probability, two read the whole answer and return verdicts with a written reason.
6. **Scores.** Code turns the judgements into the scores and one overall verdict by a written table.
7. **Blind order.** The run itself returns counts and cost only. A packet for the human reference shows a question, its answer and the cited passages, and no variant, model or cost. The author rates a sample fixed by a seed, one answer per question, and his file is registered by SHA-256 before any comparison.
8. **Report.** For a set that is not a development set, the report gives the verdicts, the scores per variant and each judge's agreement with the reference only with the registered reference file.

The judges are measured against the author's ratings. A specialist with tariff experience rated the same 20 answers blind: 14 of 20 verdicts are the same, Cohen's kappa 0.45. [Chapter 10, "Frozen questions and model judges"](10-quality-and-evaluation.md#frozen-questions-and-model-judges) has the results, [chapter 11, "Limits of the evidence"](11-risks-and-limits.md#limits-of-the-evidence) what they cannot show.

## Sources

- Decisions: [ADR-021](../adr/021-al-manifest-import.md), [ADR-026](../adr/026-commentary-evidence-search.md), [ADR-029](../adr/029-change-brief.md), [ADR-030](../adr/030-change-analyst-api.md), [ADR-035](../adr/035-edition-import-section-reading.md), [ADR-036](../adr/036-evaluation-data-and-judges.md), [ADR-037](../adr/037-evidence-answer.md)
- The product page: [evidence answer, in German](../evidence/2026-12-20-evidence-answer.md), [agent live, in German](../evidence/2026-12-20-agent-live/README.md), [the result first, in German](../evidence/2026-12-23-reader-first.md), [all changed positions](../evidence/2026-12-24-all-changed-positions.md), [short answers](../evidence/2026-12-25-short-answers.md), [list notices](../evidence/2026-12-25-list-notices.md), [position look-up](../evidence/2026-12-25-position-lookup.md), [plain console, in German](../evidence/2026-12-27-plain-console.md)
- The comparison arm and its limits: [audit, in German](../evidence/2026-12-22-harness-audit.md), [position link](../evidence/2026-12-26-position-link.md)
- The import: [demo runs](../evidence/2026-12-13-demo-claude-runs.md), [section reader](../evidence/2026-12-24-section-reader.md)
- Commands, routes and the texts of the console: [Change Analyst: commands](../agents/change-analyst.md)

<!-- page-navigation-end:start -->

Previous: [5. Building block view](05-building-block-view.md) · [Contents](../index.md) · Next: [7. Deployment view](07-deployment-view.md)

<!-- page-navigation-end:end -->
