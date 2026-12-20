# Abgrenzung: übernommene Basis und Projektarbeit

Diese Datei trennt die **übernommene Basis (Commit 530f850)** von der **Projektarbeit**. Alle Zahlen sind aus git
abgeleitet; `python3 tools/ffhs_copy.py abgrenzung --check` prüft sie, `--write` schreibt die Datei neu.

## Die Grenze

- **Übernommene Basis (Commit 530f850):** der Commit `530f8501a288f8e99cb7480ace326d42bef9a9c8` vom 3. Juli 2026, der bereits
  bewertete Stand. Was dieser Commit enthält, ist übernommen.
- **Projektarbeit:** alle Commits im Bereich `530f850..main`, also alles, was danach auf `main` hinzukam,
  geändert oder gelöscht wurde.
- Die Einordnung je Ordner und Modul folgt allein aus git: **neu** (bei 530f850 keine Datei),
  **erweitert** (Dateien hinzugefügt), **übernommen, angepasst** (nur geändert oder gelöscht),
  **übernommen** (unverändert), **entfernt** (heute keine Datei).
- Die Zahlen schliessen Vorbereitung und Wartung ein (Agenten-Einrichtung, CI, Abhängigkeiten); diese Teile
  zählen nicht als Beitrag. Die Pull Requests und Nachweise je Schritt stehen in `docs/agents/cas-ai-engineering.md`.

## Übernommene Basis

Zur übernommenen Basis gehört die Plattform, wie sie in Commit 530f850 vorliegt:

- Import der Analysenliste aus einer Datei und der Spezialitätenliste, die KI-Zuordnung vor dem Einfrieren
  (`ai_map`), eingefrorene und versionierte Datensätze mit Hash;
- die Lese-API (REST, FHIR R4) mit Stichtag und Versionsvergleich und die regelbasierte Erklärung ohne
  Sprachmodell;
- **die semantische Suche über Tarifdaten**: pgvector mit dem e5-Embedder (`services/serving/`,
  `services/ingestion/`) und ihre Auswertung (`tools/search_eval/`);
- **der MCP-Server** mit lesenden Werkzeugen (`services/mcp/`);
- TarifIQ (`services/intelligence/`), die Konsole TarifGuard (`apps/tarifguard/`) und ADR-001 bis ADR-019.

Die semantische Suche und der MCP-Server sind übernommene Basis, auch wo spätere Commits in ihren Ordnern
Wartung oder kleine Ergänzungen zeigen.

## Projektarbeit

- Der **Change Analyst** (`tools/commentary_rag/`): Vergleich zweier datierter Ausgaben ohne Sprachmodell,
  der Änderungsbericht mit den amtlichen Belegen, die Suche in den Kommentaren des BAG, der begrenzte
  Belegagent, seine API, die Konsolenseite `/change-analyst` (`apps/tarifguard/`) und die Auswertungen.
- Der datierte Import mehrerer Ausgaben und der Ausgabenvergleich in `services/ingestion/`.
- Der **Dokumentenkorpus**: die Kommentare des BAG zu den Ausgaben der Analysenliste und das Handbuch zur
  Analysenliste. Die Manifeste in `data/manifests/` nennen Quelle und SHA-256 jedes Dokuments; die
  Dokumente selbst liegen nicht im Repository.
- Das ausgeführte Notebook in `notebooks/z6-change-analyst/`.

## Ordner

Eine Zeile je Ordner der obersten Ebene; die Summe entspricht `git diff --stat --no-renames 530f850..main`.

| Ordner | Einordnung | Dateien Basis | Dateien jetzt | hinzugefügt | geändert | gelöscht | Zeilen hinzu | Zeilen weg | Inhalt |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| `.claude/` | erweitert | 23 | 44 | 38 | 6 | 17 | 1615 | 708 | Agenten-Einrichtung der Entwicklungssitzungen (Vorbereitung und Wartung) |
| `.github/` | übernommen, angepasst | 2 | 2 | 0 | 1 | 0 | 75 | 17 | CI |
| Ordner der übernommenen Basis | übernommen | 4 | 4 | 0 | 0 | 0 | 0 | 0 |  |
| `apps/` | erweitert | 91 | 195 | 107 | 24 | 3 | 65396 | 780 | Konsole TarifGuard und zwei Platzhalter |
| `data/` | neu | 0 | 8 | 8 | 0 | 0 | 805 | 0 | datierte Manifeste der BAG-Dokumente mit SHA-256 |
| `db/` | übernommen, angepasst | 3 | 3 | 0 | 2 | 0 | 7 | 9 | Datenbankschema |
| `deploy/` | entfernt | 17 | 0 | 0 | 0 | 17 | 0 | 1191 |  |
| `docs/` | erweitert | 147 | 777 | 630 | 45 | 0 | 679704 | 149 | Architekturdokumentation (arc42), ADR, Nachweise, Bilder |
| `knowledge/` | übernommen | 6 | 6 | 0 | 0 | 0 | 0 | 0 |  |
| `notebooks/` | neu | 0 | 133 | 133 | 0 | 0 | 70568 | 0 | ausgeführtes Notebook Z6 mit seinen Eingaben |
| `prompts/` | übernommen | 21 | 21 | 0 | 0 | 0 | 0 | 0 |  |
| `scripts/` | übernommen, angepasst | 5 | 5 | 0 | 2 | 0 | 15 | 6 |  |
| `services/` | erweitert | 148 | 156 | 12 | 27 | 4 | 6076 | 336 | Dienste der Plattform |
| `tools/` | erweitert | 18 | 310 | 292 | 8 | 0 | 199349 | 29 | Werkzeuge; darin der Change Analyst |
| `vault/` | erweitert | 18 | 19 | 1 | 1 | 0 | 22 | 0 |  |
| Dateien im Wurzelverzeichnis | erweitert | 10 | 12 | 3 | 6 | 1 | 490 | 288 |  |
| **Summe** | | 513 | 1695 | 1224 | 122 | 42 | 1024122 | 3513 | |

Dateien im Wurzelverzeichnis heute: `.env.example`, `.gitignore`, `.gitleaks.toml`, `.gitleaksignore`, `.graphifyignore`, `.mcp.json`, `ABGRENZUNG.md`, `AGENTS.md`, `CLAUDE.md`, `LEARNINGS.md`, `LICENSE`, `README.md`.

## Module unter `tools/`, `services/` und `apps/`

| Modul | Einordnung | Dateien Basis | Dateien jetzt | hinzugefügt | geändert | gelöscht | Zeilen hinzu | Zeilen weg | Inhalt |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| `apps/kassenflow/` | übernommen, angepasst | 17 | 16 | 0 | 4 | 1 | 236 | 230 |  |
| `apps/meldepilot/` | übernommen, angepasst | 17 | 16 | 0 | 4 | 1 | 236 | 230 |  |
| `apps/tarifguard/` | erweitert | 57 | 163 | 107 | 16 | 1 | 64924 | 320 | Konsole; im Projekt die Seite `/change-analyst` |
| `services/ingestion/` | erweitert | 73 | 83 | 11 | 18 | 1 | 4939 | 114 | Import und Einfrieren; im Projekt datierter Import mehrerer Ausgaben und Ausgabenvergleich |
| `services/intelligence/` | übernommen, angepasst | 30 | 29 | 0 | 3 | 1 | 10 | 50 | TarifIQ, Regelprüfungen ohne Sprachmodell |
| `services/mcp/` | übernommen, angepasst | 11 | 10 | 0 | 3 | 1 | 86 | 114 | MCP-Server mit lesenden Werkzeugen |
| `services/serving/` | erweitert | 34 | 34 | 1 | 3 | 1 | 1041 | 58 | Lese-API (REST, FHIR R4) mit der semantischen Suche |
| `tools/approval_telegram.py` | übernommen | 1 | 1 | 0 | 0 | 0 | 0 | 0 |  |
| `tools/bench/` | übernommen | 1 | 1 | 0 | 0 | 0 | 0 | 0 |  |
| `tools/cas_baseline.json` | übernommen, angepasst | 1 | 1 | 0 | 1 | 0 | 0 | 3 |  |
| `tools/cas_check.py` | übernommen, angepasst | 1 | 1 | 0 | 1 | 0 | 1 | 3 |  |
| `tools/commentary_rag/` | neu | 0 | 289 | 289 | 0 | 0 | 197377 | 0 | Change Analyst: Änderungsbericht, Suche in den BAG-Kommentaren, Belegagent, API, Auswertung |
| `tools/curate.sh` | übernommen, angepasst | 1 | 1 | 0 | 1 | 0 | 2 | 2 |  |
| `tools/ffhs_copy.py` | neu | 0 | 1 | 1 | 0 | 0 | 1325 | 0 | baut und prüft die Kopie für FFHS-GitLab |
| `tools/hooks/` | übernommen | 5 | 5 | 0 | 0 | 0 | 0 | 0 |  |
| `tools/loop.sh` | übernommen, angepasst | 1 | 1 | 0 | 1 | 0 | 1 | 1 |  |
| `tools/search_eval/` | übernommen, angepasst | 4 | 4 | 0 | 2 | 0 | 2 | 2 | Auswertung der semantischen Suche |
| `tools/shipboard/` | übernommen, angepasst | 2 | 2 | 0 | 1 | 0 | 4 | 4 |  |
| `tools/submission_check.py` | neu | 0 | 1 | 1 | 0 | 0 | 105 | 0 | prüft das Repository auf veraltete Aussagen |
| `tools/switch_model.sh` | übernommen, angepasst | 1 | 1 | 0 | 1 | 0 | 15 | 14 |  |
| `tools/test_ffhs_copy.py` | neu | 0 | 1 | 1 | 0 | 0 | 517 | 0 | Tests dazu |

## Nachprüfen

Aus dem Wurzelverzeichnis eines vollständigen Klons:

```bash
git diff --stat --no-renames 530f850..main | tail -n 1
git ls-tree -r --name-only 530f850 | wc -l
python3 tools/ffhs_copy.py abgrenzung --check --commit main
```

Die erste Zeile gibt die Summe der Tabelle «Ordner» (geänderte Dateien, Zeilen hinzu, Zeilen weg), die
zweite die Dateien der Basis, die dritte vergleicht diese Datei mit git.

Die in Zwischenbericht 1 als lokale Kopie genannte Kennung `312e0ef8` ist der Commit `312e0ef8a05b` vom
15. Juli 2026 auf `main`, drei Commits nach 530f850: die Vorbereitung aus PR #49 (Anweisungsdateien, ADR-020)
und zwei Journal-Commits. Er liegt im Bereich der Projektarbeit, enthält aber keinen Beitrag; die Grenze dieser
Datei bleibt 530f850.
