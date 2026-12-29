"""One recorded run through the console, as a reader asks it, with the drivers of earlier evidence.

    python3 <this file> <name> <agent|comparison> <console address> <private folder>

The question is 4700.00 with 1368.00. The API behind the console sends its trace to receiver.py and writes its run record below
<private folder>/<route>/runs. Kept in the private folder: what the page showed, and which models Ollama held before and after the run.
A name is used once: every run is kept."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
EVIDENCE = REPO / "docs" / "evidence"
CODES = ("4700.00", "1368.00")
OLLAMA = "http://127.0.0.1:11434"
PRODUCT_PAGE = "/change-analyst/alle-aenderungen#"  # moved here on 28 December 2026; the driver writes the old path behind it


def get(url: str) -> object:
    """A local address, without a proxy."""
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=30) as reply:
        return json.load(reply)


def loaded() -> list[str]:
    """The models Ollama holds in memory now."""
    return sorted(m["name"] for m in get(f"{OLLAMA}/api/ps")["models"])


def main(name: str, way: str, console: str, private: Path) -> None:
    out = private / "pages"
    out.mkdir(parents=True, exist_ok=True)
    if (out / f"{name}.json").exists():
        raise SystemExit("stopped: a run of this name exists")
    route = name.partition("-")[0]
    if way == "agent":
        found = get(f"{console}/api/analyst/comparisons")[0]["comparison_key"]
        command = ["node", str(EVIDENCE / "2026-12-24-local-model-switch/scripts/product-page.cjs"), console + PRODUCT_PAGE, str(out), "pair-a", "agent", "fest", found, name]
    else:
        driver = EVIDENCE / "2026-12-20-agent-live/scripts/live/comparison-page.cjs"
        command = ["node", str(driver), console, str(out), str(private / route / "runs"), name, *CODES]
    before, asked_at = loaded(), datetime.now(timezone.utc).isoformat(timespec="seconds")
    done = subprocess.run(command, cwd=REPO, env={**os.environ, "CONSOLE_DIR": str(REPO / "apps/tarifguard")}, check=False)
    about = {"name": name, "way": way, "route": route, "asked_at": asked_at, "loaded_before": before, "loaded_after": loaded(), "driver_exit": done.returncode}
    (private / f"{name}.about.json").write_text(json.dumps(about, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(about))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3].rstrip("/"), Path(sys.argv[4]).resolve())
