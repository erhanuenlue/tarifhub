"""Which judged answers read today as he read them? Asks a running API for each of them. No model, nothing is changed but same-today.json.

    python3 docs/evidence/2026-12-26-product-answers/scripts/same_today.py http://127.0.0.1:8191/api/v1 <commit of the API>          # compares
    python3 docs/evidence/2026-12-26-product-answers/scripts/same_today.py http://127.0.0.1:8191/api/v1 <commit of the API> write    # writes

The hashes are formed by the two scripts that formed them when he judged: 24-december/answer_state.py and sample_state.py.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True
FOLDER = Path(__file__).resolve().parents[1]
COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"
PAIRS = {"pair-a": ["4700.00", "1368.00"], "pair-b": ["1012.00", "1745.00"]}
ROUNDS = {"24-december": "24-december/answer_state.py", "round-1": "sample_state.py", "round-2": "sample_state.py", "round-3": "sample_state.py"}


def state_of(script: str):
    spec = importlib.util.spec_from_file_location("state", FOLDER / script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.state


def call(url: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with direct.open(urllib.request.Request(url, data, {"content-type": "application/json"})) as response:
        return json.load(response)


def answer(api: str, name: str) -> dict:
    if name == "suche-6299.50":
        return call(f"{api}/comparisons/{COMPARISON}/questions")["note"]
    found = call(f"{api}/evidence-answers", {"comparison": COMPARISON, "positions": PAIRS.get(name, [name])})
    return found.get("answer", found)


def main(api: str, commit: str, *write: str) -> int:
    judged = {name: json.loads((FOLDER / name / "state.json").read_text(encoding="utf-8")) for name in ROUNDS}
    now = {name: answer(api.rstrip("/"), name) for name in sorted({n for held in judged.values() for n in held})}
    out = {"commit": commit, "rounds": {}}
    for name, script in ROUNDS.items():
        of = state_of(script)
        equal = [n for n, was in judged[name].items() if of(now[n]) == was]
        out["rounds"][name] = {"same": sorted(equal), "changed": sorted(set(judged[name]) - set(equal))}
        print(f"{name}: {len(judged[name])} judged, {len(equal)} read the same today")
    text, file = json.dumps(out, ensure_ascii=False, indent=1) + "\n", FOLDER / "same-today.json"
    if write == ("write",):
        file.write_text(text, encoding="utf-8")
    held = json.loads(file.read_text(encoding="utf-8"))
    print("same-today.json agrees" if held["rounds"] == out["rounds"] else "same-today.json differs")
    return 0 if held["rounds"] == out["rounds"] else 1


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        raise SystemExit(__doc__)
    sys.exit(main(*sys.argv[1:]))
