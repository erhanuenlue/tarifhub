# ADR-023: Compare AL editions in ingestion, against their hash-verified full lists

<!-- page-navigation-top:start -->

Previous: [ADR-021: Import dated BAG AL editions from a hash-checked manifest, one transaction per batch](021-al-manifest-import.md) · [Contents](../index.md) · [Decision register](README.md) · Next: [ADR-024: Compare selected uncarried AL columns as published text, read from the verified workbooks](024-al-workbook-text.md)

<!-- page-navigation-top:end -->

*Status: Accepted · Date: 2026-10-30 · Decider: Erhan (+ analysis by a coding agent)*

## Context
The Change Analyst needs the positions added, removed or changed between two AL editions. Stored rows alone cannot prove an edition complete: a partial run that names the edition, or a file that follows the filename convention, stamps the same `valid_from` and `source_version` as a full manifest import, and a per-code `version` is no edition. Serving may import only `models` and `embeddings` from ingestion, and its image holds no workbooks. The frozen record carries only some of the workbook's columns.

## Decision
We compare two AL editions read-only in ingestion (`compare_editions`, CLI `--manifest ... --compare FROM TO`), refuse unless both stored editions equal their SHA-256-verified full lists under the import's own member rule, compare only the fields the frozen record carries, and name every other workbook column in the result.

## Alternatives weighed
- **A serving endpoint over the stored rows**: cannot tell an unfinished import from a real absence.
- **A stored completeness marker per edition**: a schema change, not needed while the workbooks are local.
- **Comparing the two workbooks without the database**: loses the frozen `record_hash` of each position.
- **Carrying more workbook columns first**: moves every EAL `record_hash`; a decision of its own.

## Consequences
- (+) A removed position is never inferred from a short or failed import, every entry cites frozen record hashes and the pinned BAG documents, and repeated runs give byte-identical output.
- (-) The comparison needs the git-ignored workbooks locally, as the import does. Limitations, remarks, cumulability and laboratory flags are not compared; on the 2026 editions far more positions differ only there than in the compared fields ([evidence](../evidence/2026-10-30-al-edition-comparison.md)), so the result is not every change BAG published. Revisit when those columns enter the record or when an HTTP or MCP surface is needed.

*Update 2026-10-30: since [ADR-024](024-al-workbook-text.md), the comparison also lists the literal text changes of `Limitationen`, `Bemerkungen`, `Kumulierbarkeit` and the laboratory flags of the German sheet, read from the verified workbooks; the classification by the compared fields and its counts are unchanged.*

*2026-12-04 (Round 5 of PR #87): `compare_editions` also takes a manifest its caller has already loaded (`loaded=(manifest, root)`, as the loader returns them) and compares it as it is, without reading the file again; its documents are still verified by their SHA-256. The Change Analyst passes the parse it checked its frozen holdout on, so a manifest replaced after that check changes nothing the comparison reads. The ingestion loader also returns the SHA-256 of exactly the bytes it parsed and, given an approved SHA-256, refuses other bytes before parsing them (`import_manifest(..., manifest_sha256=...)`, used by the import's child process).*

<!-- page-navigation-end:start -->

Previous: [ADR-021: Import dated BAG AL editions from a hash-checked manifest, one transaction per batch](021-al-manifest-import.md) · [Contents](../index.md) · [Decision register](README.md) · Next: [ADR-024: Compare selected uncarried AL columns as published text, read from the verified workbooks](024-al-workbook-text.md)

<!-- page-navigation-end:end -->
