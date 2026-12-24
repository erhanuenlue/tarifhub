# 2026-12-20: Belegantwort ohne Modell für den vorbereiteten Vergleich (PR #220)

**Ergebnis.** In der Change-Analyst-Konsole (`/change-analyst`) wählt man den vorbereiteten Vergleich 1. Januar 2026 →
1. Juli 2026 und eine von sechs Fragen: das Paar 4700.00 + 1368.00, das Paar 1012.00 + 1745.00 oder eine dieser vier
Positionen. Die Antwort baut Code aus gespeicherten, geprüften Belegen. Sie zeigt die amtlichen Taxpunkte, die amtlichen
Texte vorher und nachher und die Sätze des BAG-Kommentars, die der Autor im Freigabebogen einzeln freigegeben hat. Jeder Beleg
öffnet sein Original an der markierten Stelle. Auf diesem Weg ruft nichts ein Sprachmodell, einen Richter oder ein
Einbettungsmodell auf. Fehlt ein Beleg oder eine Freigabe, steht ein fester Hinweis da. Der bisherige Antwortweg bleibt als
Vergleichsarm unter `/change-analyst/vergleichsarm`, unverändert.

Kennzeichnung: Alles auf dieser Seite lief **ohne Modell**. Die Probe lief **LIVE** gegen die echte API, aber ohne
Anbieter-Schlüssel und ohne Einbettungsmodell. Kosten: keine. Es gab keinen bezahlten Modellaufruf; die drei Codex-Prüfungen
liefen über das ChatGPT-Abonnement.

## Wie die Antwort entsteht

- **Revision 1** (`POST /api/v1/evidence-answers`) prüft zuerst die Aktualität an einer Stelle: Ist der Vergleich veraltet
  oder ist eine Position veraltet oder fehlt sie, steht nur ihr Hinweis da. Danach kommen pro Position die Wertkarte, die
  Textkarte der geänderten Spalte (mit der Zeile des Änderungs-PDFs, wenn der Brief sie bestätigt hat) und die freigegebenen
  Sätze in fester Rollenfolge: Grund, Inkrafttreten, Vorgeschichte. Beim Paar folgen der Zusammenhang und die Vorgeschichte
  beider Positionen. Ist eine Position des Paars zurückgehalten, nennt der Paarblock ihren Grund mit einem eigenen festen
  Hinweis: «eine Position fehlt im Vergleich» für einen fehlenden Brief, «veraltet» für einen veralteten.
- **Wertkarte.** Die Taxpunkte stehen in Navy und Mono, wie jeder eingefrorene Wert der Konsole. Darunter steht für jede
  der beiden Ausgaben der eingefrorene Datensatz, aus dem der Wert kommt: Version und gekürzter `record_hash`, zum
  Beispiel «eingefroren 1. Januar 2026: v1 2777db5c6091…». Die Chips kommen aus den Datensätzen des gespeicherten Briefs;
  ein Datensatz ohne vollständigen Hash bekommt keinen Chip, der Wert bleibt stehen.
- **Revision 2** (`POST …/search`) ergänzt die einfache Suche: eine hybride Rangliste von 10 Passagen für die gestellte
  Frage, ein Paar ist eine Frage, keine Nachsuche. Der Fragevektor ist einmal offline mit dem e5-Modell des Index
  aufgezeichnet (`tools/commentary_rag/evidence_queries.json`). Pro Satz steht danach «alle Teile», «einzelne Teile», «kein
  Teil» oder «nicht ermittelt». Die Suche entscheidet nichts, was gezeigt wird.
- **Freigabe.** Ein Satz erscheint nur mit einer Freigabe aus `approvals.json`. Die Freigabe gilt nur, wenn der gespeicherte
  Text noch denselben SHA-256 hat, die Stelle (Seite, Abschnitt, Vorkommen) dieselbe ist und die Rolle zur Frage passt.
  «Zusammenhang» gilt nur für das Paar. Der Satz wird gezeigt, wie das Original ihn druckt: Ein am Zeilenende verlorener
  Bindestrich vor einem Grossbuchstaben kommt aus den Zeilen der Seite zurück. Schreibweisen bleiben wörtlich, «SVMT» im
  Kommentar steht neben «SVTM» in Liste und Arbeitsmappe.

## Freigabebogen Block 1

Nachtrag: Seit der Fassung `block1-be20388a7a58` ist Z05 über die Abschnittsbrücke freigegeben, mit dem Stand der Prüfung je Block und dem Unterschied im Wortlaut: [2026-12-20-in-force-bridge.md](2026-12-20-in-force-bridge.md). Die Zahlen dieses Abschnitts beschreiben PR #220.

Der Bogen der Fassung `block1-edc1f020a919` hat 36 Blöcke: 28 zur Entscheidung und 8 gesperrte ohne Kästchen (6 ohne
Brücke zu 4700.00, 2 deren Seitenwörter den Text nicht genau ergeben). Der Autor hat entschieden: 18 freigegeben, 10 «nicht zeigen». Der Leser hat den Bogen gegen den Zustand geprüft
(Zustands-Hash, Fassungszeile, Prüfsumme jeder Zeile, keine doppelte Zeile): 0 Blöcke abgelehnt. Die Begründungen des Autors
stehen in [approval-sheet-pruefnotizen.md](2026-12-20-evidence-answer/approval-sheet-pruefnotizen.md), der Leitfaden in
[approval-guide.md](2026-12-20-evidence-answer/approval-guide.md).

*Nachtrag vom 24. Dezember 2026:* Unter den 18 Freigaben sind Z26 und Z28, der Satz zum Referenzdokument als Grund bei 1012.00 und 1745.00. Erhan
hat ihn am 24. Dezember noch einmal gelesen und nennt ihn eine Beschreibung. Sein Urteil vom 20. Dezember bleibt hier stehen, die Antwort zeigt den
Satz seither unter «So beschreibt der Kommentar die Änderung» ([2026-12-24](2026-12-24-all-changed-positions.md)).

Aus der Durchsicht des Autors kamen vier Befunde. Alle sind behoben und mit Tests auf aufgezeichneten Eingaben gesichert
(`tools/commentary_rag/test_evidence_block1.py`, `evidence_block1.json`):

1. Die Seiten 5 und 19 des Änderungs-PDFs für 1012.00 und 1745.00 stehen jetzt im Leitfaden und als Quelle auf der Textkarte.
2. Amtliche Schreibweisen bleiben wörtlich (SVMT und SVTM).
3. Der Bindestrich in «Neugeborenen-Screening» (T11) ist zurück. Nur dieser eine gezeigte Satz unterscheidet sich vom
   gespeicherten Text.
4. Der Satz zum Inkrafttreten steht auf Seite 4 zweimal (Abschnitte 2.2 und 2.3). Die Zuordnung ist abschnittsgenau: Wird die
   Freigabe auf die andere Kopie verschoben, ist sie ungültig, und die Antwort zeigt die festen Hinweise.

Weitere Regressionstests: das Datum der Fassung des Referenzdokuments (1.2.2026, T18) steht nicht für das Inkrafttreten
(1.7.2026, T19); eine Empfehlung oder ein Antrag steht unter «Vorgeschichte» und nie als Entscheid (T01 gegenüber T02, T06 und
T11 gegenüber T14).

## Prüfungen

| Schritt | Ergebnis |
| --- | --- |
| 3.1 Servertests pro Regel | `test_evidence_answer.py` 42, `test_evidence_cut.py` 17, `test_approval_sheet.py` 14, `test_evidence_route.py` 18, `test_evidence_block1.py` 19: alle bestanden. Neu: die Chips jeder Wertkarte mit den gespeicherten Versionen und Hashes der vier Positionen, der Hinweis `pair_missing` (zuerst rot: der Paarblock nannte einen fehlenden Brief «veraltet») und dieselben Hinweiscodes mit demselben festen Text in API und Konsole |
| 3.2 kein Modell, falscher Satz | Jeder Modell-, Richter- und Gate-Einstieg sowie der e5-Lader schlagen im Test fehl, die Antwort entsteht trotzdem (Revision 1 und 2). Ein falscher Satz in jedem Freitext der gespeicherten Briefs erscheint nirgends. |
| 3.2b Karte weg, Stelle vertauscht | Eine fehlende oder vertauschte Satzstelle macht die Freigabe ungültig (Servertest). Im Browser vergleicht der Test jede Karte und jede Quelle samt Suchtexten und Vorkommen. Mutation: Der Viewer kehrt die Suchtexte um, 2 Browsertests werden rot; die Wertkarte zeigt keine Chips, 30 Unit-Tests werden rot. |
| 3.3 Browser (Mock) | 23 Tests zur Belegantwort: sechs Auswahlen mit Test-Freigaben und einmal leer, jede Quelle geöffnet, veralteter Vergleich, veraltete Position, fehlende Position, Agentenweg mit 503, Problemantworten mit falschem Satz, neue Frage verwirft die alte |
| 3.4 alter Weg | Die Tests des Vergleichsarms laufen gegen `/change-analyst/vergleichsarm`, keiner übersprungen |
| Konsole gesamt | lint 0, build 0, Vitest 284 bestanden, Playwright 132 bestanden und 1 übersprungen (die Bildschirmaufnahme für arc42, wie auf `main`) |
| Python gesamt | `tools/commentary_rag`: 4586 bestanden, 0 übersprungen; ruff ohne Befund |
| 3.5 Exporte | `decision_export.py export` vorher und nachher gleich `2026-12-18-demo-core/decisions/digests.json` «new»: `decisions.json` `77857c6c555d…`, `live.json` `be5aebbac09e…`, `enforced.json` `bd8b19be9e44…`, `sets.json` `2023a774f20b…`, zuletzt auf `23cf93bd`. Frühere Evidenzpfade unverändert. |
| 3.6 Gates | mkdocs `--strict` 0, `cas_check.py --ci` 0, Freeze-Linie unberührt, CI alle 8 Checks grün |

## Probe mit den Freigaben des Autors

Die sechs Auswahlen liefen zweimal durch die echte Konsole und API, beide Male 6 von 6 bestanden. Der erste Lauf (`381f6591`)
ist der, den der Autor beurteilt hat: vom Klick bis zur letzten Basiskarte 69 bis 959 ms, bis Revision 2 96 bis 984 ms. Der
zweite Lauf (`056507da`) zeigt zusätzlich die Chips der eingefrorenen Datensätze: 78 bis 880 ms, bis Revision 2 104 bis
903 ms. Sonst sind die sechs Antworten der beiden Stände gleich. Alle Antworten, Zeiten, Revisionen und Bilder stehen in
[rehearsal/probe.md](2026-12-20-evidence-answer/rehearsal/probe.md).

Urteil des Autors zu beiden Paaransichten des ersten Laufs, 20. Dezember 2026, unverändert übernommen:

> My verdict on both pair views: both are domain-correct and complete for the approved scope of block 1. Values, evidence, roles, relevance to the question and completeness are all correct; evidence links 28/28 (pair A) and 17/17 (pair B), all 45 opened and checked against the originals.

## Prüfung durch Codex

- **Prüfung 1** (gpt-6.3-astra, ultra, read-only) der Änderung `5e1f13b..363259d`: 4 P1, 5 P2, 1 P3. Behoben wurden alle P1
  und P2: Suche mit aufgezeichneten Vektoren statt e5 zur Laufzeit, Prüfsumme des Zustands, Satz-Hash der Freigabe,
  Vorgeschichte beim Paar, Sperre vor dem ersten Brief, eine Rangliste pro Frage und drei Testkorrekturen. Den P3 (Wortlaut
  von `pair_withheld`, wenn ein Brief fehlt) hat der Autor zur Behebung entschieden: Ein fehlender Brief hat jetzt den
  eigenen Hinweis `pair_missing`, zuerst mit einem roten Test nachgewiesen.
- **Nachprüfung** der Korrekturen: Alle 14 (9 Befunde, 5 Befunde des Autors) halten. Neu gemeldet wurde ein P2: Der
  Offline-Rekorder `evidence_queries.py record` prüfte die Holdout-Sperre nicht. Behoben in `874f38d2` mit einem Test.
- **Gezielte Nachprüfung** nur von `874f38d2`, auf Wunsch des Autors, weil der Commit die Holdout-Sperre berührt:
  gpt-6.3-astra, Aufwand ultra, read-only, codex-cli 0.177.1, Sitzung `01a290fa-d37c-7323-b60f-b8c7e2b5c7ab`. Alle vier
  Fragen erfüllt, kein Befund: Die Sperre greift vor jedem Feld des Vergleichs und vor e5, es ist dieselbe Freigabe des
  ausgelieferten Manifests wie in der API und in `approval_sheet.load`, der Test ist ohne die Korrektur rot und mit ihr
  grün (von Codex statisch geprüft, hier ausgeführt), keine Invariante ist verletzt.

## Wiederholen

```bash
python tools/commentary_rag/approval_sheet.py read
python -m pytest tools/commentary_rag -q
cd apps/tarifguard && npm run lint && npm run build && npm test
```

Die Probe: API mit `TARIFHUB_ANALYST_STORE_URL`, `TARIFHUB_DB_URL`, `HF_HUB_OFFLINE=1` und ohne Schlüssel starten, die
Konsole mit `ANALYST_BASE_URL` dagegen, dann `ANALYST_E2E_URL=<Konsole> ANALYST_E2E_SHOTS=<Ordner> npx playwright test -c
playwright.analyst.config.ts e2e-live/evidence-answer.spec.ts`.

## Grenzen

- Der Titel von Abschnitt 2.5 lautet in der Brücke «Medium-Chain-AcylCoADehydrogenase». So druckt ihn das Original auf
  Seite 6, und so steht die Bezeichnung in beiden Arbeitsmappen; die Brücke gibt ihn wörtlich wieder.
- Bei einem neuen Index oder neuen Fragen muss `evidence_queries.py record` einmal offline mit e5 laufen; bis dahin steht die
  Suche auf «nicht ermittelt».
- Block 2 des Bogens, die Ordnung durch ein Modell und der Agent als wählbarer Suchweg sind nicht Teil dieser Änderung.
