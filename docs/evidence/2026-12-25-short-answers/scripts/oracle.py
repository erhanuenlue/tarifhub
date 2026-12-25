"""Hold every recorded answer against the official files and Erhan's answers, with the standard library alone.

    python3 <this file> <answers.json> <controls.json> <store.db> [--write <results.json>]

It extends the oracle of 24 December 2026 by import and keeps its rule: it imports nothing of the product, so it shares no code
with what it checks, and a difference is reported, never smoothed out. That oracle reads the two workbooks from their XML, both
lists, the amendment and the commentary through pdftotext, and the sentences from the approvals at their spans in the store.
New here, each derived from those files and his sheet of 25 December, never from the product:

* the statements at the top, their order, their cells and what stands with them (``top``);
* the three lines of two lists of position numbers, the one changed item of a cell, the table in its columns, the row of a new
  position (``text``, ``extras``);
* where in a page a statement about the PDF stands: the title in its column, the line of the table of contents;
* the controls of the short statements (``form_control``).

At the end it compares its own expectation with erwartet.json, which was computed outside this repository, and names every
difference. The store is opened read-only and immutable. Run it from the repository root, with the originals in data/raw/.
"""

from __future__ import annotations

import collections
import importlib.util
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("oracle_24_december", FOLDER.parent / "2026-12-24-all-changed-positions" / "scripts" / "oracle.py")
old = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = old
SPEC.loader.exec_module(old)
JAN, JUL, CODE = old.JAN, old.JUL, old.CODE

SINCE = "1. Juli 2026"
EDITORIAL = "Redaktioneller Hinweis des Kommentars"
CONTENTS_NOTE = "Diese Anpassung betrifft nur das Inhaltsverzeichnis im PDF der Liste. Der Vergleich der Excel-Dateien zeigt sie darum nicht."
LEAD = "Genauer steht es in der Analysenliste, Spalte «Limitationen»:"
FILE_TEXTS = {
    "N2": "Das Änderungsdokument des BAG druckt hier noch die alte Angabe SR 11.11. In der Analysenliste per 1. Juli 2026 steht SR 811.11, im PDF und in der Excel-Datei.",
    "N3": "Der Fehler stand nur in der Excel-Datei der Analysenliste. Im PDF per 1. Januar 2026 steht bereits SR 811.11.",
}
QUESTION = {  # the question of the sheet each statement answers
    "reference_edition": "P8", "position_set": "P6", "percent_of_commentary": "P14", "sr_number": "P10", "double_word": "P11",
    "spelling_workbook_only": "P12", "language_workbook_only": "P13", "cumulation_limit": "P15", "new_position_columns": "P4",
}
# what the card of a text that changed in several places may say: which of the two depends on what stands open above it
BOTH_OPEN = "Der Wortlaut unterscheidet sich an mehreren Stellen: beide Fassungen stehen oben ganz"
ONE_ITEM_OPEN = (
    "Der Wortlaut unterscheidet sich an mehreren Stellen: oben steht nur die geänderte Ziffer, der ganze Text beider Fassungen lässt sich dort aufklappen"
)
WRONG, RIGHT = "Hochdurchsatz-sSequenzierung", "Hochdurchsatz-Sequenzierung"
OLD_HEADINGS = dict(old.HEADINGS)
old.HEADINGS.clear()
for role, heading in OLD_HEADINGS.items():  # the new role stands behind the description
    old.HEADINGS[role] = heading
    if role == "beschreibung":
        old.HEADINGS["redaktionell"] = EDITORIAL


def load(name: str) -> dict:
    return json.loads((FOLDER / name).read_text(encoding="utf-8"))


def items(text: str) -> list[tuple[str, str]]:
    """The numbered items of a cell line by line: a line that begins with the next number opens one."""
    out: list[list[str]] = []
    for line in text.split("\n"):
        m = re.match(r"\s*(\d+)\.(?!\d)", line)
        if m and int(m[1]) == len(out) + 1:
            out.append([line])
        elif out:
            out[-1].append(line)
        elif line.strip():
            return []
    return [(str(n), "\n".join(lines).strip()) for n, lines in enumerate(out, 1)]


def one_item(before: str, after: str) -> tuple[str, str, str] | None:
    """The one item that differs between two cells with the same items."""
    a, b = items(before), items(after)
    differ = [(n, x, y) for (n, x), (m, y) in zip(a, b, strict=False) if x.split() != y.split()]
    return differ[0] if len(a) == len(b) > 1 and len(differ) == 1 else None


def exclusions(text: str) -> list[str] | None:
    """The numbers of a cell that says nothing but which positions it may not be combined with; None for any other text."""
    if not text.strip():
        return []
    rest = CODE.sub("#", " ".join(text.split()))
    return CODE.findall(text) if re.fullmatch(r"[Nn]icht kumulierbar mit #(?:(?:, ?| und )#)*\.?", rest) else None


def spoken(codes: list[str]) -> str:
    return " und ".join(filter(None, [", ".join(codes[:-1]), codes[-1]]))


class Oracle(old.Oracle):
    """The files and approvals of 24 December, and what his sheet of 25 December adds."""

    def __init__(self, store: Path) -> None:
        super().__init__(store)
        before = {r["row_id"]: r for r in self.second["rows"]}
        self.second = load("approvals.json")
        self.sheet = load("kurzfassung-fragen.json")
        self.asked = {q["id"]: q for q in self.sheet["questions"]}
        choice = {q: a["wahl"] for q, a in load("kurzfassung-urteil-erhan.json")["answers"].items()}
        self.choice = choice
        self.yes = {q for q, c in choice.items() if c in ("ja", "B", "beide")}
        self.said |= {q: "ja" if q in self.yes else c for q, c in choice.items()}
        self.message = (FOLDER / "kurzfassung-nachricht-erhan.md").read_text(encoding="utf-8")
        # the earlier rows are the ones of that day, but for the later question of the one asked again
        for r in self.second["rows"]:
            if r["row_id"] in before and {k: v for k, v in r.items() if k != "superseded_by"} != {k: v for k, v in before[r["row_id"]].items() if k != "superseded_by"}:
                raise SystemExit(f"{r['row_id']} is not the row of 24 December")
        self.wanted_rows()

    def wanted_rows(self) -> None:
        """The new rows are the sentences he chose at the positions he read, and no other."""
        mine = {(r["question"], r["target"][0], r["text_sha256"]) for r in self.second["rows"] if r["sheet"] == self.sheet["sheet"]}
        wanted = {(q, p, h) for q, a in self.asked.items() if a["satz"] and q in self.yes for p in a["positionen"] for h in a["text_sha256"]}
        if mine != wanted:
            raise SystemExit(f"rows that are not his answers: {sorted(mine ^ wanted)[:4]}")

    # ---- what the top must say ----

    def table(self) -> dict[str, tuple[str, str]]:
        """The commentary's table on page 5, read with its layout: position -> (designation, percentage). A designation
        goes on in the lines below its number, up to a blank line."""
        out: dict[str, tuple[str, str]] = {}
        lines, current = self.commentary.layout[4].splitlines(), None
        for line in lines[next(i for i, x in enumerate(lines) if "Kürzung um" in x) + 1 :]:
            m = re.match(r"\s*(\S.*?)\s{2,}(\d{4}\.\d{2})\s+(\d+)\s*$", line)
            if m:
                current = m[2]
                out[current] = (m[1], m[3])
            elif not line.strip():
                current = None
            elif current:
                name = out[current][0]
                out[current] = (name[:-1] + line.strip() if name.endswith("-") else f"{name} {line.strip()}", out[current][1])
            elif "Die Gründe" in line:
                break
        return out

    def edition(self, item: str, later: str) -> tuple[bool, bool] | None:
        """Whether an item changed from the edition of 2014 to chapters 4 to 8 of version 2 and nothing else but the one
        spelling: (conditional, spelling corrected), or None. Told by undoing the change."""
        undone = " ".join(later.split()).replace("den Kapiteln 4 bis 8 der „Bonnes Pratiques“, der", "den Kapiteln 4 bis 8 der „Bonnes Pratiques“ der")
        month = "von Dezember 2014" if "von Dezember 2014" in item else "vom Dezember 2014"
        undone = undone.replace("den Kapiteln 4 bis 8 der „Bonnes Pratiques“ der", f"den „Bonnes Pratiques“ {month} der").replace(", Version 2 vom Januar 2026, durchgeführt", " durchgeführt")
        if "Kapiteln 4 bis 8" not in later or "Version 2 vom Januar 2026" not in later:
            return None
        plain = " ".join(item.split())
        if plain == undone:
            return "Bei Durchführung" in plain, False
        return ("Bei Durchführung" in plain, True) if plain.replace(WRONG, RIGHT) == undone else None

    def top(self, position: str) -> list[dict]:
        """The statements of the approved forms this position must show, in their order: tariff, substance, corrections,
        workbook alone. ``changes`` are read from the two workbooks."""
        changes, may = self.changes(position), lambda form: position in self.asked[QUESTION[form]]["positionen"]
        dated = {c["field"] for r in self.approved([position]) if r["role"] == "inkrafttreten" for c in r["changes"]}
        out: list[tuple[int, dict]] = []

        def add(rank: int, form: str, field: str | None, **told: object) -> None:
            if may(form):
                out.append((rank, {"form": form, "column": field and field[5:], **told}))

        if "added" in changes:
            row = self.jul.rows[position]
            for column, heading in (("Limitationen", "Limitation"), ("Kumulierbarkeit", "Kumulierbarkeit"), ("Bemerkungen", "Bemerkungen")):
                if row[column][1].strip():
                    add(1, "new_position_columns", f"text:{column}", heading=heading, text=row[column][1], cells=[row[column][0]])
        if "tax_points" in changes and position in self.table():
            before, after, *_ = changes["tax_points"]
            percent = self.table()[position][1]
            exact = before - before * Decimal(percent) / 100
            if exact.quantize(Decimal("0.1"), ROUND_HALF_UP) == after:
                plain = f"{exact.normalize():f}"
                rounded = "" if exact == after else f", auf eine Dezimalstelle gerundet {after.normalize():f}"
                add(0, "percent_of_commentary", None, text=f"Der BAG-Kommentar nennt eine Kürzung um {percent} %. Das ergibt {plain} Taxpunkte{rounded}.", cells=[])
        for field, (before, after, old_cell, new_cell) in changes.items():
            if not field.startswith("text:"):
                continue
            column, item = field[5:], one_item(before, after)
            whole = item or (None, before, after)
            cells = [old_cell, new_cell]
            date = field in dated
            if column == "Bemerkungen" and "Bonnes Pratiques" in before and date:
                found = self.edition(whole[1], whole[2])
                if found:
                    place = f"Bemerkungen, Ziffer {item[0]}" if item else "Bemerkungen"
                    only = " für die Hochdurchsatz-Sequenzierung" if found[0] else ""
                    add(1, "reference_edition", field, text=f"Geänderter Verweis auf die «Bonnes Pratiques»{only} ab dem {SINCE} ({place})",
                        before="Dezember 2014", after="Version 2 vom Januar 2026, Kapitel 4 bis 8", cells=cells)
                    if found[1]:
                        add(3, "spelling_workbook_only", field, cells=cells, text=(
                            f"Der Schreibfehler in Ziffer {item[0]} der Bemerkungen wurde nur in der Excel-Datei korrigiert. Dort steht neu «{RIGHT}» statt "
                            f"«{WRONG}». Im PDF per 1. Januar 2026 stand es schon richtig."))
            if column == "Limitationen" and item and date:
                if item[1].replace("SR 11.11)", "SR 811.11)") == item[2]:
                    note = next((q for q in ("N2", "N3") for n in self.notices(position) if n["question"] == q), None)
                    add(2, "sr_number", field, cells=cells, note=note, text=(
                        f"Redaktionelle Korrektur: Ab dem {SINCE} steht in Ziffer {item[0]} der Limitationen die richtige Nummer des Medizinalberufegesetzes, "
                        "SR 811.11 statt SR 11.11."))
                if item[1].replace("und und", "und", 1) == item[2]:
                    add(2, "double_word", field, cells=cells, text=f"Redaktionelle Korrektur: Ab dem {SINCE} ist in Ziffer {item[0]} der Limitationen das doppelte «und» entfernt.")
            if column == "Limitationen" and not before.strip() and date:
                add(1, "position_set", field, cells=cells, heading=f"Neue Limitation ab dem {SINCE}", text=after)
            if column == "Kumulierbarkeit" and date:
                was, now = exclusions(before), exclusions(after)
                if was is not None and now is not None and set(now) > set(was):
                    rest = f"Unverändert nicht kumulierbar mit {spoken([n for n in now if n in was])}." if was else "Vorher stand in der Spalte «Kumulierbarkeit» nichts."
                    add(1, "position_set", field, cells=cells, text=f"Ab dem {SINCE} neu nicht kumulierbar mit {spoken([n for n in now if n not in was])}. {rest}")
                a, b = (re.fullmatch(r"Kumulierbar mit (\S+) bis maximal (\d+) Taxpunkte pro Tag", " ".join(t.split())) for t in (before, after))
                if a and b and a[1] == b[1] and int(b[2]) < int(a[2]):
                    add(1, "cumulation_limit", field, cells=cells, text=(
                        f"Ab dem {SINCE} ist {position} mit {a[1]} noch bis maximal {b[2]} Taxpunkte pro Tag kumulierbar, bisher bis maximal {a[2]}."))
            if (before.strip(), after.strip()) == ("Oui", "Ja"):
                add(3, "language_workbook_only", field, cells=cells, text=(
                    f"In der Excel-Spalte «{column}» steht ab {SINCE} «Ja» statt «Oui». Die Bedeutung bleibt gleich. Im PDF ist das Fachgebiet in beiden "
                    "Fassungen aufgeführt."))
        return [told for _, told in sorted(out, key=lambda x: x[0])]

    # ---- what the PDFs print ----

    def spelled_right(self, position: str) -> int | None:
        """The page of the January list on which the position's own sheet spells the word right, and nowhere wrong."""
        start, _, text = self.sheets[("full_list_pdf", JAN)][position]
        pdf = self.files[("full_list_pdf", JAN)]
        page = re.sub(r"-\n", "-", pdf.page(start))
        return start if RIGHT in page and WRONG not in page and WRONG not in text else None

    def in_column(self, edition: str, position: str) -> tuple[int, int] | None:
        """The page, and which printing of the title on it, stands under «Ärzte oder Ärztinnen mit bestimmten
        Weiterbildungstiteln»: told by the boxes of the words, not by their order."""
        page = self.sheets[("full_list_pdf", edition)][position][0]
        pdf = self.files[("full_list_pdf", edition)]
        words = [(w, *map(float, (x0, y0, x1))) for x0, y0, x1, w in re.findall(
            r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="[\d.]+">(.*?)</word>', pdf._run("-bbox", "-f", str(page), "-l", str(page)))]
        head = [w for w in words if w[0] in ("Weiterbildungstiteln", "bestimmten")]
        title = [i for i in range(len(words) - 2) if [w[0] for w in words[i : i + 3]] == ["Gynäkologie", "und", "Geburtshilfe"]]
        if not head:
            return None
        left, right, below = min(w[1] for w in head) - 30, max(w[3] for w in head) + 30, max(w[2] for w in head)
        under = [n for n, i in enumerate(title) if words[i][2] > below and left <= words[i][1] and words[i][3] <= right]
        return (page, under[0]) if len(under) == 1 else None

    def contents_line(self, edition: str, position: str) -> tuple[int, str]:
        """The line of a position in the table of contents, read from the page's layout: every text between the number above
        and the one below it."""
        pdf = self.files[("full_list_pdf", edition)]
        page = next(i for i, p in enumerate(pdf.layout, 1) if re.search(rf"^\s*{re.escape(position)}", p, re.M) and "Analysentechnik" not in p)
        lines = pdf.layout[page - 1].splitlines()
        at = next(i for i, line in enumerate(lines) if line.strip().startswith(position))
        numbered = [i for i, line in enumerate(lines) if re.match(r"\s*\d{4}\.\d{2}", line)]
        above, below = max((i for i in numbered if i < at), default=-1), min((i for i in numbered if i > at), default=len(lines))
        block = [line for line in lines[above + 1 : below] if line.strip()]
        return page, " ".join(w for line in block for w in re.sub(rf"^\s*{re.escape(position)}", "", line).split())


class Checked(old.Checked):
    """One answer against the oracle, the short statements included."""

    def __init__(self, oracle: Oracle, question: str, answer: dict) -> None:
        super().__init__(oracle, question, answer)
        self.top = {p: oracle.top(p) for p in self.asked}

    def run(self) -> Checked:
        """As before, and what stands with the new sentences."""
        super().run()
        for block in self.answer["positions"]:
            self.extras(block["position"], block["elements"])
        return self

    # ---- the elements ----

    def position(self, position: str, elements: list[dict]) -> None:
        """As before; the sentence that is approved only with the limitation stands under the card of that text."""
        tied = [i for i, e in enumerate(elements) if e.get("list_text")]
        for i in tied:
            above = elements[i - 1]
            self.expect("a sentence with an official text stands under its card", ("text", elements[i]["list_text"]["column"]), (above["kind"], above.get("column")))
        rest = [e for i, e in enumerate(elements) if i not in tied]
        super().position(position, rest)

    def sentences(self, target: list[str], elements: list[dict], changes: dict) -> None:
        """The approved sentences, the one that stands under its card included."""
        whole = next((b["elements"] for b in self.answer["positions"] if [b["position"]] == target), elements)
        super().sentences(target, whole if len(target) == 1 else elements, changes)

    def wording(self, name: str, row: dict, parts: list[str], card: dict) -> None:
        """The quote as he read it on the third sheet, or as before."""
        asked = self.o.asked.get(row.get("question"))
        if asked is None:
            return super().wording(name, row, parts, card)
        self.expect(f"{name}: wording as on the sheet", True, card["text"] in [k["t"] for c in asked["karten"] for k in c["z"] if k["a"] == "zitat"])
        self.expect(f"{name}: wording", re.sub(r"[\s-]", "", "".join(parts)), re.sub(r"[\s…-]", "", card["text"]))

    def text(self, card: dict, change: tuple | None) -> None:
        """A text card: as before, and the three lines of two lists, or the one item that differs."""
        if change is None:
            return
        before, after, *_ = change
        was, now, d = exclusions(before), exclusions(after), card["difference"]
        if was is not None and now is not None and (was or now) and CODE.search(before + after):
            sets = d.get("sets") or {}
            wanted = {"heading": "Nicht kumulierbar mit", "added": [n for n in now if n not in was], "kept": [n for n in now if n in was], "removed": [n for n in was if n not in now]}
            self.expect("the sets of two lists", wanted, sets)
            self.expect("the sets are the whole difference", ("sets", [], None), (d["state"], d["runs"], d["text"]))
            self.expect("the wording of the lists", (before, after), (card["from_text"], card["to_text"]))
            cells = [c for s in card["sources"] if s["mode"] == "cells" for c in s["cells"]]
            self.expect("the cells of the lists", [*change[2:], *change[2:]], [card["from_cell"], card["to_cell"], *cells])
            self.statement("text", card["column"], card["sources"])
        else:
            self.expect("no set is claimed of another text", None, d.get("sets"))
            super().text(card, change)
        self.expect("no two numbers in the changed words", [], [r for r in d["runs"] if CODE.search(r["before"] + r["after"])])
        item = one_item(before, after)
        self.expect("the one changed item", item and dict(zip(("number", "before", "after"), item, strict=True)), card.get("item"))
        if d["state"].startswith("several"):
            self.expect("the statement says which texts stand open", ONE_ITEM_OPEN if item else BOTH_OPEN, d["text"])

    def rest(self, notices: list[dict], where: str, changes: dict) -> None:
        """The notices, as before; a note about the files that stands with its statement at the top is looked for there."""
        moved = [s for s in self.answer["overview"]["statements"] if s.get("note") and s["positions"] == [where]]
        several = len(changes) > 1
        back = [{"kind": "notice", "code": s["note"]["code"], "text": s["note"]["text"], "heading": old.NOTE_HEADING, "sources": s["note"]["sources"],
                 "column": "Limitationen" if several else None} for s in moved]
        super().rest([*notices, *back], where, changes)

    def extras(self, position: str, elements: list[dict]) -> None:
        """What stands with a sentence, the table in its columns, and the row of a new position."""
        o = self.o
        for e in elements:
            if e["kind"] == "commentary":
                question = e["approval"].split(":")[1].split("-")[0]
                official, note, table = e.get("list_text"), e.get("note"), e.get("table")
                self.expect(f"{question}: what stands with it", {"P5": (True, False), "P7": (False, True)}.get(question, (False, False)), (bool(official), bool(note)))
                if official:
                    cell, text = o.jul.rows[position]["Limitationen"]
                    self.expect("the limitation below the sentence", (LEAD, text, [cell], JUL), (official["lead"], official["text"], official["source"]["cells"], official["source"]["edition"]))
                    self.statement("limitation below a sentence", official["text"], [official["source"]])
                if note:
                    self.contents(position, note)
                self.expect(f"{question}: a table", position in o.table() and question == "F12", bool(table))
                if table:
                    name, percent = o.table()[position]
                    self.expect("the table's columns", (["Bezeichnung", "Pos.-Nr.", "Kürzung um (in %)"], [name, position, percent]), (table["head"], table["row"]))
                    self.expect("rows left out", list(o.table()).index(position) > 0, table["left_out"])
            if e["kind"] == "new":
                at_top = {s["column"] for s in self.answer["overview"]["statements"] if s["form"] == "new_position_columns"}
                filled = {c: held for c, held in o.jul.rows[position].items() if held[1].strip()}
                self.expect("every filled cell of the new row, and no other", sorted((c, *held) for c, held in filled.items() if c not in at_top),
                            sorted((c["column"], c["cell"], c["text"]) for c in e.get("cells", [])))
                self.expect("what a new position comes with", at_top, {"Limitationen", "Kumulierbarkeit", "Bemerkungen"} & set(filled))
                for c in e.get("cells", []):
                    self.expect("a cell opens at itself", ([c["cell"]], JUL), (c["source"]["cells"], c["source"]["edition"]))
                    self.statement(f"row of a new position, {c['column']}", c["text"], [c["source"]])

    def contents(self, position: str, note: dict) -> None:
        """The editorial note: each list's own line of the table of contents, and one designation in both workbooks."""
        o = self.o
        self.expect("the note on the contents", CONTENTS_NOTE, note["text"])
        lines = {e: o.contents_line(e, position) for e in (JAN, JUL)}
        self.expect("the lines of the contents differ", True, lines[JAN][1] != lines[JUL][1])
        names = [book.rows[position]["Bezeichnung"] for book in (o.jan, o.jul)]
        self.expect("one designation in both workbooks", True, names[0] == names[1])
        wanted = [("full_list_pdf", e, page, line) for e, (page, line) in lines.items()] + [("full_list_xlsx", e, None, n[0]) for e, n in zip((JAN, JUL), names, strict=True)]
        self.expect("its places", wanted, [(s["kind"], s["edition"], s["page"], s["find"][0] if s["find"] else s["cells"][0]) for s in note["sources"]])
        self.statement("note on the table of contents", note["text"], note["sources"])

    # ---- the top ----

    def overview(self, blocks: dict[str, list[dict]]) -> None:
        """The statements of the approved forms, each with its words, cells, places and what restricts it; the others as before,
        where a change is no form."""
        top = self.answer["overview"]
        mine = [s for s in top["statements"] if s["form"] in QUESTION]
        wanted = [(p, t) for p in blocks for t in self.top[p]]
        keys = ("form", "column", "heading", "text", "before", "after")
        self.expect("the short statements", [(p, *(t.get(k) for k in keys)) for p, t in wanted], [(s["positions"][0], *(s.get(k) for k in keys)) for s in mine])
        for (position, told), s in zip(wanted, mine, strict=False):
            self.short(position, told, s)
        covered = {(p, t["column"]) for p, t in wanted if t["form"] not in ("percent_of_commentary", "spelling_workbook_only", "new_position_columns")}
        rest = [s for s in top["statements"] if s["form"] not in QUESTION]
        self.expect("no general sentence beside a form", [], [s["text"] for s in rest if s["form"] == "text_changed" and any(
            p == s["positions"][0] and f"«{c}»" in s["text"] for p, c in covered)])
        # the others, against the old comparison: without the changes the forms already say
        self.answer = {**self.answer, "overview": {**top, "statements": rest}}
        super().overview({p: [e for e in elements if not (e["kind"] == "text" and (p, e["column"]) in covered)] for p, elements in blocks.items()})
        self.answer = {**self.answer, "overview": top}
        for position in blocks:
            own = [s for s in top["statements"] if s["positions"] == [position]]
            rank = {"sr_number": 2, "double_word": 2, "spelling_workbook_only": 3, "language_workbook_only": 3}
            order = [0 if s["form"].startswith("value") or s["form"] == "percent_of_commentary" else rank.get(s["form"], 1) for s in own if s["form"] not in ("offset", "total", "evaluation")]
            self.expect("the order at the top", sorted(order), order)

    def short(self, position: str, told: dict, s: dict) -> None:
        """One statement: marked as computed or not, its cells, and what it says of a PDF read there again."""
        o, form = self.o, told["form"]
        self.expect(f"{form}: says that it is computed", None if told.get("heading") else "berechnet", s["label"])
        self.expect(f"{form}: its cells", told["cells"], [c for x in s["sources"] if x["mode"] == "cells" for c in x["cells"]])
        self.expect(f"{form}: its approval", QUESTION[form], s["form_approval"].split(":")[1].split("-")[0])
        entry = [f for f in o.second["forms"] if f["question"] == QUESTION[form] and f["status"] == "approved"]
        self.expect(f"{form}: approved for this position", [True], [position in f["positions"] and f"{f['sheet']}:{f['form_id']}" == s["form_approval"] for f in entry])
        self.statement(f"overview, {form}", s["text"], s["sources"])
        printed = [(x["edition"], x["page"], x["find"][0], x["occurrence"]) for x in s["sources"] if x["kind"] == "full_list_pdf" and x["mode"] == "text"]
        if form == "spelling_workbook_only":
            self.expect("the January list spells it right there", [(JAN, o.spelled_right(position), f"mittels {RIGHT}", 0)], printed)
        elif form == "language_workbook_only":
            self.expect("both lists name the title in its column", [(e, page, "Gynäkologie und Geburtshilfe", n) for e in (JAN, JUL) for page, n in [o.in_column(e, position) or (None, None)]], printed)
        else:
            self.expect(f"{form}: speaks of no page of the list", [], printed)
        note = s.get("note")
        self.expect(f"{form}: the note that restricts it", FILE_TEXTS.get(told.get("note")), note and note["text"])
        if note:
            self.files_note(told["note"], position, note["sources"])


# ---- the whole run --------------------------------------------------------------------------------------------


def form_control(c: dict, before: dict, o: Oracle) -> dict:
    """One control of a short statement: it is gone, it was there before, what stands instead is today's general sentence or
    nothing, and nothing new has come."""
    def stated(answer: dict) -> set[tuple]:
        top = {(s["form"], s.get("column"), s["text"]) for s in answer["overview"]["statements"]}
        return top | {(e["form"], None, e["text"]) for b in answer["positions"] for e in b["elements"] if e.get("form")}
    was, now = stated(before), stated(c["after"])
    same = lambda s: s[0] == c["form"] and (not c.get("column") or s[1] in (None, c["column"]))  # noqa: E731
    general = re.compile(r"(?:Ab dem 1\. Juli 2026 ändert sich der Text|Der Text ändert sich) in der Spalte «[^»]+»(?:\.|: «[^»]+» wird durch «[^»]+» ersetzt\.)")
    new = now - was
    paired = [s[2] for s in new if re.search(r"\d{4}\.\d{2}» wird durch «\d{4}\.\d{2}", s[2])]
    return {
        "control": c["control"], "position": c["position"], "form": c["form"], "instead": sorted(s[2] for s in new),
        "fails_closed": any(map(same, was)) and not any(map(same, now)) and all(s[0] == "text_changed" and general.fullmatch(s[2]) for s in new) and not paired,
    }


def second_opinion(o: Oracle, positions: list[str]) -> dict:
    """This oracle's expectation beside the one computed outside the repository, position by position."""
    theirs, differences = load("erwartet.json"), []
    for p in sorted(set(positions) | set(theirs["positions"])):
        mine = [{"form": t["form"], "text": t["text"], "heading": t.get("heading"), "before": t.get("before"), "after": t.get("after"),
                 "note": {"N2": "amendment_prints_old", "N3": "workbook_only"}.get(t.get("note"))} for t in o.top(p)]
        its = [{"form": t["form"], "text": t["text"], "heading": t.get("label") or (t["column"] if t["form"] == "new_position_columns" else None), "before": t.get("before"),
                "after": t.get("after"), "note": t.get("note")} for t in theirs["positions"].get(p, {}).get("top", [])]
        if sorted(mine, key=str) != sorted(its, key=str):
            differences.append({"position": p, "this oracle": mine, "erwartet.json": its})
        rows = {r["question"] for r in o.approved([p]) if r.get("sheet") == o.sheet["sheet"]}
        if rows != set(theirs["positions"].get(p, {}).get("sentences", [])):
            differences.append({"position": p, "sentences": sorted(rows)})
        for c in theirs["positions"].get(p, {}).get("changes", []):
            if isinstance(c, dict) and c["field"].startswith("text:"):
                before, after, *cells = o.changes(p)[c["field"]]
                item = one_item(before, after)
                hashes = [old.sha(t) if t else None for t in (before, after)]
                if (cells, hashes, item and item[0]) != ([c["from_cell"], c["to_cell"]], [c["before_sha256"], c["after_sha256"]], c.get("item")):
                    differences.append({"position": p, "field": c["field"]})
    return {"positions": len(theirs["positions"]), "differences": differences}


def passages_are_the_pdf(o: Oracle) -> dict:
    """Every number of a position that the commentary's PDF prints from its first section on stands as often in the stored
    passages: what the coverage check walks through is the whole text. The passages leave out the commentary's own table of
    contents on page 2, which repeats the section titles."""
    pages = {n: CODE.findall(p) for n, p in enumerate(o.commentary.pages, 1)}
    contents = next(n for n, p in enumerate(o.commentary.pages, 1) if p.strip().startswith("Inhaltsverzeichnis"))
    pdf = collections.Counter(c for n, codes in pages.items() if n != contents for c in codes)
    sha = o.sha[("commentary_pdf", JUL)]
    stored = collections.Counter(n for (document, _), held in o.passages.items() if document == sha for n in CODE.findall(held["text"]))
    return {"numbers in the PDF": sum(pdf.values()), "in the passages": sum(stored.values()), "differ": sorted(n for n in pdf | stored if pdf[n] != stored[n]),
            "in its table of contents": {"page": contents, "numbers": len(pages[contents])}}


def with_notes_below(answer: dict) -> dict:
    """The answer with a note about the files where the controls of 24 December look for it: in the block of its position."""
    out = json.loads(json.dumps(answer))
    for s in (out["overview"] or {"statements": []})["statements"]:
        if s.get("note"):
            (block,) = [b for b in out["positions"] if b["position"] == s["positions"][0]]
            block["elements"].append({"kind": "notice", "code": s["note"]["code"], "heading": old.NOTE_HEADING})
    return out


def main(argv: list[str]) -> int:
    """Check the recordings and print or write the results; fails on any difference."""
    recorded, controls = (json.loads(Path(name).read_text(encoding="utf-8")) for name in argv[:2])
    o = Oracle(Path(argv[2]))
    answers, listed = recorded["answers"], [p["code"] for g in recorded["questions"]["groups"] for p in g["positions"]]
    changed = {p for p in o.jul.rows if o.changes(p)} | set(o.jan.rows) - set(o.jul.rows)
    checked = {q: Checked(o, q, a).run() for q, a in answers.items()}
    single = {q: c for q, c in checked.items() if "+" not in q}
    note = recorded["questions"]["note"]
    noted = old.Checked(o, "1779.00", answers["1779.00"])
    noted.files_note("N4", "6299.50", note["sources"])
    noted.expect("the note's wording", o.asked["P16"]["karten"][0]["z"][0]["t"], note["text"])
    noted.expect("how many changes it names", len(changed), int(re.search(r"den (\d+) Änderungen", note["text"])[1]))
    noted.statement("note at the list", note["text"], note["sources"])
    per_form = collections.Counter(s["form"] for q in single for s in answers[q]["overview"]["statements"] if s["form"] in QUESTION)
    second = second_opinion(o, list(single))
    places = sum((c.places for c in [*checked.values(), noted]), collections.Counter())
    body = {
        "comparison": old.COMPARISON,
        "agree": {"of the changed positions": f"{sum(not c.problems for c in single.values())} of {len(single)}",
                  "of the pairs": f"{sum(not c.problems for q, c in checked.items() if '+' in q)} of 2", "the note at the list": not noted.problems},
        "differences": {q: c.problems for q, c in [*checked.items(), ("the note at the list", noted)] if c.problems},
        "changed_positions": {"in the workbooks": len(changed), "asked": len(single), "listed on the page": len(listed), "the same": changed == set(single) == set(listed)},
        "second_opinion": second,
        "statements_by_form": dict(sorted(per_form.items())),
        "conditional_rules": sum("für die Hochdurchsatz-Sequenzierung" in s["text"] for q in single for s in answers[q]["overview"]["statements"]),
        "approved_sentences_shown": sum(len(o.approved([q])) for q in single),
        "statements": {"with a page or cell": places["with a page or cell"], "without: says that something is absent": places["without: says that something is absent"]},
        "commentary_passages": passages_are_the_pdf(o),
        "simple_search": old.search_counts(o, answers),
        "controls_of_24_december": [old.control(o, {**c, "after": with_notes_below(c["after"])}, with_notes_below(answers[c["position"]])) for c in controls["controls"]],
        "controls_of_the_statements": [form_control(c, answers[c["position"]], o) for c in controls["form_controls"]],
        "positions": {q: c.shown for q, c in checked.items()},
    }
    ok = (
        not body["differences"] and body["changed_positions"]["the same"] and not second["differences"] and not body["commentary_passages"]["differ"]
        and not body["simple_search"]["differences"] and all(c["fails_closed"] for k in ("controls_of_24_december", "controls_of_the_statements") for c in body[k])
    )
    if "--write" in argv:
        text = "{\n" + ",\n".join(f" {json.dumps(k)}: {json.dumps(v, ensure_ascii=False, indent=1) if k != 'positions' else old.rows_of(v)}" for k, v in body.items()) + "\n}\n"
        Path(argv[argv.index("--write") + 1]).write_text(text, encoding="utf-8")
    print(json.dumps({k: v if not k.startswith("controls") else f"{sum(c['fails_closed'] for c in v)} of {len(v)} fail closed" for k, v in body.items() if k != "positions"}, ensure_ascii=False, indent=1))
    for k in ("controls_of_24_december", "controls_of_the_statements"):
        for c in body[k]:
            if not c["fails_closed"]:
                print("DOES NOT FAIL CLOSED:", json.dumps(c, ensure_ascii=False)[:600])
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
