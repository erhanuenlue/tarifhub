# 23. Dezember 2026 · Zwei Sätze zu 1368.00, der Bindestrich und die Wiederholung

Am 23. Dezember 2026 fand Erhan die Antworten zu 1368.00 und zum Paar 4700.00 und 1368.00 vollständig und brauchbar. Trotzdem nannte er
fünf Punkte, die geholfen hätten oder störten ([sein Wortlaut](2026-12-23-section-2-5/urteil-erhan.md)). Diese Seite hält fest, was aus
vier davon wurde.

- 1368.00 zeigt jetzt auch den Vorbehalt des Bundesamts für Gesundheit (BAG) und den Entscheid des Eidgenössischen Departements des
  Innern (EDI). Erhan hat beide Sätze am selben Tag neu entschieden. 1368.00 zeigt damit 16 statt 14 Kommentarsätze, allein und im Paar.
- Ein Nachbarsatz steht so da, wie das Original ihn druckt: «Neugeborenen-Screening» statt «NeugeborenenScreening».
- Hat ein Block einen Nachbarsatz weiter oben schon ganz gezeigt, verweist die Konsole nur noch darauf. Im Paar steht «Basierend auf dem
  per 1. Juli 2025 …» jetzt dreimal statt fünfmal.

Der fünfte Punkt bleibt offen: Der Zusammenhang der Positionen kommt weiterhin am Schluss.

**Danach fand Erhan beide Antworten vollständig, aber nicht mehr brauchbar.** Inhaltlich fehlt ihm nichts. Wer kein Vorwissen hat, findet
das Ergebnis aber nicht auf Anhieb ([sein Urteil](#erhans-neues-urteil), [offene Punkte](#offene-punkte)). Umgesetzt in PR #259, ohne
Modellaufruf und ohne Schlüssel.

## Befund, Ursache, Änderung

| Befund vom 23. Dezember | Ursache | Änderung |
| --- | --- | --- |
| Der Vorbehalt «Nicht alle geforderten Tariferhöhungen sind nachvollziehbar und plausibel.» fehlt in beiden Antworten. | Z48 stand auf «nicht zeigen», auf Erhans eigenen Entscheid. | Erhan hat Z48 neu entschieden: Vorgeschichte. |
| Bei 1368.00 fehlt der Entscheid des EDI nach Anhörung der Kommission (EAMGK-AL). | Z53 stand auf «nicht zeigen», ebenfalls auf seinen Entscheid. | Erhan hat Z53 neu entschieden: Grund der Änderung. |
| «NeugeborenenScreening» statt «Neugeborenen-Screening» unter Z46 | Die Karte druckte ihren eigenen Satz wie das Original, den Nachbarsatz der Brücke aber so, wie er gespeichert ist. Beim Speichern ging der Bindestrich am Zeilenende verloren. | Titel und Nachbarsatz einer Brücke gehen durch dieselbe Funktion wie der Satz der Karte. |
| «Basierend auf dem per 1. Juli 2025 …» steht im Paar fünfmal. | Dreimal ist der Satz ein eigener Beleg: als Grund bei 1368.00 (Z22), als Folge bei 4700.00 (Z14) und im Zusammenhang (Z34). Zweimal war er der Nachbarsatz der Karte gleich darunter (Z23 und Z35). | Steht der Nachbarsatz im selben Block weiter oben schon als eigener Beleg, zeigt die Konsole einen Verweis. |
| Der Zusammenhang der Positionen kommt erst am Schluss. | feste Reihenfolge: zuerst jede Position, dann das Paar | keine |

## Die zwei Entscheide

Am 23. Dezember schrieb Erhan zuerst, seine Entscheide zu den sechs Sätzen auf «nicht zeigen» blieben, wie sie sind. Später am selben Tag
entschied er zwei davon neu. Es gilt der spätere Entscheid. Er traf ihn auf einer eigenen Seite, die jeden Satz im Original markiert und
jede Rolle mit ihrer Definition zeigte.

| Zeile | Satz beginnt | Bisher | Neu | Brücke | Prüfsumme |
| --- | --- | --- | --- | --- | --- |
| Z48 | «Nicht alle geforderten Tariferhöhungen sind …» | nicht zeigen | Vorgeschichte | b, Titel von 2.5 | `1ee1adb14439100a` |
| Z53 | «Nach Anhörung des Ausschusses Analysenliste …» | nicht zeigen | Grund der Änderung | b, Titel von 2.5 | `23c78b5ba17e900a` |

Beide Sätze stehen auf S. 6 in Abschnitt 2.5 und gehören zu 1368.00. Der Satz von Z53 steht bei 4700.00 als Z13. Dort bleibt er auf «nicht
zeigen». Seine Begründungen, die früheren und die neuen, stehen im Wortlaut in den
[Prüfnotizen](2026-12-20-evidence-answer/approval-sheet-pruefnotizen.md#z48-und-z53-23-dezember-2026-zweiter-entscheid).

**Die Kreuze sind Erhans Kreuze.** Ein Skript übertrug sie aus seiner Datei auf den Bogen. Es prüfte zuerst den Hash der Datei
(`34128d8b6d76…`) und je Zeile Position, Prüfsumme und Text-Hash. Es setzte genau die genannten Kreuze. Mit einer veränderten Prüfsumme,
einem veränderten Text-Hash und einem unbekannten Kästchen brach es ab und schrieb nichts.

| Stand des Bogens `block1-a1acbf5c462f`, 23. Dezember | Zeilen | Freigegeben | Nicht zeigen | Offen | Gesperrt |
| --- | ---: | ---: | ---: | ---: | ---: |
| 53 Zeilen | 53 | 35 | 13 | 0 | 5 |
| 53 Zeilen, Z48 und Z53 neu entschieden | 53 | 37 | 11 | 0 | 5 |

Die Fassung ist dieselbe. Keine Zeile, kein Text, keine Brücke und keine Rolle hat sich geändert, und kein Block wurde abgelehnt. Nach
Rollen sind es jetzt Vorgeschichte 16, Grund 9, Folge 5, Inkrafttreten 4 und Zusammenhang 3. Der Stand davor liegt Byte für Byte als
[approvals-2026-12-23-53-zeilen.json](2026-12-23-section-2-5/approvals-2026-12-23-53-zeilen.json) (`1350a77a…`). Weil beide Stände gleich
viele Zeilen und denselben Tag haben, unterscheidet die Nachzählung der [Bewertungen](human-ratings.md) sie an den zwei neu entschiedenen
Zeilen. Jede andere Abweichung von einem früheren Entscheid lehnt sie ab.

## Der Verweis

> Dieser Satz steht weiter oben als eigener Beleg: «Basierend auf dem per 1. Juli 2025 in …»

Der Verweis nennt die ersten acht Wörter. Er steht nur, wo im selben Block weiter oben eine Karte genau diesen Text zeigt. Beschriftung und
Quellen der Brücke bleiben, die Stelle lässt sich also weiterhin im Original öffnen. Steht der Satz nur weiter unten oder in einem
anderen Block, erscheint er ganz. Eine gespeicherte Antwort vom 20. Dezember sieht aus wie bisher. Die Antwort der API ändert sich nicht,
die Regel liegt nur in der Anzeige.

## Vorher und nachher je Antwort

Beide Stände liefen durch die echte API auf derselben Kopie des Stores.

| Antwort | Kommentarsätze | Quellen | Dazugekommen | Verweise statt Wiederholung | Stand des Freigabebogens |
| --- | ---: | ---: | --- | ---: | --- |
| 1368.00 | 14 → 16 | 27 → 31 | Z53, Z48 | 1 | 14 → 16 gezeigt, 6 → 4 nicht gezeigt |
| Paar 4700.00 und 1368.00 | 30 → 32 | 70 → 74 | dieselben zwei, nur im Teil 1368.00 | 6 | bei 1368.00 wie oben, sonst unverändert |
| 4700.00 | 13 → 13 | 37 → 37 | nichts | 4 | unverändert |
| Paar 1012.00 und 1745.00 | 5 → 5 | 17 → 17 | nichts | 0 | unverändert |
| 1012.00 | 2 → 2 | 8 → 8 | nichts | 0 | unverändert |
| 1745.00 | 2 → 2 | 8 → 8 | nichts | 0 | unverändert |

Alle bisherigen Karten blieben in allen sechs Antworten und in derselben Reihenfolge. Z53 steht als erster Grund, Z48 zwischen Z21 und Z49,
beides nach der Reihenfolge des Kommentars. Von allen Texten der Brücken änderte sich genau einer, der Nachbarsatz von Z46. In der echten
Konsole bestanden alle sechs Fragen den Browsertest ohne Schlüssel, und jede Quelle öffnete sich mit markierter Stelle, auch die von Z46.
Bei 320 und 390 Pixel Breite lässt sich keine Antwort seitlich schieben.

![Antwort zu 1368.00 mit dem Entscheid des EDI unter «Grund der Änderung» und dem Vorbehalt des BAG unter «Vorgeschichte»](2026-12-23-two-sentences/1368.00.webp)

Die Aufnahme der anderen Antwort: [Paar 4700.00 und 1368.00](2026-12-23-two-sentences/pair-a.webp).

## Erhans neues Urteil

Am 23. Dezember, nach dem zweiten Entscheid zu Z48 und Z53, beurteilte Erhan beide Antworten in der laufenden Konsole noch einmal. Sein
[Wortlaut](2026-12-23-two-sentences/urteil-erhan.md) ist unverändert abgelegt.

| Antwort | 21. Dezember | 22. Dezember | 23. Dezember, 42 Zeilen | 23. Dezember, 53 Zeilen | 23. Dezember, Z48 und Z53 neu entschieden |
| --- | --- | --- | --- | --- | --- |
| 1368.00 | brauchbar, nicht vollständig | brauchbar, vollständig | nicht beurteilt | brauchbar, vollständig | nicht brauchbar, vollständig |
| Paar 4700.00 und 1368.00 | brauchbar, nicht vollständig | brauchbar, nicht vollständig | brauchbar, nicht vollständig | brauchbar, vollständig | nicht brauchbar, vollständig |

Es ist das erste «nicht brauchbar» für eine dieser zwei Antworten. Die Punkte, die er nennt, betreffen Reihenfolge und Darstellung, nicht
fehlende Sätze.

**Den ersten Punkt hat diese Änderung mitverursacht.** Z53 steht unter «Grund der Änderung» zuoberst, weil der Satz im Kommentar vor den
beiden anderen steht. Er spricht nur von Senkungen. Vorher stand dort zuerst Z22, der Satz, der die Erhöhung von 1368.00 als Ausgleich
erklärt.

**Das ist ein späteres Urteil derselben Person, die die Änderung kannte und die Sätze selbst freigegeben hat, und keine
unabhängige Messung.** Es ersetzt kein früheres. Alle Urteile bleiben mit ihrem Datum stehen, auch «brauchbar» für beide Antworten vom
selben Tag ([Bewertungen, Einträge 21 bis 23, 26 und 27](human-ratings.md#nach-dem-zweiten-entscheid-zu-z48-und-z53)).

## Offene Punkte

Die Punkte stammen aus Erhans Urteil. In PR #259 ist keiner behoben.

*Nachtrag vom 23. Dezember 2026:* Was aus den sechs Punkten wurde, steht auf der Seite [Das Ergebnis zuerst](2026-12-23-reader-first.md).

| Was Erhan nennt | Antwort | Heute |
| --- | --- | --- |
| Unter «Grund der Änderung» liest man zuerst von Kürzungen, obwohl der Tarif steigt. Ohne Vorwissen ist das missverständlich. | 1368.00 | Zuoberst steht Z53, dann Z22 und Z23, in der Reihenfolge des Kommentars. |
| Direkt bei den Werten sollte stehen, dass die Erhöhung um 5 Taxpunkte die tiefere Auftragstaxe ausgleicht und die Vergütung bei CHF 81 pro Analyse bleibt. | 1368.00 | Die Karte der Werte zeigt nur die Zahlen und ihre Quellen. Den Ausgleich erklärt Z22, die CHF 81 nennt Z20 unter «Vorgeschichte». |
| Die Vorgeschichte sollte eingeklappt sein. | 1368.00 | Alle Karten sind offen, bei 1368.00 sind elf davon Vorgeschichte. |
| Beide Werte sollten gleich oben nebeneinander stehen. | Paar | Jeder Wert steht zuoberst im Block seiner Position, der zweite erst nach dem ganzen ersten Block. |
| «Zusammenhang der beiden Positionen» kommt erst nach den langen Einzelteilen. | Paar | Feste Reihenfolge: zuerst jede Position, dann das Paar. Erhan nannte das schon in seinem Urteil zuvor. |
| Die CHF 81 stehen unter «Vorgeschichte», das Ergebnis muss man sich zusammensuchen. | Paar | Z20 und Z33 nennen CHF 81 mit den bisherigen Werten, 59.4 und 21.6 TP. Dass die Vergütung gleich bleibt, steht in Z22 und Z34. |

## Grenzen

- **Ein Satz kann im Paar weiterhin mehrmals ganz stehen.** Wer einen Satz bei zwei Positionen und für das Paar freigibt, sieht ihn in
  jedem dieser Blöcke einmal. Bei «Basierend auf dem per 1. Juli 2025 …» sind das drei Stellen.
- **Der Block zum Paar kommt weiterhin am Schluss.** Die Reihenfolge der Blöcke ist unverändert.
- **Die Antwort zum Paar ist nicht kürzer geworden.** Die Aufnahme bei 1280 Pixel Breite ist 11'872 statt 11'516 Pixel hoch: Die zwei neuen
  Sätze brauchen mehr Platz, als die Verweise sparen.
- **Der Verweis vergleicht den Text, nicht die Stelle.** Stünde derselbe Wortlaut an zwei Stellen des Kommentars, zeigte er auf den
  gleichen Wortlaut weiter oben. In den sechs Antworten kommt das nicht vor.
- **Der Bogen ist nicht der ganze Kommentar.** Daran ändert diese Seite nichts, siehe die
  [Grenzen der Seite zu Abschnitt 2.5](2026-12-23-section-2-5.md#grenzen).

## Frühere Messungen und gespeicherte Läufe

Die Nachzählungen des [Suchvergleichs vom 21. Dezember](2026-12-21-search-ways/README.md), der [Suchbibliothek](2026-12-23-search-library.md)
und des Bogens vom 20. Dezember geben dieselben Bytes aus wie vor der Änderung. Alle zwölf
[gespeicherten Läufe vom 20. Dezember](2026-12-20-agent-live/README.md) lassen sich weiter öffnen. Bei P01 bis P04 steht wie bisher, dass
sich die Freigaben seither geändert haben, bei P05 bis P08 nicht.

## Unabhängige Prüfung

Codex prüfte vor Erhans Urteil den Diff `3a349737..2738ca15`, mit `gpt-6.3-astra`, Aufwand `ultra`, codex-cli 0.180.0, nur lesend. Die
Commits stehen in PR #259. Ergebnis: kein Befund. Alle sechs Kreuze entsprechen Erhans Datei. Kein Satz erscheint ohne Freigabe oder unter
einer anderen Rolle, Position oder Brücke. Der Verweis zeigt nur auf frühere Karten desselben Blocks. Gesucht, gehasht und freigegeben wird
weiterhin der gespeicherte Text. Kein früherer Entscheid und kein gespeicherter Lauf geht verloren.

Codex prüfte offline, mit einem Ersatz für die Bibliothek Pydantic, und liess nicht die ganze Testsuite laufen. Diese Seite und Erhans
neues Urteil waren nicht Teil der Prüfung.

*Nachtrag vom 26. Dezember 2026, aus dem Pull Request:* Der geprüfte Stand `2738ca15` ist der dritte von vier Commits, der mit Erhans zwei Entscheiden. Danach kam nur diese Dokumentation mit seinem Urteil. Auf `main`
stehen alle vier als ein Commit, `57e1e0a9`.

## Wiederholen

Nötig sind die geprüften Originale vom 1. Januar und 1. Juli 2026 und eine Arbeitskopie des gespeicherten Vergleichs.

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

`evidence_fixtures.py console` vergibt bei jedem Lauf neue Antwort-Kennungen und Zeiten, sonst ändert sich nichts.

Die Konsole mit Unit-Tests und auf einem echten Stand, beides in `apps/tarifguard`. `ANALYST_E2E_URL` ist die lokale Adresse der Konsole:

```bash
npx vitest run tests/unit/evidence-answer.test.tsx tests/unit/stored-runs.test.tsx
npx playwright test -c playwright.analyst.config.ts e2e-live/evidence-answer.spec.ts
```
