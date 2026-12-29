# Abgrenzung: übernommene Basis und Projektarbeit

Diese Datei trennt die **übernommene Basis (Commit 530f850)** von der **Projektarbeit**. Die Zahlen sind aus git
abgeleitet; im Repository auf GitHub prüft `python3 tools/ffhs_copy.py abgrenzung --check` sie, `--write` schreibt
die Datei neu.

## Die Grenze

- **Übernommene Basis:** der Commit `530f8501a288f8e99cb7480ace326d42bef9a9c8` vom 3. Juli 2026. Was die Kopie
  daraus enthält, steht unten je Ordner.
- **Projektarbeit:** die Commits im Bereich `530f850..main`, also alles, was danach hinzukam oder geändert wurde.
- Dokumentation und Arbeitsmaterial der Basis sind nicht Teil dieser Kopie.

## Übernommene Basis

- `services/ingestion/`: Import der Analysenliste aus einer Datei und der Spezialitätenliste, die KI-Zuordnung vor dem
  Einfrieren (`ai_map`), eingefrorene und versionierte Datensätze mit Hash;
- `services/serving/`: Lese-API (REST, FHIR R4) mit Stichtag und Versionsvergleich, die regelbasierte Erklärung ohne
  Sprachmodell und **die semantische Suche über Tarifdaten** (pgvector, e5-Embedder);
- `services/mcp/`: **der MCP-Server** mit lesenden Werkzeugen;
- `services/intelligence/`: TarifIQ, Regelprüfungen ohne Sprachmodell;
- `apps/`: die Konsole TarifGuard und zwei Platzhalter;
- `db/`: das Datenbankschema;
- `tools/search_eval/`: die Auswertung der semantischen Suche.

Die semantische Suche und der MCP-Server sind übernommene Basis, auch wo spätere Commits in ihren Ordnern
Wartung oder kleine Ergänzungen zeigen.

## Projektarbeit

- Der **Change Analyst** ([`tools/commentary_rag/`](tools/commentary_rag/)): Vergleich zweier datierter Ausgaben ohne
  Sprachmodell, der Änderungsbericht mit den amtlichen Belegen, die Belegantwort aus geprüften Quellen, die Suche in
  den Kommentaren des BAG, seine API und die Konsolenseite `/change-analyst` ([`apps/tarifguard/`](apps/tarifguard/)).
- Die **agentische Erweiterung**: der begrenzte Belegagent, der über weitere Suchen entscheidet
  ([`evidence_agent.py`](tools/commentary_rag/evidence_agent.py),
  [`agent_search.py`](tools/commentary_rag/agent_search.py)), und sein **Vergleich mit der einfachen Suche**
  ([Nachweis](docs/evidence/2026-12-21-search-ways/README.md)).
- Die **Auswertung gegen die menschliche Referenz** (Z4, Z5): vier Modelle als Prüfer, gemessen an den Urteilen des
  Autors ([`tools/commentary_rag/z4/`](tools/commentary_rag/z4/), [Nachweis](docs/evidence/2026-12-11-z4-primary-run.md)).
- Das getrennte **Experiment zum Fine-Tuning** (LoRA, Z3), nicht Teil des Produkts
  ([`change_extractor.py`](tools/commentary_rag/change_extractor.py),
  [Nachweis](docs/evidence/2026-12-03-z3-change-extractor.md)).
- Der **Versuch mit zwei Agenten** ([`experiments/reason-review/`](experiments/reason-review/README.md)), nicht Teil des
  Produkts: Ein Leser sucht den Grund einer Tarifänderung, ein Gegenleser prüft ihn, ein Mensch entscheidet
  ([Regel der Messung](docs/evidence/2026-12-28-reason-review/rule.md)).
- Der **Versuch «Suche mit Kontextzeile»** ([`experiments/context-search/`](experiments/context-search/README.md)), nicht Teil des
  Produkts: Ein Modell schreibt vor jede Stelle der BAG-Kommentare eine Zeile, und eine Messung mit vorher festgelegter Regel
  vergleicht die Suche mit und ohne diese Zeile ([Nachweis](docs/evidence/2026-12-29-context-search.md)).
- Der datierte Import mehrerer Ausgaben
  ([`manifest.py`](services/ingestion/src/tarifhub_ingest/ingestion/manifest.py)) und der Ausgabenvergleich
  ([`edition_comparison.py`](services/ingestion/src/tarifhub_ingest/ingestion/edition_comparison.py)).
- Der **Dokumentenkorpus**: die Kommentare des BAG zu den Ausgaben der Analysenliste und das Handbuch zur
  Analysenliste. Die Manifeste in [`data/manifests/`](data/manifests/) nennen Quelle und SHA-256 jedes Dokuments; die
  Dokumente selbst liegen nicht im Repository.
- Das ausgeführte **Notebook** ([`notebooks/z6-change-analyst/`](notebooks/z6-change-analyst/README.md)): Kosten,
  Tokens, Latenz, Traces, Z4 und Z5.

## Ordner

Gezählt sind die Dateien dieser Kopie: **neu** (nicht in 530f850), **erweitert** (Dateien kamen hinzu),
**übernommen, angepasst** (nur geändert), **übernommen** (unverändert). Die Zahlen schliessen Vorbereitung und
Wartung ein (Agenten-Einrichtung, CI, Abhängigkeiten); diese Teile zählen nicht als Beitrag. Die Pull Requests und
Nachweise je Schritt stehen in [`docs/agents/cas-ai-engineering.md`](docs/agents/cas-ai-engineering.md).

Im Ordner auf dem GitLab der Hochschule liegen zusätzlich acht Dateien unter `data/raw/bag/al/`: unveränderte Kopien
von sieben Dokumenten des BAG und `QUELLE.md` mit ihrer Herkunft; sie sind Fremdmaterial und hier nicht gezählt.

| Ordner | Einordnung | Dateien | übernommen, unverändert | übernommen, geändert | neu | Zeilen hinzu | Zeilen weg | Inhalt |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `.claude/` | übernommen, angepasst | 4 | 0 | 4 | 0 | 66 | 23 | Agenten-Einrichtung der Entwicklungssitzungen (Vorbereitung und Wartung) |
| `.github/` | erweitert | 5 | 1 | 1 | 3 | 355 | 30 | CI |
| `apps/` | erweitert | 314 | 51 | 32 | 231 | 151457 | 1128 | Konsole TarifGuard und zwei Platzhalter |
| `data/` | neu | 8 | 0 | 0 | 8 | 805 | 0 | datierte Manifeste der BAG-Dokumente mit SHA-256 |
| `db/` | übernommen, angepasst | 3 | 0 | 3 | 0 | 8 | 10 | Datenbankschema |
| `docs/` | erweitert | 1271 | 4 | 2 | 1265 | 1288775 | 65 | Dokumentation der Projektarbeit: Architektur, ADR, Nachweise, Bilder |
| `experiments/` | neu | 87 | 0 | 0 | 87 | 35001 | 0 | Versuch neben dem Produkt: Leser, Gegenleser und Mensch suchen den Grund einer Tarifänderung; ein zweiter Versuch misst die Suche mit einer Kontextzeile |
| `notebooks/` | neu | 175 | 0 | 0 | 175 | 122662 | 0 | ausgeführtes Notebook Z6 mit seinen Eingaben |
| `praesentation/` | neu | 18 | 0 | 0 | 18 | 7646 | 0 |  |
| `scripts/` | erweitert | 4 | 1 | 2 | 1 | 105 | 6 | Startskripte |
| `services/` | erweitert | 157 | 114 | 30 | 13 | 6694 | 237 | Dienste der Plattform |
| `tools/` | erweitert | 427 | 2 | 3 | 422 | 275630 | 3 | Werkzeuge; darin der Change Analyst |
| Dateien im Wurzelverzeichnis | erweitert | 12 | 1 | 6 | 5 | 688 | 146 |  |
| **Summe** | | 2485 | 174 | 83 | 2228 | 1889892 | 1648 | |

## Module unter `tools/`, `services/` und `apps/`

| Modul | Einordnung | Dateien | übernommen, unverändert | übernommen, geändert | neu | Zeilen hinzu | Zeilen weg | Inhalt |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `apps/kassenflow/` | übernommen, angepasst | 16 | 11 | 5 | 0 | 372 | 324 |  |
| `apps/meldepilot/` | übernommen, angepasst | 16 | 11 | 5 | 0 | 372 | 324 |  |
| `apps/tarifguard/` | erweitert | 282 | 29 | 22 | 231 | 150713 | 480 | Konsole; im Projekt die Seite `/change-analyst` |
| `services/ingestion/` | erweitert | 84 | 53 | 19 | 12 | 5430 | 127 | Import und Einfrieren; im Projekt datierter Import mehrerer Ausgaben und Ausgabenvergleich |
| `services/intelligence/` | übernommen, angepasst | 29 | 25 | 4 | 0 | 11 | 11 | TarifIQ, Regelprüfungen ohne Sprachmodell |
| `services/mcp/` | übernommen, angepasst | 10 | 7 | 3 | 0 | 87 | 71 | MCP-Server mit lesenden Werkzeugen |
| `services/serving/` | erweitert | 34 | 29 | 4 | 1 | 1166 | 28 | Lese-API (REST, FHIR R4) mit der semantischen Suche; übernommen: am Code unter `src/` änderte sich nichts, nur an README, Abhängigkeiten (`pyproject.toml`, `uv.lock`) und zwei Testdateien, eine davon neu |
| `tools/bench/` | übernommen, angepasst | 1 | 0 | 1 | 0 | 1 | 1 | Messung der Antwortzeit der semantischen Suche |
| `tools/commentary_rag/` | neu | 395 | 0 | 0 | 395 | 271093 | 0 | Change Analyst: Änderungsbericht, Suche in den BAG-Kommentaren, Belegagent, API, Auswertung |
| `tools/docs_hook.py` | neu | 1 | 0 | 0 | 1 | 96 | 0 |  |
| `tools/docs_navigation.py` | neu | 1 | 0 | 0 | 1 | 456 | 0 |  |
| `tools/drawings/` | neu | 15 | 0 | 0 | 15 | 2108 | 0 |  |
| `tools/embed_diagram_fonts.py` | neu | 1 | 0 | 0 | 1 | 91 | 0 |  |
| `tools/journey_numbers.json` | neu | 1 | 0 | 0 | 1 | 156 | 0 |  |
| `tools/journey_numbers.py` | neu | 1 | 0 | 0 | 1 | 322 | 0 |  |
| `tools/measurement_charts.py` | neu | 1 | 0 | 0 | 1 | 455 | 0 |  |
| `tools/search_eval/` | übernommen, angepasst | 4 | 2 | 2 | 0 | 2 | 2 | Auswertung der semantischen Suche |
| `tools/test_docs_hook.py` | neu | 1 | 0 | 0 | 1 | 162 | 0 |  |
| `tools/test_docs_navigation.py` | neu | 1 | 0 | 0 | 1 | 304 | 0 |  |
| `tools/test_drawings.py` | neu | 1 | 0 | 0 | 1 | 175 | 0 |  |
| `tools/test_embed_diagram_fonts.py` | neu | 1 | 0 | 0 | 1 | 41 | 0 |  |
| `tools/test_journey_numbers.py` | neu | 1 | 0 | 0 | 1 | 113 | 0 |  |
| `tools/test_measurement_charts.py` | neu | 1 | 0 | 0 | 1 | 55 | 0 |  |

## Nicht in diesem Ordner

Das [Repository auf GitHub](https://github.com/erhanuenlue/tarifhub), dessen Startseite hier [`README.md`](README.md) ist, enthält
auch Dateien, die dieser Ordner nicht enthält. «Ohne Namen» zählt Dateien, deren Namen hier nicht ausgeschrieben sind.
Der Ablauf unter `.github/` läuft nur auf GitHub und ruft einige dieser Dateien auf.

| Gruppe | Dateien | Grund | Ort |
|---|---:|---|---|
| Dokumentation und Arbeitsmaterial der Basis | 159 | Gehört zur übernommenen Basis oder führt deren Unterlagen fort; die Projektarbeit steht in eigenen Seiten unter `docs/`. | `docs/` (3), `docs/adr/` (21), `docs/adr/legacy/` (9), `docs/arc42/` (14), `docs/brand/README.md`, `docs/cockpit/` (11), `docs/diagrams/` (9), `docs/evidence/` (5), `docs/img/diagrams/` (11), `docs/method/` (6), `docs/pitch/` (8), `docs/presentation/` (8), `knowledge/` (6), `prompts/` (21), `tools/` (3), `vault/` (19), ohne Namen (4) |
| Skills, Einstellungen und Notizen der Programmieragenten | 46 | Arbeitsmittel der Entwicklungssitzungen, nicht Teil des Produkts. | `.claude/settings.json`, `.claude/skills/` (39), `LEARNINGS.md`, `apps/tarifguard/.claude/agent-memory/` (5) |
| Nachweise früherer Läufe | 8 | Beschreiben Läufe oder Bausteine einer Installation, die am 13. Dezember 2026 entfernt wurde. | `docs/adr/022-locked-image-builds.md`, `docs/evidence/` (7) |
| Hilfsskripte | 13 | Richten die Entwicklungsumgebung ein oder begleiten Sitzungen; weder das Produkt noch ein Test braucht sie. | `.graphifyignore`, `scripts/` (2), `tools/` (3), `tools/hooks/` (5), `tools/shipboard/` (2) |
| Ungenutzte Bilder und Zeichnungen | 71 | Keine Seite dieses Ordners zeigt oder verlinkt sie. | `docs/brand/assets/` (4), `docs/diagrams/` (18), `docs/img/` (4), `docs/img/change-analyst-4700/` (14), `docs/img/change-analyst-import/` (10), `docs/img/change-analyst-search-args/` (3), `docs/img/console/` (7), `docs/img/diagrams/` (11) |
| Werkzeug, das diesen Ordner baut und prüft, mit Tests | 3 | Arbeitet am Repository selbst: baut daraus diesen Ordner und prüft beide. | `tools/` (3) |
| **Summe** | 300 | | |

## Nachprüfen

Aus dem Wurzelverzeichnis eines vollständigen Klons des Repositorys auf GitHub, wo das Werkzeug liegt; der zweite
Befehl gibt die geänderten und neuen Dateien und die Zeilen eines Ordners, hier von `services/mcp/`:

```bash
python3 tools/ffhs_copy.py abgrenzung --check --commit main
git diff --shortstat --no-renames --diff-filter=AM 530f850..main -- services/mcp
```

Die in Zwischenbericht 1 als lokale Kopie genannte Kennung `312e0ef8` ist der Commit `312e0ef8a05b` vom
15. Juli 2026 auf `main`, drei Commits nach 530f850: nur Vorbereitung, kein Beitrag. Die Grenze bleibt 530f850.
