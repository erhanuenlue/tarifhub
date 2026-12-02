"""Z3 training and development data from the probe records and the frozen split.

Reads the probe records of 1 December 2026 (``finetune-probe/derived/records.json``: public BAG
commentaries 2021 to 2026, one row per sentence and named code, labels from the workbook diff;
SHA-256 ``RECORDS_SHA256``) and the frozen split (``split/split.json``, SHA-256 ``SPLIT_SHA256``).
Writes one JSONL file per role, train and dev, never test: :class:`RoleGuard` rejects any sentence
whose family has another role, so a test-family or 2026 sentence cannot reach a file, a training
run or an inference run. Records dated after 2026 are refused outright (the sealed 2027 slot).

Gold rules (spec of 1 December 2026, rules 1 to 8; rules 1 to 3 and 8 ran in the probe that
produced the labels):

* A sentence with a label the probe marked inseparable (two amendment documents in one list
  pair) is dropped and counted. A named code without labels is a negative: the extractor must
  not return it.
* ``art`` (rule 4) comes from the diff: ``tarif`` for a TP change, ``neu`` and ``gestrichen`` for a new or
  removed position, ``text`` for any text column. It is what changed in the list, whether or not
  the sentence says so; ``provenance`` records per kind whether the sentence carries a cue word.
* ``tp_alt``/``tp_neu`` (rule 5) carry the diff value only when the sentence writes that number
  as a token (:func:`change_extractor.is_stated`); otherwise null, marked "nur im Diff".
* ``gueltig_ab`` (rule 6) is the edition date, an input-supplied field.
* ``beleg`` (rule 7, rule E here): the clause around the code's mention. Clauses end at a comma,
  semicolon or colon outside quotes and parentheses; a clause ending in a colon (a heading) runs
  on through the next. With several mentions, the first clause with a change word wins, else
  the first mention.
* ``begruendung`` (rule R): the clause holding the sentence's first reason cue (a causal
  connective such as da, weil, um ... zu, aufgrund, or a predicate such as veraltet), else null.
  Consequence words (daher, deshalb, somit) point to a reason elsewhere and are no cue.

Rules E and R are deterministic silver spans for training and development, to be checked by
hand on a sample (:func:`check_sheet_rows`); they are not hand spans.

    python3 extractor_dataset.py build --records <records.json> --out <dir>
    python3 extractor_dataset.py check-sheet --records <records.json> --out <file.csv>
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce

HERE = Path(__file__).resolve().parent
SPLIT_DIR = HERE / "split"
SPLIT_SHA256 = "01c8f767473fe89994a57cd65c19ab1fe2d69d378b11b4cf52d17f3fc8fa1e7c"
RECORDS_SHA256 = "f7055d0197e08eb13509485bdc8f35d875baa55cde996da927e4f64dadd794df"
DATASET_ROLES = ("train", "dev")
LAST_YEAR = 2026  # anything later belongs to the sealed 2027 slot
PRIMARY_MAX_CODES = 3
CHECK_SAMPLE_SHARE = 0.20
CHECK_SEED = "tarifhub-z3-check-v1"

_ART = {"tp_change": "tarif", "new_position": "neu", "removed_position": "gestrichen"}
_QUOTES = {"«": "»", "„": "“", "(": ")", '"': '"'}
_BOUNDARY = ",;:"
_CHANGE_WORD = re.compile(
    r"\b(?:aufgenommen|aufzunehmen|Aufnahme|gestrichen|Streichung|streichen|geändert|Änderung(?:en)?"
    r"|angepasst|Anpassung(?:en)?|erhöht|gesenkt|reduziert|verlängert|Verlängerung|ersetzt"
    r"|befristet|beibehalten|erweitert|eingeschränkt|aufgehoben|neu)\b",
    re.IGNORECASE,
)
_REASON_CUE = re.compile(
    r"\b(?:da|weil|denn|zumal|aufgrund|wegen|infolge|angesichts|damit|basierend auf"
    r"|auf der grundlage|veraltet|obsolet|im widerspruch"
    r"|nicht mehr (?:sinnvoll|zeitgemäss|notwendig|nötig|angezeigt))\b"
    r"|\bum\b(?!\s+\d)(?=[^,;:]*\bzu\b)",
    re.IGNORECASE,
)
_KIND_CUE = {
    "neu": re.compile(
        r"\b(?:neue?[nrs]?|aufgenommen|aufzunehmen|Aufnahme|Pflichtleistung)\b",
        re.IGNORECASE,
    ),
    "gestrichen": re.compile(
        r"\b(?:gestrichen|Streichung|streichen|aufgehoben)\b", re.IGNORECASE
    ),
    "text": re.compile(
        r"\b(?:Limitation(?:en)?|Leistungslimitation(?:en)?|Bezeichnung(?:en)?|Evaluation"
        r"|befristet|Befristung|verlängert|Verlängerung|Bemerkung(?:en)?|Anwendung(?:en)?"
        r"|Probenmaterial|Analysentechnik|Kumulierbarkeit)\b",
        re.IGNORECASE,
    ),
}


class SplitMismatch(RuntimeError):
    """The split file is not the frozen one: no training or evaluation on it."""


class RecordsMismatch(RuntimeError):
    """The records file is not the pinned probe output."""


class RoleRefused(RuntimeError):
    """A sentence or role that the caller may not use."""


class SealedRecord(RuntimeError):
    """A record dated after 2026: the sealed 2027 material is never read here."""


def sha256_file(path: Path) -> str:
    """SHA-256 of a file's bytes."""

    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_split(split_dir: Path = SPLIT_DIR) -> dict:
    """The frozen split, refused unless ``split.json`` hashes to ``SPLIT_SHA256``."""

    path = Path(split_dir) / "split.json"
    digest = sha256_file(path)
    if digest != SPLIT_SHA256:
        raise SplitMismatch(
            f"{path} has SHA-256 {digest}, the frozen split is {SPLIT_SHA256}"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def load_records(path: Path) -> list[dict]:
    """The probe records, refused unless the file hashes to ``RECORDS_SHA256``."""

    digest = sha256_file(path)
    if digest != RECORDS_SHA256:
        raise RecordsMismatch(
            f"{path} has SHA-256 {digest}, the pinned records are {RECORDS_SHA256}"
        )
    return json.loads(Path(path).read_text(encoding="utf-8"))


class RoleGuard:
    """Sentence ID to family and role, from the frozen split; the one gate every step uses."""

    def __init__(self, split: dict) -> None:
        self._family: dict[str, str] = {}
        self._role: dict[str, str] = {}
        for family in split["families"]:
            for sentence_id in family["sentence_ids"]:
                self._family[sentence_id] = family["family_id"]
                self._role[sentence_id] = family["role"]

    def family(self, sentence_id: str) -> str | None:
        """The family of a sentence, or None for a sentence outside the split."""

        return self._family.get(sentence_id)

    def role(self, sentence_id: str) -> str:
        """The split role of a sentence; ``unassigned`` outside the split."""

        return self._role.get(sentence_id, "unassigned")

    def require(self, sentence_id: str, allowed: Iterable[str]) -> str:
        """The family of a sentence whose role is in ``allowed``; otherwise :class:`RoleRefused`."""

        role = self.role(sentence_id)
        if role not in set(allowed):
            raise RoleRefused(
                f"{sentence_id} has role {role}, allowed are {sorted(allowed)}"
            )
        return self._family[sentence_id]


def art_of(kind: str) -> str:
    """The contract's kind for a diff label kind (every text column is ``text``)."""

    return _ART.get(kind, "text")


def evidence_span(sentence: str, code: str) -> tuple[int, int]:
    """Rule E: the clause around the mention of ``code``."""

    bounds = _boundaries(sentence)
    clauses = [
        _clause(sentence, bounds, start)
        for c, start, _ in ce.mentions(sentence)
        if c == code
    ]
    if not clauses:
        return _trim(sentence, 0, len(sentence))
    return next(
        (c for c in clauses if _CHANGE_WORD.search(sentence[c[0] : c[1]])), clauses[0]
    )


def reason_span(sentence: str) -> tuple[int, int] | None:
    """Rule R: the clause of the first reason cue, or None."""

    cue = _REASON_CUE.search(sentence)
    if cue is None:
        return None
    bounds = _boundaries(sentence)
    start = max((b + 1 for b in bounds if b < cue.start()), default=0)
    end = min((b for b in bounds if b >= cue.start()), default=len(sentence))
    return _trim(sentence, start, end)


def gold_records(rows: Sequence[dict]) -> list[ce.ChangeRecord] | None:
    """The gold records of one sentence's rows, or None when a label is inseparable."""

    if any(len(label) != 3 for r in rows for label in r["labels"]):
        return None
    sentence = rows[0]["sentence"]
    edition = rows[0]["source"][:10]
    reason = reason_span(sentence)
    records = []
    for r in rows:
        if not r["labels"]:
            continue
        old, new = _tp_values(r["labels"])
        records.append(
            ce.ChangeRecord(
                position=r["code"],
                art=tuple(
                    a for a in ce.ARTEN if a in {art_of(k) for k, _, _ in r["labels"]}
                ),
                gueltig_ab=edition,
                tp_alt=old if ce.is_stated(old, sentence) else None,
                tp_neu=new if ce.is_stated(new, sentence) else None,
                beleg=evidence_span(sentence, r["code"]),
                begruendung=reason,
            )
        )
    return sorted(records, key=lambda rec: (rec.beleg[0], rec.position))


def provenance(record: ce.ChangeRecord, row: dict) -> dict:
    """Where each gold field comes from: the diff, the edition, the sentence or a rule."""

    sentence = row["sentence"]
    old, new = _tp_values(row["labels"])
    clause = sentence[record.beleg[0] : record.beleg[1]]
    cued = {}
    for art in record.art:
        if art == "tarif":
            cued[art] = record.tp_alt is not None or record.tp_neu is not None
        else:
            cued[art] = bool(
                _KIND_CUE[art].search(clause) or _KIND_CUE[art].search(sentence)
            )
    return {
        "art": "Diff",
        "art_im_satz": cued,
        "gueltig_ab": "Fassung",
        "tp_alt": _tp_source(old, record.tp_alt),
        "tp_neu": _tp_source(new, record.tp_neu),
        "beleg": "Regel E",
        "begruendung": "Regel R",
    }


def build_items(
    records: Sequence[dict],
    guard: RoleGuard,
    roles: Sequence[str],
    *,
    frozen_test: bool = False,
) -> list[dict]:
    """One item per sentence of the requested roles, sorted by sentence ID.

    Only train and dev may be requested; ``frozen_test`` admits ``test`` and is used by the frozen
    test evaluation alone.
    """

    allowed = set(DATASET_ROLES) | ({"test"} if frozen_test else set())
    if not set(roles) <= allowed:
        raise RoleRefused(
            f"roles {sorted(roles)} requested, this caller may use {sorted(allowed)}"
        )
    _refuse_sealed(records)
    by_sentence: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        if guard.role(r["sentence_id"]) in roles:
            by_sentence[r["sentence_id"]].append(r)
    items = []
    for sentence_id in sorted(by_sentence):
        family = guard.require(sentence_id, roles)
        rows = sorted(by_sentence[sentence_id], key=lambda r: r["code"])
        gold = gold_records(rows)
        if gold is None:
            continue
        rows_by_code = {r["code"]: r for r in rows}
        sentence = rows[0]["sentence"]
        first = {}
        for code, start, _ in ce.mentions(sentence):
            first.setdefault(code, start)
        items.append(
            {
                "sentence_id": sentence_id,
                "family_id": family,
                "role": guard.role(sentence_id),
                "group": f"{family}|{rows[0]['source'][:4]}",
                "edition": rows[0]["source"][:10],
                "source": rows[0]["source"],
                "pair": rows[0]["pair"],
                "page": rows[0]["page"],
                "section": rows[0]["section"],
                "sentence": sentence,
                "codes": sorted(
                    rows_by_code, key=lambda c: (first.get(c, len(sentence)), c)
                ),
                "codes_in_sentence": rows[0]["codes_in_sentence"],
                "primary": rows[0]["codes_in_sentence"] <= PRIMARY_MAX_CODES,
                "negative": not gold,
                "gold": [g.to_json() for g in gold],
                "provenance": [provenance(g, rows_by_code[g.position]) for g in gold],
                "target": ce.target_json(gold),
            }
        )
    return items


def counts(items: Sequence[dict], records: Sequence[dict], guard: RoleGuard) -> dict:
    """Counts per role, with independent groups (family x year) and per-kind support."""

    dropped: Counter = Counter()
    by_sentence: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        by_sentence[r["sentence_id"]].append(r)
    for sentence_id, rows in by_sentence.items():
        if gold_records(rows) is None:
            dropped[guard.role(sentence_id)] += 1
    out = {}
    for role in sorted({i["role"] for i in items}):
        mine = [i for i in items if i["role"] == role]
        out[role] = _role_counts(mine) | {
            "inseparable_sentences": dropped[role],
            "primary": _role_counts([i for i in mine if i["primary"]]),
            "enumerations": _role_counts([i for i in mine if not i["primary"]]),
        }
    return out


def render_jsonl(items: Iterable[dict]) -> bytes:
    """Items as UTF-8 JSONL with sorted keys: the same items give the same bytes."""

    return "".join(
        json.dumps(i, ensure_ascii=False, sort_keys=True) + "\n" for i in items
    ).encode("utf-8")


def write_dataset(
    records: Sequence[dict],
    guard: RoleGuard,
    out_dir: Path,
    roles: Sequence[str] = DATASET_ROLES,
) -> dict[str, str]:
    """Write one JSONL per role and ``counts.json``; return each file's SHA-256."""

    items = build_items(records, guard, roles)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        f"{role}.jsonl": render_jsonl(i for i in items if i["role"] == role)
        for role in roles
    }
    files["counts.json"] = (
        json.dumps(
            counts(items, records, guard), ensure_ascii=False, indent=1, sort_keys=True
        )
        + "\n"
    ).encode("utf-8")
    for name, data in files.items():
        (out_dir / name).write_bytes(data)
    return {
        name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())
    }


def used_label(item: dict) -> bool:
    """Whether Z3 uses an item's labels: train sentences with at most 3 codes (training) and
    every dev sentence (development evaluation, enumerations reported apart)."""

    return item["role"] == "dev" or (item["role"] == "train" and item["primary"])


def check_sheet_rows(items: Sequence[dict]) -> list[dict]:
    """One row per (sentence, named code) for a hand check: the label, its spans and the
    sentence; a deterministic sample by hash of at least 20 percent of the change labels and
    of the named-unchanged positions (ZB1: 20 percent of the labels); nothing marked as checked."""

    rows = []
    for item in items:
        gold = {g["position"]: g for g in item["gold"]}
        sentence = item["sentence"]
        for code in item["codes"]:
            g = gold.get(code)
            rows.append(
                {
                    "zeile": "",
                    "rolle": item["role"],
                    "zweck": "Training"
                    if item["role"] == "train"
                    else "Dev-Auswertung",
                    "familie": item["family_id"],
                    "satz_id": item["sentence_id"],
                    "fassung": item["edition"],
                    "primaer": "ja" if item["primary"] else "nein (Aufzaehlung)",
                    "position": code,
                    "label": "Aenderung" if g else "keine Aenderung",
                    "art": "+".join(g["art"]) if g else "",
                    "tp_alt": (g["tp_alt"] or "") if g else "",
                    "tp_neu": (g["tp_neu"] or "") if g else "",
                    "beleg_offsets": _offsets(g["beleg"]) if g else "",
                    "beleg_text": sentence[slice(*g["beleg"])] if g else "",
                    "begruendung_offsets": _offsets(g["begruendung"]) if g else "",
                    "begruendung_text": (
                        sentence[slice(*g["begruendung"])]
                        if g and g["begruendung"]
                        else ""
                    ),
                    "satz": sentence,
                    "stichprobe_20_prozent": "",
                    "geprueft_von": "",
                    "urteil": "",
                    "bemerkung": "",
                }
            )
    sample: set[int] = set()
    for label in (
        "Aenderung",
        "keine Aenderung",
    ):  # 20 percent of each kind of label (ZB1)
        members = [k for k, r in enumerate(rows) if r["label"] == label]
        ranked = sorted(
            members,
            key=lambda k: hashlib.sha256(
                f"{CHECK_SEED}|{rows[k]['satz_id']}|{rows[k]['position']}".encode()
            ).hexdigest(),
        )
        sample.update(ranked[: math.ceil(CHECK_SAMPLE_SHARE * len(members))])
    for k, r in enumerate(rows):
        r["zeile"] = str(k + 1)
        r["stichprobe_20_prozent"] = "ja" if k in sample else "nein"
    return rows


def render_csv(rows: Sequence[dict]) -> bytes:
    """The check sheet as UTF-8 CSV (semicolon-separated, for a spreadsheet in de-CH)."""

    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer, fieldnames=list(rows[0]), delimiter=";", lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    """CLI: ``build`` writes train/dev JSONL and counts; ``check-sheet`` writes the hand-check CSV."""

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["build", "check-sheet"])
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--split-dir", type=Path, default=SPLIT_DIR)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    guard = RoleGuard(load_split(args.split_dir))
    records = load_records(args.records)
    if args.command == "build":
        print(json.dumps(write_dataset(records, guard, args.out), indent=1))
        return 0
    used = [i for i in build_items(records, guard, DATASET_ROLES) if used_label(i)]
    data = render_csv(check_sheet_rows(used))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(data)
    print(f"{args.out}: {hashlib.sha256(data).hexdigest()}")
    return 0


def _refuse_sealed(records: Iterable[dict]) -> None:
    for r in records:
        if int(r["source"][:4]) > LAST_YEAR:
            raise SealedRecord(
                f"{r['sentence_id']} is dated after {LAST_YEAR}: sealed material"
            )


def _tp_values(labels: Iterable[list]) -> tuple[str | None, str | None]:
    for kind, old, new in labels:
        if kind == "tp_change":
            return old, new
        if kind == "new_position":
            return None, new
    return None, None


def _tp_source(diff_value: str | None, gold_value: str | None) -> str | None:
    if diff_value is None:
        return None
    return "im Satz" if gold_value is not None else "nur im Diff"


def _boundaries(sentence: str) -> list[int]:
    bounds, stack = [], []
    for i, ch in enumerate(sentence):
        if stack and ch == stack[-1]:
            stack.pop()
        elif ch in _QUOTES:
            stack.append(_QUOTES[ch])
        elif not stack and ch in _BOUNDARY:
            bounds.append(i)
    return bounds


def _clause(sentence: str, bounds: list[int], index: int) -> tuple[int, int]:
    start = max((b + 1 for b in bounds if b < index), default=0)
    end = min((b for b in bounds if b >= index), default=len(sentence))
    if end < len(sentence) and sentence[end] == ":":
        end = min((b for b in bounds if b > end), default=len(sentence))
    return _trim(sentence, start, end)


def _trim(sentence: str, start: int, end: int) -> tuple[int, int]:
    while start < end and sentence[start].isspace():
        start += 1
    while end > start and sentence[end - 1].isspace():
        end -= 1
    return start, end


def _role_counts(items: Sequence[dict]) -> dict:
    gold = [(i, g) for i in items for g in i["gold"]]
    support = Counter(a for _, g in gold for a in g["art"])
    tp_sources = Counter(
        s
        for i in items
        for p in i["provenance"]
        for s in (p["tp_alt"], p["tp_neu"])
        if s
    )
    groups = {i["group"] for i in items}
    return {
        "sentences": len(items),
        "negative_sentences": sum(1 for i in items if i["negative"]),
        "gold_entries": len(gold),
        "records": len({(i["pair"], g["position"]) for i, g in gold}),
        "families": len({i["family_id"] for i in items}),
        "groups": len(groups),
        "independent_groups": len({i["group"] for i, _ in gold}),
        "support": {a: support.get(a, 0) for a in ce.ARTEN},
        "tp_values": dict(sorted(tp_sources.items())),
        "with_reason": sum(1 for _, g in gold if g["begruendung"] is not None),
        "longest_target_bytes": max(
            (len(i["target"].encode("utf-8")) for i in items), default=0
        ),
    }


def _offsets(span: list[int] | None) -> str:
    return "" if span is None else f"{span[0]}-{span[1]}"


if __name__ == "__main__":
    raise SystemExit(main())
