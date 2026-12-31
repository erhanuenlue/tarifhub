# Was Erhan an den Antworten des Produkts fand

«In der zweiten Runde fehlten bei zehn Antworten zwei Sätze des BAG. Nach der Korrektur fand Erhan dort keine Lücke mehr, und auch an sechs neu gezeigten
Antworten keinen Mangel.»

**Das gehört immer dazu:** Die Antworten sind bewusst ausgewählt. Beurteilt hat sie eine einzige Person, Erhan Ünlü. Er ist der Autor des Projekts, hat die gezeigten
Sätze selbst freigegeben und kannte ab der zweiten Runde den Befund. Es geht um ein einziges Paar von Fassungen der Analysenliste. Über alle 174 Positionen
sagen diese Zahlen nichts. Die sechs neu gezeigten sind zwei Gruppen mit eigenem Nenner: 5 von 5 und 1 von 1. Dort bekam jede der drei Fragen ein «ja». Zu einer dieser Antworten, 1314.00,
schrieb er trotzdem eine Bemerkung zu einem fehlenden Bezug ([Runde 3](#runde-3)).

## Worum es geht

Die Analysenliste des Bundesamts für Gesundheit (BAG) sagt, wie viel ein Labor für eine Analyse verrechnen darf. Jede Analyse hat dort eine Position mit einer
Nummer. Vom 1. Januar zum 1. Juli 2026 haben sich 174 Positionen geändert. Die Seite `/change-analyst` beantwortet zu jeder die Frage, was sich ändert und
warum. Kein Modell schreibt diese Antworten: Code baut sie aus den amtlichen Werten und aus Sätzen des BAG-Kommentars, die Erhan einzeln freigegeben hat.

Vom 24. bis zum 25. Dezember 2026 las er ausgewählte Antworten am Original und beurteilte sie: zuerst sechs, danach in drei Runden eine Stichprobe. Zwischen den
Runden wurde korrigiert, was er gefunden hatte. Diese Seite zählt seine Urteile und zeigt seine Worte. Jedes «nein» bleibt mit seinem Datum stehen, auch
wenn die Antwort später korrigiert wurde.

## Die Zahlen

<!-- recount: overview -->

| Runde und Gruppe | korrekt | vollständig | brauchbar |
| --- | ---: | ---: | ---: |
| 24. Dezember, sechs Antworten | 6 von 6 | 4 von 4 | 4 von 4 |
| Runde 1, 20 Antworten | 19 von 20 | 16 von 20 | 14 von 20 |
| Runde 2, dieselben 20 | 20 von 20 | 15 von 20 | 20 von 20 |
| Runde 2, fünf nie gezeigte | 5 von 5 | 0 von 5 | 5 von 5 |
| Runde 3, die zehn aus Runde 2 | 10 von 10 | 10 von 10 (in Runde 2: 0 von 10) | 10 von 10 |
| Runde 3, 1374.00 und 4707.20 | 2 von 2 | 2 von 2 | 2 von 2 |
| Runde 3, fünf nie gezeigte | 5 von 5 | 5 von 5 | 5 von 5 |
| Runde 3, 1314.00, nie gezeigt | 1 von 1 | 1 von 1 | 1 von 1 |

<!-- /recount -->

**So sind die Zahlen zu lesen:** Jede Zeile hat ihren eigenen Nenner. Die Zeilen lassen sich nicht zusammenzählen, denn viele Antworten kommen mehrmals vor, und
die späteren Runden folgen auf Korrekturen, die von diesen Antworten ausgingen. In den Nachrichten von Erhan stehen auch Prozentwerte und eine Gesamtzeile. Diese Seite
übernimmt sie nicht.

Am 24. Dezember beurteilte er 1368.00 und das Paar mit 4700.00 nur mit «korrekt». «Vollständig» und «brauchbar» hatte er für beide schon am Vortag beurteilt
([Eintrag 28](../human-ratings.md#28--urteil-über-136800-und-das-paar-mit-dem-ergebnis-zuerst-23-dezember-2026)).

Zu Runde 2 schrieb er: «Ich habe die Vollständigkeit hier strenger beurteilt als in Runde 1. Der niedrigere Wert belegt deshalb für sich genommen keine technische
Verschlechterung.»

## Die drei Fragen

In jeder Runde standen dieselben drei Fragen auf dem Bogen:

| Frage | Wortlaut |
|---|---|
| Korrekt? | Alles, was dasteht, stimmt mit dem Original des BAG überein, und nichts davon führt in die Irre. |
| Vollständig? | Die Antwort deckt die Frage ab. Vom Material des BAG fehlt nichts Wesentliches. |
| Brauchbar? | Man findet und versteht ohne Umwege, was sich ändert und warum, und kann damit arbeiten. |

Der Hinweis zu 6299.50 ist keine Antwort. Er steht bei der Liste der Positionen und erklärt, warum diese Position nicht unter den 174 ist. Für ihn lauteten die Fragen:

| Frage | Wortlaut |
|---|---|
| Korrekt? | Was der Hinweis sagt, stimmt mit den vier Dateien des BAG überein. |
| Vollständig? | Der Hinweis nennt alles Wesentliche, um zu verstehen, warum die Position nicht in der Liste steht. |
| Brauchbar? | Man versteht den Hinweis ohne Umwege und findet die Stellen in den Dateien. |

## Wie die Antworten ausgewählt wurden

- **24. Dezember, Stand `dbc2b549`:** die sechs Antworten der vorbereiteten Fragen, vier Positionen und zwei Paare.
- **Runde 1, Stand `cb954a80`:** 20 Antworten. Vier kannte er schon: 1012.00, 1745.00, ihr Paar und das Paar 4700.00 mit 1368.00. Dazu kamen 15 andere, je eine für jede Art
  der Änderung unter den übrigen 170 Positionen, und der Hinweis zu 6299.50. Eine Art ist die Menge der geänderten Spalten zusammen mit den freigegebenen Sätzen und ihren
  Rollen. 6299.61 und 6206.55 standen vorher fest, weil sich dort die Dateien des BAG widersprechen. Wo eine andere Art mehrere Positionen hat, zog ein fester
  Zufallsstart eine davon.
- **Runde 2, Stand `594ae168`:** dieselben 20 und fünf nie gezeigte. Diese fünf stammen aus den vier Arten mit zusammen 131 Positionen und waren gezogen, bevor die Korrektur
  geschrieben war.
- **Runde 3, Stand `2e396729`:** 18 Antworten in vier Gruppen. Zehn waren in Runde 2 unvollständig. 1374.00 und 4707.20 hatten zweimal in allen drei Fragen ein «ja», ihre
  Anzeige hatte sich aber geändert. Fünf nie gezeigte stammen aus denselben 132 Positionen wie die zehn, und eine nie gezeigte, 1314.00, aus den zehn gesenkten Analysen. Umfang,
  Gruppen und Auswertung standen vor der Korrektur fest.

**Die Regel zum Aufhören** bestätigte Erhan am 25. Dezember 2026 um 00:45 Uhr, nach Runde 1, vor der ersten Korrektur und vor Runde 2: Was falsch oder irreführend ist, wird immer
korrigiert und neu beurteilt. Fehlt eine wichtige Aussage, wird sie ergänzt. Was nur die Darstellung betrifft, wird eine dokumentierte Grenze. Runde 3 war die letzte geplante.
Die Uhrzeit ist Erhans Angabe, keine Datei im Repository hält sie fest. Dasselbe gilt dafür, dass Ziehung, Gruppen und Auswertung vor der jeweiligen Korrektur feststanden: Die Ziehungen tragen nur
ihr Datum.

Die 15 Arten sind sehr verschieden gross. Die letzte Spalte zählt, wie viele der 170 Positionen zu jeder gehören:

<!-- recount: kinds -->

| Was sich in der Liste ändert | Antwort in Runde 1 | Wahl | später aus derselben Art | Positionen der Art |
| --- | --- | --- | --- | ---: |
| Bemerkungen | 6217.60 | ausgelost | 6284.60 (Runde 2), 6230.56 (Runde 2), 6286.60 (Runde 3), 6203.56 (Runde 3), 6285.56 (Runde 3), 6246.56 (Runde 3) | 120 |
| Limitationen | 6299.59 | ausgelost | keine | 13 |
| Taxpunkte | 1374.00 | ausgelost | 1314.00 (Runde 3) | 10 |
| Limitationen und Bemerkungen | 6279.56 | ausgelost | 6287.56 (Runde 2), 6272.56 (Runde 3) | 7 |
| Bemerkungen | 1653.00 | ausgelost | keine | 5 |
| Limitationen | 6500.53 | ausgelost | keine | 3 |
| Kumulierbarkeit | 4707.20 | ausgelost | keine | 2 |
| Limitationen und Bemerkungen | 6206.56 | ausgelost | 6299.56 (Runde 2) | 2 |
| Limitationen und Bemerkungen | 6299.61 | vorher festgelegt | 6299.62 (Runde 2) | 2 |
| Limitationen und Kumulierbarkeit | 1474.10 | die einzige | keine | 1 |
| Gynäkologie und Geburtshilfe | 1762.00 | die einzige | keine | 1 |
| Kumulierbarkeit | 1777.00 | die einzige | keine | 1 |
| neue Position | 1779.00 | die einzige | keine | 1 |
| Limitationen | 6206.55 | vorher festgelegt | keine | 1 |
| Limitationen und Bemerkungen | 6500.56 | die einzige | keine | 1 |

<!-- /recount -->

Eine Art mit 120 Positionen ist in Runde 1 mit einer Antwort vertreten, eine Art mit einer Position ebenfalls. Darum ist ein Anteil an der Stichprobe kein Anteil an den 174.

## 24. Dezember: sechs Antworten

<!-- recount: 24-december -->

| Nr. | Antwort | korrekt | vollständig | brauchbar |
| ---: | --- | --- | --- | --- |
| 1 | 1012.00 | ja | ja | ja |
| 2 | 1745.00 | ja | ja | ja |
| 3 | 1012.00 mit 1745.00 | ja | ja | ja |
| 4 | 4700.00 | ja | ja | ja |
| 5 | 1368.00 | ja | Eintrag 28 | Eintrag 28 |
| 6 | 4700.00 mit 1368.00 | ja | Eintrag 28 | Eintrag 28 |

<!-- /recount -->

Die Nummern in dieser und den nächsten Tabellen sind die des Bogens. Seine Nachrichten verweisen darauf. Seine [Nachricht](24-december/message.md) zu den sechs Antworten nennt drei Punkte zur Darstellung und keinen Fehler einer Antwort:

1. «Die dreifache Wiederholung derselben BAG-Begründung bei Antwort 3 reduzieren.» Antwort 3 ist das Paar 1012.00 mit 1745.00.
2. «Gleich beschriftete Quellenlinks auf Seite 6 beispielsweise mit «Bisherige Vergütung» und «Ausgleich» unterscheiden.»
3. «Beim Aufklappen des Prüfbogens auch sämtliche einzelnen Belege im Bereich «Auf einen Blick» öffnen.» Das betrifft nur den Bogen, nicht das Produkt.

Die ersten zwei wurden am selben Tag geändert ([24. Dezember, alle geänderten Positionen](../2026-12-24-all-changed-positions.md)).

## Runde 1

Beurteilt am 25. Dezember 2026, kurz nach Mitternacht. Was aus jedem «nein» wurde, steht [weiter unten](#was-korrigiert-wurde).

<!-- recount: round-1 -->

| Nr. | Antwort | korrekt | vollständig | brauchbar | Seine Worte |
| ---: | --- | --- | --- | --- | --- |
| 1 | 1012.00 | ja | ja | ja |  |
| 2 | 1745.00 | ja | ja | ja |  |
| 3 | 1012.00 mit 1745.00 | ja | ja | ja |  |
| 4 | 4700.00 mit 1368.00 | ja | ja | ja |  |
| 5 | 1374.00 | ja | ja | ja | 13.1 auf 11.8 TP ist mit der im Kommentar genannten Kürzung um 10 % nach Rundung vereinbar. Im Tabellenauszug würde ich «1374.00» und «10 %» optisch trennen. |
| 6 | 1474.10 | **nein** | **nein** | **nein** | K313 zeigt, dass 1525.00 und 1526.00 ausgeschlossen bleiben. Nur 1779.00 kommt hinzu. Der berechnete Pfeil «1526.00 → 1779.00» suggeriert einen Ersatz und zwingt mich zum Nachprüfen. Zudem fehlt der Hinweis des BAG zur PlGF-Verrechnung zulasten der OKP über 1474.10 (S. 3). Diesen im Screening-Kontext neben der präzisen Limitation aus I313 zeigen. |
| 7 | 1653.00 | ja | **nein** | ja | Der Wechsel des Referenzdokuments und die 24.3 TP stimmen. Zusätzlich nennt der BAG-Kommentar auf S. 8 in Ziff. 4.1 ausdrücklich 1653.00. In der deutschen und italienischen Fassung wurde die abweichende Bezeichnung im Inhaltsverzeichnis mit jener der Position vereinheitlicht. Diesen redaktionellen Hinweis separat ergänzen. |
| 8 | 1762.00 | ja | ja | ja | «Oui» und «Ja» bedeuten in AG541 dasselbe. Ich würde den Wechsel als sprachliche Anpassung kennzeichnen, damit daraus keine neue Berechtigung abgeleitet wird. |
| 9 | 1777.00 | ja | ja | ja |  |
| 10 | 1779.00 | ja | **nein** | **nein** | Aufnahme, 73.3 TP, Grund und Datum stimmen. Es fehlen wesentliche Grenzen (amtliche Änderung S. 22, Kommentar S. 3). Nur Präeklampsie-Screening im 1. Trimester bei asymptomatischen Schwangeren, kein Einsatz bei Verdacht oder zur Verlaufskontrolle, keine Kumulation mit 1777.00 oder 1474.10. Vorgaben zur Verordnung, Durchführung und externen Qualitätskontrolle ergänzen. Die Risikoberechnung ist nicht separat über die Analysenliste verrechenbar. |
| 11 | 4707.20 | ja | ja | ja |  |
| 12 | 6206.55 | ja | ja | ja |  |
| 13 | 6206.56 | ja | ja | **nein** | Beide Änderungen sind belegt. Die Kurzfassung nennt nur die Korrektur der SR-Nummer konkret. Für die fachlich wichtigere Änderung muss ich lange Textspalten abgleichen. Bei Hochdurchsatz-Sequenzierung gilt neu der Verweis auf Kapitel 4 bis 8 der «Bonnes Pratiques», Version 2 vom Januar 2026, bisher Dezember 2014. Das gehört nach oben. |
| 14 | 6217.60 | ja | ja | **nein** | 2610 TP und der Verweis sind korrekt. «Der Text ändert sich» und «an mehreren Stellen» lassen offen, welche der sechs Bemerkungen betroffen ist. Ich muss beide Langtexte vergleichen. Ziffer 1 mit dem Wechsel von Dezember 2014 auf Kapitel 4 bis 8 der «Bonnes Pratiques», Version 2 vom Januar 2026, direkt hervorheben. |
| 15 | 6279.56 | ja | ja | **nein** | Die SR-Korrektur in den Limitationen ist klar. In den Bemerkungen muss ich die materielle Änderung zwischen langen, fast gleichen Absätzen suchen. Den neuen Verweis auf Kapitel 4 bis 8 der «Bonnes Pratiques», Version 2 vom Januar 2026, gleich in der Kurzantwort von der Korrektur der Schreibweise «Hochdurchsatz-sSequenzierung» trennen. |
| 16 | 6299.59 | ja | ja | ja |  |
| 17 | 6299.61 | ja | ja | **nein** | Der Hinweis zum Quellenkonflikt stimmt. Das Änderungsdokument S. 201 zeigt SR 11.11, das Juli-PDF S. 895 und I1235 zeigen SR 811.11. Den Hinweis direkt zur SR-Korrektur stellen. Die zweite Änderung ist nur im Langtext erkennbar. Kapitel 4 bis 8 der «Bonnes Pratiques», Version 2 vom Januar 2026, in der Kurzfassung nennen. |
| 18 | 6500.53 | ja | ja | ja | Der Kommentar löst das knappe «gestrichen: und» auf. In der Übersicht genügt «Doppeltes ‹und› in Ziffer 4 der Limitationen entfernt». |
| 19 | 6500.56 | ja | ja | ja | Die beiden Gründe sind den richtigen Spalten zugeordnet. Der kurze Absatz zu den «Bonnes Pratiques» lässt sich hier direkt vergleichen. In der Übersicht würde ich den Wechsel auf Version 2, Kapitel 4 bis 8, und die Entfernung des doppelten «und» einzeln nennen. |
| 20 | Hinweis zu 6299.50 | ja | **nein** | ja | Die vier Belege stimmen. «Zusätzlich» lässt den entscheidenden Punkt nur indirekt erkennen. In beiden Excel-Fassungen steht bereits SR 811.11 (I1227 und I1228). Deshalb erscheint 6299.50 nicht unter den 174 Änderungen. Nur im PDF wechselte SR 11.11 auf SR 811.11 (S. 874 und 881). Das direkt im Suchhinweis sagen. |

<!-- /recount -->

[Seine Nachricht im Wortlaut](round-1/message.md).

## Runde 2

Beurteilt am 25. Dezember 2026 am Nachmittag, nach der [ersten Korrektur](../2026-12-25-short-answers.md).

<!-- recount: round-2 -->

| Nr. | Antwort | korrekt | vollständig | brauchbar |
| ---: | --- | --- | --- | --- |
| 1 | 1012.00 | ja | ja | ja |
| 2 | 1745.00 | ja | ja | ja |
| 3 | 1012.00 mit 1745.00 | ja | ja | ja |
| 4 | 4700.00 mit 1368.00 | ja | ja | ja |
| 5 | 1374.00 | ja | ja | ja |
| 6 | 1474.10 | ja | ja | ja |
| 7 | 1653.00 | ja | ja | ja |
| 8 | 1762.00 | ja | ja | ja |
| 9 | 1777.00 | ja | ja | ja |
| 10 | 1779.00 | ja | ja | ja |
| 11 | 4707.20 | ja | ja | ja |
| 12 | 6206.55 | ja | ja | ja |
| 13 | 6206.56 | ja | **nein** | ja |
| 14 | 6217.60 | ja | **nein** | ja |
| 15 | 6279.56 | ja | **nein** | ja |
| 16 | 6299.59 | ja | ja | ja |
| 17 | 6299.61 | ja | **nein** | ja |
| 18 | 6500.53 | ja | ja | ja |
| 19 | 6500.56 | ja | **nein** | ja |
| 20 | Hinweis zu 6299.50 | ja | ja | ja |
| 21 | 6284.60 | ja | **nein** | ja |
| 22 | 6230.56 | ja | **nein** | ja |
| 23 | 6287.56 | ja | **nein** | ja |
| 24 | 6299.56 | ja | **nein** | ja |
| 25 | 6299.62 | ja | **nein** | ja |

Bei allen 10 «nein» steht dieselbe Bemerkung: «Aus Ziff. 2.3 des BAG-Kommentars (S. 4) fehlen die Befundeinsicht auf Wunsch im Umfang der Einwilligung, der Umgang mit Varianten unklarer klinischer Bedeutung und die präzisierten Vorgaben zu Datenspeicherung, Löschung und Schutz.»

<!-- /recount -->

Ausgezählt am Stand dieser Runde fehlten die zwei Sätze bei genau den 132 Positionen, die Fussnote 1 des Kommentars aufzählt, und zwar schon in Runde 1.
[Seine Nachricht im Wortlaut](round-2/message.md).

Was sich bei denselben 20 Antworten zwischen Runde 1 und Runde 2 bewegte:

<!-- recount: turned -->

| Dieselben 20 Antworten | von «nein» zu «ja» | von «ja» zu «nein» |
| --- | --- | --- |
| korrekt | 1474.10 | keine |
| vollständig | 1474.10, 1653.00, 1779.00 und Hinweis zu 6299.50 | 6206.56, 6217.60, 6279.56, 6299.61 und 6500.56 |
| brauchbar | 1474.10, 1779.00, 6206.56, 6217.60, 6279.56 und 6299.61 | keine |

<!-- /recount -->

## Runde 3

Beurteilt am 25. Dezember 2026 am Abend, nach der [zweiten Korrektur](../2026-12-25-second-round-fixes.md).

<!-- recount: round-3 -->

**Die zehn, die in Runde 2 unvollständig waren**

| Nr. | Antwort | korrekt | vollständig | brauchbar | Seine Worte |
| ---: | --- | --- | --- | --- | --- |
| 1 | 6206.56 | ja | ja | ja |  |
| 2 | 6217.60 | ja | ja | ja |  |
| 3 | 6279.56 | ja | ja | ja |  |
| 4 | 6299.61 | ja | ja | ja |  |
| 5 | 6500.56 | ja | ja | ja | «Der Fehler» bezieht sich auf das doppelte «und» in Ziff. 4. Die Zuordnung stimmt. Als Lesehilfe würde ich den Satz direkt beim Hinweis auf das doppelte «und» anzeigen. |
| 6 | 6284.60 | ja | ja | ja |  |
| 7 | 6230.56 | ja | ja | ja |  |
| 8 | 6287.56 | ja | ja | ja |  |
| 9 | 6299.56 | ja | ja | ja |  |
| 10 | 6299.62 | ja | ja | ja |  |

**Zwei mit dreimal «ja», deren Anzeige sich geändert hat**

| Nr. | Antwort | korrekt | vollständig | brauchbar | Seine Worte |
| ---: | --- | --- | --- | --- | --- |
| 11 | 1374.00 | ja | ja | ja | «Den Vorschlag» hat hier keinen direkten Bezug. Kurz ergänzen, dass der Runde Tisch beispielhaft CHF 10 weniger bei der Auftragstaxe empfahl. Beschlossen wurden CHF 5 weniger dort und separate Kürzungen bei zehn Analysen. Die 10 % für 1374.00 und die Rundung stimmen. |
| 12 | 4707.20 | ja | ja | ja | 0,9 TP je Zuschlag und die gemeinsame Tagesgrenze von neu 13 statt 18 TP sind klar getrennt. «Ebenfalls» im letzten Satz verweist auf frühere Massnahmen. Das Monitoring betrifft das Gesamtpaket. Diesen Kontext bei der Überschrift ergänzen. |

**Fünf nie gezeigte aus denselben Positionen**

| Nr. | Antwort | korrekt | vollständig | brauchbar | Seine Worte |
| ---: | --- | --- | --- | --- | --- |
| 13 | 6286.60 | ja | ja | ja |  |
| 14 | 6203.56 | ja | ja | ja |  |
| 15 | 6285.56 | ja | ja | ja |  |
| 16 | 6272.56 | ja | ja | ja |  |
| 17 | 6246.56 | ja | ja | ja |  |

**Eine nie gezeigte aus den zehn gesenkten Analysen**

| Nr. | Antwort | korrekt | vollständig | brauchbar | Seine Worte |
| ---: | --- | --- | --- | --- | --- |
| 18 | 1314.00 | ja | ja | ja | Die Kürzung um 10 % ergibt 6,39 TP, gerundet 6,4 TP. Bei «den Vorschlag» fehlt der Bezug zur Empfehlung des Runden Tisches zur Auftragstaxe. Empfehlung und EDI-Entscheid kurz trennen und das Monitoring als Aussage zum Gesamtpaket kennzeichnen. |

<!-- /recount -->

[Seine Nachricht im Wortlaut](round-3/message.md).

Zu den vier Bemerkungen aus Runde 3 kamen Lesehilfen neben der Antwort dazu, von Erhan vorher freigegeben, danach nicht nochmals beurteilt. Die Antworten selbst sind unverändert.

## Was korrigiert wurde

Zu jedem Befund steht, bei wie vielen der 174 Positionen dieselbe Stelle vorkommt. Das ist aus den Dateien der Nachweise gezählt, nicht geschätzt.

<!-- recount: findings -->

| Runde | Antwort | Was er fand | Positionen mit derselben Stelle | Was daraus wurde | Nachweis |
| --- | --- | --- | --- | --- | --- |
| 1 | 1474.10 | Der Pfeil «1526.00 → 1779.00» täuscht einen Ersatz vor | 1; Listen von Nummern gibt es bei 2 | Die Nummern werden als Mengen verglichen: 1779.00 ist neu, 1525.00 und 1526.00 bleiben | [25. Dezember, Kurzfassungen](../2026-12-25-short-answers.md) |
| 1 | 1474.10 | Der Satz des BAG zur Verrechnung von PlGF fehlt | 1 | Er steht da, mit der genauen Limitation direkt darunter | [25. Dezember, Kurzfassungen](../2026-12-25-short-answers.md) |
| 1 | 1653.00 | Die zweite Fundstelle im Kommentar fehlt | 1 | Der redaktionelle Hinweis aus Abschnitt 4.1 steht da | [25. Dezember, Kurzfassungen](../2026-12-25-short-answers.md) |
| 1 | 1779.00 | Wesentliche Bedingungen der neuen Position fehlen | 1 | Limitation, Ausschlüsse und Bemerkungen stehen zuoberst | [25. Dezember, Kurzfassungen](../2026-12-25-short-answers.md) |
| 1 | 6206.56, 6217.60, 6279.56 und 6299.61 | Was sich ändert, zeigt sich erst im Vergleich langer Texte | 132 | Die neue Ausgabe der «Bonnes Pratiques» steht zuoberst, Korrekturen getrennt davon | [25. Dezember, Kurzfassungen](../2026-12-25-short-answers.md) |
| 1 | Hinweis zu 6299.50 | Warum die Position in der Liste fehlt, steht nur indirekt da | keine der 174, der Hinweis steht bei der Liste | Er sagt es direkt | [25. Dezember, Kurzfassungen](../2026-12-25-short-answers.md) |
| 2 | 6206.56, 6217.60, 6279.56, 6299.61, 6500.56, 6284.60, 6230.56, 6287.56, 6299.56 und 6299.62 | Zwei Sätze aus Abschnitt 2.3 fehlen | 132 | Beide Sätze stehen da, je mit eigener Quelle | [25. Dezember, zweite Korrektur](../2026-12-25-second-round-fixes.md) |
| 3 | 1374.00 und 1314.00 | «den Vorschlag» hat keinen Bezug | 10 | Lesehilfe neben der Antwort | [25. Dezember, Lesehilfen](../2026-12-25-position-lookup.md#the-reading-notes) |
| 3 | 4707.20 und 1314.00 | Das Monitoring betrifft das ganze Paket | 13, dazu ein Paar | Lesehilfe neben der Antwort | [25. Dezember, Lesehilfen](../2026-12-25-position-lookup.md#the-reading-notes) |
| 3 | 6500.56 | «Der Fehler» steht weit weg vom doppelten «und» | 1 | Lesehilfe neben der Antwort | [25. Dezember, Lesehilfen](../2026-12-25-position-lookup.md#the-reading-notes) |

Die drei Lesehilfen stehen zusammen bei 14 Positionen und beim Paar 1368.00 mit 4700.00.

<!-- /recount -->

Zwischen Runde 2 und Runde 3 legte ein Bogen Erhan 16 Sätze und Fussnoten der zitierten Abschnitte vor, nach denen er für diese Positionen nie gefragt worden war. Er gab vier frei, lehnte
zwölf ab und wählte eine Form der Anzeige ([Eintrag 41](../human-ratings.md#41--freigabebogen-zu-den-fehlenden-sätzen-25-dezember-2026)). Fragen, Antworten und Nachricht liegen beim
[Nachweis der zweiten Korrektur](../2026-12-25-second-round-fixes.md).

## Lauten die beurteilten Antworten heute noch gleich?

Zu jeder beurteilten Antwort ist eine Prüfsumme über den Inhalt gespeichert, den er las. Dieselbe Prüfsumme über die heutige Antwort des Produkts zeigt, ob sie noch gleich lautet:

<!-- recount: today -->

| Beurteilt | Antworten | heute gleich | seither geändert | geändert sind |
| --- | ---: | ---: | ---: | --- |
| 24. Dezember | 6 | 3 | 3 | 1012.00, 1745.00 und 1012.00 mit 1745.00 |
| Runde 1 | 20 | 4 | 16 | 1374.00, 1474.10, 1653.00, 1762.00, 1777.00, 1779.00, 4707.20, 6206.55, 6206.56, 6217.60, 6279.56, 6299.59, 6299.61, 6500.53, 6500.56 und Hinweis zu 6299.50 |
| Runde 2 | 25 | 13 | 12 | 1374.00, 4707.20, 6206.56, 6217.60, 6230.56, 6279.56, 6284.60, 6287.56, 6299.56, 6299.61, 6299.62 und 6500.56 |
| Runde 3 | 18 | 18 | 0 | keine |

Verglichen am Stand `dcb22fbb`.

<!-- /recount -->

Die Urteile aus Runde 3 gelten also für Antworten, die das Produkt heute genau so gibt. Wo eine Antwort seither geändert ist, gilt das Urteil für den Wortlaut jenes Tages. Die
Lesehilfen stehen neben der Antwort und sind in der Prüfsumme nicht enthalten.

## Grenzen

- **Eine bewusste Auswahl.** Jede Art der Änderung ist vertreten, gleich ob sie eine oder 120 Positionen hat. Daraus folgt kein Schluss auf die 174.
- **Ein Beurteiler.** Erhan ist der Autor des Projekts und hat die Sätze selbst freigegeben. Ab Runde 2 kannte er den Befund.
- **Die Korrekturen gingen von diesen Antworten aus.** Die zehn aus Runde 3 zeigen, dass die Lücke dort geschlossen ist. Wie gut das Produkt insgesamt ist, zeigen sie nicht.
- **Die fünf nie gezeigten aus Runde 3 sind keine unabhängigen Fälle.** Sie zeigen dieselben Sätze des Kommentars wie die zehn.
- **Die Anleitung änderte sich einmal.** Zu Runde 3 lud sie neu dazu ein, Sätze zu nennen, die auf etwas verweisen, das nicht dasteht. Das kann mehr Bemerkungen gebracht haben als vorher.
- **Ein Paar von Fassungen.** Alle Antworten betreffen die Änderung vom 1. Januar zum 1. Juli 2026.
- **Antwort und Lesehilfe zusammen** sind in keiner Runde beurteilt.

## Nachrechnen

Die Skripte brauchen nur Python ab 3.10, keine Dateien des BAG, kein Modell und kein Netz. Das erste vergleicht jede gezählte Stelle dieser Seite mit den Exporten und endet mit
1, wenn etwas abweicht. Das zweite prüft, dass ein geändertes Urteil, eine fehlende Antwort und eine Antwort aus einer anderen Runde auffallen. Das dritte wiederholt die Ziehung von Runde 1.

```bash
python3 docs/evidence/2026-12-26-product-answers/scripts/recount.py
python3 docs/evidence/2026-12-26-product-answers/scripts/test_recount.py
python3 docs/evidence/2026-12-26-product-answers/round-1/draw_sample.py docs/evidence/2026-12-24-all-changed-positions/positions.json /tmp/draw.json
(cd docs/evidence/2026-12-26-product-answers && shasum -a 256 -c SHA256SUMS)
```

Ob die Antworten heute noch gleich lauten, prüft `scripts/same_today.py` an einer laufenden API mit dem gespeicherten Vergleich und den geprüften Originalen des BAG.

| Datei | Inhalt |
|---|---|
| `24-december/`, `round-1/`, `round-2/`, `round-3/` | je Runde sein Export, seine Nachricht und die Prüfsummen der beurteilten Antworten, dazu ab Runde 1 die Ziehung, alles unverändert |
| `24-december/answer_state.py`, `sample_state.py` | die Skripte, die diese Prüfsummen bilden |
| `earlier-count.json` | eine frühere Zählung der Runden 2 und 3 mit anderem Code, mit der der Test diese vergleicht |
| `same-today.json` | welche beurteilten Antworten heute noch gleich lauten |
| `scripts/` | `recount.py` zählt und füllt die Tabellen, `test_recount.py` prüft das Zählen, `same_today.py` fragt die API |
