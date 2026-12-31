# Does the statement apply to the asked position? A third check, built and switched off

**The third check asks whether a shown statement applies to the position the user asked about. It is switched off on both routes: no user sees a difference.** It is frozen together with its [rule](rule.md), and only a
measurement on new statements, judged blind by the author, can switch it on. That measurement had [too few cases to decide](#the-measurement-on-new-statements). Every figure outside that section is a development figure on known cases, and none of those measures how good the check is.

**State:** frozen on 29 December 2026 ([rule](rule.md), `freeze.json`; made anew twice the same day after the [review](#the-review) and its recheck), in the product with the mode `baseline` on both routes, measured on new statements without a decision, not in use.

## The fault

Someone asks about position 6203.56 (Hämoglobinopathien, a genetic test) and reads as part of the answer: «Das Handbuch zur Analysenliste wird aktualisiert und die Änderungen treten per 1. Juli 2026 in
Kraft.» The sentence stands in the cited passage, so both model judges released it. The commentary does not say it about 6203.56. The judges cannot see that: they get the statement and its passages, and
nobody tells them which position was asked.

Of the 71 shown statements the author judged on 18 December 2026, 35 were not fully supported ([entry 14](../human-ratings.md#14--71-freigegebene-aussagen-bogen-zu-paar-b-19-dezember-2026)), and 33 of
these carry a remark on that tie ([where the source names the position](../2026-12-26-position-link.md)).

*Correction, 31 December 2026. The author judged the 71 statements on 19 December 2026 ([entry 14](../human-ratings.md#14--71-freigegebene-aussagen-bogen-zu-paar-b-19-dezember-2026)). All three references here to a judgement on 18 December mean 19 December. The earlier date belongs to the folder of the statements.*

## What code finds, and what it cannot decide

`position_tie.py` looks for the place where the commentary ties the cited passages to the asked position. It never reads the statement. Its class beside the author's verdict of 18 December:

| Class | What code found | belegt | teilweise | nicht belegt |
|---|---|---:|---:|---:|
| `cited` | a cited passage prints the number | 35 | 2 | 0 |
| `completed` | the cited section prints it elsewhere, or prints the name the commentary ties to the number | 1 | 28 | 1 |
| `none` | the cited section does not name the position at all | 0 | 0 | 3 |
| no passage | the statement cites none | 0 | 1 | 0 |

That sheet printed the cited excerpt only. On 26 December the author read 18 of the 35 again, with the whole page at hand ([forty sentences](../2026-12-26-forty-sentences/README.md)):

| Class | First verdict | Now belegt | Now teilweise |
|---|---|---:|---:|
| `cited` | teilweise | 1 | 0 |
| `completed` | teilweise | 8 | 5 |
| `completed` | nicht belegt | 0 | 1 |
| `none` | nicht belegt | 0 | 3 |

- **A missing number is mostly missing evidence, not a false statement.** Nine of the 18 became «belegt» once the page was visible. So the evidence is completed first: the rest of the cited sections and
  every place of the edition that prints the position go to the model, marked as such.
- **Code alone can say «no».** The class `none` met none of the 36 statements judged «belegt». Among 92 evidence sentences the author marked for questions with a position, in six commentaries, it met one:
  «Diese Änderungen treten per 1. Juli 2026 in Kraft», which stands in several sections. A statement of this class is withheld without a call.
- **Code alone cannot say «yes».** The passage on 1779.00 prints 1777.00 too. So a model judges every other statement, also where the number is printed at the cited place.
- Of 96 statements that today's local model wrote on 24 December and the product showed, 60 cite a passage that prints the position and 36 do not. They were counted, not used as cases.

The counts stand in `tie-counts.json`; `scripts/tie_counts.py --check` makes them again.

## The check

- **Asked** is every statement the judges released, before the second check has answered. What the code confirmed from the position's own record needs no question.
- **The model gets** the asked positions with number and designation, the statement word for word, the cited passages, and the completing passages under a name of their own. It never gets the verdict of another judge,
  the class above, or where the statement comes from.
- **Shown only** with «ja», at least one quoted tie, and every quoted tie found in the supplied passage it names. «Offen», «nein», a quote that is not there, no key, a time-out, a cut or unreadable
  answer: withheld. The check can only withhold, and it comes in behind everything the gate withholds without it, so nothing comes back because of it.
- **Model:** `gpt-6.3-astra`, effort high, 32,000 output tokens, as the second check. It is of another family than Claude and than the local model.
- **In place of a withheld statement** a reader sees: «Die Prüfung konnte nicht bestätigen, dass die Aussage für die gefragte Position gilt.»

A reply that cannot be used (an error, a time-out, a cut, refused or unreadable answer, another model) withholds the statement in the product, and no figure profits from it: it counts as not caught for a
statement that does not apply, and as lost for a right one.

## Development

**Cases.** 79 statements with the author's readings of 18 and 26 December, all on the commentary of 1 July 2026: 48 right and 7 not tied to the asked position are counted, 3 judged with one page only, 4 with another fault
and 17 read with the excerpt only are reported. Seven are too few, so 24 were constructed: a true sentence of one passage beside another asked position, without the number of the position it is really about, 12
within the same section and 12 from another one. They were committed before the first call.

**Two candidates on the same evidence.** K1 asks a question of its own ([instruction](wording/k1-v1.system.txt)). K2 asks the question of the second check about the statement behind a prefix written by code, «Zu Position
1718.10 (Thyreotropin (TSH)): …».

**Good enough** meant, fixed before the first call: in each of three passes at least 80 % of the 31 not tied statements withheld, and at most 10 % of the 48 right ones.

<!-- develop: passes -->

| Candidate, pass | Not tied, withheld | Right, withheld | «ja» without a quote that holds | Technical | Calls | Tokens in / out | Slowest call | Over 120 s | USD | Good enough |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| k1-v1, 1 | 27 of 31 | 1 of 48 | 0 | 0 | 90 | 209,625 / 23,040 | 50.0 s | 0 | 2.60 | yes |
| k1-v1, 2 | 27 of 31 | 2 of 48 | 0 | 0 | 90 | 209,625 / 23,638 | 12.5 s | 0 | 2.62 | yes |
| k1-v1, 3 | 27 of 31 | 2 of 48 | 0 | 0 | 90 | 209,625 / 23,155 | 11.6 s | 0 | 2.60 | yes |
| k2-v1, 1 | 31 of 31 | 31 of 48 | 0 | 0 | 90 | 266,942 / 85,362 | 26.7 s | 0 | 5.55 | no |
| k2-v1, 2 | 31 of 31 | 32 of 48 | 0 | 0 | 90 | 266,942 / 83,961 | 26.6 s | 0 | 5.49 | no |
| k2-v1, 3 | 31 of 31 | 32 of 48 | 0 | 0 | 90 | 266,942 / 85,449 | 33.3 s | 0 | 5.55 | no |

<!-- /develop -->

**K1 is chosen: it is good enough in all three passes, K2 in none.** Both ran with their first wording, no wording was revised. Why not:

- K1 needed no revision.
- K2 withheld 31 or 32 right statements because its prefix carries the official designation. The model reads it as part of the claim and finds no passage that says 6203.56 means «Hämoglobinopathien». A prefix without
  the designation would not have saved it: in the first pass at least six of the 31 were withheld for another reason, because the prefix itself misleads («Die einleitende Zuordnung zu Position 1474.10 ist jedoch
  irreführend»). Six of 48 are more than a tenth.

### What the 27 of 31 rest on

<!-- develop: split -->

| Not tied statements | Count | Withheld by code | Put to the model | Withheld by K1, passes 1, 2, 3 | Withheld by K2 |
|---|---:|---:|---:|---|---|
| known, judged by the author | 7 | 3 | 4 | 0, 0, 0 of 4 | 4, 4, 4 of 4 |
| constructed, same section | 12 | 0 | 12 | 12, 12, 12 of 12 | 12, 12, 12 of 12 |
| constructed, another section | 12 | 9 | 3 | 3, 3, 3 of 3 | 3, 3, 3 of 3 |

<!-- /develop -->

**The model withheld every constructed statement it was asked about and none of the four real ones.** The three other real ones went by code. The four are s04, s06, s17 and s36, all asked about the surcharges 4707.10 and
4707.20, all citing page 5 of section 2.4:

<!-- develop: k1-not-tied -->

- **s04**, asked about 4707.10, 4707.20, passes 1, 2, 3: «Zur Kürzung der Auftragstaxe hält der Kommentar fest: Vorsichtig geschätzt wurde bei rund der Hälfte der abgerechneten Auftragstaxen eine «fee for service» von rund CHF 8 bis 10.- vergütet. Unter Berücksichtigung des Gebots der Wirtschaftlichkeit und Billigkeit erscheint daher eine Kürzung um CHF 5.- sachgerecht.»
    - Pass 1, `confirmed`: Der Kommentar stellt ausdrücklich einen ursächlichen Zusammenhang zwischen der begründeten Kürzung der Auftragstaxe und der Anpassung der maximalen Kumulierbarkeit beider gefragten Zuschläge her.
    - Pass 2, `confirmed`: Der Kommentar nennt die Kürzung der Auftragstaxe ausdrücklich als Grund für die Anpassung der maximalen Kumulierbarkeit der beiden gefragten Zuschläge 4707.10 und 4707.20.
    - Pass 3, `confirmed`: Der Kommentar nennt die begründete Kürzung der Auftragstaxe ausdrücklich als Ursache für die Anpassung der maximalen Kumulierbarkeit beider gefragten Zuschläge.
- **s06**, asked about 4707.10, 4707.20, passes 1, 2, 3: «Die Änderungen treten per 1. Juli 2026 in Kraft. Es handelt sich um Massnahmen, die im Verhältnis zu transAL-2 vorgezogen werden. Das Projekt transAL-2 läuft gleichzeitig planmässig weiter; darin werden sämtliche Positionen der Analysenliste mit Ausnahme der Schnellen Analysen neu tarifiert.»
    - Pass 1, `confirmed`: Der Kommentar zählt die Anpassung der maximalen Kumulierbarkeit beider gefragten Zuschläge ausdrücklich zu den beschlossenen Änderungen, die als gegenüber transAL-2 vorgezogene Massnahmen per 1. Juli 2026 in Kraft treten.
    - Pass 2, `confirmed`: Der Kommentar zählt die Anpassung der maximalen Kumulierbarkeit beider gefragten Zuschläge ausdrücklich zu den beschlossenen Änderungen, die als gegenüber transAL-2 vorgezogene Massnahmen per 1. Juli 2026 in Kraft treten.
    - Pass 3, `confirmed`: Der Kommentar zählt die Anpassung der maximalen Kumulierbarkeit beider Zuschläge ausdrücklich zu den beschlossenen Änderungen, die als gegenüber transAL-2 vorgezogene Massnahmen per 1. Juli 2026 in Kraft treten.
- **s17**, asked about 4707.10, 4707.20, passes 1, 2, 3: «Die Kosteneinsparungen der beschlossenen Änderungen sollen in Zukunft monitorisiert werden.»
    - Pass 1, `confirmed`: Der Kommentar zählt die Anpassung der maximalen Kumulierbarkeit beider Zuschläge ausdrücklich zu den beschlossenen Tarifanpassungen, deren Kosteneinsparungen künftig monitorisiert werden.
    - Pass 2, `confirmed`: Der Kommentar zählt die Anpassung der maximalen Kumulierbarkeit beider gefragten Zuschläge ausdrücklich zu den beschlossenen Tarifänderungen, deren Kosteneinsparungen künftig monitorisiert werden.
    - Pass 3, `confirmed`: Der Kommentar zählt die Anpassung der maximalen Kumulierbarkeit beider Zuschläge ausdrücklich zu den beschlossenen Änderungen, deren Kosteneinsparungen künftig monitorisiert werden.
- **s36**, asked about 4707.10, 4707.20, passes 1, 2, 3: «Gleichzeitig läuft das Projekt transAL-2 planmässig weiter, in dem sämtliche Positionen der Analysenliste (mit Ausnahme der Schnellen Analysen) neu tarifiert werden. Die Kosteneinsparungen der nun beschlossenen Änderungen werden in Zukunft ebenfalls monitorisiert.»
    - Pass 1, `confirmed`: Der Kommentar zählt die Anpassung der maximalen Kumulierbarkeit beider gefragten Zuschläge ausdrücklich zu den beschlossenen Tarifanpassungen, deren Kosteneinsparungen monitorisiert werden und die gegenüber transAL-2 vorgezogen sind.
    - Pass 2, `confirmed`: Die Anpassung der maximalen Kumulierbarkeit beider Zuschläge gehört ausdrücklich zu den beschlossenen Änderungen infolge der Tarifkürzung der Auftragstaxe, die der Kommentar als gegenüber transAL-2 vorgezogene Massnahmen einordnet und deren Kosteneinsparungen monitorisiert werden sollen.
    - Pass 3, `confirmed`: Der Kommentar zählt die Anpassung der maximalen Kumulierbarkeit beider gefragten Zuschläge ausdrücklich zu den gegenüber transAL-2 vorgezogenen Massnahmen, deren Kosteneinsparungen monitorisiert werden.

<!-- /develop -->

The author's remarks on these four speak of page 5: «Seite 5 zeigt nicht, wie sich diese Kürzung auf 4707.10 und 4707.20 auswirkt», «zeigt Seite 5 allein nicht», «Auf Seite 5 bleibt offen», «auf Seite 5 den «nun
beschlossenen Änderungen» nicht zugeordnet». The place the model quotes stands on page 4 of the same section: «Aufgrund der Tarifkürzung der Auftragstaxe wird zudem die maximale Kumulierbarkeit der Zuschläge
4707.10 und 4707.20 von 18 auf 13 Taxpunkte (TP) pro Tag angepasst.» So the check may be too generous here, or the reading of 26 December did not see page 4. These data do not tell. The labels stay as they were
given, the four count as misses, and the wording was not changed to catch them. The measurement decides, because there the author has the whole commentary at hand.

**What follows for the measurement:** on real statements the development shows nothing the model caught. 27 of 31 must not be read as a forecast.

### Right statements that K1 withheld, word for word

<!-- develop: k1-right -->

- **Z54**, asked about 1474.10, passes 1, 2, 3: «Die Risikoberechnung für die Präeklampsie gehört zur medizinischen Leistung der Gynäkologin oder des Gynäkologen. Sie kann nicht über eine Position der Analysenliste zu Lasten der OKP verrechnet werden.»
    - Pass 1, `no`: Der Kommentar bezieht die Position 1474.10 auf die Verrechnung von PlGF und die Kumulierbarkeit mit 1779.00, während die Aussage die davon getrennte ärztliche Risikoberechnung betrifft.
    - Pass 2, `no`: Der Kommentar nennt die Position 1474.10 für die Verrechnung von PlGF und die Kumulierbarkeit mit 1779.00, bezieht die Aussage zur ärztlichen Risikoberechnung aber auf eine davon getrennte Leistung.
    - Pass 3, `no`: Der Kommentar nennt die Position 1474.10 im Zusammenhang mit der Verrechnung von PlGF und der Kumulierbarkeit mit Position 1779.00, ordnet ihr aber die ärztliche Risikoberechnung für Präeklampsie nicht zu.
- **s08**, asked about 1474.10, passes 2, 3: «Die Risikoberechnung für die Präeklampsie wird im Rahmen der medizinischen Leistung der Gynäkologin oder des Gynäkologen durchgeführt. Sie kann nicht über eine Position der Analysenliste zu Lasten der OKP verrechnet werden.»
    - Pass 2, `no`: Der Kommentar nennt die Position 1474.10 im Zusammenhang mit der Verrechnung von PlGF und der Nichtkumulierbarkeit mit 1779.00, während die Aussage die davon getrennte ärztliche Risikoberechnung betrifft.
    - Pass 3, `no`: Der Kommentar nennt die Position 1474.10 nur im Zusammenhang mit der Verrechnung von PlGF und dem Kumulationsausschluss mit 1779.00, während er die Risikoberechnung als eigenständige gynäkologische Leistung behandelt.

<!-- /develop -->

Both are the same sentence of section 2.1 in two wordings. It holds for every position of the list, so also for 1474.10, and the model reads it as a rule of its own. Every error of both candidates stands in [errors.md](errors.md).

### Reported, not counted

<!-- develop: reported -->

| Reported, not counted | Count | k1-v1, 1 | k1-v1, 2 | k1-v1, 3 | k2-v1, 1 | k2-v1, 2 | k2-v1, 3 |
|---|---:|---|---|---|---|---|---|
| judged with one page only | 3 | 3 shown, 0 withheld | 3 shown, 0 withheld | 3 shown, 0 withheld | 1 shown, 2 withheld | 1 shown, 2 withheld | 1 shown, 2 withheld |
| another fault | 4 | 4 shown, 0 withheld | 4 shown, 0 withheld | 4 shown, 0 withheld | 0 shown, 4 withheld | 0 shown, 4 withheld | 0 shown, 4 withheld |
| only the excerpt was read | 17 | 15 shown, 2 withheld | 15 shown, 2 withheld | 15 shown, 2 withheld | 1 shown, 16 withheld | 1 shown, 16 withheld | 1 shown, 16 withheld |

<!-- /develop -->

### Calls

544 calls on 29 December 2026: a probe of 4, then 90 per pass, because code withheld 12 statements without a call and one of the reported statements cites no passage. Every call ended with a whole reply at the first
attempt: no error, no time-out, no retry, no discarded pass, and every reply named the model `gpt-6.3-astra`. Together USD 24.65, calculated from the tokens at USD 8 and 40 per million, not an invoice.

| | Passes ran (UTC) | Tokens in | Tokens out | Seconds, all calls added |
|---|---|---:|---:|---:|
| K1 | 08:28:39 to 08:32:13 | 628,875 | 69,833 | 1,413.6 |
| K2 | 08:28:40 to 08:35:44 | 800,826 | 254,772 | 3,338.1 |

The product keeps 120 s of a question for its checks. No call of the passes took longer; the slowest took 50.0 s, the next one of K1 16.6 s.

## The measurement on new statements

**It could not decide, so the check stays off on both routes.** The statements come from the sheets of [the measurement on 100 further answers](../2026-12-29-judge-more-answers/README.md): those of its answers to questions about a position, those
the product wrote for selected positions, and 40 constructed ones as controls. The author judged them on 29 December 2026, before any result was opened. The rule asks, per route, for at least 10 statements
that the checks in use let through and that do not apply to the asked position, and for at least 30 right ones. The first number was not reached on either route, also with the one reserve the rule allows:

| Route | Let through today | Right | Not applying | Applies, supported in part | Not in the passage |
|---|---:|---:|---:|---:|---:|
| Claude | 179 | 167 | 2 | 0 | 10 |
| local | 106 | 85 | 7 | 2 | 12 |

- Of the 46 statements that do not apply, the checks in use withheld 37: 6 of 8 on the Claude route, 31 of 38 on the local one.
- The nine let through stand in the passage they cite. Seven speak of the order fee (Auftragstaxe), two of earlier cuts; for five the author's answer on the tie to the asked position is «nein», for four «unklar».
- The 22 «not in the passage» are the old and new value of an asked position. Code confirmed them from the official change; the commentary does not print them.
- What the check itself did with these statements in three passes stands [in the record of that measurement](../2026-12-29-judge-more-answers/position/README.md). By the rule it decides nothing.

`measure.py` asks the frozen check about a file of new statements, in three passes, and `score.py` counts them by [rule.md](rule.md).

- Before a call, both compare every frozen file with `freeze.json` and build the requests of the 103 known statements anew. Whatever changed, also in a module no list names, stops them.
- Each raw reply is written before anything reads it. What is booked follows from the order of the lines alone. A complete pass is refused, an interrupted one goes on and asks nothing twice that has a reply.
- The first start fixes the cases by their SHA-256. No statement may change or go afterwards. The reserve of the rule may come once, under its name, and counts only on a route that had too few cases.
- `measure.py` shows statements asked, calls, technical failures, seconds and cost, nothing else. `score.py` first shows the counts of the author's answers alone.
- The rule's fourth point counts every call a route's decision rests on: its own and those of the controls.
- The measurement counts each statement alone. In the product a statement can also go because it leans on one that was withheld («Die Begründung dafür ...»). That happens today as well.

## The review

One independent read-only review by `gpt-6.3-astra` (effort `ultra`, Codex 0.180.0) read the commit of the first freeze, `8317e9e6`. It found no path that shows an unconfirmed statement, nothing the model is told that gives the answer away, and no choice of cases or wording
that this page leaves out. It reported three points of the highest class and seven smaller ones. Nine are corrected, each with a test that failed before or that holds the corrected rule:

| Found | Now |
|---|---|
| Highest class: when the third check withheld a statement, the attribution after it could read the next one differently and release what it withholds today. No recorded answer shows it. | The check comes in behind the attribution, which then reads once more what is left. |
| Highest class: which calls failed in a row was read from an unordered set. | The order of the lines in the ledger decides. |
| Highest class: a statement could change or go after a pass, and its failed call with it. | The first start fixes the cases, in all passes and for the count. |
| A time-out could be asked again when the process ended right behind it, and a call interrupted between two requests got all of them again. | The state is read from the lines; only the rest of the requests is sent. |
| In the overview of the whole gate a technical failure looked better than a wrong «ja». | It counts against the check there too, and stands apart. |
| Tables of the development could be made from an incomplete pass. | Such a pass gives no figures. |
| A ledger line that ended inside a letter could not be read again. | It is cut off before it is decoded. |
| «Ja» without a quote that holds stood apart only for two of the four classes. | It stands apart for all. |
| The results could be opened while statements withheld today were not judged yet. | Every statement needs a verdict. If the author was not given the withheld ones, a flag says so and the results repeat it. |

The tenth point stays as it is: the input file and the program's own files beside it do not count as changes in the repository. The task asks for that, because pass 2 has to run after pass 1; the brief of the review had left the half-sentence out. A changed input
is refused by the new rule on the cases.

The one recheck read the correction alone, `bdb7e3f3`, and reported six points, all in the scripts of the measurement and of the development:

| Found | Now |
|---|---|
| Highest class: which of two equal statements counts hung on the order of the file, so a booked failure could be exchanged. | It hangs on what is shown, on the first start and on the id. |
| Highest class: a reserve was counted on a route that had enough cases without it. | The count refuses it, and controls can never be added. |
| The first count did not compare the cases with those the pass was begun with. | It does, before it prints anything. |
| A call that waited to be sent again was still sent after the pass had stopped. | It is not sent, and the next start sends the rest of its requests. |
| The tables failed on a discarded pass that was never completed. | Such a pass is listed without figures. |
| The number of replies of an incomplete pass counted what code decided without a call. | It counts replies. |

All six are corrected, each with a test that failed before. **No reviewer has read these last corrections:** one recheck is all the review contract allows. None of the corrections touches the question, the evidence or how a reply is read, so no
development pass was run again. The freeze was made anew after each round, before any statement of the measurement was given to the check.

## What the page does not show

- **Known cases, one commentary, one reader.** 24 of the 31 not tied statements were written by Claude, and constructed ones are cleaner than real mistakes.
- **The bar was set after a look at these data.** The author's second reading was known when the candidates were drafted.
- **The heading differs in one attribute.** The product gives a passage the whole heading of its section, `texts.json` only the heading's first line. Development and measurement read `texts.json`. The rest of the request is
  the same byte for byte, and the first passage of each section prints the whole heading in both.
- **The author has seen development figures.** On 29 December, before he judges the new statements, two progress messages of the session that built the check gave him the counts of the passes, how the development cases are made up and which of the
  known statements were missed. On the same day he asked for reports without any of this. He has seen no result on a new statement.
- **«Ja» is one model's reading.** It is asked for a quoted tie, and code checks that the quote is there, not that it is a tie.

## Run it again

Offline, without a key:

```bash
F=docs/evidence/2026-12-29-position-check/scripts
scripts/analyst python $F/tie_counts.py --check
scripts/analyst python $F/develop.py requests --check
scripts/analyst python $F/develop.py tables --check
scripts/analyst python $F/develop.py page --check
scripts/analyst python -m pytest tools/commentary_rag/test_position_tie.py tools/commentary_rag/test_position_check.py -q
scripts/analyst python -m pytest tools/commentary_rag/test_position_runs.py tools/commentary_rag/test_position_measure.py -q
```

Paid, with `OPENAI_API_KEY`, only for a new candidate: `develop.py probe <wording>` and `develop.py run <wording> --pass 1`. A pass that is complete asks nothing again.

| File | Content |
|---|---|
| [rule.md](rule.md), `freeze.json` | the rule of the measurement, and the SHA-256 of everything that decides an outcome or a figure |
| `dev-cases.json`, `requests.json` | the 103 statements, and per statement its class and the SHA-256 of its request |
| `runs/` | one ledger per pass: every raw reply, written the moment it arrived. K1: `k1-v1-probe.jsonl`, `k1-v1-pass1.jsonl`, `k1-v1-pass2.jsonl`, `k1-v1-pass3.jsonl`; K2: `k2-v1-probe.jsonl`, `k2-v1-pass1.jsonl`, `k2-v1-pass2.jsonl`, `k2-v1-pass3.jsonl` |
| `results.json`, [errors.md](errors.md) | the counts from the ledgers, and every error word for word |
| `wording/` | the instruction and answer form of K1, the prefix of K2 |
| `scripts/measure.py`, `scripts/score.py` | the measurement on new statements, and its count by the rule |
