# Was geschieht in einem Lauf des Modells, und wie lange dauert er mit beiden Prüfungen?

**Die lokale Route hält ihre Zeitgrenzen auch mit der zweiten Prüfung ein, mit geladenem und mit nicht geladenem Modell.** Das zeigen zwei
Läufe zur selben Frage. Dazu kommen zwei Läufe mit Claude. Zu jedem Aufruf des antwortenden Modells und der zweiten Prüfung stehen unten Tokens, Dauer und
Kosten. Von der ersten Prüfung hält das Produkt nur die Summe je Modell fest, ohne Tokens.

<!-- recount: result -->

- **Mit nicht geladenem Modell: 83.1 s.** Erlaubt waren 600 s, die Grenze ist eingehalten.
- **Direkt danach: 51.1 s.** Erlaubt waren 300 s, die Grenze ist eingehalten.
- **Die zweite Prüfung antwortete zu 6 von 6 Aussagen**, zu denen sie gefragt wurde (3 und 3).
- **Alle vier Läufe zusammen kosteten USD 1.0041**, gerechnet aus den Tokens zu den im Code hinterlegten Preisen.

<!-- /recount -->

Die vier Läufe zeigen, dass der Weg technisch hält. Sie sagen nichts über die Qualität einer Antwort, vergleichen die zwei Routen nicht und
ändern nichts an der Wahl des lokalen Modells.

## Worum es geht

Der Change Analyst erklärt, was sich an der Analysenliste des Bundesamts für Gesundheit (BAG) geändert hat. Die Antwort der Produktseite baut Code ohne
Sprachmodell. An zwei Stellen kann man trotzdem ein Modell dazunehmen:

- **«Agent» auf der Produktseite:** Das Modell entscheidet, ob im Kommentar des BAG noch einmal gesucht wird. Es schreibt keinen Satz der Seite.
- **Die Vergleichsseite** (`/change-analyst/vergleichsarm`): Hier schreibt das Modell die Antwort. Danach prüfen andere Modelle jede Aussage. Die
  erste Prüfung heisst Quellenprüfung. Was sie freigibt, liest die zweite Prüfung, V1b (`gpt-6.3-astra`), noch einmal. Sie kann nur zurückhalten.

Zwei Dinge waren nicht belegt. Erstens lag keine Spur im Repository, die Tokens, Kosten und Dauer eines Modellaufrufs nebeneinander zeigt. Zweitens fehlte die Zeit der
lokalen Route mit beiden Prüfungen und mit entladenem Modell.

<!-- recount: earlier -->

Die [Messung vom 24. Dezember](../2026-12-24-local-model-switch.md) stoppte 40 lokale Läufe ohne V1b, und bei keinem war das Modell vorher entladen. Ihre Grenzen standen vorher fest: höchstens 300 Sekunden mit geladenem und 600 Sekunden mit nicht geladenem Modell.

<!-- /recount -->

## Was gemessen wurde

Alle vier Läufe stellen dieselbe Frage: Was hat sich bei 4700.00 und 1368.00 von Januar zu Juli 2026 geändert? Sie liefen am 26. Dezember 2026 nacheinander
über die Konsole im Browser, auf dem Stand `81d08a4b` mit den Vorgaben des Produkts. Beide Prüfungen waren eingeschaltet, wie es die Vorgabe ist. Neben den
lokalen Läufen wurde nichts anderes gestartet.

<!-- recount: overview -->

| Lauf | Route und Weg | Modell | Dauer | Tokens ein / aus | Kosten des Modells, USD | Kosten der Prüfmodelle, USD |
|---|---|---|---:|---:|---:|---:|
| 1 | Claude, Suchweg «Agent» auf der Produktseite | `claude-opus-5-5` | 39.6 s | 16938 / 277 | 0.0733 | keine Prüfung |
| 2 | Claude, Vergleichsseite | `claude-opus-5-5` | 63.3 s | 17186 / 4841 | 0.1656 | 0.4594 |
| 3 | lokales Modell, Vergleichsseite, Modell nicht geladen | `qwen3.5:9b-q4_K_M` | 83.1 s | 4421 / 565 | 0.0000 | 0.1518 |
| 4 | lokales Modell, Vergleichsseite, direkt danach | `qwen3.5:9b-q4_K_M` | 51.1 s | 4421 / 565 | 0.0000 | 0.1540 |

<!-- /recount -->

<!-- recount: measured -->

In den Läufen 2 bis 4 reicht die Dauer von der Anfrage an der API bis zur fertigen Antwort. In Lauf 1 umfasst sie nur den Suchentscheid. Die Belegantwort und die einfache Suche davor sind nicht darin. Kosten von 0 heissen: Das Modell lief auf dem eigenen Rechner.

<!-- /recount -->

## Die lokale Route mit beiden Prüfungen

<!-- recount: local -->

| | Lauf 3, Modell nicht geladen | Lauf 4, direkt danach |
|---|---:|---:|
| Von der Anfrage bis zur fertigen Antwort | 83.1 s | 51.1 s |
| Grenze vom 24. Dezember 2026 | 600 s | 300 s |
| davon erste Prüfung (Quellenprüfung) | 4.5 s, 5 % | 4.6 s, 9 % |
| davon zweite Prüfung (V1b) | 14.5 s, 17 % | 13.0 s, 25 % |
| beide Prüfungen zusammen | 23 % | 35 % |
| Aussagen des Modells | 7 | 7 |
| V1b gefragt / geantwortet / technisch gescheitert | 3 / 3 / 0 | 3 / 3 / 0 |
| davon stehen gelassen | 2 von 3 | 2 von 3 |
| am Ende gezeigt | 4 von 7 | 4 von 7 |

<!-- /recount -->

Vor Lauf 3 wurde das Modell mit `ollama stop` entladen, und die API war frisch gestartet. V1b wird nur zu Aussagen gefragt, die die Quellenprüfung
freigegeben hat. Gezeigt wird ausserdem, was Code am amtlichen Dokument bestätigt. Wie viele Aussagen V1b stehen lässt, hat keinen Sollwert.

## Jeder Schritt der vier Läufe

Eine Spur ist ein Protokoll mit einem Eintrag je Schritt. `llm.generate` ist eine Frage an das antwortende Modell. `llm.count_tokens` zählt davor die Tokens dieser
Frage. `retrieval.initial` ist die erste Suche, `analyst.follow_up` die Nachsuche durch Code, `tool.search_commentary` eine Suche, die das Modell verlangt hat.
`claim_verifier.check` umfasst beide Prüfungen. Die erste Zeile ist der ganze Lauf. «Nicht gesetzt» heisst, dass der Schritt keinen Fehler gemeldet hat.
Die Kosten je Aufruf stammen aus dem Protokoll des Laufs, das über die Lauf-ID zur Spur gehört.

<!-- recount: claude-agent -->

### Lauf 1: Claude, Suchweg «Agent» auf der Produktseite

Lauf-ID `as-6a925b4e969a43aa`, Spur in [runs/claude-agent.json](runs/claude-agent.json).

| Nr. | Schritt | gehört zu | Modell | Tokens ein / aus | Beginn | Dauer | Status | Kosten, USD |
|---:|---|---:|---|---:|---:|---:|---|---:|
| 1 | `analyst.agent_search` |  |  |  | 0.0 s | 39.6 s | nicht gesetzt |  |
| 2 | `llm.count_tokens` | 1 | `claude-opus-5-5` | 6371 | 32.8 s | 0.3 s | nicht gesetzt |  |
| 3 | `llm.generate` | 1 | `claude-opus-5-5` | 6371 / 214 | 33.1 s | 4.1 s | nicht gesetzt | 0.0298 |
| 4 | `llm.count_tokens` | 1 | `claude-opus-5-5` | 10567 | 37.6 s | 0.2 s | nicht gesetzt |  |
| 5 | `llm.generate` | 1 | `claude-opus-5-5` | 10567 / 63 | 37.8 s | 1.8 s | nicht gesetzt | 0.0435 |

<!-- /recount -->

<!-- recount: claude-comparison -->

### Lauf 2: Claude, Vergleichsseite

Lauf-ID `ca-20261226T110655Z-d891819c`, Spur in [runs/claude-comparison.json](runs/claude-comparison.json).

| Nr. | Schritt | gehört zu | Modell | Tokens ein / aus | Beginn | Dauer | Status | Kosten, USD |
|---:|---|---:|---|---:|---:|---:|---|---:|
| 1 | `analyst.agent_run` |  |  |  | 0.0 s | 63.3 s | nicht gesetzt |  |
| 2 | `retrieval.initial` | 1 |  |  | 0.3 s | 0.2 s | nicht gesetzt |  |
| 3 | `analyst.follow_up` | 1 |  |  | 0.5 s | 0.0 s | nicht gesetzt |  |
| 4 | `llm.count_tokens` | 1 | `claude-opus-5-5` | 6939 | 0.5 s | 0.2 s | nicht gesetzt |  |
| 5 | `llm.generate` | 1 | `claude-opus-5-5` | 6939 / 436 | 0.7 s | 6.0 s | nicht gesetzt | 0.0365 |
| 6 | `tool.search_commentary` | 1 |  |  | 6.7 s | 0.2 s | nicht gesetzt |  |
| 7 | `llm.count_tokens` | 1 | `claude-opus-5-5` | 10247 | 6.9 s | 0.2 s | nicht gesetzt |  |
| 8 | `llm.generate` | 1 | `claude-opus-5-5` | 10247 / 4405 | 7.1 s | 34.0 s | nicht gesetzt | 0.1291 |
| 9 | `claim_verifier.check` | 1 |  |  | 41.0 s | 22.3 s | nicht gesetzt | 0.0827 und 0.3767 |

<!-- /recount -->

<!-- recount: local-cold -->

### Lauf 3: lokales Modell, Vergleichsseite, Modell nicht geladen

Lauf-ID `ca-20261226T110824Z-0c041292`, Spur in [runs/local-cold.json](runs/local-cold.json).

| Nr. | Schritt | gehört zu | Modell | Tokens ein / aus | Beginn | Dauer | Status | Kosten, USD |
|---:|---|---:|---|---:|---:|---:|---|---:|
| 1 | `analyst.agent_run` |  |  |  | 0.0 s | 83.1 s | nicht gesetzt |  |
| 2 | `retrieval.initial` | 1 |  |  | 10.0 s | 0.1 s | nicht gesetzt |  |
| 3 | `analyst.follow_up` | 1 |  |  | 10.2 s | 0.0 s | nicht gesetzt |  |
| 4 | `llm.count_tokens` | 1 | `qwen3.5:9b-q4_K_M` | 4421 | 10.2 s | 22.2 s | nicht gesetzt |  |
| 5 | `llm.generate` | 1 | `qwen3.5:9b-q4_K_M` | 4421 / 565 | 32.4 s | 31.6 s | nicht gesetzt | 0.0000 |
| 6 | `claim_verifier.check` | 1 |  |  | 64.0 s | 19.1 s | nicht gesetzt | 0.0361 und 0.1157 |

<!-- /recount -->

<!-- recount: local-warm -->

### Lauf 4: lokales Modell, Vergleichsseite, direkt danach

Lauf-ID `ca-20261226T110949Z-d0b21466`, Spur in [runs/local-warm.json](runs/local-warm.json).

| Nr. | Schritt | gehört zu | Modell | Tokens ein / aus | Beginn | Dauer | Status | Kosten, USD |
|---:|---|---:|---|---:|---:|---:|---|---:|
| 1 | `analyst.agent_run` |  |  |  | 0.0 s | 51.1 s | nicht gesetzt |  |
| 2 | `retrieval.initial` | 1 |  |  | 0.0 s | 0.6 s | nicht gesetzt |  |
| 3 | `analyst.follow_up` | 1 |  |  | 0.7 s | 0.0 s | nicht gesetzt |  |
| 4 | `llm.count_tokens` | 1 | `qwen3.5:9b-q4_K_M` | 4421 | 0.7 s | 0.2 s | nicht gesetzt |  |
| 5 | `llm.generate` | 1 | `qwen3.5:9b-q4_K_M` | 4421 / 565 | 0.9 s | 32.5 s | nicht gesetzt | 0.0000 |
| 6 | `claim_verifier.check` | 1 |  |  | 33.4 s | 17.7 s | nicht gesetzt | 0.0357 und 0.1184 |

<!-- /recount -->

### Die Aufrufe der Prüfmodelle

Sie stammen aus dem Protokoll des Laufs. Die Aufrufe einer Prüfung laufen nebeneinander, ihre Dauern lassen sich darum nicht zusammenzählen.

<!-- recount: judges -->

| Lauf | Prüfung | Modell | Aufrufe | Tokens ein / aus | Dauer | Kosten, USD |
|---:|---|---|---:|---:|---:|---:|
| 2 | Quellenprüfung | `gpt-6-luna` | 13 zusammen | nicht aufgezeichnet | 2.4 s | 0.0019 |
| 2 | Quellenprüfung | `gpt-6.3-astra` | 1 zusammen | nicht aufgezeichnet | 9.2 s | 0.0808 |
| 2 | V1b | `gpt-6.3-astra` | 1 | 1730 / 751 | 10.0 s | 0.0439 |
| 2 | V1b | `gpt-6.3-astra` | 1 | 2203 / 854 | 10.2 s | 0.0518 |
| 2 | V1b | `gpt-6.3-astra` | 1 | 1685 / 596 | 7.8 s | 0.0373 |
| 2 | V1b | `gpt-6.3-astra` | 1 | 1495 / 436 | 6.3 s | 0.0294 |
| 2 | V1b | `gpt-6.3-astra` | 1 | 1852 / 1066 | 13.0 s | 0.0575 |
| 2 | V1b | `gpt-6.3-astra` | 1 | 1764 / 671 | 8.3 s | 0.0410 |
| 2 | V1b | `gpt-6.3-astra` | 1 | 1735 / 721 | 8.6 s | 0.0427 |
| 2 | V1b | `gpt-6.3-astra` | 1 | 2120 / 573 | 6.8 s | 0.0399 |
| 2 | V1b | `gpt-6.3-astra` | 1 | 1688 / 495 | 6.2 s | 0.0333 |
| 3 | Quellenprüfung | `gpt-6-luna` | 4 zusammen | nicht aufgezeichnet | 0.3 s | 0.0004 |
| 3 | Quellenprüfung | `gpt-6.3-astra` | 1 zusammen | nicht aufgezeichnet | 4.5 s | 0.0357 |
| 3 | V1b | `gpt-6.3-astra` | 1 | 1807 / 821 | 14.5 s | 0.0473 |
| 3 | V1b | `gpt-6.3-astra` | 1 | 1733 / 655 | 8.1 s | 0.0401 |
| 3 | V1b | `gpt-6.3-astra` | 1 | 1691 / 371 | 5.0 s | 0.0284 |
| 4 | Quellenprüfung | `gpt-6-luna` | 4 zusammen | nicht aufgezeichnet | 0.3 s | 0.0004 |
| 4 | Quellenprüfung | `gpt-6.3-astra` | 1 zusammen | nicht aufgezeichnet | 4.6 s | 0.0353 |
| 4 | V1b | `gpt-6.3-astra` | 1 | 1807 / 845 | 13.0 s | 0.0483 |
| 4 | V1b | `gpt-6.3-astra` | 1 | 1733 / 653 | 8.2 s | 0.0400 |
| 4 | V1b | `gpt-6.3-astra` | 1 | 1691 / 415 | 5.7 s | 0.0301 |

<!-- /recount -->

## Was eine Spur nicht zeigt

- **Beim «Agent» haben die Suchen keinen eigenen Schritt.** Die Spur nennt nur ihre Anzahl. Auf der Vergleichsseite haben sie einen.
- **Die Prüfmodelle stehen in der Spur nur als Summe.** `claim_verifier.check` hält Dauer und Kosten je Prüfung, nicht je Aufruf. Für V1b ergänzt das Protokoll des Laufs die
  einzelnen Aufrufe. Für die Quellenprüfung tut es das nicht: Dort sind je Modell nur Anzahl, Dauer und Kosten festgehalten und keine Tokens. Aus den Summen lässt sich ein einzelner
  Aufruf nicht nachträglich bestimmen. Der [Nachtrag vom 1. Januar 2027](#nachtrag-vom-1-januar-2027-tokens-je-aufruf-der-quellenprüfung) zeigt die Aufrufe eines neuen Laufs.
<!-- recount: gaps -->

- **Das Laden des Suchmodells hat keinen eigenen Schritt.** In Lauf 1 vergingen 32.8 s, bis das Modell zum ersten Mal gefragt wurde, in Lauf 3 10.0 s bis zur ersten Suche. Beide waren die ersten Läufe nach dem Start der API. Die Konsole nennt für Lauf 1 eine Dauer von 6.9 s, weil sie erst nach dem Laden zu zählen beginnt; der ganze Schritt dauerte 39.6 s.
- **Das Laden des lokalen Sprachmodells steckt im Zählen der Tokens.** `llm.count_tokens` dauerte in Lauf 3 22.2 s und in Lauf 4 0.2 s, denn auf der lokalen Route zählt das Modell selbst.

<!-- /recount -->

## Nachtrag vom 26. Dezember 2026: Die Dauer enthält jetzt das Laden

**Die Konsole nennt beim «Agent» jetzt die Dauer des ganzen Suchentscheids, und die API lädt ihr Suchmodell neben dem Start.** Die Sätze weiter oben bleiben
stehen, wie sie beim Messen gefunden wurden. Dieser Teil ist von Hand geschrieben, seine Zahlen stehen in den Dateien, die er nennt.

- **Was falsch war:** Die Uhr begann erst nach dem Laden des Suchmodells e5 (2.1 GB). Geladen wurde es erst, wenn eine Anfrage es brauchte. Der erste
  Lauf nach einem Start dauerte darum viel länger, als die Konsole sagte.
- **Was jetzt gilt:** Die Dauer ist die des ganzen Schritts, bei jedem Ausgang. Die Zeitgrenze des Laufs beginnt wie bisher erst nach dem Laden. Die API antwortet sofort
  und lädt das Modell daneben. Ein Lauf, der in dieser Zeit beginnt, wartet darauf und lädt nichts ein zweites Mal.
- **Wenn das Laden scheitert:** Im Terminal steht eine Zeile. Alles, was e5 nicht braucht, geht weiter, und die nächste Anfrage, die es braucht, versucht es neu.

Drei Läufe zu 4700.00 mit 1368.00 über die lokale Route, je nach einem frischen Start der API. Ollama hielt das Sprachmodell in allen dreien schon bereit, und e5 lag
im Zwischenspeicher des Systems. Die Belegantwort war in allen dreien dieselbe wie vor der Änderung.

| Lauf | Dauer in der Konsole | ganzer Schritt in der Spur | davon bis zur ersten Frage an das Modell |
|---|---:|---:|---:|
| Code vor der Änderung, sofort gefragt ([Spur](runs/local-agent-before.json)) | 11.2 s | 23.8 s | 12.7 s |
| mit der Änderung, sofort gefragt ([Spur](runs/local-agent-at-once.json)) | 22.7 s | 22.7 s | 11.6 s |
| mit der Änderung, nach der Zeile «search model loaded» gefragt ([Spur](runs/local-agent-loaded.json)) | 11.1 s | 11.1 s | 0.1 s |

**Wer sofort fragt, gewinnt hier nur rund 1 s, denn das Laden dauert gleich lang. Wer fragt, wenn das Modell steht, wartet nicht mehr darauf.**

Die Starts, gemessen mit `scripts/start_probe.py`, jede Zeile in `starts.jsonl`:

| Start | API antwortet nach | Suchmodell steht nach | langsamste Antwort dazwischen | Speicher laut `footprint` | residenter Speicher laut `ps` |
|---|---:|---:|---:|---:|---:|
| mit der Änderung, erster Start überhaupt (Datei von der Platte) | 2.6 s | 33.5 s | 3.3 s | 3818 MB | 694 MB |
| mit der Änderung, 1 | 1.9 s | 11.2 s | 1.1 s | 3761 MB | 1051 MB |
| mit der Änderung, 2 | 1.8 s | 11.2 s | 1.1 s | 3753 MB | 1041 MB |
| mit der Änderung, 3 | 1.8 s | 11.0 s | 1.1 s | 3764 MB | 1059 MB |
| vor der Änderung, 1 | 1.9 s | lädt nicht | 0.0 s | 98 MB | 114 MB |
| vor der Änderung, 2 | 1.8 s | lädt nicht | 0.0 s | 100 MB | 115 MB |
| vor der Änderung, 3 | 1.9 s | lädt nicht | 0.0 s | 110 MB | 125 MB |

- **Speicher:** Die API hält auf diesem Mac nach dem Laden rund 3.8 GB. Das meiste davon liegt in Puffern der Grafikeinheit, die `ps` nicht mitzählt. Vor der Änderung hielt sie das Modell erst ab der ersten Anfrage,
  die es braucht.
- **Antworten während des Ladens:** Gefragt wurde nur, ob die API bereit ist. Die langsamste dieser Antworten brauchte 3.3 s, sonst rund 1.1 s.
- **Anhalten mitten im Laden:** Sieben Mal Ctrl-C, 1 bis 9.5 s nach der ersten Antwort, das letzte Mal gleich nach dem Laden. Das Terminal war nach 0.4 bis 1.3 s wieder frei, ohne Fehlerbericht.
- **Eine erste Fassung der Sonde** lief ohne Terminal. Dann reicht `uv` das eine Ctrl-C ein zweites Mal weiter, die API bricht hart ab und druckt manchmal einen Fehlerbericht. Diese
  Zeilen stehen auch in der Datei. Der Start mit der Datei von der Platte stammt aus dieser Fassung; seine Zeiten betrifft das nicht.
- **Zwei Läufe davor zählen nicht:** Die API wurde angehalten, bevor ihre Spur vollständig gesendet war. Die Konsole nannte 23.3 s und 11.3 s.
- **Grenzen:** Ein Rechner, je ein Lauf. Ein Start gleich nach dem Einschalten des Rechners wurde nicht gemessen. Das Laden hat weiterhin keinen eigenen Schritt in der Spur.

## Nachtrag vom 1. Januar 2027: Tokens je Aufruf der Quellenprüfung

Für einen Lauf mit der Frage zu 4700.00 und 1368.00 von Januar bis Juli 2026 auf dem Vergleichsarm mit Claude hat ein [Skript](scripts/check_calls.py) die Angaben der Anbieter bei jedem Aufruf der Quellenprüfung festgehalten. Dieser Teil ist von Hand geschrieben, seine Zahlen stehen in [claude-check-calls.json](runs/claude-check-calls.json).

| Nr. | Antwort-ID | Modell | Tokens ein / aus | Dauer | Kosten |
|---:|---|---|---:|---:|---:|
| 1 | `chatcmpl-F1WH8lyiZ1kXaATuXvxpNBlzbZ6Ep` | `gpt-6.3-astra` | 6360 / 596 | 8.481001 s | USD 0.074720 |
| 2 | keine | `gpt-6-luna` | 1779 / 0 | 1.938391 s | USD 0.000178 |
| 3 | keine | `gpt-6-luna` | 1229 / 0 | 2.038111 s | USD 0.000123 |
| 4 | keine | `gpt-6-luna` | 1709 / 0 | 2.024041 s | USD 0.000171 |
| 5 | keine | `gpt-6-luna` | 1360 / 0 | 2.009145 s | USD 0.000136 |
| 6 | keine | `gpt-6-luna` | 1150 / 0 | 2.017586 s | USD 0.000115 |
| 7 | keine | `gpt-6-luna` | 1244 / 0 | 1.840171 s | USD 0.000125 |
| 8 | keine | `gpt-6-luna` | 1046 / 0 | 1.82109 s | USD 0.000105 |
| 9 | keine | `gpt-6-luna` | 1443 / 0 | 2.008542 s | USD 0.000145 |
| 10 | keine | `gpt-6-luna` | 1670 / 0 | 1.624794 s | USD 0.000167 |
| 11 | keine | `gpt-6-luna` | 1029 / 0 | 1.999688 s | USD 0.000103 |

- `gpt-6-luna` kam auf 10 Aufrufe mit 13659 / 0 Tokens ein / aus für USD 0.001368.
- `gpt-6.3-astra` kam auf 1 Aufruf mit 6360 / 596 Tokens ein / aus für USD 0.074720.

Die Zahl der Aufrufe und die Kosten pro Modell stimmen mit dem Laufprotokoll überein. Die Antwort kostete USD 0.157304, die Quellenprüfung USD 0.076088 und die zweite Prüfung USD 0.471304. Der ganze Lauf kostete USD 0.704696. Dieser eine Lauf mit einer Frage sagt nichts über die Qualität aus.

## Grenzen

- Ein Lauf je Fall, eine Frage, ein Rechner, derselbe wie am 24. Dezember. Ein anderer Lauf kann länger dauern.
- Die Kosten sind aus den gemeldeten Tokens und den hinterlegten Preisen gerechnet, keine Rechnung eines Anbieters.
- Die rohen Spuren enthalten die Frage und die ungeprüfte Antwort des Modells. Sie sind darum nicht veröffentlicht. Hier stehen nur Namen, Reihenfolge,
  Lauf-ID, Modell, Tokens, Kosten, Status und Dauer. Keine Spur hat den Rechner verlassen.
- Mit den Prüfungen verlassen einzelne Aussagen und ihre Stellen aus dem öffentlichen Kommentar den Rechner, auch auf der lokalen Route.

## Nachrechnen und wiederholen

Jede gemessene Zahl dieser Seite kommt aus den vier Dateien unter `runs/`, die Angaben zur früheren Messung aus deren eigenen Dateien. Dieser Befehl vergleicht sie, ohne Modell und
ohne Netz:

```bash
python3 docs/evidence/2026-12-26-model-traces/recount.py
```

Für neue Läufe braucht es die Installation aus `docs/agents/change-analyst.md`, den Schlüssel für die Prüfmodelle und für die Claude-Route den Schlüssel von Claude. Die Läufe kosten
Geld. Empfänger, API und Konsole laufen je in einem eigenen Terminal, immer vom Ordner des Repositorys aus:

```bash
scripts/analyst python docs/evidence/2026-12-26-model-traces/scripts/receiver.py 8395 "$HOME/.local/share/tarifhub/traces"
```

```bash
export TARIFHUB_ANALYST_RUNS="$HOME/.local/share/tarifhub/traces/local/runs" OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:8395
scripts/analyst --env-file .env start
```

```bash
(cd apps/tarifguard && npm ci && npm run build && ANALYST_BASE_URL=http://127.0.0.1:8090 npx next start -p 3000 -H 127.0.0.1)
```

```bash
ollama stop qwen3.5:9b-q4_K_M
python3 docs/evidence/2026-12-26-model-traces/scripts/run.py local-cold comparison http://127.0.0.1:3000 "$HOME/.local/share/tarifhub/traces"
python3 docs/evidence/2026-12-26-model-traces/scripts/run.py local-warm comparison http://127.0.0.1:3000 "$HOME/.local/share/tarifhub/traces"
```

Für die Claude-Route heisst der Ordner der API `claude/runs`, dazu kommen `TARIFHUB_ANALYST_PROVIDER=claude` und `TARIFHUB_ANALYST_LIMIT_USD=25`. Die Läufe heissen
`claude-agent agent` und `claude-comparison comparison`. `scripts/reduce.py` macht aus dem privaten Ordner die Dateien unter `runs/` und ersetzt dabei die vorhandenen.
Seit dem 28. Dezember 2026 liegt die Produktseite unter `/change-analyst/alle-aenderungen`. `run.py` gibt dem Treiber für `agent` seither diese Adresse, der Treiber selbst ist unverändert.
