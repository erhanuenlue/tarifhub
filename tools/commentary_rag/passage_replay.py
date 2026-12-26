"""What the product's own passages change for the recorded runs (issue #186), offline.

    python tools/commentary_rag/passage_replay.py inputs   # both cuts, from the checked originals
    python tools/commentary_rag/passage_replay.py report --write docs/evidence/.../results.json
    python tools/commentary_rag/passage_replay.py console  # the source pages of the console's mock
    python tools/commentary_rag/passage_replay.py footnote --write raw.json   # PAID: two judges

``inputs`` writes every passage of the two non-sealed commentaries twice: as the evaluation corpus
cuts it (what the recorded runs were given) and as the product index cuts it now. ``report`` reads
the recorded runs back (REPLAY: no model is called): the starting passages the same selection gives
today, and the release gate (``gate_replay``) with the recorded verdicts over the new texts. Those
verdicts were made on the old texts without the envelope, so the replay shows what the code checks
change and nothing about the judges. ``footnote`` asks both judges, once each, whether section 2.4
lists the positions of a footnote of section 2.3: with the passage and input as they were before
this issue, and as they are now.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import claim_verifier as cv
import gate_replay
import generation
import number_guard
import passage_links
import position_link
import product_evidence

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "docs/evidence/2026-12-15-passages"
INPUTS = EVIDENCE / "replay/inputs.json"
JUDGED = EVIDENCE / "calibration/results.json"  # the paid judging in the envelope
LIVE = ROOT / "docs/evidence/2026-12-15-verify-display/live"
# of EVIDENCE/live, in the order they ran; the last one after the header rule of the number guard
ROUNDS = ("first-round.json", "protocols.json", "header-rule.json")
CONSOLE_PAGES = ROOT / "apps/tarifguard/tests/fixtures/analyst-passages.json"
EDITIONS = ("2026-01-01", "2026-07-01")
CONTINUED, STARTS = "2026-07-01/p6/s2.5/5", "2026-07-01/p7/s2.5/1"
DATE = "2026-07-01/p5/s2.4/3"
# the live run the console's mock serves (gate_replay.CONSOLE): the response as the API sent it and,
# among the runs of issue #189, its raw answer and verdicts
CONSOLE_RUN = ROOT / "docs/evidence/2026-12-16-facts-guard/live/console-response.json"
S4_RUN, S4_CLAIM = "ca-20261214T232005Z-4275a8a6", 9  # the 25th statement Erhan judged
_WORD = re.compile(r"\w+(?:[.,'’-]\w+)*")
FIELDS = ("edition", "page", "page_label", "section", "section_title", "document_title")
FOOTNOTE_CLAIM = {
    "text": "In Abschnitt 2.4 folgt nach dem Satz zu 4707.10 und 4707.20 eine Liste von "
    "62xx-Positionen, darunter 6203.56.",
    "citations": ["2026-07-01/p4/s2.4/3"],
}
PLAIN_CLAIM = {  # the same without "2.4" and "62xx", two numbers no passage states as such
    "text": "Nach dem Satz zu 4707.10 und 4707.20 folgt eine Liste von Positionen, darunter "
    "6203.56.",
    "citations": ["2026-07-01/p4/s2.4/3"],
}
TRUE_CLAIM = {  # the control: the sentence of the same passage that is the body's own
    "text": "Aufgrund der Tarifkürzung der Auftragstaxe wird die maximale Kumulierbarkeit der "
    "Zuschläge 4707.10 und 4707.20 von 18 auf 13 Taxpunkte pro Tag angepasst.",
    "citations": ["2026-07-01/p4/s2.4/3"],
}


# The passages of the sentences that the import's section reading linked to each position
# (product_index.quoted_passages), from the stored comparison of 1 July 2026: where the runs began.
READING = {
    "4700.00": ("p6/s2.5/3", "p6/s2.5/4", "p6/s2.5/5"),
    "1368.00": ("p6/s2.5/2", "p6/s2.5/3", "p6/s2.5/4", "p6/s2.5/5"),
    "6107.35": ("p8/s4.1/1",),
}
# the reading of 13 December linked other sentences to 1368.00: read off the recorded starts
READING_13 = {**READING, "1368.00": ("p6/s2.5/3", "p6/s2.5/4", "p6/s2.5/5", "p7/s2.5/1")}
CLAIMS = (FOOTNOTE_CLAIM, PLAIN_CLAIM, TRUE_CLAIM)


@cache
def inputs() -> dict[str, dict[str, dict]]:
    """``before`` and ``after``: each cut's passages by ID, as the records of an agent run."""
    read = json.loads(INPUTS.read_text(encoding="utf-8"))
    return {
        cut: {pid: {"passage_id": pid, **p} for pid, p in read[cut].items()}
        for cut in ("before", "after")
    }


def write_inputs() -> None:
    """Both cuts from the originals of the manifest, whose SHA-256 the corpus checks."""
    import analyst_api  # noqa: PLC0415 - only this command needs the originals and e5
    import holdout  # noqa: PLC0415
    import product_index  # noqa: PLC0415
    import run_question  # noqa: PLC0415
    from dataclasses import replace  # noqa: PLC0415

    approved = holdout.approve(ROOT / "data/manifests/bag-al.json")
    loaded = run_question._load(approved, editions=list(EDITIONS))
    made = product_index.in_memory(loaded.built, approved.root, analyst_api._embedder())
    out = {"_provenance": f"Written by {Path(__file__).name} inputs from the two commentaries."}
    for cut, one in (("before", loaded), ("after", replace(loaded, built=made))):
        tokens = {p.passage_id: p.tokens for p in one.built.passages}
        out[cut] = {
            pid: {k: r.get(k) for k in (*FIELDS, "context", "text")} | {"tokens": tokens[pid]}
            for pid, r in run_question._records(one).items()
        }
    INPUTS.parent.mkdir(parents=True, exist_ok=True)
    INPUTS.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def recorded_runs() -> dict[str, dict]:
    """The two live runs of 14 December and the seven of 15 December: the raw answer, what the run
    was given, each judge's verdict per statement and, for a run without judges, why (``off``)."""
    runs = {}
    for run_id, run in gate_replay.inputs()["live_runs"].items():
        given = run.get("response", {}).get("passages") or []
        runs[run_id] = {
            "answer": run["answer"],
            "supplied": run["supplied"],
            "started": [p["passage_id"] for p in given if p["how"] != "search"]
            or run["supplied"][: product_evidence.MAX_INITIAL],
            "verdicts": {f"{s['where']}:{s['index']}": s["verdicts"] for s in run["statements"]},
        }
    protocols = json.loads((LIVE / "protocols.json").read_text(encoding="utf-8"))["runs"]
    responses = json.loads((LIVE / "responses.json").read_text(encoding="utf-8"))["runs"]
    for response in responses.values():  # keyed by route and number
        run_id, given = response["run_id"], response["passages"]
        own = protocols[run_id]
        runs[run_id] = {
            "answer": own["answer"],
            "supplied": [p["passage_id"] for p in given],
            "started": [p["passage_id"] for p in given if p["how"] != "search"],
            "verdicts": {
                f"{s['where']}:{s['index']}": s["verdicts"]
                for s in own["source_check"].get("statements") or []
            },
            "off": own["source_check"]["reason"] if own["source_check"]["status"] == "off" else None,
        }
    return runs


def live_runs() -> dict[str, dict]:
    """The live runs on the product's own passages, as ``recorded_runs``, each with its route and
    the statements it released when it ran."""
    live, runs = EVIDENCE / "live", {}
    for name in ROUNDS:
        for run_id, run in json.loads((live / name).read_text(encoding="utf-8"))["runs"].items():
            runs[run_id] = run
    sent = json.loads((live / "responses.json").read_text(encoding="utf-8"))["runs"].values()
    given = {r["run_id"]: r["passages"] for r in sent}
    return {
        run_id: {
            "route": run["route"],
            "answer": run["answer"],
            "supplied": [p["passage_id"] for p in run.get("passages") or given[run_id]],
            "verdicts": {
                f"{s['where']}:{s['index']}": s["verdicts"]
                for s in run["source_check"]["statements"]
            },
            "released": [s["name"] for s in run["gate"]["statements"] if s["released"]],
        }
        for run_id, run in runs.items()
    }


def console_run() -> dict:
    """One live run on the product's own passages (``CONSOLE_RUN``), read back through the gate
    for the console's mock: the response as the API sent it, its answer and checks from here."""
    sent = json.loads(CONSOLE_RUN.read_text(encoding="utf-8"))
    recorded = json.loads((CONSOLE_RUN.parent / "runs.json").read_text(encoding="utf-8"))["runs"]
    (own,) = [r for r in recorded if r["run_id"] == sent["run_id"]]
    gated = gate_replay.replay(
        own["answer"],
        own["positions"],
        [p["passage_id"] for p in sent["passages"]],
        gate_replay.recorded(own["verdicts"]),
        records=inputs()["after"],
    )
    # over the whole commentary, as the API reads it: over a part of a section, the line could say
    # that a position is not there which stands in the other part
    asked = [gate_replay.inputs()["positions"][code]["item"] for code in own["positions"]]
    lines = position_link.of_answer(gated.answer, asked, inputs()["after"])
    # how long the replay took and what it cost are no facts of the run
    measured = {k: sent["verification"]["source_check"][k] for k in ("latency_s", "cost_usd")}
    source = {**gated.verification["source_check"], **measured}
    return {
        **sent,
        "answer": gated.answer,
        "verification": {**gated.verification, "source_check": source},
        "position_links": lines,
    }


def console_pages() -> dict:
    """What the API answers when the console opens each passage of the mock's run in the source
    viewer: the page of the original with the passage's words marked (``analyst_api.page_view``)."""
    import analyst_api  # noqa: PLC0415 - only this needs the web framework and the originals

    return {
        "_provenance": (
            "Written by tools/commentary_rag/passage_replay.py console from the hash-checked "
            "commentary: the API's own page views of the passages of the run 'passages' "
            "(analyst-gate.json). The mock sends one only for exactly that passage's text."
        ),
        "pages": [
            {
                "find": p["text"],
                "view": analyst_api.page_view(
                    p["document_sha256"], p["page"], "text", [p["text"]]
                ).model_dump(mode="json"),
            }
            for p in console_run()["passages"]
        ],
    }


def start(
    codes: Sequence[str] = ("4700.00",), reading: Mapping[str, Sequence[str]] = READING
) -> list[tuple[str, str]]:
    """The starting passages today's selection gives for a question to the stored comparison."""
    records = inputs()["after"]
    first = [[f"2026-07-01/{pid}" for pid in reading[c]] for c in codes]
    items = [gate_replay.inputs()["positions"][c]["item"] for c in codes]
    placed = passage_links.resolved(items, records)
    dated = [passage_links.validity(p, records) for p in placed]
    seeded = product_evidence.seed(
        placed, records, EDITIONS, product_evidence.CANDIDATES, first=first
    )
    return product_evidence.assemble(
        seeded,
        [],
        [],
        positions=placed,
        first=first,
        validity=[d.passage_id for d in dated if d],
        continued=passage_links.continuations(records),
        linking=product_evidence.linking(placed, seeded, records),
    )


def _genetic(pids: Sequence[str], records: Mapping[str, Mapping]) -> list[str]:
    """The passages of section 2.4 that carry a 62xx code."""
    return [
        pid
        for pid in pids
        if pid in records
        and records[pid]["section"] == "2.4"
        and re.search(r"\b62\d{2}\.\d{2}\b", records[pid]["text"])
    ]


def _released(
    run: Mapping, records: Mapping[str, Mapping], *, with_taken: bool = False
) -> dict[str, bool]:
    """What the gate releases of a run, ``with_taken`` what its attribution took away as well."""
    gated = gate_replay.replay(
        run["answer"],
        ("4700.00",),
        [pid for pid in run["supplied"] if pid in records],
        gate_replay.recorded(run["verdicts"]),
        records=records,
    )
    return {
        r["name"]: r["released"] or (with_taken and "attribution" in r)
        for r in gated.protocol["gate"]["statements"]
    }


def replay(run: Mapping) -> dict:
    """One recorded run: its start and its gate, before and after."""
    before, after = inputs()["before"], inputs()["after"]
    chosen = start()
    ids = [pid for pid, _ in chosen]
    gates = {name: _released(run, cut) for name, cut in (("before", before), ("after", after))}
    claims = [n for n in gates["before"] if n.startswith("Aussage")]
    return {
        "start_before": run["started"],
        "start_after": chosen,
        "date_supplied": [DATE in run["started"], DATE in ids],
        "continuation_supplied": [STARTS in run["started"], STARTS in ids],
        "62xx_in_2.4": [_genetic(run["supplied"], before), _genetic(run["supplied"], after)],
        "e5_tokens": [
            sum(before[p]["tokens"] for p in run["started"]),
            sum(after[p]["tokens"] for p in ids),
        ],
        "envelope_characters": [
            sum(len(generation._passage(before[p])) for p in run["started"]),
            sum(len(generation._passage(after[p])) for p in ids),
        ],
        "claims": len(claims),
        "released": {name: [n for n in claims if gates[name][n]] for name in gates},
        "no_longer_a_passage": [p for p in run["supplied"] if p not in after],
    }


def judged_alone(runs: Mapping[str, Mapping]) -> dict:
    """The 25 statements Erhan judged against the commentary: what this issue changes in the text
    each one cites. His count for the cited passage alone (19 of 25) can move only where the
    cited words change: listed are the words that left a cited passage and now stand in no
    footnote passage either."""
    before, after = inputs()["before"], inputs()["after"]
    notes = {w for p, r in after.items() if "/fn" in p for w in _WORD.findall(r["text"])}
    rows = []
    for run_id, run in runs.items():
        released = _released(run, before, with_taken=True)  # he judged them before #192
        for n, claim in enumerate(run["answer"]["claims"]):
            live = run_id not in gate_replay.inputs()["live_runs"]
            if not (live and released[f"Aussage {n + 1}"]) and (run_id, n) != (S4_RUN, S4_CLAIM):
                continue
            cited = claim["citations"]
            rows.append(
                {
                    "run_id": run_id,
                    "claim": n + 1,
                    "cites": cited,
                    "changed": [p for p in cited if before[p]["text"] != after[p]["text"]],
                    "words_lost": [
                        w
                        for p in cited
                        for w in _lost_words(before[p]["text"], after[p]["text"])
                        if w not in notes
                    ],
                }
            )
    return {
        "statements": len(rows),
        "cite_a_changed_text": sum(bool(r["changed"]) for r in rows),
        "words_lost": sorted({w for r in rows for w in r["words_lost"]}),
        "rows": rows,
    }


def _lost_words(before: str, after: str) -> list[str]:
    """The words of ``before`` that ``after`` does not hold, in order."""
    left = _WORD.findall(after)
    lost = []
    for word in _WORD.findall(before):
        if word in left:
            left.remove(word)
        else:
            lost.append(word)
    return lost


def _confusion(verdicts: Path, records: Mapping[str, Mapping]) -> dict:
    rows = gate_replay.calibration_rows(verdicts, records)
    return {
        part: gate_replay.confusion([r for r in rows if part in ("both", r["half"])])
        for part in ("first", "second", "both")
    }


def footnote_guard() -> dict:
    """The numbers the guard finds in no cited passage, per claim, before and after."""
    return {
        name: {
            claim["text"]: list(
                number_guard.missing(claim["text"], [cut[p] for p in claim["citations"]], [])
            )
            for claim in CLAIMS
        }
        for name, cut in inputs().items()
    }


def footnote_claim(judges: Sequence[cv.Judge], cut: str, envelope: bool) -> dict:
    """The claims through the judges (paid) and the release gate, with one cut's passage: in the
    envelope, or as the bare text the judges got before this issue."""
    records = inputs()[cut]
    answer = {"status": "partial", "claims": list(CLAIMS), "missing_evidence": []}
    supplied = FOOTNOTE_CLAIM["citations"]
    texts = {p: generation._passage(records[p]) if envelope else records[p]["text"] for p in supplied}
    items = cv.items(answer, supplied)
    runs = cv.run_judges(judges, items, texts)
    verdicts = {
        item.key: {
            run.judge: asdict(cv.verdict(item, run.readings.get(item.key) or [], judge.threshold))
            for judge, run in zip(judges, runs, strict=True)
        }
        for item in items
    }
    released = _released({"answer": answer, "supplied": supplied, "verdicts": verdicts}, records)
    return {
        "sent": texts,
        "verdicts": verdicts,
        "released": released,
        "cost_usd": {run.judge: run.cost_usd for run in runs},
    }


def report() -> dict:
    """Everything the evidence page states about the replays."""
    runs = recorded_runs()
    calibration = {
        "recorded verdicts, recorded texts": _confusion(gate_replay.VERDICTS, inputs()["before"]),
        "recorded verdicts, texts cut again": _confusion(gate_replay.VERDICTS, inputs()["after"]),
    }
    if JUDGED.exists():
        calibration |= {
            "judged in the envelope, recorded texts": _confusion(JUDGED, inputs()["before"]),
            "judged in the envelope, texts cut again": _confusion(JUDGED, inputs()["after"]),
        }
    return {
        "_label": "REPLAY: recorded answers and verdicts, no model called",
        "passages": {cut: len(records) for cut, records in inputs().items()},
        "runs": {run_id: replay(run) for run_id, run in runs.items()},
        "judged_by_erhan": judged_alone(runs),
        "footnote_claim_guard": footnote_guard(),
        "calibration": calibration,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """``inputs``, ``report`` and ``console`` (offline) or ``footnote`` (paid: two requests a
    cut)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("inputs", "report", "console", "footnote"))
    parser.add_argument("--write", type=Path)
    args = parser.parse_args(argv)
    gate_replay.allow(*filter(None, [args.write]))
    if args.command == "inputs":
        write_inputs()
        return 0
    if args.command == "console":
        CONSOLE_PAGES.write_text(
            json.dumps(console_pages(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        return 0
    if args.command == "footnote":
        judges, reason = cv.configured(os.environ)
        if not judges:
            parser.error(f"no judge: {reason}")
        result = {
            "_label": "LIVE: one request per judge and passage, development case",
            "before": footnote_claim(judges, "before", envelope=False),
            "after": footnote_claim(judges, "after", envelope=True),
        }
    else:
        result = report()
    text = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
    if args.write:
        gate_replay.write({args.write: text})
    print(text if args.command == "footnote" else json.dumps(list(result)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
