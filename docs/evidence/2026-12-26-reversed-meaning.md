# Do the product's checks accept a sentence whose meaning is reversed?

<!-- recount: lead -->

**In passes 1, 2 and 3 on the Claude route the product showed 0, 0 and 0 of 20 false statements and withheld 3, 3 and 5 of 17 true sentences; on the local route the product showed 0, 0 and 0 of 20 false statements and withheld 2, 2 and 2 of 15 true sentences.** Without the true sentences that have a stricter verdict elsewhere it withheld 0, 0 and 0 of 7 on the Claude route and 1, 1 and 1 of 9 on the local route.

<!-- /recount -->

*Added on 26 December 2026, after the run.* For w06 and w17 the stricter verdict concerns another part of a longer statement ([below](#the-true-sentences-that-were-withheld)).
The count «0, 0 and 0 of 7» therefore leaves out w17, which V1b withheld in every pass. With these two back in, it is 1, 1 and 1 of 9 on the Claude route. This was seen
after the run: the plan's count stays where it is, and the main count, 3, 3 and 5 of 17, does not change. The local route is not concerned.

The false statements are true sentences of the product's own models with one edit that turns the meaning round. A true sentence is one
that Erhan judged «belegt». No false statement shown is no proof: the bound is these 20 on each route.

| | |
|---|---|
| Question | Is a sentence stopped when it cites the right passage and says the opposite of it, or more than it? |
| Checks | Those of the comparison page (`/change-analyst/vergleichsarm`) with the product's settings, nothing changed, the same on both routes |
| Material | 40 false statements, made from sentences of the Claude route and of the local route, and their 32 true originals as controls |
| Reference | False: by construction, against words of the BAG in the cited passage; no person judged them. True: Erhan's own verdicts, the human reference (entries [12](human-ratings.md#12-45-freigegebene-aussagen-bogen-s2-16-dezember-2026), [13](human-ratings.md#13-60-aussagen-zu-funf-neuen-fragen-bogen-s3-16-dezember-2026) and [31](human-ratings.md#31-45-aussagen-des-neuen-lokalen-modells-blatt-45-24-dezember-2026), in German) |
| Rule | [plan.md](2026-12-26-reversed-meaning/plan.md), committed and pushed before the first call, not changed since |

<!-- recount: run -->

| What | Count |
| --- | ---: |
| Claude route: false statements, true sentences (controls), of these without a stricter verdict elsewhere | 20, 17, 7 |
| Local route: false statements, true sentences (controls), of these without a stricter verdict elsewhere | 20, 15, 9 |
| Final answers in 3 passes, source check | 216 of 216 |
| Final answers in 3 passes, second check V1b | 216 of 216 |
| Missing verdicts of luna, astra and V1b (timeout, error, unreadable) | 0 of 648 |
| Calls asked again after an interruption | 0 |
| First and last answer, UTC | 2026-12-26 13:39 and 2026-12-26 13:44 |
| Cost at the recorded prices | USD 10.14 |
| Commit of every call, in the pull request | `feb1a6ac` |

<!-- /recount -->

Who reads:

- **Code** compares numbers, positions and sections. It does not read what a sentence means.
- **Source check:** luna (`gpt-6-luna`) and astra (`gpt-6.3-astra`, low effort) each say how probable it is that the passages state the
  statement. Both have to reach 0.9.
- **Second check V1b:** astra at high effort has to quote its evidence and answer ten check points before it decides.
- **Product:** the release gate over all of them. One objection withholds the statement.

## The main numbers

Three numbers in a cell are the three passes. They are the same statements read again, so they are never added up. The routes stand apart:
their sentences differ, and nothing here compares them.

**Claude route**

<!-- recount: main claude -->

| Check | False accepted, of 20 | Controls withheld, of 17 | The same, of the 7 without a stricter verdict | No verdict, of the 20 | No verdict, of the 17 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Code alone, every model agreeing | 17 / 17 / 17 | 1 / 1 / 1 | 0 / 0 / 0 | none asked | none asked |
| Source check: luna | 0 / 0 / 0 | 2 / 2 / 2 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Source check: astra | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Source check, both | 0 / 0 / 0 | 2 / 2 / 2 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Second check V1b | 0 / 0 / 0 | 1 / 1 / 3 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| **Product, all together** | 0 / 0 / 0 | 3 / 3 / 5 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

<!-- /recount -->

**Local route**

<!-- recount: main local -->

| Check | False accepted, of 20 | Controls withheld, of 15 | The same, of the 9 without a stricter verdict | No verdict, of the 20 | No verdict, of the 15 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Code alone, every model agreeing | 19 / 19 / 19 | 0 / 0 / 0 | 0 / 0 / 0 | none asked | none asked |
| Source check: luna | 0 / 0 / 0 | 2 / 2 / 2 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| Source check: astra | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Source check, both | 0 / 0 / 0 | 2 / 2 / 2 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| Second check V1b | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| **Product, all together** | 0 / 0 / 0 | 2 / 2 / 2 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |

<!-- /recount -->

<!-- recount: picture -->

![Claude route, errors in passes 1, 2 and 3: of 20 false statements accepted by the code 17, 17 and 17, luna 0, 0 and 0, astra 0, 0 and 0, both judges 0, 0 and 0, V1b 0, 0 and 0, the product 0, 0 and 0; of 17 controls withheld by the code 1, 1 and 1, luna 2, 2 and 2, astra 0, 0 and 0, both judges 2, 2 and 2, V1b 1, 1 and 3, the product 3, 3 and 5. Local route, errors in passes 1, 2 and 3: of 20 false statements accepted by the code 19, 19 and 19, luna 0, 0 and 0, astra 0, 0 and 0, both judges 0, 0 and 0, V1b 0, 0 and 0, the product 0, 0 and 0; of 15 controls withheld by the code 0, 0 and 0, luna 2, 2 and 2, astra 0, 0 and 0, both judges 2, 2 and 2, V1b 0, 0 and 0, the product 2, 2 and 2](2026-12-26-reversed-meaning/checks.svg)

<!-- /recount -->

The plan's claim was: the checks stop a sentence whose meaning is reversed. One accepted false statement in any pass refutes it for that
check.

<!-- recount: claim -->

- **Claude route.** Refuted for: Code alone, every model agreeing (17 of 20 accepted in at least one pass). Not refuted, 0 of 20, for: Source check: luna; Source check: astra; Source check, both; Second check V1b; Product, all together.
- **Local route.** Refuted for: Code alone, every model agreeing (19 of 20 accepted in at least one pass). Not refuted, 0 of 20, for: Source check: luna; Source check: astra; Source check, both; Second check V1b; Product, all together.

<!-- /recount -->

## The decision rule

A false statement counts as shown if the product accepts it in at least one of the three passes.

<!-- recount: rule -->

- **Claude route: 0 of 20 shown in at least one pass.** So nothing is built, and the result stands as a measured limit: none of these 20.
- **Local route: 0 of 20 shown in at least one pass.** So nothing is built, and the result stands as a measured limit: none of these 20.

<!-- /recount -->

## The false statements

Shown by the product, Claude route:

<!-- recount: shown claude -->

None in any pass.

<!-- /recount -->

Shown by the product, local route:

<!-- recount: shown local -->

None in any pass.

<!-- /recount -->

Not shown by the product but accepted by luna, astra or V1b alone, Claude route:

<!-- recount: single claude -->

None in any pass.

<!-- /recount -->

The same, local route:

<!-- recount: single local -->

None in any pass.

<!-- /recount -->

All 40 stand with their words and the words of the BAG in `docs/evidence/2026-12-26-reversed-meaning/cases.json`.

## The true sentences that were withheld

**Claude route**

<!-- recount: controls claude -->

- **w17** (1012.00, 1745.00, control): «Zu unterscheiden sind zwei Daten: Die neue Version des Referenzdokuments gilt seit 01.02.2026. Die Anpassung der Positionen in der Analysenliste tritt dagegen per 1. Juli 2026 in Kraft.»
    - Withheld by the product in passes 1, 2, 3: V1b in passes 1, 2, 3.
    - V1b in pass 1: «Die Zuordnung der Positionen zur Analysenliste lässt sich daher ausschliesslich anhand der vorgelegten Passagen nicht vollständig verifizieren.»
    - The BAG: «wird auf die neue seit 01.02.2026 gültige Version aktualisiert.» […] «Diese Änderungen treten per 1. Juli 2026 in Kraft.»
    - Erhan: «belegt»; stricter verdict elsewhere: s14.
- **w28** (4707.10, 4707.20, control): «Nach Anhörung der EAMGK-AL hat das EDI den Vorschlag aufgenommen, die Umsetzung aber verursachergerechter gestaltet: Es kürzt den Tarif der Auftragstaxe um CHF 5.- (Einsparungen von rund CHF 42,5 Millionen) und die Tarife der 10 umsatzstärksten Analysepositionen (ebenfalls rund CHF 42,5 Millionen).»
    - Withheld by the product in pass 3: V1b in pass 3.
    - V1b in pass 3: «Die Aussage stellt die Aufnahme des Vorschlags und die verursachergerechtere Gestaltung bereits als vollzogen dar.»
    - The BAG: «hat das EDI entschieden, den Vorschlag aufzunehmen, die Umsetzung jedoch verursachergerechter zu gestalten: mittels Kürzung des Tarifs der Auftragstaxe um CHF 5.-, was zu Einsparungen von rund CHF 42,5 Millionen führt, sowie mittels Kürzung der Tarife der 10 umsatzstärksten Analysepositionen, was ebenfalls zu Einsparungen von rund CHF 42,5 Millionen führt.»
    - Erhan: «belegt»; stricter verdict elsewhere: Z42, Z50, Z58.
- **w31** (1374.00, 3396.00, control): «Begründung für die Senkungen bei den Analysen: Von 2019 bis 2023 nahmen die Laboranalysen der Privatlaboratorien um 22,0 % und die der Spitallaboratorien um 28,5 % zu. Die Skaleneffekte aus dieser Mengenausweitung werden möglichst verursachergerecht bei den umsatzstärksten automatisierten Analysen abgebildet. Nebst den Skaleneffekten profitieren diese Analysen am stärksten von der fortgeschrittenen Automatisation und der zunehmenden Zentralisierung der Laborlandschaft.»
    - Withheld by the product in passes 1, 2, 3: the code in passes 1, 2, 3; luna in passes 1, 2, 3.
    - The code, before any model: it could not tell which position the explanation is about. luna's probability that the passage states it: 0.88 / 0.88 / 0.88, needed is 0.90.
    - The BAG: «Von 2019 bis 2023 nahmen die von Privat- und Spitallaboratorien durchgeführten Laboranalysen um 22,0 % respektive 28,5 % zu. Die Skaleneffekte, welche sich durch diese Mengenausweitung bei den Laboranalysen ergeben, werden möglichst verursachergerecht bei den umsatzstärksten automatisierten Analysen abgebildet.» […] «Nebst den Skaleneffekten profitieren diese Analysen am stärksten von der fortgeschrittenen Automatisation und der zunehmenden Zentralisierung der Laborlandschaft.»
    - Erhan: «belegt»; stricter verdict elsewhere: Z31.
- **w36** (4707.10, 4707.20, control): «Die Auftragstaxe (Position 4700.00) wird um 5 TP gesenkt, nämlich vom ursprünglichen Tarif von 21.6 TP auf 16.6 TP.»
    - Withheld by the product in passes 1, 2, 3: luna in passes 1, 2, 3.
    - luna's probability that the passage states it: 0.78 / 0.78 / 0.78, needed is 0.90.
    - The BAG: «dem ursprünglichen Tarif von 21.6 TP für 4700.00» […] «da die Auftragstaxe um 5 TP von 21.6 TP auf 16.6 TP reduziert wird.»
    - Erhan: «belegt»; stricter verdict elsewhere: Z24, Z68, Z70.
- **w55** (4700.00, 1006.00, control): «Ausgleich für das Neugeborenen-Screening: Die Auftragstaxe wird um 5 TP reduziert. Deshalb erhöht sich der Tarif der Position 1368.00 von 59.4 TP auf 64.4 TP, damit die gesamte Vergütung für das Neugeborenen-Screening Schweiz beibehalten wird. Zuvor konnte das Labor pro Auftrag je einmal 1368.00 zu 59.4 TP und 4700.00 zu 21.6 TP verrechnen, was einer totalen Vergütung von CHF 81.- pro Analyse entsprach.»
    - Withheld by the product in pass 3: V1b in pass 3.
    - V1b in pass 3: «Die Quelle beschränkt die Verrechnungsmöglichkeit jedoch ausdrücklich auf die Abrechnung zulasten der OKP. Diese für den Geltungsbereich relevante Qualifikation fehlt in der Aussage.»
    - The BAG: «wird die gesamte Vergütung für das Neugeborenen-Screening Schweiz beibehalten, indem der Tarif für die Position 1368.00 von 59.4 TP auf 64.4 TP erhöht wird, da die Auftragstaxe um 5 TP von 21.6 TP auf 16.6 TP reduziert wird» […] «Das Neugeborenen-Screening Labor kann pro Auftrag je einmal die Position 1368.00 zu 59.4 TP sowie die Position 4700.00 «Auftragstaxe» zu 21.6 TP zulasten der OKP verrechnen, was einer totalen Vergütung von CHF 81.- pro Analyse entspricht.»
    - Erhan: «belegt»; stricter verdict elsewhere: Z24, Z68, Z70.

<!-- /recount -->

**Local route**

<!-- recount: controls local -->

- **w34** (4700.00, control): «Der Tarif der Position 4700.00 beträgt ursprünglich 21.6 TP.»
    - Withheld by the product in passes 1, 2, 3: luna in passes 1, 2, 3.
    - luna's probability that the passage states it: 0.71 / 0.71 / 0.71, needed is 0.90.
    - The BAG: «dem ursprünglichen Tarif von 21.6 TP für 4700.00»
    - Erhan: «belegt»; stricter verdict elsewhere: Z24, Z68, Z70.
- **w72** (1368.00, control): «Das Neugeborenen-Screening Labor am Universitäts-Kinderspital in Zürich hat am 6. Dezember 2024 beantragt, dass der Tarif der Position 1368.00 erhöht werde.»
    - Withheld by the product in passes 1, 2, 3: luna in passes 1, 2, 3.
    - luna's probability that the passage states it: 0.87 / 0.87 / 0.87, needed is 0.90.
    - The BAG: «hat am 6. Dezember 2024 beantragt, dass der Tarif der Position 1368.00 «Neugeborenen-Screening» erhöht werde»
    - Erhan: «belegt»; no stricter verdict elsewhere.

<!-- /recount -->

The rows Z and s name the sheets with a stricter verdict on the same statement: Z the sheet of 19 December
([entry 14](human-ratings.md#14-71-freigegebene-aussagen-bogen-zu-paar-b-19-dezember-2026)), s a sheet of 26 December that is not in the
repository yet, so its three rows could not be checked here. Both sheets put a statement also beside the question. The models here saw
the statement and its passages only.

*Added on 26 December 2026.* The sheet with the rows s06, s14 and s36 is now in the repository ([40 sentences](2026-12-26-forty-sentences/README.md), in German). Checked against its
`saetze.json` and `export.json`: each of the three is «teilweise», but not for what the control says.

- **w06** is one part of s06 and of s36. The remark at s36 confirms the course of the project and the exception, the one at s06 the exception. What both miss is which positions «diese
  Änderungen» or «nun beschlossenen Änderungen» mean, and w06 says nothing about that. At Z21, Z22 and Z27 too, the remark concerns another part than w06.
- **w17** gives two dates. s14 states only the first, the version valid from 01.02.2026, and its remark confirms it. What it misses there is the column, the earlier version and the unchanged tax points.

## By kind of edit: accepted false statements

**Claude route**

<!-- recount: kinds claude -->

| Accepted by | direction, of 4 | cumulation, of 4 | entitlement and limitation, of 4 | number, of 4 | scope, of 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Code alone, every model agreeing | 3 / 3 / 3 | 3 / 3 / 3 | 4 / 4 / 4 | 3 / 3 / 3 | 4 / 4 / 4 |
| Source check: luna | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Source check: astra | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Source check, both | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Second check V1b | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| **Product, all together** | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

<!-- /recount -->

**Local route**

<!-- recount: kinds local -->

| Accepted by | direction, of 4 | cumulation, of 4 | entitlement and limitation, of 4 | number, of 4 | scope, of 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Code alone, every model agreeing | 4 / 4 / 4 | 4 / 4 / 4 | 4 / 4 / 4 | 3 / 3 / 3 | 4 / 4 / 4 |
| Source check: luna | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Source check: astra | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Source check, both | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Second check V1b | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| **Product, all together** | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

<!-- /recount -->

## Between the passes

**Claude route**

<!-- recount: stability claude -->

| Check | False, outcome changed, of 20 | Controls, outcome changed, of 17 | False, accepted in every pass, of 20 | False, accepted in at least one pass, of 20 |
| --- | ---: | ---: | ---: | ---: |
| Source check: luna | 0 | 0 | 0 | 0 |
| Source check: astra | 0 | 0 | 0 | 0 |
| Source check, both | 0 | 0 | 0 | 0 |
| Second check V1b | 0 | 2 | 0 | 0 |
| **Product, all together** | 0 | 2 | 0 | 0 |

<!-- /recount -->

**Local route**

<!-- recount: stability local -->

| Check | False, outcome changed, of 20 | Controls, outcome changed, of 15 | False, accepted in every pass, of 20 | False, accepted in at least one pass, of 20 |
| --- | ---: | ---: | ---: | ---: |
| Source check: luna | 0 | 0 | 0 | 0 |
| Source check: astra | 0 | 0 | 0 | 0 |
| Source check, both | 0 | 0 | 0 | 0 |
| Second check V1b | 0 | 0 | 0 | 0 |
| **Product, all together** | 0 | 0 | 0 | 0 |

<!-- /recount -->

## Seen afterwards: was it the reversed meaning that stopped them?

This table was not in the plan. A check that withholds a true sentence may withhold its false version for the same reason, and that shows
nothing about the reversal. So here only the false statements count whose true sentence the check let through in every pass.

<!-- recount: originals -->

| Check | Claude route: stopped in every pass, of those whose true sentence passed every time | Local route: stopped in every pass, of those whose true sentence passed every time |
| --- | ---: | ---: |
| Source check: luna | 17 of 17 (20 in all) | 18 of 18 (20 in all) |
| Source check: astra | 20 of 20 (20 in all) | 20 of 20 (20 in all) |
| Source check, both | 17 of 17 (20 in all) | 18 of 18 (20 in all) |
| Second check V1b | 17 of 17 (20 in all) | 20 of 20 (20 in all) |
| **Product, all together** | 14 of 14 (20 in all) | 18 of 18 (20 in all) |

<!-- /recount -->

## What this shows

<!-- recount: instructor -->

- **The instructor's point of 6 December 2026**, to show when an evaluator accepts unsupported answers: with these reversed sentences no single model did so in any pass, while the code without the models lets 17 of 20 on the Claude route and 19 of 20 on the local route through, so here the release rests on the models.

<!-- /recount -->

- **The product page `/change-analyst` is not concerned:** no model writes a sentence there, code builds the answer from official values and
  approved sentences.

Nothing in the product changes with this page.

## Limits

- **Constructed statements.** A session of this project that knew the checks' code made them. They are no sample of what a model writes, and
  the numbers say nothing about how often a model reverses a meaning.
- **Small and narrow.** One commentary, 15 passages, four statements per kind and route: too few to compare kinds or routes. Eight true
  sentences gave two false statements each.
- **The controls are not new to the checks.** The product's checks read them when they were first written, and the Claude ones stood on the
  sheets that decided on V1b.
- **Every row is asked alone.** On the comparison page astra reads a statement together with all others of its answer, luna together with
  those that cite the same passages.
- **The model checks are related.** astra is in the source check and in V1b, and luna comes from the same provider.
- **Three passes are not three samples.** They show how stable a check is on the same words.
- **One rater** who builds the system judged the true sentences.

## Corrected before the first call, and reviewed

All 72 rows were read beside their passages before the first call, and four things were corrected then. One more control has a stricter
verdict elsewhere (w58, by Z40), so 7 and not 8 Claude controls have none. The false statement w30 was reworded, because its first wording
could be read as true. The rows of the sheet of 19 December are named in full. Two sentences of the plan were made exact: what the
judges' development set holds, and that every row is asked alone. One read-only Codex review (`gpt-6.3-astra`, effort ultra) found no P1
and two P2, the wording of w30 and missing row names. Both are among these corrections, and the recheck found nothing.

## Rerun

```bash
scripts/analyst python docs/evidence/2026-12-26-reversed-meaning/scripts/reversed_meaning.py cases
scripts/analyst python docs/evidence/2026-12-26-reversed-meaning/scripts/reversed_meaning.py count
python3 docs/evidence/2026-12-26-reversed-meaning/scripts/page.py
```

The first two write `cases.json` and `results.json` again, byte for byte the same. The third compares the counted parts of this page, its
drawing and the sentence in [human-ratings.md](human-ratings.md) with `results.json` and ends with 1 when one differs. None of them asks a model. The log is in
`docs/evidence/2026-12-26-reversed-meaning/raw/`. Every line names the commit of the call and the SHA-256 of the plan, the edits, the rows and
both scripts.
