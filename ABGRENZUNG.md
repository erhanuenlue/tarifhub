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
| `.claude/` | übernommen, angepasst | 4 | 0 | 4 | 0 | 63 | 21 | Agenten-Einrichtung der Entwicklungssitzungen (Vorbereitung und Wartung) |
| `.github/` | übernommen, angepasst | 2 | 1 | 1 | 0 | 217 | 30 | CI |
| `apps/` | erweitert | 267 | 52 | 31 | 184 | 143618 | 1125 | Konsole TarifGuard und zwei Platzhalter |
| `data/` | neu | 8 | 0 | 0 | 8 | 805 | 0 | datierte Manifeste der BAG-Dokumente mit SHA-256 |
| `db/` | übernommen, angepasst | 3 | 0 | 3 | 0 | 8 | 10 | Datenbankschema |
| `docs/` | erweitert | 1044 | 4 | 2 | 1038 | 1244186 | 22 | Dokumentation der Projektarbeit: Architektur, ADR, Nachweise, Bilder |
| `notebooks/` | neu | 149 | 0 | 0 | 149 | 113429 | 0 | ausgeführtes Notebook Z6 mit seinen Eingaben |
| `scripts/` | erweitert | 4 | 1 | 2 | 1 | 105 | 6 | Startskripte |
| `services/` | erweitert | 157 | 114 | 30 | 13 | 6694 | 237 | Dienste der Plattform |
| `tools/` | erweitert | 390 | 2 | 3 | 385 | 266188 | 3 | Werkzeuge; darin der Change Analyst |
| Dateien im Wurzelverzeichnis | erweitert | 11 | 1 | 6 | 4 | 606 | 143 |  |
| **Summe** | | 2039 | 175 | 82 | 1782 | 1775919 | 1597 | |

## Module unter `tools/`, `services/` und `apps/`

| Modul | Einordnung | Dateien | übernommen, unverändert | übernommen, geändert | neu | Zeilen hinzu | Zeilen weg | Inhalt |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `apps/kassenflow/` | übernommen, angepasst | 16 | 11 | 5 | 0 | 372 | 324 |  |
| `apps/meldepilot/` | übernommen, angepasst | 16 | 11 | 5 | 0 | 372 | 324 |  |
| `apps/tarifguard/` | erweitert | 235 | 30 | 21 | 184 | 142874 | 477 | Konsole; im Projekt die Seite `/change-analyst` |
| `services/ingestion/` | erweitert | 84 | 53 | 19 | 12 | 5430 | 127 | Import und Einfrieren; im Projekt datierter Import mehrerer Ausgaben und Ausgabenvergleich |
| `services/intelligence/` | übernommen, angepasst | 29 | 25 | 4 | 0 | 11 | 11 | TarifIQ, Regelprüfungen ohne Sprachmodell |
| `services/mcp/` | übernommen, angepasst | 10 | 7 | 3 | 0 | 87 | 71 | MCP-Server mit lesenden Werkzeugen |
| `services/serving/` | erweitert | 34 | 29 | 4 | 1 | 1166 | 28 | Lese-API (REST, FHIR R4) mit der semantischen Suche; übernommen: am Code unter `src/` änderte sich nichts, nur an README, Abhängigkeiten (`pyproject.toml`, `uv.lock`) und zwei Testdateien, eine davon neu |
| `tools/bench/` | übernommen, angepasst | 1 | 0 | 1 | 0 | 1 | 1 | Messung der Antwortzeit der semantischen Suche |
| `tools/commentary_rag/` | neu | 385 | 0 | 0 | 385 | 266185 | 0 | Change Analyst: Änderungsbericht, Suche in den BAG-Kommentaren, Belegagent, API, Auswertung |
| `tools/search_eval/` | übernommen, angepasst | 4 | 2 | 2 | 0 | 2 | 2 | Auswertung der semantischen Suche |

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
