"""An untouched section reaches a model only while everything is as frozen: one test per case the rule names."""

import json
import shutil
import subprocess

import pytest

from reason_review import cases, config, freeze, models, request

UNTOUCHED = next(i for i, c in cases.changes().items() if c["group"] == "untouched")
SCHEMA = request.reader_schema(["S1"])


def sheet(**more) -> dict:
    return {"schema": "reason-review-answers/1", "sheet": config.SHEET, "cases_sha256": config.CASES_SHA256, "tasks": {}} | more


def table(paths, of=None) -> str:
    return "".join(f"| `{p}` | `{(of or freeze.sha256)(p)}` |\n" for p in paths)


def before_the_repair(path: str) -> str:
    """What rule.md lists: for a repaired file the checksum it had when the rule was frozen."""
    return "0" * 64 if path in freeze.REPAIRED else freeze.sha256(path)


def history(tmp_path, monkeypatch, steps=("rule", "judgement", "call")):
    """A small repository with every frozen file. ``steps`` are its commits, in order: the rule with the checksums from
    before the repair, the judgement, the repaired call, and for a test also stored answers or a call that came in
    together with something else."""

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
    for name, file in (("RULE", "rule.md"), ("JUDGEMENT", "judgement.json"), ("CALL", "call-v2.md")):
        monkeypatch.setattr(freeze, name, moved["EVIDENCE"] / file)
    git("init", "-q")
    for step in steps:
        if step == "rule":
            freeze.RULE.write_text("# Rule\n\n" + table(freeze.FROZEN, before_the_repair))
        elif step == "judgement":
            freeze.JUDGEMENT.write_text(json.dumps(sheet()))
        elif step == "answers":
            config.ANSWERS.mkdir(parents=True)
            (config.ANSWERS / "S.jsonl").write_text("{}\n")
        elif step == "answers taken away":
            shutil.rmtree(config.ANSWERS)
        elif step == "call and more":
            freeze.CALL.write_text("# Call\n\n" + table(freeze.REPAIRED))
            (tmp_path / "more.txt").write_text("x")
        else:
            freeze.CALL.write_text("# Call\n\n" + table(freeze.REPAIRED))
        commit(step)
    return type("Repo", (), {"path": tmp_path, "commit": staticmethod(commit)})


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """The rule, the judgement committed after it, and the repaired call committed after both, each alone."""
    return history(tmp_path, monkeypatch)


@pytest.fixture(autouse=True)
def model(monkeypatch):
    asked = []
    monkeypatch.setattr(models, "_digest", lambda model: "0" * 64)

    def chat(path, body):
        asked.append(body["prompt"])
        return {"response": "{}", "done_reason": "stop", "model": body["model"], "prompt_eval_count": 1, "eval_count": 1}

    monkeypatch.setattr(models, "_ollama", chat)
    return asked


def send(change_id=UNTOUCHED):
    text = request.reader_text("ANWEISUNG", change_id)
    return models.send(config.SMALL, text, SCHEMA, change_id=change_id)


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
    refused(model, "differs from rule.md or call-v2.md")


def test_refused_while_the_rule_lists_other_files(repo, model):
    freeze.RULE.write_text("\n".join(freeze.RULE.read_text().splitlines()[:-1]) + "\n")
    repo.commit("change")
    refused(model, "exactly the frozen files")


def test_a_repaired_file_passes_only_through_call_v2(tmp_path, monkeypatch, model):
    history(tmp_path / "without", monkeypatch, ("rule", "judgement"))
    refused(model, "call-v2.md is missing")
    history(tmp_path / "with", monkeypatch)
    send()
    assert len(model) == 1


@pytest.mark.parametrize("listed", [(*freeze.REPAIRED, freeze.FROZEN[0]), (*freeze.REPAIRED, freeze.FROZEN[-1]), freeze.REPAIRED[1:]])
def test_call_v2_speaks_for_the_repaired_files_and_for_no_other(repo, model, listed):
    assert freeze.FROZEN[0].endswith("cases.json") and freeze.FROZEN[-1].endswith("score.py")
    freeze.CALL.write_text("# Call\n\n" + table(listed))
    repo.commit("change")
    refused(model, "exactly the repaired files")


def test_refused_when_call_v2_changed_after_it_came_in(repo, model):
    freeze.CALL.write_text(freeze.CALL.read_text().replace("# Call", "# Another call"))
    repo.commit("change")
    refused(model, "call-v2.md differs from the commit that brought it in")


def test_refused_when_call_v2_came_in_together_with_another_change(tmp_path, monkeypatch, model):
    history(tmp_path, monkeypatch, ("rule", "judgement", "call and more"))
    refused(model, "brought call-v2.md in changed other files too")


def test_refused_when_call_v2_came_in_after_an_answer_was_stored(tmp_path, monkeypatch, model):
    history(tmp_path, monkeypatch, ("rule", "judgement", "answers", "call"))
    refused(model, "call-v2.md came in after an answer was stored")


def test_refused_when_an_answer_was_stored_and_taken_away_before_call_v2_came_in(tmp_path, monkeypatch, model):
    history(tmp_path, monkeypatch, ("rule", "judgement", "answers", "answers taken away", "call"))
    refused(model, "call-v2.md came in after an answer was stored")


def test_after_the_first_untouched_answer_every_change_is_refused(repo, model):
    config.ANSWERS.mkdir(parents=True)
    (config.ANSWERS / "S.jsonl").write_text("{}\n")
    repo.commit("the first answer")
    send()
    assert len(model) == 1  # nothing changed: the arm goes on
    del model[:]
    changed = repo.path / freeze.REPAIRED[0]
    changed.write_text(changed.read_text() + "\n# a call that suits the answers better\n")
    refused(model, "differs from rule.md or call-v2.md")
    repo.commit("another call")
    refused(model, "differs from rule.md or call-v2.md")
    freeze.CALL.write_text("# Call\n\n" + table(freeze.REPAIRED))  # and a table that fits it
    repo.commit("call-v3 under the old name")
    refused(model, "call-v2.md differs from the commit that brought it in")
    freeze.git("rm", "-q", str(freeze.CALL))
    repo.commit("call-v2 taken away")
    freeze.CALL.write_text("# Call\n\n" + table(freeze.REPAIRED))
    repo.commit("and brought in once more, alone")
    refused(model, "call-v2.md differs from the commit that brought it in")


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


def test_refused_when_the_judgement_came_in_together_with_another_change(tmp_path, monkeypatch, model):
    repo = history(tmp_path, monkeypatch, ("rule",))  # the judgement not yet committed
    with (repo.path / freeze.FROZEN[-1]).open("a") as file:
        file.write("\n# a gentler limit, chosen after reading the judgement\n")
    freeze.RULE.write_text("# Rule\n\n" + table(freeze.FROZEN, before_the_repair))
    freeze.JUDGEMENT.write_text(json.dumps(sheet()))
    repo.commit("judgement, and a little more")
    freeze.CALL.write_text("# Call\n\n" + table(freeze.REPAIRED))
    repo.commit("call")
    refused(model, "brought the judgement in changed other files too")


def test_refused_when_the_tree_changes_while_the_request_waits_for_the_local_model(repo, model):
    config.LOCK.parent.mkdir(parents=True, exist_ok=True)

    def waiting(now):
        if now:
            (repo.path / "new.txt").write_text("x")

    text = request.reader_text("ANWEISUNG", UNTOUCHED)
    with pytest.raises(freeze.Refused, match="uncommitted changes"):
        models.send(config.SMALL, text, SCHEMA, change_id=UNTOUCHED, waiting=waiting)
    assert model == []


def test_refused_when_the_tree_changes_while_the_digest_is_looked_up(repo, model, monkeypatch):
    def digest(name):
        (repo.path / "new.txt").write_text("x")
        return "0" * 64

    monkeypatch.setattr(models, "_digest", digest)
    refused(model, "uncommitted changes outside the stored answers: new.txt")


def test_the_limit_is_checked_again_after_the_wait(repo, model, monkeypatch):
    spent = [config.MAX_USD - 1]
    monkeypatch.setattr(models, "spent", lambda: spent[0])

    def waiting(now):
        if now:  # another run pays while this request waits for the local model
            spent[0] = config.MAX_USD

    text = request.reader_text("ANWEISUNG", "A09")
    with pytest.raises(freeze.Refused, match="USD 40"):
        models.send(config.SMALL, text, SCHEMA, change_id="A09", waiting=waiting)
    assert model == []


def test_refused_while_the_judgement_is_no_export_of_this_sheet(repo, model):
    freeze.JUDGEMENT.write_text(json.dumps(sheet(sheet="another")))
    refused(model, "sheet is 'another'")


def test_the_group_is_taken_from_the_change_and_from_the_text(repo, model):
    learn = send("A09")
    assert learn["raw"] and len(model) == 1  # known changes need no freeze
    foreign = request.reader_text("ANWEISUNG", UNTOUCHED)
    for who, change_id in ((config.SMALL, "A09"), (config.WRITER, None)):  # an untouched section under another name, or for the writer
        with pytest.raises(freeze.Refused, match="another group: untouched"):
            models.send(who, foreign, SCHEMA, change_id=change_id)
    select = next(i for i, c in cases.changes().items() if c["group"] == "select")
    with pytest.raises(freeze.Refused, match="another group: select"):
        models.send(config.WRITER, request.reader_text("", select), SCHEMA)
    for change_id in (UNTOUCHED, select, "A09"):  # the writer never asks about a change, whatever its group
        with pytest.raises(freeze.Refused, match="only the writer"):
            models.send(config.WRITER, request.reader_text("", change_id), SCHEMA, change_id=change_id)
    with pytest.raises(freeze.Refused, match="only the writer"):
        models.send(config.SMALL, "x", SCHEMA)
    assert len(model) == 1


def test_every_section_is_recognised_by_its_words():
    for change_id, change in cases.changes().items():
        assert cases.groups_in(request.reader_text("", change_id)) == {change["group"]}, change_id


def test_all_runs_together_stop_at_the_limit(monkeypatch):
    monkeypatch.setattr(models, "spent", lambda: config.MAX_USD)
    for model in (config.LARGE, config.SMALL):
        with pytest.raises(freeze.Refused, match="USD 40"):
            models.send(model, "x", SCHEMA, change_id="A09")
