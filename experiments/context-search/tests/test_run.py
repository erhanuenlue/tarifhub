"""What the runner refuses, each with a plain message, on invented exports and an invented repository."""

import json
import re
import subprocess

import arms
import pytest
import run
from common import DATA, load

SENTENCE = "2022-07-01/2.1/S1"


def task(**changed):
    return {"art": "alltag", "vorschlag": "Wer zahlt?", "frage": "Wer zahlt?", "gestrichen": False, "auswahl": [[SENTENCE]], "fertig": True, "bemerkung": "", "zeit": None} | changed


def export(tasks=None, **changed):
    tasks = tasks or {"a1": task(), "a2": task(art="verlauf", vorschlag=None, frage="Und seit wann?", auswahl=[[SENTENCE], [SENTENCE, "2022-07-01/2.1/S2"]])}
    ticks = sum(len(chosen) for t in tasks.values() for chosen in t["auswahl"])
    held = {
        "fragen": len(tasks),
        "fertig": sum(t["fertig"] for t in tasks.values()),
        "gestrichen": sum(t["gestrichen"] for t in tasks.values()),
        "kreuze": ticks,
        "zeichen": sum(len(t["frage"] or "") for t in tasks.values()),
    }
    body = {"schema": run.SCHEMA, "sheet": run.SHEET, "texts_sha256": run.TEXTS_SHA256, "judge": "x", "exported": "x", "kontrolle": held, "tasks": tasks}
    return json.dumps(body | changed).encode()


def test_a_whole_sheet_is_read_and_counted():
    sheet = run.check_export(export())
    assert run.counted(sheet) == {"alltag": 1, "abgelehnt": 0, "zeit": 0, "verlauf": 1}


def test_an_unfinished_sheet_is_taken_as_it_is():
    tasks = {"a1": task(), "a2": task(fertig=False), "a3": task(vorschlag=None, frage="", auswahl=[], fertig=False), "a4": task(gestrichen=True)}
    assert run.counted(run.check_export(export(tasks))) == {"alltag": 1, "abgelehnt": 0, "zeit": 0, "verlauf": 0}


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (export()[:-20], "not whole JSON"),
        (b"[]", "the schema is not context-search-answers/1"),
        (export(schema="context-search-answers/2"), "the schema is not context-search-answers/1"),
        (export(sheet="suchfragen-000000000000"), "another sheet"),
        (export(texts_sha256="0" * 64), "other texts"),
        (export({"a1": task(auswahl=[["2022-07-01/2.1/S99"]])}), "unknown sentence: 2022-07-01/2.1/S99"),
        (export({"a1": task(art="anderes")}), "unknown kind"),
        (export({"a1": task(auswahl=[[SENTENCE]] * 3)}), "more than two selections"),
        (export(kontrolle={}), "lacks a field"),
        (export(kontrolle={"fragen": 2, "fertig": 2, "gestrichen": 0, "kreuze": 4, "zeichen": 1}), r"does not fit \(zeichen\)"),
        (export(kontrolle={"fragen": 9, "fertig": 2, "gestrichen": 0, "kreuze": 4, "zeichen": 24}), r"does not fit \(fragen\)"),
    ],
)
def test_what_is_refused_in_a_sheet(raw, message):
    with pytest.raises(SystemExit, match=message):
        run.check_export(raw)


class Repo:
    """A repository with a rule, two frozen files and an export, and «GitHub» as a folder beside it."""

    def __init__(self, tmp_path):
        self.root, self.remote = tmp_path / "work", tmp_path / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(self.remote)], check=True)
        subprocess.run(["git", "init", "-q", "-b", "work", str(self.root)], check=True)
        for name, value in (
            ("user.name", "t"),
            ("user.email", "t@example.org"),
            ("commit.gpgsign", "false"),
            ("remote.origin.url", str(self.remote)),
        ):
            self.git("config", name, value)
        self.files = [self.root / "arms.py", self.root / "places.json"]
        for file in self.files:
            file.write_text("1\n", encoding="utf-8")
        self.rule = self.root / "rule.md"
        self.rule.write_text(f"The rule.\n{run.BEGIN}{run.END}\n", encoding="utf-8")
        self.export, self.rankings = self.root / "export.json", self.root / "rankings.json"
        run.freeze(self.rule, self.files, self.root)
        self.commit("freeze")

    def git(self, *words):
        """One git command in the repository."""
        subprocess.run(["git", *words], cwd=self.root, check=True, capture_output=True)

    def commit(self, message):
        """Everything into one commit."""
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def push(self):
        """HEAD to «GitHub»."""
        self.git("push", "-q", "origin", "HEAD:refs/heads/work")

    def questions(self):
        """The export comes in, as its own commit."""
        self.export.write_text("{}", encoding="utf-8")
        self.commit("export")

    def check(self):
        """What the runner asks before it runs."""
        return run.check_freeze(self.root, self.rule, self.export, self.rankings, self.files)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    made = Repo(tmp_path)
    monkeypatch.setattr(run, "GITHUB", re.compile(re.escape(str(made.remote))))
    return made


def test_the_frozen_state_is_accepted(repo):
    repo.push()
    repo.questions()
    assert len(repo.check()) == 40


def test_a_changed_frozen_file_is_refused(repo):
    repo.push()
    repo.files[0].write_text("2\n", encoding="utf-8")
    repo.commit("change")
    repo.questions()
    with pytest.raises(SystemExit, match=r"not as rule\.md froze it: arms\.py"):
        repo.check()


def test_a_new_hash_after_the_questions_is_refused(repo):
    repo.push()
    repo.questions()
    repo.files[0].write_text("2\n", encoding="utf-8")
    run.freeze(repo.rule, repo.files, repo.root)
    repo.commit("change and freeze again")
    repo.push()
    with pytest.raises(SystemExit, match="changed after the questions were in"):
        repo.check()


def test_a_freeze_after_the_questions_were_seen_and_taken_out_again_is_refused(repo):
    repo.push()
    repo.questions()
    repo.export.unlink()
    repo.files[0].write_text("2\n", encoding="utf-8")
    run.freeze(repo.rule, repo.files, repo.root)
    repo.commit("without the questions, and frozen again")
    repo.push()
    repo.questions()
    with pytest.raises(SystemExit, match="changed after the questions were in"):
        repo.check()


def test_a_frozen_file_that_is_gone_is_refused_by_name(repo):
    repo.push()
    repo.files[1].unlink()
    repo.commit("one file less")
    with pytest.raises(SystemExit, match=r"not as rule\.md froze it: places\.json"):
        repo.check()


def test_a_dirty_tree_is_refused(repo):
    repo.push()
    repo.questions()
    (repo.root / "new.txt").write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="not clean"):
        repo.check()


def test_a_freeze_commit_that_is_not_on_github_is_refused(repo):
    repo.questions()
    with pytest.raises(SystemExit, match="not on GitHub"):
        repo.check()


@pytest.mark.parametrize("written", ["{remote}", "https://github.com/x/y.git"])
def test_a_remote_that_is_not_github_is_refused_also_behind_a_rewritten_address(repo, monkeypatch, written):
    monkeypatch.undo()
    repo.push()
    repo.questions()
    repo.git("config", "remote.origin.url", written.format(remote=repo.remote))
    repo.git("config", f"url.{repo.remote}.insteadOf", "https://github.com/x/y.git")
    with pytest.raises(SystemExit, match="origin is not GitHub"):
        repo.check()


def test_a_second_run_over_a_stored_one_is_refused(repo):
    repo.push()
    repo.rankings.write_text("{}", encoding="utf-8")
    repo.questions()
    with pytest.raises(SystemExit, match="no run is repeated"):
        repo.check()


class Quiet:
    """The arms without e5: every ranking is the passages in their order."""

    environment = load(DATA / "choice.json")["environment"]
    meanwhile = staticmethod(lambda: None)

    def rank(self, arm, question):
        """Something may happen on the disk while the search runs."""
        self.meanwhile()
        return [p["id"] for p in run.passages()]


@pytest.fixture
def ready(tmp_path, monkeypatch):
    """Everything is frozen and in place; the run writes into a folder of its own."""
    for name, value in (("EXPORT", tmp_path / "export.json"), ("RANKINGS", tmp_path / "rankings.json"), ("ROOT", tmp_path)):
        monkeypatch.setattr(run, name, value)
    monkeypatch.setattr(run, "check_freeze", lambda: "f" * 40)
    monkeypatch.setattr(run, "git", lambda *_, **__: "")
    monkeypatch.setattr(arms, "Bench", Quiet)
    run.EXPORT.write_bytes(export())
    return run


def test_the_run_stores_what_the_count_needs(ready):
    ready.run()
    held = load(ready.RANKINGS)
    assert held["inputs_sha256"] == {"export": run.sha256(ready.EXPORT), "places": run.sha256(DATA / "places.json"), "rule": run.sha256(run.RULE)}
    assert len(held["rows"]) == 2 * len(arms.present())


def test_an_export_that_changes_during_the_run_stores_nothing(ready, monkeypatch):
    monkeypatch.setattr(Quiet, "meanwhile", staticmethod(lambda: ready.EXPORT.write_bytes(export({"a1": task()}))))
    with pytest.raises(SystemExit, match="changed during the run"):
        ready.run()
    assert not ready.RANKINGS.exists()


def test_a_sheet_in_which_no_question_counts_stores_nothing(ready):
    ready.EXPORT.write_bytes(export({"a1": task(fertig=False)}))
    with pytest.raises(SystemExit, match="no question of the sheet counts"):
        ready.run()
    assert not ready.RANKINGS.exists()


def test_the_frozen_list_names_what_the_rule_asks_for():
    names = {f.name for f in run.frozen_files()}
    asked = {"passages.json", "texts.json", "places.json", "headings.json", "line-instruction.txt", "published-instruction.txt", "lines-ours.json"}
    assert asked | {"retrieval.py", "arms.py", "run.py", "wilcoxon.py", "score.py"} <= names
    assert load(DATA / "places.json")[SENTENCE]
