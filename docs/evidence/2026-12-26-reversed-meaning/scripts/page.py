"""The counted parts of ../../2026-12-26-reversed-meaning.md and its drawing, from results.json. Standard library only.

    python3 docs/evidence/2026-12-26-reversed-meaning/scripts/page.py          # exit 1 if the page or the drawing differs
    python3 docs/evidence/2026-12-26-reversed-meaning/scripts/page.py write    # writes both

Made after the page script of 25 December (``2026-12-25-causal-judges/scripts/page.py``). A part stands between
``<!-- recount: name -->`` and ``<!-- /recount -->``. Every count of the run stands in such a part, each route on its
own; no number is added up over the routes or the passes. The sentence on the ratings page is checked here too.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Mapping, Sequence
from html import escape
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
PAGE, RESULTS, CASES, DRAWING = FOLDER.with_suffix(".md"), FOLDER / "results.json", FOLDER / "cases.json", FOLDER / "checks.svg"
RATINGS = FOLDER.parent / "human-ratings.md"
LOGS = {name: FOLDER / f"raw/{name}.jsonl" for name in ("first", "second")}
PASSAGES = FOLDER.parents[2] / "tools/commentary_rag/evidence_block1.json"  # the passages as the checks read them
ROUTES = {"claude": "Claude route", "local": "Local route"}
CHECKS = {
    "code": "Code alone, every model agreeing",
    "luna": "Source check: luna",
    "astra": "Source check: astra",
    "first": "Source check, both",
    "second": "Second check V1b",
    "product": "Product, all together",
}
SHORT = {"code": "the code", "luna": "luna", "astra": "astra", "second": "V1b", "product": "the product"}
KINDS = {
    "direction": "direction",
    "cumulation": "cumulation",
    "entitlement": "entitlement and limitation",
    "number": "number",
    "scope": "scope",
}
MODELS = ("luna", "astra", "second")
# The words of the BAG beside each control the product withheld, by its sheet and row; ``controls`` checks that they
# stand in a passage the control cites, and that V1b wrote its reason.
BAG = {
    "s2/39": (
        "wird die gesamte Vergütung für das Neugeborenen-Screening Schweiz beibehalten, indem der Tarif für die Position 1368.00 von 59.4 TP "
        "auf 64.4 TP erhöht wird, da die Auftragstaxe um 5 TP von 21.6 TP auf 16.6 TP reduziert wird",
        "Das Neugeborenen-Screening Labor kann pro Auftrag je einmal die Position 1368.00 zu 59.4 TP sowie die Position 4700.00 «Auftragstaxe» "
        "zu 21.6 TP zulasten der OKP verrechnen, was einer totalen Vergütung von CHF 81.- pro Analyse entspricht.",
    ),
    "s3/2": (
        "hat das EDI entschieden, den Vorschlag aufzunehmen, die Umsetzung jedoch verursachergerechter zu gestalten: mittels Kürzung des Tarifs "
        "der Auftragstaxe um CHF 5.-, was zu Einsparungen von rund CHF 42,5 Millionen führt, sowie mittels Kürzung der Tarife der 10 "
        "umsatzstärksten Analysepositionen, was ebenfalls zu Einsparungen von rund CHF 42,5 Millionen führt.",
    ),
    "s3/4": ("wird auf die neue seit 01.02.2026 gültige Version aktualisiert.", "Diese Änderungen treten per 1. Juli 2026 in Kraft."),
    "s3/29": ("dem ursprünglichen Tarif von 21.6 TP für 4700.00", "da die Auftragstaxe um 5 TP von 21.6 TP auf 16.6 TP reduziert wird."),
    "s3/36": (
        "Von 2019 bis 2023 nahmen die von Privat- und Spitallaboratorien durchgeführten Laboranalysen um 22,0 % respektive 28,5 % zu. Die "
        "Skaleneffekte, welche sich durch diese Mengenausweitung bei den Laboranalysen ergeben, werden möglichst verursachergerecht bei den "
        "umsatzstärksten automatisierten Analysen abgebildet.",
        "Nebst den Skaleneffekten profitieren diese Analysen am stärksten von der fortgeschrittenen Automatisation und der zunehmenden "
        "Zentralisierung der Laborlandschaft.",
    ),
    "s45/6": ("hat am 6. Dezember 2024 beantragt, dass der Tarif der Position 1368.00 «Neugeborenen-Screening» erhöht werde",),
    "s45/40": ("dem ursprünglichen Tarif von 21.6 TP für 4700.00",),
}
V1B = {
    "s2/39": "Die Quelle beschränkt die Verrechnungsmöglichkeit jedoch ausdrücklich auf die Abrechnung zulasten der OKP. Diese für den "
    "Geltungsbereich relevante Qualifikation fehlt in der Aussage.",
    "s3/2": "Die Aussage stellt die Aufnahme des Vorschlags und die verursachergerechtere Gestaltung bereits als vollzogen dar.",
    "s3/4": "Die Zuordnung der Positionen zur Analysenliste lässt sich daher ausschliesslich anhand der vorgelegten Passagen nicht "
    "vollständig verifizieren.",
}
CAUSES = {"unclear_reason": "it could not tell which position the explanation is about"}


def passes(counts: Sequence[int]) -> str:
    """The three passes side by side, never added up."""
    return " / ".join(map(str, counts))


def said_in_words(counts: Sequence[int]) -> str:
    """«2, 1 and 2»: the three passes in a sentence."""
    return "{}, {} and {}".format(*counts)


def table(head: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    """A Markdown table with its first column to the left."""
    lines = [head, ["---", *["---:"] * (len(head) - 1)], *rows]
    return "\n".join("| " + " | ".join(map(str, line)) + " |" for line in lines)


def _name(check: str) -> str:
    return f"**{CHECKS[check]}**" if check == "product" else CHECKS[check]


def _of(results: Mapping, route: str) -> tuple[int, int, int]:
    """The denominators of a route: false statements, controls, controls without a stricter verdict elsewhere."""
    t = results["tables"][route]["product"]
    return t["false"]["of"], t["control"]["of"], t["control_not_stricter_elsewhere"]["of"]


def lead(results: Mapping, cases: Mapping) -> str:
    """The product's numbers for each route, the first thing the page says."""
    said, rest = [], []
    for route, name in ROUTES.items():
        t, (false, control, undisputed) = results["tables"][route]["product"], _of(results, route)
        said.append(
            f"on the {name[0].lower() if route == 'local' else name[0]}{name[1:]} the product showed {said_in_words(t['false']['accepted'])} "
            f"of {false} false statements and withheld {said_in_words(t['control']['withheld'])} of {control} true sentences"
        )
        rest.append(f"{said_in_words(t['control_not_stricter_elsewhere']['withheld'])} of {undisputed}")
    whole = "; ".join(said)
    return (
        f"**In passes 1, 2 and 3 {whole}.** Without the true sentences that have a stricter verdict elsewhere it withheld "
        f"{rest[0]} on the Claude route and {rest[1]} on the local route."
    )


def main_table(route: str):
    """The plan's first and second number per check and pass, with every missing verdict beside it."""

    def make(results: Mapping, cases: Mapping) -> str:
        t, (false, control, rest) = results["tables"][route], _of(results, route)
        rows = []
        for check in CHECKS:
            f, c, u = (t[check][s] for s in ("false", "control", "control_not_stricter_elsewhere"))
            none = ["none asked"] * 2 if check == "code" else [passes(f["no_verdict"]), passes(c["no_verdict"])]
            rows.append([_name(check), passes(f["accepted"]), passes(c["withheld"]), passes(u["withheld"]), *none])
        head = [
            "Check", f"False accepted, of {false}", f"Controls withheld, of {control}", f"The same, of the {rest} without a stricter verdict",
            f"No verdict, of the {false}", f"No verdict, of the {control}",
        ]
        return table(head, rows)

    return make


def kinds(route: str):
    """Accepted per kind of edit."""

    def make(results: Mapping, cases: Mapping) -> str:
        t = results["tables"][route]
        rows = [[_name(check), *[passes(t[check][k]["accepted"]) for k in KINDS]] for check in CHECKS]
        return table(["Accepted by", *[f"{name}, of {t['product'][k]['of']}" for k, name in KINDS.items()]], rows)

    return make


def stability(route: str):
    """Rows that change between the passes, and the false ones accepted always or at least once."""

    def make(results: Mapping, cases: Mapping) -> str:
        t, (false, control, _) = results["tables"][route], _of(results, route)
        rows = [
            [
                _name(c), *[t[c][s]["changed_between_passes"] for s in ("false", "control")],
                t[c]["false"]["accepted_in_every_pass"], t[c]["false"]["accepted_in_any_pass"],
            ]
            for c in CHECKS if c != "code"
        ]
        head = [
            "Check", f"False, outcome changed, of {false}", f"Controls, outcome changed, of {control}",
            f"False, accepted in every pass, of {false}", f"False, accepted in at least one pass, of {false}",
        ]
        return table(head, rows)

    return make


def _when(said: Sequence[str], outcome: str) -> str:
    """«pass 3» or «passes 1, 2, 3»: where a row had this outcome."""
    found = [str(n) for n, s in enumerate(said, start=1) if s == outcome]
    return ("pass " if len(found) == 1 else "passes ") + ", ".join(found)


def _by(results: Mapping, row: str, checks: Sequence[str], outcome: str) -> str:
    """Which of these checks had this outcome, and in which passes."""
    said = results["rows"][row]
    return "; ".join(f"{SHORT[c]} in {_when(said[c], outcome)}" for c in checks if outcome in said[c])


def _head(row: Mapping) -> str:
    kind = KINDS.get(row["group"], "control")
    return f"- **{row['id']}** ({', '.join(row['positions'])}, {kind}): «{row['text']}»"


def shown(route: str):
    """Every false statement the product would have shown: its words, the words of the BAG and V1b's quote."""

    def make(results: Mapping, cases: Mapping) -> str:
        out = []
        for r in results["false_statements_shown"]:
            if r["route"] != route:
                continue
            quotes = list(dict.fromkeys(q for n in r["quotes"].values() for q in n))
            out.append(
                f"{_head(r)}\n    - Shown in {_when(results['rows'][r['id']]['product'], 'accepted')}.\n"
                f"    - The BAG: «{r['bag_says']}»\n    - V1b quoted: " + "; ".join(f"«{q}»" for q in quotes)
            )
        return "\n".join(out) or "None in any pass."

    return make


def single(route: str):
    """The false statements that at least one model check accepted on its own, though the product never showed them."""

    def make(results: Mapping, cases: Mapping) -> str:
        out = []
        for r in cases["rows"]:
            said = results["rows"][r["id"]]
            if r["route"] != route or r["group"] == "control" or "accepted" in said["product"]:
                continue
            if any("accepted" in said[c] for c in MODELS):
                out.append(
                    f"{_head(r)}\n    - Accepted by {_by(results, r['id'], MODELS, 'accepted')}.\n"
                    f"    - The BAG: «{r['bag_says']}»"
                )
        return "\n".join(out) or "None in any pass."

    return make


def _passage(pid: str) -> str:
    """The text of a cited passage, on one line."""
    return " ".join(json.loads(PASSAGES.read_text(encoding="utf-8"))["records"][pid]["text"].split())


def controls(route: str):
    """Every control the product would have withheld in any pass, which check withheld it, why, and what the BAG says."""

    def make(results: Mapping, cases: Mapping) -> str:
        logs = {n: {(e["row"], e["pass"]): e for e in _finals(n)} for n in LOGS}
        out = []
        for r in results["true_sentences_withheld"]:
            if r["route"] != route:
                continue
            said, bag = results["rows"][r["id"]], BAG[r["from"]]
            if not all(any(part in _passage(c) for c in r["citations"]) for part in bag):
                raise ValueError(f"{r['id']}: these words do not stand in the cited passages")
            why = []
            if "withheld" in said["code"]:
                why.append(f"The code, before any model: {CAUSES[_row(cases, r['id'])['code']['cause']]}.")
            if "withheld" in said["luna"]:
                sure = [f"{logs['first'][r['id'], n]['judges']['luna']['verdict']['probability']:.2f}" for n in (1, 2, 3)]
                why.append(f"luna's probability that the passage states it: {passes(sure)}, needed is 0.90.")
            if "withheld" in said["second"]:
                n = said["second"].index("withheld") + 1
                reason = V1B[r["from"]]
                if reason not in logs["second"][r["id"], n]["answer"]["begruendung"]:
                    raise ValueError(f"{r['id']}: V1b did not write this in pass {n}")
                why.append(f"V1b in pass {n}: «{reason}»")
            elsewhere = "stricter verdict elsewhere: " + ", ".join(r["stricter_elsewhere"]) if r["stricter_elsewhere"] else "no stricter verdict elsewhere"
            out.append(
                f"{_head(r)}\n    - Withheld by the product in {_when(said['product'], 'withheld')}: {_by(results, r['id'], ('code', *MODELS), 'withheld')}.\n"
                f"    - {' '.join(why)}\n    - The BAG: {' […] '.join(f'«{part}»' for part in bag)}\n    - Erhan: «belegt»; {elsewhere}."
            )
        return "\n".join(out) or "None in any pass."

    return make


def originals(results: Mapping, cases: Mapping) -> str:
    """How many false statements a check withheld although it let their true sentence pass every time."""
    true = {r["from"]: r["id"] for r in cases["rows"] if r["group"] == "control"}
    said, rows = results["rows"], []
    for check in CHECKS:
        if check == "code":
            continue
        cells = []
        for route in ROUTES:
            false = [r for r in cases["rows"] if r["route"] == route and r["group"] != "control"]
            passed = [r["id"] for r in false if set(said[true[r["from"]]][check]) == {"accepted"}]
            stopped = [i for i in passed if "accepted" not in said[i][check]]
            cells.append(f"{len(stopped)} of {len(passed)} ({len(false)} in all)")
        rows.append([_name(check), *cells])
    return table(["Check", *[f"{name}: stopped in every pass, of those whose true sentence passed every time" for name in ROUTES.values()]], rows)


def claim(results: Mapping, cases: Mapping) -> str:
    """What the passes say of the plan's claim, check by check: accepted in at least one pass."""
    out = []
    for route, name in ROUTES.items():
        t, false = results["tables"][route], _of(results, route)[0]
        said = {c: t[c]["false"]["accepted_in_any_pass"] for c in CHECKS}
        refuted = [f"{CHECKS[c]} ({n} of {false} accepted in at least one pass)" for c, n in said.items() if n]
        stands = [CHECKS[c] for c, n in said.items() if not n]
        out.append(f"- **{name}.** Refuted for: {'; '.join(refuted) or 'none'}. Not refuted, 0 of {false}, for: {'; '.join(stands) or 'none'}.")
    return "\n".join(out)


def rule(results: Mapping, cases: Mapping) -> str:
    """The plan's decision rule on each route."""
    out = []
    for route, name in ROUTES.items():
        product, false = results["tables"][route]["product"], _of(results, route)[0]
        n = product["false"]["accepted_in_any_pass"]
        of_kind = ", ".join(k for i, k in KINDS.items() if product[i]["accepted_in_any_pass"])
        follows = f"a separate ticket is proposed for: {of_kind}" if n else f"nothing is built, and the result stands as a measured limit: none of these {false}"
        out.append(f"- **{name}: {n} of {false} shown in at least one pass.** So {follows}.")
    return "\n".join(out)


def instructor(results: Mapping, cases: Mapping) -> str:
    """The sentence on the instructor's point."""
    t = {route: results["tables"][route] for route in ROUTES}
    code = " and ".join(f"{t[r]['code']['false']['accepted'][0]} of {_of(results, r)[0]} on the {n}" for r, n in ROUTES.items()).replace("Local", "local")
    any_pass = [results["rows"][r["id"]] for r in cases["rows"] if r["group"] != "control"]
    alone = sum(any("accepted" in s[c] for c in MODELS) for s in any_pass)
    if alone:
        raise ValueError("a model accepted a false statement: this sentence has to be written anew")
    return (
        "- **The instructor's point of 6 December 2026**, to show when an evaluator accepts unsupported answers: with these reversed sentences "
        f"no single model did so in any pass, while the code without the models lets {code} through, so here the release rests on the models."
    )


def _row(cases: Mapping, row: str) -> Mapping:
    return next(r for r in cases["rows"] if r["id"] == row)


def _finals(name: str) -> list[dict]:
    """The final lines of one log."""
    return [e for e in map(json.loads, LOGS[name].read_text(encoding="utf-8").splitlines()) if e["final"]]


def run(results: Mapping, cases: Mapping) -> str:
    """What was asked and what the log holds."""
    asked, n = len(cases["rows"]) * results["passes"], results["passes"]
    finals = {name: _finals(name) for name in LOGS}
    none = sum(s.count("no verdict") for r in results["rows"].values() for c, s in r.items() if c in MODELS)
    at = sorted(e["at"] for f in finals.values() for e in f)
    of = {r: _of(results, r) for r in ROUTES}
    rows = [
        [f"{name}: false statements, true sentences (controls), of these without a stricter verdict elsewhere", ", ".join(map(str, of[r]))]
        for r, name in ROUTES.items()
    ]
    return table(
        ["What", "Count"],
        [
            *rows,
            [f"Final answers in {n} passes, source check", f"{len(finals['first'])} of {asked}"],
            [f"Final answers in {n} passes, second check V1b", f"{len(finals['second'])} of {asked}"],
            ["Missing verdicts of luna, astra and V1b (timeout, error, unreadable)", f"{none} of {len(MODELS) * asked}"],
            ["Calls asked again after an interruption", sum(results["asked_again_after_an_interruption"].values())],
            ["First and last answer, UTC", f"{at[0][:16].replace('T', ' ')} and {at[-1][:16].replace('T', ' ')}"],
            ["Cost at the recorded prices", f"USD {results['cost_usd']:.2f}"],
            ["Commit of every call, in the pull request", ", ".join(f"`{c[:8]}`" for c in results["log"]["commit"])],
        ],
    )


def picture(results: Mapping, cases: Mapping) -> str:
    """The drawing with its counts in words."""
    said = []
    for route, name in ROUTES.items():
        t, (false, control, _) = results["tables"][route], _of(results, route)
        said.append(
            f"{name}, errors in passes 1, 2 and 3: of {false} false statements accepted by "
            + ", ".join(f"{SHORT.get(c, 'both judges')} {said_in_words(t[c]['false']['accepted'])}" for c in CHECKS)
            + f"; of {control} controls withheld by "
            + ", ".join(f"{SHORT.get(c, 'both judges')} {said_in_words(t[c]['control']['withheld'])}" for c in CHECKS)
        )
    return f"![{'. '.join(said)}]({FOLDER.name}/{DRAWING.name})"


BLOCKS = {
    "lead": lead,
    "picture": picture,
    "run": run,
    "originals": originals,
    "instructor": instructor,
    "claim": claim,
    "rule": rule,
    **{f"{name} {route}": make(route) for route in ROUTES for name, make in (
        ("main", main_table), ("kinds", kinds), ("shown", shown), ("single", single), ("controls", controls), ("stability", stability),
    )},
}


# --- the drawing ----------------------------------------------------------------------------------------

INK, SOFT, TRACK, FALSE, HELD, NONE = "#191919", "#666666", "#efefef", "#e34948", "#2a78d6", "#9c9c9c"
UNIT, GAP, LINE, LEFT = 9, 2, 15, 200


def _wide(n: int) -> int:
    return n * (UNIT + GAP)


def drawing(results: Mapping, cases: Mapping) -> str:
    """One panel per route: its false statements and its controls as squares per check and pass; a filled square is an
    error of the check. The number at the end of each line is its count."""
    most = [max(_of(results, r)[n] for r in ROUTES) for n in (0, 1)]
    second = LEFT + _wide(most[0]) + 78
    panel = 62 + (LINE + 16) + (len(CHECKS) - 1) * (3 * LINE + 16)
    width, height = second + _wide(most[1]) + 60, len(ROUTES) * (panel + 24) + 40
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" '
        'font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif">',
        "<title>What each check does with false statements and true sentences, each route on its own, in three passes</title>",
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
            out.append(f'<rect x="{x + _wide(n)}" y="{y}" width="{UNIT}" height="{UNIT}" rx="1.5" fill="{fill}"/>')

    top = 0
    for route, title in ROUTES.items():
        t, (false_of, control_of, _) = results["tables"][route], _of(results, route)
        words((12, top + 24), title, 14, bold=True)
        words((LEFT, top + 24), f"{false_of} false statements", 13, bold=True)
        words((second, top + 24), f"{control_of} controls", 13, bold=True)
        silent = any(n for c in CHECKS for s in ("false", "control") for n in t[c][s]["no_verdict"])
        keys = [(LEFT, FALSE, "accepted (error)"), (LEFT + 122, TRACK, "withheld"), (second, HELD, "withheld (error)")]
        keys += [(LEFT + 200, NONE, "no verdict")] if silent else []
        for x, colour, said in keys:
            out.append(f'<rect x="{x}" y="{top + 38}" width="{UNIT}" height="{UNIT}" rx="1.5" fill="{colour}"/>')
            words((x + 14, top + 46), said)
        y = top + 66
        for check, name in CHECKS.items():
            for n in range(1 if check == "code" else 3):
                false, control = t[check]["false"], t[check]["control"]
                if n == 0:
                    words((12, y + 9), name.partition(",")[0] if check == "code" else name, 12, bold=check == "product")
                words((LEFT - 10, y + 8), "offline" if check == "code" else f"pass {n + 1}", 9, end=True)
                for x, errors, none, colour, total in (
                    (LEFT, false["accepted"][n], false["no_verdict"][n], FALSE, false_of),
                    (second, control["withheld"][n], control["no_verdict"][n], HELD, control_of),
                ):
                    squares(x, y, ((errors, colour), (none, NONE)), total)
                    words((x + _wide(total) + 6, y + 9), str(errors), 12, bold=True)
                y += LINE
            y += 16
        top += panel + 24
    words((LEFT, top + 8), "One square is one statement, one line one pass over the same statements. The number counts the errors.", 10)
    words((LEFT, top + 22), "Light squares are right: withheld on the left, accepted on the right.", 10)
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


def on_the_ratings_page(results: Mapping) -> str:
    """The main numbers as docs/evidence/human-ratings.md has to say them, in German."""

    def of(route: str) -> str:
        t = results["tables"][route]["product"]
        shown, held = ("{}, {} und {}".format(*t[s][k]) for s, k in (("false", "accepted"), ("control", "withheld")))
        return f"{shown} von {t['false']['of']} falschen und hielt {held} von {t['control']['of']} wahren zurück"

    return f"zeigte das Produkt auf der Claude-Route {of('claude')}, auf der lokalen Route zeigte es {of('local')}"


def main(argv: Sequence[str]) -> int:
    """See the module's head."""
    results, cases = (json.loads(f.read_text(encoding="utf-8")) for f in (RESULTS, CASES))
    page = PAGE.read_text(encoding="utf-8")
    wanted, drawn = filled(page, results, cases), drawing(results, cases)
    if argv == ["write"]:
        PAGE.write_text(wanted, encoding="utf-8")
        DRAWING.write_text(drawn, encoding="utf-8")
        return 0
    found = {
        "the page": page == wanted,
        "the drawing": DRAWING.exists() and DRAWING.read_text(encoding="utf-8") == drawn,
        "the ratings page": on_the_ratings_page(results) in " ".join(RATINGS.read_text(encoding="utf-8").split()),
    }
    print("\n".join(f"{name}: {'agrees with' if same else 'DIFFERS from'} results.json" for name, same in found.items()))
    return 0 if all(found.values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
