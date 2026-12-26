# Change Analyst, the demo question on Claude Opus 5.5: run times, the search decision and the check on 4700.00

Record of 2026-12-13, a measurement for the demo runbook (#137). The question is the single position
4700.00 (editions 2026-01-01 to 2026-07-01, on the persisted comparison of the July 2026 edition), asked
through the unchanged Claude route of the Change Analyst: eight paid runs (one throwaway, five recorded, two
of the three-position control), then five free runs of the local offline option on the same question.

**The premise.**

- Erhan decided on 2026-12-12 that the agent's live and main path is the Claude API with `claude-opus-5-5`
  in the configuration the evaluation used (`generation.Config()`, effort `max`; `evidence_agent.py` accepts
  only the model name as a deviation), and that the demo is not made faster. Local Qwen3-4B stays a
  documented offline option.
- The demo is meant to show a live question whose search decision is the agent's, with the original source,
  plus labelled stored comparison runs.
- Nine Claude runs existed, all of 2026-12-02 on older code, on two or three positions and never on 4700.00
  alone (record of 2026-12-02): the model searched once in all nine, wall
  time 129 to 307 s (median 285 s), the check against the brief ended `contradicted` in three, and two runs
  ended at the 32,000-token cap with no answer (both in `search_only` mode, which the console cannot send).
- Unknown until today: whether Claude searches on 4700.00 alone, how long it takes now, and whether the check
  passes after the control-answer fix (record of 2026-12-13).
- Erhan approved the paid calls of this measurement on 2026-12-13 without a fixed maximum of runs.

**What this shows and what it does not.** It shows, for one question on one machine on one afternoon, how
often the model decided to search, how long a run took and where the seconds went, how the run ended and what
the check against the brief did with every statement. Five runs are not a rate: read "3 of 5" as three of
these five. The runs went to the API directly; the console's proxy in front of it was not timed. No code
changed, and no other model, effort level, `max_tokens` value or fast mode was measured.

## Environment

| | |
|---|---|
| Code | `main` at `5068b45` (2026-12-13T12:59:23+01:00), unchanged working tree; every run below used it |
| Machine | Apple M1 Pro, 32 GB, macOS 15.8.3; no other build, test, container or model run beside a timed run |
| Service | native start of `docs/agents/change-analyst.md`, Python 3.13.12, `anthropic` 0.109.1 (`services/ingestion/uv.lock`), API on 127.0.0.1:8097 |
| Databases | two fresh SQLite files: tariff records and the store (comparison, briefs, passage index) |
| Comparison | `ba88b315d10f93f931034e39fb7e7223613bc0d27e118b9915040d8f6b230f2d`, 2026-01-01 to 2026-07-01, persisted by import job `imp-20261213T145001Z-e8a8a390` |
| Claude configuration | `TARIFHUB_ANALYST_PROVIDER=claude`: `claude-opus-5-5`, adaptive thinking, effort `max`, `max_tokens` 32,000, at most three generation calls and two searches, `evidence` `brief`, `TARIFHUB_ANALYST_LIMIT_USD=300` |
| Local configuration | `TARIFHUB_ANALYST_PROVIDER=local`: `qwen3:4b-instruct-2507-q4_K_M` in host-native Ollama 0.40.10 (Metal, 100 % GPU), `num_ctx` 16,384, schema hint `schema` |

**The route to the comparison.** The native import of the documented steps, on this checkout, with no key in
the process: provisioning (8 originals downloaded, the January edition imported) took 7.7 s, the import of
the July edition 2 min 4 s (records 1.1 s, comparison 1.5 s, index 4.2 s, briefs 10.8 s, the section reading
by the local model 71.7 s in 10 calls, reasons 0.3 s). One comparison served every run of this page. No
volume of a running installation was touched.

## The API documentation, checked before the first paid call

Read on 2026-12-13 from the Anthropic documentation (each page fetched as Markdown, the page URL plus `.md`),
without a key, and compared with what the Claude route sends. Every page could be fetched. No row deviates in
a way that would make a call fail or cost differently; all 16 paid calls of this page were accepted and
settled on their reported usage.

| Item | What the code sends | What the page says (retrieved 2026-12-13) | Match |
|---|---|---|---|
| Base URL | `https://api.anthropic.com` (`generation.py:38`, passed to the client in `:142`) | "The Claude API is a RESTful API at `https://api.anthropic.com`" (<https://platform.claude.com/docs/en/api/overview>) | yes |
| `x-api-key` | set by the SDK from the key `analyst_api.py:1417` reads (`anthropic` 0.109.1, `_client.py:341`) | "`x-api-key`: A Developer API key. Legacy fallback for `Authorization`."; `Authorization` is required "unless `x-api-key` is set" (same page) | yes (accepted; the page names `Authorization` first) |
| `anthropic-version` | `2023-06-01`, the default of `anthropic` 0.109.1 (`_client.py:362`); the route does not override it | the header is required; the version history lists `2026-10-21`, `2023-06-01` and `2023-01-01` and recommends the latest (<https://platform.claude.com/docs/en/api/versioning>) | yes (a listed version, not the latest) |
| `anthropic-workspace-id` | not sent, WH pending (`generation.py:141` sends it only when a workspace is given, `analyst_api.py:1434` gives none) | required "With a Developer API key scoped to the organization" (<https://platform.claude.com/docs/en/api/overview>) | not sent; no call of this page was refused for it |
| Model | `claude-opus-5-5` (`generation.py:37`) | Claude API ID `claude-opus-5-5` (<https://platform.claude.com/docs/en/about-claude/models/overview>); "claude-opus-5-5, Active, N/A, Not sooner than September 22, 2027" (<https://platform.claude.com/docs/en/about-claude/model-deprecations>) | yes (active, no retirement before 9 January 2027) |
| `max_tokens` with thinking | `32000` with `thinking: {"type": "adaptive"}` (`generation.py:93`, `:158`, `:161`) | "The maximum number of tokens to generate before stopping" (<https://platform.claude.com/docs/en/api/messages/create>); at `xhigh` or `max` "set a large `max_tokens`. It's a hard limit on total output (thinking plus response text)" (<https://platform.claude.com/docs/en/build-with-claude/effort>); Opus 5.5 allows 128K | yes (valid; see Findings for the cap) |
| `output_config.effort` | `max` (`generation.py:92`, `:162`) | "Valid values are `low`, `medium`, `high`, `xhigh`, or `max`" (create page); `max` is available on Claude Opus 5.5, whose default is `medium` (effort page) | yes |
| `output_config.format` | `{"type": "json_schema", "schema": ANSWER_SCHEMA}` (`generation.py:163`) | "The request carries the schema in `output_config.format` with `type: "json_schema"`" (<https://platform.claude.com/docs/en/build-with-claude/structured-outputs>) | yes |
| `tool_choice` | `{"type": "auto", "disable_parallel_tool_use": true}` while a search is allowed, else `{"type": "none"}`; the tool is `strict` (`evidence_agent.py:1234`, `:830`) | `auto` with optional `disable_parallel_tool_use` and `none` are listed (create page); on Claude Opus 5.5 "`any` and `tool` return a 400 error" (<https://platform.claude.com/docs/en/agents-and-tools/tool-use/implement-tool-use>); neither is sent | yes |
| Token counting | `messages.count_tokens` with the request body without `max_tokens` (`evidence_agent.py:1245`) | "POST `/v1/messages/count_tokens`", parameters `model`, `messages`, `system`, `thinking`, `tools`, `tool_choice`, `output_config`, response `input_tokens` (<https://platform.claude.com/docs/en/api/messages/count_tokens>); "The token count is an **estimate**", "free to use" (<https://platform.claude.com/docs/en/build-with-claude/token-counting>) | yes (in all 16 calls the counted input equalled the billed input) |
| `temperature`, `top_p`, `top_k` | none is sent (`generation.py:156` to `:164`, `evidence_agent.py:1233`) | under `2026-10-21`: "The `temperature`, `top_p`, and `top_k` request parameters are removed. A request that sends any of them returns a 400 error on every model." (versioning page) | yes |
| Stop reasons | `STOP_REASONS` (`evidence_agent.py:176`): `end_turn`, `tool_use`, `max_tokens`, `stop_sequence`, `pause_turn`, `refusal`, `model_context_window_exceeded` | the same seven values (create page, `stop_reason`) | yes |
| `usage` fields priced | `input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`, `cache_creation.ephemeral_1h_input_tokens`, `output_tokens_details.thinking_tokens`, `service_tier`, `inference_geo`, `server_tool_use` (`evidence_agent.py:604` to `:643`) | all are fields of `usage`; "`output_tokens` remains the inclusive, authoritative total used for billing" (create page) | yes |
| Prices | USD 4 input, 5 and 8 cache write, 0.20 cache read, 20 output per million tokens, times 1.1 for US inference (`pricing.json`, read 2026-11-14) | "Claude Opus 5.5: $4 / MTok, $5 / MTok, $8 / MTok, $0.20 / MTok, $20 / MTok"; "`inference_geo: "us"` applies a 1.1x pricing multiplier" (<https://platform.claude.com/docs/en/about-claude/pricing>) | yes |

## The start procedure

Run from the repository root, on a machine that does nothing else. The blocks are the commands that produced
the runs below. The key is loaded from the main checkout's environment file by `uv run --env-file` and is
never shown; `env -u ANTHROPIC_API_KEY` keeps a key exported in the shell from masking the file. Variables
set in the shell win over the file, so the block sets every variable the service reads.

1. The folders and both databases, then the provisioning (no key, about 8 s when the caches are warm):

```bash
export W="${TMPDIR:-/tmp}/tarifhub-demo-claude" V="${TMPDIR:-/tmp}/tarifhub-venv-demo-claude"
export TARIFHUB_DB_URL="sqlite:///$W/al.db" TARIFHUB_ANALYST_STORE_URL="sqlite:///$W/store.db"
export TARIFHUB_ANALYST_MANIFEST="$PWD/data/manifests/bag-al.json" TARIFHUB_ANALYST_CACHE="$W/cache"
export OTEL_EXPORTER_OTLP_ENDPOINT= UV_PROJECT_ENVIRONMENT="$V"
MAIN="$(git worktree list | head -1 | awk '{print $1}')"
mkdir -p "$W"
env -u ANTHROPIC_API_KEY uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python tools/commentary_rag/analyst_provision.py --start-manifest data/manifests/bag-al-start.json --record "$W/provision.json"
```

2. The comparison, once: start the API without a key (the block of step 4 with
   `TARIFHUB_ANALYST_PROVIDER=local` and without `--env-file`), import the July edition and read the
   comparison key when the job has ended (about 2 minutes; it needs the host's Ollama with the pinned
   model), then stop that API:

```bash
"$V/bin/python" -c 'import httpx; print(httpx.post("http://127.0.0.1:8097/api/v1/imports", json={"edition": "2026-07-01"}).json()["job_id"])'
"$V/bin/python" -c 'import httpx; j = httpx.get("http://127.0.0.1:8097/api/v1/imports/latest").json(); print(j["status"], (j["report"] or {}).get("comparison_key"))'
```

3. The key is present and not empty (prints `exit 0`; 1 means the line is missing or empty, 2 that the file
   was not found):

```bash
env -u ANTHROPIC_API_KEY uv run --no-project --env-file "$MAIN/.env" python3 -c 'import os,sys; sys.exit(0 if os.environ.get("ANTHROPIC_API_KEY") else 1)'; echo "exit $?"
```

4. The API with the Claude route, in the foreground, with a fresh books and runs folder per configuration (a
   ledger pins its limit):

```bash
env -u ANTHROPIC_API_KEY HF_HUB_OFFLINE=1 TARIFHUB_ANALYST_PROVIDER=claude TARIFHUB_ANALYST_LIMIT_USD=300 TARIFHUB_ANALYST_RUNS="$W/runs-claude" TARIFHUB_ANALYST_BOOKS="$W/books-claude" uv run --env-file "$MAIN/.env" --project services/ingestion --frozen --offline --extra ai --extra dev --extra trace uvicorn analyst_api:app --app-dir tools/commentary_rag --host 127.0.0.1 --port 8097
```

5. One run, from a second terminal with the exports of step 1, one at a time (the API holds a lock; a run
   blocks for three to five minutes). It sends what the console's panel sends, waits as long as the
   console's proxy does (900 s) and prints the run ID, the outcome, the check and the wall seconds:

```bash
"$V/bin/python" -c 'import httpx, sys, time; t = time.perf_counter(); r = httpx.post("http://127.0.0.1:8097/api/v1/agent-runs", json={"positions": sys.argv[2:], "from": "2026-01-01", "to": "2026-07-01", "evidence": "brief", "comparison": sys.argv[1]}, timeout=900.0).json(); print(r["run_id"], r["outcome"], r["status"], r["verification"]["status"], round(time.perf_counter() - t, 1))' ba88b315d10f93f931034e39fb7e7223613bc0d27e118b9915040d8f6b230f2d 4700.00
```

The runs below were sent by a scratch script with this request and this timing (not committed: the runbook
drives the console, not a script); it also wrote one line of numbers and kinds per run to a log. The record
of a run is `$W/runs-claude/<run id>.json`, its requests and responses are under
`$W/runs-claude/agent/<run id>/`, and the ledger is `$W/books-claude/analyst-claude-ledger.jsonl`.

The console is not part of the measurement. For the demo it is step 4 of `docs/agents/change-analyst.md` with
`ANALYST_BASE_URL` on the port of the API. The Claude route runs only natively: the analyst container has no
route to Anthropic by design (ADR-030).

## The runs on Claude Opus 5.5

Every run: `main` at `5068b45`, the Claude configuration above, the comparison above. Wall seconds are
measured by the client around the request. Seconds per call run from the moment the service wrote the
request file of a call to the moment it wrote its response file. Tokens are input, output and, of the
output, thinking. In every run the service's follow-up search (Nachsuche des Dienstes (nicht des Modells))
ran zero times, because the brief's passages name every selected position, and the model made one search of
its own in call 1 and answered in call 2.

| Run | Run ID, `created_at` (UTC) | Wall s | Call 1: s, tokens, stop | Call 2: s, tokens, stop | Outcome (status) | Check: shown of statements, withheld kinds | USD |
|---|---|---|---|---|---|---|---|
| throwaway, 4700.00 | `ca-20261213T145300Z-b0de146d`, 14:53:00 | 237.8 | 24.1; 4,989 / 2,727 / 2,453; `tool_use` | 199.8; 10,448 / 26,196 / 23,017; `end_turn` | `answer` (answered) | consistent: 22 of 22 | 0.640208 |
| Q-A 1, 4700.00 | `ca-20261213T145725Z-11515289`, 14:57:25 | 238.2 | 22.2; 4,989 / 2,622 / 2,369; `tool_use` | 215.2; 10,427 / 28,390 / 24,843; `end_turn` | `answer` (answered) | contradicted: 23 of 25; `validity_date` (a claim), `mention` (missing evidence) | 0.681904 |
| Q-A 2, 4700.00 | `ca-20261213T150123Z-d5f2a3d2`, 15:01:23 | 170.1 | 16.9; 4,989 / 1,994 / 1,746; `tool_use` | 151.5; 9,991 / 19,482 / 16,248; `end_turn` | `answer` (answered) | consistent: 20 of 20 | 0.489440 |
| Q-A 3, 4700.00 | `ca-20261213T150413Z-11674f34`, 15:04:13 | 214.6 | 30.0; 4,989 / 3,512 / 3,238; `tool_use` | 183.7; 11,261 / 24,446 / 20,764; `end_turn` | `answer` (answered) | contradicted: 20 of 21; `mention` (missing evidence) | 0.624160 |
| Q-A 4, 4700.00 | `ca-20261213T150748Z-71726b33`, 15:07:48 | 200.9 | 21.6; 4,989 / 2,575 / 2,316; `tool_use` | 177.2; 10,397 / 22,945 / 19,541; `end_turn` | `answer` (answered) | consistent: 22 of 22 | 0.571944 |
| Q-A 5, 4700.00 | `ca-20261213T151109Z-6b186052`, 15:11:09 | 226.5 | 21.7; 4,989 / 2,546 / 2,283; `tool_use` | 202.9; 10,436 / 27,337 / 23,789; `end_turn` | `answer` (answered) | consistent: 24 of 24 | 0.659360 |
| Q-C 1, 4700.00, 1368.00, 6107.35 | `ca-20261213T151513Z-6799ceca`, 15:15:13 | 289.3 | 60.7; 4,929 / 7,225 / 6,952; `tool_use` | 225.8; 14,931 / 30,480 / 26,749; `end_turn` | `answer` (partial) | consistent: 26 of 26 | 0.833540 |
| Q-C 2, 4700.00, 1368.00, 6107.35 | `ca-20261213T152002Z-1a7c5dcf`, 15:20:02 | 286.4 | 39.0; 4,929 / 4,694 / 4,441; `tool_use` | 244.8; 12,692 / 32,000 / 28,930; `max_tokens` | `incomplete_generation` (`stop_max_tokens`) | not checked: no answer | 0.804364 |

The ledger `analyst-claude-ledger.jsonl` holds 16 reservations and 16 settlements, every one settled on its
reported usage, none above its reservation: USD 5.304920 in all.

**The model's searches** (query, then `seeking`; each returned five new passages, which filled the ten a
question may receive, so call 2 offered no tool):

| Run | Query | Seeking | Returned |
|---|---|---|---|
| throwaway | Auftragstaxe 4700.00 Reduktion 5 TP Abschnitt 2.4 EDI Entscheid Begründung umsatzstärksten Analysepositionen | Fortsetzung Abschnitt 2.4: Entscheid und Begründung des EDI zur Reduktion der Auftragstaxe 4700.00 um 5 TP statt CHF 10.-, Inkrafttreten/Gültigkeit der Änderung, allfällige Übergangs- oder Befristungsregeln. | four of section 2.4 (pp. 4, 5), one of 2.6 |
| Q-A 1 | Auftragstaxe 4700.00 Reduktion 5 TP 21.6 16.6 Begründung EDI Abschnitt 2.4 | Fortsetzung von Abschnitt 2.4: Begründung, warum das EDI die Auftragstaxe 4700.00 um 5 TP statt um CHF 10.- reduziert hat, sowie Angaben zu Gültigkeit, Befristung oder Überprüfung der Massnahme. | five of section 2.4 |
| Q-A 2 | Auftragstaxe 4700.00 Reduktion um 5 TP Abschnitt 2.4 EDI entschieden umsatzstärkste Analysepositionen | Fortsetzung von Abschnitt 2.4: Begründung des EDI für die Reduktion der Auftragstaxe um 5 TP (statt der empfohlenen CHF 10.-), erwartete Einsparungen und Angaben zur Gültigkeit | five of section 2.4 |
| Q-A 3 | Auftragstaxe 4700.00 Reduktion um 5 TP 16.6 TP Begründung EDI Einsparung fees for service | Weitere Ausführungen in Abschnitt 2.4 zur Auftragstaxe 4700.00: warum 5 TP statt CHF 10.-, erwartete Einsparungen, Gültigkeit oder Übergangsregeln; ausserdem die Fortsetzung der Begründung in Abschnitt 2.5 nach «nicht zutreffen:» | four of section 2.4, one of 2.5 (p. 7) |
| Q-A 4 | Auftragstaxe 4700.00 Reduktion 5 TP 21.6 16.6 Abschnitt 2.4 umsatzstärksten Analysepositionen | Fortsetzung Abschnitt 2.4: Begründung des EDI für die Reduktion der Auftragstaxe 4700.00 um 5 TP statt der empfohlenen CHF 10.-, Einsparungen und Angaben zu Inkrafttreten oder Gültigkeit | five of section 2.4 |
| Q-A 5 | Auftragstaxe 4700.00 Reduktion um 5 TP 21.6 16.6 Abschnitt 2.4 EDI Entscheid EAMGK-AL | Entscheid und Begründung in Abschnitt 2.4 zur Senkung der Auftragstaxe 4700.00 um 5 TP statt der empfohlenen CHF 10.-, sowie Angaben zu Inkrafttreten, Gültigkeit oder Befristung der Änderung. | four of section 2.4, one of section 1 (p. 3) |
| Q-C 1 | Abschnitt 2.4 Position 4700.00 Auftragstaxe Reduktion 5 TP 21.6 16.6 fees for service Zentralisierung Inkrafttreten | Abschnitt 2.4 zur Auftragstaxe 4700.00: Begründung der Reduktion um 5 TP, Inkrafttreten und allfällige Befristung/Evaluation. Bisher liegen nur Passagen aus Abschnitt 2.5 (1368.00) und 4.1 vor. | four of section 2.4, one of 2.1 |
| Q-C 2 | Abschnitt 2.4 Auftragstaxe 4700.00 Reduktion 5 TP 21.6 16.6 Inkrafttreten fees for service Zentralisierung | Abschnitt 2.4 selbst: Begründung der Reduktion der Auftragstaxe 4700.00, ausdrückliches Inkrafttreten bzw. Gültigkeit, allfällige Befristung oder Evaluation dieser Reduktion. | four of section 2.4, one of 2.5 |

### Statements shown and withheld, by kind

| | Runs with an answer | Statements | Shown | Withheld | `validity_date` | `mention` | `uncited` | every other kind |
|---|---|---|---|---|---|---|---|---|
| Q-A, five runs | 5 | 112 | 109 | 3 | 1 | 2 | 0 | 0 |
| Q-C, two runs | 1 | 26 | 26 | 0 | 0 | 0 | 0 | 0 |

No statement was withheld as `uncited` on the demo path: every one of the 111 claims of the seven answers
(throwaway included) cited a passage. The three withheld statements of Q-A are in two runs, which is why the
check says `contradicted` in two of five. Read against the two records (the reading is this page's, not a
measured precision of the check):

- Q-A 1, the claim (`validity_date`): it gives the earlier state of the Neugeborenen-Screening, 1368.00 at
  59.4 TP with the parenthesis "Tarif seit 1. Juli 2025", and 4700.00 at 21.6 TP, and cites
  `2026-07-01/p6/s2.5/2`, whose text holds that date. The check read the date as the date of the change of
  4700.00. A claim with the same parenthesis was shown in Q-A 2 and in Q-A 4.
- Q-A 1, missing evidence (`mention`): it says the purpose of a list of position numbers in section 2.4 and
  its relation to the Auftragstaxe are not explained. It does not say that no passage names 4700.00. A
  missing-evidence statement on the same list was shown in Q-A 2, Q-A 4 and Q-A 5.
- Q-A 3, missing evidence (`mention`): it says the passages of section 2.4 do not state the position number
  4700.00. That is so in the record: none of the four supplied passages of section 2.4 contains "4700.00"
  (they say "Auftragstaxe"); the check counts the designation as naming the position.

So on these five runs the check withheld three statements, and each reads as true. The decision on the
answer-check follow-up (N64) can start from this: `uncited` did not occur, and the two kinds that did occur
withheld statements that other runs showed in almost the same words.

### The five numbers per configuration

| Configuration | Searched by the model | Answered | Check consistent | Wall s, median (range) | Runs at the token cap |
|---|---|---|---|---|---|
| Claude Opus 5.5, Q-A (4700.00), five recorded runs | 5 of 5 | 5 of 5 | 3 of 5 | 214.6 (170.1 to 238.2) | 0 of 5 |
| Claude Opus 5.5, Q-C (three positions), two runs | 2 of 2 | 1 of 2 | 1 of 2 (the other has no answer to check) | 287.9 (286.4 to 289.3) | 1 of 2 |
| Local Qwen3-4B, Q-A (4700.00), five runs (below) | 0 of 5 | 5 of 5 | 5 of 5 | 23.6 (22.2 to 45.9) | 0 of 5 |

The throwaway run is not in the first row; with it the six runs on 4700.00 took 170.1 to 238.2 s (median
220.6 s), searched in six of six and were answered in six of six.

**Where the seconds went.** Call 2 took 86 to 90 % of the wall time of a Q-A run (151.5 to 215.2 s). It
produced 19,482 to 28,390 output tokens, of which 16,248 to 24,843 were thinking, at 129 to 135 tokens a
second: the wall time follows the number of thinking tokens. Call 1 (the decision to search) took 16.9 to
30.0 s. Everything outside the two calls (the ranking, the two token counts, the search itself) took 0.8 to
2.1 s in a warm process and 13.9 s in the throwaway run, which loaded the embedder.

## The admission limit

- **The rule.** The service refuses a run when the amount already committed in the ledger plus the admission
  of the next run exceeds `TARIFHUB_ANALYST_LIMIT_USD` (`evidence_agent.py:1208`). The admission is the worst
  case of one run, fixed before anything is sent: three generation calls, each at 80,000 input tokens with
  the 1.10 margin at the dearest input rate (USD 8 per million) plus 32,000 output tokens at USD 20 per
  million, times the 1.1 US multiplier, that is 3 x USD 1.4784 = **USD 4.4352**. Every record of this page
  carries `spending.admission_usd` 4.4352.
- **The smallest value that admits one run** in a fresh books folder is therefore USD 4.4352. With
  `TARIFHUB_ANALYST_LIMIT_USD=4.4351` and a fresh folder the run `ca-20261213T152542Z-b2988a0c` ended
  `refused` (`admission_budget`) after 12.5 s with no call and no ledger written. The value 4.4352 itself was
  not run (it would have been a ninth paid run); in the comparison, which is made in whole micro-dollars,
  4,435,200 does not exceed 4,435,200.
- **For more than one run** the limit must cover what the earlier runs committed plus USD 4.4352. A run
  settled at USD 0.49 to 0.83 here (a call's reservation was at most USD 0.85, and a call whose usage cannot
  be read keeps its whole reservation). A working value for n runs is 4.44 + 0.85 x (n - 1), rounded up:
  USD 13 for ten runs. The ledger pins the limit with its first line: another value on the same books folder
  refuses every run (`budget_changed`, `evidence_agent.py:569`, not run here), so a new value needs a fresh
  books folder.

## What the numbers mean for the demo

Claude decided to search on 4700.00 by itself in every one of the six runs (one search each, for section 2.4,
which the brief's five passages cover with one passage only), so the visible search decision is the model's
and the demo does not depend on the service's follow-up. A slot of about four minutes holds only just: the
runs took 2 min 50 s to 3 min 58 s, two of six ended less than three seconds short of four minutes, so the runbook should
plan five minutes for the answer and expect the check to say `contradicted` in some runs.

## For the talk

- **What the console shows during the wait.** After "Frische Antwort erzeugen" the panel shows one line with
  a seconds counter: "Der Agent arbeitet (N s). Lokal mit einem kleinen Modell kann das eine Minute dauern."
  Nothing else changes until the answer is there: the search, its query and the found passages appear only
  with the finished run. On the Claude route the counter runs to about 170 to 240.
- **How the five minutes are filled.** Start the answer first, then use the wait for the part that needs no
  model: the brief on the same page (4700.00 from 21.6 to 16.6 TP), the amendment page 25 and the commentary
  page opened in the original, and what the agent may do (it starts from the brief's five verified passages,
  may search twice, must cite a supplied passage for every statement, never decides a value, and is checked
  against the brief before anything is shown). After 17 to 30 seconds the model has decided to search; the rest is
  thinking. When the run is there, show in this order: the chips (run ID, "neu erzeugt", the
  model, the cost, the seconds), "Suchen des Modells: 1" with the model's own query and `seeking`, the five
  passages marked as found by the search, then the answer with a citation opened in the original.
- **When the check says `contradicted`** (two of five here): the panel shows which statements it withheld and
  why. Say that the check is deterministic, withholds and never rewrites, and errs on the careful side; the
  withheld statements of today were true ones.
- **When a run ends at the token cap** (none of six on 4700.00, one of two on the three-position control):
  the panel says "Keine angenommene Antwort: incomplete_generation (stop_max_tokens)" and that the run is
  booked and recorded. Say that the loop shows no cut-off answer, do not start a second live run (it costs
  the slot again), and show the labelled stored comparison run below. Ask the demo question on 4700.00
  alone, not on the three-position control.
- **When the model does not search** (none of eight here): the answer is then built on the brief's five
  passages alone. Say that the decision is the model's, and show the stored comparison run for a run in
  which it searched. Never present the service's follow-up search (Nachsuche des Dienstes (nicht des
  Modells)) as the agent's decision; on 4700.00 it does not run at all.

## The stored comparison run

`ca-20261213T151109Z-6b186052` (Q-A 5) is kept as the labelled stored comparison run: **Claude Opus 5.5,
position 4700.00, recorded on 2026-12-13 at 15:11:09 UTC, 226.5 s, USD 0.659360**. Among the three recorded
runs that were answered with a consistent check it is the fullest: 17 claims and 7 missing-evidence
statements, all shown, citing all ten supplied passages, five of them found by the model's own search.

- The record is the file the service wrote, byte for byte:
  [`2026-12-13-demo-claude-runs/ca-20261213T151109Z-6b186052.json`](2026-12-13-demo-claude-runs/ca-20261213T151109Z-6b186052.json),
  SHA-256 `5be016239817883ea3d87694b5937240c587df3b8fc00cb230b66cf04a7a9654`.
- Disclosure check before it was copied: no home or temporary path, no user name, no host name, no key or
  header, no workspace ID, no e-mail address, nothing of a holdout or of the 2027 material and nothing from
  the tool's local folder (eleven patterns, zero hits, with the run ID as the positive control). It holds
  the question, the model's answer, its search arguments, and the ten passages of the public BAG commentary
  of 1 July 2026 with their document hash.
- How the console shows a stored run is the runbook's matter (T3); this page only keeps the record.

## The offline fallback: local Qwen3-4B on the Mac

Free, the same question, comparison and code, host-native Ollama with the pinned model, a fresh books and
runs folder. Each run made one generation call (3,318 input and 650 output tokens) and no search; the
adapter stopped the first pass after 3 tokens and asked again with the schema (647 tokens in about 22 s).

| Run | Run ID | Wall s | Model searches | Nachsuche des Dienstes (nicht des Modells) | Outcome (status) | Check |
|---|---|---|---|---|---|---|
| first after the start (model and embedder not loaded) | `ca-20261213T152614Z-7214a604` | 45.9 | 0 | 0 | `answer` (partial) | consistent: 8 of 8 |
| warm 1 | `ca-20261213T152700Z-a1898320` | 23.6 | 0 | 0 | `answer` (partial) | consistent: 8 of 8 |
| warm 2 | `ca-20261213T152724Z-b97fe6ea` | 22.2 | 0 | 0 | `answer` (partial) | consistent: 8 of 8 |
| warm 3 | `ca-20261213T152746Z-0733ff97` | 22.5 | 0 | 0 | `answer` (partial) | consistent: 8 of 8 |
| cold (model unloaded with `ollama stop`, embedder loaded) | `ca-20261213T152809Z-9622e1a7` | 32.6 | 0 | 0 | `answer` (partial) | consistent: 8 of 8 |

Warm, the current code answers 4700.00 in 22.2 to 23.6 s (median 22.5 s); a first question after a start
takes 45.9 s. All five answers hold the same eight statements and cite the same three passages. The local
model never searched, so this fallback shows an answer and its sources but no search decision.

Two other installed models that offer tool calling were asked the same question three times each, only to
learn whether either calls `search_commentary`: neither did. `mistral:latest` searched in 0 of 3 runs (46.0
to 81.0 s, each `answer`, seven statements), `MichelRosselli/apertus:latest` in 0 of 3 (10.5 to 44.2 s, each
`answer` with a single statement).

## Findings

- **The check withholds true statements on the demo path** (three of 112, in two of five runs, kinds
  `validity_date` and `mention`; see above). The answer is still shown, with the withheld statements marked.
- **The panel's waiting line names only the local model** ("kann das eine Minute dauern"); on the Claude
  route the wait is three to four minutes. Not changed here.
- **The token cap is close on the control.** Call 2 used 19,482 to 28,390 of the 32,000 output tokens on
  4700.00 alone and 30,480 and 32,000 on the three positions. The documentation advises a large `max_tokens`
  at effort `max`; a larger value was not measured and the demo keeps the evaluated configuration.
- **The import took 2 min 4 s natively**, not the 17 to 22 minutes this measurement had planned for: the
  section reading ran on the host's Ollama with Metal.

## Limits

- One machine, one afternoon, one question each: five recorded runs of Q-A and two of Q-C on Claude, five on
  the local model. No rate, no confidence interval.
- The runs went to the API directly. The console and its proxy were not started; the proxy's 900 s limit and
  the service's 600 s deadline were not reached (the longest run took 289.3 s).
- Wall time depends on the provider's throughput on the day (129 to 135 output tokens a second here).
- The statements of the answers were not checked one by one against the passages; only the three withheld
  ones were read, and the three consistent answers were read for the choice of the stored run.
- The books and runs folders are in the machine's temporary folder (`tarifhub-demo-claude` with
  `books-claude`, `runs-claude`, `books-local`, `runs-local`), outside Git; only the one record above is
  committed.

Added on 27 December 2026: two links to run records of an installation removed on 13 December 2026 became plain text. Nothing measured changed. Commit `49531197` holds the page before the edit.
