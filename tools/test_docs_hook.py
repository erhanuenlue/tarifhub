"""Tests of tools/docs_hook.py: each builds a small site with MkDocs and reads the pages. They need the packages of
the CI job `docs` (see docs/mkdocs.yml and .github/workflows/ci.yml) and skip without them:

    uv run --no-project --with "mkdocs<2" --with "mkdocs-material>=9,<10" \\
        --with "mkdocs-enumerate-headings-plugin<1" python -m unittest tools/test_docs_hook.py
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
CONFIG = """\
site_name: example
docs_dir: .
site_dir: ../site
repo_url: https://github.com/someone/example
exclude_docs: |
  arc42/
  *.json
  *.mp4
nav:
  - Contents: index.md
  - architecture/01-goals.md
  - adr/README.md
  - page.md
hooks:
  - ../tools/docs_hook.py
plugins:
  - enumerate-headings:
      include: ["architecture/[0-9]*.md"]
"""
REPO = "https://github.com/someone/example"
PAGES = {
    "docs/mkdocs.yml": CONFIG,
    "docs/index.md": "# Start\n\n<!-- chapters:start -->\n<!-- chapters:end -->\n\n<!-- contents:start -->\n<!-- contents:end -->\n",
    "docs/architecture/README.md": "# Architecture\n\n<!-- chapters:start -->\n<!-- chapters:end -->\n",
    "docs/architecture/01-goals.md": "# Goals\n\n[readme](../../README.md)\n\n## Aim\n",
    "docs/adr/README.md": "# Register\n\n<!-- adr-register:start -->\n<!-- adr-register:end -->\n",
    "docs/evidence/README.md": "# Records\n\n<!-- evidence-records:start -->\n<!-- evidence-records:end -->\n\n## Für alle\n\n## 14 · 71 für x\n",
    "docs/evidence/raw/data.json": "{}\n",
    "docs/evidence/raw/film.mp4": "film",
    "docs/evidence/raw/a b.json": "{}\n",
    "docs/arc42/old.md": "# Old\n\n## Für x\n",
    "docs/picture.png": "png",
    "docs/page.md": "# Page\n\nText.\n",
    "README.md": "# Top\n",
    "services/x/main.py": "",
}


@unittest.skipUnless(importlib.util.find_spec("mkdocs") and importlib.util.find_spec("mkdocs_enumerate_headings_plugin"), "MkDocs is not installed")
class Site(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "example"
        for path, text in PAGES.items():
            self.write(path, text)
        for tool in ("docs_navigation.py", "docs_hook.py"):
            (self.root / "tools").mkdir(exist_ok=True)
            shutil.copy(TOOLS / tool, self.root / "tools")

    def write(self, path: str, text: str) -> None:
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text, encoding="utf-8")

    def build(self, page: str = PAGES["docs/page.md"], script: bool = True) -> tuple[int, str]:
        self.write("docs/page.md", page)
        if script:
            subprocess.run([sys.executable, "tools/docs_navigation.py"], cwd=self.root, check=True, capture_output=True)
        run = subprocess.run([sys.executable, "-m", "mkdocs", "build", "-f", "docs/mkdocs.yml", "--strict"], cwd=self.root,
                             check=False, capture_output=True, text=True)
        return run.returncode, run.stdout + run.stderr

    def html(self, path: str) -> str:
        return (self.root / "site" / path).read_text(encoding="utf-8")

    def link(self, written: str) -> str:
        """The address on the site for a link of docs/page.md."""
        code, log = self.build(f"# Page\n\nHere is [the link]({written}).\n\n## Für\n")
        self.assertEqual(code, 0, log)
        return re.search(r'<a href="([^"]*)">the link</a>', self.html("page/index.html")).group(1)

    def test_links_that_leave_the_site(self) -> None:
        for written, address in (
            ("../README.md", f"{REPO}/blob/main/README.md"),
            ("../services/x/main.py#L3", f"{REPO}/blob/main/services/x/main.py#L3"),
            ("../services/x", f"{REPO}/tree/main/services/x"),
            ("../services/", f"{REPO}/tree/main/services"),
            ("../", f"{REPO}/tree/main"),
            ("evidence/raw/", f"{REPO}/tree/main/docs/evidence/raw"),
            ("evidence/raw/data.json", f"{REPO}/blob/main/docs/evidence/raw/data.json"),
            ("evidence/raw/a%20b.json", f"{REPO}/blob/main/docs/evidence/raw/a%20b.json"),
            ("arc42/old.md#für-x", f"{REPO}/blob/main/docs/arc42/old.md#f%C3%BCr-x"),
        ):
            with self.subTest(written):
                self.assertEqual(self.link(written).replace("ü", "%C3%BC"), address)

    def test_links_inside_the_site_stay(self) -> None:
        for written, address in (
            ("adr/README.md", "../adr/"), ("adr/", "../adr/"), ("evidence", "../evidence/"), ("picture.png", "../picture.png"),
            ("architecture/01-goals.md#aim", "../architecture/01-goals/#aim"), ("#für", "#fur"),
            ("evidence/README.md#für-alle", "../evidence/#fur-alle"), ("evidence/README.md#f%C3%BCr-alle", "../evidence/#fur-alle"),
            ("evidence/README.md#14--71-für-x", "../evidence/#14-71-fur-x"),
            ("https://example.org/a.json", "https://example.org/a.json"), ("mailto:a@example.org", "mailto:a@example.org"),
        ):
            with self.subTest(written):
                self.assertEqual(self.link(written), address)

    def test_a_link_around_a_picture_and_by_reference(self) -> None:
        code, log = self.build("# Page\n\n[![film](picture.png)](evidence/raw/film.mp4)\n\n[ref][r] and <me@example.org>\n\n[r]: ../README.md\n")
        self.assertEqual(code, 0, log)
        html = self.html("page/index.html")
        self.assertIn(f'<a href="{REPO}/blob/main/docs/evidence/raw/film.mp4"><img alt="film" src="../picture.png"', html)
        self.assertIn(f'<a href="{REPO}/blob/main/README.md">ref</a>', html)

    def test_code_is_no_link(self) -> None:
        code, log = self.build("# Page\n\n`[a](../gone.md)`\n\n```\n[a](../gone.md)\n```\n")
        self.assertEqual(code, 0, log)
        self.assertIn("[a](../gone.md)", self.html("page/index.html"))

    def test_what_does_not_exist_fails(self) -> None:
        for written in ("gone.md", "../gone.md", "../gone", "gone/", "evidence/raw/gone.json", "../services/gone/", "../../example.txt", "../..", "../../.."):
            with self.subTest(written):
                (self.root.parent / "example.txt").write_text("exists, but outside the repository")
                code, log = self.build(f"# Page\n\n[the link]({written})\n")
                self.assertEqual(code, 1, log)
                self.assertIn(f"'{written}'", log)

    def test_navigation_lines_stay_out(self) -> None:
        self.assertEqual(self.build()[0], 0)
        self.assertIn("Previous: [", (self.root / "docs/page.md").read_text())
        self.assertNotIn("Previous: ", self.html("page/index.html"))
        self.assertNotIn("page-navigation", self.html("page/index.html"))
        self.assertIn('href="page/">Page</a>', self.html("index.html"))

    def test_only_chapters_have_numbers(self) -> None:
        self.assertEqual(self.build("# Page\n\n## Part\n")[0], 0)
        self.assertRegex(self.html("architecture/01-goals/index.html"), r"<h1[^>]*><span class=['\"]enumerate-heading[^>]*>1\.? ?</span>")
        self.assertIn(f'href="{REPO}/blob/main/README.md"', self.html("architecture/01-goals/index.html"))
        self.assertNotIn("enumerate-heading", self.html("page/index.html"))

    def test_a_missing_or_stale_block_fails(self) -> None:
        code, log = self.build(script=False)
        self.assertEqual(code, 1)
        self.assertIn("docs/page.md: the block page-navigation-top is missing", log)
        self.assertEqual(self.build()[0], 0)
        broken = (self.root / "docs/page.md").read_text().replace("<!-- page-navigation-end:end -->", "")
        code, log = self.build(broken, script=False)
        self.assertEqual(code, 1)
        self.assertIn("has no end line", log)


if __name__ == "__main__":
    unittest.main()
