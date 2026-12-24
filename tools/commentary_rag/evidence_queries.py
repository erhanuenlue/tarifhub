"""The question vectors of the evidence answer's simple search: recorded once, read with no model.

The simple search (evidence_answer.SEARCH_WAY) is the product index's hybrid ranking: BM25 over
the passages' words, fused with the cosine of each passage's stored e5 vector and the question's.
The passage vectors were recorded when the index was built. The question's vector is recorded
here, once, for each question the product page can ask of the prepared comparison (its six
selections; a pair whose one position is withheld asks that position's own question), by the same
model, and bound to the index revision whose passage vectors it is compared with. At answer time
the search reads the vector from this file (``Recorded``): no model is loaded or run on the
evidence answer's path. A question the file does not hold, or an index revision other than the
recorded one, gives no search ("nicht ermittelt"), never a fallback to the model.

    python tools/commentary_rag/evidence_queries.py record   # once, with the store and the e5 cache
    python tools/commentary_rag/evidence_queries.py record-changed   # the other changed positions' questions

The questions of the other 170 changed positions stand in a second file (``CHANGED``), each vector as the
base64 of its little-endian float32 numbers: e5 gives float32, so nothing is lost, and the file stays near one
megabyte. The first file is pinned by a notebook and stays as it is. ``load`` reads the second beside it only
where both name the same index revision, settings and model.

Recording runs the local e5 model (run_question._e5, offline, nothing downloaded) for these
questions; it is a build step like the index's, not part of an answer.
"""

from __future__ import annotations

import base64
import json
import struct
import sys
from collections.abc import Iterable, Sequence
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMA = "evidence-queries/1"
PATH = HERE / "evidence_queries.json"
CHANGED = HERE / "evidence_queries_changed.json"
CHANGED_SCHEMA = "evidence-queries-base64/1"
_BOUND = ("index_schema", "index_revision", "settings_sha256", "model")  # what both files must share


class NotRecorded(Exception):
    """A question (or a passage) this file holds no vector for: the search does not run."""


class Recorded:
    """The e5 port that product_index.open_index takes, from the recorded file alone: each
    recorded question's vector and token count, the model's identity and input limit. A passage
    is never embedded here (its vector is the index's own), and an unrecorded question is refused."""

    def __init__(self, body: dict) -> None:
        self.body = body
        self.index_schema: str = body["index_schema"]
        self.index_revision: int = body["index_revision"]
        self.settings_sha256: str = body["settings_sha256"]
        self.limit: int = body["model"]["max_seq_length"]
        self.provenance = {
            "model": body["model"]["model"],
            "cache_revision": body["model"]["cache_revision"],
        }
        self._queries = {q["question"]: q for q in body["queries"]}
        self.embedder = self

    def embed(self, text: str) -> list[float]:
        """Refused: the passages' vectors are the index's own."""
        raise NotRecorded("a passage is never embedded on the evidence answer's path")

    def embed_query(self, text: str) -> list[float]:
        """The recorded vector of the question."""
        return list(self._query(text)["vector"])

    def count(self, text: str, kind: str) -> int:
        """The recorded token count of the question (the index refuses one over the limit)."""
        if kind != "query":
            raise NotRecorded("a passage is never counted on the evidence answer's path")
        return int(self._query(text)["query_tokens"])

    def _query(self, text: str) -> dict:
        found = self._queries.get(text)
        if found is None:
            raise NotRecorded("no recorded vector for this question")
        return found


def packed(vector: Sequence[float]) -> str:
    """A vector of float32 numbers as base64, refused where a number is none."""
    data = struct.pack(f"<{len(vector)}f", *vector)
    if list(struct.unpack(f"<{len(vector)}f", data)) != list(vector):
        raise ValueError("the vector is not one of float32 numbers")
    return base64.b64encode(data).decode("ascii")


def unpacked(text: str) -> list[float]:
    """The numbers ``packed`` wrote."""
    data = base64.b64decode(text, validate=True)
    return list(struct.unpack(f"<{len(data) // 4}f", data))


def _changed(body: dict) -> list[dict]:
    """The second file's questions, or none: another schema, or another index, settings or model than ``body``."""
    try:
        second = json.loads(CHANGED.read_text(encoding="utf-8"))
        if second.get("schema") != CHANGED_SCHEMA or any(second[k] != body[k] for k in _BOUND):
            return []
        return [{**{k: v for k, v in q.items() if k != "float32"}, "vector": unpacked(q["float32"])} for q in second["queries"]]
    except (OSError, ValueError, KeyError, TypeError, AttributeError, struct.error):
        return []


def load(path: Path | None = None) -> Recorded | None:
    """The recorded questions, those of the second file beside the first's, or None when the first
    cannot be read or is not of this schema."""
    try:
        body = json.loads((path or PATH).read_text(encoding="utf-8"))
        if body.get("schema") != SCHEMA:
            return None
        held = {q["question"] for q in body["queries"]}
        return Recorded({**body, "queries": [*body["queries"], *(q for q in _changed(body) if q["question"] not in held)]})
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def questions(selections: Iterable[Sequence[str]], end: date) -> list[dict]:
    """The question of each selection (sorted positions), each once, in the product's own form
    (change_brief.brief_question)."""
    import change_brief  # noqa: PLC0415 - the brief's question form

    out: dict[str, dict] = {}
    for positions in selections:
        asked = sorted(positions)
        text = change_brief.brief_question(asked, end)
        out.setdefault(text, {"positions": asked, "question": text})
    return list(out.values())


def record(e5, *, index_schema: str, index_revision: int, settings_sha256: str, asked: list[dict]) -> dict:
    """The file's body: each question's vector and token count from ``e5`` (run_question._E5,
    or a stand-in in the tests), bound to the index revision and its settings."""
    return {
        "schema": SCHEMA,
        "index_schema": index_schema,
        "index_revision": index_revision,
        "settings_sha256": settings_sha256,
        "model": {
            "model": e5.provenance["model"],
            "cache_revision": e5.provenance.get("cache_revision"),
            "max_seq_length": e5.limit,
        },
        "queries": [
            {
                **q,
                "query_tokens": e5.count(q["question"], "query"),
                "vector": [float(x) for x in e5.embedder.embed_query(q["question"])],
            }
            for q in asked
        ],
    }


def dump(body: dict) -> str:
    """The file's text: one line per vector, so a diff shows which question changed."""
    head = {k: v for k, v in body.items() if k != "queries"}
    lines = [json.dumps(head, ensure_ascii=False, indent=1)[:-2] + ',\n "queries": [']
    rows = [" " + json.dumps(q, ensure_ascii=False) for q in body["queries"]]
    return "\n".join(lines) + "\n" + ",\n".join(rows) + "\n ]\n}\n"


def main(argv: Iterable[str]) -> int:  # pragma: no cover - run by hand, with the e5 cache
    command = next(iter(argv), "")
    if command not in ("record", "record-changed"):
        print(__doc__)
        return 2
    import analyst_api  # noqa: PLC0415 - the shell only
    import analyst_store  # noqa: PLC0415
    import approval_sheet  # noqa: PLC0415
    import product_index  # noqa: PLC0415
    import run_question  # noqa: PLC0415

    url = analyst_store.url_from_environment()
    if url is None:
        raise SystemExit("TARIFHUB_ANALYST_STORE_URL is not set")
    # the lock of one approval of the served manifest, as the API applies it per request, before
    # the comparison's index or dates are used (approval_sheet.load does the same)
    approved = analyst_api.DOCUMENTS.approve()
    with analyst_store.Store(url) as store:
        comparison = store.comparison(approval_sheet.COMPARISON)
        codes = [r["code"] for r in store.positions(approval_sheet.COMPARISON)]
    if comparison is None:
        raise SystemExit("the prepared comparison is not in the store")
    try:
        analyst_api._refuse_locked(comparison, approved)
    except analyst_api._Refusal as refusal:
        raise SystemExit(f"refused: {refusal.title}") from None
    index_info = comparison["summary"]["index"]
    e5 = run_question._e5()
    index = product_index.open_index(url, e5)
    try:
        (revision,) = [r for r in index.revisions() if r.revision == index_info["revision"]]
    finally:
        index.close()
    selections = [[p] for p in approval_sheet.SINGLES] + [list(p) for p in approval_sheet.PAIRS]
    if command == "record-changed":
        selections = [[code] for code in codes if code not in approval_sheet.SINGLES]
    body = record(
        e5,
        index_schema=index_info["schema"],
        index_revision=revision.revision,
        settings_sha256=revision.settings_sha256,
        asked=questions(selections, date.fromisoformat(comparison["to_edition"])),
    )
    if command == "record-changed":
        rows = [{**{k: v for k, v in q.items() if k != "vector"}, "float32": packed(q["vector"])} for q in body["queries"]]
        CHANGED.write_text(dump({**body, "schema": CHANGED_SCHEMA, "queries": rows}), encoding="utf-8")
    else:
        PATH.write_text(dump(body), encoding="utf-8")
    print(json.dumps({"questions": len(body["queries"]), "dimensions": len(body["queries"][0]["vector"])}))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.path.insert(0, str(HERE))
    raise SystemExit(main(sys.argv[1:]))
