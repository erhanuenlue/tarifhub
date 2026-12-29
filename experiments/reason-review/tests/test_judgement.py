"""What is accepted as Erhan's export, and what is refused with a plain message. All judgements here are invented."""

import json

import pytest

from reason_review import config, judgement

GOOD = {"grund": ["S1"], "gelesen": True, "nicht_entscheidbar": False, "anderswo": "", "bemerkung": "", "zeit": ""}


def export(tmp_path, tasks=None, **more):
    data = {"schema": "reason-review-answers/1", "sheet": config.SHEET, "cases_sha256": config.CASES_SHA256, "tasks": {} if tasks is None else tasks}
    file = tmp_path / "export.json"
    file.write_text(json.dumps(data | more))
    return file


def test_a_good_export_is_read_and_counts_only_what_is_finished_and_decidable(tmp_path, capsys):
    tasks = {
        "c045": GOOD,
        "c046": GOOD | {"grund": []},
        "c047": GOOD | {"gelesen": False},
        "c049": GOOD | {"nicht_entscheidbar": True},
        "c003": GOOD | {"grund": []},
    }
    file = export(tmp_path, tasks)
    learn = judgement.reasons(judgement.load(file), "learn")
    assert learn["c045"] == ["S1"] and learn["c046"] == [] and "c047" not in learn and "c049" not in learn
    assert len(learn) == 2 + 10 and learn["A09"] == ["S2"]  # the ten of 24 December count
    judgement.main(file)
    assert capsys.readouterr().out == "learn: 12 of 24 judged\nselect: 0 of 12 judged\nuntouched: 1 of 30 judged\n"


@pytest.mark.parametrize(
    ("more", "message"),
    [
        ({"schema": "section-reader-answers/1"}, "schema is"),
        ({"sheet": "gruende-000000000000"}, "sheet is"),
        ({"cases_sha256": "0" * 64}, "cases_sha256 is"),
        ({"tasks": {"c999": GOOD}}, "unknown change 'c999'"),
        ({"tasks": {"c045": GOOD | {"grund": ["S99"]}}}, "c045 names an unknown sentence: 'S99'"),
        ({"tasks": {"c045": GOOD | {"gelesen": "ja"}}}, "does not say"),
        ({"tasks": {"c045": {}}}, "no list of reason sentences"),
        ({"tasks": []}, "holds no tasks"),
    ],
)
def test_another_export_is_refused_with_a_plain_message(tmp_path, more, message):
    with pytest.raises(SystemExit, match=message):
        judgement.load(export(tmp_path, **more))


def test_a_text_that_is_no_json_is_refused(tmp_path):
    (tmp_path / "x.json").write_text("Alles kopieren")
    with pytest.raises(SystemExit, match="no readable JSON"):
        judgement.load(tmp_path / "x.json")
