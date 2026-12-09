"""The Z4 question-set contract and its freeze (SPEZIFIKATIONEN Z4, "Fragen").

A question set is one JSON file (``FORMAT``): its tier, its author's attestation and its
questions, each with its required statements, their sources and the open points an answer may
leave open. ``validate`` checks a set against the frozen shared split (``split/split.json``, whose
SHA-256 is pinned here as ``SPLIT_SHA256``):

* tier ``primary``: the primary holdout. A question comes from a family the split assigns to the
  ``test`` role, or from a curated family of the 2027 pre-publication, formed under
  ``CURATOR-RULES-v2.md`` (its SHA-256 pinned as ``CURATOR_RULES_V2_SHA256``; the first rules,
  ``CURATOR-RULES.md``, stay pinned as history and admit no curated family). A curated family
  is one the pinned count of that material gives as new, with its numbers of sections and
  codes (``z4-2027-count.json``, ``COUNT_2027_SHA256``, which holds totals only; each
  family's row is in its local detail, ``FAMILIES_2027``): a family the count removed as
  exposed, merged into a test family or does not know is refused. Its sources lie in
  the family's own years (2027 for a curated family). The author is a person who has not seen
  the material before and does not work on the system, or the set declares ``authorship``: a
  model drafted it and the author, a person, reviewed and released it (``AI_DRAFTED``). The
  attestation then says what is true of that author, and the freeze record carries the label
  ``AI_DRAFTED_LABEL``, the drafting model and both dates. In every tier a set that declares
  ``authorship`` has a person as its author: the label says a person released it.
* tier ``retrospective``: exposed material, reported apart. A question comes from a family the
  split marks ``dev``, ``train`` or ``excluded`` and carries that role.
* tier ``dev``: development questions, from any family that is not a test family.

No primary or retrospective question names a demo position (4700.00, 1368.00) anywhere. A
question the material does not answer sets ``abstention_expected`` and carries no required
statement and no source: its right answer is an abstention.

``freeze`` writes the freeze record once, before the first run: the SHA-256 of the file's bytes,
the split's and the curator rules' hashes (and the count's, for a set with a curated family),
the author's attestation and, per question, its
family, the family's role and exposure, and who was shown the material (the author and, for
an AI-drafted set, the drafting model). The author's
reading is recorded here, not in the split's exposure ledger, whose test forbids an entry on a
test family. ``load_frozen`` refuses a set whose bytes no longer hash to its record
(``QuestionSetChanged``), so a run never starts on a changed set. ``model_view`` is all a
generator ever sees of a question: its ID, text and editions. ``locked_parts`` reads from the
same split the sections and pages of its test families, which the runner keeps out of every run
that is not primary.

The set itself stays local (git-ignored ``tools/commentary_rag/local/``); its freeze record holds
hashes, IDs, codes and counts only and may be published. Standard library only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[
    2
]  # the repository root: tools/commentary_rag/z4 lies three levels down
LOCAL = ("tools", "commentary_rag", "local")  # the one git-ignored folder of the pilot
SPLIT_PATH = HERE.parent / "split" / "split.json"
SPLIT_SHA256 = "01c8f767473fe89994a57cd65c19ab1fe2d69d378b11b4cf52d17f3fc8fa1e7c"
# The first rules (2026-12-02) asked for an independent curator and were never applied: they
# stay byte for byte as history, and no set may name a curated family under their hash.
CURATOR_RULES = HERE / "CURATOR-RULES.md"
CURATOR_RULES_SHA256 = (
    "ac6a884857386b4eca3afa9a9d1ad153b42cc1e275f7a205f21eebfb473a0971"
)
# The rules a curated 2027 family is formed and asked under (2026-12-09, ADR-036).
CURATOR_RULES_V2 = HERE / "CURATOR-RULES-v2.md"
CURATOR_RULES_V2_SHA256 = (
    "e4a0b5317949978decec0c4b0508fb4526d9b1791e3960361a8e68ea7d3d15de"
)
# The four documents of the BAG pre-publication for 1 January 2027, pinned by SHA-256: the only
# 2027 material the count, a curated family or the protected run reads.
MATERIAL_2027 = REPO / "data" / "manifests" / "bag-al-2027.json"
MATERIAL_2027_SHA256 = (
    "6096e0bf608848211baab3b8e1a8b0fcfeca9afb1adee3216a59624c4615f81f"
)
# The count over that commentary (z4_count_2027.py, run on 2026-12-09): totals and hashes only.
# What rules 10 and 11 decided for each family is its local detail, a file git does not take,
# which names the count by its SHA-256.
COUNT_2027 = HERE / "z4-2027-count.json"
COUNT_2027_SHA256 = (
    "6840dfdc9fce675df4407f838cd9d2ef35e40b55497fe4566c04a6876e91643a"
)
COUNT_FORMAT = "tarifhub-z4-2027-count/1"
FAMILIES_2027 = HERE / "z4-2027-families.local.json"
FAMILIES_FORMAT = "tarifhub-z4-2027-families/1"
FORMAT = "tarifhub-z4-questions/1"
RECORD_FORMAT = "tarifhub-z4-questions-freeze/1"
TIERS = ("primary", "retrospective", "dev")
USE_CASES = ("UC1", "UC2", "UC3")
DEMO_CODES = ("4700.00", "1368.00")
CURATED = re.compile(
    r"C27-\d{2}"
)  # a family formed from the 2027 pre-publication under the curator rules
CURATED_EXPOSURE = "unexposed-curated-2027"
SEALED_YEAR = "2027"
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_DEMO = re.compile(r"(?<![\d.])(?:4700\.00|1368\.00)(?!\d)")
SECTION = re.compile(r"(\d+(?:\.\d+)*)\.?(?:\s|$)")  # the number a section heading starts with
PAGE = re.compile(r"(\S+) p\.(\d+)")  # a page key of the split: edition and PDF page
SET_KEYS = {"format", "set_id", "tier", "split_sha256", "author", "questions"}
OPTIONAL_SET_KEYS = {"curator_rules_sha256", "curated_families", "note", "authorship"}
AI_DRAFTED = "ai_drafted_author_released"
AI_DRAFTED_LABEL = "KI-gestützt entworfen, vom Autor geprüft und freigegeben"
AUTHORSHIP_KEYS = {"mode", "drafted_by", "drafted_at", "released_at"}
AUTHOR_KEYS = {
    "author_id",
    "kind",
    "saw_material_before",
    "works_on_system",
    "declared_at",
}
QUESTION_KEYS = {
    "question_id",
    "family_id",
    "use_case",
    "question",
    "editions",
    "required_statements",
    "sources",
    "allowed_open_points",
}
OPTIONAL_QUESTION_KEYS = {"abstention_expected"}
STATEMENT_KEYS = {"statement_id", "text", "sources"}
SOURCE_KEYS = {"source_id", "edition", "page", "quote"}
OPTIONAL_SOURCE_KEYS = {"passage_key", "cell"}


class NotLocal(ValueError):
    """A path for private material (questions, answers, packets, keys) that git could publish."""


def require_local(path: Path) -> Path:
    """``path`` resolved, if it lies outside the repository or in its git-ignored ``local/``.

    Question sets, answers, rating packets and keys hold model or commentary text and the
    blinding key: inside the repository they belong only under ``tools/commentary_rag/local/``
    (the ``.gitignore`` entry), never beside the committed code. Outside it, a path is refused
    that another checkout's git would take: this checkout may be a linked worktree that lies
    inside the main one, or a run folder may lie in any other work tree.
    """

    resolved = Path(path).resolve()
    repo = Path(REPO).resolve()
    if resolved == repo or repo in resolved.parents:
        local = repo.joinpath(*LOCAL)
        if resolved != local and local not in resolved.parents:
            raise NotLocal(f"{path} lies in the repository outside {'/'.join(LOCAL)}/")
    elif _git_would_take(resolved):
        raise NotLocal(f"{path} lies in a git work tree and no ignore rule there covers it")
    return resolved


def _git_would_take(path: Path) -> bool:
    """Whether git could take ``path`` (resolved) into a repository: it lies in a work tree and
    no ignore rule there covers it, or git already holds it. A path outside every work tree is
    not taken; when git cannot answer, the path counts as taken (the rule of the 2027 count's
    local detail, ``z4_count_2027``)."""

    folder = path
    while not folder.is_dir():
        folder = folder.parent
    env = {**os.environ, "LC_ALL": "C"}

    def git(where: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", "-C", str(where), *args], capture_output=True, text=True, env=env
        )

    try:
        top = git(folder, "rev-parse", "--show-toplevel")
        if top.returncode != 0:
            return not top.stderr.startswith("fatal: not a git repository")
        root = Path(top.stdout.strip()).resolve()
        # asked from the top of the work tree, where the path is relative to; without
        # --no-index, a file git already holds is not ignored, whatever the rules say
        return git(root, "check-ignore", "-q", "--", str(path.relative_to(root))).returncode != 0
    except (OSError, ValueError):
        return True


class SplitChanged(ValueError):
    """The split file no longer hashes to the frozen value: nothing is checked against it."""


class CountChanged(ValueError):
    """The count of the 2027 material is not the pinned file, or it was made under another
    manifest, split or rules: it says nothing about a curated family."""


class QuestionSetInvalid(ValueError):
    """A question set that breaks the contract; ``problems`` names every finding."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


class QuestionSetChanged(ValueError):
    """The set's bytes differ from its freeze record: the run is refused."""


class NotAFreezeRecord(ValueError):
    """A file given as a freeze record that is none, or that names no known tier."""


@dataclass(frozen=True)
class Statement:
    """One required statement and the IDs of the sources that state it."""

    statement_id: str
    text: str
    sources: tuple[str, ...]


@dataclass(frozen=True)
class Source:
    """A verbatim quote with its edition and PDF page (or workbook cell)."""

    source_id: str
    edition: str
    page: int | None
    quote: str
    passage_key: str | None = None


@dataclass(frozen=True)
class Question:
    """One frozen question with what scores its answer."""

    question_id: str
    family_id: str
    use_case: str
    question: str
    editions: tuple[str, ...]
    statements: tuple[Statement, ...]
    sources: tuple[Source, ...]
    open_points: tuple[str, ...]
    abstention_expected: bool = False  # the material does not answer it: abstaining is right

    @property
    def question_sha256(self) -> str:
        """The SHA-256 of the question text, as the books and records name it."""
        return hashlib.sha256(self.question.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class FrozenSet:
    """A question set whose bytes match its freeze record."""

    set_id: str
    tier: str
    sha256: str
    questions: tuple[Question, ...]
    record: dict


def load_split(path: Path = SPLIT_PATH) -> dict:
    """The frozen split, refused unless its bytes hash to ``SPLIT_SHA256``."""

    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SPLIT_SHA256:
        raise SplitChanged(
            f"{path.name} does not hash to the frozen split {SPLIT_SHA256[:12]}"
        )
    return json.loads(raw)


def counted_families() -> dict[str, dict]:
    """The curated 2027 families the pinned count gives as new, by ID: their numbers of
    sections and codes. Refused unless the count hashes to ``COUNT_2027_SHA256`` and names the
    pinned manifest, the frozen split and the second curator rules.

    The count holds totals only. When it gives no new family there is none; otherwise the IDs
    and numbers are read from its local per-family detail (``FAMILIES_2027``), refused unless
    that names the pinned count by its SHA-256 and its outcomes give the count's totals."""

    raw = COUNT_2027.read_bytes()
    if hashlib.sha256(raw).hexdigest() != COUNT_2027_SHA256:
        raise CountChanged(f"{COUNT_2027.name} does not hash to the pinned count")
    count = json.loads(raw)
    if (
        count.get("format") != COUNT_FORMAT
        or count["manifest"]["sha256"] != MATERIAL_2027_SHA256
        or count["split_sha256"] != SPLIT_SHA256
        or count["curator_rules_sha256"] != CURATOR_RULES_V2_SHA256
    ):
        raise CountChanged(
            f"{COUNT_2027.name} was not made under the pinned manifest, split and rules"
        )
    totals = count["families"]
    if totals["new"] == 0:
        return {}
    detail = json.loads(FAMILIES_2027.read_bytes())
    outcomes = [family["outcome"] for family in detail["families"]]
    if (
        detail.get("format") != FAMILIES_FORMAT
        or detail["count_sha256"] != COUNT_2027_SHA256
        or totals
        != {
            "formed": len(outcomes),
            "removed_as_exposed": outcomes.count("removed"),
            "merged_into_a_test_family": outcomes.count("merged"),
            "new": outcomes.count("new"),
        }
    ):
        raise CountChanged(f"{FAMILIES_2027.name} is not the local detail of the pinned count")
    return {
        family["family_id"]: {"sections": family["sections"], "codes": family["codes"]}
        for family in detail["families"]
        if family["outcome"] == "new"
    }


def curated_families(frozen: FrozenSet) -> tuple[str, ...]:
    """The curated 2027 families a frozen primary set asks on (none for another tier)."""

    if frozen.tier != "primary":
        return ()
    return tuple(
        sorted({q.family_id for q in frozen.questions if CURATED.fullmatch(q.family_id)})
    )


def split_families(split: dict | None = None) -> dict[str, dict]:
    """Each split family's role, exposure status and years, by family ID."""

    split = split if split is not None else load_split()
    return {
        f["family_id"]: {
            "role": f["role"],
            "exposure": f["exposure"]["status"],
            "years": tuple(f["years"]),
        }
        for f in split["families"]
    }


def locked_parts(families: Mapping[str, Mapping] | None = None) -> dict[str, dict]:
    """The sections and pages of every test family, by edition: what a development snapshot
    never holds.

    A section key of the split is ``edition|2.5 Heading`` and locks by its number, a page key
    is ``edition p.N``, as ``passage_index.exclusions_from_split`` reads them for the
    development snapshot of the passage index (ADR-031). ``families`` replaces the split's
    family table (a synthetic world).
    """

    rows = families.values() if families is not None else load_split()["families"]
    parts: dict[str, dict] = {}
    for family in rows:
        if family["role"] != "test":
            continue
        for key in family["sections"]:
            edition, _, heading = key.partition("|")
            part = parts.setdefault(edition, {"sections": set(), "pages": set()})
            part["sections"].add(SECTION.match(heading)[1])
        for key in family["pages"]:
            edition, number = PAGE.fullmatch(key).groups()
            part = parts.setdefault(edition, {"sections": set(), "pages": set()})
            part["pages"].add(int(number))
    return parts


def validate(
    data, families: Mapping[str, Mapping] | None = None
) -> tuple[Question, ...]:
    """Check a parsed question set; return its questions or raise ``QuestionSetInvalid``.

    ``families`` replaces the split's family table (a synthetic world for tests and the dry
    run); by default the frozen split decides every family's role.
    """

    problems: list[str] = []
    if not isinstance(data, dict):
        raise QuestionSetInvalid(["the question set is not a JSON object"])
    keys = set(data)
    problems += [f"missing {k}" for k in sorted(SET_KEYS - keys)]
    problems += [f"unexpected {k}" for k in sorted(keys - SET_KEYS - OPTIONAL_SET_KEYS)]
    if problems:
        raise QuestionSetInvalid(problems)
    if data["format"] != FORMAT:
        problems.append(f"format must be {FORMAT}")
    if not _id(data["set_id"]):
        problems.append("set_id must be a plain name")
    tier = data["tier"]
    if tier not in TIERS:
        problems.append(f"tier must be one of {', '.join(TIERS)}")
    if data["split_sha256"] != SPLIT_SHA256:
        problems.append("split_sha256 is not the frozen split's")
    if families is not None and tier == "primary":
        problems.append(
            "a primary set is checked against the frozen split only, never a "
            "synthetic family table"
        )
    table = dict(families if families is not None else split_families())
    curated = _curated(data, problems)
    table.update(
        {
            fid: {"role": "test", "exposure": CURATED_EXPOSURE, "years": (SEALED_YEAR,)}
            for fid in curated
        }
    )
    drafted = _authorship(data, problems)
    _author(data["author"], tier, problems, drafted=drafted is not None)
    questions = data["questions"]
    if not isinstance(questions, list) or not questions:
        raise QuestionSetInvalid([*problems, "questions must be a non-empty list"])
    seen: set[str] = set()
    parsed = []
    for n, item in enumerate(questions, start=1):
        question = _question(item, n, tier, table, problems)
        if question is None:
            continue
        if question.question_id in seen:
            problems.append(f"{question.question_id}: the question ID is used twice")
        seen.add(question.question_id)
        parsed.append(question)
    if problems:
        raise QuestionSetInvalid(problems)
    return tuple(parsed)


def freeze(
    path: Path,
    record_path: Path,
    *,
    now: str,
    families: Mapping[str, Mapping] | None = None,
) -> dict:
    """Validate the set at ``path`` and write its freeze record once; return the record."""

    raw = path.read_bytes()
    data = json.loads(raw)
    questions = validate(data, families)
    table = dict(families if families is not None else split_families())
    author = data["author"]
    authorship = _authorship(data, [])
    shown_to = [author["author_id"]]
    if authorship is not None:
        shown_to.append(authorship["drafted_by"])
    record = {
        "format": RECORD_FORMAT,
        "set_id": data["set_id"],
        "tier": data["tier"],
        "questions_file": path.name,
        "questions_sha256": hashlib.sha256(raw).hexdigest(),
        "split_sha256": SPLIT_SHA256,
        "families_from": "split.json" if families is None else "synthetic",
        "curator_rules_sha256": data.get("curator_rules_sha256"),
        # the count a curated family was checked by; a set without one reads no count, and its
        # record has the keys it had before there was one
        **({"count_2027_sha256": COUNT_2027_SHA256} if "curator_rules_sha256" in data else {}),
        "frozen_at": now,
        "questions": len(questions),
        "families": len({q.family_id for q in questions}),
        "author": {k: author[k] for k in sorted(AUTHOR_KEYS, key=_author_order)},
        "authorship": authorship
        and {
            "mode": authorship["mode"],
            "label": AI_DRAFTED_LABEL,
            "drafted_by": authorship["drafted_by"],
            "drafted_at": authorship["drafted_at"],
            "reviewed_by": author["author_id"],
            "released_at": authorship["released_at"],
        },
        "exposure": [
            {
                "question_id": q.question_id,
                "family_id": q.family_id,
                "family_role": table.get(q.family_id, {}).get("role", "test"),
                "family_exposure": table.get(q.family_id, {}).get(
                    "exposure", CURATED_EXPOSURE
                ),
                "use_case": q.use_case,
                "shown_to": list(shown_to),
            }
            for q in questions
        ],
    }
    with record_path.open(
        "x", encoding="utf-8"
    ) as handle:  # written once, never replaced
        handle.write(json.dumps(record, ensure_ascii=False, indent=1) + "\n")
    return record


def recorded_tier(record_path: Path) -> str:
    """The tier a freeze record names, read from the record alone.

    A command decides by it whether it may open the question file at all: the file of a set
    it does not run stays unread, so nothing of it can reach a message or a log.
    """

    record = json.loads(Path(record_path).read_text(encoding="utf-8"))
    if (
        not isinstance(record, dict)
        or record.get("format") != RECORD_FORMAT
        or record.get("tier") not in TIERS
    ):
        raise NotAFreezeRecord("not the freeze record of a question set")
    return record["tier"]


def load_frozen(
    path: Path, record_path: Path, families: Mapping[str, Mapping] | None = None
) -> FrozenSet:
    """The set at ``path`` if its bytes still hash to its freeze record; refused otherwise."""

    record = json.loads(record_path.read_text(encoding="utf-8"))
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if record.get("format") != RECORD_FORMAT or digest != record.get(
        "questions_sha256"
    ):
        raise QuestionSetChanged(
            f"{path.name} does not match its freeze record: run refused"
        )
    data = json.loads(raw)
    questions = validate(data, families)
    return FrozenSet(
        set_id=data["set_id"],
        tier=data["tier"],
        sha256=digest,
        questions=questions,
        record=record,
    )


def model_view(question: Question) -> dict:
    """What a generator receives of a question: nothing that scores its answer."""

    return {
        "question_id": question.question_id,
        "question": question.question,
        "editions": list(question.editions),
    }


def _author_order(key: str) -> int:
    return [
        "author_id",
        "kind",
        "saw_material_before",
        "works_on_system",
        "declared_at",
    ].index(key)


def _id(value) -> bool:
    return isinstance(value, str) and ID.fullmatch(value) is not None


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _date(value) -> bool:
    if not isinstance(value, str) or not DATE.fullmatch(value):
        return False
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _curated(data: dict, problems: list[str]) -> set[str]:
    """The curated 2027 families the set declares; each needs the second curator rules and is
    a family the pinned count gives as new, with the same numbers of sections and codes."""

    named = (
        {q.get("family_id") for q in data["questions"] if isinstance(q, dict)}
        if isinstance(data["questions"], list)
        else set()
    )
    used = {f for f in named if isinstance(f, str) and CURATED.fullmatch(f)}
    listed = data.get("curated_families", [])
    declared: dict[str, dict] = {}
    if not isinstance(listed, list):
        problems.append("curated_families must be a list")
        listed = []
    for entry in listed:
        if (
            not isinstance(entry, dict)
            or set(entry) != {"family_id", "sections", "codes"}
            or not isinstance(entry["family_id"], str)
            or not CURATED.fullmatch(entry["family_id"])
            or not all(
                isinstance(entry[k], int)
                and not isinstance(entry[k], bool)
                and entry[k] > 0
                for k in ("sections", "codes")
            )
        ):
            problems.append(
                "a curated family is family_id (C27-nn), sections and codes (counts)"
            )
            continue
        if entry["family_id"] in declared:
            problems.append(f"curated family {entry['family_id']} is listed twice")
        declared[entry["family_id"]] = {k: entry[k] for k in ("sections", "codes")}
    if used or declared:
        if data.get("curator_rules_sha256") != CURATOR_RULES_V2_SHA256:
            problems.append(
                "a curated 2027 family needs curator_rules_sha256 of the frozen "
                f"curator rules, {CURATOR_RULES_V2.name}"
            )
        for fid in sorted(used - set(declared)):
            problems.append(f"curated family {fid} is not listed in curated_families")
        try:
            counted = counted_families()
        except (OSError, ValueError, LookupError, TypeError):
            problems.append(
                f"the count of the 2027 material ({COUNT_2027.name}, with its local per-family "
                "detail) is not the pinned one: it admits no curated family"
            )
        else:
            for fid in sorted(declared):
                if counted.get(fid) != declared[fid]:
                    problems.append(
                        f"curated family {fid} is not a new family of the 2027 count with "
                        "these numbers of sections and codes"
                    )
    elif "curator_rules_sha256" in data:
        problems.append("curator_rules_sha256 is given but no curated family is used")
    return used & set(declared)


def _authorship(data: dict, problems: list[str]) -> dict | None:
    """The set's declaration that a model drafted it and its author released it, if it has one."""

    if "authorship" not in data:
        return None
    declared = data["authorship"]
    if not isinstance(declared, dict) or set(declared) != AUTHORSHIP_KEYS:
        problems.append(
            "authorship must have exactly " + ", ".join(sorted(AUTHORSHIP_KEYS))
        )
        return None
    found = []
    if declared["mode"] != AI_DRAFTED:
        found.append(f"authorship: mode must be {AI_DRAFTED}")
    if not _id(declared["drafted_by"]):
        found.append("authorship: drafted_by must name the drafting model")
    dates = [declared["drafted_at"], declared["released_at"]]
    if not all(_date(d) for d in dates):
        found.append("authorship: drafted_at and released_at must be ISO dates")
    elif dates[1] < dates[0]:
        found.append("authorship: released_at lies before drafted_at")
    problems += found
    return None if found else declared


def _author(author, tier: str, problems: list[str], *, drafted: bool = False) -> None:
    if not isinstance(author, dict) or set(author) != AUTHOR_KEYS:
        problems.append("author must have exactly " + ", ".join(sorted(AUTHOR_KEYS)))
        return
    if not _id(author["author_id"]):
        problems.append("author: author_id must be a plain name")
    if author["kind"] not in ("person", "model"):
        problems.append("author: kind must be person or model")
    if not all(
        isinstance(author[k], bool) for k in ("saw_material_before", "works_on_system")
    ):
        problems.append(
            "author: saw_material_before and works_on_system must be true or false"
        )
    if not _date(author["declared_at"]):
        problems.append("author: declared_at must be an ISO date")
    if drafted:  # in every tier: the declaration says a person reviewed and released the set
        if author["kind"] != "person":
            problems.append(
                "author: an AI-drafted set is released by a person, who is its author"
            )
    elif tier == "primary" and (
        author["kind"] != "person"
        or author["saw_material_before"] is not False
        or author["works_on_system"] is not False
    ):
        problems.append(
            "author: a primary set is written by a person who has not seen the "
            "material before and does not work on the system"
        )


def _question(
    item,
    n: int,
    tier: str,
    table: Mapping[str, Mapping],
    problems: list[str],
) -> Question | None:
    if not isinstance(item, dict):
        problems.append(f"question {n} is not an object")
        return None
    qid = item.get("question_id")
    name = qid if _id(qid) else f"question {n}"
    keys = set(item)
    found = [f"{name}: missing {k}" for k in sorted(QUESTION_KEYS - keys)]
    found += [
        f"{name}: unexpected {k}"
        for k in sorted(keys - QUESTION_KEYS - OPTIONAL_QUESTION_KEYS)
    ]
    if found:
        problems += found
        return None
    if not _id(qid):
        problems.append(f"{name}: question_id must be a plain name")
    if item["use_case"] not in USE_CASES:
        problems.append(f"{name}: use_case must be one of {', '.join(USE_CASES)}")
    if not _text(item["question"]):
        problems.append(f"{name}: the question text is empty")
    editions = item["editions"]
    if (
        not isinstance(editions, list)
        or not editions
        or not all(_date(e) for e in editions)
        or len(set(editions)) != len(editions)
    ):
        problems.append(f"{name}: editions must be distinct ISO dates, at least one")
        editions = []
    family = _family(item["family_id"], name, tier, table, problems)
    curated = isinstance(item["family_id"], str) and CURATED.fullmatch(
        item["family_id"]
    )
    if not curated and any(e[:4] >= SEALED_YEAR for e in editions):
        problems.append(f"{name}: a 2027 edition belongs to a curated 2027 family only")
    abstention = item.get("abstention_expected", False)
    if not isinstance(abstention, bool):
        problems.append(f"{name}: abstention_expected must be true or false")
        abstention = False
    sources: tuple[Source, ...] = ()
    statements: tuple[Statement, ...] = ()
    if abstention:
        if item["required_statements"] != [] or item["sources"] != []:
            problems.append(
                f"{name}: a question with abstention_expected carries no required "
                "statement and no source"
            )
    else:
        sources = _sources(item["sources"], name, editions, problems)
        statements = _statements(
            item["required_statements"], name, {s.source_id for s in sources}, problems
        )
    points = item["allowed_open_points"]
    if not isinstance(points, list) or not all(_text(p) for p in points):
        problems.append(f"{name}: allowed_open_points must be a list of texts")
        points = []
    if tier == "primary" and family is not None:
        years = set(family["years"])
        if any(s.edition[:4] not in years for s in sources):
            problems.append(
                f"{name}: a primary source lies outside its family's years "
                f"({', '.join(sorted(years))})"
            )
    if tier in ("primary", "retrospective"):
        texts = [
            item["question"],
            *(s.text for s in statements),
            *(s.quote for s in sources),
            *points,
        ]
        if any(isinstance(t, str) and _DEMO.search(t) for t in texts):
            problems.append(f"{name}: names a demo position ({', '.join(DEMO_CODES)})")
    return Question(
        question_id=qid if isinstance(qid, str) else "",
        family_id=item["family_id"],
        use_case=item["use_case"],
        question=item["question"],
        editions=tuple(editions),
        statements=statements,
        sources=sources,
        open_points=tuple(points),
        abstention_expected=abstention,
    )


def _family(
    family_id, name: str, tier: str, table: Mapping[str, Mapping], problems: list[str]
) -> Mapping | None:
    family = table.get(family_id) if isinstance(family_id, str) else None
    if family is None:
        problems.append(
            f"{name}: family {family_id!r} is not in the split or the curated list"
        )
        return None
    role = family["role"]
    if tier == "primary" and role != "test":
        problems.append(
            f"{name}: a primary question needs a test family; {family_id} is {role}"
        )
    if tier in ("retrospective", "dev") and role == "test":
        problems.append(
            f"{name}: family {family_id} is a test family, reserved for the primary "
            "holdout"
        )
    if tier == "retrospective" and family["exposure"] != "exposed":
        problems.append(f"{name}: a retrospective question needs an exposed family")
    return family


def _sources(
    items, name: str, editions: list[str], problems: list[str]
) -> tuple[Source, ...]:
    if not isinstance(items, list) or not items:
        problems.append(f"{name}: sources must be a non-empty list")
        return ()
    out, seen = [], set()
    for item in items:
        if (
            not isinstance(item, dict)
            or not SOURCE_KEYS <= set(item)
            or set(item) - SOURCE_KEYS - OPTIONAL_SOURCE_KEYS
        ):
            problems.append(
                f"{name}: a source has exactly source_id, edition, page and quote "
                "(passage_key and cell optional)"
            )
            continue
        sid = item["source_id"]
        page = item["page"]
        if not _id(sid) or sid in seen:
            problems.append(f"{name}: source IDs must be distinct plain names")
        if item["edition"] not in editions:
            problems.append(
                f"{name}: source {sid} lies outside the question's editions"
            )
        if page is not None and (
            isinstance(page, bool) or not isinstance(page, int) or page < 1
        ):
            problems.append(
                f"{name}: source {sid} needs a PDF page from 1 (or null for a cell)"
            )
        if not _text(item["quote"]):
            problems.append(f"{name}: source {sid} needs a verbatim quote")
        seen.add(sid)
        out.append(
            Source(
                source_id=sid,
                edition=item["edition"],
                page=page,
                quote=item["quote"],
                passage_key=item.get("passage_key"),
            )
        )
    return tuple(out)


def _statements(
    items, name: str, source_ids: set[str], problems: list[str]
) -> tuple[Statement, ...]:
    if not isinstance(items, list) or not items:
        problems.append(f"{name}: required_statements must be a non-empty list")
        return ()
    out, seen = [], set()
    for item in items:
        if not isinstance(item, dict) or set(item) != STATEMENT_KEYS:
            problems.append(
                f"{name}: a required statement has exactly statement_id, text and "
                "sources"
            )
            continue
        sid, cited = item["statement_id"], item["sources"]
        if not _id(sid) or sid in seen:
            problems.append(f"{name}: statement IDs must be distinct plain names")
        if not _text(item["text"]):
            problems.append(f"{name}: statement {sid} is empty")
        if (
            not isinstance(cited, list)
            or not cited
            or any(c not in source_ids for c in cited)
        ):
            problems.append(
                f"{name}: statement {sid} must name at least one of its sources"
            )
            cited = []
        seen.add(sid)
        out.append(Statement(statement_id=sid, text=item["text"], sources=tuple(cited)))
    return tuple(out)


def main(argv: list[str] | None = None) -> int:
    """``validate`` or ``freeze`` a question set file (kept local); exit 2 when it is refused."""

    parser = argparse.ArgumentParser(
        description="Validate or freeze a Z4 question set."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("validate", "check the set against the contract and the split"),
        ("freeze", "check it and write its freeze record once"),
    ):
        command = sub.add_parser(name, help=text)
        command.add_argument("questions", type=Path, help="the question-set JSON file")
    sub.choices["freeze"].add_argument(
        "--record",
        type=Path,
        default=None,
        help="the freeze record (default: <set>.freeze.json)",
    )
    args = parser.parse_args(argv)
    path = require_local(args.questions)
    try:
        if args.command == "validate":
            questions = validate(json.loads(path.read_text(encoding="utf-8")))
            print(f"valid: {len(questions)} questions")
            return 0
        record_path = args.record or path.with_name(f"{path.stem}.freeze.json")
        now = dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat()
        record = freeze(path, require_local(record_path), now=now)
    except QuestionSetInvalid as invalid:
        print("refused:\n" + "\n".join(f"- {p}" for p in invalid.problems))
        return 2
    print(
        f"frozen {record['set_id']} ({record['tier']}): {record['questions']} questions over "
        f"{record['families']} families, SHA-256 {record['questions_sha256']}, record "
        f"{record_path.name}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
