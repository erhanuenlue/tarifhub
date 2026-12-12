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

# Owned by a parallel ticket (#135) at the time of #138; its header comment is fixed there.
PARALLEL_OWNED = {"apps/tarifguard/lib/analyst.ts"}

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
        "adr-029-030-proposed",
        re.compile(r"ADR-0(?:29|30),\s+proposed|ADR-030 and ADR-035, proposed"),
        "ADR-029 and ADR-030 are accepted",
        PARALLEL_OWNED,
    ),
]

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
        for rule_id, pattern, why, exempt in RULES:
            if rel in exempt:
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
