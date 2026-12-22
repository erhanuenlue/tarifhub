# Security: npm advisory triage (TarifGuard console)

Counted on 22 December 2026 with npm 10.9.8. "Before" is commit `cbc1a8e`, "after" is the
lockfile beside this file. npm counts packages, not advisories.

| Command | Before | After |
|---|---|---|
| `npm audit` (whole tree) | 23 (4 critical, 6 high, 13 moderate) | 8 (3 critical, 2 high, 3 moderate) |
| `npm audit --omit=dev` (shipped tree) | 2 (moderate: `next`, `semver`) | 0 |

The stub apps `apps/meldepilot` and `apps/kassenflow` went from 15 each, 2 of them shipped, to 0.

## What was raised

- `next` 15.5.28 to 15.5.31. npm listed three advisories: GHSA-7qx7-33qx-rqx2,
  GHSA-f3mh-rxg3-f5g2, GHSA-pc58-hwjq-p385. Eight more of 15 December are not in npm's
  list yet. High: GHSA-4f2j-f7g9-g3gf, GHSA-rq6j-fh97-5944, GHSA-88fg-wmqf-r2vf,
  GHSA-8887-pcm3-cj28, GHSA-7v27-pfr2-q832. Moderate: GHSA-v7pf-f7p7-pj9g, GHSA-v3w4-h9c5-whmh,
  GHSA-ccxq-p9j9-rxm5. Sources: [post](https://nextjs.org/blog/december-2026-security-release),
  [release notes](https://github.com/vercel/next.js/releases/tag/v15.5.31). No lower 15.5 version
  is free of all eleven.
- `semver` 7.8.5 to 7.8.6 (GHSA-rfgr-cjwv-66j6), shipped because `sharp` needs it.
- 13 packages for development: `cross-spawn` (critical); `brace-expansion`, `browserslist`,
  `js-yaml`, `ws` (high); `minimatch`, `postcss-selector-parser`, `baseline-browser-mapping`,
  `@typescript-eslint/eslint-plugin`, `@typescript-eslint/parser`, `@typescript-eslint/type-utils`,
  `@typescript-eslint/typescript-estree`, `@typescript-eslint/utils` (moderate). No direct
  dependency got a new major.
- `next` still asks for `postcss` 8.4.31; the `overrides` in `package.json` replace it by 8.5.32.

## What the console ships

`npm run build` writes the server to `.next/standalone`; `node .next/standalone/server.js` starts
it, with `.next/static` and `public` copied into that folder under the same names. It holds `next`
15.5.31, `semver` 7.8.6, `sharp` 0.35.5 and `postcss` 8.5.32, and none of the eight packages below:
only the unit tests use those.

## What remains

While `vitest run` ran, neither Vitest nor Vite opened a network port; three test files open their
own, for mock APIs, a test server and `next dev`. No script passes `--ui`, `--api` or `--host`;
`@vitest/ui` and `@vitest/browser` are not installed.

| Package | Severity | Advisories | An attacker would need | Why not here | npm offers |
|---|---|---|---|---|---|
| `vitest` | critical | GHSA-5xrq-8626-4rwp; moderate GHSA-82fw-gwwq-j7x9, see `@vitest/mocker` | the Vitest UI or API server open to the network, or UI or Browser Mode on Windows | none of them is started | `vitest` 5.1.2 |
| `tinypool` | critical | GHSA-5gmw-xhrv-c9v3, GHSA-85c8-ppgw-ccpr | to have changed `Object.prototype` in the main Vitest process | see below | `vitest` 5.1.2 |
| `vite` | critical | GHSA-p4f5-76q4-ffq7; high GHSA-587h-7wmj-h5pm; moderate GHSA-4w7w-66w2-5vf9, GHSA-fx2h-pf6j-xcff, GHSA-rq7h-c2jc-7f22, GHSA-v6wh-96g9-6wx3, GHSA-698v-4r3x-3vcv, GHSA-r825-w8mm-5pxw; low GHSA-9jrq-w75r-8gcw | to reach a running Vite development server | Next serves the console; Vitest loads Vite without a port | `vite` 8.4.5 |
| `parse5` | high | GHSA-wp8c-jm64-5g84 | to pass it HTML with two low surrogates (half characters) in a row, which raises an error | only the unit tests use it, without outside HTML | `jsdom` 31.3.0 |
| `jsdom` | high | through `parse5` | as `parse5` | as `parse5` | `jsdom` 31.3.0 |
| `@vitest/mocker` | moderate | GHSA-82fw-gwwq-j7x9, GHSA-qxg6-89mg-rqv8 | a development server with its plugin, or Browser Mode | neither is used | `vitest` 5.1.2 |
| `esbuild` | moderate | GHSA-67mh-4wv8-2f99 | esbuild's own development server | Vite only translates and bundles code with it | `vite` 8.4.5 |
| `vite-node` | moderate | through `vite` | as `vite` | as `vite` | `vitest` 5.1.2 |

**Two conditions hold.** For `tinypool`, GHSA-85c8-ppgw-ccpr needs a caller that passes its own
options to `run()`, and Vitest does. It also needs a changed `Object.prototype` in the main Vitest
process. No way to do that is known here. That is no proof that there is none: the process also
reads environment variables and messages from the test processes. For GHSA-5gmw-xhrv-c9v3, Vitest
sets both options itself. For `vite`, GHSA-rq7h-c2jc-7f22 needs a system other than Windows, as
here, but also a Vite server open to the network: there is none.

Each remaining fix is a new major of `vitest`, `vite` or `jsdom`. That replaces the test tools just
before the submission of 8 January 2027 and changes nothing that is shipped, so it waits.
`npm audit fix --force` would install all three at once, so it is not run.

## Limits

This is a judgement of one day; new advisories appear. npm does not see code that Next.js carries
prebuilt inside its own package. To count again, from the repository root:

```bash
(cd apps/tarifguard && npm audit --omit=dev)
(cd apps/tarifguard && npm audit)
```

Expected: `found 0 vulnerabilities`, then `8 vulnerabilities (3 moderate, 2 high, 3 critical)`.
Earlier: on 20 June 2026 npm reported seven packages (1 critical, 1 high, 5 moderate), and `postcss`
was raised. On 29 October 2026 `next`, `sharp` and `zod` were raised and the shipped tree was at 0.
