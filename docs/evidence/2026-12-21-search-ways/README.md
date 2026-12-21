# Was bringt die Nachsuche auf der Produktseite?

**Vorbereitung vom 21. Dezember 2026.** Die [neue Seitenprüfung](../2026-12-21-footnote-page-check.md)
und Erhans Freigaben für Z04 und Z10 sind in den Ausgangswerten enthalten. Die [Präregistrierung](manifest.json)
legt vor der Zählung fest, wie wir die beiden Suchwege vergleichen.

## Was wir vergleichen

Die Seite `/change-analyst` zeigt, was sich in der Analysenliste vom 1. Januar zum 1. Juli 2026 geändert hat.
Der Code baut die Belegantwort aus geprüften Quellen und Erhans Freigaben. Die einfache Suche meldet für jeden
gezeigten Kommentarsatz, welche seiner Teile sie in den ersten zehn Passagen findet. Beim Suchweg «Agent» kann
das Modell bis zu zweimal weitere zehn Passagen anfordern. Die Belegantwort steht zu diesem Zeitpunkt schon fest.
Ein zusätzlicher Treffer kann deshalb die Suche verbessern, während der Leser denselben Satz mit denselben Quellen sieht.

Geplant sind je Route sechs vorbereitete Entwicklungsfragen mit beiden Suchwegen in drei Runden.
Das ergibt je Route 36 Läufe, insgesamt 72. Alle verwenden «Feste Reihenfolge».
Die lokale Route läuft zuerst, danach die Claude API. Die Reihenfolge der Fragen steht vorab im Messplan.
Die einfache Suche beginnt in der ersten und dritten Runde, der Agent in der zweiten.
Der Vergleichsweg, auf dem ein Modell die Antwort schreibt und keine feste Top-10-Suche angeboten wird,
bleibt ausserhalb der Messung. Auch «Modell ordnet» und neue Fragen sind ausgeschlossen.
Damit bleiben Frage, Vergleich und Reihenfolge beim Wechsel des Suchwegs gleich.

## Vorprüfung ohne Modell

Für den Produktstand `2c1e933a` stimmen die ersten zehn Treffer der vollständigen Rangliste bei
allen sechs von sechs Fragen mit der einfachen Suche überein. Die Ranglisten beruhen auf den gespeicherten
Fragevektoren. «Ganz gefunden» verlangt für einen Satz sämtliche Passagen seiner Teile.
Der letzte Rang nennt bei einer Lücke die Stelle, an der der Satz erstmals vollständig belegt ist.

| Frage | Alle angezeigten Einheiten | Ganz gefundene Kommentarsätze in den ersten zehn | Erst später vollständig, je Satz ein Rang |
|---|---:|---:|---|
| Paar A, 4700.00 und 1368.00 | 21 | 12 von 16 | 13, 13, 16 und 17 |
| Paar B, 1012.00 und 1745.00 | 15 | 5 von 5 | keine |
| 4700.00 | 8 | 2 von 6 | 11, 15, 16 und 19 |
| 1368.00 | 9 | 6 von 7 | 11 |
| 1012.00 | 6 | 2 von 2 | keine |
| 1745.00 | 6 | 2 von 2 | keine |
| Summe der sechs Antworten | 65 | 29 von 38 | 9 von 38 Sätzen bei 3 von 6 Fragen |

Jede Anzeige zählt einmal pro Frage. Derselbe Satz kann im Paar und bei einer Einzelfrage vorkommen.
Die übrigen Einheiten sind Werte, Wortlaut, Hinweise und der Stand der Prüfung. Die Suchquote bezieht sich
nur auf die Kommentarsätze. Die vollständigen ersten Ränge und die Ränge für alle Teile stehen in [offline.json](offline.json).

## Drei Probeläufe durch die Konsole, alle von der Zählung ausgeschlossen

Die Probeläufe fanden auf `3b8ad912` vor den beiden neuen Freigaben statt. Deshalb hat Paar A hier zwei Sätze weniger.
Playwright hat für jeden Probelauf einen neuen Browser geöffnet, den vorbereiteten Vergleich und Paar A gewählt,
den Suchweg und «Feste Reihenfolge» angeklickt und die fertige Seite sowie die Antworten der API erfasst.
Alle drei Ansichten zeigten dieselben 19 von 19 Einheiten in derselben Reihenfolge. Beide Agent-Antworten
stimmten einschliesslich Quellen und Prüfstand mit der einfachen Suche überein. Nur Antwort-ID und Zeitstempel
bleiben beim Vergleich der Belegantworten unberücksichtigt.

| Probelauf, jeweils Paar A | Ganz gefunden, vorher und nachher | Nachsuchen, ausgeführt von erlaubt | Tokens ein / aus | USD aus Nutzung | Server in s | Browser in s |
|---|---|---|---:|---:|---:|---:|
| [dry-1](dry/dry-1.json), lokal, einfache Suche ohne Modell | 12 von 14, unverändert | keine vorgesehen | 0 / 0 | 0 | 0.618 | 0.926 |
| [dry-2](dry/dry-2.json), lokal, Agent mit Qwen | 12 von 14, unverändert | 2 von 2 | 10146 / 131 | 0 | 51.403 | 51.677 |
| [dry-3](dry/dry-3.json), Claude API, Agent | 12 von 14 auf 14 von 14 | 1 von 2 | 17587 / 340 | 0.077148 | 17.705 | 18.022 |

Für alle drei Probeläufe zusammen ergeben sich USD 0.077148 aus der gemeldeten Nutzung.
Das ist ein berechneter Betrag. Die lokale Inferenz hat keine API-Gebühr. Die Serverzeit addiert die Dauer der
beiden Anfragen für Aufbau und Suche. Die Browserzeit läuft vom Aufruf der Seite bis zur fertigen Ansicht.
Beim ersten Agent-Aufruf je Route kommt das Laden des Suchmodells hinzu. Ein Probelauf pro Kombination
reicht für keine Aussage zur Stabilität.

## Wie die Entscheidung fällt

- **H1** prüft die Gleichheit aller Belegantworten mit der ersten lokalen einfachen Suche je Frage.
  Ein Unterschied stoppt die Messung. Dann bleibt die Entscheidung offen.
- **H2** verlangt bei jeder Frage mit einer Lücke auf jeder Route in mindestens zwei von drei Agent-Läufen
  mehr ganz gefundene Sätze als bei der einfachen Suche.
- **H3** erwartet bei vollständigen ersten zehn Treffern keinen weiteren Suchauftrag.
  Die [Läufe vom 20. Dezember](../2026-12-20-agent-live/README.md) sprechen dagegen.
  Bei Paar B suchte das Modell in beiden von zwei Agent-Läufen trotz fünf von fünf ganz gefundenen Sätzen weiter.
- **H4** beschreibt Zeit und Kosten je Route und Suchweg, jeweils mit Median und Spannweite.

Bei gleicher Antwort bleibt «Einfache Suche» die Vorgabe. Die Nachsuche bleibt wählbar.
Sie kann auf dieser Seite keine neue Passage in die Belegantwort aufnehmen. Erhan beurteilt allein,
welche zusätzlichen Passagen in der Antwort fehlen. Die Herkunft der Passagen bleibt beim Bewerten verdeckt.
Ein Modell beurteilt die Antworten nicht.

## Frühere Messungen

[ADR-027](../../adr/027-coverage-decision.md) beschreibt die Phasen 3 und 4. In Phase 3 erhielt der Agent
bei fünf von fünf Hauptfällen ein positives Gesamturteil, die feste Suche mit zehn Treffern bei vier von fünf.
In Phase 4 lösten die drei Varianten je 18 von 19 Fällen. Die Prüfung für Belege jenseits von Rang zehn blieb offen.
Im [Z4-Lauf vom 11. Dezember, Abschnitt 4](../2026-12-11-z4-primary-run.md) bewertete das Prüfmodell astra
19 von 20 Agent-Antworten und 18 von 20 Antworten der festen Suche mit «ja». Ein Unterschied liess sich
nicht zeigen. Damals schrieb ein Modell die Antwort. Diese Ergebnisse gehen in keine neue Zählung ein.

## Offline nachrechnen

Im Repository-Stamm mit Python und seiner Standardbibliothek ausführen.

```sh
python3 docs/evidence/2026-12-21-search-ways/scripts/recount.py
python3 -m unittest discover -s docs/evidence/2026-12-21-search-ways/scripts -v
```

| Datei | Was sie belegt |
|---|---|
| [manifest.json](manifest.json) | Messplan mit Fragen, Reihenfolge, Hypothesen, Regeln, Modellversionen, Ports und Prüfsummen |
| [offline-inputs.json](offline-inputs.json), [rankings.json](rankings.json), [offline.json](offline.json) | Für die Rechnung nötige Felder der sechs Antworten, vollständige Ranglisten und daraus berechnete Ausgangswerte |
| `dry/` | Drei getrennt markierte Probeläufe mit der gelieferten Belegantwort, den angezeigten Einheiten, Zeiten und Nutzungsdaten |
| `scripts/live/` | Kopie und Prüfung der Originale, Offline-Ranglisten, API- und Konsolenstart, Messplan und Playwright-Treiber |
| `scripts/metrics.py`, `scripts/audit.py`, `scripts/recount.py` | Treffer, Entscheidungen, Gleichheit, Zeit und unabhängige Nachrechnung der Kosten |
| `scripts/sheet.py` | Vorbereitung und Prüfung des Bewertungsbogens nach der Messung |
| `scripts/test_*.py`, `scripts/fixtures/` | Tests mit erfundenen Beispieldaten |
