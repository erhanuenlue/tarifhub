"""Offline tests of ``z4_causes``: the rater's local sheet of causes and the publishable count
per cause, on an invented run folder whose hints are worked out by hand.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_causes as zc

RUN = "z4-20990101T000000Z-abc123"
# Invented questions: three sources of the first (one without a passage key), one of the second,
# none of the third (an expected abstention).
QUESTIONS = {
    "format": "tarifhub-z4-questions/1", "set_id": "z4-erfunden-v1", "tier": "primary",
    "questions": [
        {"question_id": "Frage-1", "family_id": "F-erfunden-1", "sources": [
            {"source_id": "S1", "passage_key": "p-1"}, {"source_id": "S2", "passage_key": "p-2"},
            {"source_id": "S3"}]},
        {"question_id": "Frage-2", "family_id": "F-erfunden-2", "sources": [
            {"source_id": "S1", "passage_key": "p-3"}]},
        {"question_id": "Frage-3", "family_id": "F-erfunden-3", "abstention_expected": True,
         "sources": []},
    ],
}  # fmt: skip
# The answered cells: (answer, question, variant, supplied, cited, searches, extractor as
# (records, errors) or None).
CELLS = [
    ("Y01", "Frage-1", "A", ["p-1", "p-2", "p-9"], ["p-1"], 0, None),
    ("Y02", "Frage-1", "C", ["p-1"], ["p-1"], 2, (4, 1)),
    ("Y03", "Frage-2", "A", ["p-3"], [], 0, None),
    ("Y04", "Frage-2", "B", ["p-3", "p-5"], ["p-3"], 1, None),
    ("Y05", "Frage-3", "B", ["p-7"], [], 1, None),
    ("Y06", "Frage-3", "C", ["p-7", "p-8"], ["p-8"], 0, (2, 0)),
]
RATED = {"Y01": "teilweise", "Y02": "teilweise", "Y03": "ja", "Y04": "teilweise",
         "Y05": "teilweise"}  # fmt: skip


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def invented(root: Path) -> dict:
    """A run folder, its frozen questions outside it and the registered reference E1."""

    questions = write(root / "set" / "fragen.json", json.dumps(QUESTIONS))
    digest = hashlib.sha256(questions.read_bytes()).hexdigest()
    folder = root / "run"
    write(folder / "matrix" / "run.json", json.dumps({"run_id": RUN, "questions_sha256": digest}))
    write(folder / "matrix" / "records.jsonl", "".join(json.dumps({
        "run_id": RUN, "question_id": qid, "variant": v, "repetition": 1, "outcome": "answer",
        "supplied_passage_keys": supplied, "cited_passage_keys": cited,
        "searches": [{"round": n + 1} for n in range(searches)],
        "extractor": None if ext is None else {
            "model": "z3-regex", "passages": len(supplied), "valid": len(supplied) - ext[1],
            "records": ext[0], "errors": [{"passage_id": "p-1", "reason": "x"}] * ext[1]},
    }) + "\n" for _aid, qid, v, supplied, cited, searches, ext in CELLS))  # fmt: skip
    write(folder / "key.json", json.dumps({"format": "tarifhub-z5-key/1", "items": [
        {"answer_id": aid, "question_id": qid, "variant": v, "repetition": 1, "run_id": RUN}
        for aid, qid, v, *_ in CELLS]}))  # fmt: skip
    rating = write(folder / "referenz-E1.json", json.dumps({
        "format": "tarifhub-z5-rating/2", "packet_sha256": "p" * 64, "rater_id": "E1",
        "ratings": [{"answer_id": a, "overall": v, "note": "geheime Bemerkung"}
                    for a, v in RATED.items()]}))  # fmt: skip
    register = write(folder / "register-E1.jsonl", json.dumps({
        "format": "tarifhub-z5-register/1", "packet_sha256": "p" * 64, "rater_id": "E1",
        "file": "referenz-E1.json", "sha256": hashlib.sha256(rating.read_bytes()).hexdigest(),
        "registered_at": "2099-01-01T00:00:00+00:00"}) + "\n")  # fmt: skip
    write(folder / "paket" / "paket.md", "# Bewertungspaket\n")
    return {"run": folder, "questions": questions, "rating": rating, "register": register,
            "sheet": root / "ursachen"}  # fmt: skip


def sheet_args(world: dict) -> list[str]:
    return ["--questions", str(world["questions"]), "--reference", str(world["rating"]),
            "--register", str(world["register"]), "--post-hoc", "Y06:nein"]  # fmt: skip


def rows_of(sheet: Path) -> list[dict]:
    lines = sheet.read_text(encoding="utf-8-sig").splitlines()
    start = next(n for n, line in enumerate(lines) if line.startswith("answer_id;"))
    return list(csv.DictReader(lines[start:], delimiter=";"))


def test_the_sheet_holds_one_row_per_answer_not_rated_ja_and_the_post_hoc_one(
    tmp_path: Path, capsys
):
    world = invented(tmp_path)

    code = zc.main(["sheet", str(world["run"]), *sheet_args(world), "--out", str(world["sheet"])])

    printed = capsys.readouterr().out
    sheet = world["sheet"] / "ursachen-E1.csv"
    assert code == 0
    assert printed == f"wrote {sheet}\nrows 5\n"
    rows = rows_of(sheet)
    assert [(r["answer_id"], r["urteil"]) for r in rows] == [
        ("Y01", "teilweise"), ("Y02", "teilweise"), ("Y04", "teilweise"), ("Y05", "teilweise"),
        ("Y06", "nein (post hoc, ausserhalb E1)"),
    ]  # fmt: skip
    hints = [(r["passagen_der_quellen"], r["davon_geliefert"], r["davon_zitiert"],
              r["quellen_ohne_passagenschluessel"], r["suchen"], r["extraktor"]) for r in rows]  # fmt: skip
    assert hints == [
        ("2", "2", "1", "1", "0", "kein Extraktor"),
        ("2", "1", "1", "1", "2", "Datensätze 4, Fehler 1"),
        ("1", "1", "1", "0", "1", "kein Extraktor"),
        ("0", "0", "0", "keine Quelle", "1", "kein Extraktor"),
        ("0", "0", "0", "keine Quelle", "0", "Datensätze 2, Fehler 0"),
    ]
    assert all(r["ursache"] == "" and r["bemerkung"] == "" for r in rows)
    text = sheet.read_text(encoding="utf-8-sig")
    assert str(world["run"] / "paket" / "paket.md") in text
    assert all(f"{name};{definition}" in text for name, definition in zc.CAUSES)
    assert "geheime Bemerkung" not in text  # E1's own remarks stay in E1's file


def _existing(world: dict) -> list[str]:
    world["sheet"].mkdir()
    return ["--out", str(world["sheet"])]


def _in_the_repository(world: dict) -> list[str]:
    return ["--out", str(Path(zc.__file__).resolve().parent / "ursachen-probe")]


def _changed_rating(world: dict) -> list[str]:
    world["rating"].write_text(world["rating"].read_text(encoding="utf-8") + " ", encoding="utf-8")
    return ["--out", str(world["sheet"])]


def _other_questions(world: dict) -> list[str]:
    world["questions"].write_text(json.dumps({"questions": []}), encoding="utf-8")
    return ["--out", str(world["sheet"])]


@pytest.mark.parametrize(
    ("change", "error", "post_hoc"),
    [
        (_existing, "FileExistsError", "Y06:nein"),
        (_in_the_repository, "NotLocal", "Y06:nein"),
        (_changed_rating, "ValueError", "Y06:nein"),
        (_other_questions, "ValueError", "Y06:nein"),
        (lambda world: ["--out", str(world["sheet"])], "ValueError", "Y05:nein"),
    ],
)
def test_a_sheet_that_cannot_be_written_as_asked_is_refused_by_the_error_s_class_only(
    tmp_path: Path, capsys, change, error, post_hoc
):
    world = invented(tmp_path)
    out = change(world)
    args = [a if not a.startswith("Y0") else post_hoc for a in sheet_args(world)]

    code = zc.main(["sheet", str(world["run"]), *args, *out])

    assert code == 1 and capsys.readouterr().out == f"stopped: {error}\n"
    assert not (Path(out[-1]) / zc.SHEET).exists()
    assert not (Path(zc.__file__).resolve().parent / "ursachen-probe").exists()


def written(tmp_path: Path) -> tuple[dict, Path]:
    world = invented(tmp_path)
    assert zc.main(["sheet", str(world["run"]), *sheet_args(world), "--out", str(world["sheet"])]) == 0
    return world, world["sheet"] / zc.SHEET


def fill(sheet: Path, filled: list[tuple[str, str]], *, drop: int | None = None,
         change: tuple[int, str, str] | None = None) -> None:  # fmt: skip
    """Enter a cause and a remark per row as the rater would; optionally drop a row or change
    one fixed column of a row."""

    lines = sheet.read_text(encoding="utf-8-sig").splitlines()
    start = next(n for n, line in enumerate(lines) if line.startswith("answer_id;"))
    rows = rows_of(sheet)
    for row, (cause, remark) in zip(rows, filled, strict=True):
        row.update(ursache=cause, bemerkung=remark)
    if change:
        rows[change[0]][change[1]] = change[2]
    if drop is not None:
        rows.pop(drop)
    body = [";".join(row[c] for c in zc.COLUMNS) for row in rows]
    sheet.write_text("\n".join(lines[: start + 1] + body) + "\n", encoding="utf-8-sig")


def count(world: dict, sheet: Path, out: Path) -> int:
    return zc.main(["count", str(world["run"]), *sheet_args(world), "--sheet", str(sheet),
                    "--date", "2099-01-02", "--out", str(out)])  # fmt: skip


# Of the invented answers Y01 and Y04 had every passage supplied that their question's sources
# name, Y02 lacked one, and Y05 and Y06 stand on a question without a source.
VALID = [("Schlussfolgerung", "liest zu viel"), ("Retrieval", ""), ("Schlussfolgerung", ""),
         ("keine davon", "Frage unklar gestellt"), ("Extraktion", "")]  # fmt: skip


def test_a_filled_sheet_is_counted_per_cause_over_all_its_answers_together(tmp_path: Path, capsys):
    world, sheet = written(tmp_path)
    fill(sheet, VALID)
    capsys.readouterr()

    code = count(world, sheet, tmp_path / "causes.json")

    assert code == 0 and capsys.readouterr().out == f"wrote {tmp_path / 'causes.json'}\n"
    causes = json.loads((tmp_path / "causes.json").read_text(encoding="utf-8"))
    assert causes["counts"] == {"Quelle": 0, "Retrieval": 1, "Version": 0, "Extraktion": 1,
                                "Schlussfolgerung": 2, "Richter": 0, "keine davon": 1}  # fmt: skip
    assert causes["retrieval_supply"] == {"a_named_passage_not_supplied": 1,
                                          "every_named_passage_supplied": 0,
                                          "no_passage_key_named": 0}  # fmt: skip
    assert causes["unit"] == {"answers": 5, "from_e1": {"teilweise": 4}, "post_hoc": 1}
    assert causes["rater"] == "E1" and causes["assigned_on"] == "2099-01-02"
    assert causes["sheet_sha256"] == hashlib.sha256(sheet.read_bytes()).hexdigest()
    assert causes["definitions"] == [{"cause": c, "definition": d} for c, d in zc.CAUSES]
    assert causes["run_id"] == RUN
    text = (tmp_path / "causes.json").read_text(encoding="utf-8")
    assert [w for w in ("Y01", "Y02", "Y04", "Y05", "Y06", "Frage-", "F-erfunden", "p-1", "liest zu viel",
                        "Frage unklar", "geheime") if w in text] == []  # fmt: skip


def test_the_retrieval_answers_are_counted_by_what_the_records_show_of_their_named_passages(
    tmp_path: Path, capsys
):
    world, sheet = written(tmp_path)
    fill(sheet, [VALID[0], VALID[1], VALID[2], ("Retrieval", ""), ("Schlussfolgerung", "")])
    capsys.readouterr()

    code = count(world, sheet, tmp_path / "causes.json")

    assert code == 0 and capsys.readouterr().out == f"wrote {tmp_path / 'causes.json'}\n"
    causes = json.loads((tmp_path / "causes.json").read_text(encoding="utf-8"))
    assert causes["counts"]["Retrieval"] == 2
    assert causes["retrieval_supply"] == {  # Y02 lacked one of two; Y05's question has no source
        "a_named_passage_not_supplied": 1, "every_named_passage_supplied": 0,
        "no_passage_key_named": 1,
    }  # fmt: skip


def test_a_retrieval_answer_whose_named_passages_were_all_supplied_stops_the_count(
    tmp_path: Path, capsys
):
    world, sheet = written(tmp_path)
    fill(sheet, [("Retrieval", ""), VALID[1], VALID[2], ("Retrieval", ""), VALID[4]])
    capsys.readouterr()

    code = count(world, sheet, tmp_path / "causes.json")

    assert code == 5
    assert capsys.readouterr().out == (
        "stopped: contradiction: of the answers assigned to Retrieval, with a named passage not "
        "supplied 1, with every named passage supplied 1, without a named passage key 1\n"
    )
    assert not (tmp_path / "causes.json").exists()


CHANGED = "refused: the rows differ from the 5 written ones (a row, an answer ID or a hint was changed)"


@pytest.mark.parametrize(
    ("filled", "options", "message"),
    [
        (VALID, {"drop": 1}, CHANGED),
        (VALID, {"change": (0, "answer_id", "Y03")}, CHANGED),
        (VALID, {"change": (1, "suchen", "3")}, CHANGED),
        ([("Retrieval, Quelle", ""), *VALID[1:]], {}, "refused: row 1: not exactly one cause of the list"),
        ([*VALID[:2], ("", ""), *VALID[3:]], {}, "refused: row 3: no cause"),
        ([*VALID[:3], ("keine davon", ""), VALID[4]], {}, "refused: row 4: 'keine davon' needs a remark"),
        ([("Extraktion", ""), *VALID[1:]], {},
         "refused: 'Extraktion' on an answer without extractor (rows not named: the sheet's column "
         "extraktor shows them)"),
    ],
)  # fmt: skip
def test_a_sheet_filled_against_the_rules_is_refused_by_row_number(
    tmp_path: Path, capsys, filled, options, message
):
    world, sheet = written(tmp_path)
    fill(sheet, filled if "drop" not in options else filled, **options)
    capsys.readouterr()

    code = count(world, sheet, tmp_path / "causes.json")

    assert code == 2 and capsys.readouterr().out == message + "\n"
    assert not (tmp_path / "causes.json").exists()


def test_a_sheet_whose_definitions_were_reworded_after_it_was_written_is_refused(
    tmp_path: Path, capsys
):
    world, sheet = written(tmp_path)
    fill(sheet, VALID)
    text = sheet.read_text(encoding="utf-8-sig")
    sheet.write_text(text.replace("falsche Fassung", "falsche Ausgabe"), encoding="utf-8-sig")
    capsys.readouterr()

    assert count(world, sheet, tmp_path / "causes.json") == 2
    assert capsys.readouterr().out.startswith("refused: the definitions differ")


TOLD = ("stopped: disclosure: with what the page already publishes per variant, these counts tell "
        "the variant of an answer\n")  # fmt: skip


def test_counts_that_would_fix_the_variant_of_the_post_hoc_answer_are_not_written(
    tmp_path: Path, capsys
):
    # Extraktion belongs to variant C only. The E1 answers of the unit hold one of C (the
    # published teilweise per variant), so two counted for Extraktion put the post-hoc answer
    # in C.
    world, sheet = written(tmp_path)
    fill(sheet, [VALID[0], ("Extraktion", ""), *VALID[2:4], ("Extraktion", "")])
    capsys.readouterr()

    code = count(world, sheet, tmp_path / "causes.json")

    assert code == 4
    assert capsys.readouterr().out == TOLD
    assert not (tmp_path / "causes.json").exists()


@pytest.mark.parametrize(("extraction", "fixed"), [(0, False), (1, False), (2, True)])
def test_the_variant_of_the_post_hoc_answer_is_fixed_only_by_more_extraction_than_c_answers(
    extraction, fixed
):
    # the published shape: the four teilweise of E1 lie in A, A, B and C; one answer post hoc
    counts = {"Extraktion": extraction, "Schlussfolgerung": 5 - extraction}
    assert zc.tells_a_variant(counts, 0, ["A", "A", "B", "C"], 1) is fixed


@pytest.mark.parametrize(
    ("counts", "missing", "e1", "told"),
    [
        # B's citation recall is published as complete: read strictly, no answer of B lacked a
        # passage. Three such answers are A, A, C or two of them and the post-hoc one.
        ({"Retrieval": 3, "Schlussfolgerung": 1, "Richter": 1}, 3, "AABC", False),
        ({"Retrieval": 3, "Schlussfolgerung": 1, "Richter": 1}, 1, "AABC", False),
        ({"Retrieval": 3, "Schlussfolgerung": 1, "Richter": 1}, 0, "AABC", False),
        # four leave B as the variant of the one answer with another cause
        ({"Retrieval": 4, "Schlussfolgerung": 1}, 4, "AABC", True),
        # and so do four of which one names no passage key: by its definition a Retrieval answer
        # lacked a passage it needed, whether the sources name its key or not
        ({"Retrieval": 4, "Schlussfolgerung": 1}, 3, "AABC", True),
        ({"Retrieval": 3, "Extraktion": 1, "Schlussfolgerung": 1}, 0, "AABC", True),
        # five Retrieval answers cannot all lie outside B, but the four that lacked a named
        # passage can: the fifth is then B's
        ({"Retrieval": 5}, 4, "AABC", True),
        # one Extraktion (C) and three that lack a passage do the same
        ({"Retrieval": 3, "Extraktion": 1, "Richter": 1}, 3, "AABC", True),
        # without an E1 answer of C, the one Extraktion is the post-hoc answer
        ({"Retrieval": 2, "Extraktion": 1, "Richter": 2}, 2, "ABBB", True),
        # five cannot be, so the strict reading is wrong for the run and tells nothing
        ({"Retrieval": 5}, 5, "AABC", False),
    ],
)
def test_the_retrieval_counts_must_not_tell_the_variant_of_any_answer(counts, missing, e1, told):
    assert zc.tells_a_variant(counts, missing, list(e1), 1) is told


def test_retrieval_counts_that_would_tell_a_variant_are_not_written(tmp_path: Path, capsys, monkeypatch):
    # with A and B both published as complete, the one answer that lacked a passage is of C
    world, sheet = written(tmp_path)
    fill(sheet, VALID)
    monkeypatch.setattr(zc, "RECALL_COMPLETE", {"A", "B"})
    capsys.readouterr()

    code = count(world, sheet, tmp_path / "causes.json")

    assert code == 4
    assert capsys.readouterr().out == TOLD
    assert not (tmp_path / "causes.json").exists()


def test_sources_whose_passage_keys_no_cell_was_ever_given_refuse_the_sheet(tmp_path: Path, capsys):
    world = invented(tmp_path)
    other = json.loads(world["questions"].read_text(encoding="utf-8"))
    for question in other["questions"]:
        for source in question["sources"]:
            if "passage_key" in source:
                source["passage_key"] = "ein-anderer-raum-" + source["passage_key"]
    world["questions"].write_text(json.dumps(other), encoding="utf-8")
    run_json = world["run"] / "matrix" / "run.json"
    run = json.loads(run_json.read_text(encoding="utf-8"))
    run["questions_sha256"] = hashlib.sha256(world["questions"].read_bytes()).hexdigest()
    run_json.write_text(json.dumps(run), encoding="utf-8")

    code = zc.main(["sheet", str(world["run"]), *sheet_args(world), "--out", str(world["sheet"])])

    assert code == 2
    assert capsys.readouterr().out == (
        "refused: no passage key of a source was ever supplied in a cell of the run\n"
    )
    assert not world["sheet"].exists()


def test_neither_the_sheet_nor_the_count_is_written_into_the_run_folder(tmp_path: Path, capsys):
    world, sheet = written(tmp_path)
    fill(sheet, VALID)
    key = (world["run"] / "key.json").read_bytes()
    capsys.readouterr()

    counted = count(world, sheet, world["run"] / "key.json")
    sheet_code = zc.main(["sheet", str(world["run"]), *sheet_args(world), "--out",
                          str(world["run"] / "ursachen")])  # fmt: skip

    assert (counted, sheet_code) == (2, 2)
    assert capsys.readouterr().out == "refused: the output lies in the run folder\n" * 2
    assert (world["run"] / "key.json").read_bytes() == key
    assert not (world["run"] / "ursachen").exists()


def test_a_post_hoc_answer_given_twice_is_refused(tmp_path: Path, capsys):
    world = invented(tmp_path)
    args = [*sheet_args(world), "--post-hoc", "Y06:nein"]

    code = zc.main(["sheet", str(world["run"]), *args, "--out", str(world["sheet"])])

    assert code == 1 and capsys.readouterr().out == "stopped: ValueError\n"
    assert not world["sheet"].exists()
