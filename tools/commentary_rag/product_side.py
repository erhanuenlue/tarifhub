"""The product-side comparison (P1.3 of the demo-core ticket on the review of 352d7ce): the recorded
runs replayed over the briefs and passages that one checkout's own code builds again from the
originals. Offline: no model is called.

The historical comparison (``decision_export.py compare``) replays every run over the passages and
briefs it was given when it ran. This one asks what each checkout's reading makes of the documents.
``export`` runs in this repository's interpreter but imports the analyst's modules from ``--code``
(the ``tools/commentary_rag`` folder of the checkout under test), and builds with them:

* every product passage of January and July 2026, as the agent takes them from a fresh index
  (``product_index.ingest`` and ``product_index.records``; the real e5 tokenizer's counts, stand-in
  vectors, since no vector reaches the gate);
* the brief of every position a recorded run asks about, through the API's own ``/api/v1/brief``
  in process, over the frozen records of ``TARIFHUB_DB_URL``.

It then writes that checkout's ``decision_export.py export``, with each recorded passage the gate
or the display reads taken from the rebuilt cut by its ID, and each recorded brief (item, excerpts,
anchors) from the rebuilt brief of its position. A passage ID the rebuilt cut does not hold, or a
position whose brief cannot be built, keeps what was recorded and is counted (``coverage.json``).
``compare`` sets the two exports against each other as ``decision_export.py compare`` does, listing
apart what the two sides asked a judge otherwise; ``coverage`` sets the two sides' coverage against
each other, ID by ID and position by position.

    python tools/commentary_rag/product_side.py export --code <checkout>/tools/commentary_rag --write <folder>
    python tools/commentary_rag/product_side.py compare <folder base> <folder new> --write <folder>
    python tools/commentary_rag/product_side.py coverage <folder base> <folder new> --write <folder>
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import re
import sys
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _code_of(argv: Sequence[str]) -> Path:
    """The ``--code`` folder named on the command line, else this file's own."""
    for i, arg in enumerate(argv):
        if arg == "--code" and i + 1 < len(argv):
            return Path(argv[i + 1]).resolve()
        if arg.startswith("--code="):
            return Path(arg.split("=", 1)[1]).resolve()
    return HERE


if __name__ == "__main__":  # the checkout under test's modules, never this folder's by accident
    CODE = _code_of(sys.argv)
    sys.path[:] = [str(CODE)] + [p for p in sys.path if Path(p or ".").resolve() != HERE]
    sys.dont_write_bytecode = True
else:
    CODE = HERE

SPAN = ("2026-01-01", "2026-07-01")
# what a rebuilt passage replaces of a recorded one: what the gate and the display read of it
FIELDS = ("edition", "page", "section", "section_title", "text", "context", "document_sha256")


class CountingE5:
    """The real e5 tokenizer's counts (they decide the cut) and stand-in vectors (the gate reads
    none)."""

    def __init__(self, e5) -> None:
        self._e5 = e5
        self.limit = e5.limit
        self.provenance = {"model": "stand-in vectors, e5 token counts (product_side.py)"}

    @property
    def embedder(self):
        """The port the index embeds with: this stand-in itself."""
        return self

    def embed(self, text: str) -> list[float]:
        """A stand-in passage vector."""
        return [1.0, float(len(text) % 7)]

    def embed_query(self, text: str) -> list[float]:
        """A stand-in query vector."""
        return [1.0, 1.0]

    def count(self, text: str, kind: str) -> int:
        """The exact e5 token count of the text."""
        return self._e5.count(text, kind)


def rebuilt_passages() -> dict[str, dict]:
    """Every product passage of January and July 2026 as this checkout's code cuts it."""
    import holdout  # noqa: PLC0415 - imported from the checkout under test
    import product_index  # noqa: PLC0415
    import run_question  # noqa: PLC0415

    manifest = CODE.parents[1] / "data" / "manifests" / "bag-al.json"
    with tempfile.TemporaryDirectory() as tmp:
        index = product_index.open_index(f"sqlite:///{tmp}/store.db", CountingE5(run_question._e5()))
        try:
            product_index.ingest(index, holdout.approve(manifest), list(SPAN))
            return product_index.records(index, index.current_revision())
        finally:
            index.close()


def rebuilt_briefs(codes: Sequence[str]) -> tuple[dict[str, dict], dict[str, str]]:
    """The brief of each of ``codes`` through this checkout's API in process, in the shape the
    replay stores (item, excerpts, anchors); and why a position's brief could not be built."""
    from fastapi.testclient import TestClient  # noqa: PLC0415

    import analyst_api  # noqa: PLC0415

    client = TestClient(analyst_api.app, raise_server_exceptions=False)
    built, failed = {}, {}
    for start in range(0, len(codes), 10):  # the API's limit of positions per brief
        chunk = list(codes[start : start + 10])
        res = client.get(
            "/api/v1/brief", params={"from": SPAN[0], "to": SPAN[1], "position": chunk}
        )
        if res.status_code != 200:
            failed |= dict.fromkeys(chunk, f"{res.status_code} {res.text[:200]}")
            continue
        body = res.json()
        items = {p["bag_code"]: p for p in body["brief"]["positions"]}
        for code in chunk:
            if code not in items:
                failed[code] = "not in the brief"
                continue
            built[code] = {
                "item": items[code],
                "excerpts": body["excerpts"].get(code, []),
                "anchors": [a for a in body["anchors"] if a["position"] == code],
            }
    return built, failed


class Substitution:
    """The recorded passages and briefs with what this checkout rebuilt in their place, counting
    every ID and position it could not take from the rebuild."""

    def __init__(self, passages: Mapping[str, dict], briefs: Mapping[str, dict]) -> None:
        self.passages, self.briefs = passages, briefs
        self.known: set[str] = set()
        self.unknown: set[str] = set()
        self.positions: set[str] = set()
        self.recorded_positions: set[str] = set()
        # second-check calls whose question the rebuild changed: their recorded verdict is no
        # answer to it, so they get none (the replay's own rule) and the gate withholds them
        self.asked_otherwise: set[str] = set()

    def records(self, records: Mapping[str, Mapping] | None) -> dict | None:
        """``records`` with each passage the rebuild holds taken from it."""
        if records is None:
            return None
        out = {}
        for pid, record in records.items():
            new = self.passages.get(pid)
            if new is None:
                self.unknown.add(pid)
                out[pid] = record
            else:
                self.known.add(pid)
                out[pid] = {**record, **{k: new[k] for k in FIELDS if k in new}}
        return out

    def gate_arguments(self, kwargs: dict) -> dict:
        """The gate's arguments with the rebuilt passages and briefs in place of the recorded."""
        codes = [p["bag_code"] for p in kwargs.get("positions") or []]
        rebuilt = [c for c in codes if c in self.briefs]
        self.positions |= set(rebuilt)
        self.recorded_positions |= set(codes) - set(rebuilt)
        out = {**kwargs, "records": self.records(kwargs["records"])}
        out["positions"] = [
            self.briefs[p["bag_code"]]["item"] if p["bag_code"] in self.briefs else p
            for p in kwargs.get("positions") or []
        ]
        if kwargs.get("excerpts") is not None:
            out["excerpts"] = {
                c: [tuple(x) for x in self.briefs[c]["excerpts"]] if c in self.briefs else x
                for c, x in kwargs["excerpts"].items()
            }
        out["anchors"] = [
            a for a in kwargs.get("anchors") or [] if a.get("position") not in self.briefs
        ] + [a for c in rebuilt for a in self.briefs[c]["anchors"]]
        return out


_SECTION = re.compile(r'\babschnitt(?:stitel)?="([^"]*)"')


def _section(envelope: str) -> list[str]:
    """The section and its title in a passage's envelope header (``generation._passage``)."""
    return _SECTION.findall(envelope.split(">", 1)[0])


def asked_alike_in_section(m, number: int, answer: str, call, envelopes: Mapping[str, str]) -> bool:
    """Whether every passage of a second-check ``call`` carries the section and section title its
    recorded call was sent with. The replay of the recorded runs compares only a passage's text
    (``text_only``: the two oldest sets hold no document title and no page label), but every
    recorded envelope holds the section and its title, and the rebuild may change them (F08)."""
    import second_check_replay as scr  # noqa: PLC0415

    units = {pl.index: u.id for u in m.units for pl in u.places if pl.answer == answer}
    found = m.entries.get((scr.VARIANT, number, units.get(int(call.id.partition(":")[2]))))
    if found is None:
        return True  # the log holds no verdict for it: nothing is taken over either way
    entry, _ = found
    logged = scr._envelopes(m.name)
    for pid in call.citations:
        keys = [k for k in entry["passages"] if k.partition("#")[0] == pid]
        if any(_section(logged[k]) != _section(envelopes[pid]) for k in keys):
            return False
    return True


def patched(substitution: Substitution) -> None:
    """Route this checkout's gate and display through ``substitution``. A recorded verdict of the
    second check answers only the question it was asked: where the rebuilt passages change what
    a call sends, the replay refuses the verdict (``second_check_replay.recorded`` raises, or, where
    it compares only the text, the call's section or section title differs from the recorded one),
    and the call here gets none, as a call the log holds nothing for. The source judges' recorded
    verdicts are taken over as they are: their record keeps no digest of what they read."""
    import answer_gate  # noqa: PLC0415
    import decision_export  # noqa: PLC0415
    import second_check_replay  # noqa: PLC0415

    gate, shown, recorded = answer_gate.gate, decision_export.shown, second_check_replay.recorded

    def recorded_where_asked_alike(mode, m, number, answer, **kwargs):
        check = recorded(mode, m, number, answer, **kwargs)
        ask = check.ask

        def per_call(calls, envelopes):
            out = {}
            for call in calls:
                otherwise = kwargs.get("text_only") and not asked_alike_in_section(
                    m, number, answer, call, envelopes
                )
                try:
                    if not otherwise:
                        out.update(ask([call], envelopes))
                except ValueError:
                    otherwise = True
                if otherwise:
                    substitution.asked_otherwise.add(f"{m.name}/{answer}/{number}/{call.id}")
            return out

        return dataclasses.replace(check, ask=per_call)

    def gate_over_rebuilt(answer, **kwargs):
        return gate(answer, **substitution.gate_arguments(kwargs))

    def shown_over_rebuilt(gated, row, records):
        return shown(gated, row, substitution.records(records))

    answer_gate.gate = gate_over_rebuilt
    decision_export.shown = shown_over_rebuilt
    second_check_replay.recorded = recorded_where_asked_alike


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def export(folder: Path) -> dict:
    """Build, replay and write this checkout's export and its coverage into ``folder``."""
    import decision_export  # noqa: PLC0415

    passages = rebuilt_passages()
    codes = sorted(decision_export.briefs())
    briefs, failed = rebuilt_briefs(codes)
    substitution = Substitution(passages, briefs)
    patched(substitution)
    folder.mkdir(parents=True, exist_ok=True)
    decision_export.main(["export", "--write", str(folder)])
    coverage = {
        "code": str(CODE),
        "passages": {
            "rebuilt": len(passages),
            "taken_from_the_rebuild": sorted(substitution.known),
            "kept_as_recorded": sorted(substitution.unknown),
        },
        "briefs": {
            "rebuilt": sorted(briefs),
            "failed": failed,
            "taken_from_the_rebuild": sorted(substitution.positions),
            "kept_as_recorded": sorted(substitution.recorded_positions),
        },
        "second_check": {"asked_otherwise_without_verdict": sorted(substitution.asked_otherwise)},
        "rebuilt": {
            # what the second check sends of a passage: a different field asks another question
            "fields": {
                pid: {k: p.get(k) for k in ("page", "section", "section_title")}
                for pid, p in sorted(passages.items())
            },
            "passages": {
                pid: _digest(json.dumps({k: p.get(k) for k in FIELDS}, ensure_ascii=False))
                for pid, p in sorted(passages.items())
            },
            "briefs": {
                c: _digest(json.dumps(b, sort_keys=True, ensure_ascii=False))
                for c, b in sorted(briefs.items())
            },
        },
    }
    (folder / "coverage.json").write_text(
        json.dumps(coverage, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return coverage


def coverage(base: Path, new: Path) -> dict:
    """The two sides' coverage, pairwise: which recorded passages and positions each side took
    from its rebuild, and which rebuilt passages and briefs differ between the sides."""
    a = json.loads((base / "coverage.json").read_text(encoding="utf-8"))
    b = json.loads((new / "coverage.json").read_text(encoding="utf-8"))

    def pairs(key: str, part: str) -> dict:
        ka, kb = set(a[key]["taken_from_the_rebuild"]), set(b[key]["taken_from_the_rebuild"])
        ua, ub = set(a[key]["kept_as_recorded"]), set(b[key]["kept_as_recorded"])
        both = ka & kb
        return {
            "rebuilt_on_both": len(both),
            "only_base": sorted(ka - kb),
            "only_new": sorted(kb - ka),
            "recorded_on_both": sorted(ua & ub),
            "differs_on_both": sorted(
                x for x in both if a["rebuilt"][part].get(x) != b["rebuilt"][part].get(x)
            ),
        }

    fields = {
        pid: {
            k: [a["rebuilt"]["fields"][pid][k], b["rebuilt"]["fields"][pid][k]]
            for k in a["rebuilt"]["fields"][pid]
            if a["rebuilt"]["fields"][pid][k] != b["rebuilt"]["fields"][pid].get(k)
        }
        for pid in sorted(set(a["rebuilt"]["fields"]) & set(b["rebuilt"]["fields"]))
    }
    return {
        "fields_that_differ": {pid: f for pid, f in fields.items() if f},
        "base": {k: len(a[k]["taken_from_the_rebuild"]) for k in ("passages", "briefs")}
        | {"kept_as_recorded": {k: len(a[k]["kept_as_recorded"]) for k in ("passages", "briefs")}},
        "new": {k: len(b[k]["taken_from_the_rebuild"]) for k in ("passages", "briefs")}
        | {"kept_as_recorded": {k: len(b[k]["kept_as_recorded"]) for k in ("passages", "briefs")}},
        "passages": pairs("passages", "passages"),
        "briefs": pairs("briefs", "briefs"),
    }


def compare(base: Path, new: Path, out: Path) -> dict:
    """The two sides' exports set against each other by ``decision_export.compared``, with one
    difference: a statement whose checks were asked otherwise on the two sides (``judged`` or
    ``second``: a rebuilt passage changed what a judge is sent, and a recorded verdict answers only
    the question it was asked) is listed apart, with what each side read and decided
    (``read_otherwise``), where the historical comparison stops."""
    import decision_export as de  # noqa: PLC0415

    counts = {}
    out.mkdir(parents=True, exist_ok=True)
    for name in de.EXPORTS:
        before, after = (json.loads((f / name).read_text(encoding="utf-8")) for f in (base, new))
        old, now = de.keyed(before), de.keyed(after)
        shown = ("judged", "second", "mark", "released", "cause", "reason")
        otherwise = [
            {"key": list(k), **{f: [old[k].get(f), row.get(f)] for f in shown}}
            for k, row in now.items()
            if k in old and any(old[k].get(f) != row.get(f) for f in de.READ)
        ]
        read = de.READ
        de.READ = ()
        try:
            result = de.compared(before, after)
        finally:
            de.READ = read
        result["read_otherwise"] = otherwise
        (out / name).write_text(
            json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        counts[name] = {k: len(v) for k, v in result.items() if isinstance(v, list)} | {
            "released": result["released"],
            "display_unknown": result["display_unknown"]["statements"],
        }
    return counts


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    todo = parser.add_subparsers(dest="todo", required=True)
    one = todo.add_parser("export")
    one.add_argument("--code", type=Path, default=HERE)
    one.add_argument("--write", type=Path, required=True)
    three = todo.add_parser("compare")
    three.add_argument("base", type=Path)
    three.add_argument("new", type=Path)
    three.add_argument("--write", type=Path, required=True)
    two = todo.add_parser("coverage")
    two.add_argument("base", type=Path)
    two.add_argument("new", type=Path)
    two.add_argument("--write", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.todo == "export":
        if args.code.resolve() != CODE:
            parser.error("--code must be given on the command line of this script")
        if not os.environ.get("TARIFHUB_DB_URL"):
            parser.error("TARIFHUB_DB_URL names the frozen records the briefs are built from")
        made = export(args.write)
        print(
            f"rebuilt {made['passages']['rebuilt']} passages and {len(made['briefs']['rebuilt'])} "
            f"briefs; kept as recorded: {len(made['passages']['kept_as_recorded'])} passages, "
            f"{len(made['briefs']['kept_as_recorded'])} positions"
        )
        return 0
    if args.todo == "compare":
        for name, counts in compare(args.base, args.new, args.write).items():
            print(f"{name}: {counts}")
        return 0
    made = coverage(args.base, args.new)
    args.write.mkdir(parents=True, exist_ok=True)
    (args.write / "coverage.json").write_text(
        json.dumps(made, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: made[k] for k in ("base", "new")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
