"""The release gate of an answer (issue #182): the one place that decides what a user may see.

A model statement leaves the API only when it is confirmed: by every judge of the source check
(``claim_verifier``, the strict policy) or by the code against the officially confirmed brief
(``brief_confirmation``); and only when every number in it has a place it comes from
(``number_guard``). It also needs a source place that code has checked and the reader can open
(``_placed``, issue #194): the passages it cites, or the amendment rows the code confirmed it by.
Beside those rows a cited passage is shown only when it prints every number of the statement
(``_beside``). Everything else is named with a mark and a plain reason, without its wording.
Missing-evidence entries carry facts that no check reads as facts, so they are only counted.

After all of that comes the second check (``second_check``, issue #184), in the mode the caller
names: ``enforced`` shows a statement of the judges' path only with a usable «belegt» of the second
judge. It can only withhold. ``gate`` has no default for it: a caller that names no mode gets no
answer.

Beside it, at the same time and over the same statements, runs the third check (``position_check``):
does the statement apply to the asked position? It can only withhold too, and it is off until a route
switches it on. Where both withhold a statement, the reader sees the second check's reason. It comes
in behind everything the gate withholds without it, the attribution included, so nothing comes back
because of it; then the attribution reads once more what is still shown.

First among the checks on the remaining statements comes attribution (``attribution``, issue
#192): an explanation stands only beside the position its section is about. It runs in every mode.

The product's routes name two more checks that go with it (``PRODUCT``): a statement is shown only when
its text is whole, not broken off and without a mark of the prompt in it (``statement_text``), and when
the source says of an amount in it what the answer says, whose it is and whether it was decided or only
proposed (``amount_context``). Both only withhold and neither changes a text. A replay of recorded
decisions names none of the two (``RECORDED``): those were taken without them.

The gate fails closed: with the source check off, failed or not run, only what the code confirmed
is released, and the result says so; the same holds for an enforced second check.

Who decided and what the reader is told are kept apart (#207). Per statement the run record holds
the kind the check returned (``kind``), the decision's ``cause`` and the public ``reason`` with its
``basis``. The reason is chosen last (``_worded``), from what each check could establish: a judge's
verdict is worded as a judgment, a code check as what the code could or could not confirm, and a more
specific reason is shown only where it was established on its own (a number that stands in none of
the complete cited passages). Choosing it never changes what is released.

``gate`` returns both sides: ``answer`` and ``verification`` for the response, and ``protocol``
(the raw answer, each verdict with its judge and probability, what the second judge said, and the
decision per statement) for the run record on disk.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial

import amount_context
import attribution
import brief_confirmation
import claim_verifier
import number_guard
import number_guard as reading  # the words of a reason: never swapped for another guard to measure
import position_check
import product_evidence
import second_check
import statement_text

VERSION = "answer-gate/7"  # 7: the edition a confirmed statement names (F07)

NAMES = {"claims": "Aussage", "missing_evidence": "Fehlende Evidenz"}

# Why a statement is not released: a closed vocabulary in plain German, shown as it stands here. A
# judge's verdict is worded as a judgment; a code check says what the code could or could not confirm.
_OFF = "Die Quellenprüfung lief nicht"
BRIEF_UNCONFIRMED = "brief_unconfirmed"
REASONS = {
    BRIEF_UNCONFIRMED: "Die Prüfung konnte diese Angabe anhand der amtlichen Belege nicht bestätigen",
    "uncheckable": "Die Prüfung konnte die Zahlen oder Daten der Aussage nicht eindeutig zuordnen",
    "citation_unrelated": (
        "Die Prüfung konnte die zitierten Passagen nicht der genannten Position zuordnen"
    ),
    "uncited": "Die Aussage zitiert keine Passage",
    "source_contradicts": (
        "Mindestens ein Prüfmodell bewertet die Aussage als widersprüchlich zu den geprüften Belegen"
    ),
    "code_judge_disagree": (
        "Der Code bestätigt die Aussage am Änderungsdokument, mindestens ein Prüfmodell bewertet sie "
        "aber als widersprüchlich zu den geprüften Belegen"
    ),
    "judges_disagree": (
        "Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt"
    ),
    "says_nothing": "Kein Prüfmodell hat die Aussage mit der erforderlichen Sicherheit bestätigt",
    "call_failed": "Mindestens ein Prüfmodell lieferte kein verwertbares Urteil",
    "number_not_in_citation": (
        "Die Zahlenprüfung konnte diese Angabe in den zitierten Passagen nicht bestätigen"
    ),
    "place_not_cited": "Die Aussage nennt eine Stelle, an der die zitierten Passagen nicht stehen",
    "not_in_named_passage": (
        "Die Zahlenprüfung konnte diese Angabe in der genannten Passage nicht bestätigen"
    ),
    "no_key": f"{_OFF} (kein Schlüssel für die Prüfmodelle)",
    "switched_off": f"{_OFF} (ausgeschaltet)",
    "not_configured": f"{_OFF} (keine Prüfmodelle eingerichtet)",
    # every call failed or came back without a verdict (a refusal is an answer): it ran
    "no_judge_answered": "Die Quellenprüfung lieferte kein verwertbares Urteil",
    "not_judged": "Kein Prüfmodell hat ein Urteil zu dieser Aussage geliefert",
    "no_checked_place": "Die Prüfung konnte für die Aussage keinen prüfbaren Quellenort feststellen",
    "judge_partly": (
        "Das zweite Prüfmodell bewertet die Aussage als in den zitierten Passagen nur teilweise belegt"
    ),
    "judge_unsupported": (
        "Das zweite Prüfmodell bewertet die Aussage als in den zitierten Passagen nicht belegt"
    ),
    "judge_quote_invalid": "Die Prüfung der zitierten Textstellen war nicht vollständig erfolgreich",
    "judge_no_verdict": "Die zweite Prüfung lieferte kein verwertbares Ergebnis",
    attribution.FOREIGN_REASON: (
        "Die Begründung stammt aus einem Abschnitt zu einer anderen Position als der, zu der die "
        "Aussage steht"
    ),
    attribution.UNCLEAR_REASON: attribution.NEUTRAL_REASON,
    attribution.FOREIGN_SECTION: (
        "Die Aussage nennt keine Position, und die zitierten Passagen gehören zu einer anderen"
    ),
    attribution.UNCLEAR_SUBJECT: attribution.NEUTRAL_SECTION,
    "missing_evidence": "Hinweise des Modells auf fehlende Belege werden nicht übernommen",
}
# Causes the gate no longer gives, with the reason they were shown with: earlier run records keep them.
# «Widerspricht» was the default of every kind KINDS did not list, also where no rule can show a
# contradiction (#207).
RETIRED = {"contradicts_brief": "Widerspricht den amtlichen Belegen"}
# Every kind of product_evidence.verify and claim_verifier.check, by cause; there is no default.
KINDS = {
    # the code could not confirm the statement against the brief (no rule of these proves a
    # contradiction: each has a true statement it fires on)
    **dict.fromkeys(
        (
            "change",
            "relationship",
            "reason",
            "validity",
            "mention",
            "value",
            "single_value",
            "position_status",
            "validity_date",
        ),
        BRIEF_UNCONFIRMED,
    ),
    "uncheckable": "uncheckable",
    "validity_open": "uncheckable",
    "reason_citation": "citation_unrelated",
    "validity_citation": "citation_unrelated",
    "uncited": "uncited",
    # a judge's verdict
    "source_contradicts": "source_contradicts",
    "gap_stated_by_source": "source_contradicts",
}
GUARD_CAUSES = ("place_not_cited", "number_not_in_citation", "not_in_named_passage")
SHOWN_NUMBERS = 3  # numbers a reason names; more are counted

# The checks over what is still shown, in the order a reader sees it. Each takes (claims, rows, positions,
# records) and gives what it withholds, by index.
LastCheck = Callable[..., Mapping[int, attribution.Held]]


def _by_section(*read) -> Mapping[int, attribution.Held]:
    """The attribution, looked up when it runs: a replay of what ran before it sets it aside."""
    return attribution.withheld(*read)


RECORDED: tuple[LastCheck, ...] = (_by_section,)
# Preserve every veto of RECORDED first. Removing a broken subject can otherwise make a
# following statement appear to refer to the asked position instead.
PRODUCT_ONLY: tuple[LastCheck, ...] = (
    partial(statement_text.withheld, after=amount_context.RULE),
    amount_context.withheld,
)
PRODUCT: tuple[LastCheck, ...] = (*RECORDED, *PRODUCT_ONLY)
_HELD_REASONS = REASONS | statement_text.REASONS | amount_context.REASONS


@dataclass(frozen=True)
class Gated:
    """An answer behind the gate: what the API returns, and what the run record keeps."""

    answer: dict | None
    verification: dict
    protocol: dict


def _off_cause(source: Mapping) -> str | None:
    """Why no judge read the statements, or None when the source check ran."""
    if source["status"] == "failed":
        return "no_judge_answered"
    if source["status"] != "off":
        return None
    reason = source.get("reason") or ""
    if reason == "no judge key set":
        return "no_key"
    return "switched_off" if reason == f"{claim_verifier.SWITCH}=off" else "not_configured"


def _listed(numbers: Sequence[str], glue: str) -> str:
    """The first ``SHOWN_NUMBERS`` of ``numbers``, and how many more there are."""
    more = len(numbers) - SHOWN_NUMBERS
    return glue.join(numbers[:SHOWN_NUMBERS]) + (f" und {more} weitere" if more > 0 else "")


def _misplaced(place: number_guard.Place, citations: int) -> str:
    """The plain reason of an address that is not that of the cited passages."""
    named, cited = _listed(place.named, " und "), _listed(place.cited, " und ")
    passages, stand, come = (
        ("die zitierte Passage", "steht", "stammt")
        if citations == 1
        else ("die zitierten Passagen", "stehen", "stammen")
    )
    return {
        "passage": "Die Aussage nennt eine Passagen-ID, die sie so nicht zitiert",
        "other_document": (
            f"Die Prüfung liest Abschnitt {named} der Aussage als Abschnitt eines anderen "
            "Dokuments, zitiert ist der Kommentar"
        ),
        "section": f"Die Aussage nennt Abschnitt {named}, {passages} {stand} in Abschnitt {cited}",
        "page": f"Die Aussage nennt Seite {named}, {passages} {stand} auf Seite {cited}",
        "edition": (
            f"Die Aussage nennt die Ausgabe {named}, {passages} {come} aus der Ausgabe {cited}"
        ),
    }[place.kind]


def _held_back(found: number_guard.Check, citations: int) -> tuple[str, str] | None:
    """(cause, plain reason) of what the number guard holds against a statement: a wrong address
    first, since the user is sent there, then the numbers, each one named."""
    if not found:
        return None
    if found.misplaced:
        return "place_not_cited", _misplaced(found.misplaced[0], citations)
    cause = "number_not_in_citation" if found.missing else "not_in_named_passage"
    return cause, f"{REASONS[cause]}: {_listed(found.missing or found.misattributed, ' · ')}"


def _placed(
    by: str, citations: Sequence[str], anchors: Sequence[Mapping], passages: Mapping[str, Mapping]
) -> bool:
    """The release condition (#194): a shown statement has a checked place the reader can open. By
    the judges: it cites, and only passages the model was given, each with its record. By the code:
    rows of the official amendment, each with the document's hash, its edition and its page."""
    if by == "judges":
        return bool(citations) and all(pid in passages for pid in citations)
    return bool(anchors) and all(
        a.get("claim") == "official_amendment"
        and a.get("document_sha256")
        and a.get("edition")
        and a.get("page")
        for a in anchors
    )


def _readable(answer: Mapping | None, passages: Mapping[str, Mapping]) -> Mapping | None:
    """The answer as the judges read it: an ID that is no supplied passage has no text to read."""
    if not answer:
        return answer
    claims = [
        {**c, "citations": [pid for pid in c.get("citations") or [] if pid in passages]}
        for c in answer.get("claims") or []
    ]
    return {**answer, "claims": claims}


def _edition_named(text: str, edition: str) -> str:
    """``text`` with the date blanked where a SOURCE or EDITION token of the brief's forms names
    ``edition`` («Laut Kommentar der Ausgabe 2026-07-01», «(Ausgabe 2026-07-01)»): beside a
    passage whose record is of that edition, that date counts as printed (F07 of the review of
    352d7ce). Only the date of these two tokens; every other number of the statement stays."""
    for rule in (brief_confirmation.ATTRIBUTION, brief_confirmation.EDITION):
        for m in rule.finditer(text):
            at = m.start()
            if m[1] == edition and (at == 0 or not text[at - 1].isalnum()):  # a token's start
                start, end = m.span(1)
                text = text[:start] + " " * (end - start) + text[end:]
    return text


def _beside(
    text: str,
    citations: Sequence[str],
    passages: Mapping[str, Mapping],
    positions: Sequence[Mapping],
) -> tuple[list[str], list[dict]]:
    """The citations shown beside the amendment of a code-confirmed statement, and the dropped ones
    with their reason: the code never read them, so each passage must print every number of the
    statement itself. The guard reads it alone and without the official line. The one exception:
    the edition the confirmed statement names counts as printed by a passage of that edition (the
    brief refused the statement if it named another edition than the one that changes it)."""
    shown, dropped = [], []
    for pid in citations:
        if pid not in passages:
            found, reason = number_guard.Check(), "Die Passage lag dem Modell nicht vor"
        elif found := number_guard.check(
            _edition_named(text, passages[pid].get("edition") or ""), [passages[pid]], positions
        ):
            reason = (
                _misplaced(found.misplaced[0], 1)
                if found.misplaced
                else f"Die Passage nennt nicht jede Zahl der Aussage: {' · '.join(found.numbers)}"
            )
        else:
            shown.append(pid)
            continue
        dropped.append({"passage_id": pid, "numbers": list(found.numbers), "reason": reason})
    return shown, dropped


def cause_of(kind: str) -> str:
    """The cause of a kind a check withheld a statement with. A kind KINDS does not list withholds
    with the neutral reason of the code; under pytest it raises, so a new kind cannot go unmapped."""
    if kind in KINDS:
        return KINDS[kind]
    if os.environ.get("PYTEST_CURRENT_TEST"):
        raise KeyError(f"answer_gate.KINDS does not list the kind {kind!r}")
    return BRIEF_UNCONFIRMED


def _decide(
    key: tuple[str, int], checked: Mapping, confirmed: bool, off: str | None
) -> tuple[str, str | None, str | None, str | None]:
    """(mark, confirmed by, cause, kind) of one statement before the number guard; the kind is the
    one the withholding check returned."""
    if key[0] != "claims":
        return "unchecked", None, "missing_evidence", None
    held = {(w["where"], w["index"]): w["kind"] for w in checked["withheld"]}
    if key in held:
        cause = cause_of(held[key])
        disagree = confirmed and cause == "source_contradicts"
        return "withheld", None, "code_judge_disagree" if disagree else cause, held[key]
    if confirmed:
        return "confirmed", "brief", None, None
    if off:
        return "unchecked", None, off, None
    open_ = {(u["where"], u["index"]): u for u in checked["unconfirmed"]}
    if key in open_:
        return "unconfirmed", None, open_[key]["cause"], open_[key]["kind"]
    rows = checked["source_check"].get("statements") or []
    if any((r["where"], r["index"]) == key and r["outcome"] == "confirmed" for r in rows):
        return "confirmed", "judges", None, None
    return "unchecked", None, "not_judged", None  # no verdict at all: never released


def gate(  # noqa: PLR0913 - one answer and everything it is checked against, by keyword
    answer: Mapping | None,
    *,
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
    supplied: Sequence[str],
    excerpts: Mapping[str, Sequence] | None,
    anchors: Sequence[Mapping],
    editions: Sequence[str],
    earlier: str | None,
    second: second_check.SecondCheck,
    third: position_check.PositionCheck = position_check.BASELINE,
    judges: Sequence[claim_verifier.Judge] = (),
    off_reason: str | None = None,
    policy: str = "strict",
    last: Sequence[LastCheck] = RECORDED,
) -> Gated:
    """Run every check on ``answer`` and release only its confirmed claims. ``anchors`` are the
    positions' places in the official documents, ``editions`` the ones the question is about, and
    ``second`` is the second check in its mode (``second_check.BASELINE``: none), ``third`` the one on
    the asked position: off unless the caller names it. ``last`` are the checks over what is still
    shown: the product's routes name ``PRODUCT``."""
    claims = list((answer or {}).get("claims") or [])
    read = [
        brief_confirmation.confirm(
            c.get("text", ""), positions, anchors=anchors, editions=editions
        )
        for c in claims
    ]
    passages = {pid: records[pid] for pid in supplied if pid in records}
    supplied = list(passages)  # what has no record is no passage to any check
    checked = claim_verifier.check(
        _readable(answer, passages),
        product_evidence.verify(
            answer,
            positions,
            records,
            supplied,
            excerpts,
            earlier=earlier,
            confirmed=frozenset(n for n, c in enumerate(read) if c),
        ),
        records=records,
        supplied=supplied,
        positions=positions,
        judges=judges,
        off_reason=off_reason,
        policy=policy,
    )
    source = checked["source_check"]
    versions = {
        "gate": VERSION,
        "brief_confirmation": brief_confirmation.VERSION,
        "number_guard": number_guard.VERSION,
    }
    source["versions"] = versions
    off = _off_cause(source)
    judged = {
        (r["where"], r["index"])
        for r in source.get("statements") or []
        if any(v["relation"] for v in r["verdicts"].values())
    }
    shown, rows, guards = [], [], {}
    for n, c in enumerate(claims):
        mark, by, cause, kind = _decide(("claims", n), checked, bool(read[n]), off)
        citations = list(c.get("citations") or [])
        guard = number_guard.check(
            c.get("text", ""),
            [records[pid] for pid in citations if pid in records],
            positions,
            confirmed=read[n].positions,
            names=read[n].names,
        )
        guards[n] = guard
        # a citation, but none of a passage the model was given: no place, whatever else is held
        nowhere = bool(citations) and not read[n] and passages.keys().isdisjoint(citations)
        if nowhere or (by and not _placed(by, citations, read[n].anchors, passages)):
            mark, by, cause = "withheld", None, "no_checked_place"
        reason = cause and REASONS[cause]
        if by and (held := _held_back(guard, len(citations))):
            mark, by, (cause, reason), kind = "unconfirmed", None, held, "number_guard"
        row = {"where": "claims", "index": n, "name": f"{NAMES['claims']} {n + 1}", "mark": mark}
        dropped = []
        if by == "brief":
            citations, dropped = _beside(c["text"], citations, passages, positions)
        if by:
            shown.append(
                {
                    **{k: row[k] for k in ("index", "name")},
                    "text": c["text"],
                    "citations": citations,
                    "mark": mark,
                    "confirmed_by": by,
                    "judged": ("claims", n) in judged,
                    "anchors": [dict(a) for a in read[n].anchors] if by == "brief" else [],
                }
            )
        rows.append(
            {
                **row,
                "released": bool(by),
                "confirmed_by": by,
                "cause": cause,
                "reason": reason,
                "kind": kind,
                "numbers": list(guard.numbers),
                "dropped_citations": dropped,
                "brief": {
                    "confirmed": bool(read[n]),
                    "positions": list(read[n].positions),
                    "word": read[n].word,
                    "why": read[n].why,
                },
            }
        )
    gaps = [
        {
            "where": "missing_evidence",
            "index": n,
            "name": f"{NAMES['missing_evidence']} {n + 1}",
            "mark": "unchecked",
            "released": False,
            "confirmed_by": None,
            "cause": "missing_evidence",
            "reason": REASONS["missing_evidence"],
        }
        for n in range(len((answer or {}).get("missing_evidence") or []))
    ]
    again, tied = _both(second, third, answer, [*rows, *gaps], passages, positions, records)
    rows = _in_place(claims, [_after(row, again) for row in rows], positions, records, last)
    if tied.withheld:  # behind the gate without it: what that one withholds stays withheld
        rows = _in_place(claims, [_tied(row, tied) for row in rows], positions, records, last)
    rows = [
        row | dict(zip(("reason", "basis"), _worded(row, claims, rows, checked, positions, records, guards), strict=True))
        for row in rows
    ]
    shown = [c for c in shown if rows[c["index"]]["released"]]
    public = _public(checked, rows, len(gaps), off, again, tied)
    public["checks"] = product_evidence.position_checks(shown, positions, records, supplied)
    return Gated(
        answer=None if answer is None else {"claims": shown},
        verification=public,
        protocol={
            "answer": answer,
            "verification": checked,
            "gate": {"versions": versions, "statements": [*rows, *gaps]},
            "second_check": again.protocol,
            "position_check": tied.protocol,
        },
    )


def _both(  # noqa: PLR0913 - the two checks and what each of them reads
    second: second_check.SecondCheck,
    third: position_check.PositionCheck,
    answer: Mapping | None,
    rows: Sequence[Mapping],
    passages: Mapping[str, Mapping],
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
) -> tuple[second_check.Outcome, position_check.Outcome]:
    """The second and the third check over the same decisions, side by side: neither learns what the other says, and the
    answer waits for the slower one only."""
    if third.mode == "baseline":
        return second.read(answer, rows, passages), third.read(answer, rows, positions, records)
    with ThreadPoolExecutor(max_workers=1) as pool:
        tied = pool.submit(third.read, answer, rows, positions, records)
        return second.read(answer, rows, passages), tied.result()


def _tied(row: dict, tied: position_check.Outcome) -> dict:
    """A row with the third check's decision on it: only a released one can change, and only to one that is not. What the
    second check withheld keeps its reason."""
    if not row["released"] or (row["where"], row["index"]) not in tied.withheld:
        return row
    return row | {
        "mark": "unconfirmed",
        "released": False,
        "confirmed_by": None,
        "cause": position_check.UNCONFIRMED,
        "reason": position_check.REASONS[position_check.UNCONFIRMED],
    }


def _after(row: dict, again: second_check.Outcome) -> dict:
    """A row of the gate with the second check's decision on it: only a released one can change,
    and only to one that is not."""
    decision = again.decisions.get((row["where"], row["index"]))
    if decision is None or not row["released"] or decision["released"]:
        return row
    cause = decision["cause"]
    reason = REASONS[cause]
    if cause == "judge_no_verdict":
        reason += f" ({again.unusable[row['where'], row['index']]})"
    return row | {
        "mark": "unconfirmed",
        "released": False,
        "confirmed_by": None,
        "cause": cause,
        "reason": reason,
    }


def _in_place(
    claims: Sequence[Mapping],
    rows: Sequence[dict],
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
    last: Sequence[LastCheck],
) -> list[dict]:
    """The rows with the decisions of the ``last`` checks over what is still shown, until none withholds anything more: a
    statement withheld changes what the ones after it refer to. They only withhold; a row withheld before keeps its
    cause."""
    while True:
        shown = sum(row["released"] for row in rows)
        for check in last:
            held = check(claims, rows, positions, records)
            rows = [_attributed(row, held.get(row["index"]) if row["released"] else None) for row in rows]
        if shown == sum(row["released"] for row in rows):
            return rows


def _attributed(row: dict, held: attribution.Held | None) -> dict:
    """A row with the attribution's decision on it, and for the run record who had released it and
    what the decision was read from."""
    if held is None:
        return row
    return row | {
        "mark": "withheld",
        "released": False,
        "confirmed_by": None,
        "cause": held.cause,
        "reason": _HELD_REASONS[held.cause],
        "attribution": {
            "released_before": row["confirmed_by"],
            "subject": list(held.subject),
            "sections": dict(held.sections),
        },
        # for diagnosis only, outside "attribution" (judge_eval restores rows by that key)
        "diagnosis": {"rule": held.rule, "cycle": held.cycle},
    }


# --- the public reason (#207): chosen last, from what each check established; it releases nothing --

# a number or a date as a reason may show it: bounded, and of a form the guard reads
_DATE_TOKEN = re.compile(rf"(?:{reading.DATE.pattern})", re.IGNORECASE)
_NUMBER_TOKEN = re.compile(r"[-−]?\d{1,3}(?:['’]\d{3})+(?:[.,]\d{1,3})?|[-−]?\d{1,7}(?:[.,]\d{1,3})?")
_FOREIGN_REASON = re.compile(r"Die Begründung für (.+?) stützt sich nur auf Abschnitte")


def _token(token: str) -> str | None:
    """«date», «position» or «number» for a token a reason may name, else None."""
    if len(token) > 24:
        return None
    if _DATE_TOKEN.fullmatch(token):
        return "date"
    if not _NUMBER_TOKEN.fullmatch(token):
        return None
    return "position" if product_evidence.CODE.fullmatch(token) else "number"


def _absent(token: str, texts: Sequence[str], aliases: Sequence[str] = ()) -> bool:
    """Whether ``token`` stands in none of ``texts``, in any form the guard reads: not as written,
    not with the other decimal mark, and no number or date of a text has its value. A whole number
    below 100 is never said to be absent: it may stand in words. A position is not absent where a
    text calls it by its name (``aliases``): «Auftragstaxe» is 4700.00."""
    kind = _token(token)
    if kind == "position" and any(a.lower() in t.lower() for a in aliases for t in texts):
        return False
    whole = kind == "number" and not re.search(r"[.,]\d", token)
    if kind is None or not texts or (whole and len(re.sub(r"\D", "", token)) < 3):
        return False
    bare = token.lstrip("-−")
    forms = {bare, bare.replace(",", "."), bare.replace(".", ",")}
    if any(f in text for f in forms for text in texts):
        return False
    read = reading.numbers(token)
    for text in texts:
        there = reading.numbers(text)
        if kind == "date":
            if any(
                all(a is None or b is None or a == b for a, b in zip(day, other, strict=True))
                for day in read.dates
                for other in there.dates
            ):
                return False
        elif {abs(v) for v in read.values} & {abs(v) for v in there.values} or set(read.codes) & set(
            there.codes
        ):
            return False
    return True


def _absent_reason(
    tokens: Sequence[str], texts: Sequence[str], known: Mapping[str, str], said: str = ""
) -> str | None:
    """«Das Datum 01.02.2022 steht in keiner der zitierten Passagen» for the tokens that stand in none
    of the complete cited ``texts``; None when there is none. ``known``: the names of positions;
    ``said``: the statement, which says whether a number of a position's form is one. «CHF 1368.00»
    is an amount (a number); «die Position 1368.00» a position; «bei 1368.00 Schweizer Franken» and
    «pro Position 1368.00» neither, by their words alone: an «Angabe» (the reviews of 5e25b29 and
    af1956e)."""
    gone = [
        t
        for t in dict.fromkeys(tokens)
        if _absent(t, texts, [name for name, code in known.items() if code == t])
    ]
    if not gone:
        return None
    if len(gone) > 1:
        return f"Die Angaben {_listed(gone, ' · ')} stehen in keiner der zitierten Passagen"
    kind = _token(gone[0])
    if kind == "position" and said and gone[0] not in reading.numbers(said).codes:
        kind = "number"
    elif kind == "position" and not _called_position(gone[0], said):
        kind = "entry"
    noun = {"date": "Das Datum", "position": "Die Position", "number": "Die Zahl", "entry": "Die Angabe"}
    return f"{noun[kind]} {gone[0]} steht in keiner der zitierten Passagen"


def _called_position(token: str, said: str) -> bool:
    """Whether the statement calls ``token`` a position: «Position 1368.00», «Analyseposition
    1368.00», «Pos. 1368.00», «Positionen 4700.00 und 1368.00»; not where it is a rate «pro
    Position» or an amount by the words beside it («Position 1368.00 Schweizer Franken»)."""
    code = product_evidence.CODE.pattern
    listed = rf"(?:{code}(?:\s*,\s*|\s+(?:und|sowie|oder|bis)\s+))*"
    found = re.search(
        rf"(?<!\bpro\s)(?<!\bje\s)(?<!\bper\s)(?:\b\w*[Pp]osition(?:en)?|\bPos\.)\s+{listed}"
        rf"({re.escape(token)})(?!\d)",
        said,
    )
    return found is not None and not attribution.amount(said, found.start(1), found.end(1))


def _worded(  # noqa: PLR0913 - one row and everything its reason may be read from
    row: Mapping,
    claims: Sequence[Mapping],
    rows: Sequence[Mapping],
    checked: Mapping,
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
    guards: Mapping[int, number_guard.Check],  # the guard the gate ran: of guard_replay, another
) -> tuple[str | None, str | None]:
    """(public reason, its basis) of a statement. The basis says what the reason rests on: «cause»
    (the cause's own reason), «absent» (numbers that stand in none of the complete cited passages),
    «address» (a place the cited passages do not have), «neutral» (what an attribution could not
    establish). Never anything that releases."""
    if row["released"] or row["where"] != "claims":
        return row["reason"], "cause" if row["reason"] else None
    cause, claim = row["cause"], claims[row["index"]]
    citations = list(claim.get("citations") or [])
    cited = [records[pid] for pid in citations if pid in records]
    complete = [_whole(r) for r in cited] if cited and len(cited) == len(citations) else []
    guard, known = guards.get(row["index"]), attribution.names(records)
    missing = tuple(guard.missing) if guard else ()
    misattributed = tuple(getattr(guard, "misattributed", ())) if guard else ()
    if cause == "place_not_cited":
        return row["reason"], "address"
    if cause == "number_not_in_citation":
        said = _absent_reason(missing, complete, known, claim.get("text", ""))
        return (said, "absent") if said else (_unconfirmed(cause, missing), "cause")
    if cause == "not_in_named_passage":
        _, named, _ = reading._named_passages(claim.get("text", ""), cited)
        said = _absent_reason(misattributed, [_whole(p) for p in named], known, claim.get("text", ""))
        if said:
            return said.replace("in keiner der zitierten", "nicht in der genannten").replace(
                "Passagen", "Passage"
            ), "absent"
        return _unconfirmed(cause, misattributed), "cause"
    if cause == BRIEF_UNCONFIRMED:
        found = reading.check(claim.get("text", ""), cited, positions)
        said = _absent_reason(found.missing, complete, known, claim.get("text", ""))
        return (said, "absent") if said else (REASONS[cause], "cause")
    if cause in attribution.CAUSES or (cause == "citation_unrelated" and _early_veto(row, checked)):
        whose = (
            _whose(row, checked)
            if cause == "citation_unrelated"
            else frozenset((row.get("attribution") or {}).get("subject") or ()) or None
        )
        if not attribution.holds(row["index"], cause, whose, claims, rows, positions, records):
            neutral = attribution.NEUTRAL_SECTION if cause == attribution.FOREIGN_SECTION else attribution.NEUTRAL_REASON
            return neutral, "neutral"
    return row["reason"], "cause"


HEADER = ("passage_id", "edition", "document_title", "page_label", "section", "section_title")


def _whole(record: Mapping) -> str:
    """A passage as a reader sees it: its header too. The guard reads no number of the header as
    evidence, but a number that stands there is not absent from the passage (#207)."""
    return " ".join([*(str(record.get(k) or "") for k in HEADER), record["text"]])


def _unconfirmed(cause: str, tokens: Sequence[str]) -> str:
    """The number check's own reason, with the numbers it could not confirm that a reason may show."""
    shown = [t for t in dict.fromkeys(tokens) if _token(t)]
    return f"{REASONS[cause]}: {_listed(shown, ' · ')}" if shown else REASONS[cause]


def _early_veto(row: Mapping, checked: Mapping) -> bool:
    """Whether the code's foreign reason (product_evidence._foreign_reason) withheld the statement."""
    return _whose(row, checked) is not None


def _whose(row: Mapping, checked: Mapping) -> frozenset[str] | None:
    """The positions product_evidence._foreign_reason read as the ones explained, else None."""
    for w in checked["withheld"]:
        if (w["where"], w["index"]) == (row["where"], row["index"]) and w["kind"] == "reason_citation":
            found = _FOREIGN_REASON.match(w["reason"])
            return frozenset(product_evidence.CODE.findall(found[1])) if found else None
    return None


# what the second check's reasons for no usable verdict say in the notice, where its own word is more
# than was established: one quote of several may stand in its passage
_SHOWN_UNUSABLE = {
    second_check.UNUSABLE["judge_quote_invalid"]: (
        "die Prüfung der zitierten Textstellen war nicht vollständig erfolgreich"
    ),
}


def _notice(
    rows: Sequence[Mapping], released: int, off: str | None, again: second_check.Outcome
) -> str | None:
    """Why the answer is shorter than its checks would make it: the source check or an enforced
    second check that did not run, or single statements the second one has no usable verdict on."""
    only = (
        "Übernommen ist nur, was der Code am amtlichen Änderungsdokument bestätigt; "
        f"{len(rows) - released} von {len(rows)} Aussagen sind nicht übernommen."
    )
    if off and rows:
        return f"{REASONS[off]}. {only}"
    if not again.unusable:
        return None
    why = " · ".join(dict.fromkeys(_SHOWN_UNUSABLE.get(u, u) for u in again.unusable.values()))
    if again.public["status"] == "failed":
        return f"{REASONS['judge_no_verdict']} ({why}). {only}"
    return (
        f"Die zweite Prüfung lieferte für {len(again.unusable)} von {again.public['asked']} "
        f"Aussagen kein verwertbares Ergebnis ({why}); sie sind nicht übernommen."
    )


def _public(  # noqa: PLR0913 - the counts, and each check's own part
    checked: Mapping,
    rows: Sequence[Mapping],
    gaps: int,
    off: str | None,
    again: second_check.Outcome,
    tied: position_check.Outcome,
) -> dict:
    """The verification as the response carries it: counts, names, marks and plain reasons."""
    source = checked["source_check"]
    released = sum(r["released"] for r in rows)
    plural = "Hinweis" if gaps == 1 else "Hinweise"
    return {
        "status": checked["status"],
        "released": released,
        "statements": len(rows),
        "summary": f"{released} von {len(rows)} Aussagen des Modells geprüft und übernommen",
        "notice": _notice(rows, released, off, again),
        "not_released": [
            {k: r[k] for k in ("where", "index", "name", "mark", "cause", "reason")}
            for r in rows
            if not r["released"]
        ],
        "missing_evidence": {
            "count": gaps,
            "note": f"{gaps} {plural} des Modells auf fehlende Belege "
            f"{'wurde' if gaps == 1 else 'wurden'} nicht übernommen"
            if gaps
            else None,
        },
        "source_check": {
            "status": source["status"],
            "reason": REASONS[off] if off else None,
            "judges": len(source.get("judges") or []),
            "latency_s": source.get("latency_s"),
            "cost_usd": source.get("cost_usd"),
            "versions": source["versions"],
        },
        "second_check": again.public,
        **({"position_check": tied.public} if tied.public else {}),  # only where it decides
    }
