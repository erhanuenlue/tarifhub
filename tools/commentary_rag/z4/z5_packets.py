"""The blind packet of Z5, the one human reference and the evaluation of the judges against it
(ADR-036).

Agents score every answer; one person, the reference, rates a small sample of them. The judges
are then measured against that reference and against each other.

* ``select_questions``: which questions go into a packet, round-robin over families in an order
  fixed by a seed, so no family fills the packet before every family has one question.
* ``build_packet``: every selected question's answers under the chosen variants (at least 20,
  ``MIN_ANSWERS``), shuffled with the seed and numbered X01, X02, ... The packet shows the
  question, its editions, required statements and allowed open points, the answer (status,
  claims with their citations, missing evidence) and the text of the passages the answer cites,
  nothing else: no variant, run, call or booking ID, no model, no supplied or searched passages,
  no extractor records, no cost or latency, no seed. It also fixes the reference sample
  (``select_reference``): 20 answer IDs by default, one per question, chosen by the seed before
  anything is judged. The key (answer ID to question, variant, repetition, run and answer hash,
  the seed and the generator) stays local: ``write_packet`` refuses a packet or key path that
  git could publish (``z4_questions.require_local``) and a key inside the packet folder.
* The reference: the person fills the form ``bewertung-<rater>.csv``, one row per sample answer
  with the overall verdict ``ja`` (correct), ``teilweise`` (partial) or ``nein`` (wrong); the
  words richtig, falsch, correct, partial and wrong are read as these codes. ``intake`` turns
  the form into the reference file (rater_id, packet and form SHA-256, one verdict per answer)
  and refuses gaps, duplicates, other fields and unknown codes. ``register`` fixes the file by
  its SHA-256 and time before any comparison; a file that changes afterwards is refused
  (``RatingChanged``).
* ``evaluate``: per judge, Cohen's kappa, raw agreement and false acceptance against the
  reference on the sample, and for a judge with probabilities the AUROC of its score; between
  every two judges, kappa and raw agreement over the answers both judged (``inter_judge``).
  Against the reference a missing judgement is a category of its own and counts as
  disagreement; between two judges it is left out and counted, because a shared failure is no
  agreement. A typed judge's ``pruefen`` is a category of its own everywhere.
* ``unblind``: the reference's and every judge's verdicts counted per variant, through the key,
  only after all of that.

Codes: overall ``ja``, ``teilweise``, ``nein``; the judges' rubric also has the statement codes
``erfuellt``, ``teilweise``, ``nicht_erfuellt`` (umlauts, case and spaces in a form are
normalised).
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

PACKET_FORMAT = "tarifhub-z5-packet/2"
KEY_FORMAT = "tarifhub-z5-key/1"
RATING_FORMAT = "tarifhub-z5-rating/2"
REGISTER_FORMAT = "tarifhub-z5-register/1"
STATEMENT_CODES = ("erfuellt", "teilweise", "nicht_erfuellt")
VERDICT_CODES = ("ja", "teilweise", "nein")
SUPPORT = "zitate"
OVERALL = "gesamt"
MIN_ANSWERS = 20
REFERENCE_MIN, REFERENCE_MAX = 6, 60  # the human reference rates this many answers
REFERENCE_DEFAULT = 20  # one answer per question of the primary set (Erhan, 9 December 2026)
REFERENCE_RATER = "E1"
VERDICT_WORDS = {  # what a person may write for the three overall codes
    "richtig": "ja",
    "korrekt": "ja",
    "correct": "ja",
    "partial": "teilweise",
    "falsch": "nein",
    "wrong": "nein",
}
NO_JUDGEMENT = za.NO_JUDGEMENT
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


def select_reference(
    answers: Mapping[str, tuple[str, str]], n: int, seed: str
) -> list[str]:
    """The n answers the human reference rates (6 to 60), sorted by ID.

    ``answers`` maps an answer ID to its family and question. One answer of every question is
    taken before a second of any: the questions in turn, one family after another in an order
    fixed by the seed (``select_questions``), and the answer that stands for a question (its
    variant) chosen by the seed too. Twenty answers of the primary set's twenty questions are
    therefore one per question and four per family.
    """

    if not REFERENCE_MIN <= n <= REFERENCE_MAX:
        raise ValueError(f"the reference rates {REFERENCE_MIN} to {REFERENCE_MAX} answers")
    if len(answers) < n:
        raise ValueError(f"only {len(answers)} answers, a reference of {n} asked")

    def rank(name: str) -> str:
        return hashlib.sha256(f"{seed}|reference|{name}".encode()).hexdigest()

    of_question: dict[str, list[str]] = {}
    family_of: dict[str, str] = {}
    for aid, (family, question) in answers.items():
        of_question.setdefault(question, []).append(aid)
        family_of[question] = family
    queues: dict[str, list[str]] = {}
    for question in sorted(of_question, key=rank):
        queues.setdefault(family_of[question], []).append(question)
    order = []  # every family's first question, then every family's second, and so on
    while any(queues.values()):
        for family in sorted(queues, key=rank):
            if queues[family]:
                order.append(queues[family].pop(0))
    stand_in = {q: sorted(ids, key=rank) for q, ids in of_question.items()}
    picked: list[str] = []
    while len(picked) < n:
        for question in order:
            if stand_in[question] and len(picked) < n:
                picked.append(stand_in[question].pop(0))
    return sorted(picked)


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
    reference_size: int | None = None,
    partial: bool = False,
) -> tuple[dict, dict]:
    """The packet for the judges and the reference, and the key that unmasks it (local only).

    ``partial`` leaves out a cell without an accepted answer and keeps the question's other
    answers; without it such a question refuses the packet.
    """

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
                if partial:
                    continue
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
        "reference": select_reference(
            {e["answer_id"]: (e["family_id"], e["question_id"]) for e in entries},
            min(len(items), REFERENCE_DEFAULT)
            if reference_size is None
            else reference_size,
            seed,
        ),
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
    rater: str = REFERENCE_RATER,
) -> dict:
    """Write the packet, the German reading copy and the reference's form; the key elsewhere."""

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
    form = folder / f"bewertung-{rater}.csv"
    with form.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(FORM_FIELDS)
        writer.writerows([aid, OVERALL, "", ""] for aid in packet["reference"])
    key_path.parent.mkdir(parents=True, exist_ok=True)
    with key_path.open("xb") as handle:  # a key is written once
        handle.write(render({**key, "packet_sha256": digest}))
    return {
        "packet": folder / "paket.json",
        "sha256": digest,
        "form": form,
        "key": key_path,
    }


def markdown(packet: Mapping, digest: str) -> str:
    """The reference answers of the packet as the person reads them (German)."""

    sample = [i for i in packet["items"] if i["answer_id"] in packet["reference"]]
    lines = [
        f"# Bewertungspaket {packet['packet_id']}",
        "",
        f"{len(sample)} Antworten. Paket-Prüfsumme (SHA-256): `{digest}`.",
        "Anleitung: BEWERTUNGSANLEITUNG.md. Urteile in die Datei "
        "bewertung-<Kennung>.csv eintragen.",
        "",
    ]
    for item in sample:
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
        lines += [f"- {s['id']}: {s['text']}" for s in item["required_statements"]] or [
            "- keine (die Unterlagen beantworten die Frage nicht)"
        ]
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
            "**Zu bewerten:** gesamt: ja (richtig) / teilweise / nein (falsch)",
            "",
        ]
    return "\n".join(lines)


PACKET_FIELDS = ("format", "packet_id", "created_at", "set_id", "tier", "questions_sha256",
                 "rubric", "reference", "items")  # fmt: skip
ITEM_FIELDS = ("answer_id", "question", "editions", "required_statements",
               "allowed_open_points", "answer", "cited_sources")  # fmt: skip
SOURCE_FIELDS = ("passage_key", "edition", "page", "section", "text")


def check_packet(packet: Mapping) -> list[str]:
    """The packet's problems against the contract ``build_packet`` writes it by, or none.

    The fields exactly (no variant, model or other field beside them), the rubric, unique
    answer IDs, a reference sample of the packet's answers, every answer in the generator's
    answer schema and its cited sources exactly the passages its claims cite. A problem names
    fields and answer IDs only, never a text of the packet: it may be test material.
    """

    if not isinstance(packet, Mapping):
        return ["the packet is not an object"]
    problems = _fields("", packet, PACKET_FIELDS)
    if problems:
        return problems
    if packet["format"] != PACKET_FORMAT:
        problems.append(f"format is not {PACKET_FORMAT}")
    if packet["rubric"] != {
        "statements": list(STATEMENT_CODES),
        SUPPORT: list(VERDICT_CODES),
        OVERALL: list(VERDICT_CODES),
    }:
        problems.append("rubric is not the packet rubric")
    if not isinstance(packet["items"], list) or not packet["items"]:
        return [*problems, "items is not a list of answers"]
    seen: list[str] = []
    for n, item in enumerate(packet["items"], start=1):
        if not isinstance(item, Mapping) or not isinstance(item.get("answer_id"), str):
            problems.append(f"item {n} has no answer_id")
            continue
        aid = item["answer_id"]
        if aid in seen:
            problems.append(f"answer {aid} twice")
        seen.append(aid)
        problems += _item_problems(aid, item)
    reference = packet["reference"]
    if not isinstance(reference, list) or len(set(reference)) != len(reference):
        problems.append("reference is not a list of distinct answer IDs")
    else:
        problems += [f"reference {aid} is no answer of the packet" for aid in reference
                     if aid not in seen]  # fmt: skip
    return problems


def _fields(where: str, given: Mapping, fields: Sequence[str]) -> list[str]:
    return [f"{where}missing {k}" for k in fields if k not in given] + [
        f"{where}unexpected {k}" for k in sorted(set(given) - set(fields))
    ]


def _item_problems(aid: str, item: Mapping) -> list[str]:
    # Imported here, not at the top: generation needs the model SDK, and intake and register
    # run as plain Python where it is not installed.
    import generation  # noqa: PLC0415

    where = f"{aid}: "
    problems = _fields(where, item, ITEM_FIELDS)
    if problems:
        return problems
    if not isinstance(item["question"], str) or not item["question"].strip():
        problems.append(f"{where}question is not a text")
    if not isinstance(item["editions"], list) or not all(
        isinstance(e, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", e) for e in item["editions"]
    ):
        problems.append(f"{where}editions are not ISO dates")
    statements = item["required_statements"]
    if not isinstance(statements, list):
        problems.append(f"{where}required_statements is not a list")
    else:
        problems += [
            f"{where}required statement {n} does not have exactly id and text"
            for n, s in enumerate(statements, start=1)
            if not isinstance(s, Mapping) or set(s) != {"id", "text"}
            or not all(isinstance(v, str) for v in s.values())
        ]
    if not isinstance(item["allowed_open_points"], list) or not all(
        isinstance(p, str) for p in item["allowed_open_points"]
    ):
        problems.append(f"{where}allowed_open_points is not a list of texts")
    answer = generation._schema_problems(item["answer"])  # names fields, never model text
    if answer:
        return [*problems, *(f"{where}answer: {p}" for p in answer)]
    sources = item["cited_sources"]
    if not isinstance(sources, list) or not all(
        isinstance(s, Mapping) and set(s) == set(SOURCE_FIELDS) for s in sources
    ):
        return [*problems, f"{where}cited_sources do not each have exactly "
                + ", ".join(SOURCE_FIELDS)]  # fmt: skip
    cited = {c for claim in item["answer"]["claims"] for c in claim["citations"]}
    keys = [s["passage_key"] for s in sources]
    if len(set(keys)) != len(keys) or set(keys) != cited:
        problems.append(f"{where}cited_sources are not the passages its claims cite")
    return problems


def intake(form: Path, packet_path: Path, *, rater_id: str, submitted_at: str) -> dict:
    """The filled form as the reference file; refuses gaps, duplicates, other rows and codes."""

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
    expected = set(packet["reference"])
    found: dict[str, tuple[str, str]] = {}
    for n, row in enumerate(rows, start=2):
        if None in row:
            problems.append(
                f"line {n}: more columns than the header (a delimiter inside "
                "bemerkung? put the remark in quotes)"
            )
            continue
        aid, field = (row.get("answer_id") or "").strip(), (row.get("feld") or "").strip()
        if aid not in expected or field != OVERALL:
            problems.append(f"line {n}: {aid} {field} is not a row of this form")
            continue
        if aid in found:
            problems.append(f"line {n}: {aid} is rated twice")
            continue
        verdict = _code(row.get("urteil") or "")
        verdict = VERDICT_WORDS.get(verdict, verdict)
        if not verdict:
            problems.append(f"line {n}: {aid} is empty")
        elif verdict not in VERDICT_CODES:
            problems.append(
                f"line {n}: {aid}: use one of {', '.join(VERDICT_CODES)} "
                "(or richtig, falsch)"
            )
        found[aid] = (verdict, (row.get("bemerkung") or "").strip())
    problems += [f"{aid} is missing" for aid in sorted(expected - set(found))]
    if problems:
        raise RatingInvalid(problems)
    return {
        "format": RATING_FORMAT,
        "packet_sha256": digest,
        "rater_id": rater_id,
        "submitted_at": submitted_at,
        "form_sha256": hashlib.sha256(raw).hexdigest(),
        "ratings": [
            {"answer_id": aid, "overall": found[aid][0], "note": found[aid][1]}
            for aid in packet["reference"]
        ],
    }


def write_rating(rating: Mapping, path: Path) -> Path:
    """Write a rating file once."""

    path = zq.require_local(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(render(rating))
    return path


def load_rating(path: Path, packet: Mapping, digest: str) -> dict:
    """The reference file, checked against the packet: every sample answer once, valid codes."""

    rating = json.loads(Path(path).read_text(encoding="utf-8"))
    problems = []
    if rating.get("format") != RATING_FORMAT or rating.get("packet_sha256") != digest:
        raise RatingInvalid(["not a reference file of this packet"])
    if not zq._id(rating.get("rater_id")):
        problems.append("rater_id must be a plain name")
    expected, seen = set(packet["reference"]), set()
    for entry in rating.get("ratings", []):
        aid = entry.get("answer_id")
        if aid not in expected or aid in seen:
            problems.append(f"{aid}: unknown or repeated answer")
            continue
        seen.add(aid)
        if entry.get("overall") not in VERDICT_CODES:
            problems.append(f"{aid}: the overall verdict needs a valid code")
    problems += [f"{aid} is missing" for aid in sorted(expected - seen)]
    if problems:
        raise RatingInvalid(problems)
    return rating


def register(
    rating_path: Path, register_path: Path, packet_path: Path, *, now: str
) -> dict:
    """Fix the reference file by its SHA-256 and time; a person's file is registered once."""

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


def evaluate(
    packet_path: Path,
    reference_path: Path,
    register_path: Path,
    *,
    judges: Mapping[str, Mapping[str, str | None]],
    scores: Mapping[str, Mapping[str, float | None]] | None = None,
) -> dict:
    """Every judge against the registered human reference, and the judges among themselves.

    ``judges`` gives each judge's overall verdict for every answer of the packet (None: no
    judgement); ``scores`` a probability score per answer for the judges that have one.
    """

    packet, digest = _packet(packet_path)
    rating = load_rating(reference_path, packet, digest)
    registered = {
        e["rater_id"]: e
        for e in read_jsonl(register_path)
        if e["packet_sha256"] == digest
    }
    entry = registered.get(rating["rater_id"])
    if entry is None or entry["sha256"] != sha256_file(reference_path):
        raise RatingChanged(
            f"{Path(reference_path).name} is not the file registered for "
            f"{rating['rater_id']}"
        )
    answers = [item["answer_id"] for item in packet["items"]]
    reference = {e["answer_id"]: e["overall"] for e in rating["ratings"]}
    sample = sorted(reference)
    result = {
        "packet_sha256": digest,
        "reference": {"rater": rating["rater_id"], "n": len(sample), "labels": reference},
        "judges": {},
        "inter_judge": [],
        "verdicts": {},
    }
    for name in sorted(judges):
        if set(judges[name]) != set(answers):
            raise ValueError(f"{name} must give a verdict or none for every answer")
        on_sample = {aid: judges[name][aid] for aid in sample}
        versus = za.judge_against_reference(on_sample, reference)
        accepted = za.false_acceptance(on_sample, reference)
        given = (scores or {}).get(name)
        result["judges"][name] = {
            "against_reference": versus,
            "false_acceptance": accepted,
            "thresholds": za.judge_decision(versus["kappa"], accepted["value"]),
            "auroc": None if given is None else _auroc(given, reference),
        }
        result["verdicts"][name] = {
            aid: NO_JUDGEMENT if judges[name][aid] is None else judges[name][aid]
            for aid in answers
        }
    result["inter_judge"] = inter_judge(result["verdicts"], answers)
    return result


def inter_judge(
    verdicts: Mapping[str, Mapping[str, str | None]], answers: Sequence[str]
) -> list[dict]:
    """Kappa and raw agreement between every two judges, over the answers both judged.

    An answer one of the two gave no verdict on (None or ``kein_urteil``) is counted in
    ``without_verdict`` and left out: two judges that both failed have not agreed. With no
    answer both judged, kappa and raw agreement are undefined (None).
    """

    def given(name: str, aid: str) -> str | None:
        verdict = verdicts[name][aid]
        return None if verdict in (None, NO_JUDGEMENT) else verdict

    names, pairs = sorted(verdicts), []
    for n, first in enumerate(names):
        for second in names[n + 1 :]:
            both = [
                (given(first, aid), given(second, aid))
                for aid in answers
                if given(first, aid) is not None and given(second, aid) is not None
            ]
            a, b = [x for x, _ in both], [y for _, y in both]
            pairs.append(
                {
                    "judges": [first, second],
                    "n": len(both),
                    "without_verdict": len(answers) - len(both),
                    "kappa": za.cohen_kappa(a, b) if both else None,
                    "raw_agreement": za.raw_agreement(a, b) if both else None,
                }
            )
    return pairs


def unblind(evaluation: Mapping, key_path: Path) -> dict:
    """The reference's and every judge's verdicts counted per variant, through the local key
    (after the evaluation)."""

    key = json.loads(Path(key_path).read_text(encoding="utf-8"))
    if (
        key.get("format") != KEY_FORMAT
        or key.get("packet_sha256") != evaluation["packet_sha256"]
    ):
        raise ValueError("not the key of this packet")
    variant = {e["answer_id"]: e["variant"] for e in key["items"]}
    counts: dict[str, dict] = {
        name: {
            "reference": dict.fromkeys(VERDICT_CODES, 0),
            "judges": {
                judge: dict.fromkeys((*VERDICT_CODES, "pruefen", NO_JUDGEMENT), 0)
                for judge in evaluation["verdicts"]
            },
        }
        for name in sorted(set(variant.values()))
    }
    for aid, label in evaluation["reference"]["labels"].items():
        counts[variant[aid]]["reference"][label] += 1
    for judge, verdicts in evaluation["verdicts"].items():
        for aid, label in verdicts.items():
            counts[variant[aid]]["judges"][judge][label] += 1
    return counts


def _auroc(scores: Mapping, reference: Mapping[str, str]) -> dict:
    """The score's ranking of the sample: correct against the rest, and usable against wrong."""

    on_sample = {aid: scores.get(aid) for aid in reference}
    return {
        "correct_vs_rest": za.auroc(
            on_sample, {aid: label == "ja" for aid, label in reference.items()}
        ),
        "usable_vs_wrong": za.auroc(
            on_sample, {aid: label != "nein" for aid, label in reference.items()}
        ),
    }


def _packet(path: Path) -> tuple[dict, str]:
    raw = Path(path).read_bytes()
    packet = json.loads(raw)
    if packet.get("format") != PACKET_FORMAT:
        raise ValueError(f"{Path(path).name} is not a rating packet")
    return packet, hashlib.sha256(raw).hexdigest()


def _code(text: str) -> str:
    folded = text.strip().casefold()
    for umlaut, plain in (("ü", "ue"), ("ä", "ae"), ("ö", "oe")):
        folded = folded.replace(umlaut, plain)
    return re.sub(r"[\s-]+", "_", folded)


def main(argv: list[str] | None = None) -> int:
    """``intake`` the filled form into the reference file, or ``register`` that file by its hash.

    Exit 2 when a form or file is refused, 3 when a registered file changed.
    """

    parser = argparse.ArgumentParser(
        description="Z5 human reference: intake and registration."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    take = sub.add_parser("intake", help="turn the filled form into the reference file")
    take.add_argument("form", type=Path)
    take.add_argument("--packet", type=Path, required=True)
    take.add_argument("--rater", required=True)
    take.add_argument(
        "--out", type=Path, required=True, help="the reference file, written once"
    )
    take.add_argument("--submitted-at", default=None, help="default: now (UTC)")
    fix = sub.add_parser(
        "register", help="fix the reference file by its SHA-256 before any comparison"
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
