"""Holds README.md to the ten files of this folder, and two dated sentences of the page on reversed meanings to that page's log.
Standard library only, no BAG file, no model, no network.

    python3 docs/evidence/2026-12-26-forty-sentences/recount.py          # exit 1 when a file or a page differs
    python3 docs/evidence/2026-12-26-forty-sentences/recount.py write    # writes the tables and SHA256SUMS

The ten files stand as they were handed over. auswerten.py runs again and has to give ergebnis.json. nachgeprueft.py needs the BAG's
commentary, so here only its result is held to the export and grouped. ziehen.py needs the state 81d08a4b (see README.md).
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent
REVERSED = EVIDENCE / "2026-12-26-reversed-meaning"
LEVELS = ("belegt", "teilweise", "nicht belegt")
# what he read on other sheets between the first and the second verdict: the questions of four sheets and the sentences of a fifth
SHEETS = (
    "2026-12-24-all-changed-positions/freigabe-fragen.json", "2026-12-24-all-changed-positions/nachtrag-fragen.json", "2026-12-24-section-reader/reading.json",
    "2026-12-25-short-answers/kurzfassung-fragen.json", "2026-12-25-second-round-fixes/fragen-48b.json",
)


class Wrong(Exception):
    """A file does not say what another one says."""


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def same(what: str, left, right) -> None:
    if left != right:
        raise Wrong(f"{what}: {left} is not {right}")


def near(a: str, b: str) -> bool:
    """The measure of ziehen.py for two nearly equal sentences, 0.8 or more."""
    m = difflib.SequenceMatcher(None, a.lower(), b.lower(), autojunk=False)
    return m.real_quick_ratio() >= 0.8 and m.quick_ratio() >= 0.8 and m.ratio() >= 0.8


def strings(value):
    """Every text inside a JSON value."""
    if isinstance(value, str):
        yield value
    else:
        for part in value.values() if isinstance(value, dict) else value if isinstance(value, list) else ():
            yield from strings(part)


def result() -> dict:
    """What auswerten.py counts now. It has to be the committed ergebnis.json."""
    names = [str(HERE / f"{n}.json") for n in ("export", "saetze", "schluessel")]
    run = subprocess.run([sys.executable, str(HERE / "auswerten.py"), *names], capture_output=True, text=True, check=False)
    if run.returncode:
        raise Wrong(run.stderr.strip() or run.stdout.strip())
    same("ergebnis.json and auswerten.py", load(HERE / "ergebnis.json"), json.loads(run.stdout))
    return json.loads(run.stdout)


def by_page(first: dict[str, str | None], second: dict[str, str]) -> dict[str, list[str]]:
    """The 32 repeated sentences by where the positions asked about stand, from nachgeprueft.json."""
    rows = {r["id"]: r for r in load(HERE / "nachgeprueft.json")["zeilen"]}
    same("nachgeprueft.json and the export", {i: (r["erstes"], r["zweites"]) for i, r in rows.items()}, {i: (first[i], second[i]) for i in second})
    groups: dict[str, list[str]] = {"complete": [], "more": [], "neither": []}
    for i in (i for i in rows if first[i]):
        extract, page = rows[i]["im_auszug"], rows[i]["auf_der_seite"]
        groups["neither" if page == "keine" else "complete" if extract == page else "more"].append(i)
    return groups


def withheld_with_two_back(second: dict[str, str]) -> dict:
    """The Claude controls of the page on reversed meanings without a stricter verdict elsewhere, with w06 and w17 put back in: how many the
    product withheld per pass. Counted from cases.json and raw/ of that page, and compared with its results.json."""
    rows = {r["id"]: r for r in load(REVERSED / "cases.json")["rows"] if r["group"] == "control" and r["route"] == "claude"}
    logs = {n: [json.loads(line) for line in (REVERSED / f"raw/{n}.jsonl").read_text(encoding="utf-8").splitlines()] for n in ("first", "second")}
    final = {n: {(e["pass"], e["row"]): e for e in log if e["final"]} for n, log in logs.items()}

    def shown(number: int, i: str) -> bool:
        early, late = final["first"][number, i]["judges"], final["second"][number, i]
        return rows[i]["code"]["released"] and all(early[j]["verdict"]["relation"] == "supports" for j in ("luna", "astra")) and late["released"]

    said = {i: [shown(p, i) for p in (1, 2, 3)] for i in rows}
    same("the log of reversed meanings and its results.json", {i: ["accepted" if x else "withheld" for x in v] for i, v in said.items()},
         {i: load(REVERSED / "results.json")["rows"][i]["product"] for i in rows})
    named = {i: [s for s in rows[i].get("stricter_elsewhere") or [] if s.startswith("s")] for i in rows}
    same("the rows that name this sheet", {i: s for i, s in named.items() if s}, {"w06": ["s06", "s36"], "w17": ["s14"]})
    same("his verdicts on these three", {second[s] for v in named.values() for s in v}, {"teilweise"})
    without = [i for i in rows if not rows[i].get("stricter_elsewhere")]
    count = lambda ids: [sum(not said[i][p] for i in ids) for p in range(3)]  # noqa: E731
    return {"before": (count(without), len(without)), "after": (count([*without, "w06", "w17"]), len(without) + 2), "main": (count(rows), len(rows)), "w17": said["w17"], "w06": said["w06"]}


def margins() -> dict[str, int]:
    """The largest gap between the sets of 14 December in errors, and between V1a to V2b in any cell of the table by statement of 17 December."""

    def rows(name: str, head: str) -> list[list[str]]:
        """The rows of the one table with this heading."""
        (table_,) = [part for part in (EVIDENCE / name).read_text(encoding="utf-8").split("\n\n") if part.startswith(head)]
        return [[c.strip(" *") for c in ln.split("|")[1:-1]] for ln in table_.splitlines()[2:]]

    errors = [int(r[1].split()[0]) for r in rows("2026-12-14-claim-verifier-calibration.md", "| Set | Errors | T confirmed | T unconfirmed |")]
    cells: dict[tuple, list[int]] = {}
    for sheet, route, variant, *found in rows("2026-12-17-judge-v2-evaluation.md", "| Set | Route | Variant | False releases | False withholdings |"):
        for column, cell in enumerate(found[:2]) if variant != "V0" else ():
            cells.setdefault((sheet, route, column), []).extend(int(n) for n in cell.split(" of ")[0].split(" / "))
    same("the cells of the four variants", (len(errors), len(cells)), (7, 8))
    return {"sets": max(errors) - min(errors), "variants": max(max(v) - min(v) for v in cells.values())}


def counted() -> dict:
    r, texts = result(), {s["id"]: s["satz"] for s in load(HERE / "saetze.json")}
    first = {i: v["erstes"] for i, v in load(HERE / "schluessel.json")["saetze"].items()}
    second = {i: a["urteil"] for i, a in load(HERE / "export.json")["answers"].items()}
    groups = by_page(first, second)
    turned = [i for i in groups["complete"] + groups["more"] + groups["neither"] if (first[i] == "belegt") != (second[i] == "belegt")]
    same("every other verdict", {(first[i], second[i]) for i in turned}, {("teilweise", "belegt")})
    sheets = {t for name in SHEETS for t in strings(load(EVIDENCE / name)) if len(t) > 40}
    causal = [row["text"] for row in load(EVIDENCE / "2026-12-25-causal-judges/cases.json")["rows"]]
    sheet = re.split(r"(?m)^## (Z\d+)$", (EVIDENCE / "2026-12-18-pair-b/label-sheet-erhan.md").read_text(encoding="utf-8"))
    remarks = {z: block.split("**Bemerkung**")[1].strip() for z, block in zip(sheet[1::2], sheet[2::2], strict=True) if "**Bemerkung**" in block}
    source = {i: v["quelle"] for i, v in load(HERE / "schluessel.json")["saetze"].items()}
    return {
        "result": r, "groups": groups, "turned": turned, "second": second, "first": first,
        "read_between": sorted(i for i, t in texts.items() if any(near(t, x) for x in sheets)),
        "reachable": sorted(i for i, t in texts.items() if first[i] and any(near(t, x) for x in causal)),
        "word_for_word": sorted(i for i, t in texts.items() if t in causal),
        "remarks": {i: remarks[source[i]] for i in turned}, "reversed": withheld_with_two_back(second),
    }


def table(head: tuple, rows: list[tuple], numbers: tuple[int, ...]) -> str:
    rule = ["---:" if i in numbers else "---" for i in range(len(head))]
    return "\n".join("| " + " | ".join(str(c) for c in row) + " |" for row in (head, rule, *rows))


def parts(c: dict) -> dict[str, str]:
    """The tables of README.md by the name of their marker."""
    of, turned = c["result"]["erstes_gegen_zweites"], set(c["turned"])
    names = {
        "complete": "schon im Auszug so vollständig wie auf der ganzen Seite", "more": "im Auszug keine oder nur ein Teil, auf der ganzen Seite alle",
        "neither": "weder im Auszug noch auf der ganzen Seite",
    }
    return {
        "verdicts": table(("Erstes Urteil, 19. Dezember", "jetzt belegt", "jetzt teilweise", "jetzt nicht belegt", "Summe"), [(a, *(of[a][b] for b in LEVELS), sum(of[a].values())) for a in LEVELS], (1, 2, 3, 4)),
        "pages": table(("Die gefragten Positionen stehen", "Sätze", "davon anders beurteilt"), [(names[g], len(ids), len(turned & set(ids))) for g, ids in c["groups"].items()], (1, 2)),
    }


def phrases(c: dict) -> list[str]:
    """The counted sentences of README.md."""
    r = c["result"]
    n, equal, low, high = r["wiederholt"], r["gleich_belegt_oder_nicht"], *(round(100 * x) for x in r["intervall_95"])
    new, estimate, check = r["neue_saetze"], r["schaetzung_fuer_59"], r["gegenprobe_ohne_s04_s31"]
    threshold = next(k for k in range(n + 1) if k >= 0.875 * n)
    same("the rule's second decision", r["stabil"], False)
    tie = [i for i, words in c["remarks"].items() if "Medienmitteilung herausgab" not in words]
    same("the remark without the missing tie", sorted(set(c["remarks"]) - set(tie)), ["s37"])
    return [
        f"**{equal} von {n} wiederholten Sätzen",
        f"{low} bis {high} Prozent",
        f"Die Schwelle der Regel war {threshold}",
        f"«Bei {n} wiederholten Sätzen fiel das Urteil {equal}-mal gleich aus und {n - equal}-mal anders. Unterschiede zwischen Prüfmodellen, die kleiner sind als diese Abweichung, werden nicht gedeutet.»",
        f"Alle {len(c['turned'])} anderen Urteile gehen in dieselbe Richtung: zuerst «teilweise», jetzt «belegt»",
        f"In allen drei Stufen gleich sind {r['gleich_drei_stufen']} von {n}. Milder sind {r['milder']}, strenger {r['strenger']}",
        f"{round(100 * estimate['uebereinstimmung'])} Prozent gleich, Kappa {estimate['kappa']:.2f}",
        f"{new['belegt']} belegt, {new['teilweise']} teilweise, {new['nicht belegt']} nicht belegt",
        f"Bei {len(tie)} der {len(c['turned'])} hatte er am 19. Dezember bemerkt",
        f"Bei {len(c['read_between'])} der {len(c['second'])} Sätze hatte er dazwischen einen fast gleichen Satz",
        f"{'Zwei' if len(c['reachable']) == 2 else len(c['reachable'])} der {n} verglichenen Sätze stehen dort fast gleich",
        f"Ohne diese zwei sind es {check['gleich_belegt_oder_nicht']} von {check['beurteilt']}",
        f"Der Anteil {equal} von {n} gilt für diese Auswahl",
    ]


def reversed_phrases(c: dict) -> list[str]:
    """What the page on reversed meanings says since this sheet is in the repository."""
    say = lambda three: "{}, {} and {}".format(*three)  # noqa: E731
    (before, of), (after, more), (main, all_) = (c["reversed"][k] for k in ("before", "after", "main"))
    same("w17 withheld and w06 shown in every pass", (c["reversed"]["w17"], c["reversed"]["w06"]), ([False] * 3, [True] * 3))
    return [f"«{say(before)} of {of}»", f"{say(after)} of {more} on the Claude route", f"{say(main)} of {all_}"]


BLOCK = r"<!-- recount: {0} -->\n\n(.*?)\n\n<!-- /recount -->"


def sums() -> str:
    files = sorted(p.name for p in HERE.iterdir() if p.is_file() and p.name != "SHA256SUMS")
    return "".join(f"{hashlib.sha256((HERE / f).read_bytes()).hexdigest()}  {f}\n" for f in files)


def differences() -> list[str]:
    try:
        c = counted()
        tables, sentences, elsewhere = parts(c), phrases(c), reversed_phrases(c)
        same("no sentence of the sheet stands word for word on the page of 25 December", c["word_for_word"], [])
        same("the two sentences of the cross-check", c["reachable"], ["s04", "s31"])
    except Wrong as error:
        return [str(error)]
    page, out = (HERE / "README.md").read_text(encoding="utf-8"), []
    for name, part in tables.items():
        held = re.search(BLOCK.format(name), page, flags=re.DOTALL)
        if held is None or held[1] != part:
            out.append(f"README.md: the table «{name}» differs from the files")
    said = " ".join(page.replace("\n> ", " ").split())
    out += [f"README.md does not say «{p}»" for p in sentences if p not in said]
    first = page.index("\n## ") + 1  # nothing but the table and its points stands between the decision and the deviation from the plan
    if not page[first:].startswith("## Abweichung vom Plan: ") or "**Direkt dazu gehört:** Der zweite Bogen zeigte mehr als der erste." not in page[:first]:
        out.append("README.md: the deviation from the plan does not follow the decision")
    gap = margins()
    for name, phrase in (
        ("2026-12-14-claim-verifier-calibration.md", f"the sets are at most {gap['sets']} errors in 166 statements apart"),
        ("2026-12-17-judge-v2-evaluation.md", f"S2 and S3 by itself, and on each route, the four variants V1a to V2b are at most {gap['variants']} statements apart in any cell of the table by statement"),
    ):
        if phrase not in " ".join((EVIDENCE / name).read_text(encoding="utf-8").split()):
            out.append(f"{name} does not say «{phrase}»")
    other = " ".join((EVIDENCE / "2026-12-26-reversed-meaning.md").read_text(encoding="utf-8").split())
    out += [f"2026-12-26-reversed-meaning.md does not say «{p}»" for p in elsewhere if p not in other]
    if (HERE / "SHA256SUMS").read_text(encoding="utf-8") != sums():
        out.append("SHA256SUMS differs from the files")
    return out


def main(argv: list[str]) -> int:
    if argv == ["write"]:
        page = (HERE / "README.md").read_text(encoding="utf-8")
        for name, part in parts(counted()).items():
            page = re.sub(rf"<!-- recount: {name} -->.*?<!-- /recount -->", lambda _, n=name, p=part: f"<!-- recount: {n} -->\n\n{p}\n\n<!-- /recount -->", page, count=1, flags=re.DOTALL)
        (HERE / "README.md").write_text(page, encoding="utf-8")
        (HERE / "SHA256SUMS").write_text(sums(), encoding="utf-8")
    elif argv:
        raise SystemExit(__doc__)
    found = differences()
    print(*found, f"{len(found)} difference(s) between the files, README.md and the page on reversed meanings", sep="\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
