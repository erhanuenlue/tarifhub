import committed from "@/lib/v02-check-models.json";

/** The check models of a stored run by name, from its committed record (tests/v02-source.ts). A response of the API names none
 * (#182), so a run without such a record has none here. */
export interface StoredCheckModels {
  run_id: string;
  source: string;
  first: string[];
  second: string[];
}

const KNOWN: StoredCheckModels = committed;

export const checkModelsOf = (runId: string): StoredCheckModels | null => (runId === KNOWN.run_id ? KNOWN : null);
