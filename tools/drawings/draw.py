"""draw: writes the six drawings of the documentation and the two of the notebook, or checks them.

    uv run --python 3.12 --no-project --with-requirements tools/drawings/requirements.txt python tools/drawings/draw.py            # write
    uv run --python 3.12 --no-project --with-requirements tools/drawings/requirements.txt python tools/drawings/draw.py --check    # write nothing, exit 1 on a finding

Each script beside this file draws one picture. evidence.py reads every figure and quotation of it again from the evidence
files; when one differs, nothing is written. layouts.json holds the layout of each picture that was looked at: when a text,
a mark or a curve stands somewhere else, that is a finding too. Only the bytes of the embedded fonts are left out of the
comparison: they depend on the version of the font library.
"""

import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import decision
import equal
import evidence
import index
import judges
import measure
import pipeline

ROOT = Path(__file__).resolve().parents[2]
DOCS, NOTEBOOK = "docs/diagrams", "notebooks/ai-pipeline/bilder"
DRAWINGS = {  # file: (script, how it is drawn)
    f"{DOCS}/ai-pipeline.svg": (pipeline, lambda: pipeline.build(pipeline.EN, pipeline.V02)),
    f"{DOCS}/pdf-to-vector.svg": (index, lambda: index.build(index.EN)),
    f"{DOCS}/agent-decision.svg": (decision, decision.build),
    f"{DOCS}/judge-models.svg": (judges, judges.build),
    f"{DOCS}/released-statements.svg": (measure, measure.build),
    f"{DOCS}/agent-equal-passages.svg": (equal, equal.build),
    f"{NOTEBOOK}/schritte.svg": (pipeline, lambda: pipeline.build(pipeline.DE, pipeline.NB)),
    f"{NOTEBOOK}/datenmodell.svg": (index, lambda: index.build(index.DE)),
}


def without_fonts(svg: str) -> str:
    return re.sub(r"base64,[A-Za-z0-9+/=]+", "base64,", svg)


def layout(svg: str) -> str:
    """A checksum of a drawing without its words and its fonts: every place, form and colour in it."""
    bare = re.sub(r"(<(?:title|desc|text)\b[^>]*>)[^<]*", r"\1", without_fonts(svg))
    return hashlib.sha256(bare.encode()).hexdigest()[:16]


def moved(rel: str, svg: str) -> list[str]:
    """The layout, compared with the one that was looked at. The order of the texts and what the marks show is in evidence.py."""
    seen, now = json.loads((ROOT / "tools/drawings/layouts.json").read_text(encoding="utf-8")).get(rel), layout(svg)
    return [] if now == seen else [f"another layout: put {now} into layouts.json, draw, and look at the picture"]


def refused(svg: str) -> list[str]:
    """What keeps a drawing from showing whole and still wherever it is shown as an image."""
    body = without_fonts(svg)
    root = ET.fromstring(body)
    out = [f"no {name} on the root element" for name in ("viewBox", "width", "height") if not root.get(name)]
    for what, pattern in {
        "a script": r"<script\b",
        "HTML inside the drawing": r"<foreignObject\b",
        "an @import": r"@import\b",
        "motion": r"animation|<animate",
        "an address outside the file": r"(?:href|src)\s*=\s*[\"'](?!#|data:)|url\(\s*[\"']?(?!#|[\"']?data:)",
    }.items():
        if re.search(pattern, body, re.IGNORECASE):
            out.append(what)
    if min(float(s) for s in re.findall(r'font-size="([\d.]+)"', body)) < 13:
        out.append("text smaller than 13 pixels")
    return out


def drawing(rel: str) -> tuple[str, list[str]]:
    script, build = DRAWINGS[rel]
    fig = build()
    svg = fig.svg("light")
    return svg, [
        *evidence.FACTS[Path(rel).stem](script).faults(fig),
        *(f"too wide: {line}" for line in fig.wide),
        *moved(rel, svg),
        *refused(svg),
    ]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--check", action="store_true", help="write nothing; exit 1 when a drawing or a figure in it no longer holds"
    )
    check = ap.parse_args().check
    made = {rel: drawing(rel) for rel in DRAWINGS}
    bad = [f"{rel}: {fault}" for rel, (_, faults) in made.items() for fault in faults]
    if check:
        for rel, (svg, _) in made.items():
            path = ROOT / rel
            if not path.is_file() or without_fonts(path.read_text(encoding="utf-8")) != without_fonts(svg):
                bad.append(f"{rel}: not the drawing its script makes")
    if bad:
        print("\n".join(bad), file=sys.stderr)
        return 1
    if not check:
        for rel, (svg, _) in made.items():
            (ROOT / rel).write_text(svg, encoding="utf-8", newline="\n")
    print(f"{len(made)} drawings {'match' if check else 'written from'} their evidence")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
