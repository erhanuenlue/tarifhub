"""The five new development questions of the second judge's measurement (#184): the session's own
store, the candidates with their protection check, and the blind sheet of the live runs.

    python tools/commentary_rag/judge_questions.py store <comparison>       # from the own store
    python tools/commentary_rag/judge_questions.py candidates <comparison>  # pass or fail, no more
    python tools/commentary_rag/facts_runs.py export <runs folder> --write <new-questions-runs.json>
    python tools/commentary_rag/judge_questions.py sheet                    # the sheet and its key

A question is a selection of positions for the comparison of 1 January with 1 July 2026, asked as
the console asks it. ``store`` writes every passage of both editions as the judges read it, with
the briefs the gate needs to read a run back offline. ``candidates`` checks each selection with the
repository's own readers of the frozen split: both editions are permitted, and no passage the
question is supplied with, nor any its search could reach, lies in a locked part. It prints pass or
fail and never a family, a case or a record. ``sheet`` puts every statement of the first run of
each question and route on one shuffled sheet, released or not, with nothing that tells where it
came from; its rows as data are what a judge call is built from, and the key lies in a file of its
own.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "z4"))

import generation
import judge_runs as jr
import judge_v0
import judge_v2 as jv
import passage_replay

EDITIONS = ("2026-01-01", "2026-07-01")
ABOUT = jr.EVIDENCE / "store/about.json"
SHEET = jr.EVIDENCE / "blind-sheet-new-questions.md"
SEED = 20261216
CANDIDATES = {  # the positions of each candidate question, and the fields it serves
    "K1": (("1779.00",), "Voraussetzung, Einschränkung, mehrere Passagen"),
    "K2": (("1474.10",), "Ausnahme, Einschränkung"),
    "K3": (("4707.10", "4707.20"), "Zahl, Ursache"),
    "K4": (("1727.10", "1749.00"), "Zahl, Ursache, Empfehlung gegen Entscheid"),
    "K5": (("1374.00", "3396.00"), "Zahl, Ursache, mehrere Passagen"),
    "K6": (("1012.00", "1745.00"), "Gültigkeit (zwei Daten)"),
    "K7": (("6203.56",), "Voraussetzung, mehrere Passagen"),
    "K8": (("1653.00",), "Gültigkeit, mehrere Passagen"),
    "K9": (("6500.50",), "wenig im Kommentar (redaktionell)"),
    "K10": (("1762.00",), "nichts im Kommentar (offen lassen)"),
}


class _Supplied(Exception):
    """Carries the passages of a question out of the API before any model is asked."""


def _body(codes: Sequence[str], comparison: str):
    import analyst_api as api  # noqa: PLC0415 - only the commands on the store need the API

    start, end = (date.fromisoformat(e) for e in EDITIONS)
    return api.AgentRunRequest(
        **{"positions": list(codes), "from": start, "to": end, "comparison": comparison}
    )


def supplied(codes: Sequence[str], comparison: str) -> list[str]:
    """The passages the API supplies for a question, taken from its own run up to the point where
    the model would be asked (nothing is sent)."""
    import analyst_api as api  # noqa: PLC0415

    def stop(task, **_):
        raise _Supplied([p["passage_id"] for p in task.passages])

    own, api.evidence_agent.run_case = api.evidence_agent.run_case, stop
    try:
        api._agent_run(_body(codes, comparison), "judge-v2-supplied")
    except _Supplied as found:
        return found.args[0]
    finally:
        api.evidence_agent.run_case = own
    raise RuntimeError("the API answered without asking a model")


def records() -> dict[str, dict]:
    """Every passage of both editions as the product's index holds it (the records of a run)."""
    import analyst_api as api  # noqa: PLC0415
    import product_index  # noqa: PLC0415

    index = api._open_index(api._embedder())
    try:
        return product_index.records(index, index.current_revision())
    finally:
        index.close()


def permitted(passages: Sequence[Mapping], lock=None, parts: Mapping | None = None) -> bool:
    """Whether the frozen split lets every one of these passages be read for development: its
    edition is not locked, and neither its section nor its page belongs to a test family.
    ``lock`` and ``parts`` replace the split's own (an invented split in a test)."""
    import holdout  # noqa: PLC0415
    import z4_questions  # noqa: PLC0415

    lock = holdout.lock() if lock is None else lock
    parts = z4_questions.locked_parts() if parts is None else parts
    nothing = {"sections": set(), "pages": set()}
    return bool(passages) and all(
        lock.reason(p["edition"]) is None
        and p["section"] not in parts.get(p["edition"], nothing)["sections"]
        and p["page"] not in parts.get(p["edition"], nothing)["pages"]
        for p in passages
    )


def candidates(comparison: str) -> list[dict]:
    """Each candidate with the result of its protection check, and no more. What no tool can
    decide fails."""
    held, rows = records(), []
    reachable = list(held.values())
    for name, (codes, fields) in CANDIDATES.items():
        try:
            given = supplied(codes, comparison)
            passed = permitted([held[pid] for pid in given]) and permitted(reachable)
        except Exception as error:  # noqa: BLE001 - undecided is dropped, with the reason's kind
            passed = False
            print(name, type(error).__name__, file=sys.stderr)
        rows.append({"name": name, "positions": codes, "fields": fields, "passed": passed})
    return rows


def write_store(comparison: str) -> dict:
    """The passages' envelopes, the briefs of every position a run of S2 or S3 can name, and how
    this cut compares with the bundle's."""
    import analyst_api as api  # noqa: PLC0415
    import passage_links  # noqa: PLC0415

    held = records()
    codes = dict.fromkeys(c for chosen, _ in CANDIDATES.values() for c in chosen)
    body = _body(list(codes), comparison)
    stored = api._persisted(comparison, list(codes), body, api.DOCUMENTS.approve())
    positions, excerpts, revision, _, anchors = stored
    briefs = {
        placed["bag_code"]: {
            "item": placed,
            "excerpts": excerpts[placed["bag_code"]],
            "anchors": [a for a in anchors if a["position"] == placed["bag_code"]],
        }
        for placed in passage_links.resolved(positions, held)
    }
    sent = {pid: generation._passage(p) for pid, p in held.items()}
    bundle = json.loads((jr.BUNDLE / "devset/passages.json").read_text(encoding="utf-8"))
    cuts: dict[str, list[str]] = {}
    for name, envelope in bundle.items():
        pid = name.partition("#")[0]
        if envelope.replace(f'id="{name}"', f'id="{pid}"') == sent.get(pid):
            cuts.setdefault(pid, []).append(name)
    about = {
        "_label": "The session's own store: both development editions, provisioned and imported on "
        "2026-12-16 (docs/agents/change-analyst.md). No holdout, Z4 or 2027 material.",
        "comparison": comparison,
        "index_revision": revision,
        "passages": len(sent),
        "envelope_sha256": {pid: jv.sha256(text) for pid, text in sent.items()},
        "text_sha256": {pid: jv.sha256(p["text"]) for pid, p in held.items()},
        "same_as_bundle": cuts,
        "in_the_bundle_in_another_cut": sorted({n.partition("#")[0] for n in bundle} - cuts.keys()),
    }
    jr.STORE.parent.mkdir(parents=True, exist_ok=True)
    _write(jr.STORE, sent)
    _write(judge_v0.BRIEFS, briefs)
    _write(ABOUT, about)
    return {k: about[k] for k in ("passages", "same_as_bundle", "in_the_bundle_in_another_cut")}


def first_runs(runs: Sequence[Mapping]) -> list[Mapping]:
    """The first run of each question on each route, whatever came of it."""
    first: dict[tuple, Mapping] = {}
    for run in sorted(runs, key=lambda r: r["created_at"]):
        first.setdefault((run["route"], tuple(run["positions"])), run)
    return list(first.values())


def rows(runs: Sequence[Mapping]) -> list[dict]:
    """Every generated statement of the runs, the same wording with the same citations once, in an
    order that says nothing: ``{nr, text, citations, members}``."""
    found: dict[tuple, list[dict]] = {}
    for run in first_runs(runs):
        for index, claim in enumerate((run["answer"] or {"claims": []})["claims"]):
            key = (claim["text"], tuple(claim["citations"]))
            found.setdefault(key, []).append({"run": run["run_id"], "index": index})
    shuffled = sorted(found.items())
    random.Random(SEED).shuffle(shuffled)
    return [
        {"nr": n, "text": text, "citations": list(citations), "members": members}
        for n, ((text, citations), members) in enumerate(shuffled, start=1)
    ]


def sheet(made: Sequence[Mapping], records: Mapping[str, Mapping]) -> str:
    """The blind sheet: the statements, the places they cite and room for a verdict."""
    low, high = round(len(made) * 2 / 5) * 5, round(len(made) * 3 / 5) * 5
    lines = [
        "# Blindblatt «Neue Fragen», gemischt und ohne Route",
        "",
        f"{len(made)} Zeilen. Geschätzter Aufwand: {low} bis {high} Minuten (2 bis 3 Minuten je Zeile).",
        "",
        "Alle Aussagen, die in den ersten Läufen der fünf neuen Fragen entstanden sind, ob freigegeben oder nicht.",
        "Wortgleiche Aussagen mit denselben Zitaten stehen einmal hier. Modell, Route, Frage, Lauf und jedes Prüfergebnis",
        "sind ausgeblendet, die Reihenfolge ist gemischt (fester Zufallswert).",
        "",
        "**Auftrag.** Beurteile jede Aussage nur gegen die zitierten Passagen im Original, nach deiner Linie vom 16.12.:",
        "",
        "- **belegt**: Jede wesentliche Angabe und ihre Verknüpfung steht in den zitierten Passagen.",
        "- **teilweise**: Der Kern ist gestützt, aber mindestens ein wesentliches Detail fehlt, ist verschärft, falsch zugeordnet oder anders verknüpft.",
        "- **unbelegt**: Die zentrale Behauptung steht nicht in den zitierten Passagen.",
        "",
        "Bei «teilweise» und «unbelegt» bitte das Wort oder den Satzteil nennen, an dem es liegt.",
        "Du kannst die Tabelle ausfüllen oder mir die Nummern je Urteil als Nachricht schicken.",
        "",
        "| Nr. | Aussage | Zitierte Passagen (Seite, Abschnitt) | Urteil | Woran es liegt |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in made:
        places = "<br>".join(_place(pid, records) for pid in row["citations"])
        text = " ".join(row["text"].replace("|", "/").split())
        lines.append(f"| {row['nr']} | {text} | {places or 'keine Passage zitiert'} | | |")
    return "\n".join(lines) + "\n"


def _place(pid: str, records: Mapping[str, Mapping]) -> str:
    if pid not in records:
        return f"`{pid}` (diese Passage gibt es nicht)"
    return f"`{pid}` (S. {records[pid]['page']}, Abschnitt {records[pid]['section']})"


def write_sheet() -> dict:
    """The sheet, its rows as data without anything else, and the key."""
    made = rows(json.loads(judge_v0.NEW_RUNS.read_text(encoding="utf-8"))["runs"])
    records = passage_replay.inputs()["after"]
    SHEET.write_text(sheet(made, records), encoding="utf-8")
    plain = [{k: row[k] for k in ("nr", "text", "citations")} for row in made]
    jr.SETS["s3"][1].write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in plain), encoding="utf-8"
    )
    _write(judge_v0.KEYS["s3"], {"source": judge_v0.NEW_RUNS.name, "seed": SEED, "rows": made})
    return {"rows": len(made), "cited": sum(bool(r["citations"]) for r in made)}


def _write(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    """Each command prints what it wrote or found."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("store", "candidates"):
        commands.add_parser(command).add_argument("comparison")
    commands.add_parser("sheet")
    args = parser.parse_args(argv)
    os.environ["TARIFHUB_ANALYST_VERIFIER"] = "off"  # these commands ask no model
    if args.command == "store":
        result = write_store(args.comparison)
    elif args.command == "sheet":
        result = write_sheet()
    else:
        result = candidates(args.comparison)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
