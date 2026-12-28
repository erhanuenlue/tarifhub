"""Live check of the page in a real browser, with the local model and Claude (not collected by pytest).

    python tests/live_page.py <folder for screenshots> [ablauf|weitermachen]

It clicks through one run of a known change, takes a picture whenever a step is saved, and compares the numbers on the
page with those of the trace.
"""

import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parents[1]))
from reason_review import config

BASE = "http://127.0.0.1:8059/"


def traced(run: str) -> dict[str, tuple[float, int, float]]:
    """Seconds, tokens and cost per agent, from the spans of one run only."""
    spans = [json.loads(line) for line in (config.RUNS / "spans.jsonl").read_text(encoding="utf-8").splitlines()]
    traces = {s["context"]["trace_id"] for s in spans if s["attributes"].get("gen_ai.conversation.id") == run}
    names = {s["context"]["span_id"]: s["attributes"].get("gen_ai.agent.name", "") for s in spans}
    sums: dict = {}
    for s in spans:
        if s["context"]["trace_id"] in traces and s["attributes"].get("gen_ai.operation.name") == "chat":
            a, agent = s["attributes"], names[s["parent_id"]].split()[0]
            clock = [float(s[k][17:26]) + 60 * int(s[k][14:16]) for k in ("start_time", "end_time")]
            old = sums.get(agent, (0, 0, 0))
            tokens = a["gen_ai.usage.input_tokens"] + a["gen_ai.usage.output_tokens"]
            sums[agent] = (old[0] + (clock[1] - clock[0]) % 3600, old[1] + tokens, old[2] + a["reason_review.cost_usd"])
    return sums


def ablauf(page, shots: Path) -> None:
    page.click("#start")
    seen = []
    while not page.query_selector(".wahl button:not([disabled])"):
        now = page.inner_text(".jetzt")
        if now not in seen:
            seen.append(now)
            page.screenshot(path=shots / f"live-{len(seen)}.png")
            print(len(seen), now)
        page.wait_for_timeout(100)
    page.screenshot(path=shots / "live-halt.png", full_page=True)
    shown = {row.inner_text().split(",")[0]: row.inner_text() for row in page.query_selector_all(".kosten li")}
    run = page.evaluate("performance.getEntriesByType('resource').map(e => e.name).filter(n => /runs\\/A/.test(n)).at(-1)").split("/")[-1]
    for agent, (seconds, tokens, usd) in traced(run).items():
        numbers = re.search(r"([\d.]+) s\s+([\d’]+) Tokens\s+USD ([\d.]+)", shown[agent])
        got = float(numbers[1]), int(numbers[2].replace("’", "")), float(numbers[3])
        assert abs(got[0] - seconds) < 0.06 and got[1] == tokens and abs(got[2] - usd) < 0.0001, (agent, got, seconds, tokens, usd)
        print(agent, "page equals trace", got)
    page.click(".wahl button.haupt")
    page.wait_for_selector("text=Du hast entschieden")
    page.screenshot(path=shots / "live-entschieden.png", full_page=True)
    print(page.inner_text(".jetzt"))


def weitermachen(page, shots: Path) -> None:
    page.click("#start")
    page.wait_for_selector("text=Der Lauf steht still", timeout=120_000)
    page.screenshot(path=shots / "pause-1.png", full_page=True)
    page.click("text=Programm beenden")
    page.wait_for_selector("text=mitten im Lauf beendet")
    page.wait_for_timeout(1500)
    page.screenshot(path=shots / "pause-2.png", full_page=True)
    page.click("text=Neu starten")
    page.wait_for_selector("text=keine Frage zweimal", timeout=120_000)
    page.screenshot(path=shots / "pause-3.png", full_page=True)
    print(page.inner_text(".verlauf"))


if __name__ == "__main__":
    folder, what = Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "ablauf"
    folder.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        tab = browser.new_page(viewport={"width": 1280, "height": 720})
        errors: list = []
        tab.on("pageerror", lambda error: errors.append(str(error)))
        tab.goto(BASE + "#" + what)
        {"ablauf": ablauf, "weitermachen": weitermachen}[what](tab, folder)
        browser.close()
    assert not errors, errors
