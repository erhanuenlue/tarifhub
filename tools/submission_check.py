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
        "Z4 was rated by one person (docs/evidence/2026-12-11-z4-primary-run.md)",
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
        re.compile(r"ADR-0(?:29|30|31|35),\s+proposed|ADR-0(?:31|35) \(proposed"),
        "ADR-029, ADR-030, ADR-031 and ADR-035 are accepted",
        set(),
    ),
    (
        "boundary-confirmed",
        re.compile(
            r"(?i)(?:grenze|abgrenzung|boundary|\bcommit\b)(?![^.\n]{0,100}\b(?:nicht|not|kein\w*|never|nie)\b)"
            r"[^.\n]{0,80}(?:mit dem|vom|by the) (?:dozenten|lecturer)[^.\n]{0,20}(?:bestätigt|confirmed)"
            r"|(?:dozent|lecturer)(?![^.\n]{0,100}\b(?:nicht|not|kein\w*|never|nie)\b)\w*[^.\n]{0,40}"
            r"(?:bestätigt|confirmed)[^.\n]{0,40}(?:grenze|abgrenzung|boundary|\bcommit\b|530f850)"
        ),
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
    "boundary-confirmed": ("dozent", "lecturer"),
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
