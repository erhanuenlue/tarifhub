"""Offline tests of the Z4 question-set contract and its freeze (``z4_questions``).

Every question set here is synthetic: the family IDs are the frozen split's labels (its five
test families, a dev, a train and an excluded family), the texts are invented and say nothing
about those families. Nothing reads a commentary, a model or the network.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_questions as zq

HERE = Path(__file__).resolve().parent

TEST_FAMILIES = [
    "F-107c3a7400b6",
    "F-1e86224079a3",
    "F-96e484aa923f",
    "F-c39d11668e78",
    "F-f55a55111a8b",
]
DEV_FAMILY = "F-8504b30e3477"


def _split() -> dict:
    return json.loads(zq.SPLIT_PATH.read_text(encoding="utf-8"))


def _families_by_role() -> dict[str, list[str]]:
    roles: dict[str, list[str]] = {}
    for family in _split()["families"]:
        roles.setdefault(family["role"], []).append(family["family_id"])
    return roles


ROLES = _families_by_role()
TRAIN_FAMILY = sorted(ROLES["train"])[0]
EXCLUDED_FAMILY = sorted(ROLES["excluded"])[0]


def _year(family_id: str) -> str:
    return next(
        f["years"][0] for f in _split()["families"] if f["family_id"] == family_id
    )


def _question(qid: str, family: str, *, year: str | None = None) -> dict:
    edition = f"{year or _year(family)}-07-01"
    return {
        "question_id": qid,
        "family_id": family,
        "use_case": "UC1",
        "question": f"Was ändert sich laut Kommentar an der Position 9999.0{qid[-1]}?",
        "editions": [edition],
        "required_statements": [
            {
                "statement_id": "S1",
                "text": "Die Bezeichnung wird präzisiert.",
                "sources": ["Q1"],
            }
        ],
        "sources": [
            {
                "source_id": "Q1",
                "edition": edition,
                "page": 3,
                "quote": "Die Bezeichnung wird präzisiert.",
            }
        ],
        "allowed_open_points": ["Der Grund der Änderung ist nicht dokumentiert."],
    }


def _set(tier: str = "primary", questions: list[dict] | None = None, **author) -> dict:
    return {
        "format": zq.FORMAT,
        "set_id": f"toy-{tier}",
        "tier": tier,
        "split_sha256": zq.SPLIT_SHA256,
        "author": {
            "author_id": "K1",
            "kind": "person",
            "saw_material_before": False,
            "works_on_system": False,
            "declared_at": "2026-12-10",
            **author,
        },
        "questions": questions
        if questions is not None
        else [_question("Q1", TEST_FAMILIES[0]), _question("Q2", TEST_FAMILIES[1])],
    }


def _write(tmp_path: Path, data: dict, name: str = "questions.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def _problems(data: dict) -> list[str]:
    with pytest.raises(zq.QuestionSetInvalid) as caught:
        zq.validate(data)
    return caught.value.problems


def test_the_split_and_the_curator_rules_are_the_frozen_files() -> None:
    assert (
        zq.SPLIT_SHA256
        == "01c8f767473fe89994a57cd65c19ab1fe2d69d378b11b4cf52d17f3fc8fa1e7c"
    )
    assert hashlib.sha256(zq.SPLIT_PATH.read_bytes()).hexdigest() == zq.SPLIT_SHA256
    rules = HERE / "CURATOR-RULES.md"
    assert hashlib.sha256(rules.read_bytes()).hexdigest() == zq.CURATOR_RULES_SHA256


def test_a_valid_primary_set_freezes_once_and_loads(tmp_path: Path) -> None:
    path = _write(tmp_path, _set())
    record = zq.freeze(
        path, tmp_path / "questions.freeze.json", now="2026-12-10T09:00:00Z"
    )
    assert record["questions_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert record["split_sha256"] == zq.SPLIT_SHA256
    assert (
        record["tier"] == "primary"
        and record["questions"] == 2
        and record["families"] == 2
    )
    assert record["author"] == {
        "author_id": "K1",
        "kind": "person",
        "saw_material_before": False,
        "works_on_system": False,
        "declared_at": "2026-12-10",
    }
    assert record["exposure"][0] == {
        "question_id": "Q1",
        "family_id": TEST_FAMILIES[0],
        "family_role": "test",
        "family_exposure": "unexposed-per-ledger",
        "use_case": "UC1",
        "shown_to": ["K1"],
    }
    frozen = zq.load_frozen(path, tmp_path / "questions.freeze.json")
    assert [q.question_id for q in frozen.questions] == ["Q1", "Q2"]
    assert frozen.sha256 == record["questions_sha256"]
    # A generator sees the question's ID, text and editions, never what scores the answer.
    assert set(zq.model_view(frozen.questions[0])) == {
        "question_id",
        "question",
        "editions",
    }
    with pytest.raises(FileExistsError):  # the freeze record is written once
        zq.freeze(path, tmp_path / "questions.freeze.json", now="2026-12-11T09:00:00Z")


def test_a_changed_byte_after_the_freeze_refuses_the_set(tmp_path: Path) -> None:
    path = _write(tmp_path, _set())
    zq.freeze(path, tmp_path / "f.json", now="2026-12-10T09:00:00Z")
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(zq.QuestionSetChanged):
        zq.load_frozen(path, tmp_path / "f.json")


def test_primary_questions_come_only_from_test_families() -> None:
    for family in (DEV_FAMILY, TRAIN_FAMILY, EXCLUDED_FAMILY, "F-000000000000"):
        problems = _problems(_set(questions=[_question("Q1", family, year="2024")]))
        assert any("Q1" in p and "family" in p for p in problems), (family, problems)


def test_retrospective_questions_carry_their_exposed_family_and_never_a_test_one(
    tmp_path: Path,
) -> None:
    assert _problems(_set("retrospective", [_question("Q1", TEST_FAMILIES[0])]))
    path = _write(
        tmp_path,
        _set(
            "retrospective",
            [_question("Q1", TRAIN_FAMILY)],
            saw_material_before=True,
            works_on_system=True,
        ),
    )
    record = zq.freeze(path, tmp_path / "f.json", now="2026-12-10T09:00:00Z")
    assert record["exposure"][0]["family_role"] == "train"
    assert record["exposure"][0]["family_exposure"] == "exposed"


def test_a_dev_question_may_use_any_family_but_a_test_one() -> None:
    zq.validate(
        _set(
            "dev",
            [_question("Q1", DEV_FAMILY), _question("Q2", EXCLUDED_FAMILY)],
            works_on_system=True,
        )
    )
    assert _problems(_set("dev", [_question("Q1", TEST_FAMILIES[2])]))


@pytest.mark.parametrize("where", ["question", "statement", "quote", "open_point"])
@pytest.mark.parametrize("code", ["4700.00", "1368.00"])
def test_the_demo_positions_are_refused(where: str, code: str) -> None:
    question = _question("Q1", TEST_FAMILIES[0])
    if where == "question":
        question["question"] = f"Was gilt für {code}?"
    elif where == "statement":
        question["required_statements"][0]["text"] = f"Die Position {code} sinkt."
    elif where == "quote":
        question["sources"][0]["quote"] = f"Position {code}"
    else:
        question["allowed_open_points"] = [f"Warum {code}?"]
    for tier in ("primary", "retrospective"):
        q = copy.deepcopy(question)
        if tier == "retrospective":
            q["family_id"] = TRAIN_FAMILY
            q["editions"] = [f"{_year(TRAIN_FAMILY)}-07-01"]
            q["sources"][0]["edition"] = q["editions"][0]
        assert any("demo position" in p for p in _problems(_set(tier, [q]))), (
            tier,
            where,
        )


@pytest.mark.parametrize(
    "attestation",
    [
        {"kind": "model"},
        {"saw_material_before": True},
        {"works_on_system": True},
        {"author_id": ""},
    ],
)
def test_a_primary_set_needs_an_independent_person_as_author(attestation: dict) -> None:
    assert any("author" in p for p in _problems(_set(**attestation)))


def test_statements_need_sources_from_the_question_s_editions() -> None:
    def broken(change) -> list[str]:
        question = _question("Q1", TEST_FAMILIES[0])
        change(question)
        return _problems(_set(questions=[question]))

    assert broken(lambda q: q["required_statements"][0].update(sources=["Q9"]))
    assert broken(lambda q: q["required_statements"][0].update(sources=[]))
    assert broken(lambda q: q.update(required_statements=[]))
    assert broken(lambda q: q["sources"][0].update(edition="2019-07-01"))
    assert broken(lambda q: q["sources"][0].update(quote=" "))
    assert broken(lambda q: q.update(use_case="UC9"))
    assert broken(
        lambda q: q.update(editions=["2027-01-01"])
    )  # 2027 only in a curated family
    assert broken(
        lambda q: q["required_statements"].append(dict(q["required_statements"][0]))
    )  # duplicate statement ID
    assert broken(lambda q: q.update(extra="field"))
    duplicate = _set(
        questions=[_question("Q1", TEST_FAMILIES[0]), _question("Q1", TEST_FAMILIES[1])]
    )
    assert any("Q1" in p for p in _problems(duplicate))


def test_primary_evidence_lies_in_the_family_s_own_years() -> None:
    question = _question("Q1", TEST_FAMILIES[0])
    other = "2026-01-01"  # an exposed year, not the family's
    question["editions"].append(other)
    question["sources"][0]["edition"] = other
    assert any("year" in p for p in _problems(_set(questions=[question])))


def test_a_curated_2027_family_needs_the_frozen_curator_rules(tmp_path: Path) -> None:
    question = _question("Q1", "C27-01", year="2027")
    data = _set(questions=[question])
    assert any(
        "curator" in p for p in _problems(data)
    )  # no rules hash, no family listed
    data["curator_rules_sha256"] = "0" * 64
    data["curated_families"] = [{"family_id": "C27-01", "sections": 2, "codes": 3}]
    assert any("curator" in p for p in _problems(data))
    data["curator_rules_sha256"] = zq.CURATOR_RULES_SHA256
    path = _write(tmp_path, data)
    record = zq.freeze(path, tmp_path / "f.json", now="2026-12-10T09:00:00Z")
    assert record["exposure"][0]["family_role"] == "test"
    assert record["exposure"][0]["family_exposure"] == "unexposed-curated-2027"
    assert record["curator_rules_sha256"] == zq.CURATOR_RULES_SHA256


def test_a_set_on_another_split_is_refused() -> None:
    data = _set()
    data["split_sha256"] = "f" * 64
    assert any("split" in p for p in _problems(data))


def test_the_command_line_validates_and_freezes_a_set_once(
    tmp_path: Path, capsys
) -> None:
    path = _write(tmp_path, _set())
    assert zq.main(["validate", str(path)]) == 0
    assert zq.main(["freeze", str(path)]) == 0
    record = json.loads(
        (tmp_path / "questions.freeze.json").read_text(encoding="utf-8")
    )
    assert record["questions_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert record["questions_sha256"] in capsys.readouterr().out
    broken = _write(
        tmp_path, _set(questions=[_question("Q1", DEV_FAMILY)]), "broken.json"
    )
    assert zq.main(["freeze", str(broken)]) == 2  # refused, with the problems printed
    assert "Q1" in capsys.readouterr().out
    assert not (tmp_path / "broken.freeze.json").exists()


def test_a_primary_set_is_never_checked_against_a_synthetic_family_table() -> None:
    synthetic = {
        f: {"role": "test", "exposure": "unexposed-per-ledger", "years": ("2024",)}
        for f in TEST_FAMILIES
    }
    with pytest.raises(zq.QuestionSetInvalid) as caught:
        zq.validate(_set(), families=synthetic)
    assert any("synthetic" in p for p in caught.value.problems)


def _drafted(**changes) -> dict:
    """A primary set the system's author released after a model drafted it."""

    data = _set(saw_material_before=True, works_on_system=True)
    data["authorship"] = {
        "mode": "ai_drafted_author_released",
        "drafted_by": "claude-opus-5-5",
        "drafted_at": "2026-12-09",
        "released_at": "2026-12-10",
        **changes,
    }
    return data


def test_an_ai_drafted_set_its_author_released_is_a_primary_set_and_is_recorded_so(
    tmp_path: Path,
) -> None:
    data = _drafted()
    path = _write(tmp_path, data)

    record = zq.freeze(path, tmp_path / "freeze.json", now="2026-12-10T09:00:00+00:00")

    assert record["authorship"] == {
        "mode": "ai_drafted_author_released",
        "label": "KI-gestützt entworfen, vom Autor geprüft und freigegeben",
        "drafted_by": "claude-opus-5-5",
        "drafted_at": "2026-12-09",
        "reviewed_by": "K1",
        "released_at": "2026-12-10",
    }
    assert record["author"]["works_on_system"] is True
    assert {tuple(e["shown_to"]) for e in record["exposure"]} == {
        ("K1", "claude-opus-5-5")
    }
    assert zq.load_frozen(path, tmp_path / "freeze.json").tier == "primary"


@pytest.mark.parametrize(
    "changes",
    [
        {"mode": "ai_written"},
        {"drafted_by": ""},
        {"drafted_at": "9 December"},
        {"released_at": "2026-12-08"},  # released before it was drafted
        {"reviewer": "K2"},
    ],
)
def test_an_incomplete_authorship_declaration_is_refused(changes: dict) -> None:
    assert any("authorship" in p for p in _problems(_drafted(**changes)))


def test_an_ai_drafted_set_is_released_by_a_person_never_by_a_model() -> None:
    data = _drafted()
    data["author"]["kind"] = "model"

    assert any("released by a person" in p for p in _problems(data))


def test_a_declared_ai_drafted_set_needs_a_person_in_every_tier() -> None:
    plain = _set("dev", [_question("Q1", TRAIN_FAMILY)], kind="model")
    zq.validate(plain)  # without the declaration a dev set may have a model as its author

    declared = copy.deepcopy(plain)
    declared["authorship"] = _drafted()["authorship"]

    assert any("released by a person" in p for p in _problems(declared))


def _unanswerable(qid: str = "Q9") -> dict:
    """A question the commentary does not answer: the expected answer is an abstention."""

    question = _question(qid, TEST_FAMILIES[0])
    question.update(abstention_expected=True, required_statements=[], sources=[])
    return question


def test_a_question_the_material_does_not_answer_expects_an_abstention() -> None:
    answerable, unanswerable = zq.validate(
        _set(questions=[_question("Q1", TEST_FAMILIES[0]), _unanswerable()])
    )

    assert (answerable.abstention_expected, unanswerable.abstention_expected) == (
        False,
        True,
    )
    assert unanswerable.statements == () and unanswerable.sources == ()


def test_an_expected_abstention_carries_no_required_statement_and_no_source() -> None:
    question = _question("Q1", TEST_FAMILIES[0])
    question["abstention_expected"] = True

    assert any("abstention" in p for p in _problems(_set(questions=[question])))


def test_abstention_expected_is_true_or_false() -> None:
    question = _unanswerable()
    question["abstention_expected"] = "ja"

    assert any("abstention" in p for p in _problems(_set(questions=[question])))
