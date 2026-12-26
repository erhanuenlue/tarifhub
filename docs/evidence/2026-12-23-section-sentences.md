# 23. Dezember 2026 · Die sechs fehlenden Sätze von Abschnitt 2.4

Am 22. Dezember 2026 fehlte Erhan in den Antworten zu 4700.00 und zum Paar 4700.00 und 1368.00 der Auslöser der Änderung: die
Einigung auf den Verzicht auf «fees for service» (Kommentar des Bundesamts für Gesundheit (BAG), S. 4, Abschnitt 2.4). Der Satz
stand auf keiner Zeile des [Freigabebogens](2026-12-20-evidence-answer/approval-sheet.md), und fünf weitere Sätze desselben
Abschnitts auch nicht. Seit dem 23. Dezember stehen alle sechs darauf. Erhan hat fünf davon freigegeben.

Danach fand er 4700.00 vollständig. Das Paar bleibt für ihn unvollständig, jetzt wegen vier Punkten aus Abschnitt 2.5
([sein Urteil](#erhans-neues-urteil), [offene Punkte](#offene-punkte)). Umgesetzt in PR #250, ohne Modellaufruf und ohne Schlüssel.

## Warum die Sätze fehlten

Ein Satz kam bisher nur auf zwei Wegen auf den Bogen: Der gespeicherte Änderungsbericht führt ihn als Fundstelle, weil er die
Nummer, die Bezeichnung oder das Inkrafttreten der Position nennt. Oder seine Passage nennt beide Nummern eines Paars. Sechs
ganze Sätze im Haupttext von Abschnitt 2.4 erfüllen beides nicht. Sie hatten darum keine Zeile, und «Stand der Prüfung» konnte
sie nicht mitzählen. An den Brücken lag es nicht: Die bestehenden Regeln finden für jeden der sechs eine Verbindung zu 4700.00.

## Was sich geändert hat

- **Sechs angemeldete Sätze.** `SECTION_SENTENCES` in `tools/commentary_rag/approval_sheet.py` nennt sie nach Position, vollem
  Text-Hash und Grund. Ihre Zeilen Z37 bis Z42 stehen hinter allen früheren. Passt ein Eintrag nicht auf genau einen Satz, steht
  der Satz schon auf dem Bogen oder ist seine Zeile nicht offen, bricht der Aufbau ab.
- **Nummern werden nur angehängt.** Ein gespeicherter Lauf nennt seine Zeilen nach Nummer. In Lesereihenfolge nummeriert, hielte
  dieselbe Änderung alle acht gespeicherten Produktläufe (P01 bis P08) zurück. Ein Test zeigt das als Kontrolle.
- **Reihenfolge des Kommentars.** Innerhalb einer Rolle stehen die Sätze jetzt nach Seite, Abschnitt, Passage und Anfang, nicht
  mehr nach Zeilennummer.
- **Feste Texte.** «Stand der Prüfung» zählt «Sätze im Freigabebogen» und sagt dazu: «Der Freigabebogen umfasst nicht den ganzen
  Kommentar: Ein Satz, der nicht im Bogen steht, ist hier nicht mitgezählt.» Unter einer zitierten Aufzählung steht: «Ganze
  Aufzählung des Kommentars: Nicht jeder Punkt muss die gefragte Position betreffen.» Die Zeile zur Suche heisst «Unter den ersten
  zehn Suchtreffern». So steht «gefunden» nicht mehr für zwei verschiedene Dinge.
- **Der Prüfstatus spricht von seinen eigenen Zeilen.** «Vollständig geprüft: jeder Satz, der hierzu im Freigabebogen steht, wurde
  gelesen und entschieden». Diesen Wortlaut hat Erhan am 23. Dezember entschieden.
- **Die Freigaben vom 22. Dezember bleiben als Kopie.** Die Datei jenes Tages liegt Byte für Byte als
  [approvals-2026-12-22.json](2026-12-22-missing-sentences/approvals-2026-12-22.json) (`2f36f88d…`). Die Nachzählung der
  [Bewertungen](human-ratings.md) liest beide früheren Stände aus ihren Kopien.

## Vorher und nachher je Zeile

Alle sechs Zeilen gehören zu 4700.00 und waren vorher nicht auf dem Bogen.

| Zeile | Seite | Satz beginnt | Erhans Entscheid | Brücke | Prüfsumme |
| --- | ---: | --- | --- | --- | --- |
| Z37 | 4 | «Mit Blick auf die Einhaltung der Vorgaben …» | Grund | e, Satz von Z01 | `527c3dbefea8d7c7` |
| Z38 | 4 | «Damit sollen potenzielle Fehlanreize, …» | Grund | d, Satz von Z01 | `4730d719297a0444` |
| Z39 | 4 | «Mit dieser Massnahme sollen jährlich …» | Vorgeschichte | d, Satz von Z01 | `1cc55dee7961e7fa` |
| Z40 | 5 | «In den letzten Jahren wurden bei den Laboranalysen …» | nicht zeigen | keine | `733df8ac08fb0ec1` |
| Z41 | 5 | «Die Kosteneinsparungen der nun beschlossenen …» | Folge | e, Satz von Z02 | `cd6dc06fab320f2d` |
| Z42 | 5 | «Gleichzeitig läuft das Projekt transAL-2, …» | Folge | e, Satz von Z02 | `9f0ee0babebb81e6` |

Erhans Begründungen stehen im Wortlaut in den
[Prüfnotizen](2026-12-20-evidence-answer/approval-sheet-pruefnotizen.md#erganzung-vom-23-dezember-2026). Die Abweichung, die er bei
Z40 nennt, ist der Trennstrich am Zeilenende: Die gespeicherte Passage hat ihn verloren, das Original druckt «Vitamin-D-Analysen».

| Stand des Bogens | Zeilen | Freigegeben | Nicht zeigen | Offen | Gesperrt |
| --- | ---: | ---: | ---: | ---: | ---: |
| `block1-0bc7a7becea7`, 22. Dezember | 36 | 24 | 7 | 0 | 5 |
| `block1-27a2498b3571` vor Erhans Entscheid | 42 | 24 | 7 | 6 | 5 |
| `block1-27a2498b3571` nach Erhans Entscheid, 23. Dezember | 42 | 29 | 8 | 0 | 5 |

Der Neuaufbau übernahm alle 31 Entscheidungen und verwarf keine. Die 36 früheren Zeilen behielten Nummer, Textnummer, Prüfsumme,
Entscheid, Rolle, Änderungen, Textstellen, Brücken und Text-Hash. Ein Test vergleicht sie mit der Kopie vom 22. Dezember.

## Vorher und nachher je Antwort

Beide Stände liefen durch die echte API auf derselben Kopie des Stores, der alte mit dem Code von `cbc1a8eb`.

| Antwort | Kommentarsätze | Quellen | Dazugekommen | Stand der Prüfung |
| --- | ---: | ---: | --- | --- |
| 4700.00 | 8 → 13 | 19 → 37 | Z37, Z38, Z39, Z41, Z42 | 16 → 22 Sätze im Bogen, 8 → 13 gezeigt, 5 → 6 nicht gezeigt, 3 ohne Verbindung |
| Paar 4700.00 und 1368.00 | 19 → 24 | 40 → 58 | dieselben fünf, nur im Teil 4700.00 | bei 4700.00 wie oben, sonst unverändert |
| 1368.00 | 8 → 8 | 15 → 15 | nichts | unverändert |
| Paar 1012.00 und 1745.00 | 5 → 5 | 17 → 17 | nichts | unverändert |
| 1012.00 | 2 → 2 | 8 → 8 | nichts | unverändert |
| 1745.00 | 2 → 2 | 8 → 8 | nichts | unverändert |

Alle bisherigen Karten blieben in allen sechs Antworten gleich und in derselben Reihenfolge. In der echten Konsole bestanden alle
sechs Fragen den Browsertest ohne Schlüssel, und jede Quelle öffnete sich mit markierter Stelle, auch Z37 mit seiner Fussnotenziffer.

![Antwort zu 4700.00, zuerst die zwei neuen Sätze unter «Grund der Änderung»](2026-12-23-section-sentences/4700.00.webp)

Die Aufnahme der anderen Antwort: [Paar 4700.00 und 1368.00](2026-12-23-section-sentences/pair-a.webp).

## Erhans neues Urteil

Am 23. Dezember beurteilte Erhan die zwei geänderten Antworten in der laufenden Konsole gegen den BAG-Kommentar. Sein
[Wortlaut](2026-12-23-section-sentences/urteil-erhan.md) ist unverändert abgelegt.

| Antwort | 21. Dezember | 22. Dezember | 23. Dezember | Was am 23. Dezember fehlt |
| --- | --- | --- | --- | --- |
| 4700.00 | brauchbar, nicht vollständig | brauchbar, nicht vollständig | brauchbar, vollständig | nichts Relevantes |
| Paar 4700.00 und 1368.00 | brauchbar, nicht vollständig | brauchbar, nicht vollständig | brauchbar, nicht vollständig | vier Punkte aus Abschnitt 2.5 |

Bei 4700.00 fehlen die früheren Sparmassnahmen (Z40) und die Tabelle der zehn anderen Positionen auf S. 5. Beides wertet er als
allgemeinen Kontext, nicht als Lücke.

**Das ist ein späteres Urteil derselben Person, die die Änderung kannte und die Sätze selbst freigegeben hat, und keine
unabhängige Messung.** Es ersetzt kein früheres. Alle früheren Urteile bleiben mit ihrem Datum stehen, auch «1368.00: vollständig»
vom 22. Dezember. 1368.00 allein hat er am 23. Dezember nicht neu beurteilt
([Bewertungen, Einträge 21 bis 23](human-ratings.md#nach-den-freigaben-vom-23-dezember)).

## Offene Punkte

Beides ist auf Erhans Entscheid in PR #250 nicht behoben.

Nachtrag vom 23. Dezember, später am Tag: Was seither mit beiden Punkten geschah, steht unter
[Die elf fehlenden Sätze von Abschnitt 2.5](2026-12-23-section-2-5.md).

**1. Vier Lücken aus Abschnitt 2.5 (S. 6).** Drei betreffen Sätze, die für 1368.00 auf keiner Zeile stehen, aus demselben Grund wie
die sechs Sätze oben. Die vierte betrifft einen Satz, der auf «nicht zeigen» steht.

| Was fehlt | Sätze des Kommentars | Heute auf dem Bogen |
| --- | --- | --- |
| Weitere Tarifanträge | «Zusätzlich wurden weitere Tariferhöhungen beantragt.» «Nicht alle geforderten Tariferhöhungen sind nachvollziehbar und plausibel.» | auf keiner Zeile |
| Administrativer Mehraufwand | «Ein erhöhter Aufwand beim Neugeborenen-Screening bezüglich der Auftragstaxe scheint plausibel, jedoch nicht quantifizierbar: …» | nur bei 4700.00 (Z12), dort «nicht zeigen» |
| | «Ebenso weisen die Antragstellenden einen hohen Anteil an Papierrechnungen zum Versand an die Eltern aus, …» | auf keiner Zeile |
| Sinkende Geburtenzahlen | «Die Geburtenzahlen lagen gemäss Bundesamt für Statistik im Jahr 2019 bei rund 86'000 Lebendgeburten und 2024 bei rund 78'000 Lebendgeburten.» «Mit sinkenden Geburtenzahlen steigen die Kosten pro Analyse für das Neugeborenen-Screening Labor.» | auf keiner Zeile |
| Grundlage der Tarifkalkulation | «Das Neugeborenen-Screening wird in der Schweiz einzig im Neugeborenen-Screening Labor angeboten, welches nur die Analyse «Neugeborenen-Screening» durchführt.» | bei 1368.00 (Z18) «nicht zeigen», bei 4700.00 und beim Paar gesperrt (Z07, Z31) |

**2. Die Anzeige «Vollständig geprüft».** Die Konsole meldet das für 1368.00, obwohl relevante Informationen aus dem Kommentar
fehlen. Für Erhan ist das der wichtigste Befund: «Der Prüfstatus beschreibt die Bearbeitung des Freigabebogens. Die fachliche
Vollständigkeit gegenüber dem Original muss separat beurteilt werden.» Die neue Zeile zum Umfang des Bogens steht direkt darunter,
der Befund besteht trotzdem.

## Grenzen

- **Der Bogen ist nicht der ganze Kommentar.** Für 4700.00 enthält er jetzt jeden ganzen Satz im Haupttext von Abschnitt 2.4. Nicht
  darauf sind der Titel, der nur als Brücke dient, die Tabelle auf S. 5 mit ihrer Einleitung und die zwei Fussnoten. Für andere Abschnitte gilt das
  nicht, wie die offenen Punkte zeigen.
- **Z04 ist eine ganze Aufzählung mit drei Gründen.** Nur der erste handelt von der Auftragstaxe. Sie bleibt ganz: Aufzählungen zu
  teilen, würde den Text freigegebener Zeilen ändern, und Z23 und Z35 stehen in gespeicherten Läufen. Darum die feste Zeile darunter.
- **Der Satz zu transAL-2 (Z42) spricht von allen Positionen der Liste ausser den Schnellen Analysen.** Er nennt weder 4700.00 noch
  einen Termin. Die Verbindung zeigt nur die Abschnittsbrücke, und die Antwort sagt das.
- **Die Zählung kennt keine Einzahl.** Beim Paar 1012.00 und 1745.00 steht «1 Sätze im Freigabebogen». Nachtrag vom 23. Dezember,
  später am Tag: Dort steht jetzt [«1 Satz im Freigabebogen»](2026-12-23-section-2-5.md#was-sich-geandert-hat).

## Frühere Messungen und gespeicherte Läufe

`recount.py` im [Suchvergleich vom 21. Dezember](2026-12-21-search-ways/README.md) gibt dieselben Bytes aus wie vor der Änderung.
Alle zwölf gespeicherten Läufe vom 20. Dezember lassen sich weiter öffnen. Bei P01 bis P04 steht wie bisher, dass sich die Freigaben
seither geändert haben, bei P05 bis P08 nicht. Ein Test hält das für die sechs Zeilen unter jeder Rolle fest. Eine gespeicherte
Antwort zeigt keine der beiden neuen Zeilen und behält das Etikett «Von der Suche gefunden», wie die Seite es an jenem Tag zeigte.

## Unabhängige Prüfung

Codex prüfte vor Erhans Entscheid den Diff `cbc1a8eb..aa09fbdd` und danach zweimal nur eine Korrektur, jedes Mal mit
`gpt-6.3-astra`, Aufwand `ultra`, codex-cli 0.179.0, nur lesend. Die Commits stehen in PR #250. Ergebnis: Kein Satz erscheint ohne
Freigabe oder unter einer anderen Rolle, Position oder Brücke. Kein Entscheid und kein gespeicherter Lauf geht verloren. Die datierten
Zählungen lesen ihre Kopien.

| Befund | Stufe | Erledigt |
| --- | --- | --- |
| Ein angemeldeter Satz wurde nur mit den Zeilen seiner eigenen Position verglichen | P2 | korrigiert, nachgeprüft in `aa09fbdd..3d5f6881` |
| Die Anleitung sprach vom ganzen Abschnitt 2.4 statt von seinem Haupttext | P3 | korrigiert, nachgeprüft in `aa09fbdd..3d5f6881` |
| «jeder Satz im Freigabebogen» konnte als der ganze Bogen gelesen werden | P2 | Wortlaut von Erhan entschieden, nachgeprüft in `3d5f6881..784c3c1a` |

*Nachtrag vom 26. Dezember 2026, aus dem Pull Request:* `aa09fbdd` ist der erste Commit mit den sechs Sätzen, `3d5f6881` die Korrektur und `784c3c1a` der Stand mit Erhans Entscheiden. Beide Nachprüfungen
fanden nichts Weiteres, kein P1 und kein P2 blieb offen. Diese Dokumentation war nicht Teil der Prüfung. Auf `main` steht alles als ein Commit, `d9a55dfc`.

Die Nachprüfungen fanden nichts Weiteres. Diese Dokumentation und Erhans Urteil waren nicht Teil der Prüfung.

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
