"""Counts the committed sheets behind entries 9 to 17 and 21 and compares them with the page.

    python3 docs/evidence/human-ratings/recount.py

Every count is written as the phrase the page uses and looked up where the page states it: in the
opening section, in the entry's row of the overview table and in the entry's own section. Exit 1
when a phrase is missing, so a changed mark and a changed number on the page both fail. Entry 15 is
counted by its own count_sheet.py, entry 21 by the counting function of its own recount.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent
JUDGE = EVIDENCE / "2026-12-16-judge-v2"
LIVE = EVIDENCE / "2026-12-20-agent-live"
WAYS = EVIDENCE / "2026-12-21-search-ways"

OPENING, ROW, SECTION = "opening", "row", "section"
BOTH = (ROW, SECTION)
ALL = (OPENING, ROW, SECTION)


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def cells(sheet: str, first: str) -> list[list[str]]:
    """The cells of every table row whose first cell matches ``first``."""
    split = ([c.strip() for c in line.split("|")[1:-1]] for line in sheet.splitlines() if line.startswith("|"))
    return [row for row in split if re.fullmatch(first, row[0])]


def blocks(sheet: str, heading: str) -> dict[str, str]:
    """Block ID to block text, for headings such as ``## Z01``."""
    parts = re.split(rf"^#+ `?({heading})\b", sheet, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def one(pattern: str, block: str) -> str:
    """The single match of ``pattern``: a second or a missing mark is an error."""
    (found,) = re.findall(pattern, block, flags=re.MULTILINE)
    return found.strip()


def three(c: Counter, last: str = "unbelegt") -> str:
    if set(c) - {"belegt", "teilweise", last}:
        raise ValueError(f"unknown verdict in {dict(c)}")
    return f"{c['belegt']} belegt, {c['teilweise']} teilweise, {c[last]} {last}"


def per_route(sheet: dict[int, str], name: str) -> list[str]:
    routes = json.loads(text(JUDGE / "erhan/zuordnung-je-route.json"))[name]["je_route"]
    lines = []
    for route, label in (("claude", "Claude"), ("local", "Lokal")):
        rows = {n for numbers in routes[route].values() for n in numbers}
        c = Counter(sheet[n] for n in rows)
        lines.append(f"| {label} | {len(rows)} | {c['belegt']} | {c['teilweise']} | {c['unbelegt']} |")
    return lines


def judged(path: Path) -> dict[int, str]:
    return {int(row[0]): row[3] for row in cells(text(path), r"\d+")}


def entry_9():
    folder = EVIDENCE / "2026-12-14-local-answer-input"
    sheet = blocks(text(folder / "sample-sheet-reviewed.md"), "[0-9a-f]{6}")
    mine = {k: one(r"^Verdict: \*\*(.+)\*\*$", b) for k, b in sheet.items()}
    table = cells(text(folder / "sample-comparison.md"), "`[0-9a-f]{6}`")
    key = {row[0].strip("`"): row for row in table if len(row) == 8}
    if {i: row[5] for i, row in key.items()} != mine:
        raise ValueError("entry 9: sheet and comparison differ")
    c, n = Counter(mine.values()), len(mine)
    same = sum(mine[i] == row[6] for i, row in key.items())
    as_true = sum((mine[i] == "TRUE") == (row[6] == "TRUE") for i, row in key.items())
    lenient = sum(mine[i] != "TRUE" and row[6] == "TRUE" for i, row in key.items())
    yield BOTH, f"{c['TRUE']} richtig, {c['FALSE']} falsch, {c['FALSE IN A DETAIL']} in einem Detail falsch"
    yield SECTION, f"{same} von {n} Urteilen"
    yield SECTION, f"{as_true} von {n}"
    yield ALL, f"in {lenient} von {n} Fällen zu milde"


def entry_10():
    folder = EVIDENCE / "2026-12-15-verify-display"
    marks = Counter(row[-1] for row in cells(text(folder / "s4-pruefblatt-bewertet.md"), r"Aussage \d+"))
    passage = Counter(row[2] for row in cells(text(folder / "s4-pruefblatt-BAG-Abgleich.md"), r"\d+"))
    yield BOTH, three(marks)
    yield OPENING, f"{marks['teilweise']} von {marks.total()} Aussagen nur teilweise belegt"
    yield SECTION, f"bei {passage['belegt']} von {passage.total()} Aussagen"


def entry_11():
    names = {"supported": "belegt", "partly": "teilweise", "false": "unbelegt"}
    labels = json.loads(text(JUDGE / "bundle/devset/labels.json")).values()
    pairs = json.loads(text(JUDGE / "bundle/devset/contrast_pairs.json"))["pairs"]
    of = {s: Counter(names[v["label"]] for v in labels if v["label_source"] == s) for s in {v["label_source"] for v in labels}}
    blind, shown = of["erhan_blind_16dec"], of["erhan_open_16dec"]
    fixed = sum(p["erhan_verdict_corrected"] == "supported" for p in pairs)
    yield BOTH, f"{blind.total()} blind: {three(blind)}"
    yield BOTH, f"{shown.total()} offen: {three(shown)}"
    yield SECTION, f"{fixed} von {len(pairs)} Neufassungen"
    yield SECTION, (
        f"Von {len(labels)} Labels stammen {blind.total() + shown.total()} aus diesem Eintrag und "
        f"{of['erhan_s4'].total()} aus Eintrag 10"
    )


def entry_12():
    sheet = judged(JUDGE / "erhan/facts-guard-mixed-erhan-final.md")
    yield BOTH, three(Counter(sheet.values()))
    for line in per_route(sheet, "s2"):
        yield SECTION, line


def entry_13():
    sheet = judged(JUDGE / "erhan/blind-sheet-new-questions-erhan-v1.md")
    yield BOTH, three(Counter(sheet.values()))
    for line in per_route(sheet, "s3"):
        yield SECTION, line
    originals = JUDGE / "erhan/erhan-originale"
    for version in ("v2", "v3"):
        c = Counter(judged(originals / f"blind-sheet-new-questions-bewertet-{version}.md").values())
        yield SECTION, f"{version.upper()}: {three(c)}"
    texts = [row for row in cells(text(originals / "blind-sheet-new-questions-referenz-v4.md"), r"\d+") if len(row) == 3]
    yield SECTION, f"V4: {len(texts)} Referenztexte"


def entry_14():
    sheet = blocks(text(EVIDENCE / "2026-12-18-pair-b/label-sheet-erhan.md"), r"Z\d+")
    marks = {k: one(r"\[x\] ([^·\n]+)", b) for k, b in sheet.items()}
    c = Counter(marks.values())
    remarks = Counter(marks[k] for k, b in sheet.items() if re.search(r"\*\*Bemerkung\*\*\s+\S", b))
    yield BOTH, three(c, "nicht belegt")
    yield ALL, f"{c['teilweise'] + c['nicht belegt']} von {c.total()}"
    yield SECTION, (
        f"{remarks.total()} Zeilen tragen eine Bemerkung ({remarks['teilweise']} teilweise, "
        f"{remarks['nicht belegt']} nicht belegt, {remarks['belegt']} belegt)"
    )


def entry_15():
    run = subprocess.run([sys.executable, str(LIVE / "scripts/count_sheet.py")], capture_output=True, text=True, check=True)
    rows, units = cells(run.stdout, "alle")
    yield ALL, f"{rows[3]} Zeilen mit Quelle"
    yield BOTH, f"{units[3]} verschiedenen Einheiten"
    yield SECTION, f"{rows[4]} Zeilen ({units[4]} Einheiten)"
    yield SECTION, f"{rows[5]} Zeilen ({units[5]} Einheiten)"
    yield ALL, f"{rows[6]} Antworten"


def entry_16():
    sheet = blocks(text(HERE / "causal-support-sheet-erhan.md"), r"b\d+")
    groups = json.loads(text(HERE / "causal-support-key.json"))["groups"]
    if sorted(i for ids in groups.values() for i in ids) != sorted(sheet):
        raise ValueError("entry 16: the key does not name every statement once")
    marks = {k: one(r"^Urteil: *(.+)$", b) for k, b in sheet.items()}
    yield BOTH, three(Counter(marks.values()), "nicht belegt")
    labels = {"wrong_attribution": "Falsche Zuordnung", "wrong_reason": "Falscher Grund", "control": "Kontrolle"}
    for group, label in labels.items():
        c = Counter(marks[i] for i in groups[group])
        yield SECTION, f"| {label} | {c.total()} | {c['belegt']} | {c['teilweise']} | {c['nicht belegt']} |"
    remarks = sum(bool(re.search(r"^Bemerkung: *\S", b, flags=re.MULTILINE)) for b in sheet.values())
    yield SECTION, f"{remarks} von {len(sheet)} Zeilen tragen eine Bemerkung"


def entry_17():
    folder = EVIDENCE / "2026-12-20-evidence-answer"
    sheet = blocks(text(folder / "approval-sheet.md"), r"Z\d+")
    rows = {r["row_id"]: r for r in json.loads(text(folder / "approvals.json"))["rows"]}
    roles = {k: one(r"^- \[x\] Z\d+\.rolle\.([a-z]+(?:-zeigen)?)", b) for k, b in sheet.items() if "GESPERRT" not in b}
    whole = {k for k, b in sheet.items() if re.search(r"^- \[x\] Z\d+\.satz:", b, flags=re.MULTILINE)}
    approved = {k: role for k, role in roles.items() if role != "nicht-zeigen"}
    status = {k: "approved" if k in approved else "nicht zeigen" if k in roles else "blocked" for k in sheet}
    if whole != set(approved) or status != {k: r["status"] for k, r in rows.items()}:
        raise ValueError("entry 17: approval sheet and approvals.json differ")
    c = Counter(approved.values())
    blocked = len(sheet) - len(roles)
    sentences = len({rows[k]["text_sha256"] for k in roles})
    yield BOTH, f"{len(approved)} freigegeben, {len(roles) - len(approved)} «nicht zeigen», {blocked} gesperrt"
    yield SECTION, (
        f"Vorgeschichte {c['vorgeschichte']}, Grund {c['grund']}, Inkrafttreten {c['inkrafttreten']}, "
        f"Zusammenhang {c['zusammenhang']}"
    )
    yield SECTION, f"{len(roles)} Entscheide zu {sentences} verschiedenen Sätzen"


def entry_21():
    sys.path.insert(0, str(WAYS / "scripts"))
    import sheet

    ratings = sheet.count_current()
    final, first = ratings["version_2"], ratings["version_1"]
    units, whole = final["unique"], final["total"]["B"]
    if (first["unique"], first["total"]["B"]) != (units, whole):
        raise ValueError("entry 21: the versions differ outside part C")

    def passages(origin, verdict, route=None):
        found = []
        for version in (final, first):
            total = version["total"]["C_by_route"][route] if route else version["total"]["C"]
            found.append((total[origin][verdict], total[origin]["rows"]))
        return found

    missing = [sum(passages(o, "fehlt in der Antwort")[v][0] for o in ("agent_only", "simple")) for v in (0, 1)]
    surplus = [sum(passages(o, "nicht nötig")[v][0] for o in ("agent_only", "simple")) for v in (0, 1)]
    yield BOTH, f"{units['sources'] - units['not_supported']} von {units['sources']} Einheiten mit Quelle belegt"
    yield SECTION, f"{units['relevant']} von {units['sources']}"
    yield SECTION, f"{final['sheet']['A']} Einheiten legte der Bogen neu vor, {final['sheet']['carried']} von {units['rows']}"
    yield ALL, f"{whole['brauchbar']} von {whole['rows']} Antworten brauchbar, {whole['vollständig']} von {whole['rows']} vollständig"
    yield BOTH, f"{missing[0]} von {final['sheet']['C']} Passagen fehlen in der Antwort (Version 1: {missing[1]})"
    yield SECTION, f"{surplus[0]} sind nicht nötig (Version 1: {surplus[1]})"
    for label, origin, route in (
        ("Nur vom Agenten gefunden, lokal", "agent_only", "local"),
        ("Nur vom Agenten gefunden, Claude", "agent_only", "claude"),
        ("Einfache Suche, Stichprobe", "simple", None),
    ):
        (now, rows), (before, _) = passages(origin, "fehlt in der Antwort", route)
        yield SECTION, f"| {label} | {rows} | {now} | {before} |"


ENTRIES = {n: globals()[f"entry_{n}"] for n in (*range(9, 18), 21)}


def main() -> int:
    page = text(EVIDENCE / "human-ratings.md")
    parts = page.split("\n## ")
    (overview,) = [part for part in parts if part.startswith("Übersicht\n")]
    flat = {
        OPENING: parts[1],
        ROW: {int(row[0]): " | ".join(row) for row in cells(overview, r"\d+")},
        SECTION: {int(k): b.split("\n## ")[0] for k, b in blocks(page, r"\d+").items()},
    }
    missing = 0
    for number, count in ENTRIES.items():
        for places, phrase in count():
            for place in (places,) if isinstance(places, str) else places:
                where = flat[place] if place == OPENING else flat[place][number]
                if phrase not in " ".join(where.split()):
                    missing += 1
                    print(f"entry {number}, {place}: the sheets give «{phrase}», the page does not say so")
        print(f"entry {number}: counted")
    print(f"{missing} difference(s) between the sheets and {EVIDENCE.name}/human-ratings.md")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
