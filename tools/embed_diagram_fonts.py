#!/usr/bin/env python3
"""embed_diagram_fonts: make an exported drawing look the same in every browser. Standard library only.

GitLab and GitHub show an SVG as an image (<img>). A browser loads nothing from outside for an image, so a
web font never arrives there and each reader sees the fonts of his own computer. This script writes the
three small font files of docs/diagrams/fonts/ (SIL Open Font License 1.1, texts beside them) into the SVG.
The labels stay text: they can be searched, and the text checks of this repository read them.

    python3 tools/embed_diagram_fonts.py docs/diagrams/answer-path.svg    # write the fonts into the file
    python3 tools/embed_diagram_fonts.py --check docs/diagrams/*.svg      # write nothing, exit 1 on a finding

Run it after the export from the HTML source, and again after every new export. A second run changes nothing.
"""

import argparse
import base64
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

FONTS = Path(__file__).resolve().parents[1] / "docs" / "diagrams" / "fonts"
FACES = {"Instrument Serif": ("instrument-serif", "400"), "Geist": ("geist", "400 600"),
         "Geist Mono": ("geist-mono", "500")}  # family: (file, weights it holds)
# what the font files hold; any other character falls back to a font of the reader's computer
HELD = {*map(chr, range(0x20, 0x7F)), *"\u00a0§«·»×äöüÄÖÜàèé–‘’“”…→≤≥"}
START, END = "/* fonts: tools/embed_diagram_fonts.py */", "/* end of fonts */"
BLOCK = re.compile(r"<style>" + re.escape(START) + r".*?" + re.escape(END) + r"</style>\n?", re.DOTALL)


def findings(svg: str) -> list[str]:
    """What keeps a drawing from showing whole and still wherever it is shown as an image."""
    body = BLOCK.sub("", svg)
    root = ET.fromstring(body)
    out = [f"no {name} on the root element" for name in ("viewBox", "width", "height") if not root.get(name)]
    refused = {"a script": r"<script\b", "a CDATA block (older GitLab versions drop it)": r"<!\[CDATA\[",
               "HTML inside the drawing": r"<foreignObject\b", "an @import": r"@import\b",
               "an address outside the file": r"(?:href|src)\s*=\s*[\"'](?!#|data:)|url\(\s*[\"']?(?!#|[\"']?data:)"}
    out += [what for what, pattern in refused.items() if re.search(pattern, body, re.IGNORECASE)]
    if re.search(r"animation|<animate", body):
        if "prefers-reduced-motion" not in body:
            out.append("motion without a rule for prefers-reduced-motion")
        if re.search(r"\binfinite\b|indefinite", body):
            out.append("motion that never ends")
    sizes = [float(s) for s in re.findall(r"font-size\s*[=:]\s*[\"']?\s*([\d.]+)", body)]
    if sizes and root.get("viewBox") and min(sizes) * 960 / max(float(root.get("viewBox").split()[2]), 960) < 11:
        out.append(f"text smaller than 11 pixels at a width of 960 (font-size {min(sizes):g})")
    texts = "".join("".join(t.itertext()) for t in root.iter("{http://www.w3.org/2000/svg}text"))
    if missing := sorted({c for c in texts if c not in HELD and not c.isspace()}):
        out.append("characters the font files do not hold: " + " ".join(missing))
    return out


def embed(svg: str) -> str:
    """The drawing with the fonts it names and, where the export left them out, its width and height."""
    svg = BLOCK.sub("", svg)
    root = ET.fromstring(svg)
    if root.get("viewBox") and not root.get("width") and not root.get("height"):
        width, height = root.get("viewBox").split()[2:]
        svg = svg.replace("<svg ", f'<svg width="{width}" height="{height}" ', 1)
    rules = [f"@font-face{{font-family:'{family}';font-weight:{weight};src:url(data:font/woff2;base64,"
             f"{base64.b64encode((FONTS / f'{name}.woff2').read_bytes()).decode()}) format('woff2')}}"
             for family, (name, weight) in FACES.items() if f"'{family}'" in svg]
    block = f"<style>{START}\n" + "\n".join(rules) + f"\n{END}</style>\n"
    at = re.search(r"</desc>\s*", svg)
    if not rules or not at:
        raise SystemExit("this drawing names none of the three fonts, or has no <desc>")
    return svg[: at.end()] + block + svg[at.end():]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--check", action="store_true", help="write nothing; report findings and missing fonts")
    args = ap.parse_args()
    bad = 0
    for path in args.files:
        svg = path.read_text(encoding="utf-8")
        done = embed(svg)
        found = findings(svg if args.check else done)
        if args.check and done != svg:
            found.append("the fonts are missing or not those of docs/diagrams/fonts/")
        elif not args.check and not found:
            path.write_text(done, encoding="utf-8")
        bad += bool(found)
        print(f"{path}: {'; '.join(found) or 'ok'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
