"""Offline tests for dataset V2: Erhan's marks, their checks, the build and the per-row proof.

The build runs on invented records keyed on real train and dev sentence IDs, so the frozen split's
role guard is in force. The committed ledger ``extractor_v2_rows.json`` (offsets, hashes and labels,
no sentence) carries the real 132 rows; the last tests hold it against the marks and the page.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extractor_dataset as ds
import extractor_dataset_v2 as v2
from test_extractor_dataset import TEST_ID, row

A, B, C, D = (
    "2022-07-01/p4/n23",
    "2023-01-01/p4/n27",
    "2023-11-01/p4/n32",
    "2022-07-01/p6/n56",  # dev
)
TEXT = {
    A: "Die Position 1111.11 wird gestrichen, weil sie alt ist.",
    B: "Die Position 2222.22 gilt neu mit 5 Taxpunkten.",
    C: "2.2 Ende der Frist für 3333.33. 2.3. Neue Frist für 4444.44, da sie fehlt.",
    D: "Die Limitation der Position 5555.55 wird angepasst, sagt das Amt.",
}
TEXT_LABEL = [["text_limitationen", None, None]]


def records() -> list[dict]:
    return [
        row(A, TEXT[A], "1111.11", [["removed_position", None, None]]),
        row(B, TEXT[B], "2222.22", []),
        row(C, TEXT[C], "3333.33", TEXT_LABEL),
        row(C, TEXT[C], "4444.44", TEXT_LABEL),
        row(D, TEXT[D], "5555.55", TEXT_LABEL),
    ]


def mark(zeile: int, sentence_id: str, position: str, **fields: object) -> dict:
    return {
        "zeile": zeile,
        "satz_id": sentence_id,
        "satz_sha256": hashlib.sha256(TEXT[sentence_id].encode()).hexdigest(),
        "position": position,
        "geaendert": True,
        "urteil": "angaben_stimmen",
        "beleg": None,
        "grund": None,
        "bemerkung": "",
    } | fields


def marks() -> dict:
    """Rows in sheet order: 1 A, 2 D (judged on 2026-12-20), 3 B, 4 and 5 C."""

    c = TEXT[C]
    return {
        "marken": [
            mark(1, A, "1111.11", beleg=[0, 36], grund=[38, 55]),
            mark(3, B, "2222.22", geaendert=False, urteil="angaben_falsch"),
            mark(4, C, "3333.33", urteil="verwerfen"),
            mark(
                5,
                C,
                "4444.44",
                beleg=[c.index("Neue"), c.index(", da")],
                grund=[c.index("da sie"), len(c)],
            ),
        ],
        "nachtrag": [
            mark(3, B, "2222.22", beleg=[0, 47], grund="kein")
            | {"typ": "korrektur", "stimmt": True, "art": ["neu"]}
            | {"tp_alt": None, "tp_neu": "5"},
            {
                "zeile": 1,
                "satz_id": A,
                "satz_sha256": hashlib.sha256(TEXT[A].encode()).hexdigest(),
                "position": "1111.11",
                "typ": "grund",
                "grund_gilt_dieser_aenderung": False,
            },
        ],
    }


def hand_check() -> list[v2.Judged]:
    return [
        v2.Judged(
            zeile=2,
            sentence_id=D,
            position="5555.55",
            sentence=TEXT[D],
            changed=True,
            verdict="korrigieren",
            beleg=(0, 50),
            begruendung=None,
        )
    ]


CUT = {C: TEXT[C].index("2.3.")}


@pytest.fixture(scope="module")
def guard() -> ds.RoleGuard:
    return ds.RoleGuard(ds.load_split())


def build(guard: ds.RoleGuard, given: dict | None = None) -> tuple[list, list, dict]:
    items = ds.build_items(records(), guard, ds.DATASET_ROLES)
    judged = v2.judgements(items, hand_check(), given or marks())
    return items, v2.build_items(items, records(), judged, CUT), judged


def test_the_committed_marks_are_the_pinned_file(tmp_path: Path) -> None:
    data = v2.load_marks()
    assert len(data["marken"]) == 104 and len(data["nachtrag"]) == 7
    changed = tmp_path / "marks.json"
    changed.write_bytes(v2.MARKS_FILE.read_bytes() + b"\n")
    with pytest.raises(v2.MarksMismatch):
        v2.load_marks(changed)


def test_v2_takes_every_judgement(guard: ds.RoleGuard) -> None:
    items, built, _ = build(guard)
    by_id = {i["sentence_id"]: i for i in built}
    assert [i["sentence_id"] for i in items] == [A, D, B, C]
    # a confirmed change with his evidence; a reason that explains an earlier decision is none
    (gold,) = by_id[A]["gold"]
    assert (gold["beleg"], gold["begruendung"]) == ([0, 36], None)
    assert gold["art"] == ["gestrichen"]
    # "unchanged" corrected to a change record with the values of the addendum
    (gold,) = by_id[B]["gold"]
    assert (gold["art"], gold["tp_alt"], gold["tp_neu"]) == (["neu"], None, "5")
    assert not by_id[B]["negative"]
    # the dev row judged on 2026-12-20
    assert by_id[D]["gold"][0]["beleg"] == [0, 50]
    assert all(i["target"] == v2.ce.target_json(v2.gold_of(i)) for i in built)


def test_a_sentence_with_a_discarded_row_keeps_only_the_cut_part(
    guard: ds.RoleGuard,
) -> None:
    _, built, _ = build(guard)
    item = next(i for i in built if i["sentence_id"] == C)
    assert item["sentence"] == "2.3. Neue Frist für 4444.44, da sie fehlt."
    assert item["codes"] == ["4444.44"] and item["codes_in_sentence"] == 1
    (gold,) = item["gold"]
    assert item["sentence"][slice(*gold["beleg"])] == "Neue Frist für 4444.44"
    assert item["sentence"][slice(*gold["begruendung"])] == "da sie fehlt."


def test_a_sentence_whose_rows_are_all_discarded_leaves_v2(guard: ds.RoleGuard) -> None:
    given = marks()
    given["marken"][0] |= {"urteil": "verwerfen", "beleg": None, "grund": None}
    given["nachtrag"].pop()
    _, built, _ = build(guard, given)
    assert A not in {i["sentence_id"] for i in built}


def test_a_discarded_row_beside_a_kept_one_needs_a_cut(guard: ds.RoleGuard) -> None:
    items = ds.build_items(records(), guard, ds.DATASET_ROLES)
    judged = v2.judgements(items, hand_check(), marks())
    with pytest.raises(v2.MarksMismatch, match="4"):
        v2.build_items(items, records(), judged, {})


def _set(index: int, **fields: object):
    def change(data: dict) -> None:
        data["marken"][index] |= fields

    return change


@pytest.mark.parametrize(
    "change",
    [
        _set(0, satz_sha256="0" * 64),
        _set(0, position="9999.99"),
        _set(0, satz_id=B),
        _set(0, zeile=2),
        _set(0, geaendert=False),
        _set(0, beleg=[0, 56]),
        _set(0, beleg=[10, 10]),
        _set(0, beleg=None),
        _set(0, grund="am_20_12_geprueft"),
        _set(0, grund=[50, 60]),
        _set(1, beleg=[0, 5]),
        _set(2, beleg=[0, 5]),
        lambda data: data["marken"].pop(),
        lambda data: data["nachtrag"].pop(0),
        lambda data: data["nachtrag"][0].update(stimmt=False),
        lambda data: data["nachtrag"][0].update(tp_neu="6"),
        lambda data: data["nachtrag"][1].update(zeile=3, satz_id=B),
    ],
)
def test_marks_that_do_not_fit_v1_are_refused(guard: ds.RoleGuard, change) -> None:
    given = copy.deepcopy(marks())
    change(given)
    with pytest.raises(v2.MarksMismatch):
        build(guard, given)


class Unread(dict):
    """A record whose sentence nobody may read."""

    def __getitem__(self, key: str) -> object:
        assert key != "sentence", "a sentence of another role was read"
        return super().__getitem__(key)


def test_no_sentence_of_another_role_is_read(
    guard: ds.RoleGuard, tmp_path: Path
) -> None:
    held = Unread(row(TEST_ID, "Platzhalter 1111.11.", "1111.11", TEXT_LABEL))
    everything = [*records(), held]
    own = v2.own_records(everything, guard)
    assert own == records()
    _, built, _ = build(guard)
    with pytest.raises(ds.RoleRefused):
        v2.write_dataset(built, everything, guard, tmp_path)
    assert sorted(v2.write_dataset(built, own, guard, tmp_path)) == [
        "counts.json",
        "dev.jsonl",
        "train.jsonl",
    ]


def test_two_reasons_in_one_sentence_are_refused(guard: ds.RoleGuard) -> None:
    """The reason is asked once per sentence."""

    given = marks()
    c = TEXT[C]
    given["marken"][2] |= {
        "urteil": "angaben_stimmen",
        "beleg": [c.index("Neue"), len(c)],
        "grund": "kein",
    }
    with pytest.raises(v2.MarksMismatch):
        build(guard, given)


def test_rule_agreement_counts_only_confirmed_changes_of_the_second_check(
    guard: ds.RoleGuard,
) -> None:
    items, _, judged = build(guard)
    found = v2.rule_agreement(items, judged)
    assert sorted(found) == [1, 5]  # not 2 (first check), 3 (corrected), 4 (discarded)
    assert found[1]["beleg"]["regel_v1"] == {"span": [0, 36], "f1": 1.0}
    assert found[1]["begruendung"] is None  # left out: he took the reason back
    assert found[5]["begruendung"]["regel_neu"]["f1"] == 1.0
    assert found[5]["beleg"]["ganzer_satz"]["span"] == [0, len(TEXT[C])]


def test_the_ledger_holds_every_row_and_no_sentence(guard: ds.RoleGuard) -> None:
    items, built, judged = build(guard)
    ledger = v2.ledger(items, built, judged, CUT)
    assert [r["zeile"] for r in ledger["zeilen"]] == [1, 2, 3, 4, 5]
    text = json.dumps(ledger, ensure_ascii=False)
    assert not any(s in text for s in ("wird", "Frist", "Limitation der", "Amt"))
    assert v2.prove(ledger, hand_check(), marks())["zeilen"] == 5


def test_the_proof_sees_a_field_nobody_judged(guard: ds.RoleGuard) -> None:
    items, built, judged = build(guard)
    ledger = v2.ledger(items, built, judged, CUT)
    for change in (
        lambda r: r[0]["v2"].update(art=["neu"]),
        lambda r: r[0]["v2"].update(beleg=[0, 35]),
        lambda r: r[4]["v2"].update(begruendung=None),
        lambda r: r[2].update(v2=None),
        lambda r: r.pop(),
    ):
        broken = copy.deepcopy(ledger)
        change(broken["zeilen"])
        with pytest.raises(v2.MarksMismatch):
            v2.prove(broken, hand_check(), marks())


def test_the_committed_ledger_proves_the_132_rows() -> None:
    """V2 differs from V1 only in what Erhan judged and in the two sentence decisions."""

    counts = v2.prove(v2.load_ledger(), v2.read_hand_check(), v2.load_marks())
    print(json.dumps(counts, ensure_ascii=False))
    assert counts["zeilen"] == 132
    assert counts["urteile"] == {
        "2026-12-20": {"bestaetigt": 15, "korrigiert": 13},
        "2026-12-22/23": {"bestaetigt": 96, "korrigiert": 5, "verworfen": 3},
    }
    assert counts["label_korrigiert"] == [98, 101, 130, 131, 132]
    assert counts["verworfen"] == [17, 18, 22]
    assert counts["dev_ausser_spannen"] == 0


def test_the_committed_ledger_gives_the_expected_size_of_v2() -> None:
    v1, new = (v2.load_ledger()["umfang"][k] for k in ("v1", "v2"))
    assert v1["train"] == {
        "saetze": 66,
        "ohne_aenderung": 11,
        "eintraege": 80,
        "mit_grund": 19,
    }
    assert new["train"] == {
        "saetze": 65,
        "ohne_aenderung": 8,
        "eintraege": 82,
        "mit_grund": 20,
    }
    for size in (v1, new):
        assert (size["dev"]["saetze"], size["dev"]["eintraege"]) == (13, 31)
        assert size["dev"]["mit_grund"] == 9
        assert size["dev_primaer"]["eintraege"] == 17
    assert v2.load_ledger()["saetze"]["gleicher_text_train_primaer"] == 64
