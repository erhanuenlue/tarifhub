# Reader, critic and a rewritten instruction: which sentences give the reason?

**On 30 changes that no instruction had been written, improved or chosen with, the larger model as the reader helped (23 against 7 of 30 changes read error-free), the critic helped the small reader (13 against 7) without coming near the larger reader alone, and GEPA found no better instruction than the one written by hand.**

*Note of 30 December 2026: the rule counts each change alone, and several come from one section. [Recounted afterwards](2026-12-29-logic-check.md#recounted-afterwards-nachträglich) with the changes of one section as one, the advantage of the larger model holds (11 sections to 0, p 0.001) and that of the critic is not shown (4 to 0, p 0.125). The rule and its result stay as they are.*

| | |
|---|---|
| Question | For one change of the Analysenliste and one section of the BAG commentary: which sentences give the reason? A1: does a larger model as the reader help? A2: does a second model, the critic, help? A3: does a program (GEPA) write a better instruction than the one by hand? *Added on 1 January 2027:* "by hand" on this page means without GEPA; the first instructions of reader and critic came from the claude.ai project, drafted with Claude |
| What it is | An experiment beside the product, in [`experiments/reason-review`](../../experiments/reason-review/README.md). The product does not use it and did not change |
| Material | 30 changes in 19 sections of seven commentaries from 2021 to 2024, none of them used for writing, improving or choosing an instruction |
| Unit | One change. It is read error-free if the sentences shown as the reason are exactly those the author ticked, in at least two of three passes |
| Reference | The author's judgement of 28 December 2026, alone, without seeing any answer of a model ([entry 47, in German](human-ratings.md)) |
| Rule | [rule.md](2026-12-28-reason-review/rule.md): the measurement rule was frozen before the judgement and never changed ([both freezes](2026-12-28-reason-review/freezes.md)) |
| Model call | [call-v2.md](2026-12-28-reason-review/call-v2.md): the model call was repaired afterwards, before any arm read an untouched change, for reasons from learn and select cases only |

## The three answers

<!-- comparisons -->
| Question | Error-free | Only the first | Only the second | p | By the rule | Sections (described only) |
|---|---|---:|---:|---:|---:|---:|
| A1, larger model | L 23, S 7 | 16 | 0 | 0.00003 | shown, L is ahead | L 11, S 0, equal 8 |
| A2, critic | SC 13, S 7 | 6 | 0 | 0.03125 | shown, SC is ahead | SC 4, S 0, equal 15 |

*Shown* means that the exact two-sided sign test gives p below 0.05, over the changes where exactly one of the two arms is error-free. The order is
fixed: if one comparison is not shown, those after it are hints only.

- **A1, a larger model as the reader: it helps, shown.** `claude-sonnet-5-6` reads 23 of the 30 changes error-free, the small local model
  `qwen3:4b-instruct-2507-q4_K_M` reads 7. Sixteen changes only the large reader reads error-free, none only the small one.
- **A2, a critic: it helps the small reader, shown with 6 to 0, the smallest count the rule accepts.** With the critic the small reader reads 13 of 30
  error-free, alone 7. The critic can only strike a sentence: over the three passes the sentences wrongly shown fall from 60 to 1, and the reasons wrongly
  missed rise from 81 to 87 of 147, because it also struck sentences the author had ticked. The large reader alone reads 23 error-free. Working together
  did not reach what the stronger model reaches alone.
- **A3, an instruction written by GEPA: it found nothing better.** Of 23 candidates none scored higher on the 12 changes of the group select than the
  instruction written by hand (0.465; the best rewritten one 0.457). By the rule the arm with GEPA's instruction was then not run.

Error-free is a strict measure: one sentence too many or too few, and the change does not count.

## The arms

<!-- arms -->
| Arm | Error-free | of the clear changes | Sentences wrongly shown | Reasons wrongly missed | Unreadable passes |
|---|---:|---:|---:|---:|---:|
| S: small reader | 7 of 30 | 7 of 21 | 60 | 81 of 147 | 0 |
| L: large reader | 23 of 30 | 16 of 21 | 6 | 15 of 147 | 0 |
| SC: small reader and critic | 13 of 30 | 9 of 21 | 1 | 87 of 147 | 0 |

Every arm has three passes. The sentences wrongly shown and the reasons wrongly missed are summed over them. SC uses the stored answers of S, pass by
pass, so the two differ by the critic alone.

No answer of any arm was unreadable. The fourth arm, the small reader with GEPA's instruction, was not run: the search kept the instruction by hand.

<!-- effort -->
| Arm | Models that answered | Passes | Answers | Model time | Input tokens | Output tokens | USD |
|---|---|---:|---:|---:|---:|---:|---:|
| S: small reader | `qwen3:4b-instruct-2507-q4_K_M` | 3 | 90 | 13 min 05 s | 84,567 | 28,214 | 0.00 |
| L: large reader | `claude-sonnet-5-6` | 3 | 90 | 6 min 17 s | 276,360 | 54,522 | 1.10 |
| SC: small reader and critic | `claude-sonnet-5-6`, `qwen3:4b-instruct-2507-q4_K_M` | 3 | 216 | 17 min 42 s | 275,202 | 58,863 | 0.69 |

Time is the time the models took for the answers an arm uses, one after the other, on the author's Mac with 32 GB for the small model and over the
Claude API for the large one. SC contains the time and tokens of the readings it took from S. The costs are calculated from the reported tokens and the
list prices of the day.

## The first search was discarded, and the model call repaired

The measurement rule was frozen before the judgement and never changed. The model call was repaired afterwards, before any arm read an untouched
change, for reasons from learn and select cases only.

GEPA's first search was stopped after 252 of its 500 calls and [discarded](2026-12-28-reason-review/discarded-search/README.md): 53 of 277 answers of
the small reader could not be read, none of them under the instruction written by hand. Two faults lay behind it, and neither was a fault of an
instruction:

- **Answers that never began.** On Ollama's `/api/chat` the small model may write free text before the answer that the schema binds. Under some rewritten
  instructions it wrote there until its context was full, and the answer stayed empty. This was proven on one select change with the whole response
  kept ([the proof](2026-12-28-reason-review/repair/README.md)).
- **Readings with missing or invented sentences.** A reading was a list, and nothing forced it to hold every sentence once.

The repair: the small model is asked in a way that binds the schema from its first token, with an explicit ceiling of 4096 tokens for the answer; a
reading is an object with exactly one required entry per sentence, the same for the small and the large reader; and every answer is stored whole.
`rule.md`, `score.py`, the cases, the judgement and the three instructions written by hand are byte for byte what they were, and a test compares them.
[call-v2.md](2026-12-28-reason-review/call-v2.md) gives the reasons, the tests and the diff. An independent recheck asked in particular whether the
repair uses anything of the untouched changes and whether it can favour an arm.

The test of the repair, on every change of the groups learn and select under three instructions:

| Instruction | Call | Answers | Unreadable | At the ceiling | Sentences left out | A sentence that does not exist | Longest answer |
|---|---|---:|---:|---:|---:|---:|---:|
| by hand | old | 30 | 0 | 0 | 0 | 0 | 558 tokens |
| by hand | repaired | 36 | 0 | 0 | 0 | 0 | 912 tokens |
| the 7th of the discarded search | old | 40 | 14 | 0 | 14 | 0 | 3264 tokens |
| the 7th of the discarded search | repaired | 36 | 0 | 0 | 0 | 0 | 764 tokens |
| the 12th of the discarded search | old | 22 | 11 | 5 | 3 | 3 | 6427 tokens |
| the 12th of the discarded search | repaired | 36 | 0 | 0 | 0 | 0 | 827 tokens |

"Old" are the answers of the discarded search to the same instruction, as far as it had asked. "Repaired" are all 36 learn and select
changes, each read at the first try; no second try was needed. No answer of the repaired call holds a free block before the answer.
As expected: no sentence left out, no answer at the ceiling.

## What GEPA did

The search then started again from the instruction written by hand, with the same seed and the same budget. GEPA is a program that improves an instruction by trial. It lets the small reader answer some cases, shows the errors to a stronger model
(`claude-opus-5-6`), takes that model's new instruction and tries it again. It learned on 24 changes and chose on 12 others. The 30 changes of the
measurement never reached it.

<!-- search -->
| Candidate | Origin | Score on select | Found after calls | Chosen |
|---|---|---:|---:|---:|
| 0 | by hand | 0.465 | 0 | yes |
| 1 | written from 0 | 0.457 | 18 |  |
| 2 | written from 0 | 0.392 | 42 |  |
| 3 | written from 2 | 0.255 | 66 |  |
| 4 | written from 0 | 0.250 | 90 |  |
| 5 | written from 4 | 0.302 | 108 |  |
| 6 | written from 2 | 0.371 | 129 |  |
| 7 | written from 1 | 0.332 | 159 |  |
| 8 | written from 6 | 0.360 | 183 |  |
| 9 | written from 2 | 0.285 | 201 |  |
| 10 | written from 0 | 0.204 | 219 |  |
| 11 | written from 0 | 0.382 | 243 |  |
| 12 | written from 5 | 0.368 | 273 |  |
| 13 | written from 7 | 0.177 | 297 |  |
| 14 | written from 5 | 0.380 | 315 |  |
| 15 | written from 0 | 0.374 | 333 |  |
| 16 | written from 15 | 0.385 | 351 |  |
| 17 | written from 11 | 0.349 | 375 |  |
| 18 | written from 16 | 0.360 | 405 |  |
| 19 | written from 16 | 0.418 | 423 |  |
| 20 | written from 16 | 0.448 | 441 |  |
| 21 | written from 2 | 0.252 | 459 |  |
| 22 | written from 5 | 0.224 | 477 |  |

The score is F1 over the reason sentences, averaged over the 12 changes. It chose the winner, so it is no result. The search kept the instruction written by hand. The rewritten instructions are about four times as long: they add a first step that
reads the whole section, lists of what counts as a reason and what does not, and a question to ask in doubt. GEPA counted 501 metric calls, one more than
its budget of 500, because it checks the budget between two steps. It asked the small reader 472 times and the writer 38 times (USD 2.74).

All answers of the search and every candidate stand in [`answers/gepa`](2026-12-28-reason-review/answers/gepa/candidates.json).

## Described only

One pass each, after the four arms, without a test. No conclusion is drawn from them.

<!-- described -->
| Arm | Error-free | of the clear changes | Sentences wrongly shown | Reasons wrongly missed | Unreadable passes |
|---|---:|---:|---:|---:|---:|
| small reader, the product's instruction | 5 of 30 | 5 of 21 | 33 | 27 of 49 | 0 |
| large reader and critic | 19 of 30 | 14 of 21 | 0 | 11 of 49 | 0 |
| small reader, small model as critic | 6 of 30 | 4 of 21 | 0 | 44 of 49 | 0 |
| small reader and critic, without code's line | 13 of 30 | 9 of 21 | 0 | 29 of 49 | 0 |
| small reader and critic, second reading allowed | 13 of 30 | 9 of 21 | 0 | 29 of 49 | 0 |

<!-- described effort -->
| Arm | Models that answered | Passes | Answers | Model time | Input tokens | Output tokens | USD |
|---|---|---:|---:|---:|---:|---:|---:|
| small reader, the product's instruction | `qwen3:4b-instruct-2507-q4_K_M` | 1 | 30 | 4 min 54 s | 25,429 | 9,580 | 0.00 |
| large reader and critic | `claude-sonnet-5-6` | 1 | 75 | 4 min 07 s | 159,072 | 31,795 | 0.64 |
| small reader, small model as critic | `qwen3:4b-instruct-2507-q4_K_M` | 1 | 72 | 6 min 44 s | 59,907 | 12,150 | 0.00 |
| small reader and critic, without code's line | `claude-sonnet-5-6`, `qwen3:4b-instruct-2507-q4_K_M` | 1 | 72 | 6 min 30 s | 89,751 | 19,814 | 0.23 |
| small reader and critic, second reading allowed | `claude-sonnet-5-6`, `qwen3:4b-instruct-2507-q4_K_M` | 1 | 86 | 7 min 45 s | 107,494 | 23,658 | 0.26 |

## Described afterwards

This section was decided after the judging was complete and before any arm had run on the 30 untouched changes. It changes nothing in the rule, the count
or the comparisons. It gives counts only. [`afterwards.py`](2026-12-28-reason-review/afterwards.py) recomputes them from the stored answers.

<!-- afterwards -->
| Counted | S | L | SC |
|---|---:|---:|---:|
| Changes without a reason (4): error-free | 0 | 4 | 4 |
| Changes without a reason (4): sentences wrongly shown, three passes | 12 | 0 | 0 |
| Partial reasons (4): error-free | 0 | 3 | 2 |
| Partial reasons (4): sentences wrongly shown, three passes | 21 | 0 | 0 |
| Earlier history, c005: passes of 3 that showed the sentence | 3 | 0 | 0 |
| Earlier history, c031: passes of 3 that showed the sentence | 3 | 0 | 0 |

- **Changes without a reason:** 4 changes (c020, c025, c026, c035). The small reader alone was error-free in 0 of 4 and showed 12 sentences over the three passes; the large reader in 4 of 4 with 0 sentences; the small reader with the critic in 4 of 4 with 0 sentences. The author ticked no sentence there, so error-free means that the arm showed none. The author named a reason
  elsewhere for none of the 30 changes, so no change stands apart.
- **Partial reasons:** 4 changes (c015, c018, c028, c033). The small reader alone was error-free in 0 of 4 and showed 21 sentences the author had not ticked; the large reader in 3 of 4 with 0 sentences; the small reader with the critic in 2 of 4 with 0 sentences. The remark says that the ticked sentences explain only part of the change.
- **Earlier history:** 2 changes, each with one such sentence (c005 with S2, c031 with S1). The small reader alone showed the sentence in 3 of 3 passes for both changes; the large reader and the small reader with the critic in 0 of 3 for both. The remark calls a sentence that was not ticked earlier history. Counted are the passes that showed this sentence.
- **Where the critic's six changes lie** (counted on 29 December 2026, after the results were known, unlike the rest of this section): in four of them the author had ticked no sentence (c020, c025, c026, c035), in two exactly one (c015, c018). In the four, the small reader alone showed a reason in every pass; with the critic it showed none in any pass.
  An arm that never shows a sentence would read 4 of the 30 changes error-free.

Which sentences were wrongly shown stands per change in [`afterwards.json`](2026-12-28-reason-review/afterwards.json).

Points two and three rest on the words of the remarks alone. The labels were set from these words before any arm ran; the SHA-256 of
[`remarks.json`](2026-12-28-reason-review/remarks.json) stood in the pull request by then. "Other" fits neither, "not assigned" is unclear.

<!-- remarks -->
| Change | Remark, word for word | Label |
|---|---|---|
| c003 | Sätze 3 und 4 nennen den konkreten Nutzen. «Deshalb» in Satz 5 verweist darauf und leitet den Entscheid ein. | other |
| c005 | Satz 2 begründet die frühere Praxis. Auslöser der jetzigen Anpassung sind die neue Einschränkung und die klinisch begründeten Fälle. | earlier (S2) |
| c014 | Sätze 4 und 5 erklären den Ersatz der veralteten Position. Satz 6 nennt einen zusätzlichen Nutzen speziell für 1563.00. Satz 7 betrifft die Methodenbeschränkung. | other |
| c015 | Satz 2 nennt den aktuellen Stand von Wissenschaft und Labortechnik als Massstab der Aktualisierung. Für die Beibehaltung des Tarifs wird kein eigener Grund genannt. | partial |
| c018 | Satz 1 begründet die Ergänzung für 1530.00 und 1531.00. Für 1636.00 und 1637.00 nennt Satz 2 nur die neue Abrechnungsmöglichkeit. | partial |
| c020 | Satz 4 bezeichnet die Anpassung als redaktionell. Welches Problem in der Rubrik behoben werden soll, bleibt offen. Die Gründe in Satz 1 und 3 betreffen den Laborbereich. | other |
| c028 | Die Dauer der Tarifprüfung und das Ziel rascher Einsparungen erklären die Übergangslösung. Warum die Senkung genau 10 % beträgt, bleibt offen. | partial |
| c029 | Der aussergewöhnliche Ausbruch ist der erkennbare Anlass. Satz 8 beschreibt das Diagnoseverfahren, Sätze 9 bis 11 regeln die Kostenübernahme. | other |
| c030 | Für die Aufnahme zählen die diagnostische Lücke, der konkrete Nutzen und der ambulante Bedarf samt Abrechnung über die OKP. Sätze 10 und 11 betreffen die Eingrenzung der Anwendung. | other |
| c031 | Der Nutzen ergibt sich aus der besseren Kompatibilität durch die molekulare Typisierung und den damit verminderten Risiken. Satz 1 erklärt ausschliesslich die frühere Befristung. | earlier (S1) |
| c033 | Satz 6 erklärt, warum nach Auflösungsgrad unterschieden wird. Satz 9 gibt die Höchstzahlen vor, ohne die Werte 9 und 14 herzuleiten. | partial |
| c035 | Sätze 3 bis 5 erklären die Vorteile sensitiver Methoden. Diese waren nach Satz 9 bereits über 1734.01 verrechenbar. Weshalb dafür eine eigene Position 1778.01 mit 43.7 Taxpunkten eingeführt wird, bleibt offen. | other |
| c036 | Satz 11 nennt die befürchteten Versorgungsrisiken. Die Lieferfähigkeit ist umstritten. Ausschlaggebend sind die noch ausstehende Umstellung vieler Praxen und die knappe Frist in den Sätzen 15 und 16. | other |
| c037 | Die gesunkenen Reagenzienpreise begründen den tieferen Tarif. Die Verlängerung im selben Satz hat andere Gründe. | not assigned |
| c040 | Die Methode ist in vielen der betroffenen Praxislaboratorien bereits eingeführt. Satz 8 nennt die Kosteneinsparung als Folge der Erweiterung. | other |

## How it works

The reader gets the instruction, the change and the section as numbered sentences, and marks each sentence. Code checks the answer: every sentence exactly
once, no invented one. The critic gets one marked sentence at a time with the sentences around it and a line of code that sets the positions the sentence
names against those of the change. It has to try to refute it. It can only strike a sentence, never add one. A person has the last word. The steps are
stored after each one, so a run that was killed goes on at the same place.

The page of the experiment shows all this for single changes. It opens as a file, without a key and without a model:
[`experiments/reason-review/page/index.html`](../../experiments/reason-review/README.md).

## Which commentaries, and who admitted them

The cases come from eleven editions of the BAG commentary, 1 February 2021 to 1 July 2026. The commentaries of 1 February 2021, 1 July 2021 and
1 August 2022 are not admitted to the product's index. By starting this session on 28 December 2026 the author admitted them for this experiment only.

## Limits

- **One judge.** The author judged alone and has read most of these commentaries for other questions. He builds the system.
- **The times in the export.** It holds one time per change: the last time the sheet saved it. Every save overwrites the time before, so it says neither when a change was first judged nor how long that took.
- **The judge saw more.** He also saw the printed page. The readers get the numbered sentences only.
- **The changes were drafted by a model** from the commentaries and checked against the PDFs. In the product they come from the official list.
- **30 changes find only a large effect.** The answer to A2 rests on six changes, all in one direction. One change the other way would have left it not shown.
- **The three passes of the small model are hardly independent.** At temperature 0 another seed changes little.
- **The critic can only strike.** It cannot bring back a reason the reader missed, so it can lower one kind of error only.
- **Both instructions by hand were written with the ten changes of 24 December in view.** Every number on those ten is too favourable for both, and none
  is given here as a result.
- **The call was repaired after the judgement.** Nobody had read an untouched change with a model by then, and the rule did not change. But the
  repair was made in the knowledge of how the first search had gone on the learn and select changes, and it changes how every arm with the small
  reader is asked: the fields of an entry now come in the order of the schema, where the old call had made the small model write them in alphabetical
  order.
- **One language, one kind of document, one small and one large model.**
- **The names of the trace fields follow the OpenTelemetry convention for generative AI, which is not yet declared stable.** They can change.

## What it cost

All paid requests of the experiment together come to USD 6.71: the runs of the building phase on the ten known changes, the discarded search, the tests
of the repair, the new search, the three arms and the five described ones. The local model costs nothing per request.

## Recount

`score.py` recomputes every number of the comparisons from the stored answers and the judgement, without a model and without a key:

```bash
python3 docs/evidence/2026-12-28-reason-review/score.py
python3 docs/evidence/2026-12-28-reason-review/afterwards.py
python3 docs/evidence/2026-12-28-reason-review/tables.py --check
```

The first prints what stands in [`results.json`](2026-12-28-reason-review/results.json), the second what stands in
[`afterwards.json`](2026-12-28-reason-review/afterwards.json), the third compares the tables of this page with both.

## Independent review

Codex (`gpt-6.3-astra`, read-only) reviewed the experiment before the freeze: 7 findings of priority 1 and 12 of priority 2, worked through in one round. A
recheck left 2 and 5, for which the author allowed one more round with a failing test first. The two last rechecks found one point of priority 2 and then
none. A fifth run read the repair of the model call: no defect in the rule, the count, the answer form or its conversion, nothing of the untouched changes
used, and five demonstrated defects about leftovers of the old call (four of priority 1, one of priority 2). Each was corrected with a test that failed
first; they were not rechecked again. The five reports stand [word for word](2026-12-28-reason-review/review/runs.json) beside the rule.
