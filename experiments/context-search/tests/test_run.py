"""What the runner refuses, each with a plain message: invented exports, and whole runs in a copy of the repository.

The copy holds the real frozen files; only run_eval.py is another one, with an embedder that counts letters. «GitHub» is a
folder beside it, `gh` a script that answers as the API does.
"""

import json
import os
import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import run
from common import DATA, EMBEDDER_REVISION, ROOT, load

SENTENCE = "2022-07-01/2.1/S1"
HEADINGS, ARMS = "experiments/context-search/data/headings.json", "experiments/context-search/arms.py"
GITHUB = "https://github.com/erhanuenlue/tarifhub.git"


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


# --- the sheet -------------------------------------------------------------------------------------------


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


# --- whole runs in a copy --------------------------------------------------------------------------------

LETTERS = '''"""In place of the product's e5. DURING is Python that runs at every passage; ``call`` counts them, 106 to an arm's text."""
import os

from common import DATA, load


class Letters:
    calls = 0

    def embed(self, text):
        self.calls += 1
        exec(os.environ.get("DURING", ""), {"call": self.calls})
        return self.embed_query(text)

    def embed_query(self, text):
        return [text.count(letter) + 1.0 for letter in "aeinrst"]


class Model:
    max_seq_length = 512


def _e5():
    return Letters(), Model()


def _counter(model, kind):
    return lambda text: 10


def _environment(model):
    return load(DATA / "choice.json")["environment"]
'''
START = """import sys
sys.path.insert(0, "experiments/context-search")
import run
run.addresses = lambda: ADDRESSES or real()
run.main(sys.argv[1:])
"""
GH = {
    "there": 'case "$4" in repos/erhanuenlue/tarifhub/git/commits/*) echo "${4##*/}";; *) exit 9;; esac',
    "not there": 'echo "gh: Not Found (HTTP 404)" >&2; exit 1',
    "no network": 'echo "error connecting to api.github.com" >&2; exit 1',
}


class Copy:
    """A copy of the repository as far as the run needs it."""

    def __init__(self, folder: Path):
        self.root, self.remote, self.bin = folder / "work", folder / "remote.git", folder / "bin"
        self.e5 = folder / f"hub/models--intfloat--multilingual-e5-large/snapshots/{EMBEDDER_REVISION}"
        self.export, self.rankings = self.root / run.EXPORT, self.root / run.RANKINGS

    def make(self):
        """The frozen state, pushed, and the questions after it."""
        for name in [run.RULE, *run.FROZEN, *(str(f.relative_to(ROOT)) for f in DATA.glob("lines-*.json"))]:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, self.root / name)
        (self.root / "tools/commentary_rag/run_eval.py").write_text(LETTERS, encoding="utf-8")
        (self.root / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
        self.e5.mkdir(parents=True)
        (self.e5 / "model.safetensors").write_text("weights", encoding="utf-8")
        self.bin.mkdir()
        self.github("there")
        subprocess.run(["git", "init", "-q", "--bare", str(self.remote)], check=True)
        subprocess.run(["git", "init", "-q", "-b", "work", str(self.root)], check=True)
        for name, value in (("user.name", "t"), ("user.email", "t@example.org"), ("commit.gpgsign", "false"), ("remote.origin.url", "../remote.git")):
            self.git("config", name, value)
        assert self.start("freeze").returncode == 0
        self.commit("freeze")
        self.push()
        self.questions()
        return self

    def git(self, *words):
        """One git command in the copy."""
        subprocess.run(["git", *words], cwd=self.root, check=True, capture_output=True)

    def commit(self, message):
        """Everything into one commit."""
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def push(self):
        """HEAD to «GitHub»."""
        self.git("push", "-q", "origin", "HEAD:refs/heads/work")

    def questions(self, raw=None):
        """The export comes in, as its own commit."""
        self.export.write_bytes(raw or export())
        self.commit("export")

    def github(self, answer):
        """What `gh` says when it is asked for a commit."""
        gh = self.bin / "gh"  # asked after everything was read and before anything is loaded
        gh.write_text(f"#!/bin/sh\n{GH.get(answer, answer)}\n", encoding="utf-8")
        gh.chmod(0o755)

    def start(self, *words, during="", addresses=(GITHUB,), path=None):
        """run.py as a program of its own, so that nothing is loaded before it looks."""
        seam = START.replace("ADDRESSES or real()", repr(list(addresses))) if addresses else START.replace("run.addresses = lambda: ADDRESSES or real()\n", "")
        env = {"PATH": path or f"{self.bin}{os.pathsep}{os.environ['PATH']}", "HOME": str(self.root.parent), "HF_HUB_CACHE": str(self.e5.parents[2]), "DURING": during}
        return subprocess.run([sys.executable, "-c", seam, *words], cwd=self.root, env=env, capture_output=True, text=True, check=False)

    def refused(self, *words, **changed):
        """The one plain sentence with which the runner stops, and nothing stored."""
        before = self.rankings.exists()
        done = self.start(*(words or ("run",)), **changed)
        said = done.stderr.strip().splitlines()
        assert (done.returncode, len(said), self.rankings.exists()) == (1, 1, before), done.stderr
        assert said[0].startswith("refused: ")
        return said[0]

    def rows(self):
        """The stored rankings."""
        return load(self.rankings)["rows"]


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    return Copy(tmp_path_factory.mktemp("made")).make()


@pytest.fixture
def copy(made, tmp_path):
    shutil.copytree(made.root.parent, tmp_path / "copy", symlinks=True)
    return Copy(tmp_path / "copy")


@pytest.fixture(scope="module")
def quiet(made, tmp_path_factory):
    """The rankings of a run in which nothing happens."""
    folder = tmp_path_factory.mktemp("quiet") / "copy"
    shutil.copytree(made.root.parent, folder, symlinks=True)
    done = Copy(folder).start("run")
    assert done.returncode == 0, done.stderr
    return Copy(folder)


def test_the_frozen_state_is_accepted_and_the_run_stores_what_the_count_needs(quiet):
    held = load(quiet.rankings)
    assert held["inputs_sha256"] == {
        "export": run.sha256(quiet.export.read_bytes()),
        "places": run.sha256((DATA / "places.json").read_bytes()),
        "rule": run.sha256((quiet.root / run.RULE).read_bytes()),
    }
    assert len(held["freeze_commit"]) == 40
    assert len(held["rows"]) == 2 * len(held["arms"]) == 20


def test_files_swapped_during_the_run_and_put_back_change_no_ranking(copy, quiet):
    swap = f"""
from pathlib import Path
file, kept = Path({HEADINGS!r}), Path("../kept.json")
if call == 106:
    kept.write_bytes(file.read_bytes())
    body = __import__("json").loads(file.read_bytes())
    file.write_text(__import__("json").dumps(dict(zip(body, reversed(body.values())))), encoding="utf-8")
if call == 150:
    file.write_bytes(kept.read_bytes())
"""
    done = copy.start("run", during=swap)
    assert done.returncode == 0, done.stderr
    assert copy.rows() == quiet.rows()


def test_the_run_needs_no_frozen_file_from_the_disk_once_all_were_read(copy, quiet):
    """All of them are gone from the moment `gh` is asked until the last passage is embedded."""
    names = " ".join([run.RULE, run.EXPORT, *(n for n in run.listed((copy.root / run.RULE).read_bytes()) if not n.startswith("e5/"))])
    copy.github(f"tar -cf ../away.tar {names} && rm {names}\n{GH['there']}")
    back = "import subprocess\nif call == 636:\n    subprocess.run(['tar', '-xf', '../away.tar'], check=True)"
    done = copy.start("run", during=back)
    assert done.returncode == 0, done.stderr
    assert copy.rows() == quiet.rows()


def test_the_run_takes_the_test_from_the_checked_bytes_too(copy):
    test = "experiments/context-search/wilcoxon.py"
    copy.github(f"cp {test} ../kept.py && sed 's/^CAP = 30/CAP = 25/' ../kept.py > {test}\n{GH['there']}")
    look = f"import score, shutil\nfrom pathlib import Path\nif call == 300:\n    Path('../cap').write_text(str(score.CAP))\n    shutil.copy('../kept.py', {test!r})"
    done = copy.start("run", during=look)
    assert done.returncode == 0, done.stderr
    assert (copy.root.parent / "cap").read_text(encoding="utf-8") == "30"


def test_a_stored_compiled_file_decides_nothing(copy, quiet):
    """Python takes a .pyc for the source if size and second agree, and Git does not see it."""
    file = copy.root / ARMS
    true, when = file.read_text(encoding="utf-8"), file.stat().st_mtime
    file.write_text(true.replace("SEED = 20261228", "SEED = 20261229"), encoding="utf-8")
    os.utime(file, (when, when))
    py_compile.compile(str(file))
    file.write_text(true, encoding="utf-8")
    os.utime(file, (when, when))
    done = copy.start("run")
    assert done.returncode == 0, done.stderr
    assert copy.rows() == quiet.rows()


@pytest.mark.parametrize(
    ("change", "named"),
    [
        (f'Path({ARMS!r}).write_text("x = 1", encoding="utf-8")', ARMS),
        (f'Path({run.EXPORT!r}).write_text("{{}}", encoding="utf-8")', "export.json"),
        (f"Path({HEADINGS!r}).unlink()", HEADINGS),
        ('Path("new.txt").write_text("x", encoding="utf-8")', "the working tree"),
        (f'Path({ARMS!r}).write_text("x = 1", encoding="utf-8"); subprocess.run("git commit -qam during", shell=True, check=True)', "HEAD"),
        ('subprocess.run("git commit -q --allow-empty -m during", shell=True, check=True)', "HEAD"),
        ('next(Path("../hub").rglob("model.safetensors")).write_text("others", encoding="utf-8")', "e5/model.safetensors"),
    ],
)
def test_what_changes_during_the_run_and_stays_stores_nothing(copy, change, named):
    said = copy.refused(during=f"from pathlib import Path\nimport subprocess\nif call == 300:\n    {change}")
    assert "changed during the run, nothing is stored" in said and named in said


def test_a_sheet_in_which_no_question_counts_stores_nothing(copy):
    copy.questions(export({"a1": task(fertig=False)}))
    assert "no question of the sheet counts" in copy.refused()


def test_a_second_run_over_a_stored_one_is_refused(copy):
    copy.rankings.write_text("{}", encoding="utf-8")
    copy.commit("a run")
    assert "no run is repeated" in copy.refused()


def test_a_dirty_tree_is_refused(copy):
    copy.git("config", "status.showUntrackedFiles", "no")
    (copy.root / "new.txt").write_text("x", encoding="utf-8")
    assert "not clean" in copy.refused()


# --- the frozen files ------------------------------------------------------------------------------------


def test_a_changed_frozen_file_is_refused_by_name(copy):
    file = copy.root / ARMS
    file.write_text(file.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    copy.commit("change")
    assert copy.refused() == f"refused: not as rule.md froze it: {ARMS}"


@pytest.mark.parametrize("name", [n for n in run.FROZEN if n.endswith(".py") and not n.endswith("/run.py")] + [HEADINGS, "experiments/context-search/data/lines-ours.json"])
def test_a_missing_file_is_named_before_anything_is_loaded(copy, name):
    (copy.root / name).unlink()
    asked = [copy.refused("run"), copy.refused("check", run.EXPORT)]
    copy.commit("one file less")
    asked += [copy.refused("run"), copy.refused("check", run.EXPORT)]
    assert set(asked) == {f"refused: missing, and nothing works without it: {name}"}


def test_a_changed_or_missing_file_of_e5_is_refused_before_it_is_loaded(copy):
    weights = copy.e5 / "model.safetensors"
    weights.write_text("others", encoding="utf-8")
    assert copy.refused(during="raise RuntimeError") == "refused: not as rule.md froze it: e5/model.safetensors"
    weights.unlink()
    assert copy.refused(during="raise RuntimeError") == "refused: not as rule.md froze it: e5/model.safetensors"


# --- the freeze commit -----------------------------------------------------------------------------------


def freeze_again(copy):
    """A frozen file changes and rule.md is written anew."""
    file = copy.root / ARMS
    file.write_text(file.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert copy.start("freeze").returncode == 0


def test_a_new_hash_after_the_questions_is_refused(copy):
    freeze_again(copy)
    copy.commit("change and freeze again")
    copy.push()
    assert "changed after the questions were in" in copy.refused()


def test_a_freeze_after_the_questions_were_seen_and_taken_out_again_is_refused(copy):
    copy.export.unlink()
    freeze_again(copy)
    copy.commit("without the questions, and frozen again")
    copy.push()
    copy.questions()
    assert "changed after the questions were in" in copy.refused()


def test_a_rule_that_git_is_told_not_to_look_at_is_refused(copy):
    copy.git("update-index", "--assume-unchanged", run.RULE)
    freeze_again(copy)
    copy.git("add", ARMS)
    copy.git("commit", "-q", "-m", "the change without the rule")
    assert "rule.md is not the one of the freeze commit" in copy.refused()


@pytest.mark.parametrize(
    ("settings", "why"),
    [
        ({"remote.origin.url": "../remote.git"}, "a folder"),
        ({"remote.origin.url": GITHUB, "url.../.insteadOf": "https://github.com/erhanuenlue/"}, "read somewhere else"),
        ({"remote.origin.url": GITHUB, "url.../.pushInsteadOf": "https://github.com/erhanuenlue/"}, "written somewhere else"),
        ({"remote.origin.url": GITHUB, "remote.origin.pushurl": "../remote.git"}, "written somewhere else"),
        ({"remote.origin.url": GITHUB, "url.git@github.com:erhanuenlue/tarifhub.git .pushInsteadOf": GITHUB}, "a blank at the end"),
        ({"remote.origin.url": "git@github.com/erhanuenlue/tarifhub.git"}, "a slash: a folder of this name"),
        ({"remote.origin.url": "https://github.com/erhanuenlue/another.git"}, "another repository"),
        ({"remote.origin.url": "https://github.com.example.org/erhanuenlue/tarifhub.git"}, "another host"),
    ],
)
def test_an_origin_that_is_not_this_repository_on_github_is_refused(copy, settings, why):
    for name, value in settings.items():
        copy.git("config", name, value)
    assert "origin is not github.com/erhanuenlue/tarifhub" in copy.refused(addresses=None), why


@pytest.mark.parametrize("url", [GITHUB, "https://github.com/erhanuenlue/tarifhub", "git@github.com:erhanuenlue/tarifhub.git", "ssh://git@github.com/erhanuenlue/tarifhub.git"])
def test_every_address_of_this_repository_is_accepted_and_the_api_is_asked_next(copy, url):
    copy.git("config", "remote.origin.url", url)
    copy.github("not there")  # the API is asked before git: no test reaches the network
    assert "is not in erhanuenlue/tarifhub on GitHub" in copy.refused(addresses=None)


def test_without_an_answer_of_the_api_it_stops_and_says_so(copy):
    copy.github("no network")
    assert "the GitHub API could not be asked for the freeze commit: error connecting to api.github.com" in copy.refused()
    only_git = copy.root.parent / "only-git"
    only_git.mkdir()
    (only_git / "git").symlink_to(shutil.which("git"))
    assert "the GitHub API could not be asked for the freeze commit: gh is not installed" in copy.refused(path=str(only_git))


def test_a_freeze_commit_on_no_branch_of_github_is_refused(copy):
    subprocess.run(["git", "--git-dir", str(copy.remote), "update-ref", "-d", "refs/heads/work"], check=True)
    assert "is on no branch on GitHub" in copy.refused()


def test_the_frozen_list_names_what_the_rule_asks_for():
    names = {Path(n).name for n in run.listed((ROOT / run.RULE).read_bytes())}
    asked = {"passages.json", "texts.json", "places.json", "headings.json", "line-instruction.txt", "published-instruction.txt"}
    lines = {"lines-ours.json", "lines-published.json", "lines-local.json"}
    assert asked | lines | {"retrieval.py", "arms.py", "run.py", "wilcoxon.py", "score.py", "model.safetensors", "tokenizer.json"} <= names
    assert load(DATA / "places.json")[SENTENCE]
