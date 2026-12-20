"""One evidence answer per route setting (TARIFHUB_ANALYST_PROVIDER claude, local), through the real
route (TestClient), without a key: the content (answer ID and time left out) must be equal.

    TARIFHUB_ANALYST_STORE_URL=sqlite:///<copy>/store.db TARIFHUB_DB_URL=sqlite:///<copy>/al.db \\
        python docs/evidence/2026-12-20-in-force-bridge/proof/routes.py
"""

import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools" / "commentary_rag"))

from fastapi.testclient import TestClient

import analyst_api
import approval_sheet

SELECTIONS = {"pair-a": ["1368.00", "4700.00"], "4700.00": ["4700.00"], "pair-b": ["1012.00", "1745.00"]}


def content(client: TestClient, positions: list[str]) -> str:
    first = client.post(
        "/api/v1/evidence-answers", json={"comparison": approval_sheet.COMPARISON, "positions": positions}
    )
    first.raise_for_status()
    second = client.post(f"/api/v1/evidence-answers/{first.json()['answer_id']}/search")
    second.raise_for_status()
    body = {k: v for k, v in second.json().items() if k not in ("answer_id", "created_at")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def main() -> int:
    out = {}
    for route in ("claude", "local"):
        os.environ["TARIFHUB_ANALYST_PROVIDER"] = route
        client = TestClient(analyst_api.app)
        for name, positions in SELECTIONS.items():
            out[(route, name)] = content(client, positions)
    differ = 0
    for name in SELECTIONS:
        claude, local = out[("claude", name)], out[("local", name)]
        differ += claude != local
        print(name, claude[:16], local[:16], "equal" if claude == local else "DIFFER")
    return 1 if differ else 0


if __name__ == "__main__":
    raise SystemExit(main())
