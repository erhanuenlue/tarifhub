"""The sentences of the judged reading and of January 2026, as the page shows them.

The word boxes are written down here as the two commentaries print them (documents 0d335bd46ade and
fe1856df9f7d, read on 29 December 2026). The test checks the sections and document hashes offline
and compares the boxes directly with each original available on the machine."""

import hashlib
import json
from pathlib import Path

import judged_reading
import pytest
import shown_sentence as ss
from section_reader import Heading, Marker

ROOT = Path(__file__).resolve().parents[2]
JANUARY = ss.Printed(
    (
        Heading(3, "1", "1. Einleitung"),
        Heading(3, "2.1", "2.1 Positionen 1583.00 und 1583.01 Okkultes Blut: Änderung der Limitationen nach Artikel 12e Buchstabe d KLV"),
        Heading(3, "2.2", "2.2 Position 1619.00 «Procalcitonin»: Tarifrevision"),
        Heading(3, "2.3", "2.3 Position 3489.00 Dermatophyten"),
        Heading(4, "3.1", "3.1 Anpassung der Referenzierung auf die Verordnung über genetische Untersuchungen beim Menschen (GUMV) und redaktionelle Anpassungen"),
        Heading(5, "3.2", "3.2 Änderung von Artikel 42 KLV aufgrund BAG-Kriterien"),
    ),
    (Marker(1, 5, "ren unter anderem auf dem Reglement und Weiterbildungsprogramm", "zur Spezialistin/zum Spezialisten"),),
)
JULY = ss.Printed(
    (
        Heading(3, "1", "1. Einleitung"),
        Heading(3, "2.1", "2.1 Position 1779.00 Placental Growth Factor (PlGF) für den Ersttrimestertest auf Präeklampsie"),
        Heading(3, "2.2", "2.2 Positionen betreffend Immunhämatologie 1012.00, 1013.00, 1281.10, 1288.00, 1653.00, 1744.00, 1745.00: Aktualisierung des Referenzdokumentes"),
        Heading(4, "2.3", "2.3 Konstitutionelle genetische Positionen mittels Hochdurchsatz-Sequenzierung: Aktualisierung des Referenzdokumentes «Bonnes Pratiques»"),
        Heading(4, "2.4", "2.4 Tarifanpassung Analysenliste aufgrund Empfehlung Runder Tisch Kostendämpfung"),
        Heading(6, "2.5", "2.5 Position 1368.00 « Neugeborenen-Screening auf Phenylketonurie, Galaktosämie, Biotinidasemangel, Adrenogenitales Syndrom, Kongenitale Hypothyreose, Medium-Chain-AcylCoADehydrogenase (MCAD)-Mangel, zystische Fibrose, Ahornsirupkrankheit (MSUD), Glutarazidurie Typ 1 (GA-1), schwere angeborene Immundefekte und Spinale Muskelatrophien »: Anpassung des Tarifs"),
        Heading(7, "2.6", "2.6 Handbuch zur Analysenliste: Aktualisierung"),
        Heading(7, "3.1", "3.1 GAAD (gender, age, AFP, DCP) zur Früherkennung des Hepatozellulären Karzinoms"),
        Heading(8, "4.1", "4.1 Diverse Änderungen"),
        Heading(8, "4.2", "4.2 Artikel 28 Absatz 3 KLV"),
    ),
    (
        Marker(1, 4, "2.3 Konstitutionelle genetische Positionen", "mittels Hochdurchsatz-Sequenzierung:"),
        Marker(1, 4, "In der AL wird die Referenzierung in den entsprechenden Positionen", "angepasst. Diese Änderungen"),
        Marker(2, 4, "den Tisches zur Kostendämpfung im Gesundheitswesen", "und der Verband der medizinischen Labora-"),
        Marker(3, 5, "• Von 2019", "bis 2023 nahmen die von Privat- und Spitallaboratorien durchgeführten Laboranaly-"),
        Marker(4, 6, "ber 2025", "). Bezugnehmend auf die entsprechende Medienmitteilung beantragte das Neugeborenen-"),
    ),
)
BOXES = {"2026-01-01": JANUARY, "2026-07-01": JULY}


def sentences():
    """Every sentence of both commentaries as the reading holds it, with its section."""
    steps = json.loads((ROOT / "docs/evidence/2026-12-29-reviewed-reader/inputs.json").read_text(encoding="utf-8"))["steps"]
    for step in steps:
        for section in step["sections"]:
            for s in section["sentences"]:
                yield step["edition"], {"section": section["number"], "section_title": section["title"], **s}


def test_only_the_rest_of_a_heading_and_the_digits_of_footnotes_go():
    changed = {}
    for edition, quote in sentences():
        text, _ = ss.shown(quote, BOXES[edition])
        if text != quote["text"]:
            changed[f"{edition} {quote['section']}/{quote['sid']}"] = (quote["text"], text)
    starts = {
        "2026-01-01 2.1/S1": ("Artikel 12e Buchstabe d KLV ", "Das Alter ist ein wichtiger Risikofaktor für Darmkrebs."),
        "2026-07-01 2.1/S1": ("Präeklampsie ", "Präeklampsie ist eine häufige Schwangerschaftskomplikation, "),
        "2026-07-01 2.2/S1": ("1653.00, 1744.00, 1745.00: Aktualisierung des Referenzdokumentes ", "Das Referenzdokument «Transfusionsmedizinische"),
        "2026-07-01 2.3/S1": ("Aktualisierung des Referenzdokumentes «Bonnes Pratiques» ", "Die «Bonnes Pratiques - Für die klinische Anwendung"),
        "2026-07-01 2.5/S1": ("Biotinidasemangel, Adrenogenitales Syndrom, ", "Seit über 50 Jahren besteht in der Schweiz ein Neugeborenen-Screening"),
    }
    digits = {
        "2026-01-01 3.2/S3": ("Weiterbildungsprogramm 1 zur", "Weiterbildungsprogramm zur"),
        "2026-07-01 2.3/S8": ("Positionen1 angepasst.", "Positionen angepasst."),
        "2026-07-01 2.4/S1": ("Gesundheitswesen 2 und", "Gesundheitswesen und"),
        "2026-07-01 2.4/S10": ("Von 2019 3 bis 2023", "Von 2019 bis 2023"),
        "2026-07-01 2.5/S8": ("27. Oktober 2025 4).", "27. Oktober 2025)."),
    }
    assert set(changed) == {*starts, *digits}
    for name, (rest, start) in starts.items():
        before, after = changed[name]
        assert before.startswith(rest) and after.startswith(start) and before.endswith(after), name
    for name, (old, new) in digits.items():
        before, after = changed[name]
        assert after == before.replace(old, new) != before, name


def test_a_title_says_that_it_goes_on_and_holds_no_footnote_digit():
    titles = {(e, q["section"]): (q["section_title"], ss.shown(q, BOXES[e])[1]) for e, q in sentences()}
    changed = {k: new for k, (old, new) in titles.items() if new != old}
    assert set(changed) == {("2026-01-01", "2.1"), *(("2026-07-01", n) for n in ("2.1", "2.2", "2.3", "2.5"))}
    assert changed["2026-07-01", "2.1"] == "Position 1779.00 Placental Growth Factor (PlGF) für den Ersttrimestertest auf …"
    assert changed["2026-07-01", "2.3"] == "Konstitutionelle genetische Positionen mittels Hochdurchsatz-Sequenzierung: …"


@pytest.mark.parametrize(
    ("text", "call"),
    [
        ("Der Wert steigt um 2 Punkte und um 2 Franken.", Marker(2, 1, "um", "")),  # two places fit
        ("Von 2019 bis 2023 galt die Vorgabe.", Marker(2, 1, "Von", "Jahre")),  # the digit is part of a year
        ("2 Punkte weniger.", Marker(2, 1, "Seite", "Punkte weniger.")),  # nothing stands before it
    ],
)
def test_a_digit_without_a_certain_place_stays(text, call):
    assert ss._without_digit(text, call) == text


def test_a_sentence_that_repeats_the_heading_otherwise_stays():
    assert ss._without_rest("Präeklampsien sind häufig.", "Präeklampsie") == "Präeklampsien sind häufig."
    assert ss._without_rest("Die Präeklampsie ist häufig.", "Präeklampsie") == "Die Präeklampsie ist häufig."


def reading():
    q = next(q for e, q in sentences() if (e, q["section"], q["sid"]) == ("2026-07-01", "2.5", "S8"))
    quote = {**q, "edition": "2026-07-01", "document_sha256": "a" * 64}
    return {"status": "documented", "changes": [{"gid": "G1", "kind": "tax_points", "reasons": [quote], "statements": [], "validity": []}]}


def test_the_stored_sentence_stands_beside_the_shown_one():
    stored = reading()
    bytes_before = json.dumps(stored, ensure_ascii=False)
    out = ss.with_shown(stored, lambda sha256: JULY)
    quote = out["changes"][0]["reasons"][0]
    assert quote["shown"].endswith("27. Oktober 2025).") and quote["shown_title"].endswith("Phenylketonurie, Galaktosämie, …")
    assert json.dumps(stored, ensure_ascii=False) == bytes_before
    del quote["shown"], quote["shown_title"]
    assert out == stored
    roles = [judged_reading._roles(c, True) for c in (stored["changes"][0], ss.with_shown(stored, lambda sha256: JULY)["changes"][0])]
    assert roles[0] == roles[1]


def test_without_the_document_the_sentence_is_given_as_stored():
    assert ss.with_shown(reading(), lambda sha256: None) == reading()
    assert ss.with_shown({"status": "error"}, lambda sha256: JULY) == {"status": "error"}


@pytest.mark.parametrize("edition", BOXES)
def test_boxes_match_the_pinned_sections_and_any_installed_original(edition):
    manifest = json.loads((ROOT / "data/manifests/bag-al.json").read_text(encoding="utf-8"))
    entry = next(e for e in manifest["editions"] if e["effective_date"] == edition)
    doc = next(d for d in entry["documents"] if d["kind"] == "commentary_pdf")
    inputs = json.loads((ROOT / "docs/evidence/2026-12-29-reviewed-reader/inputs.json").read_text(encoding="utf-8"))
    sections = next(s["sections"] for s in inputs["steps"] if s["edition"] == edition)
    assert {s["document_sha256"] for s in sections} == {doc["sha256"]}
    assert [s["number"] for s in sections] == [h.number for h in BOXES[edition].headings]

    path = ROOT / doc["path"]
    if path.is_file():
        data = path.read_bytes()
        assert hashlib.sha256(data).hexdigest() == doc["sha256"]
        boxes = ss.printed(data)
        assert set(BOXES[edition].headings) <= set(boxes.headings) and BOXES[edition].markers == boxes.markers
