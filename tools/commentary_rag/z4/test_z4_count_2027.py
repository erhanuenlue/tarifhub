"""Offline tests of the count over the 2027 pre-publication (``z4_count_2027``).

Everything here is invented: one commentary "per 1. Januar 2027" written into a temporary
folder as a PDF (the positions 9101.00 to 9304.00 exist in no list) and a split written by the
test. The expected counts are worked out by hand from the invented pages below. No real
commentary, nothing of the BAG pre-publication, no model, no network; the frozen split of the
repository is not read.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus
import z4_count_2027 as zc
import z4_questions as zq
from test_z4_evaluation import MIXED, MIXED_PAGES, pin_material, pin_split, write_manifest

EDITION = "2027-01-01"
# Section by section, what the invented commentary names:
#   2.1 and 2.2 share 9202.00 in sentences with at most 3 codes        -> one family, new
#   2.3 names 9101.00, a code of the invented split's dev family       -> removed (rule 10)
#   2.4 names 9105.00, a code of the invented split's test family      -> merged (rule 11)
#   2.5 names four codes in one sentence, which links nothing          -> a family of its own
#   2.6 names 9304.00 alone; 2.5 named it among four, so no link       -> a family of its own
#   2.7 names the demo position 4700.00                                -> removed (rule 10)
#   2.8 names no position                                              -> no family
PAGES = [
    ["Erfundener Kommentar zu den Änderungen der Beispielliste", "per 1. Januar 2027"],
    [
        "2.1 Beispielanalyse Alpha",
        "Die Position 9201.00 wird neu aufgenommen. Sie ersetzt die Position 9202.00.",
        "2.2 Beispielanalyse Beta",
        "Die Position 9202.00 wird gestrichen.",
        "Seite 2 von 4",
    ],
    [
        "2.3 Beispielanalyse Gamma",
        "Die Position 9101.00 wird angepasst.",
        "2.4 Beispielanalyse Delta",
        "Die Position 9105.00 wird präzisiert.",
        "Seite 3 von 4",
    ],
    [
        "2.5 Beispielanalyse Epsilon",
        "Die Positionen 9301.00, 9302.00, 9303.00 und 9304.00 werden gemeinsam angepasst.",
        "2.6 Beispielanalyse Zeta",
        "Die Position 9304.00 wird angehoben.",
        "2.7 Beispielanalyse Eta",
        "Die Position 4700.00 bleibt unverändert.",
        "2.8 Beispielanalyse Theta",
        "Dieser Abschnitt nennt keine Position.",
        "Seite 4 von 4",
    ],
]
# what no output of the count may hold: a position, a heading's word, a family of the split
PRIVATE = ("9201", "9202", "9101", "9105", "9301", "9304", "4700", "Beispielanalyse", "Alpha",
           "Position", "F-erfunden")  # fmt: skip


def family(family_id: str, role: str, codes: list[str]) -> dict:
    return {"family_id": family_id, "role": role, "codes": codes}


def split(*more: dict) -> dict:
    """An invented split: five test families, one of them with 9105.00, and one dev family
    with 9101.00; ``more`` adds families."""

    return {
        "split": "tarifhub-shared-split",
        "version": 1,
        "families": [
            family("F-erfunden-test-1", "test", ["9105.00", "9106.00"]),
            *(family(f"F-erfunden-test-{n}", "test", [f"98{n}0.00"]) for n in range(2, 6)),
            family("F-erfunden-dev", "dev", ["9101.00"]),
            *more,
        ],
        "reserved": [{"slot": "sealed-2027"}],
    }


@pytest.fixture
def manifest(tmp_path: Path, monkeypatch) -> Path:
    """The invented manifest, standing where the pinned 2027 manifest is for one test."""
    return pin_material(monkeypatch, write_manifest(tmp_path, {EDITION: PAGES}))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# what the committed count may hold: totals and hashes, no row and no ID of a family
PUBLIC = {
    "format", "manifest", "commentary", "split_sha256", "curator_rules_sha256", "method",
    "sections", "families", "target", "with_the_split_s_test_families", "target_reachable",
}  # fmt: skip


LONG_TITLE = " ".join(["Langer Titel"] * 8)  # 103 characters: a key keeps the first 90
OVER_LONG = "2.2 " + " ".join(["Sehr langer Titel"] * 8)  # 147 characters: no heading


def test_sections_and_sentences_are_cut_as_the_split_s_records_were() -> None:
    # Pages as pdftotext gives them, worked through by hand under the rule of the script that
    # cut the split's records (finetune-probe/scripts/commentary_mentions.py).
    assert len(OVER_LONG) >= 130 and len(f"4.1 {LONG_TITLE}") < 130
    pages = [
        # before the first heading: a section of its own, numbered 0
        "Erfundener Kommentar\nDie Position 9001.00 steht vor dem ersten Abschnitt.\n",
        # two lines with dot leaders: a table of contents, skipped (its one sentence counts)
        "Inhaltsverzeichnis\n2. Erfundenes Kapitel ..... 3\n2.1 Erfundener Abschnitt ..... 3\n",
        # a chapter heading is a section; a heading of 130 characters or more is none, so
        # its line and what follows stay in the section before
        "2. Erfundenes Kapitel\n"
        "Das Kapitel nennt die Position 9002.00. Es nennt auch 9003.00.\n"
        "2.1 Erfundener Abschnitt\n"
        "Die Position 9003.00 wird angepasst.\n"
        f"{OVER_LONG}\n"
        "Die Position 9004.00 gehört deshalb noch zum Abschnitt davor.\n",
        # a number on a line of its own takes the next line as its title; a date is no
        # heading; a long title is cut to 90 characters in the key
        "3.\nErfundener Titel auf eigener Zeile\n"
        "1. Januar 2027 ist das Datum, ab dem die Position 9005.00 gestrichen ist.\n"
        f"4.1 {LONG_TITLE}\n"
        "Die Positionen 9006.00, 9007.00, 9008.00 und 9009.00 werden angepasst.\n",
    ]

    rows, sections = zc.mention_rows(pages, "2027-01-01")

    cut = " ".join(["Langer Titel"] * 7)
    assert len(cut) == 90
    assert sections == [
        "0 (vor erstem Abschnitt)",
        "2 Erfundenes Kapitel",
        "2.1 Erfundener Abschnitt",
        "3 Erfundener Titel auf eigener Zeile",
        f"4.1 {cut}",
    ]
    assert [
        (r["section"], r["page"], r["sentence_id"], r["code"], r["codes_in_sentence"])
        for r in rows
    ] == [
        ("0 (vor erstem Abschnitt)", 1, "2027-01-01/p1/n1", "9001.00", 1),
        ("2 Erfundenes Kapitel", 3, "2027-01-01/p3/n3", "9002.00", 1),
        ("2 Erfundenes Kapitel", 3, "2027-01-01/p3/n4", "9003.00", 1),
        ("2.1 Erfundener Abschnitt", 3, "2027-01-01/p3/n5", "9003.00", 2),
        ("2.1 Erfundener Abschnitt", 3, "2027-01-01/p3/n5", "9004.00", 2),
        ("3 Erfundener Titel auf eigener Zeile", 4, "2027-01-01/p4/n6", "9005.00", 1),
        (f"4.1 {cut}", 4, "2027-01-01/p4/n7", "9006.00", 4),
        (f"4.1 {cut}", 4, "2027-01-01/p4/n7", "9007.00", 4),
        (f"4.1 {cut}", 4, "2027-01-01/p4/n7", "9008.00", 4),
        (f"4.1 {cut}", 4, "2027-01-01/p4/n7", "9009.00", 4),
    ]
    assert {r["source"] for r in rows} == {"2027-01-01"}


def test_a_sentence_of_a_table_of_contents_is_no_record_and_still_counts() -> None:
    # The gate of the script that turned the mentions into the split's records
    # (finetune-probe/scripts/count_records.py): a sentence with a dot leader or the word
    # Inhaltsverzeichnis is dropped. One dot-leader line does not make the page a table of
    # contents, so the page is read.
    pages = [
        "2.1 Erfundener Abschnitt\n"
        "Im Inhaltsverzeichnis fehlte die Position 9001.00. "
        "Die Position 9002.00 ..... 4 steht mit Füllpunkten. "
        "Die Position 9003.00 wird angepasst.\n"
    ]

    rows, sections = zc.mention_rows(pages, "2027-01-01")

    assert [(r["sentence_id"], r["code"]) for r in rows] == [("2027-01-01/p1/n3", "9003.00")]
    assert sections == ["2.1 Erfundener Abschnitt"]


def _rows(families: list[dict]) -> list[tuple[int, int, int, str]]:
    """Each family's row as (number, sections, codes, outcome). Its id must be of the form the
    question-set contract takes; the number is read from it (rule 9), so no test names an id."""

    assert all(set(fam) == {"family_id", "sections", "codes", "outcome"} for fam in families)
    assert all(zq.CURATED.fullmatch(fam["family_id"]) for fam in families)
    return [
        (int(fam["family_id"].rpartition("-")[2]), fam["sections"], fam["codes"], fam["outcome"])
        for fam in families
    ]


def test_the_count_forms_the_families_and_says_what_rules_10_and_11_decide(
    manifest: Path, tmp_path: Path
) -> None:
    report, families = zc.count(manifest, split=split())

    assert report["sections"] == {"numbered": 8, "naming_a_code": 7}
    assert report["families"] == {
        "formed": 6,
        "removed_as_exposed": 2,
        "merged_into_a_test_family": 1,
        "new": 3,
    }
    # what rules 10 and 11 decided for each family is the local detail, not the report: the
    # report holds totals and hashes and names no family
    assert set(report) == PUBLIC
    assert b"C27" not in zc.render(report) and b"family_id" not in zc.render(report)
    assert _rows(families) == [
        (1, 2, 2, "new"), (2, 1, 1, "removed"), (3, 1, 1, "merged"),
        (4, 1, 4, "new"), (5, 1, 1, "new"), (6, 1, 1, "removed"),
    ]  # fmt: skip
    # five test families of the split and three new ones: eight, at most four questions each
    assert report["target"] == {"questions": 30, "families": 8}
    assert report["with_the_split_s_test_families"] == {"families": 8, "questions_at_most": 32}
    assert report["target_reachable"] is True
    commentary = tmp_path / "data" / "raw" / EDITION / "Kommentar.pdf"
    assert report["manifest"] == {"file": "erfunden.json", "sha256": sha(manifest)}
    assert report["commentary"] == {
        "sha256": sha(commentary),
        "effective_dates": [EDITION],
        "pages": 4,
    }
    assert report["curator_rules_sha256"] == zq.CURATOR_RULES_V2_SHA256
    assert report["split_sha256"] is None  # an invented split has no pin


def test_a_code_of_an_exposed_family_removes_a_curated_family_wherever_it_is_named(
    manifest: Path,
) -> None:
    # 9304.00 belongs to a train family: 2.6 names it alone, 2.5 among four codes. Rule 10 is
    # stricter than the linking rule and removes both.
    report, families = zc.count(
        manifest, split=split(family("F-erfunden-train", "train", ["9304.00"]))
    )

    assert report["families"] == {
        "formed": 6,
        "removed_as_exposed": 4,
        "merged_into_a_test_family": 1,
        "new": 1,
    }
    assert [f["outcome"] for f in families] == [
        "new", "removed", "merged", "removed", "removed", "removed",
    ]  # fmt: skip
    assert report["with_the_split_s_test_families"] == {"families": 6, "questions_at_most": 24}
    assert report["target_reachable"] is False


def test_a_family_that_is_exposed_and_touches_a_test_family_is_removed_not_merged(
    manifest: Path,
) -> None:
    # 2.4 names 9105.00, a test family's code; here an excluded family holds that code too
    report, families = zc.count(
        manifest, split=split(family("F-erfunden-excluded", "excluded", ["9105.00"]))
    )

    assert _rows(families)[2] == (3, 1, 1, "removed")
    assert report["families"]["merged_into_a_test_family"] == 0


def test_a_2027_file_whose_bytes_are_not_its_manifest_entry_s_is_refused_before_it_is_read(
    manifest: Path, tmp_path: Path, monkeypatch
) -> None:
    commentary = tmp_path / "data" / "raw" / EDITION / "Kommentar.pdf"
    commentary.write_bytes(commentary.read_bytes() + b"% other bytes under the same name\n")
    extracted = []
    extract = corpus._extract_pages
    monkeypatch.setattr(
        corpus, "_extract_pages", lambda *a, **k: extracted.append(1) or extract(*a, **k)
    )

    with pytest.raises(zc.NotAdmitted):
        zc.count(manifest, split=split())

    assert extracted == []  # the hash is checked on the bytes; no page was extracted


def test_a_manifest_that_is_not_the_pinned_one_is_refused_before_a_document_is_read(
    manifest: Path, tmp_path: Path, monkeypatch
) -> None:
    # as valid as the pinned one, its commentary's bytes its entry's: only the pin tells them apart
    other = write_manifest(tmp_path / "other", {EDITION: MIXED_PAGES})
    assert sha(other) != sha(manifest)
    opened = []
    verify = zc.manifest_io._verify
    monkeypatch.setattr(
        zc.manifest_io, "_verify", lambda *a, **k: opened.append(1) or verify(*a, **k)
    )

    with pytest.raises(zc.NotAdmitted, match="not the pinned 2027 manifest"):
        zc.count(other, split=split())

    assert opened == []  # refused on the manifest's own bytes; no document was looked for


def test_the_count_reads_no_commentary_of_an_earlier_edition(
    tmp_path: Path, monkeypatch
) -> None:
    listed = pin_material(
        monkeypatch, write_manifest(tmp_path, {MIXED: MIXED_PAGES, EDITION: PAGES})
    )
    extracted = []
    monkeypatch.setattr(corpus, "_extract_pages", lambda *a, **k: extracted.append(1))

    with pytest.raises(zc.NotAdmitted):
        zc.count(listed, split=split())

    assert extracted == []


def test_a_split_without_the_reserved_2027_slot_is_not_counted_against(manifest: Path) -> None:
    other = split()
    other["reserved"] = []

    with pytest.raises(zc.NotAdmitted):
        zc.count(manifest, split=other)


DOWNLOADED = "2026-12-09T00:42:29+01:00"


def _command(manifest: Path, out: Path, local: Path) -> list[str]:
    return [
        "--manifest", str(manifest), "--out", str(out), "--families", str(local),
        "--downloaded", DOWNLOADED,
    ]  # fmt: skip


def _pinned_split(monkeypatch, folder: Path) -> Path:
    """The invented split as a file that stands where the frozen split is for one test of the
    command, which takes no other: the repository's split is not read."""

    path = folder / "split.json"
    path.write_text(json.dumps(split()), encoding="utf-8")
    return pin_split(monkeypatch, path)


def test_the_command_writes_totals_and_hashes_and_keeps_each_family_s_row_local(
    manifest: Path, tmp_path: Path, monkeypatch, capsys
) -> None:
    pinned = _pinned_split(monkeypatch, tmp_path)
    out = tmp_path / "count.json"
    local = tmp_path / "families.local.json"

    assert zc.main(_command(manifest, out, local)) == 0

    printed = capsys.readouterr().out
    written = out.read_text(encoding="utf-8")
    assert [word for word in (*PRIVATE, "C27", "family_id") if word in printed + written] == []
    assert "8 numbered sections" in printed and "6 families formed" in printed
    assert "3 new" in printed and "reachable" in printed
    report = json.loads(written)
    assert set(report) == {*PUBLIC, "downloaded"}
    assert report["downloaded"] == DOWNLOADED
    assert report["split_sha256"] == sha(pinned)  # the command counts against the pinned split
    assert report["families"]["new"] == 3
    assert written.encode("utf-8") == zc.render(report)
    # each family's row goes to the local detail, which names the count it belongs to
    detail = json.loads(local.read_text(encoding="utf-8"))
    assert detail["format"] == "tarifhub-z4-2027-families/1"
    assert detail["count_sha256"] == sha(out)
    assert [(number, outcome) for number, _, _, outcome in _rows(detail["families"])] == [
        (1, "new"), (2, "removed"), (3, "merged"), (4, "new"), (5, "new"), (6, "removed"),
    ]  # fmt: skip
    assert [word for word in PRIVATE if word in local.read_text(encoding="utf-8")] == []


def _work_tree(folder: Path, ignore: str) -> Path:
    """An invented git work tree whose only ignore rules are ``ignore``."""

    folder.mkdir()
    subprocess.run(["git", "init", "-q", str(folder)], check=True)
    (folder / ".gitignore").write_text(ignore, encoding="utf-8")
    return folder


@pytest.mark.parametrize("tracked", [False, True], ids=["not-ignored", "ignored-but-tracked"])
def test_the_command_refuses_a_families_file_git_would_take_before_it_counts(
    manifest: Path, tmp_path: Path, monkeypatch, capsys, tracked: bool
) -> None:
    counted = []
    monkeypatch.setattr(zc, "count", lambda *a, **k: counted.append(1))
    tree = _work_tree(tmp_path / "checkout", "*.local.json\n" if tracked else "")
    local = tree / ("families.local.json" if tracked else "families.json")
    if tracked:  # an ignore rule covers it, but git already holds the file
        local.write_bytes(b"{}\n")
        subprocess.run(["git", "-C", str(tree), "add", "-f", local.name], check=True)
    out = tmp_path / "count.json"

    assert zc.main(_command(manifest, out, local)) == 2

    assert "refused" in capsys.readouterr().out
    assert counted == []  # refused before the commentary is read
    assert not out.exists()
    if tracked:
        assert local.read_bytes() == b"{}\n"
    else:
        assert not local.exists()


def test_the_command_writes_each_family_s_row_to_a_file_an_ignore_rule_covers(
    manifest: Path, tmp_path: Path, monkeypatch
) -> None:
    _pinned_split(monkeypatch, tmp_path)
    # as in the repository: a rule anchored to a folder below the top of the work tree
    folder = _work_tree(tmp_path / "checkout", "z4/*.local.json\n") / "z4"
    folder.mkdir()
    local = folder / "families.local.json"

    assert zc.main(_command(manifest, tmp_path / "count.json", local)) == 0

    assert json.loads(local.read_text(encoding="utf-8"))["format"] == zq.FAMILIES_FORMAT


def test_an_error_of_the_count_is_printed_by_its_kind_only(
    manifest: Path, tmp_path: Path, monkeypatch, capsys
) -> None:
    _pinned_split(monkeypatch, tmp_path)
    commentary = tmp_path / "data" / "raw" / EDITION / "Kommentar.pdf"
    commentary.write_bytes(b"%PDF-1.4 no commentary: 9201.00 Beispielanalyse Alpha")
    out = tmp_path / "count.json"
    local = tmp_path / "families.local.json"

    assert zc.main(_command(manifest, out, local)) == 2

    printed = capsys.readouterr().out
    assert "refused: NotAdmitted" in printed
    assert [word for word in PRIVATE if word in printed] == []
    assert not out.exists() and not local.exists()


def test_an_unexpected_error_of_the_count_is_printed_by_its_kind_only(
    manifest: Path, tmp_path: Path, monkeypatch, capsys
) -> None:
    def broken(*args, **kwargs):
        raise RuntimeError("2.1 Beispielanalyse Alpha: Position 9201.00")

    monkeypatch.setattr(zc, "count", broken)
    out = tmp_path / "count.json"
    local = tmp_path / "families.local.json"

    assert zc.main(_command(manifest, out, local)) == 1

    printed = capsys.readouterr().out
    assert "stopped: RuntimeError" in printed
    assert [word for word in PRIVATE if word in printed] == []
    assert not out.exists() and not local.exists()
