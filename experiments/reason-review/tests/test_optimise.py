"""GEPA changes the instruction and nothing else, and its writer sees the group learn only. Judgements here are invented."""

import json
import subprocess

import pytest
from scripted import answer, reading, same

from reason_review import cases, config, freeze, judgement, models, optimise, request

LEARN = [i for i, c in cases.changes().items() if c["group"] == "learn"]
SELECT = [i for i, c in cases.changes().items() if c["group"] == "select"]
UNTOUCHED = next(i for i, c in cases.changes().items() if c["group"] == "untouched")
BETTER = "Neue Regel: Markiere nur den ersten Satz, denn dort steht der Grund und nicht die Änderung."


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(optimise, "FOLDER", tmp_path / "gepa")
    optimise._book.cache_clear()
    return tmp_path


class Sender:
    """The reader is right as soon as the instruction holds «Neue Regel»; the writer answers from a list."""

    def __init__(self, *proposals):
        self.proposals, self.asked = list(proposals), []

    def __call__(self, model, text, schema, *, change_id=None, seed=1):
        self.asked.append({"model": model, "text": text, "change_id": change_id, "seed": seed})
        if model == config.WRITER:
            new = self.proposals.pop(0) if len(self.proposals) > 1 else self.proposals[0]
            return answer({"anweisung": new}, model=model)
        return answer(reading(cases.sids(change_id), ["S1"] if "Neue Regel" in text else ["S1", "S2"]), model=model)

    def of(self, model):
        return [a for a in self.asked if a["model"] == model]


def test_the_search_finds_the_better_instruction_and_the_writer_sees_learn_only(folder):
    send = Sender(BETTER)
    found = optimise.search(same(LEARN, ["S1"]), same(SELECT, ["S1"]), folder / "log", send, calls=60)
    best = found["candidates"][found["winner"]]
    assert found["winner"] > 0 and best["instruction"] == BETTER and best["score"] == 1.0
    assert found["candidates"][0]["instruction"] == config.instruction("hand") and found["candidates"][0]["score"] < 1

    readers, writers = send.of(config.SMALL), send.of(config.WRITER)
    assert {a["change_id"] for a in readers} <= set(LEARN + SELECT) and writers
    for a in readers:  # character by character the request the flow and the runner send
        instruction = BETTER if "Neue Regel" in a["text"] else config.instruction("hand")
        assert a["text"] == request.reader_text(instruction, a["change_id"])
    for a in writers:
        assert a["change_id"] is None and cases.groups_in(a["text"]) == {"learn"}
        assert not any(cases.plain(s["text"]) in cases.plain(a["text"]) for i in [*SELECT, UNTOUCHED] for s in cases.section_of(i)["sentences"] if len(s["text"]) > 40)
    texts = [(a["text"], a["seed"]) for a in readers]
    assert len(texts) == len(set(texts))  # a stored reading is not asked for again


def test_without_a_better_instruction_the_one_by_hand_stays(folder):
    send = Sender("Eine andere Anweisung: Der Satz ist nicht der Grund und das ist die Regel.")
    found = optimise.search(same(LEARN, ["S1"]), same(SELECT, ["S1"]), folder / "log", send, calls=60)
    assert found["winner"] == 0  # on a tie the earlier one


def test_the_search_refuses_an_untouched_change(folder):
    with pytest.raises(freeze.Refused, match="never uses an untouched change"):
        optimise.read("ANWEISUNG", UNTOUCHED, Sender(BETTER))
    with pytest.raises(freeze.Refused, match="learn only"):
        optimise.writer_text("ANWEISUNG", [{"Inputs": {"change_id": SELECT[0]}, "Feedback": ""}])


def test_score_and_feedback_name_every_wrong_sentence():
    rows = [{"s": s, "gilt_fuer": "Auftragstaxe", "grund": s in ("S3", "S6"), "aenderung": False} for s in cases.sids("A07")]
    assert optimise.score(rows, ["S6"]) == pytest.approx(2 / 3)
    assert optimise.score(rows, ["S3", "S6"]) == 1.0 and optimise.score(rows, []) == 0.0 and optimise.score(None, []) == 0.0
    assert optimise.score([r | {"grund": False} for r in rows], []) == 1.0
    text = optimise.feedback("A07", rows, "", ["S6", "S7"])
    third, seventh = (cases.section_of("A07")["sentences"][n]["text"] for n in (2, 6))
    assert text.splitlines() == [
        f"S3 «{third}» Der Leser sagt: Grund, der Satz gelte für «Auftragstaxe». Richtig ist: kein Grund.",
        f"S7 «{seventh}» Der Leser sagt: kein Grund, der Satz gelte für «Auftragstaxe». Richtig ist: Grund.",
        "Richtig ist: S6, S7 nennt den Grund.",
    ]
    assert "nicht lesbar" in optimise.feedback("A07", None, "kein lesbares JSON", ["S6"])


def test_an_instruction_that_breaks_a_rule_is_refused():
    quote = " ".join(cases.section_of("A07")["sentences"][5]["text"].split()[:12])
    good = "Lies jeden Satz. Der Grund ist das, was die Änderung erklärt, und nicht die Änderung."
    assert optimise.refusal(good) is None and optimise.refusal(config.instruction("hand")) is None
    assert "Deutsch" in optimise.refusal("Read every sentence and mark the one that gives the reason for the change.")
    assert "4000" in optimise.refusal(good * 60)
    assert "Positionsnummer" in optimise.refusal(good + " Achte auf 4707.10.") and "Positionsnummer" in optimise.refusal(good + " Wie bei 1774.")
    assert "Zitat" in optimise.refusal(f"{good} {quote}")


def test_a_refused_proposal_is_sent_back_and_after_three_the_old_one_stays(folder):
    example = [{"Inputs": {"change_id": "A07"}, "Feedback": "Alles richtig."}]
    send = Sender("Achte auf die Position 4707.10, das ist der Grund.", BETTER)
    assert optimise.propose("ALT", example, send) == BETTER and len(send.asked) == 2
    assert "WURDE NICHT ANGENOMMEN" in send.asked[1]["text"]
    optimise._book.cache_clear()
    optimise.FOLDER = folder / "again"
    send = Sender("only english words here")
    assert optimise.propose("ALT", example, send) == "ALT" and len(send.asked) == 3


def test_an_error_without_an_answer_ends_the_search_and_is_no_score(folder, monkeypatch):
    class Exit(BaseException):
        pass

    def leave(code):
        raise Exit(code)

    monkeypatch.setattr(optimise.os, "_exit", leave)

    def broken(*args, **more):
        raise ConnectionError("no answer")

    with pytest.raises(Exit):
        optimise.read("ANWEISUNG", "A09", broken)
    assert not optimise.FOLDER.exists() or not list(optimise.FOLDER.iterdir())


def test_only_the_stored_winner_may_join(folder, monkeypatch):
    def git(*args):
        command = ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-C", str(folder), *args]
        subprocess.run(command, check=True, capture_output=True)

    git("init", "-q")
    file = folder / "leser-gepa.txt"
    monkeypatch.setattr(config, "REPO", folder)
    monkeypatch.setitem(config.INSTRUCTIONS, "gepa", file)
    with pytest.raises(freeze.Refused, match="has not run"):
        optimise.check_winner()
    optimise.FOLDER.mkdir()
    other = "Eine dritte Anweisung."
    found = [{"instruction": "ALT", "score": 0.5}, {"instruction": BETTER, "score": 0.7}, {"instruction": other, "score": 0.7}]
    stored = optimise.FOLDER / "candidates.json"
    stored.write_text(json.dumps({"winner": 2, "candidates": found}))  # the index is not trusted, the scores are
    file.write_text(BETTER + "\n")
    with pytest.raises(freeze.Refused, match="its own commit"):
        optimise.check_winner()
    git("add", "leser-gepa.txt")
    git("commit", "-qm", "winner")
    optimise.check_winner()
    file.write_text(BETTER + " Und mehr.\n")
    with pytest.raises(freeze.Refused, match="not the winner"):
        optimise.check_winner()
    file.write_text(other + "\n")
    stored.write_text(json.dumps({"winner": 2, "candidates": [found[0], found[1] | {"score": 0.1}, found[2]]}))
    git("add", "leser-gepa.txt")
    git("commit", "-qm", "another winner")
    with pytest.raises(freeze.Refused, match="its own commit"):
        optimise.check_winner()


def test_the_search_does_not_start_without_freeze_or_with_too_few_judged_changes(monkeypatch):
    def not_frozen():  # whatever the state of this repository is
        raise freeze.Refused("not frozen")

    monkeypatch.setattr(freeze, "check", not_frozen)
    with pytest.raises(SystemExit, match="REFUSED: not frozen"):
        optimise.main()
    monkeypatch.setattr(freeze, "check", lambda: None)
    monkeypatch.setattr(judgement, "load", lambda path: {})
    monkeypatch.setattr(models, "send", None)
    with pytest.raises(SystemExit, match="NOT RUN: 10 judged changes in learn, 0 in select"):
        optimise.main()


def test_a_search_under_another_call_starts_with_nothing_of_this_one(folder, monkeypatch):
    """Neither GEPA's own state nor a stored answer passes from one call to the next: the first search was discarded."""
    here = optimise.log_dir()
    assert here.parent == config.RUNS and here.name == f"gepa-{optimise.call()[:12]}"
    send = Sender(BETTER)
    optimise.read("ANWEISUNG", LEARN[0], send)
    optimise.propose("ANWEISUNG", [], send)
    stored = [json.loads(line) for file in sorted(optimise.FOLDER.glob("*.jsonl")) for line in file.read_text().splitlines()]
    assert len(stored) == 2 and {record["call"] for record in stored} == {optimise.call()}

    monkeypatch.setattr(freeze, "CALL", config.INSTRUCTIONS["hand"])  # another call
    optimise._book.cache_clear()
    assert optimise.log_dir() != here
    before = len(send.asked)
    with pytest.raises(freeze.Refused, match="readings.jsonl holds answers of another call"):
        optimise.read("ANWEISUNG", LEARN[0], send)
    with pytest.raises(freeze.Refused, match="holds answers of another call"):
        optimise.propose("ANWEISUNG", [], send)
    (optimise.FOLDER / "readings.jsonl").unlink()  # the writer's book alone is refused as well
    optimise._book.cache_clear()
    with pytest.raises(freeze.Refused, match="writer.jsonl holds answers of another call"):
        optimise.check_books()
    assert len(send.asked) == before


def test_the_books_of_the_discarded_search_are_refused(folder, monkeypatch):
    """Its answers carry no call at all, and their keys are those of today's requests."""
    old = config.EVIDENCE / "discarded-search"
    monkeypatch.setattr(optimise, "FOLDER", old)
    optimise._book.cache_clear()
    send = Sender(BETTER)
    with pytest.raises(freeze.Refused, match="holds answers of another call"):
        optimise.read(config.instruction("hand"), SELECT[0], send)
    assert send.asked == [] and sorted(file.name for file in old.glob("*.jsonl")) == ["readings.jsonl", "writer.jsonl"]
