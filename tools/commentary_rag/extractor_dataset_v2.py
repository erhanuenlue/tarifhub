"""Dataset V2 of the Z3 change extractor: V1 with every judgement Erhan made on its labels.

V1 stays as it is (:mod:`extractor_dataset`, same files, same hashes). V2 takes the same sentences and
replaces, in the 132 rows of the check sheet, what he judged by hand:

* 28 rows on 2026-12-20, read from the hand-check page: the span of the rule where he wrote
  ``richtig``, his span where he wrote ``korrigieren``;
* 104 rows on 22 and 23 December 2026, read from ``extractor_v2_marks.json``: his evidence span for
  every confirmed change and his reason span (or none) once per sentence. The file's ``nachtrag``
  wins over its ``marken``: five rows he corrected from "unchanged" to "changed" (label, art, TP values
  and spans are his) and two reasons he took back because they explain an earlier decision.

Beyond the spans three things differ: the five corrected rows are change records, the sentence whose
two rows he discarded leaves V2, and of the sentence with one discarded row only the part he kept
stays (``CUTS``), with his offsets moved along. Sentences, order rule, other labels, ``gueltig_ab``,
schema, split and prompt are V1's. The ten training sentences with more than three codes stay as in
V1: nobody judged them and no run uses them.

``extractor_v2_rows.json`` is the ledger of the 132 rows: V1 and V2 side by side as labels, offsets and
sentence hashes, never a sentence, and how the span rules meet his marks. :func:`prove` holds it
against the marks and the page, row by row.

    python3 extractor_dataset_v2.py build --records <records.json> --out <dir>
    python3 extractor_dataset_v2.py ledger --records <records.json> --out <rows.json>
    python3 extractor_dataset_v2.py verify --records <records.json> --data <dir>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import extractor_dataset as ds
import extractor_metrics as em
import extractor_rules_v2 as rules

HERE = Path(__file__).resolve().parent
HAND_CHECK_PAGE = (
    HERE.parents[1] / "docs" / "evidence" / "2026-12-20-z3-label-hand-check.md"
)
MARKS_FILE = HERE / "extractor_v2_marks.json"
MARKS_SHA256 = "619af6384449ffe2d6e49cc31f54c90b9c1e176ef69b5c57a948395f101a5c73"
LEDGER_FILE = HERE / "extractor_v2_rows.json"
CUTS = {"2022-01-01/p4/n24": 116}  # the sentence goes on at "2.3." (his remark, row 22)
FIRST_DAY, SECOND_DAY = "2026-12-20", "2026-12-22/23"
CONFIRMED, CORRECTED, DISCARDED = "bestaetigt", "korrigiert", "verworfen"
SAME_REASON = "am_20_12_geprueft"
NO_REASON = "kein"
FIRST_CHARS = 100

_ROW = re.compile(
    r"^### \d+\. Sheet row (\d+): position (\d{4}\.\d{2}), edition ([\d-]+)$", re.M
)
_SENTENCE_ID = re.compile(r"^\| Role, family, sentence \| .*`([^`]+/p\d+/n\d+)`", re.M)
_PAGE_SPAN = {
    "beleg": re.compile(r"^\| Evidence span \(rule E\), characters (\d+)-(\d+) \|", re.M),
    "begruendung": re.compile(
        r"^\| Reason span \(rule R\), characters (\d+)-(\d+) \|", re.M
    ),
}
_NOTE_SPAN = {
    "beleg": re.compile(r"Evidence span `\[(\d+), (\d+)\)`"),
    "begruendung": re.compile(r"Reason span `\[(\d+), (\d+)\)`"),
}

Span = tuple[int, int]
Key = tuple[str, str]  # sentence ID and position


class MarksMismatch(RuntimeError):
    """The marks contradict themselves or the rows of V1: no V2 is built."""


@dataclass(frozen=True)
class Judged:
    """One row Erhan judged on 2026-12-20, as the hand-check page records it."""

    zeile: int
    sentence_id: str
    position: str
    sentence: str
    changed: bool
    verdict: str
    beleg: Span | None
    begruendung: Span | None


@dataclass(frozen=True)
class Judgement:
    """What Erhan decided for one row. ``art`` is None where V1's label stands."""

    zeile: int
    day: str
    verdict: str
    changed: bool
    beleg: Span | None
    begruendung: Span | None
    art: tuple[str, ...] | None = None
    tp_alt: str | None = None
    tp_neu: str | None = None
    reason_taken_back: bool = False


def read_hand_check(page: Path = HAND_CHECK_PAGE) -> list[Judged]:
    """The 28 rows of the hand-check page with the span of the rule or, in a correction, his."""

    text = Path(page).read_text(encoding="utf-8").split("\n## Result\n", maxsplit=1)[0]
    heads = list(_ROW.finditer(text))
    ends = [h.start() for h in heads[1:]] + [len(text)]
    return [
        _judged(h, text[h.end() : end]) for h, end in zip(heads, ends, strict=True)
    ]


def load_marks(path: Path = MARKS_FILE) -> dict:
    """The marks of 22 and 23 December 2026, refused unless the file is the pinned one."""

    digest = ds.sha256_file(path)
    if digest != MARKS_SHA256:
        raise MarksMismatch(f"{path} has SHA-256 {digest}, pinned is {MARKS_SHA256}")
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_ledger(path: Path = LEDGER_FILE) -> dict:
    """The committed ledger of the 132 rows."""

    return json.loads(Path(path).read_text(encoding="utf-8"))


def own_records(records: Sequence[dict], guard: ds.RoleGuard) -> list[dict]:
    """The records of train and dev sentences; no other sentence is read after this."""

    return [r for r in records if guard.role(r["sentence_id"]) in ds.DATASET_ROLES]


def gold_of(item: dict) -> list[ce.ChangeRecord]:
    """An item's gold entries as records."""

    return [ce.ChangeRecord.from_json(g) for g in item["gold"]]


def judgements(
    items: Sequence[dict], hand_check: Sequence[Judged], marks: dict
) -> dict[Key, Judgement]:
    """One judgement per row of the check sheet; refused when anything does not fit V1."""

    facts = _row_facts(items)
    sentences = {f["satz_id"]: f.pop("satz") for f in facts}
    for judged in hand_check:
        if sentences.get(judged.sentence_id) != judged.sentence:
            raise MarksMismatch(f"row {judged.zeile}: another sentence than V1's")
    out = _judgements(facts, hand_check, marks)
    for (sentence_id, _), j in out.items():
        for value in (j.tp_alt, j.tp_neu):
            if value is not None and not ce.is_stated(value, sentences[sentence_id]):
                raise MarksMismatch(f"row {j.zeile}: {value} is not in the sentence")
        for span in (j.beleg, j.begruendung):
            if span and ds._trim(sentences[sentence_id], *span) != span:
                raise MarksMismatch(f"row {j.zeile}: a span ends in a space")
    return out


def build_items(
    items: Sequence[dict],
    records: Sequence[dict],
    judged: Mapping[Key, Judgement],
    cuts: Mapping[str, int] = CUTS,
) -> list[dict]:
    """V1's items with every judgement applied; the items no run uses stay as they are."""

    rows = {(r["sentence_id"], r["code"]): r for r in records}
    built = [
        _apply(i, rows, judged, cuts.get(i["sentence_id"], 0))
        if ds.used_label(i)
        else i
        for i in items
    ]
    return [i for i in built if i is not None]


def rule_agreement(
    items: Sequence[dict], judged: Mapping[Key, Judgement]
) -> dict[int, dict]:
    """Per change he confirmed on 22 and 23 December: V1's rules, the corrected rules and the two
    controls (whole sentence, first 100 characters) against his spans, in V1's offsets.

    ``begruendung`` is None where he took the reason back; its ``f1`` is None where he marked no reason.
    """

    out = {}
    for item in items:
        sentence = item["sentence"]
        controls = {
            "ganzer_satz": (0, len(sentence)),
            "erste_100": (0, min(FIRST_CHARS, len(sentence))),
        }
        for code in item["codes"]:
            j = judged.get((item["sentence_id"], code))
            if (
                j is None
                or j.day != SECOND_DAY
                or j.verdict != CONFIRMED
                or not j.changed
            ):
                continue
            evidence = {
                "regel_v1": ds.evidence_span(sentence, code),
                "regel_neu": rules.evidence_span(sentence, code),
            }
            reason = {
                "regel_v1": ds.reason_span(sentence),
                "regel_neu": rules.reason_span(sentence),
            }
            out[j.zeile] = {
                "beleg": _against(sentence, j.beleg, evidence | controls),
                "begruendung": None
                if j.reason_taken_back
                else _against(sentence, j.begruendung, reason | controls),
            }
    return out


def ledger(
    items: Sequence[dict],
    built: Sequence[dict],
    judged: Mapping[Key, Judgement],
    cuts: Mapping[str, int] = CUTS,
) -> dict:
    """The 132 rows in V1 and V2 and the sizes of both, without any sentence text."""

    new = {i["sentence_id"]: i for i in built}
    changed_items = _changed_items(items, new, cuts)
    agreement = rule_agreement(items, judged)
    rows = []
    for facts in _row_facts(items):
        del facts["satz"]
        key = (facts["satz_id"], facts["position"])
        j = judged[key]
        item = new.get(key[0])
        rows.append(
            facts
            | {
                "tag": j.day,
                "urteil": j.verdict,
                "v2": _label(item, key[1])
                if item is not None and key[1] in item["codes"]
                else None,
                "versatz": cuts.get(key[0], 0),
                "regeln": agreement.get(j.zeile),
            }
        )
    same_text = [
        i
        for i in items
        if _primary_train(i)
        and i["sentence_id"] in new
        and new[i["sentence_id"]]["sentence"] == i["sentence"]
    ]
    return {
        "format": "tarifhub-z3-v2-rows/1",
        "umfang": {"v1": _sizes(items), "v2": _sizes(built)},
        "saetze": changed_items
        | {
            "gleicher_text_train_primaer": len(same_text),
            "nicht_beurteilt": [
                i["sentence_id"] for i in items if not ds.used_label(i)
            ],
        },
        "zeilen": rows,
    }


def prove(given: dict, hand_check: Sequence[Judged], marks: dict) -> dict:
    """V2 differs from V1 only where he judged: every row is rebuilt from V1's values and his
    judgement and must equal V2's. Returns counts; raises :class:`MarksMismatch` otherwise."""

    rows = given["zeilen"]
    judged = _judgements(rows, hand_check, marks)
    changed: Counter = Counter()
    verdicts: dict[str, Counter] = {FIRST_DAY: Counter(), SECOND_DAY: Counter()}
    outside_spans = 0
    for r in rows:
        j = judged[(r["satz_id"], r["position"])]
        verdicts[j.day][j.verdict] += 1
        expected = _expected(r, j)
        if r["v2"] != expected or (r["tag"], r["urteil"]) != (j.day, j.verdict):
            raise MarksMismatch(f"row {r['zeile']}: V2 is not V1 plus the judgement")
        if expected is None:
            continue
        back = _moved(expected, -r["versatz"])
        fields = [f for f in expected if back[f] != r["v1"][f]]
        changed.update(fields)
        if r["rolle"] == "dev" and set(fields) - {"beleg", "begruendung"}:
            outside_spans += 1
    return {
        "zeilen": len(rows),
        "urteile": {d: dict(sorted(c.items())) for d, c in verdicts.items()},
        "geaenderte_felder": dict(sorted(changed.items())),
        "label_korrigiert": sorted(
            j.zeile for j in judged.values() if j.art is not None
        ),
        "verworfen": sorted(
            j.zeile for j in judged.values() if j.verdict == DISCARDED
        ),
        "dev_ausser_spannen": outside_spans,
    }


def write_dataset(
    built: Sequence[dict], records: Sequence[dict], guard: ds.RoleGuard, out_dir: Path
) -> dict[str, str]:
    """Write ``train.jsonl``, ``dev.jsonl`` and ``counts.json`` in V1's format; return the SHA-256."""

    files = _files(built, records, guard)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (out_dir / name).write_bytes(data)
    return {n: hashlib.sha256(d).hexdigest() for n, d in sorted(files.items())}


def main(argv: list[str] | None = None) -> int:
    """CLI: ``build`` writes V2, ``ledger`` the rows without sentences, ``verify`` repeats both."""

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["build", "ledger", "verify"])
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--out", type=Path, help="folder (build) or file (ledger)")
    parser.add_argument("--data", type=Path, help="a V2 folder to verify")
    args = parser.parse_args(argv)
    guard = ds.RoleGuard(ds.load_split())
    records = own_records(ds.load_records(args.records), guard)
    items = ds.build_items(records, guard, ds.DATASET_ROLES)
    hand_check, marks = read_hand_check(), load_marks()
    judged = judgements(items, hand_check, marks)
    built = build_items(items, records, judged)
    if args.command == "build":
        print(json.dumps(write_dataset(built, records, guard, args.out), indent=1))
        return 0
    rows = ledger(items, built, judged)
    if args.command == "ledger":
        args.out.write_bytes(_json(rows))
        print(f"{args.out}: {ds.sha256_file(args.out)}")
        return 0
    if _json(rows) != LEDGER_FILE.read_bytes():
        raise MarksMismatch("the committed ledger is not the one of these records")
    for name, data in _files(built, records, guard).items():
        if (args.data / name).read_bytes() != data:
            raise MarksMismatch(f"{name} is not V2")
    print(json.dumps(prove(rows, hand_check, marks), ensure_ascii=False, indent=1))
    return 0


def _judged(head: re.Match, block: str) -> Judged:
    changed = "| Label | `Aenderung` |" in block
    note = block.split("\nNote:", maxsplit=1)[1]
    spans = {}
    for field in ("beleg", "begruendung"):
        match = _NOTE_SPAN[field].search(note) or _PAGE_SPAN[field].search(block)
        spans[field] = (int(match[1]), int(match[2])) if match else None
    return Judged(
        zeile=int(head[1]),
        sentence_id=_SENTENCE_ID.search(block)[1],
        position=head[2],
        sentence=ce.normalize(re.search(r"^> (.*)$", block, re.M)[1]),
        changed=changed,
        verdict=re.search(r"^Verdict .*: (\w+)$", block, re.M)[1],
        **spans,
    )


def _files(
    built: Sequence[dict], records: Sequence[dict], guard: ds.RoleGuard
) -> dict[str, bytes]:
    for sentence in (*built, *records):
        guard.require(sentence["sentence_id"], ds.DATASET_ROLES)
    files = {
        f"{role}.jsonl": ds.render_jsonl(i for i in built if i["role"] == role)
        for role in ds.DATASET_ROLES
    }
    return files | {"counts.json": _json(ds.counts(built, records, guard))}


def _row_facts(items: Sequence[dict]) -> list[dict]:
    """V1's rows in the order and with the numbers of the check sheet."""

    used = {i["sentence_id"]: i for i in items if ds.used_label(i)}
    out = []
    for r in ds.check_sheet_rows(list(used.values())):
        item = used[r["satz_id"]]
        out.append(
            {
                "zeile": int(r["zeile"]),
                "satz_id": r["satz_id"],
                "satz": item["sentence"],
                "satz_sha256": hashlib.sha256(item["sentence"].encode()).hexdigest(),
                "satz_laenge": len(item["sentence"]),
                "rolle": item["role"],
                "familie": item["family_id"],
                "primaer": item["primary"],
                "position": r["position"],
                "v1": _label(item, r["position"]),
            }
        )
    return out


def _label(item: dict, code: str) -> dict:
    gold = next((g for g in item["gold"] if g["position"] == code), None)
    fields = ("art", "gueltig_ab", "tp_alt", "tp_neu", "beleg", "begruendung")
    return {"geaendert": gold is not None} | {
        f: gold[f] if gold is not None else None for f in fields
    }


def _judgements(
    rows: Sequence[dict], hand_check: Sequence[Judged], marks: dict
) -> dict[Key, Judgement]:
    by_row = {r["zeile"]: r for r in rows}
    given = [j.zeile for j in hand_check] + [m["zeile"] for m in marks["marken"]]
    if sorted(given) != sorted(by_row):
        odd = sorted(set(given) ^ set(by_row)) or sorted(
            z for z, n in Counter(given).items() if n > 1
        )
        raise MarksMismatch(f"rows judged twice, never or unknown: {odd}")
    addendum = {n["zeile"]: n for n in marks["nachtrag"]}
    out: dict[Key, Judgement] = {}
    for judged in hand_check:
        out[_key(by_row[judged.zeile], judged)] = _first_day(
            by_row[judged.zeile], judged
        )
    reasons = {}
    for judged in hand_check:
        if judged.changed:
            reasons.setdefault(judged.sentence_id, set()).add(judged.begruendung)
    for mark in marks["marken"]:
        row = by_row[mark["zeile"]]
        out[_marked_key(row, mark)] = _second_day(
            row, mark, addendum.pop(mark["zeile"], None), reasons
        )
    if addendum:
        raise MarksMismatch(f"addendum without a mark: rows {sorted(addendum)}")
    _one_reason_per_sentence(out)
    return out


def _key(row: dict, judged: Judged) -> Key:
    if (row["satz_id"], row["position"]) != (judged.sentence_id, judged.position):
        raise MarksMismatch(f"row {judged.zeile}: another sentence or position")
    return row["satz_id"], row["position"]


def _marked_key(row: dict, mark: dict) -> Key:
    for field in ("satz_id", "satz_sha256", "position"):
        if row[field] != mark[field]:
            raise MarksMismatch(f"row {mark['zeile']}: {field} differs from V1")
    return row["satz_id"], row["position"]


def _first_day(row: dict, judged: Judged) -> Judgement:
    if judged.changed != row["v1"]["geaendert"]:
        raise MarksMismatch(f"row {judged.zeile}: the label differs from V1")
    if judged.verdict == "richtig" and (
        _pair(row["v1"]["beleg"]) != judged.beleg
        or _pair(row["v1"]["begruendung"]) != judged.begruendung
    ):
        raise MarksMismatch(f"row {judged.zeile}: confirmed spans differ from V1")
    return Judgement(
        zeile=judged.zeile,
        day=FIRST_DAY,
        verdict=CONFIRMED if judged.verdict == "richtig" else CORRECTED,
        changed=judged.changed,
        beleg=_checked(judged.beleg, row),
        begruendung=_checked(judged.begruendung, row),
    )


def _second_day(
    row: dict, mark: dict, extra: dict | None, reasons: Mapping[str, set]
) -> Judgement:
    zeile = mark["zeile"]
    if mark["geaendert"] != row["v1"]["geaendert"]:
        raise MarksMismatch(f"row {zeile}: the sheet's label differs from V1")
    if extra is not None:
        _marked_key(row, extra)
    corrected = mark["urteil"] == "angaben_falsch"
    if corrected != (extra is not None and extra["typ"] == "korrektur"):
        raise MarksMismatch(f"row {zeile}: correction and addendum do not match")
    base = Judgement(zeile, SECOND_DAY, CONFIRMED, mark["geaendert"], None, None)
    marked = mark["geaendert"] and mark["urteil"] == "angaben_stimmen"
    if not marked and (mark["beleg"] is not None or mark["grund"] is not None):
        raise MarksMismatch(f"row {zeile}: spans on a row that has none")
    if mark["urteil"] == "verwerfen":
        return replace(base, verdict=DISCARDED)
    if corrected:
        if mark["geaendert"] or not (extra["stimmt"] and extra["geaendert"]):
            raise MarksMismatch(f"row {zeile}: the correction is not settled")
        return replace(
            base,
            verdict=CORRECTED,
            changed=True,
            art=tuple(a for a in ce.ARTEN if a in extra["art"]),
            tp_alt=extra["tp_alt"],
            tp_neu=extra["tp_neu"],
            beleg=_checked(extra["beleg"], row, required=True),
            begruendung=_reason(extra["grund"], row, reasons),
        )
    if not marked:
        return base
    taken_back = extra is not None
    if taken_back and (
        extra["typ"] != "grund"
        or extra["grund_gilt_dieser_aenderung"]
        or not isinstance(mark["grund"], list)
    ):
        raise MarksMismatch(f"row {zeile}: the addendum on the reason does not fit")
    reason = _reason(mark["grund"], row, reasons)
    return replace(
        base,
        beleg=_checked(mark["beleg"], row, required=True),
        begruendung=None if taken_back else reason,
        reason_taken_back=taken_back,
    )


def _reason(value: object, row: dict, reasons: Mapping[str, set]) -> Span | None:
    if value == NO_REASON:
        return None
    if value == SAME_REASON:
        known = reasons.get(row["satz_id"], set())
        if len(known) != 1:
            raise MarksMismatch(f"row {row['zeile']}: no single reason of {FIRST_DAY}")
        return next(iter(known))
    return _checked(value, row, required=True)


def _checked(value: object, row: dict, *, required: bool = False) -> Span | None:
    if value is None and not required:
        return None
    if (
        not isinstance(value, (list, tuple))
        or len(value) != 2
        or not all(type(v) is int for v in value)
        or not 0 <= value[0] < value[1] <= row["satz_laenge"]
    ):
        raise MarksMismatch(f"row {row['zeile']}: {value} is no span of the sentence")
    return value[0], value[1]


def _one_reason_per_sentence(judged: Mapping[Key, Judgement]) -> None:
    reasons: dict[str, set] = {}
    for (sentence_id, _), j in judged.items():
        if j.changed and j.verdict != DISCARDED:
            reasons.setdefault(sentence_id, set()).add(j.begruendung)
    odd = sorted(s for s, found in reasons.items() if len(found) > 1)
    if odd:
        raise MarksMismatch(f"two reasons in one sentence: {odd}")


def _apply(
    item: dict, rows: Mapping[Key, dict], judged: Mapping[Key, Judgement], cut: int
) -> dict | None:
    sentence_id = item["sentence_id"]
    mine = {c: judged[(sentence_id, c)] for c in item["codes"]}
    kept = [c for c in item["codes"] if mine[c].verdict != DISCARDED]
    if not kept:
        return None
    dropped = [mine[c].zeile for c in item["codes"] if c not in kept]
    if bool(dropped) != bool(cut):
        raise MarksMismatch(f"rows {dropped}: a sentence cut and its rows do not match")
    sentence = item["sentence"][cut:]
    written = {c for c, _, _ in ce.mentions(sentence)}
    if cut and written != set(kept):
        raise MarksMismatch(f"rows {dropped}: the cut part names other positions")
    old = {g.position: g for g in gold_of(item)}
    records = [
        _record(c, item["edition"], old.get(c), mine[c], cut)
        for c in kept
        if mine[c].changed
    ]
    records.sort(key=lambda r: (r.beleg[0], r.position))  # V1's order rule
    return item | {
        "sentence": sentence,
        "codes": kept,
        "codes_in_sentence": len(written) if cut else item["codes_in_sentence"],
        "negative": not records,
        "gold": [r.to_json() for r in records],
        "provenance": [
            _provenance(r, rows[(sentence_id, r.position)], mine[r.position], sentence)
            for r in records
        ],
        "target": ce.target_json(records),
    }


def _record(
    code: str, edition: str, old: ce.ChangeRecord | None, j: Judgement, cut: int
) -> ce.ChangeRecord:
    beleg, reason = _shift(j.beleg, -cut), _shift(j.begruendung, -cut)
    if beleg[0] < 0 or (reason is not None and reason[0] < 0):
        raise MarksMismatch(f"row {j.zeile}: a span starts before the cut")
    if j.art is None:
        return replace(old, beleg=beleg, begruendung=reason)
    return ce.ChangeRecord(
        code, j.art, edition, j.tp_alt, j.tp_neu, beleg=beleg, begruendung=reason
    )


def _provenance(
    record: ce.ChangeRecord, row: dict, j: Judgement, sentence: str
) -> dict:
    """V1's provenance with his judgement as the source of what he judged."""

    hand = f"Erhan, {j.day}"
    labels = row["labels"]
    if j.art is not None:
        kinds = {v: k for k, v in ds._ART.items()}
        labels = [[kinds.get(a, "text_other"), j.tp_alt, j.tp_neu] for a in j.art]
    source = ds.provenance(record, row | {"sentence": sentence, "labels": labels})
    if j.art is not None:
        source["art"] = hand
    return source | {"beleg": hand, "begruendung": hand}


def _expected(row: dict, j: Judgement) -> dict | None:
    """The label V2 must hold for a row: V1's with his judgement, in the offsets of V2."""

    if j.verdict == DISCARDED:
        return None
    if not j.changed:
        return row["v1"]
    label = row["v1"] | {"beleg": _list(j.beleg), "begruendung": _list(j.begruendung)}
    if j.art is not None:
        label |= {"geaendert": True, "art": list(j.art)}
        label |= {"tp_alt": j.tp_alt, "tp_neu": j.tp_neu}
        label |= {"gueltig_ab": row["satz_id"][:10]}  # the edition, as in V1
    return _moved(label, row["versatz"])


def _moved(label: dict, offset: int) -> dict:
    return label | {
        f: _list(_shift(label[f], -offset)) for f in ("beleg", "begruendung")
    }


def _changed_items(
    items: Sequence[dict], new: Mapping[str, dict], cuts: Mapping[str, int]
) -> dict:
    """Which keys of the items differ; refused when one differs that no judgement touches."""

    touched = {"gold", "provenance", "target", "negative"}
    text = {"sentence", "codes", "codes_in_sentence"}
    gone, equal = [], 0
    for item in items:
        other = new.get(item["sentence_id"])
        if other is None:
            gone.append(item["sentence_id"])
            continue
        differ = {k for k in item.keys() | other.keys() if item[k] != other[k]}
        allowed = touched | (text if item["sentence_id"] in cuts else set())
        if not ds.used_label(item):
            allowed = set()
        if differ - allowed:
            raise MarksMismatch(f"{item['sentence_id']}: {sorted(differ - allowed)}")
        equal += not differ
    return {
        "v1": len(items),
        "v2": len(new),
        "unveraendert": equal,
        "entfernt": gone,
        "geschnitten_ab_zeichen": dict(cuts),
    }


def _sizes(items: Sequence[dict]) -> dict:
    parts = {
        "train": [i for i in items if _primary_train(i)],
        "train_aufzaehlungen": [
            i for i in items if i["role"] == "train" and not i["primary"]
        ],
        "dev": [i for i in items if i["role"] == "dev"],
        "dev_primaer": [i for i in items if i["role"] == "dev" and i["primary"]],
    }
    return {
        name: {
            "saetze": len(members),
            "ohne_aenderung": sum(i["negative"] for i in members),
            "eintraege": sum(len(i["gold"]) for i in members),
            "mit_grund": sum(
                g["begruendung"] is not None for i in members for g in i["gold"]
            ),
        }
        for name, members in parts.items()
    }


def _against(
    sentence: str, his: Span | None, spans: Mapping[str, Span | None]
) -> dict:
    """Spans against his: ``f1`` is the token F1 of the frozen metrics, None without a span of his."""

    def f1(span: Span | None) -> float | None:
        if his is None:
            return None
        if span is None:
            return 0.0
        return em.token_f1(sentence[slice(*span)], sentence[slice(*his)])

    return {"seine": _list(his)} | {
        name: {"span": _list(span), "f1": f1(span)} for name, span in spans.items()
    }


def _primary_train(item: dict) -> bool:
    return item["role"] == "train" and item["primary"]


def _shift(span: Sequence[int] | None, by: int) -> Span | None:
    return None if span is None else (span[0] + by, span[1] + by)


def _list(span: Sequence[int] | None) -> list[int] | None:
    return None if span is None else list(span)


def _pair(span: Sequence[int] | None) -> Span | None:
    return None if span is None else (span[0], span[1])


def _json(data: dict) -> bytes:
    text = json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True)
    return (text + "\n").encode("utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
