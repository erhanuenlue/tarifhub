"""Headings and places for the search experiment, by code from texts.json and the plain passages. Standard library only.

    python3 build_inputs.py <repo>          compare with headings.json and places.json, exit 1 on a difference
    python3 build_inputs.py <repo> write    write both

The passages are the product's own cut (corpus._parse, budget 256). The titles come from texts.json, whose section borders were
corrected by hand where a printed heading breaks: the product's heading reader finds none in two of the nine commentaries.
"""
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MONTHS = dict(zip("01 03 07 08 11".split(), "Januar März Juli August November".split()))
REJECTED = {"2024-07-01", "2025-07-01", "2026-07-01"}  # there chapter 3 is «Abgelehnte Anträge», elsewhere «Redaktionelle Anpassungen»


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def chapter(edition, section):
    first = section[0]
    if first == "1":
        return "Einleitung"
    if first == "2":
        return "Inhaltliche Änderungen"
    return "Abgelehnte Anträge" if first == "3" and edition in REJECTED else "Redaktionelle Anpassungen"


def build(places_of):
    passages, sections = load("passages.json"), load("texts.json")
    places, holds, title = {}, collections.defaultdict(list), {}
    for s in sections:
        title[s["edition"], s["section"]] = s["title"]
        own = [p for p in passages if p["edition"] == s["edition"]]
        number = s["section"] if any(p["section"] == s["section"] for p in own) else s["section"][0]
        for x in s["sentences"]:
            found = places_of(own, number, x["text"]) or places_of(own, number, x["text"], markers=False)
            if not found:
                raise SystemExit(f"refused: {s['edition']}/{s['section']}/{x['sid']} stands in no passage")
            places[f"{s['edition']}/{s['section']}/{x['sid']}"] = [list(p) for p in found]
            for pid in {q for p in found for q in p}:
                if s["section"] not in holds[pid]:
                    holds[pid].append(s["section"])
    headings = {}
    for p in passages:
        e, n = p["edition"], p["section"]
        named = holds[p["id"]] or ([n] if (e, n) in title else [])
        parts = [f"Analysenliste gültig ab 1. {MONTHS[e[5:7]]} {e[:4]}", chapter(e, n)]
        if named:
            parts.append(" / ".join(f"{s} {title[e, s]}" for s in named))
        headings[p["id"]] = " > ".join(parts) + ":"
    return headings, places


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]) / "docs/evidence/2026-12-25-search-questions/scripts"))
    from count import places as places_of

    for name, value in zip(("headings.json", "places.json"), build(places_of)):
        if sys.argv[2:] == ["write"]:
            (HERE / name).write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        elif load(name) != value:
            raise SystemExit(f"{name} differs")
        print(name, len(value), "OK")
