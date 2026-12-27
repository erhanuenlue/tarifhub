# ADR-021: Import dated BAG AL editions from a hash-checked manifest, one transaction per batch

<!-- page-navigation-top:start -->

Previous: [ADR-020: Codex seat model lifecycle (gpt-5.5, then gpt-5.6-sol from 15 Jul 2026)](020-codex-seat-model-lifecycle.md) · [Contents](../index.md) · [Decision register](README.md) · Next: [ADR-023: Compare AL editions in ingestion, against their hash-verified full lists](023-al-edition-comparison.md)

<!-- page-navigation-top:end -->

*Status: Accepted · Date: 2026-10-27 · Decider: Erhan (+ analysis by a coding agent)*

## Context
The Change Analyst compares BAG Analysenliste editions, so every frozen AL record must carry the effective date of its edition. The BAG file names carry no machine-readable date, the downloads are local and git-ignored, frozen rows cannot be rewritten, and the code below the freeze line (`versioning/`, `audit/`) must not change. A batch that stops half way, or that races another writer, must therefore never leave a partial or out-of-order edition behind.

## Decision
We import AL editions only through the tracked `data/manifests/bag-al.json`, through `import_manifest(path, conn, db)`:

- The manifest dates each edition and pins every document by repository path, SHA-256 and BAG URL. Every listed document is verified, and only the edition's full tariff list is parsed, from the verified bytes. The manifest supplies `valid_from` and `source_version` (`BAG AL YYYY-MM-DD`) before freeze.
- Unsafe batches are refused before any write: a hash mismatch, a newer or undated stored edition, or conflicting stored content.
- The batch is one transaction: the repository's and the unchanged audit logger's per-row commits are deferred, and any failure rolls everything back. If the rollback itself fails, the connection is closed.
- Manifest paths are NFC. Each path component is matched on disk by its NFC form, so macOS NFD names are found on any file system, and names that differ only in normalisation are refused as ambiguous.

## Alternatives weighed
- **Dates from file names or folders**: the BAG names carry no date, and a renamed or moved copy would change a record's identity.
- **Per-row commits with resume**: a failure or a competing writer leaves committed partial editions, which frozen rows cannot undo.
- **A transaction-aware audit logger**: the audit module is below the freeze line.
- **Renaming the downloads to NFC**: alters the original files; the lookup accepts either form instead.

## Consequences
- (+) An edition's identity does not depend on local file names; a re-import is idempotent; a refused or failed batch writes no tariff or audit row.
- (+) No change below the freeze line, no schema change, no new canonical field. The import was verified on 2026-10-27.
- (-) The import holds one write transaction for the whole batch (on SQLite other writers wait), and a caller must pass a connection without uncommitted writes of its own.
- (-) Under Postgres READ COMMITTED, a non-colliding row from another writer can still land between the final re-check and the commit. Revisit with a table lock or SERIALIZABLE when concurrent AL imports become real.
- (-) Postgres writes need the e5 embedder (`vector(1024)`). Stored codes stay as the workbook gives them (`4700`), so lookup aliases (`4700.00`), an edition-wide change list and RAG are separate decisions.

*2026-12-04 (Round 5 of PR #87): a manifest document may carry an optional `title` (NFC, no control characters, 1 to 1000 characters), the title of the BAG publication as recorded at intake. The import never reads it. The Change Analyst's holdout lock reads a commentary's effective dates from it before any document is opened (`tools/commentary_rag/holdout.py`, `Lock.within`), and a product manifest's commentary without one under a permitted date is not served. Additive and optional: existing manifests stay valid; the two committed product manifests carry the titles of their commentaries.*

*2026-12-05 (Round 6 of PR #87): the holdout lock no longer takes a commentary's effective dates from its entry `title`. They come from a verified intake record, an entry of a `commentary_sources` manifest whose bytes the lock pins, naming the commentary's SHA-256 with every effective date; a declared `title` must state exactly the recorded dates, or the commentary is withheld and every edition that lists it is locked (`tools/commentary_rag/holdout.py`, `Lock.within`). The import still never reads the title, and the field stays optional. No record exists yet for the two committed product manifests' commentaries, so the Change Analyst serves neither 2026 edition until one is curated, committed and pinned.*

*2026-12-06: the two commentaries of the product manifests have verified intake records, `data/manifests/bag-al-commentaries-2026.json`, pinned by the lock (`holdout.DOCUMENTS`) and approved by Erhan as curator: one record per commentary with its SHA-256, its one effective date (1 January 2026, 1 July 2026), its title, which names exactly that date, and its BAG source URL. Their families are `excluded` in the frozen split, not `test`, and both dates lie before the sealed slot, so the Change Analyst serves both 2026 editions again (`tools/commentary_rag/split/README.md`, "Readiness of the real documents").*

*2026-12-23: "every listed document is verified" has one exception. An entry of kind `handbook_pdf` in `supporting_documents` may be absent, that is, nothing lies at its path: the import goes on, `import_manifest` names it in its report (`absent`) and both callers print it on stderr; the Change Analyst's provisioning goes on as well when the file cannot be fetched. The reason: nothing reads it. The import and the provisioning opened the handbook only to hash it, and only the measurement `run_index_eval.py --handbook` reads its text. The BAG's page now lists version 2.1 only, so without the exception a fresh copy could no longer be set up once the old address of version 2.0 stops answering. Its entry stays in the manifest because recorded results name the SHA-256 of `bag-al.json`, and because a handbook that is on disk is still checked: other bytes, an unreadable file, an ambiguous name and a link out of the repository are refused as before. Every other listed document stays required, and what may enter the database is unchanged: only bytes with the pinned SHA-256.*

<!-- page-navigation-end:start -->

Previous: [ADR-020: Codex seat model lifecycle (gpt-5.5, then gpt-5.6-sol from 15 Jul 2026)](020-codex-seat-model-lifecycle.md) · [Contents](../index.md) · [Decision register](README.md) · Next: [ADR-023: Compare AL editions in ingestion, against their hash-verified full lists](023-al-edition-comparison.md)

<!-- page-navigation-end:end -->
