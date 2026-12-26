"""What «Modell ordnet» may order: the groups of two or more sentences, counted with the product's own function. No model is asked.

    scripts/analyst python docs/evidence/2026-12-26-model-order/count_groups.py

It needs the originals and TARIFHUB_ANALYST_STORE_URL and TARIFHUB_DB_URL on a copy of the stored comparison, and prints counts alone."""

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "commentary_rag"))

import analyst_api  # noqa: E402
import evidence_order  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

PAIRS = (["4700.00", "1368.00"], ["1012.00", "1745.00"])


def main() -> None:
    client = TestClient(analyst_api.app)
    key = client.get("/api/v1/comparisons").json()[0]["comparison_key"]
    listed = client.get(f"/api/v1/comparisons/{key}/questions").json()["groups"]
    codes = sorted(p["code"] for g in listed for p in g["positions"])
    together = {f"{r.get('sheet')}:{r['row_id']}" for r in analyst_api._evidence_approvals(key)["rows"] if r.get("in_order")}

    def groups(positions: list[str]) -> tuple[list[tuple[str, int]], bool]:
        """Each group's role and length, and whether its sentences are approved only together and in order."""
        inputs = analyst_api._evidence_inputs(key, positions)
        answer = analyst_api._evidence_built("ea-" + "0" * 16, 2, key, positions, inputs, analyst_api._evidence_ranks(positions, inputs))
        found = [(g["role"], len(g["ids"])) for g in evidence_order.groups(answer)]
        return found, any(approval in together for approval, _ in analyst_api._shown(answer))

    counted = {c: groups([c]) for c in codes}
    some = {c: found for c, (found, _) in counted.items() if found}
    offered = {c: found for c, found in some.items() if not counted[c][1]}
    print(f"{len(codes)} answers, {len(some)} with a group, {len(some) - len(offered)} never offered, {len(offered)} offered")
    for shape, n in Counter(tuple(f) for f in offered.values()).most_common():
        print(n, shape)
    for pair in PAIRS:
        print("+".join(pair), len(groups(pair)[0]), "groups")


if __name__ == "__main__":
    main()
