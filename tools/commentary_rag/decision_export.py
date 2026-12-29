"""Every recorded decision of the release gate, one row per statement (issues #192, #207, #211):
offline, no model is called.

    python tools/commentary_rag/decision_export.py export --write <folder>
    python tools/commentary_rag/decision_export.py compare <folder before> <folder after> --write <folder>
    python tools/commentary_rag/decision_export.py labelled <folder of the comparison> --write <folder>
    python tools/commentary_rag/decision_export.py live --write <folder>

``export`` reads every recorded run the repository can replay back through ``answer_gate.gate`` and
writes what it decides:

* ``decisions.json``: the five families of ``place_replay`` as they ran, and the calibration answers
  under the verdicts of 15 December (passages in the envelope) as well;
* ``live.json``: the live runs whose record holds their verdicts, with their own second check;
* ``enforced.json``: the five families in the mode ``enforced``, under the recorded verdicts of each
  of the three passes;
* ``sets.json``: the labelled statements of S1 (the development set, over the answers and questions
  they come from), S2 and S3 at every place they stand in, per pass, without and with the second
  check.

Each row carries its key, the decision (mark, released, confirmed_by, cause, reason), the kind the
withholding check returned, the cause's reporting group, the basis of the public reason where the gate
names one, and whether a recorded verdict was there for it (``judged``: of the source check,
``second``: the second check's state). Each row also carries what a reader sees of the statement
(``shown``), read from the visible answer of its mode and not from the generated one: whether it is
shown, a digest of its words, each citation shown beside it, each amendment row it opens, and each
commentary page its citations open. An identity the replay does not know (no stored passage carries
its document's hash) is written as ``UNKNOWN``. It imports nothing that came with #192 or #211 and
reads what is new with ``get``, so the same file runs in an earlier checkout: that is how both sides
of the comparison are made.

``compare`` sets two exports against each other, occurrence by occurrence, in four buckets that
exclude each other, in this order: a changed decision whose new path needs a recorded verdict that is
not there (``unavailable``), a lost release (``lost``), a gained one (``gained``), and a changed cause,
reason or basis without a change in release (``changed_cause``). A statement withheld for the same
missing verdict on both sides is counted as replay coverage (``coverage``), not as a change, even
where the wording of its reason is new. A wording that stands in
two runs is two rows, whatever it says. What a reader sees is compared apart, wherever the release
is the same on both sides: a known part that differs is a ``changed_display``; an unknown part, on
either side, is ``display_unknown`` (coverage, counted by part), never equal.

``live`` replays the three LIVE runs of 18 December (``REFERENCE``), which are in none of the four
exports, and sets what this exporter says a reader sees against what each run recorded it showed,
claim by claim (``live-reference.json`` and its table).

``labelled`` lists every release a comparison lost in the recorded and the live runs with the label
the repository holds for it and where that label comes from (``lost.json``), and for Erhan to
confirm, beside each blind label unchanged, the context it was shown in (``context.json``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import gate_replay
import judge_eval as je
import judge_v0
import judge_v2 as jv
import passage_replay
import place_replay
import position_check
import second_check as sc
import second_check_replay

EVIDENCE = gate_replay.EVIDENCE
LIVE = (  # the committed live runs whose record holds the verdicts they were decided by
    EVIDENCE / "2026-12-16-facts-guard/live/main-local.json",
    EVIDENCE / "2026-12-17-judge-v2-evaluation/live/runs.json",
    EVIDENCE / "2026-12-17-confirm-strict/live/runs.json",
    EVIDENCE / "2026-12-17-foreign-reason/live/runs.json",
)
KEY = ("family", "run_id", "where", "index")
MORE = ("pass", "mode", "statement")  # of the rows that have them
FIELDS = ("mark", "released", "confirmed_by", "cause", "reason")
ABOUT = ("kind", "group", "basis", "judged", "second")  # what the decision was read from
# the causes of a statement no recorded verdict decided: the replay has none for it
NO_VERDICT = frozenset(
    {"judge_no_verdict", "call_failed", "not_configured", "not_judged", "no_judge_answered"}
)
# what a reader sees (``shown``): an identity part the replay does not know is never equal to anything
UNKNOWN = "unknown"
ANCHOR = ("position", "document_sha256", "edition", "page", "mode", "find")  # an amendment row
# the three LIVE runs of 18 December: a reference beside the four exports, in none of them
REFERENCE = EVIDENCE / "2026-12-18-true-reason/live/runs.json"


# --- the live runs --------------------------------------------------------------------------------


def live_runs() -> list[dict]:
    """The runs of ``LIVE`` with an answer, in the order they ran."""
    found = [r for file in LIVE for r in json.loads(file.read_text(encoding="utf-8"))["runs"]]
    return [r for r in found if r["outcome"] == "answer"]


def live_run(run_id: str) -> dict:
    """One of them by the end of its ID."""
    (run,) = [r for r in live_runs() if r["run_id"].endswith(run_id)]
    return run


@cache
def briefs() -> dict[str, dict]:
    """The stored brief of every position the recorded runs ask about."""
    stored = json.loads(judge_v0.BRIEFS.read_text(encoding="utf-8"))
    return {**stored, **gate_replay.inputs()["positions"]}


def own_second_check(run: Mapping) -> sc.SecondCheck:
    """The second check as it answered in the live run, or none where it ran without one. The record
    keeps its verdict and not the words it quoted, so the verdict is taken over as recorded."""
    kept = run.get("second_check") or {"mode": "baseline"}
    if kept["mode"] == "baseline":
        return sc.BASELINE
    asked = {
        f"{s['where']}:{s['index']}": sc.Asked(
            jv.Verdict(s["answer"], s["error"], tuple(s["quotes"]), s["released"], s["cause"])
        )
        for s in kept["statements"]
        if s["state"] != "not_asked"
    }
    return sc.SecondCheck(kept["mode"], lambda calls, _: {c.id: asked[c.id] for c in calls})


def replayed(
    answer: Mapping,
    codes: Sequence[str],
    supplied: Sequence[str],
    judges: Sequence,
    second: sc.SecondCheck = sc.BASELINE,
) -> answer_gate.Gated:
    """An answer about any positions with a stored brief, through this checkout's gate over the
    commentary's complete passages."""
    chosen = {code: briefs()[code] for code in codes}
    return answer_gate.gate(
        answer,
        positions=[b["item"] for b in chosen.values()],
        records=passage_replay.inputs()["after"],
        supplied=supplied,
        excerpts={c: [tuple(x) for x in b["excerpts"]] for c, b in chosen.items()},
        anchors=[a for b in chosen.values() for a in b["anchors"]],
        editions=gate_replay.inputs()["editions"],
        earlier=gate_replay.inputs()["earlier"],
        judges=judges,
        second=second,
    )


def given(run: Mapping) -> list[str]:
    """The passages a live run's model was given: its start and what it found."""
    return [*(pid for pid, _ in run["start"]), *run["found"]]


def replayed_live(run: Mapping) -> answer_gate.Gated:
    """A live run's recorded answer, verdicts and second check through this checkout's gate."""
    return replayed(
        run["answer"],
        run["positions"],
        given(run),
        gate_replay.recorded(run["verdicts"]),
        own_second_check(run),
    )


# --- the export -----------------------------------------------------------------------------------


def asked_about(run: place_replay.Recorded) -> list[str]:
    """The positions the question of a recorded run names."""
    known = {r["run_id"]: r["positions"] for r in judge_v0.new_runs()}
    call = run.gated
    if run.family == "gate_replay":
        return list(gate_replay.inputs()["live_runs"][run.run_id]["positions"])
    if run.family == "facts_runs":
        return list(call.args[0]["positions"])
    return list(known[run.run_id] if run.family == "new_questions" else call.args[1])


def about(gated: answer_gate.Gated, r: Mapping) -> dict:
    """What a row's decision was read from, in the same form on every checkout: the kind of the
    check that withheld it, the cause's group, the basis of its reason, and the verdicts there were."""
    key = (r["where"], r["index"])
    found = gated.protocol["verification"]
    kinds = {(w["where"], w["index"]): w["kind"] for w in found.get("withheld") or []}
    kinds |= {(u["where"], u["index"]): u["kind"] for u in found.get("unconfirmed") or []}
    judged = [
        any(v["relation"] for v in s["verdicts"].values())
        for s in (found.get("source_check") or {}).get("statements") or []
        if (s["where"], s["index"]) == key
    ]
    second = [
        s["state"]
        for s in (gated.protocol.get("second_check") or {}).get("statements") or []
        if (s["where"], s["index"]) == key
    ]
    kind = kinds.get(key) or (r["cause"] if r["cause"] in answer_gate.GUARD_CAUSES else None)
    # Product-only causes have no historical judge group. Keep their names, also on older checkouts.
    own = not r["cause"] or r["cause"] in (position_check.UNCONFIRMED, "broken_text", "amount_proposed")
    return {
        "kind": r.get("kind") or kind,  # a statement the code confirmed keeps its check's kind
        "group": r["cause"] if own else jv.group(r["cause"]),
        "basis": r.get("basis"),
        "judged": judged[0] if judged else None,
        "second": second[0] if second else None,
    }


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _kept(value):
    return list(value) if isinstance(value, list | tuple) else value


@cache
def api_documents() -> dict[str, dict[str, str]]:
    """Per run, the document of each passage as the run's full API record names it (F17 of the
    review of 352d7ce): the recorded responses of 14 and 15 December keep it. A compact run record
    keeps none; the citations of such a run stay ``UNKNOWN``."""
    responses = [
        (run_id, (run.get("response") or {}).get("passages") or [])
        for run_id, run in gate_replay.inputs()["live_runs"].items()
    ]
    kept = json.loads((passage_replay.LIVE / "responses.json").read_text(encoding="utf-8"))
    responses += [(r["run_id"], r["passages"]) for r in kept["runs"].values()]
    named: dict[str, dict[str, str]] = {}
    for run_id, passages in responses:
        for p in passages:
            if p.get("document_sha256"):
                named.setdefault(run_id, {})[p["passage_id"]] = p["document_sha256"]
    return named


def documented(
    records: Mapping[str, Mapping] | None, run_id: str | None
) -> Mapping[str, Mapping] | None:
    """``records`` with the document the run's full API record names for each of its passages."""
    named = api_documents().get(run_id or "")
    if not named or records is None:
        return records
    return {
        pid: {**r, "document_sha256": named[pid]}
        if pid in named and not r.get("document_sha256")
        else r
        for pid, r in records.items()
    }


def shown(
    gated: answer_gate.Gated, r: Mapping, records: Mapping[str, Mapping] | None
) -> dict | str:
    """What a reader sees of one statement, read from the visible answer of the gate's mode: whether
    it is shown, a digest of its words, each citation shown beside it (passage, edition, the
    document's hash), each amendment row it opens (``ANCHOR``), and each commentary page its
    citations open (the console opens the edition's document at the passage's page and finds the
    passage's text: ``AgentPanel``). ``records`` are the passages the run was given; a part they do
    not give is ``UNKNOWN``, and so is the whole record where there is no visible answer to read (a
    run record read alone)."""
    if not hasattr(gated, "answer"):
        return UNKNOWN
    visible = [
        c
        for c in (gated.answer or {}).get("claims") or []
        if r["where"] == "claims" and c["index"] == r["index"]
    ]
    if not visible:
        return {"released": False, "text_sha256": None, "citations": [], "anchors": [], "links": []}
    (claim,) = visible
    given = records or {}
    cited = [(pid, given.get(pid)) for pid in claim.get("citations") or []]
    return {
        "released": True,
        "text_sha256": _sha256(claim["text"]),
        "citations": [
            {
                "passage_id": pid,
                "edition": p["edition"] if p else UNKNOWN,
                "document_sha256": (p or {}).get("document_sha256") or UNKNOWN,
            }
            for pid, p in cited
        ],
        "anchors": [
            {
                k: (a.get(k) or UNKNOWN) if k == "document_sha256" else _kept(a.get(k, UNKNOWN))
                for k in ANCHOR
            }
            for a in claim.get("anchors") or []
        ],
        "links": [
            {
                "document_sha256": (p or {}).get("document_sha256") or UNKNOWN,
                "edition": p["edition"] if p else UNKNOWN,
                "page": p["page"] if p else UNKNOWN,
                "find_sha256": _sha256(p["text"]) if p else UNKNOWN,
            }
            for _, p in cited
        ],
    }


def rows(
    gated: answer_gate.Gated,
    positions: Sequence[str],
    records: Mapping[str, Mapping] | None = None,
    **key,
) -> Iterator[dict]:
    """One row per statement of an answer: its key, its decision, what it was read from, what it
    says, and what a reader sees of it (``shown``; ``records``: the passages the run was given)."""
    claims = gated.protocol["answer"]["claims"]
    for r in gated.protocol["gate"]["statements"]:
        is_claim = r["where"] == "claims"
        yield {
            **key,
            "where": r["where"],
            "index": r["index"],
            **{k: r[k] for k in FIELDS},
            **about(gated, r),
            "positions": list(positions),
            "citations": list(claims[r["index"]]["citations"]) if is_claim else [],
            "text": claims[r["index"]]["text"] if is_claim else None,
            "shown": shown(gated, r, documented(records, key.get("run_id"))),
            **({"attribution": r["attribution"]} if r.get("attribution") else {}),
            **({"diagnosis": r["diagnosis"]} if r.get("diagnosis") else {}),
        }


def decisions() -> list[dict]:
    """Every statement of the five families, decided as the runs ran: without a second check. The
    family «calibration» holds the verdicts of 14 December; those of 15 December are one more."""
    found = [
        row
        for run in place_replay.recorded()
        for row in rows(
            run.gated(), asked_about(run), run.records, family=run.family, run_id=run.run_id
        )
    ]
    after = passage_replay.inputs()["after"]
    for run, gated in gate_replay.calibration(passage_replay.JUDGED, after):
        key = {"family": "calibration, envelope", "run_id": run["run_id"]}
        found += rows(gated, gate_replay.QUESTIONS[run["question"]], after, **key)
    return found


def live_decisions() -> list[dict]:
    """Every statement of the live runs, decided under their own verdicts."""
    after = passage_replay.inputs()["after"]
    return [
        row
        for run in live_runs()
        for row in rows(
            replayed_live(run), run["positions"], after, family="live", run_id=run["run_id"]
        )
    ]


def enforced_decisions() -> list[dict]:
    """Every statement of the five families in ``enforced``, per pass, with its reason, its words,
    citations and positions: a statement no pass asked about has no verdict and is withheld."""
    return [
        row
        for run, mode, number, gated in second_check_replay.over_every_run()
        if mode == "enforced"
        for row in rows(
            gated,
            asked_about(run),
            run.records,
            family=run.family,
            run_id=run.run_id,
            **{"pass": number},
        )
    ]


def set_decisions() -> list[dict]:
    """Every labelled statement of S1, S2 and S3 at each of its places, per pass: what today's gate
    decides without a second check, and the product with it, each with the reason the gate gives
    and what a reader sees in that mode."""
    out = []
    for name in second_check_replay.SETS:
        today, product = second_check_replay.measured(name), second_check_replay.as_product(name)
        gated: dict[tuple, dict[str, answer_gate.Gated]] = {}  # per answer and pass, by mode
        for number, unit, place, _, with_it in second_check_replay.decisions(name):
            key = {"family": name, "run_id": place.answer, "where": "claims", "index": place.index}
            without = today._at("V0", "on_top", number, unit, place)
            answer = product.answers[place.answer]
            said = answer.answer["claims"][place.index]
            at = (place.answer, number)
            if at not in gated:
                judges = gate_replay.recorded(today.v0[at]["verdicts"])
                gated[at] = {  # the answer as a reader gets it: today's gate alone (as _rows), and
                    "baseline": today.answers[place.answer].gate(judges),  # the product
                    "enforced": second_check_replay.enforced(product, number, place.answer),
                }
            gate_rows = {
                "baseline": today._rows[at],
                "enforced": gated[at]["enforced"].protocol["gate"]["statements"],
            }
            verdicts = today.v0[at]["verdicts"].get(f"claims:{place.index}") or {}
            for mode, decided in (("baseline", without), ("enforced", with_it)):
                (row,) = [
                    r
                    for r in gate_rows[mode]
                    if (r["where"], r["index"]) == ("claims", place.index)
                ]
                read = (
                    about(gated[at][mode], row)
                    if mode == "enforced"
                    else {
                        "kind": row.get("kind"),
                        "judged": any(v.get("relation") for v in verdicts.values())
                        if verdicts
                        else None,
                        "second": None,
                    }
                )
                out.append(
                    {
                        **key,
                        "statement": unit.id,
                        "pass": number,
                        "mode": mode,
                        "released": decided.released,
                        "cause": decided.cause,
                        # the gate's own row: in baseline it is the decision; in enforced the second
                        # check is read from the recorded verdict as the product reads it
                        "reason": row["reason"] if row["cause"] == decided.cause else None,
                        "mark": row["mark"],
                        "confirmed_by": row["confirmed_by"],
                        "kind": read["kind"],
                        "group": jv.group(decided.cause) if decided.cause else None,
                        "basis": row.get("basis") if row["cause"] == decided.cause else None,
                        "judged": read["judged"],
                        "second": read["second"],
                        "label": unit.label,
                        "route": place.route,
                        "text": said["text"],
                        "citations": list(said["citations"]),
                        "positions": [p["bag_code"] for p in answer.positions],
                        "shown": shown(
                            gated[at][mode], row, documented(answer.records, answer.run_id)
                        ),
                    }
                )
    return out


EXPORTS = {
    "decisions.json": decisions,
    "live.json": live_decisions,
    "enforced.json": enforced_decisions,
    "sets.json": set_decisions,
}


# --- the LIVE reference ---------------------------------------------------------------------------


def _as_recorded(claim: Mapping | None) -> dict:
    """What a run record keeps of a shown claim, in the form ``reference`` compares: shown or not,
    the digest of its words, who confirmed it, its citations and its amendment rows."""
    if claim is None:
        return {"released": False}
    return {
        "released": True,
        "text_sha256": _sha256(claim["text"]),
        "confirmed_by": claim["confirmed_by"],
        "citations": list(claim["citations"]),
        "anchors": [{k: _kept(a.get(k, UNKNOWN)) for k in ANCHOR} for a in claim["anchors"]],
    }


def reference(file: Path = REFERENCE) -> list[dict]:
    """The LIVE runs of ``file`` replayed through this checkout's gate and exported as ``rows`` does,
    claim by claim against the visible answer each run recorded (``shown``). The record keeps a shown
    citation by its ID alone: its edition, its document's hash and the commentary page it opens are
    not compared (``not_recorded``); ``unknown`` names what the replay cannot know either."""
    after = passage_replay.inputs()["after"]
    out = []
    for run in json.loads(file.read_text(encoding="utf-8"))["runs"]:
        if run["outcome"] != "answer":
            continue
        exported = {
            r["index"]: r
            for r in rows(replayed_live(run), run["positions"], after)
            if r["where"] == "claims"
        }
        recorded = {c["index"]: c for c in run["shown"]}
        if not recorded.keys() <= exported.keys():
            raise ValueError(f"{run['run_id']}: a claim it showed is not in its answer")
        for index, r in sorted(exported.items()):
            seen, was = r["shown"], recorded.get(index)
            replayed = (
                {
                    "released": True,
                    "text_sha256": seen["text_sha256"],
                    "confirmed_by": r["confirmed_by"],
                    "citations": [c["passage_id"] for c in seen["citations"]],
                    "anchors": seen["anchors"],
                }
                if seen["released"]
                else {"released": False}
            )
            expected = _as_recorded(was)
            _, unknown = seen_alike(seen, seen)
            differs = expected.keys() | replayed.keys()
            out.append(
                {
                    "run_id": run["run_id"],
                    "route": run["route"],
                    "positions": run["positions"],
                    "index": index,
                    "shown_recorded": was is not None,
                    "shown_replayed": seen["released"],
                    "equal": replayed == expected,
                    "differs": sorted(k for k in differs if expected.get(k) != replayed.get(k)),
                    "not_recorded": ["citations.edition", "citations.document_sha256", "links"]
                    if seen["citations"]
                    else [],
                    "unknown": sorted(unknown),
                }
            )
    return out


def reference_table(found: Sequence[Mapping]) -> str:
    """The reference as Markdown: one line per claim of each run's answer."""
    lines = [
        "| Run | Route | Positions | Claim | Shown, recorded | Shown, replayed | Equal "
        "| Not in the record | Unknown to the replay |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in found:
        yes = {True: "yes", False: "no"}
        lines.append(
            f"| {r['run_id'][-8:]} | {r['route']} | {' and '.join(r['positions'])} | {r['index'] + 1} "
            f"| {yes[r['shown_recorded']]} | {yes[r['shown_replayed']]} | {yes[r['equal']]} "
            f"| {', '.join(r['not_recorded']) or 'none'} | {', '.join(r['unknown']) or 'none'} |"
        )
    visible = [r for r in found if r["shown_recorded"]]
    equal = sum(r["equal"] for r in visible)
    return (
        f"{equal} of {len(visible)} visible claims and {sum(r['equal'] for r in found)} of "
        f"{len(found)} claims equal.\n\n" + "\n".join(lines) + "\n"
    )


def listed(found: Sequence[Mapping]) -> str:
    """A list as JSON, one entry per line."""
    return "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in found) + "\n]\n"


# --- the labels -------------------------------------------------------------------------------------

SHEETS = {  # the sheets with Erhan's labels: key, labels
    "S2": (judge_v0.KEYS["s2"], judge_v0.jr.EVIDENCE / "labels-s2.json"),
    "S3": (judge_v0.KEYS["s3"], judge_v0.jr.EVIDENCE / "labels-s3.json"),
}
DEVSET = judge_v0.jr.BUNDLE / "devset/labels.json"


def labels(claims: Mapping[tuple[str, int], Mapping]) -> dict[tuple[str, int], tuple[str, str]]:
    """The label of each recorded claim (run, index) that has one, and its source: Erhan's sheets
    S2 and S3 (each row at every place it stands in), the development set S1 (its own labels say by
    whom; an altered statement is no recorded claim), and the calibration of the model comparison."""
    out = {}
    for name, (key, given) in SHEETS.items():
        said = json.loads(given.read_text(encoding="utf-8"))["labels"]
        for row in json.loads(key.read_text(encoding="utf-8"))["rows"]:
            for run_id in {m["run"] for m in row["members"]}:
                for (run, index), c in claims.items():
                    if run == run_id and (c["text"], c["citations"]) == (row["text"], row["citations"]):
                        out[run, index] = (said[f"r{row['nr']:03d}"], f"{name} r{row['nr']:03d}")
    for sid, row in json.loads(DEVSET.read_text(encoding="utf-8")).items():
        origin = row["origin"]
        if origin and "mutation" not in origin and not sid.endswith("c"):
            place = (origin["run_id"], origin["index"])
            out.setdefault(place, (row["label"], f"S1 {sid}, {row['label_source']}"))
    for run, _ in gate_replay.calibration():
        for s in run["statements"]:
            if s["where"] == "claims":
                place = (run["run_id"], s["key"][1])
                out.setdefault(place, (s["verdict"], f"calibration {s['id']} (#174)"))
    return out


class _Labels:
    """The label of a recorded or live claim, and its source; a claim without one of its own takes
    that of a labelled claim with the same text and citations, preferably in an answer on the same
    positions («transferred»)."""

    def __init__(self) -> None:
        self.claims = {
            (r["run_id"], r["index"]): r
            for name in ("decisions.json", "live.json")
            for r in EXPORTS[name]()
            if r["where"] == "claims"
        }
        self.known = labels(self.claims)
        self.same: dict[tuple, list] = {}  # labelled claims by their wording
        for place, c in self.claims.items():
            if place in self.known:
                self.same.setdefault((c["text"], tuple(c["citations"])), []).append(place)

    def of(self, run_id: str, index: int) -> tuple[str | None, str]:
        c = self.claims.get((run_id, index))
        label, source = self.known.get((run_id, index), (None, None))
        if label is None and c and (c["text"], tuple(c["citations"])) in self.same:
            found = self.same[c["text"], tuple(c["citations"])]
            asked = [p for p in found if self.claims[p]["positions"] == c["positions"]]
            other = (asked or found)[0]
            label, of = self.known[other]
            source = f"transferred from {other[0]} claim {other[1]} ({of}), same text and citations"
        return label, source or "none"


@cache
def _development_labels() -> dict:
    """The labels of S1 by statement, each with its source."""
    return json.loads(je.LABELS.read_text(encoding="utf-8"))


def changed(compared: Path, known: _Labels | None = None) -> list[dict]:
    """Every occurrence of bucket (iii) of the four exports, each with its text, its label and the
    label's source: a statement of S1, S2 or S3 carries the label of its sheet; one of the enforced
    replay the text and label of its recorded claim."""
    known = known or _Labels()
    out = []
    for name in EXPORTS:
        for r in json.loads((compared / name).read_text(encoding="utf-8"))["changed_cause"]:
            if name == "sets.json":
                label, text = r["label"], r["text"]
                source = f"{r['family'].upper()} sheet, statement {r['statement']}"
                if r["family"] == "s1":  # the development set: each label has a source of its own
                    own = _development_labels().get(r["statement"]) or {}
                    source = own.get("label_source") or (
                        "none (S1 counts a statement without a label of its own as supported)"
                    )
            elif r["where"] != "claims":
                label, source, text = None, "none (a hint on missing evidence)", None
            else:
                label, source = known.of(r["run_id"], r["index"])
                text = r.get("text") or known.claims.get((r["run_id"], r["index"]), {}).get("text")
            out.append(
                {
                    "export": name,
                    **{k: r[k] for k in (*KEY, "statement", "pass", "mode") if k in r},
                    "text": text,
                    "label": label,
                    "label_source": source,
                    "before": {k: r["before"].get(k) for k in ("cause", "reason")},
                    "after": {k: r.get(k) for k in ("cause", "reason", "basis")},
                }
            )
    return out


def labelled(compared: Path, known: _Labels | None = None) -> tuple[list[dict], list[dict]]:
    """Every lost release of the recorded and the live runs with its label, and with its context."""
    rows = [
        r
        for name in ("decisions.json", "live.json")
        for r in json.loads((compared / name).read_text(encoding="utf-8"))["lost"]
    ]
    known = known or _Labels()
    lost, context = [], []
    for r in rows:
        label, source = known.of(r["run_id"], r["index"])
        sections = r["attribution"]["sections"]
        about = sorted({code for of in sections.values() for code in of or ()})
        lost.append(
            {
                **{k: r[k] for k in (*KEY, "positions", "citations", "text")},
                "cause": r["cause"],
                "subject": r["attribution"]["subject"],
                "sections": sections,
                "label": label,
                "label_source": source,
            }
        )
        context.append(
            {
                **{k: r[k] for k in ("family", "run_id", "index", "text")},
                "blind_label": label,
                "label_source": source,
                "context": (
                    f"shown in an answer about {', '.join(r['positions'])}, explains "
                    f"{', '.join(about) or 'no position'} (the section of its passages)"
                ),
                "confirmed_by_erhan": None,
            }
        )
    return lost, context


# --- the comparison ------------------------------------------------------------------------------


def keyed(found: Sequence[Mapping]) -> dict[tuple, Mapping]:
    """The rows of an export by their key; two rows under one key are an error."""
    out = {(*(r[k] for k in KEY), *(r.get(k) for k in MORE)): r for r in found}
    if len(out) != len(found):
        raise ValueError("two rows of an export have one key")
    return out


SAME = ("text", "citations", "positions", "label", "route")  # what both sides must hold alike
READ = ("judged", "second")  # whether each check was asked: the same on both sides


def seen_alike(was, now) -> tuple[str, set[str]]:
    """Two ``shown`` records part by part: «changed» where a part known on both sides differs or the
    parts do not line up, else «unknown» where a part is ``UNKNOWN`` on either side, else «same»;
    with the paths of the unknown parts. An unknown part is never equal to anything."""
    unknown: set[str] = set()

    def alike(a, b, at: str) -> bool:
        if UNKNOWN in (a, b):
            unknown.add(at or "shown")
            return True  # no known difference here; that it is unknown is counted
        if isinstance(a, Mapping) and isinstance(b, Mapping):
            if a.keys() != b.keys():
                return False
            found = [alike(a[k], b[k], f"{at}.{k}".lstrip(".")) for k in a]  # every part is read
            return all(found)
        if isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                return False
            found = [alike(x, y, at) for x, y in zip(a, b, strict=True)]
            return all(found)
        return a == b

    if not alike(was, now, ""):
        return "changed", unknown
    return ("unknown" if unknown else "same"), unknown


def compared(before: Sequence[Mapping], after: Sequence[Mapping]) -> dict:
    """Every statement two exports decide differently, in the four buckets of the module's text, and
    the replay coverage: statements no recorded verdict decides on either side. Both must hold the
    same statements, with the same words, citations and positions. Beside them, for every statement
    released alike on both sides, what a reader sees: ``changed_display`` where it differs,
    ``display_unknown`` (counted by part) where the replay cannot say."""
    old, new = keyed(before), keyed(after)
    if old.keys() != new.keys():
        raise ValueError("the two exports hold different statements")
    for key, row in new.items():
        was = old[key]
        if any(was.get(k) != row.get(k) for k in SAME):
            raise ValueError(f"{key}: the two exports hold another statement")
        if any(was.get(k) != row.get(k) for k in READ):
            raise ValueError(f"{key}: the statement was read otherwise")
        if was["released"] and row["released"] and was.get("confirmed_by") != row.get("confirmed_by"):
            raise ValueError(f"{key}: the statement was confirmed otherwise")
        for side in (was, row):
            seen = side.get("shown", UNKNOWN)
            if seen != UNKNOWN and seen["released"] not in (UNKNOWN, side["released"]):
                raise ValueError(f"{key}: the decision and what the reader sees disagree")
    display: list[dict] = []
    unknown, parts = 0, Counter()
    for key, row in new.items():
        was = old[key]
        if was["released"] != row["released"]:
            continue  # what is seen follows the release: a lost or a gained one
        how, where = seen_alike(was.get("shown", UNKNOWN), row.get("shown", UNKNOWN))
        if how == "changed":
            display.append({**row, "before": {"shown": was.get("shown", UNKNOWN)}})
        elif how == "unknown":
            unknown += 1
            parts.update(where)
    moved = {"unavailable": [], "lost": [], "gained": [], "changed_cause": []}
    coverage = Counter()
    for key, row in new.items():
        was = old[key]
        if was.get("cause") in NO_VERDICT and row.get("cause") == was.get("cause"):
            coverage[row["cause"]] += 1  # no recorded verdict on either side: its wording aside,
            continue  # the replay cannot say more about it
        # a basis only where both sides name one: a checkout before #207 names none
        bases = [r.get("basis") for r in (was, row)]
        if all(was.get(k) == row.get(k) for k in FIELDS) and (None in bases or len(set(bases)) == 1):
            continue
        kind = "changed_cause"
        if row.get("cause") in NO_VERDICT and was.get("cause") not in NO_VERDICT:
            kind = "unavailable"
        elif was["released"] != row["released"]:
            kind = "lost" if was["released"] else "gained"
        moved[kind].append({**row, "before": {k: was[k] for k in (*FIELDS, *ABOUT) if k in was}})
    return {
        "statements": len(new),
        "released": {
            "before": sum(r["released"] for r in old.values()),
            "after": sum(r["released"] for r in new.values()),
        },
        "causes_after": dict(Counter(r["cause"] for r in new.values() if r["cause"]).most_common()),
        "coverage": dict(coverage.most_common()),
        **moved,
        "changed_display": display,
        "display_unknown": {"statements": unknown, "parts": dict(sorted(parts.items()))},
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Write an export, or the comparison of two."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    todo = parser.add_subparsers(dest="todo", required=True)
    one = todo.add_parser("export")
    two = todo.add_parser("compare")
    two.add_argument("before", type=Path)
    two.add_argument("after", type=Path)
    three = todo.add_parser("labelled")
    three.add_argument("compared", type=Path)
    four = todo.add_parser("live")
    for p in (one, two, three, four):
        p.add_argument("--write", type=Path, metavar="FOLDER", required=True)
    args = parser.parse_args(argv)
    if args.todo == "live":
        gate_replay.allow(args.write / "live-reference.json", args.write / "live-reference.md")
        found = reference()
        text = reference_table(found)
        gate_replay.write(
            {
                args.write / "live-reference.json": listed(found),
                args.write / "live-reference.md": f"# LIVE reference, 18 December 2026\n\n{text}",
            }
        )
        print(text.split("\n", 1)[0])
        return 0
    if args.todo == "labelled":
        known = _Labels()
        lost, context = labelled(args.compared, known)
        moved = changed(args.compared, known)
        gate_replay.write(
            {
                args.write / "lost.json": listed(lost),
                args.write / "context.json": listed(context),
                args.write / "changed.json": listed(moved),
            }
        )
        print(f"{len(lost)} lost, {sum(r['label'] is None for r in lost)} without a label")
        print(f"{len(moved)} changed in cause or reason, {sum(r['label'] is None for r in moved)} without a label")
        return 0
    gate_replay.allow(*(args.write / name for name in EXPORTS))
    files = {}
    for name, made in EXPORTS.items():
        if args.todo == "export":
            found = made()
            files[args.write / name] = listed(found)
            print(f"{name}: {len(found)} statements, {sum(r['released'] for r in found)} released")
            continue
        sides = [json.loads((f / name).read_text(encoding="utf-8")) for f in (args.before, args.after)]
        result = compared(*sides)
        files[args.write / name] = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
        counts = {k: len(v) for k, v in result.items() if isinstance(v, list)}
        counts["display_unknown"] = result["display_unknown"]["statements"]
        print(f"{name}: {result['statements']} statements, {result['released']}, {counts}")
    gate_replay.write(files)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
