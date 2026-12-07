"""Blind rating packets for two people, their rating files and the evaluation (SPEZIFIKATIONEN
Z5, "Paket", "Bewertung", "Vertrag").

* ``select_questions``: which questions go into a packet, round-robin over families in an order
  fixed by a seed, so no family fills the packet before every family has one question.
* ``build_packet``: every selected question's answers under the chosen variants (at least 20,
  ``MIN_ANSWERS``), shuffled with the seed and numbered X01, X02, ... The packet shows the
  question, its editions, required statements and allowed open points, the answer (status,
  claims with their citations, missing evidence) and the text of the passages the answer cites,
  nothing else: no variant, run, call or booking ID, no model, no supplied or searched passages,
  no extractor records, no cost or latency, no seed. The key (answer ID to question, variant,
  repetition, run and answer hash, the seed and the generator) stays local: ``write_packet``
  refuses a packet or key path that git could publish (``z4_questions.require_local``) and a
  key inside the packet folder.
* Rating: each person fills the form ``bewertung-<rater>.csv`` (one row per answer and field:
  every required statement, ``zitate`` for citation support, ``gesamt`` for the overall
  verdict); ``intake`` turns it into the rating file (rater_id, answer_id, judgements,
  submitted_at, the packet's and the form's SHA-256) and refuses gaps, duplicates and unknown
  codes. ``register`` fixes each rating file by its SHA-256 and time before any reconciliation;
  a file that changes afterwards is refused (``RatingChanged``).
* ``rater_agreement``: Cohen's kappa and raw agreement per field group. ``evaluate``: the
  consensus (every disagreement by a documented adjudication, otherwise refused), and against it
  the judge's kappa, raw agreement and false acceptance with the frozen decision rule.
  ``unblind``: the consensus counted per variant, through the key, only after all of that.

Codes: statements ``erfuellt``, ``teilweise``, ``nicht_erfuellt``; citation support and
overall ``ja``, ``teilweise``, ``nein`` (umlauts, case and spaces in a form are normalised).
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import random
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_questions as zq
import z5_agreement as za

PACKET_FORMAT = "tarifhub-z5-packet/1"
KEY_FORMAT = "tarifhub-z5-key/1"
RATING_FORMAT = "tarifhub-z5-rating/1"
REGISTER_FORMAT = "tarifhub-z5-register/1"
ADJUDICATION_FORMAT = "tarifhub-z5-adjudication/1"
STATEMENT_CODES = ("erfuellt", "teilweise", "nicht_erfuellt")
VERDICT_CODES = ("ja", "teilweise", "nein")
SUPPORT = "zitate"
OVERALL = "gesamt"
MIN_ANSWERS = 20
RATERS = ("R1", "R2")
FORM_FIELDS = ("answer_id", "feld", "urteil", "bemerkung")
STATUS_DE = {
    "answered": "beantwortet",
    "partial": "teilweise beantwortet",
    "insufficient_evidence": "Belege reichen nicht aus",
}


class RatingInvalid(ValueError):
    """A rating form or file that breaks the format; ``problems`` names every finding."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


class RatingChanged(ValueError):
    """A rating file whose bytes differ from its registration."""


def read_jsonl(path: Path) -> list[dict]:
    """One JSON object per line."""

    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line
    ]


def render(obj: Mapping) -> bytes:
    """Canonical bytes of a packet, key or rating file: UTF-8 JSON, one-space indent."""

    return (json.dumps(obj, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def sha256_file(path: Path) -> str:
    """The SHA-256 of a file's bytes."""

    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def select_questions(questions: Sequence[zq.Question], k: int, seed: str) -> list[str]:
    """k question IDs, one family at a time in a seeded order, then round again."""

    def rank(name: str) -> str:
        return hashlib.sha256(f"{seed}|{name}".encode()).hexdigest()

    queues: dict[str, list[str]] = {}
    for question in questions:
        queues.setdefault(question.family_id, []).append(question.question_id)
    queues = {family: sorted(ids, key=rank) for family, ids in queues.items()}
    families = sorted(queues, key=rank)
    picked: list[str] = []
    while len(picked) < k and any(queues.values()):
        for family in families:
            if queues[family] and len(picked) < k:
                picked.append(queues[family].pop(0))
    if len(picked) < k:
        raise ValueError(f"only {len(picked)} questions to choose from, {k} asked")
    return picked


def build_packet(  # noqa: PLR0913
    frozen: zq.FrozenSet,
    answers: Sequence[Mapping],
    records: Sequence[Mapping],
    passages: Mapping[str, Mapping],
    *,
    question_ids: Sequence[str],
    seed: str,
    created_at: str,
    variants: Sequence[str] = ("A", "B", "C"),
    repetition: int = 1,
    min_answers: int = MIN_ANSWERS,
) -> tuple[dict, dict]:
    """The packet for the raters and the key that unmasks it (local only)."""

    questions = {q.question_id: q for q in frozen.questions}
    given = {(a["question_id"], a["variant"], a["repetition"]): a for a in answers}
    booked = {
        (r["question_id"], r["variant"], r["repetition"]): r
        for r in records
        if r["questions_sha256"] == frozen.sha256
    }
    cells = []
    for qid in question_ids:
        if qid not in questions:
            raise ValueError(f"{qid} is not in the frozen set")
        for variant in variants:
            ident = (qid, variant, repetition)
            record, answer = booked.get(ident), given.get(ident)
            if record is None or answer is None or record["outcome"] != "answer":
                raise ValueError(f"{qid} has no accepted answer under {variant}")
            digest = hashlib.sha256(
                json.dumps(answer["answer"], ensure_ascii=False, sort_keys=True).encode(
                    "utf-8"
                )
            ).hexdigest()
            if (
                digest != record["answer_sha256"]
                or answer["run_id"] != record["run_id"]
            ):
                raise ValueError(
                    f"{qid} under {variant}: the answer is not the recorded one"
                )
            cells.append((qid, variant, record, answer["answer"]))
    if len(cells) < min_answers:
        raise ValueError(f"{len(cells)} answers; a packet needs at least {min_answers}")
    cells.sort(key=lambda c: (c[0], c[1]))
    random.Random(seed).shuffle(cells)
    items, entries = [], []
    for n, (qid, variant, record, answer) in enumerate(cells, start=1):
        question = questions[qid]
        aid = f"X{n:02d}"
        cited = sorted({c for claim in answer["claims"] for c in claim["citations"]})
        items.append(
            {
                "answer_id": aid,
                "question": question.question,
                "editions": list(question.editions),
                "required_statements": [
                    {"id": s.statement_id, "text": s.text} for s in question.statements
                ],
                "allowed_open_points": list(question.open_points),
                "answer": answer,
                "cited_sources": [
                    {
                        "passage_key": pid,
                        "edition": passages[pid]["edition"],
                        "page": passages[pid]["page"],
                        "section": passages[pid].get("section"),
                        "text": passages[pid]["text"],
                    }
                    for pid in cited
                ],
                "fields": [s.statement_id for s in question.statements]
                + [SUPPORT, OVERALL],
            }
        )
        entries.append(
            {
                "answer_id": aid,
                "question_id": qid,
                "family_id": question.family_id,
                "variant": variant,
                "repetition": repetition,
                "run_id": record["run_id"],
                "answer_sha256": record["answer_sha256"],
            }
        )
    packet_id = (
        "paket-"
        + hashlib.sha256(
            f"{frozen.sha256}|{created_at}|{len(items)}".encode()
        ).hexdigest()[:10]
    )
    packet = {
        "format": PACKET_FORMAT,
        "packet_id": packet_id,
        "created_at": created_at,
        "set_id": frozen.set_id,
        "tier": frozen.tier,
        "questions_sha256": frozen.sha256,
        "rubric": {
            "statements": list(STATEMENT_CODES),
            SUPPORT: list(VERDICT_CODES),
            OVERALL: list(VERDICT_CODES),
        },
        "items": items,
    }
    key = {
        "format": KEY_FORMAT,
        "packet_id": packet_id,
        "seed": seed,
        "set_id": frozen.set_id,
        "tier": frozen.tier,
        "questions_sha256": frozen.sha256,
        "generator": cells[0][2]["generator"],
        "items": entries,
    }
    return packet, key


def write_packet(
    packet: Mapping,
    key: Mapping,
    folder: Path,
    key_path: Path,
    raters: Sequence[str] = RATERS,
) -> dict:
    """Write the packet, its German reading copy and one form per rater; the key elsewhere."""

    folder, key_path = zq.require_local(folder), zq.require_local(key_path)
    if folder == key_path.parent or folder in key_path.parents:
        raise ValueError(
            "the key never travels with the packet: write it outside its folder"
        )
    folder.mkdir(parents=True, exist_ok=True)
    raw = render(packet)
    digest = hashlib.sha256(raw).hexdigest()
    (folder / "paket.json").write_bytes(raw)
    (folder / "paket.md").write_text(markdown(packet, digest), encoding="utf-8")
    forms = {}
    for rater in raters:
        forms[rater] = folder / f"bewertung-{rater}.csv"
        with forms[rater].open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle, delimiter=";")
            writer.writerow(FORM_FIELDS)
            for item in packet["items"]:
                writer.writerows([item["answer_id"], f, "", ""] for f in item["fields"])
    key_path.parent.mkdir(parents=True, exist_ok=True)
    with key_path.open("xb") as handle:  # a key is written once
        handle.write(render({**key, "packet_sha256": digest}))
    return {
        "packet": folder / "paket.json",
        "sha256": digest,
        "forms": forms,
        "key": key_path,
    }


def markdown(packet: Mapping, digest: str) -> str:
    """The packet as the raters read it (German)."""

    lines = [
        f"# Bewertungspaket {packet['packet_id']}",
        "",
        f"{len(packet['items'])} Antworten. Paket-Prüfsumme (SHA-256): `{digest}`.",
        "Anleitung: BEWERTUNGSANLEITUNG.md. Urteile in die eigene Datei "
        "bewertung-<Kennung>.csv eintragen.",
        "",
    ]
    for item in packet["items"]:
        answer = item["answer"]
        lines += [
            f"## Antwort {item['answer_id']}",
            "",
            f"**Frage:** {item['question']}",
            "",
            f"**Ausgaben:** {', '.join(item['editions'])}",
            "",
            "**Pflichtaussagen**",
            "",
        ]
        lines += [f"- {s['id']}: {s['text']}" for s in item["required_statements"]]
        lines += ["", "**Zulässige offene Punkte**", ""]
        lines += [f"- {p}" for p in item["allowed_open_points"]] or ["- keine"]
        lines += [
            "",
            f"**Antwort** (Status: {STATUS_DE.get(answer['status'], answer['status'])})",
            "",
        ]
        lines += [
            f"{n}. {claim['text']} [Zitate: {', '.join(claim['citations']) or 'keine'}]"
            for n, claim in enumerate(answer["claims"], start=1)
        ] or ["(keine Aussage)"]
        lines += ["", "**Fehlende Belege laut Antwort**", ""]
        lines += [f"- {m}" for m in answer["missing_evidence"]] or ["- keine"]
        lines += ["", "**Zitierte Quellen**", ""]
        for source in item["cited_sources"]:
            lines += [
                f"> [{source['passage_key']}] Ausgabe {source['edition']}, Seite "
                f"{source['page']}, Abschnitt {source['section'] or '-'}",
                ">",
                *[f"> {line}" for line in source["text"].splitlines()],
                "",
            ]
        if not item["cited_sources"]:
            lines += ["- keine", ""]
        lines += [
            f"**Zu bewerten:** {', '.join(item['fields'][:-2])} (erfuellt / teilweise / "
            "nicht_erfuellt); zitate (ja / teilweise / nein); gesamt (ja / teilweise / "
            "nein)",
            "",
        ]
    return "\n".join(lines)


def intake(form: Path, packet_path: Path, *, rater_id: str, submitted_at: str) -> dict:
    """A filled form as a rating file; refuses gaps, duplicates, unknown rows and codes."""

    packet, digest = _packet(packet_path)
    raw = Path(form).read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise RatingInvalid(
            ["the form is not UTF-8: save it as 'CSV UTF-8' and send it again"]
        ) from error
    delimiter = (
        ";"
        if text.splitlines()[0].count(";") >= text.splitlines()[0].count(",")
        else ","
    )
    rows = list(csv.DictReader(text.splitlines(), delimiter=delimiter))
    problems: list[str] = []
    if not rows or not {"answer_id", "feld", "urteil"} <= set(rows[0]):
        raise RatingInvalid(["the form needs the columns answer_id, feld and urteil"])
    expected = {(i["answer_id"], f) for i in packet["items"] for f in i["fields"]}
    found: dict[tuple[str, str], tuple[str, str]] = {}
    for n, row in enumerate(rows, start=2):
        if None in row:
            problems.append(
                f"line {n}: more columns than the header (a delimiter inside "
                "bemerkung? put the remark in quotes)"
            )
            continue
        ident = ((row.get("answer_id") or "").strip(), (row.get("feld") or "").strip())
        if ident not in expected:
            problems.append(
                f"line {n}: {ident[0]} {ident[1]} is not a field of this packet"
            )
            continue
        if ident in found:
            problems.append(f"line {n}: {ident[0]} {ident[1]} is rated twice")
            continue
        verdict = _code(row.get("urteil") or "")
        codes = VERDICT_CODES if ident[1] in (SUPPORT, OVERALL) else STATEMENT_CODES
        if not verdict:
            problems.append(f"line {n}: {ident[0]} {ident[1]} is empty")
        elif verdict not in codes:
            problems.append(
                f"line {n}: {ident[0]} {ident[1]}: use one of {', '.join(codes)}"
            )
        found[ident] = (verdict, (row.get("bemerkung") or "").strip())
    problems += [f"{a} {f} is missing" for a, f in sorted(expected - set(found))]
    if problems:
        raise RatingInvalid(problems)
    ratings = []
    for item in packet["items"]:
        aid = item["answer_id"]
        statements = {f: found[(aid, f)][0] for f in item["fields"][:-2]}
        notes = {f: found[(aid, f)][1] for f in item["fields"] if found[(aid, f)][1]}
        ratings.append(
            {
                "answer_id": aid,
                "statements": statements,
                "citation_support": found[(aid, SUPPORT)][0],
                "overall": found[(aid, OVERALL)][0],
                "notes": notes,
            }
        )
    return {
        "format": RATING_FORMAT,
        "packet_sha256": digest,
        "rater_id": rater_id,
        "submitted_at": submitted_at,
        "form_sha256": hashlib.sha256(raw).hexdigest(),
        "ratings": ratings,
    }


def write_rating(rating: Mapping, path: Path) -> Path:
    """Write a rating file once."""

    path = zq.require_local(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(render(rating))
    return path


def load_rating(path: Path, packet: Mapping, digest: str) -> dict:
    """A rating file, checked against the packet: every answer and field once, valid codes."""

    rating = json.loads(Path(path).read_text(encoding="utf-8"))
    problems = []
    if rating.get("format") != RATING_FORMAT or rating.get("packet_sha256") != digest:
        raise RatingInvalid(["not a rating file of this packet"])
    if not zq._id(rating.get("rater_id")):
        problems.append("rater_id must be a plain name")
    items = {i["answer_id"]: i for i in packet["items"]}
    seen = set()
    for entry in rating.get("ratings", []):
        aid = entry.get("answer_id")
        if aid not in items or aid in seen:
            problems.append(f"{aid}: unknown or repeated answer")
            continue
        seen.add(aid)
        wanted = items[aid]["fields"][:-2]
        statements = entry.get("statements", {})
        if (
            set(statements) != set(wanted)
            or any(v not in STATEMENT_CODES for v in statements.values())
            or entry.get("citation_support") not in VERDICT_CODES
            or entry.get("overall") not in VERDICT_CODES
        ):
            problems.append(
                f"{aid}: every statement, zitate and gesamt need a valid code"
            )
    problems += [f"{aid} is missing" for aid in sorted(set(items) - seen)]
    if problems:
        raise RatingInvalid(problems)
    return rating


def register(
    rating_path: Path, register_path: Path, packet_path: Path, *, now: str
) -> dict:
    """Fix a rating file by its SHA-256 and time; a rater's file is registered once."""

    packet, digest = _packet(packet_path)
    rating = load_rating(rating_path, packet, digest)
    file_sha = sha256_file(rating_path)
    entries = read_jsonl(register_path) if Path(register_path).exists() else []
    for entry in entries:
        if entry["packet_sha256"] != digest:
            raise ValueError("the register belongs to another packet")
        if entry["rater_id"] == rating["rater_id"]:
            if entry["sha256"] != file_sha:
                raise RatingChanged(
                    f"{rating['rater_id']} is registered with other bytes"
                )
            return entry
    entry = {
        "format": REGISTER_FORMAT,
        "packet_sha256": digest,
        "rater_id": rating["rater_id"],
        "file": Path(rating_path).name,
        "sha256": file_sha,
        "registered_at": now,
    }
    with Path(register_path).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return entry


def rater_agreement(packet_path: Path, rating_paths: Sequence[Path]) -> dict:
    """Kappa, raw agreement and disagreements per field group between the two raters."""

    packet, digest = _packet(packet_path)
    first, second = (_labels(load_rating(p, packet, digest)) for p in rating_paths)
    result = {}
    for group in ("statements", SUPPORT, OVERALL):
        keys = sorted(k for k in first if _group(k[1]) == group)
        a, b = [first[k] for k in keys], [second[k] for k in keys]
        result[group] = {
            "n": len(keys),
            "kappa": za.cohen_kappa(a, b),
            "raw_agreement": za.raw_agreement(a, b),
            "disagreements": sum(x != y for x, y in zip(a, b, strict=True)),
        }
    return result


def evaluate(
    packet_path: Path,
    rating_paths: Sequence[Path],
    register_path: Path,
    *,
    adjudication_path: Path | None = None,
    judgements: Mapping[str, Mapping | None] | None = None,
) -> dict:
    """Rater agreement, the consensus (refused without adjudication of every disagreement) and,
    given the judge's judgements (None = no judgement), the judge against the consensus."""

    packet, digest = _packet(packet_path)
    registered = {
        e["rater_id"]: e
        for e in read_jsonl(register_path)
        if e["packet_sha256"] == digest
    }
    ratings = []
    for path in rating_paths:
        rating = load_rating(path, packet, digest)
        entry = registered.get(rating["rater_id"])
        if entry is None or entry["sha256"] != sha256_file(path):
            raise RatingChanged(
                f"{Path(path).name} is not the file registered for {rating['rater_id']}"
            )
        ratings.append(rating)
    if len(ratings) != 2 or ratings[0]["rater_id"] == ratings[1]["rater_id"]:
        raise ValueError("the evaluation needs the files of two different raters")
    adjudication = _adjudication(adjudication_path, digest) if adjudication_path else {}
    first, second = _labels(ratings[0]), _labels(ratings[1])
    agreed = za.consensus(first, second, adjudication)
    result = {
        "packet_sha256": digest,
        "raters": [r["rater_id"] for r in ratings],
        "agreement": rater_agreement(packet_path, rating_paths),
        "consensus": {
            group: {
                k[0] if group != "statements" else f"{k[0]}/{k[1]}": v
                for k, v in agreed.items()
                if _group(k[1]) == group
            }
            for group in ("statements", SUPPORT, OVERALL)
        },
    }
    if judgements is not None:
        overall = result["consensus"][OVERALL]
        judged = {aid: (judgements.get(aid) or {}).get("overall") for aid in overall}
        versus = za.judge_against_consensus(judged, overall)
        accepted = za.false_acceptance(judged, overall)
        result["judge"] = {
            "against_consensus": versus,
            "false_acceptance": accepted,
            "decision": za.judge_decision(versus["kappa"], accepted["value"]),
        }
    return result


def unblind(evaluation: Mapping, key_path: Path) -> dict:
    """The consensus counted per variant, through the local key (after the evaluation)."""

    key = json.loads(Path(key_path).read_text(encoding="utf-8"))
    if (
        key.get("format") != KEY_FORMAT
        or key.get("packet_sha256") != evaluation["packet_sha256"]
    ):
        raise ValueError("not the key of this packet")
    variant = {e["answer_id"]: e["variant"] for e in key["items"]}
    counts: dict[str, dict] = {}
    for group, codes in (
        ("statements", STATEMENT_CODES),
        (SUPPORT, VERDICT_CODES),
        (OVERALL, VERDICT_CODES),
    ):
        for name, label in evaluation["consensus"][group].items():
            by = counts.setdefault(variant[name.split("/")[0]], {})
            by.setdefault(group, dict.fromkeys(codes, 0))[label] += 1
    return dict(sorted(counts.items()))


def _packet(path: Path) -> tuple[dict, str]:
    raw = Path(path).read_bytes()
    packet = json.loads(raw)
    if packet.get("format") != PACKET_FORMAT:
        raise ValueError(f"{Path(path).name} is not a rating packet")
    return packet, hashlib.sha256(raw).hexdigest()


def _labels(rating: Mapping) -> dict[tuple[str, str], str]:
    labels = {}
    for entry in rating["ratings"]:
        aid = entry["answer_id"]
        labels.update({(aid, sid): v for sid, v in entry["statements"].items()})
        labels[(aid, SUPPORT)] = entry["citation_support"]
        labels[(aid, OVERALL)] = entry["overall"]
    return labels


def _group(field: str) -> str:
    return field if field in (SUPPORT, OVERALL) else "statements"


def _adjudication(path: Path, digest: str) -> dict[tuple[str, str], str]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("format") != ADJUDICATION_FORMAT or data.get("packet_sha256") != digest:
        raise ValueError("not an adjudication of this packet")
    if not zq._id(data.get("adjudicator")) or not data.get("decided_at"):
        raise ValueError("an adjudication names its adjudicator and date")
    decisions = {}
    for d in data.get("decisions", []):
        ident = (d.get("answer_id"), d.get("feld"))
        codes = VERDICT_CODES if ident[1] in (SUPPORT, OVERALL) else STATEMENT_CODES
        if (
            ident in decisions
            or d.get("urteil") not in codes
            or not d.get("begruendung")
        ):
            raise ValueError(
                f"adjudication {ident}: once, with a valid code and a reason"
            )
        decisions[ident] = d["urteil"]
    return decisions


def _code(text: str) -> str:
    folded = text.strip().casefold()
    for umlaut, plain in (("ü", "ue"), ("ä", "ae"), ("ö", "oe")):
        folded = folded.replace(umlaut, plain)
    return re.sub(r"[\s-]+", "_", folded)


def main(argv: list[str] | None = None) -> int:
    """``intake`` a filled form into a rating file, or ``register`` a rating file by its hash.

    Exit 2 when a form or file is refused, 3 when a registered file changed.
    """

    parser = argparse.ArgumentParser(
        description="Z5 rating files: intake and registration."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    take = sub.add_parser("intake", help="turn a filled form into a rating file")
    take.add_argument("form", type=Path)
    take.add_argument("--packet", type=Path, required=True)
    take.add_argument("--rater", required=True)
    take.add_argument(
        "--out", type=Path, required=True, help="the rating file, written once"
    )
    take.add_argument("--submitted-at", default=None, help="default: now (UTC)")
    fix = sub.add_parser(
        "register", help="fix a rating file by its SHA-256 before any reconciliation"
    )
    fix.add_argument("rating", type=Path)
    fix.add_argument("--packet", type=Path, required=True)
    fix.add_argument("--register", type=Path, required=True)
    args = parser.parse_args(argv)
    now = dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat()
    try:
        if args.command == "intake":
            rating = intake(
                args.form,
                args.packet,
                rater_id=args.rater,
                submitted_at=args.submitted_at or now,
            )
            path = write_rating(rating, args.out)
            print(
                f"{args.rater}: {len(rating['ratings'])} answers rated; {path.name} SHA-256 "
                f"{sha256_file(path)}"
            )
            return 0
        entry = register(
            args.rating, zq.require_local(args.register), args.packet, now=now
        )
    except RatingInvalid as invalid:
        print("refused:\n" + "\n".join(f"- {p}" for p in invalid.problems))
        return 2
    except RatingChanged as changed:
        print(f"refused: {changed}")
        return 3
    print(
        f"registered {entry['rater_id']}: {entry['file']} SHA-256 {entry['sha256']} at "
        f"{entry['registered_at']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
