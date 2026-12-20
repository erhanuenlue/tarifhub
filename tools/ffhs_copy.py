#!/usr/bin/env python3
"""ffhs_copy: build the folder for the FFHS submission from one commit, and refuse it while a finding stands.

Standard library only. External programs run where a file format needs one (git, gitleaks, tesseract,
rsvg-convert, pdftotext, pdftoppm); a missing program is a finding, never a silent skip.

    python3 tools/ffhs_copy.py build --commit origin/main --out ~/ffhs-abgabe/projektarbeit
    python3 tools/ffhs_copy.py check --dir ~/ffhs-abgabe/projektarbeit --commit origin/main
    python3 tools/ffhs_copy.py abgrenzung --check
    python3 tools/ffhs_copy.py abgrenzung --write

`build` writes the tracked tree of the commit (git ls-tree and git cat-file: no export attribute and no
ignored local file can change it) into a staging folder beside --out, runs every rule on it and renames
it to --out only when no rule finds anything. `check` runs the same rules on a folder that already
exists. The report goes beside the folder, never into it, and names file, line and rule, never the text
around a finding. Exit 0: no finding; 1: findings (build delivers nothing); 2: refused.

Rules, by the id the report prints:
  excluded      the confirmed exclusions (EXCLUDE) are not in the copy
  protected     no environment file, local evaluation material, ignored file, link or submodule
  course-name   the earlier course's name, in any spelling, in no path, text, PDF, archive or image
  links         every link to this project on GitHub has a counterpart in the copy that a relative
                link of the same file reaches; every relative link resolves inside the copy
  architecture  the architecture documentation (docs/arc42/ and the pages of docs/mkdocs.yml) is there
  docker        no Docker or Compose instruction outside a dated note about its removal
  candidates    material folders, old versions and unused copies, unless confirmed (EXCLUDE, KEEP)
  readme        README.md at the top; its first heading the declaration, its second the folder structure
  slides        a subfolder holds the slides PDF (--allow-missing-slides until they exist)
  secret-scan   the repository's own gitleaks scan (.gitleaks.toml, .gitleaksignore) over the folder
  abgrenzung    ABGRENZUNG.md agrees with git for the exported commit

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
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import urllib.parse
import zipfile
import zlib
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parents[1]
BASE = "530f850"
BASE_FULL = "530f8501a288f8e99cb7480ace326d42bef9a9c8"
SLIDES = "4_Uenlue_Erhan_Praesentation.pdf"
ABGRENZUNG = "ABGRENZUNG.md"
OWNER, PROJECT = "erhanuenlue", "tarifhub"
# Interim report 1 names a local copy by this id; it is a commit on main three commits after the base.
# Joined from parts so that only ABGRENZUNG.md spells it.
LOCAL_COPY_ID = "312e" "0ef8"
LOCAL_COPY_FULL = LOCAL_COPY_ID + "a05bebb3b8f5343406c02a91067350f6"

# Confirmed decisions, keyed by a path prefix compared by segment. Only Erhan or an issue he decided
# adds an entry; the reason names the decision.
EXCLUDE = {
    ".claude/skills": "agent skills of the inherited base, copied from a third party (Erhan, 12 Dec 2026)",
    "docs/diagrams/change-analyst-request-path.html": "viewer page with embedded third-party code (issue #140, item 1)",
}
KEEP = {
    "tools/ffhs_copy.py": "the copy tool, named in Erhan's brief of 20 Dec 2026",
    "tools/test_ffhs_copy.py": "the tests of the copy tool, same brief",
}

# --- the earlier course's name ---------------------------------------------------------------------
# The name is never written out in this file: every pattern is joined from parts, so that no file of the
# repository holds the name and this file passes its own rule.
_SEP = "[\\s\\-\u2010\u2011\u2012\u2013\u2014_]"
_AI = "(?:" + "a" + "i" + "|" + "k" + "i" + ")"
_ASSISTED = "as" + "sis" + "ted"
_HELPED = f"(?:{_ASSISTED}|gest(?:\u00fc|ue)tzte?[mnrs]?|unterst(?:\u00fc|ue)tzte?[mnrs]?)"
_SOFTWARE = "soft" + "ware"
COURSE = [
    re.compile(rf"(?<![a-z0-9]){_AI}{_SEP}*{_HELPED}{_SEP}+(?:{_SOFTWARE}|se(?![a-z0-9]))", re.IGNORECASE),
    re.compile("(?<![a-z0-9])" + "[-_. ]?".join("a" "i" "s" "e") + "(?![a-z0-9])", re.IGNORECASE),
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


def names_course(text: str) -> bool:
    return any(p.search(text) for p in COURSE)


def course_lines(text: str) -> list[int]:
    """Line of every match in the text, base64 runs blanked first (lines keep their numbers)."""
    clean = B64_RUN.sub("", text)
    return sorted({clean.count("\n", 0, m.start()) + 1 for p in COURSE for m in p.finditer(clean)})


# --- findings and the folder ------------------------------------------------------------------------


class Refused(Exception):
    """Bad input or an unsafe target: nothing is built (exit 2)."""


@dataclasses.dataclass(frozen=True, order=True)
class Finding:
    rule: str
    path: str
    line: int  # 0: no line
    message: str

    def __str__(self) -> str:
        where = (self.path or "(copy)") + (f":{self.line}" if self.line else "")
        return f"{where}: [{self.rule}] {self.message}"


def under(path: str, prefix: str) -> bool:
    prefix = prefix.rstrip("/")
    return path == prefix or path.startswith(prefix + "/")


def suffix(rel: str) -> str:
    return PurePosixPath(rel).suffix.lower()


def protected_reason(rel: str) -> str:
    """Why a path must never reach the copy, or ''. Such a file is never opened."""
    name = rel.rsplit("/", 1)[-1]
    if name.startswith(".env") and name != ".env.example":
        return "environment file"
    if under(rel, "tools/commentary_rag/local"):
        return "local material of the commentary tool"
    if ".local." in name:
        return "local file"
    return ""


@dataclasses.dataclass
class Copy:
    root: Path
    files: list[str]
    dirs: set[str]
    links: list[str]
    git_dirs: list[str]
    repo: Path
    commit: str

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
        return (self.root / rel).read_bytes()

    def text(self, rel: str) -> str | None:
        return decode(self.read(rel))


def decode(data: bytes) -> str | None:
    """UTF-8 text, or None for a binary file."""
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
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

READ_ONLY_GIT = {"cat-file", "diff", "ls-tree", "rev-list", "rev-parse", "status", "worktree"}


def git(repo: Path, *args: str, check: bool = True) -> bytes:
    if args[0] not in READ_ONLY_GIT:
        raise ValueError(f"git {args[0]} is not a read-only command of this tool")
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=False)
    if check and proc.returncode:
        raise Refused(f"git {' '.join(args)}: {proc.stderr.decode(errors='replace').strip()}")
    return proc.stdout


def is_ancestor(repo: Path, older: str, newer: str) -> bool:
    return subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", older, newer], capture_output=True, check=False).returncode == 0


def resolve(repo: Path, ref: str) -> str:
    sha = git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False).decode().strip()
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise Refused(f"{ref} is not a commit of {repo}")
    return sha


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
    proc = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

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


# --- rules ------------------------------------------------------------------------------------------


def rule_excluded(copy: Copy) -> list[Finding]:
    return [
        Finding("excluded", rel, 0, f"excluded path is in the copy: {why}")
        for rel in copy.files
        for prefix, why in EXCLUDE.items()
        if under(rel, prefix)
    ]


def rule_protected(copy: Copy) -> list[Finding]:
    found = [Finding("protected", rel, 0, f"{protected_reason(rel)} in the copy (not read)") for rel in copy.files if protected_reason(rel)]
    found += [Finding("protected", rel, 0, "git folder in the copy") for rel in copy.git_dirs]
    found += [Finding("protected", rel, 0, "symbolic link in the copy") for rel in copy.links]
    found += [Finding("protected", rel, 0, "the copy's own .gitignore ignores this file (a local file?)") for rel in ignored(copy)]
    return found


def ignored(copy: Copy) -> list[str]:
    """Files of the copy that its .gitignore files ignore, read by git in a scratch repository."""
    if not copy.files:
        return []
    with tempfile.TemporaryDirectory() as scratch:
        subprocess.run(["git", "init", "-q", scratch], check=True, capture_output=True)
        proc = subprocess.run(
            ["git", f"--git-dir={scratch}/.git", f"--work-tree={copy.root}", "-c", "core.excludesFile=/dev/null",
             "check-ignore", "--no-index", "-z", "--stdin"],
            input="\0".join(copy.files).encode() + b"\0", capture_output=True, check=False,
        )
    if proc.returncode not in (0, 1):
        raise Refused(f"git check-ignore: {proc.stderr.decode(errors='replace').strip()}")
    return sorted(p for p in proc.stdout.decode().split("\0") if p)


RASTER = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
ZIPPED = {".xlsx", ".docx", ".pptx", ".odt", ".ods", ".odp"}
DATA_URI = re.compile(r"data:image/(?:png|jpe?g|gif|webp)[^;,\"')\s]*;base64,([A-Za-z0-9+/=%\s]+)", re.IGNORECASE)


@dataclasses.dataclass
class Picture:
    path: str
    line: int
    label: str
    data: bytes
    kind: str  # suffix of the data: .png, .svg, .pdf-page ...


def rule_course_name(copy: Copy, programs: Programs) -> list[Finding]:
    found: list[Finding] = []
    pictures: list[Picture] = []
    for rel in copy.files:
        if names_course(rel):
            found.append(Finding("course-name", rel, 0, "the path names the earlier course"))
        if protected_reason(rel):
            continue
        data, ext = copy.read(rel), suffix(rel)
        text = decode(data)
        if ext in RASTER:
            if ext == ".png" and names_course(png_text(data)):
                found.append(Finding("course-name", rel, 0, "the image's text chunks name the earlier course"))
            pictures.append(Picture(rel, 0, "image", data, ext))
        elif ext == ".pdf":
            found += pdf_text(rel, data, programs, pictures)
        elif ext in ZIPPED:
            found += zipped(rel, data, pictures)
        elif text is not None:
            found += [Finding("course-name", rel, n, "the text names the earlier course") for n in course_lines(text)]
            if ext == ".svg":
                pictures.append(Picture(rel, 0, "drawing", data, ".svg"))
            elif ext == ".ipynb":
                found += notebook_cells(rel, text, pictures)
            else:
                for m in DATA_URI.finditer(text):
                    pictures.append(Picture(rel, text.count("\n", 0, m.start()) + 1, "embedded image", b64(m.group(1)), ".img"))
        elif COURSE[0].search(data.decode("latin-1")):
            found.append(Finding("course-name", rel, 0, "the binary file holds the earlier course's name"))
    return found + read_pictures(pictures, programs)


def b64(payload: str) -> bytes:
    """Base64 as it is embedded: whitespace, percent-encoding and missing padding allowed."""
    raw = re.sub(r"\s", "", urllib.parse.unquote(payload))
    try:
        return base64.b64decode(raw + "=" * (-len(raw) % 4))
    except (binascii.Error, ValueError):
        return b""


def notebook_cells(rel: str, text: str, pictures: list[Picture]) -> list[Finding]:
    """Cells joined (a name broken across source lines), and the images of their outputs."""
    try:
        cells = json.loads(text).get("cells", [])
    except (json.JSONDecodeError, AttributeError):
        return [Finding("course-name", rel, 0, "notebook is not valid JSON; cells not searched")]
    found = []
    for i, cell in enumerate(cells, 1):
        parts = [cell.get("source", "")] + [o.get("text", "") for o in cell.get("outputs", [])] + [
            v for o in cell.get("outputs", []) for k, v in (o.get("data") or {}).items() if k.startswith("text/")
        ]
        joined = " ".join("".join(p) if isinstance(p, list) else str(p) for p in parts)
        if names_course(B64_RUN.sub("", joined)):
            found.append(Finding("course-name", rel, 0, f"cell {i} names the earlier course"))
        for o in cell.get("outputs", []):
            for mime, payload in (o.get("data") or {}).items():
                if mime in ("image/png", "image/jpeg", "image/gif", "image/webp"):
                    raw = "".join(payload) if isinstance(payload, list) else payload
                    pictures.append(Picture(rel, 0, f"output image of cell {i}", b64(raw), ".img"))
    return found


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


def pdf_text(rel: str, data: bytes, programs: Programs, pictures: list[Picture]) -> list[Finding]:
    found = []
    if COURSE[0].search(data.decode("latin-1")):
        found.append(Finding("course-name", rel, 0, "the PDF's raw bytes hold the earlier course's name"))
    if not programs.pdftotext:
        return found + [Finding("course-name", rel, 0, "PDF not searched: pdftotext is missing")]
    with tempfile.TemporaryDirectory() as scratch:
        pdf = Path(scratch) / "in.pdf"
        pdf.write_bytes(data)
        proc = subprocess.run([programs.pdftotext, "-layout", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, timeout=300, check=False)
        if proc.returncode:
            return found + [Finding("course-name", rel, 0, f"PDF could not be read (pdftotext exit {proc.returncode})")]
        pages = proc.stdout.decode("utf-8", "replace").split("\f")
        for n, page in enumerate(pages, 1):
            found += [Finding("course-name", rel, 0, f"page {n}, line {m} names the earlier course") for m in course_lines(page)]
        found += pdf_pages(rel, pdf, programs, pictures)
    return found


def pdf_pages(rel: str, pdf: Path, programs: Programs, pictures: list[Picture]) -> list[Finding]:
    """Every page also as an image: a slide may show text that the text layer lacks."""
    if not programs.pdftoppm:
        return [Finding("course-name", rel, 0, "PDF pages not searched as images: pdftoppm is missing")]
    prefix = pdf.parent / "page"
    proc = subprocess.run([programs.pdftoppm, "-r", "150", "-png", str(pdf), str(prefix)], capture_output=True, timeout=600, check=False)
    if proc.returncode:
        return [Finding("course-name", rel, 0, f"PDF pages could not be rendered (pdftoppm exit {proc.returncode})")]
    for n, page in enumerate(sorted(pdf.parent.glob("page*.png")), 1):
        pictures.append(Picture(rel, 0, f"page {n}", page.read_bytes(), ".png"))
    return []


def zipped(rel: str, data: bytes, pictures: list[Picture]) -> list[Finding]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return [Finding("course-name", rel, 0, "archive could not be opened; not searched")]
    found = []
    with archive:
        for info in archive.infolist():
            if info.file_size > 200_000_000:
                found.append(Finding("course-name", rel, 0, f"member {info.filename} too large; not searched"))
            elif info.filename.endswith((".xml", ".rels")):
                text = re.sub(r"<[^>]+>", " ", archive.read(info).decode("utf-8", "replace"))
                if names_course(text):
                    found.append(Finding("course-name", rel, 0, f"member {info.filename} names the earlier course"))
            elif suffix(info.filename) in RASTER:
                pictures.append(Picture(rel, 0, f"image {info.filename}", archive.read(info), suffix(info.filename)))
    return found


def ocr_control_name() -> str:
    return " ".join(["A" + "I-" + _ASSISTED.capitalize(), _SOFTWARE.capitalize(), "Engi" + "neering"])


def read_pictures(pictures: list[Picture], programs: Programs) -> list[Finding]:
    """OCR of every picture, after a positive control that must find the name in a rendered drawing."""
    if not pictures:
        return []
    missing = [n for n, p in (("tesseract", programs.tesseract), ("rsvg-convert", programs.rsvg)) if not p]
    if missing:
        return [Finding("course-name", "", 0, f"{len(pictures)} images not searched: {', '.join(missing)} missing")]
    control = Picture("(control)", 0, "control", (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="140"><rect width="100%" height="100%" fill="white"/>'
        f'<text x="30" y="90" font-family="Helvetica, Arial, sans-serif" font-size="56">{ocr_control_name()}</text></svg>'
    ).encode(), ".svg")
    text, error = ocr(control, programs)
    if error or not any(p.search(text) for p in COURSE_OCR):
        return [Finding("course-name", "", 0, f"OCR control failed ({error or 'name not read'}): {len(pictures)} images not searched")]
    found = []
    with concurrent.futures.ThreadPoolExecutor(max(1, (os.cpu_count() or 2))) as pool:
        for pic, (text, error) in zip(pictures, pool.map(lambda p: ocr(p, programs), pictures), strict=True):
            if error:
                found.append(Finding("course-name", pic.path, pic.line, f"{pic.label} could not be read ({error})"))
            elif any(p.search(text) for p in COURSE_OCR) or names_course(text):
                found.append(Finding("course-name", pic.path, pic.line, f"the {pic.label} shows the earlier course's name (OCR)"))
    return found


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
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
URL = re.compile(r"https?://[^\s<>\"'`)\]\\]+", re.IGNORECASE)
MD_LINK = re.compile(r"!?\[(?:[^\[\]]|\[[^\]]*\])*\]\(\s*(<[^>]*>|[^)\s]+)")
MD_DEF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*(<[^>]*>|\S+)")
HTML_LINK = re.compile(r"\b(?:href|src)\s*=\s*\\?[\"']([^\"'\\]+)\\?[\"']", re.IGNORECASE)
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)


def code_free_lines(text: str, markdown: bool) -> list[str]:
    """The lines with fenced blocks and inline code blanked (markdown only), so that numbers stay."""
    lines, out, fence = text.split("\n"), [], ""
    for line in lines:
        m = FENCE.match(line) if markdown else None
        if fence:
            out.append("")
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = ""
        elif m:
            fence = m.group(1)
            out.append("")
        else:
            out.append(re.sub(r"`+[^`]*`+", lambda c: " " * len(c.group(0)), line) if markdown else line)
    return out


def relative_targets(rel: str, text: str) -> list[tuple[int, str, str]]:
    """(line, written target, resolved path) of every link to a path; the path is '' when the link leaves the
    copy and '/' when it is absolute (it points at the root of the reader's file system, not into the copy)."""
    markdown = suffix(rel) in (".md", ".markdown", ".ipynb")
    found = []
    for n, line in enumerate(code_free_lines(text, markdown), 1):
        targets = [m.group(1) for m in HTML_LINK.finditer(line)]
        if markdown:
            targets += [m.group(1) for m in MD_LINK.finditer(line)] + [m.group(1) for m in MD_DEF.finditer(line)]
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


def rule_links(copy: Copy) -> list[Finding]:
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
        for n, written, path in targets:
            if not path:
                found.append(Finding("links", rel, n, f"relative link {written} leaves the copy"))
            elif path == "/":
                found.append(Finding("links", rel, n, f"absolute link {written}: only a relative link reaches the copy"))
            elif path not in files and path not in dirs:
                found.append(Finding("links", rel, n, f"relative link {written} does not resolve in the copy"))
        lines = code_free_lines(text, markdown=ext in (".md", ".markdown", ".ipynb"))
        for n, line in enumerate(lines, 1):
            for m in URL.finditer(line):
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


def rule_architecture(copy: Copy) -> list[Finding]:
    found = []
    if not any(under(f, "docs/arc42") and f.endswith(".md") for f in copy.files):
        found.append(Finding("architecture", "docs/arc42", 0, "the architecture documentation is not in the copy"))
    if "docs/mkdocs.yml" not in copy.files:
        return found + [Finding("architecture", "docs/mkdocs.yml", 0, "the documentation site's page list is not in the copy")]
    in_nav = False
    for n, line in enumerate((copy.text("docs/mkdocs.yml") or "").split("\n"), 1):
        if re.match(r"^\S", line):
            in_nav = line.startswith("nav:")
            continue
        if in_nav:
            for page in re.findall(r"([\w./-]+\.md)\b", line):
                if f"docs/{page}" not in copy.files:
                    found.append(Finding("architecture", "docs/mkdocs.yml", n, f"the page {page} of the documentation is not in the copy"))
    return found


# docker ------------------------------------------------------------------------------------------------

_DOCKER_VERBS = ("compose|run|build|buildx|up|down|pull|push|exec|ps|logs|start|stop|restart|rm|rmi|image|images|"
                 "volume|network|login|logout|tag|inspect|cp|system|version|info|context|container|save|load|kill")
DOCKER = re.compile(
    rf"\b(?:docker|podman)\s+(?:{_DOCKER_VERBS})\b|\b(?:docker|podman)\s+--?[a-z]"  # a command, typed in lower case
    r"|\bdocker-compose\b"  # the old command or a Compose file
    r"|(?i:\b(?:docker-)?compose(?:[.-][\w-]+)*\.ya?ml\b|\bdockerfiles?\b|\.dockerignore\b)"
    r"|(?i:\b(?:install|start|run|use|launch|open)\w*\s+(?:the\s+)?(?:docker|podman)\b)"
    r"|(?i:\b(?:docker|podman)(?:\s+compose|\s+desktop)?\s+(?:installieren|starten|ausf\u00fchren|verwenden|nutzen|einrichten)\b)"
    r"|(?i:\bmit\s+(?:docker|podman)\b)"
)
DOCKER_FILE = re.compile(r"(?i)^(?:dockerfile(?:\..*)?|.*\.dockerfile|\.dockerignore|(?:docker-)?compose(?:[.-].*)?\.ya?ml)$")
SHELL = {".sh", ".bash", ".zsh"}
_MONTHS = "jan|feb|m(?:a|\u00e4)r|apr|ma[iy]|jun|jul|aug|sep|o[ck]t|nov|de[cz]"
DATE = re.compile(rf"(?i)\b(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}\.\s?\d{{1,2}}\.\s?\d{{4}}|\d{{1,2}}\.?\s+(?:{_MONTHS})[a-z\u00e4]*\.?\s+\d{{4}}|(?:{_MONTHS})[a-z]*\.?\s+\d{{1,2}},?\s+\d{{4}})\b")
REMOVAL = re.compile(r"(?i)\b(?:remov(?:ed|al|es)|delet(?:ed|ion)|dropped|retired|no longer|superseded|replaced|entfernt|gel(?:\u00f6|oe)scht|gestrichen|abgel(?:\u00f6|oe)st|ersetzt|nicht mehr)\b")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")


def markdown_units(lines: list[str]) -> list[tuple[int, int, bool]]:
    """(first, end, in code) units: each fenced line, a table row, a heading, a list item with its
    indented continuation, or a paragraph."""
    units, i, fence = [], 0, ""
    while i < len(lines):
        line, m = lines[i], FENCE.match(lines[i])
        if fence or m:
            units.append((i, i + 1, True))
            if fence and m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = ""
            elif not fence:
                fence = m.group(1)
            i += 1
            continue
        if not line.strip():
            i += 1
            continue
        j = i + 1
        if line.lstrip().startswith("|") or HEADING.match(line):
            pass
        elif LIST_ITEM.match(line):
            while j < len(lines) and lines[j].strip() and lines[j][:1] in (" ", "\t") and not LIST_ITEM.match(lines[j]) and not FENCE.match(lines[j]):
                j += 1
        else:
            while j < len(lines) and lines[j].strip() and not (FENCE.match(lines[j]) or LIST_ITEM.match(lines[j]) or HEADING.match(lines[j]) or lines[j].lstrip().startswith("|")):
                j += 1
        units.append((i, j, False))
        i = j
    return units


def rule_docker(copy: Copy) -> list[Finding]:
    found = []
    for rel in copy.files:
        name, ext = rel.rsplit("/", 1)[-1], suffix(rel)
        if DOCKER_FILE.match(name):
            found.append(Finding("docker", rel, 0, "Docker or Compose file"))
        if (ext not in PROSE and ext not in SHELL and name not in ("Makefile", "package.json")) or protected_reason(rel):
            continue
        text = copy.text(rel)
        if text is None:
            continue
        lines = text.split("\n")
        units = markdown_units(lines) if ext in (".md", ".markdown") else [(i, i + 1, False) for i in range(len(lines))]
        for first, end, code in units:
            unit = "\n".join(lines[first:end])
            if not DOCKER.search(unit):
                continue
            if not code and DATE.search(unit) and REMOVAL.search(unit):
                continue
            what = "in a code block" if code else "outside a dated note about its removal"
            hit_lines = sorted({first + 1 + unit.count("\n", 0, m.start()) for m in DOCKER.finditer(unit)})
            found += [Finding("docker", rel, n, f"Docker or Compose {what}") for n in hit_lines]
    return found


# candidates --------------------------------------------------------------------------------------------

OLD_WORDS = {"copy", "kopie", "old", "alt", "backup", "bak", "orig", "legacy", "archive", "archiv", "deprecated", "obsolete", "unused"}
MATERIAL_WORDS = {"material", "materials", "materialien", "unterlagen", "kursunterlagen", "moodle"}
VERSION = re.compile(r"[-_]v\d+(?![a-z])", re.IGNORECASE)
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
        return "an old version (version mark in the name)"
    return ""


def rule_candidates(copy: Copy) -> list[Finding]:
    groups: dict[str, list] = {}
    for rel in copy.files:
        if any(under(rel, k) for k in KEEP):
            continue
        parts = rel.split("/")
        for i, segment in enumerate(parts):
            why = candidate_reason(segment)
            if why:
                prefix = "/".join(parts[: i + 1]) + ("/" if i < len(parts) - 1 else "")
                groups.setdefault(prefix, [why, 0])[1] += 1
                break
    found = [
        Finding("candidates", prefix, 0, f"{why}{f' ({n} files)' if prefix.endswith('/') else ''}; exclude or keep only on Erhan's word")
        for prefix, (why, n) in sorted(groups.items())
    ]
    by_content: dict[str, list[str]] = {}
    for rel in copy.files:
        if protected_reason(rel) or any(under(rel, k) for k in KEEP):
            continue
        data = copy.read(rel)
        if len(data) >= DUPLICATE_MIN:
            by_content.setdefault(hashlib.sha256(data).hexdigest(), []).append(rel)
    for paths in sorted(p for p in by_content.values() if len(p) > 1):
        others = ", ".join(paths[1:6]) + (f" and {len(paths) - 6} more" if len(paths) > 6 else "")
        found.append(Finding("candidates", paths[0], 0, f"unused copy? identical content in {len(paths)} files: also {others}"))
    return found


# readme and slides ---------------------------------------------------------------------------------------

AI_WORD = re.compile(r"(?i)\b(?:ai|ki)\b|k\u00fcnstliche intelligenz|artificial intelligence")
THIRD_PARTY = re.compile(r"(?i)third[- ]party|dritt|fremd")
STRUCTURE = re.compile(r"(?i)ordner|verzeichnis|folder|director(?:y|ies)|dateistruktur|projektstruktur|repository[- ]?(?:struktur|structure|layout)|project (?:structure|layout)")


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


def rule_slides(copy: Copy, allow_missing: bool) -> list[Finding]:
    placed = [f for f in copy.files if f.rsplit("/", 1)[-1] == SLIDES]
    in_folder = [f for f in placed if "/" in f]
    found = [Finding("slides", f, 0, "the slides lie at the top, not in a subfolder") for f in placed if "/" not in f]
    found += [Finding("slides", f, 0, "the slides file is not a PDF") for f in in_folder if not copy.read(f).startswith(b"%PDF-")]
    if not in_folder and not allow_missing:
        found.append(Finding("slides", "", 0, f"no subfolder holds {SLIDES} (use --allow-missing-slides before the slides exist)"))
    return found


# secret scan -------------------------------------------------------------------------------------------------


def rule_secret_scan(copy: Copy, programs: Programs) -> list[Finding]:
    """gitleaks with the configuration the copy carries from the repository. It reads every file, so it does
    not run while a protected file (never to be read) is in the folder."""
    if not programs.gitleaks:
        return [Finding("secret-scan", "", 0, "gitleaks not found: the repository's secret scan did not run")]
    if any(protected_reason(f) for f in copy.files) or copy.git_dirs or copy.links:
        return [Finding("secret-scan", "", 0, "not run: the folder holds protected files (see protected), which no program may read")]
    if not (copy.root / ".gitleaks.toml").is_file():
        return [Finding("secret-scan", ".gitleaks.toml", 0, "the repository's gitleaks configuration is not in the copy; the scan did not run")]
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "gitleaks.json"
        cmd = [programs.gitleaks, "dir", ".", "--redact", "--no-banner", "--exit-code", "3", "--config",
               str(copy.root / ".gitleaks.toml"), "--report-format", "json", "--report-path", str(report)]
        if (copy.root / ".gitleaksignore").is_file():
            cmd += ["--gitleaks-ignore-path", str(copy.root / ".gitleaksignore")]
        proc = subprocess.run(cmd, cwd=copy.root, capture_output=True, timeout=1800, check=False)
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


def run_rules(copy: Copy, programs: Programs, allow_missing_slides: bool) -> list[Finding]:
    return (
        rule_excluded(copy) + rule_protected(copy) + rule_course_name(copy, programs) + rule_links(copy)
        + rule_architecture(copy) + rule_docker(copy) + rule_candidates(copy) + rule_readme(copy)
        + rule_slides(copy, allow_missing_slides) + rule_secret_scan(copy, programs) + rule_abgrenzung(copy)
    )


# --- ABGRENZUNG.md ------------------------------------------------------------------------------------------

DESCRIPTIONS = {
    ".claude/": "Agenten-Einrichtung der Entwicklungssitzungen (Vorbereitung und Wartung)",
    ".github/": "CI",
    "apps/": "Konsole TarifGuard und zwei Platzhalter",
    "data/": "datierte Manifeste der BAG-Dokumente mit SHA-256",
    "db/": "Datenbankschema",
    "docs/": "Architekturdokumentation (arc42), ADR, Nachweise, Bilder",
    "notebooks/": "ausgeführtes Notebook Z6 mit seinen Eingaben",
    "services/": "Dienste der Plattform",
    "tools/": "Werkzeuge; darin der Change Analyst",
    "apps/tarifguard/": "Konsole; im Projekt die Seite `/change-analyst`",
    "services/ingestion/": "Import und Einfrieren; im Projekt datierter Import mehrerer Ausgaben und Ausgabenvergleich",
    "services/serving/": "Lese-API (REST, FHIR R4) mit der semantischen Suche",
    "services/mcp/": "MCP-Server mit lesenden Werkzeugen",
    "services/intelligence/": "TarifIQ, Regelprüfungen ohne Sprachmodell",
    "tools/commentary_rag/": "Change Analyst: Änderungsbericht, Suche in den BAG-Kommentaren, Belegagent, API, Auswertung",
    "tools/search_eval/": "Auswertung der semantischen Suche",
    "tools/ffhs_copy.py": "baut und prüft die Kopie für FFHS-GitLab",
    "tools/test_ffhs_copy.py": "Tests dazu",
    "tools/submission_check.py": "prüft das Repository auf veraltete Aussagen",
}


@dataclasses.dataclass
class Row:
    key: str
    base: int = 0
    now: int = 0
    added: int = 0
    modified: int = 0
    deleted: int = 0
    plus: int = 0
    minus: int = 0

    def kind(self) -> str:
        if not self.base:
            return "neu"
        if not self.now:
            return "entfernt"
        if self.added:
            return "erweitert"
        if self.modified or self.deleted:
            return "übernommen, angepasst"
        return "übernommen"

    def add(self, other: Row) -> None:
        for f in ("base", "now", "added", "modified", "deleted", "plus", "minus"):
            setattr(self, f, getattr(self, f) + getattr(other, f))


def file_stats(repo: Path, base: str, commit: str, self_text: str | None) -> tuple[set[str], set[str], dict[str, tuple[str, int, int]]]:
    """Files at the base, files now, and (status, lines added, lines removed) per changed file."""
    base_files = {p.decode() for p in git(repo, "ls-tree", "-r", "-z", "--name-only", base).split(b"\0") if p}
    now_files = {p.decode() for p in git(repo, "ls-tree", "-r", "-z", "--name-only", commit).split(b"\0") if p}
    names = [x.decode() for x in git(repo, "diff", "--no-renames", "--name-status", "-z", base, commit).split(b"\0") if x]
    status = dict(zip(names[1::2], (s[0] for s in names[0::2]), strict=True))
    changes = {}
    for rec in git(repo, "diff", "--no-renames", "--numstat", "-z", base, commit).split(b"\0"):
        if rec:
            plus, minus, path = rec.decode().split("\t", 2)
            changes[path] = (status[path], int(plus) if plus != "-" else 0, int(minus) if minus != "-" else 0)
    if self_text is not None and ABGRENZUNG not in base_files:
        now_files.add(ABGRENZUNG)
        changes[ABGRENZUNG] = ("A", self_text.count("\n"), 0)
    return base_files, now_files, changes


def top_key(path: str) -> str:
    return path.split("/", 1)[0] + "/" if "/" in path else ""


def module_key(path: str) -> str:
    parts = path.split("/")
    if parts[0] in ("tools", "services", "apps") and len(parts) > 1:
        return "/".join(parts[:2]) + ("/" if len(parts) > 2 else "")
    return ""


def rows(base_files: set[str], now_files: set[str], changes: dict, key) -> dict[str, Row]:
    table: dict[str, Row] = {}
    for path in base_files | now_files:
        k = key(path)
        if k == "" and key is module_key:
            continue
        row = table.setdefault(k, Row(k))
        row.base += path in base_files
        row.now += path in now_files
        if path in changes:
            st, plus, minus = changes[path]
            row.added += st == "A"
            row.modified += st == "M"
            row.deleted += st == "D"
            row.plus += plus
            row.minus += minus
    return table


def shown(key: str) -> str:
    if not key:
        return "Dateien im Wurzelverzeichnis"
    return "Ordner der übernommenen Basis" if names_course(key) else f"`{key}`"


def table(title: str, table_rows: list[Row], total: Row | None) -> list[str]:
    out = [
        f"| {title} | Einordnung | Dateien Basis | Dateien jetzt | hinzugefügt | geändert | gelöscht | Zeilen hinzu | Zeilen weg | Inhalt |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in table_rows:
        out.append(f"| {shown(r.key)} | {r.kind()} | {r.base} | {r.now} | {r.added} | {r.modified} | {r.deleted} | {r.plus} | {r.minus} | {DESCRIPTIONS.get(r.key, '')} |")
    if total:
        out.append(f"| **Summe** | | {total.base} | {total.now} | {total.added} | {total.modified} | {total.deleted} | {total.plus} | {total.minus} | |")
    return out


def abgrenzung_text(repo: Path, commit: str, base: str | None = None, self_text: str | None = None) -> str:
    """The text of ABGRENZUNG.md for the commit, derived from git alone."""
    base_files, now_files, changes = file_stats(repo, base or BASE, commit, self_text)
    top = rows(base_files, now_files, changes, top_key)
    total = Row("")
    for r in top.values():
        total.add(r)
    if (total.added + total.modified + total.deleted, total.plus, total.minus) != (
        len(changes), sum(c[1] for c in changes.values()), sum(c[2] for c in changes.values())
    ):
        raise Refused("the rows do not add up to git diff")
    modules = rows(base_files, now_files, changes, module_key)
    root_now = sorted(shown_name(p) for p in now_files if "/" not in p)
    lines = [
        "# Abgrenzung: übernommene Basis und Projektarbeit",
        "",
        "Diese Datei trennt die **übernommene Basis (Commit 530f850)** von der **Projektarbeit**. Alle Zahlen sind aus git",
        "abgeleitet; `python3 tools/ffhs_copy.py abgrenzung --check` prüft sie, `--write` schreibt die Datei neu.",
        "",
        "## Die Grenze",
        "",
        f"- **Übernommene Basis (Commit 530f850):** der Commit `{BASE_FULL}` vom 3. Juli 2026, der bereits",
        "  bewertete Stand. Was dieser Commit enthält, ist übernommen.",
        "- **Projektarbeit:** alle Commits im Bereich `530f850..main`, also alles, was danach auf `main` hinzukam,",
        "  geändert oder gelöscht wurde.",
        "- Die Einordnung je Ordner und Modul folgt allein aus git: **neu** (bei 530f850 keine Datei),",
        "  **erweitert** (Dateien hinzugefügt), **übernommen, angepasst** (nur geändert oder gelöscht),",
        "  **übernommen** (unverändert), **entfernt** (heute keine Datei).",
        "- Die Zahlen schliessen Vorbereitung und Wartung ein (Agenten-Einrichtung, CI, Abhängigkeiten); diese Teile",
        "  zählen nicht als Beitrag. Die Pull Requests und Nachweise je Schritt stehen in `docs/agents/cas-ai-engineering.md`.",
        "",
        "## Übernommene Basis",
        "",
        "Zur übernommenen Basis gehört die Plattform, wie sie in Commit 530f850 vorliegt:",
        "",
        "- Import der Analysenliste aus einer Datei und der Spezialitätenliste, die KI-Zuordnung vor dem Einfrieren",
        "  (`ai_map`), eingefrorene und versionierte Datensätze mit Hash;",
        "- die Lese-API (REST, FHIR R4) mit Stichtag und Versionsvergleich und die regelbasierte Erklärung ohne",
        "  Sprachmodell;",
        "- **die semantische Suche über Tarifdaten**: pgvector mit dem e5-Embedder (`services/serving/`,",
        "  `services/ingestion/`) und ihre Auswertung (`tools/search_eval/`);",
        "- **der MCP-Server** mit lesenden Werkzeugen (`services/mcp/`);",
        "- TarifIQ (`services/intelligence/`), die Konsole TarifGuard (`apps/tarifguard/`) und ADR-001 bis ADR-019.",
        "",
        "Die semantische Suche und der MCP-Server sind übernommene Basis, auch wo spätere Commits in ihren Ordnern",
        "Wartung oder kleine Ergänzungen zeigen.",
        "",
        "## Projektarbeit",
        "",
        "- Der **Change Analyst** (`tools/commentary_rag/`): Vergleich zweier datierter Ausgaben ohne Sprachmodell,",
        "  der Änderungsbericht mit den amtlichen Belegen, die Suche in den Kommentaren des BAG, der begrenzte",
        "  Belegagent, seine API, die Konsolenseite `/change-analyst` (`apps/tarifguard/`) und die Auswertungen.",
        "- Der datierte Import mehrerer Ausgaben und der Ausgabenvergleich in `services/ingestion/`.",
        "- Der **Dokumentenkorpus**: die Kommentare des BAG zu den Ausgaben der Analysenliste und das Handbuch zur",
        "  Analysenliste. Die Manifeste in `data/manifests/` nennen Quelle und SHA-256 jedes Dokuments; die",
        "  Dokumente selbst liegen nicht im Repository.",
        "- Das ausgeführte Notebook in `notebooks/z6-change-analyst/`.",
        "",
        "## Ordner",
        "",
        "Eine Zeile je Ordner der obersten Ebene; die Summe entspricht `git diff --stat --no-renames 530f850..main`.",
        "",
        *table("Ordner", sorted(top.values(), key=lambda r: (r.key == "", r.key)), total),
        "",
        f"Dateien im Wurzelverzeichnis heute: {', '.join(root_now)}.",
        "",
        "## Module unter `tools/`, `services/` und `apps/`",
        "",
        *table("Modul", sorted(modules.values(), key=lambda r: r.key), None),
        "",
        "## Nachprüfen",
        "",
        "Aus dem Wurzelverzeichnis eines vollständigen Klons:",
        "",
        "```bash",
        "git diff --stat --no-renames 530f850..main | tail -n 1",
        "git ls-tree -r --name-only 530f850 | wc -l",
        "python3 tools/ffhs_copy.py abgrenzung --check --commit main",
        "```",
        "",
        "Die erste Zeile gibt die Summe der Tabelle «Ordner» (geänderte Dateien, Zeilen hinzu, Zeilen weg), die",
        "zweite die Dateien der Basis, die dritte vergleicht diese Datei mit git.",
        "",
        local_copy_line(repo, commit),
        "",
    ]
    return "\n".join(lines)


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
        "15. Juli 2026 auf `main`, drei Commits nach 530f850: die Vorbereitung aus PR #49 (Anweisungsdateien, ADR-020)\n"
        "und zwei Journal-Commits. Er liegt im Bereich der Projektarbeit, enthält aber keinen Beitrag; die Grenze dieser\n"
        "Datei bleibt 530f850."
    )


def shown_name(name: str) -> str:
    return "eine Datei der übernommenen Basis" if names_course(name) else f"`{name}`"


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


RULES = ("excluded", "protected", "course-name", "links", "architecture", "docker", "candidates", "readme",
         "slides", "secret-scan", "abgrenzung")


def render(findings: list[Finding], head: list[str]) -> str:
    out = list(head)
    by_rule: dict[str, list[Finding]] = {}
    for f in sorted(set(findings)):
        by_rule.setdefault(f.rule, []).append(f)
    for rule in sorted(by_rule, key=RULES.index):
        items = by_rule[rule]
        out += ["", f"{rule}: {len(items)}"] + [f"  {f}" for f in items]
    total = sum(len(v) for v in by_rule.values())
    out += ["", f"{total} finding(s): the folder is refused" if total else "no finding: the folder may be transferred"]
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
    commit = resolve(repo, args.commit)
    if not is_ancestor(repo, resolve(repo, BASE), commit):
        raise Refused(f"{BASE} is not an ancestor of {commit}")
    out = Path(args.out).expanduser().resolve()
    report = Path(args.report).expanduser().resolve() if args.report else out.with_name(out.name + ".findings.txt")
    refuse_target(repo, out, report)
    staging = Path(tempfile.mkdtemp(prefix=f".{out.name}.staging-", dir=out.parent))
    try:
        findings, excluded = export(repo, commit, staging)
        os.chmod(staging, 0o755)
        findings += run_rules(Copy.load(staging, repo, commit), programs, args.allow_missing_slides)
        text = render(findings, header("build", commit, out, programs, excluded))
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
    commit = resolve(repo, args.commit)
    folder = Path(args.dir).expanduser().resolve()
    if not folder.is_dir():
        raise Refused(f"{folder} is not a folder")
    report = Path(args.report).expanduser().resolve() if args.report else folder.with_name(folder.name + ".findings.txt")
    if folder == report or folder in report.parents:
        raise Refused("the report must lie outside the copy")
    findings = run_rules(Copy.load(folder, repo, commit), programs, args.allow_missing_slides)
    text = render(findings, header("check", commit, folder, programs, None))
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
