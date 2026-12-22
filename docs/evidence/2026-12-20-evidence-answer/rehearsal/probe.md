# Probe der Belegantwort mit den Freigaben von Block 1 (ohne Modell)

Die sechs Auswahlen liefen zweimal durch die echte Konsole (`next start`, Port 3200) gegen die echte Analyst-API (Port
8091), beide Male mit `apps/tarifguard/e2e-live/evidence-answer.spec.ts`. Der erste Lauf ist der, den der Autor beurteilt
hat. Der zweite lief nach seinen Entscheiden zur Restliste: Die Wertkarten zeigen jetzt die Chips mit Version und
`record_hash` der eingefrorenen Datensätze, und ein fehlender Brief hat im Paarblock einen eigenen Hinweis. Werte, Texte,
Sätze, Rollen und Quellen sind in beiden Läufen gleich: Aus den aufgezeichneten Block-1-Eingaben gebaut, sind die sechs
Antworten des Codes von `381f6591` und von `056507da` bis auf die Chips identisch. Die abgelegten Bilder und Datensätze
stammen aus dem zweiten Lauf.

Rahmen beider Läufe:

- Ohne Modell: Es war kein Anbieter-Schlüssel gesetzt (`OPENAI_API_KEY`, `TYPESAFE_API_KEY` und `ANTHROPIC_API_KEY`
  wurden für jeden Befehl entfernt). Ollama war auf `127.0.0.1:9` umgeleitet, `HF_HOME` zeigte auf einen leeren Ordner,
  `HF_HUB_OFFLINE=1`. Die Suche las die aufgezeichneten Fragevektoren (`tools/commentary_rag/evidence_queries.json`,
  SHA-256 `dc81aea16a530b2b3fa8ea81f245680df9dde32049b160ea766ae6cfc167b5a8`).
- Freigaben: `docs/evidence/2026-12-20-evidence-answer/approvals.json` (SHA-256
  `351375ee9a24c3521742b3ff887983ea7bb3da427454ff9c9f62c0600b87162c`), gelesen aus dem ausgefüllten Bogen der Fassung
  `block1-edc1f020a919`: 18 freigegeben, 10 «nicht zeigen», 8 gesperrt, 0 abgelehnt.
- Vergleich `c0df10eb…` (1. Januar 2026 → 1. Juli 2026), Index `analyst_index_v3`, Revision 1.

## Erster Lauf: 20. Dezember 2026, 00:57:31 bis 00:57:58 CET, Commit `381f6591`

6 bestanden, 0 fehlgeschlagen.

| Auswahl | Antwort | Revision | Modus | Suche | Klick bis letzte Basiskarte | Klick bis Revision 2 | Quellen geöffnet |
| --- | --- | ---: | --- | --- | ---: | ---: | ---: |
| Paar 4700.00 + 1368.00 | `ea-4ee1f960f52d40d8` | 2 | LIVE | ausgeführt | 442 ms | 466 ms | 28 |
| Paar 1012.00 + 1745.00 | `ea-2ca76ca6d0bb47fd` | 2 | LIVE | ausgeführt | 959 ms | 984 ms | 17 |
| 4700.00 | `ea-b74beafa5bef4b58` | 2 | LIVE | ausgeführt | 76 ms | 104 ms | 8 |
| 1368.00 | `ea-1cd1d29514d2473a` | 2 | LIVE | ausgeführt | 81 ms | 108 ms | 14 |
| 1012.00 | `ea-c78d48109de7453e` | 2 | LIVE | ausgeführt | 69 ms | 96 ms | 8 |
| 1745.00 | `ea-7a009bd21ace45a0` | 2 | LIVE | ausgeführt | 76 ms | 106 ms | 8 |

## Zweiter Lauf: 20. Dezember 2026, 02:01:48 bis 02:02:15 CET, Commit `056507da`

6 bestanden, 0 fehlgeschlagen.

| Auswahl | Antwort | Revision | Modus | Suche | Klick bis letzte Basiskarte | Klick bis Revision 2 | Quellen geöffnet |
| --- | --- | ---: | --- | --- | ---: | ---: | ---: |
| Paar 4700.00 + 1368.00 | `ea-48f6a334c39b4b43` | 2 | LIVE | ausgeführt | 463 ms | 486 ms | 28 |
| Paar 1012.00 + 1745.00 | `ea-5b58ecce80e24635` | 2 | LIVE | ausgeführt | 880 ms | 903 ms | 17 |
| 4700.00 | `ea-0d43204fbce04c5b` | 2 | LIVE | ausgeführt | 84 ms | 112 ms | 8 |
| 1368.00 | `ea-f8f17287bae84ce9` | 2 | LIVE | ausgeführt | 78 ms | 104 ms | 14 |
| 1012.00 | `ea-cc485df227b242f0` | 2 | LIVE | ausgeführt | 79 ms | 106 ms | 8 |
| 1745.00 | `ea-a24377ce1ef244d7` | 2 | LIVE | ausgeführt | 78 ms | 104 ms | 8 |

In beiden Läufen wurde jede Quelle in der Konsole geöffnet. Der Test prüfte dabei das Dokument (SHA-256), die Seite oder
die Zellen, die angeforderten Suchtexte und das Vorkommen sowie die Markierung. Einen Fehler oder ein «nicht gefunden» gab
es nicht. Im zweiten Lauf prüfte er zusätzlich die Version und den gekürzten `record_hash` jedes eingefrorenen
Datensatzes auf den Wertkarten.

Abgelegt sind die sechs Endansichten (`<Auswahl>-answer.png`), die geöffneten Quellen der beiden Paare
(`pair-a-source-01.png` bis `-28`, `pair-b-source-01.png` bis `-17`) und je ein Datensatz (`<Auswahl>.json`). Die
Paarantworten enthalten alle Karten der vier Einzelpositionen. Deren eigene Quellbilder (38 Bilder) sind deshalb nicht
abgelegt; geöffnet und geprüft wurden sie im selben Lauf. Die Bilder des ersten Laufs stehen im Commit `3fefcefb`.

## Urteil des Autors

Erhan Ünlü, 20. Dezember 2026, nach dem ersten Lauf auf `381f6591`, unverändert übernommen:

> My verdict on both pair views: both are domain-correct and complete for the approved scope of block 1. Values, evidence, roles, relevance to the question and completeness are all correct; evidence links 28/28 (pair A) and 17/17 (pair B), all 45 opened and checked against the originals.

Die Ansichten des zweiten Laufs mit den Chips hat der Autor noch nicht gesehen.

**Nachtrag vom 22. Dezember 2026.** Später am 20. Dezember beurteilte Erhan die zwölf Antworten der Live-Läufe, darunter die
acht der Produktseite (P01 bis P08). Deren Wertkarten zeigen dieselben Chips: «eingefroren» mit dem Datum der Fassung, dazu
Version und gekürzte Prüfsumme der Datensätze. Sein Urteil steht auf der Seite dieser Läufe unter
[Erhans Urteil](../../2026-12-20-agent-live/README.md#erhans-urteil) und als Eintrag 15 in
[Erhans Bewertungen](../../human-ratings.md). Ein eigenes Urteil über die hier abgelegten Bilder des zweiten Laufs ist nicht
festgehalten.
