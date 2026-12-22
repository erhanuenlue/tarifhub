# Abgrenzung: übernommene Basis und Projektarbeit

Diese Datei trennt die **übernommene Basis (Commit 530f850)** von der **Projektarbeit**. Die Zahlen sind aus git
abgeleitet; `python3 tools/ffhs_copy.py abgrenzung --check` prüft sie, `--write` schreibt die Datei neu.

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

| Ordner | Einordnung | Dateien | übernommen, unverändert | übernommen, geändert | neu | Zeilen hinzu | Zeilen weg | Inhalt |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `.claude/` | übernommen, angepasst | 5 | 0 | 5 | 0 | 161 | 169 | Agenten-Einrichtung der Entwicklungssitzungen (Vorbereitung und Wartung) |
| `.github/` | übernommen, angepasst | 2 | 1 | 1 | 0 | 99 | 17 | CI |
| `apps/` | erweitert | 215 | 62 | 26 | 127 | 77567 | 674 | Konsole TarifGuard und zwei Platzhalter |
| `data/` | neu | 8 | 0 | 0 | 8 | 805 | 0 | datierte Manifeste der BAG-Dokumente mit SHA-256 |
| `db/` | übernommen, angepasst | 3 | 1 | 2 | 0 | 7 | 9 | Datenbankschema |
| `docs/` | erweitert | 814 | 38 | 6 | 770 | 764588 | 27 | Dokumentation der Projektarbeit: Architektur, ADR, Nachweise, Bilder |
| `notebooks/` | neu | 154 | 0 | 0 | 154 | 111156 | 0 | ausgeführtes Notebook Z6 mit seinen Eingaben |
| `scripts/` | erweitert | 6 | 3 | 2 | 1 | 105 | 6 | Startskripte |
| `services/` | erweitert | 156 | 117 | 27 | 12 | 6076 | 167 | Dienste der Plattform |
| `tools/` | erweitert | 321 | 10 | 5 | 306 | 205983 | 21 | Werkzeuge; darin der Change Analyst |
| Dateien im Wurzelverzeichnis | erweitert | 13 | 3 | 6 | 4 | 542 | 143 |  |
| **Summe** | | 1697 | 235 | 80 | 1382 | 1167089 | 1233 | |

## Module unter `tools/`, `services/` und `apps/`

| Modul | Einordnung | Dateien | übernommen, unverändert | übernommen, geändert | neu | Zeilen hinzu | Zeilen weg | Inhalt |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `apps/kassenflow/` | übernommen, angepasst | 16 | 12 | 4 | 0 | 236 | 192 |  |
| `apps/meldepilot/` | übernommen, angepasst | 16 | 12 | 4 | 0 | 236 | 192 |  |
| `apps/tarifguard/` | erweitert | 183 | 38 | 18 | 127 | 77095 | 290 | Konsole; im Projekt die Seite `/change-analyst` |
| `services/ingestion/` | erweitert | 83 | 54 | 18 | 11 | 4939 | 66 | Import und Einfrieren; im Projekt datierter Import mehrerer Ausgaben und Ausgabenvergleich |
| `services/intelligence/` | übernommen, angepasst | 29 | 26 | 3 | 0 | 10 | 10 | TarifIQ, Regelprüfungen ohne Sprachmodell |
| `services/mcp/` | übernommen, angepasst | 10 | 7 | 3 | 0 | 86 | 71 | MCP-Server mit lesenden Werkzeugen |
| `services/serving/` | erweitert | 34 | 30 | 3 | 1 | 1041 | 20 | Lese-API (REST, FHIR R4) mit der semantischen Suche |
| `tools/approval_telegram.py` | übernommen | 1 | 1 | 0 | 0 | 0 | 0 |  |
| `tools/bench/` | übernommen | 1 | 1 | 0 | 0 | 0 | 0 | Messung der Antwortzeit der semantischen Suche |
| `tools/commentary_rag/` | neu | 303 | 0 | 0 | 303 | 202759 | 0 | Change Analyst: Änderungsbericht, Suche in den BAG-Kommentaren, Belegagent, API, Auswertung |
| `tools/ffhs_copy.py` | neu | 1 | 0 | 0 | 1 | 1829 | 0 | baut und prüft diese Kopie |
| `tools/hooks/` | übernommen | 5 | 5 | 0 | 0 | 0 | 0 |  |
| `tools/loop.sh` | übernommen, angepasst | 1 | 0 | 1 | 0 | 1 | 1 |  |
| `tools/search_eval/` | übernommen, angepasst | 4 | 2 | 2 | 0 | 2 | 2 | Auswertung der semantischen Suche |
| `tools/shipboard/` | übernommen, angepasst | 2 | 1 | 1 | 0 | 4 | 4 |  |
| `tools/submission_check.py` | neu | 1 | 0 | 0 | 1 | 241 | 0 | prüft das Repository auf veraltete Aussagen |
| `tools/switch_model.sh` | übernommen, angepasst | 1 | 0 | 1 | 0 | 15 | 14 |  |
| `tools/test_ffhs_copy.py` | neu | 1 | 0 | 0 | 1 | 1132 | 0 | Tests dazu |

## Nachprüfen

Aus dem Wurzelverzeichnis eines vollständigen Klons; der zweite Befehl gibt die geänderten und neuen Dateien und
die Zeilen eines Ordners, hier von `services/mcp/`:

```bash
python3 tools/ffhs_copy.py abgrenzung --check --commit main
git diff --shortstat --no-renames --diff-filter=AM 530f850..main -- services/mcp
```

Die in Zwischenbericht 1 als lokale Kopie genannte Kennung `312e0ef8` ist der Commit `312e0ef8a05b` vom
15. Juli 2026 auf `main`, drei Commits nach 530f850: nur Vorbereitung, kein Beitrag. Die Grenze bleibt 530f850.
