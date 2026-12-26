# Was geschieht in einem Lauf des Modells, und wie lange dauert er mit beiden Prüfungen?

**Die lokale Route hält ihre Zeitgrenzen auch mit der zweiten Prüfung ein, mit geladenem und mit nicht geladenem Modell.** Das zeigen zwei
Läufe zur selben Frage. Dazu kommen zwei Läufe mit Claude. Zu jedem Lauf steht unten, welches Modell wann gefragt wurde, mit wie vielen
Tokens, wie lange und zu welchen Kosten.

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

Zwei Dinge waren nicht belegt. Erstens lag keine Spur im Repository, die zu jedem Modellaufruf Tokens, Kosten und Dauer nebeneinander zeigt. Zweitens liefen
die 40 lokalen Läufe der [Messung vom 24. Dezember](../2026-12-24-local-model-switch.md) ohne V1b, und bei keinem war das Modell vorher entladen.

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

Die Dauer reicht von der Anfrage an der API bis zur fertigen Antwort. Kosten von 0 heissen: Das Modell lief auf dem eigenen Rechner.

## Die lokale Route mit beiden Prüfungen

Die Grenzen stammen vom 24. Dezember 2026 und standen vor jener Messung fest: höchstens 300 Sekunden mit geladenem und 600 Sekunden mit nicht geladenem Modell.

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

## Was eine Spur nicht zeigt

- **Beim «Agent» haben die Suchen keinen eigenen Schritt.** Die Spur nennt nur ihre Anzahl. Auf der Vergleichsseite haben sie einen.
- **Die Prüfmodelle stehen in der Spur nur als Summe.** `claim_verifier.check` hält Dauer und Kosten je Prüfung, nicht je Aufruf. Die einzelnen Aufrufe
  von V1b mit Tokens, Dauer und Kosten stehen in den Dateien unter `runs/`, aus dem Protokoll des Laufs.
<!-- recount: gaps -->

- **Das Laden des Suchmodells hat keinen eigenen Schritt.** In Lauf 1 vergingen 32.8 s, bis das Modell zum ersten Mal gefragt wurde, in Lauf 3 10.0 s bis zur ersten Suche. Beide waren die ersten Läufe nach dem Start der API. Die Konsole nennt für Lauf 1 eine Dauer von 6.9 s, weil sie erst nach dem Laden zu zählen beginnt; der ganze Schritt dauerte 39.6 s.
- **Das Laden des lokalen Sprachmodells steckt im Zählen der Tokens.** `llm.count_tokens` dauerte in Lauf 3 22.2 s und in Lauf 4 0.2 s, denn auf der lokalen Route zählt das Modell selbst.

<!-- /recount -->

## Grenzen

- Ein Lauf je Fall, eine Frage, ein Rechner (MacBook Pro mit M1 Pro und 32 GB). Ein anderer Lauf kann länger dauern.
- Die Kosten sind aus den gemeldeten Tokens und den hinterlegten Preisen gerechnet, keine Rechnung eines Anbieters.
- Die rohen Spuren enthalten die Frage und die ungeprüfte Antwort des Modells. Sie sind darum nicht veröffentlicht. Hier stehen nur Namen, Reihenfolge,
  Lauf-ID, Modell, Tokens, Kosten, Status und Dauer. Keine Spur hat den Rechner verlassen.
- Mit den Prüfungen verlassen einzelne Aussagen und ihre Stellen aus dem öffentlichen Kommentar den Rechner, auch auf der lokalen Route.

## Nachrechnen und wiederholen

Jede Zahl dieser Seite kommt aus den vier Dateien unter `runs/`. Dieser Befehl vergleicht sie, ohne Modell und ohne Netz:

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
