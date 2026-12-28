# The rule, fixed before the questions are in

This file was committed before the judged questions existed in this repository. Nothing in it changes afterwards. The runner (`experiments/context-search/run.py`) reads an export only if every file listed at the end is unchanged, the working tree is clean and the commit of this file is on GitHub.

## The two questions

A passage taken out of its document often does not say what it is about. A model reads the whole commentary once and writes one line per passage that says where it belongs. The search reads the line and the passage.

- **B1:** does the line help against today's search? K against T.
- **B2:** does it help against a heading that code puts in front for free? K against U. In other words: does this need a model at all?

## The arms

Every arm ranks all 106 passages of nine editions of the BAG commentary for the question alone. Nothing is said to the search about the edition. The passages, BM25, multilingual-e5, the fusion by rank and all constants are the product's (`tools/commentary_rag/retrieval.py`); what differs is the text that BM25 and e5 read.

- **T, today:** the passage.
- **U, heading:** the heading of `headings.json`, a blank, the passage.
- **K, context line:** the line, a blank, the passage.

"Today" means today's ranking method asked across nine commentaries. The product's page asks within one edition, where 73 of 76 questions were complete in the first five passages on 25 December 2026.

Described only, without a test:

- T-e5, U-e5, K-e5: T, U and K with e5 alone.
- K-other: K with the lines of the other instruction.
- K-local: K with lines of the local model qwen3:4b-instruct-2507-q4_K_M, written with the instruction of K. A passage whose line failed the check twice goes without a line. This arm exists only if its file of lines is in the list at the end.
- K-swapped: a counter-check in which every passage carries the line of another passage, drawn once with seed 20261228; none keeps its own.
- T-dates: T with a filter in plain code. A year named in the question, or a month and a year, restricts the editions. Two different years, none, or a date without an edition restrict nothing. A needed passage outside the restriction counts as 30.

## The lines

Written by claude-opus-5-6 with effort medium, one request per passage, for two instructions: ours (`line-instruction.txt`, as the system prompt) and the wording Anthropic published in September 2024 (`published-instruction.txt`, unchanged, with the one addition "Answer in German."). Code checks each line: one paragraph, not empty, finished, for our instruction at most 90 words, and line and passage together at most 512 tokens for e5. A line that fails is asked for once more, no other line is asked for twice, none is corrected by hand.

## The one choice on the development questions

48 development questions, written by a model and judged by nobody, were ranked with the lines of both instructions. The instruction with the lower mean of the number below became K, on a tie ours; `choice.json` holds the result. Nothing else was chosen there, and T, U and K were not compared there again. There the two sums were equal, 178 passages for each instruction, so ours became K by the rule for a tie. The page shows these questions as practice material, each with both searches side by side, and says how many are found earlier, at the same place or later with the line; no number of it is evidence and nothing was chosen from it.

The measure, the cap at 30 and the order of the two tests were fixed after a trial on these 48 questions, in which T, U and K had been compared with other lines. The numbers of that trial are no evidence.

## The number

The unit is one question. The number is how many passages must be read, from the top, until everything needed is there:

- a sentence is there when all passages of one of its places (`places.json`) are read,
- a selection when all its sentences are,
- the question when one of its selections is.

More than 30 counts as 30.

A question counts if it is marked as finished, is not struck, has wording and has at least one selection with a sentence.

## The tests

B1 and B2 each use the Wilcoxon signed-rank test for pairs, exact, two-sided, zero differences left out (`wilcoxon.py`). "Shown" means p below 0.05. If B1 is shown, in either direction, B2 is tested; otherwise B2 is a hint only. The direction is named: that of the larger sum of ranks. With fewer than 30 questions nothing is tested, only described.

## Always beside it

- in how many questions K needs fewer passages, more, and the same number;
- mean and median, and how many questions are complete in the first 5 and the first 10;
- the same per kind of question, and for proposed and self-written questions apart;
- U against T with the same counts and no test;
- both comparisons once more without questions that resemble each other: in the order of the sheet, a question is kept if no section of any of its selections belongs to a question kept before (counts only).

Described arms get counts and no test.

## Limits

- Erhan is the only judge.
- A model proposed 45 of the 60 questions, and he saw the sections it drew them from, so other places that would answer too may be missing. He wrote the other 15 with a section in front of him, so they may borrow its words.
- A part of a gain can come from everyday words in the lines that the official text lacks. That is wanted, but it is a synonym effect and not an understanding of the document.
- The headings rest on section borders corrected by hand (the product's heading reader finds none in two of the nine commentaries), so U is somewhat favoured.
- 106 passages are few.
- The kinds of question were chosen where today's search leaves room, and our instruction names what they need (edition, rejection, everyday words). The result holds for this mix and not for average use.
- If B2 is not shown, that does not prove the heading as good: sixty questions show only a clear difference.
- Measure, cap and order of the tests were fixed after the trial named above.
- Only the finding is measured, not an answer.
- One language, one kind of document.

## The run

It runs once and stores the full ranking of every arm and question. No run is repeated for a nicer number. If a defect forces a second run, the first is kept and the change is named. `score.py` computes every number from the stored rankings, the export and `places.json`, without a model.

## What is frozen

multilingual-e5-large at revision `3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3`; the runner also compares the library versions and the device with those in `choice.json`. SHA-256 of every file that decides a number:

<!-- frozen files -->
```text
```
<!-- /frozen files -->
