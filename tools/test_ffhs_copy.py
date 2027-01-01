"""Tests of tools/ffhs_copy.py and of the rules it shares with tools/submission_check.py.

Every rule has a fixture that must fail for the stated reason, and a clean fixture passes all of them.
Standard library only. Small fakes stand in for the OCR, SVG and PDF programs; the class RealPrograms runs the
installed ones, and gitleaks always runs for real. A test whose program or git history is missing is skipped;
CI installs all of them and fails when one is skipped:

    python3 -m unittest tools/test_ffhs_copy.py -v

The earlier course's name, the words of the container-tools rule and a key-shaped string are joined from parts,
so that no file of the repository holds them.
"""

from __future__ import annotations

import base64
import bz2
import contextlib
import datetime
import gzip
import hashlib
import importlib
import io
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
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

fc = importlib.import_module("ffhs_copy")
sc = importlib.import_module("submission_check")

LONG = "-".join(["A" + "I", "As" + "sisted"]) + " Soft" + "ware Engineering"
SHORT = "A" + "I" + "S" + "E"
WORD = "Dock" + "er"
STACK = "Com" + "pose"
GITLEAKS = shutil.which("gitleaks")
KEY = "_" + "key"
DIGEST = "0123456789abcdef" * 4
ORIGINALS = fc.ORIGINALS
ABSENT = "## Nicht in diesem Ordner"
REAL = all(shutil.which(p) for p in ("tesseract", "rsvg-convert", "pdftotext", "pdftoppm"))
HISTORY = subprocess.run(["git", "-C", str(fc.REPO), "cat-file", "-e", f"{fc.BASE}^{{commit}}"], capture_output=True, check=False).returncode == 0
AWS_SHAPE = "AKIA" + "QYLPMN5HHHFPZAM2"
GITLEAKS_TOML = (fc.REPO / ".gitleaks.toml").read_text(encoding="utf-8")


def fake_pdf(text: str, *pages: bytes) -> bytes:
    """A stand-in PDF: a text layer for the fake pdftotext and, base64-encoded, the pages the fake pdftoppm
    renders (so that the raw bytes do not hold what only a page image shows)."""
    return b"%PDF-1.4\n" + text.encode() + b"\n%%PAGES\n" + b"|".join(base64.b64encode(p) for p in pages)


def shot(text: str) -> bytes:
    """A stand-in picture: the fake OCR reads the text, its bytes do not spell it."""
    return b"FAKE:" + base64.b64encode(text.encode())


def gif(*frames: bytes, side: int = 1) -> bytes:
    """A GIF with one picture per frame; the bytes stand where the compressed pixels would."""
    head = b"GIF89a" + struct.pack("<HH", side, side) + b"\x80\0\0" + b"\0\0\0\xff\xff\xff"
    body = b"".join(b"\x21\xf9\x04\0\x0a\0\0\0" + b"\x2c" + struct.pack("<HHHH", 0, 0, side, side) + b"\0\x07"
                    + b"".join(bytes([len(f[i : i + 255])]) + f[i : i + 255] for i in range(0, len(f), 255)) + b"\0" for f in frames)
    return head + body + b"\x3b"


def zipped(members: dict[str, str | bytes], encrypted: bool = False) -> bytes:
    """A ZIP archive; `encrypted` sets the flag of an encrypted member in both of its headers."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    data = bytearray(buf.getvalue())
    for header, flag in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        if encrypted:
            data[data.index(header) + flag] |= 1
    return bytes(data)


def tarred(name: str, content: bytes) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as archive:
        info = tarfile.TarInfo(name)
        info.size = len(content)
        archive.addfile(info, io.BytesIO(content))
    return buf.getvalue()


# Two made-up originals stand in for the seven of the BAG; Case puts their paths in the tool's list. Both name the earlier
# course, so a rule that searches them finds it.
RAW = {"data/raw/bag/al/2026-01-01/Liste per 1. J\u00e4nner.pdf": fake_pdf("Liste", shot(LONG)),
       "data/raw/bag/al/2026-07-01/Liste_final.xlsx": zipped({"a.xml": LONG})}
SOURCES = {rel: f"https://www.bag.admin.ch/{n}/file" for n, rel in enumerate(RAW)}


def manifest(files: dict[str, bytes]) -> str:
    """A manifest with one edition per file; the first has a title."""
    editions = [{"effective_date": rel.split("/")[4], "documents": [
        {"kind": "x", "path": rel, "sha256": hashlib.sha256(data).hexdigest(), "source_url": SOURCES.get(rel, "https://example.invalid/x"),
         **({} if n else {"title": "Die Liste"})}]} for n, (rel, data) in enumerate(files.items())]
    handbook = {"kind": "handbook_pdf", "path": "data/raw/bag/al/Handbuch.pdf", "sha256": "0" * 64, "source_url": "https://www.bag.admin.ch/h"}
    return json.dumps({"manifest_version": 1, "editions": editions, "supporting_documents": [handbook]}, ensure_ascii=False)


CLEAN = {
    ".gitignore": "data/raw/\n",
    fc.MANIFEST: manifest(RAW),
    fc.RIGHTS: "# Extractor\n\n## Usage rights of the BAG texts\n\nAn assessment.\n",
    "README.md": "# Declaration of AI use and third-party material\n\nTools.\n\n## Folder structure\n\n- [docs](docs/architecture/01-intro.md)\n",
    "docs/architecture/01-intro.md": "# Intro\n\nSee the [README](../../README.md).\n",
    "docs/agents/cas-ai-engineering.md": "# Project frame\n",
    "docs/mkdocs.yml": "site_name: x\ndocs_dir: .\nnav:\n  - Intro: architecture/01-intro.md\n",
    "praesentation/" + fc.SLIDES: b"%PDF-1.4\nthe slides of the project, with a text layer\n",
    ".gitleaks.toml": GITLEAKS_TOML,
}


def write(root: Path, files: dict[str, str | bytes]) -> None:
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content.encode() if isinstance(content, str) else content)


def run_git(repo: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, env=env).stdout.strip()


def make_repo(root: Path, files: dict[str, str | bytes], force: tuple[str, ...] = (),
              base: dict[str, str | bytes] | None = None) -> tuple[Path, str]:
    """A repository with a base commit and a second commit with the files; returns (repo, base)."""
    repo = root / "repo"
    repo.mkdir()
    run_git(repo, "init", "-q", "-b", "main")
    run_git(repo, "config", "commit.gpgsign", "false")
    write(repo, {"LICENSE": "MIT\n", **(base or {})})
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-q", "-m", "base")
    first = run_git(repo, "rev-parse", "HEAD")
    write(repo, files)
    run_git(repo, "add", "-A")
    for rel in force:
        run_git(repo, "add", "-f", rel)
    run_git(repo, "commit", "-q", "-m", "work")
    return repo, first


FAKE_TESSERACT = """import base64, re, sys
shown = re.search(rb"FAKE:([A-Za-z0-9+/=]*)", open(sys.argv[1], "rb").read())
sys.stdout.write(base64.b64decode(shown.group(1)).decode() if shown else "")
"""
FAKE_BLIND_TESSERACT = "import sys\n"
FAKE_RSVG = """import base64, re, sys
args = sys.argv[1:]
svg = open(args[-1], encoding="utf-8").read()
shown = " ".join(re.findall(r"<text[^>]*>(.*?)</text>", svg, re.S)).encode()
open(args[args.index("-o") + 1], "wb").write(b"FAKE:" + base64.b64encode(shown))
"""
FAKE_PDFTOTEXT = """import sys
sys.stdout.write(open(sys.argv[-2], "rb").read().split(b"\\n", 1)[1].split(b"\\n%%PAGES", 1)[0].decode())
"""
FAKE_PDFTOPPM = """import base64, sys
data, prefix = open(sys.argv[-2], "rb").read(), sys.argv[-1]
pages = data.split(b"%%PAGES\\n", 1)[1].split(b"|") if b"%%PAGES" in data else []
for n, page in enumerate(pages, 1):
    open(f"{prefix}-{n}.png", "wb").write(base64.b64decode(page))
"""


class Case(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()

        def fake(name: str, body: str) -> str:
            p = bin_dir / name
            p.write_text(f"#!{sys.executable}\n{body}")
            p.chmod(0o755)
            return str(p)

        self.programs = fc.Programs(GITLEAKS, fake("tesseract", FAKE_TESSERACT), fake("rsvg-convert", FAKE_RSVG),
                                    fake("pdftotext", FAKE_PDFTOTEXT), fake("pdftoppm", FAKE_PDFTOPPM))
        self.blind = fake("tesseract-blind", FAKE_BLIND_TESSERACT)
        self.notes = fc.Notes()
        listed = mock.patch.object(fc, "ORIGINALS", tuple(RAW))
        listed.start()
        self.addCleanup(listed.stop)

    def folder(self, files: dict[str, str | bytes], name: str = "copy") -> fc.Copy:
        root = self.tmp / name
        root.mkdir()
        write(root, files)
        copy = fc.Copy.load(root, fc.REPO, "")
        copy._base = {}  # no file of the folder is inherited
        return copy

    def assertFinding(self, findings, rule: str, path: str, line: int | None = None, text: str = "") -> None:
        hits = [f for f in findings if f.rule == rule and f.path == path and (line is None or f.line == line) and text in f.message]
        self.assertTrue(hits, f"no [{rule}] {path}:{line} '{text}' in {[str(f) for f in findings]}")


class Excluded(Case):
    def test_export_leaves_out_the_confirmed_exclusions(self):
        repo, _ = make_repo(self.tmp, {
            ".claude/skills/grill/SKILL.md": "skill\n",
            "docs/diagrams/change-analyst-request-path.html": "<html></html>\n",
            "docs/diagrams/change-analyst-request-path.png": b"\x89PNG\r\n\x1a\n",
            "docs/diagrams/ai-pipeline.svg": "<svg/>\n",
        })
        out = self.tmp / "out"
        out.mkdir()
        findings, excluded = fc.export(repo, "HEAD", out)
        self.assertEqual(findings, [])
        self.assertFalse((out / ".claude/skills").exists())
        self.assertFalse((out / "docs/diagrams/change-analyst-request-path.html").exists())
        self.assertFalse((out / "docs/diagrams/change-analyst-request-path.png").exists())
        self.assertTrue((out / "docs/diagrams/ai-pipeline.svg").exists())
        self.assertEqual({p: n for p, n in excluded.items() if n}, {
            ".claude/skills": 1, "docs/diagrams/change-analyst-request-path.html": 1, "docs/diagrams/change-analyst-request-path.png": 1})

    def test_a_folder_holding_an_exclusion_fails(self):
        copy = self.folder({".claude/skills/grill/SKILL.md": "skill\n", ".claude/agents/a.md": "agent\n"})
        findings = fc.rule_excluded(copy)
        self.assertFinding(findings, "excluded", ".claude/skills/grill/SKILL.md")
        self.assertEqual(len(findings), 1)

    def test_a_skills_folder_fails_at_every_depth_and_in_every_spelling(self):
        for n, rel in enumerate(("apps/x/.claude/skills/a/SKILL.md", ".Claude/Skills/a.md", "a/b/.CLAUDE/skills/c.md")):
            with self.subTest(rel):
                findings = fc.rule_excluded(self.folder({rel: "skill\n"}, f"copy{n}"))
                self.assertFinding(findings, "excluded", rel, 0, "agent skills")
                self.assertEqual(len(findings), 1)
        near = {".claude/skills.md": "x\n", "docs/.claude/agents/skills/a.md": "x\n", "x.claude/skills/a.md": "x\n", "skills/.claude/a.md": "x\n"}
        self.assertEqual(fc.rule_excluded(self.folder(near, "near")), [])

    def test_every_entry_names_the_decision_it_rests_on(self):
        for path, why in {**fc.EXCLUDE, **fc.KEEP}.items():
            self.assertRegex(why, r"Dec 2026|issue #\d+", path)

    @unittest.skipUnless(HISTORY, "the history of the repository is not here")
    def test_every_entry_names_a_path_of_the_repository_and_one_group(self):
        paths = [path for _, _, _, path in fc.tree(fc.REPO, "HEAD")]
        for entry in fc.EXCLUDE:
            self.assertTrue(any(fc.under(path, entry) for path in paths), entry)
            self.assertEqual(sum(entry in entries for _, _, entries in fc.ABSENT), 1, entry)

    @unittest.skipUnless(HISTORY, "the history of the repository is not here")
    def test_what_a_page_shows_and_todays_new_files_stay(self):
        new = [f"docs/diagrams/{name}.svg" for name in (
            "ai-pipeline", "pdf-to-vector", "agent-decision", "judge-models", "released-statements", "agent-equal-passages")]
        new += ["docs/architecture/09-architecture-decisions.md", "docs/journey.md", "tools/drawings/fonts/a.woff2", "tools/docs_navigation.py",
                "tools/docs_hook.py", "tools/drawings/draw.py", "tools/drawings/evidence.py",
                "docs/img/change-analyst/02-brief.png", "docs/brand/tokens.css", "docs/brand/assets/logo-header.svg", "docs/brand/assets/logo-primary.svg"]
        self.assertEqual([path for path in new if any(fc.under(path, entry) for entry in fc.EXCLUDE)], [])

    @unittest.skipUnless(HISTORY, "the history of the repository is not here")
    def test_the_lists_of_the_base_are_complete(self):
        base = [path for _, _, _, path in fc.tree(fc.REPO, fc.BASE)]
        for pattern in (r"docs/adr/0\d\d-", r"docs/adr/legacy/", r"docs/evidence/", r"docs/arc42/", r"docs/method/", r".*\.eraser$"):
            pages = [path for path in base if re.match(pattern, path)]
            self.assertTrue(pages, pattern)
            self.assertEqual([path for path in pages if not any(fc.under(path, p) for p in fc.EXCLUDE)], [], pattern)
        self.assertEqual([p for p in (*fc.BASE_MATERIAL, *fc.BASE_REPORTS, *fc.BASE_DOCS, *fc.PLACEHOLDERS) if not any(fc.under(path, p) for path in base)], [])

    def test_a_star_stands_for_one_segment(self):
        self.assertTrue(fc.under("docs/evidence/2026-01-01-x/measurement/new/a.json", "docs/evidence/*/measurement"))
        self.assertFalse(fc.under("docs/evidence/measurement/a.json", "docs/evidence/*/measurement"))
        self.assertFalse(fc.under("docs/evidence/a/b/measurement/c.json", "docs/evidence/*/measurement"))


class Inventory(Case):
    """The folder holds exactly the files of its commit."""

    def exported(self, files: dict[str, str | bytes], force: tuple[str, ...] = ()) -> fc.Copy:
        repo, _ = make_repo(self.tmp, files, force)
        out = self.tmp / "out"
        out.mkdir()
        fc.export(repo, "HEAD", out)
        return fc.Copy.load(out, repo, run_git(repo, "rev-parse", "HEAD"))

    def again(self, copy: fc.Copy) -> list[tuple[str, str]]:
        return [(f.path, f.message) for f in fc.rule_inventory(fc.Copy.load(copy.root, copy.repo, copy.commit))]

    def test_each_difference_is_one_finding(self):
        copy = self.exported({"a.md": "a\n", "b.md": "b\n", "c.sh": "c\n", "d.md": "d\n"})
        self.assertEqual(self.again(copy), [])
        write(copy.root, {"a.md": "A\n", "new/e.md": "e\n"})
        (copy.root / "b.md").unlink()
        (copy.root / "c.sh").chmod(0o755)
        self.assertEqual(self.again(copy), [("a.md", "its content differs from the commit's"), ("b.md", "missing in the folder"),
                                            ("c.sh", "its executable bit differs from the commit's"), ("new/e.md", "not in the commit")])

    def test_only_the_owners_executable_bit_counts(self):
        repo, _ = make_repo(self.tmp, {"run.sh": "x\n", "a.md": "a\n"})
        (repo / "run.sh").chmod(0o755)
        run_git(repo, "commit", "-q", "-a", "-m", "mode")
        out = self.tmp / "out"
        out.mkdir()
        fc.export(repo, "HEAD", out)
        copy = fc.Copy.load(out, repo, run_git(repo, "rev-parse", "HEAD"))
        for script, page in ((0o755, 0o644), (0o700, 0o600), (0o775, 0o664), (0o744, 0o655)):
            (out / "run.sh").chmod(script)
            (out / "a.md").chmod(page)
            self.assertEqual(self.again(copy), [], (oct(script), oct(page)))
        (out / "run.sh").chmod(0o655)
        self.assertEqual(self.again(copy), [("run.sh", "its executable bit differs from the commit's")])

    def test_protected_and_excluded_paths_are_neither_missed_nor_read(self):
        copy = self.exported({".env": "VALUE=1\n", ".claude/skills/a.md": "x\n", "a.md": "a\n"}, force=(".env",))
        self.assertEqual(copy.files, ["LICENSE", "a.md"])
        self.assertEqual(self.again(copy), [])
        write(copy.root, {".env": "VALUE=2\n", ".claude/skills/b.md": "x\n"})  # the rules protected and excluded report them
        read = Path.read_bytes
        with mock.patch.object(Path, "read_bytes", lambda path: self.fail(f"{path} was read") if path.name == ".env" else read(path)):
            self.assertEqual(self.again(copy), [])

    def test_two_names_that_a_disk_takes_for_one_are_found(self):
        repo, _ = make_repo(self.tmp, {"one.md": "one\n", "two.md": "two\n"})
        for name, source in (("docs/Note.md", "one.md"), ("docs/note.md", "two.md")):  # by the index: no work tree is needed
            run_git(repo, "update-index", "--add", "--cacheinfo", f"100644,{run_git(repo, 'rev-parse', f'HEAD:{source}')},{name}")
        run_git(repo, "commit", "-q", "-m", "two names")
        out, real = self.tmp / "out", fc.safe_join
        out.mkdir()
        with mock.patch.object(fc, "safe_join", lambda root, rel: real(root, rel.replace("Note", "note"))):  # what such a disk does
            fc.export(repo, "HEAD", out)
        self.assertEqual(self.again(fc.Copy.load(out, repo, run_git(repo, "rev-parse", "HEAD"))), [("docs/Note.md", "missing in the folder")])

    def test_a_replaced_object_changes_no_byte_and_no_history(self):
        repo, first = make_repo(self.tmp, {"a.md": "what the commit holds\n"})
        other = self.tmp / "other.md"
        other.write_text("something else\n")
        run_git(repo, "replace", run_git(repo, "rev-parse", "HEAD:a.md"), run_git(repo, "hash-object", "-w", str(other)))
        head = run_git(repo, "rev-parse", "HEAD")
        run_git(repo, "replace", "--graft", head)  # and the commit has no parent any more
        out = self.tmp / "out"
        out.mkdir()
        fc.export(repo, head, out)
        self.assertEqual((out / "a.md").read_text(), "what the commit holds\n")
        self.assertTrue(fc.is_ancestor(repo, first, head))
        self.assertEqual(fc.git(repo, "cat-file", "blob", f"{head}:a.md"), b"what the commit holds\n")

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_no_git_call_reads_replaced_objects(self):
        calls, popen = [], subprocess.Popen  # subprocess.run starts its programs with it too
        repo, base = make_repo(self.tmp, {**CLEAN, ".gitignore": "*.x\n"})

        def seen(args, *rest, **options):
            calls.append(list(args))
            return popen(args, *rest, **options)

        with mock.patch.object(fc, "BASE", base), mock.patch.object(fc.Programs, "find", return_value=self.programs), \
                mock.patch("sys.stdout", io.StringIO()), mock.patch.object(subprocess, "Popen", seen):
            fc.main(["--repo", str(repo), "build", "--commit", "HEAD", "--out", str(self.tmp / "delivered")])
        of_git = [c for c in calls if c[0] == "git"]
        self.assertLess({"ls-tree", "cat-file", "merge-base", "rev-parse", "check-ignore"}, {word for c in of_git for word in c})
        self.assertEqual([c for c in of_git if c[1] != "--no-replace-objects"], [])


class Originals(Case):
    """The unchanged copies of the BAG's documents and the notice beside them."""

    ONE, TWO = RAW

    def delivered(self) -> fc.Copy:
        repo, _ = make_repo(self.tmp, CLEAN)
        out = self.tmp / "out"
        out.mkdir()
        fc.export(repo, "HEAD", out)
        write(self.tmp / "bag", RAW)
        self.assertEqual(fc.take_originals(repo, "HEAD", self.tmp / "bag", out), [])
        return self.again(fc.Copy.load(out, repo, run_git(repo, "rev-parse", "HEAD")))

    def again(self, copy: fc.Copy) -> fc.Copy:
        return fc.Copy.load(copy.root, copy.repo, copy.commit)

    def rules(self, copy: fc.Copy) -> dict[str, set[str]]:
        found: dict[str, set[str]] = {}
        for f in (*fc.rule_originals(copy), *fc.rule_protected(copy), *fc.rule_inventory(copy), *fc.rule_course_name(copy, self.programs)):
            found.setdefault(f.path, set()).add(f.rule)
        return found

    def test_the_originals_and_the_notice_pass_and_are_not_searched(self):
        copy = self.delivered()
        self.assertEqual([rel for rel in copy.files if fc.under(rel, "data/raw")], sorted([*RAW, fc.NOTICE]))
        self.assertEqual({rel: (copy.root / rel).read_bytes() for rel in RAW}, RAW)
        self.assertEqual(self.rules(copy), {})
        self.assertEqual({p.kind for p in copy.shown(self.programs)[0] if p.path in RAW}, {"path"})
        self.assertEqual([p.kind for p in copy.shown(self.programs)[0] if p.path == fc.NOTICE], ["path", "text"])

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_the_secret_scan_runs_beside_them_and_not_beside_another_ignored_file(self):
        copy = self.delivered()
        self.assertEqual(fc.rule_secret_scan(copy, self.programs), [])
        write(copy.root, {"data/raw/bag/al/more.pdf": b"%PDF-1.4\n"})
        self.assertFinding(fc.rule_secret_scan(self.again(copy), self.programs), "secret-scan", "", 0, "not run")

    def test_one_byte_changed_is_no_original_any_more(self):
        copy = self.delivered()
        write(copy.root, {self.ONE: RAW[self.ONE] + b"\n"})
        copy = self.again(copy)
        self.assertFinding(fc.rule_originals(copy), "originals", self.ONE, 0, f"other bytes than the manifest's SHA-256; the BAG publishes it at {SOURCES[self.ONE]}")
        self.assertEqual(self.rules(copy), {self.ONE: {"originals", "protected", "inventory", "course-name"}})

    def test_a_missing_or_exchanged_file_is_a_finding(self):
        copy = self.delivered()
        (copy.root / self.ONE).unlink()
        self.assertFinding(fc.rule_originals(self.again(copy)), "originals", self.ONE, 0, f"missing; the BAG publishes it at {SOURCES[self.ONE]}")
        write(copy.root, {self.ONE: RAW[self.TWO]})  # the bytes of an original under the name of another one
        self.assertIn("originals", self.rules(self.again(copy))[self.ONE])

    def test_a_ninth_file_is_refused_even_with_the_bytes_of_an_original(self):
        copy = self.delivered()
        more = {"data/raw/bag/al/2026-07-01/copy.pdf": RAW[self.ONE], "data/raw/QUELLE.md": (copy.root / fc.NOTICE).read_bytes()}
        write(copy.root, more)
        found = self.rules(self.again(copy))
        self.assertEqual(set(found), set(more))
        for rules in found.values():
            self.assertLessEqual({"protected", "inventory"}, rules)

    def test_a_changed_or_missing_notice_is_a_finding(self):
        copy = self.delivered()
        write(copy.root, {fc.NOTICE: (copy.root / fc.NOTICE).read_text(encoding="utf-8") + "more\n"})
        self.assertEqual(self.rules(self.again(copy)), {fc.NOTICE: {"originals", "protected", "inventory"}})
        (copy.root / fc.NOTICE).unlink()
        self.assertFinding(fc.rule_originals(self.again(copy)), "originals", fc.NOTICE, 0, "missing")

    def test_a_manifest_that_names_other_documents_is_refused(self):
        other = {**RAW, "data/raw/bag/al/2026-07-01/third.pdf": b"3"}
        for n, files in enumerate((other, {self.ONE: RAW[self.ONE]}, {self.ONE: RAW[self.ONE], "data/raw/bag/al/2026-07-01/x.xlsx": b"x"})):
            home = self.tmp / f"case{n}"
            home.mkdir()
            repo, _ = make_repo(home, {**CLEAN, fc.MANIFEST: manifest(files)})
            with self.assertRaisesRegex(fc.Refused, "other documents"):
                fc.listed_originals(repo, "HEAD")

    def test_a_commit_without_the_manifest_has_no_originals_and_is_a_finding(self):
        repo, _ = make_repo(self.tmp, {"a.md": "a\n"})
        copy = fc.Copy(self.tmp, [], set(), [], [], repo, "HEAD")
        self.assertFinding(fc.rule_originals(copy), "originals", fc.MANIFEST, 0, "not in the commit")

    def test_the_source_folder_gives_only_the_listed_files_with_the_pinned_bytes(self):
        repo, _ = make_repo(self.tmp, CLEAN)
        out, bag = self.tmp / "out", self.tmp / "bag"
        out.mkdir()
        write(bag, {self.ONE: b"other bytes", "data/raw/bag/al/2027-01-01/other.pdf": b"another edition"})
        (bag / self.TWO).parent.mkdir(parents=True)
        write(self.tmp, {"elsewhere": RAW[self.TWO]})
        (bag / self.TWO).symlink_to(self.tmp / "elsewhere")
        read, opened = Path.read_bytes, []
        with mock.patch.object(Path, "read_bytes", lambda path: opened.append(path) or read(path)), \
                mock.patch.object(os, "walk", side_effect=AssertionError("the folder is not listed")):
            findings = fc.take_originals(repo, "HEAD", bag, out)
        self.assertEqual(opened, [bag / self.ONE])
        self.assertFinding(findings, "originals", self.ONE, 0, f"other bytes than the manifest's SHA-256; the BAG publishes it at {SOURCES[self.ONE]}")
        self.assertFinding(findings, "originals", self.TWO, 0, f"a link, not a file; the BAG publishes it at {SOURCES[self.TWO]}")
        self.assertFalse((out / self.ONE).exists() or (out / self.TWO).exists())
        (bag / self.TWO).unlink()
        self.assertFinding(fc.take_originals(repo, "HEAD", bag, out), "originals", self.TWO, 0, "missing")

    def test_a_linked_folder_above_an_original_is_a_link_too(self):
        repo, _ = make_repo(self.tmp, CLEAN)
        write(self.tmp / "real", RAW)
        (self.tmp / "bag").mkdir()
        (self.tmp / "bag/data").symlink_to(self.tmp / "real/data")
        self.assertEqual({f.message.split(";")[0] for f in fc.take_originals(repo, "HEAD", self.tmp / "bag", self.tmp)}, {"in the source folder: a link, not a file"})

    def test_the_notice_says_what_the_files_are(self):
        text = fc.notice_text([fc.Original(rel, hashlib.sha256(data).hexdigest(), SOURCES[rel], "Die Liste" if rel == self.ONE else "", rel.split("/")[4])
                               for rel, data in RAW.items()])
        for part in ("Bundesamt f\u00fcr Gesundheit (BAG)", "### Die Liste", "### Liste_final.xlsx", "Ausgabe vom 1. Januar 2026", "Ausgabe vom 1. Juli 2026",
                     *SOURCES.values(), *(hashlib.sha256(data).hexdigest() for data in RAW.values()), "Am 23. Dezember 2026", "Massgebend",
                     "unver\u00e4nderte Kopien", "nicht unter der MIT-Lizenz", fc.RIGHTS):
            self.assertIn(part, text.replace("\n", " "))

    @unittest.skipUnless(HISTORY, "the history of the repository is not here")
    def test_the_seven_paths_are_those_of_the_repositorys_manifest(self):
        with mock.patch.object(fc, "ORIGINALS", ORIGINALS):
            listed = fc.listed_originals(fc.REPO, "HEAD")
        self.assertEqual((len(listed), len({o.sha256 for o in listed})), (7, 7))
        self.assertEqual([path for _, _, _, path in fc.tree(fc.REPO, "HEAD") if fc.under(path, "data/raw")], [])


class Protected(Case):
    def test_export_never_writes_environment_local_or_linked_files(self):
        repo, _ = make_repo(self.tmp, {
            ".gitignore": ".env\n*.local.json\ntools/commentary_rag/local/\n",
            ".env": "VALUE=1\n",
            ".env.example": "VALUE=\n",
            "tools/commentary_rag/local/answers.json": "{}\n",
            "tools/commentary_rag/z4/families.local.json": "{}\n",
        }, force=(".env", "tools/commentary_rag/local/answers.json", "tools/commentary_rag/z4/families.local.json"))
        os.symlink("/etc/hosts", repo / "hosts-link")
        run_git(repo, "add", "hosts-link")
        run_git(repo, "commit", "-q", "-m", "link")
        out = self.tmp / "out"
        out.mkdir()
        findings, _ = fc.export(repo, "HEAD", out)
        for rel in (".env", "tools/commentary_rag/local/answers.json", "tools/commentary_rag/z4/families.local.json", "hosts-link"):
            self.assertFinding(findings, "protected", rel)
            self.assertFalse((out / rel).exists() or (out / rel).is_symlink(), rel)
        self.assertTrue((out / ".env.example").exists())

    def test_a_file_the_copys_gitignore_ignores_fails(self):
        copy = self.folder({".gitignore": "*.draft\n", "notes.draft": "local\n", "kept.md": "kept\n"})
        findings = fc.rule_protected(copy)
        self.assertFinding(findings, "protected", "notes.draft", text="ignores")
        self.assertEqual(len(findings), 1)

    def test_a_git_folder_an_environment_file_and_a_link_in_a_folder_fail(self):
        copy = self.folder({".git/HEAD": "ref\n", "sub/.env.production": "X=1\n"})
        os.symlink("/etc/hosts", copy.root / "hosts-link")
        copy = fc.Copy.load(copy.root, fc.REPO, "")
        findings = fc.rule_protected(copy)
        self.assertFinding(findings, "protected", ".git")
        self.assertFinding(findings, "protected", "sub/.env.production", text="not read")
        self.assertFinding(findings, "protected", "hosts-link")


    SHEET = "Hinweis;X58 war falsch\n\nanswer_id;urteil;bemerkung\nX58;falsch;geheim\n"

    def test_a_raters_sheet_fails_by_its_name_and_is_not_read(self):
        names = ("ursachen-E1.csv", "notebooks/z6-change-analyst/daten/bewertung-E2.csv", "docs/Bewertung-E1.CSV", "tools/commentary_rag/z4/bewertung-E1.csv")
        copy = self.folder(dict.fromkeys(names, "x\n"))
        self.assertTrue(any(fc.under(names[1], k) for k in fc.KEEP))
        findings = fc.rule_protected(copy)
        for rel in names:
            self.assertFinding(findings, "protected", rel, 0, "rater's sheet in the copy (not read)")
            with self.assertRaises(fc.Refused):
                copy.read(rel)
        self.assertEqual(len(findings), len(names))

    def test_a_tracked_raters_sheet_is_not_exported_and_not_counted(self):
        repo, base = make_repo(self.tmp, {"a.csv": "a\n", "daten/ursachen-E1.csv": self.SHEET})
        out = self.tmp / "out"
        out.mkdir()
        findings, _ = fc.export(repo, "HEAD", out)
        self.assertFinding(findings, "protected", "daten/ursachen-E1.csv", 0, "not copied, not read")
        self.assertFalse((out / "daten").exists())
        with mock.patch.object(fc, "BASE", base), mock.patch.object(fc, "git", side_effect=fc.git) as git:
            self.assertNotIn("daten/ursachen-E1.csv", fc.file_stats(repo, "HEAD", None))
        diff = next(call.args for call in git.call_args_list if call.args[1] == "diff")
        self.assertIn(":(exclude,literal)daten/ursachen-E1.csv", diff)

    def test_a_raters_sheet_fails_by_its_header_under_any_name(self):
        sheets = {
            "notebooks/z6-change-analyst/daten/antworten.csv": self.SHEET, "a.CSV": '\ufeff"nr","answer_id","urteil"\n1,X58,falsch\n',
            "b.tsv": "answer_id\turteil\nX58\tfalsch\n", "c.csv": self.SHEET.encode("utf-16"), "d.csv": self.SHEET.replace("\n", "\r\n"),
            "e.zip": zipped({"daten/f.csv": self.SHEET}), "g.zip": zipped({"daten/bewertung-E1.csv": "x\n"})}
        copy = self.folder({**sheets, "h.csv": "frage;antwort\nanswer_id im Text;ja\n"})
        findings = [*fc.rule_protected(copy), *fc.rule_course_name(copy, self.programs)]
        self.assertEqual({f.path for f in findings if f.rule == "protected"}, set(sheets))
        self.assertFalse([str(f) for f in findings if "X58" in str(f) or "falsch" in str(f)])

    def test_a_raters_sheet_fails_whatever_its_suffix_says(self):
        sheets = {"notebooks/z6-change-analyst/daten/antworten.txt": self.SHEET, "a": self.SHEET.encode("utf-16"), "b.md": '"nr","answer_id","urteil",\n1,X58,falsch,\n',
                  "c.csv.bak": "answer_id\turteil\nX58\tfalsch\n", "d.zip": zipped({"antworten.txt": self.SHEET})}
        code = {"e.py": 'FIELDS = ("answer_id", "urteil")\nfor answer_id, urteil in rows:\n    answer_id, urteil = 1, 2\n    print(\n        "answer_id",\n    )\n',
                "f.md": "The columns answer_id, urteil and\nnr, answer_id, urteil are named here.\n\nanswer_id\n", "g.json": '{"answer_id": 1, "urteil": 2}\n',
                "h.txt": "answer_id;\n"}
        copy = self.folder({**sheets, **code})
        findings = [*fc.rule_protected(copy), *fc.rule_course_name(copy, self.programs)]
        self.assertEqual({f.path for f in findings if f.rule == "protected"}, set(sheets))
        self.assertFalse([str(f) for f in findings if "X58" in str(f) or "falsch" in str(f)])

    def test_the_invented_example_passes(self):
        rel = "tools/commentary_rag/z4/beispiel/bewertung-E1.csv"
        self.assertEqual(fc.rule_protected(self.folder({rel: self.SHEET})), [])

    def test_no_rule_reads_a_protected_file(self):
        copy = self.folder({**CLEAN, "README.md": "[x](x.local.md) [y](docs/.env.y.md)\n", "x.local.md": "secret\n", "docs/.env.y.md": "secret\n",
                            f"tools/commentary_rag/local/{WORD}.md": "secret\n"})
        read = Path.read_bytes
        with mock.patch.object(Path, "read_bytes", lambda path: self.fail(f"{path} was read") if fc.protected_reason(path.name) or "/local/" in str(path) else read(path)):
            found = [*fc.rule_protected(copy), *fc.rule_course_name(copy, self.programs), *fc.rule_container_tools(copy, self.programs),
                     *fc.rule_file_view(copy, self.notes), *fc.rule_links(copy, self.notes), *fc.rule_candidates(copy, self.notes),
                     *fc.rule_inherited_docs(copy, self.notes), *fc.rule_architecture(copy), *fc.rule_slides(copy, False)]
        self.assertFinding(found, "protected", "x.local.md")
        with self.assertRaises(fc.Refused):
            copy.read("x.local.md")


class CourseName(Case):
    def test_every_spelling_fails_with_its_line(self):
        text = "\n".join([
            "intro",
            f"made in the {LONG} course",
            "ok",
            f"the {SHORT.lower()}-harness folder and {SHORT[:2]}-{SHORT[2:]} and {SHORT[:2]}_{SHORT[2:].lower()}",
            "ok",
            "eine KI-gest\u00fctzte Softwareentwicklung",
            "ok",
            "the AI-" + "as" + "sisted",
            "software engineering course",
        ])
        self.assertEqual(fc.course_lines(text), [2, 4, 6, 8])

    def test_a_name_broken_at_the_hyphen_or_joined_by_underscores_fails(self):
        self.assertEqual(fc.course_lines("x\n" + LONG.replace("-", "-\n")), [2])
        self.assertEqual(fc.course_lines("CAS_" + LONG.replace(" ", "_").replace("-", "_")), [1])
        copy = self.folder({"docs/CAS_" + LONG.replace(" ", "_") + ".md": "plain\n"})
        self.assertFinding(fc.rule_candidates(copy, self.notes), "candidates", "docs/CAS_" + LONG.replace(" ", "_") + ".md", text="earlier course")

    def test_near_words_pass(self):
        text = "KI-gest\u00fctzt entworfen\nraise praise malaise\nAISEC aisle\nAI assisted search\n"
        self.assertEqual(fc.course_lines(text), [])

    def test_a_base64_payload_does_not_spell_the_short_form(self):
        payload = "A" * 60 + "+" + SHORT.lower() + "/" + "B" * 60
        self.assertEqual(fc.course_lines(f"data:image/png;base64,{payload}\n"), [])

    def test_text_and_path_fail(self):
        copy = self.folder({"docs/a.md": f"x\n{LONG}\n", f"{SHORT.lower()}-harness/README.md": "plain\n"})
        findings = fc.rule_course_name(copy, self.programs)
        self.assertFinding(findings, "course-name", "docs/a.md", 2, "text")
        self.assertFinding(findings, "course-name", f"{SHORT.lower()}-harness/README.md", 0, "path")

    def test_an_image_showing_the_name_fails_by_ocr(self):
        copy = self.folder({"docs/img/slide.png": shot(LONG), "docs/img/plain.png": shot("a diagram")})
        findings = fc.rule_course_name(copy, self.programs)
        self.assertFinding(findings, "course-name", "docs/img/slide.png", text="OCR")
        self.assertEqual([f.path for f in findings], ["docs/img/slide.png"])

    def test_a_drawing_and_an_embedded_image_fail_by_ocr(self):
        svg = f'<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/><text x="1" y="1">{LONG}</text></svg>'
        embedded = "body { background: url(data:image/png;base64," + base64.b64encode(shot(SHORT)).decode() + ") }\n"
        copy = self.folder({"docs/d.svg": svg, "docs/s.css": "x\n" + embedded})
        findings = fc.rule_course_name(copy, self.programs)
        self.assertFinding(findings, "course-name", "docs/d.svg", 0, "drawing")
        self.assertFinding(findings, "course-name", "docs/s.css", 2, "embedded image")

    def test_every_frame_of_an_animated_gif_is_read(self):
        copy = self.folder({"docs/a.gif": gif(shot("a diagram"), shot(LONG)), "docs/b.gif": gif(shot(SHORT))})
        self.assertEqual([len(fc.gif_frames(copy.read(f))) for f in copy.files], [2, 1])
        self.assertEqual([f.path for f in fc.rule_course_name(copy, self.programs)], ["docs/a.gif", "docs/b.gif"])

    def test_a_failed_ocr_control_fails_the_run(self):
        programs = fc.Programs(None, self.blind, self.programs.rsvg, None, None)
        findings = fc.rule_course_name(self.folder({"a.png": shot(LONG)}), programs)
        self.assertFinding(findings, "course-name", "", 0, "OCR control failed")

    def test_missing_ocr_programs_fail_the_run(self):
        findings = fc.rule_course_name(self.folder({"a.png": b"\x89PNG"}), fc.Programs(None, None, None, None, None))
        self.assertFinding(findings, "course-name", "", 0, "tesseract, rsvg-convert missing")

    def test_a_slide_that_shows_the_name_only_as_an_image_fails(self):
        pdf = fake_pdf("a title slide with plenty of text\f", shot("a title slide"), shot(LONG))
        self.assertNotIn(LONG.encode(), pdf)
        findings = fc.rule_course_name(self.folder({"praesentation/deck.pdf": pdf}), self.programs)
        self.assertFinding(findings, "course-name", "praesentation/deck.pdf", 0, "page 2 shows")
        missing = fc.Programs(None, self.programs.tesseract, self.programs.rsvg, self.programs.pdftotext, None)
        findings = fc.rule_course_name(self.folder({"praesentation/deck.pdf": pdf}, "other"), missing)
        self.assertFinding(findings, "course-name", "praesentation/deck.pdf", 0, "pdftoppm is missing")

    def test_a_pdf_page_fails(self):
        pdf = b"%PDF-1.4\npage one\fpage two\n" + LONG.encode() + b"\n"
        findings = fc.rule_course_name(self.folder({"slides/deck.pdf": pdf}), self.programs)
        self.assertFinding(findings, "course-name", "slides/deck.pdf", 0, "page 2, line 2")
        findings = fc.rule_course_name(self.folder({"slides/deck.pdf": pdf}, "other"), fc.Programs(None, None, None, None, None))
        self.assertFinding(findings, "course-name", "slides/deck.pdf", 0, "pdftotext is missing")

    def test_an_office_archive_and_a_png_text_chunk_fail(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("xl/sharedStrings.xml", f"<sst><si><t>{LONG}</t></si></sst>")
        body = b"Title\0" + LONG.encode()
        chunk = struct.pack(">I", len(body)) + b"tEXt" + body + struct.pack(">I", zlib.crc32(b"tEXt" + body))
        png = b"\x89PNG\r\n\x1a\n" + chunk + struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND"))
        findings = fc.rule_course_name(self.folder({"data/book.xlsx": buf.getvalue(), "docs/meta.png": png}), self.programs)
        self.assertFinding(findings, "course-name", "data/book.xlsx", 0, "sharedStrings.xml")
        self.assertFinding(findings, "course-name", "docs/meta.png", 0, "text chunks")

    def test_a_notebook_cell_broken_across_lines_fails(self):
        nb = '{"cells": [{"cell_type": "markdown", "source": ["the AI-as' + 'sisted\\n", "soft' + 'ware course"]}]}'
        findings = fc.rule_course_name(self.folder({"n.ipynb": nb}), self.programs)
        self.assertFinding(findings, "course-name", "n.ipynb", 0, "cell 1")

    def test_the_name_under_markdown_or_html_marks_fails(self):
        first, second, rest = LONG.split("-")[0], LONG.split("-")[1].split(" ")[0], LONG.split(" ", 1)[1]
        for text in (f"{first}-**{second}** {rest}", f"**{first}-{second}** _{rest}_", f"{first}-<b>{second}</b> {rest}", f"{first}-{second}<br>{rest}",
                     f"[{first}-{second}](x.md) {rest}", f"{first}&#8209;{second}&nbsp;{rest}", f"{first}-{second[:3]}&shy;{second[3:]} {rest}",
                     f"`{first}`-`{second}` {rest}", f"{SHORT[:1]}<b>{SHORT[1:]}</b>", f"{first}\\-{second} {rest}"):
            with self.subTest(text):
                self.assertEqual(fc.course_lines(f"one\n\n{text}\n"), [3])

    def test_the_name_across_a_line_end_fails_with_and_without_a_hyphen(self):
        first, second, rest = LONG.split("-")[0], LONG.split("-")[1].split(" ")[0], LONG.split(" ", 1)[1]
        for text in (f"{first}-{second[:3]}-\n{second[3:]} {rest}", f"{first}-{second[:3]}\n{second[3:]} {rest}", f"{first}-{second[:3]}-\n  {second[3:]}\n{rest}",
                     f"{first}-{second} {rest[:4]}-\r\n{rest[4:]}", f"# {first}-{second}\n# {rest}", f"> {first}-{second[:3]}-\n> {second[3:]} {rest}",
                     f"> {first}-{second}\n>{rest}", f"{SHORT[:2]}\n{SHORT[2:]}", f"KI-gest\u00fc-\ntzte {rest}", f" * {first}-**{second}**\n * {rest}"):
            with self.subTest(text):
                self.assertEqual(fc.course_lines(f"one\n{text}\n"), [2])

    def test_the_name_across_an_html_line_break_fails(self):
        for tag in ("<br>", "<br/>", "<BR />", "<br>\n", "<w:br/>"):
            for text in (f"{LONG[:6]}-{tag}{LONG[6:]}", f"{LONG[:6]}{tag}{LONG[6:]}", f"{LONG[:6]}-{tag}{LONG[6:].replace(' ', tag, 1)}"):
                with self.subTest(text):
                    self.assertEqual(fc.course_lines(f"one\n{text}\n"), [2])

    def test_near_words_pass_with_marks_and_line_ends(self):
        for text in ("praise\nraise", "AI\nsearch", "AI-as\u00adsisted search", "**AI**, as\nsisted by a tool", "AI-as" + "sisted\n\n- search", "KI\nseit 2026"):
            with self.subTest(text):
                self.assertEqual(fc.course_lines(text), [])

    def test_the_files_of_this_ticket_hold_no_name(self):
        for rel in ("tools/ffhs_copy.py", "tools/test_ffhs_copy.py", "tools/submission_check.py", "ABGRENZUNG.md"):
            path = fc.REPO / rel
            if path.exists():
                self.assertEqual(fc.course_lines(path.read_text(encoding="utf-8")), [], rel)
                self.assertFalse(fc.names_course(rel), rel)


class Reading(Case):
    """One reading of the files for all rules: encodings, archives, notebooks, PDF pages."""

    KEY = f"aws_access_key_id = {AWS_SHAPE}\n"

    def found(self, files: dict[str, str | bytes], name: str = "copy") -> list[fc.Finding]:
        copy = self.folder({**files, ".gitleaks.toml": GITLEAKS_TOML}, name)
        return [*fc.rule_course_name(copy, self.programs), *fc.rule_container_tools(copy, self.programs), *fc.rule_secret_scan(copy, self.programs)]

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_utf16_is_text_with_and_without_a_byte_order_mark(self):
        text = f"eine Zeile f\u00fcr \u201edas\u201c\n{LONG}\n{WORD}\n{self.KEY}"
        for name, encoding in (("bom", "utf-16"), ("le", "utf-16-le"), ("be", "utf-16-be")):
            with self.subTest(name):
                self.assertEqual(fc.decode(text.encode(encoding)), text)
                findings = self.found({"a.txt": text.encode(encoding)}, name)
                self.assertEqual([(f.rule, f.line) for f in findings], [("course-name", 2), ("container-tools", 3), ("secret-scan", 4)])
                self.assertFalse([str(f) for f in findings if AWS_SHAPE in str(f)])

    def test_a_binary_file_is_no_utf16_text(self):
        for data in (b"\0\x01" + b"abc" * 9, bytes(range(256)) * 4, struct.pack("<40H", *range(40)), b"\0" * 64, struct.pack("<20f", *range(20)),
                     "\u6f22\u5b57".encode("utf-16-le") * 20 + b"\0\0"):
            with self.subTest(data[:8]):
                self.assertIsNone(fc.decode(data))

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_an_archive_is_known_by_its_bytes_and_every_text_in_it_is_read(self):
        members = {"a/notes.md": f"# Notes\n{LONG}\n", "run.txt": f"{WORD} ps\n", "conf.ini": self.KEY, "u.txt": LONG.encode("utf-16-le")}
        for name in ("archive.zip", "archive.dat", "archive.md", "book.xlsx"):
            with self.subTest(name):
                findings = self.found({name: zipped(members)}, name)
                for rule, member in (("course-name", "a/notes.md"), ("container-tools", "run.txt"), ("secret-scan", "conf.ini"), ("course-name", "u.txt")):
                    self.assertFinding(findings, rule, name, 0, f"member {member}")
                self.assertFalse([str(f) for f in findings if AWS_SHAPE in str(f)])

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_a_word_split_over_two_runs_is_found(self):
        def runs(text: str, at: int) -> str:
            return f"<w:p><w:r><w:t>{text[:at]}</w:t></w:r><w:r><w:t>{text[at:]}</w:t></w:r></w:p>"

        document = "<w:document>" + runs(LONG, 6) + runs(WORD, 3) + runs(self.KEY.strip(), 30) + "</w:document>"
        findings = self.found({"report.docx": zipped({"word/document.xml": document})})
        self.assertEqual({f.rule for f in findings if "word/document.xml" in f.message}, {"course-name", "container-tools", "secret-scan"})
        cells = "<sst><si><t>AI-" + "as" + "sisted</t></si><si><t>soft" + "ware course</t></si></sst>"  # two cells, one after the other
        self.assertFinding(self.found({"book.xlsx": zipped({"xl/sharedStrings.xml": cells})}, "cells"), "course-name", "book.xlsx", 0, "sharedStrings.xml")
        self.assertEqual(self.found({"book.xlsx": zipped({"xl/a.xml": "<t>a harbour</t>", "xl/b.bin": b"\0\x01\x02", "xl/c/": ""})}, "plain"), [])

    def test_an_archive_that_cannot_be_read_fails(self):
        plain = zipped({"a.txt": "plain\n"})
        damaged = bytearray(zipped({"a.txt": "plain text " * 50}))
        damaged[40:50] = b"\xff" * 10
        archives = {
            "encrypted.zip": zipped({"a.txt": "plain\n"}, encrypted=True), "nested.zip": zipped({"inner.dat": plain}), "damaged.zip": bytes(damaged),
            "cut.zip": plain[:30], "no.xlsx": b"no archive", "a.gz": gzip.compress(b"plain"), "b.log": bz2.compress(b"plain"), "c.xz": lzma.compress(b"plain"),
            "d.7z": b"7z\xbc\xaf\x27\x1c\0\4" + b"\0" * 24, "e.tar": tarred("a.txt", b"plain"), "f.tgz": gzip.compress(tarred("a.txt", b"plain")),
            "g.zip": zipped({"inner.txt": gzip.compress(b"plain")}), "h.dat": zipped({"inner.bin": tarred("a.txt", b"plain")})}
        findings = fc.rule_course_name(self.folder({**archives, "plain.zip": plain}), self.programs)
        self.assertEqual({f.path for f in findings}, set(archives))
        self.assertFalse([f.message for f in findings if "not searched" not in f.message])

    def test_an_archive_that_ends_in_a_zip_is_known_by_its_first_bytes(self):
        inner = zipped({"test.txt": "plain\n"})
        self.assertEqual(fc.archive_format(tarred("a.zip", inner)), "tar")
        self.assertEqual(fc.archive_format(gzip.compress(b"plain") + inner), "gzip")
        self.assertEqual(fc.archive_format(b"a text before it\n" + inner), "ZIP")
        self.assertFinding(fc.rule_course_name(self.folder({"a.tar": tarred("a.zip", inner)}), self.programs), "course-name", "a.tar", 0, "tar; not searched")

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_a_notebook_and_a_pdf_in_an_archive_are_read_like_the_files(self):
        notebook = '{"cells": [{"cell_type": "code", "source": ["ONE", "TWO"], "outputs": []}, {"cell_type": "code", "source": ["KEY1", "KEY2"]}]}'
        for old, new in (("ONE", LONG[:6]), ("TWO", LONG[6:]), ("KEY1", self.KEY[:29]), ("KEY2", self.KEY[29:].strip())):
            notebook = notebook.replace(old, new)
        pdf = fake_pdf(f"a page\f{self.KEY}", shot("a page"), shot(WORD))
        findings = self.found({"a.zip": zipped({"x/n.ipynb": notebook, "p.pdf": pdf})})
        self.assertEqual({(f.rule, f.message) for f in findings}, {
            ("course-name", "member x/n.ipynb: cell 1 names the earlier course"), ("secret-scan", "member x/n.ipynb: cell 2: gitleaks rule aws-access-token"),
            ("secret-scan", "member p.pdf: page 2: gitleaks rule aws-access-token"), ("container-tools", "the member p.pdf: page 2 shows the word")})
        plain = zipped({"report.pdf": fake_pdf("hello", shot("hello")), "n.ipynb": '{"cells": []}'})
        self.assertEqual(self.found({"plain.zip": plain}, "plain"), [])

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_a_key_that_only_the_decoded_view_shows_fails_with_file_and_place(self):
        cell = '{"cells": [{"cell_type": "markdown", "source": ["ok"]}, {"cell_type": "code", "source": ["aws_access_key_id = KEY1", "KEY2"], "outputs": []}]}'
        findings = self.found({
            "n.ipynb": cell.replace("KEY1", AWS_SHAPE[:9]).replace("KEY2", AWS_SHAPE[9:]), "slides.pdf": fake_pdf(f"a page\f\n{self.KEY}", shot("a page")),
            "book.xlsx": zipped({"xl/sharedStrings.xml": f"<sst><t>{self.KEY}</t></sst>"}), "plain.txt": "nothing\n"})
        self.assertEqual({(f.path, f.line, f.message) for f in findings}, {
            ("n.ipynb", 0, "cell 2: gitleaks rule aws-access-token"), ("slides.pdf", 0, "page 2: gitleaks rule aws-access-token"),
            ("book.xlsx", 0, "member xl/sharedStrings.xml: gitleaks rule aws-access-token")})

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_the_decoded_views_are_scanned_with_the_repositorys_configuration(self):
        line = '"comparison_' + 'key": "' + "0123456789abcdef" * 4 + '",\n'
        self.assertEqual(self.found({"a.txt": ("{\n" + line + "}\n").encode("utf-16")}), [])
        other = line.replace("comparison_", "service_api_")
        self.assertFinding(self.found({"a.txt": ("{\n" + other + "}\n").encode("utf-16")}, "other"), "secret-scan", "a.txt", 2, "generic-api-key")

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_the_decoded_views_never_stay_on_the_disk(self):
        scratch, run = self.tmp / "scratch", subprocess.run
        scratch.mkdir()
        copy = self.folder({"a.txt": self.KEY.encode("utf-16"), ".gitleaks.toml": GITLEAKS_TOML})
        written = []

        def stopped(args, *rest, **options):
            if args[0] == GITLEAKS and Path(options["cwd"]) != copy.root:
                written.extend(p.read_text() for p in Path(options["cwd"]).rglob("*") if p.is_file())
                raise subprocess.TimeoutExpired(args, 1)
            return run(args, *rest, **options)

        with mock.patch.object(tempfile, "tempdir", str(scratch)):
            self.assertFinding(fc.rule_secret_scan(copy, self.programs), "secret-scan", "a.txt", 1)
            self.assertEqual(list(scratch.iterdir()), [])
            with mock.patch.object(subprocess, "run", stopped), contextlib.suppress(subprocess.TimeoutExpired):
                fc.rule_secret_scan(copy, self.programs)
        self.assertEqual(written, [self.KEY])
        self.assertEqual(list(scratch.iterdir()), [])


class Links(Case):
    HOME = "https://github.com/erhanuenlue/tarifhub/"

    def test_a_reference_passes_and_is_listed_with_file_line_and_count(self):
        references = ("issues/2", "pull/1", "pull/1/files", "actions/runs/123", "commit/c9f1f913", "compare/530f850...main", "compare/main...feature/copy-rules")
        copy = self.folder({"README.md": "see\n" + " ".join(f"[x]({self.HOME}{r})" for r in references) + "\n"})
        self.assertEqual(fc.rule_links(copy, self.notes), [])
        self.assertEqual(self.notes[fc.REFERENCES], ["README.md:2: 7"])

    def test_a_link_to_a_file_or_page_beside_a_reference_still_fails(self):
        for page, message in (("blob/main/docs/x.md", "docs/x.md is not in the copy"), ("tree/main/docs", "docs is not in the copy"),
                              ("raw/main/docs/x.png", "docs/x.png is not in the copy"), ("issues", "no counterpart can be"),
                              ("commits/main", "no counterpart can be"), ("wiki/Start", "no counterpart can be"),
                              ("blob/main/issues/2", "issues/2 is not in the copy")):
            with self.subTest(page):
                copy = self.folder({"README.md": f"[a]({self.HOME}pull/1) [b]({self.HOME}{page})\n"}, page.replace("/", "-"))
                findings = fc.rule_links(copy, self.notes)
                self.assertFinding(findings, "links", "README.md", 1, message)
                self.assertEqual(len(findings), 1)
        other = self.folder({"README.md": "[x](https://github.com/erhanuenlue/other/pull/1)\n"}, "other")
        self.assertFinding(fc.rule_links(other, self.notes), "links", "README.md", 1, "another repository")

    def test_a_counterpart_missing_from_the_copy_fails(self):
        copy = self.folder({"README.md": "https://github.com/erhanuenlue/tarifhub/blob/main/docs/x.md\n"})
        self.assertFinding(fc.rule_links(copy, self.notes), "links", "README.md", 1, "docs/x.md is not in the copy")

    def test_a_counterpart_must_be_reached_by_a_relative_link(self):
        bare = self.folder({"README.md": "https://github.com/erhanuenlue/tarifhub/blob/main/docs/a.md\n", "docs/a.md": "a\n"})
        self.assertFinding(fc.rule_links(bare, self.notes), "links", "README.md", 1, "no relative link")
        linked = self.folder({
            "README.md": "[a](docs/a.md), also on [GitHub](https://github.com/erhanuenlue/tarifhub/blob/main/docs/a.md)\n",
            "docs/a.md": "a\n",
        }, "linked")
        self.assertEqual(fc.rule_links(linked, self.notes), [])

    def test_a_pages_link_maps_to_the_documentation_source(self):
        files = {"docs/arc42/01-intro.md": "x\n", "docs/index.md": "i\n"}
        bare = self.folder({**files, "README.md": "https://erhanuenlue.github.io/tarifhub/arc42/01-intro/\n"})
        self.assertFinding(fc.rule_links(bare, self.notes), "links", "README.md", 1, "docs/arc42/01-intro.md")
        linked = self.folder({**files, "README.md": "[intro](docs/arc42/01-intro.md) https://erhanuenlue.github.io/tarifhub/arc42/01-intro/\n"}, "l")
        self.assertEqual(fc.rule_links(linked, self.notes), [])

    def test_a_reference_to_another_project_is_not_checked(self):
        copy = self.folder({"README.md": "[skills](https://github.com/mattpocock/skills) https://github.com/sponsors/x\n"})
        self.assertEqual(fc.rule_links(copy, self.notes), [])

    def test_a_document_of_another_project_has_no_counterpart(self):
        copy = self.folder({"README.md": "x\n[r](https://github.com/mattpocock/skills/blob/main/README.md)\n"})
        self.assertFinding(fc.rule_links(copy, self.notes), "links", "README.md", 2, "a document of another project")

    def test_an_absolute_link_does_not_reach_the_counterpart(self):
        copy = self.folder({"README.md": "[a](/docs/a.md) https://github.com/erhanuenlue/tarifhub/blob/main/docs/a.md\n", "docs/a.md": "a\n"})
        findings = fc.rule_links(copy, self.notes)
        self.assertFinding(findings, "links", "README.md", 1, "absolute link /docs/a.md")
        self.assertFinding(findings, "links", "README.md", 1, "no relative link")

    def test_a_github_address_in_a_code_example_is_no_link(self):
        copy = self.folder({"README.md": "```bash\ncurl https://github.com/erhanuenlue/tarifhub/blob/main/x.sh\n```\n`https://github.com/erhanuenlue/tarifhub/wiki`\n"})
        self.assertEqual(fc.rule_links(copy, self.notes), [])

    def test_a_dead_relative_link_fails_and_code_is_ignored(self):
        copy = self.folder({"docs/a.md": "x\n[b](b.md#top) [up](../../out.md)\n```\n[c](c.md)\n```\n`[d](d.md)`\n"})
        findings = fc.rule_links(copy, self.notes)
        self.assertFinding(findings, "links", "docs/a.md", 2, "b.md#top does not resolve")
        self.assertFinding(findings, "links", "docs/a.md", 2, "leaves the copy")
        self.assertEqual(len(findings), 2)

    PAGE = "# Record\n\n" + "The run is described here in full. " * 20 + "\n\n[code](../code/run.py) [gone](../gone.md)\n"

    def twins(self, copied: str, name: str, original: str = "") -> list:
        original = original or self.PAGE.replace(" [gone](../gone.md)", "")
        return fc.rule_links(self.folder({"docs/page.md": original, "code/run.py": "x\n", "notebook/data/run/page.md": copied}, name), self.notes)

    def test_a_dead_link_in_a_byte_copy_passes_where_the_original_resolves_it(self):
        original = self.PAGE.replace(" [gone](../gone.md)", "")
        self.assertEqual(self.twins(original, "same"), [])
        self.assertEqual(self.notes[fc.LINKS_OF_COPIES], ["notebook/data/run/page.md:5: ../code/run.py, as in docs/page.md"])

    def test_a_copy_that_differs_by_one_character_is_no_byte_copy(self):
        findings = self.twins(self.PAGE.replace(" [gone](../gone.md)", "").replace("Record", "Records"), "changed")
        self.assertEqual([(f.path, f.line) for f in findings], [("notebook/data/run/page.md", 5)])
        self.assertNotIn(fc.LINKS_OF_COPIES, self.notes)

    def test_a_link_that_is_dead_in_the_original_too_stays_a_finding_in_both(self):
        findings = self.twins(self.PAGE, "dead", self.PAGE)
        self.assertEqual([(f.path, "gone.md" in f.message) for f in findings], [("docs/page.md", True), ("notebook/data/run/page.md", True)])
        self.assertEqual(len(self.notes[fc.LINKS_OF_COPIES]), 1)

    def test_the_export_never_rewrites_a_link(self):
        readme = "# x\n[#1](https://github.com/erhanuenlue/tarifhub/pull/1) [b](b.md)\n"
        repo, _ = make_repo(self.tmp, {"README.md": readme})
        out = self.tmp / "out"
        out.mkdir()
        fc.export(repo, "HEAD", out)
        self.assertEqual((out / "README.md").read_text(), readme)


class Architecture(Case):
    NAV = "site_name: x\nnav:\n  - Intro: arc/01.md\n  - Part:\n      - \"ADR-1 · a: b (docs/x.md)\": adr/1.md\n  # - Old: arc/old.md\n  - arc/02.md\ntheme:\n  - no.md\n"

    def test_the_pages_are_what_the_nav_lists(self):
        self.assertEqual(fc.nav_pages(self.NAV), [(3, "docs/arc/01.md"), (5, "docs/adr/1.md"), (7, "docs/arc/02.md")])
        self.assertEqual(fc.nav_pages("nav: [index.md, {A: b.md}]\n"), [(1, "docs/index.md"), (1, "docs/b.md")])
        self.assertEqual(fc.nav_pages("nav:\n  - \"Part #1\": a.md  # first\n  - 'No #2': b.md\n"), [(2, "docs/a.md"), (3, "docs/b.md")])

    def test_a_page_of_the_nav_missing_from_the_copy_fails(self):
        copy = self.folder({"docs/mkdocs.yml": self.NAV, "docs/arc/01.md": "x\n", "docs/adr/1.md": "x\n"})
        self.assertEqual(fc.rule_architecture(copy), [fc.Finding("architecture", "docs/mkdocs.yml", 7, "the page docs/arc/02.md of the nav is not in the copy")])

    def test_a_missing_page_list_or_an_empty_nav_fails(self):
        self.assertFinding(fc.rule_architecture(self.folder({"README.md": "x\n"})), "architecture", "docs/mkdocs.yml", 0, "not in the copy")
        for name, config in (("none", "site_name: x\n"), ("empty", "nav:\ntheme: x\n")):
            self.assertFinding(fc.rule_architecture(self.folder({"docs/mkdocs.yml": config}, name)), "architecture", "docs/mkdocs.yml", 0, "lists no page")


class ContainerTools(Case):
    def lines(self, files: dict[str, str | bytes], name: str = "copy") -> list[tuple[str, int]]:
        return [(f.path, f.line) for f in fc.rule_container_tools(self.folder(files, name), self.programs)]

    def test_the_word_fails_in_every_sentence(self):
        text = "\n".join([
            "# Start",
            f"Run `{WORD.lower()} {STACK.lower()} up` to start.",
            "The project runs natively.",
            f"The project runs without {WORD}.",
            f"NO {WORD.upper()} HERE",
            f"On 13 Dec 2026 the {WORD} files were removed.",
            f"The {WORD}file and the un{WORD.lower()}ised service.",
            "Pod" + "man works too.",
        ])
        self.assertEqual(self.lines({"docs/a.md": text}), [("docs/a.md", n) for n in (2, 4, 5, 6, 7, 8)])

    def test_the_word_fails_in_code_configuration_and_records(self):
        word = WORD.lower()
        files = {
            "a.py": f"x = 1  # as in {word}\n", "b.ts": f"// {word}\n", "c.sql": f"-- {word}\n", "d.sh": f"# {word}\n",
            "e.yml": f"# {word}\n", "f.json": f'{{"image": "{word}.io/x"}}\n', "g.jinja": f"{{# {word} #}}\n", "Makefile": f"up:\n\t{word} ps\n",
            "docs/mkdocs.yml": f"nav:\n  - Images with {WORD}: x.md\n", "LICENSE": f"{word}\n",
            "utf16.txt": f"the {WORD} file".encode("utf-16"), "latin1.txt": f"f\u00fcr {WORD}".encode("latin-1"), "x.bin": b"\0\x01" + word.encode(),
        }
        self.assertEqual({path for path, _ in self.lines(files)}, set(files))

    def test_the_word_fails_in_a_file_or_folder_name(self):
        files = {f"deploy/{WORD}file": "x\n", f"docs/{WORD.lower()}-notes/a.md": "x\n", f"docs/img/{STACK.lower()}-ps.txt": "x\n", "docs/b.md": "x\n"}
        self.assertEqual(self.lines(files), [(path, 0) for path in sorted(files) if path != "docs/b.md"])

    def test_the_word_fails_in_a_notebook_a_picture_and_a_pdf(self):
        cells = '{"cells": [\n{"cell_type": "code", "source": ["run(\'WORD\')"],\n"outputs": [{"text": ["WORD ps"]}]}]}'.replace("WORD", WORD)
        svg = f'<svg xmlns="http://www.w3.org/2000/svg"><text x="1">Dock</text></svg><!-- {WORD} -->'
        self.assertEqual(self.lines({"n.ipynb": cells}), [("n.ipynb", 2), ("n.ipynb", 3)])
        found = fc.rule_container_tools(self.folder({
            "a.png": shot(f"the {WORD} image"), "b.svg": svg, "c.pdf": fake_pdf(f"a page\f with {WORD}"),
            "d.pdf": fake_pdf("a page", shot(f"{WORD} on a slide")), "e.pdf": fake_pdf("Dock-\n   er files"), "f.png": shot("a harbour"),
        }, "pictures"), self.programs)
        for path, line, message in (("a.png", 0, "the image shows"), ("b.svg", 1, "text"), ("c.pdf", 0, "page 2"), ("d.pdf", 0, "page 1 shows"), ("e.pdf", 0, "page 1")):
            self.assertFinding(found, "container-tools", path, line, message)
        self.assertFalse([f for f in found if f.path == "f.png"])

    def test_the_line_on_a_pdf_page_is_named(self):
        found = fc.rule_container_tools(self.folder({"a.pdf": fake_pdf(f"one\ntwo {WORD}\nthree Dock-\n  er files\nfive {WORD}")}), self.programs)
        self.assertEqual([f.message for f in found if "page" in f.message], [f"page 1, line {n} has the word" for n in (2, 3, 5)])

    def test_a_picture_attached_to_or_embedded_in_a_notebook_cell_is_read(self):
        picture = base64.b64encode(shot(WORD)).decode()
        attached = '{"cells": [{"cell_type": "markdown", "source": ["![p](attachment:p.png)"], "attachments": {"p.png": {"image/png": "PICTURE"}}}]}'
        embedded = '{"cells": [{"cell_type": "code", "source": [], "outputs": [{"data": {"text/html": ["<img src=\\"data:image/png;base64,", "PICTURE\\">"]}}]}]}'
        for name, notebook in (("attached", attached), ("embedded", embedded)):
            with self.subTest(name):
                found = fc.rule_container_tools(self.folder({"n.ipynb": notebook.replace("PICTURE", picture)}, name), self.programs)
                self.assertFinding(found, "container-tools", "n.ipynb", 0, "of cell 1 shows")

    def test_the_related_words_fail_as_words_of_their_own(self):
        lower = STACK.lower()
        for word in ("He" + "lm", "he" + "lm", "k3" + "d", "K8" + "s", "Kuber" + "netes", "kube" + "ctl", STACK, f"TARIFHUB_{STACK.upper()}_URL",
                     f"{lower}.yaml", f"{lower}.override.yml", f"{lower} files", f"{lower}-up", f"in-{lower}", f"a {lower} profile", f"via {lower}"):
            with self.subTest(word):
                self.assertEqual(fc.tool_hits(f"It ran on {word}, then.\n") != [], True)

    def test_the_verb_the_container_and_longer_words_pass(self):
        for text in ("The digit controls compose the cell; it is composed of parts, recomposed and decomposed.", "to compose an answer",
                     "a container holds water", "overwhelming Wilhelm", "Helminthen, Antihelmintika", "compose_answer(x)", "They re-compose the page.",
                     "We compose file names from the date.", "They compose up to ten messages.", "Use it to compose files."):
            with self.subTest(text):
                self.assertEqual(fc.tool_hits(text), [])

    def test_encoded_data_spells_words_by_chance(self):
        noise = base64.b64encode(bytes(range(7, 250, 3))).decode()
        for word in (WORD.lower(), "/k3" + "d+", "+K8" + "s/"):
            for text in (f'"integrity": "sha512-{noise[:44]}{word}{noise[44:80]}=="', f"data:image/png;base64,{'iVBOR'}{word}w0KG"):
                with self.subTest(text):
                    self.assertEqual(fc.tool_hits(text), [])
        path = f"/usr/local/share/{WORD.lower()}/configuration/settings/production/environment/values/defaults/region/zone/site"
        digest = "3f2a9b1c4d5e6f708192a3b4c5d6e7f8" * 2
        for real in (path, f"/var/lib/{WORD.lower()}/containers/{digest}/{digest}", f"lib/{WORD}files/{digest}",
                     f"lib/{WORD}Files/{digest}", "lib/He" + f"lm/{digest}", "lib/k3" + f"d/{digest}"):
            with self.subTest(real):
                self.assertEqual(len(fc.tool_hits(real)), 1)

    def test_a_finding_carries_origin_and_kind_and_never_the_text(self):
        files = {"docs/new.md": f"secret plan with {WORD}\n", "db/old.sql": f"-- {WORD}\n", "db/changed.sql": f"-- {WORD} 2\n", "docs/p.png": shot(WORD)}
        copy = self.folder(files)
        copy._base = {"db/old.sql": run_git(fc.REPO, "hash-object", str(copy.root / "db/old.sql")), "db/changed.sql": "0" * 40}
        found = fc.rule_container_tools(copy, self.programs)
        self.assertEqual({f.path: f.group for f in found}, {
            "docs/new.md": "project work: document", "docs/p.png": "project work: picture",
            "db/changed.sql": "inherited, changed since: code or configuration", "db/old.sql": "inherited, unchanged: code or configuration"})
        report = fc.render(found, self.notes, [])
        self.assertNotIn("secret plan", report)
        self.assertLess(report.index("project work: document: 1 in 1 files"), report.index("inherited, unchanged: code"))

    def test_the_files_of_the_tool_pass_their_own_rule(self):
        for rel in ("tools/ffhs_copy.py", "tools/test_ffhs_copy.py", "tools/submission_check.py", "ABGRENZUNG.md"):
            path = fc.REPO / rel
            if path.exists():
                text = path.read_text(encoding="utf-8")
                self.assertEqual([text.count("\n", 0, at) + 1 for at in fc.tool_hits(text)], [], rel)
                self.assertEqual(fc.tool_hits(rel), [], rel)


class InheritedDocs(Case):
    LINES = tuple(f"Sentence number {n} of the chapter says something of its own about part {n * 7}." for n in range(20))
    PAGE = "# Chapter\n\n" + "\n\n".join(LINES) + "\n"
    NEW = "# New\n\n" + "\n\n".join(f"The project adds step {n}, which no older page describes in any way." for n in range(20)) + "\n"

    def run_rule(self, files: dict[str, str | bytes], base: dict[str, str | bytes]) -> list:
        repo, first = make_repo(self.tmp, files, base=base)
        out = self.tmp / "out"
        out.mkdir()
        with mock.patch.object(fc, "BASE", first):
            fc.export(repo, "HEAD", out)
            return fc.rule_inherited_docs(fc.Copy.load(out, repo, run_git(repo, "rev-parse", "HEAD")), self.notes)

    def test_an_unchanged_and_a_touched_page_fail_and_a_rewritten_one_passes(self):
        lines = list(self.LINES)
        lines[3:6] = ["Three lines are new here."] * 3
        rewritten = "# Chapter\n\n" + "\n\n".join(self.LINES[:8]) + "\n\n" + self.NEW
        found = self.run_rule({"docs/touched.md": "\n".join(lines), "docs/rewritten.md": rewritten},
                              {f"docs/{name}.md": self.PAGE for name in ("same", "touched", "rewritten")})
        self.assertEqual([f.path for f in found], ["docs/same.md", "docs/touched.md"])
        self.assertFinding(found, "inherited-docs", "docs/same.md", 0, "21 of 21 lines stand in docs/same.md")
        self.assertFinding(found, "inherited-docs", "docs/touched.md", 0, "17 of 20 lines")
        self.assertEqual(self.notes[fc.INHERITED_PAGES], [f"docs/rewritten.md: 9 of 30 lines stand in docs/rewritten.md at {self.base_name()}"])

    def base_name(self) -> str:
        return run_git(self.tmp / "repo", "rev-list", "--max-parents=0", "HEAD")

    def test_a_renamed_and_a_copied_page_fail(self):
        repo_base = {"docs/arc/01.md": self.PAGE, "docs/arc/02.md": self.PAGE.replace("chapter", "part")}
        repo, first = make_repo(self.tmp, {"docs/new/copied.md": self.PAGE}, base=repo_base)
        run_git(repo, "mv", "docs/arc/02.md", "docs/new/renamed.md")
        run_git(repo, "commit", "-q", "-m", "rename")
        with mock.patch.object(fc, "BASE", first):
            found = fc.rule_inherited_docs(fc.Copy.load(repo, repo, run_git(repo, "rev-parse", "HEAD")), self.notes)
        self.assertFinding(found, "inherited-docs", "docs/new/copied.md", 0, "stand in docs/arc/01.md")
        self.assertFinding(found, "inherited-docs", "docs/new/renamed.md", 0, "stand in docs/arc/02.md")

    def test_an_edit_that_rewrites_nothing_does_not_pass(self):
        chapters = {f"docs/arc/{c}.md": self.PAGE.replace("chapter", f"chapter {c}") for c in "abcd"}
        words = " ".join(self.LINES).split(" ")
        found = self.run_rule({
            "docs/x/joined.md": "\n".join(chapters.values()),  # four pages in one
            "docs/x/part.md": "\n".join(chapters["docs/arc/a.md"].split("\n")[:12]),  # a quarter of one page
            "docs/x/indented.md": "\n\n\n".join(f"> - **{line}**" for line in self.LINES),
            "docs/arc/e.md": "\n".join(" ".join(words[i : i + 17]) for i in range(0, len(words), 17)),  # another line width
            "docs/arc/f.md": "# Chapter\n" + "\n".join(" ".join(words[i : i + 5]) for i in range(0, len(words), 5)),  # five words a line
            "docs/arc/g.md": self.PAGE.replace("\n\n", "\n\n<br>\n<div class='x'>\n</div>\n\n"),  # padded with markup
            "elsewhere/moved.md": chapters["docs/arc/b.md"],
        }, {**chapters, **{f"docs/arc/{c}.md": self.PAGE for c in "efg"}})
        self.assertLessEqual({"docs/x/joined.md", "docs/x/part.md", "docs/x/indented.md", "docs/arc/e.md", "docs/arc/f.md", "docs/arc/g.md", "elsewhere/moved.md"},
                             {f.path for f in found})

    def test_a_base_page_whose_sentences_carry_list_numbers_is_no_new_page(self):
        marks = {"dot": "{n}. ", "bracket": "{n}) ", "section": "3.{n} ", "bold": "**{n}.** ", "nested": "- {n}.{n}. ", "own-line": "{n}.\n"}
        pages = {f"docs/{name}.md": "# 1. Chapter\n\n" + "\n\n".join(mark.format(n=n) + line for n, line in enumerate(self.LINES, 1)) for name, mark in marks.items()}
        found = self.run_rule(pages, {f"docs/{name}.md": self.PAGE for name in marks})
        self.assertEqual([(f.path, f.message.split(" lines")[0]) for f in found], [(path, "a page of the inherited base: 21 of 21") for path in sorted(pages)])

    def test_a_number_that_marks_no_list_stays_a_word(self):
        self.assertEqual(fc.page_lines("2026 was a year\n3 files\n3.x\n(3) three\n"), ["2026 was a year", "3 files", "3.x", "(3) three"])

    def test_a_heading_shared_with_a_base_page_proves_no_origin(self):
        self.assertEqual([f.path for f in self.run_rule({"docs/new.md": "# Chapter\n\nThis is new.\n"}, {"docs/old.md": self.PAGE})], ["docs/old.md"])

    def test_a_new_page_and_the_page_list_pass(self):
        found = self.run_rule({"docs/new.md": self.NEW}, {"docs/old.md": self.PAGE, "docs/mkdocs.yml": "nav:\n", "services/x/README.md": self.PAGE})
        self.assertEqual([f.path for f in found], ["docs/old.md"])

    def test_a_picture_stays_only_where_a_kept_page_or_code_uses_it(self):
        pictures = {f"docs/img/{name}.png": f"picture {name}".encode() * 40 for name in ("shown", "alone", "refused", "code", "site", "old")}
        found = self.run_rule(
            {"docs/new.md": self.NEW + "![a](img/shown.png)\n", "apps/x/theme.ts": "// mirrors docs/img/code.png\n",
             "docs/mkdocs.yml": "logo: img/site.png\nnav:\n", "docs/img/moved.png": pictures["docs/img/old.png"]},
            {**pictures, "docs/old.md": self.PAGE + "![a](img/refused.png)\n", "docs/s.css": "body {}\n"})
        self.assertEqual({f.path for f in found if f.group != "pages"},
                         {"docs/img/alone.png", "docs/img/refused.png", "docs/img/old.png", "docs/img/moved.png", "docs/s.css"})
        self.assertFinding(found, "inherited-docs", "docs/img/moved.png", 0, "stems from docs/img/old.png")

    def test_a_picture_inside_a_link_is_shown(self):
        found = self.run_rule({"docs/new.md": self.NEW + "[![a](img/a.png)](img/b.svg)\n"}, {"docs/img/a.png": "a" * 90, "docs/img/b.svg": "b" * 90})
        self.assertEqual(found, [])

    def test_away_from_the_repository_the_check_refuses(self):
        write(self.tmp / "copy", CLEAN)
        repo, _ = make_repo(self.tmp, {"a.txt": "a\n"})
        for where in (self.tmp / "copy", repo):  # no repository, and one without the base
            with self.subTest(where.name), mock.patch("sys.stderr", io.StringIO()):
                self.assertEqual(fc.main(["--repo", str(where), "check", "--dir", str(self.tmp / "copy"), "--commit", "HEAD"]), 2)


class FileView(Case):
    def view(self, page: str, name: str = "copy", readme: str = "[p](docs/p.md)\n", **more: str) -> list:
        files = {"README.md": readme, "docs/mkdocs.yml": "nav:\n  - P: p.md\n", "docs/p.md": page, **{k.replace("__", "/") + ".md": v for k, v in more.items()}}
        return fc.rule_file_view(self.folder(files, name), self.notes)

    def test_site_only_syntax_fails_with_its_line(self):
        for name, line in (("admonition", '!!! note "Title"'), ("details", "???+ warning"), ("image", "![a](a.png){ width=60% }"),
                           ("link", "[a](b.md){: .button }"), ("own-line", "{: .center }"), ("html", '<div class="x" markdown>'),
                           ("html-value", '<details markdown="1">'), ("page", "[a](../x/page.html#top)")):
            with self.subTest(name):
                findings = self.view(f"# P\n\n{line}\n", name)
                self.assertEqual([(f.path, f.line) for f in findings], [("docs/p.md", 3)])

    def test_the_same_in_code_and_ordinary_braces_pass(self):
        page = "# P\n\n```\n!!! note\n![a](a.png){ width=60% }\n```\n\nThe path `[a](b){x=1}` and {braces} and [a](b.md) {see}. Wow!!!\n"
        self.assertEqual(self.view(page), [])
        for name, code in (("span", "Show `this\n<a markdown=\"1\">\nexample` in text."), ("double", "``a ` b [a](b){ .c }`` text"),
                           ("list", "- item\n\n    ```\n    !!! note\n    ```\n"), ("value", '<div title="some markdown example">')):
            with self.subTest(name):
                self.assertEqual(self.view(f"# P\n\n{code}\n", name), [])
        self.assertFinding(self.view('# P\n\n<div class="x"\n markdown="1">\n', "two-lines"), "file-view", "docs/p.md", 3, "HTML with a markdown attribute")
        self.assertFinding(self.view("# P\n\na ` b\n\n!!! note\n\nc ` d\n", "paragraphs"), "file-view", "docs/p.md", 5)

    def test_a_page_no_link_leads_to_fails_and_a_chain_or_folder_link_reaches_it(self):
        found = self.view("x\n", readme="[site](docs/mkdocs.yml)\n")
        self.assertFinding(found, "file-view", "docs/p.md", 0, "no chain of relative links")
        for name, readme in (("definition", "[p]: docs/p.md\n"), ("picture", "![p](docs/p.md)\n")):
            self.assertFinding(self.view("x\n", name, readme), "file-view", "docs/p.md", 0, "no chain of relative links")
        self.assertEqual(self.view("x\n", "reference", "The [page][p].\n\n[p]: docs/p.md\n"), [])
        self.assertEqual(self.view("x\n", "around-a-picture", "[![P](p.png)](docs/p.md)\n"), [])
        self.assertEqual(self.view("x\n", "chain", "[a](a.md)\n", a="[p](docs/p.md)\n"), [])
        self.assertEqual(self.view("x\n", "folder", "[docs](docs/)\n", docs__index="[p](p.md)\n"), [])

    def test_other_markdown_files_are_listed_and_do_not_refuse(self):
        self.assertEqual(self.view("x\n", docs__record="a\n!!! note\n"), [])
        self.assertEqual(self.notes[fc.SITE_SYNTAX_ELSEWHERE], ["docs/record.md:2: an admonition or details marker"])


class Candidates(Case):
    def test_material_old_versions_and_copies_fail(self):
        copy = self.folder({
            "notes-old.md": "a\n",
            "docs/plan_backup.txt": "b\n",
            "docs/plan-v2.md": "c\n",
            "kursunterlagen/w1.pdf": b"%PDF-1.4\n",
            f"{SHORT.lower()}-harness/x.md": "d\n",
            "data/one.json": "x" * 600,
            "data/two.json": "x" * 600,
            "docs/evidence/x/rehearsal/one.json": "y" * 600,
            "docs/evidence/2026-12-20-evidence-answer/rehearsal/1.json": "z" * 600,
            "docs/evidence/2026-12-20-evidence-answer/rehearsal/2.json": "z" * 600,
            "small/a.txt": "same\n",
            "small/b.txt": "same\n",
        })
        findings = fc.rule_candidates(copy, self.notes)
        for path in ("notes-old.md", "docs/plan_backup.txt", "docs/plan-v2.md", "kursunterlagen/", f"{SHORT.lower()}-harness/", "data/one.json"):
            self.assertFinding(findings, "candidates", path)
        self.assertFalse([f for f in findings if f.path.startswith(("docs/evidence/", "small/"))])

    def test_a_version_mark_stays_while_another_file_uses_it(self):
        used = {"t/judge_v2.py": "x = 1\n", "t/run.py": "from judge_v2 import x\n", "t/v1/rules-v3.md": "r\n", "t/v1/readme.md": "[r](rules-v3.md)\n",
                "docs/a-v1/data.json": "{}\n", "docs/a.md": "see `docs/a-v1/data.json`\n"}
        self.assertEqual(fc.rule_candidates(self.folder(used), self.notes), [])
        self.assertIn("t/judge_v2.py: named by t/run.py", self.notes[fc.IN_USE])
        alone = {"t/judge_v2.py": "import judge_v2\n", "t/run.py": "judge_v20 = my_judge_v2 = 1\n", "docs/b-v1/x.md": "b-v1\n",
                 "ABGRENZUNG.md": "`t/judge_v2.py` docs/b-v1\n"}
        findings = fc.rule_candidates(self.folder(alone, "alone"), self.notes)
        self.assertEqual([f.path for f in findings], ["docs/b-v1/", "t/judge_v2.py"])
        self.assertFinding(findings, "candidates", "t/judge_v2.py", 0, "no file of the copy names it")

    def test_a_use_belongs_to_the_file_it_leads_to(self):
        same = "x" * 600
        copy = self.folder({"a/image.png": same, "b/image.png": same, "b/p.md": "![one](../a/image.png)\n",
                            "a/judge_v2.py": "x = 1\n", "b/judge_v2.py": "y = 1\n", "run.py": "from a.judge_v2 import x\n"})
        self.assertEqual([f.path for f in fc.rule_candidates(copy, self.notes)], ["b/judge_v2.py", "b/image.png"])

    def test_a_version_mark_inside_a_used_folder_needs_its_own_use(self):
        copy = self.folder({"docs/a-v1/data-v2.json": "{}\n", "docs/a-v1/data-v3.json": "{}\n", "docs/a.md": "the folder `docs/a-v1/` and data-v3.json\n"})
        self.assertEqual([f.path for f in fc.rule_candidates(copy, self.notes)], ["docs/a-v1/data-v2.json"])

    def test_identical_files_stay_when_each_is_used_where_it_lies(self):
        same, folder = "x" * 600, "docs/evidence/2026-12-01-run"
        used = {"docs/one.png": same, "docs/two.png": same, "docs/one.md": "![a](one.png)\n", "docs/two.md": "![a](two.png)\n",
                "notebooks/z6-change-analyst/daten/one.png": same, f"{folder}/measurement/new/one.png": same,
                f"{folder}/before/a.txt": same, f"{folder}.md": "The [records](2026-12-01-run/before/) before the change.\n"}
        self.assertEqual(fc.rule_candidates(self.folder(used), self.notes), [])
        for name, change in (("unnamed", {"docs/two.md": "nothing\n"}), ("uncited", {f"{folder}.md": "The records before the change.\n"})):
            with self.subTest(name):
                findings = fc.rule_candidates(self.folder({**used, **change}, name), self.notes)
                self.assertFinding(findings, "candidates", "docs/two.png" if name == "unnamed" else f"{folder}/before/a.txt", 0, "unused copy")
                self.assertEqual(len(findings), 1)


class Readme(Case):
    def test_a_title_before_the_declaration_fails(self):
        copy = self.folder({"README.md": "# TarifHub\n\n## Tools used and third-party code\n"})
        findings = fc.rule_readme(copy)
        self.assertFinding(findings, "readme", "README.md", 1, "first heading")
        self.assertFinding(findings, "readme", "README.md", 3, "second heading")

    def test_the_declaration_then_the_structure_pass(self):
        copy = self.folder({"README.md": "Deklaration: KI-Nutzung und Fremdmaterial\n===\n\nx\n\n## Ordnerstruktur\n"})
        self.assertEqual(fc.rule_readme(copy), [])

    def test_a_structure_that_is_not_the_folders_fails(self):
        copy = self.folder({"README.md": "# Declaration of AI use and third-party material\n\n## Infrastruktur\n"})
        self.assertFinding(fc.rule_readme(copy), "readme", "README.md", 3, "second heading")

    def test_a_list_named_verzeichnis_is_not_the_folder_structure(self):
        for i, (heading, ok) in enumerate((("Inhaltsverzeichnis", False), ("Hilfsmittelverzeichnis", False), ("Verzeichnis der Hilfsmittel", False),
                                           ("Struktur des Verzeichnis", True), ("Verzeichnisstruktur", True), ("Project structure", True))):
            with self.subTest(heading):
                copy = self.folder({"README.md": f"# Declaration of AI use and third-party material\n\n## {heading}\n"}, f"r{i}")
                self.assertEqual(fc.rule_readme(copy) == [], ok)

    def test_a_missing_readme_fails(self):
        self.assertFinding(fc.rule_readme(self.folder({"docs/README.md": "x\n"})), "readme", "README.md", 0, "not at the top")


class Slides(Case):
    def test_missing_slides_fail_unless_allowed(self):
        copy = self.folder({"README.md": "x\n"})
        self.assertFinding(fc.rule_slides(copy, False), "slides", "", 0, fc.SLIDES)
        self.assertEqual(fc.rule_slides(copy, True), [])

    def test_slides_at_the_top_or_not_a_pdf_fail(self):
        copy = self.folder({fc.SLIDES: b"%PDF-1.4\n", "folien/" + fc.SLIDES: b"<html>"})
        findings = fc.rule_slides(copy, False)
        self.assertFinding(findings, "slides", fc.SLIDES, 0, "at the top")
        self.assertFinding(findings, "slides", "folien/" + fc.SLIDES, 0, "not a PDF")

    def test_slides_in_a_subfolder_pass(self):
        self.assertEqual(fc.rule_slides(self.folder({"folien/" + fc.SLIDES: b"%PDF-1.7\n"}), False), [])

    def test_the_check_of_the_slides_runs_in_the_folder(self):
        """A figure on a page that stays on GitHub: the check passes on main and fails for the reader of the copy."""
        code = """import sys
            from pathlib import Path
            there = (Path(__file__).resolve().parents[1] / "docs/evidence/left-out.md").is_file()
            print("FINDING " * (not there) + "s2: docs/evidence/left-out.md is missing")
            print("FINDING " * (not there) + "s2: not at docs/a.md:3: 'words of the page'")
            sys.exit(0 if there and sys.argv[1:] == ["--final"] else 1)
        """.replace("\n            ", "\n")
        slides = {"praesentation/" + fc.SLIDES: b"%PDF-1.7\n", fc.SLIDES_CHECK: code}
        self.assertEqual(fc.rule_slides(self.folder({**slides, "docs/evidence/left-out.md": "21.6\n"}), False), [])
        copy = self.folder(slides, "other")
        findings = fc.rule_slides(copy, False)
        self.assertEqual([f.message for f in findings], [f"run in the folder: s2: {words}" for words in ("docs/evidence/left-out.md is missing", "not at docs/a.md:3")])
        self.assertEqual({(f.rule, f.path) for f in findings}, {("slides", fc.SLIDES_CHECK)})
        self.assertEqual(sorted(p.name for p in (copy.root / "praesentation").iterdir()), sorted([fc.SLIDES, "check.py"]))

    def test_a_check_of_the_slides_that_breaks_is_a_finding(self):
        copy = self.folder({"praesentation/" + fc.SLIDES: b"%PDF-1.7\n", fc.SLIDES_CHECK: "raise SystemExit(3)\n"})
        self.assertFinding(fc.rule_slides(copy, False), "slides", fc.SLIDES_CHECK, 0, "exit 3")


class SecretScan(Case):
    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_a_key_shaped_string_fails_with_file_and_line(self):
        copy = self.folder({"conf/creds.txt": f"line one\naws_access_key_id = {AWS_SHAPE}\n", ".gitleaks.toml": GITLEAKS_TOML})
        findings = fc.rule_secret_scan(copy, self.programs)
        self.assertFinding(findings, "secret-scan", "conf/creds.txt", 2, "aws-access-token")

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_the_copys_own_gitleaksignore_is_used(self):
        copy = self.folder({"conf/creds.txt": f"line one\naws_access_key_id = {AWS_SHAPE}\n",
                            ".gitleaksignore": "conf/creds.txt:aws-access-token:2\n", ".gitleaks.toml": GITLEAKS_TOML})
        self.assertEqual(fc.rule_secret_scan(copy, self.programs), [])

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_the_repositorys_configuration_is_required_and_applied(self):
        line = '  "comparison_' + 'key": "' + "0123456789abcdef" * 4 + '",\n'
        missing = self.folder({"data/record.json": "{\n" + line + '  "n": 1\n}\n'})
        self.assertFinding(fc.rule_secret_scan(missing, self.programs), "secret-scan", ".gitleaks.toml", 0, "not in the copy")
        with_config = self.folder({"data/record.json": "{\n" + line + '  "n": 1\n}\n', ".gitleaks.toml": GITLEAKS_TOML}, "c")
        self.assertEqual(fc.rule_secret_scan(with_config, self.programs), [])

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_a_long_file_of_comparison_keys_gives_no_finding_wherever_the_scan_cuts_it(self):
        digests = [hashlib.sha256(str(n).encode()).hexdigest() for n in range(2400)]
        lines = "".join(f'  "{("comparison", "cache")[n % 2]}{KEY}": "{digest}",\n' for n, digest in enumerate(digests))
        self.assertGreater(len(lines), 200_000)
        files = {f"moved/{n}.json": " " * n + "\n" + lines for n in range(120)}
        self.assertEqual(fc.rule_secret_scan(self.folder({**files, ".gitleaks.toml": GITLEAKS_TOML}), self.programs), [])

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_the_allowlists_hide_nothing_else(self):
        digest, pair = hashlib.sha256(b"x").hexdigest(), f'"comparison{KEY}": "{hashlib.sha256(b"y").hexdigest()}"'
        controls = {
            "api.json": f'  "api{KEY}": "{digest}",\n', "secret.json": f'  "secret{KEY}": "{digest}",\n', "code.py": f'api{KEY} = "{digest}"\n',
            "short.json": f'  "comparison{KEY}": "{digest[:40]}",\n', "both.json": f'  {pair}, "api{KEY}": "{digest}",\n',
            "both-turned.json": f'  "api{KEY}": "{digest}", {pair}\n',
            "path.json": f'  "service/cache{KEY}": "{digest}",\n', "words.json": f'  "my comparison{KEY}": "{digest}"\n',  # a longer name ends in ours
            "path-cut.json": f'  "service/cache{KEY}": "{digest[:50]}', "short-cut.json": f'  "comparison{KEY}": "{digest[:40]}"',
            "other-tail.json": f'on{KEY[1:]}": "{digest}",\n', "longer-tail.json": f'token{KEY}": "{digest}",\n',  # no tail of our two names
        }
        findings = fc.rule_secret_scan(self.folder({**controls, ".gitleaks.toml": GITLEAKS_TOML}), self.programs)
        self.assertEqual({f.path for f in findings}, set(controls))

    def test_no_scan_reads_a_protected_file(self):
        copy = self.folder({".env": "VALUE=1\n", ".gitleaks.toml": GITLEAKS_TOML})
        self.assertFinding(fc.rule_secret_scan(copy, self.programs), "secret-scan", "", 0, "not run")

    def test_no_scan_reads_a_file_the_copys_gitignore_ignores(self):
        copy = self.folder({".gitignore": "*.draft\n", "notes.draft": "local\n", ".gitleaks.toml": GITLEAKS_TOML})
        programs = fc.Programs(self.programs.pdftotext, None, None, None, None)  # any program: it must not start
        self.assertFinding(fc.rule_secret_scan(copy, programs), "secret-scan", "", 0, "not run")

    def test_a_missing_scanner_fails(self):
        findings = fc.rule_secret_scan(self.folder({"a.txt": "a\n"}), fc.Programs(None, None, None, None, None))
        self.assertFinding(findings, "secret-scan", "", 0, "did not run")


class Abgrenzung(Case):
    def test_stale_or_missing_fails_and_the_written_file_passes(self):
        repo, base = make_repo(self.tmp, {"tools/x/a.py": "a\n", "docs/b.md": "b\n"})
        with mock.patch.object(fc, "BASE", base):
            out = self.tmp / "out"
            out.mkdir()
            fc.export(repo, "HEAD", out)
            self.assertFinding(fc.rule_abgrenzung(fc.Copy.load(out, repo, run_git(repo, "rev-parse", "HEAD"))), "abgrenzung", fc.ABGRENZUNG, 0, "not at the top")
            (repo / fc.ABGRENZUNG).write_text("# old\n")
            run_git(repo, "add", "-A")
            run_git(repo, "commit", "-q", "-m", "stale")
            with mock.patch("sys.stdout", io.StringIO()):
                self.assertEqual(fc.main(["--repo", str(repo), "abgrenzung", "--check"]), 1)
            fc.write_abgrenzung(repo)
            run_git(repo, "add", "-A")
            run_git(repo, "commit", "-q", "-m", "fresh")
            with mock.patch("sys.stdout", io.StringIO()):
                self.assertEqual(fc.main(["--repo", str(repo), "abgrenzung", "--check"]), 0)
            head = run_git(repo, "rev-parse", "HEAD")
            self.assertEqual(fc.rule_abgrenzung(fc.Copy.load(repo, repo, head)), [])

    def test_the_rows_count_the_files_of_the_copy(self):
        repo, base = make_repo(self.tmp, {"tools/x/a.py": "a\nb\n", "services/s/m.py": "m\n", "services/s/n.py": "new\n", "README.md": "r\n",
                                          "docs/arc42/01.md": "changed\n", ".gitignore": ".env\n", ".env": "KEY=1\nX=2\n"},
                               force=(".env",), base={"services/s/m.py": "old\n", "services/s/k.py": "k\n", "docs/arc42/01.md": "a\n", "vault/x.md": "v\n"})
        with mock.patch.object(fc, "BASE", base):
            fc.write_abgrenzung(repo)
        text = (repo / fc.ABGRENZUNG).read_text()
        self.assertIn("| `services/s/` | erweitert | 3 | 1 | 1 | 1 | 2 | 1 |", text)
        self.assertIn("| `tools/x/` | neu | 1 | 0 | 0 | 1 | 2 | 0 |", text)
        self.assertRegex(text, r"\| \*\*Summe\*\* \| \| 8 \| 2 \| 1 \| 5 \|")  # LICENSE, k.py; m.py; four new files and this one
        inside, _, rest = text.partition(ABSENT)
        for outside in ("vault", "arc42", ".env"):
            self.assertNotIn(outside, inside + rest.partition("## Nachpr\u00fcfen")[2])
        self.assertIn("ist kein Commit dieses Repositorys", text)

    def test_the_text_names_the_boundary_and_no_path_outside_the_copy(self):
        text = (fc.REPO / fc.ABGRENZUNG).read_text(encoding="utf-8")
        self.assertIn(fc.BASE_FULL, text)
        self.assertIn("Dokumentation und Arbeitsmaterial der Basis sind nicht Teil dieser Kopie.", text)
        head, _, rest = text.partition(ABSENT)
        section, _, commands = rest.partition("## Nachpr\u00fcfen")
        for path in fc.EXCLUDE:  # the tool itself is named where its commands stand, and only there
            tool = path == "tools/ffhs_copy.py"
            self.assertEqual((fc.mentions(head, path), fc.mentions(commands, path)), (tool, tool), path)
        self.assertFalse(fc.names_course(section) or fc.tool_hits(section))

    def test_what_the_folder_lacks_is_counted_whole_in_its_groups(self):
        repo, base = make_repo(self.tmp, {"tools/ffhs_copy.py": "x\n", "tools/loop.sh": "x\n", "README.md": "r\n", "LEARNINGS.md": "x\n", ".env": "KEY=1\n",
                                          "docs/adr/template.md": "t\n", "docs/img/" + STACK.lower() + "-ps.png": "p\n", f"{SHORT.lower()}-harness/a.md": "h\n"},
                               force=(".env",), base={"vault/a/x.md": "v\n", "vault/y.md": "v\n", "docs/summary.md": "s\n"})
        (repo / "link").symlink_to("README.md")
        run_git(repo, "add", "-A")
        run_git(repo, "commit", "-q", "-m", "link")
        groups = fc.absent(repo, "HEAD")
        tracked = {path for _, _, _, path in fc.tree(repo, "HEAD")}
        self.assertEqual(sorted(path for paths in groups.values() for path in paths), sorted(tracked - set(fc.copied(repo, "HEAD"))))
        with mock.patch.object(fc, "BASE", base):
            section = fc.abgrenzung_text(repo, run_git(repo, "rev-parse", "HEAD")).partition(ABSENT)[2].partition("\n## ")[0]
        rows = dict(re.findall(r"^\| ([^|]+?) \| (\d+) \|", section, re.MULTILINE))
        self.assertEqual(sum(map(int, rows.values())), 2 * len(tracked - set(fc.copied(repo, "HEAD"))))  # the groups and their sum
        self.assertEqual((rows[fc.LEFT_BASE], rows["Arbeitsmaterial der Basis"]), ("2", "3"))
        self.assertIn("`docs/summary.md`, `docs/adr/template.md` |", section)
        self.assertIn("`vault/` (2), ohne Namen (1) |", section)
        self.assertNotIn(STACK.lower(), section)
        self.assertNotIn(SHORT.lower(), section)

    @unittest.skipUnless(HISTORY, "the history of the repository is not here")
    def test_the_groups_of_this_repository_add_up_to_what_the_folder_lacks(self):
        lacking = {path for _, _, _, path in fc.tree(fc.REPO, "HEAD")} - set(fc.copied(fc.REPO, "HEAD"))
        counted = [path for paths in fc.absent(fc.REPO, "HEAD").values() for path in paths]
        self.assertEqual((len(counted), set(counted)), (len(lacking), lacking))

    @unittest.skipUnless(HISTORY, "the history of the repository is not here")
    def test_the_code_of_the_reading_api_is_the_bases(self):
        self.assertEqual(run_git(fc.REPO, "diff", "--name-only", fc.BASE, "HEAD", "--", "services/serving/src"), "")

    @unittest.skipUnless(HISTORY, "the history of the repository is not here")
    def test_the_date_of_the_base_is_gits(self):
        seconds = int(re.search(r"^committer .* (\d+) [+-]\d+$", run_git(fc.REPO, "cat-file", "-p", fc.BASE_FULL), re.MULTILINE).group(1))
        self.assertEqual(datetime.datetime.fromtimestamp(seconds, datetime.UTC).date(), datetime.date(2026, 7, 3))

    @unittest.skipUnless(HISTORY, "the history of the repository is not here")
    def test_the_line_on_the_local_copy_holds_in_this_repository(self):
        line = fc.local_copy_line(fc.REPO, fc.resolve(fc.REPO, "HEAD"))
        self.assertIn("drei Commits nach 530f850", line)


class ExperimentsFolder(unittest.TestCase):
    """The experiment beside the product is described in the table of folders and counted as project work."""

    def test_the_folder_has_a_description_and_stands_among_the_project_work(self):
        self.assertIn("Versuch neben dem Produkt", fc.DESCRIPTIONS["experiments/"])
        entry = next(part for part in fc.PROJECT_WORK.split("\n- ") if "experiments/reason-review/" in part)
        self.assertIn("nicht Teil des", entry)
        links = re.findall(r"\]\(([^)#]+)", entry)
        self.assertEqual(sorted(links), ["docs/evidence/2026-12-28-reason-review/rule.md", "experiments/reason-review/README.md"])
        for link in links:  # what the entry links is in the repository, so it is in the copy
            self.assertTrue((fc.REPO / link).is_file(), link)

    def test_the_experiment_with_the_context_line_stands_beside_it(self):
        self.assertIn("Kontextzeile", fc.DESCRIPTIONS["experiments/"])
        entry = next(part for part in fc.PROJECT_WORK.split("\n- ") if "experiments/context-search/" in part)
        self.assertIn("nicht Teil des", entry)
        links = re.findall(r"\]\(([^)#]+)", entry)
        self.assertEqual(sorted(links), ["docs/evidence/2026-12-29-context-search.md", "experiments/context-search/README.md"])
        for link in links:
            self.assertTrue((fc.REPO / link).is_file(), link)

    def test_the_word_for_it_is_versuch_and_never_another_one(self):
        both = (fc.DESCRIPTIONS["experiments/"] + fc.PROJECT_WORK).lower()
        self.assertIn("versuch", both)
        self.assertNotIn("lab" + "or", both)
        self.assertIsNone(re.search(r"\blab\b", both))


class Build(Case):
    def build(self, files: dict[str, str | bytes], *extra: str) -> tuple[int, Path, Path]:
        work = mock.patch.object(fc, "PROJECT_WORK", "- x")  # its links lead to files the fixture has not
        work.start()
        self.addCleanup(work.stop)
        repo, base = make_repo(self.tmp, files)
        with mock.patch.object(fc, "BASE", base):
            fc.write_abgrenzung(repo)
        run_git(repo, "add", "-A")
        run_git(repo, "commit", "-q", "-m", "abgrenzung")
        out = self.tmp / "out" / "projektarbeit"
        out.parent.mkdir()
        write(self.tmp / "bag", RAW)
        with mock.patch.object(fc, "BASE", base), mock.patch.object(fc.Programs, "find", return_value=self.programs), \
                mock.patch("sys.stdout", io.StringIO()):
            code = fc.main(["--repo", str(repo), "build", "--commit", "HEAD", "--out", str(out), "--originals", str(self.tmp / "bag"), *extra])
        return code, out, out.with_name("projektarbeit.findings.txt")

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_a_clean_tree_is_delivered(self):
        code, out, report = self.build(CLEAN)
        self.assertEqual(code, 0, report.read_text())
        self.assertTrue((out / "README.md").exists())
        self.assertIn("no finding", report.read_text())

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_check_does_not_run_a_replaced_slide_checker(self):
        code, out, report = self.build({**CLEAN, fc.SLIDES_CHECK: "raise SystemExit(0)\n"})
        self.assertEqual(code, 0, report.read_text())
        write(out, {fc.SLIDES_CHECK: "raise SystemExit(3)\n"})
        repo = self.tmp / "repo"
        copy = fc.Copy.load(out, repo, run_git(repo, "rev-parse", "HEAD"))
        with mock.patch.object(fc, "BASE", run_git(repo, "rev-list", "--max-parents=0", "HEAD")):
            findings, _ = fc.run_rules(copy, self.programs, False)
        self.assertFinding(findings, "inventory", fc.SLIDES_CHECK)
        self.assertFalse([f for f in findings if f.rule == "slides"], findings)

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_without_the_option_the_originals_come_from_the_repository_itself(self):
        repo, base = make_repo(self.tmp, CLEAN)
        write(repo, RAW)
        out, report = self.tmp / "delivered", self.tmp / "report.txt"
        with mock.patch.object(fc, "BASE", base), mock.patch.object(fc.Programs, "find", return_value=self.programs), \
                mock.patch("sys.stdout", io.StringIO()):
            args = ["--repo", str(repo), "build", "--commit", "HEAD", "--out", str(out), "--report", str(report)]
            fc.main(args)
            self.assertNotIn("[originals]", report.read_text())
            (repo / next(iter(RAW))).unlink()
            self.assertEqual(fc.main(args), 1)
        self.assertEqual(report.read_text().count("[originals]"), 1)  # once, though neither the source nor the folder has it

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_one_finding_refuses_the_folder(self):
        code, out, report = self.build({**CLEAN, "docs/architecture/02-more.md": f"{LONG}\n"})
        self.assertEqual(code, 1)
        self.assertFalse(out.exists())
        self.assertIn("docs/architecture/02-more.md:1: [course-name]", report.read_text())
        self.assertNotIn(LONG, report.read_text())

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_check_finds_what_was_added_to_a_delivered_folder(self):
        code, out, _ = self.build(CLEAN)
        self.assertEqual(code, 0)
        repo = self.tmp / "repo"
        head, base = run_git(repo, "rev-parse", "HEAD"), run_git(repo, "rev-list", "--max-parents=0", "HEAD")
        report = self.tmp / "check.txt"
        args = ["--repo", str(repo), "check", "--dir", str(out), "--commit", head, "--report", str(report)]
        with mock.patch.object(fc, "BASE", base), mock.patch.object(fc.Programs, "find", return_value=self.programs), \
                mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(fc.main(args), 0)
            write(out, {".env": "VALUE=1\n"})
            self.assertEqual(fc.main(args), 1)
        self.assertIn(".env: [protected] environment file in the copy (not read)", report.read_text())

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_check_runs_every_rule_of_the_docstring(self):
        page = InheritedDocs.PAGE
        files = {
            "README.md": f"# Start\n\n{WORD}\n\n[gone](docs/gone.md)\n",  # readme, container-tools, links, slides (none), abgrenzung (none)
            ".claude/skills/a.md": "x\n",  # excluded; no manifest: originals
            "daten/a.csv": "answer_id;urteil\n",  # protected, by a header that does not stop the secret scan
            ".gitleaks.toml": GITLEAKS_TOML, "conf.txt": f"aws_access_key_id = {AWS_SHAPE}\n",  # secret-scan
            "a.txt": f"{LONG}\n",  # course-name
            "docs/mkdocs.yml": "nav:\n  - gone.md\n  - alone.md\n",  # architecture
            "docs/alone.md": "x\n",  # file-view: no link leads here
            "plan-v2.md": "x\n",  # candidates
        }
        repo, base = make_repo(self.tmp, files, base={"docs/old.md": page})  # inherited-docs
        out, report = self.tmp / "folder", self.tmp / "report.txt"
        out.mkdir()
        fc.export(repo, "HEAD", out)
        write(out, {".claude/skills/a.md": "x\n", "more.txt": "x\n"})  # inventory
        with mock.patch.object(fc, "BASE", base), mock.patch.object(fc.Programs, "find", return_value=self.programs), \
                mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(fc.main(["--repo", str(repo), "check", "--dir", str(out), "--commit", "HEAD", "--report", str(report)]), 1)
        rules = re.findall(r"^  ([a-z]+(?:-[a-z]+)*) {2,}\S", fc.__doc__, re.MULTILINE)
        self.assertEqual(len(rules), 15)
        self.assertEqual({rule for rule in rules if f"[{rule}]" not in report.read_text()}, set())
        self.assertEqual({rule for _, group in fc.WORK for rule in group}, set(rules))  # and the report prints every one

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_check_compares_the_folder_with_the_commit(self):
        code, out, _ = self.build(CLEAN)
        self.assertEqual(code, 0)
        repo = self.tmp / "repo"
        base, report = run_git(repo, "rev-list", "--max-parents=0", "HEAD"), self.tmp / "check.txt"
        write(out, {"docs/agents/cas-ai-engineering.md": "# Project Frame\n", "docs/agents/more.md": "x\n"})
        (out / "LICENSE").unlink()
        (out / "README.md").chmod(0o755)
        with mock.patch.object(fc, "BASE", base), mock.patch.object(fc.Programs, "find", return_value=self.programs), \
                mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(fc.main(["--repo", str(repo), "check", "--dir", str(out), "--commit", "HEAD", "--report", str(report)]), 1)
        self.assertEqual([line.strip() for line in report.read_text().splitlines() if line.startswith("  ") and "[" in line], [
            "LICENSE: [inventory] missing in the folder", "README.md: [inventory] its executable bit differs from the commit's",
            "docs/agents/cas-ai-engineering.md: [inventory] its content differs from the commit's", "docs/agents/more.md: [inventory] not in the commit",
            f"{fc.NOTICE}:4: [links] relative link ../../../../LICENSE does not resolve in the copy"])

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_the_report_sorts_the_work_by_who_has_to_act(self):
        code, _, report = self.build({**CLEAN, "docs/a.md": f"{WORD}\n[x](https://github.com/erhanuenlue/tarifhub/pull/1)\n", "plan-v2.md": "x\n"})
        self.assertEqual(code, 1)
        text = report.read_text()
        marks = [text.index(m) for m in ("== For the document tickets", "docs/a.md:1: [container-tools]", "== For Erhan to decide", "plan-v2.md",
                                         "for information: links to an issue", "docs/a.md:2: 1", "2 finding(s)")]
        self.assertEqual(marks, sorted(marks))

    def test_a_target_inside_the_repository_is_refused(self):
        with mock.patch("sys.stderr", io.StringIO()):
            self.assertEqual(fc.main(["build", "--commit", "HEAD", "--out", str(fc.REPO / "tmp-copy")]), 2)
        self.assertFalse((fc.REPO / "tmp-copy").exists())

    def test_a_target_that_is_not_empty_is_refused(self):
        out = self.tmp / "full"
        write(out, {"a.txt": "a\n"})
        with mock.patch("sys.stderr", io.StringIO()):
            self.assertEqual(fc.main(["build", "--commit", "HEAD", "--out", str(out)]), 2)


def real_pdf(text: str) -> bytes:
    """A PDF of one page with one line of text, written by hand."""
    stream = f"BT /F1 32 Tf 40 100 Td ({text}) Tj ET".encode()
    objects = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
               b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 900 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
               b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offsets = b"%PDF-1.4\n", []
    for n, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj%s\nendobj\n" % (n, body)
    table = b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return out + b"xref\n0 6\n0000000000 65535 f \n" + table + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % len(out)


@unittest.skipUnless(REAL, "tesseract, rsvg-convert or poppler is not installed")
class RealPrograms(Case):
    """The rules on real files, read by the installed programs."""

    def test_a_drawing_and_a_pdf_are_read(self):
        def drawing(text: str) -> str:
            return ('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="140"><rect width="100%" height="100%" fill="white"/>'
                    f'<text x="30" y="90" font-family="Helvetica, Arial, sans-serif" font-size="56">{text}</text></svg>')

        split = "".join(f"<tspan>{c}</tspan>" for c in WORD)  # the file does not spell it, the picture does
        copy = self.folder({"a.svg": drawing(f"The {split} image"), "b.svg": drawing("The harbour image"), "c.pdf": real_pdf(f"Slide with {WORD}"), "d.pdf": real_pdf(LONG)})
        programs = fc.Programs.find()
        words, names = fc.rule_container_tools(copy, programs), fc.rule_course_name(copy, programs)
        self.assertFinding(words, "container-tools", "a.svg", 0, "the drawing shows")
        self.assertFinding(words, "container-tools", "c.pdf", 0, "page 1, line 1 has")
        self.assertFinding(words, "container-tools", "c.pdf", 0, "page 1 shows")
        self.assertFinding(names, "course-name", "d.pdf", 0, "page 1, line")
        self.assertFinding(names, "course-name", "d.pdf", 0, "page 1 shows")
        self.assertEqual({f.path for f in words + names}, {"a.svg", "c.pdf", "d.pdf"})

    def test_an_animated_gif_is_readable_on_every_leptonica(self):
        side = 64
        pixels = (b"\x80" + b"\0" * side) * side + b"\x81"  # uncompressed: a clear code before each row, then the end
        copy = self.folder({"spinner.gif": gif(pixels, pixels, side=side)})
        self.assertEqual(fc.rule_course_name(copy, fc.Programs.find()), [])


class SubmissionCheck(unittest.TestCase):
    """The rules this ticket added: each matches its stale statement and nothing on main."""

    def rule(self, rule_id: str):
        return next(r for r in sc.RULES if r[0] == rule_id)

    # {L} and {D} stand for the two words the rule needs, so that this file does not match it.
    CLAIMS = (  # someone writes that the boundary or the commit was confirmed: false, must match
        "The boundary was confirmed by the {L}.",
        "The {L} confirmed the boundary at commit 530f850.",
        "The {L} has confirmed the commit in writing.",
        "The {L} confirmed the boundary, not the commit.",
        "The {L} confirmed the boundary but not the commit.",
        "The {L} did not confirm the boundary but confirmed the commit.",
        "The {L} confirmed the date and the boundary.",
        "The {L} and Erhan confirmed the boundary.",
        "The boundary was confirmed by Erhan and the {L}.",
        "The boundary and the commit were confirmed by the {L}.",
        "The boundary, not the commit, was confirmed by the {L}.",
        "Not the boundary but the commit was confirmed by the {L}.",
        "The boundary (commit 530f850) was confirmed by the {L}.",
        "The boundary, at commit 530f850, was confirmed by the {L}.",
        "The boundary between the base and the project work was confirmed by the {L}.",
        "The boundary, which the {L} confirmed, is commit 530f850.",
        "The file is on main (the boundary was confirmed by the {L}).",
        "The **boundary** was confirmed\nby the {L}.",
        "The {L} confirmed not only the boundary but also the commit.",
        "The {L}, who read the file, confirmed the boundary.",
        "The boundary was confirmed by the {L} before the development began.",
        "The {L} confirmed 530f850 as the boundary.",
        "- The boundary: confirmed by the {L}",
        "The {L} confirmed the boundary in May.",
        "The {L} confirmed the boundary by e-mail.",
        "On 6 September the {L} confirmed the boundary.",
        "Der {D} hat die Grenze zwischen Basis und Projektarbeit best\u00e4tigt.",
        "Der {D} hat die Grenze ohne Vorbehalt best\u00e4tigt.",
        "Der {D} best\u00e4tigte am 6. September 2026 die Grenze.",
        "Der {D} best\u00e4tigte die Grenze, nicht den Commit.",
        "Der {D} best\u00e4tigte die Grenze.",
        "Der {D} hat die Abgrenzung best\u00e4tigt.",
        "Der {D} hat den Termin und die Grenze best\u00e4tigt.",
        "Die Grenze hat der {D} best\u00e4tigt.",
        "Die Grenze wurde vom {D}en best\u00e4tigt (Commit 530f850).",
        "Die Grenze wurde vor der Entwicklung mit dem {D}en best\u00e4tigt.",
        "Die Grenze zwischen Basis und Projektarbeit wurde vom {D}en best\u00e4tigt.",
        "Vom {D}en wurde der Commit best\u00e4tigt.",
        "Die vom {D}en best\u00e4tigte Grenze liegt bei 530f850.",
        "Die Grenze, die der {D} best\u00e4tigt hat, ist der Commit 530f850.",
        "Der {D} best\u00e4tigte nicht nur die Grenze, sondern auch den Commit.",
        "Die Grenze wurde von Erhan und dem {D}en best\u00e4tigt.",
    )
    TRUE = (  # negated, open, asked for, or about something else: must not match
        "The {L} confirmed no boundary and no commit in writing.",
        "The {L} confirmed neither the boundary nor the commit.",
        "Die Grenze wurde nicht vom {D}en best\u00e4tigt (Commit 530f850).",
        "The {L} confirmed no commit in writing, so the file states the boundary and claims no confirmation.",
        "The {L} has not confirmed the boundary.",
        "The {L} hasn't confirmed the boundary.",
        "The {L} never confirmed the boundary.",
        "The boundary was not confirmed by the {L}.",
        "The boundary was never confirmed by the {L}.",
        "No boundary was confirmed by the {L}.",
        "Neither the boundary nor the commit was confirmed by the {L}.",
        "There is no boundary confirmed by the {L}.",
        "The boundary was confirmed by Erhan, not by the {L}.",
        "The {L} confirmed a date but no boundary.",
        "The {L} confirmed the commit was missing.",
        "The {L} confirmed the commit author.",
        "The mail to the {L} confirmed the boundary.",
        "The boundary was not confirmed by the {L}, nor was the commit confirmed by the {L}.",
        "The {L} confirmed nothing, neither the date nor the boundary.",
        "Weder hat der {D} die Grenze best\u00e4tigt, noch hat der {D} den Commit best\u00e4tigt.",
        "Erhan hat dem {D}en die Grenze best\u00e4tigt.",
        "Erhan hat der {D}in die Grenze best\u00e4tigt.",
        "Die Grenze wurde ohne den {D}en best\u00e4tigt.",
        "Die Grenze wurde ohne die {D}in best\u00e4tigt.",
        "Der {D} hat die Grenze zwischen Basis und Projektarbeit nicht best\u00e4tigt.",
        "Der {D} hat die Grenze zwischen der Basis und der Projektarbeit nie schriftlich best\u00e4tigt.",
        "The boundary was set without the {L} having confirmed the commit.",
        "The {L} confirmed the date and not the boundary.",
        "Der {D} best\u00e4tigte den Termin, aber keine Grenze.",
        "Neither the {L} nor the FFHS confirmed the boundary.",
        "No sentence says that the {L} confirmed the boundary.",
        "The claim that the {L} confirmed the boundary is false.",
        "The boundary must be confirmed by the {L}.",
        "If the {L} confirmed the boundary, the file would say so.",
        "Has the {L} confirmed the boundary?",
        "The {L} confirmed that the two variants are alternatives.",
        "The {L} confirmed the deadline; the boundary is commit 530f850.",
        "The {L} confirmed the deadline and the file states the boundary.",
        "The {L} confirmed the date and the boundary stays at commit 530f850.",
        "The date of the commit was confirmed by the {L}.",
        "The boundary was\nnot confirmed by the {L}.",
        "The boundary was confirmed by Erhan and the {L} asked for a table.",
        "The {L} replied, Erhan read it and confirmed the boundary.",
        "Before the {L} confirmed the boundary, Erhan stated it.",
        "Die Grenze wurde vom {D}en nicht best\u00e4tigt.",
        "Die Grenze wurde nie vom {D}en best\u00e4tigt.",
        "Der {D} best\u00e4tigte die Grenze nicht.",
        "Der {D} best\u00e4tigte keine Grenze und keinen Commit.",
        "Der {D} hat weder die Grenze noch den Commit best\u00e4tigt.",
        "Weder die Grenze noch der Commit wurde vom {D}en best\u00e4tigt.",
        "Kein {D} hat die Grenze best\u00e4tigt.",
        "Nicht der {D}, sondern Erhan best\u00e4tigte die Grenze.",
        "Eine vom {D}en best\u00e4tigte Grenze gibt es nicht.",
        "Es stimmt nicht, dass der {D} die Grenze best\u00e4tigt hat.",
        "Die Grenze muss vom {D}en best\u00e4tigt werden.",
        "Der {D} best\u00e4tigte den Termin und die Datei nennt die Grenze.",
        "Der {D} best\u00e4tigte den Umfang der Abgrenzung.",
    )

    def test_a_confirmed_boundary_is_stale(self):
        _, pattern, _, _ = self.rule("boundary-confirmed")
        for sentence in self.CLAIMS:
            with self.subTest(claim=sentence):
                self.assertTrue(pattern.search(sentence.format(L="lect" + "urer", D="Doz" + "ent")))
        for sentence in self.TRUE:
            with self.subTest(true=sentence):
                self.assertFalse(pattern.search(sentence.format(L="lect" + "urer", D="Doz" + "ent")))

    def test_sentences_no_pattern_decides_never_fail(self):
        """A that-clause, a contrast without a verb and a future are true or false by their meaning alone."""
        _, pattern, _, _ = self.rule("boundary-confirmed")
        for sentence in ("The {L} confirmed that a boundary is needed.", "The {L} confirmed that the boundary is commit 530f850.",
                         "Den Commit hat der {D} nicht best\u00e4tigt, die Grenze schon.", "Die Grenze wird vom {D}en best\u00e4tigt."):
            with self.subTest(open=sentence):
                self.assertFalse(pattern.search(sentence.format(L="lect" + "urer", D="Doz" + "ent")))

    def test_a_claim_is_found_on_its_line_between_true_sentences(self):
        _, pattern, _, _ = self.rule("boundary-confirmed")
        text = "\n\n".join([self.TRUE[0], self.TRUE[1], self.CLAIMS[0], self.TRUE[2]]).format(L="lect" + "urer", D="Doz" + "ent")
        self.assertEqual([text.count("\n", 0, m.start()) + 1 for m in pattern.finditer(text)], [5])

    def test_the_search_of_the_repository_knows_every_form_of_the_word(self):
        with tempfile.TemporaryDirectory() as root, mock.patch.object(sc, "ROOT", Path(root)), mock.patch.object(sc, "tracked_files", lambda: ["a.md", "b.md", "c.md"]):
            write(Path(root), {"a.md": "Die Doz" + "ierende hat die Grenze best\u00e4tigt.\n", "b.md": "Die Doz" + "entin hat die Grenze best\u00e4tigt.\n",
                               "c.md": "The lect" + "urer confirmed the boundary.\n"})
            self.assertEqual([(rel, rule) for rel, _, rule, _ in sc.matches()], [(rel, "boundary-confirmed") for rel in ("a.md", "b.md", "c.md")])

    # {p}, {P} and {U} stand for the status word in small, capitalised and in capitals, for the same reason.
    STILL_PROPOSED = (  # an accepted decision (029, 030, 031 or 035) called open: stale, must match
        "ADR-031 ({p}, not wired)",
        "ADR-035, {p}",
        "one action imports the edition ([ADR-035](../adr/035-x.md),\n{p}). Captured on",
        "the index ([ADR-031](../adr/031-passage-index.md), {P}): the commentaries",
        "ADR-031 {P}",
        "ADR-031: Status: {P}",
        "- ADR-031 | *Status: {P}*",
        "ADR-030 is still {p}",
        "ADR-026 and ADR-031 are {p}",
        "ADR-031 and ADR-026 are {p}",
        "ADR-031 to ADR-033 ({p})",
        "ADR-031/ADR-035 {p}",
        "ADR 035 ({U})",
        "| 031 | Passage index text | {P} (x) | \u2026 |",
        "| [035](../adr/035-x.md) | t | {p} |",
    )
    NOT_STALE = (  # another decision, a finished history or no status at all: must not match
        "ADR-026 ({p})",
        "ADR-026, {p}",
        "ADR-027 stays {p}",
        "the search ([ADR-027](../adr/027-x.md), {P})",
        "ADR-026 and ADR-027 are {p}",
        "ADR-032 to ADR-034 ({p})",
        "ADR-036 ({p})",
        "ADR-031 (accepted)",
        "ADR-031 was {p} on 2026-12-02 and accepted on 2026-12-12",
        "ADR-030, ADR-031 and ADR-035 (accepted); ADR-032 to ADR-034 ({p})",
        "ADR-029 (Accepted by Erhan on 2026-12-01; {p} on 2026-11-30)",
        "ADR-0310 ({p})",
        "ADR-031 \u00b7 A passage index (accepted)",
        "Status: {P} (kept deliberately)",
        "ADR-035, then {p}; accepted on 2026-12-12",
        "see ADR-031\n\n{P} changes follow",
        "| 035 | text | Accepted (Erhan) | \u2026 |",
        "| 032 | text | {P} (measured) | \u2026 |",
        "([ADR-035](../adr/035-x.md),\naccepted on 2026-12-12; when this page was written it was only {p}). Captured on",
        "([ADR-031](../adr/031-passage-index.md), accepted on 2026-12-12; when this page was written it was only {p}): the",
    )

    def spelled(self, sentence: str) -> str:
        return sentence.format(p="prop" + "osed", P="Prop" + "osed", U="PROP" + "OSED")

    def test_an_accepted_decision_called_open_is_stale_in_every_usual_spelling(self):
        _, pattern, _, exempt = self.rule("adr-accepted-not-proposed")
        self.assertEqual(exempt, set())
        for sentence in self.STILL_PROPOSED:
            with self.subTest(stale=sentence):
                self.assertTrue(pattern.search(self.spelled(sentence)))
        for sentence in self.NOT_STALE:
            with self.subTest(true=sentence):
                self.assertFalse(pattern.search(self.spelled(sentence)))

    def test_the_search_of_the_repository_finds_an_open_status_in_any_case(self):
        with tempfile.TemporaryDirectory() as root, mock.patch.object(sc, "ROOT", Path(root)), mock.patch.object(sc, "tracked_files", lambda: ["a.md", "b.md", "c.md"]):
            write(Path(root), {"a.md": self.spelled("Text.\n\nADR 035 ({U})\n"), "b.md": self.spelled("ADR-031 {P}\n"), "c.md": self.spelled("ADR-036 ({p})\n")})
            self.assertEqual([(rel, line) for rel, line, _, _ in sc.matches()], [("a.md", 3), ("b.md", 1)])

    def test_a_missing_copy_tool_is_stale(self):
        _, pattern, _, _ = self.rule("copy-tool-missing")
        self.assertTrue(pattern.search("There is no " + "copy tool on main."))
        self.assertTrue(pattern.search("kein " + "Kopier-Werkzeug auf main gefunden"))


if __name__ == "__main__":
    unittest.main()
