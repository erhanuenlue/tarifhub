#!/usr/bin/env python3
"""ffhs_copy: build the folder for the FFHS submission from one commit, and refuse it while a finding stands.

Standard library only. External programs run where a file format needs one (git, gitleaks, tesseract,
rsvg-convert, pdftotext, pdftoppm); a missing program is a finding, never a silent skip.

    python3 tools/ffhs_copy.py build --commit origin/main --out ~/ffhs-abgabe/projektarbeit [--originals <folder>]
    python3 tools/ffhs_copy.py check --dir ~/ffhs-abgabe/projektarbeit --commit origin/main
    python3 tools/ffhs_copy.py abgrenzung --check
    python3 tools/ffhs_copy.py abgrenzung --write

`build` writes the tracked tree of the commit (git ls-tree and git cat-file: no export attribute and no
ignored local file can change it) into a staging folder beside --out, runs every rule on it and renames
it to --out only when no rule finds anything. It adds the seven originals of the BAG that the product reads (ORIGINALS)
and a notice on their source: from --originals, where they lie at the manifest's paths, or without it from the
repository itself. It opens no other file there and fetches none. `check` runs the same rules on a folder that already
exists. The report goes beside the folder, never into it, and names file, line and rule, never the text
around a finding. Exit 0: no finding; 1: findings (build delivers nothing); 2: refused.

Rules, by the id the report prints:
  excluded         the confirmed exclusions (EXCLUDE) are not in the copy, nor agent skills in any folder of it
  originals        the seven originals are there with the SHA-256 that data/manifests/bag-al.json of the commit pins, and
                   the notice beside them as this tool writes it; these eight files, by content, are all that the
                   rules `protected` and `inventory` let pass under data/raw/
  protected        no environment file, local evaluation material, rater's sheet, ignored file, link or submodule
  inventory        path, content and executable bit of every file are the commit's, without the protected and excluded
                   paths; no file is missing and none is added
  secret-scan      the repository's own gitleaks scan (.gitleaks.toml, .gitleaksignore) over the folder and over the
                   text of its notebook cells, PDF pages, archives and UTF-16 files (of an original only the file itself)
  course-name      the earlier course's name, in any spelling, in no path, text, PDF, archive or picture
  container-tools  no word about the container tools the project left behind, in no path, text, PDF or picture
  inherited-docs   no documentation page or picture of the inherited base that the project did not rewrite or use
  architecture     every page of the architecture documentation (the nav of docs/mkdocs.yml) is there
  file-view        the pages read in a repository's file view: no site-only syntax, every page reached by links
  links            every link to a file or page of this project on GitHub has a counterpart in the copy that a
                   relative link of the same file reaches; every relative link resolves inside the copy, in a
                   byte copy of another file from where that file lies
  readme           README.md at the top; its first heading the declaration, its second the folder structure
  candidates       no material folder, and no old version or copy that nothing uses, unless confirmed (KEEP)
  slides           a subfolder holds the slides PDF (--allow-missing-slides until they exist), and the check of the slides,
                   run inside the folder, finds nothing: a source can be on main and not in the copy
  abgrenzung       ABGRENZUNG.md agrees with git for the exported commit

What a rule lets through on a decision (a link to an issue, an old version in use, a rewritten page of the
base) stands in the report under its own heading, outside the findings.

The copy holds no git objects. `inherited-docs`, `abgrenzung` and the origin of a file in `container-tools` read
the base version, commit 530f850, from the repository named by --repo (default: the one holding this tool).
Away from it, for example when the tool runs from inside the copy, `check` refuses with exit 2 instead of
passing a folder it cannot compare.

Limits: a GitHub address between ~~~ fences inside a notebook cell, or in an indented code block, is read as a
link (no file of main holds one). OCR reads what tesseract reads, and the secret scan does not see that text.
Compressed metadata inside a PDF is not read. The pages of the seven originals are not searched, their bytes are compared.
--originals follows a link when the folder given to it is itself one; a linked file or subfolder inside is refused, and
every original is compared with its pinned SHA-256. On 27 Dec 2026 tesseract opened no picture on macOS while TMPDIR was
unset or under /tmp ("OCR control failed"): set it to `getconf DARWIN_USER_TEMP_DIR` first.
gitleaks skips some file names by its own default configuration (.svg, pictures, .bin, lock files, node_modules), so a
key written as text in such a file passes here: search the finished folder once more under neutral file names (0.txt,
1.txt ...) before the transfer.
Accepted on 22 Dec 2026, each passes unseen: `from a import x_v2` counts for an x_v2.py beside the importing file.
A bare file name counts in every folder the page links into. A link to a dated record folder covers a version mark
directly inside it. A reference definition that only a picture or a link text names counts as a link to its page.
An SVG attached to a notebook cell is not searched. The lower-case product name before "up to" is read as the verb.
An escaped quote before a # in a nav title hides that nav entry.
Measured on a32f8e8 without a case in the copy, 22 Dec 2026, each passes unseen: an entry of .gitleaksignore exempts
one rule at one line of one file, whatever stands there. A word of the container-tools rule in lower case passes between
backticks without a noun, or directly before a long hex string. Text of the base from outside docs/ (its README, its
prompts) is not recognised, nor is a picture moved out of docs/. A link whose address stands on the next line, or that
starts with two slashes, is not checked. A unique file name counts as a use in every folder.

The tool never writes to the repository except `abgrenzung --write`, never commits or pushes, and opens
no network connection.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import concurrent.futures
import dataclasses
import datetime
import fnmatch
import hashlib
import html
import io
import itertools
import json
import lzma
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import threading
import urllib.parse
import zipfile
import zlib
from pathlib import Path, PurePosixPath
from typing import NamedTuple

REPO = Path(__file__).resolve().parents[1]
SKILLS = ".claude/skills"
BASE = "530f850"
BASE_FULL = "530f8501a288f8e99cb7480ace326d42bef9a9c8"
SLIDES = "4_Uenlue_Erhan_Praesentation.pdf"
SLIDES_CHECK = "praesentation/check.py"
ABGRENZUNG = "ABGRENZUNG.md"
OWNER, PROJECT = "erhanuenlue", "tarifhub"
# Interim report 1 names a local copy by this id; it is a commit on main three commits after the base.
# Joined from parts so that only ABGRENZUNG.md spells it.
LOCAL_COPY_ID = "312e" "0ef8"
LOCAL_COPY_FULL = LOCAL_COPY_ID + "a05bebb3b8f5343406c02a91067350f6"

# --- confirmed decisions ----------------------------------------------------------------------------
# Keyed by a path prefix compared by segment; `*` stands for one segment. Only Erhan or an issue he decided
# adds an entry; the reason names the decision. D1 to D4 are his decisions of 21 Dec 2026. Names that the
# rules below refuse are joined from parts, here and everywhere in this file.

_WORD = "dock" + "er"
_MATERIAL = "working material of the inherited base (D3 b, 21 Dec 2026)"
_BASE_DOCS = "documentation of the inherited base (D3 c, 21 Dec 2026)"
_REMOVED = "a page only about the container tools the project left behind (D3 d, 21 Dec 2026)"

BASE_MATERIAL = (
    "a" "i" "s" "e" + "-har" + "ness", "prompts", "vault", "knowledge",
    "tools/curate.sh", "tools/cas_check.py", "tools/cas_baseline.json",
)
BASE_REPORTS = (
    "docs/pitch", "docs/presentation", "docs/cockpit",
    *(f"docs/method/{page}.md" for page in (
        "a" + "i-se-framework", "ai-tools", "decision-matrix", "eigenstaendigkeit", "fazit", "journal")),
    "docs/criterion-map.md", "docs/report-structure.md",
)
PLACEHOLDERS = ("apps/kassenflow", "apps/meldepilot")
MEASUREMENT_PLAN = "docs/method/paired-run-preregistration.md"
BASE_DOCS = (
    "docs/arc42", "docs/summary.md", "docs/adr/legacy",
    *(f"docs/adr/{page}.md" for page in (
        "001-python-first-core", "002-freeze-line-decomposition", "003-canonical-record-model",
        "004-freeze-content-hash-lineage", "005-single-ai-seam", "006-postgres-pgvector",
        "007-object-store-raw-artifacts", "008-api-styles", f"009-{_WORD}-kuber" + "netes-he" + "lm",
        "010-github-actions-devsecops", "011-opentelemetry-observability", "012-data-residency-llm-region",
        "013-demo-scope", "014-arc42-light", "015-epl-sl-fhir-ingestion", "016-decimal-scale-contract",
        "017-deterministic-search-fallback-explain", "018-orchestrator-model-lifecycle", "019-rfc7807-error-handling")),
    *(f"docs/evidence/{page}.md" for page in (
        "2026-06-11-fr-ranking-eval", "2026-06-11-postgres-serving-pgvector", "2026-06-12-sl-live-ingest",
        "2026-06-13-distribution", "2026-07-03-live-com" + "pose-smoke")),
    *(f"docs/diagrams/{source}.eraser" for source in (
        "c4-component-ingestion", "c4-container", "c4-context", "er-data-model", "runtime-harmonise-freeze",
        "seq-review-freeze", "seq-search-serving", "state-record-lifecycle", "use-cases")),
    *(f"docs/img/diagrams/{source}.eraser" for source in (
        "cicd-pipeline", "console-master-detail", "data-flow-ingestion", "deployment-view", "four-layer-architecture",
        "freeze-line-boundary", "interface-contract-view", "loop-engineering", "model-effort-map", "quality-gates",
        "ship-pipeline")),
)
REMOVED_PAGES = ("docs/adr/022-locked-image-builds.md", "docs/evidence/2026-11-29-com" + "pose-loopback-smoke.md")
RUN_RECORDS = tuple(f"docs/evidence/{page}.md" for page in (
    "2026-10-27-al-manifest-import", "2026-12-02-change-analyst", "2026-12-03-change-analyst-import",
    "2026-12-06-change-analyst-4700-real", "2026-12-12-local-agent-answer-4700", "2026-12-13-change-analyst-control-answer"))
SESSION_FILES = (".claude/settings.json", "LEARNINGS.md", "apps/tarifguard/.claude/agent-memory")
HELPERS = (
    "tools/loop.sh", "tools/shipboard", "tools/hooks", ".graphifyignore", "tools/approval_telegram.py", "tools/switch_model.sh",
    "scripts/setup-claude-code.sh", "scripts/bootstrap-github.sh",
)
COPY_TOOL = ("tools/ffhs_copy.py", "tools/test_ffhs_copy.py", "tools/submission_check.py")
BASE_REMAINS = ("docs/adr/template.md", "docs/adr/.gitkeep", "docs/brand/README.md")
LOGOS = tuple(f"docs/brand/assets/{name}.svg" for name in ("icon-app", "tarifguard-mark", "logo-mono", "logo-white"))
# No page of the folder shows or links them (found by a script over the built folder, by path). Not here:
# docs/img/change-analyst/, which the notebook's README links as a folder.
PICTURES = (
    *(f"docs/diagrams/{name}.svg" for name in (
        "c4-component-ingestion", "c4-container", "c4-context", "er-data-model", "runtime-harmonise-freeze", "seq-review-freeze",
        "seq-search-serving", "state-record-lifecycle", "use-cases")),
    "docs/diagrams/c4-container.html", "docs/diagrams/four-layer-architecture.html",
    *(f"docs/diagrams/{name}.{ending}" for name in ("agent-search-answer-loop", "commentary-pilot-components", "commentary-pilot-run")
      for ending in ("html", "svg")),
    *(f"docs/diagrams/architecture-overview.{ending}" for ending in ("html", "png", "svg")),
    "docs/diagrams/change-analyst-request-path.png", "docs/diagrams/change-analyst-request-path.workflow.json",
    "docs/img/com" + "pose-ps.png", "docs/img/eal_confidence_hist_2026-01-01.png", "docs/img/shipboard-overview.png",
    "docs/img/sl_confidence_hist_2026-06-01.png",
    "docs/img/console", "docs/img/diagrams",
    "docs/img/change-analyst-4700", "docs/img/change-analyst-import", "docs/img/change-analyst-search-args",
)
VIEWER = "docs/diagrams/change-analyst-request-path.html"
EXCLUDE = {
    SKILLS: "agent skills of the inherited base, copied from a third party (Erhan, 12 Dec 2026)",
    VIEWER: "viewer page with embedded third-party code (issue #140, item 1)",
    **dict.fromkeys((*BASE_MATERIAL, *BASE_REPORTS), _MATERIAL),
    **dict.fromkeys(PLACEHOLDERS, "placeholder app of the inherited base, used by no page of the project work (Erhan, 31 Dec 2026)"),
    MEASUREMENT_PLAN: "plan of 2 Aug 2026 for a measurement of the agent setup: preparation, no page links it (Erhan, 31 Dec 2026)",
    **dict.fromkeys(BASE_DOCS, _BASE_DOCS),
    **dict.fromkeys(REMOVED_PAGES, _REMOVED),
    **dict.fromkeys(RUN_RECORDS, "record of a run on the installation the project left behind (Erhan, 21 Dec 2026)"),
    **dict.fromkeys(SESSION_FILES, "settings and notes of the development sessions (Erhan, 27 Dec 2026)"),
    **dict.fromkeys(HELPERS, "helper script of the development, used by no product code and no test (Erhan, 27 Dec 2026)"),
    **dict.fromkeys(COPY_TOOL, "builds and checks this folder from the repository's history (Erhan, 27 Dec 2026)"),
    **dict.fromkeys(BASE_REMAINS, "remains of the base's documentation: a template, a placeholder, a brand guide (Erhan, 27 Dec 2026)"),
    **dict.fromkeys(LOGOS, "a logo that no page, app or site of the folder loads from here (Erhan, 27 Dec 2026)"),
    **dict.fromkeys(PICTURES, "a picture or drawing that no page of the folder shows or links (Erhan, 27 Dec 2026)"),
}
# The groups of "Nicht in diesem Ordner" in ABGRENZUNG.md: title, reason, entries. Every entry of EXCLUDE is in one.
LEFT_BASE = "Seiten, Nachweise und Zeichnungsquellen der Basis"
ABSENT = (
    (LEFT_BASE, "Gehören zur übernommenen Basis oder führen deren Unterlagen fort; die Projektarbeit steht in eigenen Seiten unter `docs/`.", (*BASE_DOCS, *BASE_REMAINS)),
    ("Vortrag und Berichte der Basis", "Vortrag, Berichte und Gliederungen zur übernommenen Basis.", BASE_REPORTS),
    ("Arbeitsmaterial der Basis", "Aufträge, Notizen und Werkzeuge aus der Arbeit an der Basis; das Produkt braucht nichts davon.", BASE_MATERIAL),
    ("Platzhalter der Basis", "Zwei angefangene Apps der Basis, nicht Teil der Projektarbeit; keine Seite der Projektarbeit braucht sie.", PLACEHOLDERS),
    ("Messplan vom 2. August 2026", "Vorbereitung und kein Beitrag: Er plant eine Messung der Agenten-Einrichtung, und keine Seite verlinkt ihn.", (MEASUREMENT_PLAN,)),
    ("Skills, Einstellungen und Notizen der Programmieragenten", "Arbeitsmittel der Entwicklungssitzungen, nicht Teil des Produkts.",
     (SKILLS, *SESSION_FILES)),
    ("Nachweise früherer Läufe", "Beschreiben Läufe oder Bausteine einer Installation, die am 13. Dezember 2026 entfernt wurde.",
     (*RUN_RECORDS, *REMOVED_PAGES)),
    ("Hilfsskripte", "Richten die Entwicklungsumgebung ein oder begleiten Sitzungen; weder das Produkt noch ein Test braucht sie.", HELPERS),
    ("Ungenutzte Bilder und Zeichnungen", "Keine Seite dieses Ordners zeigt oder verlinkt sie.", (*PICTURES, *LOGOS, VIEWER)),
    ("Werkzeug, das diesen Ordner baut und prüft, mit Tests", "Arbeitet am Repository selbst: baut daraus diesen Ordner und prüft beide.", COPY_TOOL),
)
LEFT_LOCAL = ("Umgebungsdateien und lokale Dateien", "Können Zugangsdaten oder lokale Angaben enthalten; das Werkzeug öffnet sie nie.")
LEFT_LINKS = ("Verweise und Untermodule", "Zeigen auf einen anderen Ort und tragen keinen eigenen Inhalt.")
# D4: a version-marked name or an identical file stays while a file of the copy names it; the candidates rule
# finds that use itself. An entry here covers what is used where it lies, without being named.
KEEP = {
    "notebooks/z6-change-analyst/daten": "the notebook's inputs, read where they lie by the notebook and ausfuehren.py (D4, 21 Dec 2026)",
    "docs/evidence/*/measurement": "measurement snapshots inside a dated evidence folder (D4, 21 Dec 2026)",
    "docs/evidence/2026-12-20-evidence-answer/rehearsal": "a numbered series of pictures, some of them identical (Erhan, 27 Dec 2026)",
    "docs/img/change-analyst": "linked as a folder by the notebook's README, three of its pictures shown by the notebook from daten/bilder (rule of 27 Dec 2026: what a page links stays)",
    "apps/*/tsconfig.json": "compiler settings that each app's own `next build` reads (D4, 21 Dec 2026)",
    "apps/tarifguard/app/icon.svg": "the console's icon, which Next.js loads by this name (D4, 21 Dec 2026)",
}

# The seven documents of the BAG that the product reads (Erhan, 23 Dec 2026): copies for the university's GitLab only.
# Their hashes, titles and addresses come from the manifest of the exported commit.
MANIFEST = "data/manifests/bag-al.json"
ORIGINALS = tuple(f"data/raw/bag/al/{name}" for name in (
    "2026-01-01/Analysenliste per 1. Januar 2026_Excel-Format.xlsx",
    "2026-01-01/Analysenliste per 1. Januar 2026.pdf",
    "2026-01-01/Kommentar zu den \u00c4nderungen des Anh. 3 KLV per 01.01.26.pdf",
    "2026-07-01/Analysenliste per 1. Juli 2026_Excel-Format.xlsx",
    "2026-07-01/Analysenliste per 1. Juli 2026.pdf",
    "2026-07-01/Anhang 3 KLV AL \u00c4nderungen_01.07.2026.pdf",
    "2026-07-01/Kommentar zu den \u00c4nderungen des Anh. 3 KLV per 01.07.26_final.pdf"))
NOTICE = "data/raw/bag/al/QUELLE.md"
RIGHTS = "docs/evidence/2026-12-03-z3-change-extractor.md"  # its section "Usage rights of the BAG texts"

# --- the earlier course's name ---------------------------------------------------------------------
# The name is never written out in this file: every pattern is joined from parts, so that no file of the
# repository holds the name and this file passes its own rule.
_SEP = "[\\s\\-\u2010\u2011\u2012\u2013\u2014_]"
_LINE_END = r"(?:-?[ \t]*(?:\v?\r?\n|\v)[ \t]*)?"  # a word may go on in the next line, with or without a hyphen; \v is a <br>


def _over_lines(*parts: str) -> str:
    return _LINE_END.join(parts)


_AI = f"(?:{_over_lines('a', 'i')}|{_over_lines('k', 'i')})"
_ASSISTED = "as" + "sis" + "ted"
_HELPED = "|".join([_over_lines(*_ASSISTED), *(_over_lines(*stem, "(?:\u00fc|ue)", *"tzt", "e?[mnrs]?") for stem in ("gest", "unterst"))])
_SOFTWARE = "soft" + "ware"
COURSE = [
    re.compile(rf"(?<![a-z0-9]){_AI}{_SEP}*(?:{_HELPED}){_SEP}+(?:{_over_lines(*_SOFTWARE)}|{_over_lines('s', 'e')}(?![a-z0-9]))", re.IGNORECASE),
    re.compile("(?<![a-z0-9])" + f"(?:[-_. ]|{_LINE_END})".join("a" "i" "s" "e") + "(?![a-z0-9])", re.IGNORECASE),
]
# OCR reads i as l, 1, | or !, and a dash as any dash; the short form only in capitals (noise otherwise).
_I = "[il1|!]"
_DASH = "[\\-\u2010-\u2015_. ]"


def _ocr_word(word: str) -> str:
    return "".join(_I if c == "i" else re.escape(c) for c in word)


COURSE_OCR = [
    re.compile(rf"{_ocr_word('a' + 'i')}{_DASH}?\s*{_ocr_word(_ASSISTED)}\s+{_ocr_word(_SOFTWARE)}", re.IGNORECASE),
    re.compile(rf"\bk{_I}{_DASH}?\s*(?:gest|unterst)(?:\u00fc|u|ue)tzte?\w*\s+{_ocr_word(_SOFTWARE)}", re.IGNORECASE),
    re.compile("(?<![A-Za-z0-9])A" + _I + "[-_. ]?S[-_. ]?E(?![A-Za-z0-9])"),
    re.compile("(?<![A-Za-z0-9])a" + _I + "se[-_ ]?har" + "ness", re.IGNORECASE),
]
B64_RUN = re.compile(r"[A-Za-z0-9+/]{100,}={0,2}")  # embedded payloads spell short words by chance
_TAG = re.compile(r"</?[A-Za-z!][^<>]*>")
_BREAK_TAG = re.compile(r"<(?:\w+:)?br\b", re.IGNORECASE)
_LINE_MARKS = re.compile(r"^[ \t]*(?:>[ \t]*|[#*+/|-]+[ \t]+)+", re.MULTILINE)  # of a list, a quote, a heading or a comment
_MARKS = re.compile(r"\]\([^()\n]*\)|\]\[[^\]\n]*\]|[\[\]*_`~\\\u00ad\u200b-\u200d\u2060\ufeff]")  # links, emphasis, invisible characters


def readings(text: str) -> list[str]:
    """The text as it is, and without Markdown and HTML marks: a tag once as nothing, once as a space, a line break
    as \\v. Lines keep their numbers."""
    def without(gap: str) -> str:
        bare = _TAG.sub(lambda tag: ("\v" if _BREAK_TAG.match(tag.group(0)) else gap) + "\n" * tag.group(0).count("\n"), text)
        return _MARKS.sub("", _LINE_MARKS.sub("", html.unescape(bare)))

    return [text, without(""), without(" ")]


def names_course(text: str) -> bool:
    return any(p.search(t) for t in readings(text) for p in COURSE)


def course_lines(text: str) -> list[int]:
    """Line of every match in the text, base64 runs blanked first (lines keep their numbers)."""
    return sorted({t.count("\n", 0, m.start()) + 1 for t in readings(B64_RUN.sub("", text)) for p in COURSE for m in p.finditer(t)})


# --- the word about the container tools (D1) ---------------------------------------------------------------
# The two tools' names anywhere, also inside a longer word. What came with them only as a word of its own:
# "overwhelm" is no finding. One of them is also an English verb: with a capital, joined by a hyphen, as a file
# name or as a noun it is the product, else the verb in lower case, which passes.

_COM = "com" + "pose"
_CAPITAL = "Com" + "pose"
_LONG_NAMES = "kuber" + "netes|kube" + "ctl"
_OWN = r"(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9])"
_NOUNS = r"files?|stack|project|profile|services?|containers?|setup|installation|smoke|up(?!\s+to\b)|down|ps"
_NO_VERB = "".join(rf"(?<!\b(?i:{word}) )" for word in ("to", "we", "they", "you", "can", "will", "must", "and"))
TOOLS = [
    re.compile(f"{_WORD}|pod" + "man", re.IGNORECASE),
    re.compile(_OWN % (_LONG_NAMES + "|k8" + "s|k3" + "d|he" + "lm"), re.IGNORECASE),
    re.compile(_OWN % f"{_CAPITAL}|{_CAPITAL.upper()}"),
    re.compile(rf"(?<![A-Za-z0-9]){_COM}(?:-\w|(?:\.[\w-]+)*\.ya?ml\b)"),
    re.compile(rf"{_NO_VERB}(?<![A-Za-z0-9]){_COM}\s+(?:{_NOUNS})\b"),
    re.compile(rf"(?<!\bre)(?<!\bde)(?<=\w)-{_COM}(?![A-Za-z0-9])"),
    re.compile(rf"\b(?:an?|the|via|under|with|in|live|isolated|unter|mit)\s+{_COM}\b(?!\s+(?:the|an?)\b)"),
]
TOOLS_BINARY = [re.compile(f"{_WORD}|pod" + f"man|{_LONG_NAMES}", re.IGNORECASE)]  # short words occur in any binary
TOOLS_OCR = [*TOOLS, re.compile("d[o0][ce]k[ec]r|p[o0]d" + "man", re.IGNORECASE)]
_ENCODED = re.compile(r"[A-Za-z0-9+/=]")
_PATH_PART = re.compile(r"(?:[A-Z]?[a-z]+){1,4}|[A-Z]+|[0-9a-f]{16,}|[a-z]\d[a-z]")  # a word, a hex digest, a short name
_CLASSES = ((str.islower, "a"), (str.isupper, "A"), (str.isdigit, "0"))


def encoded(text: str, start: int, end: int) -> bool:
    """Does the match lie in base64 data? Such data spells short words by chance."""
    a, b = start, end
    while a > 0 and start - a < 2000 and _ENCODED.match(text[a - 1]):
        a -= 1
    while b < len(text) and b - end < 2000 and _ENCODED.match(text[b]):
        b += 1
    if text[max(0, a - 7) : a] == "base64,":
        return True
    part = text[a:start].rpartition("/")[2] + text[start:end] + text[end:b].partition("/")[0]
    if len(part) > 3 and part.isalpha() and _PATH_PART.fullmatch(part):
        return False  # a word between slashes is a part of a path, whatever stands beside it
    rest = [s for s in text[a:b].split("/") if not _PATH_PART.fullmatch(s)]  # what no path would hold
    data = "".join(rest)
    kinds = [next((k for test, k in _CLASSES if test(c)), c) for c in data]
    changes = sum(x != y for x, y in itertools.pairwise(kinds))  # words keep one kind of letter, base64 does not
    return len(data) >= 24 and (changes / len(data) > 0.3 or max(map(len, rest)) > 50)


def tool_hits(text: str, patterns: list[re.Pattern] | None = None) -> list[int]:
    """Where the text says the word, encoded data left out."""
    return sorted({m.start() for p in patterns or TOOLS for m in p.finditer(text) if not encoded(text, *m.span())})


# --- findings and the folder ------------------------------------------------------------------------


class Refused(Exception):
    """Bad input or an unsafe target: nothing is built (exit 2)."""


@dataclasses.dataclass(frozen=True, order=True)
class Finding:
    rule: str
    path: str
    line: int  # 0: no line
    message: str
    group: str = ""  # a heading inside the rule's part of the report

    def __str__(self) -> str:
        where = (self.path or "(copy)") + (f":{self.line}" if self.line else "")
        return f"{where}: [{self.rule}] {self.message}"


class Notes(dict):
    """What a decision lets through: heading -> lines, for the report. No note refuses the folder."""

    def add(self, heading: str, line: str) -> None:
        self.setdefault(heading, []).append(line)


def under(path: str, prefix: str) -> bool:
    """Is the path the prefix or below it? Compared by segment; `*` in the prefix stands for one segment."""
    if "*" not in prefix:
        prefix = prefix.rstrip("/")
        return path == prefix or path.startswith(prefix + "/")
    parts, wanted = path.split("/"), prefix.split("/")
    return len(parts) >= len(wanted) and all(map(fnmatch.fnmatchcase, parts, wanted))


def suffix(rel: str) -> str:
    return PurePosixPath(rel).suffix.lower()


SHEET_NAMES = ("ursachen-*.csv", "bewertung-*.csv")
SHEET_EXAMPLE = "tools/commentary_rag/z4/beispiel/bewertung-E1.csv"  # invented ratings, the one sheet that may be published


def protected_reason(rel: str) -> str:
    """Why a path must never reach the copy, or ''. Such a file is never opened."""
    name = rel.rsplit("/", 1)[-1]
    if rel != SHEET_EXAMPLE and any(fnmatch.fnmatchcase(name.lower(), pattern) for pattern in SHEET_NAMES):
        return "rater's sheet"
    if name.startswith(".env") and name != ".env.example":
        return "environment file"
    if under(rel, "tools/commentary_rag/local"):
        return "local material of the commentary tool"
    if ".local." in name:
        return "local file"
    return ""


_COLUMN = re.compile(r"[\ufeff\"']*\w[\w .-]*[\"']?")


def is_sheet(rel: str, data: bytes) -> bool:
    """A rater's sheet under another name: a table with a column `answer_id`; notes may stand above its header. In a
    .csv any line with that cell is one. Under another suffix, where code and prose name the column too, a header is a
    line of names alone, with no space after a comma."""
    text = "" if rel == SHEET_EXAMPLE else decode(data) or ""
    for line in text.splitlines() if "answer_id" in text.lower() else []:
        for mark in ",;\t":
            cells = [cell for cell in line.split(mark) if cell]
            if "answer_id" in (cell.strip("\ufeff\"' ").lower() for cell in cells) and (
                    suffix(rel) in (".csv", ".tsv") or (len(cells) > 1 and all(map(_COLUMN.fullmatch, cells)))):
                return True
    return False


@dataclasses.dataclass
class Copy:
    root: Path
    files: list[str]
    dirs: set[str]
    links: list[str]
    git_dirs: list[str]
    repo: Path
    commit: str
    _passages: dict = dataclasses.field(default_factory=dict)
    _base: dict[str, str] | None = None
    _originals: list[Original] | None = None
    _accepted: set[str] | None = None

    @classmethod
    def load(cls, root: Path, repo: Path, commit: str) -> Copy:
        files, dirs, links, git_dirs = [], set(), [], []
        for here, subdirs, names in os.walk(root):
            rel_here = Path(here).relative_to(root).as_posix()
            rel_here = "" if rel_here == "." else rel_here + "/"
            for d in list(subdirs):
                rel = rel_here + d
                if d == ".git":
                    git_dirs.append(rel)
                    subdirs.remove(d)
                elif (Path(here) / d).is_symlink():
                    links.append(rel)
                    subdirs.remove(d)
                else:
                    dirs.add(rel)
            for n in names:
                rel = rel_here + n
                if (Path(here) / n).is_symlink():
                    links.append(rel)
                elif n == ".git":
                    git_dirs.append(rel)
                else:
                    files.append(rel)
        return cls(root, sorted(files), dirs, sorted(links), sorted(git_dirs), repo, commit)

    def read(self, rel: str) -> bytes:
        if protected_reason(rel):
            raise Refused(f"{rel} is protected and never read")
        return (self.root / rel).read_bytes()

    def text(self, rel: str) -> str | None:
        return decode(self.read(rel))

    def shown(self, programs: Programs) -> tuple[list[Passage], list[Finding]]:
        """Every text the files show, and what could not be read; read once for all rules."""
        key = dataclasses.astuple(programs)
        if key not in self._passages:
            self._passages[key] = passages(self, programs)
        return self._passages[key]

    def base(self) -> dict[str, str]:
        """Path -> git object of every file at the base commit."""
        if self._base is None:
            self._base = {path: sha for _, _, sha, path in tree(self.repo, BASE)}
        return self._base

    def originals(self) -> list[Original]:
        if self._originals is None:
            self._originals = listed_originals(self.repo, self.commit) if self.commit else []
        return self._originals

    def accepted(self) -> set[str]:
        """The originals and their notice, as far as the folder holds them with exactly the wanted bytes."""
        if self._accepted is None:
            wanted, here = original_digests(self.originals()), set(self.files)
            self._accepted = {rel for rel, digest in wanted.items() if rel in here and hashlib.sha256(self.read(rel)).hexdigest() == digest}
        return self._accepted

    def origin(self, rel: str) -> str:
        if rel not in self.base() or protected_reason(rel):
            return "project work"
        data = self.read(rel)
        same = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == self.base()[rel]
        return "inherited, unchanged" if same else "inherited, changed since"

    def blob(self, rel: str) -> str:
        """The git object that holds the file's bytes."""
        data = self.read(rel)
        return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def decode(data: bytes) -> str | None:
    """The text of a text file, or None for a binary file."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    if b"\0" in data:
        return utf16(data)
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:  # an old single-byte encoding, unless control characters show a binary
        return None if re.search(rb"[\x01-\x08\x0e-\x1a]", data) else data.decode("latin-1")


def utf16(data: bytes) -> str | None:
    """UTF-16 text without a byte order mark, or None: a text holds no control character and mostly Latin letters."""
    for encoding in ("utf-16-le", "utf-16-be"):
        try:
            text = data[: len(data) // 2 * 2].decode(encoding)
        except UnicodeDecodeError:
            continue
        if not re.search(r"[\0-\x08\x0e-\x1a]", text) and 2 * sum(c < "\u0250" for c in text) > len(text):
            return text
    return None


@dataclasses.dataclass
class Programs:
    gitleaks: str | None
    tesseract: str | None
    rsvg: str | None
    pdftotext: str | None
    pdftoppm: str | None

    @classmethod
    def find(cls, gitleaks: str | None = None) -> Programs:
        w = shutil.which
        return cls(gitleaks or w("gitleaks"), w("tesseract"), w("rsvg-convert"), w("pdftotext"), w("pdftoppm"))


# --- read-only git ----------------------------------------------------------------------------------

GIT = ("git", "--no-replace-objects")  # the objects the commit names, not what a local `git replace` puts in their place
READ_ONLY_GIT = {"cat-file", "diff", "ls-tree", "rev-list", "rev-parse", "status", "worktree"}


def git(repo: Path, *args: str, check: bool = True) -> bytes:
    if args[0] not in READ_ONLY_GIT:
        raise ValueError(f"git {args[0]} is not a read-only command of this tool")
    proc = subprocess.run([*GIT, "-C", str(repo), *args], capture_output=True, check=False)
    if check and proc.returncode:
        raise Refused(f"git {' '.join(args)}: {proc.stderr.decode(errors='replace').strip()}")
    return proc.stdout


def is_ancestor(repo: Path, older: str, newer: str) -> bool:
    return subprocess.run([*GIT, "-C", str(repo), "merge-base", "--is-ancestor", older, newer], capture_output=True, check=False).returncode == 0


def resolve(repo: Path, ref: str) -> str:
    sha = git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False).decode().strip()
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise Refused(f"{ref} is not a commit of {repo}")
    return sha


def commit_after_base(repo: Path, ref: str) -> str:
    """The commit to compare with the base; refused where the repository holds one of the two not."""
    commit = resolve(repo, ref)
    if not is_ancestor(repo, resolve(repo, BASE), commit):
        raise Refused(f"{BASE} is not an ancestor of {commit}")
    return commit


def tree(repo: Path, commit: str) -> list[tuple[str, str, str, str]]:
    """(mode, type, object, path) of every entry of the commit's tree."""
    entries = []
    for rec in git(repo, "ls-tree", "-r", "-z", "--full-tree", commit).split(b"\0"):
        if rec:
            meta, _, path = rec.partition(b"\t")
            mode, kind, sha = meta.decode().split()
            entries.append((mode, kind, sha, path.decode("utf-8", "surrogateescape")))
    return entries


def safe_join(root: Path, rel: str) -> Path:
    parts = PurePosixPath(rel).parts
    if not parts or rel.startswith("/") or any(p in ("", ".", "..") for p in parts):
        raise Refused(f"unsafe path in the tree: {rel!r}")
    return root.joinpath(*parts)


def write_blobs(repo: Path, items: list[tuple[str, str, str]], root: Path) -> None:
    """Writes (mode, object, path) blobs with one `git cat-file --batch`."""
    proc = subprocess.Popen([*GIT, "-C", str(repo), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def feed() -> None:
        for _, sha, _ in items:
            proc.stdin.write(sha.encode() + b"\n")
        proc.stdin.close()

    feeder = threading.Thread(target=feed)
    feeder.start()
    try:
        for mode, _sha, rel in items:
            header = proc.stdout.readline().split()
            if len(header) != 3 or header[1] != b"blob":
                raise Refused(f"git cat-file did not return the blob of {rel}")
            data = proc.stdout.read(int(header[2]))
            proc.stdout.read(1)
            dest = safe_join(root, rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            os.chmod(dest, 0o755 if mode == "100755" else 0o644)
    finally:
        feeder.join()
        proc.stdout.close()
        proc.wait()


def export(repo: Path, commit: str, root: Path) -> tuple[list[Finding], dict[str, int]]:
    """Writes the tracked tree of the commit into root, minus protected and excluded paths."""
    findings: list[Finding] = []
    excluded = {p: 0 for p in EXCLUDE}
    items = []
    for mode, kind, sha, rel in tree(repo, commit):
        why = protected_reason(rel)
        if why:
            findings.append(Finding("protected", rel, 0, f"tracked {why}; not copied, not read"))
            continue
        rule = next((p for p in EXCLUDE if under(rel, p)), None)
        if rule:
            excluded[rule] += 1
        elif kind == "commit":
            findings.append(Finding("protected", rel, 0, "submodule; not copied"))
        elif mode == "120000":
            findings.append(Finding("protected", rel, 0, "symbolic link; not copied"))
        else:
            items.append((mode, sha, rel))
    write_blobs(repo, items, root)
    return findings, excluded


# --- the originals of the BAG -------------------------------------------------------------------------


class Original(NamedTuple):
    path: str
    sha256: str
    url: str
    title: str
    edition: str


def listed_originals(repo: Path, commit: str) -> list[Original]:
    """The documents of the editions in the commit's manifest; refused unless they are the seven of ORIGINALS. A commit
    without the manifest has none (a finding of rule_originals)."""
    stored = git(repo, "cat-file", "blob", f"{commit}:{MANIFEST}", check=False)
    if not stored:
        return []
    try:
        found = [Original(d["path"], d["sha256"], d["source_url"], d.get("title", ""), edition["effective_date"])
                 for edition in json.loads(stored)["editions"] for d in edition["documents"]]
    except (ValueError, KeyError, TypeError) as e:
        raise Refused(f"{MANIFEST} of the commit cannot be read as a manifest ({type(e).__name__})") from e
    if sorted(o.path for o in found) != sorted(ORIGINALS):
        raise Refused(f"the editions of {MANIFEST} name other documents than the seven that Erhan decided on")
    return found


def original_digests(originals: list[Original]) -> dict[str, str]:
    """Path -> SHA-256 of the originals and of the notice beside them."""
    if not originals:
        return {}
    return {**{o.path: o.sha256 for o in originals}, NOTICE: hashlib.sha256(notice_text(originals).encode()).hexdigest()}


MONTHS = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember")


def notice_text(originals: list[Original]) -> str:
    up = "../" * NOTICE.count("/")
    out = [
        "# Quelle der Dateien in diesem Ordner",
        "",
        "Herausgeber der Dateien ist das Bundesamt für Gesundheit (BAG). Es sind unveränderte Kopien. Sie stehen nicht unter",
        f"der MIT-Lizenz des Projekts ([LICENSE]({up}LICENSE)).",
        "",
        "Am 23. Dezember 2026 lieferten die Adressen unten genau diese Bytes. Massgebend ist die Fassung, die das BAG auf",
        "seiner Website veröffentlicht.",
        "",
        "Die Beurteilung der Rechte an diesen Texten steht im Abschnitt «Usage rights of the BAG texts» von",
        f"[{RIGHTS}]({up}{RIGHTS}#usage-rights-of-the-bag-texts).",
    ]
    for edition in sorted({o.edition for o in originals}):
        day = datetime.date.fromisoformat(edition)
        out += ["", f"## Ausgabe vom {day.day}. {MONTHS[day.month - 1]} {day.year}"]
        for o in originals:
            if o.edition == edition:
                name = o.path.rsplit("/", 1)[-1]
                out += ["", f"### {o.title or name}", "", f"- Datei: `{edition}/{name}`", f"- Adresse: <{o.url}>", f"- SHA-256: `{o.sha256}`"]
    return "\n".join(out) + "\n"


OTHER_BYTES = "other bytes than the manifest's SHA-256"


def published(o: Original) -> str:
    return f"the BAG publishes it at {o.url}"


def take_originals(repo: Path, commit: str, source: Path, root: Path) -> list[Finding]:
    """Copies the originals from the source folder into root and writes the notice. It opens the listed files only, and
    copies no link and no other bytes than the pinned ones."""
    found, originals = [], listed_originals(repo, commit)
    for o in originals:
        parts = PurePosixPath(o.path).parts
        file, data = source.joinpath(*parts), b""
        if any(source.joinpath(*parts[:n]).is_symlink() for n in range(1, len(parts) + 1)):
            wrong = "a link, not a file"
        elif not file.is_file():
            wrong = "missing"
        else:
            data = file.read_bytes()
            wrong = "" if hashlib.sha256(data).hexdigest() == o.sha256 else OTHER_BYTES
        if wrong:
            found.append(Finding("originals", o.path, 0, f"in the source folder: {wrong}; {published(o)}"))
        else:
            dest = safe_join(root, o.path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    if originals:
        dest = safe_join(root, NOTICE)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(notice_text(originals).encode())
    return found


# --- rules ------------------------------------------------------------------------------------------


def rule_excluded(copy: Copy) -> list[Finding]:
    return [
        Finding("excluded", rel, 0, f"excluded path is in the copy: {why}")
        for rel in copy.files
        for prefix, why in EXCLUDE.items()
        if under(rel, prefix) or (prefix == SKILLS and f"/{SKILLS}/" in f"/{rel.casefold()}")  # agents read it in every folder
    ]


def rule_originals(copy: Copy) -> list[Finding]:
    """The originals and their notice, compared by SHA-256. A link in their place is no file of the folder: missing."""
    originals = copy.originals()
    if not originals:
        return [Finding("originals", MANIFEST, 0, "not in the commit: the originals of the BAG cannot be compared")]
    here, accepted = set(copy.files), copy.accepted()
    found = [Finding("originals", o.path, 0, f"{OTHER_BYTES if o.path in here else 'missing'}; {published(o)}") for o in originals if o.path not in accepted]
    if NOTICE not in accepted:
        found.append(Finding("originals", NOTICE, 0, "not the notice this tool writes" if NOTICE in here else "missing: this tool writes it"))
    return found


def rule_inventory(copy: Copy) -> list[Finding]:
    """The folder holds the files of the commit and no other. Of a file's mode only the owner's executable bit counts:
    a clone sets the others by the umask. The rules `excluded`, `protected` and `originals` report what is left out here."""
    def compared(rel: str) -> bool:
        return not protected_reason(rel) and not any(under(rel, prefix) for prefix in EXCLUDE)

    wanted = {path: (mode, sha) for mode, _, sha, path in tree(copy.repo, copy.commit) if compared(path)}
    here = {rel for rel in copy.files if compared(rel)} - copy.accepted()
    found = [Finding("inventory", rel, 0, "missing in the folder") for rel in wanted.keys() - here]
    found += [Finding("inventory", rel, 0, "not in the commit") for rel in here - wanted.keys()]
    for rel in here & wanted.keys():
        mode, sha = wanted[rel]
        if copy.blob(rel) != sha:
            found.append(Finding("inventory", rel, 0, "its content differs from the commit's"))
        if bool((copy.root / rel).stat().st_mode & 0o100) != (mode == "100755"):
            found.append(Finding("inventory", rel, 0, "its executable bit differs from the commit's"))
    return sorted(found)


def rule_protected(copy: Copy) -> list[Finding]:
    found = [Finding("protected", rel, 0, f"{protected_reason(rel)} in the copy (not read)") for rel in copy.files if protected_reason(rel)]
    found += [Finding("protected", rel, 0, "rater's sheet in the copy (a table with a column answer_id)") for rel in copy.files
              if not protected_reason(rel) and is_sheet(rel, copy.read(rel))]
    found += [Finding("protected", rel, 0, "git folder in the copy") for rel in copy.git_dirs]
    found += [Finding("protected", rel, 0, "symbolic link in the copy") for rel in copy.links]
    found += [Finding("protected", rel, 0, "the copy's own .gitignore ignores this file (a local file?)") for rel in ignored(copy)]
    return found


def ignored(copy: Copy) -> list[str]:
    """Files of the copy that its .gitignore files ignore, read by git in a scratch repository; the accepted originals
    lie in an ignored folder on purpose."""
    if not copy.files:
        return []
    with tempfile.TemporaryDirectory() as scratch:
        subprocess.run([*GIT, "init", "-q", scratch], check=True, capture_output=True)
        proc = subprocess.run(
            [*GIT, f"--git-dir={scratch}/.git", f"--work-tree={copy.root}", "-c", "core.excludesFile=/dev/null",
             "check-ignore", "--no-index", "-z", "--stdin"],
            input="\0".join(copy.files).encode() + b"\0", capture_output=True, check=False,
        )
    if proc.returncode not in (0, 1):
        raise Refused(f"git check-ignore: {proc.stderr.decode(errors='replace').strip()}")
    return sorted(p for p in proc.stdout.decode().split("\0") if p and p not in copy.accepted())


RASTER = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
ZIPPED = {".xlsx", ".docx", ".pptx", ".odt", ".ods", ".odp"}
UNREADABLE = (zipfile.BadZipFile, zlib.error, lzma.LZMAError, struct.error, RuntimeError, OSError, EOFError, ValueError)  # RuntimeError: encrypted
DATA_URI = re.compile(r"data:image/(png|jpe?g|gif|webp|svg\+xml)[^;,\"')\s]*;base64,([A-Za-z0-9+/=%\s]+)", re.IGNORECASE)


@dataclasses.dataclass
class Picture:
    path: str
    line: int
    label: str
    data: bytes
    kind: str  # suffix of the data: .png, .svg, .pdf-page ...


@dataclasses.dataclass
class Passage:
    """A text that a file shows, however it is stored."""

    path: str
    line: int  # where the picture or cell stands in the file; a text or page counts its own lines
    where: str  # "the text", "page 3", "the drawing" ...
    text: str
    kind: str  # path, text, page, cell, member, raw (the undecoded bytes) or ocr


def passages(copy: Copy, programs: Programs) -> tuple[list[Passage], list[Finding]]:
    """The texts of all files but the protected ones and the accepted originals: paths, text, PDF pages, archives,
    notebooks, pictures."""
    found: list[Passage] = []
    failed: list[Finding] = []
    pictures: list[Picture] = []
    unsearched = copy.accepted() - {NOTICE}
    for rel in copy.files:
        found.append(Passage(rel, 0, "the path", rel, "path"))
        if protected_reason(rel) or rel in unsearched:
            continue
        data, ext = copy.read(rel), suffix(rel)
        text, archive = decode(data), archive_format(data)
        if archive == "ZIP" or ext in ZIPPED:
            failed += zipped(rel, data, programs, found, pictures)
        elif archive:
            failed.append(Finding("course-name", rel, 0, f"archive of the format {archive}; not searched"))
        if ext in RASTER:
            if ext == ".png":
                found.append(Passage(rel, 0, "the image's text chunks", png_text(data), "member"))
            found.append(Passage(rel, 0, "the image file", data.decode("latin-1"), "raw"))
            pictures.append(Picture(rel, 0, "image", data, ext))
        elif ext == ".pdf":
            failed += pdf_text(rel, data, programs, found, pictures)
        elif text is not None:
            found.append(Passage(rel, 0, "the text", text, "text"))
            if ext == ".svg":
                pictures.append(Picture(rel, 0, "drawing", data, ".svg"))
            elif ext == ".ipynb":
                failed += notebook_cells(rel, text, found, pictures)
            else:
                pictures += embedded(rel, text, "embedded image", lines=True)
        elif ext not in ZIPPED:
            found.append(Passage(rel, 0, "the binary file", data.decode("latin-1"), "raw"))
    read, unread = read_pictures(pictures, programs)
    return found + read, failed + unread


def rule_course_name(copy: Copy, programs: Programs) -> list[Finding]:
    shown, found = copy.shown(programs)
    found = list(found)
    for p in shown:
        def hit(line: int, message: str, p: Passage = p) -> None:
            found.append(Finding("course-name", p.path, line, message))

        if p.kind == "text":
            for n in course_lines(p.text):
                hit(n, "the text names the earlier course")
        elif p.kind == "page":
            for n in course_lines(p.text):
                hit(0, f"{p.where}, line {n} names the earlier course")
        elif p.kind == "ocr":
            if any(c.search(p.text) for c in COURSE_OCR) or names_course(p.text):
                hit(p.line, f"{p.where} shows the earlier course's name (OCR)")
        elif COURSE[0].search(p.text) if p.kind == "raw" else names_course(B64_RUN.sub("", p.text)):
            hit(p.line, f"{p.where} names the earlier course")
    return found


# container tools ---------------------------------------------------------------------------------------

ORIGINS = ("project work", "inherited, changed since", "inherited, unchanged")
DOCUMENTS = {".md", ".markdown", ".html", ".htm", ".ipynb", ".txt", ".rst", ".pdf", *ZIPPED}


def work_kind(rel: str) -> str:
    """Who works a finding off: a document (with the records beside it), a picture, or code."""
    if suffix(rel) in RASTER | {".svg", ".eraser"}:
        return "picture"
    if suffix(rel) in DOCUMENTS or under(rel, "docs/evidence") or under(rel, "notebooks/*/daten"):
        return "document"
    return "code or configuration"


def rule_container_tools(copy: Copy, programs: Programs) -> list[Finding]:
    """D1: the word in no file. What could not be read is a finding of the course-name rule already."""
    hits: set[tuple[str, int, str]] = set()
    for p in copy.shown(programs)[0]:
        if p.kind in ("text", "page"):
            text = re.sub(r"-[ \t]*\n[ \t]*([a-z]+)", r"\1\n", p.text) if p.kind == "page" else p.text  # a word split at the line end
            for at in tool_hits(text):
                n = text.count("\n", 0, at) + 1
                hits.add((p.path, n, "the text has the word") if p.kind == "text" else (p.path, 0, f"{p.where}, line {n} has the word"))
            continue
        in_text = p.kind == "cell" and any(path == p.path and line for path, line, _ in hits)  # the cell's lines are found
        if not in_text and tool_hits(p.text, {"raw": TOOLS_BINARY, "ocr": TOOLS_OCR}.get(p.kind)):
            hits.add((p.path, p.line, f"{p.where} {'shows' if p.kind == 'ocr' else 'has'} the word"))
    return [Finding("container-tools", path, line, message, f"{copy.origin(path)}: {work_kind(path)}")
            for path, line, message in sorted(hits)]


# reading pictures, PDF, archives and notebooks -----------------------------------------------------------


def embedded(rel: str, text: str, label: str, lines: bool = False) -> list[Picture]:
    """The pictures a text embeds as data URIs."""
    return [Picture(rel, text.count("\n", 0, m.start()) + 1 if lines else 0, label, b64(m.group(2)),
                    ".svg" if m.group(1).lower().startswith("svg") else ".img") for m in DATA_URI.finditer(text)]


def b64(payload: str) -> bytes:
    """Base64 as it is embedded: whitespace, percent-encoding and missing padding allowed."""
    raw = re.sub(r"\s", "", urllib.parse.unquote(payload))
    try:
        return base64.b64decode(raw + "=" * (-len(raw) % 4))
    except (binascii.Error, ValueError):
        return b""


def notebook_cells(rel: str, text: str, found: list[Passage], pictures: list[Picture], inside: str = "") -> list[Finding]:
    """Cells joined (a name broken across source lines), and the images of their outputs. `inside` names the member
    of an archive, here and in the functions for PDF files."""
    try:
        cells = json.loads(text).get("cells", [])
    except (json.JSONDecodeError, AttributeError):
        return [Finding("course-name", rel, 0, f"{inside}notebook is not valid JSON; cells not searched")]
    for i, cell in enumerate(cells, 1):
        parts = [cell.get("source", "")] + [o.get("text", "") for o in cell.get("outputs", [])] + [
            v for o in cell.get("outputs", []) for k, v in (o.get("data") or {}).items() if k.startswith("text/")
        ]
        joined = " ".join("".join(p) if isinstance(p, list) else str(p) for p in parts)
        found.append(Passage(rel, 0, f"{inside}cell {i}", joined, "cell"))
        pictures += embedded(rel, joined, f"{inside}embedded image of cell {i}")
        shown = [("output image", o.get("data") or {}) for o in cell.get("outputs", [])]
        shown += [("attached image", attachment) for attachment in (cell.get("attachments") or {}).values()]
        for label, images in shown:
            for mime, payload in images.items():
                if mime in ("image/png", "image/jpeg", "image/gif", "image/webp"):
                    raw = "".join(payload) if isinstance(payload, list) else payload
                    pictures.append(Picture(rel, 0, f"{inside}{label} of cell {i}", b64(raw), ".img"))
    return []


def png_text(data: bytes) -> str:
    """The tEXt, zTXt and iTXt chunks of a PNG."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ""
    out, pos = [], 8
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos : pos + 8])
        body = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        try:
            if kind == b"tEXt":
                out.append(body.replace(b"\0", b" ").decode("latin-1"))
            elif kind == b"zTXt":
                key, _, rest = body.partition(b"\0")
                out.append(key.decode("latin-1") + " " + zlib.decompress(rest[1:]).decode("latin-1"))
            elif kind == b"iTXt":
                key, _, rest = body.partition(b"\0")
                flag, rest = rest[0], rest[2:]
                _, _, rest = rest.partition(b"\0")
                _, _, rest = rest.partition(b"\0")
                out.append(key.decode("latin-1") + " " + (zlib.decompress(rest) if flag else rest).decode("utf-8", "replace"))
        except (zlib.error, IndexError):
            out.append("")
        if kind == b"IEND":
            break
    return "\n".join(out)


def pdf_text(rel: str, data: bytes, programs: Programs, found: list[Passage], pictures: list[Picture], inside: str = "") -> list[Finding]:
    found.append(Passage(rel, 0, f"{inside}the raw data of the PDF", data.replace(b"\0", b"").decode("latin-1"), "raw"))
    if not programs.pdftotext:
        return [Finding("course-name", rel, 0, f"{inside}PDF not searched: pdftotext is missing")]
    with tempfile.TemporaryDirectory() as scratch:
        pdf = Path(scratch) / "in.pdf"
        pdf.write_bytes(data)
        proc = subprocess.run([programs.pdftotext, "-layout", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, timeout=300, check=False)
        if proc.returncode:
            return [Finding("course-name", rel, 0, f"{inside}PDF could not be read (pdftotext exit {proc.returncode})")]
        for n, page in enumerate(proc.stdout.decode("utf-8", "replace").split("\f"), 1):
            found.append(Passage(rel, 0, f"{inside}page {n}", page, "page"))
        return pdf_pages(rel, pdf, programs, pictures, inside)


def pdf_pages(rel: str, pdf: Path, programs: Programs, pictures: list[Picture], inside: str) -> list[Finding]:
    """Every page also as an image: a slide may show text that the text layer lacks."""
    if not programs.pdftoppm:
        return [Finding("course-name", rel, 0, f"{inside}PDF pages not searched as images: pdftoppm is missing")]
    prefix = pdf.parent / "page"
    proc = subprocess.run([programs.pdftoppm, "-r", "150", "-png", str(pdf), str(prefix)], capture_output=True, timeout=600, check=False)
    if proc.returncode:
        return [Finding("course-name", rel, 0, f"{inside}PDF pages could not be rendered (pdftoppm exit {proc.returncode})")]
    for n, page in enumerate(sorted(pdf.parent.glob("page*.png")), 1):
        pictures.append(Picture(rel, 0, f"{inside}page {n}", page.read_bytes(), ".png"))
    return []


MAGIC = {rb"PK(?:\x03\x04|\x05\x06)": "ZIP", rb"\x1f\x8b": "gzip", rb"7z\xbc\xaf\x27\x1c": "7z", rb"\xfd7zXZ\0": "xz", rb"BZh[1-9](?:1AY&SY|\x17rE8P\x90)": "bzip2"}


def archive_format(data: bytes) -> str:
    """The format of an archive, which its bytes say and not its name, or ''. The first bytes decide; a ZIP archive may
    also stand behind other data, and is_zipfile finds it from the end."""
    try:
        tarfile.TarInfo.frombuf(data[:512], "utf-8", "surrogateescape")  # it checks the sum of the header
        return "tar"
    except tarfile.HeaderError:
        first = next((name for magic, name in MAGIC.items() if re.match(magic, data)), "")
        return first or ("ZIP" if zipfile.is_zipfile(io.BytesIO(data)) else "")


def zipped(rel: str, data: bytes, programs: Programs, found: list[Passage], pictures: list[Picture]) -> list[Finding]:
    """The members of a ZIP archive, office documents included. What cannot be read is a finding."""
    failed = []

    def unread(what: str) -> None:
        failed.append(Finding("course-name", rel, 0, f"{what}; not searched"))

    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except UNREADABLE:
        unread("archive could not be opened")
        return failed
    with archive:
        members = archive.infolist()
        notes = b"\n".join([archive.comment, *(info.comment for info in members)]).decode("utf-8", "replace")
        found.append(Passage(rel, 0, "the member names and comments", "\n".join([*(info.filename for info in members), notes]), "member"))
        for info in members:
            name, why = info.filename, protected_reason(info.filename)
            if info.is_dir():
                continue
            if why:
                failed.append(Finding("protected", rel, 0, f"member {name}: {why} (not read)"))
                continue
            if info.file_size > 200_000_000:
                unread(f"member {name} too large")
                continue
            try:
                member = archive.read(info)
            except UNREADABLE:
                unread(f"member {name} could not be read")
                continue
            text, inner = decode(member), archive_format(member)
            if is_sheet(name, member):
                failed.append(Finding("protected", rel, 0, f"member {name}: rater's sheet (a table with a column answer_id)"))
            if inner:
                unread(f"member {name} is an archive of the format {inner} inside the archive")
            elif member.startswith(b"%PDF-"):
                failed += pdf_text(rel, member, programs, found, pictures, f"member {name}: ")
            elif suffix(name) in RASTER:
                pictures.append(Picture(rel, 0, f"image {name}", member, suffix(name)))
            elif text is None:
                found.append(Passage(rel, 0, f"member {name}", member.decode("latin-1"), "raw"))
            else:
                found.append(Passage(rel, 0, f"member {name}", text, "member"))
                if suffix(name) == ".ipynb":
                    failed += notebook_cells(rel, text, found, pictures, f"member {name}: ")
                if text.lstrip("\ufeff \t\r\n").startswith("<"):  # XML: a tag may part two words, or one word over two runs
                    found += [Passage(rel, 0, f"member {name}", html.unescape(re.sub(r"<[^>]+>", gap, text)), "member") for gap in (" ", "")]
    return failed


def ocr_control_name() -> str:
    return " ".join(["A" + "I-" + _ASSISTED.capitalize(), _SOFTWARE.capitalize(), "Engi" + "neering"])


def read_pictures(pictures: list[Picture], programs: Programs) -> tuple[list[Passage], list[Finding]]:
    """OCR of every picture, after a positive control: a rendered drawing with the name and the word on it."""
    def failed(message: str) -> tuple[list[Passage], list[Finding]]:
        return [], [Finding("course-name", "", 0, message)]

    if not pictures:
        return [], []
    missing = [n for n, p in (("tesseract", programs.tesseract), ("rsvg-convert", programs.rsvg)) if not p]
    if missing:
        return failed(f"{len(pictures)} images not searched: {', '.join(missing)} missing")
    control = Picture("(control)", 0, "control", (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="240"><rect width="100%" height="100%" fill="white"/>'
        f'<text x="30" y="90" font-family="Helvetica, Arial, sans-serif" font-size="56">{ocr_control_name()}</text>'
        f'<text x="30" y="190" font-family="Helvetica, Arial, sans-serif" font-size="56">{_WORD.capitalize()}</text></svg>'
    ).encode(), ".svg")
    text, error = ocr(control, programs)
    if error or not any(p.search(text) for p in COURSE_OCR) or not tool_hits(text, TOOLS_OCR):
        return failed(f"OCR control failed ({error or 'name not read'}): {len(pictures)} images not searched")
    single = [Picture(p.path, p.line, p.label, frame, p.kind) for p in pictures for frame in gif_frames(p.data)]
    read, unread = [], []
    with concurrent.futures.ThreadPoolExecutor(max(1, (os.cpu_count() or 2))) as pool:
        for pic, (text, error) in zip(single, pool.map(lambda p: ocr(p, programs), single), strict=True):
            if error:
                unread.append(Finding("course-name", pic.path, pic.line, f"{pic.label} could not be read ({error})"))
            else:
                read.append(Passage(pic.path, pic.line, f"the {pic.label}", text, "ocr"))
    return read, unread


def gif_frames(data: bytes) -> list[bytes]:
    """The frames of an animated GIF as single pictures; any other picture as it is. Whether tesseract reads an
    animated GIF depends on the Leptonica it is built with: 1.86 refuses the file, older versions read one frame."""
    if data[:6] not in (b"GIF87a", b"GIF89a"):
        return [data]

    def table(flags: int) -> int:
        return 3 * 2 ** ((flags & 7) + 1) if flags & 0x80 else 0

    def blocks(at: int) -> int:
        while data[at]:
            at += data[at] + 1
        return at + 1

    try:
        pos = 13 + table(data[10])
        head, before, frames = data[:pos], b"", []
        while data[pos] != 0x3B:
            if data[pos] == 0x21:  # an extension belongs to the frame after it
                end = blocks(pos + 2)
                before += data[pos:end]
            else:
                end = blocks(pos + 11 + table(data[pos + 9]))
                frames.append(head + before + data[pos:end] + b"\x3b")
                before = b""
            pos = end
    except IndexError:
        return [data]
    return frames if len(frames) > 1 else [data]


def ocr(pic: Picture, programs: Programs) -> tuple[str, str]:
    """(text, error) of one picture; an SVG is rendered first."""
    if not pic.data:
        return "", "no image data"
    env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
    with tempfile.TemporaryDirectory() as scratch:
        src = Path(scratch) / f"in{pic.kind if pic.kind.startswith('.') and pic.kind != '.img' else '.png'}"
        src.write_bytes(pic.data)
        if pic.kind == ".svg":
            png = Path(scratch) / "drawing.png"
            proc = subprocess.run([programs.rsvg, "-f", "png", "-z", "2", "-b", "white", "-o", str(png), str(src)], capture_output=True, timeout=300, check=False)
            if proc.returncode:
                return "", f"rsvg-convert exit {proc.returncode}"
            src = png
        text = []
        for psm in ("3", "11"):
            try:
                proc = subprocess.run([programs.tesseract, str(src), "stdout", "-l", "eng+deu", "--psm", psm], capture_output=True, timeout=300, env=env, check=False)
            except subprocess.TimeoutExpired:
                return "", "tesseract timed out"
            if proc.returncode:
                err = proc.stderr.decode(errors="replace")
                if "too small" in err.lower():
                    return "", ""
                return "", f"tesseract exit {proc.returncode}"
            text.append(proc.stdout.decode("utf-8", "replace"))
    return "\n".join(text), ""


# links -------------------------------------------------------------------------------------------------

PROSE = {".md", ".markdown", ".html", ".htm", ".ipynb", ".txt", ".rst"}
LINKED = {".md", ".markdown", ".html", ".htm", ".ipynb"}
FENCE = re.compile(r"^[ \t>]*(?:(?:[-*+]|\d+[.)])[ \t]+)?(`{3,}|~{3,})")  # also inside a list item or a quote
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
BLOCK = re.compile(r"^\s*(?:$|#{1,6}\s|\||[-*+]\s|\d+[.)]\s)")  # a line that starts a block: no code span crosses it
URL = re.compile(r"https?://[^\s<>\"'`)\]\\]+", re.IGNORECASE)
MD_LINK = re.compile(r"!?\[(?:[^\[\]]|\[[^\]]*\])*\]\(\s*(<[^>]*>|[^)\s]+)")
MD_INNER = re.compile(r"\[!\[[^\]]*\]\(\s*(<[^>]*>|[^)\s]+)")  # the picture inside a link
MD_DEF = re.compile(r"^\s{0,3}\[([^\]]+)\]:\s*(<[^>]*>|\S+)")
MD_USE = re.compile(r"\[([^\[\]]+)\](?![(:])")  # [name], also the second part of [text][name]
HTML_LINK = re.compile(r"\b(?:href|src)\s*=\s*\\?[\"']([^\"'\\]+)\\?[\"']", re.IGNORECASE)
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)


def code_free_lines(text: str, markdown: bool) -> list[str]:
    """The lines with fenced blocks and inline code blanked (markdown only), so that numbers stay."""
    lines = text.split("\n")
    if not markdown:
        return lines
    out, i = [], 0
    while i < len(lines):
        m, end = FENCE.match(lines[i]), i + 1
        if m:
            closing = re.compile(rf"^[ \t>]*{re.escape(m.group(1)[0])}{{{len(m.group(1))},}}\s*$")
            end = next((n + 1 for n in range(i + 1, len(lines)) if closing.match(lines[n])), len(lines))
            out += [""] * (end - i)
        else:
            while end < len(lines) and not BLOCK.match(lines[end]) and not FENCE.match(lines[end]):
                end += 1
            paragraph = CODE_SPAN.sub(lambda c: re.sub(r"[^\n]", " ", c.group(0)), "\n".join(lines[i:end]))
            out += paragraph.split("\n")
        i = end
    return out


def relative_targets(rel: str, text: str, clickable: bool = False) -> list[tuple[int, str, str]]:
    """(line, written target, resolved path) of every link to a path; the path is '' when the link leaves the
    copy and '/' when it is absolute (it points at the root of the reader's file system, not into the copy).
    `clickable` leaves out what a reader cannot follow: pictures, and definitions that no link uses."""
    markdown = suffix(rel) in (".md", ".markdown", ".ipynb")
    lines = code_free_lines(text, markdown)
    used = {name.lower() for line in lines if not MD_DEF.match(line) for name in MD_USE.findall(line)} if clickable else set()
    found = []
    for n, line in enumerate(lines, 1):
        targets = [m.group(1) for m in HTML_LINK.finditer(line) if not (clickable and m.group(0).lower().startswith("src"))]
        if markdown:
            targets += [m.group(1) for m in MD_LINK.finditer(line) if not (clickable and m.group(0).startswith("!"))]
            targets += [] if clickable else [m.group(1) for m in MD_INNER.finditer(line)]
            targets += [m.group(2) for m in MD_DEF.finditer(line) if not clickable or m.group(1).lower() in used]
        for raw in targets:
            target = raw.strip("<>").strip()
            if not target or target.startswith(("#", "//", "{", "$", "%")) or SCHEME.match(target):
                continue
            path = urllib.parse.unquote(target.split("#", 1)[0].split("?", 1)[0])
            if not path:
                continue
            if path.startswith("/"):
                found.append((n, target, "/"))
                continue
            parts: list[str] = []
            for part in (PurePosixPath(rel).parent / path).parts:
                if part == "..":
                    if not parts:
                        parts = ["\0"]
                        break
                    parts.pop()
                elif part != ".":
                    parts.append(part)
            found.append((n, target, "" if parts == ["\0"] else "/".join(parts)))
    return found


# D2: these pages of this project on GitHub are additional references, no documents of the submission.
REFERENCE = re.compile(r"(?:issues|pull)/\d+(?:/.*)?|actions/runs/\d+(?:/.*)?|commit/[0-9a-f]{7,40}|compare/.+")
REFERENCES = "links to an issue, pull request, Actions run, commit or comparison, let through as additional references (D2)"


def is_reference(url: str) -> bool:
    parsed = urllib.parse.urlsplit(url.rstrip(".,;:!?*"))
    parts = [urllib.parse.unquote(p) for p in parsed.path.split("/") if p]
    return (parsed.netloc.lower().split(":")[0] in ("github.com", "www.github.com") and len(parts) > 2
            and parts[0].lower() == OWNER and parts[1].lower() == PROJECT and bool(REFERENCE.fullmatch("/".join(parts[2:]))))


def own_counterparts(url: str) -> tuple[bool, list[str], str]:
    """(checked?, candidate counterparts in the copy, what the link shows). Checked are every link to this
    project and every link to a document elsewhere on GitHub; a profile, sponsor or start page of another
    project is a reference, not a linked document."""
    parsed = urllib.parse.urlsplit(url.rstrip(".,;:!?*"))
    host = parsed.netloc.lower().split(":")[0]
    parts = [urllib.parse.unquote(p) for p in parsed.path.split("/") if p]
    if host in ("github.com", "www.github.com", "raw.githubusercontent.com"):
        if not parts or parts[0].lower() != OWNER:
            document = host == "raw.githubusercontent.com" or (len(parts) > 3 and parts[2] in ("blob", "tree", "raw"))
            return document, [], "a document of another project"
        if len(parts) < 2 or parts[1].lower().removesuffix(".git") != PROJECT:
            return True, [], "another repository or a profile page"
        rest = parts[2:]
        if host == "raw.githubusercontent.com":
            return True, ["/".join(rest[1:])] if len(rest) > 1 else [], "a raw file"
        if not rest:
            return True, ["README.md"], "the repository's start page"
        if rest[0] in ("blob", "tree", "raw") and len(rest) >= 2:
            return True, ["/".join(rest[2:]) or "README.md"], "a file of the repository"
        return True, [], f"a '{rest[0]}' page"
    if host.endswith(".github.io") and host != f"{OWNER}.github.io":
        return bool(parts), [], "a page of another site"
    if host == f"{OWNER}.github.io":
        if not parts or parts[0] != PROJECT:
            return True, [], "another site"
        page = "/".join(parts[1:])
        if not page:
            return True, ["docs/index.md"], "the documentation site"
        if page.endswith(".html"):
            stem = page[: -len(".html")]
            return True, [f"docs/{page}", f"docs/{stem}.md", f"docs/{stem.removesuffix('index').rstrip('/')}/index.md"], "a page of the site"
        if "." in parts[-1]:
            return True, [f"docs/{page}"], "a file of the site"
        return True, [f"docs/{page}.md", f"docs/{page}/index.md", f"docs/{page}/README.md"], "a page of the site"
    return False, [], ""


LINKS_OF_COPIES = "relative links that are dead in a byte copy and resolve from the identical file it copies"


def resolving_twin(copy: Copy, rel: str, text: str, link: int) -> str:
    """The file with the same bytes from where the link (by its position in the text) resolves, or ''."""
    data = copy.read(rel)
    for other in copy.files:
        if other == rel or suffix(other) != suffix(rel) or protected_reason(other) or (copy.root / other).stat().st_size != len(data):
            continue
        path = relative_targets(other, text)[link][2]
        if (path in copy.files or path in copy.dirs) and copy.read(other) == data:
            return other
    return ""


def rule_links(copy: Copy, notes: Notes) -> list[Finding]:
    found = []
    files, dirs = set(copy.files), copy.dirs
    for rel in copy.files:
        ext = suffix(rel)
        if ext not in PROSE or protected_reason(rel):
            continue
        text = copy.text(rel)
        if text is None:
            continue
        targets = relative_targets(rel, text) if ext in LINKED else []
        reached = {path for _, _, path in targets if path not in ("", "/")}
        for i, (n, written, path) in enumerate(targets):
            if path == "/":
                found.append(Finding("links", rel, n, f"absolute link {written}: only a relative link reaches the copy"))
            elif path not in files and path not in dirs:
                twin = resolving_twin(copy, rel, text, i)
                if twin:
                    notes.add(LINKS_OF_COPIES, f"{rel}:{n}: {written}, as in {twin}")
                else:
                    found.append(Finding("links", rel, n, f"relative link {written} {'does not resolve in' if path else 'leaves'} the copy"))
        lines = code_free_lines(text, markdown=ext in (".md", ".markdown", ".ipynb"))
        for n, line in enumerate(lines, 1):
            references = sum(is_reference(m.group(0)) for m in URL.finditer(line))
            if references:
                notes.add(REFERENCES, f"{rel}:{n}: {references}")
            for m in URL.finditer(line):
                if is_reference(m.group(0)):
                    continue
                own, candidates, shows = own_counterparts(m.group(0))
                if not own:
                    continue
                present = [c for c in candidates if c in files or c in dirs]
                if not candidates:
                    found.append(Finding("links", rel, n, f"GitHub link to {shows}: no counterpart can be in the copy"))
                elif not present:
                    found.append(Finding("links", rel, n, f"GitHub link: its counterpart {candidates[0]} is not in the copy"))
                elif not any(c == rel or c in reached or (c in dirs and any(under(r, c) for r in reached)) for c in present):
                    found.append(Finding("links", rel, n, f"GitHub link: no relative link of this file reaches its counterpart {present[0]}"))
    return found


# architecture and file view ----------------------------------------------------------------------------

SITE = "docs/mkdocs.yml"
MARKDOWN = (".md", ".markdown")


def nav_pages(config: str) -> list[tuple[int, str]]:
    """(line, path in the repository) of every page the nav of the site configuration lists."""
    pages, in_nav = [], False
    for n, line in enumerate(config.split("\n"), 1):
        line = re.sub(r"(\"[^\"]*\"|'[^']*')|(?:^|\s)#.*", lambda m: m.group(1) or "", line)  # a comment, not a # in quotes
        if re.match(r"\S", line) and not line.startswith("-"):
            in_nav = line.startswith("nav:")
            line = line.removeprefix("nav:")
        if in_nav:
            for m in re.finditer(r"(?:^|[:\[,{])\s*([\"']?)([^\"'\[\]{},:]+\.(?:md|markdown))\1\s*(?=$|[\]},])", re.sub(r"^\s*(?:-\s+)+", "", line)):
                pages.append((n, f"docs/{m.group(2).strip().removeprefix('./')}"))
    return pages


def rule_architecture(copy: Copy) -> list[Finding]:
    if SITE not in copy.files:
        return [Finding("architecture", SITE, 0, "the page list of the architecture documentation is not in the copy")]
    pages = nav_pages(copy.text(SITE) or "")
    if not pages:
        return [Finding("architecture", SITE, 0, "the nav lists no page: there is no architecture documentation")]
    return [Finding("architecture", SITE, n, f"the page {page} of the nav is not in the copy") for n, page in pages if page not in copy.files]


_ATTRIBUTES = r"\{:?\s*(?:[#.][\w-]|[\w-]+\s*=)[^}\n]*\}"
SITE_ONLY = [  # what only the site generator renders; a file view shows it as text
    (re.compile(r"^\s*(?:!!!|\?\?\?\+?)\s+[\"\w]"), "an admonition or details marker"),
    (re.compile(rf"(?:\]\([^)\n]*\)|\]\[[^\]\n]*\])\s?{_ATTRIBUTES}|^\s*{_ATTRIBUTES}\s*$"), "an attribute list after an image or link"),
]
TAG = re.compile(r"""<[a-z][\w-]*((?:\s+[\w:@.-]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'>]+))?)*)\s*/?>""", re.IGNORECASE)
ATTRIBUTE = re.compile(r"""([\w:@.-]+)(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'>]+))?""")
SITE_SYNTAX_ELSEWHERE = "site-only syntax and links to .html files in Markdown files outside the nav"


def site_only(rel: str, text: str) -> list[tuple[int, str]]:
    """(line, what) of everything on a page that a repository's file view does not render."""
    lines = code_free_lines(text, markdown=True)
    found = [(n, what) for n, line in enumerate(lines, 1) for rx, what in SITE_ONLY if rx.search(line)]
    prose = "\n".join(lines)
    found += [(prose.count("\n", 0, m.start()) + 1, "HTML with a markdown attribute") for m in TAG.finditer(prose)
              if "markdown" in (name.lower() for name in ATTRIBUTE.findall(m.group(1)))]
    found += [(n, f"a link to {written}, which a file view shows as source") for n, written, path in relative_targets(rel, text)
              if path.lower().endswith((".html", ".htm"))]
    return sorted(found)


def reached(copy: Copy, start: str) -> set[str]:
    """The Markdown files that relative links between Markdown files lead to; a folder shows its README or index."""
    files, seen, queue = set(copy.files), {start}, [start]
    while queue:
        rel = queue.pop()
        for _, _, path in relative_targets(rel, copy.text(rel) or "", clickable=True) if rel in files else []:
            targets = [path] if path in files else [f"{path}/{name}" for name in ("README.md", "index.md")]
            for page in targets:
                if page in files and suffix(page) in MARKDOWN and page not in seen and not protected_reason(page):
                    seen.add(page)
                    queue.append(page)
    return seen


def rule_file_view(copy: Copy, notes: Notes) -> list[Finding]:
    """The grader reads the pages in the file view of a repository, not on the site."""
    nav = [page for _, page in nav_pages(copy.text(SITE) or "")] if SITE in copy.files else []
    pages = {page for page in ["README.md", ABGRENZUNG, *nav] if page in copy.files}
    found = []
    for rel in copy.files:
        if suffix(rel) not in MARKDOWN or protected_reason(rel):
            continue
        for n, what in site_only(rel, copy.text(rel) or ""):
            if rel in pages:
                found.append(Finding("file-view", rel, n, what))
            else:
                notes.add(SITE_SYNTAX_ELSEWHERE, f"{rel}:{n}: {what}")
    linked = reached(copy, "README.md")
    return found + [Finding("file-view", rel, 0, "no chain of relative links leads here from README.md") for rel in sorted(pages - linked - {ABGRENZUNG})]


# documentation of the base ------------------------------------------------------------------------------

PAGES = {".md", ".markdown", ".html", ".htm"}
INHERITED_PAGES = "pages of the inherited base that the copy keeps: less than half of their lines are the base's"
_SHINGLE = 6


_START = re.compile(r"^(?:[\s>#+-]|(?:\d+[.)]|\d+(?:\.\d+)+[.)]?)(?:\s|$))+")  # marks and list numbers: 3. 3) 3.1


def page_lines(text: str) -> list[str]:
    """The lines that say something, without indentation and marks: a blank line is nobody's text."""
    text = re.sub(r"</?[A-Za-z!][^<>]*>", lambda tag: re.sub(r"[^\n]", " ", tag.group(0)), text)
    lines = (re.sub(r"\s+", " ", _START.sub("", re.sub(r"[*_`]", "", line))).strip() for line in text.split("\n"))
    return [line for line in lines if re.search(r"\w", line)]


class BaseText:
    """The lines of base pages, to find them again after a move, a new line width or a split of the page."""

    def __init__(self, texts: list[str]) -> None:
        self.lines, self.runs = set(), set()
        for text in texts:
            lines = page_lines(text)
            self.lines.update(lines)
            words = " ".join(lines).split(" ")
            self.runs.update(" ".join(words[i : i + _SHINGLE]) for i in range(len(words) - _SHINGLE + 1))

    def unchanged(self, lines: list[str], whole: bool = True) -> int:
        """How many of the lines stand in the base pages: as a whole line, or as words of a longer run that may
        go on in the next line. Without `whole` only the runs count: a heading like "Context" proves nothing."""
        words = [(word, n) for n, line in enumerate(lines) for word in line.split(" ")]
        found = [False] * len(words)
        for i in range(len(words) - _SHINGLE + 1):
            if " ".join(word for word, _ in words[i : i + _SHINGLE]) in self.runs:
                found[i : i + _SHINGLE] = [True] * _SHINGLE
        new = {n for (_, n), old in zip(words, found, strict=True) if not old}
        return sum(n not in new or (whole and line in self.lines) for n, line in enumerate(lines))


def base_sources(copy: Copy) -> dict[str, str]:
    """File of the copy under docs/ -> the base file it stems from: the same path, or git's rename or copy."""
    base = {path: sha for path, sha in copy.base().items() if under(path, "docs")}
    source = {rel: rel for rel in copy.files if rel in base}
    if copy.commit:
        names = git(copy.repo, "diff", "--name-status", "-z", "-l0", "--find-renames", "--find-copies-harder", BASE, copy.commit,
                    "--", "docs").decode("utf-8", "surrogateescape").split("\0")
        while len(names) > 1:
            status = names.pop(0)
            old, new = names.pop(0), names.pop(0) if status[0] in "RC" else ""
            if new in copy.files:
                source.setdefault(new, old)
    by_content = {sha: path for path, sha in base.items()}
    for rel in copy.files:  # a folder may hold what the commit does not
        if under(rel, "docs") and rel not in source and not protected_reason(rel):
            data = copy.read(rel)
            sha = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
            if data and sha in by_content:
                source[rel] = by_content[sha]
    return source


def rule_inherited_docs(copy: Copy, notes: Notes) -> list[Finding]:
    """D3 f: under docs/, a page of the base must be rewritten and any other file of it used by the copy."""
    source, found = base_sources(copy), []
    source.pop(SITE, None)  # configuration
    texts = {path: git(copy.repo, "cat-file", "blob", sha).decode("utf-8", "replace")
             for path, sha in copy.base().items() if under(path, "docs") and suffix(path) in PAGES}
    whole_base = BaseText(list(texts.values()))
    notes.setdefault(INHERITED_PAGES, [])
    for rel in copy.files:
        if suffix(rel) not in PAGES or protected_reason(rel) or (rel in copy.base() and not under(rel, "docs")):
            continue  # the README of a service of the base belongs to its code
        lines = page_lines(copy.text(rel) or "")
        of, unchanged = source.get(rel, ""), 0
        if of in texts:
            unchanged = BaseText([texts[of]]).unchanged(lines)
        if 2 * unchanged < len(lines) and 2 * whole_base.unchanged(lines, whole=False) >= len(lines):
            of, unchanged = "pages of docs/", whole_base.unchanged(lines)  # split off, or put together from several pages
        numbers = f"{unchanged} of {len(lines)} lines stand in {of or 'no page'} at {BASE}"
        if lines and 2 * unchanged >= len(lines):
            found.append(Finding("inherited-docs", rel, 0, f"a page of the inherited base: {numbers}", "pages"))
        elif rel in source:
            notes.add(INHERITED_PAGES, f"{rel}: {numbers}")
    refused = {f.path for f in found}
    used = {path for rel in copy.files if suffix(rel) in LINKED and rel not in refused and not protected_reason(rel)
            for _, _, path in relative_targets(rel, copy.text(rel) or "")}
    others = [rel for rel in source if suffix(rel) not in PAGES and rel not in used]
    config = copy.text(SITE) or "" if SITE in copy.files else ""
    outside = [copy.text(rel) or "" for rel in copy.files if not under(rel, "docs") and rel not in OWN_FILES and not protected_reason(rel)]
    for rel in others:
        if not mentions(config, rel.removeprefix("docs/")) and not any(mentions(text, rel) for text in outside):
            kind = "pictures" if work_kind(rel) == "picture" else "other files"
            found.append(Finding("inherited-docs", rel, 0, f"stems from {source[rel]} at {BASE}, and nothing the copy keeps shows or names it", kind))
    return found


# candidates --------------------------------------------------------------------------------------------

OLD_WORDS = {"copy", "kopie", "old", "alt", "backup", "bak", "orig", "legacy", "archive", "archiv", "deprecated", "obsolete", "unused"}
MATERIAL_WORDS = {"material", "materials", "materialien", "unterlagen", "kursunterlagen", "moodle"}
VERSION = re.compile(r"[-_]v\d+(?![a-z])", re.IGNORECASE)
VERSION_MARK = "an old version (version mark in the name)"
DUPLICATE_MIN = 512


def candidate_reason(segment: str) -> str:
    words = set(re.split(r"[^a-z0-9]+", segment.lower()))
    if names_course(segment):
        return "named after the earlier course (course material)"
    if words & MATERIAL_WORDS:
        return "a material folder"
    if words & OLD_WORDS or segment.endswith(("~", ".bak", ".orig", ".old", ".swp")):
        return f"an old version or copy ({', '.join(sorted(words & OLD_WORDS)) or 'suffix'})"
    if VERSION.search(segment):
        return VERSION_MARK
    return ""


OWN_FILES = {ABGRENZUNG}  # it names paths without using them
IN_USE = "old-looking names and identical files that stay because the copy uses them (D4)"


def mentions(text: str, path: str, start: bool = False) -> bool:
    """Does the text name the path, and not a longer name that contains it? With `start` the path must not go on
    to the left either: "../a/x.png" does not name the x.png beside the page."""
    before = r"(?<![\w/-])(?:\./)?" if start and not path.startswith("/") else r"(?<![\w-])"
    return path in text and bool(re.search(rf"{before}{re.escape(path)}(?![\w-]|\.\w)", text))


DATED = re.compile(r"(?:^|/)\d{4}-\d{2}-\d{2}[^/]*(?:/|$)")


class Uses:
    """Which file of the copy imports, reads or cites a file or folder."""

    def __init__(self, copy: Copy) -> None:
        self.texts = {rel: text for rel in copy.files
                      if rel not in OWN_FILES and not protected_reason(rel) and (text := copy.text(rel))}
        self.paths = [*copy.files, *copy.dirs]
        # A bare file name in a text means the file beside it, in the folder of the same name (a page and its
        # records), or in a folder the page links into.
        self.homes = {rel: {str(PurePosixPath(rel).parent), rel.rsplit(".", 1)[0]} for rel in self.texts}
        self.links = {rel: {path for _, _, path in relative_targets(rel, text)} for rel, text in self.texts.items() if suffix(rel) in LINKED}
        for rel, paths in self.links.items():
            self.homes[rel] |= {str(PurePosixPath(path).parent) for path in paths}

    def label(self, path: str) -> str:
        """The shortest end of the path that names nothing else in the copy."""
        parts = path.split("/")
        for i in range(len(parts) - 1, 0, -1):
            end = "/".join(parts[i:])
            if sum(other == end or other.endswith("/" + end) for other in self.paths) == 1:
                return end
        return path

    def user(self, path: str) -> str:
        """The first file outside the path that names it, or ''."""
        folder, _, name = path.rpartition("/")
        label, stem = self.label(path), PurePosixPath(name).stem
        # A text that names a dated record folder as a whole, by a path, cites the files directly in it.
        records = "/".join(folder.split("/")[-max(2, self.label(folder).count("/") + 1) :])
        record = re.compile(rf"(?<![\w-]){re.escape(records)}/?(?![\w./-])") if DATED.search(folder) else None
        module = re.compile(rf"\b(?:import|from)\s+([\w.]*\.)?{re.escape(stem)}\b|[\"']{re.escape(stem)}[\"']") if name.endswith(".py") else None
        alone = sum(other.rpartition("/")[2] == name for other in self.texts) == 1
        for rel, text in self.texts.items():
            if under(rel, path):
                continue
            beside = [path[len(home) + 1 :] for home in self.homes[rel] if home != "." and path.startswith(home + "/")]
            app, _, asset = path.partition("/public/")  # Next.js serves public/ at the root of the app
            if asset and under(rel, app):
                beside.append("/" + asset)
            if mentions(text, label) or any(mentions(text, short, start=True) for short in beside) or path in self.links.get(rel, ()):
                return rel
            if module and rel.endswith(".py"):
                for m in module.finditer(text):
                    package = (m.group(1) or "").strip(".").replace(".", "/")
                    if under(folder[::-1], package[::-1]) if package else alone or rel.rpartition("/")[0] == folder:
                        return rel
            if record and not under(rel, folder) and record.search(text):
                return rel
        return ""


def rule_candidates(copy: Copy, notes: Notes) -> list[Finding]:
    def kept(rel: str) -> bool:
        return any(under(rel, k) for k in KEEP)

    uses, found = Uses(copy), []
    groups: dict[str, list] = {}
    users: dict[str, str] = {}
    for rel in copy.files:
        parts = rel.split("/")
        for i, segment in enumerate(parts):
            why = "" if kept(rel) else candidate_reason(segment)
            if not why:
                continue
            path = "/".join(parts[: i + 1])
            prefix = path + ("/" if i < len(parts) - 1 else "")
            if prefix not in users:
                users[prefix] = uses.user(path) if why == VERSION_MARK else ""
            if not users[prefix]:
                groups.setdefault(prefix, [why, 0])[1] += 1
                break  # a used folder answers for itself, not for the version marks inside it
    for prefix, user in sorted(users.items()):
        if user:
            notes.add(IN_USE, f"{prefix}: named by {user}")
    for prefix, (why, n) in sorted(groups.items()):
        nobody = ", and no file of the copy names it" if why == VERSION_MARK else ""
        found.append(Finding("candidates", prefix, 0, f"{why}{f' ({n} files)' if prefix.endswith('/') else ''}{nobody}; exclude or keep only on Erhan's word"))
    by_content: dict[str, list[str]] = {}
    for rel in copy.files:
        if not protected_reason(rel) and len(data := copy.read(rel)) >= DUPLICATE_MIN:
            by_content.setdefault(hashlib.sha256(data).hexdigest(), []).append(rel)
    for paths in sorted(p for p in by_content.values() if len(p) > 1):
        user = {rel: next((f"kept: {why}" for k, why in KEEP.items() if under(rel, k)), "") or uses.user(rel) for rel in paths}
        unused = [rel for rel in paths if not user[rel]]
        if unused:
            others = [rel for rel in paths if rel != unused[0]]
            also = ", ".join(others[:5]) + (f" and {len(others) - 5} more" if len(others) > 5 else "")
            found.append(Finding("candidates", unused[0], 0, f"unused copy? no file of the copy names it; identical content in {len(paths)} files: also {also}"))
        else:
            notes.add(IN_USE, "; ".join(f"{rel} ({user[rel] if user[rel].startswith('kept') else 'named by ' + user[rel]})" for rel in paths))
    return found


# readme and slides ---------------------------------------------------------------------------------------

AI_WORD = re.compile(r"(?i)\b(?:ai|ki)\b|k\u00fcnstliche intelligenz|artificial intelligence")
THIRD_PARTY = re.compile(r"(?i)third[- ]party|dritt|fremd")
STRUCTURE = re.compile(  # the folder structure as words of their own: a "Hilfsmittelverzeichnis" is a list, no folder
    r"(?i)\b(?:ordner|verzeichnis|datei|projekt)struktur\b"
    r"|\b(?:struktur|aufbau|structure|layout)\b.*\b(?:ordners?|verzeichniss?(?:es)?|repositor(?:y|ys|iums)|folders?|director(?:y|ies)|projekts?|project)\b"
    r"|\b(?:folder|directory|repository|project|file)\s+(?:structure|layout|tree)\b|^\W*(?:ordner|verzeichnisse?|folders?|directories)\W*$"
)


HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")


def headings(text: str) -> list[tuple[int, str]]:
    """(line, text) of the ATX and setext headings outside fenced blocks."""
    lines = code_free_lines(text, markdown=True)
    found = []
    for n, line in enumerate(lines):
        m = HEADING.match(line)
        if m:
            found.append((n + 1, m.group(2)))
        elif n + 1 < len(lines) and line.strip() and not LIST_ITEM.match(line) and re.fullmatch(r" {0,3}(=+|-+)\s*", lines[n + 1]):
            found.append((n + 1, line.strip()))
    return found


def rule_readme(copy: Copy) -> list[Finding]:
    if "README.md" not in copy.files:
        return [Finding("readme", "README.md", 0, "README.md is not at the top of the copy")]
    heads = headings(copy.text("README.md") or "")
    found = []
    if not heads or not (AI_WORD.search(heads[0][1]) and THIRD_PARTY.search(heads[0][1])):
        found.append(Finding("readme", "README.md", heads[0][0] if heads else 0, "the first heading is not the declaration of AI use and third-party material"))
    if len(heads) < 2 or not STRUCTURE.search(heads[1][1]):
        found.append(Finding("readme", "README.md", heads[1][0] if len(heads) > 1 else 0, "the second heading is not the folder structure"))
    return found


def rule_slides(copy: Copy, allow_missing: bool, *, run_check: bool = True) -> list[Finding]:
    placed = [f for f in copy.files if f.rsplit("/", 1)[-1] == SLIDES]
    in_folder = [f for f in placed if "/" in f]
    found = [Finding("slides", f, 0, "the slides lie at the top, not in a subfolder") for f in placed if "/" not in f]
    found += [Finding("slides", f, 0, "the slides file is not a PDF") for f in in_folder if not copy.read(f).startswith(b"%PDF-")]
    if not in_folder and not allow_missing:
        found.append(Finding("slides", "", 0, f"no subfolder holds {SLIDES} (use --allow-missing-slides before the slides exist)"))
    return found + (run_slides_check(copy) if run_check and SLIDES_CHECK in copy.files else [])


def run_slides_check(copy: Copy) -> list[Finding]:
    """What `check.py --final` says when a reader runs it in the folder, without the words it quotes."""
    run = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(copy.root.resolve() / SLIDES_CHECK), "--final"], cwd=copy.root,
                         capture_output=True, text=True, encoding="utf-8", check=False)
    said = [re.split(r""": ['"]""", line)[0] for line in run.stdout.splitlines() if line.startswith("FINDING ")]
    if run.returncode and not said:
        said = [f"ended with exit {run.returncode} and named no finding"]
    return [Finding("slides", SLIDES_CHECK, 0, f"run in the folder: {line.removeprefix('FINDING ')}") for line in said]


# secret scan -------------------------------------------------------------------------------------------------


def decoded(copy: Copy, programs: Programs) -> list[Passage]:
    """What a scan of the files themselves does not see: joined notebook cells, PDF pages, members of archives and
    UTF-16 text."""
    return [p for p in copy.shown(programs)[0] if p.kind in ("cell", "page", "member") or (p.kind == "text" and b"\0" in copy.read(p.path))]


def rule_secret_scan(copy: Copy, programs: Programs) -> list[Finding]:
    """gitleaks with the configuration the copy carries from the repository, over the folder and over what only the
    decoded files show. It reads every file, so it does not run while a protected file (never to be read) is in the
    folder."""
    if not programs.gitleaks:
        return [Finding("secret-scan", "", 0, "gitleaks not found: the repository's secret scan did not run")]
    if any(protected_reason(f) for f in copy.files) or copy.git_dirs or copy.links or ignored(copy):
        return [Finding("secret-scan", "", 0, "not run: the folder holds protected files (see protected), which no program may read")]
    if not (copy.root / ".gitleaks.toml").is_file():
        return [Finding("secret-scan", ".gitleaks.toml", 0, "the repository's gitleaks configuration is not in the copy; the scan did not run")]
    found = gitleaks(copy, programs, copy.root)
    shown = decoded(copy, programs)
    with tempfile.TemporaryDirectory() as scratch:
        for n, p in enumerate(shown):
            (Path(scratch) / f"{n}.txt").write_text(p.text, encoding="utf-8", errors="replace")
        for leak in gitleaks(copy, programs, Path(scratch)) if shown else []:
            if not leak.path:  # the scan itself failed
                found.append(leak)
                continue
            p = shown[int(leak.path.removesuffix(".txt"))]
            found.append(Finding("secret-scan", p.path, leak.line if p.kind == "text" else 0, f"{p.where}: {leak.message}"))
    return list(dict.fromkeys(found))


def gitleaks(copy: Copy, programs: Programs, folder: Path) -> list[Finding]:
    """The leaks in the folder, by file, line and rule."""
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "gitleaks.json"
        cmd = [programs.gitleaks, "dir", ".", "--redact", "--no-banner", "--exit-code", "3", "--config",
               str(copy.root / ".gitleaks.toml"), "--report-format", "json", "--report-path", str(report)]
        if (copy.root / ".gitleaksignore").is_file():
            cmd += ["--gitleaks-ignore-path", str(copy.root / ".gitleaksignore")]
        proc = subprocess.run(cmd, cwd=folder, capture_output=True, timeout=1800, check=False)
        if proc.returncode not in (0, 3) or not report.is_file():
            return [Finding("secret-scan", "", 0, f"gitleaks failed (exit {proc.returncode}); the scan did not complete")]
        leaks = json.loads(report.read_text() or "[]")
    found = [Finding("secret-scan", leak.get("File", ""), int(leak.get("StartLine") or 0), f"gitleaks rule {leak.get('RuleID')}") for leak in leaks]
    if proc.returncode == 3 and not found:
        found.append(Finding("secret-scan", "", 0, "gitleaks reported leaks without a report entry"))
    return found


def rule_abgrenzung(copy: Copy) -> list[Finding]:
    if ABGRENZUNG not in copy.files:
        return [Finding("abgrenzung", ABGRENZUNG, 0, "ABGRENZUNG.md is not at the top of the copy")]
    if copy.text(ABGRENZUNG) != abgrenzung_text(copy.repo, copy.commit):
        return [Finding("abgrenzung", ABGRENZUNG, 0, "does not agree with git for this commit: run `python3 tools/ffhs_copy.py abgrenzung --write` on main")]
    return []


def run_rules(copy: Copy, programs: Programs, allow_missing_slides: bool) -> tuple[list[Finding], Notes]:
    notes = Notes()
    # A folder passed to check can have a replaced script or extra files it would load.
    files = rule_excluded(copy) + rule_originals(copy) + rule_protected(copy) + rule_inventory(copy)
    return (
        files + rule_secret_scan(copy, programs) + rule_course_name(copy, programs)
        + rule_container_tools(copy, programs) + rule_inherited_docs(copy, notes) + rule_architecture(copy)
        + rule_file_view(copy, notes) + rule_links(copy, notes) + rule_readme(copy) + rule_candidates(copy, notes)
        + rule_slides(copy, allow_missing_slides, run_check=not files) + rule_abgrenzung(copy)
    ), notes


# --- ABGRENZUNG.md ------------------------------------------------------------------------------------------

DESCRIPTIONS = {
    ".claude/": "Agenten-Einrichtung der Entwicklungssitzungen (Vorbereitung und Wartung)",
    ".github/": "CI",
    "": "README, Lizenz, Arbeitsregeln der Entwicklungssitzungen, Einstellungen von Git und CI",
    "apps/": "Konsole TarifGuard",
    "data/": "datierte Manifeste der BAG-Dokumente mit SHA-256",
    "db/": "Datenbankschema",
    "docs/": "Dokumentation der Projektarbeit: Architektur in zwölf Kapiteln, Entscheide (ADR), Nachweise, Weg des Projekts und sechs Bilder der AI-Schritte",
    "experiments/": "Versuch neben dem Produkt: Leser, Gegenleser und Mensch suchen den Grund einer Tarifänderung; "
    "ein zweiter Versuch misst die Suche mit einer Kontextzeile",
    "notebooks/": "zwei ausgeführte Notebooks: die KI-Pipeline Schritt für Schritt und die Auswertung Z6 mit ihren Eingaben",
    "praesentation/": "Folien der Schlusspräsentation (PDF) mit Quelle, Drehbuch, Fragenliste und der Prüfung jeder Zahl; Farben, Schriften und Wortmarke "
    "folgen dem Auftritt der Basis, Inhalt und Zeichnungen sind Projektarbeit",
    "scripts/": "Startskripte",
    "services/": "Dienste der Plattform",
    "tools/": "Werkzeuge; darin der Change Analyst",
    "apps/tarifguard/": "Konsole; im Projekt die Seiten unter `/change-analyst`",
    "services/ingestion/": "Import und Einfrieren; im Projekt datierter Import mehrerer Ausgaben und Ausgabenvergleich",
    "services/serving/": "Lese-API (REST, FHIR R4) mit der semantischen Suche; übernommen: am Code unter `src/` änderte sich nichts, nur an "
                         "README, Abhängigkeiten (`pyproject.toml`, `uv.lock`) und zwei Testdateien, eine davon neu",
    "services/mcp/": "MCP-Server mit lesenden Werkzeugen",
    "services/intelligence/": "TarifIQ, Regelprüfungen ohne Sprachmodell",
    "tools/bench/": "Messung der Antwortzeit der semantischen Suche",
    "tools/commentary_rag/": "Change Analyst: Änderungsbericht, Suche in den BAG-Kommentaren, Belegagent, API, Auswertung",
    "tools/docs_navigation.py": "schreibt die Links zwischen den Seiten der Dokumentation und prüft sie",
    "tools/docs_hook.py": "führt diese Prüfung beim Bau der Dokumentationsseite aus",
    "tools/drawings/": "zeichnet die sechs Bilder der KI-Schritte und die zwei des Notebooks und vergleicht jede Zahl und jedes Zitat darin mit dem Nachweis; "
    "`looked_at.json` hält fest, welche Fassung jemand angesehen hat",
    "tools/journey_numbers.py": "zählt Pull Requests, Zeilen, Läufe, Issues und Sitzungen des Projekts",
    "tools/journey_numbers.json": "die gezählten Werte dazu",
    "tools/search_eval/": "Auswertung der semantischen Suche",
    **dict.fromkeys((f"tools/test_{name}.py" for name in ("docs_hook", "docs_navigation", "drawings", "journey_numbers")), "Tests dazu"),
}
# (folder, what the base brought) and (paths, text) of the project work. The links rule checks every path.
TAKEN_OVER = (
    ("services/ingestion/", """Import der Analysenliste aus einer Datei und der Spezialitätenliste, die KI-Zuordnung vor dem
  Einfrieren (`ai_map`), eingefrorene und versionierte Datensätze mit Hash;"""),
    ("services/serving/", """Lese-API (REST, FHIR R4) mit Stichtag und Versionsvergleich, die regelbasierte Erklärung ohne
  Sprachmodell und **die semantische Suche über Tarifdaten** (pgvector, e5-Embedder);"""),
    ("services/mcp/", "**der MCP-Server** mit lesenden Werkzeugen;"),
    ("services/intelligence/", "TarifIQ, Regelprüfungen ohne Sprachmodell;"),
    ("apps/", """die Konsole TarifGuard. Zwei weitere Apps sind Platzhalter der Basis, nicht Teil der Projektarbeit, und liegen nur im
  Repository auf GitHub;"""),
    ("db/", "das Datenbankschema;"),
    ("tools/search_eval/", "die Auswertung der semantischen Suche."),
)
PROJECT_WORK = """\
- Der **Change Analyst** ([`tools/commentary_rag/`](tools/commentary_rag/)): Vergleich zweier datierter Ausgaben ohne
  Sprachmodell, der Änderungsbericht mit den amtlichen Belegen, die Belegantwort aus geprüften Quellen, die Suche in
  den Kommentaren des BAG, seine API und drei Seiten der Konsole ([`apps/tarifguard/`](apps/tarifguard/)): Hauptseite
  `/change-analyst`, Produktseite `/change-analyst/alle-aenderungen`, Vergleichsseite `/change-analyst/vergleichsarm`.
- Die **Hauptseite** zeigt jeden Schritt der KI-Pipeline: Vorbereitung, Frage und Messung
  ([Nachweis](docs/evidence/2026-12-28-ai-engineering-console.md)).
- Der datierte Import mehrerer Ausgaben
  ([`manifest.py`](services/ingestion/src/tarifhub_ingest/ingestion/manifest.py)) und der Ausgabenvergleich
  ([`edition_comparison.py`](services/ingestion/src/tarifhub_ingest/ingestion/edition_comparison.py)).
- Der **Dokumentenkorpus**: die Kommentare des BAG zu den Ausgaben der Analysenliste und das Handbuch zur
  Analysenliste. Die Manifeste in [`data/manifests/`](data/manifests/) nennen Quelle und SHA-256 jedes Dokuments; die
  Dokumente selbst liegen nicht im Repository auf GitHub; unveränderte Kopien der sieben, die das Produkt liest, liegen
  nur im Ordner auf dem GitLab der Hochschule.
- Der **zweite Leser des Imports** mit Gegenleser, gebaut, gemessen und ausgeschaltet: Der Import liest den Kommentar
  weiterhin mit dem kleinen lokalen LLM ([Nachweis](docs/evidence/2026-12-29-reviewed-reader.md)).
- Die **agentische Erweiterung**: der begrenzte Belegagent, der über weitere Suchen entscheidet
  ([`evidence_agent.py`](tools/commentary_rag/evidence_agent.py),
  [`agent_search.py`](tools/commentary_rag/agent_search.py)), und sein **Vergleich mit der einfachen Suche**
  ([Nachweis](docs/evidence/2026-12-21-search-ways/README.md)).
- Der **Entwurf** eines LLM und seine Prüfungen: Code und zwei Prüfungen durch andere LLM, von denen die zweite nur
  zurückhalten kann ([Architektur, Kapitel 8](docs/architecture/08-crosscutting-concepts.md#what-each-check-stops)).
  Eine **dritte Prüfung**, welche die gefragte Position kennt, ist gebaut und ausgeschaltet: Ihre Messung hatte zu wenige
  Fälle für einen Entscheid ([Nachweis](docs/evidence/2026-12-29-position-check/README.md)).
- Die **Antwort der Produktseite**: Code baut sie aus amtlichen Werten und Sätzen des BAG, die der Autor freigegeben hat,
  ohne LLM ([ADR-037](docs/adr/037-evidence-answer.md)).
- Die **Auswertung gegen die menschliche Referenz** (Z4, Z5): vier Modelle als Prüfer, gemessen an den Urteilen des
  Autors ([`tools/commentary_rag/z4/`](tools/commentary_rag/z4/), [Nachweis](docs/evidence/2026-12-11-z4-primary-run.md)).
  Von den vier erreicht im Dezember eines, `gpt-6.2-astra`, die Schwellen: Kappa 0.69 gegen den Autor, 0.36 gegen eine
  zweite Person, die bei 14 von 20 Antworten gleich urteilte wie er, Kappa 0.45
  ([zweite Beurteilung](docs/evidence/2026-12-26-second-rating/README.md)).
- Das getrennte **Experiment zum Fine-Tuning** (LoRA, Z3), nicht Teil des Produkts
  ([`change_extractor.py`](tools/commentary_rag/change_extractor.py),
  [Nachweis](docs/evidence/2026-12-03-z3-change-extractor.md)).
- Der **Versuch mit zwei Agenten** ([`experiments/reason-review/`](experiments/reason-review/README.md)), nicht Teil des
  Produkts: Ein Leser sucht den Grund einer Tarifänderung, ein Gegenleser prüft ihn, ein Mensch entscheidet
  ([Regel der Messung](docs/evidence/2026-12-28-reason-review/rule.md)).
- Der **Versuch «Suche mit Kontextzeile»** ([`experiments/context-search/`](experiments/context-search/README.md)), nicht Teil des
  Produkts: Ein Modell schreibt vor jede Stelle der BAG-Kommentare eine Zeile, und eine Messung mit vorher festgelegter Regel
  vergleicht die Suche mit und ohne diese Zeile ([Nachweis](docs/evidence/2026-12-29-context-search.md)).
- Das ausgeführte **Notebook der KI-Pipeline** ([`notebooks/ai-pipeline/`](notebooks/ai-pipeline/README.md)): zehn Schritte vom PDF zur
  Antwort am Code des Projekts, mit gespeicherten Ausgaben eines echten Laufs.
- Das ausgeführte **Notebook** ([`notebooks/z6-change-analyst/`](notebooks/z6-change-analyst/README.md)): Kosten,
  Tokens, Latenz, Traces, Z4 und Z5.
- Die **Architektur in zwölf Kapiteln** ([`docs/architecture/`](docs/architecture/README.md)) mit Entscheiden, Nachweisen und
  Bildern.
- Die **Folien** der Schlusspräsentation ([`praesentation/`](praesentation/README.md)) mit Drehbuch, Fragenliste und der
  Quelle jeder Zahl."""


@dataclasses.dataclass
class Row:
    key: str
    unchanged: int = 0
    changed: int = 0
    new: int = 0
    plus: int = 0
    minus: int = 0

    def kind(self) -> str:
        if not self.unchanged + self.changed:
            return "neu"
        if self.new:
            return "erweitert"
        return "übernommen, angepasst" if self.changed else "übernommen"


def copied(repo: Path, commit: str) -> dict[str, str]:
    """Path -> git object of every file of the commit that the export writes."""
    return {path: sha for mode, kind, sha, path in tree(repo, commit)
            if kind == "blob" and mode != "120000" and not protected_reason(path) and not any(under(path, p) for p in EXCLUDE)}


def file_stats(repo: Path, commit: str, self_text: str | None) -> dict[str, tuple[str, int, int]]:
    """Per file of the copy: unchanged, changed or new since the base, lines added, lines removed."""
    base = {path: sha for _, _, sha, path in tree(repo, BASE)}
    now = copied(repo, commit)
    lines = {}
    # git reads the changed files to count their lines: never the protected ones.
    protected = [":(exclude,glob)**/.env*", ":(exclude,glob)**/*.local.*", ":(exclude)tools/commentary_rag/local"]
    protected += [f":(exclude,literal){path}" for path in {*base, *(path for _, _, _, path in tree(repo, commit))} if protected_reason(path)]
    for rec in git(repo, "diff", "--no-renames", "--numstat", "-z", BASE, commit, "--", ".", *protected).split(b"\0"):
        if rec:
            plus, minus, path = rec.decode("utf-8", "surrogateescape").split("\t", 2)
            lines[path] = (int(plus) if plus != "-" else 0, int(minus) if minus != "-" else 0)
    stats = {path: ("new" if path not in base else "unchanged" if base[path] == sha else "changed", *lines.get(path, (0, 0)))
             for path, sha in now.items()}
    if self_text is not None and ABGRENZUNG not in base:
        stats[ABGRENZUNG] = ("new", self_text.count("\n"), 0)
    return stats


def absent(repo: Path, commit: str) -> dict[str, list[str]]:
    """Group of "Nicht in diesem Ordner" -> the tracked paths of the commit that the folder lacks; each is in one group."""
    kept = copied(repo, commit)
    groups: dict[str, list[str]] = {title: [] for title, *_ in (*ABSENT, LEFT_LOCAL, LEFT_LINKS)}
    for _, _, _, path in tree(repo, commit):
        if path not in kept:
            named = next((title for title, _, entries in ABSENT if any(under(path, entry) for entry in entries)), LEFT_LINKS[0])
            groups[LEFT_LOCAL[0] if protected_reason(path) else named].append(path)
    return groups


def places(paths: list[str]) -> str:
    """Where the files of a group lie: the excluded folder, else the folder they stand in; a single file by its path. A
    name that the rules refuse is counted, not spelled."""
    by_place: dict[str, list[str]] = {}
    for path in paths:
        entry = next((e for e in EXCLUDE if under(path, e)), path)
        folder = entry if entry != path else path.rpartition("/")[0]
        by_place.setdefault(folder + "/" if folder else path, []).append(path)
    shown, hidden = [], 0
    for place, members in sorted(by_place.items()):
        name = members[0] if len(members) == 1 else place
        if names_course(name) or tool_hits(name):
            hidden += len(members)
        else:
            shown.append(f"`{name}`" + (f" ({len(members)})" if len(members) > 1 else ""))
    return ", ".join([*shown, *([f"ohne Namen ({hidden})"] if hidden else [])])


def absent_table(repo: Path, commit: str) -> list[str]:
    reasons = {title: reason for title, reason, *_ in (*ABSENT, LEFT_LOCAL, LEFT_LINKS)}
    groups = {title: paths for title, paths in absent(repo, commit).items() if paths}
    return ["| Gruppe | Dateien | Grund | Ort |", "|---|---:|---|---|",
            *(f"| {title} | {len(paths)} | {reasons[title]} | {places(paths)} |" for title, paths in groups.items()),
            f"| **Summe** | {sum(map(len, groups.values()))} | | |"]


def top_key(path: str) -> str:
    return path.split("/", 1)[0] + "/" if "/" in path else ""


def module_key(path: str) -> str | None:
    parts = path.split("/")
    if parts[0] in ("tools", "services", "apps") and len(parts) > 1:
        return "/".join(parts[:2]) + ("/" if len(parts) > 2 else "")
    return None


def rows(stats: dict[str, tuple[str, int, int]], key) -> list[Row]:
    table: dict[str, Row] = {}
    for path, (state, plus, minus) in stats.items():
        k = key(path)
        if k is not None:
            row = table.setdefault(k, Row(k))
            setattr(row, state, getattr(row, state) + 1)
            row.plus += plus
            row.minus += minus
    return sorted(table.values(), key=lambda r: (r.key == "", r.key))


def table(title: str, table_rows: list[Row], total: bool = False) -> list[str]:
    out = [
        f"| {title} | Einordnung | Dateien | übernommen, unverändert | übernommen, geändert | neu | Zeilen hinzu | Zeilen weg | Inhalt |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]

    def cells(r: Row) -> str:
        return f"{r.unchanged + r.changed + r.new} | {r.unchanged} | {r.changed} | {r.new} | {r.plus} | {r.minus}"

    for r in table_rows:
        name = f"`{r.key}`" if r.key else "Dateien im Wurzelverzeichnis"
        out.append(f"| {name} | {r.kind()} | {cells(r)} | {DESCRIPTIONS.get(r.key, '')} |")
    if total:
        everything = Row("", *(sum(getattr(r, f) for r in table_rows) for f in ("unchanged", "changed", "new", "plus", "minus")))
        out.append(f"| **Summe** | | {cells(everything)} | |")
    return out


def abgrenzung_text(repo: Path, commit: str, self_text: str | None = None) -> str:
    """The text of ABGRENZUNG.md for the commit: the numbers from git, over the files that are in the copy."""
    stats = file_stats(repo, commit, self_text)
    taken = [f"- `{folder}`: {what}" for folder, what in TAKEN_OVER if any(under(path, folder) for path in stats)]
    return "\n".join([
        "# Abgrenzung: übernommene Basis und Projektarbeit",
        "",
        "Diese Datei trennt die **übernommene Basis (Commit 530f850)** von der **Projektarbeit**. Die Zahlen sind aus git",
        "abgeleitet; im Repository auf GitHub prüft `python3 tools/ffhs_copy.py abgrenzung --check` sie, `--write` schreibt",
        "die Datei neu.",
        "",
        "## Die Grenze",
        "",
        f"- **Übernommene Basis:** der Commit `{BASE_FULL}` vom 3. Juli 2026. Was die Kopie",
        "  daraus enthält, steht unten je Ordner.",
        "- **Projektarbeit:** die Commits im Bereich `530f850..main`, also alles, was danach hinzukam oder geändert wurde.",
        "- Dokumentation und Arbeitsmaterial der Basis sind nicht Teil dieser Kopie.",
        "",
        "## Übernommene Basis",
        "",
        *taken,
        "",
        "Die semantische Suche und der MCP-Server sind übernommene Basis, auch wo spätere Commits in ihren Ordnern",
        "Wartung oder kleine Ergänzungen zeigen.",
        "",
        "## Projektarbeit",
        "",
        PROJECT_WORK,
        "",
        "## Ordner",
        "",
        "Gezählt sind die Dateien dieser Kopie: **neu** (nicht in 530f850), **erweitert** (Dateien kamen hinzu),",
        "**übernommen, angepasst** (nur geändert), **übernommen** (unverändert). Die Zahlen schliessen Vorbereitung und",
        "Wartung ein (Agenten-Einrichtung, CI, Abhängigkeiten); diese Teile zählen nicht als Beitrag. Die Pull Requests und",
        "Nachweise je Schritt stehen in [`docs/agents/cas-ai-engineering.md`](docs/agents/cas-ai-engineering.md).",
        "",
        "Im Ordner auf dem GitLab der Hochschule liegen zusätzlich acht Dateien unter `data/raw/bag/al/`: unveränderte Kopien",
        "von sieben Dokumenten des BAG und `QUELLE.md` mit ihrer Herkunft; sie sind Fremdmaterial und hier nicht gezählt.",
        "",
        *table("Ordner", rows(stats, top_key), total=True),
        "",
        "## Module unter `tools/`, `services/` und `apps/`",
        "",
        *table("Modul", rows(stats, module_key)),
        "",
        "## Nicht in diesem Ordner",
        "",
        f"Das [Repository auf GitHub](https://github.com/{OWNER}/{PROJECT}), dessen Startseite hier [`README.md`](README.md) ist, enthält",
        "auch Dateien, die dieser Ordner nicht enthält. «Ohne Namen» zählt Dateien, deren Namen hier nicht ausgeschrieben sind.",
        "Der Ablauf unter `.github/` läuft nur auf GitHub und ruft einige dieser Dateien auf.",
        "",
        *absent_table(repo, commit),
        "",
        "Kommentare in unverändertem Code der Basis nennen noch einige dieser Dateien. Kein Test, kein Import und kein Befehl,",
        "der in diesem Ordner läuft, liest eine davon.",
        "",
        "## Nachprüfen",
        "",
        "Aus dem Wurzelverzeichnis eines vollständigen Klons des Repositorys auf GitHub, wo das Werkzeug liegt; der zweite",
        "Befehl gibt die geänderten und neuen Dateien und die Zeilen eines Ordners, hier von `services/mcp/`:",
        "",
        "```bash",
        "python3 tools/ffhs_copy.py abgrenzung --check --commit main",
        "git diff --shortstat --no-renames --diff-filter=AM 530f850..main -- services/mcp",
        "```",
        "",
        local_copy_line(repo, commit),
        "",
        "Nachweise und Messprotokolle nennen auch Commits, die `main` nicht enthält: Die meisten Pull Requests kamen als ein einziger Commit auf",
        "`main`. Die einzelnen Commits ihrer Branches liegen beim Pull Request auf GitHub, abrufbar mit `git fetch origin",
        "pull/<Nummer>/head`. Der Ordner auf dem GitLab der Hochschule enthält diesen Verlauf nicht.",
        "",
    ])


def local_copy_line(repo: Path, commit: str) -> str:
    """The line on the id that interim report 1 names, checked against git; refused when it no longer holds."""
    sha = git(repo, "rev-parse", "--verify", "--quiet", f"{LOCAL_COPY_ID}^{{commit}}", check=False).decode().strip()
    if not sha:
        return f"Die in Zwischenbericht 1 als lokale Kopie genannte Kennung `{LOCAL_COPY_ID}` ist kein Commit dieses Repositorys."
    count = git(repo, "rev-list", "--count", f"{BASE}..{sha}", check=False).decode().strip()
    if sha != LOCAL_COPY_FULL or count != "3" or not is_ancestor(repo, sha, commit):
        raise Refused(f"{LOCAL_COPY_ID} is no longer the commit ABGRENZUNG.md describes: rewrite its last line")
    return (
        f"Die in Zwischenbericht 1 als lokale Kopie genannte Kennung `{LOCAL_COPY_ID}` ist der Commit `{sha[:12]}` vom\n"
        "15. Juli 2026 auf `main`, drei Commits nach 530f850: nur Vorbereitung, kein Beitrag. Die Grenze bleibt 530f850."
    )


def write_abgrenzung(repo: Path) -> Path:
    """Writes ABGRENZUNG.md for HEAD plus the file itself; the work tree must be clean otherwise."""
    dirty = [line[3:] for line in git(repo, "status", "--porcelain").decode().splitlines() if line[3:] != ABGRENZUNG]
    if dirty:
        raise Refused(f"commit or remove these changes first: {', '.join(dirty[:5])}")
    head = resolve(repo, "HEAD")
    text = ""
    for _ in range(6):
        nxt = abgrenzung_text(repo, head, self_text=text)
        if nxt == text:
            break
        text = nxt
    else:
        raise Refused("ABGRENZUNG.md does not settle on one text")
    path = repo / ABGRENZUNG
    path.write_text(text, encoding="utf-8")
    return path


# --- command line ---------------------------------------------------------------------------------------------


def refuse_target(repo: Path, out: Path, report: Path) -> None:
    if not out.parent.is_dir():
        raise Refused(f"the parent folder of {out} does not exist")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise Refused(f"{out} exists and is not an empty folder")
    trees = [Path(git(repo, "rev-parse", "--show-toplevel").decode().strip()).resolve()]
    for line in git(repo, "worktree", "list", "--porcelain").decode().splitlines():
        if line.startswith("worktree "):
            trees.append(Path(line[len("worktree "):]).resolve())
    for t in trees:
        for p in (out, report):
            if p == t or t in p.parents or p in t.parents:
                raise Refused(f"{p} is not outside the repository ({t})")
    if out == report or out in report.parents:
        raise Refused("the report must lie outside the copy")


# The report is the work list: who has to act, then the rules in the order they are worked off.
WORK = (
    ("Stop: this must never leave the repository", ("excluded", "originals", "protected", "inventory", "secret-scan", "course-name")),
    ("For the document tickets", ("inherited-docs", "architecture", "file-view", "links", "readme", "container-tools")),
    ("For Erhan to decide", ("candidates",)),
    ("Shortly before the transfer", ("slides", "abgrenzung")),
)
GROUPS = ("pages", "pictures", "other files", *(f"{o}: {k}" for o in ORIGINS for k in ("document", "code or configuration", "picture")))


def render(findings: list[Finding], notes: Notes, head: list[str]) -> str:
    out = list(head)
    found = sorted(set(findings))
    for who, rules in WORK:
        if any(f.rule in rules for f in found):
            out += ["", f"== {who}"]
        for rule in rules:
            items = [f for f in found if f.rule == rule]
            if items:
                out += ["", f"{rule}: {len(items)}"]
            for group in ("", *GROUPS):
                members = [f for f in items if f.group == group]
                if members and group:
                    out.append(f"  {group}: {len(members)} in {len({f.path for f in members})} files")
                out += [f"  {f}" for f in members]
    for heading, lines in notes.items():
        out += ["", f"-- no finding, for information: {heading}: {len(lines)}"] + [f"  {line}" for line in lines]
    out += ["", f"{len(found)} finding(s): the folder is refused" if found else "no finding: the folder may be transferred"]
    return "\n".join(out) + "\n"


def program_versions(programs: Programs) -> str:
    def version(exe: str | None, *args: str) -> str:
        if not exe:
            return "missing"
        proc = subprocess.run([exe, *args], capture_output=True, text=True, check=False)
        return ((proc.stdout or proc.stderr).strip().splitlines() or ["?"])[0]

    return (f"gitleaks {version(programs.gitleaks, 'version')}; {version(programs.tesseract, '--version')}; "
            f"{version(programs.rsvg, '--version')}; {version(programs.pdftotext, '-v')}")


def header(mode: str, commit: str, folder: Path, programs: Programs, excluded: dict[str, int] | None) -> list[str]:
    head = [
        f"ffhs_copy {mode}, {datetime.datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"commit {commit} (base {BASE}), folder {folder}",
        f"programs: {program_versions(programs)}",
    ]
    if excluded is not None:
        head += [f"excluded: {prefix} ({n} files): {EXCLUDE[prefix]}" for prefix, n in excluded.items()]
    return head


def build(args: argparse.Namespace, programs: Programs) -> int:
    repo = Path(args.repo).resolve()
    commit = commit_after_base(repo, args.commit)
    out = Path(args.out).expanduser().resolve()
    report = Path(args.report).expanduser().resolve() if args.report else out.with_name(out.name + ".findings.txt")
    refuse_target(repo, out, report)
    source = Path(args.originals).expanduser().resolve() if args.originals else repo
    staging = Path(tempfile.mkdtemp(prefix=f".{out.name}.staging-", dir=out.parent))
    try:
        findings, excluded = export(repo, commit, staging)
        findings += take_originals(repo, commit, source, staging)
        os.chmod(staging, 0o755)
        more, notes = run_rules(Copy.load(staging, repo, commit), programs, args.allow_missing_slides)
        findings += [f for f in more if f.rule != "originals" or f.path not in {g.path for g in findings if g.rule == "originals"}]
        text = render(findings, notes, header("build", commit, out, programs, excluded))
        report.write_text(text, encoding="utf-8")
        sys.stdout.write(text + f"report: {report}\n")
        if findings:
            if args.keep_rejected:
                rejected = out.with_name(out.name + ".rejected")
                if rejected.exists():
                    raise Refused(f"{rejected} exists")
                staging.rename(rejected)
                print(f"rejected folder kept at {rejected}; never transfer it")
            else:
                shutil.rmtree(staging)
            return 1
        if out.exists():
            out.rmdir()
        staging.rename(out)
        return 0
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def check(args: argparse.Namespace, programs: Programs) -> int:
    repo = Path(args.repo).resolve()
    commit = commit_after_base(repo, args.commit)
    folder = Path(args.dir).expanduser().resolve()
    if not folder.is_dir():
        raise Refused(f"{folder} is not a folder")
    report = Path(args.report).expanduser().resolve() if args.report else folder.with_name(folder.name + ".findings.txt")
    if folder == report or folder in report.parents:
        raise Refused("the report must lie outside the copy")
    findings, notes = run_rules(Copy.load(folder, repo, commit), programs, args.allow_missing_slides)
    text = render(findings, notes, header("check", commit, folder, programs, None))
    report.write_text(text, encoding="utf-8")
    sys.stdout.write(text + f"report: {report}\n")
    return 1 if findings else 0


def abgrenzung(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    if args.write:
        print(f"written: {write_abgrenzung(repo)}")
        return 0
    commit = resolve(repo, args.commit)
    expected = abgrenzung_text(repo, commit)
    if not args.check:
        sys.stdout.write(expected)
        return 0
    stored = git(repo, "cat-file", "-p", f"{commit}:{ABGRENZUNG}", check=False).decode("utf-8", "replace")
    if stored == expected:
        print(f"{ABGRENZUNG} agrees with git for {commit}")
        return 0
    print(f"{ABGRENZUNG} does not agree with git for {commit}: run `python3 tools/ffhs_copy.py abgrenzung --write`")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ffhs_copy", description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", default=str(REPO), help="the repository (default: the one holding this tool)")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="export the commit into a new folder and check it")
    b.add_argument("--commit", required=True)
    b.add_argument("--out", required=True, help="the folder to create, outside the repository")
    b.add_argument("--originals", help="the folder that holds the BAG's originals at the manifest's paths (default: the repository)")
    b.add_argument("--keep-rejected", action="store_true", help="keep a refused folder as <out>.rejected")
    c = sub.add_parser("check", help="check a folder that already exists")
    c.add_argument("--dir", required=True)
    c.add_argument("--commit", required=True, help="the commit the folder was built from")
    for p in (b, c):
        p.add_argument("--report", help="the findings report (default: beside the folder)")
        p.add_argument("--allow-missing-slides", action="store_true")
        p.add_argument("--gitleaks", help="the gitleaks program (default: from PATH)")
    a = sub.add_parser("abgrenzung", help="print, check or write ABGRENZUNG.md")
    a.add_argument("--commit", default="HEAD")
    mode = a.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="compare the file in the commit with git")
    mode.add_argument("--write", action="store_true", help="write the file for HEAD into the work tree")
    args = parser.parse_args(argv)
    try:
        if args.command == "abgrenzung":
            return abgrenzung(args)
        programs = Programs.find(args.gitleaks)
        return build(args, programs) if args.command == "build" else check(args, programs)
    except Refused as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
