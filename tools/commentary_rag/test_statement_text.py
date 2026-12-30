"""Offline tests for statement_text: a statement is shown whole or not at all (Erhan's judgement of
29 December 2026: answers that stop at «passage id=»). The texts are written for these tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from statement_text import CUT, MARK, broken, withheld

PASSAGE = "2026-07-01/p4/s2.4/2"


@pytest.mark.parametrize(
    "text",
    [
        "Die Auftragstaxe wird gekürzt.",
        "Das EDI kürzt die Auftragstaxe um CHF 5.-",
        "Das EDI kürzt sie um CHF 5.–.",
        "Der Kommentar nennt es «eine Übergangslösung».",
        "Der Kommentar schreibt: «Der Aufwand ist nicht quantifizierbar.»",
        "Die Zuschläge sinken (von 18 auf 13 Taxpunkte pro Tag).",
        "Genannt sind a) die Wirksamkeit und b) die Wirtschaftlichkeit.",
        "Die Passage auf Seite 4 nennt den Grund.",
        "Das gilt seit 2019 …",
        "Der Kommentar nennt die Kürzung „sachgerecht“.",
        "Der Kommentar nennt die Kürzung „sachgerecht”.",
        'Der Kommentar nennt die Kürzung „sachgerecht".',
        "Im Kommentar steht: «Eine Kürzung um CHF 5.- erscheint sachgerecht»",
    ],
)
def test_a_whole_text_is_not_broken(text):
    assert broken(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "Das EDI kürzt die Auftragstaxe (<passage id=",
        f'Das EDI kürzt die Auftragstaxe <passage id="{PASSAGE}">.',
        f"Das EDI kürzt die Auftragstaxe [passage id={PASSAGE}].",
        f"Der Grund steht in der Passage mit der ID {PASSAGE}.",
        "Das EDI kürzt die Auftragstaxe.</passage>",
        "Die Zuschläge stehen im <tabellenkopf> der Liste.",
        "Die Vergütung bleibt gleich. </passagen>.",
        'Die Vergütung bleibt gleich. <suchergebnis runde="eins">.',
        "Der Kommentar nennt <bereits_geliefert>.",
        "Dies bestätigt die <frage> im Kommentar.",
        "Die Änderung gilt für beide </ausgaben>.",
    ],
)
def test_a_mark_of_the_prompt_is_broken(text):
    assert broken(text) == MARK


@pytest.mark.parametrize(
    "text",
    [
        "Der Kommentar bezeichnet die Kürzung als",
        "Das EDI kürzt die Auftragstaxe. Die Massnahme ist laut Kommentar",
        "Die Gründe für die Tarifsenkungen sind folgende:",
        "Der Kommentar nennt es «eine Übergangslösung.",
        "Die Zuschläge sinken (von 18 auf 13 Taxpunkte pro Tag.",
        "",
    ],
)
def test_a_text_that_stops_is_broken(text):
    assert broken(text) == CUT


@pytest.mark.parametrize(
    "text",
    [
        "Mit dieser Reduktion sinken die Kosten.",
        "Der Schritt soll Fehlanreize beseitigen.",
        "Die bisherige Massnahme entfällt.",
        "Ziel davon ist eine Entlastung.",
        "So soll der Verzicht wirken.",
        "Vorgeschlagen hatte sie der Runde Tisch.",
        "Die Auftragstaxe verändert sich dadurch.",
    ],
)
def test_references_to_a_broken_statement_stop_until_a_new_subject(text):
    claims = [
        {"text": t} for t in (
            "Die Auftragstaxe wird (<passage id=", text, "Beide wurden angepasst.",
            "Die Reduktion der Position 1368.00 entfällt.", "Sie bleibt gleich.",
        )
    ]
    rows = [
        {"where": "claims", "index": i, "released": True, "confirmed_by": "judges"}
        for i in range(len(claims))
    ]
    held = withheld(claims, rows, [], {})
    assert {i: h.cause for i, h in held.items()} == {0: "broken_text", 1: "unclear_subject", 2: "unclear_subject"}
    rows[1]["confirmed_by"] = "brief"
    assert set(withheld(claims, rows, [], {})) == {0}
