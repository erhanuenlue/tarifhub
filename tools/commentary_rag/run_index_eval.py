"""Measure the Z1 passage index on the public dev cases (D1 to D6, U1, U2), with e5.

Builds a development snapshot of the BAG commentaries in a passage index (PostgreSQL with
pgvector in a scratch database on the server ``--database-url-env`` names, or a SQLite file),
skipping every source the exclusion list locks (the list the frozen split implies; any other is
refused), then ranks each dev case through
:meth:`passage_index.PassageIndex.search`: BM25, dense and hybrid, with the edition filter, over
both 2026 editions, at the case's reference date (``as_of``, any edition) and over every edition
of the development snapshot (no parity check there); hybrid also re-scored by the
cross-encoder when ``--reranker`` names one. Every ranking over commentaries alone is checked
against retrieval.Retriever on the same corpus (parity), so a metric difference to the 14
November baseline cannot come from the index. Scores, per case and summed: Evidence Recall@5 and @10,
MRR@5, both-edition coverage@5, wrong-edition passages@5 and the temporal error rate@5 (validity
on the reference date and admissible role, frozen in temporal_cases.json). The record also
holds the ingest reports, coverage, skipped sources, timings and the environment. No LLM and no
network: the models must be in the Hugging Face cache.

``--dates`` gives every source the publication date the dates file states (ADR-031, addendum
2026-12-20); ``--handbook`` adds the handbook bag-al.json lists as a supporting document, cut by
handbook_passages.py. ``--roles`` (repeatable, comma-separated) measures once per role set on
the same index; ``--baseline`` compares the commentary-only measurement ranking by ranking with
an earlier record, and with a commentary-only and a wider role set the record counts, per
ranking and per case, the passages of the other roles in the top 5 and 10 and the commentary
passages that left them. ``--same-as`` compares every measurement ranking by ranking with the
earlier record's measurement of the same role set; ``--published-by`` (repeatable) counts, per
bound and with known publication dates only, the documents a selection keeps of all of them.

    HF_HUB_OFFLINE=1 UV_PROJECT_ENVIRONMENT=<venv> uv run --project services/ingestion --frozen \\
        --extra ai --extra dev python tools/commentary_rag/run_index_eval.py \\
        --exclusions <list.json> --out <record.json> [--reranker BAAI/bge-reranker-v2-m3] \\
        [--dates data/manifests/index-dates/bag-al-index-dates.json --handbook \\
         --roles kommentar --roles kommentar,handbuch --baseline <record.json> \\
         --same-as <record.json> --published-by 2022-06-30]

The database URL is read from the environment variable and never printed or recorded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime
from importlib import metadata
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus
import evaluation
import passage_index as pi
import retrieval

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TEMPORAL = HERE / "temporal_cases.json"
SPLIT = HERE / "split" / "split.json"
MANIFESTS = (
    "data/manifests/bag-al.json",
    "data/manifests/bag-al-commentaries-2021-2023.json",
    "data/manifests/bag-al-2024-2025.json",
)
BASELINE_EDITIONS = ("2026-01-01", "2026-07-01")
MODES = ("edition_filter", "no_filter", "as_of", "all_editions")
VALUE_ROLES = ("änderung", "gesamtliste_pdf", "gesamtliste_xlsx")
TOOL_FILES = (
    "passage_index.py",
    "handbook_passages.py",
    "run_index_eval.py",
    "retrieval.py",
    "corpus.py",
    "evaluation.py",
    "cases.json",
    "temporal_cases.json",
)
_MONTHS = (
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
)
_AS_OF = re.compile(r"\b(?:per|zum) (\d{1,2})\. (" + "|".join(_MONTHS) + r") (\d{4})\b")
_VALUE_QUESTION = re.compile(r"\bWie hoch ist der Tarif\b")


def derive_temporal(cases: dict) -> dict[str, dict[str, str | None]]:
    """Per case its reference date and statement kind, by the two rules temporal_cases.json states.

    Reference date: the date a question names after "per" or "zum" (day, German month, year);
    none otherwise. Statement: "value" for a question asking for a tariff amount ("Wie hoch ist
    der Tarif"), else "explanation".
    """

    out = {}
    for case in cases["cases"]:
        found = _AS_OF.search(case["question"])
        as_of = (
            date(int(found[3]), _MONTHS.index(found[2]) + 1, int(found[1])).isoformat()
            if found
            else None
        )
        statement = (
            "value" if _VALUE_QUESTION.search(case["question"]) else "explanation"
        )
        out[case["id"]] = {"as_of": as_of, "statement": statement}
    return out


def load_temporal(path: Path, cases_path: Path) -> dict:
    """The frozen temporal file, refused unless it pins this cases.json and follows its rules."""

    data = json.loads(path.read_text(encoding="utf-8"))
    cases_bytes = cases_path.read_bytes()
    problems = []
    if data["cases_sha256"] != hashlib.sha256(cases_bytes).hexdigest():
        problems.append(f"{path.name} pins another cases.json")
    if data["cases"] != derive_temporal(json.loads(cases_bytes)):
        problems.append(f"{path.name} does not follow its own rules")
    if tuple(data["value_roles"]) != VALUE_ROLES:
        problems.append(f"{path.name} names other value roles")
    if problems:
        raise SystemExit("refused: " + "; ".join(problems))
    return data


def temporal_errors(
    hits: Sequence[pi.Hit], as_of: str, statement: str
) -> dict[str, int]:
    """Count the hits not in force on ``as_of`` and those whose role cannot state a value.

    A hit counts once in ``errors`` even when both apply. Only value statements constrain the
    role: a commentary may explain, but only an official amendment or list states a value.
    """

    validity = role = errors = 0
    for hit in hits:
        stale = not (
            hit.valid_from <= as_of and (hit.valid_to is None or as_of < hit.valid_to)
        )
        wrong_role = statement == "value" and hit.role not in VALUE_ROLES
        validity += stale
        role += wrong_role
        errors += stale or wrong_role
    return {
        "hits": len(hits),
        "validity_errors": validity,
        "role_errors": role,
        "errors": errors,
    }


def case_scores(  # noqa: PLR0913 - one ranking and what the case needs to score it
    *,
    top: Sequence[str],
    covers: Sequence[set[str]],
    item_editions: Sequence[str],
    target_editions: Sequence[str],
    corpus_editions: Sequence[str],
    edition_of: dict[str, str],
) -> dict:
    """evaluation.case_metrics at 5, plus Evidence Recall@10 over the same items."""

    at5 = evaluation.case_metrics(
        top=list(top[:5]),
        covers=covers,
        item_editions=item_editions,
        target_editions=target_editions,
        corpus_editions=corpus_editions,
        edition_of=edition_of,
    )
    recall10 = (
        (sum(1 for c in covers if c & set(top[:10])) / len(covers)) if covers else None
    )
    return {
        "recall5": at5.evidence_recall,
        "recall10": recall10,
        "mrr5": at5.mrr,
        "wrong_edition5": at5.wrong_edition,
        "both_edition_coverage5": at5.both_edition_coverage,
    }


def summarize(rows: Sequence[dict]) -> dict:
    """Means over the cases where each metric is defined, with their counts."""

    def mean(key: str) -> tuple[float | None, int]:
        values = [r[key] for r in rows if r[key] is not None]
        return (sum(values) / len(values) if values else None), len(values)

    out = {}
    for key in ("recall5", "recall10", "mrr5", "both_edition_coverage5"):
        out[key], out[f"{key}_cases"] = mean(key)
    wrong = [r for r in rows if r["wrong_edition5"] is not None]
    out["wrong_edition5"] = sum(r["wrong_edition5"] for r in wrong)
    out["wrong_edition5_of"] = sum(len(r["top5"]) for r in wrong)
    timed = [r["temporal"] for r in rows if r["temporal"] is not None]
    for key in ("hits", "validity_errors", "role_errors", "errors"):
        out[f"temporal_{key}"] = sum(t[key] for t in timed)
    out["temporal_cases"] = len(timed)
    hits = out["temporal_hits"]
    out["temporal_error_rate"] = out["temporal_errors"] / hits if hits else None
    out["temporal_validity_rate"] = (
        out["temporal_validity_errors"] / hits if hits else None
    )
    out["temporal_role_rate"] = out["temporal_role_errors"] / hits if hits else None
    latencies = [r["latency_ms"] for r in rows]
    out["latency_ms_mean"] = round(sum(latencies) / len(latencies), 1)
    out["latency_ms_max"] = round(max(latencies), 1)
    return out


def measure(  # noqa: PLR0913 - the index, the corpus it must match and the frozen case data
    index: pi.PassageIndex,
    built: corpus.Corpus,
    cases: Sequence[evaluation.Case],
    temporal: dict,
    retriever: retrieval.Retriever,
    reranker: pi.Reranker | None = None,
    roles: Sequence[str] | None = None,
) -> dict:
    """Rank and score every case in every mode and method among the documents of ``roles``
    (when None, every role but the supporting ones, as the search takes them); check each
    ranking over commentaries alone for parity."""

    corpus_editions = list(built.editions)
    documents = [
        d
        for d in index.coverage().documents
        if (d.role in roles if roles else d.role not in pi.SUPPORTING_ROLES)
    ]
    snapshot_editions = sorted({d.edition for d in documents})
    # the in-memory retriever holds the commentaries only: parity is defined for them alone
    parity_defined = {d.role for d in documents} <= {"kommentar"}
    edition_of = {p.passage_id: p.edition for p in built.passages}
    variants = [(m, None) for m in retrieval.METHODS]
    if reranker is not None:
        variants.append(("hybrid", reranker))
    rows, mismatches, checked = [], [], 0
    for case in cases:
        when = temporal["cases"][case.case_id]
        covers = [set(evaluation.covering(e, built)) for e in case.evidence]
        for mode in MODES:
            if mode == "as_of" and when["as_of"] is None:
                continue
            editions = {
                "edition_filter": list(case.target_editions),
                "no_filter": list(BASELINE_EDITIONS),
            }.get(mode)
            as_of = when["as_of"] if mode == "as_of" else None
            editions_scored = (
                corpus_editions
                if mode in ("edition_filter", "no_filter")
                else snapshot_editions
            )
            for method, ranker in variants:
                started = time.perf_counter()
                result = index.search(
                    case.question,
                    editions=editions,
                    roles=roles,
                    as_of=as_of,
                    k=10,
                    method=method,
                    reranker=ranker,
                )
                latency = (time.perf_counter() - started) * 1000
                top = [h.locator.removeprefix("kommentar/") for h in result.hits]
                seen = {loc: h.edition for loc, h in zip(top, result.hits, strict=True)}
                if ranker is None and mode != "all_editions" and parity_defined:
                    in_force = sorted(
                        {
                            h.edition
                            for h in index.search(
                                case.question,
                                editions=editions,
                                roles=roles,
                                as_of=as_of,
                                k=10_000,
                                method=method,
                            ).hits
                        }
                    )
                    expected = [
                        h.passage_id
                        for h in retriever.rank(
                            case.question,
                            method=method,
                            editions=in_force or list(BASELINE_EDITIONS),
                        )
                    ][:10]
                    checked += 1
                    if top != expected:
                        mismatches.append(
                            {
                                "case": case.case_id,
                                "mode": mode,
                                "method": method,
                                "index": top,
                                "retriever": expected,
                            }
                        )
                scores = case_scores(
                    top=top,
                    covers=covers,
                    item_editions=[e.edition for e in case.evidence],
                    target_editions=list(case.target_editions),
                    corpus_editions=editions_scored,
                    edition_of=edition_of | seen,
                )
                rows.append(
                    {
                        "case": case.case_id,
                        "mode": mode,
                        "method": method if ranker is None else "hybrid+rerank",
                        "roles": None if roles is None else list(roles),
                        "editions": editions,
                        "as_of": as_of,
                        "top5": top[:5],
                        "hits": [
                            {
                                "locator": h.locator,
                                "passage_key": h.passage_key,
                                "role": h.role,
                                "edition": h.edition,
                                "page": h.page,
                                "section": h.section,
                                "scores": h.scores.model_dump(),
                            }
                            for h in result.hits
                        ],
                        "notices": [n.model_dump() for n in result.notices],
                        **scores,
                        "temporal": (
                            temporal_errors(
                                result.hits[:5], when["as_of"], when["statement"]
                            )
                            if when["as_of"]
                            else None
                        ),
                        "latency_ms": round(latency, 2),
                    }
                )
    groups: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        groups.setdefault((row["method"], row["mode"]), []).append(row)
    summary = [
        {"method": method, "mode": mode, **summarize(group)}
        for (method, mode), group in groups.items()
    ]
    return {
        "runs": rows,
        "summary": summary,
        "parity": {
            "rankings_checked": checked,
            "equal": checked - len(mismatches),
            "mismatches": mismatches,
        },
    }


def _ranking_key(run: dict) -> tuple[str, str, str]:
    return run["case"], run["mode"], run["method"]


def same_rankings(baseline: Sequence[dict], runs: Sequence[dict]) -> dict:
    """Each ranking of ``runs`` beside the baseline's of the same case, mode and method.

    Equal when both list the same passages (locator and passage key) in the same order; the
    scores are compared on the equal ones as well. Rankings either side lacks are listed.
    """

    before = {_ranking_key(r): r for r in baseline}
    equal = scores_equal = 0
    differing = []
    for run in runs:
        base = before.get(_ranking_key(run))
        ours = [(h["locator"], h["passage_key"]) for h in run["hits"]]
        theirs = None if base is None else [(h["locator"], h["passage_key"]) for h in base["hits"]]
        if ours != theirs:
            differing.append(
                dict(zip(("case", "mode", "method"), _ranking_key(run), strict=True))
                | {"run": ours, "baseline": theirs}
            )
            continue
        equal += 1
        scores_equal += [h["scores"] for h in run["hits"]] == [h["scores"] for h in base["hits"]]
    return {
        "rankings": len(runs),
        "equal": equal,
        "scores_equal": scores_equal,
        "differing": differing,
        "missing": [list(k) for k in sorted(set(before) - {_ranking_key(r) for r in runs})],
    }


def displacement(narrow: Sequence[dict], wide: Sequence[dict]) -> dict:
    """What the wider role set changed in each ranking of the commentary-only one.

    Per ranking (case, mode, method) and cut-off k in 5 and 10: the passages of other roles in the
    wide top k, and the commentary passages of the narrow top k missing from the wide top k
    (``displaced``; BM25's term statistics change with the pool, so a commentary may also leave
    for another commentary). Per case and per (method, mode): how many rankings lost a
    commentary passage at each cut-off, of how many.
    """

    before = {_ranking_key(r): r for r in narrow}
    rankings = []
    for run in wide:
        base = before[_ranking_key(run)]
        row = dict(zip(("case", "mode", "method"), _ranking_key(run), strict=True))
        for k in (5, 10):
            ours = [h["locator"] for h in run["hits"][:k]]
            theirs = [h["locator"] for h in base["hits"][:k]]
            row[f"other_roles{k}"] = sum(1 for h in run["hits"][:k] if h["role"] != "kommentar")
            row[f"displaced{k}"] = sorted(set(theirs) - set(ours))
        rankings.append(row)

    def tally(group: Sequence[dict]) -> dict:
        out = {"rankings": len(group)}
        for k in (5, 10):
            out[f"rankings_with_other_roles{k}"] = sum(1 for r in group if r[f"other_roles{k}"])
            out[f"rankings_with_displaced{k}"] = sum(1 for r in group if r[f"displaced{k}"])
            out[f"other_roles{k}_passages"] = sum(r[f"other_roles{k}"] for r in group)
            out[f"displaced{k}_passages"] = sum(len(r[f"displaced{k}"]) for r in group)
        return out

    by_case: dict[str, list[dict]] = {}
    by_run: dict[tuple[str, str], list[dict]] = {}
    for row in rankings:
        by_case.setdefault(row["case"], []).append(row)
        by_run.setdefault((row["method"], row["mode"]), []).append(row)
    return {
        "rankings": rankings,
        "per_case": {case: tally(group) for case, group in by_case.items()},
        "per_method_mode": [
            {"method": method, "mode": mode, **tally(group)}
            for (method, mode), group in by_run.items()
        ],
        "total": tally(rankings),
    }


def same_as(measurements: Sequence[dict], earlier: dict) -> list[dict]:
    """Each measurement beside the earlier record's measurement of the same role set, ranking by
    ranking (:func:`same_rankings`); a role set the earlier record lacks refuses."""

    before = {tuple(m["roles"]): m for m in earlier.get("measurements", [])}
    out = []
    for m in measurements:
        theirs = before.get(tuple(m["roles"]))
        if theirs is None:
            raise SystemExit(
                f"refused: the earlier record has no measurement among the roles "
                f"{','.join(m['roles'])}"
            )
        out.append({"roles": m["roles"], **same_rankings(theirs["runs"], m["runs"])})
    return out


def publication_filter(
    index: pi.PassageIndex, roles: Sequence[str], bounds: Sequence[str]
) -> dict:
    """How many of the revision's documents of ``roles`` a search keeps (as
    :meth:`passage_index.PassageIndex.select_documents` selects them, a document without passages
    included) for each ``published_by`` bound, and with ``publication_known=True``; with the
    documents each one leaves out (edition or label, publication date)."""

    every = index.select_documents(roles=list(roles)).documents

    def row(bound: str | None, known: bool) -> dict:
        kept = {
            d.document_sha256
            for d in index.select_documents(
                roles=list(roles), published_by=bound, publication_known=known
            ).documents
        }
        return {
            "published_by": bound,
            "publication_known": known,
            "selected": len(kept),
            "of": len(every),
            "left_out": [
                [d.edition, d.publication_date] for d in every if d.document_sha256 not in kept
            ],
        }

    return {
        "roles": list(roles),
        "documents": len(every),
        "bounds": [row(b, False) for b in bounds] + [row(None, True)],
    }


class CrossEncoderReranker:
    """bge-reranker-v2-m3 (or another cross-encoder) from the Hugging Face cache."""

    def __init__(
        self, model_id: str, revision: str | None, max_length: int = 512
    ) -> None:
        from sentence_transformers import CrossEncoder  # noqa: PLC0415 - only when asked for

        started = time.perf_counter()
        self._model = CrossEncoder(model_id, max_length=max_length)
        self.load_seconds = round(time.perf_counter() - started, 2)
        self.model_id = f"{model_id}@{revision}"
        self.max_length = max_length

    def score(self, query: str, texts: list[str]) -> list[float]:
        """One relevance score per (query, text) pair."""

        return [float(s) for s in self._model.predict([(query, t) for t in texts])]


def _cache_revision(model_id: str) -> str | None:
    from huggingface_hub import try_to_load_from_cache  # noqa: PLC0415

    config = try_to_load_from_cache(model_id, "config.json")
    return Path(config).parent.name if isinstance(config, str) else None


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _timed(label: str, timings: dict, call: Callable):
    started = time.perf_counter()
    result = call()
    timings[label] = round(time.perf_counter() - started, 2)
    return result


def _scratch_postgres(variable: str) -> tuple[str, Callable[[], None], dict]:
    """A scratch database on the server ``variable`` names, its URL, a dropper and versions."""

    import psycopg  # noqa: PLC0415

    base = os.environ.get(variable)
    if not base:
        raise SystemExit(f"refused: {variable} is not set (a disposable server only)")
    name = f"z1_index_eval_{uuid.uuid4().hex[:10]}"
    with psycopg.connect(base, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
        server = admin.execute("SHOW server_version").fetchone()[0]
    url = urlparse(base)._replace(path=f"/{name}").geturl()

    def drop() -> None:
        with psycopg.connect(base, autocommit=True) as admin:
            admin.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = %s AND pid <> pg_backend_pid()",
                (name,),
            )
            admin.execute(f'DROP DATABASE IF EXISTS "{name}"')

    return url, drop, {"server_version": server, "scratch_database": name}


def _pgvector_version(url: str) -> str | None:
    import psycopg  # noqa: PLC0415

    with psycopg.connect(url) as conn:
        row = conn.execute(
            "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
        ).fetchone()
    return row[0] if row else None


def checked_exclusions(path: Path, sources: Sequence[pi.Source]) -> pi.ExclusionList:
    """The exclusion list at ``path``, refused unless it is the one the frozen split implies for
    ``sources``: a list may call itself frozen and lock less."""

    given, implied = pi.load_exclusions(path), pi.exclusions_from_split(SPLIT, sources)
    if given.sha256() != implied.sha256():
        raise SystemExit(
            f"refused: {path} is not the list the frozen split implies "
            f"(content {given.sha256()[:12]}, implied {implied.sha256()[:12]})"
        )
    return given


def _run(args: argparse.Namespace) -> dict:
    sources = [s for m in MANIFESTS for s in pi.sources_from_manifest(REPO / m)]
    exclusions = checked_exclusions(args.exclusions, sources)  # before any document is opened

    import run_eval  # noqa: PLC0415 - loads the e5 embedder the baseline used

    timings: dict[str, float] = {}
    embedder, model = _timed("e5_load_s", timings, run_eval._e5)
    limit = model.max_seq_length
    count_passage = run_eval._counter(model, "passage")
    count_query = run_eval._counter(model, "query")
    pdftotext = shutil.which("pdftotext")
    poppler = subprocess.run(
        [pdftotext, "-v"], capture_output=True, text=True, check=False
    ).stderr.splitlines()[0]
    e5_revision = _cache_revision(run_eval.MODEL_ID)
    chunker = f"corpus._parse, corpus.py sha256 {_sha256(HERE / 'corpus.py')}"
    if args.handbook:
        chunker += f"; handbook_passages.cut, handbook_passages.py sha256 {_sha256(HERE / 'handbook_passages.py')}"
    settings = pi.IndexSettings(
        parser=poppler,
        chunker=chunker,
        token_budget=args.token_budget,
        embedding_model=f"{run_eval.MODEL_ID}@{e5_revision}",
        model_limit=limit,
    )
    temporal = load_temporal(args.temporal, args.cases)
    dates = pi.load_index_dates(args.dates) if args.dates else None
    if dates is not None:
        sources = pi.with_dates(sources, dates)
    if args.handbook:
        sources += pi.supporting_sources(REPO / MANIFESTS[0], dates)
    baseline = (
        json.loads(args.baseline.read_text(encoding="utf-8")) if args.baseline else None
    )
    earlier = json.loads(args.same_as.read_text(encoding="utf-8")) if args.same_as else None
    reranker = (
        CrossEncoderReranker(args.reranker, _cache_revision(args.reranker))
        if args.reranker
        else None
    )
    if reranker is not None:
        timings["reranker_load_s"] = reranker.load_seconds

    database = {"backend": "sqlite" if args.sqlite else "postgres"}
    drop = None
    if args.sqlite:
        url = f"sqlite:///{args.sqlite}"
    else:
        url, drop, database_info = _scratch_postgres(args.database_url_env)
        database.update(database_info)
    try:
        index = pi.PassageIndex.open(
            url,
            embedder=embedder,
            count_passage_tokens=count_passage,
            count_query_tokens=count_query,
            settings=settings,
        )
        if not args.sqlite:
            database["pgvector"] = _pgvector_version(url)
        january = [s for s in sources if s.edition == BASELINE_EDITIONS[0]]
        ingests = [
            (
                "first edition (new file)",
                _timed(
                    "ingest_january_s",
                    timings,
                    lambda: index.ingest(
                        january,
                        exclusions=exclusions,
                        note="Z1 measurement: January 2026",
                    ),
                ),
            ),
            (
                "all sources",
                _timed(
                    "ingest_all_s",
                    timings,
                    lambda: index.ingest(
                        sources,
                        exclusions=exclusions,
                        note="Z1 measurement: all sources",
                    ),
                ),
            ),
            (
                "all sources again (duplicates)",
                _timed(
                    "ingest_repeat_s",
                    timings,
                    lambda: index.ingest(
                        sources, exclusions=exclusions, note="Z1 measurement: repeat"
                    ),
                ),
            ),
        ]
        built = corpus.build_corpus(
            REPO / MANIFESTS[0],
            count_passage_tokens=count_passage,
            token_budget=args.token_budget,
            model_limit=limit,
        )
        cases = evaluation.load_cases(args.cases, built)
        over = {c.case_id: n for c in cases if (n := count_query(c.question)) > limit}
        if over:
            raise SystemExit(f"refused: queries over the model limit {limit}: {over}")
        retriever = retrieval.Retriever(built.passages, embedder=embedder)
        coverage = index.coverage()
        stored = {d.edition: d for d in coverage.documents}
        same_corpus = all(
            stored.get(e) is not None
            and stored[e].passages == sum(1 for p in built.passages if p.edition == e)
            for e in BASELINE_EDITIONS
        )
        if args.roles is None:
            measured = _timed(
                "measure_s",
                timings,
                lambda: measure(index, built, cases, temporal, retriever, reranker),
            )
        else:
            measured = {
                "measurements": [
                    {
                        "roles": roles,
                        **_timed(
                            f"measure_{'+'.join(roles)}_s",
                            timings,
                            lambda roles=roles: measure(
                                index, built, cases, temporal, retriever, reranker, roles
                            ),
                        ),
                    }
                    for roles in args.roles
                ]
            }
            measured |= _compared(measured["measurements"], baseline)
            if earlier is not None:
                measured["comparison_to_same_as"] = same_as(measured["measurements"], earlier)
        if baseline is not None and args.roles is None:
            measured["comparison_to_baseline"] = same_rankings(baseline["runs"], measured["runs"])
        publication = (
            publication_filter(
                index,
                [r for r in pi.ROLES if any(s.role == r for s in sources)],
                args.published_by,
            )
            if args.published_by
            else None
        )
        revisions = [r.model_dump() for r in index.revisions()]
        index.close()
    finally:
        if drop is not None and not args.keep_database:
            drop()

    return {
        "label": args.label,
        "recorded_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "source_tree": args.source,
        "database": database,
        "settings": settings.model_dump(mode="json"),
        "settings_sha256": settings.sha256(),
        "dates_file": (
            None
            if args.dates is None
            else {"path": str(args.dates), "sha256": _sha256(args.dates)}
        ),
        "handbook": args.handbook,
        "baseline": (
            None
            if args.baseline is None
            else {
                "path": str(args.baseline),
                "sha256": _sha256(args.baseline),
                "label": baseline["label"],
                "settings_sha256": baseline["settings_sha256"],
            }
        ),
        "same_as": (
            None
            if args.same_as is None
            else {
                "path": str(args.same_as),
                "sha256": _sha256(args.same_as),
                "label": earlier["label"],
                "settings_sha256": earlier["settings_sha256"],
            }
        ),
        "exclusions": {
            "path": str(args.exclusions),
            "file_sha256": _sha256(args.exclusions),
            "content_sha256": exclusions.sha256(),
            "status": exclusions.status,
            "sealed_from": exclusions.sealed_from,
            "documents_listed": len(exclusions.excluded),
        },
        "sources": [
            {
                "edition": s.edition,
                "effective_dates": list(s.effective_dates),
                "role": s.role,
                "sha256": s.sha256,
                "source_url": s.source_url,
                "path": s.document.path,
                "publication_date": s.publication_date,
                "publication_source": (
                    None if s.publication_source is None else s.publication_source.model_dump()
                ),
            }
            for s in sources
        ],
        "ingests": [{"step": step, **report.model_dump()} for step, report in ingests],
        "revisions": revisions,
        "coverage": coverage.model_dump(),
        "corpus_matches_baseline_builder": same_corpus,
        "publication_filter": publication,
        "cases_file": {
            "path": str(args.cases.relative_to(REPO)),
            "sha256": _sha256(args.cases),
        },
        "temporal_file": {
            "path": str(args.temporal.relative_to(REPO)),
            "sha256": _sha256(args.temporal),
            "cases": temporal["cases"],
        },
        "k": 5,
        "modes": list(MODES),
        "reranker": (
            None
            if reranker is None
            else {
                "id": reranker.model_id,
                "max_length": reranker.max_length,
                "top_n": settings.rerank_top_n,
            }
        ),
        **measured,
        "timings_s": timings,
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "pdftotext": poppler,
            "packages": {
                name: metadata.version(name)
                for name in (
                    "sentence-transformers",
                    "transformers",
                    "tokenizers",
                    "torch",
                    "huggingface-hub",
                    "psycopg",
                    "pydantic",
                )
            },
            "e5": {
                "id": run_eval.MODEL_ID,
                "cache_revision": e5_revision,
                "device": str(model.device),
                "max_seq_length": limit,
            },
            "tool_files_sha256": {name: _sha256(HERE / name) for name in TOOL_FILES},
        },
        "not_measured": (
            "answer generation and quality, extraction and citation errors (Z3, "
            "Z4), locked sources (indexed only later, under frozen settings)"
        ),
    }


def _compared(measurements: Sequence[dict], baseline: dict | None) -> dict:
    """The commentary-only measurement beside the baseline's rankings, and what each wider role
    set displaced from it."""

    narrow = next((m for m in measurements if m["roles"] == ["kommentar"]), None)
    out: dict = {}
    if baseline is not None:
        if narrow is None:
            raise SystemExit("refused: --baseline needs a measurement with --roles kommentar")
        out["comparison_to_baseline"] = same_rankings(baseline["runs"], narrow["runs"])
    if narrow is not None:
        out["displacement"] = [
            {"roles": m["roles"], **displacement(narrow["runs"], m["runs"])}
            for m in measurements
            if m is not narrow
        ]
    return out


def _roles(value: str) -> list[str]:
    roles = [r.strip() for r in value.split(",") if r.strip()]
    unknown = [r for r in roles if r not in pi.ROLES]
    if not roles or unknown:
        raise argparse.ArgumentTypeError(f"roles from {', '.join(pi.ROLES)}, comma-separated")
    return roles


def _iso_date(value: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not an ISO date") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--exclusions",
        type=Path,
        required=True,
        help="the exclusion list split/split.json implies; any other is refused",
    )
    parser.add_argument(
        "--out", type=Path, required=True, help="write the JSON record here"
    )
    parser.add_argument("--cases", type=Path, default=HERE / "cases.json")
    parser.add_argument("--temporal", type=Path, default=TEMPORAL)
    parser.add_argument("--token-budget", type=int, default=256)
    parser.add_argument(
        "--reranker",
        help="a cross-encoder in the HF cache, e.g. BAAI/bge-reranker-v2-m3",
    )
    parser.add_argument(
        "--database-url-env",
        default="TARIFHUB_PG_TEST_URL",
        help="environment variable naming a disposable PostgreSQL server",
    )
    parser.add_argument(
        "--sqlite", type=Path, help="use this SQLite file instead of PostgreSQL"
    )
    parser.add_argument("--keep-database", action="store_true")
    parser.add_argument(
        "--dates",
        type=Path,
        help="the dates file (data/manifests/index-dates/bag-al-index-dates.json): every source needs an entry",
    )
    parser.add_argument(
        "--handbook",
        action="store_true",
        help="also index the handbook bag-al.json lists (needs --dates)",
    )
    parser.add_argument(
        "--roles",
        type=_roles,
        action="append",
        help="measure among these roles (comma-separated; repeat for more measurements)",
    )
    parser.add_argument(
        "--baseline",
        type=Path,
        help="an earlier record: compare the --roles kommentar measurement ranking by ranking",
    )
    parser.add_argument(
        "--same-as",
        type=Path,
        help="an earlier record measured by role set: compare every measurement with its own",
    )
    parser.add_argument(
        "--published-by",
        type=_iso_date,
        action="append",
        help="count the documents a selection keeps up to this publication date (repeatable)",
    )
    parser.add_argument("--label", default="Z1 passage index on the dev cases")
    parser.add_argument(
        "--source", default=None, help="what source tree ran, for the record"
    )
    args = parser.parse_args(argv)
    if args.handbook and args.dates is None:
        parser.error("--handbook needs --dates: the handbook is filed by its dates entry")
    if args.same_as and not args.roles:
        parser.error("--same-as needs --roles: it compares measurements by role set")
    if args.out.exists():  # recorded runs are evidence, never replaced
        raise SystemExit(
            f"refused: {args.out} already exists; write a new record instead"
        )
    args.cases, args.temporal = args.cases.resolve(), args.temporal.resolve()
    record = _run(args)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    for measured in record.get("measurements", [record]):
        for row in measured["summary"]:
            print(json.dumps({"roles": measured.get("roles")} | row, ensure_ascii=False))
        parity = measured["parity"]
        print(json.dumps(parity | {"mismatches": len(parity["mismatches"])}))
    if "comparison_to_baseline" in record:
        compared = record["comparison_to_baseline"]
        print(json.dumps(compared | {"differing": len(compared["differing"])}))
    for moved in record.get("displacement", []):
        print(json.dumps({"roles": moved["roles"], **moved["total"]}))
    for compared in record.get("comparison_to_same_as", []):
        print(json.dumps({"same_as": True} | compared | {"differing": len(compared["differing"])}))
    if record["publication_filter"] is not None:
        for row in record["publication_filter"]["bounds"]:
            print(json.dumps({"publication_filter": True} | row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
