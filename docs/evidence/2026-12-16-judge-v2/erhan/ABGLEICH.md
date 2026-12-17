# Abgleich: Erhans Blindurteile gegen die Blätter von Prüfer v2

Stand 16.12.2026, rund 20:15 MEZ. Geprüft gegen `main` eba9c3c (PR #193), nur lesend. Am Repo wurde nichts geändert.

## Ergebnis

Beide Blätter, die Erhan beurteilt hat, sind Zeile für Zeile dieselben wie im Repo. Es gibt keine Abweichung und keine Zeile ohne Urteil. Erhan muss nichts nachbeurteilen.

| Menge | Blatt im Repo | Zeilen | Wortlaut gleich | Zitate gleich | Reihenfolge gleich | Urteile |
| --- | --- | --- | --- | --- | --- | --- |
| S3, neue Fragen | `docs/evidence/2026-12-16-judge-v2/blind-sheet-new-questions.md` | 60 | 60 von 60 | 60 von 60 | ja | 32 belegt, 20 teilweise, 8 unbelegt (Fassung V1) |
| S2, Fakten und Wächter | `docs/evidence/2026-12-16-judge-v2/bundle/sheets/facts-guard-mixed.md` | 45 | 45 von 45 | 45 von 45 | ja | 40 belegt, 3 teilweise, 2 unbelegt (endgültiges Blatt) |

## Was geprüft wurde

1. Jede Zeile der beiden Repo-Blätter stimmt mit dem jeweiligen Schlüssel überein (`new-questions-key.json`, `bundle/sheets/facts-guard-mixed-key.json`): Wortlaut und Passagen-IDs, 60 von 60 und 45 von 45.
2. Erhans Fassung V1 ist das Repo-Blatt der neuen Fragen mit ausgefüllten Spalten «Urteil» und «Woran es liegt». Kopf und alle übrigen Zeilen sind zeichengleich.
3. Erhans endgültiges Blatt der 45 hat dieselben 45 Aussagen, Zitate und Nummern wie das Repo-Blatt. Das Repo-Blatt ist bytegleich mit dem Blatt, das er am Morgen bekam (sha256 e8b58de2…), der Schlüssel ebenfalls (171c6b75…).
4. Jede Zeile lässt sich über den Schlüssel mindestens einer Stelle in den gespeicherten Läufen zuordnen (so wie `judge_v0.members()` es tut). Keine Zeile bleibt ohne Stelle.
5. Die zwei Einlesefunktionen des Repos (`read_sheet`, `import_labels` aus `tools/commentary_rag/judge_eval.py`, Stand eba9c3c) nehmen beide ausgefüllten Blätter ohne Fehler an und zählen 32/20/8 und 40/3/2. Danach gilt keine der beiden Mengen mehr als versiegelt. Die Funktionen liefen ausserhalb des Repos, weil dem Modul hier Abhängigkeiten fehlen. Den Befehl selbst muss die Sitzung im Repo ausführen.
6. Die S2-Urteile sind dieselben wie in der früheren Übertragung `answer-source/2026-12-16-blindblatt-fakten-und-waechter-urteile-erhan-final.json`.

Nicht geöffnet: die Antworten der neuen Prüfer zu S2 und S3 (`raw/s2.jsonl`, `raw/s3.jsonl`, `raw/v0-s2.jsonl`, `raw/v0-s3.jsonl`). Aus den Laufdateien wurden nur Wortlaut, Zitate, Route und bei S2 die Freigabe gelesen. Kein Urteil steht in einer Prüfer-Anweisung.

## Dateien in diesem Ordner

| Datei | Inhalt |
| --- | --- |
| `blind-sheet-new-questions-erhan-v1.md` | S3, ausgefülltes Blatt. Bytegleich mit Erhans Upload V1. |
| `facts-guard-mixed-erhan-final.md` | S2, Repo-Blatt mit Kopf, Urteile und Begründungen aus Erhans endgültigem Blatt. |
| `labels-s3.json`, `labels-s2.json` | Urteile im Format des Repos (`r001` bis `r060` bzw. `r045`, Werte `supported`, `partly`, `false`). |
| `zuordnung-je-route.json` | Zeilen je Urteil und Route, Zeilen in beiden Routen, Zeilen ohne Passage. |
| `erhan-originale/` | Erhans vier Fassungen V1 bis V4 der neuen Fragen, unverändert. |
| `pruefung/` | Die Skripte des Abgleichs. |

Im Repo schreibt ein Befehl je Menge die Urteilsdatei (`labels-s3.json`, `labels-s2.json` in `docs/evidence/2026-12-16-judge-v2/`):

```bash
$RUN tools/commentary_rag/judge_eval.py labels s3 --sheet <Pfad>/blind-sheet-new-questions-erhan-v1.md
$RUN tools/commentary_rag/judge_eval.py labels s2 --sheet <Pfad>/facts-guard-mixed-erhan-final.md
```

Das ist eine Änderung am Repo und öffnet die Versiegelung. Es gehört in die Sitzung «Auswertung und Einschalten», nicht in diesen Abgleich.

## Fünf Punkte für die Auswertung

**1. Zeilen ohne zitierte Passage.** S3 Zeilen 49 und 60 sowie S2 Zeilen 21 und 42 nennen keine Passage. Erhans «unbelegt» heisst dort «es ist keine Passage zitiert», nicht «die Aussage ist falsch». Er hat alle vier an den BAG-Originalen bestätigt (S3 in V2 und V3, S2 am Änderungsdokument S. 4 und S. 25). Das Repo-Format kennt nur drei Werte und verlangt für jede Zeile einen, deshalb steht `false`. Die neuen Prüfer werden zu diesen vier Zeilen nicht gefragt (58 und 43 beurteilte Zeilen). In der Tabelle «pro Antwort» von S3 würden die Zeilen 49 und 60 als «unbelegt gezeigt» zählen, falls die heutige Prüfung sie freigibt. Dann daneben schreiben, dass es Aussagen ohne Zitat sind und nicht falsche Aussagen.

**2. Welche Fassung zählt.** Für S3 ist nur V1 eingetragen (Massstab: die zitierten Passagen allein). V2, V3 und V4 liegen unverändert bei, sie sind Fehleranalyse und Referenztexte und keine Messung. V1 und V2 unterscheiden sich nur in den Zeilen 49 und 60. V1 und V3 unterscheiden sich in zwölf Zeilen: 9, 16, 22, 46, 48 (teilweise wird belegt), 32, 45, 49, 51, 60 (unbelegt wird belegt), 39, 42 (unbelegt wird teilweise). Der Anhang von V4 hat denselben Wortlaut wie der Schlüssel und dieselben Urteile wie V3, 60 von 60.

**3. S2 Zeile 1.** Eingetragen ist «teilweise», Erhans Entscheid vom 16.12. 17:28 MEZ. In seiner Zweitbewertung stand «belegt». Alle anderen 44 Zeilen sind in Erst- und Zweiturteil gleich.

**4. Zählung je Route.**

| Menge | Route | Zeilen | belegt | teilweise | unbelegt |
| --- | --- | --- | --- | --- | --- |
| S2 | Claude | 35 | 31 | 3 | 1 |
| S2 | lokal | 12 | 11 | 0 | 1 |
| S3 | Claude | 36 | 27 | 5 | 4 |
| S3 | lokal | 26 | 5 | 15 | 6 |

Zwei Zeilen stehen je Blatt in beiden Routen (S2: 7 und 43, S3: 32 und 51), deshalb ergeben die Routen zusammen mehr als 45 und 60.

**5. Regeln 4 und 5.** Regel 5 wird erst ab 20 «belegt» je Route gelesen, und der Code liest sie je Blatt. Für Claude ist sie auf beiden Blättern lesbar (31 und 27). Für die lokale Route ist sie auf keinem Blatt lesbar (11 und 5, zusammen 16). Regel 4 gilt nur für S2: Claude hat 3 «teilweise», lokal 0. Für die lokale Route sagt Regel 4 damit nichts aus (sie gilt ohne eine einzige Zeile als erfüllt), und Regel 5 ist nicht lesbar. Ob es dafür ein Zusatzblatt braucht, entscheidet Erhan.

## Prüfsummen (sha256)

```
9a36f820914fb925dd186fccf1b4bfb142115de2a84bffaa49c5dd79615b0e54  blind-sheet-new-questions-erhan-v1.md
ee7abce3e3c5041d9f5d277b73416e561d975ccd7b6339a0f8d2b680b47fae0e  facts-guard-mixed-erhan-final.md
a67e68059ff9c0ee30da3806ca4870bf0bae8e564c11852393461d6ddff115f2  labels-s2.json
db8db461ee8df4a0f6c3c82cfb8917b333541b857b2eb447cddda60d6f33f6b0  labels-s3.json
8b35711ecf04070cd6820c9dd385ad24965d0c722cffa1b8c25bb4d07beed678  zuordnung-je-route.json
ef738e59bec6a3b47e093bf862e96d12e9a3fe172dace58f5599d58bc58a59ef  Repo: blind-sheet-new-questions.md
dc6d72e37f2365dce286a3e30e60be3ded33d164ae0b5e2941af26a570ccd0f8  Repo: new-questions-key.json
e8b58de2573cf4a39e4c51d1eca976a063b57694a8b224830c4009b61755e5d8  Repo: bundle/sheets/facts-guard-mixed.md
171c6b758a838af0c225b366a1d2057a138865f4dfdf1144d8418f34c437e500  Repo: bundle/sheets/facts-guard-mixed-key.json
```
