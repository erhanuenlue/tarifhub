"""Everything of this measurement that needs the BAG files or a model; what it writes, count.py reads.

    scripts/analyst python docs/evidence/2026-12-25-search-questions/scripts/rank.py dev     dev-check.json
    scripts/analyst python docs/evidence/2026-12-25-search-questions/scripts/rank.py texts   texts.json
    scripts/analyst python docs/evidence/2026-12-25-search-questions/scripts/rank.py checks  checks.json
    scripts/analyst python docs/evidence/2026-12-25-search-questions/scripts/rank.py run     rankings.json

``dev`` opens no question: it loads the reranker, scores one neutral pair and reproduces the development
cases of 23 December 2026. ``texts`` and ``checks`` search nothing: the first writes the passages and sections
of the six open commentaries, the second compares the sets with them and count.py with the product's rules.
``run`` is the measuring run. Each refuses to overwrite its file. The product's code is imported and not
changed; every index is a new SQLite file under .scratch/.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
HERE = Path(__file__).resolve().parent
FOLDER = HERE.parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools/commentary_rag"))

sys.path.insert(0, str(HERE))

import corpus  # noqa: E402
import count  # noqa: E402
import evaluation  # noqa: E402
import passage_index as pi  # noqa: E402
import product_evidence  # noqa: E402
import product_index  # noqa: E402
import product_passages  # noqa: E402
import run_eval  # noqa: E402
import run_index_eval as rie  # noqa: E402
import section_reader  # noqa: E402

EDITIONS = ("2022-07-01", "2023-07-01", "2024-07-01", "2025-07-01", "2026-01-01", "2026-07-01")
RERANKER = "BAAI/bge-reranker-v2-m3"
RERANKER_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"
RECORD = ROOT / "docs/evidence/2026-12-23-search-library/record.json"
FULL = ROOT / "tools/commentary_rag/results/2026-12-23-retrieval-transformers-5.25.1.json"
ARMS = {"K": "bm25", "H": "hybrid", "R": "hybrid"}  # R is H with the reranker over its first 20
SCORE = {"K": "bm25", "H": "rrf", "R": "rerank"}  # R has none behind its first 20
PACKAGES = ("transformers", "tokenizers", "sentence-transformers", "torch", "huggingface-hub")
WARM_UP = "Was ist die Hauptstadt der Schweiz?"  # runs before the clock counts, names nothing of the sets


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def write(name: str, body: dict) -> None:
    path = FOLDER / name
    if path.exists():
        raise SystemExit(f"refused: {name} exists")
    path.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{name} written")


def sources() -> tuple[list[pi.Source], pi.ExclusionList]:
    """The six open commentaries, and the lock list of the frozen split over every listed source."""
    listed = [s for m in rie.MANIFESTS for s in pi.sources_from_manifest(ROOT / m)]
    exclusions = pi.exclusions_from_split(rie.SPLIT, listed)
    six = [s for s in listed if s.role == "kommentar" and s.edition in EDITIONS]
    if sorted(s.edition for s in six) != list(EDITIONS):
        raise SystemExit("refused: not one commentary per edition")
    return six, exclusions


class Bench:
    """The two models and a fresh index over the six commentaries."""

    def __init__(self) -> None:
        self.embedder, self.model = run_eval._e5()
        self.count_passage = run_eval._counter(self.model, "passage")
        self.count_query = run_eval._counter(self.model, "query")
        self.limit = self.model.max_seq_length
        self.settings = pi.IndexSettings(
            parser=pdftotext(),
            chunker=f"corpus._parse, corpus.py sha256 {sha(rie.HERE / 'corpus.py')}",
            token_budget=product_index.TOKEN_BUDGET,
            embedding_model=f"{run_eval.MODEL_ID}@{rie._cache_revision(run_eval.MODEL_ID)}",
            model_limit=self.limit,
        )

    def index(self, cut: str = "passages") -> pi.PassageIndex:
        """The six commentaries cut as the measurement cuts them, or (``product_passages``) as the product does."""
        six, exclusions = sources()
        folder = ROOT / ".scratch/11-1"
        folder.mkdir(parents=True, exist_ok=True)
        file = folder / f"index-{datetime.now(UTC):%Y%m%dT%H%M%S}-{os.getpid()}.db"
        kind, embedder, settings = pi.PassageIndex, self.embedder, self.settings
        if cut == "product_passages":
            kind = product_index.ProductIndex
            embedder = product_passages.WholeTextEmbedder(self.embedder, self.count_passage, self.limit)
            chunker = f"{settings.chunker}; product_passages.cut, sha256 {product_passages.source_sha256()}"
            settings = settings.model_copy(update={"chunker": chunker})
        index = kind.open(
            f"sqlite:///{file}",
            embedder=embedder,
            count_passage_tokens=self.count_passage,
            count_query_tokens=self.count_query,
            settings=settings,
        )
        index.ingest(six, exclusions=exclusions, note="search questions: the six open commentaries")
        held = index.coverage().documents
        if sorted(d.edition for d in held) != list(EDITIONS) or any(d.excluded_sections for d in held):
            raise SystemExit("refused: the index does not hold exactly the six whole commentaries")
        return index

    def reranker(self) -> rie.CrossEncoderReranker:
        """The reranker from the cache, in the recorded revision only."""
        revision = rie._cache_revision(RERANKER)
        if revision != RERANKER_REVISION:
            raise SystemExit(f"refused: reranker revision {revision}")
        return rie.CrossEncoderReranker(RERANKER, revision)

    def environment(self) -> dict:
        """The commit, the machine, the libraries and the models of this call."""
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True)
        return {
            "git_head": head.stdout.strip(),
            "platform": platform.platform(),
            "python": platform.python_version(),
            "pdftotext": pdftotext(),
            "packages": {p: metadata.version(p) for p in PACKAGES},
            "device": str(self.model.device),
            "embedding_model": self.settings.embedding_model,
            "reranker": f"{RERANKER}@{RERANKER_REVISION}",
            "rerank_top_n": self.settings.rerank_top_n,
            "token_budget": self.settings.token_budget,
        }


def pdftotext() -> str:
    run = subprocess.run([shutil.which("pdftotext"), "-v"], capture_output=True, text=True, check=False)
    return run.stderr.splitlines()[0]


def search(index, reranker, query: str, editions: list[str], arm: str, k: int):  # noqa: PLR0913
    """One search of one arm: the commentary passages of the editions, best first."""
    return index.search(
        query,
        editions=editions,
        roles=["kommentar"],
        k=k,
        method=ARMS[arm],
        reranker=reranker if arm == "R" else None,
    )


def passage_id(locator: str) -> str:
    return locator.removeprefix("kommentar/")


def dev() -> None:
    """The six development cases with evidence, against the record of 23 December 2026."""
    bench = Bench()
    index, reranker = bench.index(), bench.reranker()
    pair = reranker.score(WARM_UP, ["Bern ist die Bundesstadt der Schweiz.", "Der Apfel ist rot."])
    built = corpus.build_corpus(
        ROOT / rie.MANIFESTS[0],
        count_passage_tokens=bench.count_passage,
        token_budget=product_index.TOKEN_BUDGET,
        model_limit=bench.limit,
    )
    label = {"K": "bm25", "H": "hybrid", "R": "hybrid+rerank"}
    recorded = {
        (r["case"], r["method"]): r["after"]
        for r in json.loads(RECORD.read_text(encoding="utf-8"))["index"]
        if r["mode"] == "edition_filter" and r["roles"] == ["kommentar"]
    }
    orders = {
        (r["case"], r["method"]): [pid for pid, _ in r["ranking"]]
        for r in json.loads(FULL.read_text(encoding="utf-8"))["runs"]
        if r["mode"] == "edition_filter"
    }
    edition_of = {p.passage_id: p.edition for p in built.passages}
    rows, recalls = [], {arm: [] for arm in ARMS}
    for case in evaluation.load_cases(rie.HERE / "cases.json", built):
        covers = [set(evaluation.covering(e, built)) for e in case.evidence]
        if not covers:
            continue
        for arm in ARMS:
            hits = search(index, reranker, case.question, list(case.target_editions), arm, 1000).hits
            ranking = [passage_id(h.locator) for h in hits]
            scores = rie.case_scores(
                top=ranking[:10],
                covers=covers,
                item_editions=[e.edition for e in case.evidence],
                target_editions=list(case.target_editions),
                corpus_editions=list(built.editions),
                edition_of=edition_of,
            )
            known = recorded[case.case_id, label[arm]]
            measures = ("recall5", "recall10", "mrr5", "wrong_edition5", "both_edition_coverage5")
            rows.append(
                {
                    "case": case.case_id,
                    "arm": arm,
                    **{m: scores[m] for m in measures},
                    "same_measures_as_recorded": all(scores[m] == known[m] for m in measures),
                    # the record of 23 December keeps the order of K and H, not that of R
                    "same_full_order_as_recorded": None if arm == "R" else ranking == orders[case.case_id, label[arm]],
                    "ranking": ranking,
                }
            )
            recalls[arm].append(scores["recall5"])
    index.close()
    means = {arm: round(sum(v) / len(v), 3) for arm, v in recalls.items()}
    same = all(r["same_measures_as_recorded"] and r["same_full_order_as_recorded"] is not False for r in rows)
    ok = means == {"K": 0.875, "H": 0.833, "R": 1.0} and same
    body = {
        "schema": "search-questions-dev/1",
        "written": now(),
        "environment": bench.environment(),
        "neutral_pair": [round(s, 6) for s in pair],
        "recall5": means,
        "as_recorded": ok,
        "rows": rows,
    }
    write("dev-check.json", body)
    print(means, "as recorded" if ok else "DIFFERENT: stop before the questions")
    if not ok:
        raise SystemExit(1)


def texts() -> None:
    """The passages as the index holds them and the sections as section_reader prints them. No search."""
    bench = Bench()
    rows = {}
    for cut in ("passages", "product_passages"):
        index = bench.index(cut)
        rows[cut] = [r for r in index.passages() if r["role"] == "kommentar"]
        index.close()
    six, _ = sources()
    out = {}
    for source in sorted(six, key=lambda s: s.edition):
        data = (source.root / source.document.path).read_bytes()
        if hashlib.sha256(data).hexdigest() != source.sha256:
            raise SystemExit(f"refused: {source.edition} is not the pinned file")
        pages, problem = corpus._extract_pages(shutil.which("pdftotext"), data)
        if problem:
            raise SystemExit(problem)
        parsed = corpus._parse(
            source.edition, source.document, source.sha256, pages, bench.count_passage, product_index.TOKEN_BUDGET
        ).passages
        orders = {
            "passages": [p.passage_id for p in parsed],
            "product_passages": [p.passage_id for p in product_passages.cut(parsed, data, bench.count_passage).passages],
        }
        held = {}
        for cut, order in orders.items():
            mine = {passage_id(r["locator"]): r for r in rows[cut] if r["edition"] == source.edition}
            if sorted(order) != sorted(mine):
                raise SystemExit(f"refused: {source.edition}: index and parser disagree")
            held[cut] = [{"id": pid, **{k: mine[pid][k] for k in ("page", "section", "context", "text")}} for pid in order]
        printed, problems = section_reader.sections(parsed, section_reader.footnotes(data))
        out[source.edition] = {
            "source_sha256": source.sha256,
            "source_url": source.source_url,
            **held,
            "sections": [
                {
                    "number": s.number,
                    "title": s.title,
                    "sentences": [{"sid": x.sid, "page": x.page, "text": x.text} for x in s.sentences],
                }
                for s in printed
            ],
            "footnote_problems": problems,
        }
    write("texts.json", {"schema": "search-questions-texts/1", "environment": bench.environment(), "editions": out})


def checks() -> None:
    """What the plan needs before any search: the sets against the passages, count.py against the product."""
    sets, held = count.load_sets(FOLDER), count.load(FOLDER, "texts.json")["editions"]
    bench = Bench()
    if product_evidence.SHORT_DESIGNATION != count.MOST_SHORT_DESIGNATION:
        raise SystemExit("stop: the product names a position by another length of designation")
    pairs = 0
    for q in sets.all:
        if q["position"]:
            position = {"bag_code": q["position"], "designation": q["designation"]}
            for s in held[q["edition"]]["sections"]:
                text = count.section_text(s)
                pairs += 1
                if count.names(text, q) != product_evidence.names(text, position):
                    raise SystemExit(f"stop: {q['id']} {s['number']}: count.names is not the product's rule")
    built = corpus.build_corpus(
        ROOT / rie.MANIFESTS[0],
        count_passage_tokens=bench.count_passage,
        token_budget=product_index.TOKEN_BUDGET,
        model_limit=bench.limit,
    )
    items = 0
    for case in evaluation.load_cases(rie.HERE / "cases.json", built):
        for e in case.evidence:  # the comparison of texts finds the passages the development cases expect
            own = [{"id": p.passage_id, "section": p.section, "text": p.text} for p in built.passages if (p.edition, p.page) == (e.edition, e.page)]
            found = {pid for n in {p["section"] for p in own} for place in count.places(own, n, e.quote) for pid in place}
            items += 1
            if found != set(evaluation.covering(e, built)):
                raise SystemExit(f"stop: {case.case_id}: the comparison of texts finds other passages")
    tokenizer = bench.reranker()._model.tokenizer
    lengths = {
        cut: [
            len(tokenizer(count.query(q), p["text"], verbose=False)["input_ids"])
            for q in sets.all
            for p in held[q["edition"]][cut]
        ]
        for cut in ("passages", "product_passages")
    }
    body = {
        "schema": "search-questions-checks/1",
        "written": now(),
        "environment": bench.environment(),
        "naming_rule_equals_product": {"question_and_section_pairs": pairs},
        "text_comparison_on_development_cases": {"marked_texts": items},
        "query_tokens_largest": max(bench.count_query(count.query(q)) for q in sets.all),
        "query_tokens_limit": bench.limit,
        "reranker_pairs": {
            cut: {"pairs": len(n), "tokens_largest": max(n), "over_its_limit_of_512": sum(x > 512 for x in n)}
            for cut, n in lengths.items()
        },
        "sets": count.checks(sets, held),
    }
    write("checks.json", body)
    print(json.dumps(body, ensure_ascii=False, indent=1))


def queries() -> list[dict]:
    """Every search of the run: all 79 questions on the measured passages, the bare question of set A for H, and
    on the product's cut the questions of the editions it cuts differently."""
    sets, held = count.load_sets(FOLDER), count.load(FOLDER, "texts.json")["editions"]
    other = {e for e, t in held.items() if t["passages"] != t["product_passages"]}

    def asked(q: dict, form: str, text: str) -> dict:
        return {"question": q["id"], "form": form, "query": text, "edition": q["edition"]}

    return (
        [asked(q, "main", count.query(q)) for q in sets.all]
        + [asked(q, "bare", q["question"]) for q in sets.a]
        + [asked(q, "product", count.query(q)) for q in sets.all if q["edition"] in other]
    )


def run() -> None:
    """The measuring run: K, H and R for every question, H once more for the bare questions of set A."""
    if (FOLDER / "rankings.json").exists():
        raise SystemExit("refused: rankings.json exists")
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    if dirty.strip():
        raise SystemExit("refused: the plan, the sets and the scripts have to be committed first")
    asked = queries()
    bench = Bench()
    over = [a["question"] for a in asked if bench.count_query(a["query"]) > bench.limit]
    if over:
        raise SystemExit(f"refused: queries over the model limit: {over}")
    reranker = bench.reranker()
    measured, product = bench.index(), bench.index("product_passages")
    for arm in ARMS:
        search(measured, reranker, WARM_UP, [EDITIONS[-1]], arm, 10)
    started, rows = now(), []
    for a in asked:
        index = product if a["form"] == "product" else measured
        bench.embedder.embed_query(a["query"])  # a text of a new length is slower once: not on the first arm's clock
        for arm in ("H",) if a["form"] == "bare" else ARMS:
            clock = time.perf_counter()
            hits = search(index, reranker, a["query"], [a["edition"]], arm, 1000).hits
            seconds = time.perf_counter() - clock
            rows.append(
                {
                    **a,
                    "arm": arm,
                    "seconds": round(seconds, 4),
                    "ranking": [passage_id(h.locator) for h in hits],
                    "scores": [None if (v := getattr(h.scores, SCORE[arm])) is None else round(v, 6) for h in hits],
                }
            )
    measured.close()
    product.close()
    pinned = ("plan.md", "set-a.json", "set-b.json", "texts.json", "scripts/rank.py", "scripts/count.py", "scripts/test_count.py")
    write(
        "rankings.json",
        {
            "schema": "search-questions-rankings/1",
            "started": started,
            "ended": now(),
            "environment": bench.environment(),
            "files_sha256": {name: sha(FOLDER / name) for name in pinned},
            "rows": rows,
        },
    )


if __name__ == "__main__":
    steps = {"dev": dev, "texts": texts, "checks": checks, "run": run}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        raise SystemExit(__doc__)
    steps[sys.argv[1]]()
