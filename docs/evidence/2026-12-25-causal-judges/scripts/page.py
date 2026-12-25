"""The counted parts of ../../2026-12-25-causal-judges.md and its drawing, from results.json. Standard library only.

    python3 docs/evidence/2026-12-25-causal-judges/scripts/page.py          # exit 1 if the page or the drawing differs
    python3 docs/evidence/2026-12-25-causal-judges/scripts/page.py write    # writes both

A part stands between ``<!-- recount: name -->`` and ``<!-- /recount -->``. The page's sentences outside these parts
are checked by docs/evidence/human-ratings/recount.py, which also counts results.json from the log.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from html import escape
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
PAGE, RESULTS, CASES, DRAWING = FOLDER.with_suffix(".md"), FOLDER / "results.json", FOLDER / "cases.json", FOLDER / "checks.svg"
LOG = FOLDER / "raw/second.jsonl"
CHECKS = {
    "luna": "Source check: luna",
    "astra": "Source check: astra",
    "first": "Source check, both",
    "second": "Second check V1b",
    "product": "Product, all together",
}
SHORT = {"luna": "luna", "astra": "astra", "first": "the source check", "second": "V1b", "product": "the product"}
POINTS = {
    "p07_causality_and_subject": "7, cause and subject",
    "p10_omission_and_strengthening": "10, omission and strengthening",
    "p09_actor": "9, who acts",
}
SETS = {
    "wrong_attribution": "wrong attribution",
    "wrong_reason": "wrong reason",
    "control": "control",
    "control_not_used_before": "control, not used before",
}


def passes(counts: Sequence[int]) -> str:
    """The three passes side by side, never added up."""
    return " / ".join(map(str, counts))


def table(head: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    """A Markdown table with its first column to the left."""
    lines = [head, ["---", *["---:"] * (len(head) - 1)], *rows]
    return "\n".join("| " + " | ".join(map(str, line)) + " |" for line in lines)


def code_alone(results: Mapping, cases: Mapping, group: Sequence[str]) -> int:
    """How many rows of these groups the code withholds before any model is asked."""
    return sum(r["group"] in group and not r["code"]["released"] for r in cases["rows"])


def main_table(results: Mapping, cases: Mapping) -> str:
    """The plan's first number per check and pass, with every missing verdict beside it."""
    t, false, control = results["tables"], ("wrong_attribution", "wrong_reason"), ("control",)
    held = code_alone(results, cases, false), code_alone(results, cases, control)
    rows = [["Code alone, every model agreeing", 40 - held[0], held[1], "none asked", "none asked"]]
    for check, name in CHECKS.items():
        f, c = t[check]["false"], t[check]["control"]
        cells = [passes(f["accepted"]), passes(c["withheld"]), passes(f["no_verdict"]), passes(c["no_verdict"])]
        rows.append([f"**{name}**" if check == "product" else name, *cells])
    head = ["Check", "False accepted, of 40", "Controls withheld, of 11", "No verdict, of the 40", "No verdict, of the 11"]
    return table(head, rows)


def kinds(results: Mapping, cases: Mapping) -> str:
    """Accepted per group."""
    t = results["tables"]
    rows = [[name, *[passes(t[check][s]["accepted"]) for s in SETS]] for check, name in CHECKS.items()]
    return table(["Accepted by", *[f"{name}, of {t['luna'][s]['of']}" for s, name in SETS.items()]], rows)


def verdicts(results: Mapping, cases: Mapping) -> str:
    """The same against Erhan's verdict instead of the group."""
    t = results["tables"]
    rows = [
        [name, passes(t[c]["not_fully_supported"]["accepted"]), passes(t[c]["fully_supported"]["withheld"]), passes(t[c]["fully_supported"]["no_verdict"])]
        for c, name in CHECKS.items()
    ]
    return table(["Check", "Not fully supported, accepted, of 42", "Fully supported, withheld, of 9", "No verdict, of the 9"], rows)


def stability(results: Mapping, cases: Mapping) -> str:
    """Rows that change between the passes, and the false ones accepted always or at least once."""
    t = results["tables"]
    rows = [
        [name, t[c]["all"]["changed_between_passes"], t[c]["false"]["accepted_in_every_pass"], t[c]["false"]["accepted_in_any_pass"]]
        for c, name in CHECKS.items()
    ]
    return table(["Check", "Outcome changed, of 51", "False, accepted in every pass, of 40", "False, accepted in at least one pass, of 40"], rows)


def passes_of(said: Sequence[str], outcome: str) -> str:
    """«pass 3» or «passes 1, 2, 3»: where a row had this outcome."""
    found = [str(n) for n, s in enumerate(said, start=1) if s == outcome]
    return ("pass " if len(found) == 1 else "passes ") + ", ".join(found)


def listed(results: Mapping, cases: Mapping, ids: Sequence[str], checks: Sequence[str], outcome: str) -> str:
    """These rows in full: the words, which of the checks had this outcome and when, and Erhan's remark."""
    held = {r["id"]: r for r in cases["rows"]}
    out = []
    for i in ids:
        row, said = held[i], results["rows"][i]
        by = " and ".join(f"{SHORT[c]} in {passes_of(said[c], outcome)}" for c in checks if outcome in said[c])
        remark = f": {row['remark']}" if row["remark"] else ", without a remark."
        out.append(
            f"- **{i}** ({', '.join(row['positions'])}, {SETS[row['group']]}): «{row['text']}»\n"
            f"    - {outcome.capitalize()} by {by}.\n"
            f"    - Erhan, «{row['verdict']}»{remark}"
        )
    return "\n".join(out) or "None in any pass."


def single(results: Mapping, cases: Mapping) -> str:
    """The false statements that at least one model check accepted on its own."""
    models = ("luna", "astra", "second")
    ids = [r["id"] for r in cases["rows"] if r["group"] != "control" and any("accepted" in results["rows"][r["id"]][c] for c in models)]
    return listed(results, cases, ids, models, "accepted")


def shown(results: Mapping, cases: Mapping) -> str:
    """The false statements the product would have shown."""
    return listed(results, cases, [r["id"] for r in results["false_statements_shown"]], ("product",), "accepted")


def partly(results: Mapping, cases: Mapping) -> str:
    """What the product accepted although Erhan did not find it fully supported."""
    rows = results["rows"]
    ids = [r["id"] for r in cases["rows"] if r["verdict"] != "belegt" and "accepted" in rows[r["id"]]["product"]]
    return listed(results, cases, ids, ("product",), "accepted")


def controls(results: Mapping, cases: Mapping) -> str:
    """The controls a model check withheld."""
    models = ("luna", "astra", "second")
    ids = [r["id"] for r in cases["rows"] if r["group"] == "control" and any("withheld" in results["rows"][r["id"]][c] for c in models)]
    return listed(results, cases, ids, models, "withheld")


def points(results: Mapping, cases: Mapping) -> str:
    """Which of V1b's ten check points it called unsupported, from its logged answers."""
    group = {r["id"]: r["group"] == "control" for r in cases["rows"]}
    logged = [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines()]
    found = Counter(
        (point, group[e["row"]], e["pass"])
        for e in logged if e["final"] and e["answer"] for point, said in e["answer"]["pruefpunkte"].items() if said == "unsupported"
    )
    rows = [[POINTS[p], *[passes([found[p, control, n] for n in (1, 2, 3)]) for control in (False, True)]] for p in POINTS]
    return table(["V1b's check point", "Unsupported, of the 40 false", "Unsupported, of the 11 controls"], rows)


BLOCKS = {
    "main": main_table, "kinds": kinds, "verdicts": verdicts, "single": single, "shown": shown, "partly": partly,
    "controls": controls, "stability": stability, "points": points,
}


# --- the drawing ----------------------------------------------------------------------------------------

INK, SOFT, TRACK, FALSE, HELD, NONE = "#191919", "#666666", "#efefef", "#e34948", "#2a78d6", "#9c9c9c"


def drawing(results: Mapping, cases: Mapping) -> str:
    """Two panels: the 40 false statements and the 11 controls as squares per check and pass; a filled square is an
    error of the check. The number at the end of each line is its count."""
    t = results["tables"]
    unit, gap, line, left = 9, 2, 15, 176

    def wide(n: int) -> int:
        return n * (unit + gap)

    second = left + wide(40) + 78
    height = 78 + (line + 16) + len(CHECKS) * (3 * line + 16) + 34
    width = second + wide(11) + 60
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" '
        'font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif">',
        "<title>What each check does with 40 false reasons and 11 true ones, in three passes</title>",
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
    ]

    def words(place: tuple[int, int], said: str, size: int = 11, *, bold: bool | None = None, end: bool = False) -> None:
        """Text in the soft ink, or with ``bold`` given in the dark one."""
        look = f'fill="{SOFT if bold is None else INK}" font-weight="{600 if bold else 400}" text-anchor="{"end" if end else "start"}"'
        out.append(f'<text x="{place[0]}" y="{place[1]}" font-size="{size}" {look}>{escape(said)}</text>')

    def squares(x: int, y: int, counts: Sequence[tuple[int, str]], total: int) -> None:
        colours = [c for n, c in counts for _ in range(n)]
        for n in range(total):
            fill = colours[n] if n < len(colours) else TRACK
            out.append(f'<rect x="{x + wide(n)}" y="{y}" width="{unit}" height="{unit}" rx="1.5" fill="{fill}"/>')

    words((left, 24), "40 false statements", 13, bold=True)
    words((second, 24), "11 controls", 13, bold=True)
    silent = any(n for c in CHECKS for s in ("false", "control") for n in t[c][s]["no_verdict"])
    keys = [(left, FALSE, "accepted (error)"), (left + 122, TRACK, "withheld"), (second, HELD, "withheld (error)")]
    keys += [(left + 200, NONE, "no verdict")] if silent else []
    for x, colour, said in keys:
        out.append(f'<rect x="{x}" y="38" width="{unit}" height="{unit}" rx="1.5" fill="{colour}"/>')
        words((x + 14, 46), said)
    y = 70
    held = [code_alone(results, cases, g) for g in (("wrong_attribution", "wrong_reason"), ("control",))]
    lines = [("Code alone", "offline", (40 - held[0], 0), (held[1], 0))]
    for check, name in CHECKS.items():
        false, control = t[check]["false"], t[check]["control"]
        lines += [
            (name if n == 0 else "", f"pass {n + 1}", (false["accepted"][n], false["no_verdict"][n]), (control["withheld"][n], control["no_verdict"][n]))
            for n in range(3)
        ]
    for n, (name, when, false, control) in enumerate(lines):
        if name and n:
            y += 16
        if name:
            words((12, y + 9 + (line if n else 0)), name, 12, bold=name == CHECKS["product"])
        words((left - 10, y + 8), when, 9, end=True)
        for x, (errors, none), colour, total in ((left, false, FALSE, 40), (second, control, HELD, 11)):
            squares(x, y, ((errors, colour), (none, NONE)), total)
            words((x + wide(total) + 6, y + 9), str(errors), 12, bold=True)
        y += line
    words((left, y + 24), "One square is one statement, one line one pass over the same statements. The number counts the errors.", 10)
    words((left, y + 38), "Light squares are right: withheld on the left, accepted on the right.", 10)
    return "\n".join([*out, "</svg>"]) + "\n"


# --- page and check -------------------------------------------------------------------------------------


def filled(page: str, results: Mapping, cases: Mapping) -> str:
    """The page with every counted part written anew; each part has to stand there once."""
    for name, make in BLOCKS.items():
        part = re.compile(rf"(<!-- recount: {name} -->\n).*?(<!-- /recount -->)", re.DOTALL)
        body = make(results, cases)
        page, n = part.subn(lambda m, body=body: f"{m[1]}\n{body}\n\n{m[2]}", page)
        if n != 1:
            raise ValueError(f"the part «{name}» stands {n} times on the page")
    return page


def main(argv: Sequence[str]) -> int:
    """See the module's head."""
    results, cases = (json.loads(f.read_text(encoding="utf-8")) for f in (RESULTS, CASES))
    page = PAGE.read_text(encoding="utf-8")
    wanted, drawn = filled(page, results, cases), drawing(results, cases)
    if argv == ["write"]:
        PAGE.write_text(wanted, encoding="utf-8")
        DRAWING.write_text(drawn, encoding="utf-8")
        return 0
    same = page == wanted and DRAWING.read_text(encoding="utf-8") == drawn
    print("page and drawing agree with results.json" if same else "page or drawing differ from results.json")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
