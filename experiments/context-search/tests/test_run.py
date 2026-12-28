"""What the runner refuses, each with a plain message, on invented exports and an invented repository."""

import json
import subprocess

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
            ("remote.origin.url", "https://github.com/x/y.git"),
            (f"url.{self.remote}.insteadOf", "https://github.com/x/y.git"),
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
def repo(tmp_path):
    return Repo(tmp_path)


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


def test_a_remote_that_is_not_github_is_refused(repo):
    repo.push()
    repo.questions()
    repo.git("config", "remote.origin.url", str(repo.remote))
    with pytest.raises(SystemExit, match="origin is not GitHub"):
        repo.check()


def test_a_second_run_over_a_stored_one_is_refused(repo):
    repo.push()
    repo.rankings.write_text("{}", encoding="utf-8")
    repo.questions()
    with pytest.raises(SystemExit, match="no run is repeated"):
        repo.check()


def test_the_frozen_list_names_what_the_rule_asks_for():
    names = {f.name for f in run.frozen_files()}
    asked = {"passages.json", "texts.json", "places.json", "headings.json", "line-instruction.txt", "published-instruction.txt", "lines-ours.json"}
    assert asked | {"retrieval.py", "arms.py", "run.py", "wilcoxon.py", "score.py"} <= names
    assert load(DATA / "places.json")[SENTENCE]
