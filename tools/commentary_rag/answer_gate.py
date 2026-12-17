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

Last, over what is left and in the order a reader sees it, the attribution (``attribution``, issue
#192): an explanation stands only beside the position its section is about. It runs in every mode.

The gate fails closed: with the source check off, failed or not run, only what the code confirmed
is released, and the result says so; the same holds for an enforced second check.

``gate`` returns both sides: ``answer`` and ``verification`` for the response, and ``protocol``
(the raw answer, each verdict with its judge and probability, what the second judge said, and the
decision per statement) for the run record on disk.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import attribution
import brief_confirmation
import claim_verifier
import number_guard
import product_evidence
import second_check

VERSION = "answer-gate/5"

NAMES = {"claims": "Aussage", "missing_evidence": "Fehlende Evidenz"}

# Why a statement is not released: a closed vocabulary in plain German, shown as it stands here.
_OFF = "Die Quellenprüfung lief nicht"
REASONS = {
    "contradicts_brief": "Widerspricht den amtlichen Belegen",
    "uncheckable": "Die Zahlen oder Daten der Aussage lassen sich nicht eindeutig prüfen",
    "citation_unrelated": "Die zitierten Passagen gehören nicht zur genannten Position",
    "uncited": "Die Aussage zitiert keine Passage",
    "source_contradicts": "Eine Passage widerspricht der Aussage",
    "code_judge_disagree": (
        "Der Abgleich mit dem Änderungsdokument und ein Prüfmodell widersprechen sich"
    ),
    "judges_disagree": (
        "Die Prüfmodelle sind sich nicht einig, ob die zitierte Passage die Aussage trägt"
    ),
    "says_nothing": "Keine zitierte Passage trägt die Aussage",
    "call_failed": "Ein Prüfmodell hat keine Antwort geliefert",
    "number_not_in_citation": "Eine Zahl der Aussage steht nicht in den zitierten Passagen",
    "place_not_cited": "Die Aussage nennt eine Stelle, an der die zitierten Passagen nicht stehen",
    "not_in_named_passage": (
        "Die Aussage schreibt einer Passage eine Zahl zu, die dort nicht steht"
    ),
    "no_key": f"{_OFF} (kein Schlüssel für die Prüfmodelle)",
    "switched_off": f"{_OFF} (ausgeschaltet)",
    "not_configured": f"{_OFF} (keine Prüfmodelle eingerichtet)",
    "no_judge_answered": f"{_OFF} (kein Prüfmodell hat geantwortet)",
    "no_checked_place": "Die Aussage hat keinen prüfbaren Quellenort",
    "judge_partly": (
        "Die zweite Prüfung findet die Aussage in den zitierten Passagen nur teilweise belegt"
    ),
    "judge_unsupported": (
        "Die zweite Prüfung findet die Aussage in den zitierten Passagen nicht belegt"
    ),
    "judge_quote_invalid": (
        "Die zweite Prüfung nennt keinen Beleg, der so in den zitierten Passagen steht"
    ),
    "judge_no_verdict": "Die zweite Prüfung hat kein Urteil geliefert",
    attribution.FOREIGN_REASON: (
        "Die Begründung stammt aus einem Abschnitt zu einer anderen Position als der, zu der die "
        "Aussage steht"
    ),
    attribution.UNCLEAR_REASON: (
        "Es ist nicht eindeutig, zu welcher Position diese Begründung gehört"
    ),
    attribution.FOREIGN_SECTION: (
        "Die Aussage nennt keine Position, und die zitierten Passagen gehören zu einer anderen"
    ),
    "missing_evidence": "Hinweise des Modells auf fehlende Belege werden nicht übernommen",
}
# The kinds of product_evidence.verify and claim_verifier.check, by cause. A kind that is not
# listed here is a contradiction of the brief.
KINDS = {
    "uncheckable": "uncheckable",
    "validity_open": "uncheckable",
    "reason_citation": "citation_unrelated",
    "validity_citation": "citation_unrelated",
    "uncited": "uncited",
    "source_contradicts": "source_contradicts",
    "gap_stated_by_source": "source_contradicts",
}
GUARD_CAUSES = ("place_not_cited", "number_not_in_citation", "not_in_named_passage")
SHOWN_NUMBERS = 3  # numbers a reason names; more are counted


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
            f"Die Aussage nennt Abschnitt {named} eines anderen Dokuments, zitiert ist der "
            "Kommentar"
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


def _beside(
    text: str,
    citations: Sequence[str],
    passages: Mapping[str, Mapping],
    positions: Sequence[Mapping],
) -> tuple[list[str], list[dict]]:
    """The citations shown beside the amendment of a code-confirmed statement, and the dropped ones
    with their reason: the code never read them, so each passage must print every number of the
    statement itself. The guard reads it alone and without the official line."""
    shown, dropped = [], []
    for pid in citations:
        if pid not in passages:
            found, reason = number_guard.Check(), "Die Passage lag dem Modell nicht vor"
        elif found := number_guard.check(text, [passages[pid]], positions):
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


def _decide(
    key: tuple[str, int], checked: Mapping, confirmed: bool, off: str | None
) -> tuple[str, str | None, str | None]:
    """(mark, confirmed by, cause) of one statement before the number guard."""
    if key[0] != "claims":
        return "unchecked", None, "missing_evidence"
    held = {(w["where"], w["index"]): w["kind"] for w in checked["withheld"]}
    if key in held:
        cause = KINDS.get(held[key], "contradicts_brief")
        disagree = confirmed and cause == "source_contradicts"
        return "withheld", None, "code_judge_disagree" if disagree else cause
    if confirmed:
        return "confirmed", "brief", None
    if off:
        return "unchecked", None, off
    open_ = {(u["where"], u["index"]): u["cause"] for u in checked["unconfirmed"]}
    if key in open_:
        return "unconfirmed", None, open_[key]
    rows = checked["source_check"].get("statements") or []
    if any((r["where"], r["index"]) == key and r["outcome"] == "confirmed" for r in rows):
        return "confirmed", "judges", None
    return "unchecked", None, "not_configured"  # no verdict at all: never released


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
    judges: Sequence[claim_verifier.Judge] = (),
    off_reason: str | None = None,
    policy: str = "strict",
) -> Gated:
    """Run every check on ``answer`` and release only its confirmed claims. ``anchors`` are the
    positions' places in the official documents, ``editions`` the ones the question is about, and
    ``second`` is the second check in its mode (``second_check.BASELINE``: none)."""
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
    shown, rows = [], []
    for n, c in enumerate(claims):
        mark, by, cause = _decide(("claims", n), checked, bool(read[n]), off)
        citations = list(c.get("citations") or [])
        guard = number_guard.check(
            c.get("text", ""),
            [records[pid] for pid in citations if pid in records],
            positions,
            confirmed=read[n].positions,
            names=read[n].names,
        )
        # a citation, but none of a passage the model was given: no place, whatever else is held
        nowhere = bool(citations) and not read[n] and passages.keys().isdisjoint(citations)
        if nowhere or (by and not _placed(by, citations, read[n].anchors, passages)):
            mark, by, cause = "withheld", None, "no_checked_place"
        reason = cause and REASONS[cause]
        if by and (held := _held_back(guard, len(citations))):
            mark, by, (cause, reason) = "unconfirmed", None, held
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
    again = second.read(answer, [*rows, *gaps], passages)
    rows = [_after(row, again) for row in rows]
    foreign = attribution.withheld(claims, rows, positions, records)
    rows = [_attributed(row, foreign.get(row["index"])) for row in rows]
    shown = [c for c in shown if rows[c["index"]]["released"]]
    public = _public(checked, rows, len(gaps), off, again)
    public["checks"] = product_evidence.position_checks(shown, positions, records, supplied)
    return Gated(
        answer=None if answer is None else {"claims": shown},
        verification=public,
        protocol={
            "answer": answer,
            "verification": checked,
            "gate": {"versions": versions, "statements": [*rows, *gaps]},
            "second_check": again.protocol,
        },
    )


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
        "reason": REASONS[held.cause],
        "attribution": {
            "released_before": row["confirmed_by"],
            "subject": list(held.subject),
            "sections": dict(held.sections),
        },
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
    why = " · ".join(dict.fromkeys(again.unusable.values()))
    if again.public["status"] == "failed":
        return f"Die zweite Prüfung lief nicht ({why}). {only}"
    return (
        f"Die zweite Prüfung lief für {len(again.unusable)} von {again.public['asked']} Aussagen "
        f"nicht ({why}); sie sind nicht übernommen."
    )


def _public(
    checked: Mapping,
    rows: Sequence[Mapping],
    gaps: int,
    off: str | None,
    again: second_check.Outcome,
) -> dict:
    """The verification as the response carries it: counts, names, marks and plain reasons."""
    source = checked["source_check"]
    released = sum(r["released"] for r in rows)
    plural = "Hinweis" if gaps == 1 else "Hinweise"
    return {
        "status": checked["status"],
        "released": released,
        "statements": len(rows),
        "summary": f"{released} von {len(rows)} Aussagen des Modells belegt und übernommen",
        "notice": _notice(rows, released, off, again),
        "not_released": [
            {k: r[k] for k in ("where", "index", "name", "mark", "cause", "reason")}
            for r in rows
            if not r["released"]
        ],
        "missing_evidence": {
            "count": gaps,
            "note": f"{gaps} {plural} des Modells auf fehlende Belege, nicht geprüft, nicht "
            "übernommen"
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
    }
