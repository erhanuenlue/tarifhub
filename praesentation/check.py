"""check: does every number of the talk still stand at the line of the source it names?

Standard library only. From the repository root:

    python3 praesentation/check.py                 check slides, script and question list against belege.json
    python3 praesentation/check.py --final         stricter: chapter links, journey link and the tools of the last slide have to be there
    python3 praesentation/check.py --reanchor      find every quoted substring again, write its line and SHA-256
    python3 praesentation/check.py --renew         renew the generated parts of folien.html (the export calls it)
    python3 praesentation/check.py --pages <old>   name the pages whose picture differs from an older PDF

belege.json holds one entry per figure: the slide, the text as it stands there, and per source the file, the line
and the exact words. A number of a slide has to lie inside the text of an entry of that slide, and a number of that
text has to stand in the quoted words, or `derived` says where it comes from. A bar, a line or a point in a drawing
has to sit where its value says, a group of dots has to hold the count of its entry, and a picture has to be the one
its entry was read from. The script and the question list are held to the same entries. Exit 0: all holds; 1: findings.
"""
import argparse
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
TALK_SECONDS = 11 * 60 + 15
ROUNDS = "docs/evidence/2026-12-26-product-answers"  # the three rounds in which the author judged answers of the product
CUT = "…"
NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
SLIDE_NAME = re.compile(r"\bFolien? (\d+)")
PAGE_NAME = re.compile(r"\bA\d(?:\.\d)?\b")
PAIR = re.compile(r"\d+(?:\.\d+)? von \d+")
GENERATED = re.compile(r"<!-- gen:([\w:.-]+) -->(.*?)<!-- /gen -->", re.DOTALL)
TIMES = r"(\d+:\d\d) bis (\d+:\d\d)"
PART = re.compile(rf"^## Folie ([\w.]+) · {TIMES} · (.+)$", re.MULTILINE)
STEP = re.compile(rf"^### Schritt (\d+) · {TIMES} · (.+)$", re.MULTILINE)
QUESTION = re.compile(r"^## (F\d+) · (.+)$", re.MULTILINE)
MODEL_ID = re.compile(r"`([A-Za-z][\w.:/-]*)`")
A_FILE = re.compile(r"\.(?:json|sh|md|py|ya?ml|toml|jinja)$")

# What a tool of the declaration in README.md did, in German, by the first words that fit. A row that fits none
# shows the name alone.
TOOLS = (
    ("claude code", "Claude Code", "Programmcode, Tests, Dokumentation"),
    ("openai codex", "OpenAI Codex", "unabhängige Prüfung, nur lesend"),
    ("independent reviews", "Prüfung vom 19. Dezember 2026", "Codex, ChatGPT, Gemini, Perplexity"),
    ("claude (anthropic)", "Claude", "Entwurf der Prüffragen, vom Autor geprüft"),
    ("four z4 judges", "Vier Prüfmodelle", "Urteile über Antworten"),
    ("diagram-design", "diagram-design, Archify", "Zeichnungen"),
    ("eraser", "Eraser", "frühere Zeichnungen"),
    ("context7", "Context7", "Nachschlagen in Dokumentation"),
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
                "nr": a.get("data-nr", ""), "time": a.get("data-zeit", ""), "arc42": a.get("data-arc42", ""),
                "text": "", "footer": "", "generated": "", "code": {}, "marks": [], "dots": [], "labels": [], "images": [], "wrong": [], "says": [],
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
        """A scale is <g class="skala" data-null="x of 0" data-voll="x of the most" data-max="the most">, a group of dots
        <g class="punkte" data-beleg="entry">. Everything drawn in one of the two belongs to an entry."""
        kinds = (a.get("class") or "").split()
        scale = next((g for g in reversed(self.groups) if g and "most" in g), None)
        dots = next((g for g in reversed(self.groups) if g and "full" in g), None)
        if tag == "g":
            group = None
            if "skala" in kinds:
                group = {"zero": float(a["data-null"]), "full_at": float(a["data-voll"]), "most": a["data-max"]}
            elif "punkte" in kinds:
                group = {"entry": a.get("data-beleg", ""), "form": a.get("data-form", ""), "place": a.get("data-lage", ""), "full": 0, "empty": 0}
                self.slide["dots"].append(group)
            self.groups.append(group)
        elif dots is not None:
            if tag not in ("circle", "rect") or ("voll" in kinds) == ("leer" in kinds):
                self.slide["wrong"].append(f"{dots['entry']}: a <{tag}> among its dots is neither full nor empty")
            dots["full"] += "voll" in kinds
            dots["empty"] += "leer" in kinds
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


def places(lines: list[str], quote: str) -> list[tuple[int, int]]:
    """Every (first, last) line where the quote stands. A quote of one line is a substring; one of several lines
    is an excerpt: whole lines without regard to white space, `…` for lines left out."""
    if "\n" not in quote:
        # a number at an edge of the quote has to begin or end there in the source too: 521 is not a part of 5210
        edge = r"(?<!\d)(?<!\d[.,:])" if quote[:1].isdigit() else ""
        whole = re.compile(edge + re.escape(quote) + (r"(?!\d)(?![.,:]\d)" if quote[-1:].isdigit() else ""))
        return [(n, n) for n, line in enumerate(lines, 1) if whole.search(line)]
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
        for chunk in wanted[1:]:
            at = next((i + len(chunk) for i in range(at, len(have)) if have[i : i + len(chunk)] == chunk), -1)
            if at < 0:
                break
        else:
            found.append((start + 1, at))
    return found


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
    """Bars, lines and points sit where their value says, and every group of dots holds the count of its entry."""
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
    for group in slide["dots"]:
        entry = own.get(group["entry"], {})
        if [group["full"], group["full"] + group["empty"]] != entry.get("dots"):
            found.append(f"{group['entry']!r}: {group['full']} filled of {group['full'] + group['empty']} dots, the ledger says {entry.get('dots')}")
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
        found += [f"slide {nr}: the excerpt {c} is no code entry of the slide" for c in slide["code"] if names.get(c, {}).get("kind") != "code"]
        for entry in own:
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
            step_at = begin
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
    for name, (purpose, ids) in groups.items():
        shown = " ".join(f"<code>{html.escape(i)}</code>" for i in ids)
        note = " <span>teils ohne festgehaltene ID</span>" if name in missing else ""
        rows.append(f"<li><b>{html.escape(name)}</b> <span>{html.escape(purpose)}</span> {shown}{note}</li>")
    return "\n" + "\n".join(rows) + "\n"


def rounds(root: Path, folder: str = ROUNDS) -> tuple[list[str], int, int, list[list[bool | None]]]:
    """The answers of the three rounds as columns, in one order for all rounds: (positions, how many of them stood in
    round 1, how many of those round 2 fills, per round and column filled / open / not judged). Filled is an answer
    the author found correct, complete and useful. Round 3 counts only the answers that were incomplete in round 2."""
    answers = [json.loads((root / folder / f"round-{n}/export.json").read_text(encoding="utf-8"))["answers"] for n in (1, 2, 3)]

    def good(n: int, key: str) -> bool:
        return all(answers[n][key][part] == "ja" for part in ("korrekt", "vollstaendig", "brauchbar"))

    old = [k for k in answers[1] if k in answers[0]]
    # what round 2 fills comes first, so that its open answers stand side by side next to the new ones
    old.sort(key=lambda k: (not good(1, k), good(0, k) != good(1, k)))
    columns = old + [k for k in answers[1] if k not in answers[0]]
    again = {k for k in columns if answers[1][k]["vollstaendig"] != "ja"}

    def state(n: int, key: str) -> bool | None:
        return good(n, key) if key in answers[n] and (n < 2 or key in again) else None

    return columns, len(old), sum(good(1, k) for k in old), [[state(n, k) for k in columns] for n in range(3)]


def round_part(root: Path, number: int, part: str, folder: str = ROUNDS) -> list[tuple[int, bool]]:
    """(column, filled) of one round: `alt` the answers of round 1, `neu` the new ones, `alle` both."""
    _, old, _, states = rounds(root, folder)
    first, last = {"alt": (0, old), "neu": (old, None), "alle": (0, None)}[part]
    return [(i, v) for i, v in list(enumerate(states[number - 1]))[first:last] if v is not None]


def round_counts(root: Path, number: int, part: str, folder: str = ROUNDS) -> list[int]:
    drawn = round_part(root, number, part, folder)
    return [sum(v for _, v in drawn), len(drawn)]


def dots_svg(root: Path, entry: dict, group: dict) -> str:
    """The dots of one entry. data-lage is, for `punkt`, x y per-row step-x step-y radius; for `strich`, x y per-row
    step-x step-y width height; for `runde`, x step gap-before-the-open-ones gap-before-the-new-ones radius y."""
    place, (full, most), shapes = [float(v) for v in group["place"].split()], entry["dots"], []

    def look(on: bool) -> str:
        return "voll" if on else "leer"

    if group["form"] == "runde":
        x, step, gap_open, gap_new, r, y = place
        _, old, filled, _ = rounds(root, *entry["round"][2:])
        for i, on in round_part(root, *entry["round"]):
            at = x + r + i * step + gap_open * (i >= filled) + gap_new * (i >= old)
            shapes.append(f'<circle class="{look(on)}" cx="{at:.1f}" cy="{y:g}" r="{r if on else r - 1.25:g}"/>')
    for i in range(most if group["form"] in ("punkt", "strich") else 0):
        x, y = place[0] + i % int(place[2]) * place[3], place[1] + i // int(place[2]) * place[4]
        if group["form"] == "punkt":
            shapes.append(f'<circle class="{look(i < full)}" cx="{x:.1f}" cy="{y:.1f}" r="{place[5] if i < full else place[5] - 1.25:g}"/>')
        else:
            shapes.append(f'<rect class="{look(i < full)}" x="{x:.1f}" y="{y:.1f}" width="{place[5]:g}" height="{place[6]:g}" rx="2"/>')
    return "".join(shapes)


def chapter(root: Path, nr: str) -> Path | None:
    return next(iter(sorted((root / "docs/architecture").glob(f"{int(nr):02d}-*.md"))), None)


def generated(root: Path, name: str, slide: dict, ledger: dict) -> str:
    if name == "arc42":
        chapters = []
        for nr in filter(None, slide["arc42"].split(",")):
            file = chapter(root, nr.strip())
            label = nr.strip()
            chapters.append(f'<a href="../{file.relative_to(root).as_posix()}">{label}</a>' if file else label)
        return "arc42, Kapitel " + " und ".join(chapters) if chapters else ""
    if name == "journey":
        file = "docs/journey.md"
        return f'<a href="../{file}">{file}</a>' if (root / file).is_file() else file
    if name == "tools":
        return tools_html(root)
    if name.startswith("punkte:"):
        entry = next(e for e in ledger["entries"] if e["id"] == name[7:])
        return dots_svg(root, entry, next(g for g in slide["dots"] if g["entry"] == name[7:]))
    if name.startswith("code:"):
        source = next(e for e in ledger["entries"] if e["id"] == name[5:])["sources"][0]
        return html.escape(f"{source['path']}, Zeilen {source['line']} bis {source.get('end', source['line'])}".replace(
            f", Zeilen {source['line']} bis {source['line']}", f", Zeile {source['line']}"))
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
        for nr in filter(None, slide["arc42"].split(",")):
            if not chapter(root, nr.strip()):
                found.append(f"Folie {slide['nr']}: no file for arc42 chapter {nr.strip()} under docs/architecture/")
    parts = dict(zip([s["nr"] for s in slides], re.split(r'(?=<section[^>]*class="slide)', text)[1:], strict=True))
    for nr, part in parts.items():
        if "gen:journey" in part and '<a href="../docs/journey.md">' not in part:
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
