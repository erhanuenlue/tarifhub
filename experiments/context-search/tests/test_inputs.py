"""The prepared files are what they say, and the passages are the product's own cut."""

import shutil
import subprocess
import sys

import pytest
from common import DATA, LOCAL_WRITER, ROOT, WRITER, load, passages, sha256

PDFS = {edition: ROOT / d["path"] for edition, d in load(DATA / "documents.json").items()}


def test_build_inputs_finds_no_difference():
    done = subprocess.run([sys.executable, str(DATA / "build_inputs.py"), str(ROOT)], capture_output=True, text=True, check=False)
    assert (done.returncode, done.stdout.split()) == (0, ["headings.json", "106", "OK", "places.json", "382", "OK"])


def test_the_files_have_the_size_the_page_names():
    sections, places = load(DATA / "texts.json"), load(DATA / "places.json")
    assert len(passages()) == 106
    assert len({p["edition"] for p in passages()}) == 9
    assert (len(sections), sum(len(s["sentences"]) for s in sections)) == (42, 382)
    assert sum(all(len(place) > 1 for place in found) for found in places.values()) == 5


def test_six_editions_equal_the_passages_of_25_december():
    december = load(ROOT / "docs/evidence/2026-12-25-search-questions/texts.json")["editions"]
    own = {p["id"]: p["text"] for p in passages()}
    stored = {p["id"]: p for held in december.values() for p in held["passages"]}
    assert len(december) == 6
    assert all(own[pid] == p["text"] and p["context"] is None for pid, p in stored.items())


@pytest.mark.skipif(not all(p.exists() for p in PDFS.values()), reason="the nine PDFs of the BAG are not in Git")
def test_the_passages_are_what_the_products_cutter_makes_of_the_nine_pdfs():
    sys.path.insert(0, str(ROOT / "tools/commentary_rag"))
    import corpus  # noqa: PLC0415 - the product's, on the path just added
    import lines  # noqa: PLC0415
    from tarifhub_ingest.ingestion import manifest  # noqa: PLC0415

    cut, documents = [], load(DATA / "documents.json")
    try:
        count = lines.e5_tokens()
    except OSError:
        pytest.skip("e5's tokenizer is not in the cache")
    for edition, path in PDFS.items():
        assert sha256(path) == documents[edition]["sha256"]
        pages, problem = corpus._extract_pages(shutil.which("pdftotext"), path.read_bytes())
        assert problem is None
        document = manifest.ManifestDocument.model_construct(path=path.name, source_url=documents[edition]["source_url"])
        parsed = corpus._parse(edition, document, documents[edition]["sha256"], pages, count, 256)
        assert all(p.context is None for p in parsed.passages)
        cut += [{"id": p.passage_id, "edition": p.edition, "page": p.page, "section": p.section, "text": p.text} for p in parsed.passages]
    assert cut == passages()


def test_t_equals_the_stored_rankings_of_25_december():
    check = load(DATA / "december-check.json")
    assert check["rankings_sha256"] == sha256(ROOT / "docs/evidence/2026-12-25-search-questions/rankings.json")
    assert check["questions"] == check["first_ten_equal"] == 79


@pytest.mark.parametrize(
    ("name", "model", "twice", "without"),
    [("ours", WRITER, [], []), ("published", WRITER, [], []), ("local", LOCAL_WRITER, ["2026-07-01/p4/s2.4/4"], ["2026-07-01/p4/s2.4/4"])],
)
def test_every_passage_has_its_checked_line_and_none_was_asked_twice_without_a_reason(name, model, twice, without):
    rows = load(DATA / f"lines-{name}.json")["lines"]
    assert sorted(rows) == sorted(p["id"] for p in passages())
    for row in rows.values():
        *rejected, last = row["attempts"]
        assert len(rejected) <= 1 and all(a["problems"] for a in rejected)
        assert row["line"] == ("" if last["problems"] else last["text"].strip())
        assert "\n" not in row["line"]
    assert {a["model"] for r in rows.values() for a in r["attempts"]} == {model}
    assert [pid for pid, r in rows.items() if len(r["attempts"]) > 1] == twice
    assert [pid for pid, r in rows.items() if not r["line"]] == without
