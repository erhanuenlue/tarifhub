"""Puts the 25 readings of the first pass (July 2026) into a store, so that its next import shows them.

    python load_first_pass.py <store.db>

The import looks a reading up by its cache key before it asks a model (reviewed_reader.cache_key). With the
measured readings there, it asks nothing for July 2026 and shows what the measurement counted. The file must
exist, and the readings must be of the reader as it is now: the same model, settings and instructions.
Running it again changes nothing. It writes readings and their booked calls, no comparison.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(REPO / p) for p in ("tools/commentary_rag", "services/ingestion/src", "services/api/src")]
sys.dont_write_bytecode = True

import analyst_store  # noqa: E402 - from the paths above
import reviewed_reader  # noqa: E402
import section_reader  # noqa: E402

FIRST_PASS = HERE / "readings/first-pass-july.json"
JOB = "first-pass-of-2026-12-29"  # the readings name where they come from


def load(store: Path) -> tuple[int, int]:
    """How many readings were written and how many identical readings were there."""
    kept = json.loads(FIRST_PASS.read_text(encoding="utf-8"))
    if kept["identity"] != reviewed_reader.identity():
        raise SystemExit("STOP: the readings are of another model, setting or instruction")
    if not store.is_file():  # sqlite would make an empty one
        raise SystemExit(f"STOP: no store at {store}")
    readings = [section_reader.Reading.from_json(r) for r in kept["readings"]]
    if any(r.status != "read" for r in readings):
        raise SystemExit("STOP: an unread pair in the first pass would require a new request")
    with analyst_store.Store(f"sqlite:///{store.resolve()}") as db:
        # A complete reviewed comparison already in the store would survive the import.
        for comparison in db.comparisons():
            stored = comparison["summary"].get("reading") or {}
            if comparison["to_edition"] == kept.get("edition") and stored.get("reader") == kept["identity"] and stored.get("readings") != kept["readings"]:
                raise SystemExit("STOP: the stored comparison has a different reading")
        missing = []
        for reading in readings:
            cached = db.reading(reading.cache_key)
            if cached is None:
                missing.append(reading)
            elif cached != reading:
                raise SystemExit("STOP: the cache holds a different reading under the same key")
        for reading in missing:
            db.save_reading(reading, JOB)
    return len(missing), len(readings) - len(missing)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print("%d readings written, %d identical readings there already" % load(Path(sys.argv[1])))
