"""Offline tests of the Z5 blind rating packets, rating files and evaluation (``z5_packets``).

The answers come from the Z4 dry run (synthetic world, scripted generator): 2 questions under
A, B and C, so 6 answers. Ratings are invented toy judgements; nothing real is rated.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_dryrun as dry
import z4_questions as zq
import z5_agreement as za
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
    """Fill a form: erfuellt / ja everywhere unless ``verdicts`` says otherwise."""

    with form.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter=";"))
    for row in rows:
        default = "erfuellt" if row["feld"].startswith("S") else "ja"
        row["urteil"] = (verdicts or {}).get((row["answer_id"], row["feld"]), default)
    with form.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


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


def test_every_required_statement_has_its_rubric_fields(
    run: dict, tmp_path: Path
) -> None:
    packet, _ = _build(run)
    assert packet["rubric"] == {
        "statements": ["erfuellt", "teilweise", "nicht_erfuellt"],
        "zitate": ["ja", "teilweise", "nein"],
        "gesamt": ["ja", "teilweise", "nein"],
    }
    assert all(item["fields"] == ["S1", "zitate", "gesamt"] for item in packet["items"])
    paths = _written(run, tmp_path)
    with paths["forms"]["R1"].open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter=";"))
    assert len(rows) == 18 and {r["urteil"] for r in rows} == {""}
    assert rows[0] == {"answer_id": "X01", "feld": "S1", "urteil": "", "bemerkung": ""}


def test_fewer_answers_than_the_minimum_are_refused(run: dict) -> None:
    with pytest.raises(ValueError):
        _build(run, min_answers=20)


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
        "bewertung-R1.csv",
        "bewertung-R2.csv",
    }
    stored = json.loads(paths["key"].read_text(encoding="utf-8"))
    assert stored["packet_sha256"] == paths["sha256"]


def test_intake_turns_a_filled_form_into_a_rating_file_and_refuses_gaps(
    run: dict, tmp_path: Path
) -> None:
    paths = _written(run, tmp_path)
    form = paths["forms"]["R1"]
    _fill(form, {("X01", "S1"): "Nicht erfüllt", ("X02", "gesamt"): " Teilweise "})
    rating = zp.intake(form, paths["packet"], rater_id="R1", submitted_at=CREATED)
    first = rating["ratings"][0]
    assert first == {
        "answer_id": "X01",
        "statements": {"S1": "nicht_erfuellt"},
        "citation_support": "ja",
        "overall": "ja",
        "notes": {},
    }
    assert rating["ratings"][1]["overall"] == "teilweise"
    assert rating["packet_sha256"] == paths["sha256"] and rating["rater_id"] == "R1"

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
            zp.intake(broken, paths["packet"], rater_id="R1", submitted_at=CREATED)
        return caught.value.problems

    assert any("missing" in p for p in refused(lambda rows: rows.pop()))
    assert any("twice" in p for p in refused(lambda rows: rows.append(dict(rows[0]))))
    assert any(
        "X01" in p for p in refused(lambda rows: rows[0].update(urteil="vielleicht"))
    )
    assert any(
        "X99" in p for p in refused(lambda rows: rows[0].update(answer_id="X99"))
    )
    assert any("empty" in p for p in refused(lambda rows: rows[1].update(urteil="")))
    raw = form.read_text(encoding="utf-8-sig").splitlines()
    raw[3] += ";Rest"  # an unquoted delimiter in a remark adds a column
    extra = tmp_path / "extra.csv"
    extra.write_text("\n".join(raw) + "\n", encoding="utf-8")
    with pytest.raises(zp.RatingInvalid) as caught:
        zp.intake(extra, paths["packet"], rater_id="R1", submitted_at=CREATED)
    assert any("columns" in p for p in caught.value.problems)


def test_ratings_are_fixed_by_hash_before_any_evaluation(
    run: dict, tmp_path: Path
) -> None:
    paths = _written(run, tmp_path)
    files = {}
    for rater in ("R1", "R2"):
        _fill(paths["forms"][rater])
        rating = zp.intake(
            paths["forms"][rater], paths["packet"], rater_id=rater, submitted_at=CREATED
        )
        files[rater] = zp.write_rating(rating, tmp_path / f"rating-{rater}.json")
        entry = zp.register(
            files[rater], tmp_path / "register.jsonl", paths["packet"], now=CREATED
        )
        assert entry["sha256"] == zp.sha256_file(files[rater])
    files["R1"].write_bytes(files["R1"].read_bytes().replace(b'"ja"', b'"nein"', 1))
    with pytest.raises(zp.RatingChanged):
        zp.register(
            files["R1"], tmp_path / "register.jsonl", paths["packet"], now=CREATED
        )
    with pytest.raises(zp.RatingChanged):
        zp.evaluate(
            paths["packet"], (files["R1"], files["R2"]), tmp_path / "register.jsonl"
        )


def test_evaluation_reports_agreement_and_refuses_a_consensus_without_adjudication(
    run: dict, tmp_path: Path
) -> None:
    paths = _written(run, tmp_path)
    split = {("X01", "gesamt"): "nein", ("X02", "zitate"): "teilweise"}
    files = {}
    for rater, verdicts in (("R1", {}), ("R2", split)):
        _fill(paths["forms"][rater], verdicts)
        rating = zp.intake(
            paths["forms"][rater], paths["packet"], rater_id=rater, submitted_at=CREATED
        )
        files[rater] = zp.write_rating(rating, tmp_path / f"rating-{rater}.json")
        zp.register(
            files[rater], tmp_path / "register.jsonl", paths["packet"], now=CREATED
        )
    pair = (files["R1"], files["R2"])
    agreement = zp.rater_agreement(paths["packet"], pair)
    # Overall: 5 of 6 equal; R1 says ja on all 6 (one category), R2 ja 5 and nein 1:
    # pe = (6x5 + 0x1) / 36 = 5/6, po = 5/6, so kappa = 0.
    assert agreement["gesamt"]["raw_agreement"] == pytest.approx(5 / 6)
    assert agreement["gesamt"]["kappa"] == pytest.approx(0.0, abs=1e-12)
    assert agreement["gesamt"]["disagreements"] == 1
    with pytest.raises(za.Unadjudicated) as missing:
        zp.evaluate(paths["packet"], pair, tmp_path / "register.jsonl")
    assert missing.value.keys == [("X01", "gesamt"), ("X02", "zitate")]
    adjudication = tmp_path / "schiedsspruch.json"
    adjudication.write_text(
        json.dumps(
            {
                "format": zp.ADJUDICATION_FORMAT,
                "packet_sha256": paths["sha256"],
                "adjudicator": "E1",
                "decided_at": CREATED,
                "decisions": [
                    {
                        "answer_id": "X01",
                        "feld": "gesamt",
                        "urteil": "nein",
                        "begruendung": "Pflichtaussage fehlt.",
                    },
                    {
                        "answer_id": "X02",
                        "feld": "zitate",
                        "urteil": "ja",
                        "begruendung": "Zitat stützt die Aussage.",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    judgements = {f"X{n:02d}": {"overall": "ja"} for n in range(1, 7)}
    judgements["X03"] = None  # an invalid judge output: no judgement
    result = zp.evaluate(
        paths["packet"],
        pair,
        tmp_path / "register.jsonl",
        adjudication_path=adjudication,
        judgements=judgements,
    )
    assert result["consensus"]["gesamt"]["X01"] == "nein"
    # The humans rejected X01 only; the judge accepted it: false acceptance 1 / 1.
    assert result["judge"]["false_acceptance"]["value"] == 1.0
    assert result["judge"]["decision"]["reliable"] is False
    counts = zp.unblind(result, paths["key"])
    assert sum(sum(v["gesamt"].values()) for v in counts.values()) == 6
    assert sum(v["gesamt"]["nein"] for v in counts.values()) == 1


def test_the_command_line_takes_in_and_registers_a_filled_form(
    run: dict, tmp_path: Path
) -> None:
    paths = _written(run, tmp_path)
    _fill(paths["forms"]["R2"])
    rating = tmp_path / "ratings" / "rating-R2.json"
    assert (
        zp.main(
            [
                "intake",
                str(paths["forms"]["R2"]),
                "--packet",
                str(paths["packet"]),
                "--rater",
                "R2",
                "--out",
                str(rating),
            ]
        )
        == 0
    )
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
    assert (entry["rater_id"], entry["sha256"]) == ("R2", zp.sha256_file(rating))
    with paths["forms"]["R1"].open(
        encoding="utf-8-sig"
    ) as handle:  # an empty form is refused
        assert handle.read().count(";;") > 0
    assert (
        zp.main(
            [
                "intake",
                str(paths["forms"]["R1"]),
                "--packet",
                str(paths["packet"]),
                "--rater",
                "R1",
                "--out",
                str(tmp_path / "ratings" / "rating-R1.json"),
            ]
        )
        == 2
    )


def test_the_filled_example_of_the_instruction_sheet_is_a_valid_rating() -> None:
    example = Path(zp.__file__).resolve().parent / "beispiel"
    rating = zp.intake(
        example / "bewertung-R2.csv",
        example / "paket.json",
        rater_id="R2",
        submitted_at="2026-12-02T12:00:00Z",
    )
    stored = json.loads((example / "bewertung-R2.json").read_text(encoding="utf-8"))
    assert rating == stored
    assert [r["overall"] for r in rating["ratings"]] == ["nein", "ja"]


def test_a_form_that_is_not_utf8_is_refused_with_the_fix_named(
    run: dict, tmp_path: Path
) -> None:
    paths = _written(run, tmp_path)
    _fill(paths["forms"]["R1"], {("X01", "S1"): "nicht erfüllt"})
    text = paths["forms"]["R1"].read_text(encoding="utf-8-sig")
    legacy = tmp_path / "excel.csv"
    legacy.write_bytes(text.encode("cp1252"))  # what an older Excel export writes
    with pytest.raises(zp.RatingInvalid) as caught:
        zp.intake(legacy, paths["packet"], rater_id="R1", submitted_at=CREATED)
    assert any("CSV UTF-8" in p for p in caught.value.problems)
