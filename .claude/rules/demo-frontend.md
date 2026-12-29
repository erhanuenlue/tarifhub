---
paths:
  - "apps/**"
---

# TarifGuard Console rules (loaded only when touching apps/)

- **ADR-013 scope guards are law:** master-detail + review form + explain panel, four components (list, detail, review form, explain), plus the read-only coding-check page that ADR-013 acknowledges, the Change Analyst page `/change-analyst` that ADR-013 adds via ADR-030 (2026-12-02) and its read-only stored-runs pages under `/change-analyst/gespeichert` and `/change-analyst/vergleichsarm/gespeichert` that ADR-013 adds (2026-12-20: no write path, no model call), and the three views of `/change-analyst` that ADR-013 adds (2026-12-28: «Vorbereitung», «Frage», «Messung»; the former page is `/change-analyst/alle-aenderungen`). No auth, no patient data, no benchmarking: «Messung» shows committed results and starts nothing. If any other concept appears, stop and flag it.
- The review form is the only write path that changes a record, and it goes through the ingestion API's review endpoint: never the DB, never `freeze()` directly. The one other write action is the Change Analyst's import button (ADR-035, approved by Erhan on 2026-12-03): it starts the existing deterministic manifest import of an approved edition whose originals the manifest pins by SHA-256; it never edits a value.
- **The original Convergence brand + its visual law are review-blocking** — tokens from `docs/brand/tokens.css`, reference `docs/brand/README.md` (on GitHub only):
  - **Frozen/deterministic values: navy `#0C4A6E` + JetBrains Mono 600 tabular** (`.value-certified`), with version + truncated `record_hash` chips visible. One exception: a live answer on `/change-analyst/alle-aenderungen` holds them under «Belege» of the same value, one click away (Erhan's wish of 2026-12-23, `docs/brand/README.md`).
  - **Every AI output on a labelled surface** (`.ai-content`, labelled "AI-generated", not a billing value), slate regular weight. Never styled like a frozen value, never blended in one component. This includes every place that shows a model's assignment (the Change Analyst's reason status in list rows, totals and the detail header), and the deterministic brief, the original quotation and the model's interpretation stay distinguishable.
  - **On `/change-analyst`** the label is German: «KI-Text, kein Abrechnungswert» on a surface, «(KI-Text)» behind the model's own search words (`docs/brand/README.md`, 2026-12-28). Every other page keeps the English label. A model's statement stands there only after the whole release gate, never on the stage «Antwort», and nothing on the page moves without a message of the server.
  - Semantic states: success `#059669` · warning `#D97706` · error `#DC2626`.
- Brand tokens only (sky `#0EA5E9`, navy `#0C4A6E`, blue `#2563EB`, cyan, slate; Inter + JetBrains Mono via Tailwind config from the tokens file) — **no new colors, no new fonts**. Sky is a signal, not a text colour; white text only on navy/blue/ink-black.
- The logo (`docs/brand/assets/logo-primary.svg`) appears exactly once (header; `/change-analyst` has its own header in place of the navigation bar). Sub-products use the naming system + wayfinding accents per the guide — never their own marks.
- Component/smoke tests must assert the visual law: the AI panel renders its label; frozen values render in navy mono with provenance chips.
