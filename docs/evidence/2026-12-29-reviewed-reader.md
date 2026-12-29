# A larger reader with a critic in the import: measured before it may read

**The import of the Change Analyst can now let a larger model with a critic read the commentary. It is switched off, and it has not been measured yet.**

| | |
|---|---|
| Question | On 24 December the author confirmed 3 of the 8 sentences that the small local model showed as the reason of a tariff change ([record](2026-12-24-section-reader.md)). May a larger model, with a second request that can strike its reasons, take its place in the import? |
| What was built | `claude-sonnet-5-6` answers for one official change and one section which sentences give the reason. The critic, the same model in a request of its own, gets each of them alone and can only strike it. Code decides which pairs of a change and a section are asked and tells the change from the two official lists |
| State | `decision` in `tools/commentary_rag/import_reader.json` is `local`: the small local model reads at every import, as before |
| Reference | The author's judgements of 24, 28 and 29 December 2026, each made without seeing an answer of the models compared here |
| Rule | [rule.md](2026-12-29-reviewed-reader/rule.md), written before the author judged a new case and before a model had read one. It says when the decision may become `reviewed` |

## The result

Not measured yet.

## What the numbers say, and what they do not

Not measured yet.

## Hit rates per sentence

Not measured yet.

## Before switching on

Not checked yet.

## One import with each reader

Not measured yet.

## What is the same with the reader switched off

Not checked yet.

## What changed in the product

- **The import** has a second reader and a switch. On the local route nothing leaves the machine, whatever the switch says. On the Claude route, once
  it is switched on, the official change and the section of the public commentary go to `api.anthropic.com`.
- **The comparison key** stays the one of the default local model. The author's approvals and the stored runs hang on its value, and neither
  reader touches a word of what was approved. Which reader has read stands in the stored comparison itself and on the page.
- **A failed import leaves what is stored.** When Claude gives no answer or the limit is reached, the import ends with a message, the stored
  comparison stays, and the next import goes on with what has come.
- **The page, already with the small reader:** at the 13 positions of July 2026 where the author confirmed none of the sentences shown as the reason,
  the badge says «Grund nicht bestätigt» and is no longer green. They are not the 13 of [the marks](2026-12-29-reason-marks.md): 1779.00 has one confirmed
  sentence and keeps its badge, and 4700.00, which was not on the sheet of 24 December, has none.
- **The sentences of the commentary** on that page no longer begin with the rest of a heading and no longer hold the digit of a footnote
  ([below](#known-faults-of-the-text-the-readers-get)). The stored sentence stands beside the shown one, and «Stelle zeigen» finds the page by it.
- **The marks themselves** name a sentence by its number in the section. They now also need the numbers to be those of
  the judged reading, so that a later change to how a text is cut into sentences cannot put a mark beside another sentence.

## Known faults of the text the readers get

The parser knows only the first line of a heading, so the rest of a longer one stands at the start of the section's first sentence, and the mark of a
footnote stays in the sentence it was printed in. rule.md names section 2.1 for the first and two marks for the second. There are more, found after the
rule was fixed:

| Fault | Places, with the sentence's number |
|---|---|
| The rest of the heading in the first sentence | January 2026: 2.1/S1. July 2026: 2.1/S1, 2.2/S1, 2.3/S1, 2.5/S1 |
| A footnote mark in the text | January 2026: 3.2/S3 («Weiterbildungsprogramm 1»). July 2026: 2.3/S8 («Positionen1») and its heading, 2.4/S1 («Gesundheitswesen 2»), 2.4/S10 («Von 2019 3»), 2.5/S8 («27. Oktober 2025 4») |
| A hyphen lost at the line's end | July 2026: 2.1/S10 («Tyrosinkinase-1Receptor»), 2.4/S13 («Vitamin-DAnalysen»), 2.5/S9 («NeugeborenenScreening»), 4.1/S6 («ExcelFormat») |

**What the page shows is repaired for the first two.** Already with the small reader, the comparison page shows these ten sentences without the rest of the
heading and without the mark, and a heading that goes on ends with «…» (`tools/commentary_rag/shown_sentence.py`). It takes the lines of a heading and the
marks from the word boxes of the PDF, as the passage index has done since 19 December. The approved answers of the product page come from that index and
never had these two faults.

So **at these ten sentences, and at the headings of five sections, the shown text differs from the stored one**. A test goes through all 157 sentences
of the 16 sections of both commentaries and fails when any other is shown otherwise than it is stored (`tools/commentary_rag/test_shown_sentence.py`).

**The lost hyphens are still shown as they are stored.** The commentary also breaks «EAMGK-MiGeL» inside «MiGeL», where the hyphen at the line's end is
not part of the word, and the word boxes do not tell the two apart.

**What the readers get is not repaired here.** Readers, critic and author all had these sentences in the same form, and the readings, the judgements and
the marks of 24 December hold them by their bytes. A reader that gets the repaired text has another input, so it needs its readings and its measurement anew.

## Limits

- One judge, who has read these commentaries for other questions. One language and one kind of document.
- The new cases hold only changes of a text. No new position and no change of tax points is among them, and they lie in five sections.
- All open sections with a reason had been used before. The 30 changes that carry the question whether reasons are found were read by the same two models once
  before, in the [experiment of 28 December](2026-12-28-reason-review.md), and the combination was picked after that result was known.
- The import of July 2026 asks about four pairs that are no case of the rule, among them the two of the demo question (4700.00 and 1368.00 in section 2.5).
  They are read with the others and stand in `readings/beside-<pass>.json`. Nobody judged the sentences of these pairs as such.
  Their status also appears in `reviewed-<pass>.json` so the check for unread pairs (R) covers every request to the reader.
- The workbook of 1 July 2025 was admitted by the author for this measurement only. The product does not import or show it.

## Files and commands

All in [docs/evidence/2026-12-29-reviewed-reader/](2026-12-29-reviewed-reader/rule.md):

| File | What it is |
|---|---|
| [`rule.md`](2026-12-29-reviewed-reader/rule.md), [`cases.json`](2026-12-29-reviewed-reader/cases.json), [`score.py`](2026-12-29-reviewed-reader/score.py) | the rule, the cases and the count that decides, fixed before the judgement |
| [`inputs.json`](2026-12-29-reviewed-reader/inputs.json), [`inputs.py`](2026-12-29-reviewed-reader/inputs.py) | the changes and sections as the import builds them, and the program that builds them from the BAG originals |
| [`measure.py`](2026-12-29-reviewed-reader/measure.py) | the runs. Before validation the program stores all returned text, the stop reason, model and message IDs, request hash, time, token counts and calculated cost. It does not store thinking blocks or the full provider response. A stored answer is never requested again |
| [`describe.py`](2026-12-29-reviewed-reader/describe.py) | hit rates per sentence, wished by the author after he had filled in the sheet and written before his answers were opened here. It decides nothing |
| [`demo_passages.py`](2026-12-29-reviewed-reader/demo_passages.py), [`same_answers.py`](2026-12-29-reviewed-reader/same_answers.py), [`load_first_pass.py`](2026-12-29-reviewed-reader/load_first_pass.py) | the checks before switching on |
| [`one_import.py`](2026-12-29-reviewed-reader/one_import.py) | one import through a running API: time, model calls and cost |
| `tools/commentary_rag/reviewed_reader_instruction.txt`, `tools/commentary_rag/reviewed_critic_instruction.txt` | what the reader and the critic are told, copied unchanged from the trial of 28 December in `experiments/reason-review/data/` |

```bash
scripts/analyst python docs/evidence/2026-12-29-reviewed-reader/measure.py plan      # what is asked; no model
scripts/analyst python docs/evidence/2026-12-29-reviewed-reader/measure.py readings  # the readings follow from the stored answers
python3 docs/evidence/2026-12-29-reviewed-reader/score.py                             # counts and decision
python3 docs/evidence/2026-12-29-reviewed-reader/describe.py                          # hit rates per sentence
```
