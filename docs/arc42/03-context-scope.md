# Context and Scope

## Business context

The system boundary separates two roles. **L0** ingests public BAG publications (no other
upstream) and harmonises them into the canonical `TariffRecord`. **L1** serves the frozen
result read-only to three consumer classes: PIS/HIS systems (REST/FHIR), AI agents (MCP),
and console users (TarifGuard). **No patient data crosses the boundary** in either direction:
inputs are public federal tariff lists, outputs are frozen tariff records.

![The four-layer architecture and the freeze line](../img/diagrams/four-layer-architecture.png)

> **Figure: The four layers and the freeze line.** L0 harmonisation lies above the freeze line: it is the only layer where a model may propose non-billing fields, at the ai_map step. L1 serving, L2 rules, and L3 apps lie below it. The line is the boundary this context view protects: a model may shape records in L0, but every value L1 serves is frozen and read-only.

| Communication partner | Interface | Data exchanged | Use cases |
| --- | --- | --- | --- |
| BAG Analysenliste publication | XLSX download → EAL adapter | tariff positions, tax points, DE/FR/IT designations | UC-01 |
| BAG Spezialitätenliste / ePL | FHIR R5 NDJSON manifest → ePL adapter | reimbursed packages, retail prices CHF, trilingual names | UC-01 |
| Operator | CLI / scheduler | pipeline runs, `PipelineReport` | UC-01, UC-03 |
| Tariff expert | TarifGuard console | review queue, corrections | UC-02 |
| Practice user | TarifGuard console | lookup, labelled explanations | UC-08, UC-09 |
| PIS/HIS systems | REST/OpenAPI + FHIR R4 read | frozen tariff records, versions, diffs, search | UC-04, UC-05, UC-06 |
| AI agents | MCP (`search_tariffs`, `get_tariff`, `explain_record`, read-only) | frozen records verbatim | UC-07 |

**Beside the layers: the commentary pilot and the Change Analyst.** `tools/commentary_rag/` is not part of L0 to L3 and is called by neither serving nor MCP. It holds the commentary RAG pilot ([ADR-025](../adr/025-commentary-retrieval.md)), local commands without a database connection, and the Change Analyst API ([ADR-030](../adr/030-change-analyst-api.md), `analyst_api.py`), an HTTP service on port 8090 behind the console page `/change-analyst`. Neither sends patient data: only positions, editions, a question and public BAG text.

| Communication partner | Interface | Data exchanged | Used by |
| --- | --- | --- | --- |
| BAG originals (Analysenliste, amendments, commentaries) | PDF and XLSX by URL, pinned by SHA-256 in the manifests of `data/manifests/`; read through the ingestion manifest loader, downloaded by `analyst_provision.py` (https on bag.admin.ch, no redirects) | commentary text, sheets and workbook cells with edition and page | pilot, Change Analyst |
| Tariff database (`TARIFHUB_DB_URL`) | ingestion `Database`, `connect(read_only=True)`; the import job writes records only through the manifest import ([ADR-021](../adr/021-al-manifest-import.md)) in a child process without an API key | frozen AL records per edition, the edition comparison | Change Analyst (brief, comparison, import) |
| TarifGuard console | HTTP: its route `/api/analyst/...` forwards a fixed list of GET paths and the POSTs `agent-runs` and `imports` to `ANALYST_BASE_URL`, answers relayed verbatim | briefs, comparisons, source pages and cells, import jobs, agent answers | Change Analyst |
| Local model server (Ollama) | HTTP `/api/chat`, Qwen3-4B; `local_provider.py` puts it behind the Messages contract | out: a question and passages, or one commentary section; in: an answer or a reading | Change Analyst (agent by default, section reading) |
| Hugging Face Hub | HTTPS, pinned revision | `intfloat/multilingual-e5-large` model files | Change Analyst provisioning |
| Anthropic Messages API | HTTPS, direct, `claude-opus-5-5` | out: a question, its editions and passages with provenance; in: answer status, claims with passage citations, missing evidence, token usage | pilot and Z4 run (`run` steps; `plan` of `run_generation.py` counts tokens); Change Analyst agent only with `TARIFHUB_ANALYST_PROVIDER=claude`, a key and a limit above 0 |
| Judge providers (OpenAI, Google, TypeSafe) | HTTPS through LiteLLM, models named in `z4/judges.json` | an answer to score; a verdict | Z4 run only |

## External data sources (L0 ingestion)

The L0 ingestion layer harmonises public Swiss ambulatory tariff publications into the
canonical `TariffRecord`. Each source is wired as an adapter (format reader) feeding the
deterministic mapper. Raw artifacts live under `data/raw/` (gitignored, never committed).
Their SHA-256 is recorded so provenance can be verified from the code and docs alone.

| Source | Format | URL | Update cadence | Licence / re-use | Raw artifact |
| --- | --- | --- | --- | --- | --- |
| BAG Analysenliste (EAL) | XLSX, 3 sheets DE/FR/IT | https://www.bag.admin.ch/de/analysenliste-al | updates ~semiannual (1.1 / 1.7) + advance publications | Swiss federal publication, free re-use with attribution | raw artifact `data/raw/eal/` (gitignored), sha256 recorded |
| BAG Spezialitätenliste (SL) | FHIR R5 NDJSON (one `ch-idmp-bundle` per line) | https://epl.bag.admin.ch (manifest API → static file) | monthly, 1st | CC0-1.0 (public domain) | raw artifact `data/raw/epl/` (gitignored), sha256 recorded |
