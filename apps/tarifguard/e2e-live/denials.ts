/**
 * Whether a statement denies that a position changed, mirrored from the Analyst service's withhold
 * rule (tools/commentary_rag/product_evidence.py: denies_change and _denied, the change cue), for
 * the live D1 test: a negation up to three words before a change word ("keine Änderung"), or a
 * negated statement whose "dass" clause holds a change verb ("keine Belege dafür, dass sich ...
 * geändert hat"), in a sentence that names the position or points back to it ("dieser Position").
 * A negation followed by a question word ("nennen nicht, welche") is an open question, and a
 * denial about the tariff alone (Taxpunkte, no word about a text) is true for a position whose tax
 * points stayed. Calibrated in CI on the recorded answer of the mocked fixture
 * (tests/unit/live-denials.test.ts).
 */
const NEGATIONS = new Set([
  "kein", "keine", "keinen", "keinem", "keiner", "keines", "nicht", "nichts",
  "fehlt", "fehlen", "fehlende", "fehlenden", "ohne", "weder",
]);
const QUESTIONS = new Set(["welche", "welcher", "welches", "welchen", "wie", "ob", "was", "warum", "wann", "wer", "wo", "weshalb", "wieso"]);
const CHANGE_STEMS = ["änder", "geändert", "anpassung", "angepasst"];
const CHANGE_VERBS = ["geändert", "verändert", "angepasst", "ändert", "änderte"];
const TARIFF = ["tarif", "taxpunkt"];
const TEXTUAL = ["text", "spalte", "wortlaut", "formulierung", "limitation", "bemerkung", "kumulierbar", "verweis"];
const ANAPHORA = /\b(?:diese[rsnm]?|derselben|dieselbe)\s+Position\b/i;

const words = (text: string): string[] => text.toLowerCase().match(/\d+(?:\.\d+)*|[\p{L}\p{N}_]+/gu) ?? [];
const sentences = (text: string): string[] => text.split(/(?<=[.!?])\s+(?=[A-ZÄÖÜ«(])/).filter((s) => s.trim());
const stemmed = (word: string, stems: string[]) => stems.some((s) => word.startsWith(s) || (s.length > 5 && word.includes(s)));

function negatedChange(ws: string[]): boolean {
  for (let n = 0; n < ws.length; n++) {
    if (!stemmed(ws[n], CHANGE_STEMS)) continue;
    for (let m = Math.max(0, n - 3); m < n; m++) {
      if (NEGATIONS.has(ws[m]) && !(m + 1 < ws.length && QUESTIONS.has(ws[m + 1]))) return true;
    }
  }
  return false;
}

function deniesAChange(ws: string[]): boolean {
  if (negatedChange(ws)) return true;
  return ws.some((word, n) => {
    if (!NEGATIONS.has(word) || (n + 1 < ws.length && QUESTIONS.has(ws[n + 1]))) return false;
    const rest = ws.slice(n + 1);
    const at = rest.indexOf("dass");
    return at >= 0 && rest.slice(at + 1).some((w) => CHANGE_VERBS.some((v) => w.startsWith(v)));
  });
}

/** True when a sentence of `text` denies a change of the position `code` (BAG notation). */
export function deniesChange(text: string, code: string): boolean {
  const all = sentences(text);
  return all.some((sentence, at) => {
    const ws = words(sentence);
    if (!deniesAChange(ws)) return false;
    const about = sentence.includes(code) || (ANAPHORA.test(sentence) && all.slice(0, at).join(" ").includes(code));
    if (!about) return false;
    const tariff = ws.some((w) => w === "tp" || TARIFF.some((t) => w.startsWith(t)));
    const textual = ws.some((w) => TEXTUAL.some((t) => w.startsWith(t)));
    return !tariff || textual;
  });
}
