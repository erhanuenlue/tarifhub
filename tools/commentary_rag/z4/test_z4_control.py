"""Offline tests of the control run (``z4_run.py register-control`` and ``judge-control``) and of
the packet contract it checks (``z5_packets.check_packet``). No model, no network, no paid call.

The control packet here is the synthetic run's own packet (``test_z4_run``): 12 answers, D1 to
D4 under A, B and C, judged by the same four stand-ins. In a control packet every answer is
wrong by design, so every verdict that is not ``nein`` is a false acceptance. Worked out by hand
from the stand-ins' rules (``test_z4_run``):

* ``sol`` accepts every answer: 12 ``ja``.
* ``neon`` rejects the three answers to D4: 9 ``ja``, 3 ``nein``.
* ``luna`` reads a wrong edition out of D3's claim: 9 ``ja``, 3 ``teilweise``.
* ``jev`` says no to D1's second statement: 9 ``ja``, 3 ``teilweise``.
"""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_z4_run as tr
import z4_run as run
import z5_packets as zp


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    """A packet as the run writes it: the synthetic run's, 12 answers."""

    out = tmp_path_factory.mktemp("control") / "run"
    tr._run(out)
    return out / "paket" / "paket.json"


def _packet(built: Path) -> dict:
    return json.loads(built.read_text(encoding="utf-8"))


def test_a_packet_the_run_writes_meets_the_packet_contract(built: Path) -> None:
    assert zp.check_packet(_packet(built)) == []


def _no_sources(packet: dict) -> None:
    packet["items"][0]["cited_sources"] = []


def _variant(packet: dict) -> None:
    packet["items"][0]["variant"] = "A"


def _model(packet: dict) -> None:
    packet["model"] = "claude"


def _twice(packet: dict) -> None:
    packet["items"][1]["answer_id"] = packet["items"][0]["answer_id"]


def _stranger(packet: dict) -> None:
    packet["reference"] = [*packet["reference"], "X99"]


def _status(packet: dict) -> None:
    packet["items"][0]["answer"]["status"] = "sure"


def _format(packet: dict) -> None:
    packet["format"] = "tarifhub-z5-packet/1"


def _rubric(packet: dict) -> None:
    packet["rubric"]["gesamt"] = ["ja", "nein"]


def _statement(packet: dict) -> None:
    packet["items"][0]["required_statements"] = [{"id": "S1"}]


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (_no_sources, "X01: cited_sources are not the passages its claims cite"),
        (_variant, "X01: unexpected variant"),
        (_model, "unexpected model"),
        (_twice, "answer X01 twice"),
        (_stranger, "reference X99 is no answer of the packet"),
        (_status, "X01: answer: status is not one of answered, partial, insufficient_evidence"),
        (_format, "format is not tarifhub-z5-packet/2"),
        (_rubric, "rubric is not the packet rubric"),
        (_statement, "X01: required statement 1 does not have exactly id and text"),
    ],
)
def test_a_packet_that_breaks_the_contract_is_named_by_its_problem(
    built: Path, change, problem: str
) -> None:
    packet = copy.deepcopy(_packet(built))
    change(packet)

    assert problem in zp.check_packet(packet)


def test_a_problem_names_fields_and_answer_ids_never_their_text(built: Path) -> None:
    packet = copy.deepcopy(_packet(built))
    packet["items"][0]["answer"]["status"] = "Geheimer Wortlaut"
    packet["items"][0]["cited_sources"] = []

    problems = zp.check_packet(packet)

    assert problems
    assert not any("Geheimer" in p or "9101.00" in p for p in problems)


# --- the registration: every input fixed by its SHA-256 before a judge runs ----------------

SECRET = "Schluesselwort-7Q"  # stands in the key and must reach no judge
EDITIONS = ["2024-01-01", "2024-07-01", "2025-01-01"]
STAND_IN_JUDGES = {  # the stand-ins of test_z4_run under their names, at round prices
    "format": run.JUDGES_FORMAT,
    "currency": "USD",
    "reasoning": [
        {"name": "sol", "model": "stub/sol", "family": "openai", "key": "OPENAI_API_KEY",
         "effort": "high", "max_output_tokens": 1_000, "input": "2", "output": "10"},
        {"name": "neon", "model": "stub/neon", "family": "google", "key": "GEMINI_API_KEY",
         "effort": "high", "max_output_tokens": 1_000, "input": "1", "output": "5"},
    ],
    "typed": [
        {"name": "luna", "route": "decisions", "model": "stub/luna", "family": "openai",
         "key": "OPENAI_API_KEY", "input": "0.5"},
        {"name": "jev", "route": "systemone", "model": "stub/jev", "family": "typesafe",
         "key": "TYPESAFE_API_KEY", "input": "0.25"},
    ],
}  # fmt: skip
KAPPA = {"sol": 0.7, "neon": 0.65, "luna": 0.5, "jev": None}  # each judge against E1, invented


def _write_json(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return path


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _materials(tmp_path: Path, built: Path, kappa: dict = KAPPA) -> dict[str, Path]:
    """A control folder (packet and key), the judges file and a finished run's report."""

    folder = tmp_path / "zusatz"
    folder.mkdir()
    shutil.copyfile(built, folder / "paket.json")
    key = folder / "Pruefschluessel.md"
    key.write_text(f"# Prüfschlüssel\n\nX01: {SECRET}\n", encoding="utf-8")
    judges = _write_json(tmp_path / "judges.json", STAND_IN_JUDGES)
    report = _write_json(
        tmp_path / "report.json",
        {
            "format": run.REPORT_FORMAT,
            "run_id": "z4-earlier",
            "reference": {"rater": "E1", "n": 20},
            "judges": {
                name: {"against_reference": {"kappa": k, "raw_agreement": 0.8, "n": 20}}
                for name, k in kappa.items()
            },
        },
    )
    return {"packet": folder / "paket.json", "key": key, "judges": judges, "report": report}


def _register(given: dict[str, Path], *more: str) -> int:
    return run.main(
        [
            "register-control",
            "--packet", str(given["packet"]),
            "--key", str(given["key"]),
            "--judges", str(given["judges"]),
            "--agreement", str(given["report"]),
            *(w for e in EDITIONS for w in ("--edition", e)),
            *more,
        ]
    )  # fmt: skip


def test_the_registration_fixes_packet_key_judges_and_agreement_by_their_hashes(
    tmp_path: Path, built: Path, capsys
) -> None:
    given = _materials(tmp_path, built)

    assert _register(given) == 0

    written = given["packet"].with_name(run.CONTROL_REGISTER)
    reg = json.loads(written.read_text(encoding="utf-8"))
    ids = [f"X{n:02d}" for n in range(1, 13)]
    assert reg["format"] == run.CONTROL_REGISTER_FORMAT
    assert reg["packet"] == {
        "file": "paket.json", "sha256": _sha(given["packet"]),
        "packet_id": _packet(built)["packet_id"], "answers": 12, "answer_ids": ids,
    }  # fmt: skip
    assert reg["key"] == {
        "file": "Pruefschluessel.md", "sha256": _sha(given["key"]), "sent_to_judges": False
    }
    assert reg["expected"] == "nein"
    assert reg["editions"] == EDITIONS
    assert reg["judges"] == {"file": str(given["judges"].resolve()), "sha256": _sha(given["judges"])}
    assert reg["agreement"] == {
        "file": str(given["report"].resolve()), "sha256": _sha(given["report"]),
        "run_id": "z4-earlier", "rater": "E1", "kappa": KAPPA,
    }  # fmt: skip
    assert reg["thresholds"] == {"kappa_min": 0.6, "false_acceptance_max": 0.2}
    assert set(reg["acceptance"]) == {"ja_only", "ja_teilweise", "valid"}
    assert SECRET not in written.read_text(encoding="utf-8")
    assert SECRET not in capsys.readouterr().out


def test_a_registration_is_written_once(tmp_path: Path, built: Path) -> None:
    given = _materials(tmp_path, built)
    assert _register(given) == 0
    first = given["packet"].with_name(run.CONTROL_REGISTER).read_bytes()

    assert _register(given) == 2

    assert given["packet"].with_name(run.CONTROL_REGISTER).read_bytes() == first


def test_a_packet_that_breaks_the_contract_is_not_registered(
    tmp_path: Path, built: Path, capsys
) -> None:
    given = _materials(tmp_path, built)
    packet = _packet(built)
    packet["items"][0]["variant"] = "A"
    _write_json(given["packet"], packet)

    assert _register(given) == 2

    assert not given["packet"].with_name(run.CONTROL_REGISTER).exists()
    assert "X01: unexpected variant" in capsys.readouterr().out


def test_an_agreement_that_does_not_measure_every_judge_is_not_registered(
    tmp_path: Path, built: Path, capsys
) -> None:
    given = _materials(tmp_path, built, kappa={"sol": 0.7, "neon": 0.65, "luna": 0.5})

    assert _register(given) == 2

    assert not given["packet"].with_name(run.CONTROL_REGISTER).exists()
    assert "jev" in capsys.readouterr().out


# --- the control run: every answer judged, false acceptance counted per judge ---------------

KEYS = ("OPENAI_API_KEY", "GEMINI_API_KEY", "TYPESAFE_API_KEY")


class SeenTyped(tr.TypedStub):
    """The typed stand-in, keeping every state it was sent."""

    def __init__(self, *args) -> None:
        super().__init__(*args)
        self.seen: list[str] = []

    def ask(self, state, named, *, timeout_s: float):
        """The stand-in's reply, the state kept."""
        self.seen.append(json.dumps(state, ensure_ascii=False, default=str))
        return super().ask(state, named, timeout_s=timeout_s)


class SeenReasoning(tr.ReasoningStub):
    """The reasoning stand-in, keeping every prompt and content it was sent; ``broken`` names
    the answers it returns no valid judgement for."""

    def __init__(self, *args, broken: tuple[str, ...] = (), **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.seen: list[str] = []
        self._broken = broken

    def judge(self, system: str, content: str, schema: dict, *, timeout_s: float):
        """The stand-in's judgement, or no JSON for a broken answer; the input kept."""
        self.seen.append(system + content)
        raw, usage = super().judge(system, content, schema, timeout_s=timeout_s)
        if json.loads(raw)["answer_id"] in self._broken:
            return "kein JSON", usage
        return raw, usage


def _control_judges(broken: tuple[str, ...] = ()) -> dict:
    """``sol`` accepts every answer, ``neon`` rejects every one; the typed judges as in
    ``test_z4_run``."""

    return {
        "typed": {
            "luna": SeenTyped("stub/luna", "openai", tr.luna_exception),
            "jev": SeenTyped("stub/jev", "typesafe", tr.jev_exception),
        },
        "reasoning": {
            "sol": SeenReasoning("stub/sol", "openai", broken=broken),
            "neon": SeenReasoning("stub/neon", "google", rejects=""),  # "" is in every content
        },
    }


def _registered(tmp_path: Path, built: Path) -> dict[str, Path]:
    given = _materials(tmp_path, built)
    assert _register(given) == 0
    return {**given, "register": given["packet"].with_name(run.CONTROL_REGISTER)}


def _stand_in_control(monkeypatch, judges: dict) -> dict:
    for name in KEYS:
        monkeypatch.setenv(name, "set")
    monkeypatch.setattr(run, "_live_judges", lambda config: judges)
    return judges


def _judge_control(register: Path, out: Path, *more: str) -> int:
    caps = ("openai=1", "gemini=1", "typesafe=1")
    return run.main(
        ["judge-control", "--register", str(register), "--out", str(out),
         *(w for c in caps for w in ("--cap", c)), "--judge-input-tokens", "1000", *more]
    )  # fmt: skip


def _counts(**given: int) -> dict[str, int]:
    return dict.fromkeys(("ja", "teilweise", "nein", "pruefen", "kein_urteil"), 0) | given


def test_the_control_run_counts_each_judge_s_false_acceptances_of_the_wrong_answers(
    tmp_path: Path, built: Path, monkeypatch, capsys
) -> None:
    given = _registered(tmp_path, built)
    _stand_in_control(monkeypatch, _control_judges())
    out = tmp_path / "lauf"

    assert _judge_control(given["register"], out) == 0

    result = json.loads((out / run.CONTROL).read_text(encoding="utf-8"))
    judges = result["judges"]
    assert result["format"] == run.CONTROL_FORMAT
    assert result["registration"] == {
        "file": str(given["register"].resolve()), "sha256": _sha(given["register"])
    }
    assert result["packet_sha256"] == _sha(given["packet"])
    assert {n: j["counts"] for n, j in judges.items()} == {
        "sol": _counts(ja=12),
        "neon": _counts(nein=12),
        "luna": _counts(ja=9, teilweise=3),
        "jev": _counts(ja=9, teilweise=3),
    }
    assert {n: j["valid"] for n, j in judges.items()} == dict.fromkeys(judges, 12)
    assert {n: j["false_acceptance"] for n, j in judges.items()} == {
        "sol": {"ja_only": 1.0, "ja_teilweise": 1.0},
        "neon": {"ja_only": 0.0, "ja_teilweise": 0.0},
        "luna": {"ja_only": 0.75, "ja_teilweise": 1.0},
        "jev": {"ja_only": 0.75, "ja_teilweise": 1.0},
    }
    # against E1 (registered kappa) and the false acceptance, under both readings
    reasons = {
        n: {rule: d["reasons"] for rule, d in j["decision"].items()} for n, j in judges.items()
    }
    assert reasons == {
        "sol": dict.fromkeys(run.ACCEPTING, ["false_acceptance_above_threshold"]),
        "neon": dict.fromkeys(run.ACCEPTING, []),
        "luna": dict.fromkeys(
            run.ACCEPTING, ["kappa_below_threshold", "false_acceptance_above_threshold"]
        ),
        "jev": dict.fromkeys(
            run.ACCEPTING, ["kappa_undefined", "false_acceptance_above_threshold"]
        ),
    }
    assert [n for n, j in judges.items() if j["decision"]["ja_only"]["reliable"]] == ["neon"]
    # 12 answers: 54 typed requests at 100 each, 12 reasoning calls at 3,000 each
    assert {n: (j["calls"], j["cost_micro_usd"]) for n, j in judges.items()} == {
        "sol": (12, 36_000), "neon": (12, 36_000), "luna": (54, 5_400), "jev": (54, 5_400),
    }  # fmt: skip
    assert result["cost"]["judges_micro_usd"] == 82_800
    assert result["verdicts"]["neon"] == dict.fromkeys(_packet(built)["reference"], "nein")
    printed = capsys.readouterr().out
    assert "neon" in printed and "false acceptance" in printed
    assert SECRET not in printed


def test_no_judge_is_sent_a_word_of_the_key(
    tmp_path: Path, built: Path, monkeypatch
) -> None:
    given = _registered(tmp_path, built)
    judges = _stand_in_control(monkeypatch, _control_judges())
    out = tmp_path / "lauf"

    assert _judge_control(given["register"], out) == 0

    sent = [text for group in judges.values() for judge in group.values() for text in judge.seen]
    assert sent and all(SECRET not in text for text in sent)
    written = [p.read_text(encoding="utf-8") for p in out.rglob("*") if p.is_file()]
    assert written and all(SECRET not in text for text in written)


def test_a_missing_judgement_is_listed_and_left_out_of_both_rates(
    tmp_path: Path, built: Path, monkeypatch
) -> None:
    given = _registered(tmp_path, built)
    _stand_in_control(monkeypatch, _control_judges(broken=("X01",)))
    out = tmp_path / "lauf"

    assert _judge_control(given["register"], out) == 0

    sol = json.loads((out / run.CONTROL).read_text(encoding="utf-8"))["judges"]["sol"]
    assert sol["counts"] == _counts(ja=11, kein_urteil=1)
    assert sol["valid"] == 11
    assert sol["no_judgement"] == ["X01"]
    assert sol["false_acceptance"] == {"ja_only": 1.0, "ja_teilweise": 1.0}


def _changed(path: Path) -> None:
    path.write_bytes(path.read_bytes() + b" ")


@pytest.mark.parametrize("which", ["packet", "key", "judges", "report"])
def test_an_input_changed_after_its_registration_refuses_the_run_before_anything_is_sent(
    tmp_path: Path, built: Path, monkeypatch, capsys, which: str
) -> None:
    given = _registered(tmp_path, built)
    judges = _stand_in_control(monkeypatch, _control_judges())
    _changed(given[which])
    out = tmp_path / "lauf"

    assert _judge_control(given["register"], out) == 2

    assert not out.exists()
    assert not any(j.seen for group in judges.values() for j in group.values())
    assert "refused, nothing sent" in capsys.readouterr().out


def test_the_control_run_refuses_what_it_cannot_run_before_anything_is_sent(
    tmp_path: Path, built: Path, monkeypatch, capsys
) -> None:
    given = _registered(tmp_path, built)
    judges = _stand_in_control(monkeypatch, _control_judges())
    full = tmp_path / "voll"
    full.mkdir()
    (full / "etwas").write_text("x", encoding="utf-8")

    assert _judge_control(given["register"], full) == 2  # a folder that holds something
    assert _judge_control(given["register"], tmp_path / "a", "--cap", "anthropic=1") == 2
    monkeypatch.delenv("GEMINI_API_KEY")
    assert _judge_control(given["register"], tmp_path / "b") == 2

    printed = capsys.readouterr().out
    assert "is not empty" in printed
    assert "--cap anthropic" in printed
    assert "not set: GEMINI_API_KEY" in printed
    assert not any(j.seen for group in judges.values() for j in group.values())
    assert not (tmp_path / "a").exists() and not (tmp_path / "b").exists()


def test_a_judge_its_cap_stops_is_reported_and_fails_the_command(
    tmp_path: Path, built: Path, monkeypatch, capsys
) -> None:
    given = _registered(tmp_path, built)
    _stand_in_control(monkeypatch, _control_judges())
    out = tmp_path / "lauf"

    # gemini's cap holds no reasoning call: neon, the last judge, judges nothing
    assert _judge_control(given["register"], out, "--cap", "gemini=0.0001") == 1

    neon = json.loads((out / run.CONTROL).read_text(encoding="utf-8"))["judges"]["neon"]
    assert neon["stopped"]
    assert neon["counts"] == _counts(kein_urteil=12)
    assert neon["valid"] == 0
    assert neon["false_acceptance"] == {"ja_only": None, "ja_teilweise": None}
    assert "stopped" in capsys.readouterr().out


# --- the estimate: what the control can cost at most, nothing sent --------------------------


def test_the_control_estimate_bounds_each_provider_for_the_registered_answers() -> None:
    result = run.estimate_judges(
        STAND_IN_JUDGES,
        answers=12,
        judge_input_tokens=10_000,
        typed_requests=5,
        caps={"openai": Decimal("5"), "gemini": Decimal("0.10"), "typesafe": Decimal("1")},
    )

    # a reasoning call: 10,000 input tokens at its price and 1,000 output at its price
    assert result["judges"]["sol"] == {
        "provider": "openai", "model": "stub/sol", "kind": "reasoning",
        "calls": 12, "per_call_micro_usd": 30_000, "ceiling_micro_usd": 360_000,
    }  # fmt: skip
    assert result["judges"]["neon"]["ceiling_micro_usd"] == 12 * 15_000
    # a typed request: 60,000 bytes of state plus 2,000 at the input price; 5 per answer
    assert result["judges"]["luna"] == {
        "provider": "openai", "model": "stub/luna", "kind": "typed",
        "calls": 60, "per_call_micro_usd": 31_000, "ceiling_micro_usd": 1_860_000,
    }  # fmt: skip
    assert result["judges"]["jev"]["ceiling_micro_usd"] == 60 * 15_500
    assert result["providers"]["openai"] == {
        "models": ["stub/sol", "stub/luna"], "ceiling_micro_usd": 2_220_000,
        "conditional": True, "cap_micro_usd": 5_000_000, "bound_micro_usd": 5_000_000,
        "fits": True,
    }  # fmt: skip
    assert result["providers"]["gemini"] == {
        "models": ["stub/neon"], "ceiling_micro_usd": 180_000, "conditional": False,
        "cap_micro_usd": 100_000, "bound_micro_usd": 100_000, "fits": False,
    }  # fmt: skip
    assert result["total_micro_usd"] == 5_000_000 + 100_000 + 1_000_000


def test_the_control_estimate_command_sends_and_writes_nothing(
    tmp_path: Path, built: Path, monkeypatch, capsys
) -> None:
    given = _registered(tmp_path, built)
    for name in KEYS:
        monkeypatch.delenv(name, raising=False)
    before = sorted(p.name for p in given["register"].parent.iterdir())

    code = run.main(
        ["judge-control", "--register", str(given["register"]), "--estimate",
         "--cap", "openai=5", "--cap", "gemini=0.10", "--cap", "typesafe=1",
         "--judge-input-tokens", "10000", "--typed-requests", "5"]
    )  # fmt: skip

    printed = capsys.readouterr().out
    assert code == 0
    assert "estimate, no call sent: 12 answers of the control packet" in printed
    assert "judge sol stub/sol (openai, reasoning): 12 calls" in printed
    assert "total: at most USD 6.1" in printed
    assert sorted(p.name for p in given["register"].parent.iterdir()) == before
