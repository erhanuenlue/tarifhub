"""The release gate of an answer (issue #182): the one place that decides what a user may see.

A model statement leaves the API only when it is confirmed: by every judge of the source check
(``claim_verifier``, the strict policy) or by the code against the officially confirmed brief
(``brief_confirmation``); and only when every number in it has a place it comes from
(``number_guard``). Everything else is named with a mark and a plain reason, without its wording.
Missing-evidence entries carry facts that no check reads as facts, so they are only counted.

The gate fails closed: with the source check off, failed or not run, only what the code confirmed
is released, and the result says so.

``gate`` returns both sides: ``answer`` and ``verification`` for the response, and ``protocol``
(the raw answer, each verdict with its judge and probability, and the decision per statement) for
the run record on disk.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import brief_confirmation
import claim_verifier
import number_guard
import product_evidence

VERSION = "answer-gate/2"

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
    judges: Sequence[claim_verifier.Judge] = (),
    off_reason: str | None = None,
    policy: str = "strict",
) -> Gated:
    """Run every check on ``answer`` and release only its confirmed claims. ``anchors`` are the
    positions' places in the official documents, ``editions`` the ones the question is about."""
    claims = list((answer or {}).get("claims") or [])
    read = [
        brief_confirmation.confirm(
            c.get("text", ""), positions, anchors=anchors, editions=editions
        )
        for c in claims
    ]
    checked = claim_verifier.check(
        answer,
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
        reason = cause and REASONS[cause]
        if by and (held := _held_back(guard, len(citations))):
            mark, by, (cause, reason) = "unconfirmed", None, held
        row = {"where": "claims", "index": n, "name": f"{NAMES['claims']} {n + 1}", "mark": mark}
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
    public = _public(checked, rows, len(gaps), off)
    public["checks"] = product_evidence.position_checks(shown, positions, records, supplied)
    return Gated(
        answer=None if answer is None else {"claims": shown},
        verification=public,
        protocol={
            "answer": answer,
            "verification": checked,
            "gate": {"versions": versions, "statements": [*rows, *gaps]},
        },
    )


def _public(checked: Mapping, rows: Sequence[Mapping], gaps: int, off: str | None) -> dict:
    """The verification as the response carries it: counts, names, marks and plain reasons."""
    source = checked["source_check"]
    released = sum(r["released"] for r in rows)
    notice = None
    if off and rows:
        notice = (
            f"{REASONS[off]}. Übernommen ist nur, was der Code am amtlichen Änderungsdokument "
            f"bestätigt; {len(rows) - released} von {len(rows)} Aussagen sind nicht übernommen."
        )
    plural = "Hinweis" if gaps == 1 else "Hinweise"
    return {
        "status": checked["status"],
        "released": released,
        "statements": len(rows),
        "summary": f"{released} von {len(rows)} Aussagen des Modells belegt und übernommen",
        "notice": notice,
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
    }
