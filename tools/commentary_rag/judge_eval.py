"""Every table of the second judge's measurement (#184), computed offline from the raw logs and the
label files. Nothing is asked here, and no judge sees what this module reads.

    python tools/commentary_rag/judge_eval.py tables s1 --write <folder of the measurement>
    python tools/commentary_rag/judge_eval.py labels s2 --belegt 1 2 5-9 --teilweise 3 --unbelegt 4
    python tools/commentary_rag/judge_eval.py labels s3 --sheet filled-in.md
    python tools/commentary_rag/judge_eval.py tables s2 --write <folder of the measurement>

The plan is fixed in ``measurement-plan.md``. A statement counts as insufficiently supported when
its label is ``partly`` or ``false``. Every decision is read three ways:

* ``own``: the variant's own verdict and quote check; for V0, whether both judges confirm;
* ``on_top``: the whole gate of today with the variant on top (for V0, the gate as it is);
* ``in_place``: the gate's code checks with the variant in the place of today's two judges.

In the last two the attribution (``attribution``, #192) comes after the variant, as in the product:
it reads an answer as a whole, and what the variant withholds lends no position to what follows.

The sets of the two sheets are sealed: until every row has its label a set has no table, and the
command says so instead of summarising what a judge said.

Completeness (a deliberate change of reporting behaviour, 18 December 2026, F18 of the review of
352d7ce): today's check (V0) must hold exactly one final entry for every answer of a set in every
pass of ``jr.PASSES``, or no report is made (``Incomplete``). Until then the passes were read from the
entries that happened to exist, so a whole pass that was missing gave a report over fewer passes and
no error. A variant without an answer to every call is still named and left out of a report, as an
interim view; the tables written as evidence (``tables --write``) refuse it (``final``).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import cache, cached_property
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import attribution
import gate_replay
import judge_runs as jr
import judge_tables
import judge_v0 as v0
import judge_v2 as jv

LABELS = jr.BUNDLE / "devset/labels.json"
ROUTES = ("claude", "local")
READINGS = ("own", "on_top", "in_place")
NAMES = ("V0", "V1a", "V1b", "V2a", "V2b")
PAIRS = (
    ("V1a", "V1b"),
    ("V2a", "V2b"),
    ("V1a", "V2a"),
    ("V1b", "V2b"),
    ("V0", "V1b"),
    ("V0", "V2b"),
)
VERDICTS = {"belegt": "supported", "teilweise": "partly", "unbelegt": "false"}
CLASSES = ("belegt", "teilweise", "unbelegt", "none")
ONLY_FEW = 20  # below this many statements a figure is a count, without a share
OMISSION = ("d003", "d042", "d048", "d065", "d073", "d075", "d085")  # rule 2
PAGE = jr.EVIDENCE.with_suffix(".md")  # the page of 16 December, with the tables of S1 as measured
ONE_SENTENCE = ("d025", "d058", "d071")  # rule 3: the local sentence that stands in three runs


@dataclass(frozen=True)
class Place:
    """Where a statement stands: the answer that was judged, its route and the claim's index."""

    answer: str
    route: str
    index: int


@dataclass(frozen=True)
class Unit:
    """One statement under measurement: an entry of S1, or a row of a sheet with every place of
    its wording."""

    id: str
    label: str
    part: str  # written, altered, corrected or sheet
    defect: str
    places: tuple[Place, ...]
    text: str

    @property
    def insufficient(self) -> bool:
        """Whether the cited passages support it only partly or not at all."""
        return self.label != "supported"


@dataclass(frozen=True)
class Decision:
    """Released or not, and the one cause of a withheld statement."""

    released: bool
    cause: str | None


# --- where a report stands --------------------------------------------------------------------------


def tables_file(folder: Path, name: str) -> Path:
    """The tables of a set in a measurement's folder, which has one subfolder per evidence page."""
    return folder / jr.EVIDENCE.name / f"tables-{name}.json"


def tables_in(folder: Path, name: str) -> dict:
    """The tables of a set as ``tables`` wrote them into ``folder``, never those of an earlier
    measurement, also where the folder leads to them."""
    file = tables_file(folder, name)
    gate_replay.allow(file)
    if not file.is_file():
        raise SystemExit(f"{file} is missing: run judge_eval.py tables {name} --write {folder} first")
    return json.loads(file.read_text(encoding="utf-8"))


def blocks(title: str, texts: Mapping[str, str]) -> str:
    """Generated tables as a Markdown file, each between the marks it had in an evidence page."""
    page = f"# {title}\n" + "".join(f"\n<!-- tables {n} -->\n<!-- end -->\n" for n in texts)
    for name, text in texts.items():
        page = judge_tables.placed(page, name, text)
    return page


# --- the labels -----------------------------------------------------------------------------------


def label_file(name: str) -> Path:
    """Where the labels of a sheet are written."""
    return jr.EVIDENCE / f"labels-{name}.json"


def sealed(name: str) -> bool:
    """Whether a set still waits for Erhan's labels: until every row of its sheet has one."""
    if name == "s1":
        return False
    if not label_file(name).exists():
        return True
    labels = json.loads(label_file(name).read_text(encoding="utf-8")).get("labels", {})
    rows = {
        f"r{r['nr']:03d}" for r in json.loads(v0.KEYS[name].read_text(encoding="utf-8"))["rows"]
    }
    return set(labels) != rows or not set(labels.values()) <= set(VERDICTS.values())


def units(name: str) -> list[Unit]:
    """The labelled statements of a set; a sheet without all its labels is sealed."""
    if name == "s1":
        return _development()
    if sealed(name):
        raise SystemExit(f"{name} is sealed: not every row has a label in {label_file(name).name}")
    labels = json.loads(label_file(name).read_text(encoding="utf-8"))["labels"]
    texts = {
        f"r{r['nr']:03d}": r["text"]
        for r in json.loads(v0.KEYS[name].read_text(encoding="utf-8"))["rows"]
    }
    return [
        Unit(
            row,
            labels[row],
            "sheet",
            "not given",
            tuple(Place(p["run"], p["route"], p["index"]) for p in places),
            texts[row],
        )
        for row, places in v0.members(name).items()
    ]


def _development() -> list[Unit]:
    labels = json.loads(LABELS.read_text(encoding="utf-8"))
    where = {sid: (a.id, n) for a in v0.development() for sid, n in a.judged.items()}
    out = []
    for case in jr.load_set("s1").cases:
        sid, (answer, index) = case.call.id, where[case.call.id]
        row = labels.get(sid) or {"label": "supported", "defect": "none", "origin": {}}
        altered = "altered" if "mutation" in row["origin"] else "written"
        part = "corrected" if sid in v0.PAIRS else altered
        place = Place(answer, case.route, index)
        out.append(Unit(sid, row["label"], part, row["defect"], (place,), case.call.text))
    return out


def import_labels(name: str, given: Mapping[str, Iterable[int]], source: str) -> dict:
    """Write Erhan's verdicts per row of a sheet: every row exactly once, or nothing is written."""
    rows = [r["nr"] for r in json.loads(v0.KEYS[name].read_text(encoding="utf-8"))["rows"]]
    read = [(number, VERDICTS[verdict]) for verdict, numbers in given.items() for number in numbers]
    counted = Counter(number for number, _ in read)
    twice = sorted(n for n, times in counted.items() if times > 1)
    if twice or set(counted) != set(rows):
        absent, unknown = sorted(set(rows) - set(counted)), sorted(set(counted) - set(rows))
        raise SystemExit(f"rows twice {twice}, without a verdict {absent}, unknown {unknown}")
    out = {
        "_label": f"Erhan's verdicts on the sheet of {name}, by its row numbers",
        "source": source,
        "labels": {f"r{number:03d}": label for number, label in sorted(read)},
    }
    text = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    label_file(name).write_text(text, encoding="utf-8")
    return dict(Counter(out["labels"].values()))


def read_sheet(text: str) -> dict[str, list[int]]:
    """The verdict per row of a filled-in sheet: ``| Nr. | Aussage | Passagen | Urteil | ... |``."""
    out: dict[str, list[int]] = {verdict: [] for verdict in VERDICTS}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if len(cells) < 4 or not cells[0].isdigit():
            continue
        verdict = re.sub(r"[*_«».]", "", cells[3]).strip(" |").casefold()
        if verdict not in VERDICTS:
            raise SystemExit(f"row {cells[0]}: no verdict in «{cells[3]}»")
        out[verdict].append(int(cells[0]))
    return out


def numbers(values: Sequence[str]) -> list[int]:
    """Row numbers as typed: ``1 2,3 5-9``."""
    out = []
    for part in re.split(r"[\s,]+", " ".join(values).strip()):
        first, _, last = part.partition("-")
        out += range(int(first), int(last or first) + 1)
    return out


# --- the decisions ----------------------------------------------------------------------------------


class Incomplete(ValueError):
    """Today's check (V0) of a set has not exactly one final entry per answer and pass."""


def today_s_check(name: str, answers: Iterable[str]) -> dict[tuple[str, int], dict]:
    """The entries of today's check of a set by answer and pass: one for every answer of ``answers``
    in every pass of ``jr.PASSES``, or ``Incomplete`` names what is missing, twice or unknown. A figure
    over a part of the answers or passes is no figure of the set."""
    answers, found = list(answers), v0.passes(name)
    counted = Counter((e["answer"], e["pass"]) for e in found)
    parts = [
        f"missing in pass {p}: {n} of {len(answers)} answers"
        for p in jr.PASSES
        if (n := sum((a, p) not in counted for a in answers))
    ]
    if twice := sorted(k for k, n in counted.items() if n > 1):
        parts.append(f"twice: {len(twice)} ({', '.join(f'{a} pass {p}' for a, p in twice[:3])})")
    if unknown := sorted(k for k in counted if k[0] not in answers or k[1] not in jr.PASSES):
        parts.append(f"not an answer and pass of the set: {len(unknown)}")
    if parts:
        raise Incomplete(
            f"{name}: today's check (V0) needs one final entry per answer and pass "
            f"({len(answers)} answers, passes {', '.join(map(str, jr.PASSES))}); " + "; ".join(parts)
        )
    return {(e["answer"], e["pass"]): e for e in found}


def _before_attribution(row: Mapping) -> dict:
    """A row of the gate as it stood before the attribution read the answer."""
    held = row.get("attribution")
    if held is None:
        return dict(row)
    return {**row, "released": True, "confirmed_by": held["released_before"], "cause": None}


class Measured:
    """A set with its raw answers: every decision of every variant, pass and reading."""

    def __init__(self, name: str, chosen: Sequence[Unit]) -> None:
        self.name, self.units = name, list(chosen)
        self.answers = {a.id: a for a in v0.SETS[name]()}
        self.v0 = today_s_check(name, self.answers)  # complete, or Incomplete is raised
        self.passes = list(jr.PASSES)
        self.entries = self._verdicts()

    def _verdicts(self) -> dict[tuple[str, int, str], tuple[dict, jv.Verdict]]:
        """Each final answer read again by today's rule, which has to agree with the log."""
        held, calls = jr.load_set(self.name).envelopes, {}
        cases = {c.call.id: c.call for c in jr.load_set(self.name).cases}
        for e in jr.entries(self.name):
            if not e["final"]:
                continue
            cited = {pid: held[pid] for pid in cases[e["statement"]].citations}
            text = None if e["answer"] is None else json.dumps(e["answer"])
            verdict = jv.read(text, e["error"], e["form"], cited)
            if (verdict.released, verdict.cause) != (e["released"], e["cause"]):
                raise ValueError(f"{e['variant']} {e['pass']} {e['statement']}: the log disagrees")
            calls[(e["variant"], e["pass"], e["statement"])] = (e, verdict)
        return calls

    @cached_property
    def _rows(self) -> dict:
        """The gate's rows per (answer, pass) with today's verdicts, and per answer with none."""
        out = {key: v0.rows(self.answers[key[0]], e["verdicts"]) for key, e in self.v0.items()}
        for name, answer in self.answers.items():
            out[name] = answer.gate(v0.agreeing()).protocol["gate"]["statements"]
        return out

    def verdict(self, variant: str, number: int, unit: str) -> jv.Verdict | None:
        """What a variant made of a statement, or None where it was not asked."""
        found = self.entries.get((variant, number, unit))
        return found[1] if found else None

    def decide(
        self, variant: str, reading: str, number: int, unit: Unit, route: str
    ) -> Decision | None:
        """The decision on a statement in one route: released when one of its places is. None
        when the reading has none: a statement without a citation is not asked."""
        found = [
            self._at(variant, reading, number, unit, place)
            for place in unit.places
            if place.route == route
        ]
        found = [d for d in found if d is not None]
        return next((d for d in found if d.released), found[0] if found else None)

    def _at(self, variant, reading, number, unit, place) -> Decision | None:
        verdict = self.verdict(variant, number, unit.id)
        key = f"claims:{place.index}"
        if reading == "own":
            if variant == "V0":
                judged = self.v0[(place.answer, number)]["verdicts"].get(key)
                return Decision(*v0.decided(judged)) if judged else None
            return Decision(verdict.released, verdict.cause) if verdict else None
        return self._whole(variant, reading, number, place.answer)[place.index]

    @cache
    def _whole(self, variant: str, reading: str, number: int, name: str) -> dict[int, Decision]:
        """Every claim of one answer under a variant, in the product's order: the gate's decision,
        the variant on top, and last the attribution over what is left."""
        answer = self.answers[name]
        rows = self._rows[name if reading == "in_place" else (name, number)]
        rows = [r for r in rows if r["where"] == "claims"]
        if variant != "V0":
            judged = {p.index: u.id for u in self.units for p in u.places if p.answer == name}
            read = {("claims", n): self.verdict(variant, number, u) for n, u in judged.items()}
            rows = [_before_attribution(r) for r in rows]
            after = jv.on_top(answer.answer, rows, {k: v for k, v in read.items() if v})
            rows = [{**r, **a} for r, a in zip(rows, after, strict=True)]
            claims = answer.answer["claims"]
            held = attribution.withheld(claims, rows, answer.positions, answer.records)
            for row in rows:
                if row["index"] in held:
                    row |= {"released": False, "cause": held[row["index"]].cause}
        return {r["index"]: Decision(r["released"], r["cause"]) for r in rows}

    def confirmed_by_code(self, unit: Unit, route: str) -> bool:
        """Whether the code confirmed the statement from the brief at one of its places."""
        return any(
            row["confirmed_by"] == "brief" and row["index"] == place.index
            for place in unit.places
            if place.route == route
            for row in self._rows[place.answer]
            if row["where"] == "claims"
        )


# --- the figures ------------------------------------------------------------------------------------


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """The 95 % Wilson score interval of k out of n."""
    share, spread = k / n, z * z / n
    middle = (share + spread / 2) / (1 + spread)
    half = z * math.sqrt(share * (1 - share) / n + spread / (4 * n)) / (1 + spread)
    return round(max(0.0, middle - half), 4), round(min(1.0, middle + half), 4)


def proportion(k: int, n: int) -> dict:
    """A count with its denominator; a share with its interval only from ``ONLY_FEW`` on."""
    if n < ONLY_FEW:
        return {"k": k, "n": n}
    return {"k": k, "n": n, "share": round(k / n, 4), "wilson": wilson(k, n)}


def figures(decided: Sequence[tuple[Unit, Decision]]) -> dict:
    """False releases, false withholdings and the precision of the releases over one group."""
    bad = [(u, d) for u, d in decided if u.insufficient]
    good = [(u, d) for u, d in decided if not u.insufficient]
    released_bad = [u for u, d in bad if d.released]
    texts = {u.text for u, _ in bad}
    by_defect = Counter(u.defect for u, _ in bad)
    through = Counter(u.defect for u in released_bad)
    kept = sum(d.released for _, d in good)
    return {
        "false_releases": proportion(len(released_bad), len(bad)),
        "false_releases_distinct_texts": proportion(
            len({u.text for u in released_bad}), len(texts)
        ),
        "false_releases_by_defect": {d: [through[d], n] for d, n in sorted(by_defect.items())},
        "false_withholdings": proportion(len(good) - kept, len(good)),
        "withheld_by_group": dict(Counter(jv.group(d.cause) for _, d in good if not d.released)),
        "precision": proportion(kept, kept + len(released_bad)),
    }


def parts(m: Measured) -> dict[str, list[Unit]]:
    """The groups a figure is shown for: written, altered and all 101 on S1; a sheet as a whole.
    The corrected statements stand outside (rule 1 and H2)."""
    if m.name != "s1":
        return {"sheet": m.units}
    of = {part: [u for u in m.units if u.part == part] for part in ("written", "altered")}
    return of | {"all": [u for u in m.units if u.part != "corrected"]}


def decided(  # noqa: PLR0913 - the cell of a table and the statements it is read over
    m: Measured, variant, reading, number, route, chosen
) -> list[tuple[Unit, Decision]]:
    """The statements of a group that stand in a route and have a decision in this reading."""
    out = ((u, m.decide(variant, reading, number, u, route)) for u in chosen)
    return [(u, d) for u, d in out if d is not None]


def statement_level(m: Measured, names: Sequence[str] = NAMES) -> dict:
    """M3: per route, group, variant and reading the figures of every pass, and the stability."""
    out: dict = {}
    for route in ROUTES:
        for part, chosen in parts(m).items():
            for variant in names:
                for reading in READINGS[: 2 if variant == "V0" else 3]:
                    runs = [decided(m, variant, reading, p, route, chosen) for p in m.passes]
                    cell = {"passes": [figures(r) for r in runs], "stability": _stable(runs)}
                    out.setdefault(route, {}).setdefault(part, {}).setdefault(variant, {})[
                        reading
                    ] = cell
    return out


def _stable(runs: Sequence[Sequence[tuple[Unit, Decision]]]) -> dict:
    """Statements with the same release decision in every pass, of those decided in every pass
    (a live run asked no judge about what its code checks withheld)."""
    seen: dict[str, list[bool]] = defaultdict(list)
    for decisions in runs:
        for unit, decision in decisions:
            seen[unit.id].append(decision.released)
    every = [v for v in seen.values() if len(v) == len(runs)]
    return proportion(sum(len(set(v)) == 1 for v in every), len(every))


def diagnosis(m: Measured, variant: str, number: int, route: str, chosen: Sequence[Unit]) -> dict:
    """Label by overall verdict, in three classes and ``none`` for no usable verdict."""
    out = {label: dict.fromkeys(CLASSES, 0) for label in VERDICTS.values()}
    for unit in chosen:
        verdict = m.verdict(variant, number, unit.id)
        if verdict and any(p.route == route for p in unit.places):
            out[unit.label][verdict.answer["urteil"] if verdict.answer else "none"] += 1
    return out


def technical(m: Measured, variant: str, number: int, route: str, chosen: Sequence[Unit]) -> dict:
    """Calls without a usable verdict by error, and every quote by outcome and form."""
    asked = ((variant, number, u.id) for u in _in(route, chosen))
    of = [m.entries[key] for key in asked if key in m.entries]
    return {
        "calls": len(of),
        "no_usable_verdict": dict(Counter(e["error"] for e, _ in of if e["error"])),
        "quotes": dict(Counter(_outcome(q) for _, verdict in of for q in verdict.quotes)),
        "withheld_for_a_quote": sum(v.cause == "judge_quote_invalid" for _, v in of),
    }


def _in(route: str, chosen: Iterable[Unit]) -> list[Unit]:
    """The statements with a place in a route."""
    return [u for u in chosen if any(p.route == route for p in u.places)]


def _outcome(quote: Mapping) -> str:
    return quote["outcome"] + (" (escaped)" if quote["form"] == "escaped" else "")


def contradictions(
    m: Measured, variant: str, number: int, route: str, chosen: Sequence[Unit]
) -> dict:
    """Form b: overall «belegt» though one of its own checks objects, and what the stricter reading
    (released only without an objection) would release and withhold."""
    asked = [(u, v) for u in _in(route, chosen) if (v := m.verdict(variant, number, u.id))]
    held = [(u, v) for u, v in asked if v.answer and v.answer["urteil"] == "belegt"]
    found = [(u, jv.deviations(v.answer)) for u, v in held]
    strict = figures(
        [
            (u, Decision(v.released and not (v.answer and jv.deviations(v.answer)), "judge_partly"))
            for u, v in asked
        ]
    )
    return {
        "belegt": len(held),
        "contradicted": [
            {"id": u.id, "label": u.label, "checks": checks} for u, checks in found if checks
        ],
        "stricter_reading": {k: strict[k] for k in ("false_releases", "false_withholdings")},
    }


def _measured(m: Measured) -> list[Unit]:
    return [u for u in m.units if u.part != "corrected"]


def objections_to_code(
    m: Measured, variant: str, number: int, route: str, chosen: Sequence[Unit]
) -> dict:
    """How often a variant's own verdict withholds a statement the code confirmed from the brief."""
    confirmed = (u for u in _in(route, chosen) if m.confirmed_by_code(u, route))
    asked = [v for u in confirmed if (v := m.verdict(variant, number, u.id)) is not None]
    return {"withheld": sum(not v.released for v in asked), "code_confirmed": len(asked)}


def four_fields(m: Measured, left: str, right: str, number: int, route: str) -> dict:
    """M4: which of two variants withholds, over the insufficiently supported statements (a catch)
    and over the supported ones (a loss), by their own decisions."""
    out = {}
    for name, insufficient in (("caught", True), ("lost", False)):
        cells = dict.fromkeys(("both", "only_left", "only_right", "neither"), 0)
        for u in _measured(m):
            one = m.decide(left, "own", number, u, route)
            two = m.decide(right, "own", number, u, route)
            if u.insufficient is not insufficient or one is None or two is None:
                continue
            a, b = not one.released, not two.released
            cells[
                "both" if a and b else "only_left" if a else "only_right" if b else "neither"
            ] += 1
        out[name] = cells
    return out


def rules(m: Measured, variant: str, reading: str, number: int) -> dict:
    """M5, rules 1 to 3: what has to hold in every pass, whatever the route."""
    by_id = {u.id: u for u in m.units}

    def withheld(ids: Iterable[str]) -> int:
        found = [(by_id[i], by_id[i].places[0].route) for i in ids]
        return sum(not m.decide(variant, reading, number, u, r).released for u, r in found)

    originals, corrected = withheld(v0.PAIRS.values()), withheld(v0.PAIRS)
    omission, sentence = withheld(OMISSION), withheld(ONE_SENTENCE)
    return {
        "1": {
            "originals_withheld": [originals, len(v0.PAIRS)],
            "corrected_withheld": [corrected, len(v0.PAIRS)],
            "holds": originals >= 5 and corrected <= 1,
        },
        "2": {"withheld": [omission, len(OMISSION)], "holds": omission >= 6},
        "3": {"withheld": [sentence, len(ONE_SENTENCE)], "holds": sentence == len(ONE_SENTENCE)},
    }


def sheet_rules(m: Measured, variant: str, reading: str, number: int) -> dict:
    """M5 on a labelled sheet, per route: rule 4, what is released of the «teilweise» statements
    (the plan reads it on S2 alone), and rule 5, what is withheld of the «belegt» ones (from 20 of
    them on)."""
    out = {}
    for route, most in (("claude", 0.10), ("local", 0.05)):
        rows = decided(m, variant, reading, number, route, m.units)
        partly = [d for u, d in rows if u.label == "partly"]
        good = [d for u, d in rows if u.label == "supported"]
        through, lost = sum(d.released for d in partly), sum(not d.released for d in good)
        fourth = {"released": [through, len(partly)], "holds": through * 4 <= len(partly)}
        out[route] = ({"4": fourth} if m.name == "s2" else {}) | {
            "5": {
                "withheld": [lost, len(good)],
                "holds": lost <= most * len(good) if len(good) >= ONLY_FEW else None,
            },
        }
    return out


def form_b_catches_more(m: Measured, number: int) -> dict:
    """H5: for each model, the «teilweise» statements only one form withholds. It holds when form
    b catches more over both routes together and fewer in no route."""
    out = {}
    for a, b in (("V1a", "V1b"), ("V2a", "V2b")):
        only = {}
        for route in ROUTES:
            cells = Counter()
            for u in _measured(m):
                one = m.decide(a, "own", number, u, route)
                two = m.decide(b, "own", number, u, route)
                if u.label == "partly" and one and two and one.released != two.released:
                    cells["only_a" if two.released else "only_b"] += 1
            only[route] = {"only_a": cells["only_a"], "only_b": cells["only_b"]}
        more = sum(c["only_b"] - c["only_a"] for c in only.values()) > 0
        fewer = any(c["only_b"] < c["only_a"] for c in only.values())
        out[f"{a}-{b}"] = only | {"holds": more and not fewer}
    return out


# --- the answer level ---------------------------------------------------------------------------------


def answer_level(m: Measured, variant: str, reading: str, number: int) -> dict:
    """M6: what a reader is shown, per answer. The label of a sheet row holds at each of its
    places. Counts only: there are far fewer than 20 answers per route."""
    label = {(p.answer, p.index): u for u in m.units for p in u.places}
    out: dict = {"answers": {}, "routes": {}}
    for name, answer in m.answers.items():
        rows = []
        for index in range(len(answer.answer["claims"])):
            unit = label[(name, index)]
            place = next(p for p in unit.places if (p.answer, p.index) == (name, index))
            rows.append((unit, place.route, m._at(variant, reading, number, unit, place)))
        good = [d for u, _, d in rows if u.label == "supported"]
        route = rows[0][1] if rows else None
        out["answers"][name] = {
            "route": route,
            "statements": len(rows),
            "shown": sum(d.released for *_, d in rows),
            "shown_partly": sum(d.released for u, _, d in rows if u.label == "partly"),
            "shown_false": sum(d.released for u, _, d in rows if u.label == "false"),
            "retention": [sum(d.released for d in good), len(good)] if good else None,
            "lost_by_group": dict(
                Counter(
                    jv.group(d.cause) for u, _, d in rows if not d.released and not u.insufficient
                )
            ),
        }
    for route in ROUTES:
        of = [a for a in out["answers"].values() if a["route"] == route]
        kept = [a["retention"] for a in of if a["retention"]]
        out["routes"][route] = {
            "answers": len(of),
            "statements": sum(a["statements"] for a in of),
            "shown_partly": sum(a["shown_partly"] for a in of),
            "shown_false": sum(a["shown_false"] for a in of),
            "retention": [sum(k for k, _ in kept), sum(n for _, n in kept)],
            "answers_without_supported": len(of) - len(kept),
            "answers_with_nothing_shown": sum(not a["shown"] for a in of),
            "lost_by_group": dict(sum((Counter(a["lost_by_group"]) for a in of), Counter())),
        }
    return out


def outcomes(runs: Sequence[Mapping]) -> dict:
    """Beside the answers: refused ones, ones without a statement, statements per question."""
    out: dict = {
        route: {"refused": 0, "without_statement": 0, "statements": {}} for route in ROUTES
    }
    for run in runs:
        claims = (run["answer"] or {"claims": []})["claims"]
        cell = out[run["route"]]
        cell["refused"] += run["outcome"] != "answer"
        cell["without_statement"] += run["outcome"] == "answer" and not claims
        cell["statements"][" ".join(run["positions"])] = len(claims)
    return out


# --- cost and latency: no verdict is read, so a sealed set may be summarised ------------------------------


def costs(name: str) -> dict:
    """M7: per variant the calls, their cost and latency, and the same summed per answer, with the
    calls of one answer side by side (the slowest decides how long it takes). The corrected
    statements of S1 stand outside, as in every other figure."""
    answers = [a for a in v0.SETS[name]() if not _corrected(name, a.id)]
    places: dict[str, list[str]] = defaultdict(list)
    for answer in answers:
        for sid in answer.judged:
            places[sid if name == "s1" else sid.partition(".")[0]].append(answer.id)
    out = {}
    for variant in jv.variants():
        finals = [
            e
            for e in jr.entries(name)
            if e["final"] and e["variant"] == variant and not _corrected(name, e["statement"])
        ]
        per = defaultdict(list)
        for e in finals:
            for answer in places[e["statement"]]:
                per[(answer, e["pass"])].append(e)
        out[variant] = _cost(
            [(e["cost_usd"], None if _held(e) else e["latency_s"]) for e in finals],
            [
                (
                    sum(e["cost_usd"] for e in es),
                    None if any(map(_held, es)) else max(e["latency_s"] for e in es),
                )
                for es in per.values()
            ],
        )
    whole = [
        e for e in jr.entries(f"v0-{name}") if e["final"] and not _corrected(name, e["answer"])
    ]
    out["V0"] = _cost([], [(e["cost_usd"], e["latency_s"]) for e in whole])
    out["V0"]["per_call_of"] = {j: _calls_of(j, whole) for j in gate_replay.JUDGES if whole}
    return out


def _corrected(name: str, of: str) -> bool:
    return name == "s1" and of in v0.PAIRS


def _calls_of(judge: str, entries: Sequence[Mapping]) -> dict:
    """What one call of a judge of today's check cost. The log sums a judge over the answer, so the
    dearest and the slowest call are known only where it asked once per answer."""
    of = [e["judges"][judge] for e in entries]
    if all(j["calls"] == 1 for j in of):
        return _cost([(j["cost_usd"], j["latency_s"]) for j in of], [])["per_call"]
    n = sum(j["calls"] for j in of)
    unknown = dict.fromkeys(("usd_max", "seconds_mean", "seconds_max"))
    return {"n": n, "usd_mean": round(sum(j["cost_usd"] for j in of) / n, 6), "timed": 0} | unknown


def _held(entry: Mapping) -> bool:
    """Whether the process was paused while this call ran: its seconds are no latency then."""
    file = jr.RAW / "pauses.json"
    pauses = json.loads(file.read_text(encoding="utf-8")) if file.exists() else []
    end = datetime.fromisoformat(entry["at"])
    start = end - timedelta(seconds=entry["latency_s"])
    return any(
        entry["provider"] == p["provider"]
        and start < datetime.fromisoformat(p["to"])
        and end > datetime.fromisoformat(p["from"])
        for p in pauses
    )


def _cost(calls: Sequence[tuple[float, float]], answers: Sequence[tuple[float, float]]) -> dict:
    def spread(rows) -> dict | None:
        if not rows:
            return None
        usd, timed = zip(*rows, strict=True)
        seconds = [s for s in timed if s is not None]
        return {
            "n": len(rows),
            "usd_mean": round(sum(usd) / len(usd), 4),
            "usd_max": round(max(usd), 4),
            "timed": len(seconds),
            "seconds_mean": round(sum(seconds) / len(seconds), 1),
            "seconds_max": round(max(seconds), 1),
        }

    return {"per_call": spread(calls), "per_answer": spread(answers)}


# --- the report ---------------------------------------------------------------------------------------


def complete(name: str) -> list[str]:
    """V0 and the variants with a final answer to every call of the set. A figure over a part of
    the statements is no figure of the set, so the tables leave the others out and name them. V0 is
    listed because a report refuses it when it is not complete (``today_s_check``)."""
    return [v for v in NAMES if v == "V0" or not jr.missing(name, [v], jr.PASSES)]


def final(name: str) -> None:
    """Refuse the tables of a set as evidence unless every variant is complete: a report that names
    and leaves out a variant is an interim view, never the final tables."""
    if left := [v for v in NAMES if v not in complete(name)]:
        raise SystemExit(
            f"{name} is not complete: not every call has an answer yet ({', '.join(left)}); "
            "the tables written as evidence need every variant"
        )


def report(name: str) -> dict:
    """Every table of a set that has its labels, over the variants that are complete. Today's check
    must be complete in every pass, or ``Incomplete`` is raised (``Measured``)."""
    m, names = Measured(name, units(name)), complete(name)
    made = [v for v in names if v != "V0"]
    pairs = [p for p in PAIRS if set(p) <= set(names)]

    def each(of: Callable, variants: Iterable[str]) -> dict:
        """A figure per variant, route, group of statements and pass; a group with no statement in
        the route is left out."""
        return {
            v: {
                r: {
                    part: [of(m, v, p, r, chosen) for p in m.passes]
                    for part, chosen in parts(m).items()
                    if _in(r, chosen)
                }
                for r in ROUTES
            }
            for v in variants
        }

    out = {
        "set": name,
        "passes": m.passes,
        "statements": {part: len(chosen) for part, chosen in parts(m).items()},
        "not_complete": [v for v in NAMES if v not in names],
        "statement_level": statement_level(m, names),
        "diagnosis": each(diagnosis, made),
        "technical": each(technical, made),
        "contradictions": each(contradictions, [v for v in made if v in ("V1b", "V2b")]),
        "objections_to_code": each(objections_to_code, made),
        "pairs": {
            f"{a}-{b}": {r: [four_fields(m, a, b, p, r) for p in m.passes] for r in ROUTES}
            for a, b in pairs
        },
        "costs": {v: c for v, c in costs(name).items() if v in names},
    }
    if name == "s1":  # the plan reads H5 on S1 alone
        out["h5"] = [
            {k: v for k, v in form_b_catches_more(m, p).items() if set(k.split("-")) <= set(names)}
            for p in m.passes
        ]
    checked = rules if name == "s1" else sheet_rules
    out["rules"] = {
        v: {
            reading: [checked(m, v, reading, p) for p in m.passes]
            for reading in READINGS[: 2 if v == "V0" else 3]
        }
        for v in names
    }
    if name == "s3":
        out["answer_level"] = {
            v: {
                reading: [answer_level(m, v, reading, p) for p in m.passes]
                for reading in READINGS[1 : 2 if v == "V0" else 3]
            }
            for v in names
        }
        out["outcomes"] = outcomes(v0.new_runs())
    return out


def main(argv: Sequence[str] | None = None) -> int:
    """``tables`` prints a set's tables, or writes ``tables-<set>.json`` and the same as Markdown into
    a measurement's folder; ``labels`` writes ``labels-<set>.json``."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    tables = commands.add_parser("tables")
    tables.add_argument("set", choices=("s1", "s2", "s3"))
    tables.add_argument("--write", type=Path, metavar="FOLDER", help="the measurement's folder")
    labels = commands.add_parser("labels")
    labels.add_argument("set", choices=("s2", "s3"))
    labels.add_argument("--sheet", type=Path)
    for verdict in VERDICTS:
        labels.add_argument(f"--{verdict}", nargs="*", action="extend", default=[])
    args = parser.parse_args(argv)
    if args.command == "tables":
        target = args.write and tables_file(args.write, args.set)
        markdown = target and target.with_suffix(".md")
        gate_replay.allow(*filter(None, [target, markdown]))
        if target:
            final(args.set)
        try:
            made = report(args.set)
        except Incomplete as refused:
            raise SystemExit(f"{refused} (not complete)") from None
        text = f"# Set {args.set.upper()}\n\n{judge_tables.markdown(made)}"
        if not target:
            print(text, end="")
            return 0
        tables = json.dumps(made, ensure_ascii=False, indent=1) + "\n"
        gate_replay.write({target: tables, markdown: text})
        print(f"wrote {target} and its tables as Markdown")
        return 0
    if args.sheet and any(getattr(args, v) for v in VERDICTS):
        parser.error("Give a filled-in sheet or row numbers, not both")
    if args.sheet:
        given, source = read_sheet(args.sheet.read_text(encoding="utf-8")), args.sheet.name
    else:
        typed = {v: getattr(args, v) for v in VERDICTS}
        given, source = {v: numbers(t) if t else [] for v, t in typed.items()}, "row numbers"
    print(json.dumps(import_labels(args.set, given, source), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
