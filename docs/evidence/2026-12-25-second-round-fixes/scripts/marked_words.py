"""Do the marks of the new sentences lie on exactly their words?

    scripts/analyst python <this file> <answers.json>

Each place a quote of sheet 48b names is opened through the viewer's route. The words of the PDF page that lie under the marked
boxes, read with their coordinates, must be the sentence and no word more, over every line break. The viewer marks words: a
sign that stands alone, such as the «%» of «22,0 %», has no box, there as everywhere on the page, and is named here. Needs the
checked originals.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools" / "commentary_rag"))

import analyst_api
from fastapi.testclient import TestClient

SHEET = "ergaenzung-bd2b797d3054:"


def main(path: Path) -> int:
    """Open each different place once."""
    answers = json.loads(path.read_text(encoding="utf-8"))["answers"]
    cards = [e for a in answers.values() for b in a["positions"] for e in b["elements"] if e.get("approval", "").startswith(SHEET)]
    places = {json.dumps(s, sort_keys=True): (c["approval"].split(":")[1].split("-")[0], s) for c in cards for s in c["sources"]}
    client, approved, wrong = TestClient(analyst_api.app), analyst_api.DOCUMENTS.approve(), 0
    for question, s in places.values():
        view = client.get(f"/api/v1/sources/{s['document_sha256']}/pages/{s['page']}", params={"mode": "text", "find": s["find"], "occurrence": s["occurrence"]}).json()
        width, height, words = analyst_api.page_words(analyst_api.DOCUMENTS.verified(s["document_sha256"], approved)[0], s["page"])
        boxes = [(b["x0"] * width, b["y0"] * height, b["x1"] * width, b["y1"] * height) for b in view["boxes"]]  # shares of the page
        under = [w for w, x0, y0, x1, y1 in words if any(a <= (x0 + x1) / 2 <= c and b <= (y0 + y1) / 2 <= d for a, b, c, d in boxes)]
        alone = [w for w in s["find"][0].split() if not re.search(r"\w", w)]
        plain = lambda ws: re.sub(r"[\s-]", "", "".join(w for w in ws if re.search(r"\w", w)))  # noqa: E731
        same = plain(under) == plain(s["find"][0].split())
        wrong += not same
        print(json.dumps({"question": question, "page": s["page"], "lines": len({round(b[1]) for b in boxes}), "marks exactly its words": same, "signs without a box": alone,
                          **({} if same else {"marked": " ".join(under), "sentence": s["find"]})}, ensure_ascii=False))
    return 1 if wrong or not places else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    raise SystemExit(main(Path(sys.argv[1])))
