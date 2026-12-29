# Way of the project and lessons

<!-- page-navigation-top:start -->

Previous: [Research on the open problems](method/research-on-open-problems.md) · [Contents](index.md)

<!-- page-navigation-top:end -->

This page tells how the project got from a first search to a pipeline whose AI steps are measured one by one, and to an answer built by code. It gives numbers, turning points and lessons.

## What this page covers

The Swiss Federal Office of Public Health (BAG) publishes a list of laboratory tests, each with a position number and a tariff, and a commentary on its changes. The project answers what changed for a position and why. A model finds and drafts, code and other models check each statement, and code builds the valid answer. The main page `/change-analyst` shows these steps side by side; the product page holds the whole answer built by code, and on a comparison page a model writes it. The main page came on 28 December, after the account below ends; until then the product page stood at that address.

The project builds on the inherited base (commit 530f850), described in [chapter 2, "Inherited base"](architecture/02-constraints-and-boundary.md#inherited-base). This account ends with commit e493352e of 27 December 2026. The page [CAS AI Engineering: the steps of the project work](agents/cas-ai-engineering.md) lists the pull requests, with its date.

## How the work was done

The rules stand in [`AGENTS.md`](../AGENTS.md). In a coding session a language model takes one ticket on its own branch, writes the code, runs tests and checks, and lands the change. Where a rule asks for it, an independent reviewer, also a model, reads it before that. The author admits sources, approves sentences, judges answers and starts protected evaluations.

A review by a model is no audit by a person. Nearly all [verdicts](evidence/human-ratings.md) are the author's own; a second person rated the 20 reference answers of the frozen questions, 20 more and 20 with a planted error. On 15 December a [wrongly attributed statement](evidence/2026-12-15-passages.md#result-in-short) was released in 6 of 6 runs with the local model. The independent review had missed it; it came to light when the author asked, and was then corrected.

## The work in numbers

Counted from the inherited base (commit 530f850) to commit e493352e of 27 December 2026 with [`tools/journey_numbers.py`](../tools/journey_numbers.py), which writes [`tools/journey_numbers.json`](../tools/journey_numbers.json) and draws both charts. What landed later is not in them.

| What | Number | How it was counted |
|---|---|---|
| Pull requests landed | 142, 119 of them from 30 November on | Changes merged into the main line. |
| Lines of code | 121,585 (base: 14,821) | All lines of program files, blank lines and comments included; no generated, third-party or working material. |
| Lines of tests | 103,984 (base: 10,057) | The same for test files. |
| Lines of documentation | 62,559 (base: 5,226) | The same for Markdown, rating sheets included. |
| Recorded runs of the answer paths | 551: 450 of a change brief with its answer, 84 of the agent's search, 17 of a model's ordering | Different run numbers in evidence files and notebooks. |
| Issues | 85 opened, 41 closed, 44 still open | Opened in this period; each holds a defect, a gap or a task. |
| Coding sessions | at least 203 since 27 November | A session counts once a model has answered in it. |
| Their running time | at least 297 hours since 27 November | The steps between two messages, added up. A step of more than 15 minutes counts as a pause; a shorter wait for the author is in it. |
| Tokens (pieces of text) the models read in them | at least 206 million new ones and 10,366 million read again, since 27 November | Once per answer. At each step a model reads the conversation so far again, so the second number is that large. |

A closed issue is not always a repaired defect: some end as a documented limit, such as [#214](adr/030-change-analyst-api.md). An open one is not always a defect either: it can be a task for later, and the number does not say how serious it is.

![Work per week: 142 pull requests in all, 119 from 30 November 2026 on; since 27 November at least 203 coding sessions, 297 hours, 206 million new tokens and 10,366 million read again](diagrams/journey-weeks.svg)

![Lines, inherited base and 27 December 2026: code 14,821, 121,585; tests 10,057, 103,984; documentation 5,226, 62,559](diagrams/journey-lines.svg)

The sessions are counted from 27 November, because older transcripts are deleted. Another 23 ran in other copies of the repository or in folders Git no longer lists. They are missing, so by their rules these three numbers are minimum numbers. Sessions that ran side by side each count in full, and a model works while nobody watches, so the hours are no working time of the author.

Not counted are the tokens the models wrote, because the transcripts hold only a placeholder for them, the planning conversations and the independent reviewer's runs. The recorded runs leave out the evaluation of the frozen questions, the LoRA trainings, the model judges' calls and any unrecorded run.

Many tokens, many lines and many tests prove no quality. What the product can do is measured in [chapter 10](architecture/10-quality-and-evaluation.md).

## Turning points

### An agent may search again

On 15 November [all 5 missing required statements](evidence/2026-11-15-commentary-generation.md#human-review-completed-2026-11-15), of 19 in all, belonged to one development case; its evidence lay behind the five passages the model had received. So an agent, a model that may search again, was built, within limits set by code ([ADR-026](adr/026-commentary-evidence-search.md)). By 22 November it had a full yes in [5 of 5 main cases](evidence/human-ratings.md#3-drei-suchvarianten-in-phase-3-verblindet-21-und-22-november-2026), a plain search with ten passages in 4. With one run per case and one rater, plain search stayed the recommendation.

### An extension without a gain

The agent then had to state which parts of a question were covered. In one run, rated on 29 November, it solved [18 of 19 development cases](evidence/human-ratings.md#4-drei-suchvarianten-in-phase-4-verblindet-25-und-29-november-2026), and so did both other variants. The author closed this as exploratory, not adopted ([ADR-027](adr/027-coverage-decision.md)).

### A training that is not decidable

LoRA trains a small addition to a model, here for Qwen3-4B to extract changes from sentences. Three additions of [2 December](evidence/2026-12-03-z3-change-extractor.md) named the changed position in 2, 0 and 1 of 17 development entries; three of [23 December](evidence/2026-12-23-z3-dataset-v2.md), after the author had checked every label, in 0, 7 and 10, the last with one false entry. By the rule fixed before the second training the comparison is not decidable: one of the three got worse. The author [decided against a further run](method/research-on-open-problems.md) before the submission.

### One judge of four

On 9 and 10 December four models judged another model's 60 answers to 20 frozen questions. The judges are measured against the author's ratings of 20 of them; one, `gpt-6.2-astra`, met the thresholds, with a kappa (agreement beyond chance) of 0.69 ([ADR-036](adr/036-evaluation-data-and-judges.md)). On 26 December a specialist with tariff experience [rated the same 20 answers blind](evidence/2026-12-26-second-rating/README.md): 14 of 20 verdicts are the same, Cohen's kappa 0.45. Against the specialist that judge has 0.36.

### Code builds the answer

On 15 December the author decided to show [only statements that the checks confirm](evidence/2026-12-15-verify-display.md). On 19 December he found [35 of 71 released statements](evidence/human-ratings.md#14-71-freigegebene-aussagen-bogen-zu-paar-b-19-dezember-2026) not fully supported: development questions, one reader, withheld statements not judged. Most lacked a clear link to the position asked about, which the checking models had not been told. He decided that code builds the answer, from official values and sentences he approves one by one ([ADR-037](adr/037-evidence-answer.md)).

### Simple search stays the default

On 21 December [the shown answer stayed the same](evidence/2026-12-21-search-ways/README.md) in 36 of 36 agent runs on six prepared questions. Where passages were missing, the agent found more evidence for the shown sentences in 9 of 9 runs with `claude-opus-5-5`, in 0 of 9 with Qwen3-4B. Claude also read more passages; given as many, the simple search closes 22 of the 27 gaps that Claude closed 25 of. By a rule fixed beforehand simple search stays the default.

### Supported, complete, useful

On 21 December the author judged six answers: all 27 units with a source were supported and 6 of 6 answers useful, but [only 3 of 6 complete](evidence/human-ratings.md#21-einfache-suche-und-agent-21-dezember-2026). On 23 December the page still called position 1368.00 «Vollständig geprüft» (completely checked), although 11 of the 20 whole sentences of the commentary's section 2.5 had [never been put before him](evidence/2026-12-23-section-2-5.md) for it. After that he judged two of these answers three times the same day, the one on 1368.00 and the one on 4700.00 together with 1368.00:

| What had changed before | Complete | Useful |
|---|---|---|
| He had decided on the missing sentences; six more were shown | [2 of 2](evidence/human-ratings.md#nach-den-entscheiden-zu-abschnitt-25) | 2 of 2 |
| Two further sentences were shown | 2 of 2 | [0 of 2](evidence/human-ratings.md#nach-dem-zweiten-entscheid-zu-z48-und-z53) |
| The same sentences, now with the result first | 2 of 2 | [2 of 2](evidence/human-ratings.md#nach-dem-umbau-der-antwort) |

So an answer can say everything and still leave the reader to pick out the result. On 25 December ten answers of a sample chosen on purpose, 5 of 20 and 5 of 5 not shown before, lacked two sentences of the BAG; after the correction he found [no gap in these ten any more](evidence/human-ratings.md#die-antworten-des-produkts).

These are few answers and no series. One person judged them, who knew the changes and had approved the sentences himself; nothing follows for all 174 answers.

### A larger local model, every changed position

The local model runs on the author's own computer. On 15 December the project kept the small Qwen3-4B for a reason that was [already out of date](adr/033-local-models.md): the two points it held against the larger Qwen3.5-9B had been settled the day before. On 24 December the author decided to change to the larger one if it held [four limits fixed beforehand](evidence/2026-12-24-local-model-switch.md), on valid answers, time, memory and unchanged answers on the product page. It held all four; a start with the model not yet loaded and the time with the second check were not tested there.

That second check, on the comparison page, can only hold statements back. With the larger model it failed one of its rules: of 7 partly supported statements it let through 2, 1 and 2 in three passes, where one is allowed. It stays on, as he had fixed before. Which of the two models writes better supported statements was not compared.

The same day the built answers grew from 4 positions to [all 174](evidence/2026-12-24-all-changed-positions.md) that differ between the workbooks of 1 January and 1 July 2026.

## Case study of an input error

Qwen3-4B, then the local model, wrote that the link between 4700.00 and 1368.00 is not documented, beside the passage documenting it: 8 times in 5 of 7 answers to two questions. A line naming such passages was added to the input. Same model, same questions: [0 times in 7 answers](evidence/2026-12-14-local-answer-input.md#result-in-short).

Of four questions the line was not built on, its first version applied to three: denials fell from 3 to 0, but statements false in a detail rose from 2 to 6. The version that was kept quotes whole sentences only.

The larger Qwen3.5-9B did not make this error even without the line, so the input as the cause is an interpretation. This was a development measurement, one Mac, one pair of editions; the session that wrote the change read the answers.

Code builds the line only between two positions named in the question ([`tools/commentary_rag/product_evidence.py`](../tools/commentary_rag/product_evidence.py)). Asked about 4700.00 alone, Qwen3-4B still denied the link in its one answer. On 24 December, asked again, it denied the link in 0 of 7 answers on two or more positions and again in its one answer on 4700.00 alone; Qwen3.5-9B in [none of its eight](evidence/2026-12-24-local-model-switch/session-reading.json). A session, not the author, read these, model hidden. All this concerns the comparison page.

## Challenges

- **Statements of a model were often not fully supported.** Of 45 statements of Qwen3.5-9B, 36 that the source check had released and 9 others, the author [objected to 12](evidence/human-ratings.md#31-45-aussagen-des-neuen-lokalen-modells-blatt-45-24-dezember-2026) on 24 December, 11 of them as [partly supported](evidence/2026-12-24-local-model-switch/blind-sheet.md): the core holds, but an essential detail is missing, sharpened or tied to the wrong thing.
- **The models that check had to be checked themselves.** Against the whole commentary the author found [3 of 25 shown statements](evidence/human-ratings.md#10-25-gezeigte-aussagen-bogen-s4-15-dezember-2026) partly supported on 15 December; both checking models had confirmed all three.
- **Suitable training material was scarce.** The LoRA comparison rests on [17 development entries](evidence/2026-12-23-z3-dataset-v2.md), all of one kind of change.

## Lessons

- **Official documents can differ from each other.** For six positions [the files of the BAG disagreed](evidence/2026-12-24-all-changed-positions.md#six-positions-whose-files-disagree) on the number of a law, SR 11.11 in one, SR 811.11 in another. So a statement names its file with the page or cell.
- **A quote that is right word for word can still mislead.** A sentence that names 1474.10 begins with «Sie» (it) and [means 1779.00](evidence/2026-12-24-all-changed-positions/freigabe-urteil-erhan.json). At 1012.00 and 1745.00 a sentence that only describes the change stood under «Grund der Änderung» (reason for the change), approved so by the author on 20 December, [corrected on 24 December](evidence/2026-12-24-all-changed-positions.md#one-sentence-he-reads-differently-now).
- **Check a correction on questions it was not built on.** There the first version of the case study's line brought [more statements false in a detail](evidence/2026-12-14-local-answer-input.md#step-b-four-questions-the-line-was-not-built-on).
- **Supported does not mean complete, and complete does not mean useful.** On 23 December [0 of 2 complete answers](evidence/human-ratings.md#nach-dem-zweiten-entscheid-zu-z48-und-z53) were useful.
- **A verdict also depends on who reads.** Two people gave the same verdict on [14 of 20 answers](evidence/2026-12-26-second-rating/README.md).
- **Check the reason for a decision against the measurements.** That of 15 December was out of date when written ([ADR-033](adr/033-local-models.md)).

<!-- page-navigation-end:start -->

Previous: [Research on the open problems](method/research-on-open-problems.md) · [Contents](index.md)

<!-- page-navigation-end:end -->
