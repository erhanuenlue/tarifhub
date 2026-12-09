"""The evaluation snapshot of the protected Z4 run: the passage index's evaluation revision
(ADR-031) as the ``Snapshot`` the runner takes (``z4_runner``).

A ``primary`` set, the test itself, is the one run that may read a test family (ADR-036). Its
snapshot is an evaluation revision of the passage index: the development revision plus the
commentaries the frozen split's test families lie in, whole.

``evaluation_snapshot`` reads such a revision: every commentary passage as a record the runner
and the packet take, and a retriever that ranks through ``PassageIndex.search`` on that one
revision. ``build`` makes the revision: a development ingest under the split's lock list, then
the locked ingest of the test families' commentaries under a frozen settings file.

A source effective from 2027-01-01 stays sealed: ``build`` leaves it unread, and a revision
that holds one gives no snapshot. The one exception is the test on curated 2027 families
(ADR-036): for a frozen ``primary`` set that asks on a curated family, ``build`` adds the
commentary of the pinned 2027 manifest (``z4_questions.MATERIAL_2027``, by its SHA-256) to the
evaluation revision, and ``evaluation_snapshot`` reads such a revision for such a set only.
No other 2027 source is admitted, and the development revision never holds one.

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
        [--protected <frozen primary set with curated 2027 families> [--freeze-record <its
        freeze record>]]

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


class NotCurated(ValueError):
    """The set a build is asked to admit 2027 material for is not a frozen primary set that
    asks on a curated 2027 family. Its message names no question, family or edition."""


def curated_set(questions: Path, record: Path) -> zq.FrozenSet:
    """The frozen primary set at ``questions`` that asks on a curated 2027 family.

    The tier is read from the freeze record first: the question file of a ``dev`` or
    ``retrospective`` set stays unopened. Refused (``NotCurated``) when the files are not such a
    set; a set validates only when the pinned count gives each curated family as new."""

    try:
        tier = zq.recorded_tier(record)
    except (OSError, ValueError):
        raise NotCurated("--freeze-record is not the freeze record of a question set") from None
    if tier != "primary":
        raise NotCurated(
            f"the freeze record names a {tier} set: only the test itself, a primary set, "
            "reads 2027 material"
        )
    try:
        frozen = zq.load_frozen(questions, record, None)
    except zq.QuestionSetChanged:
        raise NotCurated("the question file does not match its freeze record") from None
    except zq.QuestionSetInvalid as invalid:
        raise NotCurated(
            "the question file is not a primary set of the frozen split "
            f"({len(invalid.problems)} finding(s), not printed)"
        ) from None
    except (OSError, ValueError):
        raise NotCurated("the question file or its freeze record cannot be read") from None
    if not zq.curated_families(frozen):
        raise NotCurated(
            "the set asks on no curated 2027 family: build without it, the 2027 material "
            "stays unread"
        )
    return frozen


def material_2027(curated: zq.FrozenSet | None) -> list[pi.Source]:
    """The 2027 commentary a run of ``curated`` may read: the commentary of the pinned 2027
    manifest for a primary set that asks on a curated family, nothing for any other set.

    Refused when the manifest's bytes do not hash to ``z4_questions.MATERIAL_2027_SHA256``.
    The passage index hashes the commentary's bytes against its manifest entry before it
    extracts a page."""

    if curated is None or not zq.curated_families(curated):
        return []
    try:
        pinned = hashlib.sha256(zq.MATERIAL_2027.read_bytes()).hexdigest()
    except OSError as error:
        raise pi.PassageIndexError(
            [f"the 2027 manifest cannot be read ({type(error).__name__})"]
        ) from None
    if pinned != zq.MATERIAL_2027_SHA256:
        raise pi.PassageIndexError(["the 2027 manifest is not the pinned one"])
    sources = pi.sources_from_manifest(zq.MATERIAL_2027)
    if not sources or any(s.valid_from[:4] < zq.SEALED_YEAR for s in sources):
        raise pi.PassageIndexError(
            ["the 2027 manifest lists no commentary, or one effective before 2027"]
        )
    return sources


def evaluation_snapshot(
    index: pi.PassageIndex, *, curated: zq.FrozenSet | None = None
) -> zr.Snapshot:
    """The current evaluation revision of ``index`` as the runner's snapshot.

    ``curated`` is the frozen set the snapshot is read for. A revision that holds a source
    effective from 2027 is read only for a primary set that asks on a curated 2027 family, and
    only when each such source is a commentary of the pinned 2027 manifest."""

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
    sealed = {
        d.document_sha256
        for d in held
        if any(date[:4] >= zq.SEALED_YEAR for date in d.effective_dates)
    }
    if sealed:
        # ADR-031 admits a sealed source to an evaluation revision; it is read here for the
        # test on curated 2027 families only
        try:
            admitted = {source.sha256 for source in material_2027(curated)}
        except pi.PassageIndexError:
            raise NoEvaluationRevision(
                "the evaluation revision holds a 2027 source and the 2027 manifest is not the "
                "pinned one: its text is not read"
            ) from None
        if not admitted:
            raise NoEvaluationRevision(
                "the evaluation revision holds a source sealed from 2027: its text is not read"
            )
        if not sealed <= admitted:
            raise NoEvaluationRevision(
                "the evaluation revision holds a 2027 source that is no commentary of the "
                "pinned 2027 manifest: its text is not read"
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


def build(  # noqa: PLR0913 - what it builds from and for, by keyword
    index: pi.PassageIndex,
    sources: Sequence[pi.Source],
    *,
    split: Path,
    frozen_settings: Path,
    split_sha256: str | None = None,
    curated: zq.FrozenSet | None = None,
) -> dict:
    """Build the evaluation snapshot's index from ``sources`` and say what it holds, in counts.

    First the development revision: every source, without the sections and pages the split
    locks for its test families and without the sealed sources. Then the evaluation revision:
    the commentaries those test families lie in, whole, under the frozen settings file.

    A source the split seals (effective from 2027-01-01) is never opened, in either step: a
    split without the sealed slot is refused, and so is one whose bytes do not hash to
    ``split_sha256`` (the command gives the frozen split's pinned hash), before any source
    is read.

    ``curated`` is the frozen primary set the index is built for when it asks on curated 2027
    families: the commentary of the pinned 2027 manifest then joins the evaluation revision,
    and nothing else that is sealed. A set that is not primary or asks on no curated family
    is refused (``NotCurated``) before a source is read.
    """

    if curated is not None and not zq.curated_families(curated):
        raise NotCurated(
            "only a primary set that asks on a curated 2027 family admits 2027 material"
        )
    material = material_2027(curated)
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
        [*test, *material],
        exclusions=locks,
        frozen_settings=frozen_settings,
        note="Z4 evaluation index: the test families' commentaries"
        + (" and the pinned 2027 commentary" if material else ""),
    )
    snapshot = evaluation_snapshot(index, curated=curated)
    admitted = {source.sha256 for source in material}
    return {
        "development_revision": development.revision,
        "evaluation_revision": evaluation.revision,
        # the sources given, and the pinned 2027 commentary where it was not among them
        "sources": len(sources) + len(admitted - whole.keys()),
        "test_sources": len(test),
        "sealed_sources_left_unread": sum(
            lock is not None and lock.reason == "sealed" and sha256 not in admitted
            for sha256, lock in whole.items()
        ),
        "curated_2027_sources": len(material),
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
        curated = None
        if args.protected is not None:
            record = args.freeze_record or args.protected.with_name(
                f"{args.protected.stem}.freeze.json"
            )
            curated = curated_set(args.protected, record)
        sources = [
            s for manifest in args.manifest for s in pi.sources_from_manifest(manifest)
        ]
        report = build(
            index,
            sources,
            split=zq.SPLIT_PATH,  # the frozen split and no other: its hash is pinned
            split_sha256=zq.SPLIT_SHA256,
            frozen_settings=args.frozen_settings,
            curated=curated,
        )
    except NotCurated as refused:  # its message names no question, family or edition
        print(f"refused: {refused}")
        return 2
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
    sealed, added = report["sealed_sources_left_unread"], report["curated_2027_sources"]
    print(
        f"development revision {report['development_revision']}, "
        f"evaluation revision {report['evaluation_revision']}: {report['passages']} passages "
        f"of {report['sources'] - sealed} sources, {report['test_sources']} of them added "
        f"whole for the test; {sealed} sealed source{'' if sealed == 1 else 's'} left unread"
    )
    if added:
        print(
            f"{added} commentar{'y' if added == 1 else 'ies'} of the 2027 material added for "
            "the curated set"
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
    make.add_argument(
        "--protected",
        type=Path,
        help="a frozen primary set that asks on curated 2027 families: the pinned 2027 "
        "commentary joins the evaluation revision (without it the 2027 material stays unread)",
    )
    make.add_argument(
        "--freeze-record",
        type=Path,
        help="the freeze record of --protected (default: <name>.freeze.json beside it)",
    )
    make.add_argument("--show-findings", action="store_true", help="print a refusal's findings")
    told = sub.add_parser("settings", help="write this installation's settings, unfrozen")
    told.add_argument("--out", type=Path, required=True, help="a local file")
    args = parser.parse_args(argv)
    return _build_command(args) if args.command == "build" else _settings_command(args)


if __name__ == "__main__":
    raise SystemExit(main())
