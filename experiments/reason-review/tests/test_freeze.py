"""An untouched section reaches a model only while everything is as frozen: one test per case the rule names."""

import json
import shutil
import subprocess

import pytest
from scripted import answer, reading

from reason_review import cases, config, freeze, models, request

UNTOUCHED = next(i for i, c in cases.changes().items() if c["group"] == "untouched")


def sheet(**more) -> dict:
    return {"schema": "reason-review-answers/1", "sheet": config.SHEET, "cases_sha256": config.CASES_SHA256, "tasks": {}} | more


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A small repository with every frozen file, the rule, and the judgement committed after it."""

    def git(*args):
        command = ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-C", str(tmp_path), *args]
        subprocess.run(command, check=True, capture_output=True)

    def commit(message):
        git("add", "-A")
        git("commit", "-qm", message)

    moved = {name: tmp_path / getattr(config, name).relative_to(config.REPO) for name in ("EVIDENCE", "ANSWERS")}
    for path in freeze.FROZEN:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(config.REPO / path, tmp_path / path)
    for name, path in (moved | {"REPO": tmp_path}).items():
        monkeypatch.setattr(config, name, path)
    monkeypatch.setattr(freeze, "RULE", moved["EVIDENCE"] / "rule.md")
    monkeypatch.setattr(freeze, "JUDGEMENT", moved["EVIDENCE"] / "judgement.json")
    freeze.RULE.write_text("# Rule\n\n" + "".join(f"| `{p}` | `{freeze.sha256(p)}` |\n" for p in freeze.FROZEN))
    git("init", "-q")
    commit("rule")
    freeze.JUDGEMENT.write_text(json.dumps(sheet()))
    commit("judgement")
    return type("Repo", (), {"path": tmp_path, "commit": staticmethod(commit)})


@pytest.fixture(autouse=True)
def model(monkeypatch):
    asked = []
    monkeypatch.setattr(models, "_ask_ollama", lambda model, text, *rest: asked.append(text) or answer(reading(["S1"], [])))
    return asked


def send(change_id=UNTOUCHED):
    text = request.reader_text("ANWEISUNG", change_id)
    return models.send(config.SMALL, text, request.READER_SCHEMA, change_id=change_id)


def refused(asked, message):
    with pytest.raises((freeze.Refused, SystemExit), match=message):
        send()
    assert asked == []


def test_with_everything_in_place_the_request_goes_out_and_stored_answers_do_not_count_as_dirt(repo, model):
    config.ANSWERS.mkdir(parents=True)
    (config.ANSWERS / "S.jsonl").write_text("{}\n")
    send()
    assert len(model) == 1


@pytest.mark.parametrize("path", freeze.FROZEN)
def test_refused_while_a_frozen_file_differs_even_if_committed(repo, model, path):
    with (repo.path / path).open("a") as file:
        file.write("\n")
    repo.commit("change")
    refused(model, "differs from rule.md")


def test_refused_while_the_rule_lists_other_files(repo, model):
    freeze.RULE.write_text("\n".join(freeze.RULE.read_text().splitlines()[:-1]) + "\n")
    repo.commit("change")
    refused(model, "exactly the frozen files")


def test_refused_while_the_judgement_is_missing(repo, model):
    freeze.JUDGEMENT.unlink()
    repo.commit("change")
    refused(model, "judgement file is missing")


def test_refused_while_the_judgement_is_not_committed(repo, model):
    subprocess.run(["git", "-C", str(repo.path), "rm", "-q", "--cached", str(freeze.JUDGEMENT)], check=True)
    refused(model, "differs from the commit|uncommitted changes")


@pytest.mark.parametrize("name", ["RULE", "JUDGEMENT"])
def test_refused_when_rule_or_judgement_changed_after_the_judgement_came_in(repo, model, name):
    file = getattr(freeze, name)
    file.write_text(file.read_text().replace("# Rule", "# Another rule").replace('"tasks": {}', '"tasks": {}, "judge": "x"'))
    repo.commit("change")
    refused(model, "differs from the commit")


def test_refused_while_the_tree_is_dirty(repo, model):
    (repo.path / "new.txt").write_text("x")
    refused(model, "uncommitted changes outside the stored answers: new.txt")


def test_refused_while_the_judgement_is_no_export_of_this_sheet(repo, model):
    freeze.JUDGEMENT.write_text(json.dumps(sheet(sheet="another")))
    refused(model, "sheet is 'another'")


def test_the_group_is_taken_from_the_change_and_from_the_text(repo, model):
    learn = send("A09")
    assert learn["raw"] and len(model) == 1  # known changes need no freeze
    foreign = request.reader_text("ANWEISUNG", UNTOUCHED)
    for change_id in ("A09", None):  # an untouched section under another name, or for the writer
        with pytest.raises(freeze.Refused, match="another group: untouched"):
            models.send(config.SMALL, foreign, request.READER_SCHEMA, change_id=change_id)
    select = next(i for i, c in cases.changes().items() if c["group"] == "select")
    with pytest.raises(freeze.Refused, match="another group: select"):
        models.send(config.WRITER, request.reader_text("", select), request.READER_SCHEMA)
    assert len(model) == 1


def test_every_section_is_recognised_by_its_words():
    for change_id, change in cases.changes().items():
        assert cases.groups_in(request.reader_text("", change_id)) == {change["group"]}, change_id


def test_all_runs_together_stop_at_the_limit(monkeypatch):
    monkeypatch.setattr(models, "spent", lambda: config.MAX_USD)
    with pytest.raises(freeze.Refused, match="USD 40"):
        models.send(config.LARGE, "x", request.READER_SCHEMA, change_id="A09")
