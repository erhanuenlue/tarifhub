#!/usr/bin/env python3
"""submission_check: stale statements a grader must not find in the submitted repository. Stdlib only.

Each rule names a statement that was true once and is false on main (issue #138). The check
searches every tracked text file, minus the paths a rule exempts, and exits 1 on any match.

Usage:
  python3 tools/submission_check.py        # list matches; exit 1 if there is one
"""

import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(
    os.environ.get("CAS_ROOT") or pathlib.Path(__file__).resolve().parents[1]
)

# --- the boundary rule ------------------------------------------------------------------------------
# False on main: a sentence that says the lecturer confirmed the boundary or the commit. True, and never
# to fail: a sentence that denies it, asks for it or is about something else. One regular expression
# cannot tell these apart, because a negation belongs to one part of the sentence ("the boundary, not the
# commit"). The rule therefore reads a sentence clause by clause. What no reading of the words decides
# passes: a that-clause ("confirmed that a boundary is needed"), a contrast without a verb of its own
# ("den Commit nicht, die Grenze schon") and a future or wish ("wird bestätigt", "must be confirmed").
# Two claims pass as well, as an accepted limit: a time straight after the noun ("confirmed the commit
# yesterday", "the boundary after the meeting"), and a German subject with an adjective or in the plural.

_THING = r"\b(?:grenze|abgrenzung|boundary|commit|530f850)\b(?!-|\s+(?:messages?|hash(?:es)?|history|dates?|ids?)\b)"
_WHO = r"\b(?:lecturer|dozent(?:in|en)?|dozierenden?)\b"
_CONFIRMED = r"\b(?:confirmed|confirms|bestätigt(?:e[nrms]?)?)\b"
_MODAL_MAY = r"(?<!\bin )(?<!\d )may(?!\s+\d)"  # not the month
_SHA = r"(?:\s+[0-9a-f]{7,40}\b)?"
_ARTICLE = r"(?:the|a|an|any|this|that|our|his|her|die|der|das|den|dem|des|eine[nrms]?|ein|diese[nrms]?|unsere[nrms]?)"
_DET = rf"(?:{_ARTICLE}\s+)?"
_PREPOSITION = (r"(?:of|for|at|in|on|with|from|to|about|by|bei|beim|mit|zu|zur|zum|an|am|im|auf|für|nach|vor|seit|aus|"
                r"von|vom|über|ohne|durch|gegen|laut|neben)")
_HELPER = r"(?:was|were|is|are|has|have|had|been|wurden?|ist|sind|war|waren|hat|haben|hatte)"
_ADVERB = r"(?:\w+ly|also|already|again|later|then|since|in writing|schriftlich|auch|bereits|schon)"

NOT_ONLY = re.compile(r"\b(?:not only|nicht nur)\b")
# "The boundary between X and Y": its "and" joins no clauses.
BETWEEN = re.compile(rf"\b(?:between|zwischen)(?:\s+(?!(?:and|und)\b)\S+){{1,6}}\s+(?:and|und)(?:\s+(?!{_HELPER}\b|{_CONFIRMED})[\w-]+){{1,4}}")
NEGATED = re.compile(r"\b(?:no|not|never|none|nobody|nothing|nowhere|nor|cannot|hardly|kein\w*|nicht|nichts|nie|niemals|niemand|"
                     r"nirgends|kaum|weder|neither|false|wrong|untrue|stale|falsch|veraltet)\b|n['’]t\b"
                     rf"|\b(?:ohne|without)\s+{_DET}(?:\w+\s+)?{_WHO}")  # but "ohne Vorbehalt" denies nothing
OPEN = re.compile(rf"\b(?:must|should|shall|could|would|{_MODAL_MAY}|might|can|will|to be|needs?|muss|müsste|soll\w*|kann|könnte|"
                  r"würden?|wird|werden)\b")
_OPEN_LEAD = r"(?:if|whether|until|unless|before|once|ob|wenn|falls|sobald|bis|bevor)"
_LEAD = r"(?:but|aber|sondern|because|weil|while|während|and|und|or|oder|so|also|auch)"
JOINT = re.compile(rf"\s*[,;:]\s*|\s[-–—]\s|\s+(?=(?:{_LEAD}|{_OPEN_LEAD}|which|that|dass)\b)")
SENTENCE_END = re.compile(r"(?<![\s.]\w)(?<!\b\d\d)[.!?](?=[\s\"'“”»)]|$)|[\n|]")

THING = re.compile(rf"{_DET}(?:\w+\s+)?{_THING}{_SHA}(?:\s+(?:in writing|schriftlich))?")
WHO = re.compile(rf"{_DET}{_WHO}")
CONFIRMED = re.compile(_CONFIRMED)
# The noun hangs on another word: "the date of the commit", "zur Abgrenzung", "der Umfang der Grenze".
OBLIQUE = re.compile(rf"\b(?:{_PREPOSITION}\s+{_DET}|(?:dem|des)\s+|(?:der|einer|dieser|unserer)\s+(?!.*commit$))"
                     r"(?:(?!bestätigt)\w+e[nrms]?\s+)?\S+$")
# The subject confirms the noun itself, not "the commit author" or that "the commit was missing".
ACTIVE = re.compile(rf"(?P<who>{WHO.pattern})(?:\s+\w+){{0,6}}?\s+(?:confirmed|confirms)\s+(?:{_ADVERB}\s+)*{THING.pattern}"
                    rf"(?=$|\s+(?:{_PREPOSITION}|{_ADVERB}|as|via|during|today|too|again)\b)")
# German, in any order: the one who confirms is a subject ("der ...") or follows "vom", "von", "durch", "mit".
AGENT = re.compile(r"\b(?:vom|von|durch|mit)\b(?:\s+(?!ohne\b)\w+){0,4}?\s+(?:dozent(?:in|en)?|dozierenden?)\b"
                   r"|\b(?:der|ein|unser)\s+(?:dozent|dozierende)\b|\b(?:die|eine|unsere)\s+(?:dozentin|dozierende)\b"
                   r"|^(?:dozent(?:in)?|dozierende)\b")
PASSIVE = re.compile(rf"({_THING}){_SHA}(?:\s+(?:at|of|from|in|on)(?:\s+(?!{_HELPER}\b)\w+){{1,4}}?)?(?:\s+(?:{_HELPER}|{_ADVERB}))*"
                     rf"\s+confirmed(?:\s+\w+){{0,4}}?\s+by\s+(?:\w+\s+){{0,3}}?{_WHO}")


def says_confirmed(clause):
    """Does this one clause say that the lecturer confirmed the boundary or the commit?"""
    if NEGATED.search(clause) or OPEN.search(clause):
        return False
    if any(not re.search(rf"\b{_PREPOSITION}\s+$", clause[: m.start("who")]) for m in ACTIVE.finditer(clause)):
        return True
    if re.search(r"\bbestätigt", clause) and AGENT.search(clause):
        return any(not OBLIQUE.search(clause[: m.end()]) for m in re.finditer(_THING, clause))
    return any(not OBLIQUE.search(clause[: m.end(1)]) for m in PASSIVE.finditer(clause))


def with_boundary(clause):
    """The clause up to its verb, with the boundary as the object; '' for a clause that denies or asks."""
    verb = CONFIRMED.search(clause)
    return clause[: verb.end()] + " the boundary" if verb and not NEGATED.search(clause) and not OPEN.search(clause) else ""


def completed(lead, clause, before, opening):
    """The clause, and the full clauses it stands for when it leaves out what the sentence said already."""
    yield clause
    if re.match(rf"{_CONFIRMED}|{_HELPER}\b", clause):  # "..., was confirmed by ...": the subject came first
        subject = THING.match(opening) or WHO.match(opening)
        if subject:
            yield f"{subject.group(0)} {clause}"
    if WHO.fullmatch(before) or re.fullmatch(rf"{WHO.pattern}(?:\s+{_CONFIRMED})?|{THING.pattern}\s+{_CONFIRMED}", clause):
        yield f"{before} und {clause}"  # "the lecturer and Erhan ...", "by Erhan and the lecturer"
    if THING.fullmatch(clause) and not NEGATED.search(clause) and re.search(_WHO, before):
        yield with_boundary(before)  # "confirmed the date and the boundary"
    if re.match(r"(?:which|that|die|den|der|das|welche[nrs]?)\b", lead) and re.search(rf"{_THING}{_SHA}$", before):
        relative = re.sub(r"^\w+\s+", "", clause)  # "the boundary, which the lecturer confirmed"
        yield f"the boundary {relative}"
        yield with_boundary(relative)


def claims_confirmation(sentence):
    """Does the sentence (lower case, on one line) make the claim in any of its clauses?"""
    if any(claims_confirmation(inner) for inner in re.findall(r"\(([^()]*)\)", sentence)):
        return True
    sentence = re.sub(r"\([^()]*\)", " ", sentence)
    sentence = NOT_ONLY.sub(" ", sentence)
    sentence = BETWEEN.sub(lambda m: " nicht " if NEGATED.search(m.group(0)) else " ", sentence)  # keep a denial it holds
    if re.search(r"\bweder\b", sentence):
        sentence = re.sub(r"\bnoch\b", "nicht", sentence)  # "weder ..., noch ...": the second half is denied too
    leads = [c for c in (re.sub(r"\s+", " ", c).strip(" -–—+") for c in JOINT.split(sentence)) if c]
    clauses = [re.sub(rf"^(?:{_LEAD}\s+)+", "", c) for c in leads]
    for i, (lead, clause) in enumerate(zip(leads, clauses)):
        before = clauses[i - 1] if i else ""
        if re.match(r"(?:that|dass)\b", lead) and (NEGATED.search(sentence) or not re.search(rf"{_THING}{_SHA}$", before)):
            return False  # what the sentence says about its that-clause decides, not the clause
        if re.match(_OPEN_LEAD + r"\b", clause):
            continue
        # After "and" the subject is the last clause's; after a mere comma an insertion ended.
        opening = before if i < 2 or re.match(_LEAD + r"\b", lead) else clauses[i - 2]
        if any(says_confirmed(c) for c in completed(lead, clause, before, opening)):
            return True
    return False


class BoundaryClaims:
    """Stands in RULES where the other rules have a compiled pattern: `search` and `finditer`."""

    def __init__(self, start):
        self.start = lambda: start

    @classmethod
    def finditer(cls, text):
        flat = re.sub(r"[*_`>#]", " ", text)
        flat = re.sub(r"\n(?=[ \t]*[^\s|+\d-])", " ", flat).lower()  # a wrapped paragraph line; same length
        begin = 0
        for end in [*SENTENCE_END.finditer(flat), None]:
            stop, mark = (end.start(), end.group(0)) if end else (len(flat), "")
            sentence, first = flat[begin:stop], begin
            begin = end.end() if end else stop
            verb = re.search(_CONFIRMED, sentence)
            if mark != "?" and verb and re.search(_WHO, sentence) and claims_confirmation(sentence):
                yield cls(first + verb.start())

    @classmethod
    def search(cls, text):
        return next(cls.finditer(text), None)


# --- the status rule --------------------------------------------------------------------------------
# An accepted decision still called proposed, in prose ("ADR-031 (proposed)", over a link, a line end or
# a list such as "ADR-026 and ADR-031 are ...") or as a row of a register. Between the number and the
# word stand only a link, more numbers, punctuation and a verb of state: "was proposed on" and "then
# proposed" tell a history and pass, and so does a decision that is still open.

_ACCEPTED = r"0(?:29|30|31|35)"
_LINK = r"(?:\]\([^)\s]*\))?"
_FILL = r"(?:[ \t,;:()*_|\u2013\u2014-]|\n(?![ \t]*\n))*"  # an empty line ends the sentence
_MORE = rf"(?:(?:[ \t,/]|\band\b|\bund\b|\bor\b|\bto\b|\bbis\b)+\[?ADR[- ]0\d\d\b{_LINK})*"
CALLED_PROPOSED = re.compile(
    rf"ADR[- ]{_ACCEPTED}\b{_LINK}{_MORE}{_FILL}(?:(?:is|are|still|now|currently|status)\b{_FILL})*proposed\b"
    rf"|^[ \t]*\|[ \t]*\[?{_ACCEPTED}\]?(?:\([^)\s]*\))?[ \t]*\|[^|\n]*\|[ \t]*proposed\b",
    re.IGNORECASE | re.MULTILINE,
)


# (rule id, pattern, why it is stale, exempt paths)
RULES = [
    (
        "z4-pending",
        re.compile(r"report of the protected run is pending"),
        "the Z4 protected run is reported in docs/evidence/2026-12-11-z4-primary-run.md",
        set(),
    ),
    (
        "z4-two-raters",
        re.compile(r"Bewertung durch zwei Personen"),
        "the reference of Z4 is one person; docs/evidence/2026-12-26-second-rating/README.md compares a second one",
        set(),
    ),
    (
        "offline-414",
        re.compile(r"Offline tests, all 414"),
        "the commentary tool has far more offline tests than 414",
        set(),
    ),
    (
        "adr-accepted-not-proposed",
        CALLED_PROPOSED,
        "ADR-029, ADR-030, ADR-031 and ADR-035 are accepted",
        set(),
    ),
    (
        "boundary-confirmed",
        BoundaryClaims,
        "the lecturer confirmed no boundary and no commit in writing; ABGRENZUNG.md states the boundary",
        set(),
    ),
    (
        "copy-tool-missing",
        re.compile(
            r"(?i)\bno (?:ffhs )?copy tool\b|kein(?:en)? kopier-?werkzeug|\bno ABGRENZUNG\.md\b"
            r"|kein(?:e)? ABGRENZUNG\.md"
        ),
        "tools/ffhs_copy.py builds the FFHS copy and ABGRENZUNG.md is on main",
        set(),
    ),
]

# Words without which a case-insensitive rule cannot match: a cheap test before its regex.
NEEDS = {
    "adr-accepted-not-proposed": ("proposed",),
    "boundary-confirmed": ("dozent", "dozierend", "lecturer"),
    "copy-tool-missing": ("copy tool", "kopier", "abgrenzung.md"),
}

SELF = "tools/submission_check.py"


def tracked_files():
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    ).stdout
    return [p for p in out.decode("utf-8").split("\0") if p and p != SELF]


def matches():
    found = []
    for rel in tracked_files():
        path = ROOT / rel
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        lower = text.lower()
        for rule_id, pattern, why, exempt in RULES:
            if rel in exempt or not any(w in lower for w in NEEDS.get(rule_id, ("",))):
                continue
            for m in pattern.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                found.append((rel, line, rule_id, why))
    return found


def main():
    found = matches()
    for rel, line, rule_id, why in found:
        print(f"{rel}:{line}: [{rule_id}] {why}")
    print(f"submission_check: {len(found)} stale statement(s)")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
