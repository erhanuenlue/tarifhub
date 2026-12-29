"""Where the files of this experiment lie and which models it uses, each by its exact ID in this one place."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / "data"
EVIDENCE = ROOT / "docs/evidence/2026-12-29-context-search"  # named after the day of the freeze
PRODUCT = ROOT / "tools/commentary_rag"

WRITER = "claude-opus-5-6"  # writes the lines, thinks always (no `thinking`, no temperature: each gives a 400)
WRITER_EFFORT = "medium"
LOCAL_WRITER = "qwen3:4b-instruct-2507-q4_K_M"  # the same lines from this Mac, described only
LOCAL_OPTIONS = {"temperature": 0, "seed": 1, "num_ctx": 16384}
EMBEDDER = "intfloat/multilingual-e5-large"
EMBEDDER_REVISION = "3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3"
E5_LIMIT = 512  # tokens; e5 cuts off the rest without a word

MONTHS = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember")


HELD: dict[Path, bytes] = {}  # during the measuring run: the bytes run.py has checked


def read(path: Path) -> bytes:
    """A file from the disk; during the measuring run only what run.py has read and checked, never the disk."""
    if not HELD:
        return path.read_bytes()
    if path not in HELD:
        raise SystemExit(f"refused: {path.name} is read but not frozen")
    return HELD[path]


def there(path: Path) -> bool:
    return path in HELD if HELD else path.exists()


def load(path: Path):
    return json.loads(read(path))


def save(path: Path, body) -> None:
    path.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def sha256(path: Path) -> str:
    return hashlib.sha256(read(path)).hexdigest()


def day(edition: str) -> str:
    """«2022-07-01» as the BAG prints it: «1. Juli 2022»."""
    year, month, number = edition.split("-")
    return f"{int(number)}. {MONTHS[int(month) - 1]} {year}"


def passages() -> list[dict]:
    """The 106 passages in the order of the documents."""
    return load(DATA / "passages.json")
