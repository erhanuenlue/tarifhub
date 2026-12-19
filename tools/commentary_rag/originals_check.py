"""The product passages against the two BAG commentaries the product reads (issue #186): a local
check, not part of the suite.

    python -m pytest tools/commentary_rag/originals_check.py

These tests run the real product path (product_index: open, ingest, records) on the hash-checked
originals of 1 January and 1 July 2026 and the cached e5 tokenizer, which decide where a section
is cut into pieces. Originals are never committed and CI has neither them nor e5, so CI does not run
this file (its name keeps it out of the suite, which must run without a skipped test); without them
it fails. test_product_passages.py holds the same rules on generated PDFs and runs everywhere. Only the
vectors are stand-ins: no test here ranks by meaning.

Expected values are read off the printed pages: the codes of footnote 1 of section 2.3, the first
words after a page break, the sentences that state when a change takes effect.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from collections import Counter
from dataclasses import asdict
from difflib import SequenceMatcher
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_brief
import corpus
import holdout
import passage_links
import passage_replay
import product_evidence
import product_index
import product_passages
import run_question
import section_reader
from test_change_brief import StandInE5

REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "data/manifests/bag-al.json"
JAN, JUL = "2026-01-01", "2026-07-01"
PROVISION = "run analyst_provision.py first (docs/agents/change-analyst.md, Start, step 2)"
CODE = re.compile(r"\b\d{4}\.\d{2}\b")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def _commentaries() -> dict[str, tuple[Path, str]]:
    listed = json.loads(MANIFEST.read_text(encoding="utf-8"))["editions"]
    return {
        e["effective_date"]: (REPO / d["path"], d["sha256"])
        for e in listed
        for d in e["documents"]
        if d["kind"] == corpus.COMMENTARY_KIND
    }


class CountingE5(StandInE5):
    """The stand-in vectors with the real e5 tokenizer's counts."""

    def __init__(self, e5) -> None:
        self._e5 = e5
        self.limit = e5.limit

    def count(self, text: str, kind: str) -> int:
        """The exact e5 token count of the text."""
        return self._e5.count(text, kind)


@pytest.fixture(scope="module")
def e5() -> CountingE5:
    try:
        return CountingE5(run_question._e5())
    except (run_question._Stop, OSError) as missing:
        pytest.fail(f"the e5 model is not cached here ({type(missing).__name__}): {PROVISION}")


@pytest.fixture(scope="module")
def originals() -> dict[str, bytes]:
    out = {}
    for edition, (path, sha256) in _commentaries().items():
        if not path.is_file():
            pytest.fail(f"the commentary of {edition} is not in this checkout: {PROVISION}")
        data = path.read_bytes()
        assert hashlib.sha256(data).hexdigest() == sha256
        out[edition] = data
    return out


@pytest.fixture(scope="module")
def records(e5, tmp_path_factory) -> dict[str, dict]:
    """Every product passage of both editions, as the agent takes them from a fresh index."""
    url = f"sqlite:///{tmp_path_factory.mktemp('index') / 'store.db'}"
    index = product_index.open_index(url, e5)
    try:
        product_index.ingest(index, holdout.approve(MANIFEST), [JAN, JUL])
        return product_index.records(index, index.current_revision())
    finally:
        index.close()


@pytest.fixture(scope="module")
def uncut(e5, originals) -> dict[str, list[corpus.Passage]]:
    """The evaluation corpus's passages of each edition (corpus.py, unchanged)."""
    built = corpus.build_corpus(
        MANIFEST,
        count_passage_tokens=lambda text: e5.count(text, "passage"),
        token_budget=product_index.TOKEN_BUDGET,
        model_limit=e5.limit,
        editions=[JAN, JUL],
    )
    return {e: [p for p in built.passages if p.edition == e] for e in (JAN, JUL)}


def _section(records: dict[str, dict], edition: str, section: str) -> list[dict]:
    return [r for r in records.values() if r["edition"] == edition and r["section"] == section]


# --------------------------------------------------------------------------- #
# Footnotes (acceptance checks 1 and 5)
# --------------------------------------------------------------------------- #


def test_no_passage_of_section_2_4_carries_the_footnote_list_of_2_3(records, originals) -> None:
    listed = next(n for n in section_reader.footnotes(originals[JUL]) if n.number == 1)
    codes = set(CODE.findall(listed.text))
    assert len(codes) == 132 and "6203.56" in codes
    carried = {
        r["passage_id"]: sorted(codes & set(CODE.findall(r["text"])))
        for r in _section(records, JUL, "2.4")
    }
    assert {pid: found for pid, found in carried.items() if found} == {}


def test_footnote_1_is_one_passage_of_section_2_3(records) -> None:
    holding = [r for r in records.values() if "6203.56" in r["text"]]
    assert [(r["passage_id"], r["section"], r["page"]) for r in holding] == [
        ("2026-07-01/p4/s2.3/fn1", "2.3", 4)
    ]
    assert len(set(CODE.findall(holding[0]["text"]))) == 132


def test_the_body_sentence_of_the_shortened_passage_stays(records) -> None:
    """The control: what the footnote was glued to is still there, whole."""
    assert records["2026-07-01/p4/s2.4/3"]["text"] == (
        "Aufgrund der Tarifkürzung der Auftragstaxe wird zudem die maximale Kumulierbarkeit der "
        "Zuschläge 4707.10 und 4707.20 von 18 auf 13 Taxpunkte (TP) pro Tag angepasst."
    )


def test_the_open_sentence_of_section_2_5_ends_its_page(records) -> None:
    text = records["2026-07-01/p6/s2.5/5"]["text"]
    assert text.endswith("im spezifischen Falle des Neugeborenen-Screenings nicht zutreffen:")
    assert "Medienmitteilung Kostendämpfung" not in text and "newnsb" not in text


def test_marker_digits_are_gone_from_the_text_and_the_titles(records) -> None:
    july = " ".join(r["text"] for r in records.values() if r["edition"] == JUL)
    assert "Von 2019 bis 2023 nahmen" in july
    assert "in den entsprechenden Positionen angepasst." in july
    assert "im Gesundheitswesen und der Verband" in july
    assert "(Medienmitteilung vom 27. Oktober 2025)." in july
    january = " ".join(r["text"] for r in records.values() if r["edition"] == JAN)
    assert "Reglement und Weiterbildungsprogramm zur Spezialistin" in january
    titles = {r["section_title"] for r in _section(records, JUL, "2.3")}
    assert titles == {
        "Konstitutionelle genetische Positionen mittels Hochdurchsatz-Sequenzierung: "
        "Aktualisierung des Referenzdokumentes «Bonnes Pratiques»"
    }


@pytest.mark.parametrize(
    ("pid", "section", "words"),
    [
        ("2026-07-01/p4/s2.4/fn2", "2.4", "www.bag.admin.ch > Versicherungen"),
        ("2026-07-01/p5/s2.4/fn3", "2.4", "2019 wird als Basisjahr verwendet"),
        ("2026-07-01/p6/s2.5/fn4", "2.5", "Runder Tisch einigt sich auf Massnahmen"),
        ("2026-01-01/p5/s3.2/fn1", "3.2", "www.famh.ch > Weiter- und Fortbildung"),
    ],
)
def test_every_other_footnote_has_its_own_passage(records, pid, section, words) -> None:
    assert records[pid]["section"] == section
    holding = [p for p, r in records.items() if words in r["text"]]
    assert holding == [pid]


@pytest.mark.parametrize(("edition", "markers"), [(JAN, 2), (JUL, 9)])
def test_every_number_is_kept_except_the_marker_digits(
    records, uncut, originals, edition, markers
) -> None:
    """The printed digits of the footnotes: the markers in the text (1 in January; 5 in July,
    footnote 1 is called twice) and the number each note starts with (1 and 4)."""
    before = Counter(n for p in uncut[edition] for n in NUMBER.findall(p.text))
    after = Counter(
        n for r in records.values() if r["edition"] == edition for n in NUMBER.findall(r["text"])
    )
    assert after - before == Counter()
    gone = before - after
    assert gone.total() == markers
    assert set(gone) == {str(n.number) for n in section_reader.footnotes(originals[edition])}


def test_every_word_of_the_body_stays_in_its_section(records, uncut, originals) -> None:
    """Section by section, the words of the evaluation corpus less the footnotes' words are the
    words of the product passages, in the same order."""
    for edition in (JAN, JUL):
        notes = section_reader.footnotes(originals[edition])
        joined: dict[tuple, str] = {}
        for p in uncut[edition]:
            joined[(p.page, p.section)] = f"{joined.get((p.page, p.section), '')} {p.text}"
        cut: dict[tuple, str] = {}
        for r in records.values():
            if r["edition"] == edition and "/fn" not in r["passage_id"]:
                key = (r["page"], r["section"])
                cut.setdefault(key, "")
        for key in cut:
            pieces = sorted(
                (
                    r
                    for r in records.values()
                    if r["edition"] == edition
                    and (r["page"], r["section"]) == key
                    and "/fn" not in r["passage_id"]
                ),
                key=lambda r: int(r["passage_id"].rsplit("/", 1)[-1]),
            )
            cut[key] = " ".join(r["text"] for r in pieces)
        assert set(cut) == set(joined)
        for key, text in joined.items():
            for note in notes:
                if note.page == key[0]:
                    text = section_reader.cut_footnote(text, note) or text
            letters = [w for w in re.findall(r"[^\W\d]+", text)]
            assert [w for w in re.findall(r"[^\W\d]+", cut[key])] == letters, (edition, key)


# --------------------------------------------------------------------------- #
# Page breaks and the brief's anchors (acceptance checks 3, 4 and 5)
# --------------------------------------------------------------------------- #


def test_the_open_page_ends_of_both_editions(records) -> None:
    """Every passage that ends its page in an open sentence, with what continues it. Page 3 of
    January's section 2.3 ends with a full stop and goes on: nothing is brought for it."""
    assert passage_links.continuations(records) == {
        "2026-07-01/p6/s2.5/5": "2026-07-01/p7/s2.5/1",
        "2026-07-01/p7/s3.1/3": "2026-07-01/p8/s3.1/1",
    }
    assert records["2026-07-01/p7/s3.1/3"]["text"].endswith("entspräche die Aufnahme")
    assert records["2026-07-01/p8/s3.1/1"]["text"].startswith("von GAAD in die AL")
    assert records["2026-01-01/p3/s2.3/1"]["text"].endswith(".")
    assert "2026-01-01/p4/s2.3/1" in records


class Named:
    """What the brief's commentary reader finds for a position, without a tariff comparison: the
    January commentary has no earlier edition in the manifest, so no brief exists for it. The brief
    reads the product's passages (change_brief.build, F08 of the review of 352d7ce)."""

    def __init__(self, product, originals, edition: str) -> None:
        # the brief reads whole pages (change_brief._verified_pages): the same text, unsplit
        executable = shutil.which("pdftotext")
        pages, _ = corpus._extract_pages(executable, originals[edition])
        built = SimpleNamespace(passages=tuple(product[edition]))
        self.reader = change_brief._Commentaries(built, [edition], {edition: pages}, {edition: None})
        self.named = sorted({c for p in product[edition] for c in CODE.findall(p.text)})

    def position(self, bag: str, designation: str | None = None, changes=()) -> dict:
        """The position with the brief's number, designation and in-force anchors."""
        commentary = self.reader.naming(bag, designation)
        own = self.reader.own_sections(bag)
        in_force = self.reader.in_force({(e.edition, e.section) for e in commentary} | own, own)
        return {
            "bag_code": bag,
            "designation": designation,
            "changes": list(changes),
            "commentary": [asdict(e) for e in commentary],
            "content": [],
            "in_force": [asdict(e) for e in in_force],
        }


@pytest.fixture(scope="module")
def product(e5, uncut, originals) -> dict[str, list[corpus.Passage]]:
    """The product's passages of each edition, as the brief and the agent read them."""
    count = lambda text: e5.count(text, "passage")  # noqa: E731
    return {e: list(product_passages.cut(uncut[e], originals[e], count).passages) for e in (JAN, JUL)}


@pytest.fixture(scope="module")
def named(product, originals) -> dict[str, Named]:
    return {edition: Named(product, originals, edition) for edition in (JAN, JUL)}


def _sentence(anchor: dict, notes) -> list[str]:
    """The anchor's sentence as letters and digits without spaces, divided where the evaluation
    corpus runs the body text into a footnote (window cuts marked with an ellipsis excluded)."""
    text = "".join(anchor["text"].replace("…", " ").split())
    for note in notes:
        listed = "".join(note.text.split())
        match = SequenceMatcher(None, text, listed, autojunk=False).find_longest_match()
        if note.page == anchor["page"] and match.size >= 20:
            return [text[: match.a], text[match.a : match.a + match.size]]
    return [text]


@pytest.mark.parametrize("edition", [JAN, JUL])
def test_every_anchor_resolves_to_a_passage_that_holds_its_sentence(
    records, originals, named, edition
) -> None:
    """Every position the commentary names (a superset of the changed ones): each anchor's
    passage exists and holds the anchor's sentence, less the marker digits."""
    notes = section_reader.footnotes(originals[edition])
    marks = [
        ("".join(f"{m.before}{m.number}{m.after}".split()), "".join(f"{m.before}{m.after}".split()))
        for m in section_reader.markers(originals[edition])
    ]
    brief = named[edition]
    positions = [brief.position(bag) for bag in brief.named]
    checked = Counter()
    for position in passage_links.resolved(positions, records):
        for kind in ("commentary", "content", "in_force"):
            for anchor in position[kind]:
                held = "".join(records[anchor["passage_id"]]["text"].split())
                parts = _sentence(anchor, notes)
                if kind == "commentary":  # the part that names the position
                    parts = [p for p in parts if position["bag_code"] in p][:1]
                for part in parts:
                    for printed, without in marks:
                        part = part.replace(printed, without)
                        tail = printed[: len(printed) - 1]
                        part = part.replace(tail, without[: len(without) - 1])
                    assert part in held or part[:60] in held, (position["bag_code"], anchor)
                assert parts, (position["bag_code"], anchor)
                checked[kind] += 1
    assert checked["commentary"] >= len(brief.named)
    assert checked["in_force"] > 0


def test_a_position_of_the_footnote_is_anchored_to_the_footnote(records, named) -> None:
    """The brief reads the footnote's own passage (F08), so nothing is left to move."""
    position = named[JUL].position("6203.56")
    assert {a["passage_id"] for a in position["commentary"]} == {"2026-07-01/p4/s2.3/fn1"}
    (moved,) = passage_links.resolved([position], records)
    assert moved["commentary"] == position["commentary"]
    footnote = records["2026-07-01/p4/s2.3/fn1"]
    for a in moved["commentary"]:  # nothing of section 2.4 or of the second footnote is left
        assert a["text"] in footnote["text"] and a["section_title"] == footnote["section_title"]
        assert a["shortened"]  # a window of the list of 132 positions around 6203.56


# --------------------------------------------------------------------------- #
# Headings over two lines and sentences over a page break (F08 of the review of 352d7ce)
# --------------------------------------------------------------------------- #


def test_every_section_title_is_its_whole_printed_heading(records) -> None:
    titles = {(r["edition"], r["section"]): r["section_title"] for r in records.values()}
    assert titles[(JUL, "2.2")] == (
        "Positionen betreffend Immunhämatologie 1012.00, 1013.00, 1281.10, 1288.00, 1653.00, "
        "1744.00, 1745.00: Aktualisierung des Referenzdokumentes"
    )
    assert titles[(JUL, "2.1")].endswith("für den Ersttrimestertest auf Präeklampsie")
    assert titles[(JUL, "2.5")].endswith("und Spinale Muskelatrophien »: Anpassung des Tarifs")
    assert titles[(JAN, "2.1")].endswith("Änderung der Limitationen nach Artikel 12e Buchstabe d KLV")
    # the control: a heading the parser already read whole
    assert titles[(JUL, "2.4")] == (
        "Tarifanpassung Analysenliste aufgrund Empfehlung Runder Tisch Kostendämpfung"
    )


@pytest.mark.parametrize("bag", ["1012.00", "1653.00", "1744.00", "1745.00"])
def test_every_position_the_heading_of_2_2_names_owns_it_in_the_brief(named, bag) -> None:
    reader = named[JUL].reader
    assert reader.own_sections(bag) == {(JUL, "2.2")}
    heading = [e for e in reader.naming(bag, None) if e.part == "heading"]
    assert [(e.section, e.own_section, e.page, e.page_verified) for e in heading] == [
        ("2.2", True, 3, True)
    ]


def test_the_quotes_of_4700_hold_no_footnote_and_go_on_after_the_page_break(named) -> None:
    quotes = named[JUL].reader.naming("4700.00", "Auftragstaxe")
    assert quotes
    printed = [e.text for e in quotes if "6203.56" in e.text or "https://" in e.text]
    assert printed == []
    (kumulierbar,) = [e for e in quotes if "Kumulierbarkeit" in e.text]
    assert kumulierbar.text.endswith("von 18 auf 13 Taxpunkte (TP) pro Tag angepasst.")
    (opened,) = [e for e in quotes if e.text.endswith("nicht zutreffen:")]
    more = opened.continued
    assert (opened.page, more.page, more.passage_id, more.page_verified) == (
        6,
        7,
        "2026-07-01/p7/s2.5/1",
        True,
    )
    assert more.text == (
        "• Als einziger Anbieter der Analyse ist davon auszugehen, dass das Laboratorium keine "
        "«fees for service» entrichtet. • Das Argument der Zentralisierung der Laborlandschaft "
        "trifft nicht zu, da das Laboratorium seit vielen Jahren das einzige in der Schweiz ist, "
        "welches die Analyse anbietet."
    )


def test_both_open_page_ends_of_july_go_on_in_the_brief(named) -> None:
    """The two page breaks of page 7 that cut a sentence: 6 to 7 after a colon, 7 to 8 inside one."""
    continued = named[JUL].reader.continued
    assert {(k[1], k[2]): (c.page, c.passage_id) for k, c in continued.items()} == {
        (6, "2.5"): (7, "2026-07-01/p7/s2.5/1"),
        (7, "3.1"): (8, "2026-07-01/p8/s3.1/1"),
    }
    gaad = continued[(JUL, 7, "3.1", "Darüber hinaus entspräche die Aufnahme")]
    assert gaad.text.startswith("von GAAD in die AL") and gaad.page_verified
    assert named[JAN].reader.continued == {}  # the control: January's page ends are closed


@pytest.mark.parametrize(
    ("edition", "bag", "pid"),
    [
        (JUL, "1368.00", "2026-07-01/p7/s2.5/1"),  # its own section, after the page break
        (JUL, "1006.00", "2026-07-01/p5/s2.4/3"),  # in the table of section 2.4
        (JUL, "6203.56", "2026-07-01/p4/s2.3/2"),  # the footnote's section, not 2.4
        (JUL, "1779.00", "2026-07-01/p3/s2.1/3"),
        (JUL, "1653.00", "2026-07-01/p4/s2.2/1"),  # the second line of its section's heading
        (JAN, "3489.00", "2026-01-01/p4/s2.3/3"),
        (JAN, "1619.00", "2026-01-01/p3/s2.2/1"),
    ],
)
def test_the_validity_sentence_of_the_positions_own_section(
    records, named, edition, bag, pid
) -> None:
    (position,) = passage_links.resolved([named[edition].position(bag)], records)
    found = passage_links.validity(position, records)
    assert found is not None and found.passage_id == pid
    # only the footnote names 6203.56: the brief reads it under section 2.3 (F08) and anchors
    # that section's date, where the brief of 7bbc23b anchored none and the pattern found it
    assert found.way in ("own_section", "position_section")
    assert (found.way == "position_section") == (bag in ("6203.56", "1006.00"))
    assert re.search(r"tr(?:itt|eten)\b.*in Kraft", records[pid]["text"])


def _start(records, position_briefs, first=None) -> tuple[list[tuple[str, str]], list[str]]:
    """The starting passages as the API selects them without follow-ups, and the brief's (or the
    reading's) passages they have no place for."""
    placed = passage_links.resolved(position_briefs, records)
    seeded = product_evidence.seed(
        placed, records, (JAN, JUL), product_evidence.CANDIDATES, first=first
    )
    dated = [passage_links.validity(p, records) for p in placed]
    chosen = product_evidence.assemble(
        seeded,
        [],
        [],
        positions=placed,
        first=first,
        validity=[d.passage_id for d in dated if d],
        continued=passage_links.continuations(records),
        linking=product_evidence.linking(placed, seeded, records),
    )
    ids = [pid for pid, _ in chosen]
    return chosen, [pid for pid in seeded if pid not in ids]


def _step(old: str, new: str) -> list[dict]:
    return [{"field": "tax_points", "from_value": old, "to_value": new}]


TAXE = ("4700.00", "Auftragstaxe", _step("21.6", "16.6"))
SCREENING = ("1368.00", None, _step("59.4", "64.4"))
S24, S25 = "2026-07-01/p{}/s2.4/{}", "2026-07-01/p{}/s2.5/{}"


def test_the_demo_question_starts_with_the_reasons_after_the_page_break_and_the_date(
    records, named
) -> None:
    """4700.00, both ways into an agent run: from the brief alone, and with the passages of the
    stored reading first (as the runs of 13 to 15 December recorded them). Eight body passages
    and two dates belong to the position and the agent takes five, so five of the eight are left
    out; they stay in the search."""
    position = named[JUL].position(*TAXE)
    chosen, displaced = _start(records, [position])
    assert [pid for pid, _ in chosen] == [
        S25.format(6, 5), S25.format(7, 1), S25.format(6, 2), S24.format(4, 1), S24.format(5, 3),
    ]  # fmt: skip
    assert sorted(displaced) == [
        S24.format(4, 2), S24.format(4, 3), S24.format(5, 2), S25.format(6, 3), S25.format(6, 4),
    ]  # fmt: skip

    reading = [[S25.format(6, n) for n in (3, 4, 5)]]
    chosen, displaced = _start(records, [position], first=reading)
    assert chosen == [
        (S25.format(6, 3), "brief"),
        (S25.format(6, 4), "brief"),
        (S25.format(6, 5), "brief"),
        (S25.format(7, 1), "continuation"),
        (S24.format(5, 3), "validity"),
    ]
    assert sorted(displaced) == [
        S24.format(4, 1), S24.format(4, 2), S24.format(4, 3), S24.format(5, 2), S25.format(6, 2),
    ]  # fmt: skip


def test_two_positions_both_start_with_their_passage_and_their_date(
    records, named
) -> None:
    chosen, _ = _start(records, [named[JUL].position(*TAXE), named[JUL].position(*SCREENING)])
    ids = [pid for pid, _ in chosen]
    assert ids[:2] == [S25.format(6, 5), S25.format(7, 1)]  # states both steps; 1368.00's date
    assert S24.format(5, 3) in ids  # 4700.00's date
    chosen, displaced = _start(records, [named[JUL].position("6203.56"), named[JUL].position("1006.00")])
    assert {pid for pid, _ in chosen} >= {
        "2026-07-01/p4/s2.3/fn1", "2026-07-01/p4/s2.3/2", S24.format(5, 1), S24.format(5, 3),
    }  # fmt: skip
    assert displaced == []


def test_three_positions_keep_a_passage_each_and_every_date_that_five_places_hold(
    records, named
) -> None:
    """1012.00, 6203.56 and 4700.00 need six places (a passage and a date each): the last date is
    left out. With 1653.00, which shares the date of 1012.00, five are enough."""
    brief = named[JUL]
    chosen, _ = _start(
        records, [brief.position("1012.00"), brief.position("6203.56"), brief.position(*TAXE)]
    )
    ids = {pid for pid, _ in chosen}
    assert {"2026-07-01/p3/s2.2/1", "2026-07-01/p4/s2.3/fn1"} <= ids
    assert {"2026-07-01/p4/s2.2/1", "2026-07-01/p4/s2.3/2"} <= ids
    assert len(ids) == 5 and any("Auftragstaxe" in records[pid]["text"] for pid in ids)
    chosen, _ = _start(
        records, [brief.position("1012.00"), brief.position("1653.00"), brief.position(*TAXE)]
    )
    assert {"2026-07-01/p4/s2.2/1", S24.format(5, 3)} <= {pid for pid, _ in chosen}


def test_the_footnotes_move_once_in_the_section_reading(records, uncut, originals, e5) -> None:
    """Fed the parser's passages, the section reading finds every footnote and reports none lost;
    fed the product's, it would lose all four of July (why the import does not)."""
    for edition in (JAN, JUL):
        notes = section_reader.footnotes(originals[edition])
        sections, problems = section_reader.sections(uncut[edition], notes)
        assert problems == []
        kept = [(s.number, x.sid) for s in sections for x in s.sentences if x.sid[0] == "F"]
        assert kept == sorted(((n.section, f"F{n.number}") for n in notes))
        cut = product_passages.cut(
            uncut[edition], originals[edition], lambda text: e5.count(text, "passage")
        )
        body = [p for p in cut.passages if p.split != "footnote"]
        assert len(section_reader.sections(body, notes)[1]) == len(notes)


def test_both_ways_to_the_passages_give_the_same_ones(records, uncut, e5) -> None:
    """The corpus in memory (an agent run without a comparison) and the index."""
    built = corpus.build_corpus(
        MANIFEST,
        count_passage_tokens=lambda text: e5.count(text, "passage"),
        token_budget=product_index.TOKEN_BUDGET,
        model_limit=e5.limit,
        editions=[JAN, JUL],
    )
    made = product_index.in_memory(built, REPO, e5)
    shown = ("edition", "page", "page_label", "section", "section_title", "text", "context")
    assert {
        p.passage_id: {k: getattr(p, k) for k in shown} for p in made.passages
    } == {pid: {k: r[k] for k in shown} for pid, r in records.items()}


def test_a_stored_quote_with_a_marker_digit_still_finds_its_passage(records, uncut, originals) -> None:
    """The section reading keeps the printed digits in its quotes; the passages do not."""
    notes = section_reader.footnotes(originals[JUL])
    sections, _ = section_reader.sections(uncut[JUL], notes)
    found = {}
    for s in sections:
        for sentence in s.sentences:
            quote = {
                "text": sentence.text,
                "page": sentence.page,
                "section": s.number,
                "document_sha256": s.document_sha256,
            }
            (pid,) = product_index.quoted_passages(records, [quote]) or [None]
            found[(s.number, sentence.sid)] = pid
            if pid is not None:
                assert records[pid]["section"] == s.number
    assert found[("2.3", "F1")] == "2026-07-01/p4/s2.3/fn1"
    marked = [key for key, pid in found.items() if pid == "2026-07-01/p5/s2.4/2"]
    assert len(marked) == 5  # every sentence of that passage, "Von 2019 3 bis 2023" included


def test_the_viewer_marks_every_passage_of_the_console_s_mock_run_in_the_original(originals) -> None:
    """The mock's page views are the API's own: each passage is found on its page, and no mark of
    the body text lies on the footnotes below it."""
    written = json.loads(passage_replay.CONSOLE_PAGES.read_text(encoding="utf-8"))
    assert written == passage_replay.console_pages()
    by_text = {p["find"]: p["view"] for p in written["pages"]}
    after = passage_replay.inputs()["after"]
    date, cumulation = (by_text[after[S24.format(*at)]["text"]] for at in ((5, 3), (4, 3)))
    assert (date["page"], date["found"]) == (5, True) and date["boxes"]
    assert (cumulation["page"], cumulation["found"]) == (4, True)
    footnote = min(box["y0"] for box in _page_boxes("2026-07-01/p4/s2.3/fn1"))
    assert max(box["y1"] for box in cumulation["boxes"]) < footnote


def _page_boxes(pid: str) -> list[dict]:
    import analyst_api  # noqa: PLC0415 - the web framework, for this check only

    record = passage_replay.inputs()["after"][pid]
    sha256 = _commentaries()[record["edition"]][1]
    view = analyst_api.page_view(sha256, record["page"], "text", [record["text"]])
    assert view.found
    return view.model_dump()["boxes"]


# --------------------------------------------------------------------------- #
# One sentence printed twice on a page (F05 of the review of 352d7ce)
# --------------------------------------------------------------------------- #

IN_FORCE_TWICE = "Diese Änderungen treten per 1. Juli 2026 in Kraft."


@pytest.mark.parametrize(
    ("bag", "where"), [("1012.00", ("2.2", 0, 64.4)), ("6203.56", ("2.3", 1, 307.5))]
)
def test_the_in_force_sentence_of_page_4_is_marked_in_the_section_of_its_position(
    named, originals, bag, where
) -> None:
    """Page 4 of July prints the sentence in 2.2 (y 64.4) and again in 2.3 (y 307.5): the brief
    counts which one it quotes, and the page view marks that one alone."""
    import analyst_api  # noqa: PLC0415 - the API's own marking of a page

    section, occurrence, y = where

    (quote,) = [e for e in named[JUL].position(bag)["in_force"] if e["text"] == IN_FORCE_TWICE]
    assert (quote["section"], quote["page"], quote["occurrence"]) == (section, 4, occurrence)
    _, _, words = analyst_api.page_words(originals[JUL], 4)
    found, boxes = analyst_api.mark_text(words, quote["text"], occurrence=quote["occurrence"])
    lines = {round(b[1], 1) for b in boxes}  # 2.3 goes on to the next line (y 320.6)
    assert found and min(lines) == y and not lines & {64.4, 307.5} - {y}
    assert analyst_api.mark_text(words, quote["text"], occurrence=2) == (False, [])  # no third


def test_the_console_s_occurrence_fixture_is_the_api_s_marking_of_the_original(originals) -> None:
    """apps/tarifguard/tests/fixtures/analyst-occurrence.json (build_console_fixture.py pages):
    each page view it holds is what the API's marking gives on the original today."""
    import analyst_api  # noqa: PLC0415 - the API's own marking of a page
    import build_console_fixture  # noqa: PLC0415

    fixture = json.loads(build_console_fixture.OCCURRENCE.read_text(encoding="utf-8"))
    by_sha = {hashlib.sha256(data).hexdigest(): data for data in originals.values()}
    for entry in fixture["pages"]:
        width, height, words = analyst_api.page_words(by_sha[entry["sha256"]], entry["page"])
        found, boxes = analyst_api.mark_text(
            words, " ".join(entry["find"]), occurrence=entry["occurrence"]
        )
        view = entry["view"]
        assert (found, view["width"], view["height"]) == (view["found"], width, height)
        assert [
            {"x0": x0 / width, "y0": y0 / height, "x1": x1 / width, "y1": y1 / height}
            for x0, y0, x1, y1 in boxes
        ] == view["boxes"]
