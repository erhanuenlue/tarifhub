"""The trial, the repetition and the corrected check, without a model and without a store of the author."""

import copy
import json

import demo_passages
import pytest
import repeat
import trial
from repeat import measure


@pytest.fixture(autouse=True)
def _as_before(monkeypatch):
    """repeat.use and repeat.into change the shared program; every test gives it back."""
    for name in ("instruction", "PROMPT_VERSION"):
        monkeypatch.setattr(measure.rr, name, getattr(measure.rr, name))
    for name in ("HERE", "_load"):
        monkeypatch.setattr(measure, name, getattr(measure, name))
    yield
    measure.rr.identity.cache_clear()


def test_a_variant_only_adds_to_the_first_instruction():
    for role in repeat.ROLES:
        first = repeat.files("1")[role].read_text(encoding="utf-8").strip()
        for variant in ("A", "B"):
            text = repeat.files(variant)[role].read_text(encoding="utf-8").strip()
            rest = iter(text)
            assert text != first and all(letter in rest for letter in first if letter != ".")


def test_the_added_rules_name_no_case():
    for variant in ("A", "B"):
        for role in repeat.ROLES:
            text = repeat.files(variant)[role].read_text(encoding="utf-8")
            assert not measure.rr.positions_named(text) and "Runde" not in text and "Labor" not in text


def test_the_trial_asks_none_of_the_46():
    cases, ticks, a_cases, _ = trial.setup()
    new = {f"{c['edition']}/s{c['section']}/{g['gid']}" for c in json.loads((repeat.FIRST / "cases.json").read_text("utf-8"))["new"] for g in c["groups"]}
    assert len(cases) == 50 and len(ticks) + len(a_cases) == 36
    assert not set(cases) & (new | set(measure._first("untouched")))


def test_every_sentence_the_demo_check_stops_at_is_watched(monkeypatch):
    assert len(trial.NEVER) == 27 and not set(trial.NEVER) & set(trial.ALWAYS)
    sentences = {(s.number, q.sid): q.text for s in measure.steps()[trial.JULY][1] for q in s.sentences}
    judged = demo_passages._load(demo_passages.FIRST / "reading.json")["sentences"]
    assert all(sentences[section, sid] == next(q["text"] for q in judged[section] if q["sid"] == sid) for _, section, sid in trial.NEVER)
    repeat.use("1")
    monkeypatch.setattr(measure, "HERE", repeat.FIRST)
    units, shown = measure.units(), {}
    gid = {"4700.00": "G12", "1368.00": "G4"}
    for number in trial.PASSES:  # the first run: two sentences in every pass, two more in two of the three
        done = measure.read(f"reviewed-{number}", None, units, say=lambda *_: None)
        there, _ = trial.shown_of(units, done)
        for case, section, sid in trial.NEVER:
            shown[case, section, sid] = shown.get((case, section, sid), 0) + (sid in there[trial.JULY, section, gid[case]])
    assert {k: n for k, n in shown.items() if n} == {
        ("4700.00", "2.4", "S3"): 3, ("4700.00", "2.5", "S8"): 3, ("1368.00", "2.5", "S9"): 2, ("1368.00", "2.5", "S12"): 2,
    }


def test_the_first_run_is_counted_as_it_was_and_the_46_are_the_46():
    counted = repeat.on_the_46(json.loads((repeat.FIRST / "result.json").read_text("utf-8")))
    assert counted["wrong"] == 0 and counted["found"] == 127 and counted["ticked"] == 174


def test_a_second_start_asks_nobody(monkeypatch, tmp_path):
    monkeypatch.setattr(repeat.tempfile, "gettempdir", lambda: str(tmp_path))
    first = repeat.alone()
    with pytest.raises(SystemExit, match="another process"):
        repeat.alone()
    first.close()
    repeat.alone().close()


def test_a_section_counts_as_one_unit():
    assert repeat._sign_flip([3, 1, 1, 1]) == 0.125 and repeat._sign_flip([2, -2]) == 1.0
    told = repeat.by_section(json.loads((repeat.FIRST / "result.json").read_text("utf-8")))
    assert [told[name]["sections"] for name in ("new", "untouched", "known_july")] == [5, 19, 4]
    assert (told["untouched"]["better_than_the_small_reader"], told["untouched"]["worse"], told["untouched"]["p"]) == (9, 0, 0.00391)


def test_the_same_readings_again_hold_and_worse_ones_do_not(tmp_path, monkeypatch):
    monkeypatch.setattr(repeat, "HERE", repeat.FIRST)
    assert repeat.result()["decision"] == "reviewed"
    (tmp_path / "readings").mkdir()
    for n in measure.PASSES:
        data = json.loads((repeat.FIRST / f"readings/reviewed-{n}.json").read_text("utf-8"))
        for row in data["readings"]:  # three reasons a pass fewer: the five conditions of 29 December do not notice
            if row["case"].startswith("c") and len(row["reasons"]) == 2:
                row["reasons"] = row["reasons"][:1]
        (tmp_path / f"readings/reviewed-{n}.json").write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(repeat, "HERE", tmp_path)
    worse = repeat.result()
    assert not worse["conditions"]["W not worse than the first run"] and worse["decision"] == "local"


def table(**more) -> dict:
    row = {"wrong": 3, "found": 150.0, "unread": 0, "never": {"a": 0}, "always": {"b": 3, "c": 2}}
    return {"base": row, "A": copy.deepcopy(row) | more.get("A", {}), "B": copy.deepcopy(row) | more.get("B", {})}


@pytest.mark.parametrize(
    ("found", "expected"),
    [
        (table(), "A"),
        (table(B={"wrong": 2}), "B"),
        (table(B={"always": {"b": 3, "c": 3}}), "B"),
        (table(A={"never": {"a": 1}}), "B"),
        (table(A={"always": {"b": 1, "c": 3}}, B={"found": 146.9}), None),
        (table(A={"unread": 2}, B={"wrong": 4}), None),
    ],
)
def test_which_variant_goes_on(found, expected):
    assert trial.goes_on(found) == expected


def test_an_unread_case_is_not_error_free_when_silence_was_right(monkeypatch):
    cases, ticks, known, july_ticks = trial.setup()
    experiment = next(c for c, reasons in ticks.items() if not reasons)
    july = next(
        name for c, reasons in july_ticks.items() if not reasons for group in known[c]["groups"]
        if (name := f"{trial.JULY}/s{known[c]['section']}/{group['gid']}") in cases
    )

    def read(name, model, cases, say):
        failed = {"A-1": experiment, "B-1": july}.get(name)
        return {c: measure.rr.Review("failed" if c == failed else "read") for c in cases}

    monkeypatch.setattr(measure, "read", read)
    counted = trial.table()
    for variant in ("A", "B"):
        assert counted[variant]["unread"] == 1
        assert counted[variant]["error_free"] == counted["base"]["error_free"] - 1


def test_only_the_passages_of_another_role_no_longer_stop():
    stops = ["x: s stands as a reason, filed as «vorgeschichte»", "x: the agent no longer starts from p, which holds an approved reason"]
    other = "x: the agent no longer starts from q" + demo_passages.OTHER_ROLE
    found = demo_passages.corrected({"stops": [*stops, other]})
    assert found == {"stops": stops, "named_only": [other]}
    said = json.loads((repeat.HERE / "counter-check.json").read_text("utf-8"))
    assert [len(r["stops"]) for r in said.values()] == [0, 6, 4]


def test_the_stored_files_follow_from_each_other():
    """What a stopped run did not reach is not there; what is there must agree."""
    counted = repeat.HERE / "trial/table.json"
    if counted.is_file():
        assert trial.table() == {k: v for k, v in json.loads(counted.read_text("utf-8")).items() if k != "kind"}
    if (repeat.HERE / "result.json").is_file():
        repeat.readings()
        assert repeat.result() == json.loads((repeat.HERE / "result.json").read_text("utf-8"))
