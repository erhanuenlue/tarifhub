"""The frozen holdout as the Change Analyst enforces it (split/README.md, "Use of each role").

The family split (split/split.json) gives every commentary family a role. The families of role
``test`` lie in a few commentary editions, and the reserved slot ``sealed-2027`` seals every source
effective from 2027-01-01. The product (the Change Analyst API, the brief it builds, the corpus it
loads and ranks, the edition import and the documents it serves) reads none of them: an edition
that holds a test family, or that the sealed slot covers, is locked as a whole, and the lock is
checked before any of its documents is opened, hashed or parsed.

The lock is read from the split each time it is needed and fails closed: a missing, unreadable or
foreign split, a split whose bytes differ from the SHA-256 its freeze record pins
(split/freeze.json, written when the split was frozen), a missing or unreadable freeze record, or a
test key without an edition date, raises HoldoutError instead of locking nothing. The evaluation
tools (run_eval, the Z3 and Z4 runners, training_inventory) read test material by design and do
not use this module.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPLIT = HERE / "split" / "split.json"
FREEZE_RECORD = "freeze.json"  # beside the split: it pins the split's SHA-256
PINNED_AS = "split.json"  # the split's name among the freeze record's files
SEALED_FROM = "2027-01-01"  # the reserved slot sealed-2027
_DATED = re.compile(r"\d{4}-\d{2}-\d{2}")  # a key's edition part starts with its ISO date


class HoldoutError(RuntimeError):
    """The split cannot be read as a lock: no document may be opened until it can."""


@dataclass(frozen=True)
class Lock:
    """The editions the product must not read (ISO dates): those holding a test family of the
    split, and every edition from ``sealed_from`` on."""

    test_editions: frozenset[str]
    sealed_from: str | None
    split_sha256: str

    def reason(self, edition: str) -> str | None:
        """Why ``edition`` is locked: ``test``, ``sealed`` or None (not locked)."""
        day = edition[:10]
        if edition in self.test_editions or day in self.test_editions:
            return "test"
        if self.sealed_from is not None and day >= self.sealed_from:
            return "sealed"
        return None

    def why(self, edition: str) -> str | None:
        """The detail of a refusal for a locked ``edition`` (it names no family), or None."""
        reason = self.reason(edition)
        if reason == "test":
            return f"edition {edition} holds test families of the frozen split: locked"
        if reason == "sealed":
            return f"edition {edition} lies in the sealed slot (from {self.sealed_from}): locked"
        return None

    def permitted(self, editions: Iterable[str]) -> tuple[str, ...]:
        """``editions`` without the locked ones, oldest first."""
        return tuple(sorted(e for e in set(editions) if self.reason(e) is None))

    def refusal(self, editions: Iterable[str], start: str, end: str) -> str | None:
        """The detail refusing a comparison from ``start`` to ``end``, or None. A comparison reads
        both ends and every edition listed between them (``editions``: the manifest's dates), so a
        locked one among them refuses it."""
        span = {start, end} | {e for e in editions if start <= e <= end}
        return next((why for e in sorted(span) if (why := self.why(e)) is not None), None)


def lock(split: Path | None = None, freeze: Path | None = None) -> Lock:
    """The lock the split at ``split`` (SPLIT unless given) implies, read now.

    The split's bytes are checked first against the SHA-256 its freeze record pins (``freeze``,
    by default freeze.json beside the split; key files."split.json"): a split emptied of its
    families or its reserved slot would otherwise lock nothing. HoldoutError when the split or the
    freeze record cannot be read, the record pins no split or other bytes, the split is not a
    tarifhub-shared-split of version 1, or it holds a test section or page key whose edition part
    does not start with an ISO date."""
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
    return Lock(
        test_editions=frozenset(parts) | {p[:10] for p in parts},
        sealed_from=SEALED_FROM if sealed else None,
        split_sha256=digest,
    )
