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
- `apps/`: die Konsole TarifGuard. Zwei weitere Apps sind Platzhalter der Basis, nicht Teil der Projektarbeit, und liegen nur im
  Repository auf GitHub;
- `db/`: das Datenbankschema;
- `tools/search_eval/`: die Auswertung der semantischen Suche.

Die semantische Suche und der MCP-Server sind übernommene Basis, auch wo spätere Commits in ihren Ordnern
Wartung oder kleine Ergänzungen zeigen.

## Projektarbeit

- Der **Change Analyst** ([`tools/commentary_rag/`](tools/commentary_rag/)): Vergleich zweier datierter Ausgaben ohne
  Sprachmodell, der Änderungsbericht mit den amtlichen Belegen, die Belegantwort aus geprüften Quellen, die Suche in
  den Kommentaren des BAG, seine API und drei Seiten der Konsole ([`apps/tarifguard/`](apps/tarifguard/)): Hauptseite
  `/change-analyst`, Produktseite `/change-analyst/alle-aenderungen`, Vergleichsseite `/change-analyst/vergleichsarm`.
- Die **Hauptseite** zeigt jeden Schritt der KI-Pipeline: Vorbereitung, Frage und Messung
  ([Nachweis](docs/evidence/2026-12-28-ai-engineering-console.md)).
- Der datierte Import mehrerer Ausgaben
  ([`manifest.py`](services/ingestion/src/tarifhub_ingest/ingestion/manifest.py)) und der Ausgabenvergleich
  ([`edition_comparison.py`](services/ingestion/src/tarifhub_ingest/ingestion/edition_comparison.py)).
- Der **Dokumentenkorpus**: die Kommentare des BAG zu den Ausgaben der Analysenliste und das Handbuch zur
  Analysenliste. Die Manifeste in [`data/manifests/`](data/manifests/) nennen Quelle und SHA-256 jedes Dokuments; die
  Dokumente selbst liegen nicht im Repository auf GitHub; unveränderte Kopien der sieben, die das Produkt liest, liegen
  nur im Ordner auf dem GitLab der Hochschule.
- Der **zweite Leser des Imports** mit Gegenleser, gebaut, gemessen und ausgeschaltet: Der Import liest den Kommentar
  weiterhin mit dem kleinen lokalen LLM ([Nachweis](docs/evidence/2026-12-29-reviewed-reader.md)).
- Die **agentische Erweiterung**: der begrenzte Belegagent, der über weitere Suchen entscheidet
  ([`evidence_agent.py`](tools/commentary_rag/evidence_agent.py),
  [`agent_search.py`](tools/commentary_rag/agent_search.py)), und sein **Vergleich mit der einfachen Suche**
  ([Nachweis](docs/evidence/2026-12-21-search-ways/README.md)).
- Der **Entwurf** eines LLM und seine Prüfungen: Code und zwei Prüfungen durch andere LLM, von denen die zweite nur
  zurückhalten kann ([Architektur, Kapitel 8](docs/architecture/08-crosscutting-concepts.md#what-each-check-stops)).
  Eine **dritte Prüfung**, welche die gefragte Position kennt, ist gebaut und ausgeschaltet: Ihre Messung hatte zu wenige
  Fälle für einen Entscheid ([Nachweis](docs/evidence/2026-12-29-position-check/README.md)).
- Die **Antwort der Produktseite**: Code baut sie aus amtlichen Werten und Sätzen des BAG, die der Autor freigegeben hat,
  ohne LLM ([ADR-037](docs/adr/037-evidence-answer.md)).
- Die **Auswertung gegen die menschliche Referenz** (Z4, Z5): vier Modelle als Prüfer, gemessen an den Urteilen des
  Autors ([`tools/commentary_rag/z4/`](tools/commentary_rag/z4/), [Nachweis](docs/evidence/2026-12-11-z4-primary-run.md)).
  Von den vier erreicht im Dezember eines, `gpt-6.2-astra`, die Schwellen: Kappa 0.69 gegen den Autor, 0.36 gegen eine
  zweite Person, die bei 14 von 20 Antworten gleich urteilte wie er, Kappa 0.45
  ([zweite Beurteilung](docs/evidence/2026-12-26-second-rating/README.md)).
- Das getrennte **Experiment zum Fine-Tuning** (LoRA, Z3), nicht Teil des Produkts
  ([`change_extractor.py`](tools/commentary_rag/change_extractor.py),
  [Nachweis](docs/evidence/2026-12-03-z3-change-extractor.md)).
- Der **Versuch mit zwei Agenten** ([`experiments/reason-review/`](experiments/reason-review/README.md)), nicht Teil des
  Produkts: Ein Leser sucht den Grund einer Tarifänderung, ein Gegenleser prüft ihn, ein Mensch entscheidet
  ([Regel der Messung](docs/evidence/2026-12-28-reason-review/rule.md)).
- Der **Versuch «Suche mit Kontextzeile»** ([`experiments/context-search/`](experiments/context-search/README.md)), nicht Teil des
  Produkts: Ein Modell schreibt vor jede Stelle der BAG-Kommentare eine Zeile, und eine Messung mit vorher festgelegter Regel
  vergleicht die Suche mit und ohne diese Zeile ([Nachweis](docs/evidence/2026-12-29-context-search.md)).
- Das ausgeführte **Notebook der KI-Pipeline** ([`notebooks/ai-pipeline/`](notebooks/ai-pipeline/README.md)): zehn Schritte vom PDF zur
  Antwort am Code des Projekts, mit gespeicherten Ausgaben eines echten Laufs.
- Das ausgeführte **Notebook** ([`notebooks/z6-change-analyst/`](notebooks/z6-change-analyst/README.md)): Kosten,
  Tokens, Latenz, Traces, Z4 und Z5.
- Die **Architektur in zwölf Kapiteln** ([`docs/architecture/`](docs/architecture/README.md)) mit Entscheiden, Nachweisen und
  Bildern.
- Die **Folien** der Schlusspräsentation ([`praesentation/`](praesentation/README.md)) mit Drehbuch, Fragenliste und der
  Quelle jeder Zahl.

## Ordner

Gezählt sind die Dateien dieser Kopie: **neu** (nicht in 530f850), **erweitert** (Dateien kamen hinzu),
**übernommen, angepasst** (nur geändert), **übernommen** (unverändert). Die Zahlen schliessen Vorbereitung und
Wartung ein (Agenten-Einrichtung, CI, Abhängigkeiten); diese Teile zählen nicht als Beitrag. Die Pull Requests und
Nachweise je Schritt stehen in [`docs/agents/cas-ai-engineering.md`](docs/agents/cas-ai-engineering.md).

Im Ordner auf dem GitLab der Hochschule liegen zusätzlich acht Dateien unter `data/raw/bag/al/`: unveränderte Kopien
von sieben Dokumenten des BAG und `QUELLE.md` mit ihrer Herkunft; sie sind Fremdmaterial und hier nicht gezählt.

| Ordner | Einordnung | Dateien | übernommen, unverändert | übernommen, geändert | neu | Zeilen hinzu | Zeilen weg | Inhalt |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `.claude/` | übernommen, angepasst | 4 | 0 | 4 | 0 | 70 | 23 | Agenten-Einrichtung der Entwicklungssitzungen (Vorbereitung und Wartung) |
| `.github/` | erweitert | 5 | 1 | 1 | 3 | 355 | 30 | CI |
| `apps/` | erweitert | 288 | 29 | 22 | 237 | 153158 | 1039 | Konsole TarifGuard |
| `data/` | neu | 8 | 0 | 0 | 8 | 805 | 0 | datierte Manifeste der BAG-Dokumente mit SHA-256 |
| `db/` | übernommen, angepasst | 3 | 0 | 3 | 0 | 8 | 10 | Datenbankschema |
| `docs/` | erweitert | 1403 | 4 | 2 | 1397 | 1399147 | 65 | Dokumentation der Projektarbeit: Architektur in zwölf Kapiteln, Entscheide (ADR), Nachweise, Weg des Projekts und sechs Bilder der AI-Schritte |
| `experiments/` | neu | 89 | 0 | 0 | 89 | 35193 | 0 | Versuch neben dem Produkt: Leser, Gegenleser und Mensch suchen den Grund einer Tarifänderung; ein zweiter Versuch misst die Suche mit einer Kontextzeile |
| `notebooks/` | neu | 175 | 0 | 0 | 175 | 122754 | 0 | zwei ausgeführte Notebooks: die KI-Pipeline Schritt für Schritt und die Auswertung Z6 mit ihren Eingaben |
| `praesentation/` | neu | 18 | 0 | 0 | 18 | 10601 | 0 | Folien der Schlusspräsentation (PDF) mit Quelle, Drehbuch, Fragenliste und der Prüfung jeder Zahl; Farben, Schriften und Wortmarke folgen dem Auftritt der Basis, Inhalt und Zeichnungen sind Projektarbeit |
| `scripts/` | erweitert | 4 | 0 | 3 | 1 | 108 | 8 | Startskripte |
| `services/` | erweitert | 157 | 113 | 31 | 13 | 6725 | 238 | Dienste der Plattform |
| `tools/` | erweitert | 454 | 2 | 3 | 449 | 286456 | 3 | Werkzeuge; darin der Change Analyst |
| Dateien im Wurzelverzeichnis | erweitert | 12 | 1 | 6 | 5 | 918 | 148 | README, Lizenz, Arbeitsregeln der Entwicklungssitzungen, Einstellungen von Git und CI |
| **Summe** | | 2620 | 150 | 75 | 2395 | 2016298 | 1564 | |

## Module unter `tools/`, `services/` und `apps/`

| Modul | Einordnung | Dateien | übernommen, unverändert | übernommen, geändert | neu | Zeilen hinzu | Zeilen weg | Inhalt |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `apps/tarifguard/` | erweitert | 288 | 29 | 22 | 237 | 153158 | 1039 | Konsole; im Projekt die Seiten unter `/change-analyst` |
| `services/ingestion/` | erweitert | 84 | 52 | 20 | 12 | 5461 | 128 | Import und Einfrieren; im Projekt datierter Import mehrerer Ausgaben und Ausgabenvergleich |
| `services/intelligence/` | übernommen, angepasst | 29 | 25 | 4 | 0 | 11 | 11 | TarifIQ, Regelprüfungen ohne Sprachmodell |
| `services/mcp/` | übernommen, angepasst | 10 | 7 | 3 | 0 | 87 | 71 | MCP-Server mit lesenden Werkzeugen |
| `services/serving/` | erweitert | 34 | 29 | 4 | 1 | 1166 | 28 | Lese-API (REST, FHIR R4) mit der semantischen Suche; übernommen: am Code unter `src/` änderte sich nichts, nur an README, Abhängigkeiten (`pyproject.toml`, `uv.lock`) und zwei Testdateien, eine davon neu |
| `tools/bench/` | übernommen, angepasst | 1 | 0 | 1 | 0 | 1 | 1 | Messung der Antwortzeit der semantischen Suche |
| `tools/commentary_rag/` | neu | 424 | 0 | 0 | 424 | 282222 | 0 | Change Analyst: Änderungsbericht, Suche in den BAG-Kommentaren, Belegagent, API, Auswertung |
| `tools/docs_hook.py` | neu | 1 | 0 | 0 | 1 | 99 | 0 | führt diese Prüfung beim Bau der Dokumentationsseite aus |
| `tools/docs_navigation.py` | neu | 1 | 0 | 0 | 1 | 499 | 0 | schreibt die Links zwischen den Seiten der Dokumentation und prüft sie |
| `tools/drawings/` | neu | 17 | 0 | 0 | 17 | 2402 | 0 | zeichnet die sechs Bilder der KI-Schritte und die zwei des Notebooks und vergleicht jede Zahl und jedes Zitat darin mit dem Nachweis; `looked_at.json` hält fest, welche Fassung jemand angesehen hat |
| `tools/journey_numbers.json` | neu | 1 | 0 | 0 | 1 | 156 | 0 | die gezählten Werte dazu |
| `tools/journey_numbers.py` | neu | 1 | 0 | 0 | 1 | 214 | 0 | zählt Pull Requests, Zeilen, Läufe, Issues und Sitzungen des Projekts |
| `tools/search_eval/` | übernommen, angepasst | 4 | 2 | 2 | 0 | 2 | 2 | Auswertung der semantischen Suche |
| `tools/test_docs_hook.py` | neu | 1 | 0 | 0 | 1 | 163 | 0 | Tests dazu |
| `tools/test_docs_navigation.py` | neu | 1 | 0 | 0 | 1 | 324 | 0 | Tests dazu |
| `tools/test_drawings.py` | neu | 1 | 0 | 0 | 1 | 270 | 0 | Tests dazu |
| `tools/test_journey_numbers.py` | neu | 1 | 0 | 0 | 1 | 104 | 0 | Tests dazu |

## Nicht in diesem Ordner

Das [Repository auf GitHub](https://github.com/erhanuenlue/tarifhub), dessen Startseite hier [`README.md`](README.md) ist, enthält
auch Dateien, die dieser Ordner nicht enthält. «Ohne Namen» zählt Dateien, deren Namen hier nicht ausgeschrieben sind.
Der Ablauf unter `.github/` läuft nur auf GitHub und ruft einige dieser Dateien auf.

| Gruppe | Dateien | Grund | Ort |
|---|---:|---|---|
| Seiten, Nachweise und Zeichnungsquellen der Basis | 71 | Gehören zur übernommenen Basis oder führen deren Unterlagen fort; die Projektarbeit steht in eigenen Seiten unter `docs/`. | `docs/summary.md`, `docs/adr/` (21), `docs/adr/legacy/` (9), `docs/arc42/` (14), `docs/brand/README.md`, `docs/diagrams/` (9), `docs/evidence/` (5), `docs/img/diagrams/` (11) |
| Vortrag und Berichte der Basis | 35 | Vortrag, Berichte und Gliederungen zur übernommenen Basis. | `docs/` (2), `docs/cockpit/` (11), `docs/method/` (6), `docs/pitch/` (8), `docs/presentation/` (8) |
| Arbeitsmaterial der Basis | 53 | Aufträge, Notizen und Werkzeuge aus der Arbeit an der Basis; das Produkt braucht nichts davon. | `knowledge/` (6), `prompts/` (21), `tools/` (3), `vault/` (19), ohne Namen (4) |
| Platzhalter der Basis | 32 | Zwei angefangene Apps der Basis, nicht Teil der Projektarbeit; keine Seite der Projektarbeit braucht sie. | `apps/kassenflow/` (16), `apps/meldepilot/` (16) |
| Messplan vom 2. August 2026 | 1 | Vorbereitung und kein Beitrag: Er plant eine Messung der Agenten-Einrichtung, und keine Seite verlinkt ihn. | `docs/method/paired-run-preregistration.md` |
| Skills, Einstellungen und Notizen der Programmieragenten | 46 | Arbeitsmittel der Entwicklungssitzungen, nicht Teil des Produkts. | `.claude/settings.json`, `.claude/skills/` (39), `LEARNINGS.md`, `apps/tarifguard/.claude/agent-memory/` (5) |
| Nachweise früherer Läufe | 8 | Beschreiben Läufe oder Bausteine einer Installation, die am 13. Dezember 2026 entfernt wurde. | `docs/adr/022-locked-image-builds.md`, `docs/evidence/` (7) |
| Hilfsskripte | 13 | Richten die Entwicklungsumgebung ein oder begleiten Sitzungen; weder das Produkt noch ein Test braucht sie. | `.graphifyignore`, `scripts/` (2), `tools/` (3), `tools/hooks/` (5), `tools/shipboard/` (2) |
| Ungenutzte Bilder und Zeichnungen | 76 | Keine Seite dieses Ordners zeigt oder verlinkt sie. | `docs/brand/assets/` (4), `docs/diagrams/` (23), `docs/img/` (4), `docs/img/change-analyst-4700/` (14), `docs/img/change-analyst-import/` (10), `docs/img/change-analyst-search-args/` (3), `docs/img/console/` (7), `docs/img/diagrams/` (11) |
| Werkzeug, das diesen Ordner baut und prüft, mit Tests | 3 | Arbeitet am Repository selbst: baut daraus diesen Ordner und prüft beide. | `tools/` (3) |
| **Summe** | 338 | | |

Kommentare in unverändertem Code der Basis nennen noch einige dieser Dateien. Kein Test, kein Import und kein Befehl,
der in diesem Ordner läuft, liest eine davon.

## Nachprüfen

Aus dem Wurzelverzeichnis eines vollständigen Klons des Repositorys auf GitHub, wo das Werkzeug liegt; der zweite
Befehl gibt die geänderten und neuen Dateien und die Zeilen eines Ordners, hier von `services/mcp/`:

```bash
python3 tools/ffhs_copy.py abgrenzung --check --commit main
git diff --shortstat --no-renames --diff-filter=AM 530f850..main -- services/mcp
```

Die in Zwischenbericht 1 als lokale Kopie genannte Kennung `312e0ef8` ist der Commit `312e0ef8a05b` vom
15. Juli 2026 auf `main`, drei Commits nach 530f850: nur Vorbereitung, kein Beitrag. Die Grenze bleibt 530f850.

Nachweise und Messprotokolle nennen auch Commits, die `main` nicht enthält: Die meisten Pull Requests kamen als ein einziger Commit auf
`main`. Die einzelnen Commits ihrer Branches liegen beim Pull Request auf GitHub, abrufbar mit `git fetch origin
pull/<Nummer>/head`. Der Ordner auf dem GitLab der Hochschule enthält diesen Verlauf nicht.
