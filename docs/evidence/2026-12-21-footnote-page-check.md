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
und Fussnote auf derselben Seite. Sie gibt Seite, Nummer und den Text vor und nach dem Zeichen auf seiner
Zeile zurück. `evidence_cut.marker_boxes` liest die Wortrechtecke derselben PDF-Bytes mit derselben
Zeilengruppierung erneut. Nur bei genau einer passenden Stelle übernimmt die Seitenprüfung das Wort und
alle vier Koordinaten in die Lesereihenfolge. Bei mehrdeutiger Zuordnung bleibt die Zahl stehen.
Der gespeicherte Satz und seine Offsets bleiben unverändert.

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

## Unabhängige Prüfung und Korrektur

Erhan liess Gemini den gesamten Diff `c40bfc3b..21ec864` prüfen. Der übermittelte Bericht nennt keine
Modellversion. Bei (a) übersprungenen Wörtern, (b) fehlenden echten Zahlen, (c) sichtbaren Zeichen und
(d) Änderungen an anderen Entscheidungszeilen fand Gemini keinen Verstoss. Für (e) stimmten Seitenprüfung
und Basiskarten überein. Beim Vergleich von Offline-Test und Installation fand Gemini **F1**.

**F1 · Suche nach einem Neuimport und Wiederimport.** Die erste Fassung ergänzte in
`section_reader._layout` das Wortrechteck am Marker. Der Quelltext dieser Funktion geht über
`product_passages.source_sha256()` in die Einstellungen des Passagenindex ein. Damit trug ein neuer
Index andere Einstellungen als die gespeicherten Fragenvektoren. Der bisherige API-Test erzeugte seine
Fragenvektoren beim Testlauf neu. Die erste Browserprüfung benutzte einen bereits aufgebauten Index.
Beide Prüfungen verdeckten die Abweichung.

| Probe auf diesem Mac mit pdftotext 26.02.0 | Geprüfter Commit `21ec864` | Nach der Korrektur |
| --- | --- | --- |
| Mitgelieferter Test, frischer Import mit e5-Ersatz und eingecheckten Fragenvektoren | «nicht ermittelt» | «ausgeführt» |
| Neue SQLite-Dateien, beide Ausgaben 2026, lokales e5 und lokale Abschnittslesung | Import erfolgreich, Suche «nicht ermittelt» | Import erfolgreich, Suche «ausgeführt» |
| Wiederimport auf Kopie des ursprünglichen Stores | Abbruch im Schritt Index mit `index_failed` | Erfolgreich, Revision 1 beibehalten, null neue Abschnittslesungen |

Die Korrektur stellt `section_reader.py` vollständig auf den Stand vor diesem PR zurück.
Der Einstellungs-Hash wechselt von `ada989aa586037adb31726cfc812749ca8e95dc36c5651900623426dd5167af4`
zurück auf `696faf1eb4dc8113c3d0b0a901131bf78b201fe7b0f6253dec191bc5fdf77a19`.
Das Schema `analyst_index_v3` und `evidence_queries.json` bleiben unverändert.
Der mitgelieferte Regressionstest bleibt in `test_evidence_queries_sync.py`. Ein weiterer Test prüft
zwei gleichlautende Zeilen mit einer hochgestellten und einer normal grossen Ziffer.

Auf beiden Installationen meldete die Suche für 4700.00 und Paar A über `/search`, `/agent` und
`/order` «ausgeführt». Die optionalen Modellschritte blieben ohne Schlüssel und mit Limit null
ausgeschaltet. Der Neuimport verwendete für die zehn Abschnitte das lokale Modell. Gegenüber der
älteren Store-Kopie unterschieden sich einzelne Modellbegründungen für 1368.00 und 4700.00 sowie
die Erklärung, weshalb das Handbuch im Produktindex fehlt. Die beiden Neuimporte vor und nach der
Korrektur zeigten dieselbe Erklärung zum Handbuch.

Der Bogen, die Freigaben, die Passagen und die 15 Testantworten der Konsole stimmten auf beiden
Installationen überein, bei den Antworten bis auf Lauf-ID und Zeitstempel. Der Wiederimport reproduzierte
auch die vollständige Offline-Datei. Playwright prüfte auf beiden Installationen erneut 4700.00 und
Paar A. In allen vier Fällen zeigte Revision 2 «ausgeführt». Alle 16 beziehungsweise 36 Quellen
öffneten mit Markierung.

### Nachprüfung von F1

Erhan liess Claude Opus 5.6 in T3 Code die Korrektur `21ec864..cb4919f` prüfen, nachdem Gemini
sein Nutzungslimit erreicht hatte. Claude las die Dateien in einem frischen Klon ohne Remote und
führte keine Befehle oder Tests aus. Die Angaben zu den Testläufen und Importproben stammen aus
dieser Notiz. Der Bericht bestätigt die Behebung von F1 und sieht bei den Fragen (a) bis (e)
keinen neuen Verstoss. Es bleibt kein Befund der Stufen P1, P2 oder P3.

Die Nachprüfung gilt für die gepinnten Daten und `pdftotext` 26.02.0. Beim Wiederimport prüfte Claude
den Vergleich der Einstellungs-Hashes im Code. Die lokale Importprobe steht in der Tabelle oben.
Die Januarseite mit dem Zeichen war in den Offline-Daten des Klons nicht enthalten. Vor dem Merge
ergab `git diff c40bfc3b..cb4919f -- tools/commentary_rag/section_reader.py` auf diesem Mac keine
Änderung. Der lokal berechnete Einstellungs-Hash stimmte vollständig mit dem oben genannten
ursprünglichen Wert und den gespeicherten Fragenvektoren überein.

Zwei Grenzen sind beim Betrieb zu beachten.

- **Andere Poppler-Versionen.** Der Regressionstest setzt die aufgezeichnete Parser-Version ein.
  Die Installation verwendet die lokale Version. Weicht dadurch der Einstellungs-Hash ab, kann die
  Suche trotz bestandenem Test «nicht ermittelt» melden.
- **Probe-Stores aus `21ec864`.** Mit diesem Stand neu aufgebaute Indizes tragen den abweichenden
  Hash `ada989aa…`. Diese Stores dürfen nicht weiterverwendet werden. Mit der Korrektur scheitert
  dort der Wiederimport und die Suche meldet «nicht ermittelt».

## Lokale Prüfungen

Der erste Gesamtlauf scheiterte an der Testsperre für den gesamten Abschnittsleser. Die API braucht
die PDF-Erkennung auch für die Anzeige. Der Testaufbau in `test_evidence_route.py` lässt dafür nur
die Layoutfunktionen und ihre Datentypen zu. Modell, Anbieter und Bewertung bleiben im Test gesperrt.

Vor der unabhängigen Prüfung bestanden alle 4’914 Python-Tests aus 113 Dateien, nach der Korrektur
alle 4’916 aus 114 Dateien. Der Abgleich der Test-IDs mit `--collect-only` ergab keine Lücke.
4’741 Tests liefen in drei Gruppen im Worktree. Die 175 Tests,
die synthetische Ausgaben in Git-Arbeitsverzeichnissen ablehnen, liefen mit eigenem temporärem Pfad
ausserhalb von Git. Die Kopie des gespeicherten Vergleichs blieb im Worktree.

Ruff, der strikte Dokumentationsbau und die 59 Strukturprüfungen bestanden. In der Konsole bestanden
Lint, Build, 425 Vitest-Fälle und 156 Playwright-Fälle. Die optionale Aufnahme für die
Architekturdokumentation war ausgeschaltet.

## Wiederholen

Den Regressionstest mit frischem Testimport und den gespeicherten Fragenvektoren startet
`scripts/analyst python -m pytest tools/commentary_rag/test_evidence_queries_sync.py -q`.
Er verwendet einen e5-Ersatz mit den aufgezeichneten Modelldaten und gleicht die Parser-Version
für die Portabilität des Tests ab. Bei den beiden Importproben auf diesem Mac liefen der installierte
Parser und das lokale e5 ohne Ersatz.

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
