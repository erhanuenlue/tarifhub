"""Offline tests for the product's commentary passages and their links (issue #186), on generated
PDFs and written records: footnotes cut out under the section of their marker, page breaks, the
validity sentence, and the product index's own tables. originals_check.py holds the same
rules on the two BAG commentaries. Expected values are the texts written into the inputs."""

from __future__ import annotations

import shutil
import sqlite3
import sys
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_brief
import corpus
import evidence_search
import generation
import passage_index
import passage_links
import product_index
import product_passages
import section_reader
from retrieval import Hit
from test_change_brief import StandInE5
from test_section_reader import BODY, HEAD, NOTE, PAGES, styled_pdf

JUL = "2026-07-01"


def words(text: str) -> int:
    return len(text.split())


def parsed(pages, budget: int = 200) -> tuple[list[corpus.Passage], bytes]:
    """The evaluation parser's passages of a generated PDF, with its bytes."""
    data = styled_pdf(pages)
    texts, problem = corpus._extract_pages(shutil.which("pdftotext"), data)
    assert problem is None
    document = SimpleNamespace(path="k.pdf", source_url="https://www.bag.admin.ch/k.pdf")
    return corpus._parse(JUL, document, "ab" * 32, texts, words, budget).passages, data


def made(pages, budget: int = 200) -> tuple[dict[str, corpus.Passage], product_passages.Cut]:
    passages, data = parsed(pages, budget)
    cut = product_passages.cut(passages, data, words)
    return {p.passage_id: p for p in cut.passages}, cut


# --------------------------------------------------------------------------- #
# The cut
# --------------------------------------------------------------------------- #


def test_a_footnote_becomes_a_passage_of_its_markers_section() -> None:
    before, _ = parsed(PAGES)
    assert any("6203.56" in p.text for p in before if p.section == "2.4")  # what is repaired
    by_id, cut = made(PAGES)
    note = by_id[f"{JUL}/p1/s2.3/fn1"]
    assert (note.text, note.section, note.page, note.split) == (
        "6203.56, 6203.60, 6204.56",
        "2.3",
        1,
        "footnote",
    )
    assert note.section_title == by_id[f"{JUL}/p1/s2.3/1"].section_title
    assert [pid for pid, p in by_id.items() if "6203.56" in p.text] == [note.passage_id]
    assert by_id[f"{JUL}/p1/s2.4/1"].text.endswith("die fees for service entfallen.")
    assert "Positionen angepasst." in by_id[f"{JUL}/p1/s2.3/1"].text
    assert (cut.markers, cut.problems) == (1, ())


def test_body_passages_keep_their_numbers_and_one_of_only_footnote_text_is_gone() -> None:
    codes = [f"62{n:02d}.56" for n in range(3, 40)]
    lines = [", ".join(codes[:13]) + ",", ", ".join(codes[13:26]) + ",", ", ".join(codes[26:])]
    note = [(f"|^1| {lines[0]}", NOTE, 0), *((line, NOTE, 0) for line in lines[1:])]
    # the text is set in the most frequent size of the page, so it needs more words than the note
    body = [("Die Kosten sinken damit in jedem Jahr um einen festen Betrag.", BODY, 0)] * 3
    pages = [[*PAGES[0][:3], *body, *PAGES[0][3:5], *note, PAGES[0][-1]]]
    before, _ = parsed(pages, budget=16)
    by_id, _ = made(pages, budget=16)
    bodies = {pid for pid in by_id if "/fn" not in pid}
    gone = {p.passage_id for p in before} - bodies
    assert gone and all("62" in p.text for p in before if p.passage_id in gone)
    assert bodies < {p.passage_id for p in before}
    assert by_id[f"{JUL}/p1/s2.3/fn1"].text == " ".join(lines)


def test_a_small_number_without_a_footnote_stays() -> None:
    """An exponent is set like a marker; no footnote of that number is printed on the page."""
    line = ("Die Fläche beträgt 12 m|^2| pro Platz.", BODY, 0)
    by_id, cut = made([[*PAGES[0][:2], line, *PAGES[0][2:]]])
    assert "2 pro Platz." in by_id[f"{JUL}/p1/s2.3/1"].text
    assert cut.markers == 1


def test_a_footnote_without_a_marker_stays_and_is_named() -> None:
    unmarked = ("In der AL wird die Referenzierung angepasst.", BODY, 0)
    by_id, cut = made([[PAGES[0][0], unmarked, *PAGES[0][2:]]])
    assert not any("/fn" in pid for pid in by_id)
    assert any("6203.56" in p.text for p in by_id.values())
    assert cut.problems == ("Fussnote 1 (S. 1): nicht abgrenzbar",)


def test_a_document_without_footnotes_is_unchanged() -> None:
    pages = [[PAGES[0][0], ("Ohne Fussnote angepasst.", BODY, 0), PAGES[0][-1]]]
    before, data = parsed(pages)
    assert list(product_passages.cut(before, data, words).passages) == before


def test_a_passage_over_the_models_limit_is_embedded_whole() -> None:
    seen = []

    class Embedder:
        def embed(self, text):
            seen.append(text)
            return [float("zwölf" in text), 1.0]

    whole = product_passages.WholeTextEmbedder(Embedder(), words, 5)
    assert whole.embed("eins zwei drei vier fünf") == [0.0, 1.0]
    assert seen == ["eins zwei drei vier fünf"]  # within the limit: the text as it is
    text = "eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf"
    vector = whole.embed(text)
    assert " ".join(seen[1:]) == text and all(words(part) <= 5 for part in seen[1:])
    assert 0 < vector[0] < 1 and vector[1] == 1.0


# --------------------------------------------------------------------------- #
# The links
# --------------------------------------------------------------------------- #


def record(pid: str, text: str, title: str = "Tarifanpassung") -> dict:
    edition, page, section, _ = pid.split("/")
    return {
        "passage_id": pid,
        "edition": edition,
        "page": int(page[1:]),
        "section": section[1:],
        "section_title": title,
        "text": text,
    }


def written(*passages: tuple) -> dict[str, dict]:
    return {f"{JUL}/{pid}": record(f"{JUL}/{pid}", *rest) for pid, *rest in passages}


# A commentary with a chapter of refused applications: its heading stands above section 3.1 on the
# first page, or alone at that page's foot, and the section runs on to the second page.
REFUSED = [
    [("2.1 Position 1779.00", HEAD, 0), ("Der Tarif sinkt, weil die Analyse seit Jahren viel weniger Aufwand macht.", BODY, 0),
     ("3.", HEAD, 0), ("Abgelehnte Anträge", HEAD, 0),
     ("3.1 GAAD zur Früherkennung", HEAD, 0), ("Der Antrag betraf den Score der Früherkennung.", BODY, 0)],
    [("Der Nutzen des Scores ist für die Patientinnen und Patienten nicht belegt.", BODY, 0),
     ("4.", HEAD, 0), ("Redaktionelle Anpassungen", HEAD, 0), ("4.1 Diverse", HEAD, 0),
     ("Die Schreibweise mehrerer Bezeichnungen ändert.", BODY, 0)],
]
AT_THE_FOOT = [[*REFUSED[0][:4]], [*REFUSED[0][4:], *REFUSED[1]]]


@pytest.mark.parametrize(
    ("pages", "named"),
    [(REFUSED, {f"{JUL}/p2/s3.1/1"}), (AT_THE_FOOT, {f"{JUL}/p2/s3.1/1"})],
    ids=["heading above its section", "heading at the foot of the page before"],
)
def test_a_model_is_told_that_a_passage_stands_under_the_refused_applications(pages, named) -> None:
    """A passage says that its application was refused only in its chapter's heading, which the parser
    leaves with one passage or with none."""
    passages, data = parsed(pages)
    records = {p.passage_id: {**asdict(p)} for p in passages}
    sha = passages[0].document_sha256
    silent = {pid for pid, r in records.items() if r["section"] == "3.1" and "Abgelehnte" not in r["text"]}
    assert silent == named  # what is repaired

    given = passage_links.under_refused(records, {sha: section_reader.headings(data)})

    title = "GAAD zur Früherkennung"
    assert {pid: r["section_title"] for pid, r in given.items() if pid in named} == {pid: f"Abgelehnte Anträge: {title}" for pid in named}
    assert all(f'abschnittstitel="Abgelehnte Anträge: {title}"' in generation._passage(given[pid]) for pid in named)
    # every other passage is the record itself, so what a model is given of it stays byte for byte
    assert all(given[pid] is records[pid] for pid in records.keys() - named)
    assert records.keys() == given.keys() and all(records[pid]["section_title"] == title for pid in named)


def test_a_section_the_import_reads_names_its_chapter_of_refused_applications() -> None:
    passages, data = parsed(REFUSED)
    sections, _ = section_reader.sections(passages, [])
    assert not any("Abgelehnte" in text for s in sections for text in (s.title, *(x.text for x in s.sentences)))  # what is repaired
    given = {s.number: s for s in passage_links.sections_under_refused(sections, section_reader.headings(data))}
    assert given["3.1"].title == "Abgelehnte Anträge: GAAD zur Früherkennung"
    assert all(given[s.number] is s for s in sections if s.number != "3.1")


@pytest.mark.parametrize(
    ("end", "open_"),
    [
        ("nicht zutreffen:", True),
        ("entspräche die Aufnahme", True),
        ("und 13 TP,", True),
        ("gilt ab heute.", False),
        ("gilt das?", False),
        ("(siehe Abschnitt 2.4)", False),
        ("«fees for service»", False),
    ],
)
def test_what_an_open_page_end_is(end, open_) -> None:
    records = written(("p6/s2.5/1", end), ("p7/s2.5/1", "• Als einziger Anbieter"))
    expected = {f"{JUL}/p6/s2.5/1": f"{JUL}/p7/s2.5/1"} if open_ else {}
    assert passage_links.continuations(records) == expected


def test_only_the_last_body_passage_of_a_page_is_continued() -> None:
    records = written(
        ("p6/s2.5/9", "Sie lauten:"),
        ("p6/s2.5/10", "und zwar"),  # 10 comes after 9, not after 1
        ("p6/s2.5/fn4", "Medienmitteilung"),
        ("p7/s2.5/2", "zweitens."),
        ("p7/s2.5/1", "erstens."),
        ("p6/s2.6/1", "Ein Abschnitt, der endet"),
        ("p7/s3.1/1", "Ein anderer Abschnitt."),
    )
    assert passage_links.continuations(records) == {f"{JUL}/p6/s2.5/10": f"{JUL}/p7/s2.5/1"}


def anchor(pid: str, section: str, **fields) -> dict:
    page = int(pid.split("/", maxsplit=1)[0][1:])
    base = {"match": "number", "part": "sentence", "own_section": False, "matched": []}
    return {
        **base,
        "passage_id": f"{JUL}/{pid}",
        "edition": JUL,
        "page": page,
        "section": section,
        **fields,
    }


def test_the_date_comes_from_the_section_that_holds_the_change() -> None:
    """The shape of 4700.00: its step stands in a section about another position, which has its
    own date; the section that lowers the tariff names no position in its heading."""
    records = written(
        ("p4/s2.4/1", "Die Auftragstaxe wird um CHF 5.- gekürzt."),
        ("p5/s2.4/1", "Diese Änderungen treten per 1. Juli 2026 in Kraft."),
        ("p6/s2.5/1", "4700.00 sinkt von 21.6 TP auf 16.6 TP.", "Position 1368.00"),
        ("p7/s2.5/1", "Diese Änderung tritt per 1. Juli 2026 in Kraft.", "Position 1368.00"),
    )
    position = {
        "bag_code": "4700.00",
        "designation": "Auftragstaxe",
        "commentary": [
            anchor("p4/s2.4/1", "2.4", match="designation"),
            anchor("p6/s2.5/1", "2.5"),
        ],
        "in_force": [anchor("p7/s2.5/1", "2.5"), anchor("p5/s2.4/1", "2.4")],
    }
    found = passage_links.validity(position, records)
    assert asdict(found) == {
        "position": "4700.00",
        "passage_id": f"{JUL}/p5/s2.4/1",
        "way": "position_section",
    }
    only_other = {**position, "in_force": position["in_force"][:1]}
    assert passage_links.validity(only_other, records).way == "section_of_others"
    own = {**position, "bag_code": "1368.00", "in_force": [anchor("p7/s2.5/1", "2.5", own_section=True)]}
    assert passage_links.validity(own, records).way == "own_section"


def test_no_date_is_invented_where_the_section_states_none() -> None:
    records = written(
        ("p7/s3.1/1", "Der Antrag zu 3417.00 wird abgelehnt."),
        ("p8/s4.1/1", "Die Änderungen treten per 1. Juli 2026 in Kraft."),
    )
    position = {"bag_code": "3417.00", "commentary": [anchor("p7/s3.1/1", "3.1")], "in_force": []}
    assert passage_links.validity(position, records) is None


class Fixed:
    """A ranking that is the same for every query."""

    def __init__(self, *pids: str) -> None:
        self.pids = pids

    def rank(self, query, *, method, editions):
        """The fixed ranking, best first."""
        return [Hit(pid, 1.0 / n) for n, pid in enumerate(self.pids, start=1)]


def searches(ranked: list[str], supplied: list[str], continued: dict, rounds: int = 1, last=()):
    """What the agent's own search tool returns, round by round, over a linked ranking."""
    records = {p: {**record(f"{JUL}/p1/s1/1", "x"), "passage_id": p, "text_sha256": ""} for p in
               {*ranked, *supplied}}
    linked = passage_links.LinkedRetriever(Fixed(*ranked), continued, supplied, last)
    limits = evidence_search.SearchLimits()
    state = evidence_search.SearchState(permitted=(JUL,), supplied=tuple(supplied))
    out = []
    for n in range(rounds):
        asked = {"query": f"frage {n}", "seeking": "x"}
        result = evidence_search.search_commentary(
            asked, state, retriever=linked, passages=records, limits=limits
        )
        state = result.state
        out.append(list(result.passages))
    return out


def test_a_search_returns_a_continuation_directly_after_its_passage() -> None:
    ranked = ["a", "b", "c", "d", "e", "f", "b+"]
    assert searches(ranked, [], {"b": "b+"}) == [["a", "b", "b+", "c", "d"]]
    assert searches(ranked, [], {}) == [["a", "b", "c", "d", "e"]]  # the control


def test_a_continuation_found_first_brings_the_passage_it_continues_before_it() -> None:
    ranked = ["b+", "a", "b", "c", "d", "e"]
    assert searches(ranked, [], {"b": "b+"}) == [["b", "b+", "a", "c", "d"]]
    assert searches(["a", "c", "d", "e", "b+", "b", "f"], [], {"b": "b+"}) == [
        ["a", "c", "d", "e", "f"]  # one place left: neither half alone
    ]


def test_a_search_with_one_place_left_passes_over_an_open_passage() -> None:
    ranked = ["a", "b", "c", "d", "e", "f", "e+"]
    assert searches(ranked, [], {"e": "e+"}) == [["a", "b", "c", "d", "f"]]


def test_the_second_search_knows_what_the_first_returned() -> None:
    ranked = ["a", "b", "c", "d", "e", "f", "b+"]
    first, second = searches(ranked, ["x"], {"f": "b+", "b": "b+"}, rounds=2)
    assert first == ["a", "b", "b+", "c", "d"]
    assert second == ["e", "f"]  # f's continuation was supplied in the first round


def test_a_continuation_supplied_at_the_start_is_not_searched_again() -> None:
    ranked = ["a", "b", "b+", "c"]
    assert searches(ranked, ["b", "b+"], {"b": "b+"}) == [["a", "c"]]


def test_a_footnote_that_is_a_web_address_takes_no_place_from_the_text() -> None:
    """It says where a document is, nothing about the tariff; one that states something ranks as
    any passage does. Seen live: two addresses filled two of the five places of a search."""
    texts = {
        "x/p4/s2.4/1": "Der Tarif sinkt, siehe www.bag.admin.ch.",  # body text keeps its rank
        "x/p4/s2.4/fn2": "www.bag.admin.ch > Versicherungen > Runder Tisch",
        "x/p5/s2.4/fn3": "2019 wird als Basisjahr verwendet.",
        "x/p6/s2.5/fn4": "Medienmitteilung > https://www.bag.admin.ch/de/newnsb/x",
    }
    records = {pid: {"text": text} for pid, text in texts.items()}
    addresses = passage_links.addresses(records)
    assert addresses == {"x/p4/s2.4/fn2", "x/p6/s2.5/fn4"}
    ranked = ["x/p4/s2.4/fn2", "x/p6/s2.5/fn4", "a", "b", "c", "d", "e"]
    assert searches(ranked, [], {}, last=addresses) == [["a", "b", "c", "d", "e"]]
    assert searches(ranked[:4], [], {}, last=addresses) == [["a", "b", *ranked[:2]]]  # still found


# --------------------------------------------------------------------------- #
# The index's own tables
# --------------------------------------------------------------------------- #


def _tables(path: Path, names) -> dict[str, list]:
    with sqlite3.connect(path) as db:
        return {n: db.execute(f'SELECT * FROM "{n}" ORDER BY 1').fetchall() for n in names}


@pytest.mark.parametrize("earlier", ["analyst_index", "analyst_index_v2"])
def test_an_earlier_product_index_in_the_same_file_is_neither_read_nor_written(
    tmp_path, earlier
) -> None:
    """The first index (#186) and the second, cut with headings of one line (F08)."""
    path = tmp_path / "store.db"
    url, e5 = f"sqlite:///{path}", StandInE5()
    old = passage_index.PassageIndex.open(
        url,
        embedder=e5,
        count_passage_tokens=words,
        count_query_tokens=words,
        settings=product_index.settings(e5),
        schema=earlier,
    )
    old._db.execute(
        "INSERT INTO {p}revision (revision_id, kind, created_at, settings, settings_sha256) "
        "VALUES (7, 'development', '2026-12-14', '{}', 'old')"
    )
    old._db.execute("INSERT INTO {p}pointer (kind, revision_id) VALUES ('development', 7)")
    old.close()
    with sqlite3.connect(path) as db:
        names = [n for (n,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    before = _tables(path, names)
    index = product_index.open_index(url, e5)
    try:
        assert index.current_revision() is None  # the old pointer says 7
        index._db.execute(
            "INSERT INTO {p}revision (revision_id, kind, created_at, settings, settings_sha256) "
            "VALUES (1, 'development', '2026-12-15', '{}', 'new')"
        )
    finally:
        index.close()
    assert _tables(path, names) == before
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT revision_id FROM analyst_index_v3_revision").fetchall() == [(1,)]


def test_the_settings_of_a_revision_name_the_cut_that_built_it() -> None:
    chunker = product_index.settings(StandInE5()).chunker
    assert "corpus._parse, corpus.py sha256" in chunker
    assert product_passages.source_sha256() in chunker


def test_the_date_of_a_section_whose_heading_goes_on_below_its_first_line() -> None:
    """Section 2.2 of July lists its positions over two lines; the parser's title ends after the
    first. 1653.00 stands in the second, and section 4.1 corrects only its name in the contents."""
    title = "Positionen betreffend Immunhämatologie 1012.00, 1288.00,"
    records = {
        **written(
            ("p3/s2.2/1", f"2.2 {title} 1653.00, 1744.00: Aktualisierung des Referenzdokumentes"),
            ("p4/s2.2/1", "Diese Änderungen treten per 1. Juli 2026 in Kraft."),
            ("p8/s4.1/1", "Das Verzeichnis nennt 1653.00. Die Änderungen treten per 1. Juli 2026 in Kraft."),
        )
    }
    for pid, r in records.items():
        r["section_title"] = title if "/s2.2/" in pid else "Diverse Änderungen"
    in_force = [anchor("p4/s2.2/1", "2.2"), anchor("p8/s4.1/1", "4.1")]
    position = {
        "bag_code": "1653.00",
        "commentary": [anchor("p3/s2.2/1", "2.2"), anchor("p8/s4.1/1", "4.1")],
        "in_force": in_force,
    }
    found = passage_links.validity(position, records)
    assert (found.passage_id, found.way) == (f"{JUL}/p4/s2.2/1", "own_section")
    other = passage_links.validity({**position, "bag_code": "1999.00"}, records)
    assert other.passage_id == f"{JUL}/p8/s4.1/1"  # the control: the heading names others


def test_an_anchor_moved_to_a_footnote_carries_the_footnote_s_text_and_title() -> None:
    records = written(
        ("p4/s2.4/3", "Die Kumulierbarkeit wird angepasst."), ("p4/s2.3/fn1", "6203.56, 6203.60")
    )
    records[f"{JUL}/p4/s2.3/fn1"]["section_title"] = "Genetische Positionen"
    joined = {
        **anchor("p4/s2.4/3", "2.4"),
        "section_title": "Auftragstaxe",
        "text": "Die Kumulierbarkeit wird von 18 TP auf 13 TP angepasst. 6203.56, 6203.60",
        "pairs": [["18", "13"]],
        "shortened": True,
    }
    position = {"bag_code": "6203.56", "designation": None, "commentary": [joined], "content": []}
    ((moved,),) = [p["commentary"] for p in passage_links.resolved([position], records)]
    assert (moved["section"], moved["section_title"]) == ("2.3", "Genetische Positionen")
    assert moved["text"] == "6203.56, 6203.60" and not moved["pairs"] and not moved["shortened"]
    assert joined["text"].startswith("Die Kumulierbarkeit")  # the brief's own anchor stays


# --------------------------------------------------------------------------- #
# Headings over two lines and sentences over a page break (F08 of the review of 352d7ce)
# --------------------------------------------------------------------------- #

FIRST_LINE = "Positionen betreffend Immunhämatologie 1012.00, 1013.00,"
TWO_LINES = [
    [
        (f"2.2 {FIRST_LINE}", HEAD, 0),
        ("1653.00, 1745.00: Aktualisierung des Referenzdokumentes", HEAD, 0),
        ("Das Referenzdokument zu den Positionen wird auf die neue Version aktualisiert.", BODY, 0),
        ("Diese Änderungen treten per 1. Juli 2026 in Kraft.", BODY, 0),
        ("Seite 1 von 1", BODY, 0),
    ]
]
WHOLE_TITLE = f"{FIRST_LINE} 1653.00, 1745.00: Aktualisierung des Referenzdokumentes"


def reader(pages) -> change_brief._Commentaries:
    """The brief's commentary reader over the product's passages of a generated PDF."""
    by_id, _ = made(pages)
    texts, _ = corpus._extract_pages(shutil.which("pdftotext"), styled_pdf(pages))
    built = SimpleNamespace(passages=tuple(by_id.values()))
    return change_brief._Commentaries(built, [JUL], {JUL: texts}, {JUL: None})


def test_a_numbered_heading_over_two_lines_is_the_sections_whole_title() -> None:
    before, _ = parsed(TWO_LINES)
    assert {p.section_title for p in before} == {FIRST_LINE}  # what is repaired
    by_id, cut = made(TWO_LINES)
    assert {p.section_title for p in by_id.values()} == {WHOLE_TITLE}
    assert by_id[f"{JUL}/p1/s2.2/1"].text == before[0].text  # the words stay where they stand
    assert cut.problems == ()


def test_every_position_a_two_line_heading_names_owns_its_section() -> None:
    brief = reader(TWO_LINES)
    for bag in ("1012.00", "1013.00", "1653.00", "1745.00"):
        assert brief.own_sections(bag) == {(JUL, "2.2")}, bag
        (heading,) = [e for e in brief.naming(bag, None) if e.part == "heading"]
        assert (heading.text, heading.own_section) == (f"2.2 {WHOLE_TITLE}", True), bag
    assert brief.own_sections("1288.00") == set()  # the control: a position it does not name


def test_a_heading_on_one_line_keeps_its_title() -> None:
    """The control: the parser's title is already whole."""
    by_id, cut = made(PAGES)
    assert by_id[f"{JUL}/p1/s2.4/1"].section_title == "Tarifanpassung Auftragstaxe"
    assert cut.problems == ()


OPEN_ENDS = [
    [
        ("2.5 Position 1368.00 Neugeborenen-Screening", HEAD, 0),
        ("Die Auftragstaxe sinkt von 21.6 TP auf 16.6 TP (Medienmitteilung |^4|).", BODY, 0),
        ("Die Begründung dafür ist, dass die Argumente zur Reduktion der Auftragstaxe", BODY, 0),
        ("im Falle des Neugeborenen-Screenings nicht zutreffen:", BODY, 0),
        ("|^4| Medienmitteilung > https://www.bag.admin.ch/de/newnsb/x", NOTE, 0),
        ("Seite 1 von 3", BODY, 0),
    ],
    [
        ("• Als einziger Anbieter entrichtet das Laboratorium keine fees for service.", BODY, 0),
        ("• Das Argument der Zentralisierung trifft nicht zu.", BODY, 0),
        ("Der Tarif der Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation.", BODY, 0),
        ("3.1 GAAD zur Früherkennung", HEAD, 0),
        ("Darüber hinaus entspräche die Aufnahme der Analyse 1034.00", BODY, 0),
        ("Seite 2 von 3", BODY, 0),
    ],
    [
        ("nicht dem Gebot der Wirtschaftlichkeit. Ein weiterer Satz folgt hier.", BODY, 0),
        ("Seite 3 von 3", BODY, 0),
    ],
]
LIST = (
    "• Als einziger Anbieter entrichtet das Laboratorium keine fees for service. "
    "• Das Argument der Zentralisierung trifft nicht zu."
)


def test_a_sentence_that_ends_its_page_with_a_colon_goes_on_with_the_list_of_the_next() -> None:
    quotes = reader(OPEN_ENDS).naming("4700.00", "Auftragstaxe")
    assert [e for e in quotes if "https://" in e.text or "Medienmitteilung >" in e.text] == []
    (opened,) = [e for e in quotes if e.text.endswith("nicht zutreffen:")]
    more = opened.continued
    assert (more.page, more.passage_id, more.text, more.page_verified) == (
        2,
        f"{JUL}/p2/s2.5/1",
        LIST,  # both items of the list, and not the sentence after it
        True,
    )
    closed = [e for e in quotes if e is not opened]
    assert closed and all(e.continued is None for e in closed)  # the control: a closed sentence


def test_a_sentence_that_ends_its_page_open_goes_on_with_the_first_sentence_of_the_next() -> None:
    (gaad,) = reader(OPEN_ENDS).naming("1034.00", None)
    assert gaad.text == "Darüber hinaus entspräche die Aufnahme der Analyse 1034.00"
    assert (gaad.continued.page, gaad.continued.passage_id, gaad.continued.text) == (
        3,
        f"{JUL}/p3/s3.1/1",
        "nicht dem Gebot der Wirtschaftlichkeit.",
    )
