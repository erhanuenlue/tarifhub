"""The official changes and the commentary sections the measurement asks about, built as the import builds them.

    python docs/evidence/2026-12-29-reviewed-reader/inputs.py            builds them again and compares with inputs.json
    python docs/evidence/2026-12-29-reviewed-reader/inputs.py --write    writes inputs.json

Two steps of the list are compared: 1 July 2025 to 1 January 2026, and 1 January to 1 July 2026. The
workbook of 1 July 2025 is admitted for this measurement only (rule.md, Source): it is fetched from the
BAG with its SHA-256 into a temporary folder that is removed at the end, never into data/raw, and it is
imported into a database of that folder alone. The other documents are read from data/raw, where step 2
of the installation puts them. No model is asked.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from dataclasses import asdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(REPO / p) for p in ("tools/commentary_rag", "services/ingestion/src", "services/api/src")]
sys.dont_write_bytecode = True
os.environ["TARIFHUB_EMBEDDINGS"] = "stub"  # the records carry no vector here

import analyst_provision  # noqa: E402 - from the paths above
import change_brief  # noqa: E402
import corpus  # noqa: E402
import passage_links  # noqa: E402
import section_reader  # noqa: E402
from tarifhub_ingest.ingestion.edition_comparison import compare_editions  # noqa: E402
from tarifhub_ingest.ingestion.manifest import import_manifest  # noqa: E402
from tarifhub_ingest.storage.db import Database  # noqa: E402

STEPS = (("2025-07-01", "2026-01-01"), ("2026-01-01", "2026-07-01"))
MANIFESTS = {"2025-07-01": "bag-al-2024-2025.json", "2026-01-01": "bag-al.json", "2026-07-01": "bag-al.json"}
ADMITTED = "3bd3020c6d6a14ff5cce81b92a459eacde1de058eb057b5b350f18639c014f61"


def _edition(day: str) -> dict:
    manifest = json.loads((REPO / "data/manifests" / MANIFESTS[day]).read_text(encoding="utf-8"))
    edition = next(e for e in manifest["editions"] if e["effective_date"] == day)
    kinds = ("full_list_xlsx",) if day == "2025-07-01" else ("full_list_xlsx", "commentary_pdf")
    documents = [d for d in edition["documents"] if d["kind"] in kinds]
    if day == "2025-07-01" and [d["sha256"] for d in documents] != [ADMITTED]:
        raise SystemExit("STOP: the workbook of 1 July 2025 is not the admitted one")
    return {**edition, "documents": documents}


def _designations(url: str, day: str) -> dict[str, str | None]:
    db = Database.from_url(url)
    conn = db.connect(read_only=True)
    try:
        cursor = conn.execute("SELECT * FROM tariff")
        names = [c[0] for c in cursor.description]
        rows = [dict(zip(names, tuple(r), strict=True)) for r in cursor.fetchall()]
    finally:
        conn.close()
    return {change_brief.bag_code(r["tariff_code"]): r["designation_de"] for r in rows if str(r["valid_from"])[:10] == day}


def step(root: Path, before: str, day: str) -> dict:
    """One comparison: every change group and every section of the newer edition's commentary."""
    editions = [_edition(before), _edition(day)]
    for document in (d for e in editions for d in e["documents"]):
        target = root / document["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if document["sha256"] == ADMITTED:
            analyst_provision.download(document["source_url"], target, ADMITTED)
        elif not target.exists():
            shutil.copyfile(REPO / document["path"], target)  # the import checks every SHA-256
    manifest = root / "data/manifests" / f"step-{day}.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    head = {"manifest_version": 1, "tariff_system": "EAL", "supporting_documents": []}
    manifest.write_text(json.dumps(head | {"editions": editions}, ensure_ascii=False), encoding="utf-8")
    url = f"sqlite:///{root / f'step-{day}.db'}"
    db = Database.from_url(url)
    conn = db.connect()
    db.init_schema(conn)
    import_manifest(manifest, conn, db)
    conn.close()
    conn = db.connect(read_only=True)
    start, end = date.fromisoformat(before), date.fromisoformat(day)
    comparison = compare_editions(manifest, conn, db, from_date=start, to_date=end)
    conn.close()
    groups = section_reader.change_groups(comparison, _designations(url, day), change_brief.bag_code)

    commentary = next(d for d in editions[1]["documents"] if d["kind"] == "commentary_pdf")
    data = (root / commentary["path"]).read_bytes()
    pages, problem = corpus._extract_pages(shutil.which("pdftotext"), data)
    if problem:
        raise SystemExit(f"STOP: {problem}")
    document = type("Document", (), commentary)
    # the budget only cuts passages; the sections put them together again
    passages = corpus._parse(day, document, commentary["sha256"], pages, lambda t: len(t) // 3, 480).passages
    sections, _ = section_reader.sections(passages, section_reader.footnotes(data))
    sections = passage_links.sections_under_refused(sections, section_reader.headings(data))
    return {"before": before, "edition": day, "groups": [asdict(g) for g in groups], "sections": [asdict(s) for s in sections]}


def main() -> None:
    """Build both steps, then write or compare."""
    with tempfile.TemporaryDirectory(prefix="reviewed-reader-") as folder:
        built = {"schema": "reviewed-reader-inputs/1", "steps": [step(Path(folder), *days) for days in STEPS]}
    text = json.dumps(built, ensure_ascii=False, indent=1) + "\n"
    target = HERE / "inputs.json"
    if "--write" in sys.argv:
        target.write_text(text, encoding="utf-8")
    elif target.read_text(encoding="utf-8") != text:
        raise SystemExit("DIFFERENT: the documents give other inputs than inputs.json")
    for s in built["steps"]:
        print(f"{s['before']} to {s['edition']}: {len(s['groups'])} change groups, {len(s['sections'])} sections")
    print("inputs.json", "written" if "--write" in sys.argv else "unchanged")


if __name__ == "__main__":
    main()
