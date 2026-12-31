"""Tests of tools/docs_navigation.py. Standard library only:

    python3 -m unittest tools/test_docs_navigation.py
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docs_navigation as nav

CONFIG = """\
site_name: example
exclude_docs: |
  # a comment
  arc42/
  adr/00*.md
  *.json
  evidence/2026-01-09-left-out.md
markdown_extensions:
  - x:
      format: !!python/name:a.b.c
nav:
  - Contents: index.md  # the start page
CHAPTERS
  - "Decisions: all":
      - adr/README.md
      - 'It''s the first': adr/020-first.md
      - adr/021-second.md
  - Evidence:
      - evidence/README.md
      - Deep:
          - method/deep/page.md
  - Elsewhere: https://example.org
JOURNEY
plugins:
  - search
"""
REGISTER = "<!-- adr-register:start -->\n<!-- adr-register:end -->\n"
PAGES = {
    "index.md": "# Start\n\nHello.\n\n<!-- chapters:start -->\n<!-- chapters:end -->\n\n<!-- contents:start -->\n<!-- contents:end -->\n",
    "architecture/README.md": "# Architecture\n\n<!-- chapters:start -->\n<!-- chapters:end -->\n",
    "adr/README.md": f"# Register\n\n{REGISTER}\nBy hand.\n",
    "adr/020-first.md": "# ADR-020: First `a|b` [x](y.md)\n\n**Status:** accepted, done · **Date:** 2026-01-01\n\n"
                        "[r](../evidence/2026-01-02-b.md) and `[no](../evidence/2026-01-03-code.md)`\n\n"
                        "```\n[no](../evidence/2026-01-03-code.md)\n# no heading\n```\n",
    "adr/021-second.md": "# ADR-021: Second\ntext at once\n\n*Status: Accepted, with limits (2026-01-01: a) · Date: x*\n\n"
                         "[f](../evidence/2026-01-01-folder/), [h][ref], [out](../evidence/2026-01-09-left-out.md)\n\n"
                         "[deep](../evidence/2026-01-01-folder/sheet.md)\n\n[ref]: ../evidence/human-ratings.md#a\n",
    "evidence/README.md": "# Records\n\n<!-- evidence-records:start -->\n<!-- evidence-records:end -->\n",
    "evidence/2026-01-01-folder/README.md": "# A folder\n",
    "evidence/2026-01-01-folder/sheet.md": "# A sheet\n",
    "evidence/2026-01-02-b.md": "# B\n",
    "evidence/2026-01-03-code.md": "# Only in code\n",
    "evidence/2026-01-04-nobody.md": "# Nobody links it\n",
    "evidence/2026-01-09-left-out.md": "# Out\n",
    "evidence/human-ratings.md": "# Ratings\n\n## A\n",
    "method/deep/page.md": "# Deep page\n\nEnd without a line break",
}


class Case(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.docs = Path(folder.name) / "docs"
        for path, text in PAGES.items():
            self.write(path, text)
        self.config()

    def write(self, path: str, text: str) -> None:
        file = self.docs / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(text.encode())

    def read(self, path: str) -> str:
        return (self.docs / path).read_bytes().decode()

    def config(self, chapters: str = "", journey: str = "") -> None:
        self.write("mkdocs.yml", CONFIG.replace("CHAPTERS\n", chapters).replace("JOURNEY\n", journey))

    def run_script(self, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = nav.main(list(args), self.docs)
        return code, out.getvalue()

    def snapshot(self) -> dict[str, bytes]:
        return {str(f): f.read_bytes() for f in self.docs.rglob("*") if f.is_file()}


class Writes(Case):
    def test_neighbours_in_nav_order(self) -> None:
        self.assertEqual(self.run_script()[0], 0)
        first = self.read("adr/020-first.md")
        line = ("Previous: [Register](README.md) · [Contents](../index.md) · [Decision register](README.md) · "
                "Next: [ADR-021: Second](021-second.md)")
        self.assertEqual(first.count(line), 2)
        self.assertTrue(first.startswith("# ADR-020: First `a|b` [x](y.md)\n\n<!-- page-navigation-top:start -->\n\n" + line))
        self.assertTrue(first.endswith(line + "\n\n<!-- page-navigation-end:end -->\n"))
        self.assertEqual(self.read("index.md").count("Next: [Register](adr/README.md)"), 2)
        self.assertNotIn("Previous", self.read("index.md"))
        self.assertNotIn("Next", self.read("method/deep/page.md"))

    def test_only_blocks_are_added(self) -> None:
        self.run_script()
        for path in ("adr/020-first.md", "adr/021-second.md", "method/deep/page.md"):
            text = nav.without_navigation(self.read(path))
            self.assertEqual([x for x in text.split("\n") if x], [x for x in PAGES[path].split("\n") if x], path)
        for path in ("evidence/2026-01-02-b.md", "evidence/human-ratings.md"):
            self.assertEqual(self.read(path), PAGES[path])

    def test_second_run_changes_nothing(self) -> None:
        self.run_script()
        before = self.snapshot()
        self.assertEqual(self.run_script("--check")[0], 0)
        self.assertEqual(self.run_script(), (0, "docs_navigation: 0 page(s) written\n"))
        self.assertEqual(self.snapshot(), before)

    def test_line_ends_stay(self) -> None:
        self.write("method/deep/page.md", "# Deep page\r\n\r\nText\r\n")
        self.run_script()
        self.assertNotIn("\n", self.read("method/deep/page.md").replace("\r\n", ""))
        self.assertEqual(self.run_script("--check")[0], 0)

    def test_register(self) -> None:
        self.run_script()
        text = self.read("adr/README.md")
        self.assertIn("| [ADR-020](020-first.md) | First `a\\|b` x | accepted, done |", text)
        self.assertIn("| [ADR-021](021-second.md) | Second | Accepted, with limits |", text)
        self.assertIn("\nBy hand.\n", text)

    def test_evidence_list(self) -> None:
        self.run_script()
        rows = [line for line in self.read("evidence/README.md").split("\n") if line.startswith("| ") and "](" in line]
        self.assertEqual(rows, ["| running | [Ratings](human-ratings.md) |", "| 2026-01-01 | [A folder](2026-01-01-folder/README.md) |",
                                "| 2026-01-02 | [B](2026-01-02-b.md) |"])

    def test_a_record_leaves_the_list_with_its_last_link(self) -> None:
        self.run_script()
        self.write("adr/020-first.md", self.read("adr/020-first.md").replace("[r](../evidence/2026-01-02-b.md)", "r"))
        self.assertIn("evidence-records is stale", self.run_script("--check")[1])
        self.run_script()
        self.assertNotIn("2026-01-02-b.md", self.read("evidence/README.md"))

    def test_no_chapter_no_announcement(self) -> None:
        self.run_script()
        self.assertIn("<!-- chapters:start -->\n<!-- chapters:end -->\n", self.read("index.md"))
        self.assertIn("### Decisions: all\n\n- [Register](adr/README.md)\n- [ADR-020", self.read("index.md"))
        self.assertIn("### Evidence\n\n- [Records](evidence/README.md)\n- [Deep page](method/deep/page.md)\n", self.read("index.md"))

    def test_chapters_and_a_page_beside_the_groups(self) -> None:
        self.write("architecture/01-goals.md", "# Goals\n\n## What it is for\n\n```\n## no\n```\n\n## Übersicht\n\n## Twice\n\n### x\n\n## Twice\n")
        self.write("architecture/02-decisions.md", f"# 2. Decisions\n\n{REGISTER}")
        self.write("journey.md", "# The journey\n")
        self.config("  - Architecture:\n      - architecture/01-goals.md\n      - Nine: architecture/02-decisions.md\n", "  - journey.md\n")
        self.run_script()
        index = self.read("index.md")
        self.assertIn("### Architecture\n\n- [1. Goals](architecture/01-goals.md)\n    - [What it is for](architecture/01-goals.md#what-it-is-for)\n"
                      "    - [Übersicht](architecture/01-goals.md)\n    - [Twice](architecture/01-goals.md#twice)\n"
                      "    - [Twice](architecture/01-goals.md)\n- [2. Decisions](architecture/02-decisions.md)\n", index)
        self.assertIn("### Further pages\n\n- [The journey](journey.md)\n", index)
        self.assertNotIn("### Architecture", self.read("architecture/README.md"))
        self.assertIn("- [2. Decisions](02-decisions.md)", self.read("architecture/README.md"))
        self.assertIn("| [ADR-020](../adr/020-first.md) |", self.read("architecture/02-decisions.md"))
        self.assertIn("Previous: [2. Decisions](../architecture/02-decisions.md)", self.read("adr/README.md"))
        self.assertIn("Next: [1. Goals](architecture/01-goals.md)", index)

    def test_a_page_that_left_the_nav_loses_its_lines(self) -> None:
        self.run_script()
        self.write("mkdocs.yml", self.read("mkdocs.yml").replace("          - method/deep/page.md\n", "          - https://example.org\n"))
        self.assertIn("method/deep/page.md: navigation lines on a page that is not in the nav", self.run_script("--check")[1])
        self.run_script()
        self.assertEqual(self.read("method/deep/page.md"), PAGES["method/deep/page.md"] + "\n")

    def test_text_after_the_last_line_moves_the_line(self) -> None:
        self.run_script()
        self.write("method/deep/page.md", self.read("method/deep/page.md") + "\n## Later\n")
        self.assertIn("does not stand in its place", self.run_script("--check")[1])
        self.run_script()
        self.assertIn("End without a line break\n\n## Later\n\n<!-- page-navigation-end:start -->", self.read("method/deep/page.md"))


class Check(Case):
    def setUp(self) -> None:
        super().setUp()
        self.run_script()

    def finds(self, path: str, old: str, new: str, *told: str) -> None:
        self.assertIn(old, self.read(path))
        self.write(path, self.read(path).replace(old, new, 1))
        before = self.snapshot()
        code, out = self.run_script("--check")
        self.assertEqual(code, 1)
        for words in told:
            self.assertIn(words, out)
        self.assertEqual(self.snapshot(), before, "--check wrote")

    def test_missing_block(self) -> None:
        text = self.read("method/deep/page.md")
        block = text[text.index("<!-- page-navigation-top:start") : text.index("<!-- page-navigation-top:end")] + "<!-- page-navigation-top:end -->\n"
        self.finds("method/deep/page.md", block, "", "method/deep/page.md: the block page-navigation-top is missing")

    def test_changed_line(self) -> None:
        self.finds("adr/020-first.md", "Next: [ADR-021", "Next: [ADR-022", "adr/020-first.md: the block page-navigation-top is stale")

    def test_status_changed(self) -> None:
        self.finds("adr/021-second.md", "Accepted, with limits", "Closed", "adr/README.md: the block adr-register is stale")

    def test_title_changed(self) -> None:
        self.finds("adr/021-second.md", "Second", "Other", "index.md: the block contents is stale", "020-first.md: the block page-navigation-end is stale",
                   "adr/README.md: the block adr-register is stale")

    def test_nav_entry_added(self) -> None:
        self.write("method/new.md", "# New\n")
        self.finds("mkdocs.yml", "  - Evidence:\n", "  - method/new.md\n  - Evidence:\n", "method/new.md: the block page-navigation-top is missing",
                   "index.md: the block contents is stale", "adr/021-second.md: the block page-navigation-end is stale")

    def test_text_beside_a_line_counts_as_stale(self) -> None:
        self.finds("adr/020-first.md", "\n\n<!-- page-navigation-top:end -->", "\nmine\n\n<!-- page-navigation-top:end -->", "page-navigation-top is stale")

    def test_a_link_to_a_heading_as_gitlab_and_github_name_it(self) -> None:
        self.write("evidence/human-ratings.md", '# Ratings\n\n## 14 · 71 Sätze, `a_b`\n\n## A\n\n## Twice\n\n## Twice\n\n<a id="own"></a>\n\n```\n## code\n```\n')
        for name, told in (
            ("14--71-sätze-a_b", ""), ("14--71-s%C3%A4tze-a_b", ""), ("twice", ""), ("twice-1", ""), ("own", ""),
            ("14-71-sätze-a_b", ", write #14--71-sätze-a_b"), ("14--71-satze-a_b", ""), ("twice_1", ""), ("twice-2", ""), ("code", ""),
        ):
            with self.subTest(name):
                self.write("evidence/2026-01-03-code.md", f"# Page\n\n`[no](human-ratings.md#gone)` [a](human-ratings.md#{name}) [b](gone.md#x) [c](#page)\n")
                code, out = self.run_script("--check")
                good = name in ("14--71-sätze-a_b", "14--71-s%C3%A4tze-a_b", "twice", "twice-1", "own")
                self.assertEqual(code, 0 if good else 1, out)
                if not good:
                    self.assertIn(f"docs/evidence/2026-01-03-code.md:3: GitLab and GitHub find no heading #{name}{told}\n", out)

    def test_the_sealed_page_and_the_readme_beside_the_docs(self) -> None:
        self.write(nav.SEALED[0], "# Plan\n\n[a](#gone)\n")
        self.assertEqual(self.run_script("--check")[0], 0)
        self.write("../README.md", "# Top\n\n[a](docs/adr/README.md#gone)\n")
        self.assertIn("README.md:3: GitLab and GitHub find no heading #gone\n", self.run_script("--check")[1])


class Refuses(Case):
    """What the script cannot read safely is named, and no page is touched."""

    def refused(self, *told: str) -> None:
        before = self.snapshot()
        for args in ((), ("--check",)):
            code, out = self.run_script(*args)
            self.assertEqual(code, 1, out)
            for words in told:
                self.assertIn(words, out)
        self.assertEqual(self.snapshot(), before)

    def test_half_a_block(self) -> None:
        for broken in ("<!-- page-navigation-top:start -->\n", "<!-- page-navigation-top:end -->\n", REGISTER + REGISTER,
                       "<!-- adr-register:start -->\n<!-- chapters:start -->\n<!-- adr-register:end -->\n<!-- chapters:end -->\n"):
            with self.subTest(broken):
                self.write("method/deep/page.md", f"# Deep page\n\nBefore.\n\n{broken}\nAfter.\n")
                self.refused("method/deep/page.md:")

    def test_markers_in_a_code_block_are_text(self) -> None:
        page = f"# Deep page\n\n```\n<!-- page-navigation-top:start -->\n{REGISTER}```\n"
        self.write("method/deep/page.md", page)
        self.assertEqual(self.run_script()[0], 0)
        self.assertEqual(nav.without_navigation(self.read("method/deep/page.md")), page)

    def test_open_code_block(self) -> None:
        self.write("method/deep/page.md", "# Deep page\n\n```\nnever closed\n")
        self.refused("a code block or a comment is open")

    def test_missing_parts(self) -> None:
        for path, text, told in (
            ("method/deep/page.md", "no heading\n", "no heading of the first level"),
            ("adr/021-second.md", "# ADR-021: Second\n\nNo state.\n", "no status line"),
            ("adr/021-second.md", "# ADR-031: Second\n\n*Status: Accepted*\n", "number of the file name"),
            ("adr/README.md", "# Register\n", "the block adr-register is missing"),
            ("index.md", PAGES["index.md"].replace("chapters", "chapter"), "the block chapters is missing"),
        ):
            with self.subTest(told):
                old = self.read(path)
                self.write(path, text)
                self.refused(told)
                self.write(path, old)

    def test_nav_that_does_not_fit(self) -> None:
        self.write("architecture/01-goals.md", "# Goals\n")
        self.write("architecture/03-context.md", "# Context\n")
        for chapters, told in (
            ("  - architecture/01-goals.md\n  - architecture/03-context.md\n", "do not stand as 1, 2, 3"),
            ("  - gone.md\n", "there is no such page"),
            ("  - adr/020-first.md\n", "stands there twice"),
            ("  - evidence/2026-01-09-left-out.md\n", "exclude_docs leaves it out"),
            ("  - {Title: index.md}\n", "neither a group"),
            ("  - picture.png\n", "neither a group"),
        ):
            with self.subTest(told):
                self.config(chapters)
                self.refused(told)


class Patterns(unittest.TestCase):
    def test_exclude_docs(self) -> None:
        for path, pattern, out in (
            ("arc42/01.md", "arc42/", True), ("adr/arc42/x.md", "arc42/", True), ("arc42", "arc42/", False),
            ("adr/legacy/a/b.md", "adr/legacy/", True), ("x/adr/legacy/a.md", "adr/legacy/", False),
            ("adr/001-a.md", "adr/00*.md", True), ("adr/020-a.md", "adr/00*.md", False), ("adr/00/x.md", "adr/00*.md", False),
            ("evidence/x/data.json", "*.json", True), ("evidence/x.jsonl", "*.json", False), ("summary.md", "summary.md", True),
        ):
            with self.subTest(path=path, pattern=pattern):
                self.assertEqual(nav.excluded(path, [pattern]), out)

    def test_the_documentation_itself(self) -> None:
        self.assertEqual(nav.problems(), [])


if __name__ == "__main__":
    unittest.main()
