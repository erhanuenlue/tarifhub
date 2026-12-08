"""The evaluation snapshot of the protected Z4 run: the passage index's evaluation revision
(ADR-031) as the ``Snapshot`` the runner takes (``z4_runner``).

A ``primary`` set, the test itself, is the one run that may read a test family (ADR-036). Its
snapshot is an evaluation revision of the passage index: the development revision plus the
commentaries the frozen split's test families lie in, whole.

``evaluation_snapshot`` reads such a revision: every commentary passage as a record the runner
and the packet take, and a retriever that ranks through ``PassageIndex.search`` on that one
revision. ``build`` makes the revision: a development ingest under the split's lock list, then
the locked ingest of the test families' commentaries under a frozen settings file. A source
sealed from 2027-01-01 is never opened: ``build`` leaves it unread, and a revision that holds
one gives no snapshot.

An edition of the snapshot is a date, as a question and a judge name it: a commentary is filed
under the first date it is effective on, and its record keeps the source's ID (``source_id``,
which can be that date and a word, and is what the split keys a family's sections by). A date
a commentary only stays effective on is no edition of the snapshot.

The index is a local SQLite file outside the repository (it holds test-family text), in a
schema of its own (``SCHEMA``). Passages are cut and embedded as the product index cuts them
(``product_index.settings``), so the test measures the product's retrieval.

    python3 tools/commentary_rag/z4/z4_evaluation.py settings --out <settings file>
    python3 tools/commentary_rag/z4/z4_evaluation.py build --index <file outside the
        repository> --manifest <AL manifest> --manifest <commentary sources manifest>
        --frozen-settings <settings file, marked frozen>

``settings`` writes the settings of this installation unfrozen; marking the file frozen is a
decision of the person who runs the test. Both commands print counts and hashes only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import passage_index as pi
import product_index
import retrieval
import z4_questions as zq
import z4_runner as zr

SCHEMA = "z4_evaluation"
ROLE = "kommentar"  # the variants search the commentary (ADR-026's search_commentary)


class NoEvaluationRevision(ValueError):
    """The index holds no evaluation revision this snapshot can be read from: a protected run
    never falls back to a development revision, which lacks the test families' passages."""


def evaluation_snapshot(index: pi.PassageIndex) -> zr.Snapshot:
    """The current evaluation revision of ``index`` as the runner's snapshot."""

    revision = index.current_revision("evaluation")
    if revision is None:
        raise NoEvaluationRevision("the index holds no evaluation revision")
    [info] = [r for r in index.revisions() if r.revision == revision]
    if info.settings_sha256 != index.settings.sha256():
        # another parser, cut or embedding model: a query would not be ranked as the
        # revision's passages were indexed
        raise NoEvaluationRevision(
            "the index is opened under other settings than its evaluation revision was "
            "built with"
        )
    held = index.held(revision)  # the documents' metadata: no page and no passage is read
    if any(date[:4] >= zq.SEALED_YEAR for d in held for date in d.effective_dates):
        # ADR-031 admits a sealed source to an evaluation revision; this command reads none
        raise NoEvaluationRevision(
            "the evaluation revision holds a source sealed from 2027: its text is not read"
        )
    filed = {d.document_sha256: d.effective_dates[0] for d in held}
    passages = {}
    sources: dict[str, set[str]] = {}
    for row in index.passages(revision):
        if row["role"] != ROLE:
            continue
        pid = product_index.passage_id(row["locator"])
        edition = filed[row["document_sha256"]]
        sources.setdefault(edition, set()).add(row["edition"])
        passages[pid] = {
            "passage_id": pid,
            "edition": edition,
            "source_id": row["edition"],
            "page": row["page"],
            "page_label": row["page_label"],
            "section": row["section"],
            "section_title": row["section_title"],
            "document_title": row["title"],
            "text": row["text"],
            "context": row["context"],
            "text_sha256": hashlib.sha256(row["text"].encode("utf-8")).hexdigest(),
            "passage_key": row["passage_key"],
            "index_revision": revision,
            "document_sha256": row["document_sha256"],
            "source_url": row["source_url"],
        }
    return zr.Snapshot(
        passages=passages,
        retriever=IndexRetriever(index, revision, sources, len(passages)),
    )


class NoTestSource(ValueError):
    """The split locks nothing in the sources given: there is no evaluation revision to add."""


def build(
    index: pi.PassageIndex,
    sources: Sequence[pi.Source],
    *,
    split: Path,
    frozen_settings: Path,
    split_sha256: str | None = None,
) -> dict:
    """Build the evaluation snapshot's index from ``sources`` and say what it holds, in counts.

    First the development revision: every source, without the sections and pages the split
    locks for its test families and without the sealed sources. Then the evaluation revision:
    the commentaries those test families lie in, whole, under the frozen settings file.

    A source the split seals (effective from 2027-01-01) is never opened, in either step: a
    split without the sealed slot is refused, and so is one whose bytes do not hash to
    ``split_sha256`` (the command gives the frozen split's pinned hash), before any source
    is read.
    """

    frozen, _ = pi.load_frozen_settings(Path(frozen_settings))
    if frozen != index.settings:  # refused before the first revision, not after it
        raise pi.PassageIndexError(["the frozen settings differ from this index's settings"])
    sources = list(sources)
    locks = pi.exclusions_from_split(split, sources)
    if split_sha256 is not None and locks.split_sha256 != split_sha256:
        raise pi.PassageIndexError(["the split is not the frozen split (its hash is pinned)"])
    if locks.sealed_from is None:
        raise pi.PassageIndexError(
            ["the split reserves no sealed slot: nothing would keep a 2027 source unread"]
        )
    whole = {s.sha256: locks.lock(s.sha256, s.effective_dates) for s in sources}
    test = [
        s for s in sources if whole[s.sha256] is None and locks.reason_for(s.sha256) == "test"
    ]
    if not test:
        raise NoTestSource("the split locks no section or page of these sources")
    development = index.ingest(
        sources, exclusions=locks, note="Z4 evaluation index: development members"
    )
    evaluation = index.ingest_locked(
        test,
        exclusions=locks,
        frozen_settings=frozen_settings,
        note="Z4 evaluation index: the test families' commentaries",
    )
    snapshot = evaluation_snapshot(index)
    return {
        "development_revision": development.revision,
        "evaluation_revision": evaluation.revision,
        "sources": len(sources),
        "test_sources": len(test),
        "sealed_sources_left_unread": sum(
            lock is not None and lock.reason == "sealed" for lock in whole.values()
        ),
        "passages": len(snapshot.passages),
        "snapshot_sha256": snapshot.sha256,
    }


class IndexRetriever:
    """The runner's retriever over one revision of the index: the hybrid ranking of
    ``retrieval.py`` through ``PassageIndex.search``, over every commentary passage of the
    editions asked for. No holdout lock is applied: this is the snapshot of the test itself.

    ``sources`` names, per edition (a date), the IDs of the commentary sources filed under it:
    the index selects by a source's ID."""

    def __init__(
        self,
        index: pi.PassageIndex,
        revision: int,
        sources: Mapping[str, Collection[str]],
        passages: int,
    ) -> None:
        self._index = index
        self._revision = revision
        self._sources = {edition: sorted(ids) for edition, ids in sources.items()}
        self._passages = passages

    def rank(self, query: str, *, method: str, editions) -> list[retrieval.Hit]:
        """The commentary passages of ``editions``, best first, as ``retrieval.Retriever.rank``
        returns them. An edition without a commentary here is refused, as it is there."""

        wanted = list(dict.fromkeys(editions))
        unknown = sorted(set(wanted) - set(self._sources))
        if not wanted:
            raise ValueError("select at least one edition")
        if unknown:
            raise ValueError(
                f"unknown edition(s) {', '.join(unknown)}; the snapshot has "
                f"{', '.join(sorted(self._sources))}"
            )
        result = self._index.search(
            query,
            editions=[source for edition in wanted for source in self._sources[edition]],
            roles=[ROLE],
            k=max(1, self._passages),
            revision=self._revision,
            method=method,
        )
        return [
            retrieval.Hit(product_index.passage_id(hit.locator), _score(hit.scores, method))
            for hit in result.hits
        ]


def _score(scores: pi.Scores, method: str) -> float:
    return {"hybrid": scores.rrf, "bm25": scores.bm25, "dense": scores.dense}[method]


def open_index(path: Path, e5) -> pi.PassageIndex:
    """The evaluation index in the local SQLite file ``path``, with the installation's e5
    model and the product index's settings."""

    return pi.PassageIndex.open(
        f"sqlite:///{zq.require_local(Path(path))}",
        embedder=e5.embedder,
        count_passage_tokens=lambda text: e5.count(text, "passage"),
        count_query_tokens=lambda text: e5.count(text, "query"),
        settings=product_index.settings(e5),
        schema=SCHEMA,
    )


class NoEmbedder(RuntimeError):
    """The cached e5 model cannot be loaded offline: nothing is downloaded in its place."""


def e5():
    """The cached multilingual-e5 model, offline (``run_question._e5``)."""

    import run_question  # noqa: PLC0415 - loads the model packages only when a command runs

    try:
        return run_question._e5()
    except run_question._Stop as stop:
        raise NoEmbedder(str(stop)) from None


def _build_command(args: argparse.Namespace) -> int:
    try:
        index = open_index(args.index, e5())
    except (zq.NotLocal, NoEmbedder) as refused:
        print(f"refused: {refused}")
        return 2
    try:
        sources = [
            s for manifest in args.manifest for s in pi.sources_from_manifest(manifest)
        ]
        report = build(
            index,
            sources,
            split=zq.SPLIT_PATH,  # the frozen split and no other: its hash is pinned
            split_sha256=zq.SPLIT_SHA256,
            frozen_settings=args.frozen_settings,
        )
    except (pi.PassageIndexError, NoTestSource) as refused:
        problems = getattr(refused, "problems", None) or [str(refused)]
        print(f"refused: {len(problems)} finding(s)")
        if args.show_findings:  # they name files, and families of the split
            print("\n".join(f"- {problem}" for problem in problems))
        else:
            print("the findings are printed with --show-findings")
        return 2
    finally:
        index.close()
    sealed = report["sealed_sources_left_unread"]
    print(
        f"development revision {report['development_revision']}, "
        f"evaluation revision {report['evaluation_revision']}: {report['passages']} passages "
        f"of {report['sources'] - sealed} sources, {report['test_sources']} of them added "
        f"whole for the test; {sealed} sealed source{'' if sealed == 1 else 's'} left unread"
    )
    print(f"snapshot sha256 {report['snapshot_sha256']}")
    return 0


def _settings_command(args: argparse.Namespace) -> int:
    try:
        out = zq.require_local(args.out)
        current = product_index.settings(e5())
    except (zq.NotLocal, NoEmbedder) as refused:
        print(f"refused: {refused}")
        return 2
    settings = pi.FrozenSettings(version=1, frozen=False, settings=current)
    out.write_text(
        json.dumps(settings.model_dump(mode="json", exclude_none=True), indent=1) + "\n",
        encoding="utf-8",
    )
    print(f"written unfrozen to {out}; sha256 of the settings {settings.settings.sha256()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """``build`` the evaluation index, or write this installation's ``settings`` unfrozen.

    ``build`` reads the frozen split (``z4_questions.SPLIT_PATH``, by its pinned hash).
    Exit 2 when the build is refused: no evaluation revision is published.
    """

    parser = argparse.ArgumentParser(description="Z4: the evaluation snapshot's index.")
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("build", help="development members, then the test commentaries")
    make.add_argument("--index", type=Path, required=True, help="a local SQLite file")
    make.add_argument(
        "--manifest",
        type=Path,
        action="append",
        required=True,
        help="an AL manifest or a commentary-source manifest; repeat for several",
    )
    make.add_argument("--frozen-settings", type=Path, required=True)
    make.add_argument("--show-findings", action="store_true", help="print a refusal's findings")
    told = sub.add_parser("settings", help="write this installation's settings, unfrozen")
    told.add_argument("--out", type=Path, required=True, help="a local file")
    args = parser.parse_args(argv)
    return _build_command(args) if args.command == "build" else _settings_command(args)


if __name__ == "__main__":
    raise SystemExit(main())
