"""The product's own answers for the sheet of ``z5_more``, and the product's checks on its statements.

    scripts/analyst python tools/commentary_rag/z4/z5_more_product.py ask --route claude|local [--probe CODE]
    scripts/analyst python tools/commentary_rag/z4/z5_more_product.py check
    scripts/analyst python tools/commentary_rag/z4/z5_more_product.py numbers

* ``ask`` starts one process of the product's API with its own defaults on one route and asks the
  product's question about the change from January to July 2026 for each selection of that route, one
  at a time. Every try is kept whole with its run record: also the statements the product withholds,
  with what its checks said. A run that fails technically is asked once more at the end.
* ``check`` sends the statements of the 72 main answers whose question names a position through the
  same release gate (``answer_gate``) with the product's own judges, as they are configured for the
  route. The judges read the passages as the product gives them: those of a chapter «Abgelehnte
  Anträge» name it, which the generators of these answers were not told. These questions have no
  stored brief, so the gate compares nothing with the official lists; its other code checks, the
  source check, the second check and the attribution to the asked position run as in the product. A
  call without a usable reply is repeated once.
* ``numbers`` writes the further numbers of the sheet and, for this session alone, the closed list of
  statements with their check results. The same text with the same citations and positions stands once
  per route.

It prints counts, classes, seconds and cost, never a statement. Its files lie outside Git.
"""

from __future__ import annotations

import argparse
import contextlib
import functools
import hashlib
import json
import os
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z5_more as zm

Refused = zm.Refused
FOLDER = zm.RUN / "product"
STORE = zm.FILES / "comparison.db"  # a copy of the stored comparison of January and July 2026
PORT = 8164
DATES = ("2026-01-01", "2026-07-01")
QUESTION_TIMEOUT_S = 900.0  # the product ends a question itself after 870 s
LIMIT_USD = "40"  # the Claude route starts with a limit only
# outcomes that say nothing about the answer; an abstention, an invalid or a cut answer is a result
NO_RUN = frozenset({"provider_error", "timeout", "refused", "persistence_error", "spending_stop"})
REFUSED = {"2024-07-01": 7, "2025-07-01": 4, "2026-07-01": 3}  # passages of a chapter «Abgelehnte Anträge»
ASIDE = "main-checks-without-the-chapter.jsonl"
MEASURED = ("auswahlen-p.json", "cases.json", "kontrollen.json")  # a probe names no position of these
FIRST = {"confirmed": "supported", "withheld": "contradicted", "unconfirmed": "not_confirmed"}


def selections(route: str, *, reserve: bool = False) -> list[dict]:
    """The selections of one route, without the reserve or that alone."""
    rows = json.loads((zm.FILES / "auswahlen-p.json").read_text(encoding="utf-8"))
    return [r for r in rows if r["route"] == route and r["reserve"] == reserve]


# --- one process of the product's API ----------------------------------------------------------


def environment(route: str, runs: Path, env: Mapping[str, str]) -> dict[str, str]:
    """What the API process gets: the product's defaults, the route, where its files lie and the keys
    of this route alone."""

    kept = {k: v for k, v in env.items()
            if not k.startswith("TARIFHUB_") and k not in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY")}  # fmt: skip
    kept |= {
        "HF_HUB_OFFLINE": "1",
        "TARIFHUB_DB_URL": f"sqlite:///{STORE}",
        "TARIFHUB_ANALYST_STORE_URL": f"sqlite:///{STORE}",
        "TARIFHUB_ANALYST_RUNS": str(runs),
        "TARIFHUB_ANALYST_PROVIDER": route,
    }
    if route == zm.CLAUDE:
        key = env.get("TARIFHUB_ANTHROPIC_KEY")
        if not key:
            raise Refused("not set: TARIFHUB_ANTHROPIC_KEY")
        kept |= {"ANTHROPIC_API_KEY": key, "TARIFHUB_ANALYST_LIMIT_USD": LIMIT_USD}
    if not env.get("OPENAI_API_KEY"):
        raise Refused("not set: OPENAI_API_KEY")
    return kept


@contextlib.contextmanager
def api(route: str, runs: Path) -> Iterator[tuple[httpx.Client, int]]:
    """The API on a port of its own until the block ends: its client and its process id."""

    runs.mkdir(parents=True, exist_ok=True)
    with (runs / "api.log").open("a", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "analyst_api:app", "--app-dir", "tools/commentary_rag",
             "--host", "127.0.0.1", "--port", str(PORT)],
            cwd=zm.REPO, env=environment(route, runs, os.environ), stdout=log, stderr=log)  # fmt: skip
        client = httpx.Client(base_url=f"http://127.0.0.1:{PORT}", timeout=QUESTION_TIMEOUT_S, trust_env=False)
        try:
            for _ in range(120):
                if process.poll() is not None:
                    raise Refused(f"the API ended by itself: {runs / 'api.log'}")
                with contextlib.suppress(httpx.TransportError):
                    client.get("/openapi.json")
                    break
                time.sleep(1)
            yield client, process.pid
        finally:
            client.close()
            process.terminate()
            process.wait(30)


def comparison(client: httpx.Client) -> str:
    """The key of the stored comparison of both editions."""
    found = [c for c in client.get("/api/v1/comparisons").json()
             if (c["from_edition"], c["to_edition"]) == DATES]  # fmt: skip
    if not found:
        raise Refused("no stored comparison of both editions")
    return found[0]["comparison_key"]  # the newest first


# --- asking ------------------------------------------------------------------------------------


def tries(folder: Path, name: str) -> list[dict]:
    """The kept tries of a selection, in their order."""
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(folder.glob(f"{name}.try?.json"))]


def technical(kept: Mapping) -> str | None:
    """Why a try is no run at all, or None: then it is a result, whatever it says."""
    if kept["status"] != 200 or kept["record"] is None:
        return kept["error"] or f"HTTP {kept['status']}"
    return kept["record"]["outcome"] if kept["record"]["outcome"] in NO_RUN else None


def ask_one(client: httpx.Client, selection: Mapping, key: str, runs: Path) -> dict:
    """One question, as the comparison page posts it, and everything the product kept of the run."""

    body = {"positions": selection["positions"], "from": DATES[0], "to": DATES[1], "brief_run_id": None,
            "comparison": key}  # fmt: skip
    kept = {"id": selection["id"], "route": selection["route"], "positions": selection["positions"],
            "asked_at": zm.zr._now(), "status": None, "error": None, "record": None}  # fmt: skip
    started = time.monotonic()
    try:
        answer = client.post("/api/v1/agent-runs", json=body)
        kept["status"] = answer.status_code
        said = answer.json()
        if answer.status_code == 200:
            file = runs / f"{said['run_id']}.json"
            kept["record"] = json.loads(file.read_text(encoding="utf-8"))
        else:
            kept["error"] = f"HTTP {answer.status_code}: {said.get('title')}"
    except httpx.TransportError as error:
        kept["error"] = type(error).__name__
    return kept | {"seconds": round(time.monotonic() - started, 1)}


def recovered(selection: Mapping, folder: Path, runs: Path, since: str) -> dict | None:
    """The run the product kept of a selection whose try was never written, because this process ended
    in between: the answer is there, so it is not asked again."""

    known = {(t["record"] or {}).get("run_id") for f in folder.glob("*.try?.json")
             for t in [json.loads(f.read_text(encoding="utf-8"))]}  # fmt: skip
    for file in sorted(runs.glob("*.json")):
        record = json.loads(file.read_text(encoding="utf-8"))
        if (
            record.get("kind") == "agent" and record["run_id"] not in known and record["created_at"] >= since
            and all(p in record["question"] for p in selection["positions"])
        ):  # fmt: skip
            return {"id": selection["id"], "route": selection["route"], "positions": selection["positions"],
                    "asked_at": since, "status": 200, "error": None, "record": record, "recovered": True,
                    "seconds": round(record["elapsed_ms"] / 1000, 1)}  # fmt: skip
    return None


def ask(  # noqa: PLR0913 - what is asked, whom, where it is kept and whose turn it is
    chosen: Sequence[Mapping], one: Callable[[Mapping], dict], folder: Path, *,
    runs: Path | None = None, turn: zm.Turn | None = None, lock: Callable = contextlib.nullcontext, minutes: float | None = None,
    say: Callable[..., None] = print,
) -> None:  # fmt: skip
    """Every selection that has no result yet, a technical failure once more at the end."""

    ends = None if minutes is None else time.monotonic() + 60 * minutes
    for attempt in (0, 1):
        for selection in chosen:
            made = tries(folder, selection["id"])
            if len(made) != attempt or (made and not technical(made[-1])):
                continue
            if ends is not None and time.monotonic() >= ends:
                say("the slice is over")
                return
            begun = folder / f"{selection['id']}.try{attempt + 1}.started"
            kept = None
            if begun.is_file() and runs is not None:
                kept = recovered(selection, folder, runs, begun.read_text(encoding="utf-8").strip())
            if kept is None:
                if turn:  # the look at Ollama, and the wait, before the shared lock is taken
                    turn.ready()
                folder.mkdir(parents=True, exist_ok=True)
                begun.write_text(zm.zr._now() + "\n", encoding="utf-8")
                with lock():
                    kept = one(selection)
                if turn:
                    turn.used()
            for place in (folder, zm.COPY / "product"):
                place.mkdir(parents=True, exist_ok=True)
                (place / f"{selection['id']}.try{attempt + 1}.json").write_text(
                    json.dumps(kept, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")  # fmt: skip
            say(f"{selection['id']} try {attempt + 1}: {technical(kept) or kept['record']['outcome']}, "
                f"{kept['seconds']} s", flush=True)  # fmt: skip


def results(folder: Path, chosen: Sequence[Mapping]) -> dict[str, dict]:
    """The last try of every selection; refused while one is open."""

    out = {}
    for selection in chosen:
        made = tries(folder, selection["id"])
        if not made or (len(made) == 1 and technical(made[0])):
            raise Refused(f"{selection['id']} is not finished")
        out[selection["id"]] = made[-1]
    return out


# --- what the checks said ----------------------------------------------------------------------


def readings(protocol: Mapping) -> list[dict]:
    """Per statement of the model what the product's checks said and whether it is shown today. A
    check that was asked and brought no usable reply is named by its class: such a statement counts
    neither as withheld nor as passed."""

    first = {r["index"]: r for r in protocol["verification"]["source_check"].get("statements") or []
             if r["where"] == "claims"}  # fmt: skip
    second = {r["index"]: r for r in protocol["second_check"].get("statements") or [] if r["where"] == "claims"}
    out = []
    for row in protocol["gate"]["statements"]:
        if row["where"] != "claims":
            continue
        n = row["index"]
        missing = []
        for judge, said in ((first.get(n) or {}).get("verdicts") or {}).items():
            if said["relation"] is None:
                missing.append(f"{judge}: {said['reason']}")
        asked = second.get(n) or {}
        if asked.get("state") == "failed":
            missing.append(f"second check: {asked['error']}")
        out.append({
            "index": n,
            "first_check": FIRST[first[n]["outcome"]] if n in first else None,
            "second_check": (asked.get("answer") or {}).get("urteil") if asked.get("state") == "answered" else None,
            "code_confirmed": row["confirmed_by"] == "brief",
            "shown_today": row["released"],
            "cause": row["cause"],
            "no_reply": "; ".join(missing) or None,
        })  # fmt: skip
    return out


def named_answers(held: Mapping, *, every: bool = True) -> dict[str, dict]:
    """The accepted main answers to the questions that name a position; refused while one of the 161
    is open, unless those that are there will do."""

    named = {c["id"] for c in held["cases"] if c["position"]}
    wanted = [w for w in zm.asked(held) if w.question_id.startswith("main-") and zm._ranked_as(w) in named]
    ledgers = {g: zm.Ledger(f"answers-{g}.jsonl").rows for g in (zm.CLAUDE, zm.LOCAL)}
    if every:
        zm.ready_for_the_sheet(ledgers, zm.asked(held), zm._supplied(zm.asked(held)))
    return zm.written(ledgers, wanted, zm._supplied(wanted))


def printed_headings() -> dict[str, list]:
    """The numbered headings of each commentary by its SHA-256, read from the pinned PDFs."""

    import section_reader  # noqa: PLC0415 - only this step needs the product's checks

    out = {}
    for edition, text in json.loads(zm.TEXTS.read_text(encoding="utf-8"))["editions"].items():
        data = (zm.FILES / "originale" / f"{edition}.pdf").read_bytes()
        if hashlib.sha256(data).hexdigest() != text["source_sha256"]:
            raise Refused(f"{edition}.pdf is not the pinned commentary")
        out[text["source_sha256"]] = section_reader.headings(data)
    return out


def as_a_model_gets_them(kept: Mapping, printed: Mapping) -> dict:
    """A copy of the ranking whose passages name the chapter «Abgelehnte Anträge» in their section
    title, as the product gives them to every model, its judges included, since 6925c886
    (``passage_links.under_refused``). The answers were written without it: the kept ranking stays."""

    import passage_links  # noqa: PLC0415

    texts = json.loads(zm.TEXTS.read_text(encoding="utf-8"))["editions"]
    records = {k: {**p, "document_sha256": texts[p["edition"]]["source_sha256"]} for k, p in kept["passages"].items()}
    named = passage_links.under_refused(records, printed)
    refused = Counter(p["edition"] for k, p in named.items() if p is not records[k])
    if refused != REFUSED:  # without a document's digest or its headings the function says nothing
        raise Refused(f"{sum(refused.values())} passages name the chapter of refused applications, not {sum(REFUSED.values())}")
    return {**kept, "passages": named, "refused": sorted(k for k, p in named.items() if p is not records[k])}


def set_aside(ledger: zm.Ledger, kept: Mapping, wanted: Sequence[zm.Asked]) -> int:
    """Moves the checks that were made before the passages named that chapter, where one of an
    answer's ten passages belongs to it, into a file beside the ledger: they are made again."""

    given = {w.question_id: set(kept["rankings"][zm._ranked_as(w)][:10]) for w in wanted}
    old = [r for r in ledger.rows if not r.get("chapter_named") and given[r["answer"]] & set(kept["refused"])]
    if not old:
        return 0
    stay = [r for r in ledger.rows if r not in old]
    beside = zm.Ledger(ASIDE, run=ledger.folders[0], copy=ledger.folders[1])
    for row in old:
        beside.keep(row)
    for folder in ledger.folders:
        half = folder / f"{ledger.name}.part"
        half.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in stay), encoding="utf-8")
        os.replace(half, folder / ledger.name)
    return len(old)


def through_gate(  # noqa: PLR0913 - an answer, its question and who checks it
    answer: Mapping, one: zm.Asked, position: str, kept: Mapping, judges, second
) -> dict:
    """One answer through the product's release gate, with the passages it was given. There is no brief
    of the asked position, so the gate gets none and compares nothing with the official lists. Its last
    step, whether an explanation belongs to the asked position, needs only the position's number: it is
    made again with it."""

    import answer_gate  # noqa: PLC0415 - only this step needs the product's checks
    import attribution  # noqa: PLC0415

    records = {k: p for k, p in kept["passages"].items() if p["edition"] in one.editions}
    protocol = answer_gate.gate(
        answer, positions=[], records=records, supplied=kept["rankings"][zm._ranked_as(one)][:10],
        excerpts=None, anchors=[], editions=list(one.editions), earlier=None, judges=judges, second=second,
    ).protocol  # fmt: skip
    rows = [_before_attribution(row) for row in protocol["gate"]["statements"]]
    claims = [row for row in rows if row["where"] == "claims"]
    held = attribution.withheld(answer["claims"], claims, [{"bag_code": position}], records)
    protocol["gate"]["statements"] = [
        answer_gate._attributed(row, held.get(row["index"]) if row["where"] == "claims" else None) for row in rows
    ]
    return protocol


def _before_attribution(row: dict) -> dict:
    """A row of the gate as it stood before its last step."""
    held = row.get("attribution")
    if held is None:
        return row
    kept = {k: v for k, v in row.items() if k not in ("attribution", "diagnosis")}
    return kept | {"mark": "confirmed", "released": True, "confirmed_by": held["released_before"],
                   "cause": None, "reason": None}  # fmt: skip


def merged(first: Sequence[Mapping], again: Sequence[Mapping]) -> list[dict]:
    """The first reading of each statement, or the second where a check gave no usable reply."""
    return [dict(b if a["no_reply"] else a) | {"repeated": bool(a["no_reply"])} for a, b in zip(first, again, strict=True)]


def _check(_args: argparse.Namespace) -> None:
    """The statements of the 72 main answers through the checks: kept closed, printed as counts."""

    import claim_verifier  # noqa: PLC0415
    import second_check  # noqa: PLC0415

    held, kept = zm.cases(), zm.ranking()
    answers = named_answers(held, every=False)  # the others follow with the next call
    wanted = [w for w in zm.asked(held) if w.question_id in answers]
    position = {f"main-{c['id']}": c["position"] for c in held["cases"]}
    kept = as_a_model_gets_them(kept, printed_headings())
    done = zm.Ledger("main-checks.jsonl")
    if moved := set_aside(done, kept, [w for w in zm.asked(held) if w.question_id.startswith("main-")]):
        print(f"{moved} answers are checked again: one of their passages names a chapter now")
    ready = {row["answer"] for row in done.rows}
    judges, off = claim_verifier.configured({**os.environ, "TARIFHUB_ANALYST_VERIFIER": "auto"})
    if off or not os.environ.get("OPENAI_API_KEY"):
        raise Refused("the product's judges have no key")
    for one in wanted:
        if one.question_id in ready:
            continue
        second = second_check.configured({"OPENAI_API_KEY": os.environ["OPENAI_API_KEY"]}, one.generator)
        run = functools.partial(
            through_gate, answers[one.question_id], one, position[one.question_id], kept, judges, second)  # fmt: skip
        protocols = [run()]
        read = readings(protocols[0])
        if any(r["no_reply"] for r in read):
            protocols.append(run())
            read = merged(read, readings(protocols[1]))
        done.keep({"answer": one.question_id, "route": one.generator, "chapter_named": True, "readings": read,
                   "protocols": protocols, "at": zm.zr._now()})  # fmt: skip
    rows = done.rows
    print(json.dumps({
        "answers": len(rows), "statements": sum(len(r["readings"]) for r in rows),
        "repeated": sum(len(r["protocols"]) > 1 for r in rows),
        "cost_usd": round(sum(cost(p) for r in rows for p in r["protocols"]), 4),
    }))  # fmt: skip


def cost(protocol: Mapping) -> float:
    """What both checks of one protocol cost."""
    return sum(protocol[k].get("cost_usd") or 0.0 for k in ("second_check",)) + (
        protocol["verification"]["source_check"].get("cost_usd") or 0.0)  # fmt: skip


# --- the further numbers of the sheet ----------------------------------------------------------


def statements(  # noqa: PLR0913 - the questions, the answers of both kinds and their checks
    held: Mapping, answers: Mapping, checked: Mapping, runs: Mapping[str, Mapping], names: Mapping,
    known: frozenset[str],
) -> tuple[list[dict], list[dict], Counter]:  # fmt: skip
    """The product's answers as numbers of the sheet, and every statement about a position with its
    check results. A statement without a citation is dropped and counted; the same text with the same
    citations and positions stands once per route, the main answers first."""

    case = {c["id"]: c for c in held["cases"]}
    rows, listed, dropped, seen = [], [], Counter(), {}

    def add(  # noqa: PLR0913 - one answer and what the checks said
        ident: str, group: str, route: str, positions, designation, edition, claims, read
    ) -> list[dict]:
        shown = []
        for n, (claim, said) in enumerate(zip(claims, read, strict=True)):
            if not claim["citations"]:
                dropped["without a citation"] += 1
                continue
            if not set(claim["citations"]) <= known:
                raise Refused(f"{ident} cites a passage that texts.json does not hold")
            key = (route, claim["text"], tuple(claim["citations"]), tuple(positions))
            if key in seen:
                dropped["the same statement again"] += 1
                seen[key]["also"].append(f"{ident}-{n + 1}")
                continue
            place = n if group == "search" else len(shown)
            shown.append({"text": claim["text"], "citations": list(claim["citations"])})
            seen[key] = {
                "id": f"{ident}-{n + 1}", "group": group, "route": route, "positions": list(positions),
                "designation": list(designation), "edition": edition, "text": claim["text"],
                "citations": list(claim["citations"]),
                **{k: said[k] for k in ("first_check", "second_check", "code_confirmed", "shown_today")},
                "no_reply": said["no_reply"], "sheet": {"answer": ident, "claim": place}, "also": [],
            }  # fmt: skip
            listed.append(seen[key])
        return shown

    for ident, answer in answers.items():
        c = case[ident.removeprefix("main-")]
        route = c["route"]
        add(ident, "search", route, [c["position"]], [c["designation"]], c["edition"], answer["claims"], checked[ident])
    for ident, run in runs.items():
        record = run["record"]
        if record is None or record.get("answer") is None:
            dropped["a run without an answer"] += 1
            continue
        claims = record["answer"]["claims"]
        shown = add(ident, "p", run["route"], run["positions"], [names[p] for p in run["positions"]],
                    record["editions"][-1], claims, readings(record))  # fmt: skip
        if not shown:
            dropped["a run without a statement to rate"] += 1
            continue
        rows.append({"id": ident, "set": "product", "case": None, "question": record["question"],
                     "editions": record["editions"], "positions": run["positions"], "section": None,
                     "status": None, "claims": shown, "missing_evidence": []})  # fmt: skip
    return rows, listed, dropped


def counts(run: Path) -> dict:
    """How the product's answers were written and checked: calls, failures, seconds, tokens and cost.
    What the checks decided is not among it: that belongs to the other check."""

    out = {}
    for route in (zm.CLAUDE, zm.LOCAL):
        made = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((run / "product").glob("p*.try?.json"))]
        made = [m for m in made if m["route"] == route and not m["id"].startswith("probe")]
        records = [m["record"] for m in made if m["record"]]
        calls = [c for r in records for c in r.get("calls") or []]
        seconds = sorted(m["seconds"] for m in made)
        out[route] = {
            "selections": len({m["id"] for m in made}), "tries": len(made),
            "technical_failures": dict(sorted(Counter(t for m in made if (t := technical(m))).items())),
            "outcomes": dict(sorted(Counter(r["outcome"] for r in records).items())),
            "statements": sum(len((r.get("answer") or {}).get("claims") or []) for r in records),
            "models": sorted({r["provider"]["model"] for r in records}),
            "model_calls": len(calls),
            "input_tokens": sum((c.get("usage") or {}).get("input_tokens") or 0 for c in calls),
            "output_tokens": sum((c.get("usage") or {}).get("output_tokens") or 0 for c in calls),
            "seconds": {"median": seconds[len(seconds) // 2], "max": seconds[-1], "sum": round(sum(seconds))}
            if seconds else None,
            "cost_usd": round(sum(r.get("cost_usd") or 0 for r in records), 6),
            "checks_cost_usd": round(sum(cost(r) for r in records if r.get("answer")), 6),
        }  # fmt: skip
    path = run / "main-checks.jsonl"
    rows = zm.rj.zp.read_jsonl(path) if path.exists() else []
    aside = zm.rj.zp.read_jsonl(run / ASIDE) if (run / ASIDE).exists() else []
    out["checks of the main answers"] = {
        "answers": len(rows), "statements": sum(len(r["readings"]) for r in rows),
        "answers_checked_twice": sum(len(r["protocols"]) > 1 for r in rows),
        "without_a_usable_reply": dict(sorted(Counter(
            r["no_reply"] for row in rows for r in row["readings"] if r["no_reply"]).items())),
        "cost_usd": round(sum(cost(p) for r in rows for p in r["protocols"]), 6),
        "made_again": {"answers": len(aside), "cost_usd": round(sum(cost(p) for r in aside for p in r["protocols"]), 6)},
    }  # fmt: skip
    return out


def spent(run: Path) -> float:
    """What the product's answers, the probes among them, and the checks cost."""

    found = counts(run)
    probes = [json.loads(f.read_text(encoding="utf-8"))["record"] for f in (run / "product").glob("probe-*.json")]
    return round(
        sum(found[r]["cost_usd"] + found[r]["checks_cost_usd"] for r in (zm.CLAUDE, zm.LOCAL))
        + found["checks of the main answers"]["cost_usd"]
        + found["checks of the main answers"]["made_again"]["cost_usd"]
        + sum((r.get("cost_usd") or 0) + (cost(r) if r.get("answer") else 0) for r in probes if r), 6)  # fmt: skip


def _numbers(args: argparse.Namespace) -> None:
    held, kept = zm.cases(), zm.ranking()
    chosen = selections(zm.CLAUDE) + selections(zm.LOCAL)
    names = {p: d for s in chosen for p, d in zip(s["positions"], _designations(s), strict=True)}
    rows_of = {row["answer"]: row["readings"] for row in zm.Ledger("main-checks.jsonl").rows}
    answers = named_answers(held)
    if missing := set(answers) - set(rows_of):
        raise Refused(f"{len(missing)} main answers are not checked yet")
    rows, listed, dropped = statements(
        held, answers, rows_of, results(FOLDER, chosen), names, frozenset(kept["passages"]))  # fmt: skip
    given = json.loads((zm.FILES / "kontrollen.json").read_text(encoding="utf-8"))
    rows += [{"id": k["id"], "set": "control", "case": None, "question": k["question"], "editions": [k["edition"]],
              "positions": [k["position"]], "section": None, "status": None, "missing_evidence": [],
              "claims": [{"text": k["claim"], "citations": k["citations"]}]} for k in given]  # fmt: skip
    for name, body in (("weitere-nummern.json", rows), ("statements.json", listed)):
        for folder in (zm.FILES, zm.COPY):
            (folder / name).write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"further numbers": len(rows), "statements": len(listed), "left out": dict(dropped),
                      "without a usable reply": sum(bool(s["no_reply"]) for s in listed)}))  # fmt: skip


def _designations(selection: Mapping) -> list[str]:
    many = len(selection["positions"])
    named = selection["designation"].split("; ") if many > 1 else [selection["designation"]]
    if len(named) != many:
        raise Refused(f"{selection['id']} does not name each of its positions")
    return named


def _ask(args: argparse.Namespace) -> None:
    with zm.alone(FOLDER):  # both routes: they share a port. Before the API starts and anything is asked
        _ask_alone(args)


def _ask_alone(args: argparse.Namespace) -> None:
    runs = FOLDER / f"api-{args.route}"
    chosen = selections(args.route, reserve=args.reserve)
    folder = FOLDER
    if args.probe:
        if any(args.probe in (zm.FILES / name).read_text(encoding="utf-8") for name in MEASURED):
            raise Refused("this position is part of the measurement: the probe takes another one")
        chosen = [{"id": f"probe-{args.route}", "route": args.route, "positions": [args.probe]}]
    elif technical((tries(folder, f"probe-{args.route}") or [{"status": None, "record": None, "error": "no probe"}])[-1]):
        raise Refused("the probe of this route has not passed yet")
    local = args.route == zm.LOCAL
    with zm.heavy():  # the API loads e5 beside its start; the first question waits for it
        started = api(args.route, runs)
        client, pid = started.__enter__()
    blocks = zm.Blocks()  # taken once for several questions; the start above has given the lock back
    try:
        look = functools.partial(zm.others, [pid])
        turn = zm.Turn(zm.RUN, look=look, wait=functools.partial(zm.wait_until_free, look),
                       release=blocks.release) if local else None  # fmt: skip
        one = functools.partial(_asked, client, comparison(client), runs)
        ask(chosen, one, folder, runs=runs, turn=turn, lock=blocks if local or args.probe else contextlib.nullcontext,
            minutes=args.minutes)  # fmt: skip
    finally:
        blocks.release()
        started.__exit__(None, None, None)
    if args.probe:
        _show_probe(tries(folder, f"probe-{args.route}")[-1])


def _asked(client: httpx.Client, key: str, runs: Path, selection: Mapping) -> dict:
    return ask_one(client, selection, key, runs)


def _show_probe(kept: Mapping) -> None:
    """The one answer that may be read: its position is in none of the files."""

    record = kept["record"] or {}
    print(json.dumps({"error": kept["error"], "outcome": record.get("outcome"), "calls": record.get("calls"),
                      "answer": record.get("answer"), "readings": readings(record) if record.get("answer") else None},
                     ensure_ascii=False, indent=1))  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    """``ask``, ``check`` or ``numbers``; exit 2 when refused."""

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    asking = sub.add_parser("ask")
    asking.add_argument("--route", choices=(zm.CLAUDE, zm.LOCAL), required=True)
    asking.add_argument("--probe", help="one position that is in none of the files")
    asking.add_argument("--reserve", action="store_true", help="the reserve of the other check")
    asking.add_argument("--minutes", type=float, help="end by itself after this time")
    sub.add_parser("check")
    sub.add_parser("numbers")
    args = parser.parse_args(argv)
    try:
        {"ask": _ask, "check": _check, "numbers": _numbers}[args.command](args)
    except Refused as refused:
        print(f"refused: {refused}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
