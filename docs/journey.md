# Way of the project and lessons

This page tells how the project got from a first search to an answer built by code. It gives the work in numbers, the turning points and the lessons.

## What this page covers

The Swiss Federal Office of Public Health (BAG) publishes a list of laboratory tests, each with a position number and a tariff, and a commentary on its changes. The project answers what changed for a position and why. On its product page code builds the answer; on a comparison page a model writes it.

The project builds on the inherited base (commit 530f850), described in chapter 2, "Inherited base". This account ends with commit e493352e of 27 December 2026. The table of the pull requests, with its date, stands in the [project frame](agents/cas-ai-engineering.md).

## How the work was done

The rules stand in `AGENTS.md`. In a coding session a language model takes one ticket on its own branch, writes the code, runs tests and checks, and lands the change. Where a rule asks for it, an independent reviewer, also a model, reads it before. The author admits sources, approves sentences, judges answers and starts protected evaluations.

A review by a model is no audit by a person. Nearly all [verdicts](evidence/human-ratings.md) are the author's own; a second person rated the 20 reference answers of the frozen questions and 20 more. On 15 December a wrongly attributed statement was released in 6 of 6 runs with the local model. The independent review had missed it; it came to light when the author asked ([record](evidence/2026-12-15-passages.md#result-in-short)).

## The work in numbers

Counted from the inherited base (commit 530f850) to commit e493352e of 27 December 2026 with `tools/journey_numbers.py`, which writes `tools/journey_numbers.json` and draws both charts. What landed later is not in them.

| What | Number | How it was counted |
|---|---|---|
| Pull requests landed | 142, 119 of them from 30 November on | Changes merged into the main line. |
| Lines of code | 121,585 (base: 14,821) | All lines of program files, blank lines and comments included. |
| Lines of tests | 103,984 (base: 10,057) | The same for test files. |
| Lines of documentation | 62,559 (base: 5,226) | The same for Markdown files, rating sheets included. |
| Recorded runs of the answer paths | 551: 450 of a change brief with its answer, 84 of the agent's search, 17 of a model's ordering | Different run numbers in evidence files and notebooks. |
| Issues | 85 opened, 41 closed, 44 still open | Opened in this period; each holds a defect, a gap or a task. |

![Pull requests per week: 142 in all, 119 from 30 November 2026 on](diagrams/journey-weeks.svg)

![Lines at the inherited base and on 27 December 2026: code 14,821, 121,585; tests 10,057, 103,984; documentation 5,226, 62,559](diagrams/journey-lines.svg)

Coding sessions, their running time and the text they read are left out: older transcripts are deleted, and some sessions ran in folders the count does not reach. Also missing are the independent reviewer's runs, the evaluation of the frozen questions, the LoRA trainings, the model judges' calls and any unrecorded run.

Many lines and many tests prove no quality. What the product can do is measured in chapter 10.

## Turning points

### An agent may search again

On 15 November all 5 missing required statements belonged to one development case; its evidence lay behind the five passages the model had received ([review](evidence/2026-11-15-commentary-generation.md#human-review-completed-2026-11-15)). So an agent, a model that may search again, was built, within limits set by code ([ADR-026](adr/026-commentary-evidence-search.md)). By 22 November it had a full yes in 5 of 5 main cases, a plain search with ten passages in 4 ([entry 3](evidence/human-ratings.md#3-drei-suchvarianten-in-phase-3-verblindet-21-und-22-november-2026)). With one run per case and one rater, plain search stayed the recommendation.

### An extension without a gain

The agent then had to state which parts of a question were covered. In one run, rated on 29 November, it solved 18 of 19 development cases, and so did both other variants ([entry 4](evidence/human-ratings.md#4-drei-suchvarianten-in-phase-4-verblindet-25-und-29-november-2026)). The author closed this as exploratory, not adopted ([ADR-027](adr/027-coverage-decision.md)).

### A training that is not decidable

LoRA trains a small addition to a model, here for Qwen3-4B to extract changes from sentences. Three additions of [2 December](evidence/2026-12-03-z3-change-extractor.md) found 2, 0 and 1 of 17 development entries; three of [23 December](evidence/2026-12-23-z3-dataset-v2.md), after the author had checked every label, found 0, 7 and 10. By the rule fixed before the second training the comparison is not decidable: one of the three got worse. The author decided against a further run before the submission ([decision](method/research-on-open-problems.md)).

### One judge of four

From 8 to 11 December four models judged another model's answers to 20 frozen questions. The judges are measured against the author's ratings; one, `gpt-6.2-astra`, met the thresholds, with a kappa (agreement beyond chance) of 0.69 ([ADR-036](adr/036-evaluation-data-and-judges.md)). On 26 December a specialist with tariff experience rated the same 20 answers blind: 14 of 20 verdicts are the same, Cohen's kappa 0.45. Against the specialist that judge has 0.36 ([second rating](evidence/2026-12-26-second-rating/README.md)).

### Code builds the answer

On 15 December the author decided to show only statements that the checks confirm ([record](evidence/2026-12-15-verify-display.md)). On 19 December he found 35 of 71 released statements not fully supported ([entry 14](evidence/human-ratings.md#14-71-freigegebene-aussagen-bogen-zu-paar-b-19-dezember-2026)): development questions, one reader, withheld statements not judged. He decided that code builds the answer, from official values and sentences he approves one by one ([ADR-037](adr/037-evidence-answer.md)).

### Simple search stays the default

On 21 December the shown answer stayed the same in 36 of 36 agent runs on six prepared questions. Where passages were missing, the agent found further ones with `claude-opus-5-5` in 9 of 9 runs, with Qwen3-4B in 0 of 9. By a rule fixed beforehand simple search stays the default ([search ways](evidence/2026-12-21-search-ways/README.md)).

### Supported, complete, useful

On 21 December all 27 units with a source were supported and 6 of 6 answers useful, but only 3 of 6 complete ([entry 21](evidence/human-ratings.md#21-einfache-suche-und-agent-21-dezember-2026)). On 23 December the page still called position 1368.00 «Vollständig geprüft» (completely checked), although 11 of the 20 whole sentences of the commentary's section 2.5 had never been put before the author for it ([record](evidence/2026-12-23-section-2-5.md)). After he had decided on them, 2 of 2 answers were complete and useful ([entry 26](evidence/human-ratings.md#nach-den-entscheiden-zu-abschnitt-25)); with two more sentences 2 of 2 complete and 0 of 2 useful ([entry 27](evidence/human-ratings.md#nach-dem-zweiten-entscheid-zu-z48-und-z53)); with the result put first 2 of 2 both ([entry 28](evidence/human-ratings.md#nach-dem-umbau-der-antwort)). Six answers, then two of them, are no series. On 25 December ten answers of a sample chosen on purpose lacked two sentences of the BAG; after the correction he found no gap there any more ([entries 39, 40 and 42](evidence/human-ratings.md#die-antworten-des-produkts)). He alone judged, knew the changes and had approved the sentences; nothing follows for all 174 answers.

### A larger local model, and every changed position

The reason recorded on 15 December for keeping the local model Qwen3-4B was out of date when it was written ([ADR-033](adr/033-local-models.md)). On 24 December the author decided to change to Qwen3.5-9B if it held four limits fixed beforehand, and it did. The comparison page's second check, by another model, failed one of its rules with it and stays on, as he had fixed before; whose statements are better supported was not compared ([record](evidence/2026-12-24-local-model-switch.md)). The same day the built answers grew from 4 to all 174 changed positions ([record](evidence/2026-12-24-all-changed-positions.md)).

## Case study of an input error

Qwen3-4B, then the local model, wrote that the link between 4700.00 and 1368.00 is not documented, beside the passage documenting it: 8 times in 5 of 7 answers. One added input line names the passage. Same model, same questions: 0 times in 7 answers ([record of 14 December](evidence/2026-12-14-local-answer-input.md#result-in-short)).

Of four questions the line was not built on, it applied to three: denials fell from 3 to 0, but statements false in a detail rose from 2 to 6. The version that was kept quotes whole sentences only.

The larger Qwen3.5-9B did not make this error even without the line, so the input as the cause is an interpretation. This was a development measurement, one Mac, one pair of editions; the session that wrote the change read the answers.

Code builds the line only between two positions named in the question (`tools/commentary_rag/product_evidence.py`). Asked about 4700.00 alone, Qwen3-4B still denied the link in its one answer. On 24 December, asked again, it denied the link in 0 of 7 answers on two or more positions and again in its one answer on 4700.00 alone; Qwen3.5-9B in none of its eight ([reading per run](evidence/2026-12-24-local-model-switch/session-reading.json)). A session, not the author, read these, with the model hidden. All of it concerns the comparison page.

## Challenges

- **Statements of a model were often not fully supported.** Of 45 statements of Qwen3.5-9B the author objected to 12 on 24 December, 11 of them as partly supported: the core holds, but an essential detail is missing, sharpened or tied to the wrong thing ([entry 31](evidence/human-ratings.md#31-45-aussagen-des-neuen-lokalen-modells-blatt-45-24-dezember-2026), [definition](evidence/2026-12-24-local-model-switch/blind-sheet.md)).
- **The models that check had to be checked themselves.** On 15 December the author found 3 of 25 shown statements partly supported; both checking models had confirmed all three ([entry 10](evidence/human-ratings.md#10-25-gezeigte-aussagen-bogen-s4-15-dezember-2026)).
- **There was too little suitable material for training.** The LoRA comparison rests on 17 development entries, all of one kind of change ([data set](evidence/2026-12-23-z3-dataset-v2.md)).

## Lessons

- **Official documents can differ from each other.** For six positions the files of the BAG disagreed on the number of a law, SR 11.11 in one, SR 811.11 in another ([comparison of five files](evidence/2026-12-24-all-changed-positions.md#six-positions-whose-files-disagree)). So a statement names its file with the page or cell.
- **A quote that is right word for word can still mislead.** A sentence that names 1474.10 begins with «Sie» (it) and means 1779.00 ([entry 32](evidence/human-ratings.md)). At 1012.00 and 1745.00 a sentence that only describes the change stood under «Grund der Änderung» (reason for the change); the author had approved it so on 20 December and corrected it on 24 December ([record](evidence/2026-12-24-all-changed-positions.md#one-sentence-he-reads-differently-now)).
- **Check a correction on questions it was not built on.** On such questions the line of the case study brought more statements false in a detail ([step B](evidence/2026-12-14-local-answer-input.md#step-b-four-questions-the-line-was-not-built-on)).
- **Supported does not mean complete, and complete does not mean useful.** On 23 December 0 of 2 complete answers were useful ([entry 27](evidence/human-ratings.md#nach-dem-zweiten-entscheid-zu-z48-und-z53)).
- **A verdict also depends on who reads.** Two people gave the same verdict on 14 of 20 answers ([second rating](evidence/2026-12-26-second-rating/README.md)).
- **Check the reason for a decision against the measurements.** That of 15 December was out of date when written ([ADR-033](adr/033-local-models.md)).
