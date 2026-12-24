"""Memory of the Mac before a stage, every ten seconds during it and after it: swap used, memory free, and
what Ollama has loaded. ``growth`` reads the swap of a stage."""

from __future__ import annotations

import json
import re
import subprocess
import threading
import time
import urllib.request
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

EVERY_S = 10
_UNITS = {"K": 1 / 1024, "M": 1.0, "G": 1024.0}


def swap_mb(said: str) -> float:
    """Megabytes used in the line ``sysctl vm.swapusage`` prints, with a decimal point or a comma."""
    number, unit = re.search(r"used = ([\d.,]+)([KMG])", said).groups()
    return round(float(number.replace(",", ".")) * _UNITS[unit], 2)


def free_mb(said: str) -> dict[str, int]:
    """What ``vm_stat`` prints: pages free now, and with those macOS can give back at once."""
    size = int(re.search(r"page size of (\d+) bytes", said)[1])
    pages = {k: int(v) for k, v in re.findall(r"^Pages ([\w ]+?):\s+(\d+)\.", said, flags=re.MULTILINE)}
    free = pages["free"] + pages.get("speculative", 0)
    return {
        "free_mb": free * size // 2**20,
        "available_mb": (free + pages.get("inactive", 0) + pages.get("purgeable", 0)) * size // 2**20,
    }


def _said(*command: str) -> str:
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def sample() -> dict:
    """One reading."""
    with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=10) as answer:
        loaded = json.loads(answer.read())["models"]
    return {
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "swap_mb": swap_mb(_said("sysctl", "vm.swapusage")),
        **free_mb(_said("vm_stat")),
        "models": {m["name"]: {"mb": m["size"] // 2**20, "gpu_mb": m["size_vram"] // 2**20} for m in loaded},
    }


@contextmanager
def watched(stage: str, file: Path) -> Iterator[None]:
    """Append the readings of a stage to ``file``: one before, one every ten seconds, one after. A stage
    that goes on after a stop appends a further part of its own."""
    file.parent.mkdir(parents=True, exist_ok=True)
    part, over = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ"), threading.Event()

    def note(when: str) -> None:
        with file.open("a", encoding="utf-8") as log:
            print(json.dumps({"stage": stage, "part": part, "when": when, **sample()}), file=log)

    def during() -> None:
        while not over.wait(EVERY_S):
            try:
                note("during")
            except Exception:  # noqa: BLE001 - a reading that fails is left out, the stage goes on
                continue

    note("before")
    thread = threading.Thread(target=during, daemon=True)
    thread.start()
    try:
        yield
    finally:
        over.set()
        thread.join()
        time.sleep(1)
        note("after")


def growth(samples: Sequence[Mapping]) -> dict:
    """Per stage how much more swap was used at most than directly before it, and at its end. The parts of a
    stage that was stopped count apart, and the largest growth is the stage's."""
    out: dict[str, dict] = {}
    parts: dict[tuple[str, str], list[Mapping]] = {}
    for s in samples:
        parts.setdefault((s["stage"], s["part"]), []).append(s)
    for (stage, _), of in parts.items():
        (before,) = (s["swap_mb"] for s in of if s["when"] == "before")
        most, end = max(s["swap_mb"] for s in of) - before, of[-1]["swap_mb"] - before
        row = out.setdefault(
            stage, {"samples": 0, "parts": 0, "before_mb": before, "most_mb": most, "end_mb": end,
                    "least_free_mb": of[0]["free_mb"], "least_available_mb": of[0]["available_mb"]})  # fmt: skip
        row["samples"] += len(of)
        row["parts"] += 1
        row["most_mb"], row["end_mb"] = round(max(row["most_mb"], most), 2), round(end, 2)
        row["least_free_mb"] = min(row["least_free_mb"], *(s["free_mb"] for s in of))
        row["least_available_mb"] = min(row["least_available_mb"], *(s["available_mb"] for s in of))
        row["complete"] = of[-1]["when"] == "after"
    return out
