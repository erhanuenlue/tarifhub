"""Helpers of the notebook TarifHub_AI_Pipeline.ipynb: everything that is not the pipeline itself.

What stands here: what this machine has, whether a step runs now or is shown from store, the label of
every output, the view of each step (tables, texts, pictures), reading and writing the stored outputs, and
the two replacements native Windows needs. The calls to the project's own code stand in the notebook's cells, where a reader
sees them; nothing in this file cuts, embeds, ranks, prompts, checks or answers.

Two labels exist and no third one: «Echter Lauf» for what this process has just computed, and
«Gespeicherter echter Lauf» for what an earlier real run left in ``gespeichert/``. ``step`` is the only
place that decides between them. A step that fails says so with its reason and then shows the stored
output under the second label.

The notebook works in a temporary folder of its own (databases, cost books, run records) and removes it
when the kernel ends. It never opens the databases in ``~/.local/share/tarifhub``.
"""

from __future__ import annotations

import atexit
import base64
import contextlib
import hashlib
import html
import io
import json
import os
import platform
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import traceback
import types
import urllib.request
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOLS = ROOT / "tools" / "commentary_rag"
STORE = HERE / "gespeichert"
PICTURES = HERE / "bilder"
SCHEMA = "ai-pipeline-notebook/1"

LIVE = "«Echter Lauf»"
STORED = "«Gespeicherter echter Lauf»"

PDFTOTEXT_VERSION = "26.02.0"
POPPLER = Path.home() / ".local" / "share" / "tarifhub" / "poppler"  # as README.md at the top puts it
READER_MODEL = "qwen3:4b-instruct-2507-q4_K_M"  # reads the sections during an import
AGENT_MODEL = "qwen3.5:9b-q4_K_M"  # answers in place of Claude
OLLAMA = "http://127.0.0.1:11434"
LIMIT_USD = "25"  # a ceiling for one run, not a price
COST_SEEN = "0.62"  # steps 6 to 8 with Claude and both checks: docs/evidence/2026-12-26-model-traces
WAYS = {"auto": "auto", "claude": "claude", "lokal": "local", "gespeichert": "stored"}
KEYS = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY")

RUN = "uv run --project services/ingestion --frozen --extra ai --with-requirements notebooks/ai-pipeline/requirements.txt"
PREPARE = f"{RUN} python notebooks/ai-pipeline/vorbereiten.py"
START = f"{RUN} jupyter lab notebooks/ai-pipeline/TarifHub_AI_Pipeline.ipynb"

# Every step: its title and who works in it. The order is the order of the notebook.
STEPS = {
    "1": ("PDF", "Code (pdftotext)"),
    "2": ("Passagen", "Code; der Tokenizer des Suchmodells zählt"),
    "3": ("Vektoren", "das Suchmodell"),
    "4": ("Index und Datenmodell", "Code und das Suchmodell"),
    "5": ("Suche", "Code (Wörter, Verbinden) und das Suchmodell (Sinn)"),
    "6": ("Agent", "das Sprachmodell entscheidet, Code sucht und setzt die Grenzen"),
    "7": ("Entwurf", "das Sprachmodell"),
    "8": ("Prüfung", "Code und zwei KI-Prüfungen"),
    "9": ("Antwort", "Code, kein Sprachmodell"),
    "10a": ("Messung der Suche", "Code und das Suchmodell"),
    "10b": ("Belege unter den ersten Plätzen", "Code"),
}
# What a step needs from the machine, and which step must have run in this kernel before it.
NEEDS = {
    "1": ("originals", "pdftotext"),
    "2": ("originals", "pdftotext", "e5"),
    "3": ("e5",),
    "4": ("originals", "pdftotext", "e5"),
    "5": ("e5",),
    "6": ("model",),
    "7": (),
    "8": (),
    "9": (),
    "10a": ("e5",),
    "10b": (),
}
AFTER = {"3": "2", "4": "2", "5": "3", "6": "4", "7": "6", "8": "6", "9": "4", "10a": "2"}
MODEL_STEPS = ("6", "7", "8")  # the steps a run with another language model leaves other outputs of


class Failed(Exception):
    """A step that cannot go on, with its reason in plain German."""


@dataclass
class Machine:
    """What this computer has, as far as the notebook needs it; names and versions, never a value of a key."""

    pdftotext: str | None = None  # the version
    originals: tuple[int, int] = (0, 0)  # present with the right SHA-256, wanted
    e5: bool = False
    ollama: list[str] | None = None  # the models, None: no answer
    keys: dict[str, bool] = field(default_factory=dict)


@dataclass
class Result:
    """The output of one step: its data and where they come from."""

    key: str
    live: bool
    origin: dict
    data: dict
    reason: str | None = None  # why it was not computed now

    def show(self) -> None:
        """What the step brought, below its label: the same view for a computed and a stored output."""
        VIEWS[self.key](self)


@dataclass
class _State:
    way: str = "auto"
    folder: Path | None = None
    run_id: str = ""
    machine: Machine = field(default_factory=Machine)
    results: dict[str, Result] = field(default_factory=dict)
    commit: str | None = None


STATE = _State()


# --- the start -----------------------------------------------------------------------------------------


def start(way: str = "auto") -> None:
    """Prepare this process: its own folder and settings, the search path, the pinned pdftotext and, on
    Windows, the two replacements. Then look at what the machine has."""
    if way not in WAYS:
        raise ValueError(f"WEG ist {', '.join(repr(w) for w in WAYS)}, nicht {way!r}")
    _project_environment()
    named = os.environ.get("TARIFHUB_NOTEBOOK_ORDNER")
    if named:
        Path(named).mkdir(parents=True, exist_ok=True)
    # always a new folder, also inside a named one: no file that is there already is opened or written
    folder = Path(tempfile.mkdtemp(prefix="tarifhub-notebook-", dir=named or None))
    if not named:  # in a named folder the run's files stay for the caller
        atexit.register(shutil.rmtree, folder, ignore_errors=True)
    settings(folder)
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    pinned_poppler_first()
    if os.name == "nt":
        replace_for_windows()
    STATE.way, STATE.folder, STATE.results = WAYS[way], folder, {}
    STATE.run_id = f"nb-{datetime.now().astimezone():%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:6]}"
    STATE.machine = look()
    STATE.commit = product_commit()


def settings(folder: Path) -> None:
    """The project's settings for this process alone: every TARIFHUB_ variable of the caller is dropped
    except the address of Ollama, so that neither a foreign database nor a foreign approval file is read."""
    ollama = os.environ.get("TARIFHUB_ANALYST_OLLAMA") or OLLAMA
    kept = {"TARIFHUB_NOTEBOOK_ORDNER": os.environ.get("TARIFHUB_NOTEBOOK_ORDNER")}
    for name in [n for n in os.environ if n.upper().startswith(("TARIFHUB_", "OTEL_"))]:
        del os.environ[name]
    os.environ.update({k: v for k, v in kept.items() if v})
    os.environ.update(
        TARIFHUB_DB_URL=f"sqlite:///{(folder / 'al.db').as_posix()}",
        TARIFHUB_ANALYST_STORE_URL=f"sqlite:///{(folder / 'store.db').as_posix()}",
        TARIFHUB_ANALYST_RUNS=str(folder / "runs"),
        TARIFHUB_ANALYST_BOOKS=str(folder / "books"),
        TARIFHUB_ANALYST_CACHE=str(folder / "cache"),
        TARIFHUB_ANALYST_OLLAMA=ollama,
        TARIFHUB_ANALYST_LIMIT_USD=LIMIT_USD,
        HF_HUB_OFFLINE="1",  # nothing is downloaded behind the reader's back
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        PYTHONUTF8="1",  # for the child process of the import
    )


def _project_environment() -> None:
    """Say how to start when the notebook runs in a Jupyter that does not have the project's packages."""
    missing = []
    for name in ("tarifhub-ingest", "anthropic", "sentence-transformers"):
        try:
            metadata.version(name)
        except metadata.PackageNotFoundError:
            missing.append(name)
    if missing:
        raise Failed(
            f"Diesem Jupyter fehlen Pakete des Projekts ({', '.join(missing)}). Bitte im Ordner mit der "
            f"README.md des Projekts so starten: {START}"
        )


def poppler_folder() -> Path | None:
    """The folder of the pdftotext that vorbereiten.py installed, or None."""
    for found in (POPPLER / "env" / "bin" / "pdftotext", POPPLER / "env" / "Library" / "bin" / "pdftotext.exe"):
        if found.is_file():
            return found.parent
    return None


def pinned_poppler_first() -> None:
    """Let this process find that pdftotext before any other one (Git for Windows brings one of its own)."""
    folder, paths = poppler_folder(), os.environ.get("PATH", "").split(os.pathsep)
    if folder is not None and paths[0] != str(folder):
        os.environ["PATH"] = os.pathsep.join([str(folder), *paths])


# --- what native Windows lacks -------------------------------------------------------------------------
# Two product modules import fcntl, and generation._ledger_lock opens a folder, which Windows refuses. Both
# locks keep two callers away from one cost book. The books of this notebook belong to this one process, so
# locks inside the process do the same. What is computed does not change: no product file is touched.


class _FileLocks:
    """flock for the threads of one process, keyed by the file behind the descriptor."""

    LOCK_SH, LOCK_EX, LOCK_NB, LOCK_UN = 1, 2, 4, 8

    def __init__(self) -> None:
        self._free = threading.Condition()
        self._held: dict[tuple[int, int], int] = {}  # the file -> the descriptor that holds it

    def flock(self, handle, operation: int) -> None:
        descriptor = handle if isinstance(handle, int) else handle.fileno()
        found = os.fstat(descriptor)
        key = (found.st_dev, found.st_ino)
        with self._free:
            if operation & self.LOCK_UN:
                if self._held.get(key) == descriptor:
                    del self._held[key]
                    self._free.notify_all()
                return
            while self._held.get(key, descriptor) != descriptor:
                if operation & self.LOCK_NB:
                    raise BlockingIOError("the file is locked in this process")
                self._free.wait()
            self._held[key] = descriptor


def _folder_lock() -> Callable:
    """In place of generation._ledger_lock: one lock per ledger folder, True when held, never waiting."""
    locks: dict[str, threading.Lock] = {}
    guard = threading.Lock()

    @contextlib.contextmanager
    def held(ledger: Path) -> Iterator[bool]:
        ledger.parent.mkdir(parents=True, exist_ok=True)
        with guard:
            lock = locks.setdefault(os.path.normcase(str(ledger.parent.resolve())), threading.Lock())
        got = lock.acquire(blocking=False)
        try:
            yield got
        finally:
            if got:
                lock.release()

    return held


def replace_for_windows() -> None:
    """Put both replacements in place, before a product module is imported. Called on Windows only."""
    if not isinstance(getattr(sys.modules.get("fcntl"), "locks", None), _FileLocks):
        locks, module = _FileLocks(), types.ModuleType("fcntl")
        module.locks, module.flock = locks, locks.flock
        for name in ("LOCK_SH", "LOCK_EX", "LOCK_NB", "LOCK_UN"):
            setattr(module, name, getattr(_FileLocks, name))
        sys.modules["fcntl"] = module
    import generation  # noqa: PLC0415 - only after fcntl has its stand-in

    if not getattr(generation._ledger_lock, "in_process", False):
        generation._ledger_lock = _folder_lock()
        generation._ledger_lock.in_process = True


# --- what the machine has ------------------------------------------------------------------------------


def look() -> Machine:
    """What is there. Nothing is downloaded, and of a key only whether it is set."""
    return Machine(
        pdftotext=pdftotext_version(),
        originals=originals(),
        e5=e5_present(),
        ollama=ollama_models(),
        keys={name: bool(os.environ.get(name)) for name in KEYS},
    )


def pdftotext_version() -> str | None:
    """The version pdftotext states, or None when there is none."""
    found = shutil.which("pdftotext")
    if found is None:
        return None
    try:
        said = subprocess.run([found, "-v"], capture_output=True, text=True, check=False, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.search(r"version (\S+)", said.stderr + said.stdout)
    return match[1] if match else None


def manifest_documents() -> list[dict]:
    """The documents of the two editions as data/manifests/bag-al.json pins them: path, SHA-256, address."""
    manifest = json.loads((ROOT / "data/manifests/bag-al.json").read_text(encoding="utf-8"))
    return [d for e in manifest["editions"] for d in e["documents"]]


def originals() -> tuple[int, int]:
    """How many of the pinned BAG files lie here with exactly their bytes, and how many are wanted."""
    wanted = manifest_documents()
    return sum(_sha256(ROOT / d["path"]) == d["sha256"] for d in wanted), len(wanted)


def _sha256(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def e5_present() -> bool:
    """Whether the pinned revision of the search model is in the Hugging Face cache, all files of it."""
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    import analyst_provision  # noqa: PLC0415 - the project's list of files and its pin
    from huggingface_hub import constants  # noqa: PLC0415 - reads HF_HUB_CACHE and HF_HOME when imported

    folder = Path(constants.HF_HUB_CACHE) / ("models--" + analyst_provision.E5_MODEL.replace("/", "--"))
    main = folder / "refs" / "main"
    snapshot = folder / "snapshots" / analyst_provision.E5_REVISION
    return (
        main.is_file()
        and main.read_text(encoding="utf-8").strip() == analyst_provision.E5_REVISION
        and all((snapshot / name).is_file() for name in analyst_provision.E5_FILES)
    )


def ollama_models() -> list[str] | None:
    """The models Ollama lists, or None when nothing answers at its address."""
    url = os.environ.get("TARIFHUB_ANALYST_OLLAMA", OLLAMA).rstrip("/") + "/api/tags"
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url, timeout=3) as answer:
            return sorted(m["name"] for m in json.load(answer)["models"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def route() -> tuple[str | None, str]:
    """Which language model answers in steps 6 to 8: ("claude" or "local", "") or (None, why none)."""
    machine = STATE.machine
    local = AGENT_MODEL in (machine.ollama or [])
    if STATE.way == "stored":
        return None, "WEG steht auf «gespeichert»"
    if STATE.way == "claude" or (STATE.way == "auto" and machine.keys.get("ANTHROPIC_API_KEY")):
        return ("claude", "") if machine.keys.get("ANTHROPIC_API_KEY") else (
            None, "WEG steht auf «claude», aber ANTHROPIC_API_KEY ist nicht gesetzt")
    if local:
        return "local", ""
    without = "Ollama antwortet nicht" if machine.ollama is None else f"in Ollama fehlt {AGENT_MODEL}"
    return None, without if STATE.way == "local" else f"kein Schlüssel für Claude, und {without}"


def blocked(key: str) -> str | None:
    """Why a step cannot run now, or None: first what the machine lacks, then the step before it."""
    if STATE.way == "stored":
        return "WEG steht auf «gespeichert»"
    machine = STATE.machine
    lacks = {
        "pdftotext": None if machine.pdftotext else "pdftotext fehlt",
        "originals": None if machine.originals[0] == machine.originals[1] else "die Originale des BAG fehlen",
        "e5": None if machine.e5 else "das Suchmodell fehlt",
        "model": route()[1] or None,
    }
    before = AFTER.get(key)
    if before and (earlier := blocked(before)):
        return earlier
    if why := next((lacks[n] for n in NEEDS[key] if lacks[n]), None):
        return why
    if before and (done := STATE.results.get(before)) is not None and not done.live:
        return f"Schritt {before} hat jetzt nicht gerechnet"
    return None


# --- one step ------------------------------------------------------------------------------------------


def step(key: str, compute: Callable[[], dict]) -> Result:
    """Run ``compute`` now if the machine can, else take the stored output, and put the label on top.
    A failure is said in words before the stored output is shown; it is never shown as a success."""
    reason, failure = blocked(key), None
    if reason is None and (before := AFTER.get(key)) and before not in STATE.results:
        reason = f"Schritt {before} ist in diesem Kernel noch nicht gelaufen"
    if reason is None:
        try:
            with _quiet():
                data = _plain(compute())
        except Exception as exc:  # noqa: BLE001 - whatever a step meets is said, then the store is shown
            failure = in_words(exc)
        else:
            result = Result(key, True, origin(data.get("lauf")), data)
            STATE.results[key] = result
            _keep(result)
            label(result)
            return result
    if failure:
        emit(
            f"<p><strong>Dieser Schritt ist jetzt gescheitert.</strong> {html.escape(failure)}</p>",
            f"Dieser Schritt ist jetzt gescheitert. {failure}",
        )
        reason = "der Versuch von eben ist gescheitert (Grund oben)"
    result = stored(key, _stored_way(key), reason)
    STATE.results[key] = result
    label(result)
    return result


def _stored_way(key: str) -> str:
    """Which stored run stands in: the local one only where the reader asked for the local model."""
    wants_local = STATE.way == "local" and key in MODEL_STEPS
    return "local" if wants_local and _file(key, "local").is_file() else "claude"


@contextlib.contextmanager
def _quiet() -> Iterator[None]:
    """Keep progress bars and notices of the libraries out of the output; an error still comes through."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        yield


def in_words(exc: BaseException) -> str:
    """An error as one line without a path of this machine, a user name or a key."""
    text = str(exc) if isinstance(exc, Failed) else f"{type(exc).__name__}: {exc}"
    return scrub(" ".join(text.split())[:600])


def scrub(text: str) -> str:
    """The text without the folders of this machine and without anything that looks like a key."""
    folders = {str(STATE.folder or ""): "<Arbeitsordner>", str(ROOT): "<Projekt>", str(Path.home()): "~"}
    for path, name in folders.items():
        for written in {path, path.replace("\\", "/"), path.replace("\\", "\\\\")} - {""}:
            text = text.replace(written, name)
    return re.sub(r"\b(?:sk|pk)-[A-Za-z0-9_-]{6,}", "<Schlüssel>", text)


def details() -> None:
    """For a reader who wants the whole error of the last failed call: only in the reader's own kernel."""
    print(scrub(traceback.format_exc()))


def _plain(data: dict) -> dict:
    """The data as JSON holds them, so that a live and a stored output go through the same display."""
    pictures = {k: v for k, v in data.items() if isinstance(v, bytes)}
    rest = {k: v for k, v in data.items() if k not in pictures}
    return json.loads(json.dumps(rest, ensure_ascii=False, default=str)) | pictures


# --- where an output comes from ------------------------------------------------------------------------


def origin(run: Mapping | None) -> dict:
    """Time, system, commit and versions of this run, with the model, run ID and cost a step names."""
    run = run or {}
    return {
        "zeit": datetime.now().astimezone().isoformat(timespec="seconds"),
        "system": system(),
        "commit": STATE.commit,
        "code_sha256": code_sha256(),
        "versionen": versions(),
        "modell": run.get("modell"),
        "run_id": run.get("run_id") or STATE.run_id,
        "notebook_lauf": STATE.run_id,
        "kosten_usd": run.get("kosten_usd"),
    }


def system() -> str:
    """The operating system and the processor, without the computer's name."""
    name = platform.system()
    if name == "Darwin":
        name = f"macOS {platform.mac_ver()[0]}"
    elif name == "Linux":
        try:
            name = platform.freedesktop_os_release().get("PRETTY_NAME", "Linux")
        except OSError:
            name = "Linux"
    else:
        name = f"{name} {platform.release()}"
    return f"{name}, {platform.machine()}"


def versions() -> dict:
    """The versions an output depends on."""
    found = {"python": platform.python_version(), "pdftotext": STATE.machine.pdftotext}
    for name in ("sentence-transformers", "transformers", "torch", "anthropic", "jupyterlab"):
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            found[name] = None
    return found


def code_sha256() -> str:
    """The code an output came from: the notebook's code cells and this file. The tests compare it, so that no
    stored output outlives the code that made it."""
    cells = json.loads((HERE / "TarifHub_AI_Pipeline.ipynb").read_text(encoding="utf-8"))["cells"]
    code = ["".join(c["source"]) for c in cells if c["cell_type"] == "code"]
    code.append(Path(__file__).read_text(encoding="utf-8"))
    return hashlib.sha256("\n".join(code).encode("utf-8")).hexdigest()


def product_commit() -> str | None:
    """The commit of main whose product code runs here; None in a folder without git."""
    for command in (["merge-base", "HEAD", "origin/main"], ["rev-parse", "HEAD"]):
        try:
            done = subprocess.run(["git", "-C", str(ROOT), *command], capture_output=True, text=True, check=False, timeout=20)
        except (OSError, subprocess.SubprocessError):
            return None
        if done.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", done.stdout.strip()):
            top = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=False)
            # a copy that lies inside another repository is not that repository's commit
            return done.stdout.strip() if Path(top.stdout.strip()).resolve() == ROOT else None
    return None


# --- the store -----------------------------------------------------------------------------------------


def _file(key: str, way: str = "claude") -> Path:
    number = re.fullmatch(r"(\d+)([a-z]?)", key)
    return STORE / f"schritt-{int(number[1]):02d}{number[2]}{'-lokal' if way == 'local' else ''}.json"


def stored(key: str, way: str = "claude", reason: str | None = None) -> Result:
    """The stored output of a step, marked as stored whatever the caller does with it."""
    record = json.loads(_file(key, way).read_text(encoding="utf-8"))
    if record.get("schema") != SCHEMA or record.get("schritt") != key:
        raise Failed(f"{_file(key, way).name} ist nicht der gespeicherte Schritt {key}")
    data = {
        k: (STORE / v["datei"]).read_bytes() if isinstance(v, dict) and set(v) == {"datei"} else v
        for k, v in record["daten"].items()
    }
    return Result(key, False, record["herkunft"], data, reason)


def _keep(result: Result) -> None:
    """Leave a computed output in the run's own folder; ausfuehren.py takes it from there."""
    folder = STATE.folder / "ergebnisse"
    folder.mkdir(parents=True, exist_ok=True)
    way = "local" if result.key in MODEL_STEPS and route()[0] == "local" else "claude"
    target = folder / _file(result.key, way).name
    data = {}
    for name, value in result.data.items():
        if isinstance(value, bytes):
            picture = target.with_name(f"{target.stem}-{name}.png")
            picture.write_bytes(value)
            data[name] = {"datei": picture.name}
        else:
            data[name] = value
    record = {
        "schema": SCHEMA,
        "schritt": result.key,
        "titel": STEPS[result.key][0],
        "herkunft": result.origin,
        "daten": data,
    }
    text = json.dumps(record, ensure_ascii=False, indent=1) + "\n"
    target.write_text(text, encoding="utf-8", newline="\n")


# --- the answers of the API in words -------------------------------------------------------------------

_OUTCOMES = {
    "http_401": "Der Anbieter hat den Schlüssel abgelehnt (HTTP 401). Es entstanden keine Kosten.",
    "http_403": "Der Anbieter erlaubt diesem Schlüssel den Aufruf nicht (HTTP 403).",
    "http_429": "Der Anbieter nimmt im Moment keine Anfragen an (HTTP 429).",
    "connection_error": "Das Sprachmodell war nicht erreichbar.",
    "timeout": "Das Sprachmodell hat nicht rechtzeitig geantwortet.",
}


def content(response) -> bytes:
    """The bytes of an API response, or its refusal as a failure in words."""
    if response.status_code >= 400:
        body(response)
    return response.content


def body(response) -> dict | list:
    """The JSON of an API response, or its refusal as a failure in words."""
    if response.status_code >= 400:
        try:
            problem = response.json()
            said = f"{problem.get('title')}: {problem.get('detail')}"
        except (ValueError, AttributeError):
            said = "ohne nähere Angabe"
        raise Failed(f"Die API antwortet mit HTTP {response.status_code}, {said}")
    return response.json()


def answered(response) -> dict:
    """The agent run of a response. A run without an answer is a failure, with its outcome in words."""
    run = body(response)
    if run["outcome"] != "answer" or not run.get("answer"):
        detail = str(run.get("detail") or "")
        said = _OUTCOMES.get(detail, run.get("notice") or "Der Lauf endete ohne Antwort.")
        raise Failed(f"{said} (Ergebnis {run['outcome']}, {detail or 'ohne Angabe'}, Lauf {run['run_id']})")
    return run


# --- the checks of step 8 in columns -------------------------------------------------------------------
# The API names per withheld statement one cause (answer_gate.REASONS) and a reason in words. The order of
# the checks is fixed in answer_gate.gate, so the cause says how far a statement came.

_NO, _ASKED, _PASSED, _NOT_ASKED = "hält zurück", "kein Einwand", "bestätigt", "nicht gefragt"
_BY_CODE_FIRST = ("brief_unconfirmed", "uncheckable", "citation_unrelated", "uncited")
_BY_CODE_LATER = (
    "place_not_cited", "number_not_in_citation", "not_in_named_passage", "no_checked_place",
    "foreign_reason", "unclear_reason", "foreign_section", "unclear_subject",
)
_BY_SOURCE = ("source_contradicts", "code_judge_disagree", "judges_disagree", "says_nothing", "call_failed", "not_judged")
_BY_SECOND = ("judge_partly", "judge_unsupported", "judge_quote_invalid", "judge_no_verdict")
_NOT_RUN = ("no_key", "switched_off", "not_configured")
CHECKS = {
    **dict.fromkeys(_BY_CODE_FIRST, (_NO, _NOT_ASKED, _NOT_ASKED)),
    **dict.fromkeys(_BY_CODE_LATER, (_NO, "zählt hier nicht", "zählt hier nicht")),
    **dict.fromkeys(_BY_SOURCE, (_ASKED, _NO, _NOT_ASKED)),
    **dict.fromkeys(_BY_SECOND, (_ASKED, _PASSED, _NO)),
    **dict.fromkeys(_NOT_RUN, ("nicht bestätigt", "lief nicht", _NOT_ASKED)),
    "no_judge_answered": ("nicht bestätigt", "ohne Urteil", _NOT_ASKED),
}
# What the API says of an AI check as a whole (source_check.status, second_check.status), in words.
AI_CHECK = {
    "ran": "lief",
    "failed": "gefragt, aber kein verwertbares Urteil",
    "off": "nicht gefragt: OPENAI_API_KEY ist nicht gesetzt",
    "not_checked": "nicht gefragt: keine Aussage war übrig",
    "not_asked": "nicht gefragt: keine Aussage war übrig",
}


def who_checked(first: str, second: str) -> str:
    """Who worked in step 8, from the states of the two AI checks."""
    ran = [first, second].count("ran")
    return ("nur Code; keine KI-Prüfung gab ein Urteil", "Code und eine KI-Prüfung", STEPS["8"][1])[ran]


def statements(run: Mapping) -> list[dict]:
    """One row per statement of a draft from the fields of the API's response: what each check said, released
    or withheld, and why. The wording of a withheld statement is in no field of the response, nor here."""
    check = run["verification"]
    # what the source check says beside a statement the code has confirmed at the official document
    beside = {"ran": _NOT_ASKED, "failed": "ohne Urteil", "off": "lief nicht"}.get(check["source_check"]["status"], _NOT_ASKED)
    rows = []
    for claim in run["answer"]["claims"]:
        code = claim["confirmed_by"] == "brief"
        rows.append({
            "index": claim["index"], "name": claim["name"], "released": True,
            "code": _PASSED if code else _ASKED,
            "source": _PASSED if not code else _ASKED if claim["judged"] else beside,
            "second": _NOT_ASKED if code else _PASSED,
            "reason": "am amtlichen Dokument bestätigt" if code else "von beiden Prüfungen bestätigt",
        })
    for held in check["not_released"]:
        if held["where"] == "claims":
            code, source, second = CHECKS.get(held["cause"], ("siehe Grund",) * 3)
            rows.append({"index": held["index"], "name": held["name"], "released": False,
                         "code": code, "source": source, "second": second, "reason": held["reason"]})
    return sorted(rows, key=lambda r: r["index"])


# --- showing -------------------------------------------------------------------------------------------
# HTML with a plain text beside it. GitHub drops the colours, so nothing is said by a colour alone. GitLab keeps them, on a
# light or a dark page, so what sets a colour sets its ground too. The colours are those of docs/brand/tokens.css.

NAVY, SKY, SLATE, LINE, GROUND = "#0C4A6E", "#0EA5E9", "#475569", "#E2E8F0", "#F8FAFC"


_PASSAGE_ID = re.compile(r"\d{4}-\d\d-\d\d/p\d+/s[\d.]+/\w+")


class Frozen(str):
    """A value of a frozen record."""


class ByModel(str):
    """A text a language model wrote."""


def emit(markup: str, plain: str) -> None:
    """One output: HTML and its text. The HTML goes out as Markdown, which may hold it, because GitLab puts text/html
    into a box of 150 pixels and cuts a longer table off. In one line, so that an empty line does not end the block."""
    from IPython.display import display  # noqa: PLC0415 - the tests read the helpers without a kernel

    display({"text/markdown": markup.replace("\n", "&#10;"), "text/plain": plain}, raw=True)


def when(stamp: str) -> str:
    """28.12.2026, 02:11 Uhr (UTC+01:00)."""
    time = datetime.fromisoformat(stamp)
    return f"{time:%d.%m.%Y, %H:%M} Uhr (UTC{time.isoformat()[-6:]})"


def usd(value: float | None) -> str:
    """An amount as this notebook writes it."""
    return "keine" if value is None else f"USD {value:.4f}"


def facts(result: Result) -> list[str]:
    """What stands beside a label: time, system, model, run ID and cost."""
    found = result.origin
    models = found.get("modell")
    named = ", ".join(models) if isinstance(models, list) else models
    said = [when(found["zeit"]), found["system"], f"Modell: {named}" if named else "ohne KI-Modell",
            f"Lauf-ID: {found['run_id']}"]
    if found.get("kosten_usd") is not None:
        said.append(f"Kosten: {usd(found['kosten_usd'])}")
    return said


def label(result: Result) -> None:
    """The label every output begins with."""
    worked = result.data.get("wer") or STEPS[result.key][1]
    _label(LIVE if result.live else STORED, facts(result), worked, result.reason)


def _label(name: str, said: Sequence[str], worked: str, reason: str | None = None) -> None:
    more = [f"Gearbeitet hat: {worked}"] + ([f"Nicht jetzt gerechnet, denn: {reason}"] if reason else [])
    side = NAVY if name == LIVE else SLATE
    line = f"<strong>{name}</strong> · " + " · ".join(html.escape(s) for s in said)
    rest = "".join(f"<br>{html.escape(m)}" for m in more)
    emit(
        f'<div style="border-left:4px solid {side};background:{GROUND};padding:6px 12px;color:{SLATE}">{line}{rest}</div>',
        "\n".join([f"{name} · " + " · ".join(said), *more]),
    )


def label_here(worked: str = "Code") -> None:
    """The label of an output that only says what this process sees (the start and the end)."""
    now = Result("1", True, origin(None), {})
    _label(LIVE, facts(now), worked)


def cell(value) -> str:
    """One cell: a frozen value and a model's text are marked in words or type, never by colour alone."""
    text = html.escape(str(value)).replace("\n", "<br>")
    if isinstance(value, Frozen):
        return f'<code style="background:{GROUND};color:{NAVY};font-weight:600">{text}</code>'
    if _PASSAGE_ID.fullmatch(text):
        return f'<span style="white-space:nowrap">{text}</span>'
    if isinstance(value, ByModel):
        return f"<em>{text}</em>"
    return text


def table(rows: Sequence[Sequence], columns: Sequence[str], title: str | None = None) -> None:
    """A table."""
    head = "".join(f'<th style="text-align:left">{html.escape(c)}</th>' for c in columns)
    lines = "".join(
        "<tr>" + "".join(f'<td style="text-align:left;vertical-align:top">{cell(v)}</td>' for v in row) + "</tr>"
        for row in rows
    )
    said = f"<p><strong>{html.escape(title)}</strong></p>" if title else ""
    markup = f"{said}<table><thead><tr>{head}</tr></thead><tbody>{lines}</tbody></table>"
    plain = "\n".join(
        ([title] if title else []) + [" | ".join(columns)] + [" | ".join(str(v).replace("\n", " ") for v in row) for row in rows]
    )
    emit(markup, plain)


def text(title: str, content: str, *, by_model: bool = False) -> None:
    """A quoted text under its title, exactly as it is."""
    name = f"{title} (Text der KI)" if by_model else title
    emit(
        f"<p><strong>{html.escape(name)}</strong></p>"
        f'<pre style="white-space:pre-wrap;word-break:normal;background:{GROUND};color:{SLATE};border:1px solid {LINE};padding:8px 12px">{html.escape(content)}</pre>',
        f"{name}\n{content}",
    )


def say(sentence: str) -> None:
    """One sentence on what one sees, where it depends on the run."""
    emit(f"<p><strong>Was man sieht:</strong> {html.escape(sentence)}</p>", f"Was man sieht: {sentence}")


def png(data: bytes, width: int, words: str) -> None:
    """A picture with the words that describe it."""
    from IPython.display import display  # noqa: PLC0415

    display(
        {"image/png": base64.b64encode(data).decode("ascii"), "text/plain": words},
        metadata={"image/png": {"width": width}}, raw=True,
    )


def drawing(name: str, words: str) -> None:
    """One of the two drawings in bilder/."""
    png((PICTURES / f"{name}.png").read_bytes(), 800, words)


# --- the view of each step -----------------------------------------------------------------------------
# What a reader sees of the data a step returned. A view computes nothing of the pipeline: it arranges, shortens
# and says in one sentence what stands there.

# The tables of the two SQLite files. The first seven are those a tariff value and a passage pass through: what
# each holds, which row the notebook shows and which of its columns.
_INDEX = "analyst_index_v3_"
_SHOWN_PASSAGE = "kommentar/2026-07-01/p6/s2.5/5"
SAMPLES = {
    "tariff": ("ein eingefrorener Tarifwert", "tariff_code = '1368' AND version = 2",
               ("tariff_code", "designation_de", "tax_points", "valid_from", "version", "record_hash")),
    "audit_log": ("Protokoll: wann und woraus eingefroren", "tariff_code = '1368' ORDER BY id DESC",
                  ("event_type", "tariff_code", "record_hash", "source_file", "parser_version")),
    "position_brief": ("was sich an einer Position geändert hat", "code = '1368.00'", ("code", "status", "designation", "changes")),
    f"{_INDEX}document": ("ein Kommentar des BAG", "edition = '2026-07-01'", ("title", "edition", "page_count", "document_sha256")),
    f"{_INDEX}passage": ("eine Passage aus Schritt 2", f"locator = '{_SHOWN_PASSAGE}'", ("locator", "page", "section", "tokens", "text")),
    f"{_INDEX}embedding": (
        "der Vektor dieser Passage; zwei Passagen mit gleichem Text teilen sich einen",
        f"indexed_sha256 = (SELECT indexed_sha256 FROM {_INDEX}passage WHERE locator = '{_SHOWN_PASSAGE}')", ("indexed_sha256", "model", "vector")),
    f"{_INDEX}revision": ("ein fester Stand des Index", "1 = 1", ("revision_id", "created_at", "settings_sha256", "note")),
}
OTHERS = {
    "comparison": "ein Vergleich zweier Fassungen mit seinem Schlüssel",
    "import_job": "jeder Import mit seinen Schritten",
    "section_reading": "was das kleine lokale Modell je Abschnitt las",
    "model_call": "jeder Aufruf dieses Modells, auch ein gescheiterter",
    f"{_INDEX}page": "welche Seiten gelesen wurden",
    f"{_INDEX}revision_document": "welche Dokumente zu einem Stand gehören",
    f"{_INDEX}revision_passage": "welche Passagen zu einem Stand gehören",
    f"{_INDEX}pointer": "welcher Stand gerade gilt",
}
# Came to the product after the stored run of 28 December 2026, which therefore has fifteen tables and not sixteen.
_LATER = {f"{_INDEX}stated_date": "jedes Datum, das je für ein Dokument angegeben wurde"}


def who_imported(models: Sequence[str]) -> str:
    """Who worked in step 4, from the models the import has just used."""
    small = "das kleine lokale Sprachmodell"
    names = ["Code", *(small if m == READER_MODEL else "das Suchmodell" for m in models)]
    return " und ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else "Code; ein KI-Modell trug diesmal nichts bei"


def sample_rows() -> tuple[dict, dict]:
    """Of both SQLite files of this run: the number of rows per table, and of the seven tables one real row."""
    counts, rows = {}, {}
    for file in ("al.db", "store.db"):
        with contextlib.closing(sqlite3.connect(STATE.folder / file)) as db:
            names = db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall()
            for (name,) in names:
                counts[name] = db.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]
                if name in SAMPLES:
                    _, where, columns = SAMPLES[name]
                    row = db.execute(f'SELECT {", ".join(columns)} FROM "{name}" WHERE {where} LIMIT 1').fetchone()
                    rows[name] = {c: _shortened(v) for c, v in zip(columns, row, strict=True)}
    if set(counts) - {*_LATER} != {*SAMPLES, *OTHERS}:
        raise Failed("die beiden Dateien haben andere Tabellen als beschrieben")
    return counts, rows


def _shortened(value) -> str:
    if isinstance(value, bytes):  # a vector: numbers of four bytes each
        numbers = struct.unpack(f"<{len(value) // 4}f", value)
        return f"{len(numbers)} Zahlen: " + ", ".join(f"{x:.4f}" for x in numbers[:3]) + " …"
    return str(value) if len(str(value)) <= 90 else str(value)[:90] + " …"


def _view_pdf(result: Result) -> None:
    pdf = result.data
    table(
        [("Datei", pdf["datei"]), ("Adresse", pdf["adresse"]), ("SHA-256, geprüft", pdf["sha256"]),
         ("Grösse", f"{pdf['bytes'] / 1000:.0f} kB, {pdf['seiten']} Seiten")],
        ("Kommentar des BAG", "Fassung vom 1. Juli 2026"),
    )
    png(pdf["seite6"], 560, "Seite 6 des Kommentars als Bild: der Abschnitt zur Position 1368.00.")
    text("Was pdftotext auf dieser Seite liest (Auszug)", pdf["auszug"])


def _view_passages(result: Result) -> None:
    data, one = result.data, result.data["passage"]
    table(
        data["zaehlung"],
        ("Fassung", "Passagen", "Text: kürzeste", "Text: mittlere", "Text: längste", "davon Fussnoten", "längste Fussnote"),
        "Passagen beider Kommentare, Längen in Tokens",
    )
    text(
        f"Eine ganze Passage: Fassung {one['fassung']}, Seite {one['seite']}, Abschnitt {one['abschnitt']}, "
        f"{one['tokens']} Tokens, Kennung {one['id']}", one["text"],
    )
    say(
        f"{len(data['alle'])} Passagen, keine Textpassage über {data['obergrenze']} Tokens. Das Suchmodell liest höchstens "
        f"{data['grenze_modell']} auf einmal; die längste Fussnote ist länger, ihr Vektor ist darum der Mittelwert ihrer Teile."
    )


def _view_vectors(result: Result) -> None:
    data = result.data
    table(
        [("die Frage", data["frage_text"], ", ".join(f"{x:.4f}" for x in data["frage"]) + " …"),
         ("die Passage aus Schritt 2", data["passage_id"], ", ".join(f"{x:.4f}" for x in data["passage"]) + " …")],
        ("Text", "Inhalt", f"die ersten 5 von {data['zahlen']} Zahlen"),
        f"Modell {data['lauf']['modell']}, Revision {data['revision'][:12]}",
    )
    table(
        [(kind, pid, what, f"{value:.4f}") for kind, pid, what, value in data["aehnlich"]],
        ("Passage", "Kennung", "Was darin steht", "Ähnlichkeit zur Frage"),
    )
    number, low, high = data["alle"]
    say(
        f"Alle {number} Passagen der Juli-Fassung liegen zwischen {low:.2f} und {high:.2f}, passend und fremd also nah "
        "beisammen. Darum zählt nur die Reihenfolge, nicht die Höhe des Werts."
    )


def _view_index(result: Result) -> None:
    data, counts, reader = result.data, result.data["anzahl"], result.data["leser"]
    others = OTHERS | {name: what for name, what in _LATER.items() if name in counts}
    all_of_them, rest = ("sechzehn", "neun") if len(others) > len(OTHERS) else ("fünfzehn", "acht")
    drawing("datenmodell", f"Das Datenmodell: zwei SQLite-Dateien mit {all_of_them} Tabellen; sieben davon stehen unten mit einer echten Zeile.")
    table(
        [(name, counts[name], SAMPLES[name][0], "\n".join(f"{c}: {v}" for c, v in data["zeilen"][name].items())) for name in SAMPLES],
        ("Tabelle", "Zeilen", "Was sie enthält", "Eine echte Zeile, gekürzt"),
        "Der Weg eines Tarifwerts und einer Passage",
    )
    table([(name, what, counts[name]) for name, what in others.items()], ("Tabelle", "Wozu", "Zeilen"), f"Die übrigen {rest} Tabellen")
    read = []
    if reader["eben"]:
        read.append(f"Das kleine lokale Modell {reader['modell']} hat eben {reader['eben']} von {reader['abschnitte']} Abschnitten gelesen.")
    if reader["zuvor"]:
        read.append(f"{reader['zuvor']} Lesungen stammen aus einem früheren Import in diesem Kernel.")
    if reader["offen"]:
        read.append(
            f"{reader['offen']} von {reader['abschnitte']} Abschnitten blieben ungelesen, weil das kleine lokale Modell nicht "
            "antwortete; alle weiteren Schritte gehen trotzdem."
        )
    say(" ".join([f"Die {data['gleiche_passagen']} gespeicherten Passagen sind Zeichen für Zeichen die aus Schritt 2.", *read]))


def _view_search(result: Result) -> None:
    data = result.data
    table(
        data["beste"],
        ("Platz verbunden (RRF)", "Passage", "Platz nach Wörtern (BM25)", "Platz nach Sinn (e5)", "nennt die Position", "Anfang des Textes"),
        f"Die zehn besten von {len(data['reihenfolge_bm25'])} Passagen zur Frage",
    )
    words, sense = data["plaetze"]["bm25"], data["plaetze"]["dense"]
    tariffs, others = "2026-07-01/p6/s2.5/2", "2026-07-01/p4/s2.2/1"
    say(
        f"Die beiden Arten sind sich nicht einig. {tariffs} nennt beide Nummern und die bisherigen Tarife: nach Wörtern Platz "
        f"{words[tariffs]}, nach Sinn Platz {sense[tariffs]}. BM25 zählt jede genau getroffene Nummer, das Suchmodell vergleicht das Thema des ganzen Stücks. "
        f"{others} besteht nur aus dem Satz, dass Änderungen per 1. Juli 2026 in Kraft treten, und gehört zu anderen Positionen: "
        f"nach Sinn Platz {sense[others]}, nach Wörtern Platz {words[others]}."
    )


_WHY = {
    "brief": "Code: beim Vergleich einer der Positionen zugeordnet",
    "validity": "Code: nennt das Datum des Inkrafttretens",
    "continuation": "Code: setzt die Passage davor fort",
    "followup": "Code: eigene Nachsuche nach der Position",
    "initial": "aus der Rangliste der Suche",
}
_TIMES = {1: "einmal", 2: "zweimal"}


def _brought(search: Mapping) -> str:
    """What one search of the model came to; a refused or failed one is said to be one."""
    if search["ergebnis"] == "passages":
        return ", ".join(f"{pid} (Platz {rank})" for rank, pid in search["neu"])
    if search["ergebnis"] == "no_new_passages":
        return "nichts Neues"
    return f"nichts: Code hat die Suche abgelehnt oder sie ist gescheitert ({search['ergebnis']})"


def _view_agent(result: Result) -> None:
    data, tool = result.data, result.data["werkzeug"]
    note = "" if data["weg"] == "claude" else "; der lokale Weg hängt noch einen Satz mit der Form der Antwort an"
    text(f"Das bekommt das Modell zuerst: der Systemtext (englisch, wie im Produkt{note})", data["system"])
    more = data["weitere_zeilen"] - len(data["angaben"])
    text(
        "Dazu die Frage und die amtlichen Änderungen, von Code geprüft",
        "\n".join([
            data["frage"], "", *data["angaben"], "",
            f"[Dazu {more} weitere Zeilen, hier nicht abgedruckt: für jede Änderung ein fertiger Satz, den das Modell wörtlich",
            "übernehmen soll, Fundstellen zu Inkrafttreten und Zusammenhang und Regeln zum Schreiben.]",
        ]),
    )
    table(
        [("Name", tool["name"]), ("Beschreibung mit den Grenzen", tool["beschreibung"]), ("Eingaben", ", ".join(tool["felder"]))],
        ("Werkzeug", "wie das Modell es sieht"),
    )
    table(
        [(n, pid, _WHY.get(how, how), section, page, begin) for n, pid, how, section, page, begin in data["start"]],
        ("Nr.", "Startpassage", "Warum sie dabei ist", "Abschnitt", "Seite", "Anfang des Textes"),
    )
    searches, tries = data["suchen"], data["versuche"]
    if searches:
        table(
            [(s["versuch"], n, ByModel(s["woerter"] or "ohne lesbare Suchwörter"), _brought(s)) for n, s in enumerate(searches, start=1)],
            ("Versuch", "Suche", "Suchwörter (Text der KI)", "Was die Suche brachte"), "Das Modell entschied, nochmals zu suchen",
        )
    if tries > 1:
        say(
            f"Das Modell brauchte {tries} Versuche, weil ihm vorher der Platz für die Antwort ausging. Der Entwurf stammt aus dem "
            "letzten; was frühere Versuche fanden, kannte er nicht."
        )
    searches = [s for s in searches if s["versuch"] == tries]  # those the draft rests on
    by_code = sum(how != "initial" for _, _, how, *_ in data["start"])
    did = (
        f"entschied, {_TIMES.get(len(searches), f'{len(searches)}-mal')} selbst zu suchen; dazu kamen {sum(len(s['neu']) for s in searches)} Passagen"
        if searches else "entschied, nicht nochmals zu suchen"
    )
    say(f"{by_code} von {len(data['start'])} Startpassagen hat Code gewählt. Das Modell {data['lauf']['modell']} {did}.")


def _whole(name: str) -> str:
    """«Aussage 3» on one line."""
    return name.replace(" ", "\u00a0")


def _view_draft(result: Result) -> None:
    data = result.data
    table(
        [(data["lauf"]["modell"], data["aufrufe"], f"{data['tokens_ein']} / {data['tokens_aus']}", f"{data['dauer_s']} s",
          usd(data["lauf"]["kosten_usd"]), data["aussagen"], len(data["freigegeben"]))],
        ("Modell", "Aufrufe", "Tokens gelesen / geschrieben", "Dauer mit Prüfungen", "Kosten des Entwurfs", "Aussagen geschrieben", "davon freigegeben"),
        "Der Entwurf in Zahlen",
    )
    table(
        [(_whole(c["name"]), ByModel(c["text"]), ", ".join(c["passagen"]) or "amtliches Änderungsdokument") for c in data["freigegeben"]],
        ("Aussage", "Wortlaut (Text der KI, freigegeben)", "Beleg"),
    )


def _view_checks(result: Result) -> None:
    _checks(result.data)
    without = [f"{name}: {AI_CHECK[state]}" for name, _, state in result.data["ki"] if state in ("off", "failed")]
    if without:
        say(
            f"Hier fehlt das Urteil von Prüfmodellen ({'; '.join(without)}). Ohne ihr Urteil ist nur freigegeben, was der "
            "Code selbst am amtlichen Dokument bestätigt. Darunter zum Vergleich die gespeicherte Prüfung eines anderen Laufs."
        )
        beside = stored("8", _stored_way("8"), "; ".join(without))
        label(beside)
        _checks(beside.data)


def _checks(data: Mapping) -> None:
    table(
        [(name, ", ".join(models), AI_CHECK[state]) for name, models, state in data["ki"]],
        ("KI-Prüfung", "Modelle", "In diesem Lauf"), "Wer ausser dem Code prüft",
    )
    if data["hinweis"]:
        table([(data["hinweis"],)], ("Hinweis der Prüfung",))
    rows = data["zeilen"]
    table(
        [(_whole(r["name"]), r["code"], r["source"], r["second"], "freigegeben" if r["released"] else "zurückgehalten", r["reason"]) for r in rows],
        ("Aussage", "Code", "Quellenprüfung (KI)", "zweite Prüfung (KI)", "Ergebnis", "Grund"), data["zusammenfassung"],
    )
    free = sum(r["released"] for r in rows)
    say(f"{free} von {len(rows)} Aussagen sind freigegeben, {len(rows) - free} zurückgehalten; bei jeder steht, welche Prüfung den Ausschlag gab.")


def _view_answer(result: Result) -> None:
    built = result.data["antwort"]
    elements = [e for position in built["positions"] for e in position["elements"]] + (built["pair"] or {}).get("elements", [])
    asked = built["question"]
    table(
        [(e["position"], Frozen(f"{e['from_value']} {e['unit']}"), Frozen(f"{e['to_value']} {e['unit']}"), f"{e['difference']} ({e['difference_label']})",
          "\n".join(f"Version {f['version']}, Prüfsumme {f['record_hash'][:12]} …" for f in e["frozen"]), _sources(e["sources"]))
         for e in elements if e["kind"] == "value"],
        ("Position", f"Fassung {asked['from_edition']}", f"Fassung {asked['to_edition']}", "Unterschied", "Eingefroren als", "Quellen"),
        "Die amtlichen Werte",
    )
    table(
        [(", ".join(s["positions"]), s["text"], _sources(s["sources"])) for s in built["overview"]["statements"]],
        ("Position", "Kurz gesagt", "Quellen"), "Auf einen Blick",
    )
    sentences = [e for e in elements if e["kind"] == "commentary"]
    main = [e for e in sentences if e["role"] in ("grund", "inkrafttreten", "zusammenhang")]
    table(
        [(", ".join(e["positions"]), e["role_heading"], e["text"], _sources(e["sources"])) for e in main],
        ("Position", "Wozu der Satz gehört", "Wortlaut des BAG", "Quelle"),
        f"Die freigegebenen Sätze zu Grund, Zusammenhang und Inkrafttreten ({len(main)} von {len(sentences)}; die übrigen nennen Vorgeschichte und Folgen)",
    )
    say(
        f"Jeder Wert und jeder Satz hat eine Stelle, an der man ihn nachlesen kann. Modell dieser Antwort: {built['model']}. "
        f"Einfache Suche daneben: {built['search']['state']}."
    )


def _sources(sources: Sequence[Mapping]) -> str:
    return "\n".join(
        f"{s['label']}, Fassung {s['edition']}, " + (f"S. {s['page']}" if s["page"] else f"Zelle {', '.join(s['cells'])}") for s in sources
    )


def _view_measure(result: Result) -> None:
    data, rows = result.data, result.data["zeilen"]
    names = {"bm25": "nach Wörtern (BM25)", "dense": "nach Sinn (e5)", "hybrid": "verbunden (RRF)"}
    table(
        [(names[r["method"]], f"{r['evidence_recall']:.3f}", f"{r['mrr']:.3f}") for r in rows],
        ("Suche", f"Recall, erste 5 Passagen ({rows[0]['recall_cases']} Fälle)", f"MRR, erste 5 Passagen ({rows[0]['mrr_cases']} Fälle)"),
        f"{data['faelle']} Entwicklungsfälle über {data['passagen']} Passagen",
    )


def _view_places(result: Result) -> None:
    data = result.data
    table(
        [(f"die ersten {k}", f"{n} von {data['saetze']}") for k, n in data["unter"]],
        ("Gelesene Passagen", "Sätze, deren Belege alle dabei sind"), "Entwicklungsdaten vom 21. Dezember 2026, kein Test",
    )


VIEWS: dict[str, Callable[[Result], None]] = {
    "1": _view_pdf, "2": _view_passages, "3": _view_vectors, "4": _view_index, "5": _view_search, "6": _view_agent,
    "7": _view_draft, "8": _view_checks, "9": _view_answer, "10a": _view_measure, "10b": _view_places,
}


# --- the start and the end -----------------------------------------------------------------------------


def show_machine() -> None:
    """What is there, what of it is missing and how to get it."""
    machine = STATE.machine
    have, want = machine.originals
    version = machine.pdftotext or "fehlt"
    if machine.pdftotext and machine.pdftotext != PDFTOTEXT_VERSION:
        version += f" (geprüft ist {PDFTOTEXT_VERSION}; mit einer anderen Version kann die Suche in Schritt 9 «nicht ermittelt» melden)"
    models = "antwortet nicht" if machine.ollama is None else ", ".join(
        f"{m}: {'da' if m in machine.ollama else 'fehlt'}" for m in (READER_MODEL, AGENT_MODEL))
    table(
        [
            ("pdftotext", version, "liest den Text der PDF"),
            ("Originale des BAG", f"{have} von {want}, SHA-256 geprüft", "die amtlichen Dateien beider Fassungen"),
            ("Suchmodell", "multilingual-e5-large, da" if machine.e5 else "multilingual-e5-large, fehlt", "macht aus Text Vektoren"),
            ("Ollama", models, "führt lokale Sprachmodelle aus"),
            *((name, "gesetzt" if there else "nicht gesetzt", use) for (name, there), use in zip(
                machine.keys.items(), ("Claude in den Schritten 6 und 7", "die KI-Prüfungen in Schritt 8"), strict=True)),
        ],
        ("Was", "Auf diesem Rechner", "Wozu"),
        "Was da ist (von Schlüsseln nur der Name)",
    )
    if not machine.pdftotext or have < want or not machine.e5:
        text("Es fehlt etwas. Dieser Befehl holt es, im Ordner mit der README.md des Projekts:", PREPARE)


def who_works(key: str) -> str:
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
        rows.append((key, title, who_works(key), f"aus dem Speicher, denn: {why}" if why else "wird jetzt gerechnet"))
    table(rows, ("Schritt", "Name", "Wer arbeitet", "In diesem Lauf"), "Was dieser Lauf tun wird")
    paid = {"claude": "Claude (kostet etwas)", "local": f"das lokale Modell {AGENT_MODEL} (kostenlos)", None: "niemand; gezeigt wird der gespeicherte Lauf"}
    way = None if blocked("6") else route()[0]
    checks = "" if STATE.machine.keys.get("OPENAI_API_KEY") or way is None else " Die KI-Prüfungen in Schritt 8 laufen nicht, denn OPENAI_API_KEY ist nicht gesetzt."
    say(
        f"In den Schritten 6 bis 8 antwortet {paid[way]}.{checks} Mit beiden Schlüsseln kosteten diese Schritte "
        f"am 26. Dezember 2026 zusammen USD {COST_SEEN}. Bei USD {LIMIT_USD} für Claude hört ein Lauf in jedem Fall auf."
    )


def show_summary() -> None:
    """Per step whether this run computed it or showed it from store."""
    rows = []
    for key, (title, worked) in STEPS.items():
        result = STATE.results.get(key)
        if result is None:
            rows.append((key, title, worked, "nicht ausgeführt", ""))
            continue
        name = "jetzt gerechnet" if result.live else "aus dem Speicher"
        rows.append((key, title, result.data.get("wer") or worked, name, result.reason or when(result.origin["zeit"])))
    table(rows, ("Schritt", "Name", "Wer hat gearbeitet", "Dieser Lauf", "Zeit oder Grund"), "Was dieser Lauf gerechnet hat")


def show_two_runs() -> None:
    """Steps 6 to 8 of a run with Claude beside those of one with the local model, each with its own origin."""
    names = {"claude": "Claude", "local": "Lokales Modell"}
    runs = {way: _one_run(way) for way in names if _file("6", way).is_file() or _one_run_now(way)}
    if any(parts["6"].live for parts in runs.values()):
        label_here("Code stellt zwei Läufe nebeneinander")
    else:
        first = next(iter(runs.values()))["6"]
        _label(STORED, [when(first.origin["zeit"]), first.origin["system"], "beide Modelle und Lauf-IDs in der Tabelle"],
               "Code stellt zwei Läufe nebeneinander", first.reason)

    def row(name: str, read: Callable[[dict], object]) -> tuple:
        return (name, *(read(parts) for parts in runs.values()))

    table(
        [
            row("Herkunft", lambda r: LIVE if r["6"].live else STORED),
            row("Nicht jetzt gerechnet, denn", lambda r: r["6"].reason or "eben gerechnet"),
            row("Zeit", lambda r: when(r["6"].origin["zeit"])),
            row("System", lambda r: r["6"].origin["system"]),
            row("Lauf-ID", lambda r: r["6"].origin["run_id"]),
            row("Modell des Entwurfs", lambda r: r["6"].origin["modell"]),
            row("Eigene Suchen", lambda r: len(r["6"].data["suchen"])),
            row("Aussagen im Entwurf", lambda r: r["7"].data["aussagen"]),
            row("davon freigegeben", lambda r: len(r["7"].data["freigegeben"])),
            row("Dauer des ganzen Laufs", lambda r: f"{r['7'].data['dauer_s']} s"),
            row("Kosten des Entwurfs", lambda r: usd(r["7"].origin["kosten_usd"])),
            row("Kosten der KI-Prüfungen", lambda r: usd(r["8"].origin["kosten_usd"])),
        ],
        ("", *(names[way] for way in runs)),
        "Zwei echte Läufe derselben Frage",
    )


def _one_run_now(way: str) -> dict[str, Result] | None:
    """Steps 6 to 8 of this kernel, if all three were computed, from one run and with this model."""
    now = {k: STATE.results.get(k) for k in MODEL_STEPS}
    if any(r is None or not r.live for r in now.values()) or now["6"].data["weg"] != way:
        return None
    return now if len({r.origin["run_id"] for r in now.values()}) == 1 else None


def _one_run(way: str) -> dict[str, Result]:
    """One whole run for the comparison: this kernel's, else the stored one with the reason."""
    if (now := _one_run_now(way)) is not None:
        return now
    chosen, six = route()[0], STATE.results.get("6")
    if (why := blocked("6")) is None and chosen not in (None, way):
        why = "in diesem Lauf antwortet das andere Modell"
    why = why or (six.reason if six else None) or "die Schritte 6 bis 8 liefen in diesem Kernel nicht als ein Lauf"
    return {k: stored(k, way, why) for k in MODEL_STEPS}
