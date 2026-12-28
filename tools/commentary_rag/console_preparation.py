"""What the console's view «Vorbereitung» shows (/change-analyst?ansicht=vorbereitung): one real document on its way into the search
index of 1 July 2026, as a small committed file and two pictures.

    scripts/analyst python tools/commentary_rag/console_preparation.py write   # the three files, from the originals
    scripts/analyst python tools/commentary_rag/console_preparation.py check   # whether the originals still give them

Everything is read, nothing is typed: the documents, their hashes and dates from the manifest, the passages from the product's own cut
(``product_index.in_memory``, the index's cut) of the hash-checked originals, the vector of the question about 1368.00 and 4700.00 from
``evidence_queries.json``. The pictures are pages of the original as poppler renders them, the passages of page 6 coloured at the words
the product's own viewer marks (``analyst_api.page_words`` and ``mark_text``).

Originals are never committed and CI has none, so CI does not run this script: ``test_console_preparation.py`` holds the committed file
to the manifest, to the recorded index (``evidence_block1.json``) and to the recorded vector, and the pictures to their hashes.
"""

from __future__ import annotations

import base64
import hashlib
import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

REPO = Path(__file__).resolve().parents[2]
CONSOLE = REPO / "apps" / "tarifguard"
TARGET = CONSOLE / "lib" / "preparation.json"
PICTURES = CONSOLE / "public" / "vorbereitung"
MANIFEST = REPO / "data" / "manifests" / "bag-al.json"
QUERIES = Path(__file__).with_name("evidence_queries.json")
EDITIONS = ("2026-01-01", "2026-07-01")
SHOWN = "2026-07-01/p6/s2.5/5"  # the passage the view follows
PAIR = ["1368.00", "4700.00"]
WHITE = 255
# the brand's sky and line, on white: two tints in turn, and a stronger one for the passage the view follows
TINTS = ((214, 238, 251), (226, 232, 240))
FOLLOWED = (92, 196, 246)
DPI = {"cover": 96, "page": 88}


def _documents() -> dict[str, dict]:
    """The commentary of each edition, as the manifest pins it."""
    listed = json.loads(MANIFEST.read_text(encoding="utf-8"))["editions"]
    return {e["effective_date"]: next(d for d in e["documents"] if d["kind"] == "commentary_pdf") for e in listed
            if e["effective_date"] in EDITIONS}


def vector() -> dict:
    """The recorded vector of the question about both positions, each number as a signed byte, for its picture. ``full`` is the size
    that is painted in full strength: one number in forty is larger, and the largest is nine times the middle one, so that measured
    by it the picture would stay pale."""
    recorded = json.loads(QUERIES.read_text(encoding="utf-8"))
    (query,) = [q for q in recorded["queries"] if q["positions"] == PAIR]
    full = sorted(abs(x) for x in query["vector"])[-len(query["vector"]) // 40]
    small = struct.pack(f"{len(query['vector'])}b", *(round(127 * max(-1, min(1, x / full))) for x in query["vector"]))
    return {
        "model": recorded["model"]["model"], "positions": query["positions"], "question": query["question"],
        "dimensions": len(query["vector"]), "full": full, "values": base64.b64encode(small).decode("ascii"),
    }


def _render(data: bytes, page: int, dpi: int):
    """One page of the original as poppler paints it: its pixels, height x width x 3."""
    import numpy  # noqa: PLC0415 - only where a picture is made

    done = subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-"], input=data, capture_output=True, check=True)
    kind, size, depth, pixels = done.stdout.split(b"\n", 3)
    if (kind, depth) != (b"P6", b"255"):
        raise SystemExit("pdftoppm wrote no plain pixels")
    width, height = map(int, size.split())
    return numpy.frombuffer(pixels, dtype=numpy.uint8, count=width * height * 3).reshape(height, width, 3)


def _png(pixels) -> bytes:
    """A small PNG of these pixels: 32 steps per channel, and of those colours the 256 that stand most often."""
    import numpy  # noqa: PLC0415

    coarse = (pixels.astype(numpy.uint32) * 31 + 127) // WHITE
    codes = coarse[..., 0] * 1024 + coarse[..., 1] * 32 + coarse[..., 2]
    colours, counts = numpy.unique(codes, return_counts=True)
    kept = numpy.sort(colours[numpy.argsort(-counts, kind="stable")][:256])
    parts = numpy.stack([kept // 1024, kept // 32 % 32, kept % 32], axis=1).astype(int)
    index = numpy.zeros(32768, dtype=numpy.uint8)  # a colour that found no place takes the nearest that did
    for code in colours:
        own = numpy.array([code // 1024, code // 32 % 32, code % 32]).astype(int)
        index[code] = int(((parts - own) ** 2).sum(axis=1).argmin())
    height, width = codes.shape
    raw = b"".join(b"\0" + index[line].tobytes() for line in codes)

    def chunk(name: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))

    head = struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0)
    palette = (parts * WHITE // 31).astype(numpy.uint8).tobytes()
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"PLTE", palette) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def _cropped(pixels, box: tuple[float, float, float, float]):
    height, width = pixels.shape[:2]
    x0, y0, x1, y1 = box
    return pixels[round(y0 * height) : round(y1 * height), round(x0 * width) : round(x1 * width)]


def cover(data: bytes) -> bytes:
    """The first page from its head to its title."""
    import analyst_api  # noqa: PLC0415

    width, height, words = analyst_api.page_words(data, 1)
    x0, x1 = min(w[1] for w in words) / width, max(w[3] for w in words) / width
    y0, y1 = min(w[2] for w in words) / height, max(w[4] for w in words) / height
    return _png(_cropped(_render(data, 1, DPI["cover"]), (max(0, x0 - 0.06), max(0, y0 - 0.02), min(1, x1 + 0.04), min(1, y1 + 0.02))))


def page_with_passages(data: bytes, own: list[dict]) -> tuple[bytes, list[str]]:
    """Page 6 with each of its passages coloured where the product's viewer marks its words."""
    import analyst_api  # noqa: PLC0415
    import numpy  # noqa: PLC0415

    page = own[0]["page"]
    width, height, words = analyst_api.page_words(data, page)
    pixels = _render(data, page, DPI["page"]).astype(numpy.uint16)
    tall, wide = pixels.shape[:2]
    overlay = numpy.full_like(pixels, WHITE)
    reach = [1.0, 1.0, 0.0, 0.0]
    for n, passage in enumerate(own):
        found, boxes = analyst_api.mark_text(words, passage["text"])
        if not found:
            raise SystemExit(f"{passage['passage_id']}: its words are not found on page {page}")
        colour = FOLLOWED if passage["passage_id"] == SHOWN else TINTS[n % 2]
        lines: dict[int, list[float]] = {}
        for x0, y0, x1, y1 in ((b[0], b[1], b[2], b[3]) for b in boxes):
            line = lines.setdefault(round(y0 / 4), [x0, y0, x1, y1])
            line[:] = [min(line[0], x0), min(line[1], y0), max(line[2], x1), max(line[3], y1)]
        for x0, y0, x1, y1 in lines.values():
            overlay[round((y0 - 1) / height * tall) : round((y1 + 1) / height * tall),
                    round((x0 - 2) / width * wide) : round((x1 + 2) / width * wide)] = colour
            reach = [min(reach[0], x0 / width), min(reach[1], y0 / height), max(reach[2], x1 / width), max(reach[3], y1 / height)]
    painted = (pixels * overlay // WHITE).astype(numpy.uint8)
    box = (reach[0] - 0.05, reach[1] - 0.012, reach[2] + 0.03, reach[3] + 0.012)
    return _png(_cropped(painted, box)), [p["passage_id"] for p in own]


def build() -> tuple[dict, dict[str, bytes]]:
    """The file's content and the pictures by name, from the originals."""
    import analyst_api  # noqa: PLC0415
    import holdout  # noqa: PLC0415
    import product_index  # noqa: PLC0415
    import run_question  # noqa: PLC0415

    approved = holdout.approve(MANIFEST)
    loaded = run_question._load(approved, editions=EDITIONS)
    built = product_index.in_memory(loaded.built, approved.root, loaded.e5)
    documents = _documents()
    data = {}
    for edition, document in documents.items():
        data[edition] = (approved.root / document["path"]).read_bytes()
        if hashlib.sha256(data[edition]).hexdigest() != document["sha256"]:
            raise SystemExit(f"{document['path']}: the bytes are not those the manifest pins")
    passages = [{"passage_id": p.passage_id, "edition": p.edition, "page": p.page, "section": p.section, "text": p.text} for p in built.passages]
    (shown,) = [p for p in passages if p["passage_id"] == SHOWN]
    on_page = [p for p in passages if p["edition"] == shown["edition"] and p["page"] == shown["page"]]
    pictures = {"titelseite.png": cover(data[shown["edition"]])}
    pictures["seite-6.png"], coloured = page_with_passages(data[shown["edition"]], on_page)
    return {
        "documents": [
            {"edition": e, "sha256": documents[e]["sha256"], "pages": analyst_api._page_count(data[e]),
             "passages": sum(p["edition"] == e for p in passages)}
            for e in EDITIONS
        ],
        "shown": shown,
        "coloured": coloured,
        "vector": vector(),
        "pictures": {name: hashlib.sha256(picture).hexdigest() for name, picture in pictures.items()},
    }, pictures


def dump(content: dict) -> str:
    """The file's text."""
    return json.dumps(content, ensure_ascii=False, indent=1) + "\n"


def main(argv: list[str]) -> None:
    """Write the three files, or say whether the originals still give them."""
    if argv not in (["write"], ["check"]):
        sys.exit(__doc__)
    content, pictures = build()
    if argv == ["write"]:
        PICTURES.mkdir(parents=True, exist_ok=True)
        TARGET.write_text(dump(content), encoding="utf-8")
        for name, picture in pictures.items():
            (PICTURES / name).write_bytes(picture)
        return
    same = TARGET.read_text("utf-8") == dump(content) and all((PICTURES / n).read_bytes() == p for n, p in pictures.items())
    sys.exit(0 if same else "the committed files differ from what the originals give")


if __name__ == "__main__":
    main(sys.argv[1:])
