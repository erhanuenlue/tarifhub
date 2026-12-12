"""The Z3 change extractor's contract: one rendering path, strict parsing and the regex arm.

The extractor reads one sentence of a BAG commentary and the date of its edition and returns
change records (ADR-034): the positions the sentence names that changed in that edition, the kind
of change (``art``), the date it applies from, the tax-point values the sentence itself
states, and where in the sentence the evidence and a documented reason stand, as character
offsets. It runs outside the value path: it computes no tariff value and writes nothing, and its
records are compared only with the deterministic list diff.

* :func:`render` is the one function that builds what the model sees, for training and for
  generation, in the layout of the chat template pinned at ``MODEL_REVISION`` (vendored under
  ``templates/``, SHA-256 ``TEMPLATE_SHA256``). That template writes an empty think block before
  every assistant answer in a history but not into the generation prompt; :func:`render` puts the
  block into the generation prompt, so a training string is the generation prompt plus the target
  plus the end-of-turn marker, byte for byte (P06 traced the adapter's invalid JSON to this gap).
* :func:`parse_output` reads a model answer under the contract; anything else is a failure with
  no records, never a substitute value.
* :func:`regex_extract` is the deterministic third arm of the comparison.

Offsets index into the sentence as given: Unicode NFC with every whitespace run folded to one
space (:func:`normalize`, the form of the training sentences and of ``corpus.normalize``), Python
string indices, end exclusive.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

HERE = Path(__file__).resolve().parent

MODEL = "mlx-community/Qwen3-4B-Instruct-2507-4bit"
MODEL_REVISION = "50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b"
SOURCE_MODEL = "Qwen/Qwen3-4B-Instruct-2507"  # revision cdbee75f17c0 (P13), Apache-2.0
TEMPLATE_FILE = HERE / "templates" / "qwen3-4b-instruct-2507-4bit-50d42775.jinja"
TEMPLATE_SHA256 = "40c21f34cf67d8c760ef72f8ad3ae5afad514299d4b06e91dd9a8d705af7b541"

ARTEN = ("tarif", "neu", "gestrichen", "text")
FIELDS = ("position", "art", "gueltig_ab", "tp_alt", "tp_neu", "beleg", "begruendung")

IM_START = "<|im_start|>"
IM_END = "<|im_end|>"
THINK = "<think>\n\n</think>\n\n"
END_OF_TURN = IM_END + "\n"

# Copied verbatim from tools/commentary_rag/change_brief.py (_ANY_CODE at bce31b8, _PAIR at
# 39349c8), the patterns the probe's commentary_mentions.py (vendored in probe_records/) used to
# build the training sentences. Deduplicate with the Change Brief when the branches meet.
_ANY_CODE = re.compile(r"(?<![\d.])(\d{4}\.\d{2})(?!\d)")
_NUMBER = r"\d+(?:[.,]\d+)?"
_PAIR = re.compile(
    rf"\bvon ({_NUMBER}) (?:TP |Taxpunkten? )?auf ({_NUMBER}) (?:TP|Taxpunkte)\b"
)

# A number written as a token of its own: 0 in "auf 0 Taxpunkte" counts, the 0 inside 3186.00 or
# a date such as 29.11.2021 does not.
_NUMBER_TOKEN = re.compile(r"(?<![\d.,:])\d+(?:[.,]\d+)?(?![\d]|[.,:]\d)")
_POSITION = re.compile(r"\d{4}\.\d{2}")

# The sentence splitter of the probe's commentary_mentions.py (vendored in probe_records/), which
# cut the training sentences: a sentence ends at . ! or ? before whitespace and a capital, quote or parenthesis,
# unless the word before is an abbreviation, an ordinal (1.) or a single letter.
_SENTENCE_END = re.compile(r"[.!?](?=\s+[A-ZÄÖÜ«„\"(])")
_ABBREVIATIONS = frozenset(
    (
        "Nr.",
        "Pos.",
        "Abs.",
        "Art.",
        "z.B.",
        "bzw.",
        "ca.",
        "Bst.",
        "lit.",
        "u.a.",
        "inkl.",
        "d.h.",
        "resp.",
        "vgl.",
        "S.",
        "Ziff.",
        "Kap.",
        "al.",
        "Dr.",
        "Prof.",
        "evtl.",
        "sog.",
        "usw.",
        "etc.",
        "Anh.",
        "gem.",
        "Fr.",
        "CHF.",
        "min.",
        "max.",
    )
)

SYSTEM_PROMPT = (
    "Du extrahierst aus einem Satz eines BAG-Kommentars zur Analysenliste die Positionsänderungen "
    "der genannten Fassung. Antworte nur mit JSON: "
    '{"aenderungen":[{"position","art","gueltig_ab","tp_alt","tp_neu","beleg","begruendung"}]}. '
    "position: Positionsnummer NNNN.NN, wie im Satz genannt. "
    "art: Liste aus tarif (Taxpunkte geändert), neu (Position neu aufgenommen), gestrichen "
    "(Position gestrichen), text (Bezeichnung, Limitation oder andere Textspalte geändert). "
    "gueltig_ab: das Datum der Fassung (JJJJ-MM-TT). "
    "tp_alt, tp_neu: alter und neuer Taxpunktwert als Text, nur wenn die Zahl im Satz steht, "
    "sonst null. "
    "beleg: [Start, Ende] des Satzausschnitts, der die Änderung zeigt, als Zeichen-Offsets in den "
    "Satz (das erste Zeichen hat Offset 0, Ende exklusiv). "
    "begruendung: [Start, Ende] des Ausschnitts mit der im Satz genannten Begründung der "
    "Änderung, sonst null. "
    "Nennt der Satz eine Position, die sich in dieser Fassung nicht ändert, gib sie nicht aus; "
    'ändert sich nichts, antworte {"aenderungen":[]}.'
)


class ExtractorInputError(ValueError):
    """An input the extractor refuses: special-token text or a malformed edition date."""


@dataclass(frozen=True)
class Decoding:
    """Greedy decoding, the same for every arm and run: temperature 0 and one token cap."""

    max_tokens: int
    temperature: float = 0.0


@dataclass(frozen=True)
class Rendering:
    """What the model sees (``prompt``), what it learns to answer (``completion``, training
    only) and how it decodes. The training string is ``prompt + completion``."""

    prompt: str
    completion: str | None
    decoding: Decoding

    @property
    def text(self) -> str:
        """The training string (prompt and completion), or the prompt alone without a target."""

        return self.prompt + (self.completion or "")


@dataclass(frozen=True)
class ChangeRecord:
    """One change record: a position of the sentence and what changed in the given edition."""

    position: str
    art: tuple[str, ...]
    gueltig_ab: str
    tp_alt: str | None
    tp_neu: str | None
    beleg: tuple[int, int] | None
    begruendung: tuple[int, int] | None

    def to_json(self) -> dict:
        """The record in the contract's JSON shape and key order."""

        return {
            "position": self.position,
            "art": list(self.art),
            "gueltig_ab": self.gueltig_ab,
            "tp_alt": self.tp_alt,
            "tp_neu": self.tp_neu,
            "beleg": list(self.beleg) if self.beleg is not None else None,
            "begruendung": list(self.begruendung)
            if self.begruendung is not None
            else None,
        }

    @classmethod
    def from_json(cls, data: dict) -> ChangeRecord:
        """A record from :meth:`to_json`'s shape (gold files, recorded predictions)."""

        return cls(
            position=data["position"],
            art=tuple(data["art"]),
            gueltig_ab=data["gueltig_ab"],
            tp_alt=data["tp_alt"],
            tp_neu=data["tp_neu"],
            beleg=tuple(data["beleg"]) if data["beleg"] is not None else None,
            begruendung=tuple(data["begruendung"])
            if data["begruendung"] is not None
            else None,
        )


@dataclass(frozen=True)
class Parsed:
    """A model answer read under the contract.

    ``json_valid``: the text is one JSON value. ``contract_valid``: it is the contract's object
    with every key and type; only then are there records. A span outside the sentence keeps its
    record but is dropped (``invalid_spans`` counts it).
    """

    json_valid: bool
    contract_valid: bool
    records: tuple[ChangeRecord, ...]
    error: str | None
    invalid_spans: int = 0


def normalize(text: str) -> str:
    """NFC with every whitespace run folded to one space: the form offsets index into."""

    return " ".join(unicodedata.normalize("NFC", text).split())


def template_sha256() -> str:
    """SHA-256 of the vendored chat template."""

    return hashlib.sha256(TEMPLATE_FILE.read_bytes()).hexdigest()


def user_message(edition: str, sentence: str) -> str:
    """The user turn: the edition date and the sentence, nothing else."""

    return f"Fassung: {edition}\nSatz: {sentence}"


def render(
    edition: str, sentence: str, *, max_tokens: int, target: str | None = None
) -> Rendering:
    """The prompt, the training completion and the decoding for one sentence.

    The layout is the pinned template's for a system and a user message with the generation
    prompt, followed by the empty think block the template writes before a stored answer. With
    ``target`` the completion is the target and the end-of-turn marker.
    """

    _check_input(edition, sentence)
    prompt = (
        f"{IM_START}system\n{SYSTEM_PROMPT}{IM_END}\n"
        f"{IM_START}user\n{user_message(edition, sentence)}{IM_END}\n"
        f"{IM_START}assistant\n{THINK}"
    )
    completion = None if target is None else target + END_OF_TURN
    return Rendering(
        prompt=prompt, completion=completion, decoding=Decoding(max_tokens=max_tokens)
    )


def max_new_tokens(targets: Iterable[str]) -> int:
    """The token cap: twice the longest target with its end-of-turn marker, in UTF-8 bytes.

    A token covers at least one byte, so the cap is at least twice the longest gold answer in
    tokens, whatever the tokenizer.
    """

    longest = max((len((t + END_OF_TURN).encode("utf-8")) for t in targets), default=0)
    if not longest:
        raise ValueError("no targets to size the output cap")
    return 2 * longest


def target_json(records: Iterable[ChangeRecord]) -> str:
    """The answer the model is trained to give: compact JSON in the contract's key order."""

    return json.dumps(
        {"aenderungen": [r.to_json() for r in records]},
        ensure_ascii=False,
        separators=(",", ":"),
    )


def parse_output(text: str, sentence: str, *, truncated: bool = False) -> Parsed:
    """Read one model answer for ``sentence`` under the contract.

    A truncated answer (the token cap was reached) is a failure even if it parses.
    """

    if truncated:
        return Parsed(False, False, (), "truncated at the token cap")
    try:
        data = json.loads(text.strip())
    except json.JSONDecodeError as error:
        return Parsed(False, False, (), f"invalid JSON: {error.msg}")
    if not isinstance(data, dict) or not isinstance(data.get("aenderungen"), list):
        return Parsed(True, False, (), "contract: no list under 'aenderungen'")
    records, invalid_spans = [], 0
    for index, item in enumerate(data["aenderungen"]):
        problem = _contract_problem(item)
        if problem:
            return Parsed(True, False, (), f"contract: item {index}: {problem}")
        beleg = _span(item["beleg"], sentence)
        reason = (
            None
            if item["begruendung"] is None
            else _span(item["begruendung"], sentence)
        )
        invalid_spans += (beleg is None) + (
            item["begruendung"] is not None and reason is None
        )
        records.append(
            ChangeRecord(
                position=item["position"],
                art=tuple(a for a in ARTEN if a in item["art"]),
                gueltig_ab=item["gueltig_ab"],
                tp_alt=_number_text(item["tp_alt"]),
                tp_neu=_number_text(item["tp_neu"]),
                beleg=beleg,
                begruendung=reason,
            )
        )
    return Parsed(True, True, tuple(records), None, invalid_spans)


def mentions(sentence: str) -> list[tuple[str, int, int]]:
    """Every position code the sentence writes, with its offsets, in reading order."""

    return [(m.group(1), m.start(1), m.end(1)) for m in _ANY_CODE.finditer(sentence)]


def stated_numbers(sentence: str) -> frozenset[Decimal]:
    """Every number the sentence writes as a token of its own, as a decimal (21,6 reads 21.6)."""

    return frozenset(_decimal(m.group(0)) for m in _NUMBER_TOKEN.finditer(sentence))


def is_stated(value: str | None, sentence: str) -> bool:
    """Whether ``value`` is a number the sentence writes as a token (rule 5)."""

    if value is None:
        return False
    number = _decimal(value)
    return number is not None and number in stated_numbers(sentence)


def regex_extract(sentence: str, edition: str) -> tuple[ChangeRecord, ...]:
    """The regex arm: every code by ``_ANY_CODE``, a TP pair by ``_PAIR`` only in a sentence with
    exactly one code and one pair (then ``art`` is tarif, otherwise empty), the edition date as
    ``gueltig_ab``, the first mention of the code as evidence and no reason. Deterministic, free."""

    first: dict[str, tuple[int, int]] = {}
    for code, start, end in mentions(sentence):
        first.setdefault(code, (start, end))
    pairs = _PAIR.findall(sentence)
    single = len(first) == 1 and len(pairs) == 1
    return tuple(
        ChangeRecord(
            position=code,
            art=("tarif",) if single else (),
            gueltig_ab=edition,
            tp_alt=pairs[0][0].replace(",", ".") if single else None,
            tp_neu=pairs[0][1].replace(",", ".") if single else None,
            beleg=span,
            begruendung=None,
        )
        for code, span in first.items()
    )


def split_sentences(text: str) -> list[tuple[int, int]]:
    """Sentence spans of a normalized text, cut as the training sentences were cut.

    Each span is stripped of surrounding whitespace, so ``text[start:end]`` is the sentence.
    """

    spans, start = [], 0
    for match in _SENTENCE_END.finditer(text):
        end = match.end()
        last = text[start:end].rsplit(" ", maxsplit=1)[-1]
        if (
            last in _ABBREVIATIONS
            or re.fullmatch(r"\d{1,2}\.", last)
            or re.fullmatch(r"[A-Za-z]\.", last)
        ):
            continue
        spans.append(_stripped(text, start, end))
        start = end
    if text[start:].strip():
        spans.append(_stripped(text, start, len(text)))
    return [s for s in spans if s[0] < s[1]]


def _check_input(edition: str, sentence: str) -> None:
    try:
        date.fromisoformat(edition)
    except ValueError as error:
        raise ExtractorInputError(f"edition {edition!r} is not an ISO date") from error
    if "<|" in sentence or "|>" in sentence:
        raise ExtractorInputError("the sentence contains special-token text")


def _contract_problem(item: object) -> str | None:
    if not isinstance(item, dict):
        return "not an object"
    missing = [f for f in FIELDS if f not in item]
    if missing:
        return f"missing {', '.join(missing)}"
    if not isinstance(item["position"], str) or not _POSITION.fullmatch(
        item["position"]
    ):
        return "position is not NNNN.NN"
    art = item["art"]
    if (
        not isinstance(art, list)
        or not all(isinstance(a, str) and a in ARTEN for a in art)
        or len(set(art)) != len(art)
    ):
        return "art is not a list of distinct kinds"
    if not isinstance(item["gueltig_ab"], str) or not _iso_date(item["gueltig_ab"]):
        return "gueltig_ab is not an ISO date"
    for key in ("tp_alt", "tp_neu"):
        value = item[key]
        if value is not None and (isinstance(value, bool) or _decimal(value) is None):
            return f"{key} is not a number or null"
    if not _pair(item["beleg"]):
        return "beleg is not [start, end]"
    if item["begruendung"] is not None and not _pair(item["begruendung"]):
        return "begruendung is not [start, end] or null"
    return None


def _pair(value: object) -> bool:
    return (
        isinstance(value, list)
        and len(value) == 2
        and all(isinstance(v, int) and not isinstance(v, bool) for v in value)
    )


def _span(value: list[int], sentence: str) -> tuple[int, int] | None:
    start, end = value
    return (start, end) if 0 <= start < end <= len(sentence) else None


def _iso_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return len(value) == 10


def _decimal(value: object) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return None
    try:
        number = Decimal(str(value).strip().replace(",", "."))
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def _number_text(value: object) -> str | None:
    return None if value is None else str(value).strip().replace(",", ".")


def _stripped(text: str, start: int, end: int) -> tuple[int, int]:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end
