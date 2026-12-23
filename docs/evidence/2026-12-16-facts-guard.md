# Change Analyst: facts the code confirms, sections checked against the record

> **Note of 17 December 2026 (#204).** This page and its report files were measured with `brief-confirmation/3` and stay as they were. Since
> `brief-confirmation/4` the code confirms no entry into force, so a rerun gives other figures: they stand, with each difference, in
> [2026-12-17-confirm-strict](2026-12-17-confirm-strict.md). `guard_replay.py` now writes into the folder or file
> given with `--write` and refuses the files of this page; the commands that work are in that page's rerun section.
>
> **Note of 23 December 2026: the [blind sheet](2026-12-16-facts-guard/blind-sheet.md) this page calls not judged yet is judged.** Erhan
> judged its 52 statements on 16 December, on a mixed copy (S2, entry 12 of [his ratings](human-ratings.md), in German). The same rows with
> more exact places are entry 24 there. The sheet holds the first run of each question on each route; the other new runs stand on no sheet of his.

<!-- end of the note of #204 -->

Record of 2026-12-16, issues [#189](https://github.com/erhanuenlue/tarifhub/issues/189) (the number guard),
[#184](https://github.com/erhanuenlue/tarifhub/issues/184) (generation side only) and
[#188](https://github.com/erhanuenlue/tarifhub/issues/188) (in part). On main `3f9a835` true statements were not released
because they named the section of their own passage, the official change was hardly ever stated in a form the code can
confirm, and answers dropped the restriction of the agreement on «fees for service».

**Development measurement, not an evaluation result.** Only the commentaries of 2026-01-01 and 2026-07-01, the recorded runs
of 13 to 15 December, the calibration set of 14 December and the new live runs below were used. No holdout, no frozen Z4
question and no 2027 material was opened. The judges, their thresholds, the strict policy and their wording are unchanged.

## Result in short

- **LIVE, Claude route, the demo question on 4700.00, 12 runs:** 142 of 148 statements released (recorded runs of 14 and 15
  December: 89 of 128). The code confirms the core sentence in 12 of 12 answers (before: 1 of 12), and 12 of 12 keep «im
  Zusammenhang mit Laboranalysen» (before: 5 of 12).
- **LIVE, local route, the demo question:** 7 of 7 released, the same answer each time (b6a6df9b on 15 December: 0 of 5; main's
  code in this session: 0 of 5).
- **Rule L3 is missed.** On 4700.00 together with 1006.00 the local model cites a passage that does not exist, so the whole
  answer is refused as invalid, in 1 of the 4 counted runs. It does the same on main's code. R1 to R4, L1 and L2 are met.
- **Guard, REPLAY:** exactly the three statements of #189 are gained, nothing is lost, every negative case is withheld.
- **The exception is one form.** After the reviews the guard was narrowed on Erhan's decision: it reads every statement as
  number-guard/4 did and takes out only the section number of "Abschnitt N.N", where the statement begins with one of three
  fixed sentences and only listed words follow, see [section 8](#8-independent-review).
- **The released statements of the new runs are not judged by a person yet.** The [blind sheet](2026-12-16-facts-guard/blind-sheet.md)
  is ready.

## What changed

| Part | File | What it does |
| --- | --- | --- |
| Number guard 5 | `number_guard.py` | reads as /4, with one exception: "Abschnitt N.N" in one of three fixed sentences at the start of a statement is compared with the `section` of the cited records; refuses a wrong page, edition or passage by its own reason; a section reference inside a passage is no value |
| Gate 2 | `answer_gate.py` | causes `place_not_cited` and `not_in_named_passage` with plain German reasons |
| Facts 2 | `product_evidence.py` | the official change as one sentence of fixed form, the supplied passage that dates it with its own sentence, rules on sources, restrictions and reasons; no page of the amendment; a recorded `facts_version` |
| Links | `passage_links.py` | the sentence of the dating passage, and the dating passages without a place |
| Console | `AgentPanel.tsx`, `analyst.ts` | one line for a dating passage without a place, two more code checks named |

No pinned file changed (`corpus.py`, `generation.py`, `evidence_agent.py` and the others whose hash a run record holds).

## 1. The statements of #189 (REPLAY)

| Statement | Cites | /4 | /5 | With another section |
| --- | --- | --- | --- | --- |
| b47d621e, Aussage 8, «Die Änderungen aus Abschnitt 2.4 treten ...» | `p5/s2.4/3` | withheld | **released** | withheld |
| bce9b6ab, Aussage 9, «Die Änderungen nach Abschnitt 2.4 treten ...» | `p5/s2.4/3` | withheld | **released** | withheld |
| a3566dac, Aussage 5, «Der Abschnitt 2.5 desselben Kommentars ...» | `p6/s2.5/4` | withheld | **released** | withheld |
| bbbc924d, Aussage 10, names only 2.4 | `p5/s2.4/3`, `p7/s2.5/1` | withheld | withheld | the price of the rule |

## 2. The negative set (REPLAY, no judge involved)

The guard alone, on the real passage records. "Passes" means that only the judges stood between the statement and the user.

| Case | /4 | /5 | Reason under /5 |
| --- | --- | --- | --- |
| N1, N8, N10 | pass | withheld | number not printed; a section of the Analysenliste; page 5 and 6 cited |
| N7 | passes | withheld | the passage is of the edition 2026-07-01 |
| N2, N9, N11, N12 | withheld | withheld | the section is not that of every cited passage, or of another document |
| N11 with `p6/s2.5/4` alone | withheld | withheld | the section is right, but the sentence is none of the three and no passage prints it |
| N3, N4, N5, N6 | withheld | withheld | an edition date is not printed in the passage |
| N13, full ID, with the dating passage cited beside it | passes | withheld | the named passage does not print 1. Juli 2026 |
| N13, short ID, ID in capitals, section and page | withheld | withheld | not the ID it cites; not the section of every passage |
| J2 (January: another section) | withheld | withheld | section 2.3 named, 2.2 cited |
| J1, J3 to J8 (January: heading number as a value, a section of the list or of the KLV, another edition, another page, a date of another passage, one of two sections) | pass | withheld | one reason each, in `replay/guard.json` |

The wrong attributions of the recorded local runs and the header cases of #187 stay withheld (`test_number_guard.py`).
Every statement with citations in the committed run and calibration records (950) was read by both guards. /5 gains four: the
three of #189 and one of the new runs. It withholds twelve that /4 lets through, all of them written as wrong for this negative
set; no statement a model wrote is lost.

Five more searches were run in the session and are not part of the tests. In all of them, what /5 lets through and /4 does not
is only the section number of one of the three sentences.

- The three sentences with every section, date, amount and position of a list, right and wrong, against each passage (392,160
  pairs): 836 are gained, each with the passage's own section and no other number that its text does not print.
- Every word of both editions, and 70 risky ones, at every place of the three sentences (96,372 statements). Only listed
  words are left, and only behind the full stop.
- The sentences of both editions and 2,400 made-up addresses behind each of the three sentences (46,314 statements): none is
  gained.
- 32,820 statements altered at random: /5 lets 18 through that /4 does not, and withholds 373 that /4 lets through.
- 13,248 statements with the right section number of another document: /5 releases none that /4 withholds.

**Known gaps, left to the judges.** The guard lets these pass:

- «Laut Ausgabe 2026-01-01 wird die Auftragstaxe um 5 TP auf 16.6 TP gesenkt.», when passages of both editions are cited
- «Die KVG-Änderung ... (AS 2025 769) gilt gemäss Kommentar der Ausgabe 1.7.2026.», because the passage prints that date
- a number in words («um zehn TP»), which neither version reads; behind one of the three sentences it ends the exception
- an address in a wording the second reading does not know: it reads «Abschnitt», «Kapitel», «Ziffer», «Seite», «Ausgabe» and
  the document beside them by patterns, and no pattern covers every sentence (four examples in [section 8](#8-independent-review))
- a reference without an ID: «in der genannten Passage», «dort», or a passage named in another statement

**Accepted costs.** A true statement stays withheld when it names one section and cites two (bbbc924d, Aussage 10), and when it
names only the passage of its figures but takes its date from another passage it cites. Number-guard/4 does
not read such an attribution, so it lets a wrong one through as well (N13, full ID). The exception is narrow on purpose: «Kapitel 2.4», «Abschnitt «2.4»», «die Abschnitte 2.4 und 2.5» and
every other sentence («In Abschnitt 2.4 wird die Tarifanpassung der Analysenliste erläutert.») are read as /4 reads them, so
they pass only where a cited passage prints the number. Each reading of an address can also be wrong: five true wordings that
/4 lets through are withheld, see the open findings in [section 8](#8-independent-review). None is in the 950 recorded statements.

## 3. The facts beside the question

Tests: `test_answer_facts.py`. For 4700.00 the model now gets, beside the line of the brief (without the amendment's page):

> Satz in fester Form: «Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP.»
>
> Belegtes Inkrafttreten: Passage 2026-07-01/p5/s2.4/3 (Abschnitt 2.4) nennt «Diese Änderungen, bei denen es sich um im
> Verhältnis zu transAL-2 vorgezogene Massnahmen handelt, treten per 1. Juli 2026 in Kraft.»

The property test of the fixed form covers the 12 positions of July 2026 with one officially confirmed step: the code confirms
the sentence, and refuses it with one figure changed, turned round or with another position. January 2026 has no earlier
edition in the manifest, so there is no step to test.

## 4. Replays before and after (REPLAY, recorded verdicts)

| Set | /4 | /5 |
| --- | --- | --- |
| Calibration, verdicts of 14 December: true, false in a detail (D), false (F) | 75 of 146, 0 of 13, 0 of 7 | the same |
| Calibration, verdicts in the envelope | 85 of 146, 0 of 13, 0 of 7 | the same |
| 23 recorded live runs with a protocol in the repository | 91 of 174 | 94 of 174 |

**D and F carry no weight here**: none of their statements reaches the guard as confirmed. What protects the change is the
negative set. Nothing moved from released to withheld.

## 5. The live runs (LIVE, paid)

44 runs on 15 December 2026 (UTC), local machine, source check on: 31 on the Claude route, 10 on the local route and 3 on the
local route with main's code. Every run with its passages, its answer, verdicts, reasons and cost per judge is in
`live/runs.json` and `live/main-local.json`; `facts_runs.py rules` prints one entry per run.

### The wordings and the rules

Two lines were revised once, because the first wording missed R4. All other lines stayed as the ticket gave them. Both
wordings are in full in `live/wordings.json`.

| Line | First wording (`31adac3db7ef`) | Revised, in use (`12605dce2e53`) |
| --- | --- | --- |
| B1 | «... ohne jeden Zusatz: keine Quelle, keine Seite, kein Datum, keine Begründung.» | «... ohne jeden Zusatz im Text: ... Zitiere dazu die Passage, die diesen Schritt nennt; nennt ihn keine, lass die Zitierung leer.» |
| B5 | «... Begründungen für verschiedene Dinge gehören in getrennte Aussagen.» | «... in getrennte Aussagen, was zum selben Gegenstand gehört, in eine.» |

Claude route, 12 runs of the demo question per wording. The recorded runs were made on earlier revisions of the product.

| Rule | Recorded | First wording | Revised | Limit | Met |
| --- | --- | --- | --- | --- | --- |
| R1 restriction dropped | 7 of 12 | 0 of 12 | **0 of 12** | 2 or fewer | yes |
| R2 core sentence confirmed by code | 1 of 12 | 12 of 12 | **12 of 12** | 9 or more | yes |
| R3 withheld only for a source in the text | 7 statements | 0 | **0** | 2 or fewer | yes |
| R4 released | 89 of 128 | 149 of 161 | **142 of 148** (96 %) | 60 % or more | yes |
| R4 statements per answer | 10.7 | 13.42 (missed) | **12.33** | 9 to 12.5 | yes, by a narrow margin |
| R4 invalid answers | | 0 | **0** | 0 | yes |
| Unconfirmed | | 12 of 161 | 6 of 148 | reported | |

Local route, one run of each question and one repeat of the demo question per wording (temperature 0, seed 0):

| Rule | First wording | Revised | Met |
| --- | --- | --- | --- |
| L1 released statements on the step or the date of 4700.00, both demo runs | 2 and 2 | **3 and 3** | yes |
| L2 released with a number the named passage does not print | 0 | **0** | yes |
| L3 no invalid answer | 0 of 4 invalid | **1 of 4 invalid** | **no** |
| L3 input tokens, demo question (before: 3030) | 3396 | 3437 | |
| L3 seconds, demo question (recorded: 36 to 46) | 51 and 35 | 38 and 25 | |

**Why L3 is missed.** In run `1ca9e522` (4700.00 and 1006.00) the model cites `2026-07-01/p6/s2.5/6`, which does not exist, for
a statement whose text stands in the supplied `p6/s2.5/2`. One repeat gave the same answer. With main's code the same question
is invalid as well: the model invents `p6/s2.5/6` and `p5/s2.4/5` (`6f287729`). With the first wording it was valid. So the
revised wording did not cause the weakness, and it does not cure it. The ticket allows no third wording, so none was tried.
Erhan accepted this on 16 December as a documented limit: the answer is refused as a whole, and nothing wrong is shown.

### Per question

| Route, question | Runs | Released | Model, USD per run | luna | astra | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| Claude, 4700.00, first wording | 12 | 149 of 161 | 0.126 | 0.0020 | 0.075 | 35 to 42 |
| Claude, 4700.00, revised | 12 + 1 in the browser | 153 of 160 | 0.130 | 0.0019 | 0.073 | 36 to 46 |
| Claude, 1368.00, revised | 3 | 32 of 40 | 0.083 | 0.0009 | 0.052 | 29 to 33 |
| Claude, 4700.00 and 1006.00, revised | 3 | 40 of 42 | 0.143 | 0.0023 | 0.077 | 52 to 61 |
| local, 4700.00, first wording | 2 | 6 of 10 | 0 | 0.0014 | 0.051 | 35 and 51 |
| local, 1368.00, first wording | 1 | 8 of 10 | 0 | 0.0004 | 0.036 | 42 |
| local, 4700.00 and 1006.00, first wording | 1 | 5 of 6 | 0 | 0.0012 | 0.048 | 54 |
| local, 4700.00, revised | 2 + 1 in the browser | 21 of 21 | 0 | 0.0004 | 0.032 | 24 to 38 |
| local, 1368.00, revised | 1 | 9 of 11 | 0 | 0.0004 | 0.039 | 44 |
| local, 4700.00 and 1006.00, revised | 1 + 1 repeat | invalid | 0 | 0 | 0 | 36 and 44 |
| local, main's code: 4700.00, 1368.00, both | 3 | 0 of 5, 3 of 5, invalid | 0 | 0.0006 | 0.031 | 31 to 75 |

The last row's judge costs are the mean of the two answered runs. Measured cost of all 44 runs: **USD 6.56** (Claude 3.88,
astra 2.61, luna 0.07), of the session guard of USD 40.

Starting passages (the same on both routes and under both wordings): 4700.00 `p6/s2.5/3`, `/4`, `/5`, `p7/s2.5/1`,
`p5/s2.4/3`; 1368.00 `p6/s2.5/3`, `/4`, `/5`, `p7/s2.5/1`, `p6/s2.5/2`; both positions `p6/s2.5/5`, `p7/s2.5/1`, `p5/s2.4/1`,
`p6/s2.5/2`, `p5/s2.4/3`.

### What was still not released, revised wording

| Route, question | Statements | Cause |
| --- | --- | --- |
| Claude, 4700.00 | 7 | the judges disagree: the former remuneration of CHF 81.- (`p6/s2.5/2`), the higher effort of the screening (`p6/s2.5/3`), one on the EDI's decision |
| Claude, 4700.00 and 1006.00 | 2 | the judges disagree |
| Claude, 1368.00 | 5 | the judges disagree |
| Claude, 1368.00 | 3, one in each run | "Widerspricht den amtlichen Belegen", see below |
| local, 1368.00 | 2 | one of each cause |

**Found, not fixed here.** A statement on 1368.00 that also gives the step of the Auftragstaxe, 21.6 TP to 16.6 TP, without
writing 4700.00 is withheld as a contradiction: `product_evidence.verify` reads the step as one of 1368.00. It happened in 3 of 3
Claude runs, in both local runs on that question and in the one on main's code. The step is the one of the commentary (`p6/s2.5/5`), so the reason the
user reads is wrong. This ticket did not change `verify`.

**Two more things a reader should know.** The local answer on 4700.00 releases «Die Begründung dafür ist, dass die Argumente zur
Reduktion der Auftragstaxe im spezifischen Falle des Neugeborenen-Screenings nicht zutreffen.» The sentence is the commentary's
own, where «dafür» means the increase of 1368.00; in the answer it follows the cut of 4700.00. And a code-confirmed sentence may
cite no commentary passage (local on 4700.00, Claude for 1006.00, whose values no passage prints): its evidence is then the
page of the amendment.

### Pictures

![LIVE, Claude route](2026-12-16-facts-guard/live/live-claude-4700-1.png)

![LIVE, local route](2026-12-16-facts-guard/live/live-local-4700-1.png)

## 6. Blind sheet

[`blind-sheet.md`](2026-12-16-facts-guard/blind-sheet.md): the first run of each question on each route under the wording in
use, every released statement with passage ID, page and section, and nothing else. The local run on two positions has none.

## 7. The console (MOCK API, offline)

The mock serves live run `7a054e88` of this page, read back through the gate, and one hand-written answer.

| Assertion changed | Why |
| --- | --- |
| `passages.spec.ts`: "11 von 13" instead of "10 von 12" | another recorded run |
| `release-gate.spec.ts`: new test | a wrong section and a wrong passage with their plain reasons, the official line still first, the date without a place |
| `agent-gate.test.tsx`: two more refused statements, two new tests | the same on component level |
| `verification-headline.test.ts` | the two new code checks are named |

![MOCK, the plain reasons and the date without a place](2026-12-16-facts-guard/mock/mock-gate-address.png)

## 8. Independent review

Codex, read-only, on `3f9a835...7b5cabe` against the ticket's acceptance checks and invariants; model `gpt-6.3-astra`, reasoning
effort `ultra`, as Codex reports them. Seven findings, each reproduced here:

| Finding | What was done |
| --- | --- |
| P1: «Laut Kommentar (Ziff. 2.4 im Anhang der KLV) ...» was released, /4 withheld it | corrected: "Kommentar" before a section no longer settles what stands behind it |
| P2: «in Abschnitt 5 Gründe ...» was no section because of the noun behind it | corrected; a count in «diesem Abschnitt» stays a number |
| P2: «Ziff. 5 der KLV» was a plain number | corrected where a document stands beside it |
| P2: «Seite: 5» and «Ausgabe «2025-07-01»» were no labels | corrected |
| P2: «... (Ausgabe 2026-07-01)» passes on a statement the code confirmed | **not changed**: there the date is a fact the amendment confirms, and the official line counts for such a statement; a documented limit by Erhan's decision of 16 December |
| P2: L1 counted only the exact core sentence, and the date of 1368.00 | corrected, the rule is met under both counts |
| P3: two means of the judge costs were rounded up wrongly | corrected |

The replay report of section 2 and 4 is the same byte for byte after the correction, and every live run reads back as it ran.

**First recheck** (`7b5cabe...1f1a6df`, the same model and effort): the six corrected cases were closed, and eight findings were
new, each reproduced here. All came from patterns that had been widened to close the first ones.

| Statement (cited passage) | /4 | `7b5cabe` | `1f1a6df` | now |
| --- | --- | --- | --- | --- |
| P1 «Die Kürzung der Auftragstaxe beträgt laut diesem Abschnitt 2.4 Fr.» (`p5/s2.4/2`) | withheld | withheld | passes | withheld |
| P1 «Die Abschnitte «2.4» und «1» nennen für Vitamin D eine Kürzung um 20 %.» (`p5/s2.4/1`) | withheld | withheld | passes | withheld |
| P1 «Gemäss transAL-2 (Abschnitt «2.4») treten die Änderungen per 1. Juli 2026 in Kraft.» (`p5/s2.4/3`) | withheld | withheld; passes without the quotation marks | passes | withheld |
| P2 «Der Kommentar (Abschnitt 3.2) erwähnt die Ausbildung zum Spezialisten für Labormedizin.» (January, `p5/s3.2/1`) | passes | passes | withheld | passes |
| P2 «Der Kommentar erwähnt im selben Abschnitt 10 Analysepositionen.» (`p6/s2.5/4`) | passes | passes | withheld | passes |
| P2 «Der bisherige Tarif laut dieser Seite: 59.4 TP für die Position 1368.00.» (`p6/s2.5/5`) | passes | passes | withheld | passes |
| P2 «Als Datum für den bisherigen Tarif von 59.4 TP nennt der Kommentar «1. Juli 2025».» (`p6/s2.5/5`) | passes | passes | withheld | passes |

The eighth (P3) was a wrong sentence about number-guard/4 in section 2 of this page; it is corrected. "Passes" is the guard
alone: a false statement reaches the user only when both judges confirm it too.

**Second correction, on Erhan's decision of 16 December** (`8cf0c76`). The exception was limited to the form "Abschnitt N.N" without
another source in its sentence, and only that number is exempt. `check` reads each statement twice since: once as /4 did, with
only the number of that form taken out, and once for what is only held back. So a pattern of the second reading can withhold a
statement and never release one.

**Second recheck** (`2809997...8cf0c76`, the same model and effort): the seven cases above were closed, and eleven findings were
new, each reproduced here. Other sources, amounts and further sections were still told apart by lists, and each P1 was a wording
the lists did not have.

| Statement (cited passage) | /4 | `8cf0c76` | now |
| --- | --- | --- | --- |
| P1 «In analysenliste.pdf steht in Abschnitt 2.4: Die Auftragstaxe wird um CHF 5 gekürzt.» (`p5/s2.4/2`) | withheld | passes | withheld |
| P1 «Gemäss der KLV, insbes. Abschnitt 2.4, treten die Änderungen per 1. Juli 2026 in Kraft.» (`p5/s2.4/3`) | withheld | passes | withheld |
| P1 «In Abschnitt 2.5 wird die Auftragstaxe um 5 TP gekürzt, so das Bundesamt.» (`p6/s2.5/4`), and «In Tabelle 5 und in Abschnitt 2.4 steht, ...» (`p5/s2.4/2`) | withheld | passes | withheld |
| P1 «Die Kürzung der Auftragstaxe in CHF: statt 5 sind es laut Abschnitt 2.4.» (`p5/s2.4/2`) | withheld | passes | withheld |
| P1 «Abschnitt 2.4 nennt die Kürzung um CHF 5, die bereits in jenem Abschnitt 5 des Kommentars begründet wird.» (`p5/s2.4/2`) | withheld | passes | withheld |
| P1 «In Abschnitt 2.4, aber auch in 1, wird für Vitamin D eine Kürzung um 20 % genannt.» (`p5/s2.4/1`) | withheld | passes | withheld |
| P2 «Die KLV sieht in Abschnitt 3.2 einen konsekutiven Master-Abschluss vor.» (January, `p5/s3.2/1`) | passes | passes | withheld |
| P2 «Seite: 5 (Kommentar): Die Auftragstaxe wird um 5 TP gekürzt.» (`p6/s2.5/4`) | passes | passes | withheld |
| P2 «Der Kommentar vom «1. Juli 2025» nennt für die Position 1368.00 einen Tarif von 59.4 TP.» (`p6/s2.5/5`) | passes | passes | withheld |
| P2 «Der Kommentar nennt transAL-2 in Abschnitt 2.2.» (January, `p3/s2.2/1`) | passes | withheld | passes |
| P2 «In einigen Positionen fehlte ... die Ziffer 8 der Verweise auf das Bundesgesetz.» (`p8/s4.1/1`) | passes | withheld | passes |

**Third correction** (`2e365e9`). The list of what is forbidden gave way to one of what is allowed: about forty words that name
no source, and numbers with a unit, a date or a position.

**Third recheck** (`8cf0c76...2e365e9`, the same model and effort): the eleven findings above were closed, and ten were new, each
reproduced here. The allowed words could still stand in any order.

| Statement (cited passages) | /4 | `2e365e9` | now |
| --- | --- | --- | --- |
| P1 «Die Änderungen in Abschnitt 2.4 und in Abschnitt 4.2 des Kommentars per 1. Januar 2026 treten per 1. Juli 2026 in Kraft.» (`p5/s2.4/3`, `p8/s4.2/1`) | withheld | passes | withheld |
| P1 «Der Tarif nennt in Abschnitt 2.5 die Kürzung der Auftragstaxe um 5 TP.» (`p6/s2.5/4`), and «Position 1368.00 nennt in Abschnitt 2.5 ...» (`p6/s2.5/5`) | withheld | passes | withheld |
| P1 «Die Änderungen in Abschnitt 2.4 und in Abschnitt 2.5 treten per 1. Juli 2026 in Kraft 2026-07-01/p5/s2.4/3» (`p5/s2.4/3`, `p7/s2.5/1`) | withheld | passes | withheld |
| P2 «Die Voraussetzungen stehen in der KLV unter Abschnitt 3.2.» (January, `p5/s3.2/1`, also for the next three) | passes | passes | withheld |
| P2 «Gemäss Abschnitt 3.2 im KLV-Anhang ist ein konsekutiver Master-Abschluss erforderlich.» | passes | passes | withheld |
| P2 «Gemäss Ziffer 1 des Weiterbildungsprogramms ist ein konsekutiver Master-Abschluss erforderlich.» | passes | passes | withheld |
| P2 «Laut Kommentar (Abschnitt 3.2 des Weiterbildungsprogramms) ist ein konsekutiver Master-Abschluss nötig.» | passes | passes | withheld |
| P2 «Die KLV wird in Abschnitt 3.2 erwähnt.» (January, `p5/s3.2/1`) | passes | withheld | passes |
| P2 «Kürzung der Auftragstaxe in TP gemäss dieser Seite: 5 (von 21.6 auf 16.6 TP).» (`p6/s2.5/5`) | passes | withheld | passes |
| P2 «Beim bisherigen Tarif von 59.4 TP geht der Kommentar vom «1. Juli 2025» als Stichtag aus.» (`p6/s2.5/5`) | passes | withheld | withheld, open |

**Fourth correction** (`4a5f5c0`). The exception has no free place any more: a statement must begin, as the model wrote it, with
one of three whole sentences, each with one section number. The changes of a section enter into force on a date, a section
describes the cut of the order fee, and a position is part of the cut by percent. They follow the sentences in which recorded
answers named the section (b47d621e and bce9b6ab, a3566dac, 1687d9df).

**Fourth recheck** (`2e365e9...4a5f5c0`, the same model and effort): the nine findings above were closed, the tenth stays open,
and six were new, each reproduced here. Both P1 stood in a further sentence behind the fixed one.

| Statement (cited passage) | /4 | `4a5f5c0` | now |
| --- | --- | --- | --- |
| P1 «Abschnitt 2.5 beschreibt die Kürzung der Auftragstaxe um 5 TP. Seite: 5 (letzter Absatz).» (`p6/s2.5/4`) | withheld | passes | withheld |
| P1 «Abschnitt 2.5 beschreibt die Kürzung der Auftragstaxe um 5 TP. Die KLV wird in Ziffer 5 entsprechend angepasst.» (`p6/s2.5/4`) | withheld | passes | withheld |
| P2 «Die KLV wird angepasst und verlangt in Abschnitt 3.2 einen konsekutiven Master-Abschluss.» (January, `p5/s3.2/1`, also for the next three) | passes | passes | withheld |
| P2 «Gemäss Ziffer 1 der aktuellen KLV-Fassung ist ein konsekutiver Master-Abschluss nötig.» | passes | passes | withheld |
| P2 «Im Kommentar wird die KLV unter Abschnitt 3.2 erwähnt.» | passes | withheld | passes |
| P2 «Der Kommentar erwähnt in Abschnitt 3.2 die Krankenpflege-Leistungsverordnung (KLV).» | passes | withheld | passes |
| P2 «In einigen Positionen fehlte die Ziffer 8 des Verweises auf das Medizinalberufegesetz.» (`p8/s4.1/1`) | passes | withheld | passes |
| P2 «Laut Kommentar (Abschnitt 2.2 der Januarausgabe 2026) beträgt der Tarif der Position 1619.00 neu 63.3 TP.» (January, `p3/s2.2/1`) | passes | withheld | passes |

**Fifth correction** (`8bc17f7`). Any number or date behind the fixed sentence, in digits or in words, ended the exception.

**Fifth recheck** (`4a5f5c0...8bc17f7`, the same model and effort): the six findings above were closed, and ten were new, each
reproduced here. The P1 was again a gap in a list of what is forbidden, the number words.

| Statement (cited passage) | /4 | `8bc17f7` | now |
| --- | --- | --- | --- |
| P1 «Abschnitt 2.5 beschreibt die Kürzung der Auftragstaxe um 5 TP. Das steht auf Seite eins.», also «... Die neue Taxe beträgt null TP.» (`p6/s2.5/4`) | withheld | passes | withheld |
| P2 «Abschnitt 2.5 beschreibt ... um 5 TP. Das Projekt heisst transAL-5.» (`p6/s2.5/4`, `p7/s2.5/1`) | withheld | passes | withheld |
| P2 «Die Änderungen nach Abschnitt 2.4 treten per 1. Juli 2026 in Kraft. Achtung: Das Projekt transAL-2 läuft planmässig weiter.» (`p5/s2.4/3`) | withheld | withheld | withheld, the accepted cost of the narrow form |
| P2 «Laut Kommentar (Abschnitt 2.2 der Juliausgabe 2026) beträgt der Tarif der Position 1619.00 neu 63.3 TP.» (January, `p3/s2.2/1`) | passes | passes | withheld |
| P2 «Gemäss Abschnitt 3.2 der Originalfassung der KLV ...», «... in den Anhängen der KLV ...», «Gemäss Ziffer 2 des Artikels 42 der KLV ...» (January, `p5/s3.2/1`) | passes | passes | withheld |
| P2 «Die Anforderungen sind in der KLV unter Abschnitt 3.2 aufgeführt.», «Laut Kommentar stehen die Voraussetzungen in der KLV unter Abschnitt 3.2.» (January, `p5/s3.2/1`) | passes | passes | withheld |
| P2 «Die KLV wird in Abschnitt 3.2 ausdrücklich erwähnt.» (January, `p5/s3.2/1`) | passes | withheld | passes |
| P2 «Kürzung der Auftragstaxe in TP gemäss dieser Seite: 5 (bisher 21.6, neu 16.6).» (`p6/s2.5/5`) | passes | withheld | passes |
| P2 «Seite: 5 (von 10).» (`p6/s2.5/4`) | passes | passes | withheld |

**Sixth correction.** Nothing is listed as forbidden any more. Behind the fixed sentence only the words may stand that the two
recorded answers with more text wrote there (`MAY_FOLLOW`); none is a number, a date or an address, and transAL-2 is the only name
with a figure. So a statement that has the exception holds the section of its passages, the numbers of the fixed sentence, which
its passages must print, and nothing else to check. This is narrower than the decision asked for, and the release of every
recorded and every live statement is unchanged. `test_number_guard.py` has a regression test for every P1 of the five rechecks and
for every closed P2, each red before its change, and one each that puts every word of both editions at every place of the three
sentences and behind them.

**Sixth recheck** (`8bc17f7...7301638`, the same model and effort): no P1. The ten findings above are closed or the accepted cost,
and eight P2 are new, each reproduced here. All are in the second reading, which only holds back: the first four let a wrong
address pass exactly as number-guard/4 does, and the others withhold a true statement that /4 lets through. No code changed after
this recheck. With the one left from the third recheck these are open, for Erhan to sort:

| Open P2 (cited passage) | /4 | /5 | Should be |
| --- | --- | --- | --- |
| «Die neue Version des Referenzdokuments für die Positionen 1012.00 und 1013.00 gilt laut Juliausgabe 2026.» (`p3/s2.2/1`) | passes | passes | withheld |
| «Seite: 5 (Position 1368.00). Der Tarif steigt von 59.4 auf 64.4 TP.» (`p6/s2.5/5`) | passes | passes | withheld |
| «Siehe KLV unter Abschnitt 3.2.» (January, `p5/s3.2/1`) | passes | passes | withheld |
| «Die KLV hat die Anforderungen in Abschnitt 3.2 ausdrücklich genannt.» (January, `p5/s3.2/1`) | passes | passes | withheld |
| «Neues Höchstalter für die Darmkrebsvorsorge gemäss dieser Seite: 74 (von 69 auf 74 Jahre).» (January, `p3/s2.1/1`) | passes | withheld | passes |
| «Der Kommentar erläutert in Abschnitt 3.2 zu Artikel 42 der KLV die Anforderungen an die Hochschulausbildung.» (January, `p5/s3.2/1`) | passes | withheld | passes |
| «Der Kommentar erwähnt in Abschnitt 3.2 dieser Ausgabe KLV und KVV.» (January, `p5/s3.2/1`) | passes | withheld | passes |
| «Der Kommentar führt die Anforderungen aus der KLV unter Abschnitt 3.2 auf.» (January, `p5/s3.2/1`) | passes | withheld | passes |
| «Beim bisherigen Tarif von 59.4 TP geht der Kommentar vom «1. Juli 2025» als Stichtag aus.» (`p6/s2.5/5`) | passes | withheld | passes |

## Rerun

```bash
export UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv"
RUN="uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python"
git show 3f9a835:tools/commentary_rag/number_guard.py > "$TMPDIR/number_guard_v4.py"
$RUN tools/commentary_rag/guard_replay.py --against "$TMPDIR/number_guard_v4.py"
$RUN tools/commentary_rag/facts_runs.py rules
$RUN tools/commentary_rag/facts_runs.py sheet
$RUN -m pytest tools/commentary_rag -q
```

The first three print what this page states. All are offline. In zsh, write `${=RUN}` for `$RUN`.
