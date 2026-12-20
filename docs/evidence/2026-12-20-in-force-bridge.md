# 2026-12-20: Inkrafttreten über die Abschnittsbrücke, Stand der Prüfung, Unterschied im Wortlaut

**Ergebnis.** Drei Befunde aus der Beurteilung der Live-Antworten vom 20. Dezember 2026 betrafen die Belegantwort. Für
alle drei sieht man in `/change-analyst` jetzt mehr:

1. **Inkrafttreten von 4700.00.** Unter «Inkrafttreten» steht für 4700.00, allein oder mit 1368.00, der Satz von Seite 5
   des Kommentars vom 1. Juli 2026: «Diese Änderungen, bei denen es sich um im Verhältnis zu transAL-2 vorgezogene
   Massnahmen handelt, treten per 1. Juli 2026 in Kraft.» Er hat seine Quelle und die neue Abschnittsbrücke (e), über die
   er zur Position gehört. Der Autor hat ihn im Bogen freigegeben (Z05).
2. **Hinweise.** Jeder Positions- und Paarblock endet mit dem «Stand der Prüfung», und jeder Rollenhinweis nennt den Fall:
   nichts gefunden, vollständig geprüft oder unvollständig geprüft (mit dem Grund). Ein vierter Fall kam dazu: «nicht
   geprüft», wenn es für eine Frage keinen Freigabebogen gibt.
3. **Textkarte.** Die Textkarte nennt die geänderten Wörter, berechnet: für 1012.00 und 1745.00 genau «01.02.2022» →
   «01.02.2026».

Kennzeichnung: Projektarbeit, gebaut auf der übernommenen Basis (Commit `530f850`). Alles auf dieser Seite lief **ohne
Modell**, ohne Anbieter-Schlüssel und ohne Einbettungsmodell. Die Probe lief **LIVE** gegen die echte API auf einer Kopie
des gespeicherten Vergleichs. Kosten: keine.

## Die Abschnittsbrücke (Teil A)

Ein Satz ohne Nummer und Bezeichnung in einem Abschnitt, der mehrere Änderungen zusammen behandelt, hatte bisher keine
Brücke zu seiner Position und war gesperrt. Das war Z05: Der Titel von Abschnitt 2.4 nennt keine Position, der Satz sagt
nur «Diese Änderungen», und seine Nachbarsätze nennen weder Nummer noch Bezeichnung. Seine Sperre war weder ein «nicht
zeigen» des Autors noch eine falsche Seite.

Die Regel der Brücke e (`approval_sheet.bridges`):

- Sie wird nur angeboten, wo die Brücken a bis d für die Position nichts zeigen. Keine Zeile, die eine Brücke hat, ändert
  sich.
- Sie wird nur angeboten, wenn der Titel des eigenen Abschnitts keine Positionsnummer nennt. Ein Abschnitt mit einer
  Nummer im Titel gehört dieser Position (Brücke b) und gibt keine Brücke e zu einer anderen. Ein Abschnitt, dessen Titel
  nicht sicher vom Text getrennt ist oder fehlt, gibt keine.
- Brückensatz ist jeder andere Satz desselben Abschnitts und Dokuments, ohne Problem, der die Position mit der Nummer
  oder mit der Bezeichnung der Arbeitsmappe trägt (wie bei c). Jeder ist eine eigene Option und steht ganz im Bogen, mit
  seiner Seite. Der Autor muss ihn mit «Brückensatz stimmt» bestätigen, wie bei d.
- Der Bogen und die Antwort sagen bei jeder Brücke e: «Das zeigt, dass der Gegenstand des Abschnitts diese Position
  einschliesst, nicht, dass der Satz allein von dieser Position spricht.»
- Die Antwort prüft beim Bau wieder (`evidence_answer._section_bridge_holds`): Spannen und Hashes des Brückensatzes und
  des Titels, dasselbe Dokument und derselbe Abschnitt wie der freigegebene Satz, der Titel als Titel seines Abschnitts
  (ab Zeichen 0, gleich dem Abschnittstitel der Passagen) und weiterhin ohne Positionsnummer, ein anderer Satz als der
  freigegebene, und die Nummer oder die Bezeichnung, neu aus der Zeile der Arbeitsmappe gelesen. Hält die Brücke nicht
  mehr, ist die Freigabe ungültig.

**Vor der Frage an den Autor.** Im Speicher aus der Store-Kopie gebaut: Von 36 Zeilen änderte sich genau eine, Z05, von
gesperrt zu offen, mit drei Brückensätzen auf S. 4 (die Sätze von Z01, Z02 und Z03). Die anderen 35 Zeilen sind
byte-gleich, Prüfsummen eingeschlossen. Z06, Z07, Z16, Z30 und Z31 bleiben gesperrt (der Titel von 2.5 nennt 1368.00),
Z04 und Z10 ebenso (Seitenprüfung). `approval_sheet.py rebuild` übertrug die Kreuze der 28 entschiedenen Blöcke
mechanisch auf die neue Fassung `block1-be20388a7a58`. Der Leser gab für diese Zeilen genau die Freigaben von `main`
(Rolle, Brücken, Segmente, Text-Hash), nur die Fassung ist neu.

**Entscheid des Autors.** Z05 ist freigegeben als «Inkrafttreten» für die Taxpunkte von 4700.00, mit Brücke
`e-4700.00-2`: Das ist der Satz von Z02 auf S. 4, der Beschluss des EDI. Abgelehnt wurde kein Block, und keine andere
Zeile weicht von `main` ab. Seine Begründung steht wörtlich in
[approval-sheet-pruefnotizen.md](2026-12-20-evidence-answer/approval-sheet-pruefnotizen.md). Zählung: 19 freigegeben,
10 «nicht zeigen», 7 gesperrt.

### Entwicklungspositionen der Tabelle auf S. 5

Die Tabelle auf S. 5 nennt zehn Positionen, deren Taxpunkte Abschnitt 2.4 senkt. Sie gehören nicht zu Block 1. Für
alle zehn hat der Speicher einen Brief. Die Wächter des Repositorys lassen beide Ausgaben von 2026 und ihre Dokumente zu,
und kein Abschnitt oder keine Seite einer Test- oder Dev-Familie der Aufteilung liegt in einer Ausgabe von 2026. Die
Rechnung lief nur im Speicher und schrieb keinen Bogen (`proof/dev-positions.json`).

| Position | Bezeichnung (Arbeitsmappe) | Kandidaten | Brücke a bis d | nur Brücke e |
| --- | --- | ---: | --- | ---: |
| 1006.00 | Vitamin D | 4 | nur in einer unsicher geschnittenen Tabellenzeile | 0 |
| 1727.10 | Holotranscobalamin (Holo TC) | 4 | nur in einer unsicher geschnittenen Tabellenzeile | 0 |
| 1749.00 | Vitamin B12 bzw. Cobalamin | 4 | nur in einer unsicher geschnittenen Tabellenzeile | 0 |
| 1245.00 | C-reaktives Protein (CRP) | 4 | nur in einer unsicher geschnittenen Tabellenzeile | 0 |
| 1314.00 | Ferritin | 4 | nur in einer unsicher geschnittenen Tabellenzeile | 0 |
| 1374.00 | Hämatogramm V (…) | 3 | nur in einer unsicher geschnittenen Tabellenzeile | 0 |
| 1446.10 | Spezifisches IgE oder IgG (…) | 1 | keine | 0 |
| 1718.10 | Thyreotropin (TSH) | 1 | keine | 0 |
| 3333.00 | Urin, nativ oder konserviert inkl. Keimzählung | 1 | keine | 0 |
| 3396.00 | Chlamydia trachomatis, 1 Keim oder 1. Keim | 1 | keine | 0 |

Die Brücke e bietet bei keiner der zehn Positionen einen Satz an. Jeder Satz von 2.4, der ihre Nummer oder Bezeichnung
trägt, ist eine Tabellenzeile, deren Ende nicht sicher ist («bzw.», «inkl.», «1.», kein Satzzeichen). Ein solcher Satz ist
kein Brückensatz. Deshalb gab es auch keinen irreführenden Satz zu prüfen, etwa einen Satz nur zur Auftragstaxe, der
unter 1245.00 stünde. Die Regel wurde weder enger noch weiter gemacht.

## Stand der Prüfung (Teil B)

Code berechnet ihn aus den Zeilen, die die Freigabedatei für das Ziel hält. Die Datei nennt jetzt auch die Ziele, die
ihr Bogen durchsucht hat (`targets`). Die Fälle:

| Fall | Text (feste Liste, gleich in API und Konsole) |
| --- | --- |
| `not_checked` | Nicht geprüft: für diese Frage gibt es keinen Freigabebogen |
| `nothing_found` | Nichts gefunden: der Freigabebogen fand keinen Satz des Kommentars zu dieser Frage |
| `complete` | Vollständig geprüft: jeder gefundene Satz wurde gelesen und entschieden |
| `incomplete` | Unvollständig geprüft: nicht jeder gefundene Satz konnte vorgelegt oder entschieden werden |

Die Zählung ist strukturiert und geht auf: gefunden = gezeigt + gelesen und nicht gezeigt + Freigabe passt nicht mehr +
noch nicht entschieden + nicht vorlegbar. «Nicht vorlegbar» hat drei Klassen, je Zeile eine, in dieser Reihenfolge:
Seitenprüfung fehlgeschlagen, Satzgrenze oder Stelle nicht sicher, keine sichtbare Verbindung zur Position. Text, Seite
oder Zeilen-ID eines nicht freigegebenen Satzes stehen nirgends in der Antwort. Der vierte Fall ist nötig, weil die API
eine Belegantwort zu jeder Position des Vergleichs baut, der Bogen aber nur vier Positionen und zwei Paare durchsucht.
Für eine andere Position wäre «nichts gefunden» falsch. Das gilt auch, wenn die Freigabedatei fehlt oder nicht lesbar
ist. Eine ältere Freigabedatei ohne `targets` gilt für jedes Ziel als durchsucht, zu dem sie Zeilen hält. Ein
zurückgehaltener Block (Position veraltet oder fehlend, und das Paar dazu) hat keinen Stand der Prüfung: Zahlen neben
einem Block, der nichts zeigt, nennten Sätze gezeigt oder ungültig, die niemand sieht.

Auf den aufgezeichneten Eingaben, von Hand aus den Entscheiden gezählt und vom Code gleich berechnet:

| Ziel | Fall | gefunden | gezeigt | gelesen, nicht gezeigt | keine Verbindung | Seitenprüfung |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 4700.00, Freigaben von `main` | unvollständig | 16 | 3 | 7 | 4 | 2 |
| 4700.00, mit Z05 | unvollständig | 16 | 4 | 7 | 3 | 2 |
| 1368.00 | vollständig | 9 | 7 | 2 | 0 | 0 |
| 1012.00 | vollständig | 2 | 2 | 0 | 0 | 0 |
| 1745.00 | vollständig | 2 | 2 | 0 | 0 | 0 |
| Paar 1368.00 + 4700.00 | unvollständig | 6 | 3 | 1 | 2 | 0 |
| Paar 1012.00 + 1745.00 | vollständig | 1 | 1 | 0 | 0 | 0 |

Mit den Freigaben von `main` las sich der Hinweis zum Inkrafttreten von 4700.00 als «unvollständig geprüft». Jetzt steht
dort Z05. Der Hinweis zur Vorgeschichte von 1012.00 liest sich als «vollständig geprüft». Ein durchsuchtes Ziel ohne
Zeile liest sich als «nichts gefunden», ein nicht durchsuchtes als «nicht geprüft» (synthetische Tests).

Damit ist ein Satz des Modulvertrags von `evidence_answer` bewusst umgekehrt («Which sentences exist, are open or are
blocked is never shown»), aber nur auf der Ebene von Zahlen und Grundklassen. Das Schema bleibt `evidence-answer/1`: Ein
älterer strikter Leser lehnt die neuen Felder ab, er liest sie nicht falsch.

## Unterschied im Wortlaut (Teil C)

Code vergleicht die beiden hash-geprüften Zellen Wort für Wort. Zeilenumbruch und Abstand zählen nicht als Unterschied.
Ein Lauf steht so da, wie seine eigene Zelle ihn schreibt. Die Grenze: höchstens 3 Läufe, jeder höchstens 6 Wörter auf
jeder Seite. Darüber hinaus steht der feste Satz «Der Wortlaut unterscheidet sich an mehreren Stellen: beide Fassungen
stehen oben ganz». Beide Fassungen bleiben vollständig gedruckt, und der Unterschied trägt «berechnet» wie die Differenz
der Wertkarte. Auf den aufgezeichneten Zeilen ergeben J8 (1012.00) und J526 (1745.00) je genau «01.02.2022» →
«01.02.2026», obwohl J526 vom 1. Juli 2026 einen Zeilenumbruch mehr hat. Die Karten des Bogens lassen den berechneten
Unterschied weg, damit der ausgefüllte Bogen seine Fassung behält.

## Die drei Ansichten

Die echte Konsole lief gegen die echte API auf der Store-Kopie, ohne Schlüssel (`e2e-live/evidence-answer.spec.ts`): alle
sechs Fragen bestanden. Für jede Quelle wartete der Test, bis die Seite gezeichnet (das Bild geladen) und die Stelle
markiert war; ein Warten, das abläuft, lässt den Lauf scheitern. Die Markierung wird für das Bild ins Blickfeld gerollt.

- Paar 4700.00 + 1368.00: [pair-a.png](2026-12-20-in-force-bridge/views/pair-a.png)
- 4700.00: [4700.00.png](2026-12-20-in-force-bridge/views/4700.00.png)
- Paar 1012.00 + 1745.00: [pair-b.png](2026-12-20-in-force-bridge/views/pair-b.png)
- Z05 geöffnet:
  - [Satz S. 5](2026-12-20-in-force-bridge/views/z05-sentence-p5.png)
  - [Brückensatz S. 4](2026-12-20-in-force-bridge/views/z05-bridge-sentence-p4.png)
  - [Titel von 2.4](2026-12-20-in-force-bridge/views/z05-section-title-p4.png)
  - [Zellen B1007 und D1007](2026-12-20-in-force-bridge/views/z05-workbook-b1007-d1007.png)

## Prüfungen

| Prüfung | Ergebnis |
| --- | --- |
| Speicher | Die Kopie von `agent-live-runs-2026-12-20/inst/store.db` ergibt mit dem Code von `6dab625b` (dem Commit, der den Zustand schrieb) einen byte-gleichen `sheet-state.json` (SHA-256 `1897d178…`). Mit dem neuen Code ergibt ein Neuaufbau genau den eingecheckten Zustand dieses Branches. |
| Exporte | Die vier Digests von `decision_export.py export` sind gleich der Seite «new» von `2026-12-18-demo-core/decisions/digests.json`. Der Vergleichsweg ist unberührt. |
| Sechs Inhalts-Hashes | Alle sechs ändern sich. Jede Änderung ist erklärt: Nimmt man aus den neuen Antworten die Antwort-ID, die Fassung in den TEST-Freigaben, die TEST-Karte Z05 (an Stelle des Hinweises `no_in_force`), `check` und den Fall der Hinweise sowie `difference` heraus, sind alle sechs byte-gleich mit `main`. |
| Weg Claude oder lokal | Je eine Antwort pro Einstellung von `TARIFHUB_ANALYST_PROVIDER` über die echte Route: für Paar A, 4700.00 und Paar B jeweils gleich. Der Weg ruft kein Modell auf. |
| Python gesamt | `tools/commentary_rag` in einem sauberen Klon ohne Originale, `HF_HOME` leer: 4759 bestanden auf `05aad5cc`, 4761 bestanden auf dem Endstand nach der Korrektur, je 0 übersprungen und 0 fehlgeschlagen; ruff ohne Befund |
| Konsole gesamt | lint 0, build 0, Vitest 323 bestanden, Playwright 142 bestanden und 1 übersprungen (die Bildschirmaufnahme für arc42, wie auf `main`); keine Pixelreferenz erneuert |
| Dokumentation | mkdocs `--strict` 0, `cas_check.py --ci` 0, gitleaks auf den berührten Dateien ohne Befund, Freeze-Linie unberührt |
| Seitenprüfung Z04 und Z10 | Nur berichtet, nichts geändert: Auf S. 5 liest pdftotext ein Fussnotenzeichen «3» zwischen «2019» und «bis» (Z04), auf S. 6 ein «4» zwischen «2025» und «).» (Z10). Die gespeicherten Passagen haben beide nicht. |

## Prüfung durch Codex

- **Prüfung** (gpt-6.3-astra, Aufwand ultra, read-only, codex-cli 0.179.0, Sitzung
  `01a29528-9a21-7281-86de-c899a06cac97`, 20. Dezember 2026, 20:33 UTC): die Änderung `dddb2334..05aad5cc` gegen die
  Abnahmekriterien, in einem Wegwerf-Repository ohne Remote, ohne Agenten-Gedächtnisse, ohne `.env*` und ohne das
  Manifest von 2027. Keine nicht eingecheckte Änderung. Ergebnis: kein P1, ein P2, zwei P3
  ([Bericht](2026-12-20-in-force-bridge/proof/codex-review.md), [Auftrag](2026-12-20-in-force-bridge/proof/codex-brief.md)).
  Zu den vier Fragen (nicht belegte Verbindung, Brücke e in den Abschnitt einer anderen Position, Zahlen gegen die
  Freigabedatei, Wörter aus keiner Zelle) fand Codex auf den festen Daten nichts ausser diesen drei Befunden.
  - B-01 (P2): Eine Freigabedatei ohne `targets`, wie die von `main`, liess jedes Ziel als «nicht geprüft» lesen.
  - B-02 (P3): Zurückgehaltene Blöcke haben keinen Stand der Prüfung.
  - C-01 (P3): Die Konsole prüfte einen Lauf als Teilzeichenkette statt als ganze Wörter.
- **Eine Korrekturrunde** in `d395d42a`, jede zuerst mit einem roten Test:
  - B-01: Ein Ziel mit Zeilen in der Datei gilt als durchsucht.
  - B-02: Zurückgehaltene Blöcke sind ausdrücklich ausgenommen und getestet.
  - C-01: Die Konsole liest die Wörter der Zelle wie der Server.
- **Nachprüfung nur der Korrektur** (gleiches Modell und Aufwand, Sitzung `01a29535-63e3-7622-9d94-7d861cd74688`,
  20:47 UTC): Alle drei Korrekturen halten, kein neuer Befund
  ([Bericht](2026-12-20-in-force-bridge/proof/codex-recheck.md)). Weitere Runden sieht AGENTS.md nicht vor.

## Wiederholen

```bash
python tools/commentary_rag/approval_sheet.py rebuild
python tools/commentary_rag/approval_sheet.py read
python tools/commentary_rag/evidence_fixtures.py block1
python tools/commentary_rag/evidence_fixtures.py console
python -m pytest tools/commentary_rag -q
```

Die ersten vier Befehle brauchen `TARIFHUB_ANALYST_STORE_URL` und `TARIFHUB_DB_URL` auf die Store-Kopie und die
Originale vom 1. Januar und 1. Juli 2026 unter `data/raw/bag/al/`. `rebuild` überschreibt den Bogen mit den übertragenen
Kreuzen. Die Probe läuft wie in [2026-12-20-evidence-answer.md](2026-12-20-evidence-answer.md) unter «Wiederholen».

## Grenzen

- Die Brücke e zeigt nur, dass der Abschnitt die Position mitbehandelt. Ob ein Satz zur Rolle passt, entscheidet allein
  der Autor.
- In der Konsole tragen der Brückensatz und der Titel beide die Quelle «Kommentar des BAG (PDF), 1. Juli 2026, S. 4». Sie
  unterscheiden sich erst in der markierten Stelle.
- Die Fälle der Hinweise des Vergleichswegs («Keine Aussage wurde übernommen.», der Hinweis der zweiten Prüfung) sind
  unverändert.
