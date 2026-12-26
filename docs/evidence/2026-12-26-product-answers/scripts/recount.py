"""Counts Erhan's marks on the product's answers from his exports and holds README.md to them. Standard library only, no BAG file, no model.

    python3 docs/evidence/2026-12-26-product-answers/scripts/recount.py          # exit 1 when a file or the page differs
    python3 docs/evidence/2026-12-26-product-answers/scripts/recount.py write    # writes the counted parts and SHA256SUMS

A round counts only if its export holds exactly the answers that the draws chose for it, each with the hash of the answer as it read
that day, and if the count agrees with the numbers in his own message. The counted parts of README.md stand between
``<!-- recount: name -->`` and ``<!-- /recount -->``. Rounds and groups stay apart: nothing here adds one to another.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
EVIDENCE = FOLDER.parent
MARKS = ("korrekt", "vollstaendig", "brauchbar")
NOTE = "suche-6299.50"
FIXED = ("6299.61", "6206.55")  # chosen before the draw of round 1, because the BAG's own files contradict each other there
KNOWN = ("1012.00", "1745.00", "pair-b", "pair-a")  # what he had judged before round 1
STATES = {"24-december": "dbc2b549", "round-1": "cb954a80", "round-2": "594ae168", "round-3": "2e396729"}
ELSEWHERE = ("1368.00", "pair-a")  # on 24 December «korrekt» only: the other two marks stand in entry 28 of his ratings
LABELS = {"pair-a": "4700.00 mit 1368.00", "pair-b": "1012.00 mit 1745.00", NOTE: "Hinweis zu 6299.50"}
DAYS = {"24-december": "24. Dezember", "round-1": "Runde 1", "round-2": "Runde 2", "round-3": "Runde 3"}
COLUMNS = {"tax_points": "Taxpunkte", "added": "neue Position"}


class Wrong(Exception):
    """A file does not say what another one says."""


def load(folder: Path, name: str):
    return json.loads((folder / name).read_text(encoding="utf-8"))


def same(what: str, left, right) -> None:
    if left != right:
        raise Wrong(f"{what}: {left} is not {right}")


# --- which answers belong to a round -----------------------------------------------------------------


def shown(folder: Path) -> dict[str, dict[str, list[str]]]:
    """The answers of every round by group, from the draws alone."""
    first, second, third = (load(folder, f"round-{n}/draw.json") for n in (1, 2, 3))
    parts = load(folder, "round-3/parts.json")
    one = [*KNOWN, *(p["position"] for p in first["picked"]), NOTE]
    five = [p["position"] for p in second["unseen"]]
    drawn = {d["ziffer"]: d["position"] for d in third[1]["ziehung"]}
    same("round-3: the five never shown and their draw", parts["B"], [d["position"] for d in third[0]["ziehung"]])
    same("round-3: the lowered analysis and its draw", parts["D"], [drawn["2.4"]])
    if new := set(five) & set(one) or (set(parts["B"]) | set(parts["D"])) & {*one, *five}:
        raise Wrong(f"shown before: {sorted(new)}")
    return {
        "24-december": {"all": [*KNOWN[:3], "4700.00", "1368.00", "pair-a"]},
        "round-1": {"all": one},
        "round-2": {"again": one, "new": five},
        "round-3": {"again": parts["A"], "changed": parts["C"], "new": parts["B"], "lowered": parts["D"]},
    }


def answers_of(folder: Path, name: str, groups: dict[str, list[str]]) -> dict[str, dict]:
    """The marks of one round, once export, hashes and draw name the same answers."""
    export, hashes = load(folder, f"{name}/export.json"), load(folder, f"{name}/state.json")
    expected = [n for group in groups.values() for n in group]
    same(f"{name}: the state of main", export["state"], STATES[name])
    for what, found in (("export", export["answers"]), ("hashes", hashes)):
        if odd := set(found) ^ set(expected):
            raise Wrong(f"{name}: the {what} and the draw differ at {sorted(odd)}")
    out = {}
    for n in expected:
        held = export["answers"][n]
        # the six of 24 December carry no hash of their own: there the time of the mark has to lie before the export
        if held.get("hash", hashes[n] if name == "24-december" else None) != hashes[n] or held["zeit"] > export["exported"]:
            raise Wrong(f"{name}: {n} is not the answer of this round")
        asked = MARKS[:1] if name == "24-december" and n in ELSEWHERE else MARKS
        said = {m: held.get(m) for m in MARKS}
        if any(said[m] not in ("ja", "nein") if m in asked else said[m] is not None for m in MARKS):
            raise Wrong(f"{name}: the marks of {n} are {said}")
        if "nein" in said.values() and not held["bemerkung"]:
            raise Wrong(f"{name}: no reason beside the «nein» at {n}")
        out[n] = {**said, "bemerkung": held["bemerkung"], "sha256": hashes[n]}
    return {n: {"nr": nr, **out[n]} for nr, n in enumerate(export["answers"], start=1)}  # as the sheet numbered them, and his messages


def tally(answers: dict[str, dict], names: list[str]) -> dict[str, int]:
    """The «ja» of one group for each mark, and how many answers of the group were asked for it."""
    out = {m: sum(answers[n][m] == "ja" for n in names) for m in MARKS}
    return {**out, "of": len(names), "asked": {m: sum(answers[n][m] is not None for n in names) for m in MARKS}}


# --- his own numbers -----------------------------------------------------------------------------------


def message_agrees(folder: Path, rounds: dict[str, dict]) -> None:
    """His message of each round gives numbers of its own. The count has to agree with them."""

    def said(name: str, row: str) -> list[str]:
        lines = [ln for ln in (folder / name / "message.md").read_text(encoding="utf-8").splitlines() if ln.startswith(f"| {row} |")]
        if len(lines) != 1:
            raise Wrong(f"{name}: his message has {len(lines)} rows «{row}»")
        return [c.strip() for c in lines[0].split("|")[2:-1]]

    def agree(name: str, row: str, counted: list) -> None:
        if (found := said(name, row)[: len(counted)]) != [str(c) for c in counted]:
            raise Wrong(f"{name}: his message says {found} at «{row}», the marks give {counted}")

    words = {"ja": "Ja", "nein": "Nein", None: "Bereits beurteilt"}
    titles = {"1012.00": "1 · 1012.00", "1745.00": "2 · 1745.00", "pair-b": "3 · 1012.00 + 1745.00", "4700.00": "4 · 4700.00", "1368.00": "5 · 1368.00", "pair-a": "6 · 4700.00 + 1368.00"}
    for n, marks in rounds["24-december"]["answers"].items():
        agree("24-december", titles[n], [words[marks[m]] for m in MARKS])
    one = rounds["round-1"]["groups"]["all"]
    for row, mark in (("Fachlich korrekt", "korrekt"), ("Vollständig", "vollstaendig"), ("Brauchbar", "brauchbar")):
        agree("round-1", row, [one[mark], one["of"] - one[mark]])
    found = (folder / "round-1/message.md").read_text(encoding="utf-8")
    named = {p for row in re.findall(r"^\| \d[\d–, ]* \| ([\d., ]+) \|", found, flags=re.MULTILINE) for p in row.split(", ")}
    no = {n.removeprefix("suche-") for n, a in rounds["round-1"]["answers"].items() if "nein" in (a[m] for m in MARKS)}
    if named != no:
        raise Wrong(f"round-1: his message names {sorted(named)}, the marks give {sorted(no)}")
    two = rounds["round-2"]["groups"]
    for row, group in (("Runde 1, bisherige 20", one), ("Runde 2, dieselben 20", two["again"]), ("Runde 2, fünf neue", two["new"])):
        agree("round-2", row, [f"{group[m]}/{group['of']}" for m in MARKS])
    gap = re.search(r"Bei den Antworten \*\*(.+?)\*\* fehlt", (folder / "round-2/message.md").read_text(encoding="utf-8"))
    ends = [[int(x) for x in part.split(" bis ")] for part in re.split(r", | und ", gap[1])] if gap else []
    numbers = [n for end in ends for n in range(end[0], end[-1] + 1)]
    if numbers != (no := [a["nr"] for a in rounds["round-2"]["answers"].values() if a["vollstaendig"] == "nein"]):
        raise Wrong(f"round-2: his message names the answers {numbers}, the marks give {no}")
    marks = list(rounds["round-3"]["answers"].values())
    for row, mark in (("Korrekt", "korrekt"), ("Vollständig", "vollstaendig"), ("Brauchbar", "brauchbar")):
        yes = sum(a[mark] == "ja" for a in marks)
        agree("round-3", row, [yes, len(marks) - yes])


# --- the count ------------------------------------------------------------------------------------------


def places() -> dict[str, list[str]]:
    """The positions at which the place of a finding occurs, from the committed files of the corrections."""
    first, second = (json.loads((EVIDENCE / f / "display.json").read_text(encoding="utf-8"))["positions_by"] for f in ("2026-12-25-short-answers", "2026-12-25-second-round-fixes"))
    notes = json.loads((EVIDENCE / "2026-12-25-position-lookup/results.json").read_text(encoding="utf-8"))["reading_notes"]["at"]
    changes = json.loads((EVIDENCE / "2026-12-24-all-changed-positions/positions.json").read_text(encoding="utf-8"))["positions"]
    same("the two sentences of section 2.3 stand at the same positions", second["Q1"], second["Q2"])
    same("the new edition and the two sentences concern the same positions", first["P8"], second["Q1"])
    lists = first["rule 3"]
    was_a_list = [p for p in lists if any(c["field"] == "text:Kumulierbarkeit" and c["before_sha256"] for c in changes[p]["changes"])]
    single = {k: [p for p in v if "+" not in p] for k, v in notes.items()}
    return {
        "arrow": was_a_list, "lists": lists, "plgf": first["P5"], "index": first["P7"], "new_position": first["P4"], "edition": first["P8"],
        "two_sentences": second["Q1"], "proposal": single["vorschlag"], "monitoring": single["monitoring"], "error": single["fehler"],
        "notes": sorted({p for v in single.values() for p in v}), "notes_pairs": sorted({p for v in notes.values() for p in v if "+" in p}),
    }


def counted(folder: Path = FOLDER) -> dict:
    """Everything the page says in numbers."""
    groups, rounds = shown(folder), {}
    for name, of in groups.items():
        answers = answers_of(folder, name, of)
        of = {g: [n for n in answers if n in names] for g, names in of.items()}
        rounds[name] = {"answers": answers, "groups": {g: tally(answers, names) for g, names in of.items()}, "names": of}
    message_agrees(folder, rounds)
    one, two, three = (rounds[f"round-{n}"]["answers"] for n in (1, 2, 3))
    no = [n for n, a in two.items() if a["vollstaendig"] == "nein"]
    same("round-3: the answers judged again are the ones found incomplete in round 2", sorted(groups["round-3"]["again"]), sorted(no))
    same("round-2: one reason stands at every «nein»", len({two[n]["bemerkung"] for n in no}), 1)
    for n in groups["round-3"]["changed"]:
        same(f"round-3: {n} had three «ja» in rounds 1 and 2", [r[n][m] for r in (one, two) for m in MARKS], ["ja"] * 6)
    turned = {
        m: {f"{a}_zu_{b}": [n for n in one if (one[n][m], two[n][m]) == (a, b)] for a, b in (("nein", "ja"), ("ja", "nein"))} for m in MARKS
    }
    where = places()
    if odd := (set(no) | set(groups["round-3"]["new"])) - set(where["two_sentences"]):
        raise Wrong(f"not among the positions of footnote 1: {sorted(odd)}")
    third = load(folder, "round-3/draw.json")[0]
    same("round-3: how many of these positions he had never been shown", third["nie_gezeigt"], len(set(where["two_sentences"]) - set(no)))
    kinds = load(folder, "round-1/draw.json")["picked"]
    same("round-1: every kind has one answer, and the kinds hold the 170 positions", (len(kinds), sum(k["group_size"] for k in kinds)), (15, 170))
    unseen = load(folder, "round-2/draw.json")["unseen"]
    of_kind = {p["kind_of"]: p["group_size"] for p in unseen}  # the kinds the five of round 2 were drawn from
    same("round-2: the kinds of the draw are those of round 1", of_kind, {k["position"]: k["group_size"] for k in kinds if k["position"] in of_kind})
    sheet = [json.loads((EVIDENCE / f"2026-12-25-second-round-fixes/{n}-48b.json").read_text(encoding="utf-8")) for n in ("fragen", "antworten")]
    said = [a["wahl"] for a in sheet[1]["answers"].values()]
    today = load(folder, "same-today.json")
    seen = {}
    for name, held in rounds.items():
        found = today["rounds"][name]
        same(f"{name}: the answers compared with today's", sorted([*found["same"], *found["changed"]]), sorted(held["answers"]))
        for state in ("same", "changed"):
            for n in found[state]:
                if seen.setdefault((n, held["answers"][n]["sha256"]), state) != state:
                    raise Wrong(f"same-today.json says both of {n}")
    return {"rounds": rounds, "turned": turned, "kinds": kinds, "places": where, "today": today, "unseen": unseen, "of_kind": of_kind,
            "sheet": {"sentences": sum(bool(q["satz"]) for q in sheet[0]["questions"]), "ja": said.count("ja"), "nein": said.count("nein")}}


# --- the page -------------------------------------------------------------------------------------------


def label(name: str) -> str:
    return LABELS.get(name, name)


def listed(names: list[str]) -> str:
    said = [label(n) for n in names]
    return said[0] if len(said) == 1 else f"{', '.join(said[:-1])} und {said[-1]}" if said else "keine"


def table(head: tuple, rows: list[tuple], numbers: tuple[int, ...] = ()) -> str:
    """A Markdown table; the columns named in ``numbers`` stand to the right."""
    rule = ["---:" if i in numbers else "---" for i in range(len(head))]
    return "\n".join("| " + " | ".join(str(c) for c in row) + " |" for row in (head, rule, *rows))


def share(group: dict, mark: str) -> str:
    return f"{group[mark]} von {group['asked'][mark]}"


def marks_table(answers: dict[str, dict], names: list[str], words: bool = True) -> str:
    shown_as = {"ja": "ja", "nein": "**nein**", None: "Eintrag 28"}
    rows = [(answers[n]["nr"], label(n), *(shown_as[answers[n][m]] for m in MARKS), *([answers[n]["bemerkung"]] if words else [])) for n in names]
    return table(("Nr.", "Antwort", "korrekt", "vollständig", "brauchbar", *(["Seine Worte"] if words else [])), rows, numbers=(0,))


def parts(c: dict) -> dict[str, str]:
    """The counted parts of README.md by the name of their marker."""
    rounds, where, turned = c["rounds"], c["places"], c["turned"]
    one, two, three = (rounds[f"round-{n}"] for n in (1, 2, 3))
    overview = [
        ("24. Dezember, sechs Antworten", rounds["24-december"]["groups"]["all"]),
        ("Runde 1, 20 Antworten", one["groups"]["all"]),
        ("Runde 2, dieselben 20", two["groups"]["again"]),
        ("Runde 2, fünf nie gezeigte", two["groups"]["new"]),
        ("Runde 3, die zehn aus Runde 2", three["groups"]["again"]),
        ("Runde 3, 1374.00 und 4707.20", three["groups"]["changed"]),
        ("Runde 3, fünf nie gezeigte", three["groups"]["new"]),
        ("Runde 3, 1314.00, nie gezeigt", three["groups"]["lowered"]),
    ]
    later: dict[str, list[str]] = {}
    for kind in c["kinds"]:
        new = [("Runde 2", p["position"]) for p in c["unseen"]] + [("Runde 3", p) for p in (*three["names"]["new"], *three["names"]["lowered"])]
        later[kind["position"]] = [f"{p} ({when})" for when, p in new if p in kind["group"]]
    kinds = [
        (
            " und ".join(COLUMNS.get(x, x.removeprefix("text:")) for x in k["changes"]), k["position"],
            "vorher festgelegt" if k["position"] in FIXED else "ausgelost" if k["drawn"] else "die einzige", ", ".join(later[k["position"]]) or "keine", k["group_size"],
        )
        for k in sorted(c["kinds"], key=lambda k: (-k["group_size"], k["position"]))
    ]
    reason = next(iter({a["bemerkung"] for a in two["answers"].values() if a["vollstaendig"] == "nein"}))
    n = {k: len(v) for k, v in where.items()}
    before = tally(two["answers"], three["names"]["again"])
    told = [(title, *(share(g, m) for m in MARKS)) for title, g in overview]
    told[4] = (*told[4][:2], f"{told[4][2]} (in Runde 2: {share(before, 'vollstaendig')})", told[4][3])
    short, second, lookup = ("[25. Dezember, Kurzfassungen](../2026-12-25-short-answers.md)", "[25. Dezember, zweite Korrektur](../2026-12-25-second-round-fixes.md)", "[25. Dezember, Lesehilfen](../2026-12-25-position-lookup.md#the-reading-notes)")
    findings = [
        ("1", "1474.10", "Der Pfeil «1526.00 → 1779.00» täuscht einen Ersatz vor", f"{n['arrow']}; Listen von Nummern gibt es bei {n['lists']}", "Die Nummern werden als Mengen verglichen: 1779.00 ist neu, 1525.00 und 1526.00 bleiben", short),
        ("1", "1474.10", "Der Satz des BAG zur Verrechnung von PlGF fehlt", n["plgf"], "Er steht da, mit der genauen Limitation direkt darunter", short),
        ("1", "1653.00", "Die zweite Fundstelle im Kommentar fehlt", n["index"], "Der redaktionelle Hinweis aus Abschnitt 4.1 steht da", short),
        ("1", "1779.00", "Wesentliche Bedingungen der neuen Position fehlen", n["new_position"], "Limitation, Ausschlüsse und Bemerkungen stehen zuoberst", short),
        ("1", listed([x for x in one["names"]["all"] if one["answers"][x]["brauchbar"] == "nein" and one["answers"][x]["vollstaendig"] == "ja"]), "Was sich ändert, zeigt sich erst im Vergleich langer Texte", n["edition"], "Die neue Ausgabe der «Bonnes Pratiques» steht zuoberst, Korrekturen getrennt davon", short),
        ("1", "Hinweis zu 6299.50", "Warum die Position in der Liste fehlt, steht nur indirekt da", "keine der 174, der Hinweis steht bei der Liste", "Er sagt es direkt", short),
        ("2", listed(three["names"]["again"]), "Zwei Sätze aus Abschnitt 2.3 fehlen", n["two_sentences"], "Beide Sätze stehen da, je mit eigener Quelle", second),
        ("3", "1374.00 und 1314.00", "«den Vorschlag» hat keinen Bezug", n["proposal"], "Lesehilfe neben der Antwort", lookup),
        ("3", "4707.20 und 1314.00", "Das Monitoring betrifft das ganze Paket", f"{n['monitoring']}, dazu ein Paar", "Lesehilfe neben der Antwort", lookup),
        ("3", "6500.56", "«Der Fehler» steht weit weg vom doppelten «und»", n["error"], "Lesehilfe neben der Antwort", lookup),
    ]
    words = {"korrekt": "korrekt", "vollstaendig": "vollständig", "brauchbar": "brauchbar"}
    today = [
        (DAYS[name], len(held["same"]) + len(held["changed"]), len(held["same"]), len(held["changed"]), listed(held["changed"]))
        for name, held in c["today"]["rounds"].items()
    ]
    return {
        "overview": table(("Runde und Gruppe", "korrekt", "vollständig", "brauchbar"), told, numbers=(1, 2, 3)),
        "kinds": table(("Was sich in der Liste ändert", "Antwort in Runde 1", "Wahl", "später aus derselben Art", "Positionen der Art"), kinds, numbers=(4,)),
        "24-december": marks_table(rounds["24-december"]["answers"], rounds["24-december"]["names"]["all"], words=False),
        "round-1": marks_table(one["answers"], one["names"]["all"]),
        "round-2": marks_table(two["answers"], [*two["names"]["again"], *two["names"]["new"]], words=False)
        + f"\n\nBei allen {len(three['names']['again'])} «nein» steht dieselbe Bemerkung: «{reason}»",
        "turned": table(
            ("Dieselben 20 Antworten", "von «nein» zu «ja»", "von «ja» zu «nein»"),
            [(words[m], listed(turned[m]["nein_zu_ja"]), listed(turned[m]["ja_zu_nein"])) for m in MARKS],
        ),
        "round-3": "\n\n".join(
            f"**{title}**\n\n{marks_table(three['answers'], three['names'][group])}"
            for title, group in (
                ("Die zehn, die in Runde 2 unvollständig waren", "again"), ("Zwei mit dreimal «ja», deren Anzeige sich geändert hat", "changed"),
                ("Fünf nie gezeigte aus denselben Positionen", "new"), ("Eine nie gezeigte aus den zehn gesenkten Analysen", "lowered"),
            )
        ),
        "findings": table(("Runde", "Antwort", "Was er fand", "Positionen mit derselben Stelle", "Was daraus wurde", "Nachweis"), findings)
        + f"\n\nDie drei Lesehilfen stehen zusammen bei {n['notes']} Positionen und beim Paar 1368.00 mit 4700.00.",
        "today": table(("Beurteilt", "Antworten", "heute gleich", "seither geändert", "geändert sind"), today, numbers=(1, 2, 3))
        + f"\n\nVerglichen am Stand `{c['today']['commit']}`.",
    }


BLOCK = r"<!-- recount: {} -->\n\n(.*?)\n\n<!-- /recount -->"
LEAD = "«In der zweiten Runde fehlten bei zehn Antworten zwei Sätze des BAG. Nach der Korrektur fand Erhan dort keine Lücke mehr, und auch an sechs neu gezeigten Antworten keinen Mangel.»"


def lead_holds(c: dict) -> bool:
    """The first sentence of the page: ten incomplete in round 2, none of them in round 3, and «ja» three times at the five and at the one never shown."""
    two, three = c["rounds"]["round-2"], c["rounds"]["round-3"]
    ten = [n for n, a in two["answers"].items() if a["vollstaendig"] == "nein"]
    sizes = [len(ten), *(three["groups"][g]["of"] for g in ("new", "lowered"))]
    yes = all(three["groups"][g][m] == three["groups"][g]["of"] for g in ("new", "lowered") for m in MARKS)
    return sizes == [10, 5, 1] and yes and all(three["answers"][n]["vollstaendig"] == "ja" for n in ten)


def phrases(c: dict) -> list[str]:
    """The counted sentences of README.md outside its tables."""
    three, where = c["rounds"]["round-3"], c["places"]
    word = {4: "vier", 12: "zwölf"}
    kinds, sizes = c["kinds"], c["of_kind"]
    new, lowered = (f"{three['groups'][g]['brauchbar']} von {three['groups'][g]['of']}" for g in ("new", "lowered"))
    return [
        f"zwei Gruppen mit eigenem Nenner: {new} und {lowered}",
        f"Dazu kamen {len(kinds)} andere, je eine für jede Art der Änderung unter den übrigen {sum(k['group_size'] for k in kinds)} Positionen",
        f"aus den {word[len(sizes)]} Arten mit zusammen {sum(sizes.values())} Positionen",
        f"{len(three['answers'])} Antworten in {word[len(three['groups'])]} Gruppen",
        f"aus denselben {len(where['two_sentences'])} Positionen wie die zehn",
        f"Die {len(kinds)} Arten sind",
        f"Eine Art mit {max(k['group_size'] for k in kinds)} Positionen",
        f"bei genau den {len(where['two_sentences'])} Positionen, die Fussnote 1",
        f"{c['sheet']['sentences']} Sätze und Fussnoten der zitierten Abschnitte vor",
        f"Er gab {word[c['sheet']['ja']]} frei, lehnte {word[c['sheet']['nein']]} ab",
    ]


def sums(folder: Path) -> str:
    """SHA-256 of every file of the folder but the list itself."""
    files = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file() and p.name != "SHA256SUMS" and "__pycache__" not in p.parts)
    return "".join(f"{hashlib.sha256((folder / f).read_bytes()).hexdigest()}  {f}\n" for f in files)


def differences(folder: Path = FOLDER) -> list[str]:
    """What the page or the list of hashes says otherwise than the exports. An empty list is agreement."""
    try:
        c = counted(folder)
    except Wrong as error:
        return [str(error)]
    page, made = (folder / "README.md").read_text(encoding="utf-8"), parts(c)
    found = re.findall(r"<!-- recount: ([\w-]+) -->", page)
    out = [] if sorted(found) == sorted(made) else [f"README.md has the parts {found}"]
    for name, part in made.items():
        held = re.search(BLOCK.format(re.escape(name)), page, flags=re.DOTALL)
        if held is None or held[1] != part:
            out.append(f"README.md: the part «{name}» differs from the exports")
    if not lead_holds(c) or LEAD not in " ".join(page.split()):
        out.append("README.md: the first sentence does not hold or is not there")
    said = " ".join(page.split())
    out += [f"README.md does not say «{p}»" for p in phrases(c) if p not in said]
    listed_sums = folder / "SHA256SUMS"
    if listed_sums.exists() and listed_sums.read_text(encoding="utf-8") != sums(folder):
        out.append("SHA256SUMS differs from the files")
    return out


def main(argv: list[str]) -> int:
    if argv == ["write"]:
        file = FOLDER / "README.md"
        page = file.read_text(encoding="utf-8")
        for name, part in parts(counted()).items():
            page = re.sub(rf"<!-- recount: {name} -->.*?<!-- /recount -->", lambda _, n=name, p=part: f"<!-- recount: {n} -->\n\n{p}\n\n<!-- /recount -->", page, count=1, flags=re.DOTALL)
        file.write_text(page, encoding="utf-8")
        (FOLDER / "SHA256SUMS").write_text(sums(FOLDER), encoding="utf-8")
    elif argv:
        raise SystemExit(__doc__)
    found = differences()
    print(*found, f"{len(found)} difference(s) between the exports, README.md and SHA256SUMS", sep="\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
