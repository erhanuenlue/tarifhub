# 29 December 2026 · Known faults repaired before the documentation is finished

The pages of this documentation named a number of faults as limits. The author decided on 28 December that a fault with a known cause is repaired and not
described. This page has one row per fault: what was wrong, what holds now, and the test that failed before the correction and passes since.
Five rows were found only when the corrections were read again and tried on real runs on their way to main. They are marked «found on the way».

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
| One question could take up to 1200 seconds, while the console waits 900. A late answer was booked and never shown (finding B1 of the [audit](2026-12-22-harness-audit.md)). | One time of 870 seconds for the whole question, from its arrival: waiting, every attempt and the checks share it. 120 seconds are kept for the checks. A second attempt that would have less than 60 seconds is not sent, and the page says so. A question whose time passed while it waited, for another run, an import or the books, is refused, and nothing is booked. | `test_analyst_api.py`: `test_one_deadline_holds_for_the_whole_question_…`, `test_the_time_of_a_question_runs_while_it_waits_for_its_thread` |
| Behind 32 runs at once the next one showed no progress. From 40 waiting runs on, the service answered no other request either. | Every run is heard from its arrival, however many wait. The runs have threads of their own. | `test_run_progress.py`: `test_however_many_runs_wait_each_is_heard_and_every_other_route_answers` |
| Found on the way: the local route gave each of its two passes 900 seconds of its own, whatever was left of the question. On both routes the limit of a call held for each phase of the request, the connection and every read, and not for the call. | A call ends at its limit as a whole and counts as a time-out. The two passes of the local route share it. | `test_analyst_api.py`: `test_the_limit_of_a_call_holds_for_the_whole_call_and_not_for_each_phase_of_it`, `test_the_local_model_keeps_to_the_limit_of_its_call_over_both_passes_and_between_two_words` |
| Found on the way: a busy model of the second check was asked again after 5 and 20 seconds, also when the question had ended by then. Such a call would be paid and read by nobody. | Nothing is sent to it any more once the question's time is over, and a verdict that comes later releases nothing. A call still on its way stands in the run's record as sent, and the server's log says what it cost. | `test_second_check.py`: `test_a_busy_judge_is_asked_again_only_within_the_questions_time` |
| If the cost books could not be written, the service answered with an error 500. | It says that the cost books are not writable, sends nothing to a model, and keeps an answer that was already paid, also when only its settlement cannot be written. The call then stays booked at its reservation. | `test_product_books.py`: `test_books_that_cannot_be_written_admit_no_call_and_stay_as_they_are`; `test_agent_search.py`, `test_model_step_limit.py` |
| A passage from the chapter «Abgelehnte Anträge» (refused applications) could reach a model without that heading. | Every passage of that chapter carries it, on the comparison page, in the search of the product page and in the section reader of an import. In the commentary of July 2026 these are three passages, and what a model gets of all others is the same byte for byte. The heading is read from the checked original: where that cannot be read, the passages go without it and the server's log says so. | `test_product_passages.py`, `test_agent_route.py`: `test_the_agent_is_told_which_passages_stand_under_the_refused_applications` |
| With «Modell ordnet» a model could part a sentence that begins with «Auch» from the one it refers to. | A sentence that points back is bound to the one before it, and both are offered as one piece. | `test_evidence_order.py`: `test_a_sentence_that_points_back_stays_behind_the_one_it_speaks_of` |
| Found on the way: three approved sentences point back in other words («Nicht alle geforderten Tariferhöhungen …», «… ebenfalls monitorisiert werden», «Der Fehler wird … behoben») and were still offered alone. | The first two are bound too. The third speaks of a sentence under another role and keeps its place. Read for this were all groups of two or more sentences of the 174 answers and the two pairs. | `test_evidence_order.py`: the same test, and `test_a_word_inside_a_sentence_points_back_as_well` |

## The pages

| What was wrong | What holds now | Test |
| --- | --- | --- |
| The main page did not say whether a cited section names the position asked about. The comparison page did. | The same line stands on the main page beside the source: what the section names, not whether the statement is right. | `tests/unit/ai-run.test.ts`, `e2e/ai-page.spec.ts` |
| «Messung» did not say that no judge model of the astra series called one of the five wrong answers wrong. | The note at step «Prüfung» says it beside the bars. | `tests/unit/remeasured-bar.test.tsx` |
| With «Modell ordnet» the answer moved by 101 or 181 pixels while it was read. | One line above the answer keeps its place from the start, the details stand below the answer. It moves by 0 pixels. | `e2e/agent-search.spec.ts`, also scrolled up |
| Found on the way: for the first question after a start of the API the list of the 174 positions came later than the answer and pushed it down by 382 pixels at 1280 and 594 at 320 for a reader who had scrolled back up, the general change below the list by a further 32. | The page scrolls by what was added above, so the answer stays. Someone still at the form sees the list come in below. | `e2e/agent-search.spec.ts`: «when the list above it arrives late» |
| A sign that stands alone, such as «%» or «≥», had no box in the view of the originals. | It is marked with the words beside it. All 83 places of the list check open with exactly the words and signs shown (82 before), and in 14 of 14 passages of the two commentaries every such sign is marked (0 before). The sources of the list check are the same as before. | `test_analyst_api.py`, `test_list_check.py`; counted with [marked_signs.py](2026-12-29-known-faults-repaired/marked_signs.py). The [check of the list notices](2026-12-25-list-notices/scripts/check.py) asks for the signs too, its results are the same |
| The version codes stood between the values, although the author asked on 23 December to have them under «Belege». | In a new answer of the product page they stand under «Belege» of their value. The console's rule names this exception. | `tests/unit/evidence-answer.test.tsx`, `e2e/narrow-cards.spec.ts` |
| «Auftragstaxe», «Evaluation», «transAL-2» and «Freigabebogen» were not explained. | One press on the word opens one sentence directly under it. The six recorded answers read character by character as before. | `tests/unit/evidence-answer.test.tsx`, `e2e/prepared-answers.spec.ts` |

## The import, the index and the measurement command

| What was wrong | What holds now | Test |
| --- | --- | --- |
| The section reader of an import asked Ollama on `/api/chat`. There Ollama 0.40.10 lets its model `qwen3:4b-instruct-2507` write a free block before the answer. The JSON schema holds only after it, and a whole answer can end in the thinking field. A parallel experiment got such an answer, also with `think` false. The section then counted as not read, and the message named only an unusable answer. | The reader asks `/api/generate` with `think` false, where the schema holds from the first token. An empty or cut answer names its cause. The product's sections, asked with the old and the new request: the ten sections of the import of July, on Ollama 0.40.10, each asked on the old way, on the new one and on the old one again. All ten are linked alike and were read at the first attempt. In one of them (2.5) the old request does not repeat itself: its first round linked other sentences than its second, which agrees with the new request and with the stored reading. | `test_section_reader.py`: `test_the_model_answers_in_the_schema_from_the_first_token_and_a_lost_answer_is_named` |
| A date stated later for a document was judged once and then lost. A later import with the earlier dates alone could bring back a sealed document. | Every stated date is kept in a table of its own. No existing table, passage or vector changes ([ADR-031](../adr/031-passage-index.md), note of 29 December). | `test_passage_index.py`: `test_a_date_once_stated_is_not_taken_back_by_a_later_ingest` |
| Found on the way: a stored comparison reads the revision it was built on. That revision still handed out a document that a later stated date seals, because the readers knew the dates of the first import alone. | Every reader goes by every stated date, in every revision. An index made before this change has lost such dates, but its revisions still tell that a lock took a document out. When it is opened, that document gets a date after every seal, so neither a reader nor a later import brings it back. | `test_passage_index.py`: `test_a_document_sealed_by_a_later_stated_date_is_read_in_no_earlier_revision_either` |
| After an upgrade of the search libraries an old index opened without a word. | An upgrade in the lock file fails a test until the [measurement of 23 December](2026-12-23-search-library.md) is repeated. | `test_search_library.py` |
| The review of the [re-measurement](2026-12-28-judge-remeasure/README.md) left four findings in its command. | All four are corrected. The version that measured lies beside its rule, and the count gives the same result as before. | `z4/test_z5_rejudge.py` |

## What counts differently now

- **«Modell ordnet».** What a model may order was counted at commit 81d08a4b ([26 December](2026-12-26-model-order/README.md)). Sentences that point back are now bound, so there are fewer pieces to order: the
  five descriptions of section 2.3 are offered as three. Counted again with the script of that page, before and after:

  | Groups of an answer, with the pieces of each | Answers before | Answers now |
  | --- | ---: | ---: |
  | description 5, now 3 | 120 | 121 |
  | reason 2, description 5, start 2; now reason 2, description 3 | 11 | 12 |
  | reason 2, description 6, start 2 (6500.56), now counted in the row above | 1 | 0 |
  | reason 2, description 3 (1779.00), now description 3 alone, counted in the first row | 1 | 0 |
  | reason 3, history 11 (1368.00), now history 7 | 1 | 1 |
  | reason 4, consequence 4, history 4 (4700.00), now 3, 2 and 2 | 1 | 1 |

  Of 174 answers, 145 have such a group and 135 are offered, before and now. The pair 4700.00 with 1368.00 has 4 groups instead of 6, the pair 1012.00 with 1745.00 none.
- **The author's comparison of the two orders** (26 December, the model's order better in 2 of 3) was made with orders that parted such sentences, in each of the three at least once. None of them could be made today. His
  verdicts stay as he gave them, and the console says it in the next sentence. `test_none_of_the_three_orders_the_author_compared_could_be_made_today` reads it from the committed orders.
- **The next import** reads the three passages under «Abgelehnte Anträge» as one more section reading with the heading, one model call. The stored comparison stays as it is.
- **The recount of the re-measurement** gives the same result with the command before and after the correction: `results.json` and `specialist.json` are byte for byte those of 28 December, counted with the version that measured (`992eefdd`) and with the corrected one (`56e59c9c`).

## Real runs on 29 December

The tests ask no model. So each page was used once in a browser with the real service, the real originals and real models, on the author's Mac, at 1280 x 720 and at 390 pixels width.

| What was done | Model | Time | Cost in USD |
| --- | --- | ---: | ---: |
| Main page, 4700.00 with 1368.00, at 1280 pixels | `claude-opus-5-5`, with both checks | 59.7 s | 0.65 |
| The same at 390 pixels, after the corrections of the review | `claude-opus-5-5`, with both checks | 74.8 s | 0.91 |
| Product page with «Modell ordnet», 4700.00 with 1368.00, three times | `claude-opus-5-5` | 5.9 to 10.4 s | 0.066 together |
| Product page with «Modell ordnet», 6203.56, three times | `claude-opus-5-5` | 5.4 to 6.9 s | 0.025 together |
| Product page with «Modell ordnet», 4700.00 with 1368.00, once | `qwen3.5:9b-q4_K_M`, local | 103.5 s | 0 |

- **Main page:** progress from the first second and a normal end, both times. At 1280 pixels 15 statements were written and 8 shown, with the line beside the source, at 390 pixels 20 and 15. The books hold both calls of the answering model of each run, USD 0.146 and 0.182. The two checks cost the rest and stand in the run's record. The two runs are no comparison: the question is the same, the model writes another answer each time.
- **«Modell ordnet» with Claude:** the answer moved by 0 pixels in every run. No sentence stood without the one it points back to. Two of the six runs repeat an earlier one, because the first look at the position came only after the order.
- **The local model** gave no complete order. The page kept the fixed one and said so. In this run the answer moved, because the list above it came late: the fault in the table above. After the correction the first question after a start was asked again at both widths, without a model, and the answer stayed.
- **The explained words, «Belege» and an original with «%»** open as described, at 4700.00 and 1368.00.
- **Cost books in a folder without the right to write:** no model was asked and nothing was written. The product page says it in German. The main page shows the title «Lauf verweigert» and below it the service's English text, `books_unwritable: the route's books cannot be written`. Since the [follow-up](#follow-up-after-the-landing) it says it in German too.

## The review

One independent read-only review by `gpt-6.3-astra` (effort `ultra`) read the whole change on 29 December. It found one point of the highest class: the time of an attempt was read before the lock of the books and not after it, so a question
could start a paid call when the console no longer waited. It is corrected, and so are eleven of the twelve smaller points, each with a test that failed before, or in the words of this page where only they claimed too much. The last of the twelve is a case
`rule.md` of the re-measurement decides: a call whose process ends before its reply is written counts as a technical failure and is made once more. That rule is frozen, so the command keeps to it.

The one recheck read these corrections alone and reported nine points, two of the highest class: the limit of an attempt could still move by the moments before it began, and an older index could bring a withdrawn document back at the next import. Both
are corrected with a test that failed before, and so are the six of the second class. **No reviewer has read these last corrections:** one recheck is all the review contract allows. The ninth point stays as it is. In a very tall window, where someone reads the list
of the positions while the start of the answer is in the upper half, one of the two has to move by 32 pixels when the general change arrives, and it is the list.

## Follow-up after the landing

Added 29 December 2026. The corrections no reviewer had read were read and tried after the landing (commit `6925c886`), in a session of its own that had not written them. No fault of the highest class was found. Each of the six Python commits of that
part was taken back once, and its tests failed. An index was built with the code before this change and opened with the code after it: the sealed document came out of no revision, a corrected one stayed readable. What that reading found,
the two points left open above, and one fault another session met, are repaired:

| What was wrong | What holds now | Test |
| --- | --- | --- |
| When the general change arrived between the list and the answer, one of the two moved by 32 pixels: the ninth point above, and in a window of common height the answer. | The line has its place from the start, so neither moves. | `e2e/agent-search.spec.ts`: «neither the list nor the answer moves when the general change arrives between them» |
| When the cost books refuse a run, the main page and the comparison page showed the service's English text. For a cut line in the books it was the message of the JSON reader. | They say the sentence of the product page. The API's terminal names the cause. | `test_model_step_limit.py`: `test_a_comparison_whose_books_cannot_be_written_…`, `test_a_comparison_whose_books_are_damaged_…` |
| Where the books stopped a run after it had begun, both pages showed a code: `refused (admission_budget)` where the limit left no room, `persistence_error (reservation_not_saved)` where a line could not be written. | They say «Lauf verweigert: Kostengrenze erreicht: kein weiterer Modellaufruf.», or the sentence that fits, also in the list of attempts and at the end of the run's searches. Where a line could not be written they add that the run is not booked whole. | `test_analyst_api.py`: `test_a_run_its_books_refuse_says_so_…`; `agent-claude-route.test.tsx` |
| While another process held the books, a question waited ten seconds for each hold that was still to be given back, not once. Two runs at once could write the same return twice. | It waits once: the holds are given back under the same lock as the booking that follows, and each once. A second attempt is not sent when the first could not reach the books at its end. | `test_model_step_limit.py`: `test_holds_that_wait_to_be_given_back_…`, `test_two_runs_at_once_…`; `test_analyst_api.py`: `test_a_second_attempt_does_not_wait_again_…` |
| A hold older than 29 minutes counted as one of a service that had ended. Where the Mac slept or its clock was set, that could be the hold of a run that still ran. | A hold names its process, and it stays while that attempt or that process runs. What another process holds is given back after a day at the latest, because its number may belong to another program by then. | `test_model_step_limit.py`: `test_a_hold_of_a_run_that_still_runs_…`, `test_a_hold_whose_service_ended_…` |
| Where the record of a run could not be saved, on a full disk, the page showed an error in place of the answer that was paid for, or of the reason why there was none. | The answer or the reason is shown, the API's terminal names the run, and no page says that it is recorded. | `test_analyst_api.py`: `test_a_run_whose_record_cannot_be_saved_…` |
| A run that ended without giving its hold back could stop another one that was reading the open holds just then. | It cannot. | `test_model_step_limit.py`: `test_a_run_that_ends_while_another_reads_the_open_holds_…` |
| A download from the BAG often lost its end. After three such attempts the installation gave up, on 29 December in a run of the notebook on Windows. The library behind it asks the server to close the connection after its answer. Of ten downloads of the list of 1 July 2026 (12.9 MB) that asked for it, six ended short, of ten that did not, none. | The request no longer asks for it. A cut download cannot be continued, because the server answers with the whole file again: each of the three attempts still begins anew, and a file counts only with its SHA-256. | `test_missing_originals.py`: `test_the_server_is_not_asked_to_close_the_connection_…` |

Three tests of the judge runner turn red on a machine that stands still for a moment, because their clock was a hundred times as fast as the wall. One of them did in CI on 29 December, the other two when the pause was simulated. The clock moves only while the runner sleeps now. The runner itself is unchanged.

The ten downloads each way were made from a machine in the cloud. On the author's Mac the same two commands were run in pairs later that day, and both ways brought the whole file every time. So the fault depends on the connection, and the request without the header is right for both.

One independent read-only review by `gpt-6.3-astra` (effort `ultra`) read this follow-up and named one point of the highest class, six of the second and one of the third. The one of the highest class: an item of a numbered list in a test section could pass for the next chapter, in an invented text; no commentary has that form.
The one recheck read the corrections alone and named five points of the second class. All thirteen are corrected, each with a test that failed before. **No reviewer has read the corrections of those last five.**

### The training records

[Issue #257](https://github.com/erhanuenlue/tarifhub/issues/257) names four causes of wrong labels in the code behind the training data of the LoRA experiment, and one rule for the next build. `tools/commentary_rag/extractor_records.py` is that build.
It stands beside the one [data set V2](2026-12-23-z3-dataset-v2.md) and its predecessor were made with. The four scripts of that one, the split, the marks, the data sets, the adapters and every number stay as they are and can still be rebuilt.

| What was wrong in the records | What the new build does |
| --- | --- |
| A sentence that runs over the end of a page ended at the page number. | It reads a commentary as one text, without the printed page numbers and the footnote links. |
| Where the number of a heading stood on a line of its own, the sentence before it and the next section became one sentence. | Such a line begins a section, if its number goes on with the count. The report names every heading that the text or the contents page has alone. |
| Only the German sheet of the list was compared, so a text changed in Italian alone counted as unchanged. | It compares all three sheets, and the record says in which languages the text changed. The amendment documents are German and print no such change, so it needs none. |
| A new position was missed where the amendment document prints column heads before its code. | It knows these heads. |
| A reason in the sentence became the label, also where it explains an earlier decision. | It looks at the date the statement names beside the reason. If that lies before the edition, the reason is set aside and marked for the author to judge. |
| Some reasons carry no word such as «da» or «weil», and the rule did not see them. | A statement that the old text is «nicht korrekt» or «nicht gebräuchlich», or that something could not be done and a decision follows, is a reason too. |
| The counts read every sentence and looked at its role afterwards. | It drops the sections of the test families before it cuts a sentence. The old build missed headings longer than a line, so the text behind them stands under the section before. A test section therefore reaches to the next heading the split knows, or to the next chapter. If the headings of such a commentary are not those of its contents page, nothing of it is cut. The title there also tells a chapter from the item of a list. |

`test_extractor_records.py` builds one invented edition with both builds and shows the wrong record beside the right one. On the 132 training and development rows the author judged by hand, counted by the build with the 53 documents of `inputs.json`:

| | Rows wrong in the old build | Wrong in the new build |
| --- | --- | --- |
| Sentence joined over a page or a heading | 17, 18, 22, 23 | none |
| Kind of change | 98, 101, 130, 131, 132 | none |
| Reason that explains an earlier decision | 83, 93 | none |
| Reason the rule did not see | 5, 6, 115, 116, 130, 131, 132 | none |
| Reason that is none of this change, for another cause than its date | 97 | 97, 98 |

The first line counts the rows the author corrected or discarded for the join. Rows 15, 16, 59, 60, 65 and 93 stood in a joined sentence as well, with the right kind of change. The build looks for the footer of a page and the number of a heading inside every sentence: in the old build this finds these ten rows and no other of the 132, in the new one no sentence at all.

Rows 97 and 98 stand in one sentence. Its clause with «um» says what a treatment is for, not why the position changed. The old build did not read row 98 as a change, so it had no reason there.

**The count.** A record is one sentence and one position in it. The old build has 221 of training and development sentences, and the new build has a counterpart for each. In 158 the sentence is the same. In the other 63 it is cut in another way: a page number, a footnote or a heading stood in it, or it ran over a page. The labels are the same in 211 records and differ in 10:
in 8 a text changed in French or Italian alone, in 2 the amendment document of 1778.01 is read now. The reason differs in 20: 11 explain an earlier decision, 7 carry no word the old rule knows, and 2 belonged to the other part of a sentence that was cut wrongly. No difference is left without a cause.

**What the 53 documents showed.** The code was written before it had read them. Seven of their forms needed a correction, each with a test on invented text that failed first. What a reader of the records should know:

- The list of 1 January 2021 has a German sheet alone. For the edition of 1 February 2021 a change in French or Italian alone cannot be seen, and the report says so.
- The headings found are exactly those of the contents page, in every commentary that numbers them. The build compares them and says so.
- In the first run text of the test families would have stood under a heading the split does not know. The second check, on their positions, kept it out and said so, and the reach of a test section was corrected. The new records share no sequence of six words with the sentences the split gives to the test families, apart from wording other sentences have too. A program counted that and printed numbers alone.

On the commentary of 1 July 2026, which has no role in the split, all 178 records of the old build have the same labels in the new one. One of its sentences no longer ends with the footer of its page, and one sentence is there that the old build
had taken for a table of contents, because it holds the word «Inhaltsverzeichnis».

These records are no data set yet. Other cuts give other sentences, so they need a split version and marks of their own before anything is trained on them. No adapter was trained, and the result of the experiment does not change.

## Not repaired here

The training data of the LoRA experiment were corrected by hand on 23 December, and the code still derives the old labels
([issue #257](https://github.com/erhanuenlue/tarifhub/issues/257)). This touches files a freeze holds and has no effect on the product. It gets a pull request of its own.

Added 29 December 2026: that is this follow-up, and no frozen file changes ([the training records](#the-training-records)).

## Repeat

The tests need no key and no original. The count of the signs needs the checked originals:

```bash
scripts/analyst python docs/evidence/2026-12-29-known-faults-repaired/marked_signs.py
```

For the state before, run the same script in a worktree of commit cc96e0c7.

The cut downloads show with curl, which says how many bytes arrived. Each way a few times, the second line is what the code sends now:

```bash
LIST='https://www.bag.admin.ch/dam/de/sd-web/LYXFfIIii4hE/Analysenliste%20per%201.%20Juli%202026.pdf'
curl -sS --http1.1 -H 'Connection: close' -o /dev/null -w '%{size_download} of 12913141\n' "$LIST"
curl -sS --http1.1 -o /dev/null -w '%{size_download} of 12913141\n' "$LIST"
```
