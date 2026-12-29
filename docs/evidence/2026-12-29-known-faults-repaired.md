# 29 December 2026 · Known faults repaired before the documentation is finished

The pages of this documentation named a number of faults as limits. The author decided on 28 December that a fault with a known cause is repaired and not
described. This page has one row per fault: what was wrong, what holds now, and the test that failed before the correction and passes since.

**No official value, no approval, no judgement and no frozen file changes.** Nothing measured was measured again to look better, and no index was built again. Where
an earlier page counted something that would count differently today, its number stays with its commit, and the change is named under [What counts differently now](#what-counts-differently-now).

Evidence label: **reproduced, then tested**. Each fault was reproduced in code first. The tests ask no real model: where a model answers, it is a scripted stand-in.

## Limits first

- **A repaired fault is no measured gain.** Nobody measured whether readers find the page easier, or whether a model writes better statements with the added heading.
- **The shared time was tested with a stand-in clock.** No recorded question with today's models has come near it: with both checks the longest took 84.2 seconds
  ([28 December](2026-12-28-ai-engineering-console.md)), without the second check 110.5 seconds ([24 December](2026-12-24-local-model-switch.md)).
- **Two of the readings below are rules on words.** Which sentence points back is read from the words of its first sentence, and a chapter counts as «Abgelehnte Anträge» when its printed heading says «abgelehnte». Both
  were checked on the two commentaries of 2026. A commentary with other words needs another look.
- **The explanations of the four words are the project's own.** They follow the sources named in `apps/tarifguard/components/analyst/terms.tsx`. The BAG did not check them.

## The question and the answer

| What was wrong | What holds now | Test |
| --- | --- | --- |
| One question could take up to 1200 seconds, while the console waits 900. A late answer was booked and never shown (finding B1 of the [audit](2026-12-22-harness-audit.md)). | One time of 870 seconds for the whole question, from its arrival: waiting, every attempt and the checks share it. 120 seconds are kept for the checks. A second attempt that would have less than 60 seconds is not sent, and the page says so. A question whose time passed while it waited is refused, and nothing is booked. | `test_analyst_api.py`: `test_one_deadline_holds_for_the_whole_question_…`, `test_the_time_of_a_question_runs_while_it_waits_for_its_thread` |
| Behind 32 runs at once the next one showed no progress. From 40 waiting runs on, the service answered no other request either. | Every run is heard from its arrival, however many wait. The runs have threads of their own. | `test_run_progress.py`: `test_however_many_runs_wait_each_is_heard_and_every_other_route_answers` |
| If the cost books could not be written, the service answered with an error 500. | It says that the cost books are not writable, sends nothing to a model, and keeps an answer that was already paid. | `test_product_books.py`: `test_books_that_cannot_be_written_admit_no_call_and_stay_as_they_are`; `test_agent_search.py`, `test_model_step_limit.py` |
| A passage from the chapter «Abgelehnte Anträge» (refused applications) could reach a model without that heading. | Every passage of that chapter carries it, on the comparison page, in the search of the product page and in the section reader of an import. In the commentary of July 2026 these are three passages, and what a model gets of all others is the same byte for byte. | `test_product_passages.py`, `test_agent_route.py`: `test_the_agent_is_told_which_passages_stand_under_the_refused_applications` |
| With «Modell ordnet» a model could part a sentence that begins with «Auch» from the one it refers to. | A sentence that points back is bound to the one before it, and both are offered as one piece. | `test_evidence_order.py`: `test_a_sentence_that_points_back_stays_behind_the_one_it_speaks_of` |

## The pages

| What was wrong | What holds now | Test |
| --- | --- | --- |
| The main page did not say whether a cited section names the position asked about. The comparison page did. | The same line stands on the main page beside the source: what the section names, not whether the statement is right. | `tests/unit/ai-run.test.ts`, `e2e/ai-page.spec.ts` |
| «Messung» did not say that no judge model of the astra series called one of the five wrong answers wrong. | The note at step «Prüfung» says it beside the bars. | `tests/unit/remeasured-bar.test.tsx` |
| With «Modell ordnet» the answer moved by 101 or 181 pixels while it was read. | One line above the answer keeps its place from the start, the details stand below the answer. It moves by 0 pixels. | `e2e/agent-search.spec.ts`, also scrolled up |
| A sign that stands alone, such as «%» or «≥», had no box in the view of the originals. | It is marked with the words beside it. All 83 places of the list check open with exactly the words and signs shown (82 before), and in 14 of 14 passages of the two commentaries every such sign is marked (0 before). The sources of the list check are the same as before. | `test_analyst_api.py`, `test_list_check.py`; counted with [marked_signs.py](2026-12-29-known-faults-repaired/marked_signs.py). The [check of the list notices](2026-12-25-list-notices/scripts/check.py) asks for the signs too, its results are the same |
| The version codes stood between the values, although the author asked on 23 December to have them under «Belege». | In a new answer of the product page they stand under «Belege» of their value. The console's rule names this exception. | `tests/unit/evidence-answer.test.tsx`, `e2e/narrow-cards.spec.ts` |
| «Auftragstaxe», «Evaluation», «transAL-2» and «Freigabebogen» were not explained. | One press on the word opens one sentence directly under it. The six recorded answers read character by character as before. | `tests/unit/evidence-answer.test.tsx`, `e2e/prepared-answers.spec.ts` |

## The import, the index and the measurement command

| What was wrong | What holds now | Test |
| --- | --- | --- |
| The section reader of an import asked Ollama on `/api/chat`. There Ollama 0.40.10 lets its model `qwen3:4b-instruct-2507` write a free block before the answer. The JSON schema holds only after it, and a whole answer can end in the thinking field. A parallel experiment got such an answer, also with `think` false. The section then counted as not read, and the message named only an unusable answer. | The reader asks `/api/generate` with `think` false, where the schema holds from the first token. An empty or cut answer names its cause. The product's sections, asked with the old and the new request: <<READER>>. | `test_section_reader.py`: `test_the_model_answers_in_the_schema_from_the_first_token_and_a_lost_answer_is_named` |
| A date stated later for a document was judged once and then lost. A later import with the earlier dates alone could bring back a sealed document. | Every stated date is kept in a table of its own. No existing table, passage or vector changes ([ADR-031](../adr/031-passage-index.md), note of 29 December). | `test_passage_index.py`: `test_a_date_once_stated_is_not_taken_back_by_a_later_ingest` |
| After an upgrade of the search libraries an old index opened without a word. | An upgrade in the lock file fails a test until the [measurement of 23 December](2026-12-23-search-library.md) is repeated. | `test_search_library.py` |
| The review of the [re-measurement](2026-12-28-judge-remeasure/README.md) left four findings in its command. | All four are corrected. The version that measured lies beside its rule, and the count gives the same result as before. | `z4/test_z5_rejudge.py` |

## What counts differently now

- **«Modell ordnet».** What a model may order was counted at commit 81d08a4b ([26 December](2026-12-26-model-order/README.md)). Sentences that point back are now bound, so there are fewer pieces to order: the
  five descriptions of section 2.3 are offered as three. Counted again with the script of that page, before and after: <<COUNT_GROUPS>>.
- **The author's comparison of the two orders** (26 December, the model's order better in 2 of 3) was made with orders that parted such sentences, in each of the three at least once. None of them could be made today. His
  verdicts stay as he gave them, and the console says it in the next sentence. `test_none_of_the_three_orders_the_author_compared_could_be_made_today` reads it from the committed orders.
- **The next import** reads the three passages under «Abgelehnte Anträge» as one more section reading with the heading, one model call. The stored comparison stays as it is.
- **The recount of the re-measurement** gives the same result with the command before and after the correction: <<RECOUNT>>.

## Not repaired here

The training data of the LoRA experiment were corrected by hand on 23 December, and the code still derives the old labels
([issue #257](https://github.com/erhanuenlue/tarifhub/issues/257)). This touches files a freeze holds and has no effect on the product. It gets a pull request of its own.

## Repeat

The tests need no key and no original. The count of the signs needs the checked originals:

```bash
scripts/analyst python docs/evidence/2026-12-29-known-faults-repaired/marked_signs.py
```

For the state before, run the same script in a worktree of commit cc96e0c7.
