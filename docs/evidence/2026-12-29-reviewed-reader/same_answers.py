"""Does everything but the reading of the commentary stay what it was, byte for byte?

    python same_answers.py record <address of the API> <file>    asks a running API and writes what it answers
    python same_answers.py compare <file> <file>                 compares two records; ends with 1 at any difference

Asked are, of the stored comparison of January and July 2026: its list entry and its 174 positions, the
questions of the product page, the check of the list, for every changed position and for the pairs of the
prepared questions the evidence answer (revision 1), the same with its search (revision 2) and the reading
notes, and the twelve stored runs. Left out are the reading itself and what names one request or one import
(``LEFT_OUT``): the reading is what may differ, the rest must not. The record holds one checksum per answer
and the answer itself, so that a difference can be read. The reading of the 174 positions is kept beside them,
without what the page shows in place of a stored sentence (``shown``, ``shown_title``): compare says whether it
is the same and how many sentences are shown otherwise, and that decides nothing.

It asks the two local addresses only and starts nothing: give it an API that runs on copies of the data.
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

KEY = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"
PAIRS = (("1368.00", "4700.00"), ("1012.00", "1745.00"))  # the prepared questions about two positions
SINGLE = ("4700.00", "1368.00", "1012.00", "1745.00")  # and about one: they are among the 174
RUNS = 12
# by where it stands: what the import read, and what names one request, one job or one moment
LEFT_OUT = {
    "comparison": (
        "job_id",
        "created_at",
        *(f"summary/{n}" for n in ("reading", "derivation", "reasons", "reasons_by_change", "reasons_by_group")),
    ),
    "row": ("reason_status", "reason_counts"),
    "position": ("job_id", "created_at", "reason", "reason_status", "reading_judged"),
    "answer": ("answer_id", "created_at", "at"),
}


def _open(address: str):
    if not address.startswith(("http://127.0.0.1:", "http://localhost:")):
        raise SystemExit("STOP: only an API on this machine")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def ask(path: str, body: dict | None = None) -> dict | list:
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(address.rstrip("/") + path, data, {"content-type": "application/json"}, method="GET" if body is None else "POST")
        try:
            with opener.open(request, timeout=300) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as refused:
            raise SystemExit(f"STOP: {path} answers {refused.code}: {refused.read().decode()[:300]}") from None
        except urllib.error.URLError as why:
            raise SystemExit(f"STOP: no API at {address}: {why.reason}") from None

    return ask


def _without(value: dict, names: tuple[str, ...]) -> dict:
    out = json.loads(json.dumps(value))
    for name in names:
        *path, last = name.split("/")
        at = out
        for part in path:
            at = at.get(part) or {}
        at.pop(last, None)
    return out


def _stored_reading(reason: dict) -> tuple[dict, int]:
    """A position's reading as it is stored, and at how many of its sentences the page shows another text."""
    out, corrected = json.loads(json.dumps(reason)), 0
    for change in out.get("changes") or ():
        for quote in (q for role in change.values() if isinstance(role, list) for q in role if isinstance(q, dict)):
            corrected += quote.pop("shown", None) is not None
            quote.pop("shown_title", None)
    return out, corrected


def _text(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def record(address: str, target: Path) -> None:
    """Every answer of the API that must not change, in one file."""
    if target.exists():
        raise SystemExit(f"STOP: {target} is there already")
    ask, found = _open(address), {}
    listed = [c for c in ask("/api/v1/comparisons") if c["comparison_key"] == KEY]
    if len(listed) != 1:
        raise SystemExit("STOP: the API does not serve the comparison of the approvals")
    found["comparison"] = _without(listed[0], LEFT_OUT["comparison"])
    base = f"/api/v1/comparisons/{KEY}"
    whole = ask(base)
    codes = [p["code"] for p in whole["positions"]]
    if len(codes) != 174 or not {*SINGLE, *PAIRS[0], *PAIRS[1]} <= {*codes}:
        raise SystemExit(f"STOP: {len(codes)} positions, or one of the prepared questions is missing")
    found["positions"] = [_without(p, LEFT_OUT["row"]) for p in whole["positions"]]
    found["questions"] = ask(f"{base}/questions")
    found["list check"] = ask(f"{base}/list-check?" + "&".join(f"position={p}" for p in SINGLE))
    reading, shown_otherwise = {}, 0
    for code in codes:
        position = ask(f"{base}/positions/{code}")
        found[f"position {code}"] = _without(position, LEFT_OUT["position"])
        reading[code], corrected = _stored_reading(position["reason"])
        shown_otherwise += corrected
    for asked in (*((c,) for c in codes), *PAIRS):
        name = " and ".join(asked)
        first = ask("/api/v1/evidence-answers", {"comparison": KEY, "positions": list(asked)})
        found[f"answer {name}"] = _without(first, LEFT_OUT["answer"])
        found[f"answer {name}, with search"] = _without(ask(f"/api/v1/evidence-answers/{first['answer_id']}/search", {}), LEFT_OUT["answer"])
        found[f"notes {name}"] = ask(f"{base}/reading-notes?" + "&".join(f"position={p}" for p in asked))
    runs = ask("/api/v1/stored-runs")
    found["stored runs"] = runs
    cells = [r["cell"] for r in runs["runs"]]
    if len(cells) != RUNS:
        raise SystemExit(f"STOP: {len(cells)} stored runs, not {RUNS}")
    for cell in cells:
        found[f"stored run {cell}"] = ask(f"/api/v1/stored-runs/{cell}")
    sums = {name: hashlib.sha256(_text(value).encode()).hexdigest() for name, value in found.items()}
    kept = {"sha256": sums, "answers": found, "reading": reading, "shown_otherwise": shown_otherwise}
    target.write_text(json.dumps(kept, ensure_ascii=False) + "\n", encoding="utf-8")
    shown = sum(r.get("state") == "shown" for r in runs["runs"])
    print(f"{len(sums)} answers written to {target}; {shown} of {len(cells)} stored runs are shown")


def _differences(a, b, at: str = "") -> list[str]:
    if isinstance(a, dict) and isinstance(b, dict):
        return [d for k in sorted({*a, *b}) for d in _differences(a.get(k), b.get(k), f"{at}/{k}")]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [d for n, (x, y) in enumerate(zip(a, b, strict=True)) for d in _differences(x, y, f"{at}/{n}")]
    return [] if _text(a) == _text(b) else [f"{at}: {_text(a)[:120]} | {_text(b)[:120]}"]


def compare(before: Path, after: Path) -> None:
    """Every answer of the two records, one by one."""
    one, two = (json.loads(p.read_text(encoding="utf-8")) for p in (before, after))
    bad = [n for n in sorted({*one["sha256"], *two["sha256"]}) if one["sha256"].get(n) != two["sha256"].get(n)]
    for name in bad:
        for line in _differences(one["answers"].get(name), two["answers"].get(name))[:3]:
            print(f"DIFFERENT {name} {line}")
    other = [c for c in sorted({*one["reading"], *two["reading"]}) if _text(one["reading"].get(c)) != _text(two["reading"].get(c))]
    print(
        f"the stored reading: {'the same at all ' + str(len(one['reading'])) if not other else 'another at ' + str(len(other))} positions; "
        f"sentences shown otherwise than stored: {one['shown_otherwise']} and {two['shown_otherwise']}"
    )
    if bad:
        raise SystemExit(f"DIFFERENT: {len(bad)} of {len(one['sha256'])} answers")
    print(f"SAME: {len(one['sha256'])} answers, byte for byte")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["record", address, target]:
            record(address, Path(target))
        case ["compare", before, after]:
            compare(Path(before), Path(after))
        case _:
            raise SystemExit(__doc__)
