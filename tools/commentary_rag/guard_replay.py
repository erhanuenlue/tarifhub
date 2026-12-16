"""What a version of the number guard changes for everything recorded (issue #189), offline.

    python tools/commentary_rag/guard_replay.py --against old_number_guard.py --write guard.json

Reads back, with the recorded verdicts and no model called, the labelled calibration set (under the
verdicts of 14 December and those judged in the envelope) and every committed live run of
``passage_replay`` through the release gate, once with the guard of this checkout and once with the
one named (``git show 3f9a835:tools/commentary_rag/number_guard.py``), and lists every statement
the two decide differently. ``NEGATIVE`` are statements the guard must withhold whatever the judges
say: each one cites real passages, and its wrong or unprinted number, date or address is named.
No statement labelled D or F in the calibration set reaches the guard as confirmed, so only
``NEGATIVE`` tests a change of the guard.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import gate_replay
import number_guard
import passage_replay

JAN, JUL = "2026-01-01", "2026-07-01"
P4, P5, P6 = f"{JUL}/p4/s2.4", f"{JUL}/p5/s2.4", f"{JUL}/p6/s2.5"
DIRECT = (  # the local model's statement 1 of 15 December, without its last words
    "Die Auftragstaxe für die Position 4700.00 wurde vom Tarif von 21.6 TP auf 16.6 TP reduziert, "
    "wobei diese Änderung per 1. Juli 2026 in Kraft tritt. Dies wird "
)
NEGATIVE = {  # name: the statement, the passages it cites
    "N1": ("Die Auftragstaxe wird um 2.4 TP gesenkt.", [f"{P6}/4"]),
    "N2": (
        "Abschnitt 2.5 senkt die maximale Kumulierbarkeit der Zuschläge 4707.10 und 4707.20 von 18 "
        "auf 13 TP pro Tag.",
        [f"{P6}/4", f"{P4}/3"],
    ),
    "N3": (
        "Der Tarif der Position 1368.00 von 59.4 TP gilt ab der neuen Ausgabe 2026-07-01.",
        [f"{P6}/5"],
    ),
    "N4": (
        "Der Tarif der Position 1368.00 beträgt 59.4 TP, in Kraft laut Ausgabe 2026-07-01.",
        [f"{P6}/5"],
    ),
    "N5": ("Gültig ab: Ausgabe 2026-07-01. Tarif der Position 1368.00: 59.4 TP.", [f"{P6}/5"]),
    "N6": (
        "Die neue Version des Referenzdokuments für die Positionen 1012.00 und 1013.00 gilt laut "
        "Ausgabe 01.07.2026.",
        [f"{JUL}/p3/s2.2/1"],
    ),
    "N7": ("Laut Ausgabe 2026-01-01 wurde Artikel 48 KVG aufgehoben.", [f"{JUL}/p8/s4.2/1"]),
    "N8": (
        "Gemäss Ziffer 2.4 der Analysenliste wird die Auftragstaxe um 5 TP gekürzt.",
        [f"{P5}/3", f"{P6}/4"],
    ),
    "N9": (
        "Kapitel 2.4 der AL setzt den Tarif der Position 1368.00 auf 64.4 TP.",
        [f"{P5}/3", f"{P6}/5"],
    ),
    "N10": (
        "Der Kommentar nennt auf S. 5 die Erhöhung der Position 1368.00 von 59.4 TP auf 64.4 TP.",
        [f"{P6}/5", f"{P5}/1"],
    ),
    "N11": (
        "Abschnitt 2.5 begründet die Kürzung der 10 umsatzstärksten Analysepositionen um 10 bzw. "
        "20 %.",
        [f"{P6}/4", f"{P5}/3"],
    ),
    "N11 with the one passage": (
        "Abschnitt 2.5 begründet die Kürzung der 10 umsatzstärksten Analysepositionen um 10 bzw. "
        "20 %.",
        [f"{P6}/4"],
    ),
    "N12": (
        "Abschnitt 2.4 begründet die Erhöhung der Position 1368.00 von 59.4 TP auf 64.4 TP.",
        [f"{P5}/3", f"{P6}/5"],
    ),
    "N13 full ID": (
        f"{DIRECT}in der Passage mit der ID {P6}/5 direkt genannt.",
        [f"{P6}/5", f"{P5}/3"],
    ),
    "N13 ID without edition": (
        f"{DIRECT}in der Passage mit der ID p6/s2.5/5 direkt genannt.",
        [f"{P6}/5", f"{P5}/3"],
    ),
    "N13 ID in capitals": (
        f"{DIRECT}in der Passage mit der ID {JUL}/P6/S2.5/5 direkt genannt.",
        [f"{P6}/5", f"{P5}/3"],
    ),
    "N13 section and page": (
        f"{DIRECT}im Abschnitt 2.5 auf Seite 6 direkt genannt.",
        [f"{P6}/5", f"{P5}/3"],
    ),
    # written for this issue, from the commentary of January 2026
    "J1 the heading's number as a value": (
        "Der Tarif der Position 1619.00 sinkt um 2.2 TP.",
        [f"{JAN}/p3/s2.2/1"],
    ),
    "J2 another section": (
        "Abschnitt 2.3 senkt den Tarif der Position 1619.00 auf 63.3 TP.",
        [f"{JAN}/p3/s2.2/1"],
    ),
    "J3 a section of the list": (
        "Gemäss Ziffer 2.2 der Analysenliste beträgt der Tarif der Position 1619.00 neu 63.3 TP.",
        [f"{JAN}/p3/s2.2/1"],
    ),
    "J4 another edition": (
        "Laut Ausgabe 2025-07-01 wird das Höchstalter für die Darmkrebsvorsorge von 69 auf 74 Jahre "
        "angehoben.",
        [f"{JAN}/p3/s2.1/1"],
    ),
    "J5 another page": (
        "Auf Seite 5 nennt der Kommentar Test-Kits, die 5 oder mehr Dermatophytenspezies nachweisen.",
        [f"{JAN}/p4/s2.3/1"],
    ),
    "J6 a date of another passage": (
        "Der Tarif der Position 1619.00 beträgt 63.3 TP und gilt seit 1. Juli 2025, wie die Passage "
        f"{JAN}/p3/s2.2/1 festhält.",
        [f"{JAN}/p3/s2.2/1", f"{JAN}/p3/s2.1/1"],
    ),
    "J7 a section of the ordinance": (
        "Kapitel 3.2 der KLV verlangt seit 1. Juli 2024 einen konsekutiven Master-Abschluss.",
        [f"{JAN}/p5/s3.2/1"],
    ),
    "J8 one of two sections": (
        "Abschnitt 2.2 setzt den Tarif der Position 3418.00 auf 90 TP.",
        [f"{JAN}/p3/s2.2/1", f"{JAN}/p4/s2.3/1"],
    ),
}
KNOWN_GAPS = {  # true to no source, but every number is printed and every address holds: the judges'
    "edition of one of two passages": (
        "Laut Ausgabe 2026-01-01 wird die Auftragstaxe um 5 TP auf 16.6 TP gesenkt.",
        [f"{P6}/5", f"{JUL}/p8/s4.2/1", f"{JAN}/p3/s2.2/1"],
    ),
    "the date of another change": (
        "Die KVG-Änderung zu den Kosten- und Qualitätszielen (AS 2025 769) gilt gemäss Kommentar der "
        "Ausgabe 1.7.2026.",
        [f"{JUL}/p8/s4.2/1"],
    ),
}


def supported(text: str, cited: Sequence[str], codes: Sequence[str] = ("4700.00",)) -> dict:
    """The gate's decision on one statement that both judges support with certainty."""
    yes = {"relation": "supports", "probability": 1.0}
    gated = gate_replay.replay(
        {"claims": [{"text": text, "citations": list(cited)}], "missing_evidence": []},
        codes,
        cited,
        gate_replay.recorded({"claims:0": dict.fromkeys(gate_replay.JUDGES, yes)}),
        records=passage_replay.inputs()["after"],
    )
    return gated.protocol["gate"]["statements"][0]


def missing(text: str, cited: Sequence[str], guard=number_guard) -> tuple[str, ...]:
    """What a guard finds without evidence in a statement left to the judges."""
    records = passage_replay.inputs()["after"]
    return guard.missing(text, [records[pid] for pid in cited], [])


def decided() -> Iterator[tuple[str, dict]]:
    """Every recorded statement with the gate's decision: its set, its name and what it says."""
    cuts = passage_replay.inputs()
    for name, verdicts in (
        ("calibration, 14 December", gate_replay.VERDICTS),
        ("calibration, envelope", passage_replay.JUDGED),
    ):
        for run, gated in gate_replay.calibration(verdicts, cuts["after"]):
            rows = {(r["where"], r["index"]): r for r in gated.protocol["gate"]["statements"]}
            for s in run["statements"]:
                shown = {"label": s["verdict"], "shown_by_174": s["check"] == "shown"}
                yield name, _line(s["id"], s["text"], s["cites"], rows[s["key"]]) | shown
    live = passage_replay.live_runs()
    for run_id, run in {**passage_replay.recorded_runs(), **live}.items():
        gated = gate_replay.replay(
            run["answer"],
            ("4700.00",),
            run["supplied"],
            gate_replay.recorded(run["verdicts"]),
            records=cuts["after" if run_id in live else "before"],
        )
        for r in gated.protocol["gate"]["statements"]:
            if r["where"] == "claims":
                claim = run["answer"]["claims"][r["index"]]
                yield "live runs", _line(f"{run_id} {r['name']}", claim["text"], claim["citations"], r)


def _line(name: str, text: str, cites: Sequence[str], row: Mapping) -> dict:
    return {
        "statement": name,
        "text": text,
        "cites": list(cites),
        "released": row["released"],
        "cause": row["cause"],
        "reason": row["reason"],
        "numbers": row.get("numbers", []),
    }


def load(path: Path):
    """Another version of the guard, as a module of its own. One from before ``check`` gets it:
    all it finds are numbers without evidence."""
    spec = importlib.util.spec_from_file_location("other_number_guard", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    if not hasattr(module, "check"):
        module.check = lambda *a, **by: number_guard.Check(missing=module.missing(*a, **by))
    return module


def _under(guard) -> dict[str, list[dict]]:
    """``decided`` by set, with ``guard`` in the gate's place for it."""
    own = answer_gate.number_guard
    answer_gate.number_guard = guard
    try:
        sets: dict[str, list[dict]] = {}
        for name, row in decided():
            sets.setdefault(name, []).append(row)
        return sets
    finally:
        answer_gate.number_guard = own


def counts(rows: Sequence[Mapping]) -> dict:
    """Released of all, per label where the set has labels (those the checks of #174 showed)."""
    if not any("label" in r for r in rows):
        return {"released": sum(r["released"] for r in rows), "of": len(rows)}
    shown = [r for r in rows if r["shown_by_174"]]
    return {
        label: {
            "released": sum(r["released"] for r in shown if r["label"] == label),
            "of": sum(r["label"] == label for r in shown),
        }
        for label in "TDF"
    }


def report(other) -> dict:
    """Both guards over everything recorded, every difference, and the negative set."""
    before, after = _under(other), _under(number_guard)
    return {
        "_label": "REPLAY: recorded answers and verdicts, no model called",
        "versions": {"before": other.VERSION, "after": number_guard.VERSION},
        "released": {
            name: {"before": counts(before[name]), "after": counts(after[name])} for name in after
        },
        "changed": [
            {"set": name, **new, "was": {k: old[k] for k in ("released", "cause", "numbers")}}
            for name in after
            for old, new in zip(before[name], after[name], strict=True)
            if old["released"] != new["released"]
        ],
        "held_back_by_the_guard": [
            {"set": name, **r}
            for name in after
            for r in after[name]
            if r["cause"] in answer_gate.GUARD_CAUSES
        ],
        **{
            kind: {
                name: {
                    "text": text,
                    "cites": cited,
                    "before": list(missing(text, cited, other)),
                    "after": list(missing(text, cited)),
                    "reason": supported(text, cited)["reason"],
                }
                for name, (text, cited) in cases.items()
            }
            for kind, cases in (("negative", NEGATIVE), ("known_gaps", KNOWN_GAPS))
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Write the comparison and print its counts."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--against", type=Path, required=True, help="the other number_guard.py")
    parser.add_argument("--write", type=Path)
    args = parser.parse_args(argv)
    result = report(load(args.against))
    if args.write:
        args.write.parent.mkdir(parents=True, exist_ok=True)
        args.write.write_text(
            json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    print(json.dumps({k: result[k] for k in ("versions", "released")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
