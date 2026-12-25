"""Open every place the recorded answers name through the viewer's own routes: is it marked there?

    scripts/analyst python <this file> <answers.json>

The script of 24 December 2026 by import: a PDF place has to be found with at least one marked box, a workbook place to be a
cell of the position's row. New here: the cells of a new position's row stand in columns the viewer's row did not show
before, so each of them is asked for through the viewer's route and has to come back with the text the answer shows. No
store is needed, only the checked originals; the run fails when one place is not marked.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

EARLIER = Path(__file__).resolve().parents[2] / "2026-12-24-all-changed-positions" / "scripts"
SPEC = importlib.util.spec_from_file_location("open_places_24_december", EARLIER / "open_places.py")
earlier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(earlier)


def row_cells(answers: dict) -> dict:
    """Every cell of a new position's row through the route the viewer uses, eight at a time as it allows."""
    client, asked, wrong = earlier.TestClient(earlier.analyst_api.app), 0, []
    for answer in answers.values():
        for e in (e for b in answer["positions"] for e in b["elements"] if e.get("cells") and e["kind"] == "new"):
            for at in range(0, len(e["cells"]), 8):
                part = e["cells"][at : at + 8]
                sha = part[0]["source"]["document_sha256"]
                view = client.get(f"/api/v1/sources/{sha}/cells", params={"position": e["position"], "cell": [c["cell"] for c in part]}).json()
                shown = {c["cell"]: (c["column"], c["raw"]) for c in view["cells"]}
                asked += len(part)
                wrong += [c["cell"] for c in part if shown.get(c["cell"]) != (c["column"], c["text"])]
    return {"cells of a new position's row": asked, "not shown by the viewer": wrong}


def main(path: Path) -> int:
    """Both."""
    cells = row_cells(json.loads(path.read_text(encoding="utf-8"))["answers"])
    print(json.dumps(cells))
    return 1 if earlier.main(path) or cells["not shown by the viewer"] else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    raise SystemExit(main(Path(sys.argv[1])))
