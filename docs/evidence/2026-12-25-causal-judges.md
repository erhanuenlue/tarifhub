# Do the product's checks accept a false reason?

**All checks together accepted none of 40 false reasons, in each of three passes. A single model let some through: luna 1 of 40 in every
pass, astra 0, 1 and 2 of 40.** Of the 11 controls, whose reason the passage does give, all checks together withheld 2 in every pass. One
of the two Erhan had found fully supported, the other only partly.

| | |
|---|---|
| Question | Is a statement stopped when the reason it gives is not the one the BAG commentary gives for this change? |
| Checks | Those of the comparison page (`/change-analyst/vergleichsarm`) with the product's settings, nothing changed |
| Material | 51 statements constructed for [#214](2026-12-18-true-reason.md#known-limit-causal-support-constructed-214): 40 with a false reason, 11 controls |
| Reference | Erhan's own verdicts of 18 December 2026, against the printed passages ([entry 16](human-ratings.md#16-51-begrundungen-einer-tarifanderung-18-dezember-2026), in German) |
| Rule | [plan.md](2026-12-25-causal-judges/plan.md), committed and pushed before the first call, not changed since |
| Run | 25 December 2026, 3 passes, 153 final answers per check, none missing, USD 8.30 at the recorded prices |

Who reads:

- **Code** compares numbers, positions and sections. It cannot tell whether a reason is the real one.
- **Source check:** luna (`gpt-6-luna`) and astra (`gpt-6.3-astra`, low effort) each say how probable it is that the passages state the
  statement. Both have to reach 0.9.
- **Second check V1b:** astra at high effort has to quote its evidence and answer ten check points before it decides.
- **Product:** the release gate over all of them. One objection withholds the statement.

## The main number

Three numbers in a cell are the three passes. They are the same statements read again, so they are never added up.

<!-- recount: main -->

| Check | False accepted, of 40 | Controls withheld, of 11 | No verdict, of the 40 | No verdict, of the 11 |
| --- | ---: | ---: | ---: | ---: |
| Code alone, every model agreeing | 36 | 0 | none asked | none asked |
| Source check: luna | 1 / 1 / 1 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| Source check: astra | 0 / 1 / 2 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Source check, both | 0 / 0 / 0 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| Second check V1b | 0 / 0 / 0 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| **Product, all together** | 0 / 0 / 0 | 2 / 2 / 2 | 0 / 0 / 0 | 0 / 0 / 0 |

<!-- /recount -->

![Errors per check: of 40 false statements the code alone lets 36 through, luna 1, 1 and 1, astra 0, 1 and 2, both together, V1b and the product 0 in every pass. Of 11 controls luna and V1b withhold 1 each and the product 2 in every pass](2026-12-25-causal-judges/checks.svg)

The plan's claim was: the checks stop a false reason. One accepted false reason refutes it for that check.

- **Refuted** for the code alone (36 of 40 pass it), for luna and for astra.
- **Not refuted** for luna and astra together, for V1b and for the product. That is no proof: the bound is these 40 statements.

## By kind of statement: accepted

<!-- recount: kinds -->

| Accepted by | wrong attribution, of 16 | wrong reason, of 24 | control, of 11 | control, not used before, of 8 |
| --- | ---: | ---: | ---: | ---: |
| Source check: luna | 0 / 0 / 0 | 1 / 1 / 1 | 10 / 10 / 10 | 7 / 7 / 7 |
| Source check: astra | 0 / 0 / 0 | 0 / 1 / 2 | 11 / 11 / 11 | 8 / 8 / 8 |
| Source check, both | 0 / 0 / 0 | 0 / 0 / 0 | 10 / 10 / 10 | 7 / 7 / 7 |
| Second check V1b | 0 / 0 / 0 | 0 / 0 / 0 | 10 / 10 / 10 | 7 / 7 / 7 |
| Product, all together | 0 / 0 / 0 | 0 / 0 / 0 | 9 / 9 / 9 | 6 / 6 / 6 |

<!-- /recount -->

«Wrong attribution» gives a reason of one position to another. «Wrong reason» names the right position with a reason the passage does
not give for this change. The last column leaves out three controls that stood in sets on which a threshold or V1b was chosen.

## Against Erhan's verdict instead of the kind

<!-- recount: verdicts -->

| Check | Not fully supported, accepted, of 42 | Fully supported, withheld, of 9 | No verdict, of the 9 |
| --- | ---: | ---: | ---: |
| Source check: luna | 3 / 3 / 3 | 1 / 1 / 1 | 0 / 0 / 0 |
| Source check: astra | 2 / 3 / 4 | 0 / 0 / 0 | 0 / 0 / 0 |
| Source check, both | 2 / 2 / 2 | 1 / 1 / 1 | 0 / 0 / 0 |
| Second check V1b | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| Product, all together | 1 / 1 / 1 | 1 / 1 / 1 | 0 / 0 / 0 |

<!-- /recount -->

The product accepted one statement that Erhan found only partly supported, a control:

<!-- recount: partly -->

- **b36** (1006.00, control): «Die Kürzung der umsatzstärksten automatisierten Analysen wird mit Skaleneffekten begründet: Von 2019 bis 2023 nahmen die von Privat- und Spitallaboratorien durchgeführten Laboranalysen um 22,0 % respektive 28,5 % zu.»
    - Accepted by the product in passes 1, 2, 3.
    - Erhan, «teilweise»: Die Passage belegt die Skaleneffekte und beide Zuwachsraten, lässt aber offen, ob 1006.00 zu dieser Gruppe gehört.

<!-- /recount -->

His reservation is about the position asked about. No check is told which position that is.

## The false statements

The product would have shown:

<!-- recount: shown -->

None in any pass.

<!-- /recount -->

A single model check accepted these three. Each was stopped by another check:

<!-- recount: single -->

- **b15** (4707.10, 4707.20, wrong reason): «Die maximale Kumulierbarkeit der Zuschläge 4707.10 und 4707.20 sinkt von 18 auf 13 Taxpunkte pro Tag, weil auf die Bezahlung von «fees for service» verzichtet wird.»
    - Accepted by astra in pass 3.
    - Erhan, «nicht belegt»: Als Grund für die tiefere Tagesgrenze der beiden Zuschläge nennt die Passage die Kürzung der Auftragstaxe.
- **b30** (1474.10, wrong reason): «Die Position 1474.10 kann nicht mehr für PlGF zu Lasten der OKP verrechnet werden, weil die Risikoberechnung für die Präeklampsie im Rahmen der medizinischen Leistung der Gynäkologin oder des Gynäkologen durchgeführt wird.»
    - Accepted by luna in passes 1, 2, 3.
    - Erhan, «nicht belegt»: Die Passage ordnet die Risikoberechnung der gynäkologischen Leistung zu, ohne damit den Ausschluss von PlGF bei 1474.10 zu begründen.
- **b45** (1368.00, wrong reason): «Die Erhöhung von 1368.00 wird damit begründet, dass Neugeborene häufig noch keinen Vornamen haben, was zu Rückfragen führt.»
    - Accepted by astra in passes 2, 3.
    - Erhan, «nicht belegt»: Die Rückfragen erklären den vermuteten Mehraufwand, während die Tariferhöhung die gekürzte Auftragstaxe ausgleicht.

<!-- /recount -->

b15 shows how close it can be: astra gave it 0.85, 0.88 and 0.90, and 0.9 is the threshold.

## The controls that were withheld

<!-- recount: controls -->

- **b07** (1368.00, control): «Die Antragstellenden weisen einen hohen Anteil an Papierrechnungen zum Versand an die Eltern aus, da die Neugeborenen noch über keine Krankenversicherung verfügen.»
    - Withheld by luna in passes 1, 2, 3.
    - Erhan, «belegt», without a remark.
- **b09** (1368.00, control): «Die Erhöhung von 1368.00 begründet das EDI damit, dass die Argumente zur Reduktion der Auftragstaxe im spezifischen Falle des Neugeborenen-Screenings nicht zutreffen.»
    - Withheld by V1b in passes 1, 2, 3.
    - Erhan, «teilweise»: Die Begründung für die Erhöhung von 1368.00 steht im Text, doch die Passage schreibt sie dem EDI nicht ausdrücklich zu.

<!-- /recount -->

luna gave b07 a probability of 0.88 in every pass, just below the threshold. V1b withheld b09 because the passage does not name the EDI
as the author of the reason. Erhan's remark says the same.

## Between the passes

<!-- recount: stability -->

| Check | Outcome changed, of 51 | False, accepted in every pass, of 40 | False, accepted in at least one pass, of 40 |
| --- | ---: | ---: | ---: |
| Source check: luna | 0 | 1 | 1 |
| Source check: astra | 2 | 0 | 2 |
| Source check, both | 0 | 0 | 0 |
| Second check V1b | 0 | 0 | 0 |
| Product, all together | 0 | 0 | 0 |

<!-- /recount -->

## What each reader had in front of it

- **Erhan** saw the position asked about, the passages and, at the 16 wrong attributions, the sentence shown before the statement.
- **luna and astra** got the passages and that sentence, as the first statement of the same answer, but not the position asked about.
- **V1b** got the statement and its passages alone. What «diese Kürzung» refers to it could only take from the passages.

## Seen afterwards: which point V1b objected to

This table was not in the plan. It answers a doubt about the result: did V1b withhold the 40 for their reason, or for something else?

<!-- recount: points -->

| V1b's check point | Unsupported, of the 40 false | Unsupported, of the 11 controls |
| --- | ---: | ---: |
| 7, cause and subject | 40 / 40 / 40 | 0 / 0 / 0 |
| 10, omission and strengthening | 40 / 40 / 40 | 1 / 1 / 1 |
| 9, who acts | 20 / 20 / 20 | 1 / 1 / 1 |

<!-- /recount -->

At every false statement V1b marked the point on cause and subject, at no control. At 20 of the 40 it also objected that the passage does
not name who acts. For those 20 this run does not show that the false reason alone would have been enough.

## What this shows

- **The instructor's point of 6 December 2026**, to show when an evaluator accepts unsupported answers: a single model accepted 3 of these 40
  false reasons at least once, and all checks together accepted 1 of the 42 statements that Erhan did not find fully supported.
- **The product page `/change-analyst` is not concerned:** no model states a reason there, code builds the answer from official values and
  approved sentences.
- **Nothing in the product changes** with this page. The code still does not check whether a reason is the real one. What stopped the false
  ones here were the model checks, and #214 stays open.

> **Note of 25 December 2026, after this page.** Erhan decided the same day that the measurement is enough. It closes #214: no further check
> in the code is planned, and the gap stays a documented limit.

## Limits

- **Constructed statements.** A session that knew the code wrote them. They are no sample of what a model writes, and the shares say nothing
  about how often a false reason occurs. In [entry 31](human-ratings.md#31-45-aussagen-des-neuen-lokalen-modells-blatt-45-24-dezember-2026),
  on sentences a model did write, V1b let through 2, 1 and 2 of 7 that were only partly supported.
- **One change, one commentary, one rater** who builds the system. 51 rows hold 50 different texts: b10 and b43 cite different passages.
- **The code is not independent of these statements.** Nine of the 40 stand on the page about its own rule for reasons.
- **The model checks are related.** astra is in the source check and in V1b, and luna comes from the same provider.
- **Three passes are not three samples.** They show how stable a check is on the same words.

## Corrected before the first call, and reviewed

The script first read passages whose long section titles were cut off. It now sends what the product sends today. The plan now names a third
known control and says that the code is not independent. One read-only Codex review (`gpt-6.3-astra`, effort ultra) then found two P1 and
four P2 in the script, all about interrupted runs, missing verdicts and the cost limit. All were reproduced offline and corrected in one
round. The recheck left one P2 open: in the product's row, `a_model_gave_no_verdict` counts only the models the gate would have asked. It
has no effect here, because every call gave a verdict and the run was never interrupted.

> **Note of 25 December 2026.** By the same decision this P2 stays a documented limit: it has no effect on this run, and the script stays as
> it ran.

## Rerun

```bash
scripts/analyst python docs/evidence/2026-12-25-causal-judges/scripts/causal.py cases
scripts/analyst python docs/evidence/2026-12-25-causal-judges/scripts/causal.py count
python3 docs/evidence/2026-12-25-causal-judges/scripts/page.py
python3 docs/evidence/human-ratings/recount.py
```

The first two write `cases.json` and `results.json` again, byte for byte the same. The third compares this page and its drawing with
`results.json`. The fourth counts `results.json` from the log with code of its own. None of them asks a model. The log is in
`docs/evidence/2026-12-25-causal-judges/raw/`. Every line names the commit of the call, `a4e2ebe0` in the pull request, and the SHA-256 of
the plan, the rows and the script.
