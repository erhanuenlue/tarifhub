#!/usr/bin/env python3
"""docs_navigation: the links between the pages of the documentation, written into the pages.

A repository's file view shows Markdown and no menu, so each page carries its own way on. The nav of docs/mkdocs.yml
is the one source for which pages belong to the documentation and in which order; title and status come from the
pages. A new page needs a nav entry and one run of this script. Standard library only, no git.

    python3 tools/docs_navigation.py            # write the blocks
    python3 tools/docs_navigation.py --check    # write nothing, name every missing or stale block and every link to a
                                                # heading that GitLab and GitHub do not find, but in SEALED, exit 1

Every block stands between two comment lines, <!-- NAME:start --> and <!-- NAME:end -->:

  page-navigation-top  on every nav page under its heading, and
  page-navigation-end  at its end: previous page, contents, next page; on an ADR page also the register.
                       The script places these two itself and takes them out of a page that left the nav.
  chapters             docs/index.md and docs/architecture/README.md: the chapters, empty while the nav has none
  contents             docs/index.md: the other pages, by the top-level groups of the nav
  adr-register         docs/adr/README.md and every nav page that holds the two lines: number, title, status
  evidence-records     docs/evidence/README.md: the records a nav page links, except those that exclude_docs keeps out
                       of the documentation. A record is a page directly in docs/evidence/ or the README.md of a folder there.

The script fills the last four only between lines that stand in the page already. A page it cannot read safely (half
a pair of lines, no heading, an ADR without a status) is an error: then it writes no page at all.
"""

from __future__ import annotations

import argparse
import dataclasses
import fnmatch
import functools
import posixpath
import re
import sys
import unicodedata
import urllib.parse
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
CONTENTS, CHAPTER_LIST, REGISTER, RECORDS = "index.md", "architecture/README.md", "adr/README.md", "evidence/README.md"
TOP, END = "page-navigation-top", "page-navigation-end"
BLOCKS = (TOP, END, "chapters", "contents", "adr-register", "evidence-records")
REQUIRED = {CONTENTS: ("chapters", "contents"), CHAPTER_LIST: ("chapters",), REGISTER: ("adr-register",), RECORDS: ("evidence-records",)}

MARKER = re.compile(rf"^<!-- ({'|'.join(BLOCKS)}):(start|end) -->\s*$")
FENCE = re.compile(r"^[ \t>]*(`{3,}|~{3,})")
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?\s*$")
# Fixed before a measurement, its SHA-256 stands in the results: one link of it opens its page at the top.
SEALED = ("evidence/2026-12-25-causal-judges/plan.md",)
LINK = re.compile(r"\]\(\s*<?([^)\s>]+)|^ {0,3}\[[^\]]+\]:\s*<?([^\s>]+)")


class Unusable(Exception):
    """What the script cannot read safely. Nothing is written."""


# --- docs/mkdocs.yml ----------------------------------------------------------------------------------------------
# Read without a YAML library: the file holds a !!python tag, and the script runs with the standard library alone.


@dataclasses.dataclass(frozen=True)
class Entry:
    group: str  # title of the top-level nav group, "" for a page beside the groups
    path: str  # relative to docs/


def section(config: str, key: str) -> list[tuple[int, str]]:
    """(line number, line) of everything that belongs to a top-level key."""
    found, inside = [], False
    for n, line in enumerate(config.splitlines(), 1):
        if re.match(r"[^\s#-]", line):
            inside = line.startswith(f"{key}:")
        elif inside:
            found.append((n, line))
    return found


def unquoted(text: str) -> str:
    text = text.strip()
    if len(text) > 1 and text[0] == text[-1] == "'":
        return text[1:-1].replace("''", "'")
    if len(text) > 1 and text[0] == text[-1] == '"':
        return re.sub(r"\\(.)", r"\1", text[1:-1])
    return text


def nav_entries(config: str) -> list[Entry]:
    entries: list[Entry] = []
    groups: list[tuple[int, str]] = []  # the open groups: indentation, title
    for n, raw in section(config, "nav"):
        line = re.sub(r"(\"(?:[^\"\\]|\\.)*\"|'[^']*')|(?:^|\s)#.*", lambda m: m.group(1) or "", raw)  # a comment, not a # in quotes
        if not line.strip():
            continue
        item = re.match(r"^(\s*)-\s+(.*\S)\s*$", line)
        if not item:
            raise Unusable(f"mkdocs.yml:{n}: this nav line is no list entry: {raw.strip()}")
        indent, rest = len(item.group(1)), item.group(2)
        titled = re.match(r"^(\"(?:[^\"\\]|\\.)*\"|'(?:[^']|'')*'|[^\"'].*?):(?:\s+(.*))?$", rest)
        title, target = (unquoted(titled.group(1)), unquoted(titled.group(2) or "")) if titled else ("", unquoted(rest))
        while groups and groups[-1][0] >= indent:
            groups.pop()
        if titled and not target:
            groups.append((indent, title))
        elif target.endswith(".md"):
            entries.append(Entry(groups[0][1] if groups else "", posixpath.normpath(target)))
        elif "://" not in target:
            raise Unusable(f"mkdocs.yml:{n}: this nav entry is neither a group, a Markdown page nor an address: {raw.strip()}")
    return entries


def excluded(path: str, patterns: list[str]) -> bool:
    """Does exclude_docs leave the page out? A pattern with a slash inside starts at docs/, any other holds at every
    depth, one slash at the end means a folder, * stays inside a path part."""
    parts = path.split("/")
    for pattern in patterns:
        folder, wanted = pattern.endswith("/"), pattern.strip("/").split("/")
        starts = [0] if "/" in pattern.rstrip("/") else range(len(parts))
        for start in starts:
            here = parts[start : start + len(wanted)]
            if len(here) == len(wanted) and all(map(fnmatch.fnmatchcase, here, wanted)) and (not folder or start + len(wanted) < len(parts)):
                return True
    return False


def exclude_patterns(config: str) -> list[str]:
    patterns = [line.strip() for _, line in section(config, "exclude_docs") if line.strip() and not line.strip().startswith("#")]
    for pattern in patterns:
        if pattern.startswith("!") or "**" in pattern or "[" in pattern:
            raise Unusable(f"mkdocs.yml: this script does not read the pattern {pattern} of exclude_docs")
    return patterns


# --- a page ----------------------------------------------------------------------------------------------------------


def prose(lines: list[str]) -> list[bool]:
    """Per line: is it text of the page, not part of a code block or of a comment over several lines?"""
    shown, fence, comment = [], "", False
    for line in lines:
        mark = FENCE.match(line)
        if comment:
            shown.append(False)
            comment = "-->" not in line
        elif fence:
            shown.append(False)
            if mark and mark.group(1)[0] == fence[0] and len(mark.group(1)) >= len(fence) and not line[mark.end() :].strip():
                fence = ""
        elif mark:
            shown.append(False)
            fence = mark.group(1)
        else:
            comment = line.lstrip().startswith("<!--") and "-->" not in line
            shown.append(not comment)
    return shown


def blocks(name: str, lines: list[str]) -> dict[str, tuple[int, int]]:
    """Block -> index of its first and its last line."""
    found: dict[str, tuple[int, int]] = {}
    is_open: tuple[str, int] | None = None
    for i, (line, shown) in enumerate(zip(lines, prose(lines))):
        mark = MARKER.match(line) if shown else None
        if not mark:
            continue
        block, side = mark.groups()
        if side == "start" and is_open is None and block not in found:
            is_open = (block, i)
        elif side == "end" and is_open and is_open[0] == block:
            found[block] = (is_open[1], i)
            is_open = None
        else:
            raise Unusable(f"{name}:{i + 1}: the line {line.strip()} has no partner here, or the block stands twice")
    if is_open:
        raise Unusable(f"{name}:{is_open[1] + 1}: the block {is_open[0]} has no end line")
    return found


def without_navigation(text: str, name: str = "page") -> str:
    """The page without its two navigation lines and the empty line above each, the way it was before them."""
    lines = text.split("\n")
    found = blocks(name, lines)
    for first, last in sorted((found[b] for b in (TOP, END) if b in found), reverse=True):
        if first and not lines[first - 1].strip():
            first -= 1
        del lines[first : last + 1]
    return "\n".join(lines)


def plain(markdown: str) -> str:
    """Heading text without link targets."""
    return re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", markdown).strip()


def gitlab(heading: str) -> str:
    """The anchor GitLab and GitHub give a heading. Punctuation goes and every space becomes a hyphen: 14 · 71 is 14--71."""
    text = re.sub(r"<[^>]+>|[`*]", "", plain(heading)).strip().lower()
    slug = re.sub(r"[^\w\- ]", "", text).replace(" ", "-")
    return f"anchor-{slug}" if slug.isdigit() else slug


def anchor(headings: list[str], n: int) -> str:
    """The anchor of the n-th heading, or "" when GitLab and the site give it different ones."""
    def of(rule) -> str:
        before = [rule(h) for h in headings[: n + 1]]
        return before[-1] if before[-1] not in before[:-1] else ""  # repeated: -1 in GitLab, _1 on the site

    def site(heading: str) -> str:
        bare = unicodedata.normalize("NFKD", re.sub(r"[`*]", "", plain(heading))).encode("ascii", "ignore").decode()
        return re.sub(r"[-\s]+", "-", re.sub(r"[^\w\s-]", "", bare).strip().lower())

    return of(gitlab) if of(gitlab) == of(site) else ""


class Page:
    def __init__(self, docs: Path, path: str) -> None:
        self.path, self.name = path, f"{docs.name}/{path}"
        file = docs / path
        if not file.is_file():
            raise Unusable(f"{self.name}: there is no such page")
        with file.open(encoding="utf-8", newline="") as handle:  # line ends stay as they are
            self.text = handle.read()
        self.lines = self.text.split("\n")
        self.blocks = blocks(self.name, self.lines)
        shown = prose(self.lines)
        self.headings = [(i, len(m.group(1)), m.group(2)) for i, line in enumerate(self.lines) if shown[i] and (m := HEADING.match(line))]
        first = [text for _, level, text in self.headings if level == 1]
        if not first:
            raise Unusable(f"{self.name}: the page has no heading of the first level")
        self.title = plain(first[0])
        self.number = 0
        if fnmatch.fnmatchcase(path, "architecture/[0-9]*.md"):
            self.number = int(re.match(r"\d+", posixpath.basename(path)).group(0))
            self.title = re.sub(rf"^0*{self.number}(?:\.|\)| ·)?\s+", "", self.title)
            if len(first) > 1:
                raise Unusable(f"{self.name}: a chapter has one heading of the first level, or the site counts it twice")
        self.adr, self.status = "", ""
        if fnmatch.fnmatchcase(path, "adr/[0-9]*.md"):
            named = re.match(r"(ADR-(\d+)):\s+(.*)", self.title)
            if not named or not posixpath.basename(path).startswith(f"{named.group(2)}-"):
                raise Unusable(f"{self.name}: the heading does not start with the number of the file name, as in 'ADR-020: ...'")
            self.adr, self.decision = named.group(1), named.group(3)
            self.status = self._status(shown)

    @property
    def label(self) -> str:
        return f"{self.number}. {self.title}" if self.number else self.title

    def _status(self, shown: list[bool]) -> str:
        """The words of the page's own status line before its first bracket."""
        for line, is_text in zip(self.lines, shown):
            told = re.match(r"^\W*Status:\W*(.*)", line) if is_text else None
            if told:
                status = re.split(r"\(|\s·\s", told.group(1))[0].strip(" *_\r")
                if status:
                    return status
                break
        raise Unusable(f"{self.name}: the page has no status line, as in '*Status: Accepted · Date: ...*'")

    def linked(self) -> list[str]:
        """Path under docs/ of everything the page links itself, generated blocks and code left out."""
        generated = {i for first, last in self.blocks.values() for i in range(first, last + 1)}
        found = []
        for i, shown in enumerate(prose(self.lines)):
            if shown and i not in generated:
                for match in LINK.finditer(re.sub(r"(`+)(?!`).*?(?<!`)\1(?!`)", "", self.lines[i])):
                    target = urllib.parse.unquote((match.group(1) or match.group(2)).split("#")[0].split("?")[0])
                    if target and not re.match(r"[a-z][a-z0-9+.-]*:|/", target, re.IGNORECASE):
                        found.append(posixpath.normpath(posixpath.join(posixpath.dirname(self.path), target)))
        return found


# --- what the blocks say ------------------------------------------------------------------------------------------------


def link(page: Page, target: str, text: str, anchor_name: str = "") -> str:
    relative = urllib.parse.quote(posixpath.relpath(target, posixpath.dirname(page.path) or "."))
    text = re.sub(r"([][])", r"\\\1", text)
    return f"[{text}]({relative}{'#' if anchor_name else ''}{anchor_name})"


def cell(text: str) -> str:
    return text.replace("|", "\\|")


class Documentation:
    def __init__(self, docs: Path) -> None:
        self.docs = docs
        config = (docs / "mkdocs.yml").read_text(encoding="utf-8")
        entries, self.patterns = nav_entries(config), exclude_patterns(config)
        paths = [e.path for e in entries]
        if CONTENTS not in paths:
            raise Unusable(f"mkdocs.yml: the nav does not hold the contents page {CONTENTS}")
        for path in paths:
            if paths.count(path) > 1 or excluded(path, self.patterns):
                raise Unusable(f"mkdocs.yml: the nav page {path} stands there twice, or exclude_docs leaves it out")
        self.pages = [Page(docs, path) for path in paths]
        self.groups = {e.path: e.group for e in entries}
        self.chapters = [p for p in self.pages if p.number]
        if [p.number for p in self.chapters] != list(range(1, len(self.chapters) + 1)):
            raise Unusable("mkdocs.yml: the chapters do not stand as 1, 2, 3 and so on in the nav, and the site numbers them that way")
        self.others = [Page(docs, path) for path in REQUIRED if path not in paths]

    def navigation(self, page: Page) -> str:
        i = self.pages.index(page)
        parts = [f"Previous: {link(page, self.pages[i - 1].path, self.pages[i - 1].label)}"] if i else []
        parts += [link(page, CONTENTS, "Contents")] if page.path != CONTENTS else []
        parts += [link(page, REGISTER, "Decision register")] if page.adr else []
        parts += [f"Next: {link(page, self.pages[i + 1].path, self.pages[i + 1].label)}"] if i + 1 < len(self.pages) else []
        return " · ".join(parts)

    def body(self, page: Page, block: str) -> list[str]:
        return getattr(self, "_" + block.replace("-", "_"))(page)

    def _chapters(self, page: Page) -> list[str]:
        lines = ["### Architecture", ""] if self.chapters and page.path == CONTENTS else []
        for chapter in self.chapters:
            lines.append(f"- {link(page, chapter.path, chapter.label)}")
            texts = [text for _, _, text in chapter.headings]
            lines += [f"    - {link(page, chapter.path, plain(text), anchor(texts, n))}"
                      for n, (_, level, text) in enumerate(chapter.headings) if level == 2]
        return lines

    def _contents(self, page: Page) -> list[str]:
        grouped: dict[str, list[str]] = {}
        for other in self.pages:
            if not other.number and other.path != CONTENTS:
                grouped.setdefault(self.groups[other.path] or "Further pages", []).append(f"- {link(page, other.path, other.label)}")
        lines = [line for group, items in grouped.items() for line in ("", f"### {group}", "", *items)]
        return lines[1:]

    def _adr_register(self, page: Page) -> list[str]:
        rows = [f"| {link(page, p.path, p.adr)} | {cell(p.decision)} | {cell(p.status)} |" for p in self.pages if p.adr]
        return ["| ADR | Title | Status |", "| --- | --- | --- |", *rows] if rows else []

    def _evidence_records(self, page: Page) -> list[str]:
        records = set()
        for path in {path for p in self.pages for path in p.linked()}:
            path = path if path.endswith(".md") else f"{path}/README.md"
            parts = path.split("/")
            own = len(parts) == 2 and parts[1] != "README.md" or len(parts) == 3 and parts[2] == "README.md"
            if parts[0] == "evidence" and own and (self.docs / path).is_file() and not excluded(path, self.patterns):
                records.add(path)
        dated = sorted((m.group(0) if (m := re.match(r"\d{4}-\d\d-\d\d", path.split("/")[1])) else "", path) for path in records)
        rows = [f"| {date or 'running'} | {cell(link(page, path, Page(self.docs, path).title))} |" for date, path in dated]
        return ["| Date | Record |", "| --- | --- |", *rows] if rows else []

    def filled(self, page: Page) -> tuple[str, list[str]]:
        """The page as it should be, and what is wrong with it today."""
        wrong = []
        for block in REQUIRED.get(page.path, ()):
            if block not in page.blocks:
                raise Unusable(f"{page.name}: the block {block} is missing; add its lines <!-- {block}:start --> and <!-- {block}:end -->")
        lines, cr = list(page.lines), "\r" if page.lines[0].endswith("\r") else ""
        for block, (first, last) in sorted(page.blocks.items(), key=lambda item: item[1], reverse=True):
            if block in (TOP, END):
                continue
            if block != "adr-register" and block not in REQUIRED.get(page.path, ()):
                raise Unusable(f"{page.name}: the block {block} does not belong on this page")
            body = self.body(page, block)
            new = [line + cr for line in (["", *body, ""] if body else [])]
            if lines[first + 1 : last] != new:
                wrong.append(f"{page.name}: the block {block} is stale")
                lines[first + 1 : last] = new
        if page in self.pages:
            line = self.navigation(page)
            for block in (TOP, END):
                old = page.lines[slice(*page.blocks[block])] if block in page.blocks else None
                if old is None:
                    wrong.append(f"{page.name}: the block {block} is missing")
                elif [part.strip() for part in old[1:] if part.strip()] != [line]:
                    wrong.append(f"{page.name}: the block {block} is stale")
            lines = with_navigation(page.name, lines, line, cr)
        text = "\n".join(lines)
        if text != page.text and not wrong:
            wrong.append(f"{page.name}: a navigation line does not stand in its place")
        return text, wrong

    def left_over(self) -> list[tuple[Path, str, str]]:
        """Pages outside the nav that still carry navigation lines: file, text without them, what is wrong."""
        found, inside = [], {p.path for p in self.pages}
        for file in sorted(self.docs.rglob("*.md")):
            path = file.relative_to(self.docs).as_posix()
            if path in inside:
                continue
            with file.open(encoding="utf-8", errors="surrogateescape", newline="") as handle:
                text = handle.read()
            if f"<!-- {TOP}:" in text or f"<!-- {END}:" in text:
                rest = without_navigation(text, f"{self.docs.name}/{path}")
                if rest != text:
                    found.append((file, rest, f"{self.docs.name}/{path}: navigation lines on a page that is not in the nav"))
        return found


def with_navigation(name: str, lines: list[str], line: str, cr: str) -> list[str]:
    """The page with its two navigation lines where they belong; everything else stays as it is."""
    def block(which: str) -> list[str]:
        return [part + cr for part in ("", f"<!-- {which}:start -->", "", line, "", f"<!-- {which}:end -->")]

    bare = without_navigation("\n".join(lines), name).split("\n")
    shown = prose(bare)
    heading = next(i for i, text in enumerate(bare) if shown[i] and (m := HEADING.match(text)) and len(m.group(1)) == 1)
    head, rest = bare[: heading + 1], bare[heading + 1 :]
    while rest and not rest[-1].strip():
        rest.pop()
    gap = [cr] if rest and rest[0].strip() else []
    if cr and not head[-1].endswith(cr):
        head[-1] += cr
    if cr and rest and not rest[-1].endswith(cr):
        rest[-1] += cr
    new = [*head, *block(TOP), *gap, *rest, *block(END), ""]
    if {TOP, END} - set(blocks(name, new)):
        raise Unusable(f"{name}: a code block or a comment is open at the end of the page")
    return new


def plan(docs: Path) -> tuple[list[tuple[Path, str]], list[str]]:
    """The files to write with their new text, and every missing or stale block. Reads only."""
    documentation = Documentation(docs)
    changes, wrong = [], []
    for page in documentation.pages + documentation.others:
        text, problems = documentation.filled(page)
        wrong += problems
        if text != page.text:
            changes.append((docs / page.path, text))
    for file, text, problem in documentation.left_over():
        wrong.append(problem)
        changes.append((file, text))
    return changes, wrong


def lost_anchors(docs: Path) -> list[tuple[Path, int, str, str]]:
    """Links to a heading that GitLab and GitHub do not find: file, line, anchor, and the right one if it is certain.
    They open the page at its top and say nothing. The site is no witness: docs_hook.py translates anchors for it."""
    def shown(file: Path) -> list[tuple[int, str]]:
        lines = file.read_text(encoding="utf-8", errors="surrogateescape").split("\n")
        return [(n, line) for n, (line, text) in enumerate(zip(lines, prose(lines)), start=1) if text]

    @functools.cache
    def anchors(file: Path) -> set[str]:
        found: dict[str, int] = {}
        for name in (gitlab(m.group(2)) for _, line in shown(file) if (m := HEADING.match(line))):
            found[name] = found.get(name, -1) + 1
        own = {name for _, line in shown(file) for name in re.findall(r"<[^>]*\b(?:id|name)=\"([^\"]+)\"", line)}
        return own | set(found) | {f"{name}-{i}" for name, times in found.items() for i in range(1, times + 1)}

    lost = []
    for file in [*sorted(docs.parent.glob("*.md")), *sorted(docs.rglob("*.md"))]:
        if file.relative_to(docs.parent).as_posix() in {f"{docs.name}/{path}" for path in SEALED}:
            continue
        for n, line in shown(file):
            for match in LINK.finditer(re.sub(r"(`+)(?!`).*?(?<!`)\1(?!`)", "", line)):
                url = urllib.parse.urlsplit(match.group(1) or match.group(2))
                target = (file.parent / urllib.parse.unquote(url.path)).resolve() if url.path else file
                if url.scheme or url.netloc or not url.fragment or target.suffix != ".md" or not target.is_file():
                    continue
                names, name = anchors(target), urllib.parse.unquote(url.fragment)
                if name not in names:
                    alike = [other for other in names if re.sub("-+", "-", other) == re.sub("-+", "-", name)]
                    lost.append((file, n, url.fragment, alike[0] if len(alike) == 1 else ""))
    return lost


def problems(docs: Path = DOCS) -> list[str]:
    """What `--check` reports, for the hook of the site."""
    try:
        return plan(docs)[1] + [
            f"{file.relative_to(docs.parent).as_posix()}:{n}: GitLab and GitHub find no heading #{name}" + (f", write #{right}" if right else "")
            for file, n, name, right in lost_anchors(docs)
        ]
    except Unusable as error:
        return [str(error)]


def main(argv: list[str] | None = None, docs: Path = DOCS) -> int:
    parser = argparse.ArgumentParser(description="Write the navigation of the documentation into its pages.")
    parser.add_argument("--check", action="store_true", help="write nothing, name every missing or stale block, exit 1")
    check = parser.parse_args(argv).check
    try:
        changes, _ = plan(docs)
    except Unusable as error:
        print(f"docs_navigation: {error}. Nothing was written.", file=sys.stderr)
        return 1
    if check:
        wrong = problems(docs)
        for problem in wrong:
            print(problem)
        print(f"docs_navigation: {len(wrong)} finding(s)" + (", python3 tools/docs_navigation.py writes the blocks" if wrong else ""))
        return 1 if wrong else 0
    for file, text in changes:
        with file.open("w", encoding="utf-8", errors="surrogateescape", newline="") as handle:
            handle.write(text)
        print(f"written: {docs.name}/{file.relative_to(docs).as_posix()}")
    print(f"docs_navigation: {len(changes)} page(s) written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
