"""Materialise only the two development editions and the prepared comparison, from the repo root."""

import hashlib
import json
import shutil
import sys
from pathlib import Path

DATES = ("2026-01-01", "2026-07-01")
COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"
QUESTIONS = {
    "pair-a": ["4700.00", "1368.00"],
    "pair-b": ["1012.00", "1745.00"],
    **{p: [p] for p in ("4700.00", "1368.00", "1012.00", "1745.00")},
}
HERE = Path(__file__).resolve().parents[2]
ROOT = HERE.parents[2]
SCRATCH = ROOT / ".scratch"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


def originals():
    root = ROOT / "data/manifests"
    documents = [
        d
        for e in json.loads((root / "bag-al.json").read_bytes())["editions"]
        if e["effective_date"] in DATES
        for d in e["documents"]
    ]
    documents += json.loads((root / "bag-al-commentaries-2026.json").read_bytes())[
        "sources"
    ]
    paths = {}
    for d in documents:
        path = Path(d["path"])
        if (
            path.parent.parent != Path("data/raw/bag/al")
            or path.parent.name not in DATES
        ):
            raise ValueError("unexpected document")
        if paths.setdefault(path, d["sha256"]) != d["sha256"]:
            raise ValueError("manifest disagreement")
    return paths


def checked_copy(src, dst, digest):
    if sha(src) != digest:
        raise ValueError(f"source hash mismatch: {dst.name}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copyfile(src, dst)
    if sha(dst) != digest:
        raise ValueError(f"copy hash mismatch: {dst.name}")
    print(digest, dst.relative_to(ROOT))


if __name__ == "__main__":
    main, backup = map(Path, sys.argv[1:])
    for p, digest in originals().items():
        checked_copy(main / p, ROOT / p, digest)
    for name in ("store.db", "al.db"):
        src = backup / "inst" / name
        checked_copy(src, SCRATCH / "inst" / name, sha(src))
