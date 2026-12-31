# Search with a context line: does it find the right passage earlier?

**With a line that a model wrote in front of each passage, fewer passages had to be read than with today's search in 25 of 59 questions and more in 7, and fewer than with a heading that code sets for free in 19 and more in 10; by the rule fixed before the run both advantages are shown (p 0.0002 and p 0.0320).**

*Note of 30 December 2026: the rule counts each question alone, and several are linked by a shared passage in any of their evidence selections. [Recounted afterwards](2026-12-29-logic-check.md#recounted-afterwards-nachträglich) with such questions as one, the advantage over today's search holds (p 0.001) and the one over the heading does not (p 0.079). The rule and its result stay as they are.*

| | |
|---|---|
| Question B1 | Does a line that a model wrote in front of each passage help against today's search? K against T |
| Question B2 | Does it help against a heading that code puts in front for free? K against U |
| Material | 106 passages of nine editions of the BAG commentary, ranked by the product's own search, unchanged |
| Unit | One question: how many passages must be read, from the top, until everything needed is there; more than 30 counts as 30 |
| Questions | 59 of 60 count; Erhan alone judged which sentences an answer needs |
| Rule | [rule.md](2026-12-29-context-search/rule.md), with the SHA-256 of every file that decides a number; last changed in commit `5d69927b`, on GitHub before the questions were in the repository. The commits named on this page are those of pull request #294; main holds them as one |
| Run | Once, on 29 December 2026, 08:41 to 08:42; every ranking is [stored](2026-12-29-context-search/rankings.json), every number counted from it ([score.py](2026-12-29-context-search/score.py), [results.json](2026-12-29-context-search/results.json)) |
| Page and programs | [experiments/context-search](../../experiments/context-search/README.md) |

A passage taken out of its document often does not say what it is about. In this experiment a model reads a whole commentary once and writes one line per passage that says where it belongs. The search reads the line and the passage; a reader is only ever shown the original. The method is Contextual Retrieval, published by Anthropic in September 2024. The product, its index and its answers did not change.

*Correction, 31 December 2026. The model gets the whole commentary with each passage, one request per passage. This also corrects “once” in the [frozen rule](2026-12-29-context-search/rule.md). A click on the experiment page shows the line and the original passage. Only the original counts as evidence.*

By starting this work on 28 December 2026 Erhan admitted the commentary of 1 August 2022 for this experiment only, not for the product's index.

## The two comparisons

| Comparison | Fewer passages with the first | Same | More | p | By the rule |
|---|---:|---:|---:|---:|---|
| B1: K against T | 25 | 27 | 7 | 0.0002 | shown, fewer passages with the line |
| B2: K against U | 19 | 30 | 10 | 0.0320 | shown, fewer passages with the line |
| U against T | 24 | 26 | 9 | no test | described only |

"Shown" means p below 0.05 in the exact two-sided Wilcoxon signed-rank test for pairs. B2 was tested because B1 was shown. The value of B2 lies close to the threshold.

| Search | Passages to read, mean | Median | Complete in the first 5 | Complete in the first 10 |
|---|---:|---:|---:|---:|
| T, today's search | 8.64 | 4 | 35 of 59 | 40 of 59 |
| U, heading by code | 6.64 | 3 | 39 of 59 | 46 of 59 |
| K, context line | 5.32 | 2 | 44 of 59 | 50 of 59 |

"Today" (T) means today's ranking method asked across nine commentaries. The product's page asks within one edition, where 73 of 76 questions were complete in the first five passages on 25 December 2026 ([search questions, in German](2026-12-25-search-questions/README.md)). T here is the harder task and says nothing against the page.

## Where the questions come from

A model that never saw a context line proposed 45 questions; Erhan took 34 unchanged, reworded 10 and struck 1. He wrote the other 15 himself, in everyday words. For each he ticked the sentences an answer needs, in one or two alternative selections: 143 ticks in all. His [export](2026-12-29-context-search/export.json) was committed alone and unchanged as `b4d9a251`, before the run.

The struck question is `f31`: Erhan found no answer to it in the commentary, so it is not measured, stays in the export as it is and is kept as a case for a later test of a model that writes answers.

The export carries one time per question, all within ten minutes on the evening of 28 December 2026. What the sheet records with them is not established. That evening lies before the freeze, so the order that can be proven is this one: the lines, the instructions and the rule were on GitHub before the questions were in the repository, and the session that wrote them did not have the questions.

## Per kind and origin of the question

Counts only, no test. The 15 questions Erhan wrote are the 15 of the kind `alltag`, so these two rows are the same questions.

| Questions of the kind or origin | Questions | Mean: T / U / K | Median: T / U / K | Complete in the first 5: T / U / K | In the first 10: T / U / K | K against T: fewer / same / more | K against U: fewer / same / more | U against T: fewer / same / more |
|---|---:|---|---|---|---|---|---|---|
| everyday words (`alltag`) | 15 | 8.87 / 6.60 / 3.87 | 4 / 3 / 2 | 9 / 10 / 11 | 9 / 11 / 13 | 7 / 5 / 3 | 7 / 5 / 3 | 5 / 7 / 3 |
| rejected, not paid, or only under a condition (`abgelehnt`) | 12 | 3.17 / 3.58 / 2.00 | 2 / 2 / 2 | 10 / 10 / 11 | 11 / 11 / 12 | 4 / 7 / 1 | 4 / 7 / 1 | 3 / 6 / 3 |
| a point in time (`zeit`) | 15 | 5.40 / 3.07 / 2.27 | 1 / 1 / 1 | 11 / 11 / 14 | 12 / 15 / 15 | 5 / 10 / 0 | 4 / 9 / 2 | 6 / 8 / 1 |
| over several editions (`verlauf`) | 17 | 15.18 / 12.00 / 11.65 | 17 / 6 / 6 | 5 / 8 / 8 | 8 / 9 / 10 | 9 / 5 / 3 | 4 / 9 / 4 | 10 / 5 / 2 |
| proposed by a model | 44 | 8.57 / 6.66 / 5.82 | 4 / 3 / 2 | 26 / 29 / 33 | 31 / 35 / 37 | 18 / 22 / 4 | 12 / 25 / 7 | 19 / 19 / 6 |
| written by Erhan | 15 | 8.87 / 6.60 / 3.87 | 4 / 3 / 2 | 9 / 10 / 11 | 9 / 11 / 13 | 7 / 5 / 3 | 7 / 5 / 3 | 5 / 7 / 3 |
| without questions that resemble each other | 26 | 4.88 / 4.81 / 3.88 | 2 / 2 / 2 | 19 / 21 / 22 | 23 / 22 / 23 | 8 / 14 / 4 | 7 / 16 / 3 | 7 / 15 / 4 |

For the last row the questions were taken in the order of the sheet, and one was kept only if no section of any of its selections belonged to a question kept before.

## Described only

Counts only, no test, and no conclusion is drawn from them. "e5 alone" leaves out the word search (BM25) and ranks by the embedding only.

| Search | Mean | Median | Complete in the first 5 | In the first 10 | Against T: fewer / same / more | Against K: fewer / same / more |
|---|---:|---:|---:|---:|---|---|
| T with e5 alone | 7.27 | 3 | 39 of 59 | 46 of 59 | 20 / 28 / 11 | 10 / 27 / 22 |
| U with e5 alone | 4.80 | 2 | 49 of 59 | 53 of 59 | 26 / 26 / 7 | 15 / 29 / 15 |
| K with e5 alone | 4.76 | 2 | 47 of 59 | 54 of 59 | 25 / 26 / 8 | 14 / 35 / 10 |
| K with the lines of the wording Anthropic published, with "Answer in German." added | 5.58 | 3 | 41 of 59 | 50 of 59 | 25 / 26 / 8 | 10 / 29 / 20 |
| K with the lines of the local model | 6.14 | 3 | 42 of 59 | 49 of 59 | 24 / 27 / 8 | 13 / 29 / 17 |
| counter-check: every passage carries the line of another passage | 12.41 | 8 | 23 of 59 | 35 of 59 | 7 / 13 / 39 | 1 / 12 / 46 |
| T with a filter in code for a date in the question | 8.83 | 4 | 34 of 59 | 42 of 59 | 5 / 49 / 5 | 8 / 24 / 27 |

## Two examples

**Helped: `f13`, more than 30 passages against 1.** The question asks in which cases the genotyping of the coronavirus could be billed before July 2023. The one passage it needs speaks of "Position 3188.00", "Reinfektion" and "SARS-CoV2-Infektion" and holds neither the word "Genotypisierung" nor the edition. Its line names both. Today's search has it at place 60, the search with the heading at 3, the search with the line at 1.

**Hurt: `f38`, 17 passages against more than 30.** The question asks which references to laws and ordinances were corrected in 2022 and 2026 and needs four passages. One of them is a short note on the Epidemics Act for two positions on Helicobacter. Its line is mostly about that test and names the reference to the law only at its end. The passage falls from place 17 to place 50.

The page opens with neither of them but with the question whose gain is the median of those that gained (`f42`, 10 passages against 3), and it lists the seven questions that got worse as a group of their own.

## Described afterwards

This section was decided after the sheet was complete and before any arm had ranked its questions. It is not part of the rule. A script of its own, [afterwards.py](2026-12-29-context-search/afterwards.py), counts it from the stored rankings, the export and `places.json` ([afterwards.json](2026-12-29-context-search/afterwards.json)). It splits the counted questions into two groups by the export alone:

- **Needs several editions:** every selection of the question holds sentences from more than one edition.
- **One edition is enough:** all others. None of them also has a selection across editions.

| Group | Questions | Mean: T / U / K | Median: T / U / K | Complete in the first 5: T / U / K | In the first 10: T / U / K | K against T: fewer / same / more | K against U: fewer / same / more |
|---|---:|---|---|---|---|---|---|
| Needs several editions | 17 | 15.18 / 12.00 / 11.65 | 17 / 6 / 6 | 5 / 8 / 8 | 8 / 9 / 10 | 9 / 5 / 3 | 4 / 9 / 4 |
| One edition is enough | 42 | 6.00 / 4.48 / 2.76 | 2 / 2 / 2 | 30 / 31 / 36 | 32 / 37 / 40 | 16 / 22 / 4 | 15 / 21 / 6 |

The split is defined differently from the kind `verlauf`, which is a label on the sheet. On these 59 questions the two agree everywhere: the first group is exactly the 17 counted questions of that kind, and there is no question where they differ.

## The lines

| Lines | Passages with a line | Asked twice | Words | Tokens: input, cache written, cache read, output | Time | Cost |
|---|---:|---:|---|---|---:|---:|
| [our instruction](2026-12-29-context-search/lines-ours.json), `claude-opus-5-6` with effort medium | 106 of 106 | 0 | 40 to 59 | 38,971 / 41,706 / 648,757 / 23,258 | 277 s | USD 0.96 |
| [the wording Anthropic published](2026-12-29-context-search/lines-published.json), with "Answer in German." added, same model | 106 of 106 | 0 | 50 to 107 | 47,557 / 37,728 / 605,883 / 29,712 | 322 s | USD 1.09 |
| [our instruction, the local model](2026-12-29-context-search/lines-local.json) `qwen3:4b-instruct-2507-q4_K_M` | 105 of 106 | 1 | 19 to 54 | 501,131 / none / none / 10,625 | 668 s | none |

The cost is calculated from the tokens and the list prices of 28 December 2026; it is no invoice.

**One passage has no line of the local model.** It is `2026-07-01/p4/s2.4/4`, a piece of a long list of position numbers. In both attempts the model copied 50 position numbers into its line. With the passage that makes 541 and 538 tokens, and multilingual-e5 reads at most 512; it would have cut off the end without a word. By the rule a line is asked for twice at most and never corrected by hand, so the search reads this passage alone in the arm with the local lines. That arm is described only and decides nothing.

Code compared every line with its commentary. One line names a position number that stands nowhere in it: the local model wrote 3101.10 for `2023-03-01/p3/s2/1`. It stays, because a line only steers the search and nobody is shown it as evidence.

The session that built this (a model, not Erhan) read twenty lines beside their passages. They were right in what they name. One holds a word the commentary does not have: the line of `2026-07-01/p6/s2.5/2` calls everyday words «Fersenbluttest-ähnlich». It stays for the same reason.

## What was checked

- Before the freeze: today's arm gives the stored rankings of 25 December 2026 in 79 of 79 questions ([december-check.json](../../experiments/context-search/data/december-check.json)).
- Before the freeze: the choice between the two instructions was a tie on 48 development questions, 178 passages each, so ours became K by the rule ([choice.json](../../experiments/context-search/data/choice.json)). T, U and K were not compared there.
- The runner reads every frozen file once and computes from these bytes only. It refuses if one of them, the commit, the working tree or a file of the embedding model is not what rule.md froze, before the run and once more before anything is stored.
- It asks the GitHub API whether the commit that froze the rule is in this repository, and stops if there is no answer.
- After the run: `score.py` and `afterwards.py` give the stored files again, the page shows for all 59 questions the numbers of `results.json`, and every row of the tables of results above is compared with these files by a test.
- Main was merged into the branch after the run. No frozen file changed with it, so the result stands for the search as it is on main today.

## Limits

- Erhan is the only judge, and he builds the system.
- A model proposed 45 of the 60 questions, and he saw the sections it drew them from, so other places that would answer too may be missing. He wrote the other 15 with a section in front of him, so they may borrow its words.
- A part of the gain can come from everyday words in the lines that the official text lacks. That is wanted, but it is a synonym effect and not an understanding of the document.
- The kinds of question were chosen where today's search leaves room, and our instruction names what they need (edition, rejection, everyday words). The result holds for this mix and not for average use.
- Many questions share a section with another one. Of the 59, 26 remain if each section is used once; the rule asks for their counts, not for a test.
- The headings rest on section borders corrected by hand (the product's heading reader finds none in two of the nine commentaries), so U is somewhat favoured.
- 106 passages are few, and p for B2 is close to the threshold.
- The measure, the cap at 30 and the order of the tests were fixed after a trial on 48 development questions, in which T, U and K had been compared with other lines. The numbers of that trial are no evidence.
- Only the finding is measured, not an answer. One language, one kind of document.

## Independent review

Codex (`gpt-6.3-astra`, effort ultra, read-only) reviewed the programs and the rule before the questions were in the repository. The review of the first freeze (`26025a58`) found no P1, six P2 and two P3; all were corrected, the programs with tests that failed first, a label on the page in the browser. The recheck left two P2 and one P3, which were closed on Erhan's word (`7bebaec8`). A check of only that change found one P1, two P2 and one P3, the P1 being that the count read `wilcoxon.py` a second time past the checked bytes. All four were corrected with tests in `5d69927b`; that last correction was not reviewed again. One finding concerned a described arm: the date filter of T read only the year of a date like 2026-07-01. No ranking had been made with it yet.

## Count it again

```bash
python3 docs/evidence/2026-12-29-context-search/score.py
python3 docs/evidence/2026-12-29-context-search/afterwards.py
```

Both need only Python and end with 1 if a number differs. A new run is refused, because one is stored.
