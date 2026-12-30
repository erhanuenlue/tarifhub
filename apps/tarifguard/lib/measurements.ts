import committed from "@/lib/measurements.json";

/**
 * The numbers of the view «Messung». Every one is read from the committed evidence (tests/measurements-source.ts names each file and
 * the row it stands in) into lib/measurements.json, which a unit test holds to that evidence. None is typed here, none is added up,
 * and the view runs nothing.
 */
export interface Measurements {
  /** Closed, dated evidence, by hash; the two pages others still edit are matched by their row alone. */
  sources: { path: string; sha256: string | null }[];
  search: { of: number; words: number; ours: number; reranked: number };
  agent: {
    small: { evidenceOf: number; evidence: [number, number, number]; cases: number; solved: [number, number, number]; evidenceCases: number };
    large: { of: number; fixed: number; agent: number; extended: number };
    page: { same: number; of: number };
  };
  draft: { statements: number; full: number; notFull: number; noLink: number; selections: number; models: string[] };
  check: {
    answers: number;
    least: number;
    judges: { model: string; kappa: number; meets: boolean }[];
    specialist: { model: string; kappa: number };
    /** Another model, asked about the same answers after the four values were known: three passes, the first beside December. */
    remeasured: { model: string; day: string; kappas: [number, number, number]; meets: number };
    /** The re-measured model on new answers of other questions, with the same instruction: three passes, all below the threshold. */
    fresh: { answers: number; day: string; kappas: [number, number, number] };
    claude: { answers: number; author: [number, number, number]; specialist: [number, number, number] };
    statements: { falseOnes: number; falseThrough: number; trueOnes: number; trueHeld: number; passes: number; models: string[] };
    alone: { model: string; passes: number; of: number; text: string };
  };
  answer: { first: [number, number]; again: [number, number]; fresh: [number, number]; third: [number, number]; wrongInFirst: number };
  training: { of: number; runs: [number, number][]; untrained: number; untrainedForgiven: number };
}

export const MEASURED = committed as unknown as Measurements;
