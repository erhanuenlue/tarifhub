# 25 December 2026 · Each answer says first what changed

**Result.** Each of the 174 answers on the product page `/change-analyst` now says at its top what changed, in words Erhan approved. Nobody has to compare
two long texts. Code fills these words from official values; no model writes or chooses anything.

- **166 answers read differently, exactly the ones expected.** The six prepared answers do not, neither in their JSON nor on the page, and neither do 1013.00,
  1281.10, 1288.00 and 1744.00.
- An oracle that shares no code with the answer read the official files itself: **174 of 174 answers agree, and both pairs.** A second opinion, computed
  outside this repository, names the same statements at all 174 positions.
- **No place of the BAG commentary that names a changed position is left out.** There are 178. Three were missing before.
- No text, in the JSON or on the page, sets one position number against another.

The files are in the [folder beside this page](2026-12-25-short-answers/).

## What Erhan found, and what changed

On 25 December 2026 he judged answers of the [day before](2026-12-24-all-changed-positions.md) at the originals. His judgements stand as they are and are
recorded separately. What he found:

| What he found | Position | Now |
|---|---|---|
| «1526.00 → 1779.00» suggested a replacement | 1474.10 | the numbers are compared as sets: 1779.00 is new, 1525.00 and 1526.00 stay |
| the commentary's sentence on PlGF was missing | 1474.10 | it stands under the limitation's card, and the exact limitation directly below it |
| the conditions of a new position were missing | 1779.00 | limitation, exclusions and remarks at the top, three quotations of the commentary, every other filled cell of its row in a closed part |
| a second mention in the commentary was missing | 1653.00 | the editorial note of section 4.1, with a line on what it concerns |
| the top only said that the text changes | 6206.56, 6217.60, 6279.56, 6299.61 | the new edition of the «Bonnes Pratiques» first, corrections apart from it, the note on the files directly under its correction |
| it was unclear why 6299.50 is not in the list | 6299.50 | the search says it directly |

## What changed, by rule

| Question or rule | What the reader sees | Answers |
|---|---|---:|
| P1 to P3 | three quotations of the commentary on the new position | 1 |
| P4 | limitation, exclusions and remarks of the new position, verbatim | 1 |
| P5 | the sentence on PlGF, only with the limitation below it | 1 |
| P6 | a new exclusion or limitation, named | 2 |
| P7 | the commentary's editorial note | 1 |
| P8 | the new edition of the «Bonnes Pratiques», before and now | 132 |
| P9 | two more quotations on what that edition brings | 132 |
| P10 | the corrected number of the act on medical professions | 25 |
| P11 | the doubled «und» taken out | 4 |
| P12 | a spelling corrected in the workbook alone | 7 |
| P13 | «Ja» instead of «Oui» in the workbook | 1 |
| P14 | the percentage the commentary names, what it gives, and its table in three columns | 10 |
| P15 | the new limit per day | 2 |
| P16 | the note at the list on 6299.50 | none, it stands at the list |
| rule 3 | two lists of position numbers as «Neu», «Unverändert», «Entfernt» | 2 |
| rule 6 | the one changed numbered item first, the whole texts one click away | 104 |

[`display.json`](2026-12-25-short-answers/display.json) names the positions of each row. Its script takes everything
named there out of the new answer and gets the old one back, for all 176. So nothing else changed.

## Who approved what

Erhan is the only rater and the author of the system. He answered 16 questions on the sheet `kurzfassung-c14d8c4e507b` ([entry 34 of his
ratings](human-ratings.md#34--kurzfassungen-am-anfang-der-antworten-25-dezember-2026)): 12 «ja», version B at P8, both sentences at P9, and «nein» at P13 and P14.

He worded five texts himself, in a message of the same day. Both refused texts stay on record as refused beside his own:

- **P13:** «es entsteht keine neue Berechtigung» went further than the comparison of two words. No text that code writes speaks of a right.
- **P14:** the bracket «auf eine Kommastelle gerundet» did not say what is rounded. Now the sentence names the exact result and the rounded one.
- He also worded the heading of P8, the first sentence of P12 and the subheading of P6.

The approvals hold 541 rows as before, 269 new ones and 11 approved forms. A form lists its positions and its exact wording. If the wording in the code changes, the approval no
longer holds and the general sentence of the day before comes back.

## What keeps a statement true

- **A form fits a change exactly, or the general sentence stays.** The rule for P8 reads seven slightly different wordings, finds its 132 positions and nothing else.
- **A condition stands in the statement.** At 56 positions the rule holds for high-throughput sequencing only, and each heading says so.
- **What restricts a statement stands in the same element, always in sight.** If one of the two no longer holds, neither is shown.
- **The percentage comes from the commentary's table, never from the two tariffs.** 13.1 to 11.8 would give 9.9 %. The exact result, rounded half up to one decimal, has to be the
  published value. It is at all ten, so the sentence is missing nowhere.
- **A statement about the list's PDF is read there again for every answer.** P12 needs the January page of the position to print the right spelling. P13 needs the title in its
  own column on page 608 of both lists; the limitation above it holds the same words and does not count.

## How it was checked

- **Oracle** (`scripts/oracle.py`): it extends the one of 24 December by import, uses the Python standard library alone, and derives every new statement from the four list files and
  the commentary. Its first run reported three answers, five controls and nine position numbers. All came from the oracle: it cut designations that wrap in the commentary's table, kept
  wide spacing in a line of the contents, looked for the note on the files where it stood before, and counted the commentary's own table of contents. No answer was changed for it.
- **Negative controls:** 65 of 65 fail closed, 45 of them new. Each changes one thing in memory: a character of a cell, a «nein», a position missing from a list, a printed page, the
  percentage in the table, the lines of the contents, an empty limitation. The last one found a defect while the rules were written: the program stopped instead of dropping the sentence.
- **Spoiled answers:** the oracle noticed 63 of 63, 38 of them new.
- **Places:** all 1309 different places open with their mark, and the 39 other cells of 1779.00 open through the viewer.
- **The page:** its visible text was recorded for all 176 answers before the first change and at the end, on the built page, every closed part opened. In a browser 24 questions were
  asked against the real originals, and every link of each was opened. At 390 pixels nothing scrolls sideways, and every control has a name.

### Rules with one position each

1474.10, 1779.00 and 1653.00 are the only ones of their kind here, so a rule that fits them alone would pass. They were tried on the rest of the originals
([`proof-elsewhere.json`](2026-12-25-short-answers/proof-elsewhere.json)):

- **Sets:** all 354 cells of both workbooks that are pure lists, with numbers added, removed, exchanged and reordered, another separator, and against an empty cell. The sets were
  always what had been done. The 182 other cells with numbers gave no set and no arrow.
- **New position:** 30 other rows of the July list, chosen by a fixed rule, asked as if January did not hold them. All 1212 filled cells appear verbatim, no empty one.
- **Coverage:** an invented sentence, a removed approval, a number taken from footnote 1, a missing card and a missing answer are each reported.

### What CI sees

The tests run on recorded inputs in the job `commentary-rag`, and the visible text of the six answers in the job `console`. CI has no originals. **It cannot see whether the recorded
cells, passages and pages are what the BAG files print.** `scripts/oracle.py` and `scripts/open_places.py` check that on a machine that has them.

## Independent review

Codex reviewed the diff `cb954a80..d4241b91` of PR #265 once, read-only, with `gpt-6.3-astra` at effort `ultra` (codex-cli 0.180.0). It found no answer with a statement of a wrong form, all 56
conditional rules with their condition, no two position numbers paired, the statements about the PDFs in agreement with the originals, no new field in an unchanged answer, and the oracle
free of product code. It did not run the whole test suite. It found two gaps, both P2 and both in the coverage check, none in an answer:

| Finding | Correction |
|---|---|
| a «nein» that a later answer replaced still counted as a decision: without the card of P5 the check stayed silent | a row with a later answer decides nothing any more |
| the check took the changed positions from the answers: an answer missing altogether was not noticed | the positions come from the two workbooks |

Both have a test that failed before, and both are among the spoils of `prove_rules.py`. No answer changed with the correction. Codex then read the correction once
more, `d4241b91..872a1f45`, with the same model and effort, and found nothing.

## Limits

- **One rater, who builds the system.** He approved forms and sentences, not each answer, and worded some of them himself. Whether the answers are now complete and usable is
  judged separately.
- **Three rules have one position each.** Their proof elsewhere is constructed, not found in another pair of editions.
- **The coverage check sees places that name a number.** A sentence without one can still be missing. 49 such sentences were on no sheet; `proof-elsewhere.json` lists them by section,
  22 of them on a rejected application (section 3.1). The commentary's own table of contents on page 2 repeats nine section titles and is not walked through.

    **Correction of 25 December 2026, after Erhan's second round:** 44 sentences, not 49. Five of the 49 he had refused on 23 December (Z40, Z43, Z44, Z45,
    Z47). Their rows in the first approvals file hold no place in the commentary, and the function that counts passed over them. `proof-elsewhere.json` keeps the
    state it recorded, with the 49. Nine of the 44 stand in sections that answers quote, and two of these nine were what Erhan found missing. What followed:
    [Erhan's second round](2026-12-25-second-round-fixes.md).
- **The rules fit the wording of this pair of editions.** Another wording falls back to the general sentence.
- **One sentence of the day before is kept where a new one would fit better.** Where a changed run of words holds a position number and the cells are no lists, the card says «Der
  Wortlaut unterscheidet sich an mehreren Stellen», also for a single place. This does not occur in this comparison.
- **Three wordings were on no sheet.** Erhan saw and approved them on 25 December 2026, after the sheet: the labels of the closed parts, «Ganzer Wortlaut beider Fassungen» and «Weitere
  Angaben aus der Zeile der Analysenliste», and what 86 cards say beside a single open item: «Der Wortlaut unterscheidet sich an mehreren Stellen: oben steht nur die geänderte Ziffer,
  der ganze Text beider Fassungen lässt sich dort aufklappen».
- **A removed exclusion has no approved sentence.** The top would say only that the text changes, and the card would show the removed number.
- **«Agent» and «Modell ordnet» were tried with a scripted stand-in**, not with a model. The sentence on PlGF is never offered to a model for ordering.

## Repeat

The checked originals and a copy of the stored comparison are needed, and no key. The first two recordings are independent, and so are the checks after them.

*Added on 26 December 2026.* `oracle.py` checks the state of `594ae168` and is run there. The second round's fixes changed 144 of the 174 answers, so on a later state it stops with exit 1. The commands
for today's answers stand under [Repeat of the second round's fixes](2026-12-25-second-round-fixes.md#repeat).

```bash
export TARIFHUB_ANALYST_STORE_URL="sqlite:///$PWD/.scratch/comparison.db"
export TARIFHUB_DB_URL="$TARIFHUB_ANALYST_STORE_URL"
N=docs/evidence/2026-12-25-short-answers
scripts/analyst python $N/scripts/build_approvals.py --check
scripts/analyst python $N/scripts/ask_all.py answers .scratch/answers.json
scripts/analyst python $N/scripts/ask_all.py controls .scratch/controls.json
python3 $N/scripts/oracle.py .scratch/answers.json .scratch/controls.json .scratch/comparison.db --write $N/results.json
python3 $N/scripts/mutate.py .scratch/answers.json .scratch/comparison.db
scripts/analyst python $N/scripts/open_places.py .scratch/answers.json
scripts/analyst python $N/scripts/prove_rules.py .scratch/answers.json --write $N/proof-elsewhere.json
unset TARIFHUB_ANALYST_STORE_URL TARIFHUB_DB_URL
scripts/analyst python -m pytest tools/commentary_rag/test_short_answers.py tools/commentary_rag/test_all_changed_positions.py -q
python3 docs/evidence/human-ratings/recount.py
```

The comparison with the day before needs both recordings of commit `cb954a80` as well: `ask_all.py` of the folder of 24 December and `page_text.mjs` against a built console of that commit.

```bash
(cd apps/tarifguard && node ../../$N/scripts/page_text.mjs "http://127.0.0.1:3000/change-analyst/alle-aenderungen#" ../../.scratch/page.json)
python3 $N/scripts/display.py .scratch/before/answers.json .scratch/before/page.json .scratch/answers.json .scratch/page.json
scripts/analyst python $N/scripts/unchanged_answers.py capture .scratch/after
scripts/analyst python $N/scripts/unchanged_answers.py compare .scratch/before/ten .scratch/after
```

*Since 28 December 2026* the product page stands at `/change-analyst/alle-aenderungen`, and `/change-analyst` is the main page. `page_text.mjs` is
unchanged: it writes `/change-analyst` behind the address it is given. With the sign `#` at the end of the address the browser opens the product page and
leaves the rest aside. For a console of a commit before that day, such as `cb954a80`, the address is `http://127.0.0.1:3000`.
