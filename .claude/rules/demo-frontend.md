---
paths:
  - "apps/**"
---

# TarifGuard Console rules (loaded only when touching apps/)

- **ADR-013 scope guards are law:** master-detail + review form + explain panel, four components (list, detail, review form, explain), plus the read-only coding-check page that ADR-013 acknowledges, the Change Analyst page `/change-analyst` that ADR-013 adds via ADR-030 (2026-12-02) and its read-only stored-runs pages under `/change-analyst/gespeichert` and `/change-analyst/vergleichsarm/gespeichert` that ADR-013 adds (2026-12-20: no write path, no model call). No auth, no patient data, no benchmarking. If any other concept appears, stop and flag it.
- The review form is the only write path that changes a record, and it goes through the ingestion API's review endpoint: never the DB, never `freeze()` directly. The one other write action is the Change Analyst's import button (ADR-035, approved by Erhan on 2026-12-03): it starts the existing deterministic manifest import of an approved edition whose originals the manifest pins by SHA-256; it never edits a value.
- **The original Convergence brand + its visual law are review-blocking** — tokens from `docs/brand/tokens.css`, reference `docs/brand/README.md` (on GitHub only):
  - **Frozen/deterministic values: navy `#0C4A6E` + JetBrains Mono 600 tabular** (`.value-certified`), with version + truncated `record_hash` chips visible.
  - **Every AI output on a labelled surface** (`.ai-content`, labelled "AI-generated", not a billing value), slate regular weight. Never styled like a frozen value, never blended in one component. This includes every place that shows a model's assignment (the Change Analyst's reason status in list rows, totals and the detail header), and the deterministic brief, the original quotation and the model's interpretation stay distinguishable.
  - Semantic states: success `#059669` · warning `#D97706` · error `#DC2626`.
- Brand tokens only (sky `#0EA5E9`, navy `#0C4A6E`, blue `#2563EB`, cyan, slate; Inter + JetBrains Mono via Tailwind config from the tokens file) — **no new colors, no new fonts**. Sky is a signal, not a text colour; white text only on navy/blue/ink-black.
- The logo (`docs/brand/assets/logo-primary.svg`) appears exactly once (header). Sub-products use the naming system + wayfinding accents per the guide — never their own marks.
- Component/smoke tests must assert the visual law: the AI panel renders its label; frozen values render in navy mono with provenance chips.
