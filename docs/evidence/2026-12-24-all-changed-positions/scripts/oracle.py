"""Hold every recorded answer against the official files and Erhan's answers, with the standard library alone.

    python3 <this file> <answers.json> <store.db> [--write <results.json>]

It imports nothing of the repository, so it shares no code with what it checks. It reads
* the numbers and texts of every position from the two workbooks (their XML) and the two lists as PDF,
* the approved sentences from the two approvals files, their wording from the passages of the store at the
  approved spans, held to the approved hashes, and from the sheets he answered,
* each place an answer names: the PDF page through pdftotext, the workbook cell through its XML.
From these it writes down what each answer must show, and compares. A difference is reported, never smoothed out.

The store is opened read-only and immutable. Run it from the repository root, with the originals in data/raw/.
"""

from __future__ import annotations

import collections
import difflib
import hashlib
import io
import json
import re
import sqlite3
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
REPO = FOLDER.parents[2]
JAN, JUL = "2026-01-01", "2026-07-01"
COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"
CODE = re.compile(r"(?<![\d.])\d{4}\.\d{2}(?![\d.]*\d)")
PREPARED = ["4700.00", "1368.00", "1012.00", "1745.00"]
MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RELS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
HEADINGS = {
    "grund": "Grund der Änderung", "beschreibung": "So beschreibt der Kommentar die Änderung", "inkrafttreten": "Inkrafttreten",
    "folge": "Folge und weiteres Vorgehen laut Kommentar", "zusammenhang": "Zusammenhang der beiden Positionen",
    "vorgeschichte": "Vorgeschichte laut Kommentar, kein aktueller Entscheid",
}
ABSENCE = {
    "no_history": "Keine freigegebene Vorgeschichte vorhanden",
    "no_in_force": "Kein Inkrafttreten für diese Änderung freigegeben",
    "not_named": "Der Kommentar des BAG zum 1. Juli 2026 nennt diese Position nicht und erklärt diese Änderung nicht.",
}
NOTE_HEADING = "Hinweis zu den Dateien des BAG"
# a column in which the workbook says when it last touched a row: no content of the position, so no change the
# answers speak of. What it says beside them is counted apart (``date_column``)
TOUCHED = "letzte Änderung (Datum)"
FILE_NOTES = {  # what each note says the files print: (kind, edition, reference)
    "N2": [("amendment_pdf", JUL, "11.11"), ("full_list_pdf", JUL, "811.11"), ("full_list_xlsx", JUL, "811.11")],
    "N3": [("full_list_xlsx", JAN, "11.11"), ("full_list_pdf", JAN, "811.11")],
    "N4": [("full_list_pdf", JAN, "11.11"), ("full_list_pdf", JUL, "811.11"), ("full_list_xlsx", JAN, "811.11"), ("full_list_xlsx", JUL, "811.11")],
}


def load(name: str) -> dict:
    return json.loads((FOLDER / name).read_text(encoding="utf-8"))


def sha(data: bytes | str) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


# ---- the official files ---------------------------------------------------------------------------------


class Workbook:
    """The German sheet of one list workbook: every row by its position, each cell as its XML holds it."""

    def __init__(self, data: bytes) -> None:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            shared = ["".join(t.text or "" for t in si.iter(f"{MAIN}t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{MAIN}si")]
            sheet = next(s for s in ET.fromstring(z.read("xl/workbook.xml")).iter(f"{MAIN}sheet") if s.get("name") == "Deutsch")
            target = next(r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")) if r.get("Id") == sheet.get(f"{RELS}id"))
            rows = ET.fromstring(z.read("xl/" + target.removeprefix("/xl/"))).iter(f"{MAIN}row")
            self.columns: dict[str, str] = {}  # letter -> name
            self.rows: dict[str, dict[str, tuple[str, str]]] = {}  # position -> column -> (cell, text; "" for an empty one)
            for r in rows:
                cells = {re.sub(r"\d", "", c.get("r")): (c.get("r"), self._text(c, shared)) for c in r.iter(f"{MAIN}c")}
                if not self.columns:
                    names = {letter: " ".join(text.split()) for letter, (_, text) in cells.items()}
                    if "Pos.-Nr." in names.values():
                        self.columns = {letter: name for letter, name in names.items() if name}
                    continue
                held = {self.columns[letter]: cell for letter, cell in cells.items() if letter in self.columns}
                number = held.get("Pos.-Nr.", ("", ""))[1]
                if re.fullmatch(r"\d{4}(\.\d+)?", number):  # 1281.10 may stand there as 1281.0999999999999
                    self.rows[f"{Decimal(number):.2f}"] = held

    @staticmethod
    def _text(c: ET.Element, shared: list[str]) -> str:
        value = c.find(f"{MAIN}v")
        if value is None or value.text is None:
            return "".join(t.text or "" for t in c.iter(f"{MAIN}t"))
        return shared[int(value.text)] if c.get("t") == "s" else value.text

    def points(self, position: str) -> Decimal:
        """The tax points, a binary fraction of the file read to two decimals."""
        return Decimal(self.rows[position]["TP"][1]).quantize(Decimal("0.01"))


class Pdf:
    """A PDF's pages as poppler prints them: in reading order, with the layout, and with the boxes of a page."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.pages = self._run().split("\f")
        self._layout: list[str] | None = None

    def _run(self, *options: str) -> str:
        done = subprocess.run(["pdftotext", *options, "-", "-"], input=self.data, capture_output=True, check=True, timeout=120)
        return done.stdout.decode("utf-8")

    @property
    def layout(self) -> list[str]:
        """The pages with their layout: a position's number and tax points stand on one line."""
        if self._layout is None:
            self._layout = self._run("-layout").split("\f")
        return self._layout

    def page(self, number: int) -> str:
        """One page's text in reading order."""
        return self.pages[number - 1]

    def boxes(self, number: int) -> list[tuple[str, float]]:
        """The words of a page with their heights: a footnote call is printed smaller than its line."""
        found = re.findall(r'yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">(.*?)</word>', self._run("-bbox", "-f", str(number), "-l", str(number)))
        return [(word, float(low) - float(high)) for high, low, word in found]


HEAD = re.compile(r"^ {0,6}(\d{4}\.\d{2}) +(\d+(?:\.\d+)?)((?: +\d+(?:\.\d+)?)?)(?= |$)", re.M)


def sheets(pdf: Pdf) -> dict[str, tuple[int, list[str], str]]:
    """Per position the page its own sheet starts on, the tax points printed beside its number, and the sheet's
    whole text: up to the next sheet, without the running header, the page number and blank lines."""
    out: dict[str, tuple[int, list[str], str]] = {}
    current = None
    for number, page in enumerate(pdf.layout, 1):
        heads = list(HEAD.finditer(page))
        if len(heads) == 1 and "Analysentechnik" in page:
            code, first, second = heads[0].groups()
            current = code
            out[code] = (number, [first, *second.split()], "")
        elif "Pos. Nr." in page or re.search(r"^ {0,12}\d+(\.\d+)* +Kapitel|^ {0,3}Kapitel \d", page, re.M):
            current = None  # a table of contents, or a chapter's own page
        if current:
            lines = [x for x in page.splitlines() if x.strip() and "Krankenpflege-Leistungsverordnung KLV" not in x and not re.fullmatch(r"\s*(Seite )?\d+( von \d+)?\s*", x)]
            page_no, points, text = out[current]
            out[current] = (page_no, points, " ".join(f"{text} {' '.join(lines)}".split()))
    return out


def files() -> dict[tuple[str, str], tuple[str, bytes]]:
    """(kind, edition) -> (SHA-256, bytes) of the manifest's documents, each held to its SHA-256."""
    manifest = json.loads((REPO / "data" / "manifests" / "bag-al.json").read_text(encoding="utf-8"))
    out = {}
    for edition in manifest["editions"]:
        date = edition.get("effective_date")
        if date not in (JAN, JUL):
            continue
        for d in edition["documents"]:
            data = (REPO / d["path"]).read_bytes()
            if sha(data) != d["sha256"]:
                raise SystemExit(f"{d['path']} is not the file the manifest names")
            out[(d["kind"], date)] = (d["sha256"], data)
    return out


def pattern(text: str) -> re.Pattern:
    """The words of a statement as a page may print them: a word broken at a line's end with a hyphen the text
    has or has not, a footnote call behind a word or before its closing bracket, and the raised suffix of a
    letter reference."""
    words = []
    for word in text.split():
        chars = [re.escape(c) for c in word]
        joined = r"(?:-?\s*\n)?".join(rf"(?:\s\d)?{c}" if c == r"\)" else c for c in chars)
        suffix = re.fullmatch(r"([a-z])(bis|ter|quater|quinquies)", word)
        words.append(f"{suffix[1]}\\s?{suffix[2]}" if suffix else joined)
    return re.compile(r"(?:\s?\d)?\s+".join(words))


# ---- what each answer must show ----------------------------------------------------------------------------


class Oracle:
    """The official files, the approvals and the passages, and what they give for one position."""

    def __init__(self, store: Path) -> None:
        found = files()
        self.sha = {k: v[0] for k, v in found.items()}
        with ThreadPoolExecutor(6) as pool:
            opened = list(pool.map(lambda kv: (kv[0], Workbook(kv[1][1]) if kv[0][0].endswith("xlsx") else Pdf(kv[1][1])), found.items()))
        self.files = dict(opened)
        self.by_sha = {self.sha[k]: (k, f) for k, f in self.files.items()}
        self.jan, self.jul = self.files[("full_list_xlsx", JAN)], self.files[("full_list_xlsx", JUL)]
        with ThreadPoolExecutor(3) as pool:
            keys = [("full_list_pdf", JAN), ("full_list_pdf", JUL), ("amendment_pdf", JUL)]
            self.sheets = dict(zip(keys, pool.map(lambda k: sheets(self.files[k]), keys), strict=True))
        db = sqlite3.connect(f"file:{store}?mode=ro&immutable=1", uri=True)
        rows = db.execute(
            "SELECT locator, document_sha256, page, section, text FROM analyst_index_v3_passage").fetchall()
        self.passages = {(r[1], r[0].removeprefix("kommentar/")): {"page": r[2], "section": r[3], "text": r[4]} for r in rows}
        db.close()
        self.first = json.loads((REPO / "docs/evidence/2026-12-20-evidence-answer/approvals.json").read_text(encoding="utf-8"))
        self.second = load("approvals.json")
        self.positions = load("positions.json")
        self.questions = {q["id"]: q for n in ("freigabe", "nachtrag") for q in load(f"{n}-fragen.json")["questions"]}
        self.said = {k: a["wahl"] for n in ("freigabe", "nachtrag") for k, a in load(f"{n}-urteil-erhan.json")["answers"].items()}
        self.commentary = self.files[("commentary_pdf", JUL)]

    # ---- changes, from the workbooks ----

    def changes(self, position: str) -> dict:
        """What the two workbooks say changed: field -> (before, after, before cell, after cell)."""
        old, new = self.jan.rows.get(position), self.jul.rows.get(position)
        if old is None or new is None:
            return {"added": (None, self.jul.points(position), None, None)} if old is None else {"removed": (None, None, None, None)}
        out = {}
        if self.jan.points(position) != self.jul.points(position):
            out["tax_points"] = (self.jan.points(position), self.jul.points(position), old["TP"][0], new["TP"][0])
        for letter, name in self.jul.columns.items():
            before, after = old.get(name), new.get(name)
            if name in ("TP", "Pos.-Nr.", TOUCHED) or before is None or after is None or letter not in self.jan.columns:
                continue
            if " ".join(before[1].split()) != " ".join(after[1].split()):
                out[f"text:{name}"] = (before[1], after[1], before[0], after[0])
        return out

    # ---- sentences, from the approvals and the passages ----

    def sentence(self, row: dict) -> list[str]:
        """The approved parts at their spans, each and together held to the approved hash."""
        parts = []
        for s in row["segments"]:
            held = self.passages[(s["document_sha256"], s["passage_id"])]
            part = held["text"][s["start"] : s["end"]]
            if sha(part) != s["sha256"] or (held["page"], held["section"]) != (s["page"], s["section"]):
                raise SystemExit(f"{row['row_id']}: the store does not hold the approved sentence")
            parts.append(part)
        if sha(" ".join(parts)) != row["text_sha256"]:
            raise SystemExit(f"{row['row_id']}: another sentence than the approved one")
        return parts

    def approved(self, target: list[str]) -> list[dict]:
        """The rows that must stand in the answer: the first file's, two of them as he read them again, and those
        of the second whose question he answered with «ja»."""
        again = {r["replaces"]: r for r in self.second["rows"] if "replaces" in r}
        rows = [again.get(r["row_id"], r) for r in self.first["rows"] if r["status"] == "approved" and sorted(r["target"]) == target]
        mine = [r for r in self.second["rows"] if "replaces" not in r and r["target"] == target]
        for r in mine:
            if (r["status"] == "approved") != (self.said[r["question"]] == "ja"):
                raise SystemExit(f"{r['row_id']} does not follow his answer")
        return rows + [r for r in mine if r["status"] == "approved"]

    def notices(self, position: str) -> list[dict]:
        """The fixed notices he approved for this position, one per change, and the ones that say nothing is there."""
        held = self.positions["positions"].get(position, {"sentences": []})["sentences"]
        out = []
        for s in held:
            if s["role"] == "fester_text" and self.said[s["question"]] == "ja":
                text = s.get("text") or self.questions[s["question"]]["text"]
                heading = NOTE_HEADING if s["question"] in ("N2", "N3") else HEADINGS["grund"]
                out += [{"question": s["question"], "text": text, "heading": heading, "field": f} for f in s["changes"]]
        change = self.positions["heading_change"]
        if position in change["rows"] and self.said[change["question"]] == "ja":
            out.append({"question": "N8", "text": change["fixed_text"], "heading": HEADINGS["grund"], "field": "text:Bemerkungen"})
        return out

    # ---- places ----

    def holds(self, source: dict) -> str | None:
        """Open the place a source names and find there what it marks: None, or what is wrong."""
        if source["document_sha256"] not in self.by_sha:
            return "a file the manifest does not name"
        (kind, edition), opened = self.by_sha[source["document_sha256"]]
        if (kind, edition) != (source["kind"], source["edition"]):
            return "another kind or edition than the file's"
        if source["mode"] == "cells":
            refs = {ref for ref, _ in opened.rows[source["position"]].values()}
            return None if set(source["cells"]) <= refs else "a cell outside the position's row"
        if source["mode"] == "row":
            code, *numbers = source["find"]
            line = next((m for m in HEAD.finditer(opened.layout[source["page"] - 1]) if m[1] == code), None)
            printed = [Decimal(x) for x in [line[2], *line[3].split()]] if line else []
            return None if line and all(Decimal(n) in printed for n in numbers) else "the row does not print these numbers"
        text = " ".join(source["find"])
        found = list(pattern(text).finditer(opened.page(source["page"])))
        listed = [w for w in re.split(r"[\s,]+", opened.page(source["page"])) if w.rstrip(".") == text]
        return None if len(found) > (source["occurrence"] or 0) or listed else "the page does not print it"

    def section_at(self, source: dict) -> str | None:
        """The section of the commentary in which the marked printing of a sentence stands: that of the last
        heading before it, on its page or on one before."""
        page = self.commentary.page(source["page"])
        found = list(pattern(" ".join(source["find"])).finditer(page))
        if len(found) <= (source["occurrence"] or 0):
            return None  # reported by ``holds``
        before = "\n".join(self.commentary.pages[: source["page"] - 1]) + "\n" + page[: found[source["occurrence"] or 0].start() + 1]
        return re.findall(r"^(\d\.\d) \S", before, re.M)[-1]

    def printed_act(self, kind: str, edition: str, position: str) -> tuple[str | None, str]:
        """The reference to the act on medical professions one file prints for a position, and where."""
        opened = self.files[(kind, edition)]
        if kind == "full_list_xlsx":
            cell, text = opened.rows[position]["Limitationen"]
            return re.findall(r"MedBG, SR (\d+\.\d+)\)", " ".join(text.split()))[0], cell
        if position not in self.sheets[(kind, edition)]:
            return None, ""
        start, _, _ = self.sheets[(kind, edition)][position]
        for number in (start, start + 1):
            page = " ".join(opened.page(number).split())
            if found := re.findall(r"MedBG, SR (\d+\.\d+)\)", page):
                return found[0], str(number)
        return None, ""


# ---- the comparison of one answer ---------------------------------------------------------------------------


class Checked:
    """One answer against the oracle: the differences found, and every statement with its place."""

    def __init__(self, oracle: Oracle, question: str, answer: dict) -> None:
        self.o, self.answer, self.asked = oracle, answer, question.split("+")
        self.problems: list[str] = []
        self.shown: list[dict] = []
        self.places = collections.Counter()

    def expect(self, what: str, wanted: object, got: object) -> None:
        """Note a difference."""
        if wanted != got:
            self.problems.append(f"{what}: expected {str(wanted)[:200]!r}, shown {str(got)[:200]!r}")

    def statement(self, kind: str, text: str, sources: list[dict], absent: str | None = None) -> None:
        """One statement of the answer: each place is opened and holds it, or it says that something is absent."""
        for s in sources:
            if wrong := self.o.holds(s):
                self.problems.append(f"{kind} «{text[:60]}»: {wrong} ({s['kind']} {s['edition']} {s['page'] or s['cells']})")
        place = [f"{s['kind']} {s['edition']} {'S. ' + str(s['page']) if s['page'] else ' '.join(s['cells'])}" for s in sources]
        if not place and absent is None:
            self.problems.append(f"{kind} «{text[:60]}» names no page and no cell")
        self.places["with a page or cell" if place else "without: says that something is absent"] += 1
        self.shown.append({"kind": kind, "text": text, "places": place} | ({"searched": absent} if absent else {}))

    def run(self) -> Checked:
        """Compare every block of the answer."""
        self.expect("the question", sorted(self.asked), self.answer["question"]["positions"])
        blocks = {b["position"]: b["elements"] for b in self.answer["positions"]}
        self.expect("the positions", sorted(self.asked), sorted(blocks))
        for position, elements in blocks.items():
            self.position(position, elements)
        if len(self.asked) == 2:
            self.sentences(sorted(self.asked), self.answer["pair"]["elements"], {})
            self.rest([e for e in self.answer["pair"]["elements"] if e["kind"] == "notice"], "the pair", {})
        self.overview(blocks)
        return self

    def position(self, position: str, elements: list[dict]) -> None:
        """Its tax points, its changed texts, its sentences, its notices, in the fixed order."""
        o, changes = self.o, self.o.changes(position)
        first = elements[0]
        new = "added" in changes
        self.expect("the kind of the first card", "new" if new else "value", first["kind"])
        before, after = None if new else o.jan.points(position), o.jul.points(position)
        for edition, value in ((JAN, before), (JUL, after)):
            if value is not None:  # the list as PDF says the same as the workbook
                self.expect(f"{position} in the list of {edition}", [value], [Decimal(x) for x in o.sheets[("full_list_pdf", edition)][position][1]])
        if first["kind"] == "new":
            self.expect("the new position's tax points", (after, "neu in der Liste"), (Decimal(first["value"]), first["state"]))
            self.expect("the new position in the January files", (False, False), (position in o.jan.rows, position in CODE.findall("\n".join(o.files[("full_list_pdf", JAN)].pages))))
            self.expect("the amendment's tax points", [after], [Decimal(x) for x in o.sheets[("amendment_pdf", JUL)][position][1]])
        elif first["kind"] == "value":
            self.expect("the tax points", (before, after), (Decimal(first["from_value"]), Decimal(first["to_value"])))
            self.expect("the state", "geändert" if before != after else "unverändert", first["state"])
            if before != after:
                self.expect("the difference", after - before, Decimal(first["difference"]))
                self.expect("the amendment's tax points", [before, after], [Decimal(x) for x in o.sheets[("amendment_pdf", JUL)][position][1]])
        self.statement(first["kind"], f"{first.get('from_value', '')} {first.get('to_value', first.get('value', ''))} TP".strip(), first.get("sources", []))
        texts = [e for e in elements if e["kind"] == "text"]
        wanted = {f: c for f, c in changes.items() if f.startswith("text:")}
        self.expect("the changed columns", sorted(wanted), sorted("text:" + t["column"] for t in texts))
        for t in texts:
            self.text(t, wanted.get("text:" + t["column"]))
        self.sentences([position], elements, changes)
        self.rest([e for e in elements if e["kind"] == "notice"], position, changes)
        order = [e.get("role") or e["kind"] for e in elements if e["kind"] in ("value", "new", "text", "commentary")]
        rank = ["value", "new", "text", *HEADINGS]
        self.expect("the order of the cards", sorted(order, key=rank.index), order)

    def text(self, card: dict, change: tuple | None) -> None:
        """A text card: both wordings and cells of the workbooks, and a difference that turns one into the other."""
        if change is None:
            return
        before, after, old_cell, new_cell = change
        self.expect(f"the wording of {card['column']}", (before, after), (card["from_text"], card["to_text"]))
        self.expect(f"the cells of {card['column']}", (old_cell, new_cell), (card["from_cell"], card["to_cell"]))
        d = card["difference"]
        a, b = before.split(), after.split()
        if not a or not b:
            self.expect("the difference of an empty cell", "filled" if not a else "emptied", d["state"])
        elif d["state"] == "runs" and len(d["runs"]) == 1:
            run = d["runs"][0]
            turned = [" ".join(f"{before[:m.start()]}{run['after']}{before[m.end():]}".split()) for m in re.finditer(re.escape(run["before"]), before)]
            self.expect("the named run turns the old wording into the new", True, " ".join(b) in turned)
        else:  # more than one place differs, told by words alone
            spans = [x for x in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if x[0] != "equal"]
            self.expect("more than one place differs", True, len(spans) > 1 or max(max(x[2] - x[1], x[4] - x[3]) for x in spans) > 2)
        self.statement("text", card["column"], card["sources"])
        cells = [c for s in card["sources"] if s["mode"] == "cells" for c in s["cells"]]
        self.expect(f"the marked cells of {card['column']}", [old_cell, new_cell], cells)

    def sentences(self, target: list[str], elements: list[dict], changes: dict) -> None:
        """The approved sentences and no other, each with its wording, role, change, place and link."""
        o = self.o
        rows = {f"{r['sheet']}:{r['row_id']}": r for r in o.approved(target)}
        cards = [e for e in elements if e["kind"] == "commentary"]
        self.expect("the approved sentences", sorted(rows), sorted(c["approval"] for c in cards))
        for card in cards:
            row = rows.get(card["approval"])
            if row is None:
                continue
            parts = o.sentence(row)
            name = row["row_id"]
            self.expect(f"{name}: role", (row["role"], HEADINGS[row["role"]]), (card["role"], card["role_heading"]))
            self.expect(f"{name}: changes", [(c["position"], c["field"]) for c in row["changes"]], [(c["position"], c["field"]) for c in card["changes"]])
            self.wording(name, row, parts, card)
            several = len(changes) > 1
            about = " und ".join(f"die Spalte «{c['field'][5:]}»" if c["field"].startswith("text:") else "die Taxpunkte" for c in row["changes"])
            self.expect(f"{name}: which change", f"Betrifft {about}." if several else None, card.get("about"))
            self.expect(f"{name}: places", [(s["page"], [p]) for s, p in zip(row["segments"], parts, strict=True)], [(s["page"], s["find"]) for s in card["sources"]])
            self.statement(f"commentary, {row['role']}", card["text"], card["sources"])
            for s, seg in zip(card["sources"], row["segments"], strict=True):
                section = o.section_at(s)
                if section is not None:
                    self.expect(f"{name}: section of the marked place", seg["section"], section)
            self.expect(f"{name}: links", sorted(target), sorted(b["position"] for b in card["bridges"]))
            for b in card["bridges"]:
                self.link(row, card, b, changes)

    def wording(self, name: str, row: dict, parts: list[str], card: dict) -> None:
        """The quote is the approved sentence as its page prints it, and as he read it on the sheet."""
        question = self.o.questions.get(row.get("question"))
        if row.get("question") == "F12":
            table = [m[0] for m in CODE.finditer(self.o.commentary.page(5))]
            left_out = table.index(row["target"][0]) > 0
            self.expect(f"{name}: wording", "\n".join([parts[0], parts[1], *(["…"] if left_out else []), parts[2]]), card["text"])
        elif question:
            texts = [question["text"]] if "text" in question else [k["text"] for k in question["karten"]]
            self.expect(f"{name}: wording as on the sheet", True, card["text"] in texts)
        plain = re.sub(r"[\s…-]", "", card["text"])
        self.expect(f"{name}: wording", re.sub(r"[\s-]", "", "".join(parts)), plain)

    def link(self, row: dict, card: dict, bridge: dict, changes: dict) -> None:
        """The kind he was shown, proven from the page or the workbooks and not from the approval."""
        o, position = self.o, bridge["position"]
        name, page = f"{row['row_id']} link", o.commentary.page(row["segments"][0]["page"])
        kind, text, label = bridge["kind"], bridge["text"] or "", bridge["label"]
        held = o.positions["positions"].get(position, {"sentences": []})["sentences"]
        said = [s["link"] for s in held if s["question"] == row.get("question") and s["role"] == row["role"]]
        self.expect(f"{name}: kind", said[0][0] if said else row["bridges"][0]["kind"] if len(row["bridges"]) == 1 else kind, kind)
        self.expect(f"{name}: names the position", True, position in label)
        section = row["segments"][0]["section"]
        title = next((s["find"][0] for s in bridge["sources"] if s["mode"] == "text" and s["find"][0].startswith(f"{section} ")), "")
        if kind == "a":
            self.expect(f"{name}: number in the sentence", True, position in card["text"])
        elif kind == "b":
            self.expect(f"{name}: title names it", True, position in CODE.findall(title))
        elif kind == "c":
            cell = bridge["sources"][0]
            self.expect(f"{name}: designation", o.jul.rows[position]["Bezeichnung"][1].strip(), text.strip())
            self.expect(f"{name}: designation in the sentence", (True, True), (text.strip() in card["text"], cell["position"] == position))
        elif kind in ("d", "e") and row in o.first["rows"]:
            self.expect(f"{name}: the other sentence carries it", True, position in text or o.jul.rows[position]["Bezeichnung"][1].strip() in text)
            self.expect(f"{name}: no position in the title", [], CODE.findall(title) if kind == "e" else [])
        elif kind == "d":
            beside = re.search(pattern(text).pattern + r"\s+" + pattern(row_text(card)).pattern, page)
            self.expect(f"{name}: the sentence right before names it", (True, True), (position in text, beside is not None))
        elif kind == "e":
            self.expect(f"{name}: no position in the title", (True, []), (bool(title), CODE.findall(title)))
            if position in text:
                table = "Bezeichnung Pos.-Nr." in text
                self.expect(f"{name}: says that it is a table", table, "Eine Tabelle dieses Abschnitts" in label)
            else:
                self.correction(name, text, position, changes)
        elif kind == "f":
            page = o.commentary.page(4)
            call = [i for i, (w, height) in enumerate(o.commentary.boxes(4)) if w == "1" and height < 11]
            words = [w for w, _ in o.commentary.boxes(4)]
            in_title = [i for i in call if words[i - 1] == "Positionen" and words[i + 1] == "mittels"]
            note = page[page.index("6203.56") :]
            self.expect(f"{name}: call in the title, position in the note", (1, True, True), (len(in_title), title.startswith("2.3 "), position in CODE.findall(note)))
            self.expect(f"{name}: marks the number in the note", [position], bridge["sources"][-1]["find"])
        elif kind == "g":
            self.correction(name, card["text"], position, changes)
        elif kind == "h":
            others = CODE.findall(title)
            self.expect(f"{name}: title names another", (True, False), (bool(others), position in others))
            self.expect(f"{name}: the other sentence names it, both named in the label", (True, True), (position in CODE.findall(text), others[0] in label))
        self.places["links" if bridge["sources"] else "links in the marked sentence itself"] += 1
        for s in bridge["sources"]:
            if wrong := o.holds(s):
                self.problems.append(f"{name}: {wrong}")

    def correction(self, name: str, sentence: str, position: str, changes: dict) -> None:
        """The sentence names the missing digit, and putting it in is all that changed in the position's text."""
        before, after, *_ = changes["text:Limitationen"]
        self.expect(f"{name}: the sentence names the correction", (True, True), ("Ziffer 8" in sentence, "SR 811.11" in sentence))
        self.expect(f"{name}: and it is the whole change", after, re.sub(r"(?<!\d)11\.11", "811.11", before, count=1))

    def rest(self, notices: list[dict], where: str, changes: dict) -> None:
        """The notices: the approved ones worded as on the sheets with their files, the others where nothing is approved."""
        o, position = self.o, where
        target = [position] if position in o.jul.rows else sorted(self.asked)
        rows = o.approved(target)
        fixed = o.notices(position) if len(target) == 1 else []
        several = len(changes) > 1
        wanted = [(n["text"], n["heading"], n["field"][5:] if several else None) for n in fixed]
        for role, code in (("inkrafttreten", "no_in_force"), ("vorgeschichte", "no_history")):
            if len(target) == 1 and role == "inkrafttreten":
                bare = [f for f in changes if not any(r["role"] == role and f in [c["field"] for c in r["changes"]] for r in rows)]
                wanted += [(ABSENCE[code], None, f[5:] if several else None) for f in bare]
            elif role == "vorgeschichte" and not any(r["role"] == role for r in rows):
                wanted.append((ABSENCE[code], None, None))
        reasons = {c["field"] for r in rows if r["role"] == "grund" for c in r["changes"]}
        covered = reasons | {n["field"] for n in fixed if n["heading"] == HEADINGS["grund"]}
        self.expect(f"{where}: every change has a reason or a notice", [], [f for f in changes if f not in covered])
        got = [(n["text"], n.get("heading"), n["column"]) for n in notices]
        self.expect(f"{where}: notices", sorted(wanted, key=str), sorted(got, key=str))
        for n in notices:
            entry = next((f for f in fixed if f["text"] == n["text"]), None)
            sources = n.get("sources", [])
            if entry and entry["question"] in FILE_NOTES:
                self.files_note(entry["question"], position, sources)
            elif entry and entry["question"] != "F24":
                section = "2.2" if entry["question"] in ("N7", "N8") else "2.1"
                self.expect(f"{where}: opens the section", [True], [s["find"][0].startswith(f"{section} Position") for s in sources])
            searched = None
            if n["code"] == "not_named":
                pages = [i for i, p in enumerate(o.commentary.pages, 1) if position in p]
                self.expect(f"{where}: named in the commentary", [], pages)
                searched = f"all {len([p for p in o.commentary.pages if p.strip()])} pages of the commentary of 1 July 2026: the number stands on none"
            elif n["code"] in ABSENCE:
                role = {"no_history": "vorgeschichte", "no_in_force": "inkrafttreten"}[n["code"]]
                searched = f"both approvals files: no approved sentence of the role «{role}» for {' and '.join(target)}"
            self.statement(f"notice, {n['code']}", n["text"], sources, searched)

    def files_note(self, question: str, position: str, sources: list[dict]) -> None:
        """Every file the note speaks of, in its order, opened where that file prints the claimed reference."""
        self.expect(f"{question}: the files", [(k, e) for k, e, _ in FILE_NOTES[question]], [(s["kind"], s["edition"]) for s in sources])
        for (kind, edition, act), s in zip(FILE_NOTES[question], sources, strict=False):
            printed, place = self.o.printed_act(kind, edition, position)
            self.expect(f"{question}: {kind} {edition} prints", (act, place), (printed, str(s["page"]) if s["page"] else s["cells"][0]))

    def overview(self, blocks: dict[str, list[dict]]) -> None:
        """The statements at the top, against the workbooks' numbers and the approved date sentences."""
        o, top = self.o, self.answer["overview"]
        for n in top["names"]:
            whole = " ".join(o.jul.rows[n["position"]]["Bezeichnung"][1].split())
            self.expect("the name", True, whole.startswith(n["text"]))
            self.statement("name", n["text"], n["sources"])
        got = [s["text"] for s in top["statements"]]
        wanted = []
        for position, elements in blocks.items():
            changes = o.changes(position)
            dates = {c["field"]: row_date(o.sentence(r)) for r in o.approved([position]) if r["role"] == "inkrafttreten" for c in r["changes"]}
            points = (None if "added" in changes else o.jan.points(position), o.jul.points(position))
            since = {f: f"Ab dem {dates[f]}" if dates.get(f) else None for f in changes}
            if "added" in changes:
                wanted.append((f"{since['added']} steht die Position neu in der Analysenliste, mit", [points[1]]))
            elif "tax_points" in changes:
                verb = "steigt" if points[1] > points[0] else "sinkt"
                wanted.append((f"{since['tax_points']} {verb} der Tarif um", [abs(points[1] - points[0]), *points]))
            else:
                wanted.append(("Der Tarif bleibt bei", [points[1]]))
            for f in [f"text:{t['column']}" for t in elements if t["kind"] == "text"]:
                start = f"{since[f]} ändert sich der Text" if since[f] else "Der Text ändert sich"
                wanted.append((f"{start} in der Spalte «{f[5:]}»", None))
        for (start, numbers), text in zip(wanted, got, strict=False):
            self.expect("a statement at the top", True, text.startswith(start))
            if numbers:
                self.expect(f"its numbers ({text[:40]})", numbers, [Decimal(x) for x in re.findall(r"\d+(?:\.\d+)?(?= Taxpunkte)|(?<=von )\d+(?:\.\d+)?|(?<=auf )\d+(?:\.\d+)?", text)])
            elif "wird durch" in text:
                old, new = re.search(r"«([^»]+)» wird durch «([^»]+)» ersetzt", text).groups()
                column = re.search(r"Spalte «([^»]+)»", text)[1]
                before, after, *_ = next(c[f"text:{column}"] for p in blocks if f"text:{column}" in (c := o.changes(p)))
                self.expect("the replaced words", True, " ".join(before.split()).replace(old, new) == " ".join(after.split()))
        for text in got[len(wanted) :]:  # what the commentary says of 4700.00 and 1368.00 together
            numbers = {Decimal(x) for x in re.findall(r"\d+\.\d(?!\d)", text)}
            pair = {o.jan.points("4700.00"), o.jul.points("4700.00"), o.jan.points("1368.00"), o.jul.points("1368.00")}
            self.expect(f"the numbers of «{text[:40]}»", True, numbers <= pair)
        self.expect("the number of statements", True, len(got) == len(wanted) or bool({"4700.00", "1368.00"} & set(self.asked)))
        for s in top["statements"]:
            self.statement(f"overview, {s['form']}", s["text"], s["sources"])


def row_text(card: dict) -> str:
    return card["sources"][0]["find"][0]


def row_date(parts: list[str]) -> str | None:
    found = re.search(r"tr(?:eten|itt) per (\d{1,2}\. \w+ \d{4}) in Kraft\.$", " ".join(parts))
    return found[1] if found else None


# ---- the whole run -------------------------------------------------------------------------------------------


def lists_as_pdf(o: Oracle, changed: set[str]) -> dict:
    """The January and the July list as PDF, every position's own sheet: which texts changed there."""
    jan, jul = o.sheets[("full_list_pdf", JAN)], o.sheets[("full_list_pdf", JUL)]
    pdf = {p for p in set(jan) | set(jul) if p not in jan or p not in jul or jan[p][2] != jul[p][2]}
    return {
        "positions_compared": len(set(jan) & set(jul)), "changed_in_the_pdf": len(pdf), "changed_in_the_workbooks": len(changed),
        "in_the_pdf_alone": sorted(pdf - changed), "in_the_workbooks_alone": sorted(changed - pdf),
        "without_a_sheet": sorted(set(o.jul.rows) - set(jul)),
    }


def date_column(o: Oracle, changed: set[str]) -> dict:
    """The rows whose own date of the last change moved, against the positions whose content did."""
    both = set(o.jan.rows) & set(o.jul.rows)
    moved = {p for p in both if o.jan.rows[p].get(TOUCHED, ("", ""))[1] != o.jul.rows[p].get(TOUCHED, ("", ""))[1]}
    return {"column": TOUCHED, "moved": len(moved), "moved_without_a_change_of_content": sorted(moved - changed),
            "change_of_content_without_a_new_date": sorted((changed & both) - moved)}


def files_table(o: Oracle) -> dict:
    """What sr-vergleich.json claims of five files for 26 positions, read again."""
    claimed = {r[0]: r[1:] for r in load("sr-vergleich.json")["rows"]}
    order = [("full_list_pdf", JAN), ("full_list_xlsx", JAN), ("amendment_pdf", JUL), ("full_list_pdf", JUL), ("full_list_xlsx", JUL)]
    wrong = []
    for position, cells in claimed.items():
        for (kind, edition), cell in zip(order, cells, strict=True):
            act, place = o.printed_act(kind, edition, position)
            said = re.match(r"(\S+) \((?:S\. )?(\w+)", cell)
            if (said.groups() if said else (None, "")) != (act, place):
                wrong.append(f"{position} {kind} {edition}: {cell} claimed, {act} {place} read")
    return {"positions": len(claimed), "entries": 5 * len(claimed), "differences": wrong}


def special_cases(o: Oracle, answers: dict) -> dict:
    """The six positions of the act on medical professions whose files do not agree: what each file prints, and what
    the page shows of it."""
    out = {}
    for position in ("6206.55", "6206.56", "6299.50", "6299.56", "6299.61", "6299.62"):
        printed = {f"{kind} {edition}": " ".join(filter(None, o.printed_act(kind, edition, position))) or "no sheet" for kind, edition in (
            ("full_list_pdf", JAN), ("full_list_xlsx", JAN), ("amendment_pdf", JUL), ("full_list_pdf", JUL), ("full_list_xlsx", JUL))}
        elements = answers[position]["positions"][0]["elements"] if position in answers else []
        out[position] = {
            "prints": printed, "one of the 174": position in answers,
            "sentences": [f"{e['role']} {e['approval'].split(':', 1)[1]} link {e['bridges'][0]['kind']}" for e in elements
                          if e["kind"] == "commentary" and "text:Limitationen" in [c["field"] for c in e["changes"]]],
            "note": next((f"{e['text']} [{', '.join(str(s['page'] or s['cells'][0]) for s in e['sources'])}]" for e in elements if e.get("heading") == NOTE_HEADING),
                         "at the list of positions" if position not in answers else "none"),
        }
    return out


def search_counts(o: Oracle, answers: dict) -> dict:
    """Per section, of the sentences approved for one position, how many the simple search had in its ten."""
    out: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    wrong = []
    for question, a in answers.items():
        if "+" in question:
            continue
        ranked = {r["passage_id"] for run in a["search"]["runs"] for r in run["ranks"]}
        shown = {c["approval"]: c["found"] for b in a["positions"] for c in b["elements"] if c["kind"] == "commentary"}
        for row in o.approved([question]):
            parts = {s["passage_id"] for s in row["segments"]}
            found = "all parts" if parts <= ranked else "some parts" if parts & ranked else "none"
            out[row["segments"][0]["section"]][found] += 1
            says = {"all parts": "alle Teile", "some parts": "einzelne Teile", "none": "kein Teil"}[found]
            if shown.get(f"{row['sheet']}:{row['row_id']}") != says or len(ranked) != 10:
                wrong.append(row["row_id"])
    total = sum(out.values(), collections.Counter())
    return {"per_section": {k: dict(out[k]) for k in sorted(out)}, "total": dict(total), "differences": wrong}


def control(o: Oracle, c: dict, before: dict) -> dict:
    """What had to go is gone, it was there before, and nothing the oracle does not know has come."""
    def ids(answer: dict) -> set[str]:
        elements = [e for b in answer["positions"] for e in b["elements"]]
        cards = {e["approval"].split(":", 1)[1] for e in elements if e["kind"] == "commentary"}
        notes = {f"{'N2' if e['code'] == 'amendment_prints_old' else 'N3'}-hinweis-{c['position']}" for e in elements
                 if e["kind"] == "notice" and e.get("heading") == NOTE_HEADING}
        return cards | notes | {e["kind"] for e in elements if e["kind"] in ("text", "new")}
    gone = set(c["must_be_gone"])
    was, now = ids(before), ids(c["after"])
    invented = {"N1-grund-6500.50"}  # the row the control itself adds: it must never appear
    return {"control": c["control"], "position": c["position"], "gone": sorted(gone), "still_shown": sorted(now),
            "fails_closed": gone - invented <= was and not gone & now and now <= was}


def main(argv: list[str]) -> int:
    """Check the recording and print or write the results; fails on any difference."""
    recorded = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    o = Oracle(Path(argv[1]))
    answers = recorded["answers"]
    changed = {p for p in o.jul.rows if o.changes(p)} | set(o.jan.rows) - set(o.jul.rows)
    listed = [p["code"] for g in recorded["questions"]["groups"] for p in g["positions"]]
    note = recorded["questions"]["note"]
    checked = {q: Checked(o, q, a).run() for q, a in answers.items()}
    single = {q: c for q, c in checked.items() if "+" not in q}
    noted = Checked(o, "1779.00", answers["1779.00"])
    noted.files_note("N4", "6299.50", note["sources"])
    noted.expect("the note's wording", o.questions["N4"]["karten"][0]["text"], note["text"])
    noted.statement("note at the list", note["text"], note["sources"])
    places = sum((c.places for c in [*checked.values(), noted]), collections.Counter())
    kinds = collections.Counter()
    for q in single:
        rows = o.approved([q])
        kinds["shows a reason" if any(r["role"] == "grund" for r in rows) else "a description only" if any(r["role"] == "beschreibung" for r in rows) else "the commentary gives none"] += 1
    links = collections.Counter(b["kind"] for a in single for e in answers[a]["positions"][0]["elements"] if e["kind"] == "commentary" for b in e["bridges"])
    body = {
        "comparison": COMPARISON,
        "agree": {"of the changed positions": f"{sum(not c.problems for c in single.values())} of {len(single)}",
                  "of the pairs": f"{sum(not c.problems for q, c in checked.items() if '+' in q)} of 2", "the note at the list": not noted.problems},
        "differences": {q: c.problems for q, c in [*checked.items(), ("the note at the list", noted)] if c.problems},
        "changed_positions": {"in the workbooks": len(changed), "asked": len(single), "listed on the page": len(listed),
                              "the same": changed == set(single) == set(listed) and len(listed) == len(set(listed))},
        "positions_by_what_the_commentary_says": dict(kinds),
        "approved_sentences_shown": sum(len(o.approved([q])) for q in single),
        "links_by_kind": dict(sorted(links.items())),
        "statements": {"with a page or cell": places["with a page or cell"], "without: says that something is absent": places["without: says that something is absent"],
                       "links with places of their own": places["links"], "links in the marked sentence itself": places["links in the marked sentence itself"]},
        "lists_as_pdf": lists_as_pdf(o, changed),
        "date_column": date_column(o, changed),
        "references_of_the_five_files": files_table(o),
        "special_cases": special_cases(o, answers),
        "simple_search": search_counts(o, answers),
        "controls": [control(o, c, answers[c["position"]]) for c in recorded["controls"]],
        "positions": {q: c.shown for q, c in checked.items()},
    }
    ok = (
        not body["differences"] and body["changed_positions"]["the same"] and body["lists_as_pdf"]["in_the_pdf_alone"] == ["6299.50"]
        and not body["references_of_the_five_files"]["differences"] and not body["simple_search"]["differences"]
        and all(c["fails_closed"] for c in body["controls"])
    )
    if "--write" in argv:
        text = "{\n" + ",\n".join(f" {json.dumps(k)}: {json.dumps(v, ensure_ascii=False, indent=1) if k != 'positions' else rows_of(v)}" for k, v in body.items()) + "\n}\n"
        Path(argv[argv.index("--write") + 1]).write_text(text, encoding="utf-8")
    print(json.dumps({k: v for k, v in body.items() if k not in ("positions",)}, ensure_ascii=False, indent=1))
    return 0 if ok else 1


def rows_of(positions: dict) -> str:
    """Every statement on one line, so that a diff shows which one changed."""
    return "{\n" + ",\n".join(
        f"  {json.dumps(q)}: [\n" + ",\n".join("   " + json.dumps(s, ensure_ascii=False) for s in shown) + "\n  ]" for q, shown in positions.items()
    ) + "\n }"


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
