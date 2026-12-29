"""Whether a stored comparison holds the reading Erhan judged on 24 December 2026.

The console says how many of the sentences shown as a reason he confirmed
(docs/evidence/2026-12-24-section-reader.md), and only beside the reading he judged. The key of a
comparison cannot tell: it covers the documents, the index, the model and the versions of the prompt
and the brief (edition_import.comparison_key), not what the model answered, so a fresh import gets
the same key with other roles. Here the content decides: every change group with its kind, its column
and its positions, and per role the section and the SHA-256 of every sentence, at every position of
the group. The label and the ID of a group are left out, neither is part of what was read.

The console's marks name a sentence by its number in the section ("2.4/S3", apps/tarifguard/lib/
section-reader.json). So the numbers count too: a reading of the same sentences that numbers them
otherwise, after a change to how a section is cut into sentences, is not the judged one, and no
mark can stand beside another sentence.

Reading only: the answer is computed from the stored comparison at every request and written nowhere.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence

ROLES = ("reasons", "statements", "background", "validity")
# digest() of the stored comparison c0df10eba550 that docs/evidence/2026-12-24-section-reader/reading.json
# was copied from (check_reading.py there compares the two); test_judged_reading.py computes it again
# from reading.json
JUDGED = "0f3e500374f54314d1c3b99185797b5b610c7cf41626f8600cfffa4ba378e8f2"
# the same with every sentence's number
JUDGED_NUMBERED = "9baae086eaeedceb1cd61dc2f1eed5fc61dfc07d9b4773927ef2de66444bbf69"


def _roles(change: Mapping, numbered: bool) -> dict[str, list[list[str]]]:
    return {
        role: sorted(
            [
                quote["section"],
                *([quote["sid"]] if numbered else []),
                hashlib.sha256(quote["text"].encode()).hexdigest(),
            ]
            for quote in change.get(role) or ()
        )
        for role in ROLES
    }


def digest(
    groups: Sequence[Mapping], changes: Mapping[str, Sequence[Mapping]], *, numbered: bool = False
) -> str | None:
    """The SHA-256 of what a comparison's reading says, with ``numbered`` also under which number
    each sentence stands in its section. ``groups`` are its change groups (the
    summary's ``reading.groups``), ``changes`` the reading of each position (its brief's
    ``reason.changes``). None where the two do not fit: a position without the change of its group
    or with one of no group, or two positions of a group with different sentences."""
    content = []
    for group in groups:
        read = [
            [c for c in changes.get(code) or () if c["gid"] == group["gid"]]
            for code in group["positions"]
        ]
        if not read or any(len(own) != 1 or own[0]["kind"] != group["kind"] for own in read):
            return None
        roles = [_roles(own[0], numbered) for own in read]
        if any(other != roles[0] for other in roles):
            return None
        content.append([group["kind"], group["field"], sorted(group["positions"]), roles[0]])
    if sum(len(c) for c in changes.values()) != sum(len(g["positions"]) for g in groups):
        return None
    content.sort(key=lambda entry: json.dumps(entry, ensure_ascii=False))
    return hashlib.sha256(json.dumps(content, ensure_ascii=False).encode()).hexdigest()


def is_judged(summary: Mapping, payloads: Mapping[str, Mapping]) -> bool:
    """Whether a stored comparison (its summary and the payload of every position's brief) holds
    exactly the judged reading, every sentence under the number the marks name it by."""
    groups = (summary.get("reading") or {}).get("groups") or []
    changes = {code: (p.get("reason") or {}).get("changes") or [] for code, p in payloads.items()}
    return (digest(groups, changes), digest(groups, changes, numbered=True)) == (
        JUDGED,
        JUDGED_NUMBERED,
    )
