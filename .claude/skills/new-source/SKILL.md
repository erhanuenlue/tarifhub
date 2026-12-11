---
name: new-source
description: Use when adding a new tariff data source (adapter, parser, mapping, tests, docs) to the ingestion pipeline.
allowed-tools: Bash, Read, Write, Edit, Grep, Glob, Agent
---

Adding source **$ARGUMENTS** to the harmonisation pipeline. The pattern is fixed; the parsing is the work.

1. **Recon first:** fetch a real sample file; inspect structure, encoding, language fields, value semantics (tax points vs CHF prices vs both). Record source URL, format, update cadence and licence note in `docs/arc42/03-context-scope.md`'s source table. **BAG/opendata.swiss sources only until Erhan clears the non-BAG licensing gate. Flag anything else to Erhan; don't add it.**
2. **Adapter:** `services/ingestion/src/tarifhub_ingest/adapters/<source>.py`, modelled on `bag_eal.py` and `bag_epl.py`. `fetch` (stdlib only, never called by tests) pins scheme and host, opens through `_http.open_no_redirect` (refuses every 30x), caps the download size, writes the artifact to the directory it is given (by convention under the git-ignored `data/raw/`) with a `.sha256` sidecar, and skips the download when artifact and sidecar already match. `valid_from` and `source_version` come from the filename convention only. ADR-007 decides an S3-compatible object store (MinIO in the dev compose profile); that production wiring is designed, not built, so do not write to it.
3. **Parser:** `parse` in the adapter module, a pure function of the file (no AI, no network) that emits canonical-keyed rows and a `_parse_failure` marker instead of any unkeyable row; reuse `services/ingestion/src/tarifhub_ingest/parsers/xlsx_parser.py` for flat tables. Hostile-input limits (size, rows). Golden-file fixture: commit a small real sample and its `make_fixture.py` under `services/ingestion/tests/fixtures/<source>/`.
4. **Mapping:** in `services/ingestion/src/tarifhub_ingest/mappers/tariff_mapper.py`, extend `map_raw` deterministically for structural fields; let `ai_map` refine designations/category only (non-billing fields: the boundary). New tariff_system enum value if needed → that's a model change → ADR first (locked contract, ADR-003).
5. **Tests:** `services/ingestion/tests/test_<source>.py`, modelled on `test_bag_eal.py`: parser unit tests on the fixture, a pinned adapter version, the redirect refusal, a source-to-freeze pipeline test on SQLite, a pinned `record_hash` for one known record, and a re-run idempotency test.
6. **Evidence:** harmonisation report (records in/out, review rate, confidence distribution): add a subsection for the source under "Harmonisation results" in `docs/arc42/10-quality-requirements.md`, like the EAL and SL ones.
7. Finish with the AGENTS.md definition of done; the ingestion suite carries the determinism-boundary tests (this is a `services/` change). A new source is source admission, so it gets the one Codex review of AGENTS.md (Review). Then open the draft PR.
