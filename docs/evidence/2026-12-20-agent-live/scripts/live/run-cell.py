"""Runs one cell of docs/evidence/2026-12-20-agent-live/manifest.json against the running console
of its route and prints one line. usage: python3 run-cell.py <cell id> [attempt tag, e.g. -r2]
No retry here: a new attempt is a new invocation with its own tag. LIVE_DIR is the folder start-api.sh
uses; the saved answers go to LIVE_DIR/out/<route>/."""
import json
import os
import subprocess
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.abspath(os.path.join(HERE, "../../../../.."))  # the repository root
S = os.environ["LIVE_DIR"]
manifest = json.load(open(f"{W}/docs/evidence/2026-12-20-agent-live/manifest.json"))
cell = next(c for c in manifest["cells"] if c["id"] == sys.argv[1])
tag = cell["id"] + (sys.argv[2] if len(sys.argv) > 2 else "")
route = manifest["routes"][cell["route"]]
base = f"http://127.0.0.1:{route['console_port']}"
out = f"{S}/live/out/{cell['route']}"
env = dict(os.environ, CONSOLE_DIR=f"{W}/apps/tarifguard")
for name in ("TARIFHUB_ANTHROPIC_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "TYPESAFE_API_KEY", "GEMINI_API_KEY"):
    env.pop(name, None)  # the browser driver needs no key
if cell["path"] == "produkt":
    selection = "pair-a" if cell["pair"] == "A" else "pair-b"
    page = base + "/change-analyst/alle-aenderungen#"  # the page moved on 28 December 2026; the driver writes the old path behind it
    args = ["node", f"{HERE}/product-page.cjs", page, out, selection, cell["search_way"], cell["order_way"], tag]
else:
    args = ["node", f"{HERE}/comparison-page.cjs", base, out, f"{S}/live/{cell['route']}/runs", tag, *manifest["pairs"][cell["pair"]]]
r = subprocess.run(args, env=env, capture_output=True, text=True, timeout=3000)
print(tag, r.returncode, (r.stdout.strip().splitlines() or [""])[-1], r.stderr.strip()[-400:])
