# 23. Dezember 2026 · Das Ergebnis zuerst, die Vorgeschichte eingeklappt

Am 23. Dezember 2026 fand Erhan die Antworten zu 1368.00 und zum Paar 4700.00 und 1368.00 vollständig, aber nicht brauchbar: Wer kein
Vorwissen hat, findet das Ergebnis nicht auf Anhieb ([Eintrag 27](human-ratings.md#nach-dem-zweiten-entscheid-zu-z48-und-z53)). Diese
Seite hält fest, was aus seinen sechs Punkten wurde.

- Jede Antwort beginnt mit «Auf einen Blick»: den amtlichen Werten und kurzen Aussagen dazu, jede mit ihrem Beleg.
- Beim Paar stehen beide Werte nebeneinander, und der Zusammenhang der Positionen folgt direkt darunter.
- Die Vorgeschichte und die technischen Angaben sind eingeklappt. Kein Satz und keine Quelle ist weggefallen.

Code setzt die Aussagen nach festen Regeln zusammen, ohne Modell. Umgesetzt in PR #261.

**Danach fand Erhan beide Antworten vollständig und brauchbar** ([sein Urteil](#erhans-neues-urteil)). Zwei neue Hinweise von ihm sind
festgehalten und hier nicht umgesetzt ([offene Punkte](#offene-punkte)).

## Befund und Änderung

| Was Erhan nannte | Antwort | Änderung |
| --- | --- | --- |
| Unter «Grund der Änderung» liest man zuerst von Kürzungen, obwohl der Tarif steigt. | 1368.00 | Die Gründe beginnen mit dem Satz, der die Position und ihre beiden Werte nennt: Z22, dann Z23, dann Z53. |
| Direkt bei den Werten sollten der Ausgleich und die CHF 81 stehen. | 1368.00 | Beides steht als Aussage unter den Werten. |
| Die Vorgeschichte sollte eingeklappt sein. | 1368.00 | Sie ist in jeder Antwort eingeklappt. Titel, Zahl der Sätze und der Hinweis auf mögliche Vorbehalte des BAG bleiben sichtbar. |
| Beide Werte sollten gleich oben nebeneinander stehen. | Paar | Sie stehen in «Auf einen Blick» nebeneinander, auf schmalen Bildschirmen untereinander. |
| «Zusammenhang der beiden Positionen» kommt erst nach den langen Einzelteilen. | Paar | Der Teil zum Paar steht direkt unter «Auf einen Blick», vor den Teilen der einzelnen Positionen. |
| Die CHF 81 stehen unter «Vorgeschichte», das Ergebnis muss man sich zusammensuchen. | Paar | Das Ergebnis steht oben, mit den bisherigen und den neuen Werten. |

## Die Aussagen und ihre Belege

Die Nummern sind die Zeilen im [Freigabebogen](2026-12-20-evidence-answer/approval-sheet.md). Die Werte stammen aus den beiden Listen und der
amtlichen Änderung.

| Antwort | Aussage | Beleg |
| --- | --- | --- |
| 1368.00 | Ab dem 1. Juli 2026 steigt der Tarif um 5.0 Taxpunkte, von 59.4 auf 64.4. `berechnet` | Werte, Datum aus Z25 |
| 1368.00 | Die Erhöhung gleicht die tiefere Auftragstaxe aus (Position 4700.00, von 21.6 auf 16.6 Taxpunkte). | Z22, Werte von 4700.00 |
| 1368.00 | Verrechnet das Labor pro Auftrag beide Positionen je einmal, bleibt die Vergütung bei CHF 81 pro Analyse: vorher 59.4 + 21.6, neu 64.4 + 16.6 Taxpunkte. `berechnet` | Z20 und Z22 |
| 1368.00 | Der Tarif bleibt bis 30. Juni 2028 in Evaluation und muss im Rahmen der Tarifrevision transAL-2 neu berechnet werden. | Z24 |
| Paar 4700.00 und 1368.00 | Ab dem 1. Juli 2026 steigt der Tarif um 5.0 Taxpunkte, von 59.4 auf 64.4. `berechnet` | Werte, Datum aus Z25 |
| Paar 4700.00 und 1368.00 | Ab dem 1. Juli 2026 sinkt der Tarif um 5.0 Taxpunkte, von 21.6 auf 16.6. `berechnet` | Werte, Datum aus Z05 |
| Paar 4700.00 und 1368.00 | Die Erhöhung gleicht die tiefere Auftragstaxe aus. | Z34 |
| Paar 4700.00 und 1368.00 | derselbe Satz zur Vergütung von CHF 81 wie bei 1368.00 `berechnet` | Z33 und Z34 |
| Paar 4700.00 und 1368.00 | Neugeborenen-Screening (1368.00): derselbe Satz zur Evaluation wie bei 1368.00 | Z24 |
| 4700.00 | Ab dem 1. Juli 2026 sinkt der Tarif um 5.0 Taxpunkte, von 21.6 auf 16.6. `berechnet` | Werte, Datum aus Z05 |
| 1012.00 und 1745.00, einzeln und als Paar | Der Tarif bleibt bei 15.4 Taxpunkten. Bei 1745.00: bei 6.5 Taxpunkten. | Werte |
| 1012.00 und 1745.00, einzeln und als Paar | Ab dem 1. Juli 2026 ändert sich der Text in der Spalte «Bemerkungen»: «01.02.2022» wird durch «01.02.2026» ersetzt. `berechnet` | beide Arbeitsmappen, Datum aus Z27, bei 1745.00 aus Z29 |

**Die CHF 81 nach der Änderung sind berechnet.** Z20 und Z33 nennen CHF 81 für die Werte vor der Änderung und unter der Bedingung «pro Auftrag
je einmal». Dass die gesamte Vergütung gleich bleibt, sagen Z22 und Z34, ohne Betrag. Darum stützt sich die Aussage immer auf beide Sätze und
trägt die Bedingung und das Wort «berechnet».

**Bei 4700.00 allein steht nichts vom Ausgleich und nichts von CHF 81.** Der Ausgleich betrifft das Neugeborenen-Screening, nicht die
Auftragstaxe allgemein.

## Die Regeln

- **Sechs feste Satzformen, eine geschlossene Liste.** Tarif geändert, Tarif unverändert, Text geändert, Ausgleich, Vergütung, Evaluation.
  Server und Konsole kennen für jede Form dasselbe Muster und lehnen jeden anderen Text ab. Keine Aussage ist für eine einzelne Position
  geschrieben.
- **Ein Satz wird ganz gelesen.** Das Muster muss auf den ganzen Kommentarsatz passen. Ein «nicht», eine Bedingung oder eine Ausnahme ergibt
  keine Aussage.
- **Jede Aussage nennt, worauf sie sich stützt.** Fehlt einer dieser Sätze in der Antwort, verschwindet die Aussage. Ohne den Satz zum
  Inkrafttreten steht die Änderung ohne Datum.
- **Ausgleich und Vergütung** erscheinen nur, wo ein freigegebener Satz beide Schritte nennt und jede Zahl mit den amtlichen Werten
  übereinstimmt. Ist nur 1368.00 gefragt, liest der Server dazu die gespeicherten Werte von 4700.00. Sind sie veraltet oder fehlen sie,
  bleiben beide Aussagen weg.
- **Reihenfolge der Gründe.** Nach dem Satz mit den beiden Werten folgen die Sätze, die im Kommentar danach stehen, dann die davor. Sonst
  ändert sich keine Reihenfolge.
- **Die Konsole rechnet nicht.** Sie zeichnet, was der Server liefert. Amtliche Werte stehen im Stil der eingefrorenen Werte, Version und
  `record_hash` bleiben immer sichtbar.
- **Eingeklappt sind** die Vorgeschichte, bei jedem Kommentarsatz «Zuordnung und Suche» und in «Auf einen Blick» die Belege. Die Quelle
  jedes Kommentarsatzes bleibt sichtbar.

*Nachtrag vom 27. Dezember 2026:* Beim Paar 4700.00 und 1368.00 sind auch die übrigen Sätze zu jeder einzelnen Position eingeklappt, jede Überschrift für sich. Die
Quelle eines Satzes steht dort mit ihm hinter der Zeile ([27. Dezember](2026-12-27-plain-console.md)).

## Vorher und nachher je Antwort

Beide Stände liefen durch die echte API und die echte Konsole auf derselben Kopie des Stores. Die Höhe ist die der Antwort bei 1280 Pixel
Breite, mit geschlossenen Teilen.

| Antwort | Aussagen | Kommentarsätze | Davon eingeklappt | Höhe in Pixel |
| --- | ---: | ---: | ---: | ---: |
| 1368.00 | 0 → 4 | 16 → 16 | 11 | 5355 → 2135 |
| Paar 4700.00 und 1368.00 | 0 → 5 | 32 → 32 | 16 | 11'152 → 5062 |
| 4700.00 | 0 → 1 | 13 → 13 | 4 | 4759 → 2724 |
| Paar 1012.00 und 1745.00 | 0 → 4 | 5 → 5 | 0 | 3546 → 3320 |
| 1012.00 | 0 → 2 | 2 → 2 | 0 | 1553 → 1680 |
| 1745.00 | 0 → 2 | 2 → 2 | 0 | 1587 → 1714 |

Jeder bisherige Satz steht weiterhin da, mit derselben Rolle, demselben Text, derselben Brücke und denselben Quellen. Nur die drei Gründe von
1368.00 haben die Plätze getauscht. Z48, der Vorbehalt des BAG, steht in der eingeklappten Vorgeschichte von 1368.00.

In der echten Konsole bestanden alle sechs Fragen den Browsertest ohne Schlüssel und ohne erreichbares Modell. Jede Quelle öffnete sich an der
markierten Stelle, auch die in den eingeklappten Teilen. Bei 1280, 390 und 320 Pixel Breite lässt sich keine Antwort seitlich schieben.

![Antwort zu 1368.00: oben Name, Werte und vier kurze Aussagen, darunter die Gründe und die eingeklappte Vorgeschichte](2026-12-23-reader-first/1368.00.webp)

Die Aufnahme der anderen Antwort: [Paar 4700.00 und 1368.00](2026-12-23-reader-first/pair-a.webp).

## Erhans neues Urteil

Am 23. Dezember, nach der Prüfung und ihren Korrekturen, beurteilte Erhan beide Antworten in der laufenden Konsole. Sein
[Wortlaut](2026-12-23-reader-first/urteil-erhan.md) ist unverändert abgelegt.

| Antwort | 21. Dezember | 22. Dezember | 23. Dezember, 42 Zeilen | 23. Dezember, 53 Zeilen | 23. Dezember, Z48 und Z53 neu entschieden | 23. Dezember, Ergebnis zuerst |
| --- | --- | --- | --- | --- | --- | --- |
| 1368.00 | brauchbar, nicht vollständig | brauchbar, vollständig | nicht beurteilt | brauchbar, vollständig | nicht brauchbar, vollständig | brauchbar, vollständig |
| Paar 4700.00 und 1368.00 | brauchbar, nicht vollständig | brauchbar, nicht vollständig | brauchbar, nicht vollständig | brauchbar, vollständig | nicht brauchbar, vollständig | brauchbar, vollständig |

Bei 1368.00 versteht er schon oben, warum der Tarif steigt und unter welcher Bedingung die Vergütung bei CHF 81 bleibt. Beim Paar sieht er
sofort, dass sich die beiden Änderungen ausgleichen.

**Das ist ein späteres Urteil derselben Person, die die Änderung kannte, die Variante vorher in einer Vorschau gewählt und die Sätze selbst
freigegeben hat, und keine unabhängige Messung.** Es ersetzt kein früheres. Alle Urteile bleiben mit ihrem Datum stehen, auch «nicht brauchbar» vom selben Tag
([Bewertungen, Einträge 21 bis 23 und 26 bis 28](human-ratings.md#nach-dem-umbau-der-antwort)).

## Offene Punkte

Die Punkte stammen aus Erhans neuem Urteil. In PR #261 ist keiner umgesetzt.

*Nachtrag vom 24. Dezember 2026:* Der erste Punkt ist umgesetzt. Was der Teil «Beide Positionen» zitiert, steht darunter nicht noch einmal ganz, an
seiner Stelle steht eine Zeile, die dorthin verweist ([2026-12-24](2026-12-24-all-changed-positions.md)). Erhans Urteile auf dieser Seite galten der früheren
Anzeige und bleiben unverändert.

| Was Erhan nennt | Antwort | Heute |
| --- | --- | --- |
| Der BAG-Satz, der dreimal steht, soll nur beim Zusammenhang bleiben. | Paar | «Basierend auf dem per 1. Juli 2025 …» steht im Teil zum Paar (Z34), als Grund bei 1368.00 (Z22) und als Folge bei 4700.00 (Z14). |
| Die Versionscodes sollen unter «Belege» stehen. | Paar | Version und `record_hash` sind immer sichtbar. Das verlangt eine feste Regel der Konsole für amtliche Werte (`.claude/rules/demo-frontend.md`). |

## Grenzen

- **Eine Aussage erscheint nur, wenn der Kommentar seinen Satz so formuliert, wie die Form ihn erwartet.** Sonst steht der Satz wie bisher
  weiter unten, und oben steht weniger. Ein Kommentar einer anderen Fassung kann anders formuliert sein.
- **Ein Satz kann im Paar weiterhin mehrmals ganz stehen.** Wer ihn bei zwei Positionen und für das Paar freigibt, sieht ihn in jedem dieser
  Teile einmal.
- **Mit «Modell ordnet» kann ein Modell die Gründe anders reihen.** «Auf einen Blick» ändert sich dabei nicht.
- **Der Hinweis auf Vorbehalte ist allgemein.** Er steht über jeder eingeklappten Vorgeschichte und sagt, dass Vorbehalte dort stehen können,
  nicht, dass einer dort steht. Erhan hat das als dokumentierte
  Grenze eingeordnet.
- **Die Vergütung wiederholt 21.6 und 16.6 ohne eigene Kennungen**, wenn nur 1368.00 gefragt ist. Version und `record_hash` von 4700.00 stehen
  bei der Aussage zum Ausgleich direkt darüber. Erhan hat das als dokumentierte Grenze eingeordnet.
- **Der Mock-Modus der Konsole zeigt weder Ausgleich noch Vergütung noch Evaluation.** Seine Antworten tragen Test-Freigaben, denen die nötigen
  Sätze fehlen. Diese Formen prüfen die Unit-Tests und der Browsertest auf dem echten Stand.

## Frühere Messungen und gespeicherte Läufe

Die Nachzählungen des [Suchvergleichs vom 21. Dezember](2026-12-21-search-ways/README.md), der [Suchbibliothek](2026-12-23-search-library.md)
und des Bogens vom 20. Dezember geben dieselben Bytes aus wie vor der Änderung. Die Konsole zeichnet alle zwölf
[gespeicherten Läufe vom 20. Dezember](2026-12-20-agent-live/README.md) Byte für Byte wie vorher. Freigaben, Bogen und gespeicherte Antworten
sind unverändert.

**Ein Versehen:** Bei einer Zusatzprüfung mit «Agent» und «Modell ordnet» lief das lokale Modell sechsmal, obwohl für diese Arbeit kein
Modellaufruf vorgesehen war. Es kostete nichts, und kein Ergebnis dieser Seite stützt sich darauf.

## Unabhängige Prüfung

Codex prüfte vor Erhans Urteil den Diff `0c6f767c..8d4a0710`, mit `gpt-6.3-astra`, Aufwand `ultra`, codex-cli 0.180.0, nur lesend. Es meldete
vier Punkte. Danach folgten eine Korrektur (`2f6516ae`) und eine Nachprüfung nur dieser Korrektur, mit demselben Modell. Die Commits stehen in
PR #261.

| Befund | Was daraus wurde |
| --- | --- |
| Bei 1368.00 allein standen 21.6 und 16.6 ohne den Stil und die Kennungen eingefrorener Werte. | behoben, bis auf den letzten Punkt dieser Tabelle |
| Die API-Frage 1012.00 und 1368.00, die die Seite nicht anbietet, erhielt den Ausgleich mit 4700.00. | behoben und bestätigt |
| Eine Änderung mit Datum zeigte nur den Satz mit dem Datum als Beleg, nicht die Quellen der Änderung. | behoben und bestätigt |
| Der Hinweis auf Vorbehalte sagt nicht, ob wirklich einer in der Vorgeschichte steht. | nicht geändert, siehe Grenzen |
| Nachprüfung: Die Vergütung wiederholt 21.6 und 16.6 ohne eigene Kennungen. | nicht geändert, siehe Grenzen |

*Nachtrag vom 26. Dezember 2026, aus dem Pull Request:* Der erste Punkt galt als P1, die anderen als P2. `8d4a0710` ist der erste Commit mit dem neuen Aufbau, `2f6516ae` die Korrektur. Die zwei letzten Punkte ordnete Erhan am
23. Dezember als dokumentierte Grenze ein. Danach kam nur diese Dokumentation mit seinem Urteil. Auf `main` steht alles als ein Commit, `a33395a7`.

Diese Seite und Erhans neues Urteil waren nicht Teil der Prüfung.

## Wiederholen

Nötig sind die geprüften Originale vom 1. Januar und 1. Juli 2026 und eine Arbeitskopie des gespeicherten Vergleichs.

```bash
export TARIFHUB_ANALYST_STORE_URL="sqlite:///$PWD/.scratch/comparison.db"
export TARIFHUB_DB_URL="$TARIFHUB_ANALYST_STORE_URL"
scripts/analyst python tools/commentary_rag/evidence_fixtures.py console
unset TARIFHUB_ANALYST_STORE_URL TARIFHUB_DB_URL
scripts/analyst python -m pytest tools/commentary_rag/test_evidence_block1.py tools/commentary_rag/test_evidence_answer.py -q
python3 docs/evidence/2026-12-21-search-ways/scripts/recount.py
python3 -m unittest discover -s docs/evidence/2026-12-21-search-ways/scripts
python3 docs/evidence/human-ratings/recount.py
```

`evidence_fixtures.py console` vergibt bei jedem Lauf neue Antwort-Kennungen und Zeiten, sonst ändert sich nichts.

Die Konsole mit Unit-Tests und auf einem echten Stand, beides in `apps/tarifguard`. `ANALYST_E2E_URL` ist die lokale Adresse der Konsole:

```bash
npx vitest run tests/unit/evidence-answer.test.tsx tests/unit/stored-runs.test.tsx
npx playwright test -c playwright.analyst.config.ts e2e-live/evidence-answer.spec.ts
```

*Nachtrag vom 29. Dezember 2026:* Auch der zweite der offenen Punkte ist umgesetzt. Version und `record_hash` stehen in einer neuen Antwort unter
«Belege» des Werts, einen Klick entfernt. Der Wert selbst bleibt sichtbar, gespeicherte Antworten werden gezeichnet wie bisher
([2026-12-29](2026-12-29-known-faults-repaired.md)). Erhans Urteile auf dieser Seite galten der früheren Anzeige und bleiben unverändert.
