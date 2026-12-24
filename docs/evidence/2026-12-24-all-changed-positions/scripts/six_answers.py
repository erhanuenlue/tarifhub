"""The six prepared answers, recorded in every shape the product page asks for, IDs and times fixed.

    capture <file>          every shape of the six answers, once from the stored comparison through
                            the API and once from the committed test inputs (evidence_block1.json)
    compare <before> <after> [<diff.json>]
                            each shape byte for byte, and every place at which one differs

The shapes: revision 1, revision 2 (the simple search), «Agent» and «Modell ordnet» each without a
configured model and each with a scripted stand-in that ends its search at once or returns every group
reversed. No model, key or network is used. Run it from the repository root with the commentary venv, once
in a checkout of the state before and once after:

    export TARIFHUB_ANALYST_STORE_URL="sqlite:///$PWD/.scratch/comparison.db"
    export TARIFHUB_DB_URL="$TARIFHUB_ANALYST_STORE_URL"
    scripts/analyst python <this file> capture <file>
"""

from __future__ import annotations

import datetime as dt
import difflib
import hashlib
import json
import sys
import tempfile
import uuid
from pathlib import Path

REPO = Path.cwd()
COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"
SIX = [["4700.00", "1368.00"], ["1012.00", "1745.00"], ["4700.00"], ["1368.00"], ["1012.00"], ["1745.00"]]
UNTOUCHED = ("4700.00+1368.00", "4700.00", "1368.00")
NOW = dt.datetime(2026, 12, 24, 12, 0, 0, tzinfo=dt.UTC)


class _Clock(dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW


def _dump(body: object) -> str:
    return json.dumps(body, ensure_ascii=False, indent=1)


def capture(target: Path) -> int:
    """Record every shape into ``target``: {shape: {question: the response's JSON}}."""
    sys.path.insert(0, str(REPO / "tools" / "commentary_rag"))
    import analyst_api  # noqa: PLC0415 - from the checkout under test
    import evidence_answer as ea  # noqa: PLC0415
    import evidence_order  # noqa: PLC0415
    import evidence_queries  # noqa: PLC0415
    from fastapi.testclient import TestClient  # noqa: PLC0415
    from test_agent_route import Provider, reply  # noqa: PLC0415 - the scripted stand-in

    class _Id:
        hex = "0" * 32

    analyst_api.uuid = type("uuid", (), {"uuid4": staticmethod(lambda: _Id), "UUID": uuid.UUID})
    analyst_api.datetime = _Clock
    client = TestClient(analyst_api.app)
    real_provider = analyst_api._provider

    def refused():
        raise analyst_api._Refusal(503, "none", "no model in this recording")

    out: dict[str, dict[str, object]] = {}

    def keep(shape: str, asked: list[str], body: object) -> None:
        out.setdefault(shape, {})["+".join(asked)] = body

    def post(url: str, body: object | None = None) -> dict:
        response = client.post(url, json=body)
        response.raise_for_status()
        found = response.json()
        for name in ("elapsed_ms",):
            if name in found:
                found[name] = 0
        for step in found.get("steps") or []:
            step["latency_ms"] = 0
        return found

    for asked in SIX:
        first = post("/api/v1/evidence-answers", {"comparison": COMPARISON, "positions": asked})
        base = f"/api/v1/evidence-answers/{first['answer_id']}"
        keep("revision 1", asked, first)
        keep("revision 2", asked, post(f"{base}/search"))
        analyst_api._provider = refused
        keep("agent, no model", asked, post(f"{base}/agent"))
        keep("order, no model", asked, post(f"{base}/order"))
        with tempfile.TemporaryDirectory() as tmp:
            done = reply([{"type": "text", "text": "fertig"}], "end_turn")
            analyst_api._provider = Provider(done).configured(Path(tmp))
            analyst_api._embedder, kept = evidence_queries.load, analyst_api._embedder
            keep("agent, scripted", asked, post(f"{base}/agent"))
            analyst_api._embedder = kept
        with tempfile.TemporaryDirectory() as tmp:
            answer = ea.EvidenceAnswer.model_validate(out["order, no model"]["+".join(asked)]["answer"])
            groups = [{"group": g["group"], "order": g["ids"][::-1]} for g in evidence_order.groups(answer)]
            made = reply([{"type": "text", "text": json.dumps({"groups": groups})}], "end_turn")
            analyst_api._provider = Provider(made).configured(Path(tmp))
            keep("order, scripted", asked, post(f"{base}/order"))
        analyst_api._provider = real_provider
    import test_evidence_block1 as block1  # noqa: PLC0415 - the committed test inputs

    grants = analyst_api._evidence_approvals(COMPARISON)  # the approvals the product reads
    for asked in SIX:
        for revision, state in ((1, "ausstehend"), (2, "nicht ermittelt")):
            answer = block1.answer(asked, grants)
            fixed = answer.model_copy(update={"revision": revision, "search": ea.SearchInfo(state=state)})
            keep(f"test inputs, revision {revision}", asked, fixed.model_dump(mode="json", by_alias=True))
    target.write_text(_dump(out) + "\n", encoding="utf-8")
    print(json.dumps({s: {q: hashlib.sha256(_dump(b).encode()).hexdigest()[:12] for q, b in v.items()} for s, v in out.items()}, indent=1))
    return 0


def _differences(old: object, new: object, where: str = "") -> list[dict]:
    if type(old) is type(new) and isinstance(old, dict):
        out = []
        for k in [*old, *(k for k in new if k not in old)]:
            at = f"{where}.{k}" if where else str(k)
            if k not in new:
                out.append({"at": at, "before": old[k]})
            elif k not in old:
                out.append({"at": at, "after": new[k]})
            else:
                out += _differences(old[k], new[k], at)
        if not out and list(old) != list(new):
            out.append({"at": where, "before": list(old), "after": list(new)})
        return out
    if type(old) is type(new) and isinstance(old, list) and len(old) == len(new):
        return [d for i, (a, b) in enumerate(zip(old, new, strict=True)) for d in _differences(a, b, f"{where}[{i}]")]
    if type(old) is type(new) and isinstance(old, list):
        return _elements(old, new, where)
    return [] if old == new and type(old) is type(new) else [{"at": where, "before": old, "after": new}]


def _elements(old: list, new: list, where: str) -> list[dict]:
    """Two lists of different length: what stands in both is left out, a card is held against the card of the
    same kind that stands in its place, and what was put in or taken out is named whole."""
    out = []
    matcher = difflib.SequenceMatcher(None, [_dump(x) for x in old], [_dump(x) for x in new], autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        left, right = list(range(i1, i2)), list(range(j1, j2))
        for i in list(left):
            j = next((j for j in right if isinstance(old[i], dict) and isinstance(new[j], dict) and old[i].get("kind") == new[j].get("kind")), None)
            if j is not None:
                out += _differences(old[i], new[j], f"{where}[{i} -> {j}]")
                left.remove(i)
                right.remove(j)
        out += [{"at": f"{where}[{i}]", "before": old[i]} for i in left] + [{"at": f"{where}[{j}]", "after": new[j]} for j in right]
    return out


def compare(before: Path, after: Path, target: Path | None) -> int:
    """Name every place at which a shape differs; fail when one of the three untouched answers does."""
    old, new = (json.loads(p.read_text(encoding="utf-8")) for p in (before, after))
    if {s: list(v) for s, v in old.items()} != {s: list(v) for s, v in new.items()}:
        raise SystemExit("the two recordings do not hold the same shapes and questions")
    found = {
        "before_sha256": hashlib.sha256(before.read_bytes()).hexdigest(),
        "after_sha256": hashlib.sha256(after.read_bytes()).hexdigest(),
        "shapes": len(old),
        "equal": {q: all(_dump(old[s][q]) == _dump(new[s][q]) for s in old) for q in next(iter(old.values()))},
        "differences": {
            s: {q: d for q in v if (d := _differences(v[q], new[s][q]))} for s, v in old.items()
        },
    }
    if target:
        target.write_text(_dump(found) + "\n", encoding="utf-8")
    print(json.dumps({"equal": found["equal"], "places": {s: {q: len(d) for q, d in v.items()} for s, v in found["differences"].items()}}, indent=1))
    return 0 if all(found["equal"][q] for q in UNTOUCHED) else 1


if __name__ == "__main__":
    command, *names = sys.argv[1:] or [""]
    if command == "capture" and len(names) == 1:
        raise SystemExit(capture(Path(names[0])))
    if command == "compare" and len(names) in (2, 3):
        raise SystemExit(compare(Path(names[0]), Path(names[1]), Path(names[2]) if len(names) == 3 else None))
    print(__doc__)
    raise SystemExit(2)
