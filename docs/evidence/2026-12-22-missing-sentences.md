# 22. Dezember 2026 · Drei vermisste Sätze stehen in den Antworten

Am 21. Dezember 2026 fand Erhan die Antworten zu 4700.00, zu 1368.00 und zu beiden zusammen brauchbar, aber unvollständig.
Drei Sätze aus dem Kommentar des Bundesamts für Gesundheit (BAG) fehlten ihm. Seit dem 22. Dezember stehen sie in diesen
Antworten, jeder mit seiner Brücke und seiner Quelle, unter der neuen Rolle «Folge und weiteres Vorgehen laut Kommentar».
Erhan hat alle drei im [Freigabebogen](2026-12-20-evidence-answer/approval-sheet.md) einzeln freigegeben.

Nach der Änderung fand er 1368.00 vollständig. 4700.00 und das Paar bleiben für ihn unvollständig, weil ein anderer Satz
fehlt ([sein Urteil](#erhans-neues-urteil)). Umgesetzt in PR #246, ohne Modellaufruf und ohne Schlüssel.

Nachtrag vom 23. Dezember 2026: Der hier noch fehlende Satz steht seither auf dem Bogen und in den Antworten, siehe [Die sechs fehlenden Sätze von Abschnitt 2.4](2026-12-23-section-sentences.md).

## Warum die Sätze fehlten

Suche, Satzschnitt und Brücken hatten die drei Sätze gefunden. Der Bogen bot für eine einzelne Position aber nur drei Rollen
an: Grund, Inkrafttreten und Vorgeschichte. Die drei Sätze nennen eine Folge der Änderung oder den nächsten Schritt. Dafür
gab es keine Rolle, also blieb für diese Sätze nur «nicht zeigen».

## Was sich geändert hat

- **Neue Rolle `folge`.** Sie gilt nur für eine einzelne Position und steht nach dem Inkrafttreten und vor der Vorgeschichte.
  Wie der Grund ist sie an alle Änderungen der Position gebunden. Ohne freigegebenen Satz zeigt die Antwort weder Karte noch
  Hinweis. Server und Konsole kennen dieselben Rollen und Überschriften, ein Test vergleicht beide Listen.
- **Angebot auf drei Zeilen.** Die Prüfsumme einer Zeile umfasst ihre Rollen, und beim Neuaufbau bleiben nur Kreuze mit
  unveränderter Prüfsumme stehen. Auf allen Zeilen der Einzelpositionen angeboten, hätte die Rolle 26 statt 3 Entscheidungen
  verworfen.
  `FOLLOW_UPS` in `tools/commentary_rag/approval_sheet.py` nennt darum genau drei Zeilen, nach Position und Text-Hash und mit
  einem Grund. Passt ein Eintrag nicht auf genau eine offene Zeile, bricht der Aufbau ab.
- **Die Messung vom 21. Dezember liest ihre eigene Kopie.** `approvals.json` ist dort mit SHA-256 festgeschrieben. Die Datei
  jenes Tages liegt jetzt Byte für Byte als [approvals-2026-12-21.json](2026-12-21-search-ways/approvals-2026-12-21.json) bei
  der Messung (`0ee8e4f4…`).
- **Text zurückgehaltener Läufe.** Ein gespeicherter Lauf wird auch zurückgehalten, wenn nur Rolle oder Brücke eines Satzes
  wechselt. Der Hinweis endet neu mit «nicht mehr so freigegeben wie am Tag des Laufs».

## Vorher und nachher je Zeile

| Zeile | Position | Seite | Am 21. Dezember | Am 22. Dezember | Brücke | Prüfsumme vorher | Prüfsumme nachher |
| --- | --- | ---: | --- | --- | --- | --- | --- |
| Z03 | 4700.00 | 4 | nicht zeigen | Folge | c, Bezeichnung «Auftragstaxe» | `ff6f4809ca810999` | `5a616205b8c24227` |
| Z14 | 4700.00 | 6 | nicht zeigen | Folge | a, Nummer im Satz | `aa8ea28c663f4761` | `0ada1fe9f3f4c95e` |
| Z24 | 1368.00 | 7 | nicht zeigen | Folge | a, Nummer im Satz | `4adc019ee1b423b0` | `e4d90d08ee6487ec` |

- **Z03:** «Aufgrund der Tarifkürzung der Auftragstaxe wird zudem die maximale Kumulierbarkeit der Zuschläge 4707.10 und
  4707.20 von 18 auf 13 Taxpunkte (TP) pro Tag angepasst.»
- **Z14:** «Basierend auf dem per 1. Juli 2025 in Kraft getretenen plausibilisierten Tarif von 59.4 TP für die Position 1368.00
  sowie dem ursprünglichen Tarif von 21.6 TP für 4700.00, wird die gesamte Vergütung für das Neugeborenen-Screening Schweiz
  beibehalten, indem der Tarif für die Position 1368.00 von 59.4 TP auf 64.4 TP erhöht wird, da die Auftragstaxe um 5 TP von
  21.6 TP auf 16.6 TP reduziert wird.»
- **Z24:** «Der Tarif der Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation und muss im Rahmen der Tarifrevision der
  Analysenliste (transAL-2) basierend auf dem neuen Tarifmodell neu berechnet werden.» Einen Termin für die Neuberechnung
  nennt das BAG nicht.

Erhans Begründungen stehen im Wortlaut in den [Prüfnotizen](2026-12-20-evidence-answer/approval-sheet-pruefnotizen.md#erganzung-vom-22-dezember-2026).

| Stand des Bogens | Freigegeben | Nicht zeigen | Offen | Gesperrt |
| --- | ---: | ---: | ---: | ---: |
| `block1-78cb5f3cf141`, 21. Dezember | 21 | 10 | 0 | 5 |
| `block1-0bc7a7becea7` vor Erhans Entscheidung | 21 | 7 | 3 | 5 |
| `block1-0bc7a7becea7` nach Erhans Entscheidung | 24 | 7 | 0 | 5 |

Der Neuaufbau übernahm 28 von 31 Entscheidungen. Die anderen 33 Zeilen, darunter die 5 gesperrten, behielten Prüfsumme,
Entscheidung, Rolle, Änderungen, Textstellen, Brücken und Text-Hash. Nur die gemeinsame Fassung des Bogens ist neu. Ein Test
vergleicht diese Zeilen mit der Kopie vom 21. Dezember.

## Vorher und nachher je Antwort

Beide Stände liefen durch die echte API auf derselben Kopie des Stores, der alte mit dem Code von `a32f8e81`.

| Antwort | Kommentarsätze | Quellen | Dazugekommen | Stand der Prüfung |
| --- | ---: | ---: | --- | --- |
| Paar 4700.00 und 1368.00 | 16 → 19 | 36 → 40 | Z03, Z14, Z24 | je Position wie unten, für das Paar unverändert |
| 4700.00 | 6 → 8 | 16 → 19 | Z03, Z14 | 16 gefunden, 6 → 8 gezeigt, 7 → 5 nicht gezeigt, 3 ohne Verbindung |
| 1368.00 | 7 → 8 | 14 → 15 | Z24 | 9 gefunden, 7 → 8 gezeigt, 2 → 1 nicht gezeigt |
| Paar 1012.00 und 1745.00 | 5 → 5 | 17 → 17 | nichts | unverändert |
| 1012.00 | 2 → 2 | 8 → 8 | nichts | unverändert |
| 1745.00 | 2 → 2 | 8 → 8 | nichts | unverändert |

In den drei geänderten Antworten blieben alle bisherigen Karten gleich und in derselben Reihenfolge. Die drei anderen
Antworten unterscheiden sich nur in Laufkennung, Zeit und Fassung des Bogens und zeigen keinen neuen Hinweis. In der echten
Konsole bestanden alle sechs Fragen den Browsertest, und jede Quelle öffnete sich mit markierter Stelle.

![Antwort zu 4700.00 mit zwei Karten «Folge und weiteres Vorgehen laut Kommentar» zwischen Inkrafttreten und Vorgeschichte](2026-12-22-missing-sentences/4700.00.webp)

Die Aufnahmen der beiden anderen Antworten: [1368.00](2026-12-22-missing-sentences/1368.00.webp) und
[Paar 4700.00 und 1368.00](2026-12-22-missing-sentences/pair-a.webp).

## Erhans neues Urteil

Am 22. Dezember beurteilte Erhan die drei geänderten Antworten in der laufenden Konsole. Sein
[Wortlaut](2026-12-22-missing-sentences/urteil-erhan.md) ist unverändert abgelegt.

| Antwort | 21. Dezember | 22. Dezember | Was am 22. Dezember fehlt |
| --- | --- | --- | --- |
| Paar 4700.00 und 1368.00 | brauchbar, nicht vollständig | brauchbar, nicht vollständig | derselbe Satz wie bei 4700.00 |
| 4700.00 | brauchbar, nicht vollständig | brauchbar, nicht vollständig | der Auslöser: die Einigung auf den Verzicht auf «fees for service» |
| 1368.00 | brauchbar, nicht vollständig | brauchbar, vollständig | nichts Wesentliches |

Zu 1368.00 hält er fest, dass «Diese Eigenheiten» und «die entsprechende Medienmitteilung» auf Text verweisen, der nicht
gezeigt wird.

**Das ist ein späteres Urteil derselben Person, die die Änderung kannte und die Sätze selbst freigegeben hat, und keine
unabhängige Messung.** Es ersetzt das Ergebnis vom 21. Dezember nicht: Dort bleiben 3 von 6 Antworten vollständig
([Bewertungen, Einträge 21 und 22](human-ratings.md#nach-den-freigaben-vom-22-dezember)).

## Grenzen

- **Der Auslöser für 4700.00 fehlt weiterhin.** Der erste Satz von Abschnitt 2.4 auf S. 4 nennt die Einigung des Runden Tisches
  und des Laborverbands FAMH, ab dem 1. Juli 2026 auf «fees for service» zu verzichten. Er steht auf keiner Zeile des Bogens:
  Der gespeicherte Änderungsbericht zu 4700.00 führt ihn nicht als Fundstelle, und seine Passage nennt nicht beide Nummern des
  Paars. Nur auf diesen zwei Wegen kommt ein Satz auf den Bogen. Die einfache Suche fand die Passage auf Rang 1, sie entscheidet
  aber nicht, was gezeigt wird. In diesem PR ist das bewusst nicht behoben.
- **«Stand der Prüfung» weist diese Lücke nicht aus.** Er zählt die Sätze, die der Bogen gefunden hat. «Vollständig geprüft»
  heisst, dass jeder davon entschieden ist, und sagt nichts über Sätze ausserhalb des Bogens.
- **Verweise ohne Bezugstext.** Bei 1368.00 steht der Satz vor «Diese Eigenheiten» auf «nicht zeigen» (Z18). Der Satz vor
  «die entsprechende Medienmitteilung» ist nur für 4700.00 freigegeben (Z10).
- **Die Rolle ist kein allgemeines Angebot.** Andere Positionen und andere Vergleiche bieten sie erst an, wenn eine Zeile
  dafür eingetragen ist.

## Frühere Messungen und gespeicherte Läufe

`recount.py` im [Suchvergleich vom 21. Dezember](2026-12-21-search-ways/README.md) gibt dieselben Bytes aus wie vor der
Änderung. Messplan, Antworten und Urteile sind unverändert. Alle zwölf gespeicherten Läufe vom 20. Dezember lassen sich weiter
öffnen. Bei P01 bis P04 (Paar 4700.00 und 1368.00) steht wie bisher, dass sich die Freigaben seither geändert haben, bei P05
bis P08 nicht. Ein Test hält das für jede der drei Zeilen und für alle zusammen fest.

## Unabhängige Prüfung

Codex prüfte den Diff `a32f8e81..117f09e5` vor Erhans Entscheidung und danach nur die Korrektur `117f09e5..8168802e`, beide
Male mit `gpt-6.3-astra`, Aufwand `ultra`, codex-cli 0.179.0, nur lesend. Ergebnis zu den drei Fragen: Kein Satz erscheint ohne
Freigabe oder unter einer anderen Rolle, Position oder Brücke. Keine der 28 Entscheidungen geht verloren oder ändert sich. Der
Suchvergleich liest die bytegleiche Kopie.

Ein Befund der Stufe P2 ist korrigiert: Die Nachzählung der [Bewertungen](human-ratings.md) hätte eine gültige Freigabe von Z14
mit der Brücke d abgelehnt, weil deren Satz über zwei Seiten läuft. Ein Test spielt jetzt jede Entscheidung durch, die die drei
Zeilen zulassen. Die Nachprüfung fand nichts Weiteres. Die späteren Commits mit Erhans Kreuzen und dieser Dokumentation waren
nicht Teil der Prüfung.

## Wiederholen

Nötig sind die geprüften Originale vom 1. Januar und 1. Juli 2026 und eine Arbeitskopie des gespeicherten Vergleichs. `rebuild`
übernimmt die Kreuze jeder unveränderten Zeile, `build` schreibt einen leeren Bogen.

```bash
export TARIFHUB_ANALYST_STORE_URL="sqlite:///$PWD/.scratch/comparison.db"
export TARIFHUB_DB_URL="$TARIFHUB_ANALYST_STORE_URL"
scripts/analyst python tools/commentary_rag/approval_sheet.py rebuild
scripts/analyst python tools/commentary_rag/approval_sheet.py read
scripts/analyst python tools/commentary_rag/evidence_fixtures.py block1
scripts/analyst python tools/commentary_rag/evidence_fixtures.py console
unset TARIFHUB_ANALYST_STORE_URL TARIFHUB_DB_URL
scripts/analyst python -m pytest tools/commentary_rag -q
python3 docs/evidence/2026-12-21-search-ways/scripts/recount.py
python3 -m unittest discover -s docs/evidence/2026-12-21-search-ways/scripts
python3 docs/evidence/human-ratings/recount.py
```

Für die Browserprüfung läuft die Konsole gegen die API auf der Kopie. `ANALYST_E2E_URL` ist die lokale Adresse der Konsole.
Der Befehl läuft in `apps/tarifguard`:

```bash
npx playwright test -c playwright.analyst.config.ts e2e-live/evidence-answer.spec.ts
```
