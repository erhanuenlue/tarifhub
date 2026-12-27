/**
 * The name of the course the inherited base came from, as patterns: no page and no source file of
 * the console may name it, in any spelling. Every pattern and probe is joined from parts, so that no
 * line of any file spells the name, this one included (tools/ffhs_copy.py, on GitHub only, does the same).
 */
const ASSISTED = "assis" + "ted";
const SOFTWARE = "soft" + "ware";
const ENGINEERING = "engin" + "eering";
const SHORT = ["A", "I", "S", "E"];

export const COURSE = [
  new RegExp(`ai[-\\s]?${ASSISTED}`, "i"),
  new RegExp(`${ASSISTED}[-\\s]+${SOFTWARE}`, "i"),
  new RegExp(`${SOFTWARE}[-\\s]?${ENGINEERING}`, "i"),
  new RegExp(`\\b${SHORT.join("")}\\b`),
  new RegExp(`\\b${SHORT.slice(0, 2).join("")}-${SHORT.slice(2).join("")}\\b`, "i"),
];

const word = (part: string) => part[0].toUpperCase() + part.slice(1);

/** Spellings the patterns must find: the full name, a lower-case part of it, its second half, and
 * the short form with and without a dash. */
export const PROBES = [
  `CAS AI-${word(ASSISTED)} ${word(SOFTWARE)} ${word(ENGINEERING)}`,
  `ai ${ASSISTED}`,
  `${word(SOFTWARE)} ${word(ENGINEERING)}`,
  SHORT.join(""),
  SHORT.slice(0, 2).join("") + "-" + SHORT.slice(2).join(""),
];
