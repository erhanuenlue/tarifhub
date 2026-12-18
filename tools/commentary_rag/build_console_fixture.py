"""Build the Change Analyst console's test fixtures from the analyst's own code, never by hand.

``rules``: ``apps/tarifguard/tests/fixtures/analyst-comparison.json`` is the capture of the July
2026 import of 2 December 2026. The local model's readings of that day are not kept, so the
sentences each change is linked to stay as captured; what the code derives from a captured
sentence is derived again through today's code. That is the rule shown beside each validity
sentence (``change_evidence.validity_rules``, F09 of the review of 352d7ce): a deadline or an
evaluation period is not said to tell from when the change applies. ``--check`` writes nothing and
exits 1 when the fixture differs from what the code gives today.

``dates``: ``apps/tarifguard/tests/fixtures/analyst-dates.json`` is what
``test_answer_check.console_fixture`` builds: hand-written claims over synthetic passages, decided
by the release gate with stand-in judges (no model call). It is written again when the gate's output
changes, such as its version (answer-gate/7, F07 of the review of 352d7ce).

The script that made the first capture was named ``build_console_fixture.py`` in the fixture's
``_provenance`` but never kept in the repository; this file is the generator from 18 December 2026
on, and each run that changes a fixture records itself in the fixture's ``_generated``.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import subprocess
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ beside the tool, as in its other scripts
sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_evidence as ev  # noqa: E402 - after the bytecode switch

ROOT = Path(__file__).resolve().parents[2]
COMPARISON = ROOT / "apps" / "tarifguard" / "tests" / "fixtures" / "analyst-comparison.json"
DATES = ROOT / "apps" / "tarifguard" / "tests" / "fixtures" / "analyst-dates.json"
# the code whose output the rules step writes into the fixture
RULES_CODE = (Path(__file__).resolve().parent / "change_evidence.py",)


class FixtureError(Exception):
    """The fixture holds something today's code would not give it."""


def dumped(data: dict) -> str:
    """The fixtures' own format: one space of indent, UTF-8 as printed, a final newline."""
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


def validity_rules(fixture: dict) -> tuple[dict, list[dict]]:
    """The fixture with the rule of every validity sentence derived again, and each change made."""
    out = copy.deepcopy(fixture)
    changes = []
    for code, position in out["positions"].items():
        for change in (position.get("reason") or {}).get("changes") or []:
            for quote in change.get("validity") or []:
                rules = ev.validity_rules(quote["text"])
                if not rules:  # section_reader.roles would not give it the validity role
                    raise FixtureError(
                        f"{code} {quote['section']}/{quote['sid']}: no validity pattern matches"
                    )
                rule = "; ".join(rules)  # as section_reader.roles joins them
                if quote.get("rule") != rule:
                    changes.append(
                        {
                            "position": code,
                            "gid": change["gid"],
                            "section": quote["section"],
                            "sid": quote["sid"],
                            "before": quote.get("rule"),
                            "after": rule,
                        }
                    )
                    quote["rule"] = rule
    return out, changes


def _revision() -> str:
    try:
        done = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return done.stdout.strip()


def _generated(command: str, changes: list[dict]) -> dict:
    return {
        "by": "tools/commentary_rag/build_console_fixture.py",
        "command": command,
        "date": datetime.now(UTC).date().isoformat(),
        "revision": _revision(),
        "code_sha256": {
            p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in RULES_CODE
        },
        "capture": "the _provenance names build_console_fixture.py: a script of that name made the "
        "capture of 2 December 2026 and was not kept; this file derives parts of it again",
        "re_derived": "the rule of each validity sentence (change_evidence.validity_rules)",
        "kept_as_captured": "the readings' links, the briefs, the job and edition captures and "
        "the recorded run named in _provenance",
        "changed": changes,
    }


def rules(path: Path, *, check: bool) -> list[dict]:
    """Derive the validity rules of the fixture at ``path`` again; write it when one changed."""
    fixture = json.loads(path.read_text(encoding="utf-8"))
    out, changes = validity_rules(fixture)
    if changes and not check:
        out["_generated"] = _generated(
            "uv run --project services/ingestion --no-sync python "
            "tools/commentary_rag/build_console_fixture.py rules",
            changes,
        )
        path.write_text(dumped(out), encoding="utf-8")
    return changes


def dates_step(path: Path, *, check: bool) -> bool:
    """Write what ``test_answer_check.console_fixture`` builds to ``path`` unless it is there
    already; returns whether the file differs."""
    import test_answer_check  # noqa: PLC0415 - the synthetic answers are defined beside their test

    made = dumped(test_answer_check.console_fixture())
    differs = not path.exists() or path.read_text(encoding="utf-8") != made
    if differs and not check:
        path.write_text(made, encoding="utf-8")
    return differs


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    todo = parser.add_subparsers(dest="todo", required=True)
    one = todo.add_parser("rules", help="derive the validity rules of the console fixture again")
    one.add_argument("--fixture", type=Path, default=COMPARISON)
    one.add_argument("--check", action="store_true", help="write nothing; exit 1 on a difference")
    three = todo.add_parser("dates", help="write the synthetic answers of the dates fixture")
    three.add_argument("--fixture", type=Path, default=DATES)
    three.add_argument("--check", action="store_true", help="write nothing; exit 1 on a difference")
    args = parser.parse_args(argv)
    if args.todo == "dates":
        differs = dates_step(args.fixture, check=args.check)
        print(f"{args.fixture.name}: {'differs' if differs else 'unchanged'}")
        return 1 if differs and args.check else 0
    try:
        changes = rules(args.fixture, check=args.check)
    except FixtureError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    for c in changes:
        print(f"{c['position']} {c['section']}/{c['sid']}: «{c['before']}» -> «{c['after']}»")
    print(f"{len(changes)} rule(s) {'differ' if args.check else 'written'}")
    return 1 if changes and args.check else 0


if __name__ == "__main__":
    raise SystemExit(main())
