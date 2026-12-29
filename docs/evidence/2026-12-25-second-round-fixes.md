# 25 December 2026 · Every sentence of a quoted section is shown, or decided

**Result.** At 144 of the 174 changed positions the answer on `/change-analyst` now shows what Erhan approved on sheet 48b, word for word and each with its original.

- **132 answers** show the two sentences of section 2.3 he had found missing: the right to see the findings on request, and variants of unclear significance with data protection.
- **Ten analyses** show footnote 3 with the sentence it belongs to. These ten and the two surcharges 4707.10 and 4707.20 show one sentence on what follows.
- **The other 30 answers and both pairs are byte for byte what they were**, in JSON and on the page. The block «Auf einen Blick» is equal in all 174.
- **From now on a check fails** when an answer quotes a section and one of its sentences was neither shown nor decided for that position.

The files are in the [folder beside this page](2026-12-25-second-round-fixes/).

## The finding, and why it happened

In his second round on `594ae168` Erhan judged ten answers as not complete, all for one reason: «Aus Ziff. 2.3 des BAG-Kommentars (S. 4) fehlen die Befundeinsicht auf Wunsch im
Umfang der Einwilligung, der Umgang mit Varianten unklarer klinischer Bedeutung und die präzisierten Vorgaben zu Datenspeicherung, Löschung und Schutz.» The positions: 6206.56, 6217.60, 6230.56, 6279.56, 6284.60, 6287.56, 6299.56, 6299.61, 6299.62, 6500.56.

**The omission was ours, not his.** Section 2.3 has nine sentences. One sheet showed him all nine and asked only which one gives a reason or describes the change. The approval sheets after
it took his choice and two more. Four were never offered for display, so he never refused them. The coverage check asked only for sentences that name a position number, and these name none: it reported nothing.

## The rule now

- **Each sentence and each footnote of a quoted section is one of four things for that position:** shown, opened by a link (footnote 1), decided by Erhan with «nein», or listed with a written reason why nobody asked him.
  Anything else is a finding, and the check exits 1. Neither a «nein» nor a reason stands in for a sentence approved for the position and not shown.
- **The place decides, never the words.** «Diese Änderungen treten per 1. Juli 2026 in Kraft.» stands on page 4 in section 2.2 and in 2.3.
- **The same section alone is no link.** The reach is proven per sentence. 6500.56 and 6500.53 are both quoted in section 4.1 with the same words. Footnote 1 lists 6500.56 and not 6500.53, so only 6500.56 shows the two sentences.

## What he decided

17 questions on the sheet `ergaenzung-bd2b797d3054`: four sentences approved, twelve refused, one choice of display (one card per sentence, in the order of the original).

| Sentence | Positions | Answer | Why not, in his words |
|---|---:|---|---|
| 2.3, sentences 6 and 7 | 132 | ja | |
| 2.4, sentence 15, on the monitoring of the savings | 12 | ja | |
| 2.4, footnote 3, with the sentence before it | 10 | ja | |
| 2.3, sentence 1 | 132 | nein | «Das ist Hintergrund zur Quelle und erklärt keine Änderung für das Labor.» |
| 2.3, sentence 4 | 132 | nein | «Der Zusatz beschreibt nur den Nutzen, den das BAG ihnen zuschreibt.» |
| 2.1, sentences 1 to 4 | 1 | nein | «Die Häufigkeit der Präeklampsie erklärt die Änderung der Laborposition 1779.00 nicht.» (sentence 1) |
| 2.4, sentences 1 and 2 | 12 | nein | «Für die zehn Analysen nennt das BAG eigene Gründe.» (sentence 1) |
| 2.4, sentence 14 | 12 | nein | «Die Zahlen für 2023 betreffen frühere Massnahmen.» |
| 2.4, sentence 17 | 12 | nein | «Der isolierte Projektstand zu transAL-2 erklärt die konkrete Änderung der zwölf Positionen nicht.» |
| 2.4, sentence 8 | 10 | nein | «Eine zusätzliche Karte mit dem Einleitungssatz liefert keinen eigenen Grund.» |
| 4.1, sentence 1 | 29 | nein | «Die konkrete Korrektur steht bereits da.» |

All 15 remarks stand whole in `antworten-48b.json` and in the rows of `approvals.json`. That file takes over every row of the earlier one and adds 286 approved and 355 refused, one per
sentence and position. The API reads only this file, pinned by its SHA-256.

**Note of 25 December 2026, after the sheet was answered:** an internal remark without bearing on the question was taken out of `fragen-48b.json` (question Q5), and `SHA256SUMS` names the file as it
now stands. His answers are untouched.

## How it was checked

| Check | Result |
|---|---|
| Changed answers against `erwartet-48b.json`, made outside this repository | exactly the 144, each by exactly its cards; the rest equal ([`display.json`](2026-12-25-second-round-fixes/display.json) names each) |
| Oracle without product code, which learnt the new rows from that file | 174 of 174 answers and both pairs agree |
| Spoiled answers | 73 of 73 noticed, 10 of them new |
| Changed inputs (a word, a hash, a number taken from footnote 1, a «nein») | 71 of 71 fail closed |
| The new rule on the approvals before | 641 open places, exactly the 286 and 355 he then decided |
| The new rule now | 1886 places, none open: 1146 shown, 132 by a link, 367 decided, 241 with a reason |
| Places of the originals | all 1312 open with their mark; the marks of the new sentences lie on exactly their words, over every line break |
| Built page at 1440 and 390 px | seven positions, every new quote opened |

**Lasting tests** (`test_second_round.py`, `changed-positions.spec.ts`) run in CI on recorded passages: the set of positions equals the recorded footnote 1, 6500.56 against 6500.53, the order and
the source of the five descriptions, and the spoils (a position added, one left out, a changed word, a refused sentence shown, a decided row taken away). **CI cannot see** whether the
recorded passages are what the BAG prints. `oracle.py`, `open_places.py` and `marked_words.py` check that where the originals are.

## Independent review

Codex reviewed the diff `ac3781f9..b5fb1949` of PR #269 once, read-only, with `gpt-6.3-astra` at effort `ultra` (codex-cli 0.180.0). It found no deviation in the approvals, the reach, the
expected cards or the dated notes on #214, and no P1. It found five P2, none of them a wrong sentence in an answer:

| Finding | What became of it |
|---|---|
| a written reason hid an approved sentence that was gone from an answer | corrected: it is a finding |
| any row without a place was found by its words, not only those of the first sheet | corrected: a later row without its place decides nothing |
| an answer missing altogether was not noticed at 15 positions the commentary names nowhere by number | corrected: noticed at each of the 174 |
| a section that only the top of an answer cites was not walked through | corrected: its places count, and the printing on the page tells the section |
| «Modell ordnet» may reorder the five descriptions | decided by Erhan on 25 December 2026: no lock. The fixed order is preselected and is the one he approved; the mode has to be chosen, says that a model ordered, and changes no content |

The first four are gaps of the new check, not of an answer. Each has a test that failed before. No figure on this page and no answer changed with the correction.

## Limits

- **A refusal of this sheet is not in the count on the page.** «Stand des Freigabebogens» counts the sentences shown. With the refusals in it, 1779.00 and 17 other answers
  that gain no sentence would have changed. For what was refused, this page and `approvals.json` are the record.
- **A written reason is no decision of Erhan's.** 41 entries came with the sheet. Two are of this session, because the new rule found two footnotes nobody had listed (2 and 4): each names only a web address.
- **Only quoted sections are walked through.** 35 sentences without a number are still on no sheet, in sections 1, 2.6, 3.1 and 4.2, which no answer quotes.
- **One approved sentence leans on one that is not shown.** «ebenfalls» in the sentence on monitoring points to the savings of 2023, which he refused. It stays so by his decision.
- **The viewer marks words.** A «%» standing alone has no box, as before.
- **A chosen model order can separate two sentences.** Where «Modell ordnet» is chosen, a model may show the five descriptions of section 2.3 in another order than the commentary at 132 positions, so that a sentence can begin with «Auch» without the one before it. Nobody has compared that.
- **One rater, who builds the system.** Whether the changed answers are now complete is judged separately.

## Repeat

The checked originals and a copy of the stored comparison are needed, and no key. The recordings are independent of each other, and so are the checks.

```bash
export TARIFHUB_ANALYST_STORE_URL="sqlite:///$PWD/.scratch/comparison.db"
export TARIFHUB_DB_URL="$TARIFHUB_ANALYST_STORE_URL"
N=docs/evidence/2026-12-25-second-round-fixes
S=docs/evidence/2026-12-25-short-answers
scripts/analyst python $N/scripts/build_approvals.py --check
scripts/analyst python $S/scripts/ask_all.py answers .scratch/answers.json
scripts/analyst python $N/scripts/ask_all.py .scratch/controls.json
python3 $N/scripts/oracle.py .scratch/answers.json .scratch/controls.json .scratch/comparison.db --write $N/results.json
python3 $N/scripts/mutate.py .scratch/answers.json .scratch/comparison.db
scripts/analyst python $S/scripts/open_places.py .scratch/answers.json
scripts/analyst python $N/scripts/marked_words.py .scratch/answers.json
scripts/analyst python -m pytest tools/commentary_rag/test_second_round.py -q
```

`oracle.py` and `ask_all.py` of the earlier folder check the state of `594ae168` and are run there. The comparison with that state needs both recordings of it, and the page text of a built console:

```bash
(cd apps/tarifguard && node ../../$S/scripts/page_text.mjs "http://127.0.0.1:3000/change-analyst/alle-aenderungen#" ../../.scratch/page.json)
python3 $N/scripts/display.py .scratch/before/answers.json .scratch/before/page.json .scratch/answers.json .scratch/page.json --write $N/display.json
(cd apps/tarifguard && node ../../$N/scripts/look.mjs "http://127.0.0.1:3000/change-analyst/alle-aenderungen#" ../../.scratch/shots 1440)
```

*Since 28 December 2026* the product page stands at `/change-analyst/alle-aenderungen`, and `/change-analyst` is the main page. `page_text.mjs` and
`look.mjs` are unchanged: they write `/change-analyst` behind the address they are given. With the sign `#` at the end of the address the browser opens the
product page and leaves the rest aside. For a console of a commit before that day the address is `http://127.0.0.1:3000`.

## Addendum of 27 December 2026: how many different sentences the answers show

Counted on 27 December 2026 from committed files, for the architecture documentation. No answer, approval or figure above changed.

- **Before this correction:** the 174 single answers show 841 commentary sentences, which are 57 different ones. Counted in [the results of the first correction](2026-12-25-short-answers/results.json), key `positions`, over the entries whose kind begins with `commentary`, without the two pairs.
- **What this correction added:** 276 places. Two new sentences of section 2.3 stand at 132 positions each, and one sentence of section 2.4 stands at 12 positions; that one was already approved for 4700.00. So the 1117 places (`approved_sentences_shown` in [results.json](2026-12-25-second-round-fixes/results.json)) are 59 different sentences. The footnote approved for ten positions is joined to the sentence before it and not counted by itself. Counted in the approved rows of the sheet `ergaenzung-bd2b797d3054` in [approvals.json](2026-12-25-second-round-fixes/approvals.json): 132, 132, 12 and 10 rows.
- **What the simple search did not find in section 2.3:** 528 places (`simple_search`, `per_section` in the same results.json). Every sentence of that section is shown at the same 132 positions, so these are 4 sentences at 132 positions each.

## Addendum of 29 December 2026: signs, and what a model may order

- **Signs:** a sign that stands alone, such as «%», is now marked in the viewer with the words beside it. The limit above («has no box») described the state of 25 December.
- **«Modell ordnet»:** a sentence that points back is bound to the one before it. The five sentences of section 2.3 are offered to a model as three pieces. The fixed order and every sentence stay as they are.

Both are described in the [page of the repaired faults](2026-12-29-known-faults-repaired.md). No answer, approval or figure above changed.
