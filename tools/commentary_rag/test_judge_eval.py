"""Offline tests of the evaluation (#184): a small example computed by hand, the bundle's counts,
a simulated run through every table, the sealed sets and the label import. Every label outside the
bundle is made up here."""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_replay
import judge_eval as je
import judge_runs as jr
import judge_tables
import judge_v0 as v0
import judge_v2 as jv
from test_judge_runs import LIMITS, Provider
from test_judge_v0 import Judge
from test_judge_v2 import CHECKS, answer

# The example: two answers, six statements. MADE-UP labels, verdicts and gate rows.
#   claude: c0 supported, c1 partly, c2 partly, c3 supported and confirmed from the brief
#   local:  l0 false, l1 supported, l2 supported but withheld by the code (wrong number)
LABELS = {
    "c0": ("supported", "none"),
    "c1": ("partly", "strengthened"),
    "c2": ("partly", "link_wrong"),
    "c3": ("supported", "none"),
    "l0": ("false", "other"),
    "l1": ("supported", "none"),
    "l2": ("supported", "none"),
}
SAYS = {  # (variant, pass) -> overall verdict per statement, None for a technical error
    ("V1a", 1): {"c0": "belegt", "c1": "belegt", "c2": "teilweise", "c3": "teilweise", "l0": "unbelegt", "l1": "belegt", "l2": "belegt"},
    ("V1a", 2): {"c0": "belegt", "c1": "teilweise", "c2": "teilweise", "c3": "teilweise", "l0": "unbelegt", "l1": None, "l2": "belegt"},
    ("V1b", 1): {"c0": "teilweise", "c1": "teilweise", "c2": "teilweise", "c3": "belegt", "l0": "belegt", "l1": "belegt", "l2": "belegt"},
    ("V1b", 2): {"c0": "belegt", "c1": "teilweise", "c2": "teilweise", "c3": "belegt", "l0": "unbelegt", "l1": "belegt", "l2": "belegt"},
}  # fmt: skip


def verdict(said: str | None, form: str, objects: bool = False) -> jv.Verdict:
    if said is None:
        return jv.Verdict(None, "timeout", (), False, "judge_no_verdict")
    given = answer(form, said)
    if objects:
        given["pruefpunkte"] = given["pruefpunkte"] | {CHECKS[0]: "unsupported"}
    quote = {"outcome": "verbatim", "form": "text"}
    cause = {"teilweise": "judge_partly", "unbelegt": "judge_unsupported"}.get(said)
    return jv.Verdict(given, None, (quote,), cause is None, cause)


def row(index: int, by: str | None, cause: str | None = None) -> dict:
    return {
        "where": "claims",
        "index": index,
        "released": by is not None,
        "confirmed_by": by,
        "cause": cause,
        **({"brief": {"positions": []}} if by == "brief" else {}),
    }


@pytest.fixture()
def example() -> je.Measured:
    """The example as ``Measured`` would hold it after reading the logs."""

    class Given:
        def __init__(self, name: str, n: int) -> None:
            self.id, claim = name, {"text": "x", "citations": ["p"]}
            self.answer = {"claims": [claim] * n, "missing_evidence": []}
            self.positions = []
            self.records = {"p": {"edition": "e", "section": "1", "section_title": "t", "text": "1 t x"}}

    m = object.__new__(je.Measured)
    m.name, m.passes = "s2", [1, 2]  # read as a sheet; nothing of S2 is in it
    m.answers = {"C": Given("C", 4), "L": Given("L", 3)}
    m.units = [
        je.Unit(
            sid,
            label,
            "sheet",
            defect,
            (je.Place(sid[0].upper(), {"c": "claude", "l": "local"}[sid[0]], int(sid[1])),),
            f"text of {sid}",
        )
        for sid, (label, defect) in LABELS.items()
    ]
    m.entries = {
        (variant, p, sid): (
            {"error": "timeout" if said is None else None},
            verdict(said, variant[-1], objects=(variant, p, sid) == ("V1b", 1, "l0")),
        )
        for (variant, p), each in SAYS.items()
        for sid, said in each.items()
    }
    yes, no = (
        {"j": {"relation": r, "probability": 0.95, "reason": None}}
        for r in ("supports", "says_nothing")
    )
    asked = {"C": [yes, yes, no, yes], "L": [yes, yes, yes]}
    m.v0 = {
        (name, p): {"verdicts": {f"claims:{n}": v for n, v in enumerate(given)}}
        for name, given in asked.items()
        for p in (1, 2)
    }
    gate_c = [row(0, "judges"), row(1, "judges"), row(2, None, "says_nothing"), row(3, "brief")]
    gate_l = [row(0, "judges"), row(1, "judges"), row(2, None, "number_not_in_citation")]
    m.__dict__["_rows"] = {
        **{("C", p): gate_c for p in (1, 2)},
        **{("L", p): gate_l for p in (1, 2)},
        "C": [row(0, "judges"), row(1, "judges"), row(2, "judges"), row(3, "brief")],
        "L": gate_l,
    }
    return m


def counts(m, variant, reading, p, route) -> tuple[list, list, dict]:
    read = je.figures(je.decided(m, variant, reading, p, route, m.units))
    return (
        [read["false_releases"]["k"], read["false_releases"]["n"]],
        [read["false_withholdings"]["k"], read["false_withholdings"]["n"]],
        read["withheld_by_group"],
    )


def test_the_statement_level_by_hand(example):
    # own verdicts of V1a in pass 1: c1 released although partly; c3 withheld although supported
    assert counts(example, "V1a", "own", 1, "claude") == ([1, 2], [1, 2], {"semantic_partial": 1})
    # on top of the gate c3 is confirmed from the brief: the verdict is not consulted
    assert counts(example, "V1a", "on_top", 1, "claude") == ([1, 2], [0, 2], {})
    assert counts(example, "V1a", "own", 2, "claude")[0] == [0, 2]
    # local: pass 2 loses l1 to a technical error; on top, the code withholds l2 in both passes
    assert counts(example, "V1a", "own", 2, "local") == ([0, 1], [1, 2], {"technical_error": 1})
    assert counts(example, "V1a", "on_top", 2, "local")[1:] == (
        [2, 2],
        {"technical_error": 1, "numeric_mismatch": 1},
    )
    # V0 withholds c2 alone; in the place of its judges V1a still withholds it
    assert counts(example, "V0", "own", 1, "claude") == ([1, 2], [0, 2], {})
    assert counts(example, "V1a", "in_place", 1, "claude")[0] == [1, 2]
    assert counts(example, "V0", "on_top", 1, "local") == ([1, 1], [1, 2], {"numeric_mismatch": 1})


def test_precision_defects_stability_and_diagnosis_by_hand(example):
    claude = je.figures(je.decided(example, "V1a", "own", 1, "claude", example.units))
    assert claude["precision"] == {"k": 1, "n": 2}  # c0 of c0 and c1
    assert claude["false_releases_by_defect"] == {"link_wrong": [0, 1], "strengthened": [1, 1]}
    table = je.statement_level(example)
    # V1a decides c1 differently in the two passes, the other three alike
    assert table["claude"]["sheet"]["V1a"]["own"]["stability"] == {"k": 3, "n": 4}
    assert table["local"]["sheet"]["V1a"]["own"]["stability"] == {"k": 2, "n": 3}
    assert je.diagnosis(example, "V1a", 2, "local", example.units) == {
        "supported": {"belegt": 1, "teilweise": 0, "unbelegt": 0, "none": 1},
        "partly": dict.fromkeys(je.CLASSES, 0),
        "false": {"belegt": 0, "teilweise": 0, "unbelegt": 1, "none": 0},
    }
    read = je.technical(example, "V1a", 2, "local", example.units)
    assert (read["calls"], read["no_usable_verdict"]) == (3, {"timeout": 1})
    assert read["quotes"] == {"verbatim": 2}
    assert je.technical(example, "V1a", 2, "claude", example.units[:2])["calls"] == 2


def test_pairs_contradictions_and_code_confirmed_by_hand(example):
    assert je.four_fields(example, "V1a", "V1b", 1, "claude") == {
        "caught": {"both": 1, "only_left": 0, "only_right": 1, "neither": 0},  # c2; c1
        "lost": {"both": 0, "only_left": 1, "only_right": 1, "neither": 0},  # c3; c0
    }
    found = je.contradictions(example, "V1b", 1, "local", example.units)
    assert found["belegt"] == 3
    assert found["contradicted"] == [{"id": "l0", "label": "false", "checks": [CHECKS[0]]}]
    assert found["stricter_reading"]["false_releases"] == {"k": 0, "n": 1}
    assert je.contradictions(example, "V1b", 1, "claude", example.units)["belegt"] == 1  # c3
    objected = je.objections_to_code(example, "V1a", 1, "claude", example.units)
    assert objected == {"withheld": 1, "code_confirmed": 1}
    first, second = (je.form_b_catches_more(example, p)["V1a-V1b"] for p in (1, 2))
    assert first["claude"] == {"only_a": 0, "only_b": 1} and first["holds"]
    assert not second["holds"]  # both forms catch the same two


def test_the_sheet_rules_by_hand(example):
    read = je.sheet_rules(example, "V1a", "own", 1)
    assert read["claude"]["4"] == {"released": [1, 2], "holds": False}
    assert je.sheet_rules(example, "V1a", "own", 2)["claude"]["4"]["holds"]
    assert read["claude"]["5"] == {"withheld": [1, 2], "holds": None}  # fewer than 20
    example.name = "s3"
    assert set(je.sheet_rules(example, "V1a", "own", 1)["claude"]) == {"5"}  # rule 4 is S2's


def test_the_answer_level_by_hand(example):
    level = je.answer_level(example, "V1a", "on_top", 1)
    assert level["answers"]["C"] == {
        "route": "claude",
        "statements": 4,
        "shown": 3,  # c0, c1 and c3
        "shown_partly": 1,
        "shown_false": 0,
        "retention": [2, 2],
        "lost_by_group": {},
    }
    assert level["answers"]["L"]["retention"] == [1, 2]
    assert level["routes"]["local"]["lost_by_group"] == {"numeric_mismatch": 1}
    again = je.answer_level(example, "V1a", "on_top", 2)["routes"]["local"]
    assert (again["answers_with_nothing_shown"], again["retention"]) == (1, [0, 2])
    runs = [
        {"route": "local", "outcome": "refused", "answer": None, "positions": ["1.00"]},
        {"route": "local", "outcome": "answer", "answer": {"claims": []}, "positions": ["2.00"]},
    ]
    assert je.outcomes(runs)["local"] == {
        "refused": 1,
        "without_statement": 1,
        "statements": {"1.00": 0, "2.00": 0},
    }


def test_a_share_needs_twenty_statements_and_carries_its_interval():
    assert je.proportion(12, 19) == {"k": 12, "n": 19}
    assert je.proportion(12, 43) == {
        "k": 12,
        "n": 43,
        "share": 0.2791,
        "wilson": (0.1675, 0.4269),
    }
    assert je.wilson(0, 20)[0] == 0.0 and je.wilson(20, 20)[1] == 1.0


# --- the development set --------------------------------------------------------------------------------


def test_the_development_set_has_the_counts_of_the_bundle():
    chosen = je.units("s1")
    written, altered, corrected = (
        [u for u in chosen if u.part == part] for part in ("written", "altered", "corrected")
    )
    assert (len(written), len(altered), len(corrected)) == (65, 36, 6)
    assert len({u.text for u in written + altered}) == 99
    assert len({u.text for u in chosen if u.id in je.ONE_SENTENCE}) == 1

    def split(of, route):
        found = [u.label for u in of if u.places[0].route == route]
        return [found.count(label) for label in ("supported", "partly", "false")]

    assert (split(written, "claude"), split(written, "local")) == ([21, 10, 0], [18, 15, 1])
    assert split(altered, "claude") + split(altered, "local") == [8, 28, 0, 0, 0, 0]
    assert {u.label for u in chosen if u.id in je.OMISSION} == {"partly"}


def test_a_simulated_run_fills_every_table_without_another_call(tmp_path, monkeypatch):
    monkeypatch.setattr(jr, "RAW", tmp_path)
    monkeypatch.setattr(jr, "code_commit", lambda: "c0ffee")
    monkeypatch.setattr(jr, "check_freeze", lambda: "f" * 64)
    limits = {name: 1e6 for name in LIMITS}
    env = {"OPENAI_API_KEY": "k1", "GEMINI_API_KEY": "k2"}
    provider = Provider()
    jr.run("s1", names=list(jv.variants()), passes=jr.PASSES, limits=limits, env=env,
           client=provider.client, simulated=True)  # fmt: skip
    v0.run(
        "s1", judges=[Judge("luna"), Judge("astra")], passes=jr.PASSES, limit=1e6, simulated=True
    )
    assert len(provider.bodies) == 107 * 4 * 3

    made = je.report("s1")

    assert len(provider.bodies) == 107 * 4 * 3
    assert made["statements"] == {"written": 65, "altered": 36, "all": 101}
    # the simulated judges support everything: every insufficiently supported statement is out
    cell = made["statement_level"]["claude"]["all"]["V1a"]["own"]["passes"][0]
    assert cell["false_releases"]["k"] == cell["false_releases"]["n"] == 38
    assert made["rules"]["V1a"]["own"][0]["1"]["holds"] is False
    for variant in made["costs"].values():  # 33 origin answers and 36 altered statements
        assert variant["per_answer"]["n"] == 69 * 3
    assert made["costs"]["V0"]["per_call_of"]["astra"]["n"] == 69 * 3
    parts = made["technical"]["V1a"]
    assert {r: {p: c[0]["calls"] for p, c in of.items()} for r, of in parts.items()} == {
        "claude": {"written": 31, "altered": 36, "all": 67},
        "local": {"written": 34, "all": 34},
    }
    said = made["diagnosis"]["V1a"]["claude"]
    assert [said[p][0]["partly"]["belegt"] for p in ("written", "altered", "all")] == [10, 28, 38]
    text = judge_tables.markdown(json.loads(json.dumps(made)))
    assert "| Claude | all | V1a | 38 of 38 (91 to 100 %) | 0 of 29 (0 to 12 %) |" in text
    assert "| Local | altered |" not in text  # no altered statement stands in the local route
    assert "Rules 1 to 3" in text and "| V2b | call | 303 |" in text
    assert "### H5" in text and "| V0 | call, luna | " in text


def test_a_variant_that_is_not_complete_is_named_and_left_out(tmp_path, monkeypatch):
    monkeypatch.setattr(jr, "RAW", tmp_path)
    monkeypatch.setattr(jr, "code_commit", lambda: "c0ffee")
    monkeypatch.setattr(jr, "check_freeze", lambda: "f" * 64)
    ask = {
        "limits": {k: 1e6 for k in LIMITS},
        "env": {"OPENAI_API_KEY": "1", "GEMINI_API_KEY": "2"},
    }
    client = Provider().client
    jr.run("s1", names=["V1a", "V1b"], passes=jr.PASSES, client=client, simulated=True, **ask)
    jr.run("s1", names=["V2a", "V2b"], passes=(1,), client=client, simulated=True, **ask)
    v0.run(
        "s1", judges=[Judge("luna"), Judge("astra")], passes=jr.PASSES, limit=1e6, simulated=True
    )

    made = je.report("s1")
    text = judge_tables.markdown(made)

    assert made["not_complete"] == ["V2a", "V2b"]
    assert "not every call has an answer yet: V2a, V2b." in text
    assert text.count("V2a") == text.count("V2b") == 1


# --- today's check is complete, or there is no report (F18 of the review of 352d7ce) --------------------


def _today_s_check(monkeypatch, *, drop=lambda e: False, twice=lambda e: False) -> None:
    """The stored V0 log of S1 with entries taken out or written a second time, in memory."""
    every = jr.entries

    def entries(name: str) -> list[dict]:
        found = every(name)
        if name != "v0-s1":
            return found
        return [e for e in found if not drop(e)] + [e for e in found if twice(e)]

    monkeypatch.setattr(jr, "entries", entries)


ONE = "ca-20261215T181714Z-5f1aa096"  # an answer of S1


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"drop": lambda e: e["pass"] == 3}, "missing in pass 3: 75 of 75 answers"),
        ({"drop": lambda e: (e["answer"], e["pass"]) == (ONE, 2)}, "missing in pass 2: 1 of 75"),
        ({"twice": lambda e: (e["answer"], e["pass"]) == (ONE, 1)}, "twice: 1"),
    ],
    ids=["a whole pass", "one answer of a pass", "one entry twice"],
)
def test_a_report_refuses_today_s_check_without_one_entry_per_answer_and_pass(
    change, says, monkeypatch
):
    _today_s_check(monkeypatch, **change)

    with pytest.raises(je.Incomplete, match=says):
        je.report("s1")


@pytest.mark.parametrize(
    "change",
    [
        {"drop": lambda e: e["pass"] == 3},
        "a call of V1b",
    ],
    ids=["today's check without pass 3", "V1b without one answer"],
)
def test_the_tables_are_not_written_from_incomplete_raw_logs(change, tmp_path, monkeypatch):
    if change == "a call of V1b":
        every, (first, *_) = jr.entries, [e for e in jr.entries("s1") if e["variant"] == "V1b"]
        monkeypatch.setattr(
            jr, "entries", lambda name: [e for e in every(name) if e != first]
        )
        assert je.complete("s1") == ["V0", "V1a", "V2a", "V2b"]  # the interim view leaves it out
    else:
        _today_s_check(monkeypatch, **change)

    with pytest.raises(SystemExit, match="not complete"):
        je.main(["tables", "s1", "--write", str(tmp_path)])

    assert not any(tmp_path.rglob("*"))


def test_the_seconds_of_a_paused_call_are_no_latency(tmp_path, monkeypatch):
    monkeypatch.setattr(jr, "RAW", tmp_path)
    (tmp_path / "pauses.json").write_text(
        '[{"provider": "google", "from": "2026-12-16T11:09:11+00:00", "to": "2026-12-16T11:20:22+00:00"}]'
    )
    entry = {"provider": "google", "at": "2026-12-16T11:20:22.2+00:00", "latency_s": 700.0}

    assert je._held(entry)
    assert not je._held(entry | {"provider": "openai"})
    assert not je._held(entry | {"at": "2026-12-16T11:09:05+00:00", "latency_s": 60.0})
    assert not je._held(entry | {"at": "2026-12-16T11:30:00+00:00", "latency_s": 60.0})
    assert je._cost([(1.0, None), (3.0, 10.0)], [])["per_call"] == {
        "n": 2, "usd_mean": 2.0, "usd_max": 3.0, "timed": 1, "seconds_mean": 10.0, "seconds_max": 10.0,
    }  # fmt: skip


def test_one_call_of_today_s_judges_is_named_where_the_log_knows_it():
    luna = {"calls": 4, "cost_usd": 0.02, "latency_s": 2.0}
    astra = {"calls": 1, "cost_usd": 0.5, "latency_s": 6.0}
    log = [{"judges": {"luna": luna, "astra": astra}}] * 2

    assert je._calls_of("luna", log) == {
        "n": 8, "usd_mean": 0.005, "usd_max": None, "timed": 0, "seconds_mean": None,
        "seconds_max": None,
    }  # fmt: skip
    assert je._calls_of("astra", log)["usd_max"] == 0.5 and je._calls_of("astra", log)["n"] == 2


@pytest.mark.parametrize(
    ("name", "rows", "rule"), [("s2", 45, "Rules 4 and 5"), ("s3", 60, "Rule 5")]
)
def test_the_tables_of_a_sheet_need_nothing_but_its_labels(name, rows, rule, tmp_path, monkeypatch):
    """The command Erhan's verdicts are read with, on MADE-UP labels and simulated answers: today's
    check is simulated in every pass, so no recorded verdict on a sealed statement is read."""
    answers = [replace(a, verdicts=None) for a in v0.SETS[name]()]
    monkeypatch.setitem(v0.SETS, name, lambda: answers)
    monkeypatch.setattr(jr, "RAW", tmp_path)
    monkeypatch.setattr(jr, "code_commit", lambda: "c0ffee")
    monkeypatch.setattr(jr, "check_freeze", lambda: "f" * 64)
    monkeypatch.setattr(je, "label_file", lambda n: tmp_path / f"labels-{n}.json")
    jr.run(name, names=list(jv.variants()), passes=jr.PASSES, limits={k: 1e6 for k in LIMITS},
           env={"OPENAI_API_KEY": "k1", "GEMINI_API_KEY": "k2"}, client=Provider().client,
           simulated=True)  # fmt: skip
    v0.run(
        name, judges=[Judge("luna"), Judge("astra")], passes=jr.PASSES, limit=1e6, simulated=True
    )
    je.import_labels(name, {"belegt": range(1, 31), "teilweise": range(31, rows + 1)}, "made up")

    text = judge_tables.markdown(je.report(name))

    assert f"### {rule}\n" in text and "| V2b | on top | Local |" in text
    assert ("«teilweise» released" in text) is (name == "s2") and "### H5" not in text


def test_the_committed_tables_hold_what_the_stored_answers_say():
    made, stored = je.report("s1"), je.tables_file(gate_replay.MEASURED, "s1")

    assert je.tables_in(gate_replay.MEASURED, "s1") == json.loads(json.dumps(made))
    text = stored.with_suffix(".md").read_text(encoding="utf-8")
    assert text == f"# Set S1\n\n{judge_tables.markdown(made)}"


def test_the_tables_replace_what_stood_between_their_marks():
    page = "before\n<!-- tables s1 -->\nold\n<!-- end -->\nafter\n"

    once = judge_tables.placed(page, "s1", "new")

    assert once == "before\n<!-- tables s1 -->\n\nnew\n<!-- end -->\nafter\n"
    assert judge_tables.placed(once, "s1", "new") == once
    with pytest.raises(ValueError):
        judge_tables.placed("no marks", "s1", "new")


def test_three_passes_stand_in_one_cell():
    few, many = {"k": 2, "n": 9}, {"k": 5, "n": 20, "wilson": (0.1, 0.4)}
    assert judge_tables.counts([few] * 3) == "2 of 9"
    assert judge_tables.counts([few, few | {"k": 3}, few]) == "2 / 3 / 2 of 9"
    assert judge_tables.counts([many] * 2) == "5 of 20 (10 to 40 %)"
    assert judge_tables.counts([many, many | {"k": 6, "wilson": (0.2, 0.5)}]) == (
        "5 / 6 of 20 (10 to 40 / 20 to 50 %)"
    )
    assert judge_tables.counts([few, {"k": 1, "n": 8}]) == "2 of 9 / 1 of 8"


# --- the sealed sets and their labels --------------------------------------------------------------------


@pytest.mark.parametrize("name", ["s2", "s3"])
def test_a_set_without_labels_is_sealed(name, tmp_path, monkeypatch):
    monkeypatch.setattr(je, "label_file", lambda n: tmp_path / f"labels-{n}.json")

    with pytest.raises(SystemExit, match="sealed"):
        je.main(["tables", name])


def test_a_filled_in_sheet_and_typed_numbers_give_the_same_labels(tmp_path, monkeypatch):
    monkeypatch.setattr(je, "label_file", lambda n: tmp_path / f"made-up-labels-{n}.json")
    typed = {"belegt": [1, 2, *range(5, 46)], "teilweise": [3], "unbelegt": [4]}
    said = {n: v for v, ns in typed.items() for n in ns}
    lines = (jr.BUNDLE / "sheets/facts-guard-mixed.md").read_text(encoding="utf-8").splitlines()
    filled = [
        line[: -len("| | |")] + f"| {said[int(line.split()[1])]} | Wort |"
        if line.startswith("| ") and line.split()[1].isdigit()
        else line
        for line in lines
    ]
    sheet = tmp_path / "filled.md"
    sheet.write_text("\n".join(filled), encoding="utf-8")

    je.main(["labels", "s2", "--sheet", str(sheet)])
    by_sheet = json.loads(je.label_file("s2").read_text(encoding="utf-8"))["labels"]
    je.main(["labels", "s2", "--belegt", "1", "2", "5-45", "--teilweise", "3", "--unbelegt", "4"])
    by_number = json.loads(je.label_file("s2").read_text(encoding="utf-8"))["labels"]

    assert by_sheet == by_number and len(by_sheet) == 45
    assert (by_sheet["r003"], by_sheet["r004"], by_sheet["r005"]) == (
        "partly",
        "false",
        "supported",
    )
    assert [u.label for u in je.units("s2")][:4] == ["supported", "supported", "partly", "false"]


@pytest.mark.parametrize(
    "given",
    [
        {"belegt": range(1, 45)},
        {"belegt": range(1, 47)},
        {"belegt": range(1, 46), "teilweise": [3]},
    ],
    ids=["one is missing", "one is unknown", "one is there twice"],
)
def test_every_row_has_one_verdict_or_nothing_is_written(given, tmp_path, monkeypatch):
    monkeypatch.setattr(je, "label_file", lambda n: tmp_path / f"made-up-labels-{n}.json")

    with pytest.raises(SystemExit):
        je.import_labels("s2", given, "made up")

    assert not je.label_file("s2").exists()


@pytest.mark.parametrize(
    "given",
    [
        ["--belegt", "1", "--belegt", "2-45", "--unbelegt", "1"],
        ["--belegt", "1-45", "--sheet", "filled.md"],
    ],
    ids=["an option twice", "a sheet and numbers"],
)
def test_no_typed_verdict_is_lost(given, tmp_path, monkeypatch):
    monkeypatch.setattr(je, "label_file", lambda n: tmp_path / f"made-up-labels-{n}.json")

    with pytest.raises(SystemExit):
        je.main(["labels", "s2", *given])
    assert not je.label_file("s2").exists()

    je.main(["labels", "s2", "--belegt", "1", "--belegt", "2-45"])
    assert len(json.loads(je.label_file("s2").read_text(encoding="utf-8"))["labels"]) == 45


def test_every_row_of_the_first_sheet_has_its_places():
    places = v0.members("s2")
    assert len(places) == 45 and all(places.values())
    assert sum(len(p) for p in places.values()) == 52
