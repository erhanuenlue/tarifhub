# ADR-032: Intake parser routing: text layer and geometry rule for native pages, Docling with RapidOCR for raster pages, every reading checked against the workbook

<!-- page-navigation-top:start -->

Previous: [ADR-031: A passage index in PostgreSQL/pgvector, published by revision, beside the tariff records](031-passage-index.md) · [Contents](../index.md) · [Decision register](README.md) · Next: [ADR-033: Local models for the Change Analyst: Qwen3-4B-Instruct-2507, pinned rendering, a capped cloud reference](033-local-models.md)

<!-- page-navigation-top:end -->

*Status: Not implemented, kept as record (2026-12-19: measured on four pages; the routing is not implemented and its predicate is untested; until 2026-12-19 the status read Proposed) · Date: 2026-12-02, status 2026-12-19 · Decider: Erhan (+ analysis by a coding agent)*

## Context
[ADR-021](021-al-manifest-import.md) imports the dated Analysenliste editions from a manifest; the analyst's intake (Z1) must read every eligible file into citable units without letting a parser decide a billing value: values come from the official workbook through the deterministic comparison (ADR-005 and ADR-016 of the inherited base, [ADR-023](023-al-edition-comparison.md), [ADR-024](024-al-workbook-text.md)). Amendment pages print the old tax points struck through beside the new ones, sometimes with the new value wrapped inside the cell. The comparison in `tools/commentary_rag/ocr_compare/` measured, on 2026-12-02, four development pages (July 2026 pages 25 and 11, November 2023 page 2, August 2022 page 57), natively and as 200 dpi image-only controls. The text layer read code and both values exactly on three pages and glued them on the wrapped cell of August 2022; the geometry rule of feasibility probe P14 separated old and new on three pages, that one included, and found no cell on the November 2023 page; Docling's standard pipeline (RapidOCR, TableFormer) and PaddleOCR-VL-1.6 read the raster controls exactly on the same three pages, glued the fourth and marked no strike. No page without a text layer was found: none in the material from 2021 on (P14) and none in the two documents checked by font, image and character counts; material before 2021 is unchecked. This draft decides the parser routing only; the feasibility draft of ADR-032 also covers discovery, approval of new files by a person and revision identity, which are to be merged with it or split into their own record.

## Decision
We route each page of an approved file by what it holds: workbook rows for the XLSX lists (authoritative values, raw text kept); for a PDF page with a text layer, poppler's text (`pdftotext -layout` for searchable text, `-bbox` word boxes as citation anchors) and, for each tax-point cell, both the pdfplumber geometry rule (old and new told apart by the strike line) and the text layer's numbers in reading order; for a page whose text layer yields no characters, Docling's standard pipeline with RapidOCR (onnxruntime, PP-OCRv6 German) and TableFormer on the CPU. Every reading of a tax-point cell is checked offline against the official workbook's old and new values: a reading that matches is kept as evidence with its page and box (and its strike, where the geometry rule saw one); a missing, glued or conflicting value never fills anything and is stored as "needs review". A page no route reads is stored as not machine-readable, with a link to the original and no values.

## Alternatives weighed
- **The geometry rule alone for native cells:** it found no cell on the November 2023 page (1734.01), which the text layer read exactly.
- **The text layer alone:** it glues a wrapped new value to the struck old one ("2900.0261" and "0.0" for 2900.0 and 2610.0) and never tells old from new.
- **PaddleOCR-VL-1.6 as the raster route:** on all four raster controls it read what Docling read and failed where Docling failed, at 22 to 45 times Docling's time per page (101.5 to 184.0 s warm with PaddlePaddle 3.3.1 on the CPU, configured for four threads but observed at about one core on a machine shared and short of memory, against 4.1 to 5.0 s) and 9.2 to 12.0 GiB of memory, citing table boxes only; it stays an evaluation option for a genuine scan the default fails on.
- **Docling for native pages too:** it adds table rows and cell boxes, but its values come from the same text layer, glued the same way, at 2.3 to 3.1 GiB and 13 to 16 s per process.
- **OCRia-nano-1:** its licence excludes use in a productive business workflow (P14).

## Consequences
- (+) Values still come only from the deterministic core; a parser's reading is evidence with a page and a box, and on the four pages one of the two native readings gave the gold values for every code (gold checked against the workbooks for the two July 2026 codes, taken from P14's workbook diff for 6203.60 and from the mandate for 1734.01).
- (+) The raster route runs locally on the CPU from an offline model set of 699 MiB (its environment 1.2 GiB).
- (-) The route predicate is an assumption, not tested: a page whose text layer yields no characters counts as raster, so a scan that carries an OCR text layer, or a mixed page, takes the native route with that layer's errors.
- (-) No route detects a strike on a raster page or separates a wrapped value there; such cells go to review unless the reading matches the workbook as it stands.
- (-) The geometry rule was built on the August 2022 sheets and needs its own tests on other layouts (no cell found on the November 2023 page). Revisit when a genuine scan or mixed page appears, once the default path has run in a Linux ARM64 container, and when more pages per layout have run.

<!-- page-navigation-end:start -->

Previous: [ADR-031: A passage index in PostgreSQL/pgvector, published by revision, beside the tariff records](031-passage-index.md) · [Contents](../index.md) · [Decision register](README.md) · Next: [ADR-033: Local models for the Change Analyst: Qwen3-4B-Instruct-2507, pinned rendering, a capped cloud reference](033-local-models.md)

<!-- page-navigation-end:end -->
