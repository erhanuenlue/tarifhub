"""check: does every number of the talk still stand at the line of the source it names?

Standard library only. From the repository root:

    python3 praesentation/check.py                 check slides, script and question list against belege.json
    python3 praesentation/check.py --final         stricter: chapter links, journey link and the tools of the last page have to be there
    python3 praesentation/check.py --reanchor      find every quoted substring again, write its line and SHA-256
    python3 praesentation/check.py --renew         renew the generated parts of folien.html (the export calls it)
    python3 praesentation/check.py --pages <old>   name the pages whose picture differs from an older PDF

belege.json holds one entry per figure: the slide, the text as it stands there, and per source the file, the line
and the exact words. A number of a slide has to lie inside the text of an entry of that slide, and a number of that
text has to stand in the quoted words, or `derived` says where it comes from. A bar, a line, a point or a span in a
drawing has to sit where its value says, a group of marks has to hold the counts and places of its entry, the marks
and lines of a stored run have to be those the run records, and a picture has to be the one its entry was read from.
The script and the question list are held to the same entries. Exit 0: all holds; 1: findings.
"""
import argparse
import ast
import hashlib
import html
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

PDF = "4_Uenlue_Erhan_Praesentation.pdf"
FOLDER = "praesentation"
TALK_SECONDS = 11 * 60 + 45
ROUNDS = "docs/evidence/2026-12-26-product-answers"  # the three rounds in which the author judged answers of the product
RUNS = "docs/evidence/2026-12-20-agent-live/stored/runs"  # the stored runs a drawing may show
PASSAGES = "tools/drawings/pipeline.py"  # NAMES: the passages of the commentary of July 2026 in the order of the document
CUT = "…"
NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
SLIDE_NAME = re.compile(r"\bFolien? (\d+)")
PAGE_NAME = re.compile(r"\bA\d(?:\.\d)?\b")
PAIR = re.compile(r"\d+(?:\.\d+)? von \d+")
GENERATED = re.compile(r"<!-- gen:([\w:.-]+) -->(.*?)<!-- /gen -->", re.DOTALL)
HEADING = re.compile(r"^#{1,6} +(.+?) *$", re.MULTILINE)
TIMES = r"(\d+:\d\d) bis (\d+:\d\d)"
PART = re.compile(rf"^## Folie ([\w.]+) · {TIMES} · (.+)$", re.MULTILINE)
STEP = re.compile(rf"^### Schritt (\d+) · {TIMES} · (.+)$", re.MULTILINE)
QUESTION = re.compile(r"^## (F\d+) · (.+)$", re.MULTILINE)
MODEL_ID = re.compile(r"`([A-Za-z][\w.:/-]*)`")
A_FILE = re.compile(r"\.(?:json|sh|md|py|ya?ml|toml|jinja)$")

# What a tool of the declaration in README.md did, in German, by the first words that fit. A row that fits none
# shows the name alone.
TOOLS = (
    ("claude code", "Claude Code", "Code, Tests, Doku, frühere Folien"),
    ("openai codex", "OpenAI Codex", "schrieb an vierzehn Änderungen, zeichnete die Folien, prüfte andere"),
    ("a claude.ai project", "Claude-Projekt auf claude.ai", "Planung, Aufträge, Entwürfe, Skripte"),
    ("other independent reviews", "Weitere Prüfungen und Entwürfe", "ChatGPT, Codex, Gemini, Claude, Perplexity"),
    ("claude, readings", "Weitere Prüfungen und Entwürfe", ""),
    ("proposals and drafts", "Weitere Prüfungen und Entwürfe", ""),
    ("design feedback", "Weitere Prüfungen und Entwürfe", ""),
    ("reading of the slides", "Weitere Prüfungen und Entwürfe", ""),
    ("presentations made", "Weitere Prüfungen und Entwürfe", ""),
    ("drawings of the slides", "Weitere Prüfungen und Entwürfe", ""),
    ("last check of the folder", "Weitere Prüfungen und Entwürfe", ""),
    ("gemini, assessment", "Weitere Prüfungen und Entwürfe", ""),
    ("research on open problems", "Recherche und Ausblick", "ChatGPT, Gemini, Perplexity, NotebookLM"),
    ("notebooklm", "Recherche und Ausblick", ""),
    ("advice on the outlook", "Recherche und Ausblick", ""),
    ("questions for the evaluation", "Fragen und Fälle", "Entwurf, vom Autor freigegeben"),
    ("four judges", "Prüfmodelle", "in Messungen und Probelauf"),
    ("diagram-design", "diagram-design, Archify, Eraser", "Zeichnungen"),
    ("eraser", "diagram-design, Archify, Eraser", ""),
    ("graphify", "Graphify, Understand-Anything, Context7, OpenRig, security-guidance", "Hilfen"),
    ("understand-anything", "Graphify, Understand-Anything, Context7, OpenRig, security-guidance", ""),
    ("context7", "Graphify, Understand-Anything, Context7, OpenRig, security-guidance", ""),
    ("openrig", "Graphify, Understand-Anything, Context7, OpenRig, security-guidance", ""),
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def squeeze(text: str) -> str:
    """One space between words, none before a closing or after an opening mark: a tag between two words counts as a space."""
    text = re.sub(r"\s+", " ", text.replace("\u00ad", "")).strip()
    return re.sub(r"([(«]) ", r"\1", re.sub(r" (?=[.,;:!?)»])", "", text))


def numbers(text: str) -> set[str]:
    """The numbers of a text. The name of an appendix page, A2 or A2.1, is none; check_references looks after it."""
    return set(NUMBER.findall(PAGE_NAME.sub(" ", text)))


def seconds(clock: str) -> int:
    minutes, rest = clock.split(":")
    return int(minutes) * 60 + int(rest)


def clock(value: int) -> str:
    return f"{value // 60}:{value % 60:02d}"


# --- the slides --------------------------------------------------------------------------------------------


class Deck(HTMLParser):
    """Text, drawings, pictures and code of every <section class="slide">. Footers and generated parts stay apart."""

    VOID = frozenset({"img", "br", "hr", "meta", "link", "input", "source", "wbr", "col"})

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.slides: list[dict] = []
        self.stack: list[str] = []
        self.slide: dict | None = None
        self.generated = False
        self.code = ""
        self.groups: list[dict | None] = []  # the <g> around the element that is read: a scale, a group of dots, or neither
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        a = dict(attributes)
        if tag == "section" and "slide" in (a.get("class") or "").split():
            self.slide = {
                "nr": a.get("data-nr", ""), "time": a.get("data-zeit", ""), "arc42": a.get("data-arc42", ""), "journey": a.get("data-journey", ""),
                "text": "", "footer": "", "generated": "", "code": {}, "marks": [], "spans": [], "lines": [], "dots": [], "labels": [], "images": [],
                "wrong": [], "says": [],
            }
            self.slides.append(self.slide)
        if self.slide is not None:
            self.drawing(tag, a)
            if "svg" in [*self.stack, tag] and ("transform" in a or "transform" in (a.get("style") or "")):
                self.slide["wrong"].append(f"a transform moves <{tag}> of a drawing, the check of the places does not see that")
            if tag == "text":
                self.slide["says"].append([float(a.get("y", 0)), ""])
            if tag == "pre":
                self.code = a.get("data-beleg") or ""
                if self.code in self.slide["code"]:
                    self.slide["wrong"].append(f"two excerpts name the entry {self.code}")
                if self.code:
                    self.slide["code"][self.code] = ""
                else:
                    self.slide["wrong"].append("a <pre> names no entry of the ledger")
            if tag == "img":
                self.slide["images"].append(a.get("src", ""))
            if a.get("aria-label"):
                self.slide["labels"].append(a["aria-label"])
            if a.get("alt"):
                self.add(" " + a["alt"] + " ")
        self.add(" ")
        if tag not in self.VOID:
            self.stack.append(tag)

    def drawing(self, tag, a):
        """A scale is <g class="skala" data-null="x of 0" data-voll="x of the most" data-max="the most">, a group of marks
        <g class="punkte" data-beleg="entry"> of circles or rects, each voll, neu or leer. Everything drawn in one of the
        two belongs to an entry. A span on a scale is <line class="spanne" data-von data-bis>, a line that a stored run
        records is class="kante" with data-von and data-nach."""
        kinds = (a.get("class") or "").split()
        scale = next((g for g in reversed(self.groups) if g and "most" in g), None)
        dots = next((g for g in reversed(self.groups) if g and "full" in g), None)
        if tag == "g":
            group = None
            if "skala" in kinds:
                group = {"zero": float(a["data-null"]), "full_at": float(a["data-voll"]), "most": a["data-max"]}
            elif "punkte" in kinds:
                group = {"entry": a.get("data-beleg", ""), "form": a.get("data-form", ""), "place": a.get("data-lage", ""), "full": 0, "seen": []}
                self.slide["dots"].append(group)
            self.groups.append(group)
        elif dots is not None:
            states = [s for s in ("voll", "neu", "leer") if s in kinds]
            if tag not in ("circle", "rect") or len(states) != 1:
                self.slide["wrong"].append(f"{dots['entry']}: a <{tag}> among its dots is neither full nor empty")
                return
            dots["seen"].append((states[0], float(a["cy"]) if tag == "circle" else float(a["y"]) + float(a["height"]) / 2))
        elif "kante" in kinds:
            self.slide["lines"].append(a)
        elif "spanne" in kinds:
            self.slide["spans"].append({"scale": scale, **a})
        elif tag in ("rect", "line", "circle") and (scale is not None or "data-wert" in a):
            self.slide["marks"].append({"tag": tag, "scale": scale, **a})

    def handle_endtag(self, tag):
        if tag == "g" and self.groups:
            self.groups.pop()
        if tag in self.stack:
            while self.stack.pop() != tag:
                pass
        if tag == "pre":
            self.code = ""
        if tag == "section":
            self.slide = None
        self.add(" ")

    def handle_comment(self, data):
        self.generated = data.strip().startswith("gen:")

    def handle_data(self, data):
        self.add(data)

    def add(self, data):
        if self.slide is None or "style" in self.stack or "script" in self.stack:
            return
        if "text" in self.stack:
            self.slide["says"][-1][1] += data
        if self.code:
            self.slide["code"][self.code] += data
        elif self.generated:
            self.slide["generated"] += data
        elif "footer" in self.stack:
            self.slide["footer"] += data
        else:
            self.slide["text"] += data


# --- the ledger and its sources ----------------------------------------------------------------------------


def bare(lines: list[str]) -> list[str]:
    return [re.sub(r"\s+", "", line) for line in lines]


def stretches(lines: list[str], quote: str) -> list[list[tuple[int, int]]]:
    """Every place where the quote stands, as the (first, last) line of each of its parts. A quote of one line is a
    substring; one of several lines is an excerpt: whole lines without regard to white space, `…` for lines left out."""
    if "\n" not in quote:
        # a number at an edge of the quote has to begin or end there in the source too: 521 is not a part of 5210
        edge = r"(?<!\d)(?<!\d[.,:])" if quote[:1].isdigit() else ""
        whole = re.compile(edge + re.escape(quote) + (r"(?!\d)(?![.,:]\d)" if quote[-1:].isdigit() else ""))
        return [[(n, n)] for n, line in enumerate(lines, 1) if whole.search(line)]
    chunks: list[list[str]] = [[]]
    for line in quote.split("\n"):
        if line.strip().strip("# ") == CUT:
            chunks.append([])
        elif line.strip():
            chunks[-1].append(line)
    wanted, have, found = [bare(c) for c in chunks if c], bare(lines), []
    for start in range(len(have)):
        if have[start : start + len(wanted[0])] != wanted[0]:
            continue
        at = start + len(wanted[0])
        parts = [(start + 1, at)]
        for chunk in wanted[1:]:
            begin = next((i for i in range(at, len(have)) if have[i : i + len(chunk)] == chunk), -1)
            if begin < 0:
                break
            at = begin + len(chunk)
            parts.append((begin + 1, at))
        else:
            found.append(parts)
    return found


def places(lines: list[str], quote: str) -> list[tuple[int, int]]:
    """Every (first, last) line where the quote stands."""
    return [(parts[0][0], parts[-1][1]) for parts in stretches(lines, quote)]


def line_names(root: Path, source: dict) -> str:
    """«Zeile 3», «Zeilen 1 bis 4» or, where the excerpt leaves lines out, every part: «Zeilen 1 und 3 bis 4».
    A quote that no longer stands there keeps the two numbers of the ledger; check_sources reports it."""
    path, span = root / source["path"], (source["line"], source.get("end", source["line"]))
    lines = path.read_text(encoding="utf-8").split("\n") if path.is_file() else []
    parts = next((p for p in stretches(lines, source["quote"]) if (p[0][0], p[-1][1]) == span), [span])
    *first, last = [f"{a}" if a == b else f"{a} bis {b}" for a, b in parts]
    word = "Zeile" if not first and parts[0][0] == parts[0][1] else "Zeilen"
    return f"{word} {', '.join(first) + ' und ' if first else ''}{last}"


def where(source: dict) -> str:
    return f"{source['path']}:{source['line']}" + (f"-{source['end']}" if source.get("end", source["line"]) != source["line"] else "")


def check_sources(root: Path, entries: list[dict]) -> tuple[list[str], list[str]]:
    found, changed = [], set()
    for entry in entries:
        for source in entry["sources"]:
            path = root / source["path"]
            if not path.is_file():
                found.append(f"{entry['id']}: {source['path']} is missing")
                continue
            lines = path.read_text(encoding="utf-8").split("\n")
            if (source["line"], source.get("end", source["line"])) not in places(lines, source["quote"]):
                found.append(f"{entry['id']}: not at {where(source)}: {source['quote'][:90]!r}")
            elif sha(path) != source["sha256"]:
                changed.add(source["path"])
    return found, sorted(changed)


def reanchor(root: Path, ledger: dict) -> list[str]:
    """New line and SHA-256 where a quote stands exactly once. Never touches a quote, a figure or a slide."""
    left = []
    for entry in ledger["entries"]:
        for source in entry["sources"]:
            path = root / source["path"]
            spots = places(path.read_text(encoding="utf-8").split("\n"), source["quote"]) if path.is_file() else []
            if len(spots) != 1:
                left.append(f"{entry['id']}: {source['path']}, found {len(spots)} times: {source['quote'][:90]!r}")
                continue
            source["line"], end = spots[0]
            if end != source["line"]:
                source["end"] = end
            source["sha256"] = sha(path)
    return left


# --- numbers -----------------------------------------------------------------------------------------------


def known(entry: dict) -> set[str]:
    return numbers(" ".join(s["quote"] for s in entry["sources"])) | set(entry.get("derived", {}))


def pattern(text: str) -> re.Pattern:
    """The text with borders, so that `3 von 10` does not cover a part of `13 von 100`."""
    return re.compile(rf"(?<![\d])(?<!\d[.,:]){re.escape(squeeze(text))}(?!\d)(?![.,:]\d)")


def check_drawings(slide: dict, own: dict[str, dict]) -> list[str]:
    """Bars, lines, points and spans sit where their value says, and every group of marks holds the counts and, where its
    entry names them, the places of its entry."""
    found, nr = list(slide["wrong"]), slide["nr"]
    bars = {name: entry["bar"] for name, entry in own.items() if "bar" in entry}
    drawn = {name: [m.get("data-wert") for m in slide["marks"] if m.get("data-beleg") == name] for name in own}

    def away(centre: float, name: str) -> float:
        """How far a bar or a point is from the label of an entry; the letters of a label stand above its base line."""
        rows = [y - 8 for y, says in slide["says"] if bars[name].get("label") and bars[name]["label"] in squeeze(says)]
        return min((abs(centre - y) for y in rows), default=float("inf"))

    for name, bar in bars.items():
        if sorted(drawn[name]) != sorted(bar["values"]):
            found.append(f"{name}: drawn with {drawn[name]}, the ledger says {bar['values']}")
        if missing := set(bar["values"]) - numbers(own[name].get("text", "")) - set(own[name].get("derived", {})):
            found.append(f"{name}: its bar shows {', '.join(sorted(missing))}, its text does not")
    for mark in slide["marks"]:
        name, scale = mark.get("data-beleg", ""), mark["scale"]
        if name not in own or "data-wert" not in mark or scale is None:
            found.append(f"a bar, line or point without entry, value or scale: {name or mark['tag']!r}")
            continue
        for n in {mark["data-wert"], scale["most"]} - known(own[name]) - {"1"}:
            found.append(f"the bar {name} is drawn with {n}, which its entry does not hold")
        if name not in bars or scale["most"] != bars[name]["most"]:
            found.append(f"{name}: drawn on a scale up to {scale['most']}, the ledger says {bars.get(name, {}).get('most')}")
            continue
        if mark["tag"] != "line":
            centre = float(mark["cy"]) if mark["tag"] == "circle" else float(mark["y"]) + float(mark["height"]) / 2
            nearest = min((n for n in bars if bars[n].get("label")), key=lambda n: away(centre, n), default=name)
            if away(centre, name) > away(centre, nearest) or away(centre, name) == float("inf"):
                found.append(f"{name}: drawn in the row of {nearest}")
        at = scale["zero"] + float(mark["data-wert"]) / float(scale["most"]) * (scale["full_at"] - scale["zero"])
        if mark["tag"] == "rect":
            spots = {scale["zero"]: float(mark["x"]), at: float(mark["x"]) + float(mark["width"])}
        else:
            spots = {at: float(mark["cx"])} if mark["tag"] == "circle" else {at: (float(mark["x1"]) + float(mark["x2"])) / 2}
        if any(abs(want - have) > 0.6 for want, have in spots.items()):
            found.append(f"{name}: drawn at {', '.join(f'{v:g}' for v in spots.values())}, its value {mark['data-wert']} belongs to {', '.join(f'{v:g}' for v in spots)}")
    for span in slide["spans"]:
        name, scale = span.get("data-beleg", ""), span["scale"]
        if name not in own or scale is None:
            found.append(f"a span without entry or scale: {name!r}")
            continue
        for value, x in ((span.get("data-von", ""), "x1"), (span.get("data-bis", ""), "x2")):
            if value not in known(own[name]):
                found.append(f"the span {name} ends at {value!r}, which its entry does not hold")
                continue
            at = scale["zero"] + float(value) / float(scale["most"]) * (scale["full_at"] - scale["zero"])
            if abs(at - float(span[x])) > 0.6:
                found.append(f"{name}: a span ends at {float(span[x]):g}, its value {value} belongs to {at:g}")
    for group in slide["dots"]:
        entry = own.get(group["entry"], {})
        states = [state for state, _ in group["seen"]]
        full, most = sum(state != "leer" for state in states), len(states)
        if [full, most] != entry.get("dots"):
            found.append(f"{group['entry']!r}: {full} filled of {most} dots, the ledger says {entry.get('dots')}")
        if states.count("neu") != entry.get("neu", 0):
            found.append(f"{group['entry']!r}: {states.count('neu')} dots marked as new, the ledger says {entry.get('neu', 0)}")
        marked = [i for i, state in enumerate(states, 1) if state != "leer"]
        if "at" in entry and marked != entry["at"]:
            found.append(f"{group['entry']!r}: filled at the places {marked}, the ledger says {entry['at']}")
    return [f"slide {nr}: {f}" for f in found]


def run_marks(root: Path, name: str) -> dict:
    """What a drawing of a stored run has to show, read from the run: the places of its passages in the document, the
    statements and which passage each names as its source."""
    body = ast.parse((root / PASSAGES).read_text(encoding="utf-8")).body
    names = next(ast.literal_eval(n.value) for n in body if isinstance(n, ast.Assign) and n.targets[0].id == "NAMES")
    place = {f"2026-07-01/{passage}": i for i, passage in enumerate(names, 1)}
    run = json.loads((root / RUNS / f"{name}.json").read_text(encoding="utf-8"))
    searched = {p["passage_id"] for s in run["searches"] for p in s["record"]["returned"]}
    number = lambda text: int(text.removeprefix("Aussage "))
    held = sorted(number(s["name"]) for s in run["verification"]["not_released"])
    count = run["verification"]["statements"]
    return {
        "whole": len(names), "n": count, "held": held, "free": [k for k in range(1, count + 1) if k not in held],
        "first": sorted(place[p["passage_id"]] for p in run["passages"] if p["passage_id"] not in searched),
        "new": sorted(place[i] for i in searched),
        "cites": [(place[i], number(c["name"])) for c in run["answer"]["claims"] for i in c["citations"]],
    }


def row_of(rows: dict, row: str, number: int) -> float:
    """The height of a row of a drawing; a row the drawing does not have is nowhere."""
    return rows[row][number - 1] if number <= len(rows.get(row, [])) else float("inf")


def path_ends(path: str) -> tuple[float, float]:
    """The height at which a path of M, H, V and C begins and ends."""
    values = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", path)]
    return values[1], values[-1] if "C" in path else values[1]


def wanted_states(m: dict, what: str) -> list[str]:
    """The marks a group of a stored run has to hold, in the order in which they are drawn."""
    if what == "erste":
        return ["voll" if i in m["first"] else "leer" for i in range(1, m["whole"] + 1)]
    if what == "alle":
        return ["voll" if i in m["first"] else "neu" if i in m["new"] else "leer" for i in range(1, m["whole"] + 1)]
    if what == "aussagen":
        return ["voll" if k in m["free"] else "leer" for k in range(1, m["n"] + 1)]
    return ["voll"] * len(m["free"])


def check_run(root: Path, slide: dict, own: dict[str, dict]) -> list[str]:
    """The marks and lines of a stored run, `lauf` and `zeigt` in their entry, are those the run records: the passages
    of the start (`erste`) and all the model read (`alle`, the new ones marked), the statements (`aussagen`, the released
    ones filled), the released ones once more (`bestanden`), and the lines `belege` (passage to statement that names
    it), `weiter` (a passage of the start into the second column), `suche` (to a new passage), `frei` and `zurueck`."""
    found, rows, nr = [], {}, slide["nr"]
    runs = {name: entry for name, entry in own.items() if "lauf" in entry}
    groups = {g["entry"]: g for g in slide["dots"]}
    for name, entry in runs.items():
        if entry["zeigt"] in ("erste", "alle", "aussagen") and name in groups:
            rows[entry["zeigt"]] = [y for _, y in groups[name]["seen"]]
    for name, entry in runs.items():
        m, what = run_marks(root, entry["lauf"]), entry["zeigt"]
        if what in ("erste", "alle", "aussagen", "bestanden"):
            want = wanted_states(m, what)
            seen = groups.get(name, {}).get("seen", [])
            if [state for state, _ in seen] != want:
                found.append(f"{name}: its marks are not those of the run {entry['lauf']}")
            elif what == "bestanden" and any(abs(y - row_of(rows, "aussagen", k)) > 0.6 for (_, y), k in zip(seen, m["free"])):
                found.append(f"{name}: a mark does not stand in the row of its statement")
            continue
        lines = [line for line in slide["lines"] if line.get("data-beleg") == name]
        have = [(int(line["data-von"]) if "data-von" in line else 0, int(line["data-nach"])) for line in lines]
        want = {"belege": m["cites"], "weiter": [(i, i) for i in m["first"]], "suche": [(0, i) for i in m["new"]],
                "frei": [(0, k) for k in m["free"]], "zurueck": [(0, k) for k in m["held"]]}[what]
        if sorted(have) != sorted(want):
            found.append(f"{name}: its lines are not those of the run {entry['lauf']}")
            continue
        start, end = {"belege": ("alle", "aussagen"), "weiter": ("erste", "alle"), "suche": (None, "alle")}.get(what, (None, "aussagen"))
        for (von, nach), line in zip(have, lines):
            top, bottom = path_ends(line.get("d", ""))
            if (start and abs(top - row_of(rows, start, von)) > 0.6) or abs(bottom - row_of(rows, end, nach)) > 0.6:
                found.append(f"{name}: a line does not end in the rows it names ({von} to {nach})")
    found += [f"a line without the entry of a run: {line.get('data-beleg')!r}" for line in slide["lines"] if line.get("data-beleg") not in runs]
    return [f"slide {nr}: {f}" for f in found]


def check_slides(root: Path, slides: list[dict], ledger: dict) -> list[str]:
    found = []
    entries = ledger["entries"]
    talk = sum(bool(s["time"]) for s in slides)
    for slide in slides:
        nr, text = slide["nr"], squeeze(slide["text"])
        foot = re.sub(rf"(?<!\S){re.escape(f'{nr} / {talk}' if slide['time'] else nr)}$", "", squeeze(slide["footer"]))
        if foot == squeeze(slide["footer"]) or numbers(foot):
            found.append(f"slide {nr}: the foot line may hold no number but its own: {squeeze(slide['footer'])!r}")
        own = [e for e in entries if e["slide"] == nr]
        texts = []
        for entry in own:
            if entry.get("kind") == "code":
                shown = [line for line in slide["code"].get(entry["id"], "").strip("\n").split("\n")]
                if bare(shown) != bare(entry["sources"][0]["quote"].split("\n")):
                    found.append(f"slide {nr}: the excerpt {entry['id']} is not the one of the ledger")
                continue
            if not entry.get("text"):
                continue
            if not re.search(r"[^\W\d]", entry["text"]):
                found.append(f"{entry['id']}: the text is only a number; it would cover the same number anywhere on the slide")
            if not pattern(entry["text"]).search(text):
                found.append(f"{entry['id']}: slide {nr} does not say {entry['text']!r}")
            if missing := numbers(entry["text"]) - known(entry):
                found.append(f"{entry['id']}: {', '.join(sorted(missing))} is in no quoted source and not derived")
            texts.append(entry["text"])
        names = {e["id"]: e for e in own}
        found += check_drawings(slide, names)
        found += check_run(root, slide, names)
        found += [f"slide {nr}: the excerpt {c} is no code entry of the slide" for c in slide["code"] if names.get(c, {}).get("kind") != "code"]
        for entry in own:
            if "at" in entry and (missing := {str(n) for n in entry["at"]} - known(entry)):
                found.append(f"{entry['id']}: its marks stand at {', '.join(sorted(missing, key=int))}, which its sources do not hold")
            if "dots" in entry:
                if missing := {str(n) for n in entry["dots"]} - known(entry):
                    found.append(f"{entry['id']}: its dots show {', '.join(sorted(missing))}, which its sources do not hold")
                if not any(g["entry"] == entry["id"] for g in slide["dots"]):
                    found.append(f"{entry['id']}: slide {nr} draws no dots for it")
            if "round" in entry and round_counts(root, *entry["round"]) != entry["dots"]:
                found.append(f"{entry['id']}: the export of the round counts {round_counts(root, *entry['round'])}, the ledger says {entry['dots']}")
        for src in slide["images"]:
            entry = next((e for e in own if e.get("picture") == src), None)
            picture = root / FOLDER / src
            if entry is None:
                found.append(f"slide {nr}: the picture {src} has no entry")
            elif not picture.is_file() or sha(picture) != entry["picture_sha256"]:
                found.append(f"{entry['id']}: {src} is not the picture its entry was read from")
            elif missing := numbers(entry.get("shows", "")) - known(entry):
                found.append(f"{entry['id']}: the picture shows {', '.join(sorted(missing))}, which no source of it holds")
        shown = [squeeze(t) for t in [*(e.get("text") or "" for e in own), *ledger["allow"].get(nr, [])]]
        for label in slide["labels"]:
            # a description says what the slide shows, not another number of the same source
            strange = numbers(label) - set().union(*map(numbers, shown))
            strange |= {pair for pair in PAIR.findall(squeeze(label)) if not any(pattern(pair).search(t) for t in shown)}
            found += [f"slide {nr}: {n} stands in a description and in no text of the slide: {label[:70]!r}" for n in sorted(strange)]
        for allowed in ledger["allow"].get(nr, []):
            if not pattern(allowed).search(text):
                found.append(f"slide {nr}: allowed but not there: {allowed!r}")
            texts.append(allowed)
        for covered in sorted(texts, key=len, reverse=True):
            text = pattern(covered).sub(" ", text)
        text = PAGE_NAME.sub(" ", text)
        for m in NUMBER.finditer(text):
            found.append(f"slide {nr}: {m.group()} is in no entry of the ledger: ...{text[max(0, m.start() - 40) : m.end() + 25]}...")
    for entry in entries:
        if entry["slide"] not in {s["nr"] for s in slides} and not re.fullmatch(r"D\d*|F\d+", entry["slide"]):
            found.append(f"{entry['id']}: there is no slide {entry['slide']}")
    return found


def check_references(name: str, text: str, slides: list[dict]) -> list[str]:
    """«Folie 9» and «A2.1» have to exist; A2 stands for A2.1 and what follows it."""
    pages = {s["nr"] for s in slides}
    known_names = pages | {nr.split(".")[0] for nr in pages}
    asked = SLIDE_NAME.findall(text) + PAGE_NAME.findall(text)
    return [f"{name}: there is no slide {nr}" for nr in sorted(set(asked) - known_names)]


def sections(text: str, heading: re.Pattern) -> list[tuple[re.Match, str]]:
    marks = list(heading.finditer(text))
    ends = [m.start() for m in re.finditer(r"^##? ", text, re.MULTILINE)] + [len(text)]
    return [(m, text[m.end() : next(e for e in ends if e > m.start())]) for m in marks]


NOT_A_FIGURE = re.compile(
    r"```.*?```|`[^`]*`|<https?:[^>]*>|\]\([^)]*\)|^#+ [^\n]*$|^\s*\d+\. |\bFolien? A?\d+(?:\.\d+)?(?: bis A?\d+(?:\.\d+)?)?"
    r"|\bSchritte? \d+(?: bis \d+)?|\bA\d(?:\.\d)?(?: bis A\d(?:\.\d)?)?",
    re.MULTILINE | re.DOTALL,
)


def check_script_rest(text: str, ledger: dict) -> list[str]:
    """Instructions, tables and the glossary: every number in them stands in an entry with the slide D, or is allowed there."""
    rest = NOT_A_FIGURE.sub(" ", "\n".join(line for line in text.split("\n") if not line.lstrip().startswith(">")))
    own = [e for e in ledger["entries"] if e["slide"].startswith("D")]
    allowed = set().union(*(known(e) for e in own), *(numbers(a) for k, v in ledger["allow"].items() if k.startswith("D") for a in v))
    return [f"drehbuch.md: {n} stands outside the spoken text and in no entry of the script" for n in sorted(numbers(rest) - allowed)]


def check_script(text: str, slides: list[dict], ledger: dict) -> list[str]:
    found, at = [], 0
    talk = [s for s in slides if s["time"]]
    parts = sections(text, PART)
    if [m.group(1) for m, _ in parts] != [s["nr"] for s in talk]:
        found.append(f"drehbuch.md: Folie {[m.group(1) for m, _ in parts]} is not the talk of folien.html {[s['nr'] for s in talk]}")
    for m, body in parts:
        nr, begin, end = m.group(1), seconds(m.group(2)), seconds(m.group(3))
        if begin != at or end <= begin:
            found.append(f"drehbuch.md: Folie {nr} runs {m.group(2)} bis {m.group(3)}, the one before ends at {clock(at)}")
        at = end
        slide = next((s for s in talk if s["nr"] == nr), None)
        if slide and slide["time"] != f"{m.group(2)}-{m.group(3)}":
            found.append(f"drehbuch.md: Folie {nr} runs {m.group(2)} bis {m.group(3)}, folien.html says {slide['time']}")
        if steps := list(STEP.finditer(body)):
            step_at = seconds(steps[0].group(2))  # words of the slide itself may come before its first step
            if step_at != begin and not (step_at > begin and re.search(r"^>", body[: steps[0].start()], re.MULTILINE)):
                found.append(f"drehbuch.md: the Schritte of Folie {nr} start at {steps[0].group(2)}, not at {m.group(2)}, and no spoken line stands before them")
            for s in steps:
                if seconds(s.group(2)) != step_at:
                    found.append(f"drehbuch.md: Schritt {s.group(1)} of Folie {nr} starts at {s.group(2)}, not at {clock(step_at)}")
                step_at = seconds(s.group(3))
            if step_at != end:
                found.append(f"drehbuch.md: the Schritte of Folie {nr} end at {clock(step_at)}, not at {m.group(3)}")
        spoken = SLIDE_NAME.sub(" ", " ".join(line[1:] for line in body.split("\n") if line.startswith(">")))
        own = [e for e in ledger["entries"] if e["slide"] in (nr, f"D{nr}")]
        allowed = set().union(*(known(e) for e in own), *(numbers(a) for k in (nr, f"D{nr}") for a in ledger["allow"].get(k, [])))
        for n in sorted(numbers(spoken) - allowed):
            found.append(f"drehbuch.md: {n} is spoken at Folie {nr} and stands in no entry of it")
    found += check_script_rest(text, ledger)
    if at != TALK_SECONDS:
        found.append(f"drehbuch.md: the talk ends at {clock(at)}, not at {clock(TALK_SECONDS)}")
    return found


def check_questions(text: str, ledger: dict) -> list[str]:
    found = []
    for m, body in sections(text, QUESTION):
        nr = m.group(1)
        own = [e for e in ledger["entries"] if e["slide"] == nr]
        answer = m.group(2) + "\n" + "\n".join(line for line in body.split("\n") if not line.startswith("Quelle"))
        allowed = set().union(*(known(e) for e in own), *(numbers(a) for a in ledger["allow"].get(nr, [])))
        for n in sorted(numbers(SLIDE_NAME.sub(" ", answer)) - allowed):
            found.append(f"fragenliste.md: {n} in {nr} stands in no entry of it")
        if not own:
            found.append(f"fragenliste.md: {nr} has no entry in the ledger")
        if "Quelle" not in body:
            found.append(f"fragenliste.md: {nr} names no source")
    return found


# --- words -------------------------------------------------------------------------------------------------


def check_words(root: Path) -> tuple[list[str], list[str]]:
    folder, texts, notes, found = root / FOLDER, {}, [], []
    for name in ("folien.html", "drehbuch.md", "fragenliste.md", "belege.json", "README.md"):
        if (folder / name).is_file():
            texts[name] = (folder / name).read_text(encoding="utf-8")
    if (folder / PDF).is_file() and shutil.which("pdftotext"):
        run = subprocess.run(["pdftotext", "-layout", str(folder / PDF), "-"], capture_output=True, check=False)
        texts[PDF] = run.stdout.decode("utf-8", "replace")
    else:
        notes.append(f"note: the text of {PDF} was not read (no PDF yet, or pdftotext is missing)")
    for name in ("folien.html", "drehbuch.md", "fragenliste.md"):
        for n, line in enumerate(texts.get(name, "").split("\n"), 1):
            if "\u2014" in line or "\u00df" in line:
                found.append(f"{name}:{n}: an em-dash or a sharp s")
    tool = root / "tools" / "ffhs_copy.py"
    if not tool.is_file():
        return found, [*notes, "note: the word check did not run, tools/ffhs_copy.py is not here"]
    spec = importlib.util.spec_from_file_location("ffhs_copy", tool)
    words = importlib.util.module_from_spec(spec)
    sys.modules["ffhs_copy"] = words
    keep, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    spec.loader.exec_module(words)
    sys.dont_write_bytecode = keep
    for name, text in texts.items():
        if words.names_course(text):
            found.append(f"{name}: names what the copy tool's course rule forbids")
        for at in words.tool_hits(text):
            found.append(f"{name}:{text.count(chr(10), 0, at) + 1}: a word of the word rule of the copy tool")
    return found, notes


# --- the generated parts -----------------------------------------------------------------------------------


def declaration(root: Path) -> list[tuple[str, list[str], str]]:
    """(tool, model IDs, the ID column) per row of the first table of README.md that has a column for the model."""
    path = root / "README.md"
    lines = path.read_text(encoding="utf-8").split("\n") if path.is_file() else []
    rows, column = [], None
    for line in lines:
        if line.startswith("## ") and rows:
            break
        if not line.lstrip().startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if column is None:
            column = next((i for i, c in enumerate(cells) if re.search(r"(?i)\bmodell?\b", c)), None)
        elif not set("".join(cells)) <= set("-: ") and len(cells) > column:
            ids = [i for i in MODEL_ID.findall(cells[column]) if re.search(r"\d", i) and not A_FILE.search(i)]
            rows.append((re.sub(r"[*`]|\]\([^)]*\)|\[", "", cells[0]), list(dict.fromkeys(ids)), cells[column]))
    return rows


def tools_html(root: Path) -> str:
    groups: dict[str, tuple[str, list[str]]] = {}
    missing = set()
    for tool, ids, column in declaration(root):
        name, purpose = next(((n, p) for key, n, p in TOOLS if tool.lower().startswith(key)), (tool, ""))
        have = groups.setdefault(name, (purpose, []))[1]
        have += [i for i in ids if i not in have]
        if re.search(r"(?i)not recorded|nicht festgehalten", column):
            missing.add(name)
    rows = []
    for name, (purpose, _) in groups.items():
        rows.append(f"<li><b>{html.escape(name)}</b> <span>{html.escape(purpose)}</span></li>")
    every = list(dict.fromkeys(i for _, ids in groups.values() for i in ids))
    shown = " ".join(f"<code>{html.escape(i)}</code>" for i in every)
    note = " <span>Teils ohne genaue ID, siehe README.</span>" if missing else ""
    rows.append(f'<li class="modelle"><b>Modelle</b> {shown}{note}</li>')
    return "\n" + "\n".join(rows) + "\n"


def round_counts(root: Path, number: int, part: str, folder: str = ROUNDS) -> list[int]:
    """[filled, all] of one of the three rounds: `alt` the answers that stood in round 1, `neu` the others, `alle` both.
    Filled is an answer the author found correct, complete and useful. Round 3 counts only the answers that were
    incomplete in round 2."""
    answers = [json.loads((root / folder / f"round-{n}/export.json").read_text(encoding="utf-8"))["answers"] for n in (1, 2, 3)]
    keys = [k for k in answers[number - 1] if number < 3 or answers[1].get(k, {}).get("vollstaendig", "ja") != "ja"]
    keys = [k for k in keys if part == "alle" or (k in answers[0]) == (part == "alt")]
    good = [all(answers[number - 1][k][q] == "ja" for q in ("korrekt", "vollstaendig", "brauchbar")) for k in keys]
    return [sum(good), len(good)]


def dots_svg(entry: dict, group: dict) -> str:
    """The dots of one entry, the filled ones first, the last `neu` of them marked as new. data-lage is, for `punkt`,
    x y per-row step-x step-y radius; for `zehner`, x y step gap-between-blocks radius, ten to a block of two columns;
    for `strich`, x y per-row step-x step-y width height; for `kachel` the same, a square whose outline stays inside."""
    place, (full, most), form, shapes = [float(v) for v in group["place"].split()], entry["dots"], group["form"], []
    for i in range(most):
        look = "leer" if i >= full else "neu" if i >= full - entry.get("neu", 0) else "voll"
        if form == "zehner":
            step, gap, r = place[2:]
            x, y = place[0] + i // 10 * (2 * step + gap) + i % 2 * step, place[1] + i % 10 // 2 * step
        else:
            x, y, r = place[0] + i % int(place[2]) * place[3], place[1] + i // int(place[2]) * place[4], place[5]
        if form == "strich":
            shapes.append(f'<rect class="{look}" x="{x:.1f}" y="{y:.1f}" width="{r:g}" height="{place[6]:g}" rx="2"/>')
        elif form == "kachel":
            inset = 1 if look == "leer" else 0
            shapes.append(f'<rect class="{look}" x="{x + inset:.1f}" y="{y + inset:.1f}" width="{r - 2 * inset:g}" height="{place[6] - 2 * inset:g}" rx="{4 - inset}"/>')
        else:
            shapes.append(f'<circle class="{look}" cx="{x:.1f}" cy="{y:.1f}" r="{r if i < full else r - 1.25:g}"/>')
    return "".join(shapes)


def chapter(root: Path, nr: str) -> Path | None:
    return next(iter(sorted((root / "docs/architecture").glob(f"{int(nr):02d}-*.md"))), None)


def anchors(file: Path) -> set[str]:
    """The anchors of the headings of a page, as GitHub writes them."""
    text = re.sub(r"```.*?```", "", file.read_text(encoding="utf-8"), flags=re.DOTALL)
    return {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in HEADING.findall(text)}


def chapters_of(slide: dict) -> list[tuple[str, str]]:
    """(chapter, anchor or empty) for every item of data-arc42, such as `4,10#lora-experiment`."""
    return [(item.partition("#")[0].strip(), item.partition("#")[2].strip()) for item in slide["arc42"].split(",") if item.strip()]


def generated(root: Path, name: str, slide: dict, ledger: dict) -> str:
    if name == "arc42":
        chapters = []
        for nr, anchor in chapters_of(slide):
            file = chapter(root, nr)
            href = f"../{file.relative_to(root).as_posix()}" + (f"#{anchor}" if anchor else "") if file else ""
            chapters.append(f'<a href="{href}">{nr}</a>' if file else nr)
        return "arc42, Kapitel " + " und ".join(chapters) if chapters else ""
    if name == "journey":
        file = "docs/journey.md"
        href = f"../{file}" + (f"#{slide['journey']}" if slide["journey"] else "")
        return f'<a href="{href}">{file}</a>' if (root / file).is_file() else file
    if name == "tools":
        return tools_html(root)
    if name.startswith("punkte:"):
        entry = next(e for e in ledger["entries"] if e["id"] == name[7:])
        return dots_svg(entry, next(g for g in slide["dots"] if g["entry"] == name[7:]))
    if name.startswith("code:"):
        source = next(e for e in ledger["entries"] if e["id"] == name[5:])["sources"][0]
        return html.escape(f"{source['path']}, {line_names(root, source)}")
    raise SystemExit(f"folien.html: unknown generated part {name}")


def renewed(root: Path) -> tuple[str, str]:
    """folien.html as it is, and with every generated part made again."""
    text = (root / FOLDER / "folien.html").read_text(encoding="utf-8")
    ledger = json.loads((root / FOLDER / "belege.json").read_text(encoding="utf-8"))
    slides = {s["nr"]: s for s in Deck(text).slides}
    nr = ""
    out, at = [], 0
    for m in re.finditer(rf'<section[^>]*\bdata-nr="([\w.]+)"|{GENERATED.pattern}', text, re.DOTALL):
        if m.group(1):
            nr = m.group(1)
            continue
        out += [text[at : m.start()], f"<!-- gen:{m.group(2)} -->{generated(root, m.group(2), slides[nr], ledger)}<!-- /gen -->"]
        at = m.end()
    return text, "".join(out) + text[at:]


def renew(root: Path) -> bool:
    old, new = renewed(root)
    if old != new:
        (root / FOLDER / "folien.html").write_text(new, encoding="utf-8")
    return old != new


def check_generated(root: Path, slides: list[dict]) -> list[str]:
    """What --final refuses. Without it these are notes."""
    found = []
    text, new = renewed(root)
    for slide in slides:
        for nr, anchor in chapters_of(slide):
            file = chapter(root, nr)
            if not file:
                found.append(f"Folie {slide['nr']}: no file for arc42 chapter {nr} under docs/architecture/")
            elif anchor and anchor not in anchors(file):
                found.append(f"Folie {slide['nr']}: {file.name} has no heading with the anchor #{anchor}")
        journey = root / "docs/journey.md"
        if slide["journey"] and journey.is_file() and slide["journey"] not in anchors(journey):
            found.append(f"Folie {slide['nr']}: docs/journey.md has no heading with the anchor #{slide['journey']}")
    parts = dict(zip([s["nr"] for s in slides], re.split(r'(?=<section[^>]*class="slide)', text)[1:], strict=True))
    for nr, part in parts.items():
        if "gen:journey" in part and '<a href="../docs/journey.md' not in part:
            found.append(f"Folie {nr}: no link to docs/journey.md" + ("" if (root / "docs/journey.md").is_file() else ", the file is not there"))
        if "gen:tools" in part:
            shown = set(re.findall(r"<code>([^<]+)</code>", next(m.group(2) for m in GENERATED.finditer(part) if m.group(1) == "tools")))
            declared = {i for _, ids, _ in declaration(root) for i in ids}
            if not declared:
                found.append(f"Folie {nr}: README.md holds no declaration with a column for the model ID")
            for i in sorted(declared - shown):
                found.append(f"Folie {nr}: the declaration names {i}, the slide does not")
            for i in sorted(shown - declared):
                found.append(f"Folie {nr}: the slide names {i}, the declaration does not")
    if text != new:
        found.append("folien.html: a generated part is out of date; the export renews it")
    return found


# --- pictures of the pages ---------------------------------------------------------------------------------


def pages(root: Path, older: Path) -> list[int]:
    with tempfile.TemporaryDirectory() as tmp:
        shots = []
        for name, pdf in (("old", older), ("new", root / FOLDER / PDF)):
            (Path(tmp) / name).mkdir()
            subprocess.run(["pdftoppm", "-r", "72", "-png", str(pdf), f"{tmp}/{name}/p"], check=True)
            files = sorted((Path(tmp) / name).iterdir(), key=lambda p: int(p.stem.rpartition("-")[2]))
            shots.append([p.read_bytes() for p in files])
    old, new = shots
    return [n + 1 for n in range(max(len(old), len(new))) if n >= len(old) or n >= len(new) or old[n] != new[n]]


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--reanchor", action="store_true")
    parser.add_argument("--renew", action="store_true")
    parser.add_argument("--pages", type=Path, metavar="PDF")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    options = parser.parse_args(arguments)
    root, folder = options.root, options.root / FOLDER
    if options.pages:
        differ = pages(root, options.pages)
        print("pages that differ: " + (", ".join(map(str, differ)) or "none"))
        return 0
    ledger_file = folder / "belege.json"
    ledger = json.loads(ledger_file.read_text(encoding="utf-8"))
    if options.reanchor:
        before = json.dumps(ledger)
        left = reanchor(root, ledger)
        if json.dumps(ledger) != before:
            ledger_file.write_text(json.dumps(ledger, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        for line in left:
            print(f"decide by hand: {line}")
        print(f"reanchored: {sum(len(e['sources']) for e in ledger['entries']) - len(left)} places, {len(left)} left to a person")
        return 1 if left else 0
    if options.renew:
        print("generated parts: " + ("renewed" if renew(root) else "up to date"))
        return 0
    slides = Deck((folder / "folien.html").read_text(encoding="utf-8")).slides
    found, changed = check_sources(root, ledger["entries"])
    found += check_slides(root, slides, ledger)
    found += check_script((folder / "drehbuch.md").read_text(encoding="utf-8"), slides, ledger)
    found += check_questions((folder / "fragenliste.md").read_text(encoding="utf-8"), ledger)
    for name in ("drehbuch.md", "fragenliste.md"):
        found += check_references(name, (folder / name).read_text(encoding="utf-8"), slides)
    for slide in slides:
        found += check_references(f"slide {slide['nr']}", slide["text"], slides)
    words, notes = check_words(root)
    found += words
    parts = check_generated(root, slides)
    if options.final:
        found += parts
    else:
        notes += [f"note: {p}" for p in parts]
    for nr, allowed in ledger["allow"].items():
        print(f"allowed without an entry, {nr}: {'; '.join(allowed)}")
    for path in changed:
        print(f"changed: {path} (the quoted words still stand at their line)")
    for line in [*notes, *(f"FINDING {f}" for f in found)]:
        print(line)
    print(f"{len(slides)} slides, {len(ledger['entries'])} entries, {len(found)} findings")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
