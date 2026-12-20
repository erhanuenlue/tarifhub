# Probe der Belegantwort mit den Freigaben von Block 1 (ohne Modell)

Lauf vom 20. Dezember 2026, 00:57:31 bis 00:57:58 CET, auf Commit `381f6591`. Die sechs Auswahlen liefen durch die echte
Konsole (`next start`, Port 3200) gegen die echte Analyst-API (Port 8091). Der Test war
`apps/tarifguard/e2e-live/evidence-answer.spec.ts`: 6 bestanden, 0 fehlgeschlagen.

Rahmen des Laufs:

- Ohne Modell: Es war kein Anbieter-Schlüssel gesetzt (`OPENAI_API_KEY`, `TYPESAFE_API_KEY` und `ANTHROPIC_API_KEY`
  wurden für jeden Befehl entfernt). Ollama war auf `127.0.0.1:9` umgeleitet, `HF_HOME` zeigte auf einen leeren Ordner,
  `HF_HUB_OFFLINE=1`. Die Suche las die aufgezeichneten Fragevektoren (`tools/commentary_rag/evidence_queries.json`,
  SHA-256 `dc81aea16a530b2b3fa8ea81f245680df9dde32049b160ea766ae6cfc167b5a8`).
- Freigaben: `docs/evidence/2026-12-20-evidence-answer/approvals.json` (SHA-256
  `351375ee9a24c3521742b3ff887983ea7bb3da427454ff9c9f62c0600b87162c`), gelesen aus dem ausgefüllten Bogen der Fassung
  `block1-edc1f020a919`: 18 freigegeben, 10 «nicht zeigen», 8 gesperrt, 0 abgelehnt.
- Vergleich `c0df10eb…` (1. Januar 2026 → 1. Juli 2026), Index `analyst_index_v3`, Revision 1.

| Auswahl | Antwort | Revision | Modus | Suche | Klick bis letzte Basiskarte | Klick bis Revision 2 | Quellen geöffnet |
| --- | --- | ---: | --- | --- | ---: | ---: | ---: |
| Paar 4700.00 + 1368.00 | `ea-4ee1f960f52d40d8` | 2 | LIVE | ausgeführt | 442 ms | 466 ms | 28 |
| Paar 1012.00 + 1745.00 | `ea-2ca76ca6d0bb47fd` | 2 | LIVE | ausgeführt | 959 ms | 984 ms | 17 |
| 4700.00 | `ea-b74beafa5bef4b58` | 2 | LIVE | ausgeführt | 76 ms | 104 ms | 8 |
| 1368.00 | `ea-1cd1d29514d2473a` | 2 | LIVE | ausgeführt | 81 ms | 108 ms | 14 |
| 1012.00 | `ea-c78d48109de7453e` | 2 | LIVE | ausgeführt | 69 ms | 96 ms | 8 |
| 1745.00 | `ea-7a009bd21ace45a0` | 2 | LIVE | ausgeführt | 76 ms | 106 ms | 8 |

Jede Quelle wurde in der Konsole geöffnet. Der Test prüfte dabei das Dokument (SHA-256), die Seite oder die Zellen, die
angeforderten Suchtexte und das Vorkommen sowie die Markierung. Einen Fehler oder ein «nicht gefunden» gab es nicht.

Abgelegt sind die sechs Endansichten (`<Auswahl>-answer.png`), die geöffneten Quellen der beiden Paare
(`pair-a-source-01.png` bis `-28`, `pair-b-source-01.png` bis `-17`) und je ein Datensatz (`<Auswahl>.json`). Die
Paarantworten enthalten alle Karten der vier Einzelpositionen. Deren eigene Quellbilder (38 Bilder, 11 MB) sind deshalb
nicht abgelegt; geöffnet und geprüft wurden sie im selben Lauf.

## Urteil des Autors

Erhan Ünlü, 20. Dezember 2026, nach der Probe auf `381f6591`, unverändert übernommen:

> My verdict on both pair views: both are domain-correct and complete for the approved scope of block 1. Values, evidence, roles, relevance to the question and completeness are all correct; evidence links 28/28 (pair A) and 17/17 (pair B), all 45 opened and checked against the originals.
