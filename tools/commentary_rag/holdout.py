"""The frozen holdout as the Change Analyst enforces it (split/README.md, "Use of each role").

The family split (split/split.json) gives every commentary family a role. The families of role
``test`` lie in a few commentary editions, and the reserved slot ``sealed-2027`` seals every source
effective from 2027-01-01. The product (the Change Analyst API, the brief it builds, the corpus it
loads and ranks, the edition import and the documents it serves) reads none of them: an edition
that holds a test family, or that the sealed slot covers, is locked as a whole, and the lock is
checked before any of its documents is opened, hashed or parsed.

A document of such an edition can officially cover more dates than that edition (a commentary
with two effective dates), and a manifest can list it under any date. So the lock also holds the
documents themselves, by SHA-256, with all their effective dates, as the committed manifests that
list the split's documents give them (DOCUMENTS, each pinned below by the SHA-256 of its bytes,
read before any original is opened): every effective date of such a document is a locked edition
too, and a manifest edition that lists one is locked wherever it lies (Lock.within). The pinned
documents are closed to a fixed point before any manifest is bound: one effective on a date so
locked, or in the sealed slot, is held as well, with each of its dates, until nothing changes.

A commentary is admitted only on a verified intake record: the sources of the commentary-source
manifests among DOCUMENTS, pinned with the lock, each bound to one SHA-256 and stating every date
that commentary is effective on, as the record's own title states them (a record whose title
states other dates, none it can read, or none at all admits nothing). What a manifest declares
about a commentary (its date, its entry's
title) can only agree with that record or lock more, never admit: a commentary that no record
names, that a manifest lists under a date its record does not state, or whose entry's title
states other dates than its record (or a date that cannot be read) is withheld, protected by its
SHA-256 like a test family's document, and the editions that list it are locked (Lock.within).
Whether a commentary is admitted is decided from committed metadata and the manifest's entries
before any document is opened.

A manifest binds the lock further, from its entries alone (Lock.within): every document it lists
under a locked edition is locked by its SHA-256 as well, wherever that manifest lists it, and so
is what a stored comparison, index revision or recorded answer was built from it (a correction
that moves a document to a locked edition locks what was built from it while the manifest in force
lists it there; the lock keeps no memory of earlier manifests); a commentary is locked when one of
the dates its record states is locked, whichever of its dates the manifest lists it under (a
commentary effective on 1 July 2026 and on 1 January 2027 belongs to the sealed slot); and an
edition that lists a locked document is locked, until nothing changes.

The lock is read from the split each time it is needed and fails closed: a missing, unreadable or
foreign split, a split whose bytes differ from the SHA-256 its freeze record pins
(split/freeze.json, written when the split was frozen), a missing or unreadable freeze record, a
test key without an edition date, a pinned manifest that cannot be read, differs from its pin or
lists a document without a SHA-256 or an ISO effective date, or a test edition none of them lists
a document of, raises HoldoutError instead of locking nothing. The evaluation
tools (run_eval, the Z3 and Z4 runners, training_inventory) read test material by design and do
not use this module.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Literal

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SPLIT = HERE / "split" / "split.json"
FREEZE_RECORD = "freeze.json"  # beside the split: it pins the split's SHA-256
PINNED_AS = "split.json"  # the split's name among the freeze record's files
SEALED_FROM = "2027-01-01"  # the reserved slot sealed-2027
# The committed manifests that list the documents of the split's editions (repository-relative),
# each with the SHA-256 of its bytes: the lock takes every document's SHA-256 and effective dates
# from them, never from a document. The split's freeze record pins no document hash, so these pins
# are the lock's own; a change to a pinned manifest needs its new pin here (until then the lock
# refuses, and the API answers 503). The third holds the verified intake records of the two 2026
# commentaries the product manifests list (split/README.md, "Readiness of the real documents"):
# their families are excluded, not test, so the records admit them and lock nothing.
DOCUMENTS = {
    "data/manifests/bag-al-commentaries-2021-2023.json": (
        "020096101698838cf26eddb0c65bd3d21d28abbb00aa4c5f27c6e9a63d99974f"
    ),
    "data/manifests/bag-al-2024-2025.json": (
        "134bdb61e5f845f067930f98840e64d01ff20c4d5f1ea7aa59606501a56a86ab"
    ),
    "data/manifests/bag-al-commentaries-2026.json": (
        "5256f148423f9a7761d24bcd1c4d2251daf14c7318b6de920f9dfc60f6ec4342"
    ),
}
_DATED = re.compile(r"\d{4}-\d{2}-\d{2}")  # a key's edition part starts with its ISO date
_MONTHS = (
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
)  # fmt: skip
# a date as a title writes it: "1. Juli 2026" or "01.07.2026"
_TITLE_DATE = re.compile(
    rf"(?<![\d.])(\d{{1,2}})\.\s*(?:({'|'.join(_MONTHS)}|Maerz)\s+|(\d{{1,2}})\.\s?)(\d{{4}})(?!\d)"
)
# the official compilation's publication, in the forms a commentary title writes it and no other
# ("(AS 2026 336 vom 24. Juni 2026)", "(AS 2021 885 und 886, Nr. 203 vom 17. Dezember 2021)",
# "(AS 2021 392 vom 25 Juni 2021)"): what else a title holds in parentheses is read like the rest
_PUBLICATION = re.compile(
    r"\(\s*AS\s+(?:19|20)\d{2}\s+\d{1,5}(?:\s+und\s+\d{1,5})?(?:,\s*Nr\.\s*\d{1,5})?"
    rf"\s+vom\s+\d{{1,2}}(?:\.?\s*(?:{'|'.join(_MONTHS)}|Maerz)\s+|\.\d{{1,2}}\.)"
    r"(?:19|20)\d{2}\s*\)"
)
_ANNEX = re.compile(r"\bAnhangs?\s+\d\b")  # the annex it comments ("des Anhangs 3 KLV"): no date
# what is left of a title once its dates, its decision date, its publication and its annex are
# read must name nothing of a date: a digit in any form, a month written out or abbreviated, or a
# year spelled out makes its effective dates undecidable (an allow-list: only what was read is
# taken out, so a form nobody foresaw leaves digits behind and refuses)
_UNREAD = re.compile(
    rf"\d|\b(?:{'|'.join(_MONTHS)}|Maerz)\b"
    r"|\b(?:Jan|Feb|Mär|Mrz|Apr|Jun|Jul|Aug|Sep|Sept|Okt|Nov|Dez)\b"  # "1. Jan.", "1. Jan"
    r"|zweitausend|neunzehnhundert",
    re.IGNORECASE,
)
_COMMENTARY = "commentary_pdf"
_SHA256 = re.compile(r"[0-9a-f]{64}")
Provenance = Literal["permitted", "locked", "unverifiable"]  # the verdict of Lock.provenance


def effective_dates(title: str | None) -> tuple[str, ...] | None:
    """Every effective date a commentary title states (ISO, in the title's order), written
    ("1. Juli 2026") or numeric ("01.07.2026"): each date it names except the decision
    (``vom <date> per``) and the official compilation's publication (inside ``(AS ...)``), which
    are incidental to the dates a commentary applies from. Empty when the title names no date.

    None when the set cannot be established (fail closed): the title names a date that is not a
    calendar date ("31.06.2026"), or what is left of it once its dates, its decision date, its
    publication (in the forms _PUBLICATION reads) and the annex it comments ("Anhang 3") are read
    still holds a digit, a month or a spelled-out year ("per Januar 2027", "1.1.27", "ab 01 / 01 /
    27", "per 1. und 15. Juli 2026", "1. Jan 2027", "ab 2027"). No product
    decision takes None for "no more dates": the lock withholds a commentary whose entry title
    gives None, and a brief or an agent run refuses one whose own title does. A run's record and
    the evaluation index keep only the dates they can read; a replay is judged by every date the
    intake record states (:meth:`Lock.admits`)."""
    text = " ".join(unicodedata.normalize("NFC", title or "").split())
    published = [m.span() for m in _PUBLICATION.finditer(text)]
    read = [*published, *(m.span() for m in _ANNEX.finditer(text))]
    found: list[str] = []
    for match in _TITLE_DATE.finditer(text):
        if any(start <= match.start() < end for start, end in published):
            continue
        read.append(match.span())
        before, after = text[: match.start()].rstrip(), text[match.end() :].lstrip()
        if before.endswith("vom") and after.startswith("per "):
            continue
        if match[2] is None:
            month = int(match[3])
        else:
            month = 3 if match[2] == "Maerz" else _MONTHS.index(match[2]) + 1
        try:
            day = date(int(match[4]), month, int(match[1])).isoformat()
        except ValueError:  # "31. Juni 2026", "31.06.2026"
            return None
        if day not in found:
            found.append(day)
    rest = list(text)
    for start, end in read:
        rest[start:end] = " " * (end - start)
    if _UNREAD.search("".join(rest)):
        return None
    return tuple(found)


class HoldoutError(RuntimeError):
    """The split cannot be read as a lock: no document may be opened until it can."""


@dataclass(frozen=True)
class Lock:
    """The editions and documents the product must not read.

    Editions (ISO dates): those holding a test family of the split, every other effective date of
    a document they hold, and every edition from ``sealed_from`` on. Documents (SHA-256):
    ``protected``, the documents the pinned manifests list for an edition holding a test family,
    locked wherever a manifest lists them (:meth:`within`). ``listing``: the editions among
    ``test_editions`` locked only because they list such a document (:meth:`within`), so that a
    refusal says why. ``intake``: the verified intake records, (SHA-256, every effective date)
    per commentary, from the commentary-source manifests among DOCUMENTS. ``withheld``: the
    commentaries a manifest lists that no record admits (protected too), and ``unverified`` the
    editions among ``test_editions`` locked because they list one (:meth:`within`)."""

    test_editions: frozenset[str]
    sealed_from: str | None
    split_sha256: str
    protected: frozenset[str] = frozenset()
    listing: frozenset[str] = frozenset()
    intake: tuple[tuple[str, tuple[str, ...]], ...] = ()
    withheld: frozenset[str] = frozenset()
    unverified: frozenset[str] = frozenset()

    def reason(self, edition: str) -> str | None:
        """Why ``edition`` is locked: ``test``, ``sealed`` or None (not locked)."""
        day = edition[:10]
        if edition in self.test_editions or day in self.test_editions:
            return "test"
        if self.sealed_from is not None and day >= self.sealed_from:
            return "sealed"
        return None

    def cause(self, edition: str) -> str | None:
        """What locks ``edition``, in words (it names no family or document), or None."""
        reason = self.reason(edition)
        if reason == "test":
            if edition in self.unverified or edition[:10] in self.unverified:
                return "lists a commentary no verified intake record admits"
            if edition in self.listing or edition[:10] in self.listing:
                return "lists a document the frozen holdout locks"
            return "holds test families of the frozen split"
        if reason == "sealed":
            return f"lies in the sealed slot (from {self.sealed_from})"
        return None

    def why(self, edition: str) -> str | None:
        """The detail of a refusal for a locked ``edition`` (it names no family), or None."""
        cause = self.cause(edition)
        return None if cause is None else f"edition {edition} {cause}: locked"

    def permitted(self, editions: Iterable[str]) -> tuple[str, ...]:
        """``editions`` without the locked ones, oldest first."""
        return tuple(sorted(e for e in set(editions) if self.reason(e) is None))

    def refusal(self, editions: Iterable[str], start: str, end: str) -> str | None:
        """The detail refusing a comparison from ``start`` to ``end``, or None. A comparison reads
        both ends and every edition listed between them (``editions``: the manifest's dates), so a
        locked one among them refuses it."""
        span = {start, end} | {e for e in editions if start <= e <= end}
        return next((why for e in sorted(span) if (why := self.why(e)) is not None), None)

    def protects(self, sha256: str) -> bool:
        """Whether the document with this SHA-256 is one an edition holding test families holds."""
        return sha256 in self.protected

    def why_document(self, sha256: str) -> str | None:
        """The detail refusing a protected document (it names no family or edition), or None."""
        if sha256 in self.withheld:
            return "a commentary no verified intake record admits: locked"
        if self.protects(sha256):
            return "a document of an edition holding test families of the frozen split: locked"
        return None

    def effective(self, sha256: str) -> tuple[str, ...] | None:
        """Every date the verified intake record of the commentary with this SHA-256 states it
        is effective on (ISO, sorted), or None when no record names it."""
        return dict(self.intake).get(sha256)

    def states(self, sha256: str, title: str | None) -> bool:
        """Whether a commentary's own title (as read from its bytes) can be read whole and states
        no effective date its verified intake record does not (:func:`effective_dates`,
        :meth:`effective`): what a brief and an agent run check before a commentary they admitted
        reaches a model, fresh or over a persisted comparison alike. No title (None: none was
        found on its first page, or none was kept) states nothing that could be checked, and is
        refused like one that cannot be read."""
        if title is None:
            return False
        stated, recorded = effective_dates(title), self.effective(sha256)
        return stated is not None and recorded is not None and set(stated) <= set(recorded)

    def permits(self, sha256: str, edition: str, effective_dates: Iterable[str] = ()) -> bool:
        """Whether a stored document may be read: it is not protected, and neither its edition
        nor any of its effective dates is locked."""
        return not self.protects(sha256) and all(
            self.reason(day) is None for day in (edition, *effective_dates)
        )

    def admits(self, sha256: str, edition: str, effective_dates: Iterable[str] = ()) -> bool:
        """Whether a stored commentary may be read: its verified intake record (:meth:`effective`)
        states its edition and every date the stored copy states, and the lock permits it with
        every date the record states (:meth:`permits`). A commentary no record names is not."""
        recorded = self.effective(sha256)
        if recorded is None or not {edition[:10], *effective_dates} <= set(recorded):
            return False
        return self.permits(sha256, edition, recorded)

    def provenance(
        self, documents: object, titles: Mapping[str, str | None] | None = None
    ) -> Provenance:
        """Whether output built from ``documents`` may be served or replayed now. A stored
        comparison or a recorded answer is judged by the documents its own record names (a list
        of mappings, each with the document's ``sha256`` and ``edition`` and, where the record
        keeps them, the ``dates`` it states, of which ``effective`` and every one of
        ``effective_dates`` count), not by what a manifest lists under their dates now.

        A commentary (a document of ``kind`` commentary_pdf, or of no kind: a recorded answer's
        documents are its corpus's commentaries) is judged by its verified intake record as well
        (:meth:`admits`). A run's record (documents of no kind) also says whether the run read the
        dates of each commentary's title (``title_dates``: ``read``, run_question.record_documents):
        one that says ``unreadable`` may cover a date it does not name and is unverifiable. A record
        written before Round 7 says nothing: it counts as read only when ``titles`` (by SHA-256: the
        title a corpus reads now from the same checked bytes) holds the commentary's title and that
        title states no date its intake record does not (:meth:`states`); otherwise unverifiable.

        ``permitted`` when the record names at least one document and the lock permits each
        (:meth:`permits`, :meth:`admits`); ``locked`` when it does not permit one; ``unverifiable``
        when the record names none, or one without a 64-digit SHA-256, an ISO edition or, where it
        states one, an ISO effective date, or a commentary no intake record names or whose dates
        its record does not state (fail closed: what cannot be checked is neither served nor
        replayed)."""
        if not isinstance(documents, list) or not documents:
            return "unverifiable"
        named: list[tuple[str, str, tuple[str, ...]]] = []
        commentaries: list[tuple[str, str, tuple[str, ...], bool]] = []
        for document in documents:
            stated = document.get("dates", {}) if isinstance(document, dict) else None
            if not isinstance(stated, dict):
                return "unverifiable"
            sha, edition = document.get("sha256"), document.get("edition")
            days = () if stated.get("effective") is None else (stated["effective"],)
            every = stated.get("effective_dates", [])
            if not isinstance(every, list):
                return "unverifiable"
            days = (*days, *every)
            if not (
                isinstance(sha, str)
                and _SHA256.fullmatch(sha)
                and all(isinstance(d, str) and _DATED.fullmatch(d) for d in (edition, *days))
            ):
                return "unverifiable"
            named.append((sha, edition, days))
            if document.get("kind", _COMMENTARY) == _COMMENTARY:
                # a run's record (no kind) says whether it read every date of the title; one
                # written before Round 7 says nothing: judged by the title its bytes state now
                if "kind" in document:
                    read = True
                elif "title_dates" in document:
                    read = document["title_dates"] == "read"
                else:
                    read = titles is not None and sha in titles and self.states(sha, titles[sha])
                commentaries.append((sha, edition, days, read))
        if not all(self.permits(*n) for n in named):
            return "locked"
        for sha, edition, days, read in commentaries:
            recorded = self.effective(sha)
            if not read or recorded is None or not {edition, *days} <= set(recorded):
                return "unverifiable"
            if not self.admits(sha, edition, days):
                return "locked"
        return "permitted"

    def within(self, manifest) -> Lock:
        """This lock as it binds one manifest (as the ingestion's manifest loader parses it),
        decided from its entries and the verified intake records before any of its documents is
        opened.

        Commentaries, those of its editions and its supporting documents alike: one is admitted
        only when a verified intake record names its SHA-256 (:meth:`effective`), states the date
        the manifest lists it under, and, where its entry declares a title, states exactly the
        dates that title states (:func:`effective_dates`). Any other is withheld: protected by its
        SHA-256. A commentary's dates are those its record states: what the manifest declares can
        withhold a commentary, never add a date to it or take one away.

        Documents: every document listed under a locked edition is locked by its SHA-256 too
        (wherever the manifest, or a stored record, names it under another date), and so is a
        commentary effective on a locked date. Editions: one that lists a locked document is
        locked as a whole, since the import, the comparison and the brief read every document of
        an edition they touch; a locked supporting document, which every import of the manifest
        verifies, locks every edition. Documents and editions grow together until neither
        changes, in any order of the entries."""
        entries = [
            (e.effective_date.isoformat(), d) for e in manifest.editions for d in e.documents
        ]
        supporting = list(getattr(manifest, "supporting_documents", None) or ())
        days = {day for day, _ in entries}
        dated: dict[str, set[str]] = {}  # every date a commentary's record states
        withheld: set[str] = set()
        for day, d in [*entries, *((None, d) for d in supporting)]:
            if d.kind != _COMMENTARY:
                continue
            recorded = self.effective(d.sha256)
            declared = effective_dates(getattr(d, "title", None))
            dated.setdefault(d.sha256, set()).update(recorded or ())
            if (
                recorded is None
                or (day is not None and day not in recorded)
                or declared is None
                or (declared and set(declared) != set(recorded))
            ):
                withheld.add(d.sha256)
        known = days.union(*dated.values())
        locked = {x for x in known if self.reason(x) is not None}
        protected = set(self.protected) | withheld
        shared = {d.sha256 for d in supporting}
        while True:
            grown = protected | {d.sha256 for day, d in entries if day in locked}
            grown |= {sha for sha, xs in dated.items() if xs & locked}
            more = locked | {day for day, d in entries if d.sha256 in grown}
            if shared & grown:
                more |= days
            if grown == protected and more == locked:
                break
            protected, locked = grown, more
        added = {x for x in locked if self.reason(x) is None}
        unverified = {day for day, d in entries if d.sha256 in withheld}
        if shared & withheld:
            unverified |= days
        if not added and protected == self.protected and not withheld:
            return self
        return replace(
            self,
            test_editions=self.test_editions | added,
            protected=frozenset(protected),
            listing=self.listing | (added - unverified),
            withheld=self.withheld | withheld,
            unverified=self.unverified | (added & unverified),
        )


def lock(
    split: Path | None = None,
    freeze: Path | None = None,
    documents: dict[str | Path, str] | None = None,
) -> Lock:
    """The lock the split at ``split`` (SPLIT unless given) implies, read now.

    The split's bytes are checked first against the SHA-256 its freeze record pins (``freeze``,
    by default freeze.json beside the split; key files."split.json"): a split emptied of its
    families or its reserved slot would otherwise lock nothing. HoldoutError when the split or the
    freeze record cannot be read, the record pins no split or other bytes, the split is not a
    tarifhub-shared-split of version 1, or it holds a test section or page key whose edition part
    does not start with an ISO date.

    The documents come from the pinned manifests (``documents``: path to SHA-256, DOCUMENTS
    unless given; a relative path is the repository's): every document they list for a test
    edition is protected, and each of its effective dates locked, and so is every document they
    list for a date so locked or in the sealed slot, until nothing changes. HoldoutError, too,
    when one of them cannot be read, differs from its pin or lists a document without a SHA-256
    or an ISO effective date, or when a test edition has no document in them."""
    path = Path(SPLIT if split is None else split)
    record = path.with_name(FREEZE_RECORD) if freeze is None else Path(freeze)
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise HoldoutError(f"split {path.name}: {type(exc).__name__}") from None
    try:
        pinned = json.loads(record.read_bytes())["files"][PINNED_AS]
    except (OSError, ValueError, LookupError, TypeError, RecursionError) as exc:
        raise HoldoutError(f"freeze record {record.name}: {type(exc).__name__}") from None
    digest = hashlib.sha256(data).hexdigest()
    if pinned != digest:
        raise HoldoutError(f"split {path.name}: not the bytes that {record.name} pins")
    try:
        body = json.loads(data)
    except ValueError as exc:
        raise HoldoutError(f"split {path.name}: {type(exc).__name__}") from None
    if not isinstance(body, dict) or (body.get("split"), body.get("version")) != (
        "tarifhub-shared-split",
        1,
    ):
        raise HoldoutError(f"split {path.name}: not a tarifhub-shared-split of version 1")
    try:
        tests = [f for f in body["families"] if f["role"] == "test"]
        parts = [key.partition("|")[0] for f in tests for key in f["sections"]]
        parts += [key.rpartition(" p.")[0] for f in tests for key in f.get("pages", ())]
        sealed = any(slot.get("slot") == "sealed-2027" for slot in body.get("reserved", ()))
    except (KeyError, TypeError, AttributeError) as exc:
        raise HoldoutError(f"split {path.name}: {type(exc).__name__}") from None
    undated = sum(1 for p in parts if not _DATED.match(p))
    if undated:
        raise HoldoutError(f"split {path.name}: {undated} test key(s) without an edition date")
    days = {p[:10] for p in parts}
    listed = _listed(DOCUMENTS if documents is None else documents)
    missing = sum(1 for day in days if not any(day in dates for _, dates, _ in listed))
    if missing:
        raise HoldoutError(f"{missing} test edition(s) without a document in the pinned manifests")
    sealed_from = SEALED_FROM if sealed else None
    # the pinned graph closed to a fixed point: a pinned document effective on a locked date (a
    # test edition's, an alias already found, or one in the sealed slot) is protected, and every
    # date it is effective on is locked, until neither changes (in any order of the listing)
    def sealed_day(day: str) -> bool:
        return sealed_from is not None and day >= sealed_from

    locked, protected = set(days), set()
    while True:
        grown = {
            sha for sha, dates, _ in listed if any(d in locked or sealed_day(d) for d in dates)
        }
        more = locked | {
            d for sha, dates, _ in listed if sha in grown for d in dates if not sealed_day(d)
        }
        if grown == protected and more == locked:
            break
        protected, locked = grown, more
    # the verified intake records: a commentary-source record admits its commentary only when its
    # own title states exactly the dates it records (_listed); one that does not admits nothing,
    # and neither does another record of the same SHA-256 (its dates still lock, above)
    records: dict[str, set[str]] = {}
    for sha, dates, role in listed:
        if role == "intake":
            records.setdefault(sha, set()).update(dates)
    for sha in {sha for sha, _, role in listed if role == "contradicted"}:
        records.pop(sha, None)
    return Lock(
        test_editions=frozenset(parts) | locked,
        sealed_from=sealed_from,
        split_sha256=digest,
        protected=frozenset(protected),
        listing=frozenset(locked - days),  # locked because a document the lock holds applies there
        intake=tuple(sorted((sha, tuple(sorted(dates))) for sha, dates in records.items())),
    )


Role = Literal["intake", "contradicted", "listed"]  # what a pinned entry is (_listed)


def _listed(pins: dict[str | Path, str]) -> list[tuple[str, tuple[str, ...], Role]]:
    """Every document the pinned manifests list, as (SHA-256, effective dates, role): the sources
    of a commentary-source manifest, the intake records, each stating every date its commentary
    is effective on (``intake`` when its own title states exactly those dates, as
    :func:`effective_dates` reads it; ``contradicted`` when its title states another date, one
    that cannot be read, none, or is missing: such a record admits nothing), and the edition
    documents of an AL manifest (``listed``), which only say under which date it lists them (an
    undated supporting document belongs to no edition). Each manifest's bytes are checked against
    its pin first, and every date it lists must be a calendar date (HoldoutError)."""
    found: list[tuple[str, tuple[str, ...], Role]] = []
    for name, pinned in pins.items():
        path = REPO / name
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise HoldoutError(f"pinned manifest {path.name}: {type(exc).__name__}") from None
        if hashlib.sha256(data).hexdigest() != pinned:
            raise HoldoutError(f"pinned manifest {path.name}: not the bytes holdout.py pins")
        try:
            body = json.loads(data)
            record = body.get("kind") == "commentary_sources"
            if record:
                entries = [
                    (s["sha256"], tuple(s["effective_dates"]), s.get("title"))
                    for s in body["sources"]
                ]
            else:
                entries = [
                    (d["sha256"], (e["effective_date"],), None)
                    for e in body["editions"]
                    for d in e["documents"]
                ]
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError) as exc:
            raise HoldoutError(f"pinned manifest {path.name}: {type(exc).__name__}") from None
        unfit = sum(
            1
            for sha, dates, _ in entries
            if not (isinstance(sha, str) and _SHA256.fullmatch(sha))
            or not dates
            or not all(_calendar(d) for d in dates)
        )
        if unfit:
            raise HoldoutError(
                f"pinned manifest {path.name}: {unfit} document(s) without a SHA-256 or an ISO "
                "effective date that is a calendar date"
            )
        for sha, dates, title in entries:
            if not record:
                found.append((sha, dates, "listed"))
                continue
            stated = effective_dates(title) if isinstance(title, str) else None
            agrees = stated is not None and set(stated) == set(dates)
            found.append((sha, dates, "intake" if agrees else "contradicted"))
    return found


def _calendar(day: object) -> bool:
    """Whether ``day`` is an ISO date (YYYY-MM-DD) that is a calendar date."""
    if not (isinstance(day, str) and _DATED.fullmatch(day)):
        return False
    try:
        date.fromisoformat(day)
    except ValueError:
        return False
    return True


@dataclass(frozen=True)
class Approved:
    """One product operation's manifest, approved once (:func:`approve`): the path it was read
    from, the SHA-256 of exactly the bytes parsed, the parse (the ingestion loader's
    ``Manifest``), the repository root its document paths are relative to, and the lock bound to
    that parse (:meth:`Lock.within`). Whatever the operation reads after its check comes from
    here, the edition comparison included (it takes ``manifest`` and ``root``); the one step that
    must read the manifest by its path again, the import's child process, gets ``sha256`` and
    refuses other bytes before it reads any document. After a failed child the job hashes the
    file once more, parsing nothing, only to name the failure (edition_import.import_tariffs)."""

    path: Path
    sha256: str
    manifest: object
    root: Path
    lock: Lock


def approve(path: Path | str, *, expected_sha256: str | None = None) -> Approved:
    """The manifest at ``path`` approved for one operation: the frozen split first (:func:`lock`;
    HoldoutError when it cannot be read), then the manifest's bytes, read once by the ingestion's
    loader (ManifestError when they cannot be read or parsed, or, with ``expected_sha256``, when
    they are not the bytes a caller approved), and the lock bound to that parse. No document is
    opened."""
    split_lock = lock()
    # the ingestion's loader, imported here: this module reads nothing else of the ingestion
    from tarifhub_ingest.ingestion import manifest as manifest_io  # noqa: PLC0415

    parsed, root, digest = manifest_io._load_with_digest(
        Path(path), expected_sha256=expected_sha256
    )
    return Approved(Path(path), digest, parsed, root, split_lock.within(parsed))
