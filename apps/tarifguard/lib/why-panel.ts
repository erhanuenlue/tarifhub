import committed from "@/lib/why-panel.json";

/**
 * The numbers of the panel "Warum die Belegantwort" on the comparison page. They are read from two
 * committed evidence files (tests/why-panel-source.ts names them) into lib/why-panel.json, which a
 * unit test keeps equal to those files; nothing here is typed by hand.
 */
export interface Fraction {
  count: number;
  of: number;
}

/** One judge of the Z4 run, in the order of the source file's tables. The console names no
 * judge model (#184): the panel numbers them, and the source file names them. */
export interface WhyJudge {
  kind: string;
  kappa: number;
  control_ja: Fraction;
  control_with_partly: Fraction;
  meets: boolean;
}

export interface WhyPanel {
  sources: { path: string; sha256: string }[];
  z4: {
    answers: number;
    reference: { ja: number; teilweise: number; nein: number };
    control_answers: number;
    kappa_min: number;
    false_acceptance_max: number;
    judges: WhyJudge[];
  };
  pair_b: { released: number; belegt: number; teilweise: number; nicht_belegt: number };
}

export const WHY_PANEL: WhyPanel = committed;
