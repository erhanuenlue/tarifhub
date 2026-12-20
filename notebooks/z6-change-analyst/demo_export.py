"""Capture a real Change Analyst demo run for the notebook (ADR-035): what the installation stored
and the automatic checks against its originals, written to daten/demo-run/ or to the folder --out.

Run it against a running installation (console port and Phoenix port), after the July 2026
import and its repetition; it changes nothing there except, with --agent, one fresh answer of the
bounded agent for the named position (local model, no cost). The console of the native start
(root README) listens on port 3000; the files in daten/demo-run/ were captured on 2 Dec 2026 from the
standalone installation, before it was removed on 13 Dec 2026. The script has not run since, and
never against the native start. Without --out it replaces those files; to try it, write elsewhere:

    python3 demo_export.py --out "${TMPDIR:-/tmp}/tarifhub-demo-run" \
        --console http://localhost:3000 --phoenix http://127.0.0.1:6006 --agent 6107.35

Standard library only. Every request goes through the console's own proxy (/api/analyst/...),
as the browser's do. The checks recorded here are recomputed by the notebook from these files:
the official tax points against the workbook cells, each document against the manifest hash it
is served under, each reason quote against the page it is said to stand on.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path(__file__).with_name("daten") / "demo-run"


def slim(view: dict) -> dict:
    """One position's brief as the notebook needs it: the official changes, the reason with its
    quotes, and per anchor only where it points (the full brief stays in the installation)."""
    item = view["item"]
    return {
        "code": view["code"],
        "from_edition": view["from_edition"],
        "to_edition": view["to_edition"],
        "item": {
            k: item[k]
            for k in (
                "code",
                "bag_code",
                "status",
                "designation",
                "changes",
                "text_changes",
            )
        }
        | {
            "coverage": [
                {"part": c["part"], "status": c["status"]} for c in item["coverage"]
            ]
        },
        "excerpts": view["excerpts"],
        "anchors": [
            {k: a[k] for k in ("claim", "edition", "document_sha256", "page", "mode")}
            for a in view["anchors"]
        ],
        "records": view["records"],
        "reason": view["reason"],
    }


def get(
    base: str,
    path: str,
    query: list[tuple[str, str]] | None = None,
    method: str = "GET",
    body=None,
):
    url = base + path + ("?" + urllib.parse.urlencode(query) if query else "")
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        url, data=data, method=method, headers={"content-type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=1200) as response:
            raw = response.read()
            return response.status, dict(response.headers), raw
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read()


def get_json(base: str, path: str, **options):
    status, _, raw = get(base, path, **options)
    if status >= 400:
        raise SystemExit(f"{path}: HTTP {status} {raw[:300]!r}")
    return json.loads(raw)


def write(out: Path, name: str, value) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / name).write_text(
        json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--console", default="http://localhost:3000")
    parser.add_argument("--phoenix", default="http://127.0.0.1:6006")
    parser.add_argument(
        "--agent", default=None, help="one position for a fresh agent answer"
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=OUT,
        help="folder for the captured files (default: daten/demo-run/ beside this script,"
        " which replaces the run recorded on 2 Dec 2026)",
    )
    args = parser.parse_args()
    out = args.out
    api = args.console.rstrip("/") + "/api/analyst"

    editions = get_json(api, "/editions")
    write(out, "editions.json", editions)
    jobs = get_json(api, "/imports")
    write(out, "imports.json", jobs)
    comparisons = get_json(api, "/comparisons")
    key = comparisons[0]["comparison_key"]
    view = get_json(api, f"/comparisons/{key}")
    write(out, "comparison.json", view)
    positions = {
        row["code"]: get_json(api, f"/comparisons/{key}/positions/{row['code']}")
        for row in view["positions"]
    }
    write(
        out, "positions.json", {code: slim(view_) for code, view_ in positions.items()}
    )

    # Official values against the workbook cells of both editions (the stored text and the value
    # after the decimal contract, as the API reads them from the hash-checked workbooks).
    workbooks = {
        e["effective_date"]: d["sha256"]
        for e in editions["editions"]
        for d in e["documents"]
        if d["kind"] == "full_list_xlsx"
    }
    cells = {}
    for code, item in positions.items():
        if not item["item"]["changes"]:
            continue
        stored = item["item"]["code"]
        cells[code] = {
            day: get(api, f"/sources/{sha}/cells", [("position", stored)])
            for day, sha in workbooks.items()
        }
        cells[code] = {
            day: json.loads(raw) if status == 200 else {"status": status}
            for day, (status, _, raw) in cells[code].items()
        }
    write(out, "cells.json", cells)

    # Every document a brief or a reason points at, as the API serves it.
    shas = sorted(
        {a["document_sha256"] for p in positions.values() for a in p["anchors"]}
        | {
            q["document_sha256"]
            for p in positions.values()
            for c in p["reason"]["changes"]
            for q in c["reasons"] + c["statements"]
        }
    )
    sources = []
    for sha in shas:
        status, headers, raw = get(api, f"/sources/{sha}")
        sources.append(
            {
                "sha256": sha,
                "status": status,
                "served_sha256": headers.get("x-content-sha256"),
                "bytes": len(raw),
            }
        )
    write(out, "sources.json", sources)

    # Every reason quote looked up on the page it is said to stand on.
    quotes = {}
    for p in positions.values():
        for c in p["reason"]["changes"]:
            for q in c["reasons"] + c["statements"]:
                quotes[(q["document_sha256"], q["page"], q["text"])] = q
    checks = []
    for (sha, page, text), q in sorted(quotes.items()):
        status, _, raw = get(
            api,
            f"/sources/{sha}/pages/{page}",
            [("mode", "text"), ("find", text[:1200])],
        )
        found = json.loads(raw).get("found") if status == 200 else None
        checks.append(
            {
                "sha256": sha,
                "page": page,
                "section": q["section"],
                "sid": q["sid"],
                "text": text,
                "status": status,
                "found": found,
            }
        )
    write(out, "quote-checks.json", checks)

    if args.agent:
        item = positions[args.agent]
        run = get_json(
            api,
            "/agent-runs",
            method="POST",
            body={
                "positions": [args.agent],
                "from": item["from_edition"],
                "to": item["to_edition"],
                "comparison": key,
            },
        )
        write(out, "agent-run.json", run)
    try:
        spans, cursor = [], None
        while True:
            query = [("limit", "500")] + ([("cursor", cursor)] if cursor else [])
            data = get_json(
                args.phoenix.rstrip("/"),
                "/v1/projects/tarifhub-change-analyst/spans",
                query=query,
            )
            spans += data.get("data", [])
            cursor = data.get("next_cursor")
            if not cursor:
                break
        write(out, "phoenix-spans.json", spans)
    except (
        SystemExit,
        OSError,
    ) as exc:  # Phoenix not reachable: the run records still stand
        print(f"Phoenix not exported: {exc}", file=sys.stderr)
    print(
        json.dumps(
            {
                "comparison": key,
                "positions": len(positions),
                "sources": len(sources),
                "quotes": len(checks),
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
