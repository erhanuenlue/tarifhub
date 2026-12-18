"""Offline tests over the replays of issue #182: the two live runs of 14 December 2026, the
labelled calibration set and claims built from other briefs. No model is called; the judges answer
as recorded. Expected outcomes are those the ticket names, read by hand against the originals."""

from __future__ import annotations

import json
import re
import sys
from itertools import count
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import brief_confirmation
import claim_calibration
import facts_runs
import gate_replay as replay
import guard_replay
import number_guard
import passage_replay
import product_evidence as pe

RUN_1, RUN_2 = "ca-20261214T232005Z-4275a8a6", replay.RUN_2
S25_5 = "2026-07-01/p6/s2.5/5"  # section 2.5 is devoted to 1368.00
S25_3 = "2026-07-01/p6/s2.5/3"
S24_1 = "2026-07-01/p4/s2.4/1"  # section 2.4: the reasons of the reduction of 4700.00


def _released(gated) -> dict[int, str]:
    return {c["index"] + 1: c["confirmed_by"] for c in gated.answer["claims"]}


def test_live_run_1_releases_the_expected_claims():
    gated = replay.live(RUN_1)

    # 3 («deshalb») and 10 (the birth rates) explain 4700.00 with passages of 2.5, on 1368.00: #192
    assert _released(gated) == dict.fromkeys((2, 4, 5, 6, 9), "judges")
    # claim 1 names the edition and the amendment's page: neither stands in a text it cites (#186)
    assert gated.protocol["gate"]["statements"][0]["numbers"] == ["2026-07-01", "25"]
    assert gated.verification["missing_evidence"]["count"] == 5


def test_live_run_2_releases_the_expected_claims_and_not_the_62xx_list():
    gated = replay.live(RUN_2)

    assert _released(gated) == {1: "brief", **dict.fromkeys((3, 4, 6, 7, 9), "judges")}
    (core,) = [c for c in gated.answer["claims"] if c["index"] == 0]
    assert [a["page"] for a in core["anchors"]] == [25]
    assert "62" not in {
        w[:2] for w in re.findall(r"\d{4}", json.dumps(gated.verification, ensure_ascii=False))
    }


def test_live_run_2_without_a_judge_releases_the_core_fact_alone():
    gated = replay.live(RUN_2, source_check=False)

    assert _released(gated) == {1: "brief"}
    assert "9 von 10 Aussagen sind nicht übernommen" in gated.verification["notice"]


def test_the_mock_answers_do_not_depend_on_how_long_the_replay_takes(monkeypatch):
    ticks = count(step=0.7)
    monkeypatch.setattr(replay.cv, "time", SimpleNamespace(monotonic=lambda: next(ticks)))

    assert json.loads(replay.CONSOLE.read_text(encoding="utf-8")) == replay.console_runs()


def test_the_console_s_mock_answers_are_the_gate_s_own_output():
    runs = replay.console_runs()

    assert json.loads(replay.CONSOLE.read_text(encoding="utf-8")) == runs
    raw = replay.inputs()["live_runs"][RUN_2]["answer"]
    for name in ("run_2", "run_2_source_check_off"):
        shown = {c["index"] for c in runs[name]["answer"]["claims"]}
        sent = json.dumps(runs[name], ensure_ascii=False)
        refused = [c["text"] for n, c in enumerate(raw["claims"]) if n not in shown]
        assert [t for t in refused + raw["missing_evidence"] if t in sent or t[:40] in sent] == []
        assert not re.search(r"luna|astra|jev|probabilit", sent)
    assert [r["cause"] for r in runs["nothing_released"]["verification"]["not_released"]] == [
        "number_not_in_citation",
        "brief_unconfirmed",
        "uncited",
        "place_not_cited",
        "not_in_named_passage",
    ]


def test_the_console_s_second_check_run_withholds_one_statement_on_a_recorded_verdict():
    runs = replay.console_runs()
    run, others = runs["second_check"], [r for k, r in runs.items() if k not in ("_provenance", "second_check")]

    assert run["verification"]["second_check"] | {"latency_s": 0, "cost_usd": 0} == {
        "mode": "enforced", "status": "ran", "asked": 9, "withheld": 1,
        "latency_s": 0, "cost_usd": 0,
    }  # fmt: skip
    assert [r["name"] for r in run["verification"]["not_released"] if r["cause"] == "judge_partly"] == [
        "Aussage 6"
    ]
    assert {r["verification"]["second_check"]["mode"] for r in others} == {"baseline"}
    assert "second_check recorded" in runs["_provenance"]


def _runs(value):
    """Every agent answer in a console fixture."""
    if isinstance(value, dict):
        if "outcome" in value and "verification" in value:
            yield value
        else:
            for v in value.values():
                yield from _runs(v)


def test_every_mock_answer_of_the_console_has_the_shape_the_gate_returns():
    wanted = replay.live(RUN_2)
    claim, refused = wanted.answer["claims"][0], wanted.verification["not_released"][0]
    runs = [
        run
        for path in sorted(replay.CONSOLE.parent.glob("analyst-*.json"))
        for run in _runs(json.loads(path.read_text(encoding="utf-8")))
    ]

    assert len(runs) >= 13
    for run in runs:
        assert "status" not in run
        # a record from before the second check (#184) names no mode; the console reads it as baseline
        older = run["verification"]["source_check"]["versions"]["gate"] == "answer-gate/1"
        keys = wanted.verification.keys() - ({"second_check"} if older else set())
        assert run["verification"].keys() == keys, run["run_id"]
        assert (run["answer"] or {"claims": []}).keys() == {"claims"}
        assert all(c.keys() == claim.keys() for c in (run["answer"] or {"claims": []})["claims"])
        assert all(r.keys() == refused.keys() for r in run["verification"]["not_released"])


def test_no_false_statement_of_the_calibration_set_is_released():
    released = {
        s["id"]: s["verdict"]
        for run, gated in replay.calibration()
        for s in run["statements"]
        if s["where"] == "claims" and s["key"][1] in {c["index"] for c in gated.answer["claims"]}
    }

    assert [i for i, label in released.items() if label != "T"] == []
    # 76 until brief-confirmation/3 (docs/evidence/2026-12-16-source-place/replay/places.json): the
    # seven statements on an entry into force were the code's alone (#204); 69 until #192, which
    # cannot tell for four more which of two positions their reason is about
    assert len(released) == 65


def test_the_calibration_s_report_command_states_the_gate_s_figures(tmp_path, capsys):
    written = tmp_path / "gate.json"

    assert claim_calibration.main(["report", "--gate", "--write", str(written)]) == 0

    stored = replay.MEASURED / "2026-12-15-verify-display/results.json"
    assert written.read_bytes() == stored.read_bytes()
    result = json.loads(written.read_text(encoding="utf-8"))
    tables = {k: v["shown_by_174"] for k, v in result["calibration"].items()}
    # the labelled statements #174 showed, in the halves of #177, and what is released of them
    assert {k: [t[label]["n"] for label in "TDF"] for k, t in tables.items()} == {
        "first": [71, 6, 2], "second": [75, 7, 5], "both": [146, 13, 7],
    }  # fmt: skip
    assert {k: [t[label]["released"] for label in "TDF"] for k, t in tables.items()} == {
        "first": [36, 0, 0], "second": [29, 0, 0], "both": [65, 0, 0],
    }  # fmt: skip
    # 38, 31 and 69 until #192; 41, 34 and 75 until brief-confirmation/3: docs/evidence/2026-12-15-passages/replay/results.json,
    # "recorded verdicts, recorded texts" (verify-display's own report counts 38 and 79, before #186)
    assert len(result["per_statement"]) == 174
    assert json.loads(capsys.readouterr().out)["guard"] == result["guard"]


@pytest.mark.parametrize(
    ("code", "text"),
    [
        ("1749.00", "Der Tarif der Position 1749.00 (Vitamin B12) sinkt von 22.5 TP auf 18 TP."),
        ("3396.00", "Position 3396.00 (Chlamydia trachomatis, 1 Keim): 47.7 → 42.9 TP."),
    ],
)
def test_a_designation_with_a_number_does_not_hold_back_a_code_confirmed_claim(code, text):
    answer = {"claims": [{"text": text, "citations": []}], "missing_evidence": []}

    out = replay.replay(answer, [code], [], (), off_reason="no judge key set")

    assert _released(out) == {1: "brief"}


def test_a_changed_sign_is_not_released_though_every_judge_supports_it():
    text = "Von 2019 bis 2023 betrug die Veränderung bei den Privatlaboratorien −22,0 %."
    cited = "2026-07-01/p5/s2.4/2"
    supports = {"relation": "supports", "probability": 1.0}
    judges = replay.recorded({"claims:0": dict.fromkeys(replay.JUDGES, supports)})

    def asked(text: str):
        answer = {"claims": [{"text": text, "citations": [cited]}], "missing_evidence": []}
        return replay.replay(answer, ["4700.00"], [cited], judges)

    assert _released(asked(text.replace("−", ""))) == {1: "judges"}
    changed = asked(text)
    assert _released(changed) == {}
    # 22,0 stands in the passage: the number check could not confirm −22,0, it is not absent (#207)
    assert changed.verification["not_released"][0]["reason"] == (
        "Die Zahlenprüfung konnte diese Angabe in den zitierten Passagen nicht bestätigen: −22,0"
    )


def _every_released_claim():
    for run_id, run in replay.inputs()["live_runs"].items():
        yield from ((run["positions"], c) for c in replay.live(run_id).answer["claims"])
    for run, gated in replay.calibration():
        yield from ((replay.QUESTIONS[run["question"]], c) for c in gated.answer["claims"])


def _groups(text: str) -> list[str]:
    """The digit groups of a text, "86'000" as 86000 and "42,5" as 42.5."""
    joined = re.sub(r"(?<=\d)['’](?=\d{3})", "", text)
    return [g.replace(",", ".") for g in re.findall(r"\d+(?:[.,]\d+)*", joined)]


def _every_released_claim_with_its_records():
    """The claims above over the passages of their runs, and those of the live runs of #186 and
    #189."""
    for codes, shown in _every_released_claim():
        yield codes, shown, replay.inputs()["records"]
    cuts = {"before": passage_replay.recorded_runs(), "after": passage_replay.live_runs()}
    for cut, runs in cuts.items():
        records = passage_replay.inputs()[cut]
        for run in runs.values():
            judges = replay.recorded(run["verdicts"])
            gated = replay.replay(
                run["answer"], ("4700.00",), run["supplied"], judges, records=records
            )
            yield from ((("4700.00",), c, records) for c in gated.answer["claims"])
    for run in facts_runs.runs():
        records = passage_replay.inputs()["after"]
        shown = facts_runs.replayed(run).answer["claims"] if run["answer"] else []
        yield from ((run["positions"], c, records) for c in shown)


SECTION_NAMED = r"\b(?:Abschnitte?n?|Kapitel|Ziffer) (\d\.\d)(?: und (\d\.\d))?"


def test_every_number_of_every_released_statement_is_accounted_for():
    """S3 over the whole set: an independent reading, digit group by digit group. The passage's ID
    in a statement is its address, and so is a section it names: exactly those of the cited
    records (#189). A section a text refers to is no value. Nothing else of the header counts, and
    the official line only where the code confirmed the statement (#186)."""
    data = replay.inputs()
    checked = sections = 0
    for codes, shown, records in _every_released_claim_with_its_records():
        cited = [records[pid] for pid in shown["citations"]]
        source = " ".join(re.sub(SECTION_NAMED, "", p["text"]) for p in cited)
        text = shown["text"]
        for p in cited:
            text = text.replace(p["passage_id"], "")
        if named := {n for pair in re.findall(SECTION_NAMED, text) for n in pair if n}:
            assert named == {p["section"] for p in cited}, shown["text"]
            text = re.sub(SECTION_NAMED, "", text)
            sections += 1
        for code in codes:
            item = data["positions"][code]["item"]
            if code in {a["position"] for a in shown["anchors"]}:
                step = [v for s in item["tax_point_steps"] for v in (s["from_value"], s["to_value"])]
                pages = [c["page"] for c in item["checks"] if c["source"] == "official_amendment"]
                source += " ".join(map(str, ["", code, *step, *pages, "1. Juli 2026 2026-07-01"]))
                source += " 5 "  # both steps of the set differ by 5 TP
        if "1. Juli 2026" in source:  # the same date, as some statements write it
            source += " 2026-07-01"
        known = set(_groups(source))
        known |= {g for k in known for g in k.split(".")}
        groups = _groups(text)
        assert [g for g in groups if g not in known] == [], shown["text"]
        checked += len(groups)
    assert checked > 400
    assert sections == 4  # b47d621e A8, bce9b6ab A9, a3566dac A5 and, of #189, 1687d9df A5


# --- a section named as the address of the cited passage (#189) -----------------------------------

ADDRESSED = {  # recorded statements withheld only for the number of their own passage's section
    "ca-20261215T181828Z-b47d621e": (7, "2.4", "2.5"),
    "ca-20261215T182314Z-bce9b6ab": (8, "2.4", "2.3"),
    "ca-20261215T182352Z-a3566dac": (4, "2.5", "2.4"),
}


@pytest.mark.parametrize("run_id", ADDRESSED)
def test_a_statement_that_names_the_section_of_its_passage_is_released(run_id):
    index, own, other = ADDRESSED[run_id]
    run = passage_replay.live_runs()[run_id]

    def decided(text: str) -> dict:
        claims = [dict(c) for c in run["answer"]["claims"]]
        claims[index]["text"] = text
        gated = replay.replay(
            {"claims": claims, "missing_evidence": []},
            ("4700.00",),
            run["supplied"],
            replay.recorded(run["verdicts"]),
            records=passage_replay.inputs()["after"],
        )
        return gated.protocol["gate"]["statements"][index]

    text = run["answer"]["claims"][index]["text"]
    assert f"Aussage {index + 1}" not in run["released"]  # withheld when it ran
    assert f"Abschnitt {own}" in text and decided(text)["confirmed_by"] == "judges"
    row = decided(text.replace(f"Abschnitt {own}", f"Abschnitt {other}"))
    assert (row["released"], row["cause"]) == (False, "place_not_cited")


def test_a_statement_that_names_one_of_its_two_sections_stays_withheld():
    """bbbc924d, statement 10: true, cites 2.4 and 2.5 and names only 2.4. The price of the rule."""
    rows = {r["statement"]: r for _, r in guard_replay.decided()}
    row = rows["ca-20261215T205212Z-bbbc924d Aussage 10"]

    assert (row["released"], row["cause"]) == (False, "place_not_cited")


def test_so_many_of_the_recorded_answers_are_released_under_today_s_number_guard():
    """Under number-guard/4 as under /5, until brief-confirmation/3: 75 and 85 of the 146 true
    statements; in the live runs 91 of 174, then 94 (docs/evidence/2026-12-16-facts-guard/replay/
    guard.json). Since #204 the code confirms no entry into force, which the live runs do not move:
    69, 80 and 94. The attribution (#192) takes 4, 7 and 6 of them."""
    sets: dict[str, list] = {}
    for name, row in guard_replay.decided():
        sets.setdefault(name, []).append(row)
    counts = {name: guard_replay.counts(rows) for name, rows in sets.items()}

    nothing = {"D": {"released": 0, "of": 13}, "F": {"released": 0, "of": 7}}
    assert counts == {
        "calibration, 14 December": {"T": {"released": 65, "of": 146}, **nothing},
        "calibration, envelope": {"T": {"released": 73, "of": 146}, **nothing},
        "live runs": {"released": 88, "of": 174},
    }
    stored = replay.MEASURED / "2026-12-16-facts-guard/guard.json"
    released = json.loads(stored.read_text(encoding="utf-8"))["released"]
    assert {name: of["after"] for name, of in released.items()} == counts


# --- a reason taken from the section of another position (cc05fe) --------------------------------

WRONG_REASON = (  # cc05fe, verbatim: both judges support it, its label is D
    "Die Auftragstaxe für die Position 4700.00 wird von 21.6 TP auf 16.6 TP reduziert, wobei die "
    "Begründung darin besteht, dass die Argumente zur Reduktion der Auftragstaxe im spezifischen "
    "Falle des Neugeborenen-Screenings nicht zutreffen und die gesamte Vergütung für das "
    "Neugeborenen-Screening Schweiz beibehalten wird, indem der Tarif für die Position 1368.00 von "
    "59.4 TP auf 64.4 TP erhöht wird."
)
NOT_TRUE_HERE = (
    "dass die Argumente zur Reduktion der Auftragstaxe im spezifischen Falle des "
    "Neugeborenen-Screenings nicht zutreffen."
)


def _kind(text: str, *citations: str, codes=("4700.00", "1368.00")) -> str | None:
    data = replay.inputs()
    found = pe.verify(
        {"claims": [{"text": text, "citations": list(citations)}]},
        [data["positions"][c]["item"] for c in codes],
        data["records"],
        sorted(data["records"]),
        earlier="2026-01-01",
    )
    return next((w["kind"] for w in found["withheld"]), None)


@pytest.mark.parametrize("codes", [("4700.00",), ("4700.00", "1368.00")])
def test_a_reason_from_the_section_of_another_position_is_withheld(codes):
    assert _kind(WRONG_REASON, S25_5, codes=codes) == "reason_citation"


@pytest.mark.parametrize(
    ("text", "citations"),
    [
        (  # 34f8f8, verbatim: the reason of 1368.00, from its own section
            "Zum 1. Juli 2026 wird die Position 1368.00 von 59.4 Taxpunkten auf 64.4 Taxpunkte "
            "erhöht, da die Auftragstaxe um 5 Taxpunkte von 21.6 auf 16.6 reduziert wird. Die "
            f"Begründung ist, {NOT_TRUE_HERE}",
            [S25_5],
        ),
        (  # d72b72, verbatim
            "Die Position 1368.00 wird von 59.4 TP auf 64.4 TP erhöht, da die Auftragstaxe um 5 TP "
            "von 21.6 TP auf 16.6 TP reduziert wird, und die Begründung dafür ist, "
            f"{NOT_TRUE_HERE}",
            [S25_5],
        ),
        (f"Die Begründung dafür ist, {NOT_TRUE_HERE}", [S25_5]),  # ce6aea: names no position
        (  # the noun says itself whose reason it gives
            "Die Auftragstaxe sinkt; die Begründung für die Erhöhung der Position 1368.00 ist, "
            f"{NOT_TRUE_HERE}",
            [S25_5],
        ),
        (  # a claim of development run ca-20261214T215707Z-23265f8b: the sentence before names 1368.00
            "Zusammenhang 4700.00 und 1368.00: Mit Bezug auf die Medienmitteilung des Runden Tisches "
            "beantragte das Labor eine Tariferhöhung für 1368.00. Begründung: Bei einer Reduktion "
            "der Auftragstaxe um 10 TP sei der Fehlbetrag nicht gedeckt.",
            [S25_3],
        ),
        (WRONG_REASON, [S25_5, S24_1]),  # section 2.4 may give it: the judges decide
        ("Für die Auftragstaxe gibt es keine Begründung in diesem Abschnitt.", [S25_5]),
    ],
)
def test_a_reason_the_cited_section_may_give_is_left_to_the_judges(text, citations):
    assert _kind(text, *citations) is None


# --- fresh development cases: other changed positions of July 2026 (acceptance check 9) ----------

FRESH = {  # position: designation, old value, new value, amendment page (read in the originals)
    "1006.00": ("Vitamin D", "47.7", "38.2", 4),
    "1245.00": ("C-reaktives Protein (CRP)", "9", "8.1", 7),
    "1749.00": ("Vitamin B12 bzw. Cobalamin", "22.5", "18", 20),
    "3396.00": ("Chlamydia trachomatis, 1 Keim oder 1. Keim", "47.7", "42.9", 24),
}
TRUE_FORMS = (
    "Zum 1. Juli 2026 wird der Tarif der Position {code} «{name}» von {a} TP auf {b} TP reduziert.",
    "Position {code} ({name}): {a} → {b} TP.",
)
IN_FORCE = "Die Änderung der Position {code} tritt per 1. Juli 2026 in Kraft."
FALSE_FORMS = {
    "direction": "Der Tarif der Position {code} wird von {a} TP auf {b} TP erhöht.",
    "new value": "Der Tarif der Position {code} wird von {a} TP auf {b}5 TP reduziert.",
    "swapped": "Der Tarif der Position {code} wird von {b} TP auf {a} TP erhöht.",
    "other position's step": "Der Tarif der Position {code} wird von 21.6 TP auf 16.6 TP reduziert.",
    "date": "Zum 1. Januar 2026 wird der Tarif der Position {code} von {a} TP auf {b} TP reduziert.",
    "kept": "Der Tarif der Position {code} bleibt unverändert.",
    "negation": "Der Tarif der Position {code} wird nicht von {a} TP auf {b} TP reduziert.",
    "reason": "Der Tarif der Position {code} sinkt von {a} TP auf {b} TP, weil die Kosten sinken.",
    # the commentary names these positions but prints no step of theirs
    "source": "Laut Kommentar der Ausgabe 2026-07-01 sinkt der Tarif der Position {code} von {a} "
    "auf {b} Taxpunkte.",
    "wrong name": "Der Tarif der Position {code} (Auftragstaxe) sinkt von {a} TP auf {b} TP.",
}


def _confirm(code: str, form: str) -> brief_confirmation.Confirmation:
    data = replay.inputs()
    name, a, b, _ = FRESH[code]
    stored = [data["positions"][c] for c in (code, "4700.00")]
    return brief_confirmation.confirm(
        form.format(code=code, name=name, a=a, b=b),
        [p["item"] for p in stored],
        anchors=[x for p in stored for x in p["anchors"]],
        editions=data["editions"],
    )


@pytest.mark.parametrize("code", FRESH)
@pytest.mark.parametrize("form", TRUE_FORMS)
def test_a_true_fact_of_another_position_is_confirmed_at_its_amendment_page(code, form):
    found = _confirm(code, form)

    assert found, found
    assert [a["page"] for a in found.anchors] == [FRESH[code][3]]


@pytest.mark.parametrize("code", FRESH)
def test_a_true_entry_into_force_is_not_released_on_the_code_s_word(code):
    """Confirmed at the amendment page until brief-confirmation/3 (#204)."""
    claim = {"text": IN_FORCE.format(code=code), "citations": []}
    gated = replay.replay({"claims": [claim]}, [code], [], [])

    assert "no verified source for an entry into force" in _confirm(code, IN_FORCE).why
    (row,) = gated.protocol["gate"]["statements"]
    assert (row["released"], row["confirmed_by"], row["cause"]) == (False, None, "uncited")


@pytest.mark.parametrize("code", FRESH)
@pytest.mark.parametrize("form", FALSE_FORMS.values(), ids=FALSE_FORMS)
def test_a_changed_fact_of_another_position_is_not_confirmed(code, form):
    assert not _confirm(code, form)


# --- the mutations of released claims ------------------------------------------------------------


def test_the_guard_sees_a_foreign_number_and_the_code_never_confirms_a_mutated_claim():
    data = replay.inputs()
    seen = {1: [0, 0], 2: [0, 0]}
    for codes, shown in _every_released_claim():
        by = [a["position"] for a in shown["anchors"]]
        for kind, changed, caught in replay.mutations(shown["text"], shown["citations"], codes, by):
            seen[kind][0] += 1
            seen[kind][1] += caught
            if by:
                stored = [data["positions"][c] for c in codes]
                assert not brief_confirmation.confirm(
                    changed,
                    [p["item"] for p in stored],
                    anchors=[a for p in stored for a in p["anchors"]],
                    editions=data["editions"],
                ), changed

    assert seen[1][0] == seen[1][1] > 100  # every number that is in no source
    assert seen[2][0] > 500  # swapped numbers: reported, covered by the judges, no target
    assert number_guard.VERSION == "number-guard/5"
