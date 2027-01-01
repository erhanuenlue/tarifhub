# A larger reader with a critic in the import: measured before it may read

**The larger reader with a critic passed all five measurement conditions and remains switched off because the demo passage check failed.**

On 30 December 2026 neither wording with two added rules passed the [development trial](2026-12-30-reader-history.md). The planned repetition on the same 46 cases did not run. The reader stays off.

| | |
|---|---|
| Question | On 24 December the author confirmed 3 of the 8 sentences that the small local model showed as the reason of a tariff change ([record](2026-12-24-section-reader.md)). May a larger model, with a second request that can strike its reasons, take its place in the import? |
| What was built | `claude-sonnet-5-6` answers for one official change and one section which sentences give the reason. The critic, the same model in a request of its own, gets each of them alone and can only strike it. Code decides which pairs of a change and a section are asked and tells the change from the two official lists |
| State | `decision` in `tools/commentary_rag/import_reader.json` is `local`: the small local model reads at every import, as before |
| Reference | The author judged the July changes on 24 December, the experiment on 28 December and the new changes on 29 December 2026. The [24 December record](2026-12-24-section-reader.md#limits) documents possible prior exposure. The new sheet was withheld until all three passes were committed |
| Rule | [rule.md](2026-12-29-reviewed-reader/rule.md), written before the author judged a new case and before a model had read one. It says when the decision may become `reviewed` |

## The result

The decision from [score.py](2026-12-29-reviewed-reader/score.py) is **`reviewed`**. All five conditions in the [fixed rule](2026-12-29-reviewed-reader/rule.md) hold.
The reader proposes a reason and a second request checks whether it should stay. The same model fills both roles in three passes. The rule chose pass 1 for the console trial in advance.
The rule for U1 counts each change alone. [Recounted afterwards](2026-12-29-logic-check.md#recounted-afterwards-nachträglich) with the changes of one section as one, the gain holds (9 sections to 0, p = 0.004).

| Condition | Required | Pass 1 | Pass 2 | Pass 3 | Decision |
|---|---|---:|---:|---:|---|
| N · new changes | At least 12 of 16 decidable and 8 of 11 outside the repeated subject. At most one case with a wrong reason in each set per pass | 0/16 and 0/11 wrong | 0/16 and 0/11 | 0/16 and 0/11 | Pass, all decidable |
| U1 · error-free changes | More than the small reader in the paired two-sided sign test, p < 0.05. Count changes error-free in at least two passes | 18/30 | 19/30 | 20/30 | Pass, 19/30 against 7/30, p = 0.00049 |
| U2 · wrong reasons | At most 3 wrong sentences on those 30 changes across all passes | 0 | 0 | 0 | Pass, 0 in total |
| K · known July changes | At most 2 wrong sentences and at least 5 of 10 reasons found per pass | 1 wrong, 8.3 found | 1 wrong, 8.4 found | 1 wrong, 8.1 found | Pass |
| R · unread | None in pass 1 and at most one overall | 0/79 | 0/79 | 0/79 | Pass, 0/237 |

[Results by change](2026-12-29-reviewed-reader/result.json) and [the author's sheet](2026-12-29-reviewed-reader/judgement.json) give the counts.
A change is error-free when every group shows exactly the ticked sentences. For U1, 12 changes were error-free only with the reviewed reader and none only with the small reader. The small reader for U1 is the one from the [earlier experiment](2026-12-28-reason-review.md).
Each pass had 24 January and 25 July pairs plus 30 changes from that experiment. The three previously judged January changes are reported separately. The reader found 7, 8 and 7 of their 8 reasons, with no wrong sentence.

## What the numbers say, and what they do not

**New changes (N).** In 11 of the 16 cases the author ticked nothing in the section offered. Silence was correct in all 11 in every pass. A reason elsewhere in the commentary would not count. All five changes with ticked reasons came from the one section whose subject had appeared in the earlier experiment. Of their nine reasons, the reader found 5.5, 5.25 and 4.25. It missed 3.5, 3.75 and 4.75. In pass 1 it found every reason for two of those five changes. The local reader found none of the nine and also showed no wrong reason. High precision here can go with many omissions.

**Changes kept out of instruction writing (U).** Four of 30 called for silence. Across the other 26 the reviewed reader found 37, 37 and 38 of 49 reasons. It missed 12, 12 and 11. It found every reason in 14, 15 and 16 of the 26 changes. Both roles had already read most of these changes in the earlier experiment. Their earlier results helped choose this combination. Three runs show how its answers vary. They cannot undo that selection.

**Known July changes (K).** Four of ten called for silence. Three went to the model. For the fourth (A08) the link rule found no matching section, so the code recorded `not_asked` in all three passes. It counts as error-free because the author ticked nothing. It was never an unanswered request. In each pass the reader found every reason for five of the other six. It kept the same extra sentence in A05 (section 2.3, S4) each time. My interpretation is that the reader and critic took the general benefits of better genetic diagnostics as the reason for this particular edit. In A06 the reader missed S11 in every group and kept S12 in only 3, 4 and 1 of ten groups. The local reader found 3 of 10 reasons and showed 5 wrong sentences.

The 16 new changes share five sections. They give little information about rare errors. Even one wrong case in 16 would be compatible with a true rate as high as 26% under a one-sided 95% bound assuming independent cases. Shared text makes that assumption doubtful.

## Hit rates per sentence

This [description](2026-12-29-reviewed-reader/described.json) was added after the author filled in the sheet. It has no part in the decision. The local run came after scoring. Adding it left every earlier count, condition and the decision unchanged.

A tick is one sentence the author marked as a reason for that change. A hit earns the fraction of its groups that show it. For example, three of ten groups earn 0.3. A wrong sentence counts once for the change if any group shows it. Missed equals ticked minus hits. Precision is hits divided by hits plus wrong. Recall is hits divided by ticked. F1 is twice the hits divided by twice the hits plus wrong plus missed. A dash means the denominator is zero. The last column counts changes with at least one tick where all reasons were found, even if an extra sentence was shown.

| Set | Reader | Cases | Ticked | Hits | Wrong | Missed | Precision | Recall | F1 | Wrong where nothing is ticked | Every reason found |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| N | reviewed 1 | 16 | 9 | 5.5 | 0 | 3.5 | 1.00 | 0.61 | 0.76 | 0 of 11 cases, 0 sentences | 2 of 5 cases |
| N | reviewed 2 | 16 | 9 | 5.25 | 0 | 3.75 | 1.00 | 0.58 | 0.74 | 0 of 11 cases, 0 sentences | 2 of 5 cases |
| N | reviewed 3 | 16 | 9 | 4.25 | 0 | 4.75 | 1.00 | 0.47 | 0.64 | 0 of 11 cases, 0 sentences | 1 of 5 cases |
| N | local 1 | 16 | 9 | 0 | 0 | 9 | – | 0.00 | 0.00 | 0 of 11 cases, 0 sentences | 0 of 5 cases |
| N | refuses everything | 16 | 9 | 0 | 0 | 9 | – | 0.00 | 0.00 | 0 of 11 cases, 0 sentences | 0 of 5 cases |
| U | reviewed 1 | 30 | 49 | 37 | 0 | 12 | 1.00 | 0.76 | 0.86 | 0 of 4 cases, 0 sentences | 14 of 26 cases |
| U | reviewed 2 | 30 | 49 | 37 | 0 | 12 | 1.00 | 0.76 | 0.86 | 0 of 4 cases, 0 sentences | 15 of 26 cases |
| U | reviewed 3 | 30 | 49 | 38 | 0 | 11 | 1.00 | 0.78 | 0.87 | 0 of 4 cases, 0 sentences | 16 of 26 cases |
| U | refuses everything | 30 | 49 | 0 | 0 | 49 | – | 0.00 | 0.00 | 0 of 4 cases, 0 sentences | 0 of 26 cases |
| K | reviewed 1 | 10 | 10 | 8.3 | 1 | 1.7 | 0.89 | 0.83 | 0.86 | 0 of 4 cases, 0 sentences | 5 of 6 cases |
| K | reviewed 2 | 10 | 10 | 8.4 | 1 | 1.6 | 0.89 | 0.84 | 0.87 | 0 of 4 cases, 0 sentences | 5 of 6 cases |
| K | reviewed 3 | 10 | 10 | 8.1 | 1 | 1.9 | 0.89 | 0.81 | 0.85 | 0 of 4 cases, 0 sentences | 5 of 6 cases |
| K | local 1 | 10 | 10 | 3 | 5 | 7 | 0.38 | 0.30 | 0.33 | 0 of 4 cases, 0 sentences | 2 of 6 cases |
| K | refuses everything | 10 | 10 | 0 | 0 | 10 | – | 0.00 | 0.00 | 0 of 4 cases, 0 sentences | 0 of 6 cases |

The [descriptive sentences](2026-12-29-reviewed-reader/statements.json) below have no part in the decision. Each cell gives the number of sentences labelled as describing a change, then how many cases contained at least one, out of the total. A sentence counts once per case across its groups. The last row counts each unjudged pair separately. A sentence can describe a change and also give a reason. A dash here means the local comparison did not cover that set.

| Sentences describing the change | Pass 1 | Pass 2 | Pass 3 | Local |
|---|---:|---:|---:|---:|
| N | 6 in 5/16 | 6 in 5/16 | 6 in 5/16 | 0 in 0/16 |
| U | 41 in 30/30 | 39 in 30/30 | 39 in 30/30 | – |
| K | 8 in 8/10 | 11 in 9/10 | 10 in 8/10 | 9 in 9/10 |
| Previously judged January changes | 2 in 2/3 | 2 in 2/3 | 2 in 2/3 | 1 in 1/3 |
| Unjudged July pairs | 6 in 4/4 | 6 in 4/4 | 6 in 4/4 | – |

## Before switching on

The measurement and the switch answer different questions. **The demo check stops the switch.** The first passages the agent receives can change even when the approved answers stay the same.

| Check | Outcome |
|---|---|
| Starting passages for the two demo positions, alone and together | **Stop.** Three historical statements appear as reasons and four approved passages drop out of the starting selections. |
| Approved answers, stored runs and six prepared questions | **Pass.** All 719 compared answers match, including all 12 visible stored runs. |
| Import without a key | **Pass.** With the switch set to reviewed and no key, the local model read the commentary. |

The [demo comparison](2026-12-29-reviewed-reader/demo-passages.json) reports seven findings. It compares the starting selection in code before any additional similarity search. The passage identifiers below omit the common edition prefix `2026-07-01/`.

| Question | History presented as a reason | Approved passages missing from the new starting selection |
|---|---|---|
| 1368.00 | 2.5/S9 | `p6/s2.5/4` held an approved reason |
| 4700.00 | 2.4/S3 and 2.5/S8 | `p6/s2.5/5` and `p7/s2.5/1`, approved in other roles |
| Both | The same per-position reading | `p6/s2.5/2`, approved in another role |

The local reading already shows five historical sentences and one marked «nicht zeigen» as reasons. Two of the three historical assignments above are shared with it (1368.00, 2.5/S9 and 4700.00, 2.5/S8). Only 4700.00, 2.4/S3 is new. The rule requires zero, even when the new reader makes fewer of these mistakes.

**Found on the evening of 29 December, after this result was known:** three of the seven findings are no fault of the reader, the three passages approved in other roles. The agent starts from five passages, so an approved reason that enters can push another approved passage out. A reader that showed exactly the author's reasons would push passages out too: for 4700.00 three passages with approved reasons and four approved in other roles, from which the agent starts today, compete for five places. The other four findings are the reader's own. They stop the switch by themselves, and the rule stays as it was written. The [counter-check](2026-12-30-reader-history/counter-check.json) shows what happens with a reader that makes no error.

For the combined question three passages with approved reasons were in neither starting selection (`p4/s2.4/1`, `p5/s2.4/2`, `p6/s2.5/4`). Those are existing gaps. None of the seven findings measures the answer a fresh agent would generate.

The [cached import](2026-12-29-reviewed-reader/import-cached.json) ran over a copy of the stored comparison with tariffs from a separate copy of the fresh installation.
With `pdftotext` 26.02.0 it used all 25 July readings of pass 1, made no model calls and kept comparison identifier `c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6`.
The reading differed at all 174 positions and `reading_judged` was false. The [answer comparison](2026-12-29-reviewed-reader/same-answers-cached.json) uses the same exclusions as the check below.

The [console checks](2026-12-29-reviewed-reader/checks.json) covered the overview and 1006.00, 1368.00, 4700.00 and 1779.00 at widths of 1280 and 390 pixels with each reader. All 20 screenshots were inspected. Only the judged local reading displayed the author's marks. The reviewed one named Claude and the critic.

## One import with each reader

These are single runs on this Mac on separate fresh copies, one after the other, with no reading cache hits. Times cover the full import. Token counts and charges cover reading the commentary. The paid import made new requests, separate from the measured passes and the cached console trial.

| Import | Seconds | Calls | Input tokens | Output tokens | Provider charge in USD |
|---|---:|---:|---:|---:|---:|
| [Sonnet with critic](2026-12-29-reviewed-reader/import-reviewed.json) | 142.7 | 95 | 248,087 | 53,388 | 1.030054 |
| [Local fallback](2026-12-29-reviewed-reader/import-local.json) | 57.3 | 10 | 22,861 | 666 | None |

With the switch on and no key, the local reader completed all ten sections. Its record says `reader: null` and `model: ollama/qwen3:4b-instruct-2507-q4_K_M`. No provider charge was recorded (`reader_cost_usd: null`). Local energy and hardware costs were not measured.

## What is the same with the reader switched off

[Comparison against the base commit](2026-12-29-reviewed-reader/same-answers-off.json) on identical database copies found all **719 answers byte-for-byte equal** after `same_answers.py` serialised the selected JSON fields with sorted keys. Both versions displayed 12 of 12 stored runs. The stored reading matched separately at all 174 positions.

The comparison covers the comparison entry, position list and details, prepared questions, list check, evidence answers before and after search, reading notes and stored runs. It excludes request, answer and job identifiers that vary between runs, timestamps, the reading and its derived counts, status and judgement flag as specified in `LEFT_OUT`. The separate reading check removes only the display fields `shown` and `shown_title`. This checks the stored answers. A new model response can still differ.

The [position list and counts](2026-12-29-reviewed-reader/display.json) show 156 positions with a visible change in July. Of these, 135 show corrected sentence text, 144 show a corrected heading and 13 have the unconfirmed badge. The sets overlap. The 267 corrected sentence occurrences, up from zero, count repeated appearances of a sentence separately. The badge describes the author's verdict. The adjacent count still describes what the model called a reason.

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

The counts below are distinct positions in the stored July comparison, by sentence and heading. Zero means the text exists in the inputs but is not quoted there. Positions can occur more than once across rows.

| Edition and section | Corrected sentence and positions | Positions with a corrected heading |
|---|---|---:|
| January 2.1 | S1 (0) | 0 |
| January 3.2 | S3 (0) | No heading change |
| July 2.1 | S1 (1) | 3 |
| July 2.2 | S1 (0) | 7 |
| July 2.3 | S1 (132), S8 (132) | 132 |
| July 2.4 | S1 (0), S10 (0) | No heading change |
| July 2.5 | S1 (0), S8 (2) | 2 |

**The lost hyphens are still shown as they are stored.** The commentary also breaks «EAMGK-MiGeL» inside «MiGeL», where the hyphen at the line's end is
not part of the word, and the word boxes do not tell the two apart.

**What the readers get is not repaired here.** The readers used the stored text. The author could also see the printed page. The readings, the judgements and
the marks of 24 December hold them by their bytes. A reader that gets the repaired text has another input, so it needs its readings and its measurement anew.

## How the measurement was run

The [commit record](2026-12-29-reviewed-reader/checks.json) puts the rule and cases (`f4a59a32`), the [freeze](2026-12-29-reviewed-reader/freeze.json) (`9764e935`), all three passes (`88976181`) and the author's export (`93bd9eb8`) in that order. The author had filled in the sheet before the runs. The rule records that it was written before judging. Its first commit in this branch came after the times on the sheet, so Git alone cannot establish that earlier order. This session received it only after the passes were committed and pushed. Rebuilding the inputs from the originals reproduced `inputs.json` byte for byte.

Before the freeze, Codex found that repeated or extra fields could pass validation, a complete answer without its final newline could be asked again, and duplicate or unused stored answers could go unnoticed. It also found that provider error text could enter the log. The program now checks the exact fields and recorded answers, preserves complete lines and logs the error type and HTTP status.

The Claude review also identified the repeated verdict and missing newline. It found that the demo check allowed some lost approvals, an earlier trial reading could survive the load, and the completion check missed four unjudged pairs. The [corrections](2026-12-29-reviewed-reader/checks.json) at `446760b2` enforce the rule for every approved passage, reject conflicting or unread first-pass readings and include every pair in R. They also preserve all text blocks, freeze the matching and date helpers and keep the actual end of a run visible if its record cannot be written. The separate one-day expiry for another process's cost reservation remains intentional. A long sleep or clock jump can expire such a reservation while that process is still alive.

After the freeze, 47 verified public identifiers received line-specific Gitleaks exceptions (`7fed81d5`). The untracked API helper was also adjusted to use the separate tariff database for the demo copy. No frozen file changed and no measured pass was repeated.

On GitHub the display test skipped its comparison when the original PDFs were absent, which failed the check that every test runs. It now checks both document hashes and section lists against the pinned inputs offline and still compares the word boxes with each available PDF. Both paths passed locally. This affected only the test.

The [probe and pass totals](2026-12-29-reviewed-reader/run-totals.json) show the returned model name `claude-sonnet-5-6` for both roles. The probe covered three learning changes, including the longest request. All eight probe calls and all 640 calls in the passes ended with `end_turn` on the first attempt. No probe or pass was discarded. The three passes took 653 seconds (0.1814 hours) together, with up to four changes in parallel. The elapsed time excludes the probe. Cost uses the prices in the frozen reader.

| Run | Reader calls | Critic calls | Input tokens | Output tokens | USD |
|---|---:|---:|---:|---:|---:|
| Probe, separate | 3 | 5 | 18,795 | 4,060 | 0.078190 |
| Pass 1 | 79 | 134 | 508,420 | 109,129 | 2.108130 |
| Pass 2 | 79 | 135 | 511,359 | 109,751 | 2.120228 |
| Pass 3 | 79 | 134 | 509,421 | 109,537 | 2.114212 |
| Three passes | 237 | 403 | 1,529,200 | 328,417 | 6.342570 |

## Limits

- One judge, who has read these commentaries for other questions. One language and one kind of document.
- The new cases hold only changes of a text. No new position and no change of tax points is among them, and they lie in five sections.
- All open sections with a reason had been used before. The same reader and critic had already seen most of the 30 changes used to assess how many reasons they find
  in the [experiment of 28 and 29 December](2026-12-28-reason-review.md), and the combination was picked after that result was known.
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
| `tools/commentary_rag/reviewed_reader_instruction.txt`, `tools/commentary_rag/reviewed_critic_instruction.txt` | what the reader and the critic are told, copied unchanged from the trial of 28 and 29 December in `experiments/reason-review/data/` |

```bash
scripts/analyst python docs/evidence/2026-12-29-reviewed-reader/measure.py plan      # what is asked; no model
scripts/analyst python docs/evidence/2026-12-29-reviewed-reader/measure.py readings  # the readings follow from the stored answers
python3 docs/evidence/2026-12-29-reviewed-reader/score.py                             # counts and decision
python3 docs/evidence/2026-12-29-reviewed-reader/describe.py                          # hit rates per sentence
```
