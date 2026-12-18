"""Build the Change Analyst console's test fixtures from the analyst's own code, never by hand.

``rules``: ``apps/tarifguard/tests/fixtures/analyst-comparison.json`` is the capture of the July
2026 import of 2 December 2026. The local model's readings of that day are not kept, so the
sentences each change is linked to stay as captured; what the code derives from a captured
sentence is derived again through today's code. That is the rule shown beside each validity
sentence (``change_evidence.validity_rules``, F09 of the review of 352d7ce): a deadline or an
evaluation period is not said to tell from when the change applies. ``--check`` writes nothing and
exits 1 when the fixture differs from what the code gives today.

``pages``: ``apps/tarifguard/tests/fixtures/analyst-occurrence.json`` holds, read from a running
Analyst API (``--api``) over the real originals, the stored briefs of 1012.00 and 6203.56 and the
API's own page view of each of their in-force quotes, as the console asks for it (mode, words and
the occurrence the brief counted; F05 of the review of 352d7ce). Page 4 of July 2026 prints «Diese
Änderungen treten per 1. Juli 2026 in Kraft.» in 2.2 and again in 2.3. Beside each quote's view it
records the view of the occurrence after the last one the page holds, which the API does not find.
The mock API (``tests/mock-analyst.mjs``) serves these views; nothing in them is written by hand.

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
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ beside the tool, as in its other scripts
sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_evidence as ev  # noqa: E402 - after the bytecode switch

ROOT = Path(__file__).resolve().parents[2]
COMPARISON = ROOT / "apps" / "tarifguard" / "tests" / "fixtures" / "analyst-comparison.json"
DATES = ROOT / "apps" / "tarifguard" / "tests" / "fixtures" / "analyst-dates.json"
OCCURRENCE = ROOT / "apps" / "tarifguard" / "tests" / "fixtures" / "analyst-occurrence.json"
# the code whose output the rules step writes into the fixture
RULES_CODE = (Path(__file__).resolve().parent / "change_evidence.py",)
# the code whose output the pages step reads from the API: the brief's counting and the marking
PAGES_CODE = tuple(
    Path(__file__).resolve().parent / name for name in ("change_brief.py", "analyst_api.py")
)
# F05: page 4 of July 2026 prints their in-force sentence in 2.2 (1012.00) and in 2.3 (6203.56)
OCCURRENCE_POSITIONS = ("1012.00", "6203.56")
SPAN = ("2026-01-01", "2026-07-01")
API = "http://127.0.0.1:8091"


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


def _code(paths: Sequence[Path]) -> dict[str, str]:
    return {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths
    }


def _generated(command: str, changes: list[dict]) -> dict:
    return {
        "by": "tools/commentary_rag/build_console_fixture.py",
        "command": command,
        "date": datetime.now(UTC).date().isoformat(),
        "revision": _revision(),
        "code_sha256": _code(RULES_CODE),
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


Get = Callable[[str, dict | None], dict]


def api_reader(api: str) -> Get:
    """GET a JSON resource of the Analyst API at ``api``, its parameters repeated as the console
    repeats ``find``; an answer other than 200 is refused."""

    def get(path: str, params: dict | None = None) -> dict:
        query = "?" + urllib.parse.urlencode(params, doseq=True) if params else ""
        url = f"{api.rstrip('/')}/api/v1/{path}{query}"
        try:
            with urllib.request.urlopen(url, timeout=300) as res:
                return json.loads(res.read())
        except (urllib.error.URLError, OSError) as exc:
            raise FixtureError(f"GET {url}: {exc}") from None

    return get


def page_query(anchor: dict, occurrence: int | None) -> dict:
    """What the console asks for the page of a marked anchor (SourceViewer.tsx)."""
    query: dict = {"mode": anchor["mode"], "find": list(anchor["find"])}
    if anchor["mode"] == "text" and occurrence is not None:
        query["occurrence"] = occurrence
    return query


def occurrence_pages(get: Get, key: str, positions: Sequence[str] = OCCURRENCE_POSITIONS) -> dict:
    """The stored briefs of ``positions`` in the API's current comparison of July 2026, under the
    mock's comparison ``key``, and the API's page view of each of their in-force quotes; per page
    and text also the view of the first occurrence the page does not hold."""
    health = get("health", None)
    current = [
        c
        for c in get("comparisons", None)
        if c.get("current", True) and (c["from_edition"], c["to_edition"]) == SPAN
    ]
    if not current:
        raise FixtureError("the API holds no current comparison of July 2026: import it first")
    own = current[0]["comparison_key"]
    views, pages, last = {}, [], {}
    for code in positions:
        view = get(f"comparisons/{own}/positions/{code}", None)
        quotes = [
            a for a in view["anchors"] if a["claim"] == "in_force" and a["mode"] == "text"
        ]
        if not quotes:
            raise FixtureError(f"{code}: the stored brief has no in-force quote")
        for anchor in quotes:
            occurrence = anchor.get("occurrence")
            page = get(
                f"sources/{anchor['document_sha256']}/pages/{anchor['page']}",
                page_query(anchor, occurrence),
            )
            if not page["found"] or not page["boxes"]:
                raise FixtureError(f"{code}: page {anchor['page']} does not mark its quote")
            pages.append(_entry(anchor, occurrence, page))
            at = (anchor["document_sha256"], anchor["page"], tuple(anchor["find"]))
            if (occurrence or 0) >= last.get(at, (-1, None))[0]:
                last[at] = (occurrence or 0, anchor)
        views[code] = {**view, "comparison_key": key}
    for highest, anchor in last.values():
        beyond = highest + 1
        page = get(
            f"sources/{anchor['document_sha256']}/pages/{anchor['page']}",
            page_query(anchor, beyond),
        )
        if page["found"] or page["boxes"]:
            raise FixtureError(f"page {anchor['page']} holds occurrence {beyond} of the quote")
        pages.append(_entry(anchor, beyond, page))
    return {
        "_generated": {
            "by": "tools/commentary_rag/build_console_fixture.py",
            "command": "uv run --project services/ingestion --no-sync python "
            "tools/commentary_rag/build_console_fixture.py pages --api " + API,
            "date": datetime.now(UTC).date().isoformat(),
            "revision": _revision(),
            "code_sha256": _code(PAGES_CODE),
            "api": {
                "api_version": health.get("api_version"),
                "manifest_sha256": health.get("manifest_sha256"),
                "comparison_key": own,
            },
            "served_under": "the comparison key of analyst-comparison.json, as the mock serves "
            "one comparison",
        },
        "positions": views,
        "pages": pages,
    }


def _entry(anchor: dict, occurrence: int | None, view: dict) -> dict:
    return {
        "sha256": anchor["document_sha256"],
        "page": anchor["page"],
        "mode": anchor["mode"],
        "find": list(anchor["find"]),
        "occurrence": occurrence,
        "view": view,
    }


def _same(a: dict, b: dict) -> bool:
    return {k: v for k, v in a.items() if k != "_generated"} == {
        k: v for k, v in b.items() if k != "_generated"
    }


def pages_step(api: str, out: Path, *, check: bool) -> bool:
    """Read the views from the API at ``api``; write them to ``out`` unless they are the same.
    Returns whether they differ from the file."""
    key = json.loads(COMPARISON.read_text(encoding="utf-8"))["view"]["comparison"][
        "comparison_key"
    ]
    made = occurrence_pages(api_reader(api), key)
    before = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    differs = before is None or not _same(before, made)
    if differs and not check:
        out.write_text(dumped(made), encoding="utf-8")
    return differs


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
    two = todo.add_parser("pages", help="read the occurrence fixture from a running Analyst API")
    two.add_argument("--api", default=API)
    two.add_argument("--fixture", type=Path, default=OCCURRENCE)
    two.add_argument("--check", action="store_true", help="write nothing; exit 1 on a difference")
    three = todo.add_parser("dates", help="write the synthetic answers of the dates fixture")
    three.add_argument("--fixture", type=Path, default=DATES)
    three.add_argument("--check", action="store_true", help="write nothing; exit 1 on a difference")
    args = parser.parse_args(argv)
    if args.todo == "dates":
        differs = dates_step(args.fixture, check=args.check)
        print(f"{args.fixture.name}: {'differs' if differs else 'unchanged'}")
        return 1 if differs and args.check else 0
    try:
        if args.todo == "pages":
            differs = pages_step(args.api, args.fixture, check=args.check)
            print(f"{args.fixture.name}: {'differs' if differs else 'unchanged'}")
            return 1 if differs and args.check else 0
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
