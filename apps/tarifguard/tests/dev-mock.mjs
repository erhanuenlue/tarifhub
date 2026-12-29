/**
 * The console with data and no backend: `npm run dev:mock`. It runs the two mock APIs of the
 * offline browser tests in this process (mock-serving.mjs: hand-written fixture records, not BAG
 * data; mock-analyst.mjs: a brief recorded from the real Change Analyst API) and starts `next dev`
 * pointed at both. The mocks listen on MOCK_PORT or 8789 and on MOCK_ANALYST_PORT or 8788.
 * All three answer on this machine only (127.0.0.1). Arguments go on to `next dev`
 * (`npm run dev:mock -- -p 3001`); `-- -H 0.0.0.0` opens the console to the network. Stop it before a test run: two
 * `next dev` in one directory share `.next` and break each other.
 */
import { spawn } from "node:child_process";
import { createRequire } from "node:module";

process.env.MOCK_PORT ??= "8789";
process.env.MOCK_ANALYST_PORT ??= "8788";
process.env.MOCK_EVIDENCE ??= "real"; // a reader sees the answers with the author's approvals, not those made for the tests
await import("./mock-serving.mjs");
await import("./mock-analyst.mjs");

const next = spawn(
  process.execPath,
  [createRequire(import.meta.url).resolve("next/dist/bin/next"), "dev", "-p", "3000", "-H", "127.0.0.1", ...process.argv.slice(2)],
  {
    stdio: "inherit",
    env: {
      ...process.env,
      SERVING_BASE_URL: `http://127.0.0.1:${process.env.MOCK_PORT}`,
      ANALYST_BASE_URL: `http://127.0.0.1:${process.env.MOCK_ANALYST_PORT}`,
    },
  },
);
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => next.kill(signal));
next.on("exit", (code) => process.exit(code ?? 0));
