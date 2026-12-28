"""Fetch what the notebook needs and this computer does not have: macOS, Linux and Windows.

    uv run --project services/ingestion --frozen --extra ai \\
        --with-requirements notebooks/ai-pipeline/requirements.txt python notebooks/ai-pipeline/vorbereiten.py

(On one line in PowerShell.) Run it in the folder that holds the project's README.md, once. It fetches

* pdftotext 26.02.0 from conda-forge with micromamba, a pinned release checked by its SHA-256, into
  ~/.local/share/tarifhub/poppler, the folder the README at the top uses as well;
* the originals of the BAG, through ``analyst_provision.originals`` (pinned addresses and SHA-256);
* the search model at its pinned revision, through ``analyst_provision.e5_model``.

Before each download it prints what it is and how big. What is there already is left alone, so a second run
fetches nothing. It installs no Ollama and pulls no language model; it says how. It asks for no key.
Exit 0: everything is there. Exit 1: something is missing, named in the last lines.
"""

from __future__ import annotations

import hashlib
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request

import pipeline

RELEASE = "2.10.0-1"
RELEASES = "https://github.com/mamba-org/micromamba-releases/releases/download"
# system and processor -> the file of the release, its SHA-256 and its size in bytes
MICROMAMBA = {
    ("Darwin", "arm64"): ("micromamba-osx-arm64", "488515013ecdeb3756bb81439a58d612866abecd0b3f3bbbc69de5e31a04efff", 15654896),
    ("Darwin", "x86_64"): ("micromamba-osx-64", "0d6a447ffb45a422089b10da0ee284a975e3c511e8445d561ce527626c542324", 17542000),
    ("Linux", "x86_64"): ("micromamba-linux-64", "73ffc9f5294c552c6abf3c647a014e3076a19e6dccd01286302e923a1cba9d1d", 19122904),
    ("Linux", "aarch64"): ("micromamba-linux-aarch64", "5f052d6b83c48b49cadd4a1819600835e8d9d33052879a9b68c9880de90e4b07", 23199128),
    ("Windows", "AMD64"): ("micromamba-win-64.exe", "6435d25936a58e4c23c83429f5e9d925405929725a10107aa2c6b38527eadb79", 11867136),
}


class Missing(Exception):
    """A part that could not be fetched, in words."""


def main() -> int:
    """Look, fetch what is missing part by part, look again."""
    pinned = pipeline.poppler_folder()
    if pinned is not None:
        os.environ["PATH"] = str(pinned) + os.pathsep + os.environ.get("PATH", "")
    sys.path.insert(0, str(pipeline.TOOLS))
    began, failed = time.monotonic(), []
    for name, part in (("pdftotext", pdftotext), ("Originale des BAG", originals), ("Suchmodell", search_model)):
        print(f"\n== {name}", flush=True)
        started = time.monotonic()
        try:
            part()
        except Exception as exc:  # noqa: BLE001 - one missing part must not keep the others away
            failed.append(name)
            print(f"   FEHLT WEITERHIN: {exc}", flush=True)
        else:
            print(f"   fertig nach {time.monotonic() - started:.0f} s", flush=True)
    language_models()
    print(f"\n== Ergebnis nach {time.monotonic() - began:.0f} s")
    if failed:
        print(f"   Es fehlt: {', '.join(failed)}. Das Notebook läuft trotzdem und zeigt dort gespeicherte Ausgaben.")
    else:
        print("   Alles da, was der Weg ohne Schlüssel braucht.")
    print(f"   Weiter mit:\n   {pipeline.START}")
    return 1 if failed else 0


def pdftotext() -> None:
    """The tested pdftotext, unless the one found first is it already."""
    version = pipeline.pdftotext_version()
    if version == pipeline.PDFTOTEXT_VERSION:
        print(f"   schon da: Version {version}")
        return
    if version:
        print(f"   gefunden ist Version {version}, geprüft ist {pipeline.PDFTOTEXT_VERSION}; die geprüfte kommt daneben")
    machine = (platform.system(), platform.machine())
    if machine not in MICROMAMBA:
        raise Missing(f"für {' '.join(machine)} ist keine Fassung festgelegt; bitte poppler {pipeline.PDFTOTEXT_VERSION} selbst installieren")
    name, sha256, size = MICROMAMBA[machine]
    tool = pipeline.POPPLER / "bin" / ("micromamba.exe" if machine[0] == "Windows" else "micromamba")
    if not tool.is_file() or hashlib.sha256(tool.read_bytes()).hexdigest() != sha256:
        print(f"   lädt micromamba {RELEASE}, das Werkzeug, das pdftotext holt: {_mb(size)}", flush=True)
        data = _fetch(f"{RELEASES}/{RELEASE}/{name}")
        if hashlib.sha256(data).hexdigest() != sha256:
            raise Missing("micromamba kam mit anderen Bytes an als festgelegt; nichts wurde ausgeführt")
        tool.parent.mkdir(parents=True, exist_ok=True)
        partial = tool.with_name(tool.name + ".teil")
        partial.write_bytes(data)
        partial.chmod(0o755)
        os.replace(partial, tool)
    print(f"   lädt poppler {pipeline.PDFTOTEXT_VERSION} mit allem, was es braucht, von conda-forge: rund {POPPLER_MB[machine[0]]} MB", flush=True)
    folder = pipeline.POPPLER / "env"
    command = [str(tool), "create", "-y", "-q", "--no-rc", "-r", str(pipeline.POPPLER / "root"), "-p", str(folder),
               "--override-channels", "-c", "conda-forge", f"poppler={pipeline.PDFTOTEXT_VERSION}"]
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if done.returncode != 0:
        raise Missing(f"micromamba endete mit {done.returncode}: {pipeline.scrub((done.stderr or done.stdout).strip()[-400:])}")
    # the archives are unpacked now; only the installed files are needed
    shutil.rmtree(pipeline.POPPLER / "root" / "pkgs", ignore_errors=True)
    where = pipeline.poppler_folder()
    if where is None:
        raise Missing("poppler ist installiert, aber pdftotext liegt nicht am erwarteten Ort")
    os.environ["PATH"] = str(where) + os.pathsep + os.environ.get("PATH", "")
    version = pipeline.pdftotext_version()
    if version != pipeline.PDFTOTEXT_VERSION:
        raise Missing(f"pdftotext meldet Version {version}")
    print(f"   installiert: Version {version}")


# What micromamba fetches for poppler, index and packages together: measured on 28 December 2026.
POPPLER_MB = {"Darwin": 60, "Linux": 80, "Windows": 80}


def originals() -> None:
    """The BAG files the manifest pins, through the project's own download."""
    import analyst_provision  # noqa: PLC0415 - after the search path is set

    have, want = pipeline.originals()
    if have < want:
        print(f"   lädt {want - have} von {want} Dateien der Analysenliste und ihrer Kommentare vom BAG: zusammen höchstens 24 MB", flush=True)
    else:
        print(f"   schon da: {have} von {want} Dateien mit den richtigen Prüfsummen")
    print("   dazu, falls es fehlt, ein Handbuch von 0.5 MB, das kein Schritt liest", flush=True)
    done = analyst_provision.originals(pipeline.ROOT / "data/manifests/bag-al.json", offline=False)
    print(f"   geladen: {sum(d['action'] == 'downloaded' for d in done)}, geprüft: {len(done)}")


def search_model() -> None:
    """The pinned revision of multilingual-e5-large, through the project's own download."""
    import analyst_provision  # noqa: PLC0415

    if pipeline.e5_present():
        print("   schon da: multilingual-e5-large in der festgelegten Revision")
        return
    print(f"   lädt {analyst_provision.E5_MODEL}, Revision {analyst_provision.E5_REVISION[:8]}, von Hugging Face: 2.3 GB", flush=True)
    done = analyst_provision.e5_model(offline=False)
    print(f"   geladen: {done['downloaded']} von {done['files']} Dateien")


def language_models() -> None:
    """How to get what this script does not install: Ollama and its two models."""
    print("\n== Sprachmodelle: nicht nötig für den Weg ohne Schlüssel")
    models = pipeline.ollama_models()
    if models is None:
        print("   Ollama antwortet nicht. Wer lokale Modelle will: https://ollama.com installieren und starten, dann")
    for name, use, size in (
        (pipeline.READER_MODEL, "liest in Schritt 4 den Kommentar", "2.5 GB"),
        (pipeline.AGENT_MODEL, "antwortet in den Schritten 6 bis 8 anstelle von Claude", "6.6 GB"),
    ):
        there = name in (models or [])
        print(f"   {'schon da:' if there else 'ollama pull'} {name}  ({use}, {size})")


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "tarifhub-notebook"})
    with urllib.request.urlopen(request, timeout=120) as answer:
        return answer.read()


def _mb(size: int) -> str:
    return f"{size / 1e6:.0f} MB"


if __name__ == "__main__":
    raise SystemExit(main())
