import { writeFileSync } from "node:fs";
import path from "node:path";

import { checkModelsOf } from "@/lib/ai-stored";
import committed from "@/lib/v02-check-models.json";

import { readCheckModels } from "../v02-source";

/** Run with WRITE_V02=1 to write lib/v02-check-models.json afresh from the committed record. */
it("names the check models of V02 as its committed record does, and those of no other run", () => {
  const fresh = readCheckModels();
  if (process.env.WRITE_V02 === "1") writeFileSync(path.join(__dirname, "../../lib/v02-check-models.json"), JSON.stringify(fresh, null, 2) + "\n");
  expect(committed).toEqual(fresh);
  expect(checkModelsOf(fresh.run_id)).toEqual(fresh);
  expect(fresh.first).toEqual(["gpt-6-luna", "gpt-6.3-astra"]);
  expect(checkModelsOf("ca-20261228T140500Z-00000000")).toBeNull();
});
