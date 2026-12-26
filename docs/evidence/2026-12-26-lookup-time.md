# Wie lange dauert es von Hand, wie lange mit TarifHub?

**In fünf von sechs Aufgabenpaaren brauchte der Autor mit TarifHub weniger Zeit als von Hand. Richtig waren auf jedem Weg sechs von sechs Antworten.** Das sind zwölf Aufgaben einer einzigen Person, die TarifHub gebaut hat. Die Messung belegt nicht, dass TarifHub allgemein schneller ist.

## Die Frage

Jemand im Labor will wissen, was sich an einer Position der Analysenliste zwischen dem 1. Januar und dem 1. Juli 2026 geändert hat und auf welcher Seite des Kommentars etwas dazu steht.

## Vorgehen

Der Autor löste am 26. Dezember 2026 zwölf Aufgaben, sechs von Hand mit den Dateien des BAG und sechs mit TarifHub. Je zwei Aufgaben bilden ein Paar: dieselbe Frage zu verschiedenen Positionen. Eine Seite stellte die Fragen, stoppte die Zeit und speicherte die Antworten. Regel, Aufgaben und Lösungen standen vor der Messung fest. Ein erster Durchgang wurde nach Ansicht der Zeiten verworfen, weil das Tempo nicht dem Alltag entsprach. Die Zahlen stammen aus einem neuen Durchgang mit neuen Aufgaben.

- **Von Hand:** sechs Dateien des BAG, schon geöffnet, mit der Suche der Programme. Es sind beide Fassungen der Liste als Excel-Datei und als PDF, das Änderungsdokument und der Kommentar vom Juli.
- **Mit TarifHub:** nur die Seite «Change Analyst» mit den Originalen, die sie anzeigt, Stand `81d08a4b`.
- **Zeit:** vom Erscheinen der Frage bis «Antwort abgeben». Danach liess sich nichts mehr ändern.
- **Richtig:** Alle Teile der Antwort stimmen mit den Dateien des BAG überein: die geänderten Angaben, bei einer Tarifänderung beide Werte, und die Seite des Kommentars.

## Ergebnis

<!-- check: table -->

| Paar | Von Hand | Zeit | Mit TarifHub | Zeit |
|---|---|---:|---|---:|
| Acht Nummern: Welche sind geändert? | drei geänderte gefunden | 120.4 s | drei geänderte gefunden | 80.3 s |
| Tarif geändert | 1749.00 | 41.2 s | 1245.00 | 29.8 s |
| Keine Änderung | 1226.00 | 25.9 s | 3442.00 | 19.4 s |
| Eine Textangabe geändert | 6213.61 | 32.6 s | 6212.56 | 26.1 s |
| Eine Textangabe geändert | 6231.60 | 32.7 s | 6288.61 | 31.6 s |
| Eine Textangabe geändert | 6234.60 | 35.8 s | 6283.61 | 41.2 s |

<!-- /check -->

Alle zwölf Antworten sind richtig. Beim letzten Paar ging es von Hand schneller. Eine Summe, ein Mittelwert und ein Prozentwert stehen hier nicht, weil sie bei sechs so verschiedenen Paaren mehr versprechen, als die Messung hergibt.

## Was dabei auffiel

Die Nummer 3396.10 steht im Änderungsdokument des BAG nur bei einer anderen Position, bei 3396.00 unter «Kumulierbarkeit». Geändert ist der Tarif von 3396.00, nicht der von 3396.10. Wer im Dokument nach der Nummer sucht, muss das auseinanderhalten.

## Grenzen

- **Eine einzige Person.** Der Autor hat TarifHub gebaut, kennt die Dateien und die Art der Aufgaben und hatte für beide Wege eine Anleitung. Das Tempo bestimmte er selbst.
- **Die Arten sind ausgewählt.** Drei der sechs Paare sind von derselben Art. Aufgaben mit zwei geänderten Textangaben fehlen, weil es dafür nicht genug neue Positionen gab. Ob TarifHub dort Zeit spart, zeigt die Messung nicht.
- **Verschiedene Positionen.** Beide Aufgaben eines Paars betreffen verschiedene Positionen. Ein Teil des Unterschieds kann daran liegen.
- **Kleine Abstände.** Beim Paar 6231.60 und 6288.61 beträgt der Abstand 1.2 Sekunden. Bei zwei Aufgaben hat der Autor nebenbei diktiert, bei 3442.00 mit TarifHub und bei 6231.60 von Hand. Beide zählen wie gemessen.
- **Ein Paar von Fassungen**, Januar und Juli 2026.

## Nachrechnen

Im Ordner `docs/evidence/2026-12-26-lookup-time/` liegen die gespeicherten Antworten mit jeder Zeit (`answers.json`, unverändert) und ein Skript. Es zählt die Antworten nach und vergleicht sie mit der Tabelle auf dieser Seite. Mit `--originals` liest es zusätzlich die Excel-Dateien und den Kommentar des BAG und prüft jede Antwort daran.

```bash
python3 docs/evidence/2026-12-26-lookup-time/check.py
scripts/analyst python docs/evidence/2026-12-26-lookup-time/check.py --originals
```
