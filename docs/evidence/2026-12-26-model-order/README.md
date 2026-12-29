# Liest sich die Reihenfolge des Modells besser als die feste?

<!-- recount: result -->

**Die Reihenfolge des Modells war häufiger besser lesbar, in 2 von 3 Vergleichen.**

| Urteil von Erhan | Vergleiche |
|---|---:|
| Reihenfolge des Modells besser lesbar | 2 von 3 |
| feste Reihenfolge besser lesbar | 1 von 3 |
| kein Unterschied | 0 von 3 |
| nicht entscheidbar | 0 von 3 |

In 2 von 3 Vergleichen setzte er das Häkchen, dass er eine Fassung wiedererkennt.

<!-- /recount -->

Das sind wenige Fälle und ein einziger Bewerter, der Autor des Systems. Ein allgemeiner Nachweis ist es nicht. Die feste Reihenfolge bleibt die Vorgabe. So war es vor der
ersten Anfrage festgelegt, für jedes Ergebnis.

## Worum es geht

Der Change Analyst erklärt, was sich an der Analysenliste des Bundesamts für Gesundheit (BAG) geändert hat. Seine Antwort zeigt Sätze aus dem Kommentar des
BAG, die Erhan einzeln freigegeben hat. Code ordnet sie nach einer festen Regel, meist in der Abfolge des Originals. Wer will, wählt «Modell ordnet». Dann darf ein
Sprachmodell die Sätze unter derselben Überschrift umstellen. Es kann keinen Satz ändern, weglassen oder hinzufügen.

Ob das beim Lesen hilft, war nicht gemessen. Die Frage an Erhan lautete: «Bei welcher Fassung verstehst du schneller, was sich ändert und warum?»

## Die Regel

Der [Plan](plan.md) enthält die Regel Wort für Wort. Er und das Zählskript stehen seit dem 26. Dezember 2026, 12.03.11 Uhr, in der Git-Geschichte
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

Gefragt am 26. Dezember 2026 zwischen 12.03.16 und 12.04.05 Uhr.

| | Anzahl |
|---|---:|
| gefragt | 6 |
| brauchbar | 4 von 6 |
| verschieden von der festen Reihenfolge | 4 von 4 |
| verglichen, gleiche Reihenfolgen beider Routen nur einmal | 3 |

Nicht brauchbar: Paar 4700.00 + 1368.00 (lokal), 1368.00 (lokal).

<!-- /recount -->

Der Status `ordered` heisst, dass das Modell eine vollständige Umordnung lieferte. Bei jedem anderen Status zeigt das Produkt die feste Reihenfolge und sagt es. Eine Gruppe ist ein
Teil der Antwort mit zwei oder mehr Sätzen.

<!-- recount: cells -->

| Antwort | Route | Modell | Status | Versuche | Gruppen umgeordnet | Dauer | Kosten, USD | Lauf-ID |
|---|---|---|---|---:|---:|---:|---:|---|
| Paar 4700.00 + 1368.00 | Claude | `claude-opus-5-5` | `ordered` | 1 | 4 von 6 | 2.9 s | 0.0237 | `eo-e8c3f71fcb534080` |
| 4700.00 | Claude | `claude-opus-5-5` | `ordered` | 1 | 3 von 3 | 5.4 s | 0.0171 | `eo-195f51f65e9d458f` |
| 1368.00 | Claude | `claude-opus-5-5` | `ordered` | 1 | 2 von 2 | 5.3 s | 0.0156 | `eo-af8ec2b71ae14b54` |
| Paar 4700.00 + 1368.00 | lokal | `qwen3.5:9b-q4_K_M` | `not_a_permutation` | 1 | nicht brauchbar | 34.9 s | 0.0000 | `eo-ab94c2de558c4cf4` |
| 4700.00 | lokal | `qwen3.5:9b-q4_K_M` | `ordered` | 1 | 3 von 3 | 13.1 s | 0.0000 | `eo-3e667f52f8eb4d13` |
| 1368.00 | lokal | `qwen3.5:9b-q4_K_M` | `not_a_permutation` | 1 | nicht brauchbar | 12.8 s | 0.0000 | `eo-ce508d27b3e74c7d` |

<!-- /recount -->

## Seine Urteile

Sein Ergebnis steht unverändert in [verdict.json](verdict.json), die Zählung in [result.json](result.json). Das Feld für eine Begründung liess er auf der Seite leer und schrieb seine
Gründe mit dem Ergebnis in die Arbeitssitzung ([Wortlaut](message-erhan.md)).

<!-- recount: verdicts -->

| Vergleich | Antwort | Route | A | B | Sein Urteil | besser war | Häkchen «wiedererkannt» | Seine Begründung |
|---|---|---|---|---|---|---|---|---|
| K1 | Paar 4700.00 + 1368.00 | Claude | fest | Modell | B | Modell | nein | Der Zusammenhang zwischen beiden Tarifänderungen wird schneller deutlich. |
| K2 | 4700.00 | Claude und lokal | Modell | fest | A | Modell | ja | Der Entscheid und seine Begründung stehen direkt am Anfang. |
| K3 | 1368.00 | Claude | fest | Modell | A | fest | ja | Die Begründung folgt unmittelbar auf die Änderung. Die Vorgeschichte ist chronologisch nachvollziehbar. |

<!-- /recount -->

## Was das Modell umgestellt hat

<!-- recount: orders -->

| Vergleich | Teil der Antwort | feste Reihenfolge | Reihenfolge des Modells |
|---|---|---|---|
| K1 | 1368.00, Vorgeschichte | Z17, Z18, Z19, Z20, Z46, Z21, Z48, Z49, Z50, Z51, Z52 | Z20, Z21, Z19, Z17, Z46, Z18, Z48, Z49, Z50, Z52, Z51 |
| K1 | 4700.00, Grund der Änderung | Z37, Z38, Z02, Z04 | Z02, Z04, Z37, Z38 |
| K1 | 4700.00, Folge und weiteres Vorgehen | Z03, Z41, Z42, Z14 | Z14, Z03, Z41, Z42 |
| K1 | 4700.00, Vorgeschichte | Z01, Z39, Z09, Z10 | Z09, Z01, Z10, Z39 |
| K2 | 4700.00, Grund der Änderung | Z37, Z38, Z02, Z04 | Z02, Z04, Z37, Z38 |
| K2 | 4700.00, Folge und weiteres Vorgehen | Z03, Z41, Z42, Z14 | Z14, Z03, Z41, Z42 |
| K2 | 4700.00, Vorgeschichte | Z01, Z39, Z09, Z10 | Z01, Z10, Z39, Z09 |
| K3 | 1368.00, Grund der Änderung | Z22, Z23, Z53 | Z22, Z53, Z23 |
| K3 | 1368.00, Vorgeschichte | Z17, Z18, Z19, Z20, Z46, Z21, Z48, Z49, Z50, Z51, Z52 | Z21, Z46, Z20, Z19, Z17, Z18, Z48, Z49, Z50, Z52, Z51 |

2 dieser Teile stehen mit derselben Umstellung in zwei Vergleichen. Die Vergleiche sind darum nicht unabhängig voneinander.

| Satz | beginnt mit |
|---|---|
| Z01 | In diesem Zusammenhang empfiehlt der Runde Tisch Kostendämpfung, den … |
| Z02 | Nach Anhören der zuständigen ausserparlamentarischen Kommission (EAMGK-AL) hat das … |
| Z03 | Aufgrund der Tarifkürzung der Auftragstaxe wird zudem die maximale … |
| Z04 | Die Gründe für die Tarifsenkungen sind folgende: • Vorsichtig … |
| Z09 | Das Neugeborenen-Screening Labor kann pro Auftrag je einmal die … |
| Z10 | Der Runde Tisch zur Kostendämpfung im Gesundheitswesen hat empfohlen, … |
| Z14 | Basierend auf dem per 1. Juli 2025 in Kraft … |
| Z17 | Das Neugeborenen-Screening Labor am Universitäts-Kinderspital in Zürich hat am … |
| Z18 | Das Neugeborenen-Screening wird in der Schweiz einzig im Neugeborenen-Screening … |
| Z19 | Diese Eigenheiten haben es ermöglicht, den am 1. Juli … |
| Z20 | Das Neugeborenen-Screening Labor kann pro Auftrag je einmal die … |
| Z21 | Bezugnehmend auf die entsprechende Medienmitteilung beantragte das NeugeborenenScreening Labor … |
| Z22 | Basierend auf dem per 1. Juli 2025 in Kraft … |
| Z23 | Die Begründung dafür ist, dass die Argumente zur Reduktion … |
| Z37 | Mit Blick auf die Einhaltung der Vorgaben des Bundesgesetzes … |
| Z38 | Damit sollen potenzielle Fehlanreize, welche durch solche Gegenleistungen bestanden … |
| Z39 | Mit dieser Massnahme sollen jährlich rund CHF 85 Millionen … |
| Z41 | Die Kosteneinsparungen der nun beschlossenen Änderungen werden in Zukunft … |
| Z42 | Gleichzeitig läuft das Projekt transAL-2, bei den sämtlichen Positionen … |
| Z46 | Der Runde Tisch zur Kostendämpfung im Gesundheitswesen hat empfohlen, … |
| Z48 | Nicht alle geforderten Tariferhöhungen sind nachvollziehbar und plausibel. … |
| Z49 | Ein erhöhter Aufwand beim Neugeborenen-Screening bezüglich der Auftragstaxe scheint … |
| Z50 | Ebenso weisen die Antragstellenden einen hohen Anteil an Papierrechnungen … |
| Z51 | Die Geburtenzahlen lagen gemäss Bundesamt für Statistik im Jahr … |
| Z52 | Mit sinkenden Geburtenzahlen steigen die Kosten pro Analyse für … |
| Z53 | Nach Anhörung des Ausschusses Analysenliste der Eidgenössischen Kommission für … |

<!-- /recount -->

## Was die Konsole seither sagt

Der Satz steht bei jeder Reihenfolge, nach der ein Modell gefragt wurde:

<!-- recount: console -->

> Am 26. Dezember 2026 vom Autor verglichen, ohne Angabe der Herkunft: In 2 von 3 Vergleichen war die Reihenfolge des Modells besser lesbar, in 1 die feste, in 0 gab es keinen Unterschied. Wenige Fälle, ein Bewerter. Die feste Reihenfolge bleibt die Vorgabe. Der Inhalt bleibt gleich.

<!-- /recount -->

## Grenzen

- **Ein Bewerter, der Autor des Systems.** Er hat 1368.00 und das Paar schon in der festen Reihenfolge beurteilt und kann sie wiedererkennen. Darum gab es dafür ein
  eigenes Kästchen. Die feste Fassung kommt zudem in mehreren Vergleichen vor. Zu seinen zwei Häkchen schrieb er: «Bei Vergleich 2 und 3 habe ich Passagen aus Vergleich 1
  wiedererkannt.»
- **Wenige Fälle.** Höchstens sechs Vergleiche, je Zelle eine einzige Antwort des Modells. Wäre eines der zwei Urteile für das Modell
  anders ausgefallen, hiesse das Ergebnis nicht mehr «häufiger besser lesbar». Das ist kein Test auf Signifikanz und keine allgemeine Aussage. Die zwei Routen werden nicht verglichen.
- **Der Vergleich betrifft zwei von 135 Positionen und ein Paar.** Von 174 Antworten zu einer Position haben 145 einen Teil mit zwei oder mehr Sätzen. Zehn davon bekommt nie ein Modell, weil
  ihre Sätze nur zusammen und in dieser Abfolge freigegeben sind. Es bleiben 135.
- **Nicht geprüft ist die häufigste Gruppe.** An 132 der 135 Positionen stehen die Beschreibungen aus Abschnitt 2.3 des Kommentars, an 131 sind es fünf Sätze, an einer sechs. An zwölf der
  132 kommen Gruppen mit je zwei Gründen und zwei Sätzen zum Inkrafttreten dazu. Dort hat Erhan die Abfolge des Originals freigegeben, sie ist die Vorgabe, und «Modell ordnet» muss man wählen.
- **1779.00** ist die dritte Position mit eigenen Gruppen. Sie wurde nicht gefragt.

## Nachrechnen und wiederholen

Diese Befehle brauchen kein Modell. Der erste zählt die Urteile aus, der zweite vergleicht jede Zahl der Seite mit den Dateien und die Dateien mit den Prüfsummen, der dritte prüft das
Zählskript mit erfundenen Reihenfolgen:

```bash
(cd docs/evidence/2026-12-26-model-order && python3 order_code.py score orders.json sides.json verdict.json)
python3 docs/evidence/2026-12-26-model-order/recount.py
python3 docs/evidence/2026-12-26-model-order/try_invented.py
```

Welche Teile ein Modell ordnen darf, zählt [count_groups.py](count_groups.py) mit der Funktion des Produkts. Es braucht die BAG-Originale und eine Kopie des gespeicherten Vergleichs.

Für neue Anfragen braucht es die API aus `docs/agents/change-analyst.md`, einmal je Route, und für Claude einen Schlüssel. [ask_orders.py](ask_orders.py) fragt je Route die drei Zellen und druckt
nur Anzahlen. Ein Modell kann bei einer neuen Anfrage anders ordnen.

*Nachtrag vom 29. Dezember 2026:* Bei diesem Vergleich durfte das Modell auch Sätze trennen, die aufeinander verweisen, zum Beispiel «Die Begründung dafür ist …» von dem Satz davor. In jedem der drei
Vergleiche tat es das mindestens einmal. Seither bleiben solche Sätze zusammen ([Belegseite](../2026-12-29-known-faults-repaired.md)). Keine der drei Reihenfolgen entstünde heute so, und die Konsole sagt es neben dem Ergebnis.
Die Urteile gelten den damaligen Reihenfolgen und bleiben unverändert, ebenso alle Zahlen dieser Seite. Ob die neue Regel das Lesen erleichtert, ist nicht gemessen. `count_groups.py` zählt am heutigen Stand Teile
statt Sätze.
