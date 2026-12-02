"""Wrap one page image into an image-only PDF at a given resolution (the raster control).

    python raster.py <page.png> <out.pdf> <dpi>

Pillow writes the PNG's pixels unchanged as the only content of a one-page PDF whose page size is
pixels * 72 / dpi points, so the copy has the original page's size and no text layer. Run it in
an environment with Pillow (the Docling environment has it).
"""

from __future__ import annotations

import sys

from PIL import Image


def main(png: str, pdf: str, dpi: str) -> None:
    """Write the image-only PDF."""
    with Image.open(png) as image:
        image.convert("RGB").save(pdf, "PDF", resolution=float(dpi))


if __name__ == "__main__":
    main(*sys.argv[1:4])
