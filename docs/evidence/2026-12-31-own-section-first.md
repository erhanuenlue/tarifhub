# Starting from the position's own section: measured and not taken over

**For one question, on 4700.00 alone, the change put all four approved reasons into the first five passages. Before, none was there. Neither model showed more reasons on average.** After the product checks, Claude showed 3.50 reasons on average instead of 3.70. The local model showed none with either version. The code stays as it was.

| | |
| --- | --- |
| Question | Does starting with the section that explains the change help the model give the reader more reasons? |
| Change tested | For a single position in a stored comparison, move candidates whose section heading names only other positions behind the rest of the candidates from the brief and the section reading. |
| Rule | [Written before the first run](2026-12-31-own-section-first/rule.md) at `dd4e3c93`, clarified and frozen at `ecccbc4d`. |
| Runs | 31 December 2026. Claude Opus 5.5 ran ten times per version and the local Qwen3.5-9B five times per version, 30 counted runs in all. The product code was that of `c4c682ff` before and `ecccbc4d` with the change. |
| Decision | Point 2 failed. Neither route gained the required mean of at least one reason. Points 1, 3 and 4 held. |

The comparison arm shows a model's draft after checks. On the main page, code builds the answer from sentences the author approved. That answer does not depend on the order tested here.

## Why the start missed the reasons

Section 2.4 of the BAG commentary of 1 July 2026 explains the cut to the «Auftragstaxe» without printing its number, 4700.00. Section 2.5 names 1368.00 in its heading and also mentions 4700.00. During import, the section reader linked three sentences from section 2.5 to 4700.00. Their passages came first. A continuation and the passage giving the date took the two remaining places.

## The start, without asking a language model

[start.py](2026-12-31-own-section-first/start.py) captured the question, checked facts and ordered passages just before the model call for all 174 changed positions and three questions on pairs. The [record](2026-12-31-own-section-first/start.json) compares both versions on the same stored comparison.

| Among the first passages | Before | With the change |
| --- | ---: | ---: |
| Reasons for 4700.00 alone, of 4 | 0 | 4 |
| Reasons across the single positions, of 212 | 188 | 192 |
| Descriptions where no reason was approved, of 10 | 10 | 10 |
| Reasons for 4700.00 with 1368.00, of 7 | 2 | 2 |

Only the task for 4700.00 alone changed. The other 173 single positions and all three pair questions kept identical tasks. No question lost an approved reason or description.

## The drafts

Each reason counts once per run if a shown statement cites its passage and matches its pattern. «Shown» means the reader gets the statement after all checks. The four reasons cover the agreement to stop the payments (`Z37`), possible false incentives (`Z38`), how the EDI targeted the cut (`Z02`) and the justification for CHF 5 (`Z04`).

|  | Claude, before | Claude, with the change | local, before | local, with the change |
| --- | ---: | ---: | ---: | ---: |
| Reasons shown per run, of 4 | 4, 4, 3, 4, 4, 4, 2, 4, 4, 4 | 4, 3, 3, 4, 4, 3, 3, 4, 3, 4 | 0, 0, 0, 0, 0 | 0, 0, 0, 0, 0 |
| Mean | **3.70** | **3.50** | **0.00** | **0.00** |
| Runs that show `Z37` | 10 | 10 | 0 | 0 |
| Runs that show `Z38` | 10 | 10 | 0 | 0 |
| Runs that show `Z02` | 8 | 7 | 0 | 0 |
| Runs that show `Z04` | 9 | 8 | 0 | 0 |
| Runs without a shown statement | 0 | 0 | 0 | 0 |
| Mean in all statements written, shown or not | 4.00 | 4.00 | 0.00 | 3.00 |
| Statements shown, of written | 106 of 123 | 96 of 116 | 10 of 35 | 10 of 30 |
| Runs that show the consequence for 1368.00 | 10 | 10 | 0 | 0 |
| Searches of the model, all runs | 10 | 10 | 0 | 0 |
| Different answers | 10 | 10 | 1 | 1 |
| Seconds per run, mean | 54.6 | 48.5 | 39.4 | 45.8 |
| Cost of counted runs, USD | 6.32 | 5.53 | 0.44 | 0.81 |
| Cost including earlier attempts, USD | 6.73 | 5.53 | 0.44 | 0.81 |

Claude: difference of the means -0.20, p = 0.72136. Broken attempts: 3 before, 0 with the change.

local: difference of the means +0.00, no test, one observation per version. Broken attempts: 0 before, 0 with the change.

Claude wrote all four reasons with either start. The checks withheld some of those statements in both versions. The difference after checks was below the threshold for a gain and within the allowed loss of half a reason.

The local model wrote three reasons with the new start and none before. In every run with the change, the checks found only partial support for the statements matching `Z37` and `Z02` and the judges disagreed on the statement matching `Z04`. The five local drafts were identical within each version and showed the same reasons each time, so each version gives one observation.

Codex read all 222 statements shown in the counted runs and the three shown in the interrupted attempts. No miscount was found. In particular, the local draft with the change mentions the recommendation to prevent higher payments to laboratories. The rule treats this as background. It does not count as the agreement to end the payments.

## The author's judgement

The author read six drafts in shuffled order alongside the BAG pages. The sheet omitted the version, route and model names. He built the system and knew the commentary and the proposed change, so the wording could have suggested which version he was reading. He marked all six correct. The fourth point compares correctness on each route. Completeness and usefulness are reported separately.

| Drafts read | Correct | Complete | Useful |
| --- | ---: | ---: | ---: |
| Claude, before | 2 of 2 | 2 of 2 | 2 of 2 |
| Claude, with the change | 2 of 2 | 1 of 2 | 2 of 2 |
| local, before | 1 of 1 | 0 of 1 | 0 of 1 |
| local, with the change | 1 of 1 | 0 of 1 | 0 of 1 |

### Remarks in the author's words

**E1 · Claude, with the change, round 1**

> Empfehlung (CHF 10) und EDI-Entscheid (CHF 5) sind klar getrennt. Der Entwurf ordnet die Frist bis 30. Juni 2028 richtig dem Screening zu. Für den schnellen Überblick würde ich «Auftragstaxe» direkt neben 4700.00 nennen.

**E2 · Claude, before, round 1**

> Die Aufteilung der erwarteten Einsparungen auf zwei Massnahmen ist nachvollziehbar. Beim Screening bleibt erkennbar, dass der Verzicht des einzigen Anbieters auf solche Zahlungen eine Annahme ist. Als Beleg für die beiden Beträge von je CHF 42,5 Mio. ist S. 4 entscheidend.

**E3 · local, with the change, round 1**

> Tarifwerte und Empfehlung stimmen. Warum aus dem Vorschlag von CHF 10 eine Kürzung um CHF 5 wurde, bleibt offen. Es fehlen der EDI-Entscheid mit Aufteilung auf zwei Massnahmen, das Inkrafttreten des Beschlusses, die Folgen für Zuschläge und Screening sowie das Monitoring (S. 4–7).

**E4 · local, before, round 1**

> Die Werte und der Vorgriff auf transAL-2 stimmen. Der Text erklärt weder den Wegfall der «fees for service» noch die Höhe der Kürzung. Inkrafttreten und Monitoring findet man erst im Beleg auf S. 5. Die Folgen für Zuschläge und Screening fehlen ebenfalls.

**E5 · Claude, before, round 2**

> Die Schätzung zu den bisherigen Zahlungen erklärt die Höhe der Kürzung. Der Ausgleich beim Screening lässt sich direkt nachrechnen. Ich würde das Inkrafttreten am 1. Juli 2026 direkt bei der Erhöhung von 1368.00 nennen, damit es eindeutig von der späteren Neuberechnung getrennt ist.

**E6 · Claude, with the change, round 2**

> Entscheid, Folgen und Fristen sind verständlich. Warum gerade CHF 5 sachgerecht sind, fehlt (S. 5, Abschn. 2.4). Laut vorsichtiger Schätzung wurden bei rund der Hälfte der abgerechneten Auftragstaxen CHF 8 bis 10 vergütet. Das BAG begründet die Kürzung damit sowie mit Wirtschaftlichkeit und Billigkeit.

## Limits

- The gain in the starting passages concerns one question. No other single position received a different task.
- The section for one position can connect it to another. The change left questions on several positions alone, including 4700.00 with 1368.00.
- The author selected the reasons. Nine earlier drafts informed the patterns. None of those drafts entered the measurement. The six judgements describe the selected examples.

## Files and commands

The records for [Claude](2026-12-31-own-section-first/runs-claude.json) and the [local model](2026-12-31-own-section-first/runs-local.json) include the statements, citations, searches, tokens and costs. Both source judges failed on the first three attempts of Claude's first round before the change. After access was restored, attempt four showed all four reasons and counted. The three earlier attempts remain in the record. The recorded cost of all attempts was USD 13.51, calculated before rounding the table entries.

The [sheet key](2026-12-31-own-section-first/sheet.json) connects each draft to a run. The [author's answers](2026-12-31-own-section-first/judgement.json) and the [result](2026-12-31-own-section-first/result.json) preserve the judgement and the decision.

Reproduce the count without a model.

```bash
scripts/analyst python docs/evidence/2026-12-31-own-section-first/count.py
```

The [tested change](2026-12-31-own-section-first/change.patch) is stored with the measurement. To reproduce the starting passages with `start.py`, first apply it in a separate checkout with `git apply docs/evidence/2026-12-31-own-section-first/change.patch`.
