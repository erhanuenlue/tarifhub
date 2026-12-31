import type { Health } from "@/lib/ai-health";
import { longDate } from "@/lib/analyst";
import { namesQuestion, type RunView } from "@/lib/ai-run";
import { SELECTIONS, type Selection } from "@/lib/evidence";

/**
 * The words of the page /change-analyst that depend on data. The wording is Erhan's (approved on 28 December 2026); change none
 * without asking him. Numbers stand in words up to twelve.
 */
const NUMBERS = ["null", "eine", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf"];

/** A number of feminine things (Aussagen, Stellen, Suchen): in words up to twelve. */
export const inWords = (n: number): string => NUMBERS[n] ?? String(n);
export const capital = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);
export const listed = (parts: string[]): string => (parts.length < 2 ? parts.join("") : parts.slice(0, -1).join(", ") + " und " + parts[parts.length - 1]);

/** "62.6 Sekunden", "USD 0.76". */
export const seconds = (ms: number): string => (ms / 1000).toFixed(1) + " Sekunden";
export const dollars = (usd: number): string => "USD " + usd.toFixed(2);

/** A Claude model by its name, any other by its ID. */
export function modelName(id: string): string {
  const claude = /^claude-([a-z]+)-(\d+)-(\d+)$/.exec(id);
  return claude ? `Claude ${capital(claude[1])} ${claude[2]}.${claude[3]}` : id;
}
export const modelPlace = (model: string, route: string): string => modelName(model) + (route === "local" ? " auf diesem Rechner" : " in der Cloud");

/** What answers behind the button, from the API's health alone. */
export function whoAnswers(health: Health | null): string {
  if (!health) return "";
  if (health.mock) return "Mock, kein Sprachmodell";
  if (!health.configured) return "Kein Sprachmodell eingerichtet";
  return health.route === "local" ? "Lokales Modell, auf diesem Rechner" : "Claude, in der Cloud";
}

/* The question ------------------------------------------------------------------------------- */

export const TWO_TARIFFS = "pair-a";
export const questionTitle = (id: string): string => (id === TWO_TARIFFS ? "Zwei Tarife ändern sich am selben Tag. Warum?" : "Was hat sich geändert, und warum?");

/** The asked positions with their names, as the list of the six questions writes them. */
export function askedPositions(selection: Selection): { position: string; name: string }[] {
  return selection.positions.map((position) => {
    const own = SELECTIONS.find((s) => s.positions.length === 1 && s.positions[0] === position);
    return { position, name: own ? own.label.slice(position.length + 1) : "" };
  });
}

/* Suche -------------------------------------------------------------------------------------- */

export const SEARCHING = "Code und ein Suchmodell suchen passende Stellen beim BAG";

export function searchHeadline(view: RunView, positions: string[]): string {
  if (!view.start) return SEARCHING;
  const n = capital(inWords(view.start.length));
  const one = view.start.length === 1;
  if (view.start.length && view.start.every((p) => namesQuestion(p, positions)))
    return `${n} Stelle${one ? "" : "n"} ${one ? "nennt" : "nennen"} die Position${positions.length > 1 ? "en" : ""} oder das Datum`;
  return `Code und Suchmodell wählen ${inWords(view.start.length)} Stelle${one ? "" : "n"}`;
}

/* Agent -------------------------------------------------------------------------------------- */

export function agentHeadline(view: RunView): string {
  if (view.searches.length > 1) return "Das Modell sucht zweimal mit eigenen Wörtern weiter (KI-Text)";
  if (view.searches.length) return "Das reicht dem Modell nicht, es sucht selbst weiter";
  if (!view.couldSearch) return "Für eine Suche des Modells ist keine mehr frei";
  return view.running === "agent" ? "Das Modell liest und entscheidet" : "Das Modell entscheidet: Diese Stellen reichen";
}

export const AGAIN = "Der erste Anlauf brachte keinen Entwurf, das Modell beginnt noch einmal.";
export const reads = (n: number): string =>
  n === 1 ? "Genügt die eine Stelle, schreibt es. Fehlt etwas, sucht es weiter." : `Genügen die ${inWords(n)} Stellen, schreibt es. Fehlt etwas, sucht es weiter.`;
export const ENOUGH = "Es sucht nicht weiter und schreibt den Entwurf.";
export const NONE_LEFT = "Code hat schon nachgesucht, weil eine Position in keiner Stelle vorkam. Erlaubt sind zwei Suchen.";

const newPassages = (n: number): string => (n === 0 ? "keine neue Stelle" : n === 1 ? "eine neue Stelle" : `${inWords(n)} neue Stellen`);
export const codeFinds = (n: number): string => `Code findet mit diesen Wörtern ${newPassages(n)}`;
export const codeFound = (n: number): string => `Code hat damit gesucht und ${newPassages(n)} gefunden.`;

/** How many of the shown statements rest on the model's own search: the words in bold and the rest of the sentence. */
export function restsOnSearch(shown: number, withFound: number, searches: number): [string, string] | null {
  if (!shown) return null;
  const from = searches > 1 ? "diesen Suchen" : "dieser Suche";
  if (shown === 1) return ["Die gezeigte Aussage", ` hat ${withFound ? "eine" : "keine"} Stelle aus ${from} als Beleg.`];
  const many = withFound === 0 ? "Keine" : capital(inWords(withFound));
  return [`${many} der ${inWords(shown)} gezeigten Aussagen`, ` ${withFound > 1 ? "haben" : "hat"} eine Stelle aus ${from} als Beleg.`];
}

/* Entwurf ------------------------------------------------------------------------------------ */

export const draftHeadline = (n: number): string =>
  n === 1 ? "Das Modell schreibt eine Aussage und nennt Belege" : `Das Modell schreibt ${inWords(n)} Aussagen und nennt Belege`;
export const WRITING = "Das Modell schreibt den Entwurf";

/** What code told the model beside the question, from the facts that were sent: only what they really hold. */
export function givenFacts(facts: string): string {
  const fixed = facts.split("\n").filter((l) => l.startsWith("Satz in fester Form:")).length;
  const changed = facts.split("\n").filter((l) => /^- \d{4}\.\d{2} /.test(l)).length;
  const what =
    fixed > 1 ? "die geprüften Tarifwerte als fertige Sätze"
    : fixed === 1 ? "der geprüfte Tarifwert als fertiger Satz"
    : changed > 1 ? "die geprüften Änderungen"
    : "die geprüfte Änderung";
  const date = facts.includes("Belegtes Inkrafttreten");
  const link = facts.includes("Belegter Zusammenhang");
  const where = date && link ? "Datum und Zusammenhang" : date ? "das Datum" : link ? "den Zusammenhang" : null;
  return `Von Code: ${what}${where ? `, und welche Stelle ${where} nennt` : ""}.`;
}

export function givenPassages(view: Pick<RunView, "start" | "found">): string {
  const [first, own] = [view.start?.length ?? 0, view.found.length];
  if (!own) return `${capital(inWords(first))}, ${first === 1 ? "von" : "alle von"} Code.`;
  return `${capital(inWords(first + own))}: ${inWords(first)} von Code, ${inWords(own)} aus der eigenen Suche.`;
}

/* Prüfung ------------------------------------------------------------------------------------ */

export const checkingHeadline = (n: number): string =>
  n === 1 ? "Eine Aussage ist geschrieben, jetzt wird sie nachgelesen" : `${capital(inWords(n))} Aussagen sind geschrieben, jetzt werden sie nachgelesen`;
export const checkers = (models: number | null): string =>
  models === null || models === 0 ? "Code" : `Code und ${models === 1 ? "ein Prüfmodell" : inWords(models) + " Prüfmodelle"} in der Cloud`;

export function checkedHeadline(released: number, all: number): string {
  if (!released) return "Keine Aussage besteht";
  const held = all - released;
  const stand = released === 1 ? "Eine Aussage besteht" : `${capital(inWords(released))} Aussagen bestehen`;
  if (!held) return released === 1 ? stand : `Alle ${inWords(released)} Aussagen bestehen`;
  return `${stand}, ${held === 1 ? "eine wird" : inWords(held) + " werden"} nicht gezeigt`;
}

/** What a draft leaves open, beside the check's result. Nothing is said where no reason is known to be missing: that is no praise. */
export function missingReasons({ open, all }: { open: number; all: number }): string | null {
  if (!open) return null;
  if (open === all) return all === 1 ? "Hier fehlt der freigegebene Grund." : `Hier fehlen alle ${all} freigegebenen Gründe.`;
  return `Hier ${open === 1 ? "fehlt" : "fehlen"} mindestens ${open} von ${all} freigegebenen Gründen.`;
}

/** Which shown statements rest on a passage. */
export function restOnPassage(numbers: number[]): string {
  if (!numbers.length) return "Keine gezeigte Aussage hat diese Stelle als Beleg.";
  if (numbers.length === 1) return `Die Aussage ${numbers[0]} hat diese Stelle als Beleg.`;
  return `Die Aussagen ${listed(numbers.map(String))} haben diese Stelle als Beleg.`;
}

export const NOT_RUN = "Für diese Schritte braucht es ein Sprachmodell. Hier ist keines eingerichtet.";
export const editionDate = longDate;

/** A passage's words as the column holds them: a long one ends with "…", the original has the rest. */
export function longText(text: string, most = 430): string {
  const plain = text.replace(/\s+/g, " ").trim();
  if (plain.length <= most) return plain;
  return plain.slice(0, plain.lastIndexOf(" ", most)) + " …";
}
