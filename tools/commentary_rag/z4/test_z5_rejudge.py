"""Offline tests of the re-measurement (``z5_rejudge``) on an invented December: the packet of the
mock dry run, copied to 60 and 20 answers with a marker in every text, judged by a stand-in through
the real ``run_judge``, so that ledger and judgements are what December's code writes. The invented
verdicts are laid out to give the published figures. No model, no network, no paid call.
"""

from __future__ import annotations

import copy
import json
import logging
import shutil
import subprocess
import sys
import warnings
from collections import Counter
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_books as zb
import z4_dryrun as dry
import z4_questions as zq
import z5_agreement as za
import z5_judge as zj
import z5_packets as zp
import z5_reasoning as zre
import z5_rejudge as rj

MARKS = ("Marke-Frage", "Marke-Antwort", "Marke-Stelle", "Marke-Begruendung")
JA, TEILS, NEIN = zp.VERDICT_CODES
IDS = [f"X{n:02d}" for n in range(1, 61)]
E1, NEW, CONTROL = IDS[:20], IDS[20:40], [f"X{n}" for n in range(61, 81)]
SIXTY = [*E1, *NEW, *CONTROL]
AUTHOR = dict(zip([*E1, *NEW], [JA] * 16 + [TEILS] * 4 + [JA] * 13 + [TEILS] * 2 + [NEIN] * 5))
SPECIALIST = dict(zip([*E1, *NEW, *CONTROL], (
    [JA] * 10 + [NEIN] * 4 + [TEILS, NEIN] + [TEILS] * 4
    + [JA] * 11 + [TEILS] * 4 + [NEIN] * 5
    + [NEIN] * 20)))  # fmt: skip
DECEMBER = {
    **dict.fromkeys(IDS, JA),
    **dict.fromkeys(["X16", "X18", "X19", "X20"], TEILS),
    **dict.fromkeys(CONTROL, NEIN),
    **dict.fromkeys(CONTROL[:2], TEILS),
}
VERSION = "1.112.2"


class Model:
    """Stands in for ``litellm.completion``: a verdict per answer, or what ``odd`` holds for the
    n-th call about it: an exception to raise, or changes to the reply."""

    def __init__(self, model: str, verdicts: dict, odd: dict | None = None) -> None:
        self.model, self.verdicts, self.odd = model, verdicts, odd or {}
        self.asked: list[str] = []
        self.efforts: set = set()

    def __call__(self, **request):
        """Answer as LiteLLM's ``ModelResponse`` does, and say the reply aloud wherever it can."""
        schema = request["response_format"]["json_schema"]["schema"]
        (aid,) = schema["properties"]["answer_id"]["enum"]
        probe = "erfundenen Kommentar" in request["messages"][1]["content"]
        name = "probe" if probe else aid
        self.asked.append(name)
        self.efforts.add((request["reasoning_effort"], request["max_completion_tokens"]))
        change = self.odd.get((name, self.asked.count(name)), {})
        if isinstance(change, BaseException):
            raise change
        text = json.dumps(
            {
                "answer_id": aid,
                "rationale": MARKS[3],
                "statements": dict.fromkeys(
                    schema["properties"]["statements"]["required"], "erfuellt"
                ),
                "citation_support": JA,
                "overall": JA if probe else self.verdicts[aid],
            }
        )
        print(text)
        print(text, file=sys.stderr)
        warnings.warn(text, stacklevel=1)
        logging.getLogger("LiteLLM").error(text)
        reply = SimpleNamespace(
            id="r",
            model=change.get("model", self.model),
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=change.get("text", text)),
                    finish_reason=change.get("finish", "stop"),
                )
            ],
            usage=SimpleNamespace(prompt_tokens=1_000, completion_tokens=400),
        )
        reply._hidden_params = {"response_cost": 0.024}
        return reply


class Down(Exception):
    """A provider's error as LiteLLM raises it, quoting the request in its message."""

    def __init__(self, status: int | None) -> None:
        super().__init__(" ".join(MARKS))
        self.status_code = status


class Slow(Down):
    """Another class of the same kind."""


def _items(ids: list[str], toy: list[dict]) -> list[dict]:
    items = []
    for n, aid in enumerate(ids):
        item = copy.deepcopy(toy[n % len(toy)])
        item["answer_id"] = aid
        item["question"] += f" {MARKS[0]} {aid}"
        item["answer"]["claims"][0]["text"] += f" {MARKS[1]} {aid}"
        for source in item["cited_sources"]:
            source["text"] += f" {MARKS[2]}"
        items.append(item)
    return items


def _sheet(verdicts: list[str]) -> str:
    rows = [{"antwort": n, "urteil": v} for n, v in enumerate(verdicts, start=1)]
    return "Ergebnis, bitte so zurückschicken:\n" + json.dumps({"urteile": rows}) + "\n"


@pytest.fixture(scope="module")
def december(tmp_path_factory) -> Path:
    """The invented December: packets, ledgers, judgements, reference, sheets and reports."""

    base = tmp_path_factory.mktemp("z5rejudge")
    assert dry.main(["--out", str(base / "dry")]) == 0
    frozen = zq.load_frozen(
        base / "dry" / "questions.json", base / "dry" / "questions.freeze.json", dry.TOY_FAMILIES
    )
    toy, _ = zp.build_packet(
        frozen,
        zp.read_jsonl(base / "dry" / "answers.jsonl"),
        zp.read_jsonl(base / "dry" / "records.jsonl"),
        dry.toy_snapshot().passages,
        question_ids=("Q1", "Q2"),
        seed="toy-seed",
        created_at="2026-12-08T12:00:00Z",
        min_answers=6,
    )
    runs = base / "world" / "z4-runs"
    for name, ids, reference in (("primary", IDS, E1), ("zusatz", CONTROL, [])):
        folder = runs / name
        folder.mkdir(parents=True)
        packet = {**toy, "reference": reference, "items": _items(ids, toy["items"])}
        (folder / "paket.json").write_bytes(zp.render(packet))
        judge = zre.ReasoningJudge(
            Model("gpt-6.2-astra", DECEMBER), model=rj.OLD, family="openai", input_usd="8",
            output_usd="40", effort="xhigh", max_output_tokens=32_000,
        )  # fmt: skip
        with rj.silenced():
            done = zj.run_judge(
                folder / "paket.json",
                judge,
                generator_family="claude",
                books=zb.Books(
                    zb.judge_ledger("openai"), limit_usd=Decimal("120"), folder=folder / "books"
                ),
                run_id="december",
            )
        (folder / "judgements.json").write_bytes(
            zp.render({"r1": {"typed": {}, "reasoning": {"astra": done}}, "r2": None})
        )
    run, control, sheets = runs / "primary", runs / "zusatz", base / "world" / "sheets"
    sheets.mkdir()
    digest = zp.sha256_file(run / "paket.json")
    ratings = [{"answer_id": aid, "overall": AUTHOR[aid], "note": MARKS[1]} for aid in E1]
    rating = {"format": zp.RATING_FORMAT, "packet_sha256": digest, "rater_id": "E1",
              "submitted_at": "t", "form_sha256": "0", "ratings": ratings}  # fmt: skip
    (run / "referenz-E1.json").write_bytes(zp.render(rating))
    zp.register(run / "referenz-E1.json", run / "register-E1.jsonl", run / "paket.json", now="t")
    kappa = za.cohen_kappa([DECEMBER[a] for a in E1], [AUTHOR[a] for a in E1])
    (run / "report.json").write_text(
        json.dumps({"judges": {"astra": {"against_reference": {"kappa": kappa}}}})
    )
    (control / "kontrolle.json").write_text(
        json.dumps({"judges": {"astra": {"counts": {JA: 0, TEILS: 2, NEIN: 18}}}})
    )
    later = [aid for pair in zip(CONTROL, NEW, strict=True) for aid in pair]
    (sheets / "auswahl.json").write_text(
        json.dumps({"fachperson": {"frueher": E1, "danach": later}, "autor": {"antworten": NEW},
                    "kontrolle": CONTROL})  # fmt: skip
    )
    (sheets / "autor.txt").write_text(_sheet([AUTHOR[a] for a in NEW]), encoding="utf-8")
    (sheets / "fach.txt").write_text(
        _sheet([SPECIALIST[a] for a in [*E1, *later]]), encoding="utf-8"
    )
    return base / "world"


def _paths(world: Path) -> Path:
    """paths.json over the files as they are now."""

    run, control, sheets = world / "z4-runs/primary", world / "z4-runs/zusatz", world / "sheets"
    files = {
        "packet": run / "paket.json", "control_packet": control / "paket.json",
        "judgements": run / "judgements.json", "control_judgements": control / "judgements.json",
        "ledger": run / "books/z5-judge-ledger-openai.jsonl",
        "control_ledger": control / "books/z5-judge-ledger-openai.jsonl",
        "reference": run / "referenz-E1.json", "register": run / "register-E1.jsonl",
        "report": run / "report.json", "control_result": control / "kontrolle.json",
        "selection": sheets / "auswahl.json", "author_20": sheets / "autor.txt",
        "specialist": sheets / "fach.txt",
    }  # fmt: skip
    listed = {n: {"path": str(p), "sha256": zp.sha256_file(p)} for n, p in files.items()}
    (world / "paths.json").write_text(json.dumps(listed), encoding="utf-8")
    return world / "paths.json"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def paths(december: Path, tmp_path: Path, monkeypatch) -> Path:
    """A copy of the invented December and a repository whose pushed commit holds the rule."""

    world, repo = tmp_path / "world", tmp_path / "repo"
    shutil.copytree(december, world)
    paths = _paths(world)
    rule = repo / "docs/evidence/2026-12-28-judge-remeasure/rule.md"
    rule.parent.mkdir(parents=True)
    rows = [f"| {name} | `{value}` |" for name, value in rj.listed(rj.load(paths)).items()]
    rule.write_text("\n".join(["# Rule", *rows, ""]), encoding="utf-8")
    subprocess.run(["git", "init", "-q", "--bare", str(tmp_path / "hub")], check=True)
    _git(repo, "init", "-q", "-b", "work")
    _git(repo, "config", "user.name", "t")
    _git(repo, "config", "user.email", "t@example.org")
    _git(repo, "remote", "add", "origin", str(tmp_path / "hub"))
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "rule")
    _git(repo, "push", "-q", "origin", "work")
    monkeypatch.setattr(rj, "REPO", repo)
    monkeypatch.setattr(rj, "GITHUB", str(tmp_path / "hub"))
    monkeypatch.setattr(rj, "RUNS", world / "z4-runs")
    return paths


def _new(verdicts: dict | None = None, odd: dict | None = None) -> Model:
    return Model("gpt-6.3-astra", verdicts or DECEMBER, odd)


def _run(paths: Path, number: int, model: Model, version: str = VERSION) -> None:
    with rj.silenced() as say:
        rj.run(paths, number, completion=model, version=version, say=say)


def _count(paths: Path, out: Path) -> tuple[dict, dict]:
    files = rj.count(paths, out)
    return tuple(json.loads(file.read_text(encoding="utf-8")) for file in files)


def _local(paths: Path) -> Path:
    (folder,) = (paths.parent / "z4-runs").glob("judge-remeasure-*")
    return folder


def test_check_finds_the_requests_and_the_published_figures_of_december(paths, capsys) -> None:
    assert rj.main(["check", str(paths)]) == 0

    said = capsys.readouterr().out
    assert "answers: 40 of 40" in said
    assert "control: 20 of 20" in said
    assert "E1, raw agreement and kappa: 0.90, 0.69" in said
    assert "0, 2, 18, 0" in said
    assert "13 of 20, 0.36" in said
    assert "24 of 40, 0.21" in said
    assert f"| system prompt | `{zj.prompt_sha256()}` |" in said
    assert not any(mark in said for mark in MARKS)


def test_only_name_model_and_source_of_the_judge_differ_from_december() -> None:
    judge = rj._judge_config()

    assert (judge["model"], judge["effort"], judge["max_output_tokens"]) == (
        "openai/gpt-6.3-astra", "xhigh", 32_000)  # fmt: skip


def test_another_effort_in_the_judges_file_is_refused(tmp_path, monkeypatch) -> None:
    config = json.loads(rj.JUDGES.read_text(encoding="utf-8"))
    config["reasoning"][0]["effort"] = "high"
    (tmp_path / "judges.json").write_text(json.dumps(config))
    monkeypatch.setattr(rj, "JUDGES", tmp_path / "judges.json")

    with pytest.raises(rj.Refused, match="differs from December in effort"):
        rj._judge_config()


def test_a_changed_file_is_refused_by_its_name(paths, capsys) -> None:
    with (paths.parent / "sheets/fach.txt").open("a") as handle:
        handle.write(MARKS[1])

    assert rj.main(["check", str(paths)]) == 2
    assert capsys.readouterr().out == (
        "refused: the file «specialist» is gone or no longer has its SHA-256\n"
    )


def test_a_request_that_is_not_december_s_is_refused(paths) -> None:
    packet = paths.parent / "z4-runs/zusatz/books/z5-judge-ledger-openai.jsonl"
    lines = packet.read_text().splitlines()
    event = json.loads(lines[1])
    lines[1] = json.dumps({**event, "request_sha256": "0" * 64})
    packet.write_text("\n".join(lines) + "\n")

    with pytest.raises(rj.Refused, match="something other than the model changed"):
        rj.check(rj.load(_paths(paths.parent)))


def test_figures_other_than_december_s_are_refused(paths, monkeypatch) -> None:
    monkeypatch.setitem(rj.DECEMBER, "E1, raw agreement and kappa", "0.90, 0.70")

    with pytest.raises(rj.Refused, match="published figures"):
        rj.check(rj.load(paths))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda repo: (repo / "new.txt").write_text("x"), "the tree is dirty"),
        (lambda repo: _git(repo, "commit", "-q", "--allow-empty", "-m", "later"), "not on GitHub"),
        (lambda repo: next(repo.rglob("rule.md")).unlink(), "0 files .* exactly one"),
        (lambda repo: next(repo.rglob("rule.md")).write_text("# Rule\n"), "does not list"),
        (lambda repo: (_git(repo, "rm", "-q", "--cached", "-r", "docs"),
                       (repo / ".gitignore").write_text("docs/\n"), _git(repo, "add", ".gitignore"),
                       _git(repo, "commit", "-q", "-m", "untracked")), "not in this commit"),
    ],
)  # fmt: skip
def test_no_call_without_a_clean_pushed_commit_that_holds_the_rule(
    paths, change, message
) -> None:
    change(rj.REPO)
    model = _new()

    with pytest.raises(rj.Refused, match=message):
        _run(paths, 1, model)
    assert model.asked == []
    assert not list((paths.parent / "z4-runs").glob("judge-remeasure-*"))


def test_a_commit_only_another_remote_holds_is_not_on_github(paths, tmp_path, monkeypatch) -> None:
    assert rj.GITHUB == str(tmp_path / "hub")  # the fixture's stand-in; ``origin`` is the same
    subprocess.run(["git", "init", "-q", "--bare", str(tmp_path / "github")], check=True)
    monkeypatch.setattr(rj, "GITHUB", str(tmp_path / "github"))
    model = _new()

    with pytest.raises(rj.Refused, match="not on GitHub"):
        _run(paths, 1, model)
    assert model.asked == []


def test_a_packet_changed_after_the_check_is_not_sent(paths) -> None:
    packet = paths.parent / "z4-runs/primary/paket.json"

    class Meddling(Model):
        """Changes the packet while the invented answer is out."""

        def __call__(self, **request):
            """The packet's first question gets another word."""
            packet.write_text(packet.read_text().replace(f"{MARKS[0]} X01", "anders", 1))
            return super().__call__(**request)

    model = Meddling("gpt-6.3-astra", DECEMBER)
    with pytest.raises(rj.Refused, match="not the one that was checked"):
        _run(paths, 1, model)
    assert model.asked == ["probe"]


@pytest.mark.parametrize(
    ("run", "answer", "sent"), [("primary", "X01", 0), ("zusatz", "X61", 40)]
)
def test_a_packet_changed_between_the_check_and_the_first_call_is_not_sent(
    paths, monkeypatch, run, answer, sent
) -> None:
    packet, published = paths.parent / f"z4-runs/{run}/paket.json", rj.published

    def meddling(rule_path) -> str:
        """The packet gets another word while the commit is looked up on GitHub."""
        packet.write_text(packet.read_text().replace(f"{MARKS[0]} {answer}", "anders", 1))
        return published(rule_path)

    monkeypatch.setattr(rj, "published", meddling)
    model = _new()
    with pytest.raises(rj.Refused, match="not the one that was checked"):
        _run(paths, 1, model)
    assert model.asked == ["probe", *SIXTY[:sent]]


def test_a_packet_with_other_bytes_and_the_same_answers_is_not_sent_either(paths, monkeypatch) -> None:
    """The books name a call by the packet's bytes: under other bytes the same request could be sent twice."""

    packet, published = paths.parent / "z4-runs/primary/paket.json", rj.published

    def meddling(rule_path) -> str:
        packet.write_bytes(packet.read_bytes() + b"\n")
        return published(rule_path)

    monkeypatch.setattr(rj, "published", meddling)
    model = _new()
    with pytest.raises(rj.Refused, match="not the one that was checked"):
        _run(paths, 1, model)
    assert model.asked == ["probe"]


def test_the_books_name_every_call_by_the_checked_packet_whatever_happens_to_the_file(paths, monkeypatch) -> None:
    """The packet changes after the last look at it, before the judge's own code reads it again."""

    packet, judged = paths.parent / "z4-runs/primary/paket.json", rj.zj.run_judge
    checked = zp.sha256_file(packet)[:16]

    def meddling(path, *args, **more) -> dict:
        kept = packet.read_bytes()
        packet.write_bytes(kept + b"\n")
        try:
            return judged(path, *args, **more)
        finally:
            packet.write_bytes(kept)

    monkeypatch.setattr(rj.zj, "run_judge", meddling)
    _run(paths, 1, _new())
    booked = {e["cell"].split("/")[0] for e in zb.read(next((_local(paths) / "books").glob("*.jsonl"))) if e["event"] == "reserve" and "/X01/" not in e["cell"]}
    assert checked in booked and len(booked) == 2  # the packet of the 40 and the one of the control


def test_a_second_run_with_a_copy_of_the_path_list_is_refused(paths, monkeypatch) -> None:
    """Both are started at the same moment: the second one begins before the first has its folder."""

    twin, second, opened = paths.with_name("copy.json"), _new(), rj._opened
    shutil.copy(paths, twin)

    def meanwhile(*args) -> Path:
        monkeypatch.setattr(rj, "_opened", opened)
        with pytest.raises(rj.Refused, match="another run is going on"):
            _run(twin, 1, second)
        return opened(*args)

    monkeypatch.setattr(rj, "_opened", meanwhile)
    first = _new()
    _run(paths, 1, first)

    assert (first.asked, second.asked) == (["probe", *SIXTY], [])
    assert _local(paths).is_dir()  # exactly one folder
    _run(twin, 2, second)  # the lock ends with its run
    assert second.asked == SIXTY


def test_another_litellm_and_a_later_pass_first_are_refused(paths) -> None:
    model = _new()

    with pytest.raises(rj.Refused, match="LiteLLM 1.113.0"):
        _run(paths, 1, model, version="1.113.0")
    with pytest.raises(rj.Refused, match="pass 2 comes after pass 1"):
        _run(paths, 2, model)
    assert model.asked == []


def test_three_passes_give_the_known_figures_and_no_text(paths, tmp_path, capsys) -> None:
    all_ja = {**DECEMBER, **dict.fromkeys(E1, JA)}
    exact = {**DECEMBER, **AUTHOR, **dict.fromkeys(CONTROL[:5], TEILS)}
    first = _new()
    _run(paths, 1, first)
    _run(paths, 2, _new(all_ja))
    _run(paths, 3, _new(exact))
    results, specialist = _count(paths, tmp_path / "out")

    assert first.asked == ["probe", *SIXTY]
    assert first.efforts == {("xhigh", 32_000)}
    one, two, three = results["passes"]
    assert [round(p["e1"]["kappa"], 4) for p in (one, two, three)] == [0.6875, 0.0, 1.0]
    assert one["e1"]["table"] == [[15, 1, 0], [1, 3, 0], [0, 0, 0]]
    assert one["new_20"]["table"] == [[13, 0, 0], [2, 0, 0], [5, 0, 0]]
    assert one["all_40"]["table"] == [[28, 1, 0], [3, 3, 0], [5, 0, 0]]
    assert one["author_nein"] == {"answers": 5, JA: 5, TEILS: 0, NEIN: 0}
    assert three["author_nein"] == {"answers": 5, JA: 0, TEILS: 0, NEIN: 5}
    assert three["control"]["false_acceptance"] == {"ja_only": 0.0, "ja_teilweise": 0.25}
    assert [p["meets_thresholds"] for p in (one, two, three)] == [
        {"ja_only": True, "ja_teilweise": True, "both": True},
        {"ja_only": False, "ja_teilweise": False, "both": False},
        {"ja_only": True, "ja_teilweise": False, "both": False},
    ]
    assert results["meets_both_thresholds"] == {"passes": 1, "of": 3}
    same = sum(DECEMBER[a] == all_ja[a] == exact[a] for a in SIXTY)
    assert results["same_verdict_in_every_pass"] == {"answers": same, "of": 60}
    assert results["pass_1_like_december"] == {"answers": 60, "of": 60}
    assert {k: v for k, v in results["december"].items() if k in one} == {
        k: v for k, v in one.items() if k in results["december"]
    }
    assert results["same_requests_as_december"] == {"answers": 40, "control": 20}
    assert results["books"]["calls"] == 181
    assert results["books"]["booked_micro_usd"] == 181 * 24_000
    assert one["calls"]["models_returned"] == {"gpt-6.3-astra": 60}
    assert (specialist["passes"][0]["e1"]["same"], specialist["passes"][0]["all_40"]["same"]) == (
        13, 24)  # fmt: skip
    assert specialist["passes"][0] == {"pass": 1, **{
        k: v for k, v in specialist["december"].items() if k != "model"}}  # fmt: skip
    assert "specialist" not in json.dumps(results)

    before = [f.read_bytes() for f in sorted((tmp_path / "out").iterdir())]
    _count(paths, tmp_path / "out")
    assert [f.read_bytes() for f in sorted((tmp_path / "out").iterdir())] == before
    said = capsys.readouterr()
    public = said.out + said.err + b"".join(before).decode("utf-8")
    assert not any(mark in public for mark in MARKS)
    assert not any(f"X{n:02d}" in public for n in range(1, 100))
    # the raw replies are kept, in the local folder alone
    assert MARKS[3] in (_local(paths) / "pass-1.jsonl").read_text(encoding="utf-8")

    with pytest.raises(rj.Refused, match="pass 1 is complete: no pass is run twice"):
        _run(paths, 1, _new())
    # the same files at another place do not start the measurement afresh
    moved = paths.parent / "elsewhere/run"
    moved.mkdir(parents=True)
    shutil.copy(paths.parent / "z4-runs/primary/judgements.json", moved)
    listed = json.loads(paths.read_text())
    listed["judgements"]["path"] = str(moved / "judgements.json")
    paths.write_text(json.dumps(listed))
    with pytest.raises(rj.Refused, match="pass 1 is complete: no pass is run twice"):
        _run(paths, 1, _new())


def test_a_call_without_a_reply_is_made_once_more_and_an_unusable_reply_is_not(
    paths, tmp_path, capsys
) -> None:
    odd = {
        ("X03", 1): Down(503),
        ("X05", 1): Down(None),  # a connection that broke has no status
        ("X05", 2): Slow(429),
        ("X07", 1): {"finish": "length"},
        ("X61", 1): {"model": "gpt-6.2-astra"},
        ("X63", 1): {"text": "{}"},
        ("X64", 1): {"finish": "content_filter", "text": None},
        ("X65", 1): Down(400),
    }
    model = _new(odd=odd)
    _run(paths, 1, model)
    for number in (2, 3):  # X07 has no judgement in any pass: that is no verdict they share
        _run(paths, number, _new(odd={("X07", 1): {"finish": "length"}}))
    results, specialist = _count(paths, tmp_path / "out")

    assert model.asked == ["probe", *SIXTY, "X03", "X05"]
    one = results["passes"][0]
    assert one["calls"]["technical_failures"] == [
        {"class": "Down", "repeated": "judged", "repeated_class": None},
        {"class": "Down", "repeated": "failed", "repeated_class": "Slow"},
    ]  # fmt: skip
    assert one["calls"]["unusable"] == {
        "Down": 1, "another model": 1, "cut": 1, "invalid": 1, "refused": 1,
    }  # fmt: skip
    # X05 and X07: a disagreement each on E1; four of the control: outside its denominator
    assert (one["e1"]["same"], one["e1"]["no_judgement"]) == (16, 2)
    assert one["e1"]["no_judgement_by_row"] == [2, 0, 0]
    assert one["control"]["valid"] == 16
    assert one["control"]["no_judgement"] == 4
    assert one["control"]["false_acceptance"]["ja_teilweise"] == 1 / 16
    assert specialist["passes"][0]["e1"]["no_judgement"] == 2
    assert results["same_verdict_in_every_pass"]["answers"] == 54
    assert results["pass_1_like_december"]["answers"] == 54
    said = capsys.readouterr()
    assert not any(mark in said.out + said.err for mark in MARKS)


def test_three_calls_in_a_row_without_a_reply_stop_and_the_pass_goes_on_later(paths) -> None:
    model = _new(odd={(aid, 1): Down(500) for aid in ("X04", "X05", "X06")})
    with pytest.raises(rj.Refused, match="3 technical failures in a row"):
        _run(paths, 1, model)
    assert model.asked == ["probe", *SIXTY[:6]]
    with pytest.raises(rj.Refused, match="pass 1 is not complete"):
        _run(paths, 2, model)

    later = _new()
    _run(paths, 1, later)

    assert later.asked == [*SIXTY[6:], "X04", "X05", "X06"]
    rows = zp.read_jsonl(_local(paths) / "pass-1.jsonl")
    assert Counter(row["outcome"] for row in rows) == {"judged": 60, "failed": 3}


def test_a_rejected_request_is_no_technical_failure_and_does_not_stop(paths) -> None:
    model = _new(odd={("X04", 1): Down(500), ("X05", 1): Down(400), ("X06", 1): Down(503)})

    _run(paths, 1, model)

    assert model.asked == ["probe", *SIXTY, "X04", "X06"]


@pytest.mark.parametrize("lost", ["replies", "pass-1"])
@pytest.mark.parametrize("change", [{}, {"finish": "length"}])
def test_a_reply_that_arrived_is_never_asked_again(paths, tmp_path, monkeypatch, lost, change) -> None:
    """The process ends right after the reply was kept, before or after the books settled it."""

    keep, outcome = rj._keep, "unusable" if change else "judged"

    def ends(folder, name, row) -> None:
        about = row["cell"].split("/")[1] if name == "replies" else row.get("answer_id")
        if name == "replies":
            keep(folder, name, row)
        if (name, about) == (lost, "X02"):
            raise KeyboardInterrupt
        if name != "replies":
            keep(folder, name, row)

    with monkeypatch.context() as patched, pytest.raises(KeyboardInterrupt):
        patched.setattr(rj, "_keep", ends)
        _run(paths, 1, _new(odd={("X02", 1): change}))

    later = _new()
    _run(paths, 1, later)

    assert later.asked == SIXTY[2:]
    (row,) = [r for r in zp.read_jsonl(_local(paths) / "pass-1.jsonl") if r["answer_id"] == "X02"]
    assert row["outcome"] == outcome
    assert row["call"]["cost_micro_usd"] > 0
    _run(paths, 2, _new())
    _run(paths, 3, _new())
    one = _count(paths, tmp_path / "out")[0]["passes"][0]
    assert (one["calls"]["calls"], one["calls"]["replies"]) == (60, 60)
    assert one["e1"]["no_judgement"] == (outcome == "unusable")


def _ends_at(monkeypatch, file: str, answer: str) -> None:
    """The process ends at the row about this answer: with it in ``replies``, before it in a pass."""

    keep = rj._keep

    def ends(folder, name, row) -> None:
        about = row["cell"].split("/")[1] if name == "replies" else row["answer_id"]
        if name == file == "replies":
            keep(folder, name, row)
        if (name, about) == (file, answer):
            raise KeyboardInterrupt
        if name != "replies" or file != "replies":
            keep(folder, name, row)

    monkeypatch.setattr(rj, "_keep", ends)


@pytest.mark.parametrize("file", ["replies", "pass-1"])
@pytest.mark.parametrize("status", [400, 422])
def test_a_rejected_request_is_never_asked_again(paths, monkeypatch, file, status) -> None:
    """The process ends right after the rejection, before or after the books settled it."""

    with monkeypatch.context() as patched, pytest.raises(KeyboardInterrupt):
        _ends_at(patched, file, "X02")
        _run(paths, 1, _new(odd={("X02", 1): Down(status)}))

    later = _new()
    _run(paths, 1, later)

    assert later.asked == SIXTY[2:]
    (row,) = [r for r in zp.read_jsonl(_local(paths) / "pass-1.jsonl") if r["answer_id"] == "X02"]
    assert (row["outcome"], row["reason"], row["judgement"]) == ("unusable", "Down", None)
    assert row["failure"] == {"class": "Down", "status": status, "technical": False}
    assert row["call"]["cost_micro_usd"] > 0
    kept = (_local(paths) / "replies.jsonl").read_text(encoding="utf-8")
    assert kept.count('"failure"') == 1  # by its class: the message quotes the request
    assert MARKS[0] not in kept


def test_a_rejected_invented_answer_is_not_sent_again(paths, monkeypatch) -> None:
    with monkeypatch.context() as patched, pytest.raises(KeyboardInterrupt):
        _ends_at(patched, "probe", "X01")
        _run(paths, 1, _new(odd={("probe", 1): Down(400)}))

    later = _new()
    with pytest.raises(rj.Refused, match="none of the 60 was sent"):
        _run(paths, 1, later)
    with pytest.raises(rj.Refused, match="the measurement ended there"):
        _run(paths, 1, later)
    assert later.asked == []


def test_a_technical_failure_keeps_its_class_when_the_process_ends(paths, monkeypatch) -> None:
    with monkeypatch.context() as patched, pytest.raises(KeyboardInterrupt):
        _ends_at(patched, "pass-1", "X02")
        _run(paths, 1, _new(odd={("X02", 1): Down(429)}))

    later = _new()
    _run(paths, 1, later)

    assert later.asked == [*SIXTY[2:], "X02"]
    failed = [r for r in zp.read_jsonl(_local(paths) / "pass-1.jsonl") if r["outcome"] == "failed"]
    assert [(row["reason"], row["failure"]["status"]) for row in failed] == [("Down", 429)]


def test_a_call_cut_off_with_its_process_is_a_technical_failure(paths) -> None:
    with pytest.raises(KeyboardInterrupt):
        _run(paths, 1, _new(odd={("X02", 1): KeyboardInterrupt()}))

    later = _new()
    _run(paths, 1, later)

    assert later.asked == [*SIXTY[2:], "X02"]
    failed = [r for r in zp.read_jsonl(_local(paths) / "pass-1.jsonl") if r["outcome"] == "failed"]
    assert [row["reason"] for row in failed] == ["Interrupted"]


@pytest.mark.parametrize("odd", [Down(400), {"model": "gpt-6.3-luna"}])
def test_nothing_of_the_60_is_sent_when_the_invented_answer_is_not_judged(paths, odd) -> None:
    model = _new(odd={("probe", 1): odd})

    with pytest.raises(rj.Refused, match="none of the 60 was sent"):
        _run(paths, 1, model)
    assert model.asked == ["probe"]
    with pytest.raises(rj.Refused, match="the measurement ended there"):
        _run(paths, 1, model)
    assert model.asked == ["probe"]


def test_an_invented_answer_without_a_reply_is_sent_again(paths) -> None:
    model = _new(odd={("probe", 1): Down(503)})

    with pytest.raises(rj.Refused, match="none of the 60 was sent"):
        _run(paths, 1, model)
    _run(paths, 1, model)

    assert model.asked == ["probe", "probe", *SIXTY]


def test_a_rule_changed_after_the_first_pass_is_refused(paths, tmp_path) -> None:
    _run(paths, 1, _new())
    rule = next(rj.REPO.rglob("rule.md"))
    rule.write_text(rule.read_text() + "One more sentence.\n")
    _git(rj.REPO, "commit", "-q", "-am", "changed")
    _git(rj.REPO, "push", "-q", "origin", "work")

    with pytest.raises(rj.Refused, match="not the one this run began under"):
        _run(paths, 2, _new())
    with pytest.raises(rj.Refused, match="not the one this run began under"):
        rj.count(paths, tmp_path / "out")


def test_count_needs_three_complete_passes(paths, tmp_path) -> None:
    with pytest.raises(rj.Refused, match="no pass has run"):
        rj.count(paths, tmp_path / "out")
    _run(paths, 1, _new())
    with pytest.raises(rj.Refused, match="pass 2 is not complete"):
        rj.count(paths, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def _three_passes(paths: Path) -> Path:
    for number in rj.PASSES:
        _run(paths, number, _new())
    return _local(paths)


def test_a_pass_without_one_measured_time_is_counted(paths, tmp_path) -> None:
    folder = _three_passes(paths)
    before, _ = _count(paths, tmp_path / "out")
    rows = zp.read_jsonl(folder / "pass-2.jsonl")
    for row in rows:
        row["call"]["latency_s"] = None  # as for a call whose process ended before its row
    (folder / "pass-2.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))

    after, _ = _count(paths, tmp_path / "out")

    assert after["passes"][1]["calls"].pop("seconds") == dict.fromkeys(("median", "max", "sum"))
    assert set(before["passes"][1]["calls"].pop("seconds")) == {"median", "max", "sum"}
    assert after == before


def test_a_run_made_with_an_earlier_version_of_the_command_is_still_counted(
    paths, tmp_path
) -> None:
    """The version that ran lies beside rule.md, which lists it; the inputs and the other modules
    still have to be those of the rule."""

    folder = _three_passes(paths)
    before = _count(paths, tmp_path / "out")
    rule, now = next(rj.REPO.rglob("rule.md")), zp.sha256_file(Path(rj.__file__))
    kept = rule.parent / rj.AS_MEASURED / "z5_rejudge.py"
    kept.parent.mkdir()
    kept.write_text("# the version that ran\n")
    rule.write_text(rule.read_text().replace(now, zp.sha256_file(kept)))
    begun = json.loads((folder / "run.json").read_text())
    digest = zp.sha256_file(rule)
    (folder / "run.json").write_text(json.dumps({**begun, "rule_sha256": digest}))

    after = _count(paths, tmp_path / "out")

    before[0]["run"]["rule_sha256"] = digest
    assert after == before
    model = _new()
    with pytest.raises(rj.Refused, match="does not list «z5_rejudge.py»"):
        _run(paths, 1, model)  # nothing is sent with a version the rule does not list
    assert model.asked == []
    kept.write_text("# another version\n")
    with pytest.raises(rj.Refused, match="does not list «z5_rejudge.py»"):
        rj.count(paths, tmp_path / "out")
    kept.unlink()
    with pytest.raises(rj.Refused, match="does not list «z5_rejudge.py»"):
        rj.count(paths, tmp_path / "out")
    rule.write_text(rule.read_text().replace(zp.sha256_file(Path(zj.__file__)), "0" * 64))
    with pytest.raises(rj.Refused, match="does not list «z5_judge.py»"):
        rj.count(paths, tmp_path / "out")


def test_the_version_that_measured_is_kept_beside_the_rule_that_lists_it() -> None:
    (rule,) = rj.REPO.glob(rj.RULE)
    results = json.loads((rule.parent / "results.json").read_text(encoding="utf-8"))
    kept = zp.sha256_file(rule.parent / rj.AS_MEASURED / "z5_rejudge.py")

    assert f"| z5_rejudge.py | `{kept}` |" in rule.read_text(encoding="utf-8").splitlines()
    assert results["run"]["rule_sha256"] == zp.sha256_file(rule)


def test_a_second_folder_is_refused(paths) -> None:
    _run(paths, 1, _new())
    (paths.parent / "z4-runs/judge-remeasure-20270101T000000Z").mkdir()

    with pytest.raises(rj.Refused, match="2 folders"):
        _run(paths, 2, _new())


def test_an_error_is_printed_by_its_class_only(paths, capsys, monkeypatch) -> None:
    def broken(_):
        raise ValueError(" ".join(MARKS))

    monkeypatch.setattr(rj, "load", broken)

    assert rj.main(["check", str(paths)]) == 1
    said = capsys.readouterr()
    assert (said.out, said.err) == ("failed: ValueError\n", "")


def test_a_run_without_its_key_says_which(paths, capsys, monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    assert rj.main(["run", str(paths), "--pass", "1"]) == 2
    assert capsys.readouterr().out == "refused: not set: OPENAI_API_KEY\n"
