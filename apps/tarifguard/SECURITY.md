# Security: npm advisory triage (TarifGuard console)

Counted on 22 and 31 December 2026, last with npm 10.9.9 for the lockfile beside this file. npm counts
packages, not advisories.

| Command | 22 December, at `cbc1a8e` | after the update that day | 31 December, at `02a8c88` | now |
|---|---|---|---|---|
| `npm audit` (whole tree) | 23 (4 critical, 6 high, 13 moderate) | 8 (3 critical, 2 high, 3 moderate) | 10 (3 critical, 2 high, 5 moderate) | 0 |
| `npm audit --omit=dev` (shipped tree) | 2 (moderate: `next`, `semver`) | 0 | 0 | 0 |

Two placeholder apps of the inherited base, only in the repository on GitHub, went from 15 each, 2 of them shipped, to 0.

## What was raised on 31 December

Only tools for tests and style checks. The versions of the shipped packages are the same as before.

- `vitest` 2.1.9 to 4.1.12, `vite` 5.4.21 to 6.4.6 and `jsdom` 25.0.1 to 27.4.0, each the smallest
  major with a version free of advisories. They bring `parse5` 8.1.1 and `esbuild` 0.25.12; `tinypool` and `vite-node` are gone.
- `minimatch` 11.0.22 to 11.0.31 and `@isaacs/nonrecursive-glob-match` 1.1.10 to 1.1.14
  (GHSA-p9q2-3w37-w9wr, GHSA-69rp-mmxg-f33g, both moderate and new since 22 December). The style check uses them.
- One unit test, on the logo, now walks the elements in the order of the document. The new `jsdom` returns the
  matches of a list of selectors in another order.

npm 11 wrote the lockfile, because npm 10.9.9 stopped with an error of its own at this update. `npm ci` with npm 10
installs from it.

## What was raised on 22 December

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
15.5.31, `semver` 7.8.6, `sharp` 0.35.5 and `postcss` 8.5.32, and none of the test tools.

## Limits

This is a judgement of one day; new advisories appear. npm does not see code that Next.js carries
prebuilt inside its own package. To count again, from the repository root:

```bash
(cd apps/tarifguard && npm audit --omit=dev)
(cd apps/tarifguard && npm audit)
```

Expected, as of 31 December 2026: `found 0 vulnerabilities`, twice.
Earlier: on 20 June 2026 npm reported seven packages (1 critical, 1 high, 5 moderate), and `postcss`
was raised. On 29 October 2026 `next`, `sharp` and `zod` were raised and the shipped tree was at 0.
