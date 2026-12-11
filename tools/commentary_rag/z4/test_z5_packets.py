"""Offline tests of the Z5 blind packet, the human reference and the evaluation of the judges
against it (``z5_packets``).

The answers come from the Z4 dry run (synthetic world, scripted generator): 2 questions under
A, B and C, so 6 answers. Verdicts are invented toy judgements; nothing real is rated.
"""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_dryrun as dry
import z4_questions as zq
import z5_packets as zp

CREATED = "2026-12-02T12:00:00Z"


@pytest.fixture(scope="module")
def run(tmp_path_factory) -> dict:
    out = tmp_path_factory.mktemp("z4") / "run"
    assert dry.main(["--out", str(out)]) == 0
    frozen = zq.load_frozen(
        out / "questions.json", out / "questions.freeze.json", dry.TOY_FAMILIES
    )
    return {
        "frozen": frozen,
        "answers": zp.read_jsonl(out / "answers.jsonl"),
        "records": zp.read_jsonl(out / "records.jsonl"),
        "passages": dry.toy_snapshot().passages,
    }


def _build(run: dict, seed: str = "toy-seed", **kwargs) -> tuple[dict, dict]:
    return zp.build_packet(
        run["frozen"],
        run["answers"],
        run["records"],
        run["passages"],
        question_ids=("Q1", "Q2"),
        seed=seed,
        created_at=CREATED,
        min_answers=kwargs.pop("min_answers", 6),
        **kwargs,
    )


def _written(run: dict, tmp_path: Path, seed: str = "toy-seed") -> dict:
    packet, key = _build(run, seed)
    return zp.write_packet(
        packet, key, tmp_path / "paket", tmp_path / "key" / "schluessel.json"
    )


def _fill(form: Path, verdicts: dict | None = None) -> None:
    """Fill the reference form: ja everywhere unless ``verdicts`` says otherwise per answer."""

    with form.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter=";"))
    for row in rows:
        row["urteil"] = (verdicts or {}).get(row["answer_id"], "ja")
    with form.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def _reference(paths: dict, tmp_path: Path, verdicts: dict | None = None) -> Path:
    """The filled form taken in, written and registered: the reference file."""

    _fill(paths["form"], verdicts)
    rating = zp.intake(paths["form"], paths["packet"], rater_id="E1", submitted_at=CREATED)
    path = zp.write_rating(rating, tmp_path / "referenz-E1.json")
    zp.register(path, tmp_path / "register.jsonl", paths["packet"], now=CREATED)
    return path


def test_questions_are_selected_round_robin_over_families_with_the_seed() -> None:
    def q(qid: str, family: str) -> zq.Question:
        return zq.Question(
            question_id=qid,
            family_id=family,
            use_case="UC1",
            question="?",
            editions=("2024-07-01",),
            statements=(),
            sources=(),
            open_points=(),
        )

    pool = [
        q("a1", "F1"),
        q("a2", "F1"),
        q("a3", "F1"),
        q("b1", "F2"),
        q("b2", "F2"),
        q("c1", "F3"),
    ]
    picked = zp.select_questions(pool, 4, "seed-1")
    family = {x.question_id: x.family_id for x in pool}
    assert (
        len({family[p] for p in picked[:3]}) == 3
    )  # every family once before any twice
    assert picked == zp.select_questions(pool, 4, "seed-1")
    with pytest.raises(ValueError):
        zp.select_questions(pool, 7, "seed-1")


def test_the_packet_masks_the_variant_and_shows_only_the_answer_and_its_cited_sources(
    run: dict,
) -> None:
    packet, key = _build(run)
    text = json.dumps(packet, ensure_ascii=False)
    assert [i["answer_id"] for i in packet["items"]] == [
        f"X{n:02d}" for n in range(1, 7)
    ]
    for record in run["records"]:
        assert record["run_id"] not in text
        assert all(b not in text for b in record["booking_ids"])
    for leak in (
        "variant",
        "generator",
        dry.MODEL,
        "<extraktor_daten",
        "searches",
        "supplied",
        "seed",
        "toy-seed",
        "latency",
        "cost",
    ):
        assert leak not in text, leak
    answers = {(a["question_id"], a["variant"]): a["answer"] for a in run["answers"]}
    for item, entry in zip(packet["items"], key["items"], strict=True):
        answer = answers[(entry["question_id"], entry["variant"])]
        assert item["answer"] == answer
        cited = sorted({c for claim in answer["claims"] for c in claim["citations"]})
        assert [
            s["passage_key"] for s in item["cited_sources"]
        ] == cited  # cited ones only
        assert all(
            s["text"] == run["passages"][s["passage_key"]]["text"]
            for s in item["cited_sources"]
        )
    assert {(e["question_id"], e["variant"]) for e in key["items"]} == {
        (q, v) for q in ("Q1", "Q2") for v in ("A", "B", "C")
    }
    assert key["seed"] == "toy-seed" and key["generator"]["model"] == dry.MODEL


def test_the_order_follows_the_secret_seed(run: dict) -> None:
    first, key_first = _build(run, "seed-a")
    again, key_again = _build(run, "seed-a")
    other, key_other = _build(run, "seed-b")
    assert zp.render(first) == zp.render(again) and key_first == key_again
    order = [(e["question_id"], e["variant"]) for e in key_first["items"]]
    assert order != [(e["question_id"], e["variant"]) for e in key_other["items"]]
    assert order != sorted(order)


def _primary_shape() -> dict[str, tuple[str, str]]:
    """60 answer IDs in the shape of the primary set: 5 families, 4 questions each, every
    question answered under A, B and C (an invented layout, no real question)."""

    answers, n = {}, 0
    for f in range(1, 6):
        for q in range(1, 5):
            for _ in range(3):
                n += 1
                answers[f"X{n:02d}"] = (f"F{f}", f"F{f}-q{q}")
    return answers


def test_the_reference_sample_is_one_answer_per_question_fixed_by_the_seed() -> None:
    answers = _primary_shape()

    picked = zp.select_reference(answers, zp.REFERENCE_DEFAULT, "seed-a")

    assert zp.REFERENCE_DEFAULT == 20
    assert len(picked) == 20 and picked == sorted(set(picked))
    assert Counter(answers[aid][1] for aid in picked) == dict.fromkeys(
        {question for _, question in answers.values()}, 1
    )  # each of the 20 questions once
    assert Counter(answers[aid][0] for aid in picked) == dict.fromkeys(
        ("F1", "F2", "F3", "F4", "F5"), 4
    )
    assert picked == zp.select_reference(answers, 20, "seed-a")
    assert picked != zp.select_reference(answers, 20, "seed-b")  # which variant: the seed


def test_a_smaller_sample_takes_every_family_in_turn_and_a_larger_one_a_second_answer() -> None:
    answers = _primary_shape()

    seven = zp.select_reference(answers, 7, "seed-a")
    twenty_five = zp.select_reference(answers, 25, "seed-a")

    families = Counter(answers[aid][0] for aid in seven)
    assert sorted(families.values()) == [1, 1, 1, 2, 2]  # all five before any twice
    assert len({answers[aid][1] for aid in seven}) == 7
    per_question = Counter(answers[aid][1] for aid in twenty_five)
    assert sorted(per_question.values()) == [1] * 15 + [2] * 5  # every question before a second
    assert sorted(Counter(answers[aid][0] for aid in twenty_five).values()) == [5] * 5


def test_the_reference_sample_is_six_to_sixty_answers_and_no_more_than_were_given() -> None:
    answers = _primary_shape()

    assert len(zp.select_reference(answers, 60, "seed-a")) == 60
    for size in (5, 61):
        with pytest.raises(ValueError, match="6 to 60"):
            zp.select_reference(answers, size, "seed-a")
    few = dict(list(answers.items())[:7])
    with pytest.raises(ValueError, match="only 7"):
        zp.select_reference(few, 8, "seed-a")


def test_the_form_asks_one_overall_verdict_for_each_reference_answer(
    run: dict, tmp_path: Path
) -> None:
    packet, _ = _build(run)
    assert packet["rubric"] == {
        "statements": ["erfuellt", "teilweise", "nicht_erfuellt"],
        "zitate": ["ja", "teilweise", "nein"],
        "gesamt": ["ja", "teilweise", "nein"],
    }
    assert packet["reference"] == [f"X{n:02d}" for n in range(1, 7)]  # all six answers
    assert all("fields" not in item for item in packet["items"])
    paths = _written(run, tmp_path)
    with paths["form"].open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter=";"))
    assert len(rows) == 6 and {r["urteil"] for r in rows} == {""}
    assert rows[0] == {"answer_id": "X01", "feld": "gesamt", "urteil": "", "bemerkung": ""}


def test_fewer_answers_than_the_minimum_are_refused(run: dict) -> None:
    with pytest.raises(ValueError):
        _build(run, min_answers=20)
    with pytest.raises(ValueError):  # six answers cannot give a reference of seven
        _build(run, reference_size=7)


def test_packet_and_key_are_written_only_where_git_cannot_publish_them(
    run: dict, tmp_path: Path, monkeypatch
) -> None:
    packet, key = _build(run)
    repo = tmp_path / "repo"
    monkeypatch.setattr(zq, "REPO", repo)
    with pytest.raises(zq.NotLocal):
        zp.write_packet(
            packet, key, repo / "tools" / "paket", tmp_path / "k" / "key.json"
        )
    with pytest.raises(zq.NotLocal):
        zp.write_packet(packet, key, tmp_path / "paket", repo / "docs" / "key.json")
    with pytest.raises(ValueError):  # the key never travels with the packet
        zp.write_packet(
            packet, key, tmp_path / "paket", tmp_path / "paket" / "key.json"
        )
    local = repo / "tools" / "commentary_rag" / "local" / "z5"
    paths = zp.write_packet(
        packet, key, local / "paket", local / "key" / "schluessel.json"
    )
    assert {p.name for p in (local / "paket").iterdir()} == {
        "paket.json",
        "paket.md",
        "bewertung-E1.csv",
    }
    stored = json.loads(paths["key"].read_text(encoding="utf-8"))
    assert stored["packet_sha256"] == paths["sha256"]


def test_the_reading_copy_holds_the_reference_answers_only(run: dict) -> None:
    packet, _ = _build(run)
    sample = {**packet, "reference": ["X02", "X05"]}

    text = zp.markdown(sample, "0" * 64)

    assert "## Antwort X02" in text and "## Antwort X05" in text
    assert "## Antwort X01" not in text
    assert "2 Antworten" in text
    assert "richtig" in text and "falsch" in text
    assert "- keine (die Unterlagen" not in text
    unanswerable = [{**item, "required_statements": []} for item in packet["items"]]
    assert "- keine (die Unterlagen" in zp.markdown(
        {**sample, "items": unanswerable}, "0" * 64
    )


def test_intake_and_register_run_as_plain_python_without_the_model_sdk(
    run: dict, tmp_path: Path
) -> None:
    """The reference person's commands need no ``anthropic``: a stand-in package refuses its import."""

    blocker = tmp_path / "no-sdk" / "anthropic"
    blocker.mkdir(parents=True)
    (blocker / "__init__.py").write_text(
        "raise ModuleNotFoundError(\"No module named 'anthropic'\", name='anthropic')\n",
        encoding="utf-8",
    )
    env = {**os.environ, "PYTHONPATH": str(blocker.parent)}

    def python(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-B", *args],
            env=env, capture_output=True, text=True, timeout=120, check=False,
        )

    assert python("-c", "import anthropic").returncode != 0  # the stand-in works
    script = str(Path(zp.__file__))
    helped = python(script, "--help")
    assert helped.returncode == 0, helped.stderr
    paths = _written(run, tmp_path)
    _fill(paths["form"])
    rating = tmp_path / "referenz-E1.json"
    took = python(
        script, "intake", str(paths["form"]), "--packet", str(paths["packet"]),
        "--rater", "E1", "--out", str(rating), "--submitted-at", CREATED,
    )
    assert took.returncode == 0, took.stdout + took.stderr
    assert json.loads(rating.read_text(encoding="utf-8"))["rater_id"] == "E1"
    fixed = python(
        script, "register", str(rating), "--packet", str(paths["packet"]),
        "--register", str(tmp_path / "register-E1.jsonl"),
    )
    assert fixed.returncode == 0, fixed.stdout + fixed.stderr


def test_intake_turns_the_filled_form_into_the_reference_file_and_refuses_gaps(
    run: dict, tmp_path: Path
) -> None:
    paths = _written(run, tmp_path)
    form = paths["form"]
    _fill(form, {"X01": "Falsch", "X02": " Teilweise ", "X03": "correct", "X04": "richtig"})
    rating = zp.intake(form, paths["packet"], rater_id="E1", submitted_at=CREATED)
    assert rating["ratings"][0] == {"answer_id": "X01", "overall": "nein", "note": ""}
    assert [r["overall"] for r in rating["ratings"]] == [
        "nein",
        "teilweise",
        "ja",
        "ja",
        "ja",
        "ja",
    ]
    assert rating["packet_sha256"] == paths["sha256"] and rating["rater_id"] == "E1"

    def refused(edit) -> list[str]:
        with form.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter=";"))
        edit(rows)
        broken = tmp_path / "broken.csv"
        with broken.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["answer_id", "feld", "urteil", "bemerkung"],
                delimiter=";",
            )
            writer.writeheader()
            writer.writerows(rows)
        with pytest.raises(zp.RatingInvalid) as caught:
            zp.intake(broken, paths["packet"], rater_id="E1", submitted_at=CREATED)
        return caught.value.problems

    assert any("missing" in p for p in refused(lambda rows: rows.pop()))
    assert any("twice" in p for p in refused(lambda rows: rows.append(dict(rows[0]))))
    assert any(
        "X01" in p for p in refused(lambda rows: rows[0].update(urteil="vielleicht"))
    )
    assert any(
        "X99" in p for p in refused(lambda rows: rows[0].update(answer_id="X99"))
    )
    assert any("S1" in p for p in refused(lambda rows: rows[0].update(feld="S1")))
    assert any("empty" in p for p in refused(lambda rows: rows[1].update(urteil="")))
    raw = form.read_text(encoding="utf-8-sig").splitlines()
    raw[3] += ";Rest"  # an unquoted delimiter in a remark adds a column
    extra = tmp_path / "extra.csv"
    extra.write_text("\n".join(raw) + "\n", encoding="utf-8")
    with pytest.raises(zp.RatingInvalid) as caught:
        zp.intake(extra, paths["packet"], rater_id="E1", submitted_at=CREATED)
    assert any("columns" in p for p in caught.value.problems)


def test_the_reference_is_fixed_by_hash_before_any_evaluation(
    run: dict, tmp_path: Path
) -> None:
    paths = _written(run, tmp_path)
    reference = _reference(paths, tmp_path)
    entry = zp.read_jsonl(tmp_path / "register.jsonl")[0]
    assert entry["sha256"] == zp.sha256_file(reference)
    judges = {"sol": dict.fromkeys((f"X{n:02d}" for n in range(1, 7)), "ja")}
    reference.write_bytes(reference.read_bytes().replace(b'"ja"', b'"nein"', 1))
    with pytest.raises(zp.RatingChanged):
        zp.register(reference, tmp_path / "register.jsonl", paths["packet"], now=CREATED)
    with pytest.raises(zp.RatingChanged):
        zp.evaluate(paths["packet"], reference, tmp_path / "register.jsonl", judges=judges)


def test_every_judge_is_measured_against_the_one_human_reference(
    run: dict, tmp_path: Path
) -> None:
    paths = _written(run, tmp_path)
    reference = _reference(paths, tmp_path, {"X01": "falsch", "X02": "teilweise"})
    keys = [f"X{n:02d}" for n in range(1, 7)]
    # reference: nein, teilweise, ja, ja, ja, ja
    judges = {
        "sol": dict(zip(keys, ["ja", "teilweise", None, "ja", "ja", "ja"], strict=True)),
        "luna": dict(
            zip(keys, ["nein", "pruefen", "ja", "ja", "ja", "teilweise"], strict=True)
        ),
    }
    scores = {"luna": dict(zip(keys, [0.2, 0.6, 0.9, 0.8, 0.5, 0.7], strict=True))}

    result = zp.evaluate(
        paths["packet"],
        reference,
        tmp_path / "register.jsonl",
        judges=judges,
        scores=scores,
    )

    assert result["reference"]["rater"] == "E1" and result["reference"]["n"] == 6
    assert result["reference"]["labels"]["X01"] == "nein"
    sol, luna = result["judges"]["sol"], result["judges"]["luna"]
    # sol: 4 of 6 equal. Reference: ja 4, teilweise 1, nein 1; sol: ja 4, teilweise 1, no
    # judgement 1. pe = (4x4 + 1x1) / 36 = 17/36; kappa = (24/36 - 17/36) / (19/36) = 7/19.
    assert sol["against_reference"]["raw_agreement"] == pytest.approx(4 / 6)
    assert sol["against_reference"]["kappa"] == pytest.approx(7 / 19)
    assert sol["against_reference"]["no_judgement"] == 1
    # The reference rejected X01 only; sol accepted it: false acceptance 1 of 1.
    assert sol["false_acceptance"]["value"] == 1.0
    assert sol["thresholds"]["reliable"] is False
    assert sol["auroc"] is None  # no probability, no ranking
    # luna: 4 of 6 equal; luna: ja 3, teilweise 1, nein 1, pruefen 1.
    # pe = (4x3 + 1x1 + 1x1) / 36 = 14/36; kappa = (24/36 - 14/36) / (22/36) = 5/11.
    assert luna["against_reference"]["kappa"] == pytest.approx(5 / 11)
    assert luna["false_acceptance"]["value"] == 0.0
    # Correct (ja) answers score 0.9, 0.8, 0.5, 0.7; the others 0.2, 0.6: 7 of 8 pairs in order.
    assert luna["auroc"]["correct_vs_rest"]["value"] == pytest.approx(7 / 8)
    # Not wrong: 0.6, 0.9, 0.8, 0.5, 0.7 against the one wrong answer at 0.2: 5 of 5 pairs.
    assert luna["auroc"]["usable_vs_wrong"]["value"] == pytest.approx(1.0)
    # Between the judges, over the five answers both judged (sol gave none on X03): 2 equal
    # (X04, X05). sol: ja 4, teilweise 1; luna: ja 2, teilweise 1, nein 1, pruefen 1.
    # pe = (ja 4x2 + teilweise 1x1) / 25 = 9/25; kappa = (10/25 - 9/25) / (16/25) = 1/16.
    (pair,) = result["inter_judge"]
    assert pair["judges"] == ["luna", "sol"]
    assert pair["n"] == 5 and pair["without_verdict"] == 1
    assert pair["raw_agreement"] == pytest.approx(2 / 5)
    assert pair["kappa"] == pytest.approx(1 / 16)
    counts = zp.unblind(result, paths["key"])
    assert set(counts) == {"A", "B", "C"}
    assert sum(sum(v["reference"].values()) for v in counts.values()) == 6
    assert sum(v["reference"]["nein"] for v in counts.values()) == 1
    assert sum(v["judges"]["sol"]["kein_urteil"] for v in counts.values()) == 1
    assert sum(v["judges"]["luna"]["pruefen"] for v in counts.values()) == 1
    assert sum(sum(v["judges"]["luna"].values()) for v in counts.values()) == 6


def test_a_judge_that_did_not_cover_every_answer_is_refused(
    run: dict, tmp_path: Path
) -> None:
    paths = _written(run, tmp_path)
    reference = _reference(paths, tmp_path)
    with pytest.raises(ValueError, match="every answer"):
        zp.evaluate(
            paths["packet"],
            reference,
            tmp_path / "register.jsonl",
            judges={"sol": {"X01": "ja"}},
        )


def test_the_command_line_takes_in_and_registers_the_filled_form(
    run: dict, tmp_path: Path
) -> None:
    paths = _written(run, tmp_path)
    with paths["form"].open(encoding="utf-8-sig") as handle:  # an empty form is refused
        assert handle.read().count(";;") > 0
    rating = tmp_path / "ratings" / "referenz-E1.json"
    command = [
        "intake",
        str(paths["form"]),
        "--packet",
        str(paths["packet"]),
        "--rater",
        "E1",
        "--out",
        str(rating),
    ]
    assert zp.main(command) == 2
    _fill(paths["form"])
    assert zp.main(command) == 0
    register = tmp_path / "ratings" / "register.jsonl"
    assert (
        zp.main(
            [
                "register",
                str(rating),
                "--packet",
                str(paths["packet"]),
                "--register",
                str(register),
            ]
        )
        == 0
    )
    entry = zp.read_jsonl(register)[0]
    assert (entry["rater_id"], entry["sha256"]) == ("E1", zp.sha256_file(rating))


def test_the_filled_example_of_the_instruction_sheet_is_a_valid_reference() -> None:
    example = Path(zp.__file__).resolve().parent / "beispiel"
    rating = zp.intake(
        example / "bewertung-E1.csv",
        example / "paket.json",
        rater_id="E1",
        submitted_at="2026-12-08T12:00:00Z",
    )
    stored = json.loads((example / "bewertung-E1.json").read_text(encoding="utf-8"))
    assert rating == stored
    assert [r["overall"] for r in rating["ratings"]] == ["nein", "ja"]


def test_a_form_that_is_not_utf8_is_refused_with_the_fix_named(
    run: dict, tmp_path: Path
) -> None:
    paths = _written(run, tmp_path)
    _fill(paths["form"], {"X01": "nein"})
    with paths["form"].open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter=";"))
    rows[0]["bemerkung"] = "Die Pflichtaussage fehlt völlig."
    legacy = tmp_path / "excel.csv"
    with legacy.open("w", encoding="cp1252", newline="") as handle:  # an older Excel export
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(zp.RatingInvalid) as caught:
        zp.intake(legacy, paths["packet"], rater_id="E1", submitted_at=CREATED)
    assert any("CSV UTF-8" in p for p in caught.value.problems)



def test_two_judges_that_both_gave_no_verdict_do_not_agree() -> None:
    answers = ["X01", "X02", "X03"]
    stopped = dict.fromkeys(answers)  # a judge the pot stopped before its first call

    (pair,) = zp.inter_judge({"neon": stopped, "sol": dict(stopped)}, answers)

    assert pair == {
        "judges": ["neon", "sol"],
        "n": 0,
        "without_verdict": 3,
        "kappa": None,
        "raw_agreement": None,
    }
    (half,) = zp.inter_judge(
        {"neon": {"X01": "ja", "X02": None, "X03": None}, "sol": dict.fromkeys(answers, "ja")},
        answers,
    )
    assert half["n"] == 1 and half["without_verdict"] == 2
    assert half["raw_agreement"] == 1.0 and half["kappa"] is None  # one category only

