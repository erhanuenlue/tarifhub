"""Count what the BAG pre-publication for 1 January 2027 adds to the Z4 test set, showing none
of it (``CURATOR-RULES-v2.md``, rules 8 to 11; ADR-036).

The count reads one document: the commentary the 2027 manifest pins by SHA-256
(``data/manifests/bag-al-2027.json``). The manifest must hash to its pin in ``z4_questions.py``
before it names a document, the commentary's bytes are hashed against their manifest entry
before a page is extracted, and a manifest that lists a commentary of an earlier edition is
refused: the count is not a way to read development or test material.

* **Sections and sentences** are cut as the records of the shared split were cut
  (:func:`mention_rows`). The two scripts that built those records are not in this repository
  (``finetune-probe/scripts/commentary_mentions.py`` and ``count_records.py``): their section
  rule and their table-of-contents gate are carried here, their sentence splitter and code
  pattern are the copies ``change_extractor.py`` holds. Tests hold the rule against worked
  examples; how far it reproduces the split's own projection (``split/records-meta.json``) on
  commentaries without a test family is recorded in ``z4/README.md``.
* **Families** are formed by the shared split's own function (``split/freeze_split.py``,
  ``families`` with ``LINK_MAX_CODES``): sections that name a common code in a sentence with
  at most 3 codes, as connected components. A family gets its ``C27`` number in the order of
  its first section in the document (rule 9).
* **Rule 10** removes a family that names a demo position or a code of a split family of role
  ``dev``, ``train`` or ``excluded``. **Rule 11** counts a remaining family that shares a code
  with a ``test`` family of the split as merged into it: no new family.

The report holds totals and hashes only: no row, number or outcome of a single family. What
rules 10 and 11 decided for each family (its ``C27`` number, how many sections and codes it has,
the outcome) goes to a local file that git does not take (``z4-2027-families.local.json``), which
names the report by its SHA-256. The command refuses, before it reads the commentary, a path for
that file which git would take: one in a work tree that no ignore rule covers, or a file git
already holds. Neither file names a position code, a heading or a family of the split; the command
prints totals only, and a refusal is printed by its kind, never by its message.

    python3 tools/commentary_rag/z4/z4_count_2027.py --downloaded <ISO date or time>
        # run with the ingestion environment; rewrites z4-2027-count.json and the local detail
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import os
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "split"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import corpus
import freeze_split
import passage_index as pi
import z4_questions as zq
from tarifhub_ingest.ingestion import manifest as manifest_io

HERE = Path(__file__).resolve().parent
MANIFEST = zq.REPO / "data" / "manifests" / "bag-al-2027.json"
REPORT = HERE / "z4-2027-count.json"
FORMAT = "tarifhub-z4-2027-count/1"
FAMILIES = zq.FAMILIES_2027  # each family's row: a local file, never committed
FROM = f"{zq.SEALED_YEAR}-01-01"  # the reserved slot of the split: sources effective from here
SLOT = "sealed-2027"
TARGET = {"questions": 30, "families": 8}  # ZB1 Table 2 (Z4); SPEZIFIKATIONEN Z4
PER_FAMILY = 4  # curator rule 13: at most four questions a family
EXPOSED_ROLES = ("dev", "train", "excluded")

# The section rule of finetune-probe/scripts/commentary_mentions.py, which cut the records the
# split's families were formed from. A heading is a line "2.5 Title" or "2. Title" (no date such
# as "1. Januar") shorter than 130 characters, or a number on a line of its own followed by its
# title; a section's key is the number and the first 90 characters of the title.
_MONTHS = "Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember"
_HEAD = re.compile(rf"^\s*(\d(?:\.\d{{1,2}})?)\.?\s+(?!(?:{_MONTHS})\b)([A-ZÄÖÜ«„\"].{{2,}})$")
_LONE = re.compile(r"^\s*(\d\.\d{1,2}\.?|\d\.)\s*$")
_TITLE_START = re.compile(r"[A-ZÄÖÜ«„\"]")
_DOT_LEADER = re.compile(r"\.{5,}")
# The gate of finetune-probe/scripts/count_records.py: such a sentence is no record.
_CONTENTS = re.compile(r"\.{5,}|Inhaltsverzeichnis")
_HEAD_BELOW = 130
_TITLE_CHARS = 90
BEFORE_FIRST = "0 (vor erstem Abschnitt)"  # the key of what stands before the first heading


class NotAdmitted(ValueError):
    """The manifest, a document's bytes or the split do not admit a count: nothing is counted.

    ``findings`` says how many problems there were. Their wording is not part of the message:
    a parser's finding can quote the document."""

    def __init__(self, what: str, findings: int = 1) -> None:
        super().__init__(what)
        self.findings = findings


def count(manifest: Path = MANIFEST, *, split: Mapping | None = None) -> tuple[dict, list[dict]]:
    """The count over the 2027 commentary ``manifest`` pins, against ``split`` (the frozen split
    by default, refused unless it hashes to its pin; a split given here is an invented one, and
    the report then carries no split hash). ``manifest`` must be the pinned 2027 manifest
    (``z4_questions.MATERIAL_2027_SHA256``): another one is refused before a document is read.

    Returns the report, totals and hashes only, and apart from it each family's row: its ``C27``
    number, its numbers of sections and codes and what rules 10 and 11 decided."""

    frozen = split is None
    split = zq.load_split() if frozen else split
    exposed, test = _split_codes(split)
    manifest = Path(manifest)
    # the manifest is the only admission, and it is the pinned one: checked on its own bytes
    # before it names a document
    try:
        pinned = hashlib.sha256(manifest.read_bytes()).hexdigest() == zq.MATERIAL_2027_SHA256
    except OSError:
        raise NotAdmitted("the manifest is not readable") from None
    if not pinned:
        raise NotAdmitted("the manifest is not the pinned 2027 manifest")
    try:
        sources = pi.sources_from_manifest(manifest)  # reads the manifest, no document
    except pi.PassageIndexError as refused:
        raise NotAdmitted("the manifest is not readable", len(refused.problems)) from None
    if len(sources) != 1 or sources[0].valid_from < FROM:
        raise NotAdmitted("the manifest does not list one commentary, effective from 2027")
    [source] = sources
    # the bytes are hashed against their manifest entry before a page is extracted
    data, found = manifest_io._verify(source.root, source.document, keep=True)
    if found or data is None or hashlib.sha256(data).hexdigest() != source.sha256:
        raise NotAdmitted("the commentary's bytes are not its manifest entry's", len(found) or 1)
    executable = shutil.which("pdftotext")
    if executable is None:
        raise NotAdmitted("pdftotext not found: install poppler")
    pages, problem = corpus._extract_pages(executable, data)
    if problem:
        raise NotAdmitted("pdftotext could not read the commentary")
    rows, sections = mention_rows(pages, source.edition)
    place = {f"{source.edition}|{section}": n for n, section in enumerate(sections)}
    formed = freeze_split.families(rows, freeze_split.LINK_MAX_CODES)
    formed.sort(key=lambda fam: min(place[key] for key in fam["sections"]))
    if len(formed) > 99:
        raise NotAdmitted("more families than the C27 numbering holds")
    curated = []
    for number, fam in enumerate(formed, start=1):
        codes = set(fam["codes"])
        if fam["demo_relative"] or codes & exposed:
            outcome = "removed"
        elif codes & test:
            outcome = "merged"
        else:
            outcome = "new"
        curated.append(
            {
                "family_id": f"C27-{number:02d}",
                "sections": len(fam["sections"]),
                "codes": len(codes),
                "outcome": outcome,
            }
        )
    outcomes = [fam["outcome"] for fam in curated]
    families = sum(1 for f in split["families"] if f["role"] == "test") + outcomes.count("new")
    report = {
        "format": FORMAT,
        "manifest": {
            "file": manifest.name,
            "sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        },
        "commentary": {
            "sha256": source.sha256,
            "effective_dates": list(source.effective_dates),
            "pages": len(pages),
        },
        "split_sha256": zq.SPLIT_SHA256 if frozen else None,
        "curator_rules_sha256": zq.CURATOR_RULES_V2_SHA256,
        "method": {
            "sections_and_sentences": "as the split's records were cut: the section rule and "
            "the table-of-contents gate of finetune-probe/scripts (commentary_mentions.py, "
            "count_records.py), the sentence splitter and code pattern of change_extractor.py",
            "families": "split/freeze_split.py families(), link_max_codes "
            f"{freeze_split.LINK_MAX_CODES}",
            "rules": "CURATOR-RULES-v2.md, rules 9 to 11",
        },
        "sections": {
            "numbered": sum(1 for section in sections if section != BEFORE_FIRST),
            "naming_a_code": len({row["section"] for row in rows}),
        },
        "families": {
            "formed": len(curated),
            "removed_as_exposed": outcomes.count("removed"),
            "merged_into_a_test_family": outcomes.count("merged"),
            "new": outcomes.count("new"),
        },
        "target": dict(TARGET),
        "with_the_split_s_test_families": {
            "families": families,
            "questions_at_most": PER_FAMILY * families,
        },
        "target_reachable": families >= TARGET["families"]
        and PER_FAMILY * families >= TARGET["questions"],
    }
    return report, curated


def mention_rows(pages: Sequence[str], source: str) -> tuple[list[dict], list[str]]:
    """One row per sentence and code of a commentary's ``pages`` (as ``pdftotext`` gives them),
    in the form ``freeze_split.families`` reads, and the section keys in document order.

    A page with two or more dot-leader lines is a table of contents: it is skipped, its
    sentences still count for the sentence numbers, and the section falls back to
    ``BEFORE_FIRST``. Sentences are cut per section and page; a section runs on over pages. A
    sentence with a dot leader or the word Inhaltsverzeichnis gives no row and still counts.
    """

    rows: list[dict] = []
    sections: list[str] = []
    section = BEFORE_FIRST
    sentence = 0
    for number, page in enumerate(pages, start=1):
        lines = page.split("\n")
        if sum(1 for line in lines if _DOT_LEADER.search(line)) >= 2:
            sentence += len(ce.split_sentences(ce.normalize(page)))
            section = BEFORE_FIRST
            continue
        blocks: dict[str, list[str]] = {}
        for i, line in enumerate(lines):
            section = _heading(lines, i) or section
            blocks.setdefault(section, []).append(line)
        for key, block in blocks.items():
            if key not in sections:
                sections.append(key)
            text = ce.normalize("\n".join(block))
            for start, end in ce.split_sentences(text):
                sentence += 1
                if _CONTENTS.search(text[start:end]):
                    continue
                named = sorted({code for code, _, _ in ce.mentions(text[start:end])})
                rows += [
                    {
                        "source": source,
                        "section": key,
                        "page": number,
                        "sentence_id": f"{source}/p{number}/n{sentence}",
                        "code": code,
                        "codes_in_sentence": len(named),
                        "pair": None,
                        "labelled": False,
                    }
                    for code in named
                ]
    return rows, sections


def _heading(lines: Sequence[str], i: int) -> str | None:
    """The key of the section that starts at ``lines[i]``, or None when it is no heading."""

    line = lines[i]
    head = _HEAD.match(line)
    if head and len(line) < _HEAD_BELOW:
        return f"{head[1]} {ce.normalize(head[2])[:_TITLE_CHARS]}"
    lone = _LONE.match(line)
    if lone:
        title = next((later for later in lines[i + 1 : i + 4] if later.strip()), "")
        if (
            title
            and len(title) < _HEAD_BELOW
            and _TITLE_START.match(title.strip())
            and not _LONE.match(title)
        ):
            return f"{lone[1].rstrip('.')} {ce.normalize(title)[:_TITLE_CHARS]}"
    return None


def render(report: Mapping) -> bytes:
    """The report as committed: UTF-8 JSON, one-space indent, trailing newline."""

    return (json.dumps(report, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def _split_codes(split: Mapping) -> tuple[set[str], set[str]]:
    """The codes of the split's exposed families and of its test families; a split without the
    reserved 2027 slot, or with a role the rules do not name, is refused."""

    if not any(slot.get("slot") == SLOT for slot in split.get("reserved", ())):
        raise NotAdmitted("the split reserves no slot for the 2027 material")
    exposed: set[str] = set()
    test: set[str] = set()
    for fam in split["families"]:
        if fam["role"] == "test":
            test |= set(fam["codes"])
        elif fam["role"] in EXPOSED_ROLES:
            exposed |= set(fam["codes"])
        else:
            raise NotAdmitted("the split holds a family of a role the rules do not name")
    return exposed, test


def _iso(value: str) -> str:
    dt.datetime.fromisoformat(value)  # a date, or a time with its offset
    return value


def _git_would_take(path: Path) -> bool:
    """Whether git could take ``path`` into a repository: it lies in a work tree and no ignore
    rule there covers it, or git already holds it. A path outside every work tree is not taken;
    when git cannot answer, the path counts as taken, so the count refuses rather than guesses."""

    path = path.resolve()
    folder = path.parent
    while not folder.is_dir():
        folder = folder.parent
    env = {**os.environ, "LC_ALL": "C"}

    def git(where: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", "-C", str(where), *args], capture_output=True, text=True, env=env
        )

    try:
        top = git(folder, "rev-parse", "--show-toplevel")
        if top.returncode != 0:
            return not top.stderr.startswith("fatal: not a git repository")
        root = Path(top.stdout.strip()).resolve()
        # asked from the top of the work tree, where the path is relative to; without
        # --no-index, a file git already holds is not ignored, whatever the rules say
        return git(root, "check-ignore", "-q", "--", str(path.relative_to(root))).returncode != 0
    except (OSError, ValueError):
        return True


def main(argv: list[str] | None = None) -> int:
    """Count over the pinned 2027 commentary, write the report and, apart from it, each family's
    row to the local detail; print totals only.

    Exit 2 when the count is refused: the refusal is printed by its kind and the number of its
    findings, and nothing is written. A path for the local detail that git would take is refused
    before the commentary is read. Any other error is printed by its kind only (exit 1): a
    message or a traceback could quote the document.
    """

    parser = argparse.ArgumentParser(description="Z4: count the 2027 pre-publication's families.")
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--out", type=Path, default=REPORT)
    parser.add_argument(
        "--families",
        type=Path,
        default=FAMILIES,
        help="where each family's row goes: a local file git does not take, never committed",
    )
    parser.add_argument(
        "--downloaded",
        type=_iso,
        required=True,
        help="when the pinned documents were downloaded, an ISO date or time (the manifest has "
        "no field for it)",
    )
    args = parser.parse_args(argv)
    if _git_would_take(args.families):
        print(
            f"refused: git would take {args.families.name} (a work tree with no ignore rule for "
            "it, or a file git holds); nothing was read or written"
        )
        return 2
    try:
        report, families = count(args.manifest)
    except NotAdmitted as refused:
        print(f"refused: {type(refused).__name__}, {refused.findings} finding(s), not printed")
        return 2
    except Exception as error:  # noqa: BLE001 - its message may quote the commentary
        print(f"stopped: {type(error).__name__}; its message is not printed")
        return 1
    report = {**report, "downloaded": args.downloaded}
    written = render(report)
    args.out.write_bytes(written)
    detail = {
        "format": zq.FAMILIES_FORMAT,
        "count_sha256": hashlib.sha256(written).hexdigest(),
        "families": families,
    }
    args.families.write_bytes(render(detail))
    sections, families = report["sections"], report["families"]
    total = report["with_the_split_s_test_families"]
    print(
        f"{sections['numbered']} numbered sections, {sections['naming_a_code']} name a code; "
        f"{families['formed']} families formed: {families['removed_as_exposed']} removed as "
        f"exposed, {families['merged_into_a_test_family']} merged into a test family, "
        f"{families['new']} new"
    )
    print(
        f"with the split's test families: {total['families']} families, at most "
        f"{total['questions_at_most']} questions; {TARGET['questions']} questions over "
        f"{TARGET['families']} families "
        f"{'reachable' if report['target_reachable'] else 'not reachable'}"
    )
    print(
        f"wrote {args.out.name}; each family's row is in {args.families.name}, a local file git "
        "does not take, and is not printed"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
