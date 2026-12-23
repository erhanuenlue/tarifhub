"""Offline tests for the V1/V2 comparison: the frozen rule, its ties, the diagnostics, the freeze."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extractor_v2_decision as dec

FAMILIES = {("s1", "1"): "F1", ("s1", "2"): "F1", ("s2", "3"): "F2", ("s3", "4"): "F3"}


def arm(found: int, f1: float, valid: int = 11, keys: tuple = (), n: int = 20) -> dict:
    return {
        "gefunden": found,
        "eintraege": n,
        "beleg_f1": f1,
        "gueltig": valid,
        "schluessel": set(keys),
    }


def verdict(v1: list[dict], v2: list[dict]) -> str:
    return dec.decide(v1, v2, FAMILIES)["urteil"]


TWO = (("s1", "1"), ("s2", "3"))


def test_better_needs_every_condition() -> None:
    v1 = [arm(2, 0.10), arm(0, 0.0), arm(1, 0.0)]
    v2 = [arm(5, 0.30, keys=TWO), arm(3, 0.2, keys=TWO), arm(4, 0.2, keys=TWO)]
    assert verdict(v1, v2) == "besser"
    # one seed that does not gain
    assert verdict(v1, [arm(2, 0.30), *v2[1:]]) == "nicht entscheidbar"
    assert verdict(v1, [v2[0], arm(3, 0.0, keys=TWO), v2[2]]) == "nicht entscheidbar"
    # fewer valid answers than the V1 seed of the same number
    fewer = [arm(5, 0.30, valid=10, keys=TWO), *v2[1:]]
    assert verdict(v1, fewer) == "nicht entscheidbar"
    # every additional entry from one family
    one = (("s1", "1"), ("s1", "2"))
    narrow = [arm(5, 0.30, keys=one), arm(3, 0.2, keys=one), arm(4, 0.2, keys=one)]
    assert verdict(v1, narrow) == "nicht entscheidbar"


def test_an_entry_the_v1_seed_found_too_is_not_additional() -> None:
    v1 = [arm(1, 0.0, keys=(("s2", "3"),))] * 3
    v2 = [arm(5, 0.3, keys=(("s1", "1"), ("s2", "3")))] * 3
    result = dec.decide(v1, v2, FAMILIES)
    assert result["familien_der_zusaetzlichen"] == ["F1"]
    assert result["urteil"] == "nicht entscheidbar"


def test_a_mean_of_exactly_five_points_counts() -> None:
    v1 = [arm(0, 0.0)] * 3
    v2 = [arm(1, 0.05, keys=TWO)] * 3  # 1 of 20 is 0.05
    assert verdict(v1, v2) == "besser"
    below = [arm(1, 0.05 - 1e-9, keys=TWO)] * 3
    assert verdict(v1, below) == "nicht entscheidbar"


def test_not_better_when_one_mean_is_zero_or_below() -> None:
    v1 = [arm(2, 0.1), arm(0, 0.0), arm(1, 0.0)]
    # found entries: +1, -1, 0
    assert verdict(v1, [arm(3, 0.4), arm(0, 0.4), arm(0, 0.4)]) == "nicht besser"
    # the F1 differences 0.1, 0.2 and -0.3 sum to 0 up to float noise
    level = [arm(5, 0.2), arm(5, 0.2), arm(5, -0.3)]
    assert verdict(v1, level) == "nicht besser"
    assert verdict(v1, v1) == "nicht besser"


def test_three_seeds_on_one_reference_are_required() -> None:
    with pytest.raises(ValueError, match="three"):
        dec.decide([arm(1, 0.1)] * 2, [arm(1, 0.1)] * 3, FAMILIES)
    with pytest.raises(ValueError, match="reference"):
        dec.decide([arm(1, 0.1, n=17)] * 3, [arm(1, 0.1)] * 3, FAMILIES)


@pytest.mark.parametrize(
    ("v1", "v2", "whole", "learned"),
    [
        ([0.1, 0.1, 0.1], [0.8, 0.8, 0.8], 0.7, True),
        ([0.1, 0.1, 0.1], [0.7, 0.7, 0.7], 0.7, False),  # level with the whole sentence
        ([0.1, 0.1, 0.1], [0.9, 0.9, 0.1], 0.5, False),  # one seed does not gain
        ([0.7, 0.7, 0.7], [0.75, 0.75, 0.75], 0.5, True),  # exactly 0.05
        ([0.7, 0.7, 0.7], [0.74, 0.74, 0.74], 0.5, False),
    ],
)
def test_the_rule_of_the_span_diagnostic(
    v1: list, v2: list, whole: float, learned: bool
) -> None:
    assert dec.spans_learned(v1, v2, whole)["gelernt"] is learned


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0,107]", (0, 107)),
        (" 3, 9 ],", (3, 9)),
        ("0,108]", None),  # past the end of the sentence
        ("9,9]", None),
        ("9", None),
        ("null", None),
    ],
)
def test_written_offsets_are_read_like_the_contract(
    text: str, expected: tuple | None
) -> None:
    assert dec.read_span(text, "x" * 107) == expected


def item(sentence_id: str, sentence: str, gold: list, family: str = "F1") -> dict:
    entries = [
        {
            "position": p,
            "art": ["text"],
            "gueltig_ab": "2022-07-01",
            "tp_alt": None,
            "tp_neu": None,
            "beleg": list(span),
            "begruendung": None,
        }
        for p, span in gold
    ]
    target = json.dumps({"aenderungen": entries}, separators=(",", ":"))
    return {
        "sentence_id": sentence_id,
        "family_id": family,
        "group": f"{family}|2022",
        "edition": "2022-07-01",
        "sentence": sentence,
        "codes": [p for p, _ in gold],
        "primary": True,
        "role": "dev",
        "gold": entries,
        "target": target,
    }


def test_a_prefix_is_the_correct_answer_up_to_the_two_numbers() -> None:
    i = item("s", "Die 1111.11 und 2222.22 gelten.", [("1111.11", (0, 9)), ("2222.22", (12, 31))])
    first, second = dec.span_prefixes(i)
    assert first.endswith('"tp_neu":null,"beleg":[') and "2222.22" not in first
    assert '"beleg":[0,9]' in second and second.endswith('"beleg":[')
    assert i["target"].startswith(first) and i["target"].startswith(second)


def test_the_span_diagnostic_scores_all_entries_and_the_first_ones_apart() -> None:
    i = item("s", "eins zwei drei vier", [("1111.11", (0, 9)), ("2222.22", (0, 9))])
    answers = [
        {"sentence_id": "s", "index": 0, "text": "0,19]"},
        {"sentence_id": "s", "index": 1, "text": "0,9]"},
    ]
    scored = dec.score_spans([i], answers)
    assert scored["n"] == 2 and scored["n_erste"] == 1
    assert scored["f1_erste"] == pytest.approx(2 * 2 / 6)
    assert scored["f1"] == pytest.approx((2 / 3 + 1) / 2)
    controls = dec.span_controls([i])
    assert controls["ganzer_satz"]["f1"] == pytest.approx(2 / 3)


def test_the_found_entries_are_also_scored_with_the_controls() -> None:
    i = item("s", "eins zwei drei vier", [("1111.11", (0, 9)), ("2222.22", (0, 9))])
    record = dict(i["gold"][0]) | {"beleg": [0, 9]}
    answers = {
        "s": {"text": json.dumps({"aenderungen": [record]}), "finish_reason": "stop"}
    }
    facts = dec.arm_facts([i], dec.predictions([i], answers))
    assert facts["gefunden"] == 1 and facts["eintraege"] == 2
    assert facts["beleg_f1"] == pytest.approx(0.5)
    assert facts["beleg_f1_ganzer_satz"] == pytest.approx((2 / 3) / 2)


def test_training_answers_count_sentences_with_a_record() -> None:
    i = item("s", "Die 1111.11 gilt.", [("1111.11", (0, 9))])
    j = item("t", "Die 2222.22 gilt.", [("2222.22", (0, 9))])
    answers = {
        "s": {"text": i["target"], "finish_reason": "stop"},
        "t": {"text": '{"aenderungen":[]}', "finish_reason": "stop"},
    }
    assert dec.training_facts([i, j], answers) == {
        "saetze": 2,
        "mit_eintrag": 1,
        "ziele_mit_eintrag": 2,
        "gefunden": 1,
        "eintraege": 2,
        "ungueltig": 0,
    }


def test_the_freeze_holds() -> None:
    """Fails when the script, the rules, the marks, the ledger or a frozen file changes."""

    record = dec.verify_freeze()
    assert set(dec.FROZEN) <= set(record["files"])
    assert record["rule"] == dec.RULE and record["span_rule"] == dec.SPAN_RULE
    assert record["frozen_at"].endswith("Z")


def test_a_changed_file_is_refused(tmp_path: Path) -> None:
    record = json.loads(dec.FREEZE_FILE.read_text(encoding="utf-8"))
    record["files"]["extractor_v2_marks.json"] = "0" * 64
    changed = tmp_path / "freeze.json"
    changed.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(dec.FreezeMismatch, match="marks"):
        dec.verify_freeze(changed)


@pytest.mark.parametrize("name", ["counts.json", "dev.jsonl", "train.jsonl"])
def test_every_pinned_dataset_file_is_checked(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = {n: b"" for n in ("counts.json", "dev.jsonl", "train.jsonl")}
    pins = {n: hashlib.sha256(data).hexdigest() for n, data in files.items()}
    monkeypatch.setitem(dec.DATA_SHA256, "v2", pins)
    for n, data in files.items():
        (tmp_path / n).write_bytes(data)
    assert dec.load_data(tmp_path, "v2", "dev") == []
    (tmp_path / name).write_bytes(b"\n")
    with pytest.raises(dec.FreezeMismatch, match=name):
        dec.load_data(tmp_path, "v2", "dev")


def test_the_run_checks_both_datasets_before_its_first_step(tmp_path: Path) -> None:
    for version in dec.VERSIONS:
        (tmp_path / f"data-{version}").mkdir()
        (tmp_path / f"data-{version}" / "counts.json").write_text("{}", "utf-8")
    script = Path(dec.__file__).parent / dec.RUN_SCRIPT
    done = subprocess.run(
        ["bash", str(script), str(tmp_path)], capture_output=True, text=True, check=False
    )
    assert done.returncode != 0
    assert "counts.json is not the frozen v1 file" in done.stderr
    assert sorted(p.name for p in tmp_path.iterdir()) == ["data-v1", "data-v2"]


@pytest.mark.parametrize("name", ["dev.jsonl", "train.jsonl"])
def test_a_sound_v1_does_not_cover_for_v2(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The check before the runs, on invented datasets: V1 as pinned, one file of V2 changed."""

    files = ("counts.json", "dev.jsonl", "train.jsonl")
    pins = dict.fromkeys(files, hashlib.sha256(b"").hexdigest())
    folders = {v: tmp_path / f"data-{v}" for v in dec.VERSIONS}
    for version, folder in folders.items():
        folder.mkdir()
        for file in files:
            (folder / file).write_bytes(b"")
        monkeypatch.setitem(dec.DATA_SHA256, version, pins)
    record = json.loads(dec.FREEZE_FILE.read_text(encoding="utf-8"))
    freeze = tmp_path / "freeze.json"
    freeze.write_text(json.dumps(record | {"data": dec.DATA_SHA256}), encoding="utf-8")
    verify = dec.verify_freeze
    monkeypatch.setattr(dec, "verify_freeze", lambda: verify(freeze))
    call = [a for v, folder in folders.items() for a in (f"--{v}", str(folder))]
    assert dec.main(call) == 0
    (folders["v2"] / name).write_bytes(b"\n")
    with pytest.raises(dec.FreezeMismatch, match=f"{name} is not the frozen v2 file"):
        dec.main(call)


def test_the_frozen_order_of_the_run_starts_with_the_check() -> None:
    text = (Path(dec.__file__).parent / dec.RUN_SCRIPT).read_text(encoding="utf-8")
    assert text.index("extractor_v2_decision.py") < text.index("\nstep base-generate")
    assert dec.RUN_SCRIPT in dec.verify_freeze()["files"]


@pytest.mark.parametrize("name", ["counts.json", "dev.jsonl", "train.jsonl"])
def test_a_changed_dataset_pin_is_refused(name: str, tmp_path: Path) -> None:
    record = json.loads(dec.FREEZE_FILE.read_text(encoding="utf-8"))
    record["data"]["v2"][name] = "0" * 64
    changed = tmp_path / "freeze.json"
    changed.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(dec.FreezeMismatch, match="data"):
        dec.verify_freeze(changed)
