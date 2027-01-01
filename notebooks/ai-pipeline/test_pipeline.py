"""Tests of the notebook's helpers and of what is stored. No key, no network, no model is asked.

    uv run --project services/ingestion --frozen --extra ai --with-requirements notebooks/ai-pipeline/requirements.txt \\
        --with pytest pytest notebooks/ai-pipeline -q

Most need nothing but the repository. The last one drives the product's real route for steps 6 to 8 with a scripted
provider in place of Claude, to see its locks, cost books and run records at work on this system; it needs pdftotext,
the BAG originals and the search model and is skipped without them. PIPELINE_ALLES=1 (the workflow) turns that skip
into a failure.
"""

from __future__ import annotations

import contextlib
import html
import json
import os
import re
import shlex
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pipeline as p

HERE = Path(__file__).resolve().parent
NOTEBOOK = json.loads((HERE / "TarifHub_AI_Pipeline.ipynb").read_text(encoding="utf-8"))
CODE = [c for c in NOTEBOOK["cells"] if c["cell_type"] == "code"]
PROSE = "\n".join("".join(c["source"]) for c in NOTEBOOK["cells"] if c["cell_type"] == "markdown")
README = (HERE / "README.md").read_text(encoding="utf-8")
WORKFLOW = (p.ROOT / ".github/workflows/pipeline-notebook.yml").read_text(encoding="utf-8")
STORED = {f.name: json.loads(f.read_text(encoding="utf-8")) for f in sorted(p.STORE.glob("*.json"))}
EVERYTHING = p.Machine(
    pdftotext="26.02.0", originals=(7, 7), e5=True, ollama=[p.READER_MODEL, p.AGENT_MODEL],
    keys={"ANTHROPIC_API_KEY": True, "OPENAI_API_KEY": True},
)


@pytest.fixture(autouse=True)
def _own_state(monkeypatch, tmp_path):
    """Each test has its own state, environment and folder."""
    before = dict(os.environ)
    monkeypatch.setattr(p, "STATE", p._State(folder=tmp_path, run_id="nb-test", machine=EVERYTHING))
    yield
    os.environ.clear()
    os.environ.update(before)


@pytest.fixture
def shown(monkeypatch) -> list[str]:
    """What the helpers display, as plain text, in order."""
    said: list[str] = []
    monkeypatch.setattr(p, "emit", lambda markup, plain: said.append(plain))
    return said


def machine(**changes) -> p.Machine:
    return p.Machine(**{**EVERYTHING.__dict__, **changes})


# --- the label: stored never as computed, a failure never as a success ---------------------------------


def test_a_computed_step_says_so_with_time_system_model_and_run(shown):
    result = p.step("1", lambda: {"lauf": {"modell": "ein-modell", "run_id": "ca-1", "kosten_usd": 0.5}, "x": (1, 2)})
    assert result.live and result.data["x"] == [1, 2]
    first = shown[0]
    assert first.startswith(p.LIVE) and p.STORED not in first
    assert "Modell: ein-modell" in first and "Lauf-ID: ca-1" in first and "USD 0.5000" in first and p.system() in first


def test_a_failure_is_said_and_then_the_stored_output_stands_under_its_own_label(shown):
    def broken():
        raise p.Failed("der Schlüssel wurde abgelehnt")

    result = p.step("1", broken)
    assert not result.live and result.data == p.stored("1").data
    assert shown[0].startswith("Dieser Schritt ist jetzt gescheitert.") and "der Schlüssel wurde abgelehnt" in shown[0]
    assert shown[1].startswith(p.STORED) and result.origin["run_id"] in shown[1]
    assert not any(p.LIVE in s for s in shown)
    assert not (p.STATE.folder / "ergebnisse").exists()  # nothing of a failed step is kept as a result


def test_an_unexpected_error_is_a_failure_too(shown):
    assert not p.step("10b", lambda: {}["fehlt"]).live
    assert "KeyError" in shown[0]


def test_what_follows_a_stored_step_is_stored_as_well(shown):
    p.STATE.machine = machine(keys={"ANTHROPIC_API_KEY": False, "OPENAI_API_KEY": False}, ollama=None)
    for before in ("2", "4"):
        p.STATE.results[before] = p.Result(before, True, {}, {})
    asked = []
    results = [p.step(k, lambda: asked.append(1)) for k in p.MODEL_STEPS]
    assert not asked and not any(r.live for r in results)
    assert len({r.origin["run_id"] for r in results}) == 1  # one run, never parts of two
    assert all(s.startswith(p.STORED) and "Nicht jetzt gerechnet, denn: kein Schlüssel für Claude" in s for s in shown)


def test_a_step_does_not_run_before_the_one_it_needs(shown):
    result = p.step("3", lambda: pytest.fail("must not run"))
    assert not result.live and "Schritt 2 ist in diesem Kernel noch nicht gelaufen" in shown[0]


def test_a_failed_local_run_shows_the_stored_local_run_and_names_its_model(shown):
    p.STATE.way, p.STATE.results["4"] = "local", p.Result("4", True, {}, {})
    result = p.step("6", lambda: (_ for _ in ()).throw(p.Failed("aus")))
    assert result.origin["modell"] == p.AGENT_MODEL and p.AGENT_MODEL in shown[1]


@pytest.mark.parametrize(
    ("changes", "computed"),
    [
        ({}, set(p.STEPS)),
        ({"keys": {"ANTHROPIC_API_KEY": False, "OPENAI_API_KEY": True}}, set(p.STEPS)),  # the local model answers
        ({"keys": {"ANTHROPIC_API_KEY": False}, "ollama": None}, {"1", "2", "3", "4", "5", "9", "10a", "10b"}),
        ({"e5": False}, {"1", "10b"}),
        ({"originals": (6, 7)}, {"10b"}),
        ({"pdftotext": None}, {"10b"}),
    ],
)
def test_the_plan_names_exactly_the_steps_the_machine_can_run(changes, computed):
    p.STATE.machine = machine(**changes)
    assert {k for k in p.STEPS if p.blocked(k) is None} == computed


def test_who_answers():
    assert p.route() == ("claude", "")
    p.STATE.machine = machine(keys={"ANTHROPIC_API_KEY": False})
    assert p.route()[0] == "local"
    p.STATE.way = "claude"
    assert p.route()[0] is None and "nicht gesetzt" in p.route()[1]
    p.STATE.way = "stored"
    assert all(p.blocked(k) for k in p.STEPS)


# --- settings, words, keys -----------------------------------------------------------------------------


def test_no_foreign_setting_or_database_reaches_the_product(tmp_path):
    os.environ.update(
        TARIFHUB_DB_URL="sqlite:////fremd/al.db", TARIFHUB_EVIDENCE_APPROVALS="/fremd", OTEL_EXPORTER_OTLP_ENDPOINT="http://x",
        TARIFHUB_ANALYST_OLLAMA="http://127.0.0.1:9", TARIFHUB_ANALYST_PROVIDER="claude",
    )
    p.settings(tmp_path)
    mine = {k: v for k, v in os.environ.items() if k.startswith(("TARIFHUB_", "OTEL_"))}
    assert not any("fremd" in v for v in mine.values()) and "OTEL_EXPORTER_OTLP_ENDPOINT" not in mine
    assert "TARIFHUB_ANALYST_PROVIDER" not in mine and mine["TARIFHUB_ANALYST_OLLAMA"] == "http://127.0.0.1:9"
    for name in ("TARIFHUB_DB_URL", "TARIFHUB_ANALYST_STORE_URL"):
        assert mine[name].removeprefix("sqlite:///").startswith(tmp_path.as_posix())


def test_an_error_shows_no_folder_and_no_key():
    said = p.in_words(ValueError(f"{Path.home() / 'x'} {p.ROOT / 'y'} {'sk-' + 'ant-abcdefgh123456'}"))
    assert str(Path.home()) not in said and "abcdefgh123456" not in said and "<Projekt>" in said


def test_a_refused_key_is_said_in_plain_words():
    class Response:
        status_code = 200

        @staticmethod
        def json():
            return {"outcome": "provider_error", "detail": "http_401", "answer": None, "run_id": "ca-1", "notice": None}

    with pytest.raises(p.Failed, match="hat den Schlüssel abgelehnt"):
        p.answered(Response)


def test_the_pinned_pdftotext_comes_before_any_other(tmp_path, monkeypatch):
    (tmp_path / "env/bin").mkdir(parents=True)
    (tmp_path / "env/bin/pdftotext").write_text("", encoding="utf-8")
    monkeypatch.setattr(p, "POPPLER", tmp_path)
    before = os.environ["PATH"]
    p.pinned_poppler_first()
    p.pinned_poppler_first()
    assert os.environ["PATH"] == str(tmp_path / "env/bin") + os.pathsep + before


# --- what native Windows lacks -------------------------------------------------------------------------


def test_the_file_lock_keeps_a_second_holder_out_and_lets_him_in_later(tmp_path):
    locks, file = p._FileLocks(), tmp_path / "book.lock"
    order = []
    with file.open("a") as first, file.open("a") as second, (tmp_path / "other").open("a") as other:
        locks.flock(first.fileno(), locks.LOCK_EX)
        locks.flock(other.fileno(), locks.LOCK_EX | locks.LOCK_NB)  # another file is free
        with pytest.raises(BlockingIOError):
            locks.flock(second.fileno(), locks.LOCK_EX | locks.LOCK_NB)

        def wait():
            locks.flock(second.fileno(), locks.LOCK_EX)
            order.append("second")
            locks.flock(second.fileno(), locks.LOCK_UN)

        thread = threading.Thread(target=wait)
        thread.start()
        order.append("first")
        locks.flock(first.fileno(), locks.LOCK_UN)
        thread.join(timeout=10)
        assert order == ["first", "second"] and not thread.is_alive()
        locks.flock(first.fileno(), locks.LOCK_EX | locks.LOCK_NB)  # free again


def test_the_folder_lock_answers_as_the_products_own(tmp_path):
    held = p._folder_lock()
    with held(tmp_path / "a/ledger.jsonl") as one, held(tmp_path / "a/other.jsonl") as two, held(tmp_path / "b/ledger.jsonl") as three:
        assert (one, two, three) == (True, False, True)
    with held(tmp_path / "a/ledger.jsonl") as again:
        assert again


def test_the_product_modules_load_where_fcntl_is_missing(tmp_path):
    """In a process of its own: without fcntl the replacements stand before the first product module."""
    script = (
        "import sys; sys.modules['fcntl'] = None; sys.path[:0] = [%r, %r]\n"
        "import pipeline, pathlib; pipeline.replace_for_windows()\n"
        "import agent_search, evidence_agent, generation\n"
        "assert generation._ledger_lock.in_process and agent_search.fcntl.locks\n"
        "folder = pathlib.Path(sys.argv[1])\n"
        "with agent_search._locked(folder / 'x.lock'), generation._ledger_lock(folder / 'l.jsonl') as held: print(held)\n"
    ) % (str(HERE), str(p.TOOLS))
    done = subprocess.run([sys.executable, "-c", script, str(tmp_path)], capture_output=True, text=True, check=False)
    assert done.stdout.strip() == "True", done.stderr[-800:]


# --- the checks of step 8 ------------------------------------------------------------------------------


def test_every_cause_of_the_gate_has_its_place_in_the_table():
    sys.path.insert(0, str(p.TOOLS))
    if os.name == "nt":
        p.replace_for_windows()
    import answer_gate  # noqa: PLC0415 - on Windows only after the replacements

    assert set(p.CHECKS) == set(answer_gate.REASONS) - {"missing_evidence"}


def test_a_row_says_which_check_decided_and_never_the_wording():
    run = {
        "answer": {"claims": [
            {"index": 0, "name": "Aussage 1", "text": "sichtbar", "confirmed_by": "brief", "judged": True, "citations": []},
            {"index": 2, "name": "Aussage 3", "text": "sichtbar", "confirmed_by": "judges", "judged": True, "citations": []},
        ]},
        "verification": {"source_check": {"status": "ran"}, "not_released": [
            {"where": "claims", "index": 1, "name": "Aussage 2", "mark": "unconfirmed", "cause": "judge_partly", "reason": "nur teilweise"},
            {"where": "missing_evidence", "index": 0, "name": "Fehlende Evidenz 1", "mark": "unchecked", "cause": "missing_evidence", "reason": "x"},
        ]},
    }
    rows = p.statements(run)
    assert [(r["code"], r["source"], r["second"], r["released"]) for r in rows] == [
        ("bestätigt", "kein Einwand", "nicht gefragt", True),
        ("kein Einwand", "bestätigt", "hält zurück", False),
        ("kein Einwand", "bestätigt", "bestätigt", True),
    ]
    assert "sichtbar" not in json.dumps(rows)


def _checked(first: str, second: str, notice: str | None = None) -> p.Result:
    data = {
        "ki": [["Quellenprüfung", ["openai/a"], first], ["zweite Prüfung", ["openai/b"], second]], "hinweis": notice,
        "zusammenfassung": "0 von 1", "wer": p.who_checked(first, second),
        "zeilen": [{"index": 0, "name": "Aussage 1", "released": False, "code": "", "source": "", "second": "", "reason": "x"}],
    }
    return p.Result("8", True, p.origin(None), data)


@pytest.mark.parametrize(
    ("first", "second", "said", "worked"),
    [
        ("off", "not_asked", "OPENAI_API_KEY ist nicht gesetzt", "nur Code"),
        ("failed", "not_asked", "gefragt, aber kein verwertbares Urteil", "nur Code"),
        ("ran", "failed", "zweite Prüfung: gefragt, aber kein verwertbares Urteil", "Code und eine KI-Prüfung"),
    ],
)
def test_a_missing_and_a_failed_ai_check_are_told_apart(first, second, said, worked, shown):
    result = _checked(first, second, "ein Hinweis")
    result.show()
    assert result.data["wer"].startswith(worked)
    assert any(said in s for s in shown) and "ein Hinweis" in "\n".join(shown)
    assert (first == "off") == any("nicht gesetzt" in s for s in shown)
    assert sum(s.startswith(p.STORED) for s in shown) == 1  # the stored check stands beside, under its label


def test_two_ai_checks_that_ran_need_no_stored_one(shown):
    _checked("ran", "ran").show()
    assert not any(p.STORED in s for s in shown) and p.who_checked("ran", "ran") == p.STEPS["8"][1]


# --- the comparison of two runs, the agent's searches, the plan ----------------------------------------


def _live(key: str, run_id: str) -> p.Result:
    """The stored local step, as if this kernel had just computed it."""
    found = p.stored(key, "local")
    return p.Result(key, True, found.origin | {"run_id": run_id}, found.data)


def _column(shown: list[str], row: str) -> list[str]:
    line = next(x for s in shown for x in s.splitlines() if x.startswith(f"{row} | "))
    return line.split(" | ")[1:]


def test_the_comparison_takes_a_run_whole_or_from_store(shown):
    p.STATE.machine = machine(keys={"ANTHROPIC_API_KEY": False, "OPENAI_API_KEY": True})
    claude, local = p.stored("7").data["aussagen"], p.stored("7", "local").data["aussagen"]
    p.STATE.results = {"6": _live("6", "ca-neu"), "7": p.stored("7"), "8": _live("8", "ca-neu")}  # step 7 ran before 6
    p.show_two_runs()
    assert _column(shown, "Aussagen im Entwurf") == [str(claude), str(local)]
    assert _column(shown, "Herkunft") == [p.STORED, p.STORED] and shown[0].startswith(p.STORED)
    shown.clear()
    del p.STATE.results["7"]  # step 7 left out
    p.show_two_runs()
    shown.clear()
    p.STATE.results = {k: _live(k, "ca-neu") for k in p.MODEL_STEPS}
    p.show_two_runs()
    assert _column(shown, "Herkunft") == [p.STORED, p.LIVE] and _column(shown, "Lauf-ID")[1] == "ca-neu"
    assert _column(shown, "Nicht jetzt gerechnet, denn") == ["in diesem Lauf antwortet das andere Modell", "eben gerechnet"]


def test_both_stored_runs_say_why(shown):
    p.STATE.machine = machine(keys={}, ollama=None)
    p.show_two_runs()
    assert "Nicht jetzt gerechnet, denn: kein Schlüssel für Claude" in shown[0]
    assert all("kein Schlüssel" in why for why in _column(shown, "Nicht jetzt gerechnet, denn"))


def test_no_model_is_said_to_answer_when_the_search_model_is_missing(shown):
    p.STATE.machine = machine(e5=False, keys={"ANTHROPIC_API_KEY": False, "OPENAI_API_KEY": False})
    p.show_two_runs()  # the local model is there, but step 6 cannot run
    assert _column(shown, "Nicht jetzt gerechnet, denn") == ["das Suchmodell fehlt", "das Suchmodell fehlt"]


def test_a_lost_attempt_and_a_refused_search_are_no_part_of_the_draft(shown):
    six = p.stored("6")
    six.data |= {"versuche": 2, "suchen": [
        {"versuch": 1, "ergebnis": "passages", "woerter": "a", "neu": [[1, "x"]]},
        {"versuch": 2, "ergebnis": "refused_repeat", "woerter": "b", "neu": []},
    ]}
    six.show()
    text = "\n".join(shown)
    assert "brauchte 2 Versuche" in text and "Code hat die Suche abgelehnt oder sie ist gescheitert (refused_repeat)" in text
    assert "einmal selbst zu suchen; dazu kamen 0 Passagen" in shown[-1]


def test_no_paid_run_is_announced_when_the_steps_come_from_store(shown):
    p.STATE.machine = machine(e5=False)
    p.show_plan()
    assert "antwortet niemand" in shown[-1] and "kostet etwas" not in shown[-1]


LOCAL_TOO = "Code, das Suchmodell und das kleine lokale Sprachmodell"


@pytest.mark.parametrize(("changes", "four", "eight"), [
    ({}, LOCAL_TOO, "Code und zwei KI-Prüfungen"),
    ({"keys": {"ANTHROPIC_API_KEY": True, "OPENAI_API_KEY": False}}, LOCAL_TOO, "nur Code; die beiden KI-Prüfungen sind ausgeschaltet"),
    ({"ollama": None}, "Code und das Suchmodell", "Code und zwei KI-Prüfungen"),
    # steps 4 and 8 come from store here, and both models and both checks worked in that run
    ({"e5": False, "ollama": None, "keys": {"ANTHROPIC_API_KEY": False, "OPENAI_API_KEY": False}}, LOCAL_TOO, "Code und zwei KI-Prüfungen"),
])
def test_the_plan_names_who_works_on_this_machine(shown, changes, four, eight):
    p.STATE.machine = machine(**changes)
    p.show_plan()
    who = {row[0]: row[2] for row in (line.split(" | ") for line in shown[0].splitlines()) if len(row) == 4}
    assert (who["4"], who["8"]) == (four, eight)
    assert who["1"] == p.STEPS["1"][1]


def test_the_plan_of_the_notebook_is_the_one_of_its_run(shown):
    """Cell "was-da-ist" was made with everything there; its plan is text, so this code has to say the same."""
    p.show_plan()
    saved = next(c for c in CODE if c["id"] == "was-da-ist")["outputs"][-2]["data"]
    assert "".join(saved["text/plain"]) == shown[0]


def test_who_imported_names_only_what_has_just_worked():
    assert p.who_imported(["intfloat/x", p.READER_MODEL]) == "Code, das Suchmodell und das kleine lokale Sprachmodell"
    assert p.who_imported(["intfloat/x"]) == p.STEPS["4"][1]
    # nothing new, or no Ollama: the sentence below the tables says which of the two
    assert p.who_imported([]) == "Code; ein KI-Modell trug diesmal nichts bei"


@pytest.mark.parametrize(("later", "said"), [([], ("fünfzehn", "acht")), ([*p._LATER], ("sechzehn", "neun"))])
def test_step_4_knows_the_tables_with_and_without_the_one_that_came_later(later, said, tmp_path, monkeypatch, shown):
    """The index got a table after the stored run: step 4 counts both states, and a table nobody described stays an error."""
    columns = {name: list(dict.fromkeys([*what[2], "id", "code", "edition", "locator", "indexed_sha256"])) for name, what in p.SAMPLES.items()}
    row = {"tariff_code": "1368", "version": 2, "code": "1368.00", "edition": "2026-07-01", "locator": p._SHOWN_PASSAGE}

    def write(file: str, names: list[str]) -> None:
        with contextlib.closing(sqlite3.connect(tmp_path / file)) as db:
            for name in names:
                own = columns.get(name, ["id"])
                db.execute(f'CREATE TABLE "{name}" ({", ".join(own)})')
                db.execute(f'INSERT INTO "{name}" VALUES ({", ".join("?" * len(own))})', [row.get(c, "1") for c in own])
            db.commit()

    monkeypatch.setattr(p.STATE, "folder", tmp_path)
    monkeypatch.setattr(p, "png", lambda data, width, words: shown.append(words))
    write("al.db", ["tariff", "audit_log"])
    write("store.db", [n for n in (*p.SAMPLES, *p.OTHERS, *later) if n not in ("tariff", "audit_log")])
    counts, rows = p.sample_rows()
    assert set(rows) == {*p.SAMPLES} and set(counts) == {*p.SAMPLES, *p.OTHERS, *later}
    four = p.stored("4")
    four.data |= {"anzahl": counts, "zeilen": rows}
    four.show()
    assert f"mit {said[0]} Tabellen" in shown[0] and any(f"Die übrigen {said[1]} Tabellen" in text for text in shown)
    assert all(any(name in text for text in shown) for name in later)
    write("store.db", ["unbekannt"])
    with pytest.raises(p.Failed, match="andere Tabellen als beschrieben"):
        p.sample_rows()


def test_a_named_folder_is_never_written_to_itself(tmp_path, monkeypatch):
    (tmp_path / "al.db").write_text("fremd", encoding="utf-8")
    os.environ["TARIFHUB_NOTEBOOK_ORDNER"] = str(tmp_path)
    monkeypatch.setattr(p, "look", lambda: EVERYTHING)
    p.start("gespeichert")
    assert p.STATE.folder.parent == tmp_path and (tmp_path / "al.db").read_text(encoding="utf-8") == "fremd"
    assert p.STATE.folder.as_posix() in os.environ["TARIFHUB_DB_URL"]


def test_storing_the_local_run_never_asks_claude(monkeypatch, tmp_path):
    import ausfuehren  # noqa: PLC0415

    os.environ["ANTHROPIC_API_KEY"] = "gesetzt"
    seen = []

    def execute(folder):
        seen.append(os.environ.get("ANTHROPIC_API_KEY"))
        return p_notebook, folder

    p_notebook = ausfuehren.nbformat.v4.new_notebook()
    monkeypatch.setattr(ausfuehren, "execute", execute)
    monkeypatch.setattr(sys, "argv", ["ausfuehren.py", "--speichern-lokal", "--out", str(tmp_path / "x.ipynb")])
    assert ausfuehren.main() == 1  # nothing was computed, so nothing is stored
    assert seen == [None]


def test_the_guard_reads_a_sentence_of_the_commentary_as_the_bags_only_outside_the_model_steps(tmp_path):
    import ausfuehren  # noqa: PLC0415

    said = "Diese Änderungen treten per 1. Juli 2026 in Kraft."
    (tmp_path / "runs").mkdir()
    record = {"answer": {"claims": [{"text": said}, {"text": "Ein eigener, falscher Satz des Modells."}]}, "shown": {"answer": {"claims": []}}}
    (tmp_path / "runs/ca-1.json").write_text(json.dumps(record), encoding="utf-8")
    with contextlib.closing(sqlite3.connect(tmp_path / "store.db")) as db:
        db.execute("CREATE TABLE analyst_index_v3_passage (text TEXT)")
        db.execute("INSERT INTO analyst_index_v3_passage VALUES (?)", (f"2.2 Titel {said}",))
        db.commit()
    assert ausfuehren.leaks(said, tmp_path) == ["der Wortlaut einer zurückgehaltenen Aussage"]
    assert ausfuehren.leaks(said, tmp_path, shows_commentary=True) == []
    assert ausfuehren.leaks("x Ein eigener, falscher Satz des Modells. x", tmp_path, shows_commentary=True)


@pytest.mark.parametrize(("cell", "stored"), [("passagen", True), ("entwurf", False), ("zwei-laeufe", False)])
def test_the_guard_reads_every_cell_of_the_notebook_by_what_it_shows(cell, stored, tmp_path, monkeypatch):
    """The checks withheld a sentence the model had copied from the commentary: step 2 may show it, a model's step not."""
    import ausfuehren  # noqa: PLC0415

    said, run = "Ein Satz, den der Kommentar des BAG genau so enthält.", tmp_path / "lauf"
    (run / "runs").mkdir(parents=True)
    record = {"answer": {"claims": [{"text": said}]}, "shown": {"answer": {"claims": []}}}
    (run / "runs/ca-1.json").write_text(json.dumps(record), encoding="utf-8")
    with contextlib.closing(sqlite3.connect(run / "store.db")) as db:
        db.execute("CREATE TABLE analyst_index_v3_passage (text TEXT)")
        db.execute("INSERT INTO analyst_index_v3_passage VALUES (?)", (said,))
        db.commit()
    shutil.copytree(p.STORE, run / "ergebnisse")
    notebook = ausfuehren.nbformat.read(HERE / "TarifHub_AI_Pipeline.ipynb", as_version=4)
    shows = next(c for c in notebook.cells if c["id"] == cell)
    shows.outputs.append(ausfuehren.nbformat.v4.new_output("display_data", {"text/html": f"<p>{said}</p>"}))
    monkeypatch.setattr(ausfuehren, "NOTEBOOK", tmp_path / "neu.ipynb")
    monkeypatch.setattr(p, "STORE", tmp_path / "gespeichert")
    found = ausfuehren.store(notebook, run, local=False)
    assert found == ([] if stored else [f"neu.ipynb, Zelle {cell}: der Wortlaut einer zurückgehaltenen Aussage"])
    assert (tmp_path / "neu.ipynb").is_file() is stored


# --- what is stored ------------------------------------------------------------------------------------

# Corrections of pipeline.py after the stored runs of 28 December 2026, now and then: the rounding of an earlier cost,
# two sentences for rare cases that did not occur in them, the type every output goes out as, the table the index got
# later, the colours that a dark page made unreadable, and who works in a step of the plan. The tests below hold that nothing
# else changed and that the notebook shows exactly what this code makes of the stored steps. The next stored run empties this table.
CORRECTED_SINCE = (
    ('COST_SEEN = "0.62"', 'COST_SEEN = "0.63"'),  # the sum is 0.624991
    ('"Code; ein KI-Modell trug diesmal nichts bei"', '"Code; Vektoren und Lesungen waren schon da"'),
    (
        '''    if (why := blocked("6")) is None and chosen not in (None, way):
        why = "in diesem Lauf antwortet das andere Modell"
    why = why or (six.reason if six else None) or "die Schritte 6 bis 8 liefen in diesem Kernel nicht als ein Lauf"
''',
        '''    if chosen not in (None, way):
        why = "in diesem Lauf antwortet das andere Modell"
    else:
        why = blocked("6") or (six.reason if six else None) or "die Schritte 6 bis 8 liefen in diesem Kernel nicht als ein Lauf"
''',
    ),
    (
        '''    """One output: HTML and its text. The HTML goes out as Markdown, which may hold it, because GitLab puts text/html
    into a box of 150 pixels and cuts a longer table off. In one line, so that an empty line does not end the block."""
    from IPython.display import display  # noqa: PLC0415 - the tests read the helpers without a kernel

    display({"text/markdown": markup.replace("\\n", "&#10;"), "text/plain": plain}, raw=True)
''',
        '''    """One output: HTML and its text."""
    from IPython.display import display  # noqa: PLC0415 - the tests read the helpers without a kernel

    display({"text/html": markup, "text/plain": plain}, raw=True)
''',
    ),
    (
        '''# Came to the product after the stored run of 28 December 2026, which therefore has fifteen tables and not sixteen.
_LATER = {f"{_INDEX}stated_date": "jedes Datum, das je für ein Dokument angegeben wurde"}
''',
        "",
    ),
    ("    if set(counts) - {*_LATER} != {*SAMPLES, *OTHERS}:\n", "    if set(counts) != {*SAMPLES, *OTHERS}:\n"),
    (
        '''    others = OTHERS | {name: what for name, what in _LATER.items() if name in counts}
    all_of_them, rest = ("sechzehn", "neun") if len(others) > len(OTHERS) else ("fünfzehn", "acht")
    drawing("datenmodell", f"Das Datenmodell: zwei SQLite-Dateien mit {all_of_them} Tabellen;''',
        '''    drawing("datenmodell", "Das Datenmodell: zwei SQLite-Dateien mit fünfzehn Tabellen;''',
    ),
    (
        '''for name, what in others.items()], ("Tabelle", "Wozu", "Zeilen"), f"Die übrigen {rest} Tabellen")''',
        '''for name, what in OTHERS.items()], ("Tabelle", "Wozu", "Zeilen"), "Die übrigen acht Tabellen")''',
    ),
    (
        '''# HTML with a plain text beside it. GitHub drops the colours, so nothing is said by a colour alone. GitLab keeps them, on a
# light or a dark page, so what sets a colour sets its ground too. The colours are those of docs/brand/tokens.css.
''',
        '''# HTML with a plain text beside it: GitLab and GitHub show the first and drop its colours, so nothing is said
# by a colour alone. The colours are those of docs/brand/tokens.css.
''',
    ),
    ('<code style="background:{GROUND};color:{NAVY};font-weight:600">', '<code style="color:{NAVY};font-weight:600">'),
    ('f"<em>{text}</em>"', """f'<span style="color:{SLATE}"><em>{text}</em></span>'"""),
    ("background:{GROUND};color:{SLATE};border:1px", "background:{GROUND};border:1px"),
    (
        '''def who_works(key: str) -> str:
    """Who will work in a step of this run, or who worked in the stored one it will show."""
    if blocked(key):
        return stored(key, _stored_way(key)).data.get("wer") or STEPS[key][1]
    if key == "4" and READER_MODEL in (STATE.machine.ollama or []):
        return who_imported(["e5", READER_MODEL])
    if key == "8" and not STATE.machine.keys.get("OPENAI_API_KEY"):
        return "nur Code; die beiden KI-Prüfungen sind ausgeschaltet"
    return STEPS[key][1]


def show_plan() -> None:
    """Per step who works, whether it will be computed, and what a run with a key costs."""
    rows = []
    for key, (title, _) in STEPS.items():
        why = blocked(key)
        rows.append((key, title, who_works(key), f"aus''',
        '''def show_plan() -> None:
    """Per step whether it will be computed, and what a run with a key costs."""
    rows = []
    for key, (title, worked) in STEPS.items():
        why = blocked(key)
        rows.append((key, title, worked, f"aus''',
    ),
)


def test_every_step_is_stored_with_its_origin():
    wanted = {p._file(k).name for k in p.STEPS} | {p._file(k, "local").name for k in p.MODEL_STEPS}
    assert set(STORED) == wanted
    for name, record in STORED.items():
        origin = record["herkunft"]
        assert record["schema"] == p.SCHEMA and p.STEPS[record["schritt"]][0] == record["titel"], name
        assert datetime.fromisoformat(origin["zeit"]).tzinfo and origin["system"] and origin["run_id"], name
        assert re.fullmatch(r"[0-9a-f]{40}", origin["commit"]), name
        assert origin["versionen"]["pdftotext"] == p.PDFTOTEXT_VERSION, name


def test_the_stored_outputs_and_the_notebook_come_from_this_code(tmp_path, monkeypatch):
    """An output made by other code than the one beside it would be a claim nobody can check."""
    source = Path(p.__file__).read_text(encoding="utf-8")
    for now, then in CORRECTED_SINCE:
        assert source.count(now) == 1
        source = source.replace(now, then)
    (tmp_path / "pipeline.py").write_text(source, encoding="utf-8", newline="\n")
    monkeypatch.setattr(p, "__file__", str(tmp_path / "pipeline.py"))
    assert {r["herkunft"]["code_sha256"] for r in STORED.values()} == {p.code_sha256()}
    claude = {r["herkunft"]["notebook_lauf"] for n, r in STORED.items() if "-lokal" not in n}
    assert len(claude) == 1  # one run made all of them, and it is the committed notebook's
    outputs = json.dumps([c["outputs"] for c in CODE], ensure_ascii=False)
    assert claude.pop() in outputs


def _without_the_moment(label: dict[str, str]) -> dict[str, str]:
    """A label without its time, system and run ID, which are those of the process that made it."""
    moment = r"\d\d\.\d\d\.\d{4}, \d\d:\d\d Uhr \(UTC[+-]\d\d:\d\d\) · [^·<\n]+?(?= · )"
    return {kind: re.sub(r"Lauf-ID: [\w-]+", "Lauf-ID", re.sub(moment, "Zeit · System", text)) for kind, text in label.items()}


def test_what_sets_a_colour_sets_its_ground():
    """GitLab shows the notebook on a light or a dark page: a colour without a ground, or a ground without one, is lost there."""
    styles = re.findall(r'style="([^"]*)"', "".join("".join(o["data"].get("text/markdown", "")) for c in CODE for o in c["outputs"]))
    set_here = [{rule.partition(":")[0].strip() for rule in style.split(";")} & {"color", "background"} for style in styles]
    assert {"color", "background"} in set_here and all(len(both) != 1 for both in set_here)


def test_the_notebook_shows_exactly_what_this_code_makes_of_the_stored_steps(monkeypatch):
    """Every label, table, text and picture, byte for byte, in the state of the author's kernel."""
    import IPython.display  # noqa: PLC0415

    made: list[dict] = []
    monkeypatch.setattr(IPython.display, "display", lambda data, **_: made.append(data))
    p.STATE.results = {k: p.Result(k, True, p.stored(k).origin, p.stored(k).data) for k in p.STEPS}
    compared = []
    for cell in CODE:
        made.clear()
        saved = [{kind: "".join(text) for kind, text in o["data"].items()} for o in cell["outputs"]]
        if step := re.search(r'\bp\.step\("(\w+)"', "".join(cell["source"])):
            p.label(p.STATE.results[step[1]])
            p.STATE.results[step[1]].show()
        elif cell["id"] == "zwei-laeufe":
            p.show_two_runs()
            made[0], saved[0] = _without_the_moment(made[0]), _without_the_moment(saved[0])
        else:  # the start and the end say what this very process sees
            assert not any("text/html" in s for s in saved), cell["id"]
            continue
        assert made == saved, cell["id"]
        compared.append(cell["id"])
    assert len(compared) == len(p.STEPS) + 1
    four = STORED["schritt-04.json"]["daten"]
    assert p.who_imported(four["lauf"]["modell"]) == four["wer"]


@pytest.mark.parametrize("name", sorted(STORED))
def test_every_stored_output_can_be_shown(name, shown, monkeypatch):
    monkeypatch.setattr(p, "png", lambda data, width, words: shown.append(words))
    way = "local" if name.endswith("-lokal.json") else "claude"
    p.stored(STORED[name]["schritt"], way).show()
    assert shown and all(shown)


@pytest.mark.parametrize(("ending", "model"), [("", "claude-opus-5-5"), ("-lokal", p.AGENT_MODEL)])
def test_steps_6_to_8_are_one_run_under_its_own_model(ending, model):
    six, seven, eight = (STORED[f"schritt-0{n}{ending}.json"] for n in (6, 7, 8))
    assert len({r["herkunft"]["run_id"] for r in (six, seven, eight)}) == 1
    assert six["herkunft"]["modell"] == seven["herkunft"]["modell"] == model
    assert all(m.startswith("openai/") for m in eight["herkunft"]["modell"])
    assert [state for _, _, state in eight["daten"]["ki"]] == ["ran", "ran"]
    rows = eight["daten"]["zeilen"]
    assert len(rows) == seven["daten"]["aussagen"]
    assert [r["name"] for r in rows if r["released"]] == [c["name"] for c in seven["daten"]["freigegeben"]]
    # a withheld statement: its number, the checks and the reason, no other field
    assert all(set(r) == {"index", "name", "released", "code", "source", "second", "reason"} for r in rows)
    assert "seeking" not in json.dumps(six["daten"]["suchen"])
    # what code gives the model beside the passages: the changes in full, the ready sentences only by name
    assert any("21.6 → 16.6" in line for line in six["daten"]["angaben"]) and "in fester Form" not in json.dumps(six)


def test_the_stored_values_are_the_projects_own():
    approved = json.loads((p.ROOT / "docs/evidence/2026-12-20-evidence-answer/approvals.json").read_text(encoding="utf-8"))
    assert STORED["schritt-04.json"]["daten"]["comparison_key"] == approved["comparison_key"]
    recorded = json.loads((p.TOOLS / "results/2026-12-23-retrieval-transformers-5.25.1.json").read_text(encoding="utf-8"))
    assert STORED["schritt-10a.json"]["daten"]["zeilen"] == [r for r in recorded["summary"] if r["mode"] == "edition_filter"]
    assert STORED["schritt-10b.json"]["daten"] == {"saetze": 38, "unter": [[5, 16], [10, 29], [20, 38]]}
    answer = STORED["schritt-09.json"]["daten"]["antwort"]
    assert answer["model"] == "ohne Modell" and answer["search"]["state"] == "ausgeführt"
    values = {
        e["position"]: (e["from_value"], e["to_value"])
        for position in answer["positions"] for e in position["elements"] if e["kind"] == "value"
    }
    assert values == {"4700.00": ("21.6", "16.6"), "1368.00": ("59.4", "64.4")}
    for code, (before, after) in values.items():  # the table of the introduction says the same
        assert re.search(rf"\| {re.escape(code)} \|[^\n]*\| {before} TP \| {after} TP \|", PROSE)


# --- the committed notebook ----------------------------------------------------------------------------


def _plain(output: dict) -> str:
    found = output.get("data", {}).get("text/plain", output.get("text", ""))
    return "".join(found)


def test_the_committed_notebook_ran_from_its_first_cell_without_an_error():
    assert [c["execution_count"] for c in CODE] == list(range(1, len(CODE) + 1))
    assert not [o for c in CODE for o in c["outputs"] if o["output_type"] in ("error", "stream")]
    assert (HERE / "TarifHub_AI_Pipeline.ipynb").stat().st_size <= 3_000_000


def test_every_output_begins_with_one_of_the_two_labels_and_the_run_of_the_author_computed_all():
    for cell in (c for c in CODE if c["outputs"]):
        assert _plain(cell["outputs"][0]).startswith(p.LIVE), cell["id"]
    last = "\n".join(_plain(o) for o in CODE[-1]["outputs"])
    assert last.count("jetzt gerechnet") == len(p.STEPS) and "aus dem Speicher" not in last


def test_the_first_paragraph_names_the_day_and_the_system_of_that_run():
    origin = STORED["schritt-06.json"]["herkunft"]
    day = datetime.fromisoformat(origin["zeit"])
    assert f"vom {day.day}. Dezember {day.year}" in PROSE and origin["system"].split(",")[0] in PROSE


def test_nothing_private_and_no_forbidden_sign():
    files = [HERE / "README.md", HERE / "TarifHub_AI_Pipeline.ipynb", *p.STORE.glob("*.json"), *HERE.glob("*.py"), *p.PICTURES.glob("*.svg")]
    for file in files:
        written = html.unescape(file.read_text(encoding="utf-8"))
        assert not re.search(r"sk-(?:ant|proj)-[A-Za-z0-9]", written), file.name
        if file.suffix != ".py":
            assert not re.search(r"/Users/|/home/|/var/folders|[A-Z]:\\\\?Users", written), file.name
        assert "\u2014" not in written, f"em-dash in {file.name}"
        if file.suffix == ".ipynb":
            assert "\u00df" not in PROSE, "Swiss spelling"


def test_the_quoted_results_stand_in_the_chapter():
    chapter = (p.ROOT / "docs/architecture/10-quality-and-evaluation.md").read_text(encoding="utf-8")
    for quoted in ("36 of 36", "18 of 19", "21 December 2026", "29 November 2026", "It stays the default, and the agent stays selectable"):
        assert quoted in chapter
    for said in ("36 von 36", "18 von 19", "35 nach dem Urteil"):
        assert said in PROSE


def test_every_link_leads_somewhere():
    for text in (PROSE, README):
        for target in re.findall(r"\]\((?!https?:)([^)\s]+)\)", text):
            path, _, anchor = target.partition("#")
            file = (HERE / path).resolve()
            assert file.exists(), target
            if anchor:
                heads = re.findall(r"^#+ (.+)$", file.read_text(encoding="utf-8"), re.MULTILINE)
                assert anchor in {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in heads}, target


def test_the_readme_the_helpers_and_the_workflow_give_the_same_commands():
    for command in (p.PREPARE, p.START):
        assert command in README
    assert p.PREPARE in WORKFLOW
    assert re.search(r"^permissions:\n  contents: read\n", WORKFLOW, re.MULTILINE) and "secrets." not in WORKFLOW


# --- Jupyter Lab ---------------------------------------------------------------------------------------


def test_jupyter_lab_serves_the_notebook_and_starts_its_kernel(tmp_path):
    """The README's third command on this system, without a browser: the server answers, finds the notebook and
    starts a kernel for it. What the cells do is ausfuehren.py's part."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    given = [*shlex.split(p.START)[-3:], "--no-browser", "--port", str(port), "--ServerApp.port_retries=0", "--IdentityProvider.token=nur-hier"]
    env = os.environ | {"JUPYTER_CONFIG_DIR": str(tmp_path / "config"), "JUPYTER_RUNTIME_DIR": str(tmp_path / "runtime")}
    log = (tmp_path / "lab.log").open("w+", encoding="utf-8")
    server = subprocess.Popen([sys.executable, "-m", *given], cwd=p.ROOT, env=env, stdout=log, stderr=log)

    def ask(method: str, path: str, body: dict | None = None) -> tuple[int, bytes]:
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, method=method, headers={"Authorization": "token nur-hier"})
        with urllib.request.urlopen(request, timeout=10) as answer:
            return answer.status, answer.read()

    try:
        for _ in range(120):
            assert server.poll() is None, (log.seek(0), log.read()[-1500:])[1]
            try:
                status, _ = ask("GET", "/api/status")
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.fail("Jupyter Lab did not answer within a minute")
        notebook = "TarifHub_AI_Pipeline.ipynb"  # Jupyter takes the folder of the named file as its root
        assert json.loads(ask("GET", f"/api/contents/{notebook}?content=0")[1])["type"] == "notebook"
        assert ask("GET", f"/lab/tree/{notebook}")[0] == 200
        status, started = ask("POST", "/api/kernels", {"name": "python3", "path": notebook})
        assert status == 201
        assert ask("DELETE", f"/api/kernels/{json.loads(started)['id']}")[0] == 204
        ask("POST", "/api/shutdown")
        server.wait(timeout=30)
    finally:
        if server.poll() is None:
            server.kill()
        log.close()


# --- the real route with a scripted provider -----------------------------------------------------------


def _parts_or_skip() -> None:
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")  # before anything imports huggingface_hub
    sys.path.insert(0, str(p.TOOLS))
    p.pinned_poppler_first()
    have, want = p.originals()
    lacking = [n for n, there in (("pdftotext", p.pdftotext_version()), ("the originals", have == want), ("the search model", p.e5_present())) if not there]
    if lacking:
        (pytest.fail if os.environ.get("PIPELINE_ALLES") else pytest.skip)(f"missing: {', '.join(lacking)}")


RELEASED = "Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP."
WITHHELD = "Die Position 4700.00 kostet neu 99.9 TP und gilt rückwirkend."


def test_the_real_route_books_locks_and_records_a_scripted_run(tmp_path, monkeypatch):
    """The product's own route, its API to its books, with the two calls of Claude answered by a script: one search,
    then two statements, a true one in the fixed form and a false one. No model is asked and nothing is paid."""
    _parts_or_skip()
    import httpx  # noqa: PLC0415

    os.environ.update(ANTHROPIC_API_KEY="ein-testwert-kein-schluessel", TARIFHUB_NOTEBOOK_ORDNER=str(tmp_path / "mit leerzeichen"))
    os.environ.pop("OPENAI_API_KEY", None)
    p.start("claude")
    sent, refuse = [], []

    def provider(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.anthropic.com"
        body = json.loads(request.content)
        if refuse:
            return httpx.Response(401, json={"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}})
        if request.url.path.endswith("count_tokens"):
            return httpx.Response(200, json={"input_tokens": 1500})
        sent.append(body)
        content, stop = [{"type": "tool_use", "id": "toolu_1", "name": "search_commentary", "input": {"query": "Auftragstaxe Begründung", "seeking": "geheim"}}], "tool_use"
        if len(sent) > 1:
            answer = {"status": "answered", "claims": [{"text": RELEASED, "citations": []}, {"text": WITHHELD, "citations": []}], "missing_evidence": []}
            content, stop = [{"type": "text", "text": json.dumps(answer, ensure_ascii=False)}], "end_turn"
        usage = {"input_tokens": 1500, "output_tokens": 100, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "service_tier": "standard"}
        return httpx.Response(200, json={"id": "msg_1", "type": "message", "role": "assistant", "model": body["model"], "content": content, "stop_reason": stop, "usage": usage})

    monkeypatch.setattr(httpx, "HTTPTransport", lambda *a, **k: httpx.MockTransport(provider))
    import analyst_api  # noqa: PLC0415 - after start(): on Windows its modules need the replacements
    import evidence_agent  # noqa: PLC0415
    import evidence_search  # noqa: PLC0415
    import run_question  # noqa: PLC0415
    from fastapi.testclient import TestClient  # noqa: PLC0415

    imported = subprocess.run(
        [sys.executable, str(p.TOOLS / "analyst_provision.py"), "--import-only", "--manifest", str(p.ROOT / "data/manifests/bag-al.json")],
        capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert imported.returncode == 0, imported.stderr[-500:]
    api = TestClient(analyst_api.app)
    os.environ["TARIFHUB_ANALYST_PROVIDER"] = p.route()[0]
    question = {"positions": ["4700.00"], "from": "2026-01-01", "to": "2026-07-01"}

    run = p.answered(api.post("/api/v1/agent-runs", json=question))
    # what the notebook prints as given to the model is what was sent
    limits = evidence_search.SearchLimits(max_rounds=run["evidence"]["agent_search_rounds"])
    assert sent[0]["system"] == run_question._system_prompt(evidence_agent.CONDITIONS["agent"])
    assert html.escape(run["evidence"]["facts"], quote=False) in sent[0]["messages"][0]["content"]
    assert sent[0]["tools"] == [evidence_agent.search_tool(tuple(run["editions"]), limits)]
    assert run["searches"][0]["arguments"] == {"query": "Auftragstaxe Begründung"}
    # one statement released, one withheld without its wording; the record on disk keeps it
    rows = p.statements(run)
    assert [r["released"] for r in rows] == [True, False] and run["answer"]["claims"][0]["text"] == RELEASED
    assert WITHHELD not in json.dumps(run, ensure_ascii=False) and "geheim" not in json.dumps(run, ensure_ascii=False)
    folder = p.STATE.folder
    assert WITHHELD in (folder / "runs" / f"{run['run_id']}.json").read_text(encoding="utf-8")
    import ausfuehren  # noqa: PLC0415 - the guard before anything is stored finds it

    assert ausfuehren.leaks(f"x {WITHHELD} x", folder) == ["der Wortlaut einer zurückgehaltenen Aussage"]
    # every call reserved before and settled after it, in the notebook's own books
    book = [json.loads(line) for line in (folder / "books/analyst-claude-ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [e["event"] for e in book if e["event"] in ("reserve", "settle")] == ["reserve", "settle"] * 2
    assert run["cost_usd"] == pytest.approx(sum(e["cost_usd"] for e in book if e["event"] == "settle"))

    # the lock is free again, and a refused key is a failure in words at no cost
    refuse.append(True)
    with pytest.raises(p.Failed, match="hat den Schlüssel abgelehnt"):
        p.answered(api.post("/api/v1/agent-runs", json=question))
