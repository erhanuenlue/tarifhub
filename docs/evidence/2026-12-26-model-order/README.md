# Liest sich die Reihenfolge des Modells besser als die feste?

<!-- recount: result -->

*Das Urteil steht noch aus. Bis dahin steht hier nichts, damit es unbeeinflusst bleibt.*

<!-- /recount -->

Die feste Reihenfolge bleibt die Vorgabe, was auch immer herauskommt. So war es vor der ersten Anfrage festgelegt.

## Worum es geht

Der Change Analyst erklärt, was sich an der Analysenliste des Bundesamts für Gesundheit (BAG) geändert hat. Seine Antwort zeigt Sätze aus dem Kommentar des
BAG, die Erhan einzeln freigegeben hat. Code ordnet sie nach einer festen Regel, meist in der Abfolge des Originals. Wer will, wählt «Modell ordnet». Dann darf ein
Sprachmodell die Sätze unter derselben Überschrift umstellen. Es kann keinen Satz ändern, weglassen oder hinzufügen.

Ob das beim Lesen hilft, war nicht gemessen. Die Frage an Erhan lautete: «Bei welcher Fassung verstehst du schneller, was sich ändert und warum?»

## Die Regel

Der [Plan](plan.md) enthält die Regel Wort für Wort. Er und das Zählskript stehen seit dem 26. Dezember 2026, 12.03 Uhr, in der Git-Geschichte
([Commit 33678315](https://github.com/erhanuenlue/tarifhub/commit/33678315506ffb11acc8ab53964e617332d484a9)). Die erste Anfrage an ein Modell folgte danach.

- Gefragt sind drei Antworten auf zwei Routen, also sechs Zellen: das Paar 4700.00 mit 1368.00, 4700.00 allein und 1368.00 allein, je mit Claude und mit dem lokalen Modell. Jede Zelle
  wird einmal gefragt, und die erste Antwort zählt. Nur ein technischer Fehler wird wiederholt, höchstens zweimal.
- Verglichen werden die brauchbaren Reihenfolgen, die von der festen abweichen, und davon nur die Teile, in denen sie abweichen. Gleiche Reihenfolgen beider Routen
  sind ein Vergleich.
- «Häufiger besser lesbar» heisst: in mehr als der Hälfte aller Vergleiche. Dasselbe gilt für «häufiger schlechter». Alles andere ist «kein klarer Unterschied».
  «Kein Unterschied» und «nicht entscheidbar» zählen für keine Seite und bleiben im Nenner.

Erhan sah je Vergleich zwei Fassungen, A und B, auf einer privaten Seite. Welche vom Modell stammt, war ausgelost und stand dort nicht. Die Prüfsummen der Reihenfolgen und der
ausgelosten Seiten ([SHA256SUMS](SHA256SUMS)) waren committet, bevor er den Code zum Laden erhielt ([Commit c75b570c](https://github.com/erhanuenlue/tarifhub/commit/c75b570c38822f896309106ed3e09a6914629a62)).

## Was gefragt und was verglichen wurde

<!-- recount: denominators -->

*Das Urteil steht noch aus. Bis dahin steht hier nichts, damit es unbeeinflusst bleibt.*

<!-- /recount -->

Der Status `ordered` heisst, dass das Modell eine vollständige Umordnung lieferte. Bei jedem anderen Status zeigt das Produkt die feste Reihenfolge und sagt es. Eine Gruppe ist ein
Teil der Antwort mit zwei oder mehr Sätzen.

<!-- recount: cells -->

*Das Urteil steht noch aus. Bis dahin steht hier nichts, damit es unbeeinflusst bleibt.*

<!-- /recount -->

## Seine Urteile

<!-- recount: verdicts -->

*Das Urteil steht noch aus. Bis dahin steht hier nichts, damit es unbeeinflusst bleibt.*

<!-- /recount -->

## Was das Modell umgestellt hat

<!-- recount: orders -->

*Das Urteil steht noch aus. Bis dahin steht hier nichts, damit es unbeeinflusst bleibt.*

<!-- /recount -->

## Was die Konsole seither sagt

Der Satz steht bei jeder Reihenfolge, nach der ein Modell gefragt wurde:

<!-- recount: console -->

*Das Urteil steht noch aus. Bis dahin steht hier nichts, damit es unbeeinflusst bleibt.*

<!-- /recount -->

## Grenzen

- **Ein Bewerter, der Autor des Systems.** Er hat 1368.00 und das Paar schon in der festen Reihenfolge beurteilt und kann sie wiedererkennen. Darum gab es dafür ein
  eigenes Kästchen. Die feste Fassung kommt zudem in mehreren Vergleichen vor.
- **Wenige Fälle.** Höchstens sechs Vergleiche, je Zelle eine einzige Antwort des Modells. Das ist kein Test auf Signifikanz und keine allgemeine Aussage. Die zwei Routen
  werden nicht verglichen.
- **Der Vergleich betrifft zwei von 135 Positionen und ein Paar.** Von 174 Antworten zu einer Position haben 145 einen Teil mit zwei oder mehr Sätzen. Zehn davon bekommt nie ein Modell, weil
  ihre Sätze nur zusammen und in dieser Abfolge freigegeben sind. Es bleiben 135.
- **Nicht geprüft ist die häufigste Gruppe.** An 132 der 135 Positionen stehen die Beschreibungen aus Abschnitt 2.3 des Kommentars, an 131 sind es fünf Sätze, an einer sechs. An zwölf der
  132 kommen Gruppen mit je zwei Gründen und zwei Sätzen zum Inkrafttreten dazu. Dort hat Erhan die Abfolge des Originals freigegeben, sie ist die Vorgabe, und «Modell ordnet» muss man wählen.
- **1779.00** ist die dritte Position mit eigenen Gruppen. Sie wurde nicht gefragt.

## Nachrechnen und wiederholen

Diese Befehle brauchen kein Modell. Der erste vergleicht jede Zahl der Seite mit den Dateien und die Dateien mit den Prüfsummen, der zweite prüft das Zählskript mit erfundenen
Reihenfolgen:

```bash
python3 docs/evidence/2026-12-26-model-order/recount.py
python3 docs/evidence/2026-12-26-model-order/try_invented.py
```

Für neue Anfragen braucht es die API aus `docs/agents/change-analyst.md`, einmal je Route, und für Claude einen Schlüssel. [ask_orders.py](ask_orders.py) fragt je Route die drei Zellen und druckt
nur Anzahlen. Ein Modell kann bei einer neuen Anfrage anders ordnen.
