"""What one commentary sentence says about one official change (ADR-035): the words of the
change it carries, and the role it can play. One module, shared by the deterministic brief
(change_brief.py), the section reading (section_reader.py) and the check of a fresh answer
(product_evidence.py), so the three agree on what links a sentence to a change.

* **Content.** A text change's content words are its removed and inserted words without stop
  words, words shorter than three characters, position numbers and the words common to most
  sections. A sentence carries the change by content when it holds two of them, or one inserted
  word with a digit and at least four characters: "SR 811.11" carries the MedBG correction of
  6107.35, the one word "Version" does not carry a new version of the "Bonnes Pratiques".
* **Validity.** A sentence that says from when a change applies ("Diese Änderungen treten per
  1. Juli 2026 in Kraft.").
* **Rationale cue.** A word or construction that gives why: a cause ("weil", "da", "aufgrund"), a
  purpose ("um ... zu", "damit", "sollen"), a decision, a recommendation or an application
  ("entschieden", "empfohlen", "beantragt"), a need ("notwendig") or a defect being corrected
  ("fehlte", "Fehler"). A sentence without one states or describes; it gives no reason by itself.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

CODE = re.compile(r"(?<![\d.])\d{4}\.\d{2}(?!\.?\d)")
STOPWORDS = frozenset(
    "und oder der die das des den dem ein eine einer eines einem einen mit von vom für auf nach "
    "bei im in zu zum zur nicht sowie gemäss ist sind wird werden als an aus bis".split()
)
TOKEN = re.compile(r"[\w.]+")
VALIDITY = re.compile(
    r"\b(?:tritt|treten)\b.*?\b(?:per|am|ab)\b.*?\d{4}.*?\bin Kraft\b", re.IGNORECASE
)
# Cue words, matched whole (CUE_WORDS) or at the start of a lowercased word (CUE_STEMS), listed
# by what they give: cause, purpose or effect sought, decision or application, need, a defect.
CUE_WORDS = frozenset(
    "weil denn deshalb daher darum deswegen weshalb wegen infolge angesichts grund gründe "
    "gründen damit zwecks ziel ziele zweck antrag anträge empfehlung".split()
)
CUE_STEMS = (
    "aufgrund",
    "begründ",
    "soll",
    "einspar",
    "eingespart",
    "einzuspar",
    "sicherzustellen",
    "entschieden",
    "beschlossen",
    "entscheid",
    "empfiehlt",
    "empfohlen",
    "empfahl",
    "beantrag",
    "notwendig",
    "erforderlich",
    "sachgerecht",
    "berücksichtigung",
    "fehlte",
    "fehler",
    "irrtümlich",
    "weicht",
    "abweich",
)
# "da" and "um ... zu" are cues only as conjunctions: "Da dieses Screening ...", ", da der Tarif",
# ", um sicherzustellen" or "um ... zu werden"; "dank" only as a preposition at the start.
CONSTRUCTIONS = (
    re.compile(r"(?:^|[,;:]\s*)da\b", re.IGNORECASE),
    re.compile(r"(?:^|[,;:]\s*)um\b[^.;:]{1,160}?\bzu\b", re.IGNORECASE),
    re.compile(r"^dank\b", re.IGNORECASE),
    re.compile(r"\bmit blick auf\b", re.IGNORECASE),
)


MIN_DESIGNATION = (
    6  # shorter designations are too generic to match as words (change_brief.py)
)


def word(term: str) -> re.Pattern[str]:
    """A term standing on its own: no letter, digit or decimal point joined to either end (the
    rule the deterministic brief names a position by)."""
    return re.compile(r"(?<![\w.])" + re.escape(term) + r"(?![\w]|\.\d)")


def designation(text: str | None) -> re.Pattern[str] | None:
    """The pattern a sentence names a designation by, or None for a missing or too short one;
    compared in the commentary parser's normal form (corpus.normalize)."""
    import corpus  # noqa: PLC0415 - the parser only where a designation is matched

    if not text or len(text.strip()) < MIN_DESIGNATION:
        return None
    return word(corpus.normalize(text.strip()))


CONTEXT_WORDS = 6  # words of context on each side of a text change


def edit(before: str | None, after: str | None) -> tuple[str, str, str, str]:
    """The words two texts differ in (removed, inserted) and both texts around them, compared in
    the commentary parser's normal form."""
    import corpus  # noqa: PLC0415 - the parser only where an edit is compared

    def split(text: str | None) -> list[str]:
        return corpus.normalize(text or "").split(" ") if text and text.strip() else []

    a, b = split(before), split(after)
    head = 0
    while head < min(len(a), len(b)) and a[head] == b[head]:
        head += 1
    tail = 0
    while tail < min(len(a), len(b)) - head and a[-1 - tail] == b[-1 - tail]:
        tail += 1
    removed, inserted = a[head : len(a) - tail], b[head : len(b) - tail]
    lo = max(0, head - CONTEXT_WORDS)

    def shown(words: list[str], end: int) -> str:
        hi = min(len(words), end + CONTEXT_WORDS)
        return (
            ("…" if lo else "")
            + " ".join(words[lo:hi])
            + ("…" if hi < len(words) else "")
        )

    def bare(words: list[str]) -> str:
        return " ".join(w.strip(".,;:") for w in words)

    return (
        bare(removed),
        bare(inserted),
        shown(a, len(a) - tail),
        shown(b, len(b) - tail),
    )


def words_of(text: str) -> set[str]:
    """The words of a text, lowercased, without surrounding points."""
    return {w.strip(".") for w in TOKEN.findall(text.lower())} - {""}


def codes(text: str) -> set[str]:
    """The position numbers a text names (BAG notation)."""
    return set(CODE.findall(text))


def distinctive(removed: str, inserted: str) -> set[str]:
    """The words of a text edit that can ground a link: removed or inserted, lowercased, without
    surrounding punctuation, stop words and words shorter than three characters."""
    words = set()
    for raw in TOKEN.findall(f"{removed} {inserted}".lower()):
        word = raw.strip(".")
        if word and word not in STOPWORDS and len(word) >= 3:
            words.add(word)
    return words


def content_words(removed: str, inserted: str, common: Iterable[str] = ()) -> set[str]:
    """The words that carry a text edit by content: distinctive, not common, not a number of a
    position (a position number links by number, never by content)."""
    return {
        w for w in distinctive(removed, inserted) - set(common) if not CODE.fullmatch(w)
    }


def common(words_by_section: Iterable[set[str]]) -> set[str]:
    """Words in at least half of the sections (at least two): such as the year of every "tritt per
    ... in Kraft", they cannot tell one section's change from another's."""
    sections = list(words_by_section)
    counts: dict[str, int] = {}
    for words in sections:
        for w in words:
            counts[w] = counts.get(w, 0) + 1
    return {w for w, n in counts.items() if n >= max(2, len(sections) / 2)}


def specific_number(word: str) -> bool:
    """An inserted word specific enough to link alone: a digit and at least four characters
    ("811.11", "01.02.2026")."""
    return len(word) >= 4 and any(ch.isdigit() for ch in word)


def _enough(hits: set[str], wanted: set[str], added: set[str]) -> bool:
    """Two content words, and at least three in ten of a long edit's words ("Dank der
    Früherkennung von Schwangeren mit Präeklampsie-Risiko ..." shares two words with a limitation
    of eleven and does not carry it), or one inserted word with a digit and four characters."""
    if any(specific_number(w) and w in added for w in hits):
        return True
    return len(hits) >= max(2, -(-3 * len(wanted) // 10))


def linkable(removed: str, inserted: str, common: Iterable[str] = ()) -> bool:
    """Whether the edit's content words can link a sentence at all; an edit that only inserts
    "kumulierbar" next to a position number cannot, its number links it instead."""
    wanted = content_words(removed, inserted, common)
    return _enough(wanted, wanted, words_of(inserted))


def content_hits(
    text: str, removed: str, inserted: str, common: Iterable[str] = ()
) -> list[str]:
    """The content words of the edit a text carries, sorted, or an empty list when they are too
    few to link it (_enough)."""
    wanted = content_words(removed, inserted, common)
    hits = wanted & words_of(text)
    return sorted(hits) if hits and _enough(hits, wanted, words_of(inserted)) else []


MONTHS = (
    "Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember"
)
# A time limit is validity too: "bleibt bis 30. Juni 2028 in Evaluation", "befristet".
TIME_LIMIT = re.compile(
    rf"\bbefristet\b|\bin Evaluation\b|\bbis (?:am |zum )?\d{{1,2}}\. (?:{MONTHS}) \d{{4}}"
)


def is_validity(text: str) -> bool:
    """The sentence says from when, or until when, a change applies."""
    return VALIDITY.search(text) is not None or TIME_LIMIT.search(text) is not None


IN_FORCE_RULE = "sagt, ab wann die Änderung gilt"


def validity_rules(text: str) -> list[str]:
    """What the sentence says about when a change applies, one shown rule per pattern that matched
    (F09 of the review of 352d7ce): the date in force, then a deadline or an evaluation period
    with the words that name it. A deadline never says from when the change applies."""
    rules = [IN_FORCE_RULE] if VALIDITY.search(text) else []
    limit = TIME_LIMIT.search(text)
    if limit:
        rules.append(f"nennt eine Frist oder Evaluation («{limit[0]}»)")
    return rules


QUOTED = re.compile(r"«[^»]*»|„[^“]*“|^[^«]*»")


def rationale_cue(text: str) -> str | None:
    """The first word or construction in the text that gives a reason, or None. A quoted title
    is not the commentary's own reasoning («... Empfehlungen der SVMT ...»), also where the
    sentence starts inside it."""
    text = QUOTED.sub(" ", text)
    for raw in TOKEN.findall(text.lower()):
        word = raw.strip(".")
        if word in CUE_WORDS or word.startswith(CUE_STEMS):
            return word
    for pattern in CONSTRUCTIONS:
        match = pattern.search(text.strip())
        if match:
            return match.group(0).strip(" ,;:")
    return None
