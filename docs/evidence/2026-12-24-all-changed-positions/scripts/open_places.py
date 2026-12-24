"""Open every place the recorded answers name through the viewer's own routes: is it marked there?

    scripts/analyst python <this file> <answers.json>

A PDF place has to be found with at least one marked box, a workbook place to be a cell of the position's row (the
row reader of the answer, which reads each workbook once). Each place is opened once. No store is needed, only the checked originals; the run fails when one place is not marked.
"""

from __future__ import annotations

import collections
import functools
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools" / "commentary_rag"))

import analyst_api
from fastapi.testclient import TestClient


def sources(value: object) -> list[dict]:
    """Every source anywhere in a recorded body."""
    if isinstance(value, dict):
        own = [value] if "document_sha256" in value and "mode" in value else []
        return own + [s for v in value.values() for s in sources(v)]
    return [s for v in value for s in sources(v)] if isinstance(value, list) else []


ROWS = analyst_api._evidence_rows(analyst_api.DOCUMENTS.approve())
_READ: dict[str, tuple] = {}
_verified, _count = analyst_api.DOCUMENTS.verified, functools.lru_cache(analyst_api._page_count)


def _once(sha256: str, approved: object = None) -> tuple:
    """The checked bytes of a document, read and hashed once for this run."""
    if sha256 not in _READ:
        _READ[sha256] = _verified(sha256, approved)
    return _READ[sha256]


analyst_api.DOCUMENTS.verified, analyst_api._page_count = _once, _count


def marked(source: dict) -> bool:
    """The viewer finds the place and marks it."""
    client, base = TestClient(analyst_api.app), f"/api/v1/sources/{source['document_sha256']}"
    if source["mode"] == "cells":
        return set(source["cells"]) <= {cell for cell, _ in (ROWS(source["document_sha256"], source["position"]) or {}).values()}
    asked = {"mode": source["mode"], "find": source["find"]}
    if source["mode"] == "text" and source["occurrence"] is not None:
        asked["occurrence"] = source["occurrence"]
    view = client.get(f"{base}/pages/{source['page']}", params=asked).json()
    return view.get("found") is True and bool(view["boxes"])


def main(path: Path) -> int:
    """Open them all and count by kind."""
    recorded = json.loads(path.read_text(encoding="utf-8"))
    places = {json.dumps(s, sort_keys=True): s for s in sources([recorded["questions"], recorded["answers"]])}
    for sha, position in {(s["document_sha256"], s["position"]) for s in places.values() if s["mode"] == "cells"}:
        ROWS(sha, position)  # each workbook is read here, before the threads
    with ThreadPoolExecutor(6) as pool:
        held = list(pool.map(marked, places.values()))
    kinds = collections.Counter(s["kind"] for s in places.values())
    missing = [s for s, ok in zip(places.values(), held, strict=True) if not ok]
    print(json.dumps({"places": len(places), "marked": sum(held), "by kind": kinds, "not marked": missing[:5]}, ensure_ascii=False))
    return 1 if missing else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    raise SystemExit(main(Path(sys.argv[1])))
