"""Run the notebook in a fresh kernel, as a reader would, and look at what came out.

    uv run --project services/ingestion --frozen --extra ai \\
        --with-requirements notebooks/ai-pipeline/requirements.txt python notebooks/ai-pipeline/ausfuehren.py [option]

Without an option the executed notebook goes to a new file in the system's temporary folder (or to --out), and
no tracked file changes. What the kernel can do depends on the environment this script is started in, exactly
as with Jupyter Lab: which keys are set, whether Ollama answers.

--speichern        write the executed notebook in place and every step's output into gespeichert/, both from this one
                   run. Needs every step computed, with Claude in steps 6 to 8.
--speichern-lokal  write steps 6 to 8 of a run with the local model as the second stored run. Nothing else changes, and
                   the kernel does not get ANTHROPIC_API_KEY, so that no run with Claude is paid by mistake.
--vergleichen      compare what this run computed with gespeichert/: the same passages, comparison key, order by
                   words and answer of step 9. Exit 1 on a difference.

Before anything is stored, the run's own records are read, and nothing is written when an output holds a key, the
computer's or the user's name, a folder of this machine, or the wording of a statement the checks withheld.
"""

from __future__ import annotations

import argparse
import contextlib
import getpass
import html
import json
import os
import platform
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

import nbformat
import pipeline
from nbclient import NotebookClient

NOTEBOOK = pipeline.HERE / "TarifHub_AI_Pipeline.ipynb"
LARGEST = 3_000_000  # bytes of the committed notebook


def execute(folder: Path) -> tuple[nbformat.NotebookNode, Path]:
    """The notebook, run from its first cell in a new kernel whose working folder is the notebook's, and the folder
    the run made for itself inside ``folder``."""
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    for cell in notebook.cells:
        if cell.cell_type == "code":
            cell.outputs, cell.execution_count = [], None
    os.environ["TARIFHUB_NOTEBOOK_ORDNER"] = str(folder)
    NotebookClient(
        notebook, timeout=3600, kernel_name="python3", allow_errors=True, record_timing=False,
        resources={"metadata": {"path": str(pipeline.HERE)}},
    ).execute()
    made = sorted(folder.glob("tarifhub-notebook-*"))
    return notebook, made[-1] if made else folder


def problems(notebook: nbformat.NotebookNode) -> list[str]:
    """What keeps a run from being a clean one: an error, a cell out of order."""
    code = [c for c in notebook.cells if c.cell_type == "code"]
    found = [
        f"Zelle {c['id']}: {o.ename}: {pipeline.scrub(str(o.evalue))[:300]}"
        for c in code for o in c.outputs if o.output_type == "error"
    ]
    if [c.execution_count for c in code] != list(range(1, len(code) + 1)):
        found.append("die Zellen liefen nicht der Reihe nach")
    return found


def results(folder: Path) -> dict[str, dict]:
    """The outputs this run computed, by file name."""
    return {f.name: json.loads(f.read_text(encoding="utf-8")) for f in sorted((folder / "ergebnisse").glob("*.json"))}


# --- what must never be stored -------------------------------------------------------------------------


def _flat(text: str) -> str:
    return " ".join(html.unescape(text).split())


def withheld(folder: Path) -> list[str]:
    """The wordings the run's own records keep and no output may show: every statement the checks withheld, the
    model's hints on missing evidence, and what it said it was seeking."""
    found = []
    for path in (folder / "runs").glob("*.json"):
        record = json.loads(path.read_text(encoding="utf-8"))
        answer = record.get("answer") or {}
        shown = {c["index"] for c in ((record.get("shown") or {}).get("answer") or {}).get("claims", [])}
        found += [c["text"] for n, c in enumerate(answer.get("claims") or []) if n not in shown]
        found += list(answer.get("missing_evidence") or [])
        found += [(s.get("arguments") or {}).get("seeking") or "" for s in record.get("searches") or []]
    return [_flat(t) for t in found if len(_flat(t)) > 20]


def official(folder: Path) -> str:
    """The text of the BAG commentaries as the run indexed it. A model may repeat a sentence of it word for word; where
    another step shows the commentary itself, that sentence is the BAG's and not the model's statement."""
    if not (folder / "store.db").is_file():
        return ""
    with contextlib.closing(sqlite3.connect(folder / "store.db")) as db:
        return "\n".join(_flat(text) for (text,) in db.execute("SELECT text FROM analyst_index_v3_passage"))


def leaks(text: str, folder: Path, *, shows_commentary: bool = False) -> list[str]:
    """What an output holds that it must not; each finding is named without its content."""
    flat, found = _flat(text), []
    quoted = official(folder) if shows_commentary else ""
    for name, value in os.environ.items():
        if re.search(r"KEY|TOKEN|SECRET", name) and len(value) >= 12 and value in text:
            found.append(f"der Wert von {name}")
    names = {"der Name des Rechners": platform.node(), "der Name des Rechners (kurz)": platform.node().split(".")[0], "der Benutzername": getpass.getuser()}
    found += [what for what, name in names.items() if len(name) > 3 and re.search(rf"\b{re.escape(name)}\b", text, re.IGNORECASE)]
    paths = {str(Path.home()), str(pipeline.ROOT), str(folder), str(folder.resolve())}
    found += ["ein Ordner dieses Rechners" for path in paths if path in text or path.replace("\\", "\\\\") in text]
    if re.search(r"\bsk-[A-Za-z0-9_-]{8,}", text):
        found.append("etwas, das wie ein Schlüssel aussieht")
    found += ["der Wortlaut einer zurückgehaltenen Aussage" for held in withheld(folder) if held in flat and held not in quoted]
    return sorted(set(found))


def _visible(cell: nbformat.NotebookNode) -> str:
    """Every text of a cell's outputs, the HTML without its tags and once as it is."""
    parts = []
    for output in cell.get("outputs", []):
        if "text" in output:
            parts.append(output.text)
        for kind, content in (output.get("data") or {}).items():
            if kind.startswith("text/"):
                parts += [content, re.sub(r"<[^>]+>", " ", content)]
        parts += [str(output.get("evalue", "")), "\n".join(output.get("traceback") or [])]
    return "\n".join(parts)


def _shows_commentary(cell: nbformat.NotebookNode) -> bool:
    """Whether a cell shows the BAG's own text: those of the steps in which no language model writes. Every other
    cell is read as strictly as the stored steps 6 to 8."""
    step = re.search(r'\bp\.step\("(\w+)"', cell.source)
    return step is not None and step[1] not in pipeline.MODEL_STEPS


# --- storing and comparing -----------------------------------------------------------------------------


def store(notebook: nbformat.NotebookNode, folder: Path, *, local: bool) -> list[str]:
    """Write this run into gespeichert/ (and the notebook in place), or say why not."""
    computed = results(folder)
    ending = "-lokal.json" if local else ".json"
    wanted = {
        pipeline._file(key, "local" if local else "claude").name
        for key in (pipeline.MODEL_STEPS if local else pipeline.STEPS)
    }
    lacking = sorted(wanted - set(computed))
    if lacking:
        return [f"nicht gerechnet in diesem Lauf: {', '.join(lacking)}"]
    states = [state for _, _, state in computed[f"schritt-08{ending}"]["daten"]["ki"]]
    if states[0] != "ran" or states[1] not in ("ran", "not_asked"):
        return ["die KI-Prüfungen von Schritt 8 gaben kein Urteil"]
    if computed["schritt-04.json"]["daten"]["leser"]["offen"]:
        return ["das kleine lokale Modell hat in Schritt 4 nicht alles gelesen"]
    if not local:
        clean(notebook)
    strict = {pipeline._file(key, way).name for key in pipeline.MODEL_STEPS for way in ("claude", "local")}  # what a model wrote
    texts = [(name, json.dumps(computed[name], ensure_ascii=False), name not in strict) for name in sorted(wanted)]
    if not local:
        texts += [(f"{NOTEBOOK.name}, Zelle {c['id']}", _visible(c), _shows_commentary(c)) for c in notebook.cells]
    found = [f"{name}: {what}" for name, text, quotes in texts for what in leaks(text, folder, shows_commentary=quotes)]
    if found:
        return found
    if not local:
        written = nbformat.writes(notebook) + "\n"
        if len(written.encode("utf-8")) > LARGEST:
            return [f"das Notebook ist grösser als {LARGEST} Bytes"]
        NOTEBOOK.write_text(written, encoding="utf-8", newline="\n")
    pipeline.STORE.mkdir(exist_ok=True)
    for file in (folder / "ergebnisse").iterdir():
        if file.name.endswith(ending) and file.name in wanted or (not local and file.suffix == ".png"):
            shutil.copyfile(file, pipeline.STORE / file.name)
    return []


def clean(notebook: nbformat.NotebookNode) -> None:
    """Keep only what a reader needs: no timing and no empty output."""
    for cell in notebook.cells:
        cell.metadata.pop("execution", None)
    notebook.metadata.language_info.pop("version", None)


def _answer(record: dict) -> dict:
    """The answer of step 9 without what every run makes anew: its ID and its time."""
    return {k: v for k, v in record["daten"]["antwort"].items() if k not in ("answer_id", "created_at")}


def compare(folder: Path) -> list[str]:
    """What this run computed otherwise than the stored one; [] when all four are the same."""
    now = results(folder)
    then = {f.name: json.loads(f.read_text(encoding="utf-8")) for f in pipeline.STORE.glob("schritt-*.json")}
    reads = {
        "Schritt 2, dieselben Passagen": ("schritt-02.json", lambda r: r["daten"]["alle"]),
        "Schritt 4, derselbe Vergleichsschlüssel": ("schritt-04.json", lambda r: r["daten"]["comparison_key"]),
        "Schritt 5, dieselbe Reihenfolge nach Wörtern (BM25)": ("schritt-05.json", lambda r: r["daten"]["reihenfolge_bm25"]),
        "Schritt 9, derselbe Inhalt der Antwort": ("schritt-09.json", _answer),
    }
    found = []
    for what, (name, read) in reads.items():
        if name not in now:
            found.append(f"{what}: in diesem Lauf nicht gerechnet")
        elif read(now[name]) != read(then[name]):
            found.append(f"{what}: anders als gespeichert")
        else:
            print(f"gleich: {what}")
    return found


def main() -> int:
    """Run, report, and store or compare when asked."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, help="file for the executed notebook")
    parser.add_argument("--arbeitsordner", type=Path, help="keep databases, books and run records in this new folder")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--speichern", action="store_true", help="store the notebook and all outputs")
    group.add_argument("--speichern-lokal", action="store_true", help="store steps 6 to 8 as the second run")
    group.add_argument("--vergleichen", action="store_true", help="compare with the stored outputs")
    args = parser.parse_args()
    if args.arbeitsordner and args.arbeitsordner.exists() and any(args.arbeitsordner.iterdir()):
        parser.error("--arbeitsordner must be a new or an empty folder")
    folder = (args.arbeitsordner or Path(tempfile.mkdtemp(prefix="tarifhub-notebook-"))).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    if args.speichern_lokal:
        os.environ.pop("ANTHROPIC_API_KEY", None)
    try:
        notebook, run = execute(folder)
        found = problems(notebook)
        computed = [r["schritt"] for r in results(run).values()] if (run / "ergebnisse").is_dir() else []
        print(f"jetzt gerechnet: {', '.join(computed) or 'kein Schritt'}")
        if not found and (args.speichern or args.speichern_lokal):
            found = store(notebook, run, local=args.speichern_lokal)
        if not args.speichern:
            out = args.out or Path(tempfile.mkdtemp(prefix="tarifhub-notebook-")) / NOTEBOOK.name
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(nbformat.writes(notebook) + "\n", encoding="utf-8", newline="\n")
            print(f"das ausgeführte Notebook: {out}")
        if not found and args.vergleichen:
            found = compare(run)
    finally:
        if not args.arbeitsordner:
            shutil.rmtree(folder, ignore_errors=True)
    for line in found:
        print(f"PROBLEM: {line}", file=sys.stderr)
    print("Fehler" if found else "ohne Fehler")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
