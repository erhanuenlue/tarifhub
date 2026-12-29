"""What the two checks of 29 December 2026 withhold among the statements recorded during development.

    scripts/analyst python docs/evidence/2026-12-29-text-and-amounts/count.py            print the counts
    scripts/analyst python docs/evidence/2026-12-29-text-and-amounts/count.py --write    write counts.json beside this file

It reads every recorded answer about the editions of 1 January and 1 July 2026 under docs/evidence whose
positions are recorded with it, whole, as the model wrote it, and calls no model. Every statement counts as
released, so the counts are the most the checks can withhold. The answers the author judged for session 64 are
not among them, and neither is any file of the holdout.
"""

from __future__ import annotations

import collections
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools" / "commentary_rag"))

import amount_context  # noqa: E402
import statement_text  # noqa: E402

STORE = ROOT / "docs/evidence/2026-12-16-judge-v2/store/passages.json"
EDITIONS = ("2026-01-01/", "2026-07-01/")
CODE = re.compile(r"\d{4}\.\d{2}")
LEFT_OUT = ("holdout", "2027", "more-answers")


def passages() -> dict[str, dict]:
    """The complete passages the judges were given, without their envelope."""
    out = {}
    for pid, kept in json.loads(STORE.read_text(encoding="utf-8")).items():
        body = re.sub(r"<tabellenkopf>.*?</tabellenkopf>\n?", "", kept.split(">\n", 1)[1], flags=re.S)
        text = html.unescape(body.rsplit("\n</passage>", 1)[0])
        out[pid] = {"passage_id": pid, "edition": pid[:10], "text": text}
    return out


def positions_of(node: dict) -> list[str]:
    for key in ("positions", "selected", "asked"):
        value = node.get(key)
        if isinstance(value, list) and value:
            codes = [v.get("bag_code") if isinstance(v, dict) else v for v in value]
            if all(isinstance(c, str) and CODE.fullmatch(c) for c in codes):
                return codes
    return []


def answers() -> list[tuple[list[str], list[dict], str]]:
    """Each recorded answer once: its positions, its statements and the first file that holds it."""
    found: dict[str, list] = {}

    def walk(node, file: str, codes: list[str]) -> None:
        if isinstance(node, list):
            for one in node:
                walk(one, file, codes)
        if not isinstance(node, dict):
            return
        asked = CODE.findall(node["question"]) if isinstance(node.get("question"), str) else []
        codes = positions_of(node) or next(
            (positions_of(node[k]) for k in ("request", "question") if isinstance(node.get(k), dict)), []
        ) or codes or sorted(set(asked))
        claims = node.get("claims")
        if isinstance(claims, list) and claims and all(
            isinstance(c, dict) and isinstance(c.get("text"), str) and isinstance(c.get("citations"), list) for c in claims
        ):
            kept = [{"text": c["text"], "citations": c["citations"]} for c in claims]
            one = found.setdefault(json.dumps(kept, ensure_ascii=False), [[], kept, file])
            one[0] = one[0] or codes
        for value in node.values():
            walk(value, file, codes)

    for path in sorted((ROOT / "docs/evidence").rglob("*.json*")):
        file = path.relative_to(ROOT).as_posix()
        if any(word in file.lower() for word in LEFT_OUT) or path.parent == HERE:
            continue
        text = path.read_text(encoding="utf-8")
        if '"claims"' not in text:
            continue
        try:
            walk(json.loads(text), file, [])
        except json.JSONDecodeError:
            for line in text.splitlines():
                if line.strip():
                    walk(json.loads(line), file, [])
    cited = [(codes, claims, file, [c for one in claims for c in one["citations"]]) for codes, claims, file in found.values()]
    return [(a, b, f) for a, b, f, c in cited if a and c and all(str(x).startswith(EDITIONS) for x in c)]


def main() -> None:
    records, counts, held = passages(), collections.Counter(), []
    for codes, claims, file in answers():
        edition = next(c[:10] for one in claims for c in one["citations"])
        rows = [
            {"where": "claims", "index": n, "released": True, "confirmed_by": "judges"} for n in range(len(claims))
        ]
        asked = [{"bag_code": code, "designation": ""} for code in codes]
        known = {pid: r for pid, r in records.items() if r["edition"] == edition}
        counts["answers"] += 1
        counts["statements"] += len(claims)
        for check in (statement_text.withheld, amount_context.withheld):
            for n, why in check(claims, rows, asked, known).items():
                counts[why.cause] += 1
                held.append({"cause": why.cause, "positions": codes, "text": claims[n]["text"], "file": file})
    out = {"counts": dict(sorted(counts.items())), "withheld": sorted(held, key=lambda h: (h["cause"], h["text"], h["file"]))}
    if "--write" in sys.argv:
        (HERE / "counts.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out["counts"], indent=1))


if __name__ == "__main__":
    main()
