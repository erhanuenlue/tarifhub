"""afterwards.py of the evidence page «more answers» on invented answers and ratings."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

PAGE = Path(__file__).resolve().parents[3] / "docs/evidence/2026-12-29-judge-more-answers"


def _loaded(name: str):
    spec = importlib.util.spec_from_file_location(f"more_{name}", PAGE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


af = _loaded("afterwards")


def _answer(ident: str, kind: str, texts: list[str], position: bool = True, missing: tuple = ()) -> dict:
    return {"id": ident, "set": kind, "positions": ["1000.00"] if position else [], "missing_evidence": list(missing),
            "claims": [{"text": t, "citations": ["2030-01-01/p1/s1/1"]} for t in texts]}  # fmt: skip


def _row(number: int, marks: list[tuple], verdict: str | None = None, question: str | None = "passt") -> dict:
    return {"nummer": number, "id": f"n{number:03d}", "frage": question, "urteil": verdict,
            "aussagen": [{"beleg": b, "kommentar": True} | ({"bezug": f} if f else {}) for b, f in marks]}  # fmt: skip


def _folder(root: Path, reasons: dict) -> None:
    """A folder with invented files in the form of the real ones."""

    answers = [
        _answer("main-c1", "main", ["Der Wert ist 5 TP.", "Der  Wert ist 5 TP."]),
        _answer("main-c2", "main", ["Etwas gilt."], position=False),
        _answer("main-c3", "main", [], missing=("Es fehlt (passage id=",)),
        _answer("p1", "product", ["Sinkt auf 4 Taxpunkte.", "Gilt ab Mai.", "Gilt ab Juni."]),
        _answer("k1", "control", ["Gebaut."]),
        _answer("reserve-c2", "reserve", ["Doppelt.", "Doppelt."], position=False, missing=("In <passage id=\"x\"> steht es.",)),
    ]  # fmt: skip
    one = [
        _row(1, [("belegt", "ja"), ("belegt", "nein")], "teilweise"), _row(2, [("belegt", None)], "ja"),
        _row(3, [], "nein"), _row(4, [("nicht belegt", "nein"), ("belegt", "nein"), ("teilweise", "unklar")], None, None),
        _row(5, [("belegt", "nein")], None, None),
    ]  # fmt: skip
    two = [_row(6, [("belegt", None), ("teilweise", None)], "nein", "geaendert")]
    key = {"items": [{"id": f"n{n:03d}", "answer": a["id"]} for n, a in enumerate(answers, 1)]}
    case = lambda name, route, other: {"id": name, "route": route, "reserve": {"route": other} if other else None}  # noqa: E731
    checks = lambda ident, answer, claim, shown, code: {  # noqa: E731
        "id": ident, "sheet": {"answer": answer, "claim": claim}, "shown_today": shown, "code_confirmed": code}
    write = lambda name, data: (root / name).write_text(json.dumps(data), encoding="utf-8")  # noqa: E731
    (root / "position").mkdir(exist_ok=True)
    write("cases.json", {"cases": [case("c1", "claude", None), case("c2", "local", "claude"), case("c3", "local", None)]})
    write("auswahlen-p.json", [{"id": "p1", "route": "local"}, {"id": "p2", "route": "claude"}])
    write("answers.json", {"answers": answers})
    write("bogen.key.json", key)
    write("ratings-1.json", {"antworten": one})
    write("ratings-2.json", {"antworten": two})
    write("afterwards-reasons.json", {"reasons": reasons})
    write("position/statements.json", [
        checks("main-c1-1", "main-c1", 0, True, False), checks("p1-1", "p1", 0, True, True),
        checks("p1-2", "p1", 1, False, False), checks("p2-1", "p2", 0, True, False)])  # fmt: skip
    write("position/ratings-supplement.json", {"antworten": [_row(1, [("belegt", "unklar")], None, None)]})
    write("position/supplement.key.json", {"items": [{"id": "n001", "answer": "p2"}]})
    write("position/supplement-answers.json", {"answers": [_answer("p2", "product", ["Eins."])]})


@pytest.fixture
def folder(tmp_path):
    _folder(tmp_path, {"adds something": [1]})
    return tmp_path


def _read(folder: Path) -> tuple[dict, dict]:
    made = af.files(folder)
    return tuple(json.loads(made[folder / n]) for n in ("afterwards.json", "position/afterwards.json"))


def test_his_two_answers_per_route_without_the_constructed_statement(folder):
    main, _ = _read(folder)
    of = main["a_his_two_answers"]
    first = of[af.SETS["main"]]
    assert first["asked_about_a_position"]["claude"]["table"]["belegt"] == {"ja": 1, "unklar": 0, "nein": 1}
    assert first["asked_about_a_position"]["claude"]["supported_but_not_for_the_position"] == 1
    assert first["no_position_in_the_question"]["local"]["support"]["belegt"] == 1
    assert first["shown_today"]["statements_with_checks"] == {"claude": 1, "local": 0}
    product = of[af.SETS["product"]]["asked_about_a_position"]["local"]
    assert (product["statements"], product["supported_but_not_for_the_position"]) == (3, 1)
    every = [of[s][k][r]["statements"] for s in of for k in ("asked_about_a_position", "no_position_in_the_question")
             if k in of[s] for r in ("claude", "local")]  # fmt: skip
    assert sum(every) == 8  # nine statements stand on the sheet, one of them was constructed


def test_what_is_shown_today_has_its_own_denominator(folder):
    main, _ = _read(folder)
    shown = main["a_his_two_answers"][af.SETS["product"]]["shown_today"]
    assert shown["statements_with_checks"]["local"] == 2
    assert shown["local"]["support"] == {"belegt": 0, "teilweise": 0, "nicht belegt": 1}


def test_a_repeated_statement_counts_once_and_two_marks_stand_in_no_cell(folder):
    main, _ = _read(folder)
    first = main["b_repeated_statements"][af.SETS["main"]]["claude"]
    assert (first["statements"], first["different_ones"], first["standing_more_than_once"]) == (2, 1, 1)
    assert first["support_each_once"]["belegt"] == 1 and first["marked_in_two_ways"] == 0
    second = main["b_repeated_statements"][af.SETS["reserve"]]["claude"]
    assert second["marked_in_two_ways"] == 1 and sum(second["support_each_once"].values()) == 0


def test_an_answer_without_a_statement_is_not_all_supported(folder):
    main, _ = _read(folder)
    first = main["c_statement_and_whole_answer"][af.SETS["main"]]
    assert first["every_statement_belegt"] == {"answers": 2, "verdicts": {"ja": 1, "teilweise": 1, "nein": 0}}
    assert first["without_a_statement"] == {"answers": 1, "verdicts": {"ja": 0, "teilweise": 0, "nein": 1}}
    assert first["statements_belegt"] == {"count": 3, "of": 3, "share": 1.0}
    assert first["answers_ja"] == {"count": 1, "of": 3, "share": 0.333}
    assert first["every_statement_belegt_and_not_ja"] == {"adds something": {"answers": 1, "numbers": [1]}}


@pytest.mark.parametrize("reasons", [{}, {"one": [1], "two": [1]}])
def test_the_sorting_holds_each_of_these_answers_once(tmp_path, reasons):
    _folder(tmp_path, reasons)
    with pytest.raises(ValueError, match="each of these answers once"):
        af.files(tmp_path)


def test_a_value_code_had_confirmed(folder):
    main, _ = _read(folder)
    assert main["d_not_supported"][af.SETS["product"]] == {
        "not_supported": 1, "numbers": [4], "state_a_value": 1, "of_these_with_checks": 1, "code_confirmed": 1}  # fmt: skip


@pytest.mark.parametrize(("text", "value"), [
    ("sinkt auf 38.2 TP.", True), ("von 9 Taxpunkten", True), ("Die Taxpunkte sinken", False), ("nach 3 TPHA-Tests", False),
])  # fmt: skip
def test_what_is_a_value_in_taxpunkte(text, value):
    assert bool(af.VALUE.search(text)) is value


def test_the_names_of_passages(folder):
    main, _ = _read(folder)
    of = main["e_names_of_passages"]
    assert of[af.SETS["main"]]["local"] == {"answers": 2, "with_a_mark": 1, "numbers": [3], "ending_at_the_mark": [3]}
    assert of[af.SETS["reserve"]]["claude"] == {"answers": 1, "with_a_mark": 1, "numbers": [6], "ending_at_the_mark": []}
    assert main["f_required_statements_in_his_words"] == [6]


def test_the_supplement_stands_in_its_own_file_only(folder):
    main, more = _read(folder)
    assert more["a_his_two_answers"]["asked_about_a_position"]["claude"]["table"]["belegt"]["unklar"] == 1
    without = json.loads((folder / "position/statements.json").read_text(encoding="utf-8"))
    (folder / "position/statements.json").write_text(json.dumps(without[:3]), encoding="utf-8")
    assert _read(folder)[0] == main


def test_a_row_that_does_not_fit_its_answer_is_refused(folder):
    rows = json.loads((folder / "ratings-1.json").read_text(encoding="utf-8"))
    rows["antworten"][1]["aussagen"] = []
    (folder / "ratings-1.json").write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(ValueError, match="number 2"):
        af.files(folder)


def test_the_committed_files_are_what_the_script_counts(capsys):
    assert af.main(["--check"]) == 0
    assert capsys.readouterr().out.count("the same") == 2


# --- the tables of the page -------------------------------------------------------------------------------


def test_the_tables_of_the_page_are_the_counted_ones(capsys):
    assert _loaded("tables").main(["--check"]) == 0
    assert capsys.readouterr().out.count("every table is the one counted") == 2


def test_a_figure_changed_by_hand_shows(monkeypatch):
    tb = _loaded("tables")
    pages = {name: (PAGE / name).read_text(encoding="utf-8") for name in tb.PAGES}
    first = tb.BLOCK.search(pages["README.md"])[0]
    typed = pages | {"README.md": pages["README.md"].replace(first, first.replace("1", "2"))}
    assert tb.filled(typed) == pages != typed


def test_a_table_missing_on_the_pages_is_an_error():
    tb = _loaded("tables")
    with pytest.raises(ValueError, match="outcome"):
        tb.filled({"README.md": ""})


def test_no_minus_before_a_zero():
    tb = _loaded("tables")
    assert (tb.num(-0.001), tb.num(0.605), tb.num(None), tb.span([-0.004, 0.2])) == ("0.00", "0.60", "none", "0.00 to 0.20")
    assert tb.cells([[1, 2, 3, 0, 0], [0, 0, 0, 1, 2]]) == ["1 / 2 / 3", "0 / 0 / 0 (pruefen 1) (none 2)"]
