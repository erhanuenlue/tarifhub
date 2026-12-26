# Lokale Läufe und CI: Befehl, Revision, Datum, Ergebnis

Alle Läufe am 20. Dezember 2026, Zeiten in MEZ. «Lokal» heisst: ein Rechner (macOS), nicht CI. Befehle so, wie sie liefen;
`<venv>` ist die virtuelle Umgebung der Sitzung (`UV_PROJECT_ENVIRONMENT`), `<out>` ein Ordner ausserhalb des Repositories.
`RUN` steht für `UV_PROJECT_ENVIRONMENT=<venv> uv run --project services/ingestion --frozen --no-sync python`. Die Zeit ist die
Zeit, zu der das Protokoll geschrieben wurde (Ende des Laufs), wo nicht anders vermerkt. Ein Exit-Code steht nur dort, wo das
Protokoll ihn enthält.

## 1. Korrekturrunde, rot und grün (lokal)

| Lauf | Befehl | Code | Zeit | Ergebniszeile | Protokoll |
|---|---|---|---|---|---|
| R1 | `RUN -m pytest tools/commentary_rag/test_model_step_limit.py -q -p no:cacheprovider` | `a913cad0`, Testdatei mit den drei neuen Tests (fünf Tests) | 14:25 | `3 failed, 2 passed, 1 warning in 3.23s` | `red-python.txt` |
| R2 | `cd apps/tarifguard && npx vitest run tests/unit/agent-search.test.tsx tests/unit/evidence-order.test.tsx` | `a913cad0`, die neuen Fälle in beiden Testdateien | 14:25 | `Tests  4 failed \| 30 passed (34)` | `red-console.txt` |
| G3 | wie R2 | Arbeitsbaum mit der Korrektur | 14:26 | `Tests  34 passed (34)` | `green-console.txt` |
| G1 | wie R1 | Arbeitsbaum mit der Korrektur | 14:28 | `1 failed, 4 passed, 1 warning in 3.43s` (die Erwartung eines eigenen Tests an die alte Pin-Zeile, danach angepasst) | `green-python-1.txt` |
| G2 | `RUN -m pytest tools/commentary_rag/test_model_step_limit.py tools/commentary_rag/test_agent_search.py tools/commentary_rag/test_evidence_order.py tools/commentary_rag/test_agent_route.py tools/commentary_rag/test_analyst_api.py -q -p no:cacheprovider` | Arbeitsbaum mit der Korrektur | 14:30 | `157 passed, 1 warning in 34.18s` | `green-python-2.txt` |
| H1 | `RUN six_hashes.py <Worktree von a913cad0>` und `RUN six_hashes.py .` | `a913cad0` und Arbeitsbaum mit der Korrektur | 14:31 | beide Dateien gleich (`cmp`) | `six-before.txt`, `six-after.txt` |
| H2 | `RUN tools/commentary_rag/decision_export.py export --write <out>/before`, später `--write <out>/after` | `a913cad0` (14:20) und Arbeitsbaum mit der Korrektur (14:32) | 14:32 | vier Digests gleich | `digests.txt` |

Der Arbeitsbaum mit der Korrektur wurde um 14:33 als `f3018137` und `5d8a0ca6` committet. Der sechste Test von
`test_model_step_limit.py` (zwei Grenzen in einem Buch) kam nach G2 dazu; Lauf P1 enthält ihn.

## 2. Letzte volle Läufe vor dem Kopf `7f391dbc` (lokal)

Code: Stand `5d8a0ca6`; `7f391dbc` ändert nur `docs/evidence/2026-12-20-agent-live/README.md`.

| Lauf | Befehl | Zeit | Ergebniszeilen |
|---|---|---|---|
| P1 | `RUN -m pytest tools/commentary_rag -q -p no:cacheprovider --junitxml=<out>/commentary-3.xml` | Start 14:33:23, Ende 14:42 | `4672 passed, 6 warnings in 556.64s (0:09:16)`, `exit 0`; JUnit: 4672 Tests, 0 failures, 0 errors, 0 skipped, darin 6 aus `test_model_step_limit.py` |
| K1 | `cd apps/tarifguard && npm run lint` | 14:33 | `✔ No ESLint warnings or errors` |
| K2 | `cd apps/tarifguard && npm run build` | 14:33 | `✓ Compiled successfully in 1658ms` |
| K3 | `cd apps/tarifguard && npm test` (`vitest run && playwright test`) | 14:38 | `Test Files  28 passed (28)`, `Tests  320 passed (320)`, `1 skipped`, `142 passed (4.9m)` |
| D1 | `mkdocs build -f docs/mkdocs.yml --strict -d <out>/site` | 14:38, Arbeitsbaum kurz vor dem Commit `7f391dbc` | `Documentation built in 4.83 seconds` |
| D2 | `python3 tools/cas_check.py --ci` | 14:38 | `CAS structural floor · Block 3 · 59/59 elements present · 0 not yet due` |

## 3. CI derselben Revision (unabhängig)

[Lauf 50632780426](https://github.com/erhanuenlue/tarifhub/actions/runs/50632780426), Ereignis `pull_request`, Kopf
`7f391dbc`, alle acht Prüfungen bestanden. GitHub prüft dabei `refs/remotes/pull/224/merge`, den Merge des Kopfs mit dem `main`
dieses Moments: Commit `77efa6b9`, darin #225 (`ed85e830`, gemergt 13:41 UTC, CI-Start 13:43 UTC). Ergebniszeilen aus den
Protokollen der Jobs:

| Job | Ergebniszeilen |
|---|---|
| commentary-rag | `4712 passed, 6 warnings in 449.74s (0:07:29)`; `4712 pilot tests ran, 0 skipped` |
| console | `✔ No ESLint warnings or errors`; `Test Files  28 passed (28)`; `Tests  320 passed (320)`; Playwright `Running 143 tests using 1 worker`, `28 skipped`, `115 passed (6.0m)` |
| docs | `Documentation built in 4.47 seconds` |
| structure-floor | `CAS structural floor · Block 3 · 59/59 elements present · 0 not yet due` |
| security | gitleaks `no leaks found` |
| python, python-parity, cockpit | bestanden |

Unterschiede zu Abschnitt 2: CI lief 40 Python-Tests mehr, alle aus #225 (`test_handbook_passages` 13, `test_passage_index` 24
mehr, `test_run_index_eval` 3 mehr); sonst gleiche Zahlen je Datei. Playwright übersprang in CI 28 Tests (27 Kontrollen in
`e2e/original-page-control.spec.ts` und die Bildschirmfotos für arc42 in `e2e/smoke.spec.ts`), lokal einen (die Bildschirmfotos).

## 4. Diese Runde: Korrektur-Commit auf `7f391dbc` (lokal)

| Lauf | Befehl | Code | Zeit | Ergebniszeilen |
|---|---|---|---|---|
| C1 | `git worktree add --detach <out>/old a913cad0`, die committete `test_model_step_limit.py` hineinkopiert, dort `RUN -m pytest tools/commentary_rag/test_model_step_limit.py -q -p no:cacheprovider` | `a913cad0` mit der Testdatei von `7f391dbc` | 15:49 | `5 failed, 1 passed, 1 warning in 3.64s`; gescheitert: `test_without_model_steps_the_comparison_run_is_admitted_as_before`, `test_after_a_restart_with_a_raised_limit_no_step_reserves_beside_books_kept_under_the_old_one`, `test_a_comparison_refused_under_a_wrong_limit_leaves_the_route_open_under_the_right_one`, `test_on_the_free_route_the_comparison_reads_the_step_ledgers_only_once_a_step_has_written`, `test_books_that_carry_two_limits_admit_nothing_under_either` |
| C2 | `RUN docs/evidence/2026-12-20-agent-live/proof/six_hashes.py .`, dann `diff` gegen `six-before.txt` | Arbeitsbaum dieses Commits | 15:53 | `diff` leer |
| C3 | `RUN tools/commentary_rag/decision_export.py export --write <out>/exports`, dann `shasum -a 256` | Arbeitsbaum dieses Commits | 15:53 | vier Digests wie in `digests.txt`, Spalte «jetzt» |
| C4 | `mkdocs build -f docs/mkdocs.yml --strict -d <out>/site` | Arbeitsbaum dieses Commits | 15:57 | `mkdocs exit 0`, `Documentation built in 4.81 seconds` |
| C5 | `python3 tools/cas_check.py --ci` | Arbeitsbaum dieses Commits | 15:57 | `cas_check exit 0`, `CAS structural floor · Block 3 · 59/59 elements present · 0 not yet due` |
| C6 | `uvx ruff check --config services/ingestion/pyproject.toml docs/evidence/2026-12-20-agent-live/proof/six_hashes.py` | Arbeitsbaum dieses Commits | 15:57 | `All checks passed!` |
| C7 | gitleaks 8.30.1: `gitleaks dir <Pfad> --config .gitleaks.toml --gitleaks-ignore-path .gitleaksignore` für `proof/`, die Seite und `AgentSearchView.tsx` | Arbeitsbaum dieses Commits | 15:58 | dreimal `no leaks found` |
| C8 | `cd apps/tarifguard && npm ci && npm run lint && npm run build && npm test` | Arbeitsbaum dieses Commits | 15:57 bis 16:03 | `npm ci exit 0`, `lint exit 0`, `build exit 0`, `test exit 0`; `Test Files  28 passed (28)`, `Tests  320 passed (320)`, `1 skipped`, `142 passed (4.9m)` |

Nach dem Commit `482968ef` und dem Merge von `main` (`39821915`, #225), lokal:

| Lauf | Befehl | Code | Zeit | Ergebniszeilen |
|---|---|---|---|---|
| C9 | wie C2 und C3 | `482968ef` | 16:04 | sechs Hashes gleich `six-before.txt`; vier Digests gleich der Basis «new» |
| C10 | wie C2 und C3 | `39821915` | 16:05 | sechs Hashes gleich `six-before.txt`; vier Digests gleich der Basis «new» |
| C12 | wie C4, C5 und C7, nach der Korrektur der Nachprüfung | Arbeitsbaum auf `39821915` | 16:25 | `mkdocs exit 0`, `cas_check exit 0`, gitleaks `no leaks found` |
| C11 | `RUN -m pytest tools/commentary_rag/test_model_step_limit.py tools/commentary_rag/test_agent_search.py tools/commentary_rag/test_evidence_order.py tools/commentary_rag/test_agent_route.py tools/commentary_rag/test_analyst_api.py tools/commentary_rag/test_handbook_passages.py tools/commentary_rag/test_passage_index.py -q -p no:cacheprovider` | `39821915` | 16:05 | `220 passed, 1 warning in 37.80s` |

Nicht gelaufen in dieser Runde: die volle Python-Suite. Kein Python-Modul unter `tools/` oder `services/` hat sich geändert;
`proof/six_hashes.py` liegt unter `docs/` und gehört zu keiner Suite. Den CI-Lauf dieses Commits nennen der PR-Text und der
Schlussbericht.

*Nachtrag vom 26. Dezember 2026, aus dem PR-Text:* Der Commit dieser Runde ist `b06688db`. Sein CI-Lauf 50643623328 bestand alle acht Prüfungen: 4712 Tests der Kommentar-Suite, in der Konsole 320 Tests mit
Vitest und 115 mit Playwright, dort 28 übersprungen.
