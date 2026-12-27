# TarifGuard Console

The trust surface of the tarifhub platform: a thin **Next.js (App Router, React + Tailwind)**
console over the deterministic Python serving API. It renders frozen records verbatim and
carries the product's trust story; it has no billing logic of its own.

Four components (ADR-013 scope: no auth, no patient data, no benchmarking, no state library):

| Surface | Route | Talks to |
|---|---|---|
| Master list | `/search` | `GET /api/v1/search` (semantic) + `GET /api/v1/tariffs` (browse) |
| Detail panel | `/tariffs/{system}/{code}` | `GET /api/v1/tariffs/{system}/{code}` (+ `GET /api/v1/explain` for history/cross-walk) |
| Review form | `/review` | the console's BFF `POST /api/review` (the one write path; freeze server-side) |
| Explain panel | `/explain` | `GET /api/v1/explain?code=` (deterministic, labelled AI surface) |

A small ADR-013-accepted **coding-check** page (`/coding-check`) does structural lookups
(`GET /api/v1/tariffs/{system}/{code}` per position): no combinability verdict is computed here.

## Two boundaries this app respects

1. **Determinism.** TarifGuard is read-only over serving. Every value it shows (tax points,
   price, validity) is an unaltered frozen record relayed verbatim. It never computes, rounds,
   or mutates a billing value. The one write path (the review form) goes through the API and
   freezes server-side; it never touches the database and never calls `freeze()` directly.
2. **De-identification.** Patient identifiers never leave Swiss infrastructure. The explain
   seam takes a **tariff code only**; any optional free-text context is scrubbed by
   `lib/deident.ts` (the only sanctioned identifier-scrubber) and shown as an audit, never
   forwarded. See ADR-012 and `AGENTS.md`.

## The visual law (review-blocking)

Mirrored from `docs/brand/tokens.css`: frozen/deterministic values render `.value-certified`
(navy + JetBrains Mono 600, tabular) with version + truncated `record_hash` chips; AI output
renders on a labelled `.ai-content` slate surface ("AI-generated, not a billing value") and is
never styled like, or blended with, a frozen value.

## Layout

```
apps/tarifguard/
├─ app/
│  ├─ layout.tsx                     shell + brand header (logo once)
│  ├─ page.tsx                       landing + visual-law legend
│  ├─ search/page.tsx                master list (search + browse)
│  ├─ tariffs/[system]/[code]/page.tsx  detail panel (server component)
│  ├─ review/page.tsx                review form (the one write path)
│  ├─ explain/page.tsx               labelled AI explain panel
│  ├─ coding-check/page.tsx          structural coding check
│  └─ api/                           server-side proxies (keep SERVING_BASE_URL server-side)
│     ├─ search/route.ts · tariffs/route.ts
│     ├─ review/route.ts             BFF: queue + approve/correct (freeze server-side)
│     ├─ explain/route.ts            code-only seam + de-identification audit
│     └─ coding-check/route.ts
├─ components/                       NavBar, TariffCard, DetailPanel, ReviewForm, brand primitives
└─ lib/  api.ts (typed serving client + contracts) · deident.ts · review-fixtures.ts
```

The browser never holds `SERVING_BASE_URL`: pages call same-origin handlers under `app/api/*`,
which run server-side via `lib/api.ts`.

## Run locally

Requires Node 22 (the version CI uses). Without any backend, the console starts with fixture data:

```bash
cd apps/tarifguard
npm ci
npm run dev:mock
```

The console is then at <http://localhost:3000>. `dev:mock` (`tests/dev-mock.mjs`) runs the two mock APIs of the browser tests in one process
(on `MOCK_PORT` or 8789 and `MOCK_ANALYST_PORT` or 8788) and `next dev` pointed at both; Ctrl-C stops all three. All
three answer on this machine only; `npm run dev:mock -- -H 0.0.0.0` opens the console to the network. The records
are hand-written examples, and the Change Analyst page shows recorded answers: no model is called.

With the real serving API: `services/serving` (`tarifhub_serving.main:app`) has to run on port 8000 with a database that
holds frozen records ([`services/serving/README.md`](../../services/serving/README.md)):

```bash
cd apps/tarifguard
SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev -- -H 127.0.0.1
```

`npm run lint`, `npm run build` and `npm test` (Vitest tests, one of which starts `npm run dev:mock`,
+ a Playwright smoke against a mocked API) are the CI gates; CI runs the Playwright half in four shards (`.github/workflows/ci.yml`). The smoke is fully
offline (a mock serving server + fixture review queue), so it is deterministic and needs no
live backend. It owns isolated ports: the smoke serves the console on `127.0.0.1:3100` and the mock on
`127.0.0.1:8799` by default, and never reuses a pre-existing server. Override with
`PLAYWRIGHT_WEB_PORT` / `PLAYWRIGHT_MOCK_PORT`, or set `PLAYWRIGHT_REUSE=1` to reuse a server you
started yourself.

Ports of their own do not make it safe to run the tests next to a development server started from this
directory (`npm run dev` or `npm run dev:mock`): every `next dev` writes the same `.next`. Checked on
2026-12-08: next to a console in use on `:3000`, 19 browser tests failed; next to an idle one the tests
passed and that console then answered 404 on `/`. Stop it first.

## Environment

| Variable | Purpose |
|---|---|
| `SERVING_BASE_URL` | Base URL of the deterministic serving API. Required, with no default: while it is unset or not a plain `http(s)` address (one with a user name or password counts as none), no request is made; the search, explain and coding check routes answer 502, and they and the detail page say that the address is not set up (`lib/api.ts`). Server-side only; never exposed to the browser. |
| `ANALYST_BASE_URL` | Base URL of the Change Analyst API. While it is unset, the `/change-analyst` page reports that the service is not configured. Server-side only. |
| `INGEST_BASE_URL` | Optional. When set, the review BFF proxies approve/correct to the future ingestion review endpoint; otherwise it serves fixtures and simulates the server-side freeze. |
