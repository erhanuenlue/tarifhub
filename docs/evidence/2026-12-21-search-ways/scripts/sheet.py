"""Plan, build and count the one human rating sheet. Only the standard library.

Run sheet.py plan before building. The key links the old votes, each occurrence in the
new answers, and each sampled passage to its question and routes. Counting regenerates
the blank sheet and key in memory first. No command writes the filled copy.
"""

from __future__ import annotations

import argparse
import json
import random
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
OLD = HERE.parent / "2026-12-20-agent-live"
# The approvals the measured answers were built with, byte for byte. The file in effect under
# 2026-12-20-evidence-answer/ goes on with Erhan's decisions and is no input of this measurement.
APPROVALS = HERE / "approvals-2026-12-21.json"
QUESTIONS = ("pair-a", "pair-b", "4700.00", "1368.00", "1012.00", "1745.00")
ROUTES = ("local", "claude")
LABELS = {
    "A": ("belegt", "passt zur Frage", "Hinweis unvollständig"),
    "B": ("vollständig", "brauchbar"),
    "C": ("fehlt in der Antwort", "nicht nötig", "unklar"),
}
KINDS = {
    "value": "Taxpunkte",
    "text": "Wortlaut",
    "commentary": "Kommentar",
    "notice": "Hinweis",
    "check": "Stand der Prüfung",
}
ORIGINS = ("agent_only", "simple")
# On 21 December, after candidate counts and before any rating of this sheet,
# Erhan increased the registered 60 to cover all 61 agent-only rows plus 20 of 44.
LIMIT = 81


def read(path: Path):
    return json.loads(path.read_bytes())


def cards(answer: dict, state: dict):
    """Join the displayed cards to their sources in EvidenceAnswerView order."""
    positions = answer["question"]["positions"]
    items = [(positions, card) for card in answer["notices"]]
    for block in [*answer["positions"], answer["pair"]]:
        if block:
            target = block["positions"] if "positions" in block else [block["position"]]
            items.extend((target, card) for card in block["elements"])
            if block.get("check"):
                items.append((target, {"kind": "check"}))
    for (target, card), shown in zip(items, state["units"], strict=True):
        if card["kind"] != shown["kind"]:
            raise ValueError("Card order differs between page and response")
        # A single-position question can retrieve the same sentence at a different rank.
        # Retrieval status and approval IDs are not part of Erhan's judgement.
        text = shown["text"].split("\nVon der Suche gefunden: ")[0]
        sources = [card.get("sources", []), *[b["sources"] for b in card.get("bridges", [])]]
        identity = (tuple(sorted(target)), card["kind"], text, json.dumps(sources, sort_keys=True))
        yield identity, card


def previous() -> dict:
    """Only #227 product blocks. The model order in revision 3 is the order Erhan saw."""
    lines = (OLD / "sheet-erhan.md").read_text(encoding="utf-8").splitlines()
    index = {line.split(" ")[0]: n for n, line in enumerate(lines) if re.match(r"^A\d+\.\d+ ", line)}
    votes = {}
    for block in read(OLD / "sheet-key.json")["blocks"]:
        if block["path"] != "produkt":
            continue
        old = read(OLD / "answers" / f"{block['cell']}.json")
        answer = next(v["body"]["answer"] for k, v in old["served"].items() if k.endswith("/order"))
        for n, (identity, _) in enumerate(cards(answer, old["state"]), 1):
            row = f"{block['block']}.{n:02d}"
            line = index[row]
            shown = old["state"]["units"][n - 1]["text"].replace("\n", " / ")
            if lines[line] != f"{row} ({identity[1]}): {shown}":
                raise ValueError(f"Wrong source row in #227: {row}")
            ticks = parse_ticks(lines[line + 2], "Urteil:", "A")
            vote = votes.setdefault(identity, {"rows": [], "ticks": ticks})
            if vote["ticks"] != ticks:
                raise ValueError(f"Conflicting votes in #227: {row}")
            vote["rows"].append(row)
    return votes


def bridges() -> dict:
    """Passages containing the bridge text or heading shown with an approved sentence."""
    return {
        f"{r['sheet']}:{r['row_id']}": {
            segment["passage_id"]
            for b in r["bridges"]
            for field in ("segments", "heading")
            for segment in b.get(field, [])
        }
        for r in read(APPROVALS)["rows"]
        if r["status"] == "approved"
    }


def candidates(runs: list, sentence: set, bridge: set) -> tuple[list, dict]:
    """One row per question and passage, pooled across repetitions and routes."""
    initial = {tuple(r["passage_id"] for r in run["answer"]["search"]["runs"][0]["ranks"]) for run in runs}
    if len(initial) != 1:
        raise ValueError("Different initial rankings for the same question")
    simple = {pid: rank for rank, pid in enumerate(initial.pop(), 1)}
    hits = {}
    for run in runs:
        if run["way"] == "agent":
            for n, search in enumerate(run["agent"]["searches"][1:], 1):
                if search["status"] == "ranked":
                    for rank in search["ranks"]:
                        location = {"route": run["route"], "tag": run["tag"], "search": n, "rank": rank["rank"]}
                        hits.setdefault(rank["passage_id"], []).append(location)
    found = simple.keys() | hits.keys()
    rows = []
    for pid in sorted(found - sentence - bridge):
        origin = "simple" if pid in simple else "agent_only"
        routes = list(ROUTES) if pid in simple else sorted({hit["route"] for hit in hits[pid]})
        rows.append(
            {
                "question": runs[0]["selection"],
                "passage_id": pid,
                "origin": origin,
                "routes": routes,
                "simple_rank": simple.get(pid),
                "additional_hits": hits.get(pid, []),
            }
        )
    excluded = {
        "found": len(found),
        "in_sentence": len(found & sentence),
        "only_in_bridge": len((found & bridge) - sentence),
        "remaining": len(rows),
    }
    return rows, excluded


def plan(records: list, passages: dict, seed: int) -> dict:
    """H1 is a precondition. Repeated units have one verdict, repeated passages one per question."""
    prior, links = previous(), bridges()
    key = {"seed": seed, "units": {}, "answers": {}, "excluded": {}, "C": []}
    texts, known, pool = {}, {}, []
    for n, q in enumerate(QUESTIONS, 1):
        runs = [r for r in records if r["selection"] == q]
        first = next(r for r in runs if r["way"] == "einfach")
        ids, sentence, bridge = [], set(), set()
        for identity, card in cards(first["answer"], first["state"]):
            if card["kind"] == "commentary":
                sentence.update(s["passage_id"] for s in card["segments"])
                bridge.update(links[card["approval"]])
            if identity not in known:
                target, kind, text, _ = identity
                vote = prior.get(identity)
                prefix = "U" if vote else "A"
                row = f"{prefix}{1 + sum(s.startswith(prefix) for s in known.values()):02d}"
                known[identity] = row
                key["units"][row] = {"target": target, "kind": kind, "previous": vote}
                texts[row] = text.replace("\n", " / ")
            ids.append(known[identity])
        key["answers"][q] = {"row": f"B{n:02d}", "units": ids}
        eligible, key["excluded"][q] = candidates(runs, sentence, bridge)
        pool.extend(eligible)

    rng = random.Random(seed)
    chosen = [r for r in pool if r["origin"] == "agent_only"]
    simple = [r for r in pool if r["origin"] == "simple"]
    rng.shuffle(simple)
    chosen.extend(simple[: max(0, LIMIT - len(chosen))])
    rng.shuffle(chosen)
    chosen.sort(key=lambda r: QUESTIONS.index(r["question"]))  # stable within question
    key["C"] = [dict(row=f"C{i:02d}", **r) for i, r in enumerate(chosen, 1)]
    key["sample"] = {
        origin: {
            "selected": sum(r["origin"] == origin for r in chosen),
            "eligible": sum(r["origin"] == origin for r in pool),
        }
        for origin in ORIGINS
    }
    return {"key": key, "texts": texts, "passages": passages}


def summarize(data: dict) -> dict:
    key = data["key"]
    a = sum(u["previous"] is None for u in key["units"].values())
    b, c = len(key["answers"]), len(key["C"])
    return {
        "A": a,
        "carried": len(key["units"]) - a,
        "B": b,
        "C": c,
        "sample": key["sample"],
        "boxes": 3 * a + 2 * b + 3 * c,
        "optional_A_B": 3 * a + 2 * b,
        "required_C": c,
    }


def boxes(part: str) -> str:
    return " · ".join(f"[ ] {label}" for label in LABELS[part])


def parse_ticks(line: str, prefix: str, part: str) -> list:
    if re.sub(r"\[[xX]\]", "[ ]", line) != f"{prefix} {boxes(part)}":
        raise ValueError(f"Unexpected edit at {prefix}")
    return [label for label, mark in zip(LABELS[part], re.findall(r"\[([ xX])\]", line), strict=True) if mark != " "]


def question(q: str) -> str:
    pairs = {"pair-a": "4700.00 und 1368.00", "pair-b": "1012.00 und 1745.00"}
    target = f"den Positionen {pairs[q]}" if q in pairs else f"der Position {q}"
    return f"Was hat sich zum 1. Juli 2026 bei {target} geändert?"


def render(data: dict) -> str:
    key = data["key"]
    if len(key["C"]) > LIMIT:
        raise ValueError("More agent-only rows than fit on the sheet")
    out = [
        "# Bewertungsbogen zu den Suchwegen",
        "",
        (
            "Verglichen werden die Fassungen vom 1. Januar und 1. Juli 2026. "
            "Bitte die Datei als `sheet-erhan.md` kopieren und ausschliesslich die Kästchen mit einem x markieren."
        ),
        "",
        "## A · Neue Einheiten",
        "",
        (
            "Je Einheit alles ankreuzen, was zutrifft. «Belegt» gilt für Einheiten mit Quelle. "
            "«Hinweis unvollständig» gilt für Hinweise und den Stand der Prüfung. "
            "Bei Wiederholungen zählt dasselbe Urteil. Teil B zeigt den Zusammenhang."
        ),
        "",
    ]
    for row, u in key["units"].items():
        if u["previous"] is None:
            out.extend(
                [
                    f"**{row} · {' und '.join(u['target'])} · {KINDS[u['kind']]}**",
                    "",
                    data["texts"][row],
                    "",
                    f"{row} {boxes('A')}",
                    "",
                ]
            )
    out.extend(
        [
            "### Übernommene Urteile vom 20. Dezember 2026",
            "",
            "Diese Einheiten wurden schon beurteilt. Die Kennungen links stehen auch in Teil B.",
            "",
            "| Einheit | Position | Art | Zeilen in #227 | Urteil aus #227 |",
            "|---|---|---|---|---|",
        ]
    )
    for row, u in key["units"].items():
        if old := u["previous"]:
            out.append(
                f"| {row} | {' und '.join(u['target'])} | {KINDS[u['kind']]} "
                f"| {', '.join(old['rows'])} | {' · '.join(old['ticks']) or 'kein Kreuz'} |"
            )
    out.extend(
        [
            "",
            "## B · Antworten als Ganzes",
            "",
            (
                "Je Frage ankreuzen, was für die ganze Antwort zutrifft. "
                "Die Einheiten stehen in der Reihenfolge der Konsole, ohne Angaben zum Sucherfolg."
            ),
            "",
        ]
    )
    for q, answer in key["answers"].items():
        out.extend([f"### {answer['row']} · {question(q)}", ""])
        for row in answer["units"]:
            target = " und ".join(key["units"][row]["target"])
            out.extend([f"**{row} · {target}** {data['texts'][row]}", ""])
        out.extend([f"{answer['row']} {boxes('B')}", ""])
    out.extend(
        [
            "## C · Weitere Passagen des BAG (Herkunft verdeckt)",
            "",
            "Je Passage genau ein Kreuz setzen. Fehlt in der Antwort auf diese Frage etwas aus der Passage?",
            "",
        ]
    )
    last = None
    for c in key["C"]:
        if c["question"] != last:
            last = c["question"]
            out.extend([f"### {question(last)}", ""])
        p = data["passages"][c["passage_id"]]
        url = f"{p['bag_url'].split('#')[0]}#page={p['page']}"
        out.extend(
            [
                f"**{c['row']}** · [Kommentar des BAG, S. {p['page']}](<{url}>)",
                "",
                p["text"],
                "",
                f"{c['row']} {boxes('C')}",
                "",
            ]
        )
    return "\n".join(out)


def checked_votes(data: dict, filled: str) -> dict:
    """Only replace spaces inside rating boxes. In C a missing or double choice is invalid."""
    expected = render(data).split("\n")
    votes = {row: u["previous"]["ticks"] for row, u in data["key"]["units"].items() if u["previous"]}
    for n, (old, new) in enumerate(zip(expected, filled.split("\n"), strict=True), 1):
        if re.match(r"^[ABC]\d+ \[ \]", old):
            row = old.split()[0]
            votes[row] = parse_ticks(new, row, row[0])
            if row.startswith("C") and len(votes[row]) != 1:
                raise ValueError(f"{row}: exactly one choice required")
        elif new != old:
            raise ValueError(f"Edited text on line {n}")
    return votes


def count(data: dict, votes: dict) -> dict:
    key = data["key"]

    def shown(rows):
        sources = [r for r in rows if key["units"][r]["kind"] not in ("check", "notice")]
        notices = [r for r in rows if key["units"][r]["kind"] in ("check", "notice")]
        return {
            "rows": len(rows),
            "sources": len(sources),
            "notices_and_checks": len(notices),
            "not_supported": sum("belegt" not in votes[r] for r in sources),
            "without_belegt_all": sum("belegt" not in votes[r] for r in rows),
            "relevant": sum("passt zur Frage" in votes[r] for r in rows),
            "incomplete": sum("Hinweis unvollständig" in votes[r] for r in notices),
            "supported_on_notice": sum("belegt" in votes[r] for r in notices),
            "incomplete_on_source": sum("Hinweis unvollständig" in votes[r] for r in sources),
        }

    def passages(question=None, route=None):
        rows = [
            c
            for c in key["C"]
            if (question is None or c["question"] == question) and (route is None or route in c["routes"])
        ]
        result = {}
        for origin in ORIGINS:
            subset = [c["row"] for c in rows if c["origin"] == origin]
            result[origin] = dict(
                rows=len(subset), **{label: sum(label in votes[r] for r in subset) for label in LABELS["C"]}
            )
        return result

    def totals(question=None):
        answers = [a for q, a in key["answers"].items() if question is None or q == question]
        return {
            "A": shown([r for a in answers for r in a["units"]]),
            "B": dict(
                rows=len(answers), **{label: sum(label in votes[a["row"]] for a in answers) for label in LABELS["B"]}
            ),
            "C": passages(question),
            "C_by_route": {r: passages(question, r) for r in ROUTES},
        }

    return {
        "sheet": summarize(data),
        "exclusions": key["excluded"],
        "missing": [
            {k: c[k] for k in ("row", "question", "passage_id", "origin", "routes", "simple_rank")}
            for c in key["C"] if "fehlt in der Antwort" in votes[c["row"]]
        ],
        "unique": shown(list(key["units"])),
        "total": totals(),
        "questions": {q: totals(q) for q in key["answers"]},
    }


def count_versions(data: dict, first: str, final: str) -> dict:
    """Validate each copy against the regenerated sheet before comparing or counting votes."""
    v1, v2 = checked_votes(data, first), checked_votes(data, final)
    return {
        "result": "version_2",
        "changed": {
            row: {"version_1": v1[row], "version_2": v2[row]}
            for row in v1 if v1[row] != v2[row]
        },
        "version_2": count(data, v2),
        "version_1": count(data, v1),
    }


def load_plan() -> dict:
    from metrics import aggregate

    records = [r for p in sorted((HERE / "answers").glob("*.json")) if not (r := read(p)).get("failure")]
    if not aggregate(records)["H1"]["pass"]:
        raise ValueError("Different answers: no joint rating")
    return plan(records, read(HERE / "passages.json"), read(HERE / "manifest.json")["seed"])


def key_bytes(data: dict) -> bytes:
    return (json.dumps(data["key"], ensure_ascii=False, indent=2) + "\n").encode()


def count_current() -> dict:
    data = load_plan()
    blank = (HERE / "sheet.md").read_bytes()
    key = (HERE / "sheet-key.json").read_bytes()
    if blank != render(data).encode() or key != key_bytes(data):
        raise ValueError("Blank sheet or key differs from the one rebuilt from saved answers")
    return count_versions(
        data,
        (HERE / "sheet-erhan-v1.md").read_bytes().decode(),
        (HERE / "sheet-erhan.md").read_bytes().decode(),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "build", "count"])
    parser.add_argument("--confirmed-over-40", action="store_true", help="Only after Erhan confirms")
    args = parser.parse_args()
    if args.action == "count":
        result = count_current()
    else:
        data = load_plan()
        result = summarize(data)
        if args.action == "build":
            if result["sample"]["agent_only"]["eligible"] > 40 and not args.confirmed_over_40:
                parser.error("More than 40 agent-only passages. Ask Erhan before building.")
            (HERE / "sheet.md").write_bytes(render(data).encode())
            (HERE / "sheet-key.json").write_bytes(key_bytes(data))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
