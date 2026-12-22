"""Tests of tools/ffhs_copy.py and of the rules this ticket added to tools/submission_check.py.

Every rule has a fixture that must fail for the stated reason, and a clean fixture passes all of them.
Standard library only; OCR, SVG and PDF programs are replaced by small fakes, gitleaks runs for real
(those tests are skipped when it is not installed):

    python3 -m unittest tools/test_ffhs_copy.py -v

The earlier course's name and a key-shaped string are joined from parts here, so that no file of the
repository holds them.
"""

from __future__ import annotations

import base64
import importlib
import io
import os
import shutil
import struct
import subprocess
import sys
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
GITLEAKS = shutil.which("gitleaks")
AWS_SHAPE = "AKIA" + "QYLPMN5HHHFPZAM2"
GITLEAKS_TOML = (fc.REPO / ".gitleaks.toml").read_text(encoding="utf-8")

CLEAN = {
    "README.md": "# Declaration of AI use and third-party material\n\nTools.\n\n## Folder structure\n\n- [docs](docs/arc42/01-intro.md)\n",
    "docs/arc42/01-intro.md": "# Intro\n\nSee the [README](../../README.md).\n",
    "docs/mkdocs.yml": "site_name: x\ndocs_dir: .\nnav:\n  - Intro: arc42/01-intro.md\n",
    "praesentation/" + fc.SLIDES: b"%PDF-1.4\nthe slides of the project, with a text layer\n",
    ".gitleaks.toml": GITLEAKS_TOML,
}


def fake_pdf(text: str, *pages: bytes) -> bytes:
    """A stand-in PDF: a text layer for the fake pdftotext and, base64-encoded, the pages the fake pdftoppm
    renders (so that the raw bytes do not hold what only a page image shows)."""
    return b"%PDF-1.4\n" + text.encode() + b"\n%%PAGES\n" + b"|".join(base64.b64encode(p) for p in pages)


def write(root: Path, files: dict[str, str | bytes]) -> None:
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content.encode() if isinstance(content, str) else content)


def run_git(repo: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, env=env).stdout.strip()


def make_repo(root: Path, files: dict[str, str | bytes], force: tuple[str, ...] = ()) -> tuple[Path, str]:
    """A repository with a base commit (one file) and a second commit with the files; returns (repo, base)."""
    repo = root / "repo"
    repo.mkdir()
    run_git(repo, "init", "-q", "-b", "main")
    run_git(repo, "config", "commit.gpgsign", "false")
    write(repo, {"LICENSE": "MIT\n"})
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-q", "-m", "base")
    base = run_git(repo, "rev-parse", "HEAD")
    write(repo, files)
    run_git(repo, "add", "-A")
    for rel in force:
        run_git(repo, "add", "-f", rel)
    run_git(repo, "commit", "-q", "-m", "work")
    return repo, base


FAKE_TESSERACT = """import sys
data = open(sys.argv[1], "rb").read()
sys.stdout.write(data.split(b"FAKE:", 1)[1].decode() if b"FAKE:" in data else "")
"""
FAKE_BLIND_TESSERACT = "import sys\n"
FAKE_RSVG = """import re, sys
args = sys.argv[1:]
svg = open(args[-1], encoding="utf-8").read()
open(args[args.index("-o") + 1], "wb").write(b"FAKE:" + " ".join(re.findall(r"<text[^>]*>(.*?)</text>", svg, re.S)).encode())
"""
FAKE_PDFTOTEXT = """import sys
sys.stdout.write(open(sys.argv[-2], "rb").read().split(b"\\n", 1)[1].split(b"\\n%%PAGES", 1)[0].decode())
"""
FAKE_PDFTOPPM = """import base64, sys
data, prefix = open(sys.argv[-2], "rb").read(), sys.argv[-1]
pages = data.split(b"%%PAGES\\n", 1)[1].split(b"|") if b"%%PAGES" in data else []
for n, page in enumerate(pages, 1):
    open(f"{prefix}-{n}.png", "wb").write(b"FAKE:" + base64.b64decode(page)[5:] if base64.b64decode(page).startswith(b"FAKE:") else base64.b64decode(page))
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

    def folder(self, files: dict[str, str | bytes], name: str = "copy") -> fc.Copy:
        root = self.tmp / name
        root.mkdir()
        write(root, files)
        return fc.Copy.load(root, fc.REPO, "")

    def assertFinding(self, findings, rule: str, path: str, line: int | None = None, text: str = "") -> None:
        hits = [f for f in findings if f.rule == rule and f.path == path and (line is None or f.line == line) and text in f.message]
        self.assertTrue(hits, f"no [{rule}] {path}:{line} '{text}' in {[str(f) for f in findings]}")


class Excluded(Case):
    def test_export_leaves_out_the_confirmed_exclusions(self):
        repo, _ = make_repo(self.tmp, {
            ".claude/skills/grill/SKILL.md": "skill\n",
            "docs/diagrams/change-analyst-request-path.html": "<html></html>\n",
            "docs/diagrams/change-analyst-request-path.png": b"\x89PNG\r\n\x1a\n",
        })
        out = self.tmp / "out"
        out.mkdir()
        findings, excluded = fc.export(repo, "HEAD", out)
        self.assertEqual(findings, [])
        self.assertFalse((out / ".claude/skills").exists())
        self.assertFalse((out / "docs/diagrams/change-analyst-request-path.html").exists())
        self.assertTrue((out / "docs/diagrams/change-analyst-request-path.png").exists())
        self.assertEqual(excluded, {".claude/skills": 1, "docs/diagrams/change-analyst-request-path.html": 1})

    def test_a_folder_holding_an_exclusion_fails(self):
        copy = self.folder({".claude/skills/grill/SKILL.md": "skill\n", ".claude/agents/a.md": "agent\n"})
        findings = fc.rule_excluded(copy)
        self.assertFinding(findings, "excluded", ".claude/skills/grill/SKILL.md")
        self.assertEqual(len(findings), 1)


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
        self.assertFinding(fc.rule_candidates(copy), "candidates", "docs/CAS_" + LONG.replace(" ", "_") + ".md", text="earlier course")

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
        copy = self.folder({"docs/img/slide.png": b"FAKE:" + LONG.encode(), "docs/img/plain.png": b"FAKE:a diagram"})
        findings = fc.rule_course_name(copy, self.programs)
        self.assertFinding(findings, "course-name", "docs/img/slide.png", text="OCR")
        self.assertEqual([f.path for f in findings], ["docs/img/slide.png"])

    def test_a_drawing_and_an_embedded_image_fail_by_ocr(self):
        svg = f'<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/><text x="1" y="1">{LONG}</text></svg>'
        embedded = "body { background: url(data:image/png;base64," + __import__("base64").b64encode(b"FAKE:" + SHORT.encode()).decode() + ") }\n"
        copy = self.folder({"docs/d.svg": svg, "docs/s.css": "x\n" + embedded})
        findings = fc.rule_course_name(copy, self.programs)
        self.assertFinding(findings, "course-name", "docs/d.svg", 0, "drawing")
        self.assertFinding(findings, "course-name", "docs/s.css", 2, "embedded image")

    def test_a_failed_ocr_control_fails_the_run(self):
        programs = fc.Programs(None, self.blind, self.programs.rsvg, None, None)
        findings = fc.rule_course_name(self.folder({"a.png": b"FAKE:" + LONG.encode()}), programs)
        self.assertFinding(findings, "course-name", "", 0, "OCR control failed")

    def test_missing_ocr_programs_fail_the_run(self):
        findings = fc.rule_course_name(self.folder({"a.png": b"\x89PNG"}), fc.Programs(None, None, None, None, None))
        self.assertFinding(findings, "course-name", "", 0, "tesseract, rsvg-convert missing")

    def test_a_slide_that_shows_the_name_only_as_an_image_fails(self):
        pdf = fake_pdf("a title slide with plenty of text\f", b"FAKE:a title slide", b"FAKE:" + LONG.encode())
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

    def test_the_files_of_this_ticket_hold_no_name(self):
        for rel in ("tools/ffhs_copy.py", "tools/test_ffhs_copy.py", "tools/submission_check.py", "ABGRENZUNG.md"):
            path = fc.REPO / rel
            if path.exists():
                self.assertEqual(fc.course_lines(path.read_text(encoding="utf-8")), [], rel)
                self.assertFalse(fc.names_course(rel), rel)


class Links(Case):
    def test_a_link_to_a_pull_request_has_no_counterpart(self):
        copy = self.folder({"README.md": "see\n[#1](https://github.com/erhanuenlue/tarifhub/pull/1)\n"})
        self.assertFinding(fc.rule_links(copy), "links", "README.md", 2, "no counterpart can be")

    def test_a_counterpart_missing_from_the_copy_fails(self):
        copy = self.folder({"README.md": "https://github.com/erhanuenlue/tarifhub/blob/main/docs/x.md\n"})
        self.assertFinding(fc.rule_links(copy), "links", "README.md", 1, "docs/x.md is not in the copy")

    def test_a_counterpart_must_be_reached_by_a_relative_link(self):
        bare = self.folder({"README.md": "https://github.com/erhanuenlue/tarifhub/blob/main/docs/a.md\n", "docs/a.md": "a\n"})
        self.assertFinding(fc.rule_links(bare), "links", "README.md", 1, "no relative link")
        linked = self.folder({
            "README.md": "[a](docs/a.md), also on [GitHub](https://github.com/erhanuenlue/tarifhub/blob/main/docs/a.md)\n",
            "docs/a.md": "a\n",
        }, "linked")
        self.assertEqual(fc.rule_links(linked), [])

    def test_a_pages_link_maps_to_the_documentation_source(self):
        files = {"docs/arc42/01-intro.md": "x\n", "docs/index.md": "i\n"}
        bare = self.folder({**files, "README.md": "https://erhanuenlue.github.io/tarifhub/arc42/01-intro/\n"})
        self.assertFinding(fc.rule_links(bare), "links", "README.md", 1, "docs/arc42/01-intro.md")
        linked = self.folder({**files, "README.md": "[intro](docs/arc42/01-intro.md) https://erhanuenlue.github.io/tarifhub/arc42/01-intro/\n"}, "l")
        self.assertEqual(fc.rule_links(linked), [])

    def test_a_reference_to_another_project_is_not_checked(self):
        copy = self.folder({"README.md": "[skills](https://github.com/mattpocock/skills) https://github.com/sponsors/x\n"})
        self.assertEqual(fc.rule_links(copy), [])

    def test_a_document_of_another_project_has_no_counterpart(self):
        copy = self.folder({"README.md": "x\n[r](https://github.com/mattpocock/skills/blob/main/README.md)\n"})
        self.assertFinding(fc.rule_links(copy), "links", "README.md", 2, "a document of another project")

    def test_an_absolute_link_does_not_reach_the_counterpart(self):
        copy = self.folder({"README.md": "[a](/docs/a.md) https://github.com/erhanuenlue/tarifhub/blob/main/docs/a.md\n", "docs/a.md": "a\n"})
        findings = fc.rule_links(copy)
        self.assertFinding(findings, "links", "README.md", 1, "absolute link /docs/a.md")
        self.assertFinding(findings, "links", "README.md", 1, "no relative link")

    def test_a_github_address_in_a_code_example_is_no_link(self):
        copy = self.folder({"README.md": "```bash\ngit clone https://github.com/erhanuenlue/tarifhub/pull/1\n```\n`https://github.com/erhanuenlue/tarifhub/issues/2`\n"})
        self.assertEqual(fc.rule_links(copy), [])

    def test_a_dead_relative_link_fails_and_code_is_ignored(self):
        copy = self.folder({"docs/a.md": "x\n[b](b.md#top) [up](../../out.md)\n```\n[c](c.md)\n```\n`[d](d.md)`\n"})
        findings = fc.rule_links(copy)
        self.assertFinding(findings, "links", "docs/a.md", 2, "b.md#top does not resolve")
        self.assertFinding(findings, "links", "docs/a.md", 2, "leaves the copy")
        self.assertEqual(len(findings), 2)

    def test_the_export_never_rewrites_a_link(self):
        readme = "# x\n[#1](https://github.com/erhanuenlue/tarifhub/pull/1) [b](b.md)\n"
        repo, _ = make_repo(self.tmp, {"README.md": readme})
        out = self.tmp / "out"
        out.mkdir()
        fc.export(repo, "HEAD", out)
        self.assertEqual((out / "README.md").read_text(), readme)


class Architecture(Case):
    def test_missing_architecture_documentation_fails(self):
        findings = fc.rule_architecture(self.folder({"README.md": "x\n"}))
        self.assertFinding(findings, "architecture", "docs/arc42")
        self.assertFinding(findings, "architecture", "docs/mkdocs.yml")

    def test_a_page_of_the_site_missing_from_the_copy_fails(self):
        copy = self.folder({**{k: v for k, v in CLEAN.items() if k.startswith("docs/")},
                            "docs/mkdocs.yml": "site_name: x\nnav:\n  - Intro: arc42/01-intro.md\n  - Gone: arc42/02-gone.md\ntheme: x\n"})
        findings = fc.rule_architecture(copy)
        self.assertEqual(findings, [fc.Finding("architecture", "docs/mkdocs.yml", 4, "the page arc42/02-gone.md of the documentation is not in the copy")])


class Docker(Case):
    def test_instructions_fail_and_a_dated_removal_note_passes(self):
        text = (
            "# Start\n"
            "\n"
            "Run `docker compose up` to start.\n"
            "\n"
            "```bash\n"
            "docker compose -f deploy/docker-compose.yml up\n"
            "```\n"
            "\n"
            "On 13 Dec 2026 the Compose files were removed; `docker compose up` no longer works.\n"
            "\n"
            "Docker is not needed.\n"
        )
        copy = self.folder({"docs/start.md": text, "deploy/Dockerfile": "FROM x\n", "scripts/up.sh": "docker run x\n"})
        findings = fc.rule_docker(copy)
        self.assertFinding(findings, "docker", "docs/start.md", 3, "outside a dated note")
        self.assertFinding(findings, "docker", "docs/start.md", 6, "code block")
        self.assertFinding(findings, "docker", "deploy/Dockerfile", 0, "file")
        self.assertFinding(findings, "docker", "scripts/up.sh", 1)
        self.assertEqual(sorted(f.line for f in findings if f.path == "docs/start.md"), [3, 6])

    def test_written_instructions_and_a_broken_command_fail(self):
        copy = self.folder({"docs/a.md": "Docker installieren.\n\nUse Docker Compose to start.\n\nFirst run `docker\ncompose up` here.\n"})
        self.assertEqual(sorted(f.line for f in fc.rule_docker(copy)), [1, 3, 5])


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
            "tools/ffhs_copy.py": "kept by Erhan's brief\n",
            "small/a.txt": "same\n",
            "small/b.txt": "same\n",
        })
        findings = fc.rule_candidates(copy)
        for path in ("notes-old.md", "docs/plan_backup.txt", "docs/plan-v2.md", "kursunterlagen/", f"{SHORT.lower()}-harness/", "data/one.json"):
            self.assertFinding(findings, "candidates", path)
        self.assertFalse([f for f in findings if f.path.startswith(("tools/", "small/"))])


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

    def test_no_scan_reads_a_protected_file(self):
        copy = self.folder({".env": "VALUE=1\n", ".gitleaks.toml": GITLEAKS_TOML})
        self.assertFinding(fc.rule_secret_scan(copy, self.programs), "secret-scan", "", 0, "not run")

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

    def test_the_rows_add_up_to_git_diff(self):
        repo, base = make_repo(self.tmp, {"tools/x/a.py": "a\nb\n", "services/s/m.py": "m\n", "README.md": "r\n"})
        with mock.patch.object(fc, "BASE", base):
            fc.write_abgrenzung(repo)
            run_git(repo, "add", "-A")
            run_git(repo, "commit", "-q", "-m", "fresh")
        shortstat = run_git(repo, "diff", "--shortstat", "--no-renames", base, "HEAD")
        text = (repo / fc.ABGRENZUNG).read_text()
        total = next(line for line in text.splitlines() if line.startswith("| **Summe**")).split("|")
        changed = sum(int(total[i]) for i in (5, 6, 7))
        self.assertIn(f"{changed} files changed", shortstat)
        self.assertIn(f"{int(total[8])} insertions", shortstat)
        self.assertIn("`tools/x/` | neu", text)
        self.assertIn("Dateien im Wurzelverzeichnis | erweitert", text)
        self.assertIn("ist kein Commit dieses Repositorys", text)

    def test_the_line_on_the_local_copy_holds_in_this_repository(self):
        line = fc.local_copy_line(fc.REPO, fc.resolve(fc.REPO, "HEAD"))
        self.assertIn("drei Commits nach 530f850", line)


class Build(Case):
    def build(self, files: dict[str, str | bytes], *extra: str) -> tuple[int, Path, Path]:
        repo, base = make_repo(self.tmp, files)
        with mock.patch.object(fc, "BASE", base):
            fc.write_abgrenzung(repo)
        run_git(repo, "add", "-A")
        run_git(repo, "commit", "-q", "-m", "abgrenzung")
        out = self.tmp / "out" / "projektarbeit"
        out.parent.mkdir()
        with mock.patch.object(fc, "BASE", base), mock.patch.object(fc.Programs, "find", return_value=self.programs), \
                mock.patch("sys.stdout", io.StringIO()):
            code = fc.main(["--repo", str(repo), "build", "--commit", "HEAD", "--out", str(out), *extra])
        return code, out, out.with_name("projektarbeit.findings.txt")

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_a_clean_tree_is_delivered(self):
        code, out, report = self.build(CLEAN)
        self.assertEqual(code, 0, report.read_text())
        self.assertTrue((out / "README.md").exists())
        self.assertIn("no finding", report.read_text())

    @unittest.skipUnless(GITLEAKS, "gitleaks is not installed")
    def test_one_finding_refuses_the_folder(self):
        code, out, report = self.build({**CLEAN, "docs/arc42/02-more.md": f"{LONG}\n"})
        self.assertEqual(code, 1)
        self.assertFalse(out.exists())
        self.assertIn("docs/arc42/02-more.md:1: [course-name]", report.read_text())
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

    def test_a_target_inside_the_repository_is_refused(self):
        with mock.patch("sys.stderr", io.StringIO()):
            self.assertEqual(fc.main(["build", "--commit", "HEAD", "--out", str(fc.REPO / "tmp-copy")]), 2)
        self.assertFalse((fc.REPO / "tmp-copy").exists())

    def test_a_target_that_is_not_empty_is_refused(self):
        out = self.tmp / "full"
        write(out, {"a.txt": "a\n"})
        with mock.patch("sys.stderr", io.StringIO()):
            self.assertEqual(fc.main(["build", "--commit", "HEAD", "--out", str(out)]), 2)


class SubmissionCheck(unittest.TestCase):
    """The rules this ticket added: each matches its stale statement and nothing on main."""

    def rule(self, rule_id: str):
        return next(r for r in sc.RULES if r[0] == rule_id)

    # {L} and {D} stand for the two words the rule needs, so that this file does not match it.
    WORDS = {"L": "lect" "urer", "D": "Doz" "ent"}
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
                self.assertTrue(pattern.search(sentence.format(**self.WORDS)))
        for sentence in self.TRUE:
            with self.subTest(true=sentence):
                self.assertFalse(pattern.search(sentence.format(**self.WORDS)))

    def test_sentences_no_pattern_decides_never_fail(self):
        """A that-clause, a contrast without a verb and a future are true or false by their meaning alone."""
        _, pattern, _, _ = self.rule("boundary-confirmed")
        for sentence in ("The {L} confirmed that a boundary is needed.", "The {L} confirmed that the boundary is commit 530f850.",
                         "Den Commit hat der {D} nicht best\u00e4tigt, die Grenze schon.", "Die Grenze wird vom {D}en best\u00e4tigt."):
            with self.subTest(open=sentence):
                self.assertFalse(pattern.search(sentence.format(**self.WORDS)))

    def test_a_claim_is_found_on_its_line_between_true_sentences(self):
        _, pattern, _, _ = self.rule("boundary-confirmed")
        text = "\n\n".join([self.TRUE[0], self.TRUE[1], self.CLAIMS[0], self.TRUE[2]]).format(**self.WORDS)
        self.assertEqual([text.count("\n", 0, m.start()) + 1 for m in pattern.finditer(text)], [5])

    def test_a_missing_copy_tool_is_stale(self):
        _, pattern, _, _ = self.rule("copy-tool-missing")
        self.assertTrue(pattern.search("There is no " + "copy tool on main."))
        self.assertTrue(pattern.search("kein " + "Kopier-Werkzeug auf main gefunden"))


if __name__ == "__main__":
    unittest.main()
