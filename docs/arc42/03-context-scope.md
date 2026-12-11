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

**Outside this boundary: the commentary pilot.** The commentary RAG pilot ([ADR-025](../adr/025-commentary-retrieval.md)) is a local tool in `tools/commentary_rag/`, not part of L0 to L3. It has two partners of its own, and neither reaches the tariff database or the served interfaces. It sends no patient data: only a question, the selected editions and public commentary text.

| Communication partner | Interface | Data exchanged | Used by |
| --- | --- | --- | --- |
| BAG commentary on the changes to the Analysenliste | PDF per edition, pinned by SHA-256 in `data/manifests/bag-al.json`, read through the ingestion manifest loader | commentary text with editions and page numbers | commentary pilot |
| Anthropic Messages API | HTTPS, direct, `claude-opus-5-5` | out: one question, its editions and five passages with provenance; in: answer status, claims with passage citations, missing evidence, token usage | commentary pilot (`plan`, `run`) |

## External data sources (L0 ingestion)

The L0 ingestion layer harmonises public Swiss ambulatory tariff publications into the
canonical `TariffRecord`. Each source is wired as an adapter (format reader) feeding the
deterministic mapper. Raw artifacts live under `data/raw/` (gitignored, never committed).
Their SHA-256 is recorded so provenance can be verified from the code and docs alone.

| Source | Format | URL | Update cadence | Licence / re-use | Raw artifact |
| --- | --- | --- | --- | --- | --- |
| BAG Analysenliste (EAL) | XLSX, 3 sheets DE/FR/IT | https://www.bag.admin.ch/de/analysenliste-al | updates ~semiannual (1.1 / 1.7) + advance publications | Swiss federal publication, free re-use with attribution | raw artifact `data/raw/eal/` (gitignored), sha256 recorded |
| BAG Spezialitätenliste (SL) | FHIR R5 NDJSON (one `ch-idmp-bundle` per line) | https://epl.bag.admin.ch (manifest API → static file) | monthly, 1st | CC0-1.0 (public domain) | raw artifact `data/raw/epl/` (gitignored), sha256 recorded |
