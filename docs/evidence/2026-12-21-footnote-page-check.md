# 21. Dezember 2026 · Fussnotenzeichen im Freigabebogen

Im Vergleich vom 1. Januar zum 1. Juli 2026 lassen sich zwei weitere Sätze vollständig auf ihrer PDF-Seite
belegen. Im [Freigabebogen](2026-12-20-evidence-answer/approval-sheet.md) hat Erhan nach der Seitenprüfung
Z04 als Grund der Änderung und Z10 als Vorgeschichte freigegeben. Beide beziehen sich über die Bezeichnung
«Auftragstaxe» in der Arbeitsmappe auf 4700.00 (Brücke c). Die [Prüfnotizen](2026-12-20-evidence-answer/approval-sheet-pruefnotizen.md)
enthalten seine Begründungen im Wortlaut. Die Seitenprüfung allein gibt keinen Satz frei.

## Regel und Abgrenzung

Die Seitenprüfung und die Anzeige lassen ein Zeichen nur dann aus, wenn `section_reader.markers` in denselben
geprüften PDF-Bytes auf derselben Seite genau diese Ziffern im selben Wortrechteck als Fussnotenzeichen
erkennt. Innerhalb eines gespeicherten Wortes werden die beiden Teile ohne Leerzeichen verbunden.

Die Lesereihenfolge kommt aus `pdftotext -bbox-layout`. Die Erkennung liest `-bbox` und prüft Schriftgrösse
und Fussnote auf derselben Seite. Die beiden Ausgaben werden über Wort und Koordinaten verbunden, weil ihre
Lesereihenfolgen voneinander abweichen können. Der gespeicherte Satz und seine Offsets bleiben unverändert.

Eine Brücke über einen anderen Satz (Nachbarbrücke d oder Abschnittsbrücke e) verlangt weiterhin die strenge
Seitenprüfung. Dafür bleiben die Ziffern als normaler Text an ihren Stellen stehen. Nur wenn die Seite dieselben
Vorkommen auch dann vollständig belegt, kann der Satz eine andere Zeile stützen. Die Regel gilt unabhängig von
Zeilennummer und Entscheidung. Ein Treffer für den eigenen Satz erweitert damit keine fremde Brückenauswahl.

## Alle erkannten Zeichen

Acht Originale wurden mit den SHA-256-Werten der Manifeste abgeglichen. Beide Kommentare wurden vor dem Öffnen
durch `holdout` geprüft. Die Tabelle vergleicht den Wortlaut unmittelbar um das Zeichen ohne die hochgestellte
Ziffer. Der Index in der Lesereihenfolge der Seite beginnt bei 0.

| Fassung | Seite | Index | Wörter auf der Seite | Streng | Mit Erkennung |
| --- | ---: | ---: | --- | --- | --- |
| Januar | 5 | 88 | und Weiterbildungsprogramm **1** zur Spezialistin/zum | nein | ja |
| Juli | 4 | 13 | genetische Positionen **1** mittels Hochdurchsatz-Sequenzierung: | nein | ja |
| Juli | 4 | 170 | entsprechenden Positionen **1** angepasst. Diese | nein | ja |
| Juli | 4 | 221 | im Gesundheitswesen **2** und der | nein | ja |
| Juli | 5 | 150 | Von 2019 **3** bis 2023 | nein | ja |
| Juli | 6 | 246 | ber 2025 **4** ). Bezugnehmend | nein | ja, als `2025).` |

Bei Z04 endete die alte Prüfung nach 54 von 110 Wörtern, bei Z10 nach 27 von 28. Jetzt ergibt sich je ein
vollständiger Treffer, ab Index 95 auf S. 5 und ab Index 217 auf S. 6. Das «ber» in der Tabelle ist der zweite
Teil des am Zeilenende getrennten «Okto-ber». Der [ursprüngliche Nachweis](2026-12-20-in-force-bridge/proof/pagecheck.py)
arbeitet weiterhin mit den rohen Seitenwörtern.

## Auswirkung auf die 36 Zeilen

| Stand | Freigegeben | Nicht zeigen | Offen | Gesperrt |
| --- | ---: | ---: | ---: | ---: |
| Ausgangsbogen `block1-be20388a7a58` | 19 | 10 | 0 | 7 |
| Verworfener Versuch, Zeichen auch bei Brückensätzen ausgelassen | 18 | 9 | 4 | 5 |
| `block1-78cb5f3cf141` vor Erhans Entscheidung | 19 | 10 | 2 | 5 |
| `block1-78cb5f3cf141` nach Erhans Entscheidung | 21 | 10 | 0 | 5 |

Die Arbeitskopie des Vergleichs ergab vor der Änderung den Ausgangsbogen mit `changed: []`.
Der erste Versuch änderte auch die Prüfsummen von Z05 und Z11. Damit hätten zwei vorhandene Entscheidungen ihre
Gültigkeit verloren. Erhan entschied für die getrennte Prüfung der Brückensätze. Der erneute Aufbau übernahm
alle 29 bisherigen Entscheidungen. In den Zeilen änderten sich ausschliesslich Z04 und Z10, abgesehen von der
gemeinsamen Bogen-ID. Alle 19 bisherigen Freigaben stimmen in Rolle, Änderungen, Brücken, Segmenten und Text-Hash überein.

Der Textteil des Bogens führt T10 jetzt auch bei T09 unter «Danach» und bei T11 unter «Davor» an.
An diesen beiden Stellen stand bisher ein Verweis auf die Originalseite. Der Wortlaut aller 19 Texte
bleibt gleich. Diese Kontextangaben gehören zu keiner Brückenauswahl.

| Zeile | Unveränderte Prüfsumme | Bestehende Auswahl | Ausgeschlossene Zusatzoption |
| --- | --- | --- | --- |
| Z05 | `df31f1b7b5ff1307` | e-1 bis e-3, bestätigt e-2 über Z02, Inkrafttreten | `e-4700.00-4` über Z04 |
| Z11 | `e32337e09daa8e5c` | c, nicht zeigen | `d-4700.00-1` über Z10 |

Z06, Z07 und Z16 bleiben bei 4700.00 ohne Brücke. Die Antwort bleibt «Unvollständig geprüft».
Z30 und Z31 bleiben ebenfalls gesperrt. Nach dem Einlesen blieben alle 34 anderen Zeilen gleich.
Ein erneuter Aufbau auf einer Kopie des ausgefüllten Bogens übernahm 31 Entscheidungen, verwarf keine und
ergab für Bogen, Zustand und Freigaben jeweils dieselben Bytes.

## Regression und Anzeige

`test_a_marked_sentence_can_stand_alone_but_cannot_add_a_bridge` prüft die Seitenwörter und Textabschnitte
des Entwicklungsvergleichs erneut. Der Test schlug zuerst wegen der beiden zusätzlichen Optionen fehl. Er
prüft jetzt die vollständige Liste der angebotenen Brücken und die beiden bisherigen Prüfsummen. Zugleich
muss Z04 selbst c und Z10 selbst c und d anbieten. `test_full_marked_segment_on_the_recorded_page` prüft beide
ganzen Sätze mit und ohne Zeicheninformation und vergleicht die Anzeige mit dem gespeicherten Wortlaut.

Der frühere Test `test_a_footnote_mark_between_the_words_fails_the_strict_check` ist durch Positiv- und
Negativfälle ersetzt. Eine fehlende Fussnote, eine normal grosse Ziffer, ein anderer Ort, eine andere Seite,
eine abweichende Nummer und eine ausgelassene echte Zahl bleiben ausgeschlossen. Die Offline-Daten in `evidence_block1.json`
enthalten pro Seite die aus den geprüften Bytes gewonnenen Wortindizes und Ziffern. Der Offline-Test
rekonstruiert ein Zeichen nur bei Übereinstimmung von Index und Ziffer. Die fünf verwendeten Seiten
des Juli-Kommentars enthielten in der Installation und in den Testdaten dieselben Wörter und dieselben
fünf Zeichen an denselben Stellen. Bei allen 39 Segmenten der 36 Zeilen stimmten Treffer und Anzeige überein.

Vor der Entscheidung liefen die beiden Playwright-Fälle der echten Konsole auf der Store-Kopie ohne
Schlüssel. Für 4700.00 stimmten vier freigegebene Sätze und für Paar A vierzehn mit dem Ausgangsstand
überein, jeweils mit Rolle und Brückentext. Alle 12 beziehungsweise 32 Quellen liessen sich mit Markierung öffnen.

Nach Erhans Freigabe kamen in beiden Antworten genau Z04 und Z10 hinzu. Beide Playwright-Fälle bestanden
erneut. Die Konsole zeigte sechs Sätze und 16 Quellen bei 4700.00, 16 Sätze und 36 Quellen bei Paar A.
Alle bisherigen Sätze, Rollen und Brückentexte blieben gleich. Die Konsole öffnete jede Quelle mit
Markierung und stellte keine Modellanfrage.

Die acht geänderten Testantworten der Konsole benutzen weiterhin eigene Testentscheidungen. Neben den
Laufkennungen und Zeitstempeln ändern sich dort nur die Bogen-ID und bei 4700.00 zwei Fälle von
«Seitenprüfung fehlgeschlagen» zu «offen». Die beiden Freigaben des Autors gelten für die echte Installation.

## Lokale Prüfungen

Der erste Gesamtlauf scheiterte an der Testsperre für den gesamten Abschnittsleser. Die API braucht
die PDF-Erkennung auch für die Anzeige. Der Testaufbau in `test_evidence_route.py` lässt dafür nur
die Layoutfunktionen und ihre Datentypen zu. Modell, Anbieter und Bewertung bleiben im Test gesperrt.

Im abschliessenden Lauf bestanden alle 4’914 Python-Tests aus 113 Dateien. Der Abgleich der Test-IDs
mit `--collect-only` ergab keine Lücke. 4’739 Tests liefen in drei Gruppen im Worktree. Die 175 Tests,
die synthetische Ausgaben in Git-Arbeitsverzeichnissen ablehnen, liefen mit eigenem temporärem Pfad
ausserhalb von Git. Die Kopie des gespeicherten Vergleichs blieb im Worktree.

Ruff, der strikte Dokumentationsbau und die 59 Strukturprüfungen bestanden. In der Konsole bestanden
Lint, Build, 425 Vitest-Fälle und 156 Playwright-Fälle. Die optionale Aufnahme für die
Architekturdokumentation war ausgeschaltet.

## Wiederholen

Die Befehle für den Aufbau benötigen die geprüften Originale vom 1. Januar und 1. Juli 2026 sowie eine
Arbeitskopie des gespeicherten Vergleichs. Beide Datenbankvariablen zeigen hier auf diese Kopie.
`rebuild` schreibt den Bogen neu. Die Übernahme lässt sich an einer unveränderten Kopie des ausgefüllten
Bogens prüfen.

```bash
export TARIFHUB_ANALYST_STORE_URL="sqlite:///$PWD/.scratch/comparison.db"
export TARIFHUB_DB_URL="$TARIFHUB_ANALYST_STORE_URL"
scripts/analyst python tools/commentary_rag/approval_sheet.py rebuild
scripts/analyst python tools/commentary_rag/approval_sheet.py read
scripts/analyst python tools/commentary_rag/evidence_fixtures.py block1
scripts/analyst python tools/commentary_rag/evidence_fixtures.py console
unset TARIFHUB_ANALYST_STORE_URL TARIFHUB_DB_URL
scripts/analyst python -m pytest tools/commentary_rag -q
```

Für die Browserprüfung läuft die Konsole gegen die API auf der Kopie. `ANALYST_E2E_URL` ist die lokale
Adresse der Konsole. Aus `apps/tarifguard` prüft folgender Befehl die Einzelposition und das Paar.

```bash
npx playwright test -c playwright.analyst.config.ts e2e-live/evidence-answer.spec.ts -g '4700.00'
```
