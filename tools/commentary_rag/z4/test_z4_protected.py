"""Offline tests of the protected run (``z4_run.py run --protected``): a ``primary`` set over
the evaluation index, with everything that could leak kept off the terminal.

Everything is invented, the split too: an invented split stands where the frozen one is for
each test (``pin_split``), two invented commentaries are indexed under a stand-in e5 model
(``z4_evaluation.build``), and seven invented questions of its test family go to the scripted
generator and the judge stand-ins of the run command's tests. Where a test asks on a curated
2027 family (``curated``), the 2027 manifest, its commentary and its count are invented too.
No real commentary, nothing of the BAG pre-publication, no family of the repository's split,
no question set from ``local/``, no model, no network, no paid call.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_trace
import passage_index as pi
import product_index
import z4_books as zb
import z4_dryrun as dry
import z4_evaluation as ze
import z4_live as zl
import z4_questions as zq
import z4_run as run
import z4_runner as zr
import z5_packets as zp
import z5_typed as zt
from test_passage_index import write_settings
from test_run_question import StandInE5
from test_z4_evaluation import (
    CURATED,
    DEV_FAMILY,
    MIXED,
    MIXED_PAGES,
    PLAIN_PAGES,
    SEALED,
    SEALED_PAGES,
    TEST_FAMILY,
    pin_count,
    pin_material,
    pin_split,
    write_manifest,
    write_split,
)
from test_z4_run import (
    KEYS,
    NOW,
    FixedGenerator,
    ReasoningStub,
    TypedStub,
    _command,
    _record,
)

ASKED = [f"Frage-{n:02d}" for n in range(1, 8)]  # seven questions: 21 answers, a packet's 20
OTHER = "2019-01-01"  # a second edition, so that a judge has two to choose from


def context_script(request: zr.GenRequest) -> zr.GenResponse:
    """One claim that cites the first passage the request shows."""

    shown = dry.passage_ids(str(request.messages[0]["content"]))
    answer = {
        "status": "answered",
        "claims": [{"text": "Die Bewertung der Position wird angepasst.", "citations": shown[:1]}],
        "missing_evidence": [],
    }
    return zr.GenResponse(
        kind="answer",
        text=json.dumps(answer, ensure_ascii=False),
        usage={"output_tokens": 200},
        stop_reason="end_turn",
    )


def first_edition(ask: zt.Ask):
    """The first edition offered, where a typed judge is asked for one."""
    return ask.options[0][0] if ask.metric == "edition" else None


@dataclasses.dataclass
class Protected:
    """A synthetic protected run's files and stand-ins."""

    questions: Path
    record: Path
    index: Path
    out: Path
    generator: FixedGenerator
    seen: dict  # what the command handed to the place that builds the live clients
    private: tuple[str, ...]  # what no output of the command may hold

    def command(self, *more: str, questions: Path | None = None) -> list[str]:
        """The protected run's command line; ``more`` is appended, so it overrides."""
        return [
            "run",
            "--protected", str(questions or self.questions),
            "--index", str(self.index),
            "--out", str(self.out),
            "--effort", "medium",
            "--max-input-tokens", "2000",
            "--max-output-tokens", "500",
            *more,
        ]  # fmt: skip


def _primary_set(family: str, edition: str) -> dict:
    toy = dry.toy_question_set()
    template = toy["questions"][0]
    return {
        **toy,
        "set_id": "z4-protected-test",
        "tier": "primary",
        "author": {
            **toy["author"],
            "kind": "person",
            "saw_material_before": False,
            "works_on_system": False,
        },
        "questions": [
            {
                **template,
                "question_id": qid,
                "family_id": family,
                "question": f"Was gilt laut Kommentar für die Position 9105.00, Punkt {n}?",
                "editions": [edition],
                "sources": [{**template["sources"][0], "edition": edition}],
            }
            for n, qid in enumerate(ASKED, start=1)
        ],
    }


@pytest.fixture
def protected(tmp_path: Path, monkeypatch) -> Protected:
    return _protected(tmp_path, monkeypatch)


@pytest.fixture
def curated(tmp_path: Path, monkeypatch) -> Protected:
    """The protected run's world with a curated 2027 family: the last of the seven questions
    asks on it, and the index was built for that set, so it holds the 2027 commentary."""

    return _protected(tmp_path, monkeypatch, curated=True)


def _protected(tmp_path: Path, monkeypatch, *, curated: bool = False) -> Protected:
    family, edition = TEST_FAMILY, MIXED
    for name in KEYS:
        monkeypatch.setenv(name, "set")
    monkeypatch.setattr(ze, "e5", StandInE5)
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    pin_split(monkeypatch, write_split(corpus / "split.json", edition))
    listed = write_manifest(corpus, {edition: MIXED_PAGES, OTHER: PLAIN_PAGES})
    data = _primary_set(family, edition)
    if curated:
        pin_material(
            monkeypatch, write_manifest(tmp_path / "vorpublikation", {SEALED: SEALED_PAGES})
        )
        pin_count(monkeypatch, tmp_path / "count.json")
        last = data["questions"][-1]
        last.update(
            family_id=CURATED,
            editions=[SEALED],
            sources=[{**last["sources"][0], "edition": SEALED}],
        )
        data.update(
            curated_families=[{"family_id": CURATED, "sections": 1, "codes": 1}],
            curator_rules_sha256=zq.CURATOR_RULES_V2_SHA256,
        )
    folder = tmp_path / "set"
    folder.mkdir()
    questions = folder / "fragen.json"
    questions.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    zq.freeze(questions, folder / "fragen.freeze.json", now=NOW)
    index = ze.open_index(tmp_path / "evaluation.db", StandInE5())
    ze.build(
        index,
        pi.sources_from_manifest(listed),
        split=zq.SPLIT_PATH,
        split_sha256=zq.SPLIT_SHA256,
        frozen_settings=write_settings(
            corpus / "settings.json", product_index.settings(StandInE5()), frozen=True
        ),
        curated=zq.load_frozen(questions, folder / "fragen.freeze.json") if curated else None,
    )
    index.close()
    generator = FixedGenerator(
        context_script, family="claude", prices=(Decimal("3"), Decimal("15"))
    )
    seen: dict = {}

    def live(args, config):
        seen.update(args=args, config=config)
        return generator, {
            "typed": {
                "luna": TypedStub("stub/luna", "openai", first_edition),
                "jev": TypedStub("stub/jev", "typesafe", first_edition),
            },
            "reasoning": {  # named as the judges file names them, as the live judges are
                j["name"]: ReasoningStub(f"stub/{j['name']}", j["family"])
                for j in config["reasoning"]
            },
        }

    monkeypatch.setattr(run, "_live", live)
    return Protected(
        questions=questions,
        record=folder / "fragen.freeze.json",
        index=tmp_path / "evaluation.db",
        out=tmp_path / "run",
        generator=generator,
        seen=seen,
        private=("Frage-", family, edition, OTHER, "9105.00", "9101.00", "Epsilon", "Punkt",
                 "Bewertung", "Beispielanalyse", CURATED, SEALED, "9107.00", "Versiegelter"),
    )  # fmt: skip


def test_the_protected_command_runs_a_primary_set_over_the_evaluation_index(
    protected: Protected, capsys
) -> None:
    code = run.main(protected.command())

    printed = capsys.readouterr().out
    assert code == 0
    summary = json.loads((protected.out / "summary.json").read_text(encoding="utf-8"))
    assert summary["set"]["tier"] == "primary"
    assert summary["matrix"] == {"cells": 21, "outcomes": {"answer": 21}, "stopped": None}
    assert summary["packet"]["answers"] == 21
    assert sorted(summary["judges"]) == ["astra", "carbon", "jev", "luna"]
    pots = {name: ledger["pot_micro_usd"] for name, ledger in summary["cost"]["ledgers"].items()}
    assert pots == {  # the caps Erhan decided, each the pot of its provider's ledger
        zb.LEDGER: 80_000_000,
        zb.judge_ledger("openai"): 120_000_000,
        zb.judge_ledger("gemini"): 45_000_000,
        zb.judge_ledger("typesafe"): 4_500_000,
    }
    # the test family's part is in the snapshot the run read, and reached the generator
    shown = " ".join(str(r.messages[0]["content"]) for r in protected.generator.requests)
    assert "Die Position 9105.00 wird neu aufgenommen" in shown
    assert [word for word in protected.private if word in printed] == []
    assert f"written to {protected.out}" in printed
    # the blind order of the test is not seeded with the synthetic sets' fixed word
    key = json.loads((protected.out / "key.json").read_text(encoding="utf-8"))
    assert len(key["seed"]) == 32 and key["seed"] != "z4-devset"


def test_a_protected_run_of_a_set_that_is_not_primary_is_refused_from_its_record_alone(
    protected: Protected, tmp_path: Path, capsys
) -> None:
    record = _record(tmp_path / "anderes.freeze.json", "dev")
    never_written = tmp_path / "anderes.json"  # the tier decides before the file is opened

    code = run.main(
        protected.command("--freeze-record", str(record), questions=never_written)
    )

    printed = capsys.readouterr().out
    assert code == 2
    assert "refused, nothing sent" in printed and "a dev set" in printed
    assert protected.generator.requests == [] and not protected.out.exists()


def _rewritten(protected: Protected, change, *, record_follows: bool) -> None:
    """The protected set's question file changed after its freeze; with ``record_follows``
    the freeze record's hash is edited to match, as only a record changed by hand can be."""

    data = json.loads(protected.questions.read_text(encoding="utf-8"))
    change(data)
    raw = json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8")
    protected.questions.write_bytes(raw)
    if record_follows:
        record = json.loads(protected.record.read_text(encoding="utf-8"))
        record["questions_sha256"] = hashlib.sha256(raw).hexdigest()
        protected.record.write_text(json.dumps(record), encoding="utf-8")


def test_no_refusal_of_a_protected_set_names_a_question_a_family_or_an_edition(
    protected: Protected, capsys
) -> None:
    dev_family = DEV_FAMILY
    private = (*protected.private, dev_family)

    def reworded(data: dict) -> None:
        data["questions"][0]["question"] += " Nachtrag."

    def moved(data: dict) -> None:  # a family the split does not mark as test
        data["questions"][0]["family_id"] = dev_family

    _rewritten(protected, reworded, record_follows=False)
    assert run.main(protected.command()) == 2
    changed = capsys.readouterr().out
    _rewritten(protected, moved, record_follows=True)
    assert run.main(protected.command()) == 2
    invalid = capsys.readouterr().out

    assert "does not match its freeze record" in changed
    assert "not a primary set of the frozen split" in invalid and "not printed" in invalid
    assert [word for word in private if word in changed + invalid] == []
    assert protected.generator.requests == [] and not protected.out.exists()


def test_an_error_of_a_protected_run_is_printed_by_its_kind_only(
    protected: Protected, monkeypatch, capsys
) -> None:
    def broken(args, config):
        raise RuntimeError("Frage-01: Die Position 9105.00 wird neu aufgenommen")

    monkeypatch.setattr(run, "_live", broken)

    code = run.main(protected.command())

    said = capsys.readouterr()
    assert code == 1
    assert "stopped: RuntimeError" in said.out
    assert [word for word in protected.private if word in said.out + said.err] == []
    # what the error said stays in the local run folder
    assert "9105.00 wird neu aufgenommen" in (protected.out / "error.txt").read_text(
        encoding="utf-8"
    )


def test_a_protected_run_needs_an_index_that_holds_an_evaluation_revision(
    protected: Protected, tmp_path: Path, capsys
) -> None:
    def refusal(index: Path | None) -> str:
        words = protected.command()
        at = words.index("--index")
        words[at : at + 2] = [] if index is None else ["--index", str(index)]
        assert run.main(words) == 2
        return capsys.readouterr().out

    without = tmp_path / "ohne.db"
    ze.open_index(without, StandInE5()).close()  # an index nothing was built into
    missing = tmp_path / "fehlt.db"

    said = [refusal(None), refusal(missing), refusal(without)]

    assert all("refused, nothing sent" in text for text in said)
    assert "--index" in said[0] and "--index" in said[1]
    assert "no evaluation revision" in said[2]
    assert not missing.exists()  # a file that is not there is not created as an empty index
    assert protected.generator.requests == [] and not protected.out.exists()


def _named(config: dict) -> dict:
    return {
        "reasoning": [
            (j["name"], j["model"], j["effort"], j["max_output_tokens"])
            for j in config["reasoning"]
        ],
        "typed": [(j["name"], j["model"]) for j in config["typed"]],
    }


RECORDED_TYPED = [("luna", "openai/gpt-6-luna"), ("jev", "typesafe/jev-1.14.0")]


def test_a_protected_run_takes_the_frontier_judges_unless_another_file_is_given(
    protected: Protected, tmp_path: Path
) -> None:
    run.main(protected.command())
    by_default = _named(protected.seen["config"])
    run.main(protected.command("--out", str(tmp_path / "zwei"), "--judges", str(run.JUDGES)))
    given = _named(protected.seen["config"])
    run.main(_command(tmp_path / "drei"))  # the synthetic set keeps the recorded four
    synthetic = _named(protected.seen["config"])

    assert by_default == {  # Erhan, 10 December 2026: astra at xhigh, both at 32,000 tokens
        "reasoning": [
            ("astra", "openai/gpt-6.2-astra", "xhigh", 32_000),
            ("carbon", "gemini/gemini-4-carbon", "high", 32_000),
        ],
        "typed": RECORDED_TYPED,
    }
    recorded = {
        "reasoning": [
            ("sol", "openai/gpt-6.2-sol", "medium", 8_000),
            ("neon", "gemini/gemini-4-neon", "medium", 8_000),
        ],
        "typed": RECORDED_TYPED,
    }
    assert given == recorded and synthetic == recorded


def test_the_run_command_takes_variant_c_s_extractor_by_the_name_of_its_arm(
    protected: Protected, tmp_path: Path, monkeypatch
) -> None:
    adapter = tmp_path / "adapter"
    adapter.mkdir()
    (adapter / "adapters.safetensors").write_bytes(b"invented weights")
    loaded = []

    def load(model: str, adapter_path: Path | None):  # the mlx-lm boundary
        loaded.append((model, adapter_path))
        return lambda prompt, max_tokens: zl.regex_backend("2024-07-01", "kein Satz")

    monkeypatch.setattr(zl, "load_mlx", load)

    code = run.main(
        protected.command(
            "--extractor", "lora",
            "--extractor-model", "basis/modell",
            "--extractor-adapter", str(adapter),
            "--extractor-max-tokens", "96",
        )  # fmt: skip
    )

    assert code == 0 and loaded == [("basis/modell", adapter)]
    record = json.loads((protected.out / "matrix" / "run.json").read_text(encoding="utf-8"))
    assert record["extractor"].startswith("z3-lora:basis/modell+adapter:")


def test_an_extractor_that_cannot_be_built_refuses_the_run_before_anything_is_sent(
    protected: Protected, monkeypatch, capsys
) -> None:
    def not_installed(model: str, adapter_path: Path | None):
        raise ModuleNotFoundError("No module named 'mlx_lm'", name="mlx_lm")

    monkeypatch.setattr(zl, "load_mlx", not_installed)

    unnamed = run.main(protected.command("--extractor", "lora", "--extractor-max-tokens", "96"))
    first = capsys.readouterr().out
    missing = run.main(protected.command("--extractor", "prompted", "--extractor-max-tokens", "96"))
    second = capsys.readouterr().out

    assert (unnamed, missing) == (2, 2)
    assert "refused, nothing sent" in first and "adapter" in first
    assert "refused, nothing sent" in second and "mlx_lm is not installed" in second
    assert protected.generator.requests == [] and not protected.out.exists()


def test_an_error_inside_a_protected_run_leaves_none_of_its_text_in_the_trace(
    protected: Protected, monkeypatch, capsys
) -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(analyst_trace, "_TRACER", provider.get_tracer("test"))
    monkeypatch.setattr(analyst_trace, "_READY", True)

    def broken(request):
        raise RuntimeError("Frage-01: Die Position 9105.00 wird neu aufgenommen")

    monkeypatch.setattr(protected.generator, "count_input", broken)

    code = run.main(protected.command())

    assert code == 1 and "stopped: RuntimeError" in capsys.readouterr().out
    spans = exporter.get_finished_spans()
    [root] = [s for s in spans if s.parent is None]
    told = " ".join(
        f"{dict(s.attributes)} {[dict(e.attributes) for e in s.events]} {s.status.description}"
        for s in spans
    )
    assert [word for word in protected.private if word in told] == []
    assert root.attributes["tarifhub.error"] == "RuntimeError"  # the kind is kept


def test_the_effort_of_a_run_has_no_default(protected: Protected, capsys) -> None:
    words = protected.command()
    at = words.index("--effort")

    with pytest.raises(SystemExit) as stopped:
        run.main(words[:at] + words[at + 2 :])

    assert stopped.value.code == 2 and "--effort" in capsys.readouterr().err
    with pytest.raises(SystemExit):  # the synthetic sets need it too
        run.main([word for word in _command(protected.out) if word not in ("--effort", "medium")])

    assert protected.generator.requests == [] and not protected.out.exists()


def test_a_file_that_is_no_judges_file_refuses_the_run(
    protected: Protected, tmp_path: Path, capsys
) -> None:
    other = tmp_path / "andere.json"
    other.write_text('{"format": "tarifhub-z5-judges/1", "currency": "USD"}', encoding="utf-8")

    assert run.main(protected.command("--judges", str(other))) == 2

    assert "--judges is not a judges file" in capsys.readouterr().out
    assert protected.generator.requests == [] and not protected.out.exists()


def test_an_error_whose_detail_cannot_be_written_is_still_printed_by_its_kind_only(
    protected: Protected, monkeypatch, capsys
) -> None:
    def broken(args, config):
        raise RuntimeError("Frage-01: Die Position 9105.00 wird neu aufgenommen")

    monkeypatch.setattr(run, "_live", broken)
    write_text = Path.write_text

    def full(self, *args, **kwargs):
        if self.name == "error.txt":
            raise OSError(28, "No space left on device")
        return write_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", full)

    code = run.main(protected.command())

    said = capsys.readouterr()
    assert code == 1
    assert "stopped: RuntimeError" in said.out and "could not be written" in said.out
    assert [word for word in protected.private if word in said.out + said.err] == []


def test_the_books_of_a_protected_run_stay_out_of_the_repository(
    protected: Protected, tmp_path: Path, monkeypatch, capsys
) -> None:
    # a repository of this test: the books name every question, and would lie in its tree
    monkeypatch.setattr(zq, "REPO", tmp_path / "repository")
    published = tmp_path / "repository" / "tools" / "books"

    code = run.main(protected.command("--books", str(published)))

    printed = capsys.readouterr().out
    assert code == 2
    assert "refused, nothing sent" in printed and "--books" in printed
    assert protected.generator.requests == [] and not protected.out.exists()
    assert not published.exists()


def test_a_question_on_an_edition_the_index_holds_no_commentary_of_refuses_the_run(
    protected: Protected, capsys
) -> None:
    absent = "2024-10-01"  # a date of the family's year that no commentary here is filed under

    def asks_elsewhere(data: dict) -> None:
        question = data["questions"][0]
        question["editions"] = [absent]
        question["sources"][0]["edition"] = absent

    _rewritten(protected, asks_elsewhere, record_follows=True)

    code = run.main(protected.command())

    printed = capsys.readouterr().out
    assert code == 2
    assert "refused, nothing sent" in printed and "1 question" in printed
    assert [word for word in (*protected.private, absent) if word in printed] == []
    assert protected.generator.requests == [] and not protected.out.exists()


def test_a_protected_run_answers_a_question_on_a_curated_2027_family(
    curated: Protected, capsys
) -> None:
    code = run.main(curated.command())

    printed = capsys.readouterr().out
    assert code == 0
    summary = json.loads((curated.out / "summary.json").read_text(encoding="utf-8"))
    assert summary["matrix"] == {"cells": 21, "outcomes": {"answer": 21}, "stopped": None}
    # the curated question was ranked over the 2027 commentary, which reached the generator
    shown = " ".join(str(r.messages[0]["content"]) for r in curated.generator.requests)
    assert "Versiegelter Beispieltext." in shown
    assert [word for word in curated.private if word in printed] == []


def test_a_curated_question_is_uncovered_over_an_index_built_without_the_2027_commentary(
    curated: Protected, tmp_path: Path, capsys
) -> None:
    # the same world's index as a build without --protected leaves it: 2027 unread
    plain = ze.open_index(tmp_path / "plain.db", StandInE5())
    ze.build(
        plain,
        pi.sources_from_manifest(tmp_path / "corpus" / "data" / "manifests" / "erfunden.json"),
        split=zq.SPLIT_PATH,
        split_sha256=zq.SPLIT_SHA256,
        frozen_settings=tmp_path / "corpus" / "settings.json",
    )
    plain.close()

    code = run.main(curated.command("--index", str(tmp_path / "plain.db")))

    printed = capsys.readouterr().out
    assert code == 2
    assert "refused, nothing sent" in printed and "1 question" in printed
    assert [word for word in curated.private if word in printed] == []
    assert curated.generator.requests == [] and not curated.out.exists()


def test_a_set_without_a_curated_family_does_not_run_over_an_index_with_the_2027_commentary(
    curated: Protected, capsys
) -> None:
    def asks_on_the_split_only(data: dict) -> None:
        last = data["questions"][-1]
        last.update(
            family_id=TEST_FAMILY,
            editions=[MIXED],
            sources=[{**last["sources"][0], "edition": MIXED}],
        )
        del data["curated_families"], data["curator_rules_sha256"]

    _rewritten(curated, asks_on_the_split_only, record_follows=True)

    code = run.main(curated.command())

    printed = capsys.readouterr().out
    assert code == 2
    assert "refused, nothing sent" in printed and "sealed" in printed
    assert [word for word in curated.private if word in printed] == []
    assert curated.generator.requests == [] and not curated.out.exists()


# The mock dry run of the whole protected path: five invented test families, four questions
# each (the shape of the frozen primary set), every cell answered, four judge stand-ins, an
# invented reference and the report. ``carbon`` rejects the fourth question of every family
# and accepts the rest; ``astra`` accepts every answer; the reference rates as carbon does.
FIVE = [f"F-erfunden-test-{n}" for n in range(1, 6)]
NAMES = ("Alpha", "Beta", "Gamma", "Delta", "Epsilon")
FIVE_PAGES = [
    ["Erfundener Kommentar zu den Änderungen der Beispielliste", "per 1. Juli 2024"],
    *(
        [
            f"2.{n} Position 910{n}.00 Beispielanalyse {name}",
            f"Die Position 910{n}.00 wird von {n},5 auf {n + 1},0 Taxpunkte angehoben.",
            f"Seite {n + 1} von 6",
        ]
        for n, name in enumerate(NAMES, start=1)
    ),
]


def _five_split(path: Path, edition: str) -> Path:
    """An invented split with five test families, one section and page each, and the sealed
    2027 slot."""

    split = {
        "split": "tarifhub-shared-split",
        "version": 1,
        "families": [
            {
                "family_id": family,
                "role": "test",
                "exposure": {"status": "unexposed-per-ledger"},
                "years": [edition[:4]],
                "sections": [f"{edition}|2.{n} Position 910{n}.00 Beispielanalyse {name}"],
                "pages": [f"{edition} p.{n + 1}"],
            }
            for n, (family, name) in enumerate(zip(FIVE, NAMES, strict=True), start=1)
        ],
        "reserved": [{"slot": "sealed-2027"}],
    }
    path.write_text(json.dumps(split), encoding="utf-8")
    return path


def _dry_world(root: Path, monkeypatch) -> Protected:
    """The mock dry run's world: everything the protected command reads, invented."""

    edition = MIXED
    for name in KEYS:
        monkeypatch.setenv(name, "set")
    monkeypatch.setattr(ze, "e5", StandInE5)
    corpus = root / "corpus"
    corpus.mkdir(parents=True)
    pin_split(monkeypatch, _five_split(corpus / "split.json", edition))
    listed = write_manifest(corpus, {edition: FIVE_PAGES, OTHER: PLAIN_PAGES})
    template = _primary_set(FIVE[0], edition)
    data = {
        **template,
        "questions": [
            {
                **template["questions"][0],
                "question_id": f"Frage-{f}-{n}",
                "family_id": family,
                "question": f"Was gilt laut Kommentar für die Position 910{f}.00, Punkt {n}?",
            }
            for f, family in enumerate(FIVE, start=1)
            for n in range(1, 5)
        ],
    }
    folder = root / "set"
    folder.mkdir()
    questions = folder / "fragen.json"
    questions.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    zq.freeze(questions, folder / "fragen.freeze.json", now=NOW)
    index = ze.open_index(root / "evaluation.db", StandInE5())
    ze.build(
        index,
        pi.sources_from_manifest(listed),
        split=zq.SPLIT_PATH,
        split_sha256=zq.SPLIT_SHA256,
        frozen_settings=write_settings(
            corpus / "settings.json", product_index.settings(StandInE5()), frozen=True
        ),
    )
    index.close()
    generator = FixedGenerator(
        context_script, family="claude", prices=(Decimal("3"), Decimal("15"))
    )

    def live(args, config):
        return generator, {
            "typed": {
                "luna": TypedStub("stub/luna", "openai", first_edition),
                "jev": TypedStub("stub/jev", "typesafe", first_edition),
            },
            "reasoning": {
                "astra": ReasoningStub("stub/astra", "openai"),
                "carbon": ReasoningStub("stub/carbon", "google", rejects="Punkt 4"),
            },
        }

    monkeypatch.setattr(run, "_live", live)
    return Protected(
        questions=questions,
        record=folder / "fragen.freeze.json",
        index=root / "evaluation.db",
        out=root / "run",
        generator=generator,
        seen={},
        # whole codes: a run ID (a UTC time and a random suffix) may hold any short digit run
        private=("Frage-", "F-erfunden", edition, OTHER, "Punkt", "Beispielanalyse", *NAMES,
                 *(f"910{n}.00" for n in range(1, 6))),
    )  # fmt: skip


def rate_like_carbon(out: Path, folder: Path) -> tuple[Path, Path, dict]:
    """The invented reference: ``nein`` for the fourth question of a family, ``ja`` else;
    the rating is taken in and registered as the reference person's would be."""

    key = json.loads((out / "key.json").read_text(encoding="utf-8"))
    question = {e["answer_id"]: e["question_id"] for e in key["items"]}
    sample = json.loads((out / "paket" / "paket.json").read_text(encoding="utf-8"))["reference"]
    rated = {aid: "nein" if question[aid].endswith("-4") else "ja" for aid in sample}
    form = out / "paket" / "bewertung-E1.csv"
    first = form.read_text(encoding="utf-8-sig").splitlines()[0]
    form.write_text(
        "\n".join([first, *(f"{aid};gesamt;{label};" for aid, label in rated.items())]) + "\n",
        encoding="utf-8",
    )
    folder.mkdir(parents=True, exist_ok=True)
    packet = out / "paket" / "paket.json"
    rating = zp.write_rating(
        zp.intake(form, packet, rater_id="E1", submitted_at=NOW), folder / "E1.json"
    )
    zp.register(rating, folder / "register.jsonl", packet, now=NOW)
    return rating, folder / "register.jsonl", rated


def test_a_mock_protected_run_is_reported_per_family_and_in_total(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    world = _dry_world(tmp_path, monkeypatch)

    assert run.main(world.command("--seed", "dry-run")) == 0
    rating, register, rated = rate_like_carbon(world.out, tmp_path / "referenz")
    code = run.main(
        ["report", "--out", str(world.out), "--reference", str(rating), "--register",
         str(register)]
    )  # fmt: skip

    printed = capsys.readouterr().out
    assert code == 0
    assert [word for word in world.private if word in printed] == []
    summary = json.loads((world.out / "summary.json").read_text(encoding="utf-8"))
    assert summary["matrix"] == {"cells": 60, "outcomes": {"answer": 60}, "stopped": None}
    assert summary["packet"]["answers"] == 60
    assert not any(word in (world.out / "report.json").read_text(encoding="utf-8")
                   for word in ("F-erfunden", "Frage-"))  # fmt: skip
    families = json.loads((world.out / "families.local.json").read_text(encoding="utf-8"))
    assert sorted(families["families"]) == FIVE
    question_of = {
        e["answer_id"]: e["question_id"]
        for e in json.loads((world.out / "key.json").read_text(encoding="utf-8"))["items"]
    }
    assert len({question_of[aid] for aid in rated}) == 20  # one rated answer per question
    for family in FIVE:
        row = families["families"][family]
        assert row["answers"] == 12  # four questions under A, B and C
        assert row["cells"] == {v: {"answer": 4} for v in ("A", "B", "C")}
        assert row["verdicts"]["carbon"]["ja"] == 9 and row["verdicts"]["carbon"]["nein"] == 3
        assert row["verdicts"]["astra"]["ja"] == 12
        assert row["reference"]["n"] == 4  # each of its four questions once
        assert row["reference"]["judges"]["carbon"]["raw_agreement"] == 1.0
    total = families["total"]
    assert total["answers"] == 60
    assert total["verdicts"]["carbon"]["ja"] == 45 and total["verdicts"]["carbon"]["nein"] == 15
    assert total["reference"]["n"] == 20 and families["reference"] == {"rater": "E1", "n": 20}
    rejected = sum(label == "nein" for label in rated.values())
    accepted = total["reference"]["judges"]["astra"]["false_acceptance"]["accepted_by_judge"]
    assert accepted == rejected  # astra accepts every answer the reference rejects
    table = (world.out / "families.local.md").read_text(encoding="utf-8")
    rows = [line for line in table.splitlines() if line.startswith("| F-erfunden-test-")]
    assert len(rows) == 4 * 5 + 5  # A, B, C and all per family; one row each against E1
