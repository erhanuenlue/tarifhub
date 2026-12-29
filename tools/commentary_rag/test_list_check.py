"""The comparison of the BAG's workbook with its PDF of the list, position by position, and the one general change.

The rule is tried on short texts first. The entries come from recorded pages of the July list (list_check_pages.json: the words
of a page with their boxes, as pdftotext prints them, and the rows of the workbook, public BAG material), so CI needs no
original. What each recorded position has to give stands here by name, taken from the printed page. CI cannot see the other
1280 positions: docs/evidence/2026-12-25-list-notices/scripts/check.py reads the originals.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import list_check as lc
import test_all_changed_positions as recorded_all
from fastapi.testclient import TestClient

recorded, api = recorded_all.recorded, recorded_all.api  # the evidence answer over its own recorded inputs, every model refused

# --- the rule ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("one", "other"), [
    ("Nur bei Verdacht auf Malaria", "nur  bei\nVERDACHT auf\u00a0Malaria"),  # case and whitespace
    ("Blutgruppe", "Blut\u00adgruppe"),  # a soft hyphen
    ("Blut-\ngruppe, quantitativ", "Blutgruppe quantitativ"),  # punctuation, also at a line's end
    ("siehe https://www.bag.admin.ch", "siehe http://www.bag.admin.ch"),
    ("siehe www.bag.admin.ch", "siehe https://www.bag.admin.ch"),
    ("«ql»", '"ql"'), ("„ql“", "‚ql‘"), ("´ql´", "'ql'"),  # quotation marks
    ("1. Serum; 2. Plasma.", "1 Serum 2 Plasma"),
    ("• Osteoporose", "- Osteoporose"),
    ("m²", "m2"), ("ﬁbrin", "fibrin"), ("Zu\u0308rich", "Zürich"),  # NFKC
    ("Kapitel 1-\n10", "Kapitel 1-10"),  # the line break after the dash of a range
    ("Kapitel 1 - 10", "Kapitel 1 10"),  # a dash that stands apart is punctuation
    ("Kapitel 1\u201310", "Kapitel 1-10"),  # a dash is a dash, whatever its length
    ("", " \n"),
])
def test_what_does_not_count(one, other) -> None:
    assert lc.differing(one, other) is None and lc.differing(other, one) is None


@pytest.mark.parametrize(("one", "other", "mine", "others"), [
    ("maximal 5 Mal", "maximal Mal", ["5"], []),
    ("negativ", "ql", ["negativ"], ["ql"]),
    ("Spezies", "Spezien", ["Spezies"], ["Spezien"]),  # one letter
    ("1285.00", "128500", ["1285.00"], ["128500"]),  # a mark directly between two digits
    ("Kapitel 1-10", "Kapitel 110", ["1-10"], ["110"]),
    ("Kapitel 1-10", "Kapitel 1 10", ["1-10"], ["1", "10"]),
    ("Kapitel 1-\n10", "Kapitel 1/10", ["1-", "10"], ["1/10"]),
    ("Kapitel 1- 10", "Kapitel 1-10", ["1-", "10"], ["1-10"]),  # a space after the dash is no line break
    ("3,5 g", "3.5 g", ["3,5"], ["3.5"]),
    ("≥ 65 Jahre", "65 Jahre", ["≥"], []),
    ("> 65", "< 65", [">"], ["<"]),
    ("10 %", "10", ["%"], []), ("und/oder", "und oder", ["und/oder"], ["und", "oder"]),
    ("± 2", "2", ["±"], []), ("a+b", "ab", ["a+b"], ["ab"]), ("a=b", "ab", ["a=b"], ["ab"]), ("Test*", "Test", ["Test*"], ["Test"]),
    ("≤ 3", "≥ 3", ["≤"], ["≥"]),
    ("37 °C", "37 C", ["°C"], ["C"]),  # any other sign counts as well: rather a notice than silence
    ("", "ql", [], ["ql"]),
])
def test_what_counts_and_which_words_differ(one, other, mine, others) -> None:
    for a, b, wanted in ((one, other, (mine, others)), (other, one, (others, mine))):
        found = lc.differing(a, b)
        assert found is not None
        assert tuple([text[s:e] for s, e in spans] for text, spans in zip((a, b), found.words, strict=True)) == wanted


def test_a_word_split_otherwise_is_no_differing_word_beside_a_real_one() -> None:
    found = lc.differing("25-Hydroxy-Vitamin-D (25-\nOH-D3 und D2) im Blut", "25-Hydroxy-Vitamin-D (25-OH-D3 und D2) im Serum")
    assert [["Blut"], ["Serum"]] == [
        [t[s:e] for s, e in spans]
        for t, spans in zip(("25-Hydroxy-Vitamin-D (25-\nOH-D3 und D2) im Blut", "25-Hydroxy-Vitamin-D (25-OH-D3 und D2) im Serum"), found.words, strict=True)
    ]


def shown(text: str, spans, at) -> str:
    """The place as the page draws it: its windows with the cuts between them."""
    place = lc.place(text, spans, at)
    held = " … ".join("".join(p.text for p in window) for window in place.windows)
    return ("… " if place.cut_before else "") + held + (" …" if place.cut_after else "")


def test_the_place_holds_the_differing_words_with_up_to_eight_around_them() -> None:
    long = "eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf"
    found = lc.differing(long, long.replace("sieben", "SIEBZEHN"))
    assert shown(long, found.words[0], found.places[0]) == "… drei vier fünf sechs sieben acht neun zehn elf …"
    assert "".join(p.text for w in lc.place(long, found.words[0], found.places[0]).windows for p in w if p.differs) == "sieben"
    first = lc.differing(long, "null" + long)  # nothing stands before it: the words after it take the room
    assert shown(long, first.words[0], first.places[0]) == "eins zwei drei vier fünf sechs sieben acht neun …"
    gone = lc.differing(long, long.replace("sieben ", ""))  # words only the other text holds: the same place, nothing marked
    other = long.replace("sieben ", "")
    assert shown(other, gone.words[1], gone.places[1]) == "… drei vier fünf sechs acht neun zehn elf …"
    assert not any(p.differs for w in lc.place(other, gone.words[1], gone.places[1]).windows for p in w)


def test_two_places_of_one_text_are_two_windows_and_near_ones_are_one() -> None:
    words = [f"w{chr(97 + i)}" for i in range(26)]
    text = " ".join(words)
    far = lc.differing(text, text.replace("wb ", "xx ").replace("wy", "yy"))
    assert shown(text, far.words[0], far.places[0]) == "wa wb wc wd we wf wg wh wi … wr ws wt wu wv ww wx wy wz"
    near = lc.differing(text, text.replace("wj", "xx").replace("wm", "yy"))
    assert len(lc.place(text, near.words[0], near.places[0]).windows) == 1


def test_the_whole_text_in_parts_is_the_text_itself() -> None:
    text = "Nur bei\n- Verdacht, maximal 5 Mal.\n"
    found = lc.differing(text, text.replace(" 5", ""))
    parts = lc.parts(text, found.words[0])
    assert "".join(p.text for p in parts) == text and [p.text for p in parts if p.differs] == ["5"]


# --- the entries of the PDF -------------------------------------------------------------------------------

RECORDED = json.loads((Path(__file__).resolve().parent / "list_check_pages.json").read_text(encoding="utf-8"))
END = "2026-07-01"
ROWS = RECORDED["rows"]
BOOK, PDF = (lc.File(kind, END, **{"sha256": f["sha256"], "url": f["url"]}) for kind, f in RECORDED["files"].items())


def pages(change=None) -> list[list[tuple]]:
    """The recorded pages at their numbers, the others empty; ``change`` may spoil them first."""
    held = {int(n): [tuple(w) for w in words] for n, words in RECORDED["pages"].items()}
    if change:
        change(held)
    return [held.get(n, []) for n in range(1, max(held) + 1)]


def printed(change=None) -> lc.PrintedList:
    held = pages(change)
    return lc.PrintedList(held, lc.entries(held))


PRINTED = printed()


def check(position: str, book: dict | None = None, held: lc.PrintedList | None = PRINTED, files=(BOOK, PDF)) -> dict:
    row = ROWS.get(position) if book is None else book
    return lc.check(position, held, {c: tuple(v) for c, v in row.items()} if row else None, files, analyst_api._marks)


def columns(found: dict) -> dict[str, dict]:
    assert found["state"] == "verglichen"
    return {c["column"]: c for c in found["columns"]}


def drawn(side: dict) -> list[str]:
    """Each place as the page draws it, the differing words in brackets."""
    return [
        ("… " if p["cut_before"] else "")
        + " … ".join(" ".join("".join(f"[{x['text']}]" if x["differs"] else x["text"] for x in w).split()) for w in p["windows"])
        + (" …" if p["cut_after"] else "")
        for p in side["places"]
    ]


def test_every_recorded_entry_is_read_by_its_labels() -> None:
    assert set(PRINTED.entries) >= set(ROWS) and None not in PRINTED.entries.values()
    text = {c: v.text for c, v in PRINTED.entries["1006.00"].columns.items()}
    assert (text["TP"], text["Bezeichnung"], text["Analysentechnik"], text["Bemerkungen"]) == (
        "38.2", "Vitamin D", "Nicht spezifiziert", "Entspricht der Summe der beiden Formen von 25-Hydroxy-Vitamin-D (25-OH-D3 und 25-OH-D2)")
    assert text["Limitationen"].startswith("1. Nur einmal verrechenbar") and text["Limitationen"].endswith("pro 3 Monate verrechnet werden.")
    # two labels on one line are two columns, and an empty one stays empty
    assert (text["Probenmaterial"], text["Resultat"], text["Anwendungen pro Primärprobe"], text["Kumulierbarkeit"]) == ("Blut, Plasma, Serum", "qn", "1", "")
    assert not {"Ja", "Nein", "Laboratorien", "Hausbesuch"} & set(" ".join(text.values()).split())  # what follows is not compared


def test_an_entry_over_a_page_break_is_read_whole() -> None:
    note = PRINTED.entries["6206.60"].columns["Bemerkungen"]
    assert sorted({w.page for w in note.words}) == [674, 675] and note.text[:2] == "1." and len(note.text) > 2000
    assert check("6206.60") == {"position": "6206.60", "state": "verglichen", "columns": []}  # the workbook's whole text, over the break
    without = check("6206.60", held=printed(lambda p: p.pop(675)))  # its second page is not read: nothing is claimed
    assert without == {"position": "6206.60", "state": "nicht verglichen", "columns": []}


# --- what each recorded position gives, as its page prints it ------------------------------------------------

FOUND = {
    "1368.00": {}, "4700.00": {}, "6206.60": {},
    "1006.00": {"Limitationen": (["… ist, darf die Analyse maximal einmal pro 3 [Monat.]"], ["… ist, darf die Analyse maximal einmal pro 3 [Monate] [verrechnet] [werden.]"])},
    "3403.00": {"Resultat": (["[negativ]"], ["[ql]"])},
    "3451.00": {"Anwendungen pro Primärprobe": (["1 pro Antibiotikum, [maximal] [5]"], ["1 pro Antibiotikum"])},
    "3517.10": {"Anwendungen pro Primärprobe": (["1"], ["1 [pro] [Spezies]"])},
    "6247.60": {"Bemerkungen": (
        ["… Ausland nach Artikel 36 [Absätze] 1 und 4 KVV … GUMG und Artikel 3 [Absatz] 2 Buchstaben c und …"],
        ["… Ausland nach Artikel 36 [Absatz] 1 und 4 KVV …", "… GUMG und Artikel 3 [Absaatz] 2 Buchstaben c und …"],
    )},
}


@pytest.mark.parametrize("position", FOUND)
def test_each_recorded_position_gives_what_its_page_prints(position) -> None:
    assert {c: (drawn(v["workbook"]), drawn(v["pdf"])) for c, v in columns(check(position)).items()} == FOUND[position]


def test_a_position_can_differ_in_two_columns_and_at_two_places_of_one_page() -> None:
    assert list(columns(check("6299.56"))) == ["Bezeichnung", "Kumulierbarkeit"]
    assert [columns(check(p))[c]["pdf"]["pages"] for p, c in (("6247.60", "Bemerkungen"), ("6299.56", "Bezeichnung"))] == [[760, 761], [889]]
    two = columns(check("3349.00"))["Limitationen"]["pdf"]
    assert drawn(two)[0] == "… 2. Bei Nachweis von [einem] Resistenz- oder Pathogenitätsfaktor pro …" and len(two["places"]) == 2


@pytest.mark.parametrize("position", ROWS)
def test_both_texts_are_verbatim_and_each_place_opens_with_its_own_words_marked(position) -> None:
    for name, found in columns(check(position)).items():
        book, pdf = found["workbook"], found["pdf"]
        entry = PRINTED.entries[position].columns[name]
        assert (book["text"], pdf["text"]) == (ROWS[position][name][1], entry.text)
        assert all("".join(p["text"] for p in side["whole"]) == side["text"] for side in (book, pdf))
        (cell,) = book["places"]
        assert (cell["source"]["mode"], cell["source"]["cells"], cell["source"]["position"]) == ("cells", [ROWS[position][name][0]], position)
        for one in pdf["places"]:
            source = one["source"]
            hit, boxes = analyst_api.mark_text(PRINTED.pages[source["page"] - 1], source["find"][0], occurrence=source["occurrence"])
            marked = [w.word[0] for w in entry.words if w.page == source["page"] and w.word[1:] in boxes]
            assert hit and marked == " ".join("".join(x["text"] for x in w) for w in one["windows"]).split() and len(boxes) == len(marked)
            assert source["bag_url"].endswith(f"#page={source['page']}")


# --- one thing changed in memory each --------------------------------------------------------------------------


def word(page: int, old: str, new: str | None):
    """One word of a page printed otherwise, or not at all."""
    def change(held: dict) -> None:
        at = [i for i, w in enumerate(held[page]) if w[0] == old]
        assert at, f"the control finds no «{old}»"
        held[page][at[0] : at[0] + 1] = [(new, *held[page][at[0]][1:])] if new else []
    return change


def test_a_sign_that_stands_alone_is_found_and_opened_like_a_word() -> None:
    """With words beside it, and alone, at the occurrence that is wanted."""
    page = [(w, 10.0 * i, 10.0, 10.0 * i + 8, 20.0) for i, w in enumerate("bei Personen ≥ 65 Jahre oder ≥ 80".split())]
    for wanted, expected in ((page[1:5], ("Personen ≥ 65 Jahre", 0)), (page[2:3], ("≥", 0)), (page[6:7], ("≥", 1))):
        find, occurrence = lc.marked(page, wanted, analyst_api._marks)
        assert (find, occurrence) == expected
        assert set(analyst_api.mark_text(page, find, occurrence=occurrence)[1]) == {w[1:] for w in wanted}


def test_one_letter_in_the_pdf_gives_a_notice_and_what_does_not_count_gives_none() -> None:
    assert columns(check("1368.00")) == {}
    (at,) = {c.page for c in PRINTED.entries["1368.00"].columns.values()}
    name = PRINTED.entries["1368.00"].columns["Bezeichnung"].words[0].word[0]
    spoiled = lambda new: columns(check("1368.00", held=printed(word(at, name, new))))  # noqa: E731
    assert drawn(spoiled(name[:-1] + "ä")["Bezeichnung"]["pdf"])[0].startswith(f"[{name[:-1]}ä]")
    assert spoiled(name + ",") == spoiled(name.upper()) == spoiled("«" + name + "»") == {}
    row = copy.deepcopy(ROWS["1368.00"])
    for other in (f"{name[:2]} {name[2:]}", f"{name[:2]}\n{name[2:]}"):
        row["Bezeichnung"][1] = ROWS["1368.00"]["Bezeichnung"][1].replace(name, other)
        assert columns(check("1368.00", book=row)) == {}


def test_other_tax_points_give_a_notice_and_the_same_decimal_none() -> None:
    row = copy.deepcopy(ROWS["1006.00"])
    row["TP"][1] = "38.200000000000003"
    assert "TP" not in columns(check("1006.00", book=row))
    row["TP"][1] = "38.3"
    found = columns(check("1006.00", book=row))["TP"]
    assert (drawn(found["workbook"]), drawn(found["pdf"]), found["pdf"]["places"][0]["source"]["find"]) == (["[38.3]"], ["[38.2]"], ["38.2"])


@pytest.mark.parametrize(("what", "change"), [
    ("a label is missing", word(68, "Bemerkungen", None)),
    ("a label is printed otherwise", word(68, "Limitationen", "Limitation")),
    ("a label stands twice", lambda p: p[68].append(("Limitationen", 60.0, 207.0, 118.0, 217.0))),
    ("the entry has no end", word(68, "Zugelassene", None)),
    ("no tax points", word(68, "38.2", None)),
    ("tax points that are no number", word(68, "38.2", "Aufwand")),
    ("two numbers", lambda p: p[68].append(("1007.00", 63.0, 100.0, 96.0, 110.0))),
    ("the number is not read", word(68, "1006.00", "1006")),
    ("the number stands at two entries", lambda p: p.update({69: p[68]})),
    ("no text on the page", lambda p: p.update({68: []})),
    ("a word of the designation under «FB»", lambda p: p[68].append(("Urin", 463.0, 85.24, 480.0, 95.27))),
    ("a word across two columns", lambda p: p[68].append(("Serum", 200.0, 214.0, 300.0, 224.0))),
])
def test_an_entry_that_is_not_read_whole_is_not_compared_and_never_silent(what, change) -> None:
    held = printed(change)
    assert check("1006.00", held=held) == {"position": "1006.00", "state": "nicht verglichen", "columns": []}, what
    assert columns(check("3403.00", held=held)), "the other entries are read as before"


def test_a_missing_file_row_or_column_is_not_compared() -> None:
    none = {"position": "1006.00", "state": "nicht verglichen", "columns": []}
    assert check("1006.00", held=None) == check("1006.00", files=None) == lc.check("1006.00", PRINTED, None, (BOOK, PDF), analyst_api._marks) == none
    row = {c: v for c, v in ROWS["1006.00"].items() if c != "Kumulierbarkeit"}
    assert check("1006.00", book=row) == none
    # an empty cell and one the file does not hold are both no text, and a text beside it is a difference
    row = {**ROWS["1006.00"], "Kumulierbarkeit": [ROWS["1006.00"]["Kumulierbarkeit"][0], None]}
    assert list(columns(check("1006.00", book=row))) == ["Limitationen"]
    found = columns(check("1006.00", book={**ROWS["1006.00"], "Bemerkungen": [ROWS["1006.00"]["Bemerkungen"][0], None]}))["Bemerkungen"]
    assert found["workbook"]["text"] == "" and found["workbook"]["places"][0]["windows"] == [] and found["pdf"]["places"][0]["source"]["find"]
    found = columns(check("1006.00", book={**ROWS["1006.00"], "Kumulierbarkeit": ["K4", "Nicht kumulierbar"]}))["Kumulierbarkeit"]
    assert found["pdf"]["text"] == "" and found["pdf"]["places"][0]["source"]["find"] == ["Kumulierbarkeit"]  # nothing stands under it


# --- the general change ----------------------------------------------------------------------------------------


class Files:
    """The three recorded pages, with one word printed otherwise, or a page or a file missing."""

    def __init__(self, spoil: dict | None = None) -> None:
        self.held = copy.deepcopy(RECORDED["general"])
        for name, change in (spoil or {}).items():
            self.held[name] = change(self.held[name])

    def document(self, kind: str, edition: str):
        """The recorded file."""
        found = self.held.get(f"{kind}/{edition}")
        return (found["sha256"], f"https://example.org/{kind}/{edition}") if found else None

    def words(self, sha: str, page: int):
        """Its one recorded page."""
        return next((f["words"] for f in self.held.values() if (f["sha256"], f["page"]) == (sha, page)), None)

    def lacks(self, sha: str, position: str) -> bool:
        """Not asked here."""
        raise AssertionError("the general change asks for no position")


JANUARY, JULY, COMMENTARY = "full_list_pdf/2026-01-01", "full_list_pdf/2026-07-01", "commentary_pdf/2026-07-01"
BEFORE = (
    "Einzig für das ärztliche Praxislaboratorium kann für gewisse, in der Analysenliste bezeichnete Analysen, ein Tarif nach den "
    "Artikeln 46 und 48 KVG festgesetzt werden (Art. 52 Abs. 3 KVG)."
)
AFTER = BEFORE.replace("den Artikeln 46 und 48 KVG", "Artikel 46 KVG")
SAYS = (
    "In diesem Rahmen wurde Artikel 48 KVG aufgehoben. Der entsprechende Verweis in Artikel 28 Absatz 3 KLV und in der AL muss "
    "demzufolge angepasst werden."
)


def test_the_general_change_stands_with_its_three_places() -> None:
    found = lc.general_change(Files(), "2026-01-01", END, 174)
    assert found["changed"] == 174
    assert [found[k]["text"] for k in ("before", "after", "commentary")] == [BEFORE, AFTER, SAYS]
    places = [(s["kind"], s["edition"], s["page"], s["mode"], s["find"]) for s in (found[k]["source"] for k in ("before", "after", "commentary"))]
    assert places == [("full_list_pdf", "2026-01-01", 4, "text", [BEFORE]), ("full_list_pdf", END, 4, "text", [AFTER]), ("commentary_pdf", END, 8, "text", [SAYS])]


def says(old: str, new: str, last: bool = False):
    """The page prints one word otherwise."""
    def change(file: dict) -> dict:
        at = [i for i, w in enumerate(file["words"]) if w == old]
        assert at, f"the control finds no «{old}»"
        file["words"][at[-1 if last else 0]] = new
        return file
    return change


@pytest.mark.parametrize("spoil", [
    {JANUARY: says("Artikeln", "Artikel")},
    {JULY: says("46", "47")},
    {JULY: says("festgesetzt", "festgelegt")},
    {COMMENTARY: says("aufgehoben.", "angepasst.")},
    {COMMENTARY: says("demzufolge", "nicht")},
    {JULY: lambda f: {**f, "words": [*f["words"], *BEFORE.split()]}},  # the page prints the sentence of January as well
    {JULY: lambda f: {**f, "words": [*f["words"], *AFTER.split()]}},  # or its own twice
    {JANUARY: lambda f: {**f, "words": Files().held[JULY]["words"]}},  # January already printed it
    {COMMENTARY: lambda f: {**f, "page": 9}},  # the page is not read
    {COMMENTARY: says("4.2", "4.3")},  # the section the page names is another one
    {JANUARY: says("Einleitende", "Allgemeine")}, {JULY: says("Einleitende", "Allgemeine")},  # or the chapter
    {COMMENTARY: lambda f: {**f, "words": SAYS.split() + [w for w in f["words"] if w != "aufgehoben."]}},  # it begins below the sentence
    {JANUARY: lambda f: None}, {JULY: lambda f: None}, {COMMENTARY: lambda f: None},
])
def test_the_general_change_is_gone_when_a_page_prints_something_else(spoil) -> None:
    assert lc.general_change(Files(spoil), "2026-01-01", END, 174) is None


def test_the_general_change_belongs_to_january_and_july_alone() -> None:
    assert lc.general_change(Files(), "2025-07-01", END, 174) is None and lc.general_change(Files(), "2026-01-01", "2027-01-01", 174) is None


# --- the route -------------------------------------------------------------------------------------------------

KEY = recorded_all.KEY
CHANGED = [p for p in ROWS if p in recorded_all.INPUTS["briefs"]]
ADDRESS = f"/api/v1/comparisons/{KEY}/list-check"


@pytest.fixture()
def lists(monkeypatch):
    """The API over the recorded pages: the committed manifest and its lock, and bytes that stand for each file."""

    class Stored:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def snapshot(self):
            return self

        def comparison(self, key):
            return {"comparison_key": key, "from_edition": "2026-01-01", "to_edition": END, "summary": {}} if key == KEY else None

        def positions(self, key):
            return [{"code": p, "status": b["item"]["status"]} for p, b in recorded_all.INPUTS["briefs"].items()]

    class Recorded(analyst_api._EvidenceFiles):
        def words(self, sha: str, page: int):
            return Files().words(sha, page)

    monkeypatch.setattr(analyst_api, "_store", Stored)
    monkeypatch.setattr(analyst_api, "_refuse_locked", lambda *_: None)
    monkeypatch.setattr(analyst_api, "_EvidenceFiles", Recorded)
    monkeypatch.setattr(analyst_api, "_sheet_rows", lambda data: {p: {c: tuple(v) for c, v in row.items()} for p, row in ROWS.items()})
    monkeypatch.setattr(analyst_api, "_EVIDENCE_SHEETS", {})
    monkeypatch.setattr(analyst_api, "_PRINTED_LISTS", {})
    monkeypatch.setattr(analyst_api.DOCUMENTS, "verified", lambda sha, approved=None: (sha.encode(), None))
    # of January nothing is recorded here: its list holds no entry, so nothing but the two files of July is compared
    monkeypatch.setattr(lc, "page_words", lambda data: pages() if data == PDF.sha256.encode() else [])
    return TestClient(analyst_api.app)


def test_the_route_gives_each_position_asked_and_the_general_change(lists) -> None:
    body = lists.get(ADDRESS, params={"position": ["6247.60", "1368.00", "6247.60"]}).json()
    assert {k: body[k] for k in ("schema", "comparison_key", "edition")} == {"schema": "list-check/1", "comparison_key": KEY, "edition": END}
    assert body["positions"] == [check("6247.60"), check("1368.00")]
    assert body["general_change"] == lists.get(ADDRESS).json()["general_change"] and body["general_change"]["changed"] == 174
    assert lists.get(ADDRESS).json()["positions"] == []


def test_the_route_refuses_what_is_no_position_number(lists) -> None:
    assert lists.get(ADDRESS, params={"position": "1006.00"}).status_code == 200
    for wrong in ("1006", "1006.00 ", "x"):
        reply = lists.get(ADDRESS, params={"position": wrong})
        assert reply.status_code == 422 and wrong not in reply.json()["detail"].split()
    assert lists.get(ADDRESS, params={"position": ["1006.00"] * 11}).status_code == 422
    assert lists.get(ADDRESS.replace(KEY, "0" * 64)).status_code == 404


def test_a_list_that_cannot_be_read_says_so_and_nothing_is_kept_of_it(lists, monkeypatch) -> None:
    def broken(data):
        raise RuntimeError("pdftotext could not read the list")

    with monkeypatch.context() as spoiled:
        spoiled.setattr(lc, "page_words", broken)
        body = lists.get(ADDRESS, params={"position": CHANGED}).json()
        assert body["positions"] == [{"position": p, "state": "nicht verglichen", "columns": []} for p in CHANGED]
    assert analyst_api._PRINTED_LISTS == {}
    assert lists.get(ADDRESS, params={"position": "1006.00"}).json()["positions"] == [check("1006.00")]
    monkeypatch.setattr(lc, "page_words", broken)  # the bytes under a SHA-256 stay the same: they are read once
    assert lists.get(ADDRESS, params={"position": "1006.00"}).json()["positions"] == [check("1006.00")]


@pytest.mark.parametrize("gone", [BOOK, PDF], ids=lambda f: f.kind)
def test_a_file_that_was_read_and_is_gone_since_is_not_compared(lists, monkeypatch, gone) -> None:
    """Its link would open nothing, and what the installation holds now was not compared."""
    asked = {"position": ["1006.00", "1368.00"]}
    assert [p["state"] for p in lists.get(ADDRESS, params=asked).json()["positions"]] == ["verglichen", "verglichen"]

    def verified(sha, approved=None):
        if sha == gone.sha256:
            raise analyst_api._Refusal(503, "Quelle nicht verfügbar", "the file is not on this installation")
        return sha.encode(), None

    monkeypatch.setattr(analyst_api.DOCUMENTS, "verified", verified)
    assert lists.get(ADDRESS, params=asked).json()["positions"] == [{"position": p, "state": "nicht verglichen", "columns": []} for p in asked["position"]]


@pytest.mark.parametrize("why", ["is gone", "holds other bytes"])
@pytest.mark.parametrize("gone", [(kind, edition) for kind, edition, *_ in lc.GENERAL], ids="/".join)
def test_the_general_change_is_gone_with_each_of_its_three_files_also_after_it_was_read(lists, monkeypatch, gone, why) -> None:
    """What was read of a file is kept by its SHA-256: the statement needs the file itself, now."""
    asked = {"position": "1006.00"}
    before = lists.get(ADDRESS, params=asked).json()
    assert before["general_change"] and before["positions"] == [check("1006.00")]
    sha = analyst_api._EvidenceFiles(analyst_api.DOCUMENTS.approve()).document(*gone)[0]

    def verified(asked_sha, approved=None):
        if asked_sha == sha:
            raise analyst_api._Refusal(503, "Quelle nicht verfügbar", "gone") if why == "is gone" else analyst_api._Refusal(409, "Quelle weicht ab", "other bytes")
        return asked_sha.encode(), None

    monkeypatch.setattr(analyst_api.DOCUMENTS, "verified", verified)
    after = lists.get(ADDRESS, params=asked).json()
    assert after["general_change"] is None and lists.get(ADDRESS).json()["general_change"] is None
    if sha != PDF.sha256:  # the notices rest on the two files of July alone
        assert after["positions"] == before["positions"]


@pytest.mark.parametrize("locked", ["edition", "document"])
def test_a_list_the_lock_does_not_let_out_is_not_read_even_when_it_was(lists, monkeypatch, locked) -> None:
    assert lists.get(ADDRESS, params={"position": "1006.00"}).json()["positions"][0]["columns"]
    lock = type(analyst_api.DOCUMENTS.approve().lock)
    if locked == "edition":
        monkeypatch.setattr(lock, "why", lambda self, edition: "locked" if edition == END else None)
    else:
        monkeypatch.setattr(lock, "why_document", lambda self, sha: "locked" if sha == PDF.sha256 else None)
    body = lists.get(ADDRESS, params={"position": "1006.00"}).json()
    assert body["positions"] == [{"position": "1006.00", "state": "nicht verglichen", "columns": []}] and body["general_change"] is None
    approved = analyst_api.DOCUMENTS.approve()
    assert analyst_api._printed_list(approved, PDF.sha256) is None and analyst_api._printed_list(approved, "0" * 64) is None


def test_no_answer_asks_for_the_comparison_of_the_two_files(api, monkeypatch) -> None:
    before = recorded_all.ask(api, "1006.00")
    for name in ("read", "check", "general_change", "compared"):
        monkeypatch.setattr(lc, name, lambda *_: pytest.fail("an answer asked for it"))
    after = recorded_all.ask(api, "1006.00")
    assert {**after, "answer_id": None, "created_at": None} == {**before, "answer_id": None, "created_at": None}
    assert "list-check" not in json.dumps(after)
