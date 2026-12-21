from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import evidence_queries
import passage_index as pi
import product_index
import product_passages
import run_question
from test_analyst_import_api import api, wait_for_job  # noqa: F401
from test_change_brief import JUL
from test_change_brief import env  # noqa: F401


class _RecordedModelStandIn:
    """Offline e5 stand-in with the model metadata and vector width of evidence_queries.json."""

    def __init__(self, recorded: evidence_queries.Recorded) -> None:
        self.limit = recorded.limit
        self.provenance = dict(recorded.provenance)
        self._dim = len(recorded.body["queries"][0]["vector"])

    @property
    def embedder(self):
        return self

    def embed(self, text: str) -> list[float]:
        return [1.0] + [0.0] * (self._dim - 1)

    def embed_query(self, text: str) -> list[float]:
        return [1.0] + [0.0] * (self._dim - 1)

    def count(self, text: str, kind: str) -> int:
        return len(text.split()) + 2


def _candidate_popplers() -> list[str]:
    pdftotext = shutil.which("pdftotext") or "pdftotext"
    local = (
        subprocess.run([pdftotext, "-v"], capture_output=True, text=True, check=False)
        .stderr.splitlines()[0]
    )
    releases = [
        f"pdftotext version {year}.{month:02d}.{patch}"
        for year in range(20, 28)
        for month in range(1, 13)
        for patch in range(10)
    ]
    return list(dict.fromkeys([local, *releases]))


def test_fresh_import_search_matches_committed_evidence_queries(api, monkeypatch):  # noqa: F811
    recorded = evidence_queries.load()
    assert recorded is not None
    assert recorded.index_schema == product_index.SCHEMA

    corpus_sha = hashlib.sha256((product_index.HERE / "corpus.py").read_bytes()).hexdigest()
    chunker = (
        f"corpus._parse, corpus.py sha256 {corpus_sha}; "
        f"product_passages.cut, sha256 {product_passages.source_sha256()}"
    )
    embedding_model = f"{recorded.provenance['model']}@{recorded.provenance.get('cache_revision')}"
    matching_parsers = [
        parser
        for parser in _candidate_popplers()
        if pi.IndexSettings(
            parser=parser,
            chunker=chunker,
            token_budget=product_index.TOKEN_BUDGET,
            embedding_model=embedding_model,
            model_limit=recorded.limit,
        ).sha256()
        == recorded.settings_sha256
    ]
    if matching_parsers:
        monkeypatch.setattr(
            product_index,
            "settings",
            lambda e5: pi.IndexSettings(
                parser=matching_parsers[0],
                chunker=chunker,
                token_budget=product_index.TOKEN_BUDGET,
                embedding_model=f"{e5.provenance['model']}@{e5.provenance.get('cache_revision')}",
                model_limit=e5.limit,
            ),
        )

    stand_in = _RecordedModelStandIn(recorded)
    monkeypatch.setattr(run_question, "_e5", lambda: stand_in)

    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    assert wait_for_job(api)["status"] == "done"
    (comparison,) = api.get("/api/v1/comparisons").json()

    def _no_e5():
        raise AssertionError("evidence answer search loaded e5")

    monkeypatch.setattr(run_question, "_e5", _no_e5)
    first = api.post(
        "/api/v1/evidence-answers",
        json={"comparison": comparison["comparison_key"], "positions": ["1368.00", "4700.00"]},
    )
    assert first.status_code == 200
    answer_id = first.json()["answer_id"]
    second = api.post(f"/api/v1/evidence-answers/{answer_id}/search")
    assert second.status_code == 200
    assert second.json()["search"]["state"] == "ausgeführt"
