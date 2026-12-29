"""A finished packet judged again by another judge: the 60 answers of December 2026 a person or their
author has a verdict for, asked once more with one thing changed, the model.

    python3 tools/commentary_rag/z4/z5_rejudge.py check <paths.json>
    python3 tools/commentary_rag/z4/z5_rejudge.py run <paths.json> --pass 1     (then 2, then 3)
    python3 tools/commentary_rag/z4/z5_rejudge.py count <paths.json> --out <folder>

``paths.json`` names 13 local files of the December run and of the second rating, each with its
SHA-256. They hold questions, answers and verdicts: only this command reads them, and it prints and
writes counts, sums, digests, model names, tokens, seconds and cost. An error is printed by its class,
because its message may quote a row.

* ``check`` sends nothing. Every file still has its SHA-256; every request is the one the December
  ledgers hold for ``gpt-6.2-astra`` (``z5_judge`` hashes system, content and schema); and ``count``'s
  code returns the published figures of ``gpt-6.2-astra`` from its stored verdicts.
* ``run`` judges the 40 ordinary answers and then the 20 of the control through ``z5_judge.run_judge``
  and ``z5_reasoning``, one pass at a time, into one new local folder beside the December run, whose
  books hold a pot of USD 25. It refuses unless ``check`` holds, the tree is clean, the commit is on
  GitHub and holds ``rule.md`` with the digests of everything used, and the pass is not complete yet.
  The folder has a fixed place and is found by its name, never given, so no pass can be started
  afresh beside a first one, and one run at a time holds the lock beside it. Every request is
  compared before it leaves with the digest that ``check`` found in the December ledgers.
* ``count`` writes ``results.json`` and, apart from it, ``specialist.json``: sums only. It also counts
  a run made with an earlier version of this file, if that version lies in ``as-measured/`` beside
  ``rule.md`` and is the one the rule lists.

A call without a reply (time-out, connection, 429, 5xx, access refused) failed technically: it is made
once more at the end of its pass. A reply that is cut, refused, invalid or from another model, and a
request the provider rejects, is a missing judgement and is not asked again. A reply or an error is
kept before anything is done with it, so a process that ends right after it leaves nothing to ask again.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import functools
import hashlib
import importlib.metadata
import json
import logging
import os
import statistics
import subprocess
import sys
import warnings
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_books as zb
import z4_live as zl
import z4_questions as zq
import z4_run as zrun
import z4_runner as zr
import z4_scoring as zs
import z5_agreement as za
import z5_judge as zj
import z5_packets as zp
import z5_typed as zt

REPO = Path(__file__).resolve().parents[3]
GITHUB = "https://github.com/erhanuenlue/tarifhub"
RUNS = Path.home() / "Documents" / "Tarif" / "z4-runs"  # the one place of the local run folders
RULE = "docs/evidence/*-judge-remeasure/rule.md"
AS_MEASURED = "as-measured"  # beside rule.md: this file as it ran, when it was corrected afterwards
JUDGES = Path(__file__).with_name("judges-remeasure.json")
MODULES = ("z5_judge.py", "z5_reasoning.py", "z5_agreement.py", "z5_rejudge.py")
OLD = "openai/gpt-6.2-astra"
FILES = ("author_20", "control_judgements", "control_ledger", "control_packet", "control_result",
         "judgements", "ledger", "packet", "reference", "register", "report", "selection",
         "specialist")  # fmt: skip
GROUP = 20  # the reference E1, the author's 20 further answers and the control hold 20 each
# rechecked after the registration of E1 and outside every measure: published with its number in
# section 7 of docs/evidence/2026-12-11-z4-primary-run.md
LEFT_OUT = "X58"
FORMAT = "tarifhub-z5-rejudge/1"
FOLDER = "judge-remeasure-"
LOCK = "judge-remeasure.lock"  # beside the run folders
POT_USD = Decimal("25")
INPUT_CAP = 80_000  # tokens of one request, as in December
PASSES = (1, 2, 3)
AGAIN = 10  # a repeated call of pass n is booked as repetition n + 10
IN_A_ROW = 3  # this many technical failures in a row stop the run
JUDGED, UNUSABLE, FAILED = "judged", "unusable", "failed"
# what the evidence pages of 11 and 26 December 2026 publish for gpt-6.2-astra
DECEMBER = {
    "E1, raw agreement and kappa": "0.90, 0.69",
    "control, ja, teilweise, nein, none": "0, 2, 18, 0",
    "thresholds met, ja and ja or teilweise": "True, True",
}
DECEMBER_SPECIALIST = {
    "specialist, the 20 of E1": "13 of 20, 0.36",
    "specialist, all 40": "24 of 40, 0.21",
}
PROBE = {  # invented: sent before the first of the 60, to see that model and effort are accepted
    "answer_id": "X01",
    "question": "Was gilt laut dem erfundenen Kommentar für die Laborpauschale?",
    "editions": ["2024-07-01"],
    "required_statements": [{"id": "S1", "text": "Die Laborpauschale beträgt 12 Taxpunkte."}],
    "allowed_open_points": ["Der Grund der Höhe ist nicht genannt."],
    "answer": {
        "status": "answered",
        "claims": [{"text": "Die Laborpauschale beträgt 12 Taxpunkte.", "citations": ["toy/p01"]}],
        "missing_evidence": [],
    },
    "cited_sources": [
        {
            "passage_key": "toy/p01",
            "edition": "2024-07-01",
            "page": 1,
            "section": "2.1",
            "text": "Erfundener Text: Die Laborpauschale beträgt 12 Taxpunkte.",
        }
    ],
}


class Refused(Exception):
    """The command does not go on. The message is this module's own and quotes no file."""


@dataclass(frozen=True)
class Material:
    """What the 13 files give. It stays in memory: nothing of it is printed or written."""

    paths: Mapping[str, Path]
    sha256: Mapping[str, str]  # of each file, as it was read and checked
    first: Sequence[str]  # the 40 ordinary answers in packet order
    control: Sequence[str]  # the 20 answers with a planted error in packet order
    e1: Mapping[str, str]  # the author's registered verdicts
    new: Mapping[str, str]  # the author's verdicts of 26 December
    specialist: Mapping[str, str]  # the specialist's verdicts on the same 40

    @property
    def sixty(self) -> list[str]:
        """Every answer of a pass, in the order of the calls."""
        return [*self.first, *self.control]

    def packet_of(self, answer: str) -> Path:
        """The packet file that holds the answer."""
        return self.paths[self._packet_name(answer)]

    def packet_sha256(self, answer: str) -> str:
        """The SHA-256 that packet had when it was checked."""
        return self.sha256[self._packet_name(answer)]

    def _packet_name(self, answer: str) -> str:
        return "packet" if answer in self.first else "control_packet"


def load(paths_file: Path) -> Material:
    """The 13 files, each at its SHA-256, and the 60 answers they give a verdict for."""

    listed = json.loads(Path(paths_file).read_text(encoding="utf-8"))
    if set(listed) != set(FILES):
        raise Refused("paths.json does not list the 13 files of the December run")
    paths = {name: Path(entry["path"]) for name, entry in listed.items()}
    for name in FILES:
        if not paths[name].is_file() or zp.sha256_file(paths[name]) != listed[name]["sha256"]:
            raise Refused(f"the file «{name}» is gone or no longer has its SHA-256")
    packet, digest = zp._packet(paths["packet"])
    control = [item["answer_id"] for item in zp._packet(paths["control_packet"])[0]["items"]]
    rating = zp.load_rating(paths["reference"], packet, digest)
    if listed["reference"]["sha256"] not in {
        entry["sha256"] for entry in zp.read_jsonl(paths["register"])
    }:
        raise Refused("the reference is not the registered one")
    e1 = {entry["answer_id"]: entry["overall"] for entry in rating["ratings"]}
    chosen = json.loads(paths["selection"].read_text(encoding="utf-8"))
    earlier, later = chosen["fachperson"]["frueher"], chosen["fachperson"]["danach"]
    further = chosen["autor"]["antworten"]
    first = [i["answer_id"] for i in packet["items"] if i["answer_id"] in {*e1, *further}]
    if (
        [len(set(group)) for group in (e1, further, control)] != [GROUP] * 3
        or set(earlier) != set(e1)
        or sorted(later) != sorted([*further, *control])
        or len(first) != 2 * GROUP
        or set(first) & {*control, LEFT_OUT}
    ):
        raise Refused("the selection does not name the 20, 20 and 20 answers of the second rating")
    rated = _ratings(paths["specialist"], "specialist", [*earlier, *later])
    return Material(
        paths=paths,
        sha256={name: listed[name]["sha256"] for name in FILES},
        first=first,
        control=control,
        e1=e1,
        new=_ratings(paths["author_20"], "author_20", further),
        specialist={aid: rated[aid] for aid in first},
    )


def _ratings(path: Path, name: str, answers: Sequence[str]) -> dict[str, str]:
    """The verdicts of a result file, in the order its form showed the answers."""

    text = path.read_text(encoding="utf-8-sig")  # words for the reader, then one JSON object
    rows = json.loads(text[text.index("{") : text.rindex("}") + 1])["urteile"]
    if [row["antwort"] for row in rows] != list(range(1, len(answers) + 1)) or any(
        row["urteil"] not in zp.VERDICT_CODES for row in rows
    ):
        raise Refused(f"the file «{name}» does not hold one verdict for each of its answers")
    return {aid: row["urteil"] for aid, row in zip(answers, rows, strict=True)}


# --- the figures -------------------------------------------------------------------------------


def _against(verdicts: Mapping[str, str | None], person: Mapping[str, str]) -> dict:
    """A judge against one person; a missing judgement counts as a disagreement."""

    given = {aid: verdicts[aid] for aid in person}
    versus = za.judge_against_reference(given, person)
    return {
        "answers": versus["n"],
        "same": sum(given[aid] == person[aid] for aid in person),
        "raw_agreement": versus["raw_agreement"],
        "kappa": versus["kappa"],
        "no_judgement": versus["no_judgement"],
    }


def figures(verdicts: Mapping[str, str | None], material: Material) -> dict:
    """One judge's figures against the author and on the control, from its 60 verdicts (None: no
    judgement). Rows of a table: the author; columns: the judge; both ja, teilweise, nein."""

    groups = {"e1": material.e1, "new_20": material.new, "all_40": {**material.e1, **material.new}}
    result: dict = {}
    for name, author in groups.items():
        pairs = Counter((author[aid], verdicts[aid]) for aid in author)
        result[name] = {
            **_against(verdicts, author),
            "table": [[pairs[a, j] for j in zp.VERDICT_CODES] for a in zp.VERDICT_CODES],
            "no_judgement_by_row": [pairs[a, None] for a in zp.VERDICT_CODES],
        }
    rejected = result["all_40"]["table"][zp.VERDICT_CODES.index("nein")]
    result["author_nein"] = {
        "answers": sum(author == "nein" for author in groups["all_40"].values()),
        **dict(zip(zp.VERDICT_CODES, rejected, strict=True)),
    }
    control = zrun._accepted(
        {aid: verdicts[aid] for aid in material.control}, result["e1"]["kappa"]
    )
    meets = {rule: decision["reliable"] for rule, decision in control["decision"].items()}
    result["control"] = {
        **{code: control["counts"][code] for code in zp.VERDICT_CODES},
        "no_judgement": control["counts"][zs.NONE],
        "valid": control["valid"],
        "accepted": {
            rule: sum(control["counts"][code] for code in accepting)
            for rule, accepting in zrun.ACCEPTING.items()
        },
        "false_acceptance": control["false_acceptance"],
    }
    result["meets_thresholds"] = {**meets, "both": all(meets.values())}
    return result


def against_specialist(verdicts: Mapping[str, str | None], material: Material) -> dict:
    """The same judge against the specialist, on the 20 of E1 and on all 40."""

    rated = material.specialist
    return {
        "e1": _against(verdicts, {aid: rated[aid] for aid in material.e1}),
        "all_40": _against(verdicts, rated),
    }


def _december(material: Material) -> dict[str, str | None]:
    """The stored verdicts of gpt-6.2-astra on the 60, once the run's own report gives the same."""

    verdicts: dict[str, str | None] = {}
    for file, answers in (("judgements", material.first), ("control_judgements", material.control)):
        judges = json.loads(material.paths[file].read_text(encoding="utf-8"))["r1"]["reasoning"]
        (name,) = [n for n, held in judges.items() if held["record"]["judge"]["model"] == OLD]
        verdicts |= zrun._overall(judges[name]["judgements"], answers)
    again = figures(verdicts, material)
    report, result = (
        json.loads(material.paths[file].read_text(encoding="utf-8"))["judges"][name]
        for file in ("report", "control_result")
    )
    counts = {code: again["control"][code] for code in zp.VERDICT_CODES}
    if report["against_reference"]["kappa"] != again["e1"]["kappa"] or any(
        result["counts"][code] != n for code, n in counts.items()
    ):
        raise Refused("the December report gives other figures than its stored verdicts")
    return verdicts


# --- check -------------------------------------------------------------------------------------


def _digest(system: str, content: str, schema: Mapping) -> str:
    """The digest ``z5_judge._judge_one`` books for a request; it holds no model."""

    body = json.dumps(
        {"system": system, "content": content, "schema": schema}, ensure_ascii=False, sort_keys=True
    )
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def request_sha256(item: Mapping) -> str:
    """The digest of this answer's request."""

    return _digest(zj.JUDGE_SYSTEM, zj.judge_content(item), zj.judge_schema(item))


def _requests(material: Material) -> dict[str, str]:
    """The digest of each of the 60 requests, from the packets as they are."""

    digests: dict[str, str] = {}
    for packet, answers in (("packet", material.first), ("control_packet", material.control)):
        items = {i["answer_id"]: i for i in zp._packet(material.paths[packet])[0]["items"]}
        digests |= {aid: request_sha256(items[aid]) for aid in answers}
    return digests


def _same_requests(material: Material, now: Mapping[str, str]) -> dict[str, int]:
    """How many of the 40 and of the 20 requests are, by digest, those of December."""

    same = {}
    for group, packet, ledger, answers in (
        ("answers", "packet", "ledger", material.first),
        ("control", "control_packet", "control_ledger", material.control),
    ):
        digest = zp.sha256_file(material.paths[packet])
        booked = {
            event["cell"]: event["request_sha256"]
            for event in zb.read(material.paths[ledger])
            if event["event"] == "reserve"
        }
        same[group] = sum(
            booked.get(f"{digest[:16]}/{aid}/{OLD}") == now[aid] for aid in answers
        )
    return same


def _judge_config() -> dict:
    """The one judge of the re-measurement; every setting but its name and model is December's."""

    (new,) = zrun.load_judges(JUDGES)["reasoning"]
    (old,) = [j for j in zrun.load_judges(zrun.PROTECTED_JUDGES)["reasoning"] if j["model"] == OLD]
    other = {k for k in {*old, *new} if old.get(k) != new.get(k)} - {"name", "model", "source"}
    if other:
        raise Refused(f"the judges file differs from December in {', '.join(sorted(other))}")
    return new


def _shown(verdicts: Mapping[str, str | None], material: Material) -> tuple[dict, dict]:
    """A judge's figures as the December pages write them, the specialist's apart."""

    own, other = figures(verdicts, material), against_specialist(verdicts, material)
    e1, control, meets = own["e1"], own["control"], own["meets_thresholds"]
    values = (
        f"{e1['raw_agreement']:.2f}, {e1['kappa']:.2f}",
        ", ".join(str(control[k]) for k in (*zp.VERDICT_CODES, "no_judgement")),
        ", ".join(str(meets[rule]) for rule in zrun.ACCEPTING),
    )
    pairs = [f"{g['same']} of {g['answers']}, {g['kappa']:.2f}" for g in other.values()]
    return (
        dict(zip(DECEMBER, values, strict=True)),
        dict(zip(DECEMBER_SPECIALIST, pairs, strict=True)),
    )


def check(material: Material, say: Callable[..., None] = print) -> dict[str, str]:
    """Both proofs that only the model differs; refused when one does not hold. Returns the digest
    of each request, which is December's: the packets are not read again to say what is checked."""

    judge = _judge_config()
    say(f"files: {len(FILES)} of {len(FILES)} have the SHA-256 of paths.json")
    requests = _requests(material)
    same = _same_requests(material, requests)
    for group, answers in (("answers", material.first), ("control", material.control)):
        say(f"same requests as {OLD} in December, {group}: {same[group]} of {len(answers)}")
    shown = _shown(_december(material), material)
    for name, value in {**shown[0], **shown[1]}.items():
        say(f"December again, {name}: {value}")
    if same != {"answers": len(material.first), "control": len(material.control)}:
        raise Refused("a request differs from December: something other than the model changed")
    if shown != (DECEMBER, DECEMBER_SPECIALIST):
        raise Refused("the arithmetic does not return the published figures of December")
    say(f"both proofs hold; the judge is {judge['model']}, effort {judge['effort']}")
    return requests


def listed(material: Material) -> dict[str, str]:
    """What rule.md lists, by name: the digests of the inputs, the instruction and the code."""

    here = Path(__file__).resolve().parent
    return {
        "packet of the 60 answers": zp.sha256_file(material.paths["packet"]),
        "packet of the control": zp.sha256_file(material.paths["control_packet"]),
        "reference E1": zp.sha256_file(material.paths["reference"]),
        "author's file of 26 December": zp.sha256_file(material.paths["author_20"]),
        "specialist's file": zp.sha256_file(material.paths["specialist"]),
        "selection": zp.sha256_file(material.paths["selection"]),
        "system prompt": zj.prompt_sha256(),
        JUDGES.name: zp.sha256_file(JUDGES),
        **{name: zp.sha256_file(here / name) for name in MODULES},
        "LiteLLM": zrun.LITELLM.partition("==")[2],
    }


def rule(material: Material, *, finished: bool = False) -> Path:
    """rule.md, once it lists every input and module as it is now. For a finished run this file may
    be a later version: the one that ran, kept beside rule.md, is then held against the rule."""

    found = sorted(REPO.glob(RULE))
    if len(found) != 1:
        raise Refused(f"{len(found)} files {RULE}: exactly one is needed")
    rows = found[0].read_text(encoding="utf-8").splitlines()
    values, name = listed(material), Path(__file__).name
    if finished and (ran := found[0].parent / AS_MEASURED / name).is_file():
        values[name] = zp.sha256_file(ran)
    for name, value in values.items():
        if f"| {name} | `{value}` |" not in rows:
            raise Refused(f"rule.md does not list «{name}» as it is now")
    return found[0]


def _git(*args: str) -> str:
    done = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise Refused(f"git {args[0]} failed")
    return done.stdout.strip()


def published(rule_path: Path) -> str:
    """The commit, once the tree is clean, the commit holds the rule and GitHub holds the commit."""

    if _git("status", "--porcelain"):
        raise Refused("the tree is dirty: commit first")
    if not _git("ls-tree", "--name-only", "HEAD", str(rule_path.relative_to(REPO))):
        raise Refused("rule.md is not in this commit")
    head = _git("rev-parse", "HEAD")
    if head not in {line.split("\t")[0] for line in _git("ls-remote", GITHUB).splitlines()}:
        raise Refused("this commit is not on GitHub: push it first")
    return head


# --- run ---------------------------------------------------------------------------------------


@contextlib.contextmanager
def _alone() -> Iterator[None]:
    """One run at a time, whichever file names its paths: the lock lies where the run folders do."""

    with (RUNS / LOCK).open("a", encoding="utf-8") as held:
        try:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as taken:
            raise Refused("another run is going on") from taken
        yield


class Wire:
    """``litellm.completion`` with a memory of its last call: the reply, or what it raised.
    ``run_judge`` swallows an exception, so its class is kept here; its message is not."""

    def __init__(self, call: Callable) -> None:
        self._call = call
        self.expect("", lambda kind, what: None)

    def expect(self, digest: str, keep: Callable[[str, dict], None]) -> None:
        """The only request the next call may send, and where its reply or failure is kept at once."""
        self._digest, self._keep = digest, keep
        self.reply: dict | None = None
        self.failure: dict | None = None
        self.altered = False

    def completion(self, **request):
        """One call; an exception goes on to ``run_judge`` as it came."""
        system, user = (message["content"] for message in request["messages"])
        schema = request["response_format"]["json_schema"]["schema"]
        if _digest(system, user, schema) != self._digest:
            self.altered = True
            raise Refused("not the checked request")  # run_judge swallows it: ``_ask`` stops
        try:
            response = self._call(**request)
        except Exception as error:
            status = getattr(error, "status_code", None)
            self.failure = {
                "class": type(error).__name__,
                "status": status if isinstance(status, int) else None,
                "technical": status not in (400, 422),  # these two reject the request itself
            }
            self._keep("failure", self.failure)
            raise
        choice = (getattr(response, "choices", None) or [None])[0]
        self.reply = {
            "id": getattr(response, "id", None),
            "model": str(getattr(response, "model", "") or ""),
            "finish_reason": getattr(choice, "finish_reason", None),
            "content": getattr(getattr(choice, "message", None), "content", None),
        }
        self._keep("reply", self.reply)
        return response


def _withheld(reply: Mapping, model: str) -> str | None:
    """Why the text of a reply is not read as a judgement, as ``z5_reasoning`` decides it; None
    when it is read."""

    if not zt.pinned(reply["model"], model):
        return "another model"
    if reply["finish_reason"] == "length":
        return "cut"
    return None if reply["finish_reason"] == "stop" and reply["content"] else "refused"


def _ask(  # noqa: PLR0913 - one answer, its judge, its books and which call it is
    wire: Wire, judge: zj.Judge, packet: Path, answer: str, *, books: zb.Books, folder: Path,
    repeat: int, digest: str, checked: str,
) -> dict:  # fmt: skip
    """One answer judged through ``run_judge``: the row its pass keeps, raw reply included.
    ``checked`` is the packet's SHA-256: the books name a call by it, so under other bytes the
    same request could be booked, and sent, a second time."""

    held = packet.read_bytes()
    if hashlib.sha256(held).hexdigest() != checked:
        raise Refused("the packet is not the one that was checked: nothing was sent")
    packet = folder / "packet-in-use.json"  # the checked bytes, for ``run_judge`` reads them itself
    packet.write_bytes(held)
    parsed, packet_sha256 = zp._packet(packet)
    cell = f"{packet_sha256[:16]}/{answer}/{judge.model}" + (f"/r{repeat}" if repeat > 1 else "")
    wire.expect(digest, lambda kind, what: _keep(folder, "replies", {"cell": cell, kind: what}))
    sent_at = zr._now()
    done = zj.run_judge(
        packet,
        judge,
        generator_family=zl.ClaudeGenerator.family,
        books=books,
        run_id=folder.name,
        max_input_tokens=INPUT_CAP,
        repeat=repeat,
        answer_ids=[answer],
    )
    record, judgement = done["record"], done["judgements"][answer]
    if wire.altered:
        raise Refused("a request is not the one that was checked: it was not sent")
    if record["stopped"]:
        raise Refused(f"the books stopped the run: {record['stopped']}")
    reply, failure = wire.reply, wire.failure
    (call,) = record["calls"] or [None]
    if record["not_run"]:  # booked by a process that ended before its pass kept the row
        kept = [row for row in _rows(folder, "replies") if row["cell"] == cell]
        if kept:
            reply, failure = kept[-1].get("reply"), kept[-1].get("failure")
            call = _booked(books, cell)
        else:
            failure = {"class": "Interrupted", "status": None, "technical": True}
        if reply is not None and _withheld(reply, judge.model) is None:
            (item,) = [i for i in parsed["items"] if i["answer_id"] == answer]
            judgement = zj.parse_judgement(reply["content"], item)
    if judgement is not None:
        outcome, reason = JUDGED, None
    elif reply is not None:
        outcome, reason = UNUSABLE, _withheld(reply, judge.model) or "invalid"
    elif failure is None:
        raise Refused("an answer is longer than the input cap")
    else:
        outcome, reason = (FAILED if failure["technical"] else UNUSABLE), failure["class"]
    return {
        "answer_id": answer,
        "outcome": outcome,
        "reason": reason,
        "judgement": judgement,
        "reply": reply,
        "failure": failure,
        "call": call,
        "sent_at": sent_at,
        "answered_at": zr._now(),
    }


def _booked(books: zb.Books, cell: str) -> dict:
    """What the books hold of a call whose row was lost: its cost and usage, no seconds."""

    events = [e for e in zb.read(books.path) if e.get("call_id") == f"{cell}/call1"]
    last = events[-1]
    cost = last["cost_micro_usd"] if last["event"] == "settle" else last["reserved_micro_usd"]
    return {"cost_micro_usd": cost, "usage": last.get("usage"), "latency_s": None}


def _rows(folder: Path, name: str) -> list[dict]:
    path = folder / f"{name}.jsonl"
    return zp.read_jsonl(path) if path.exists() else []


def _keep(folder: Path, name: str, row: Mapping) -> None:
    with (folder / f"{name}.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def _pending(rows: Sequence[Mapping], answers: Sequence[str], attempt: int) -> list[str]:
    """The answers a pass still asks: never asked, or failed technically and not asked again."""

    asked = Counter(row["answer_id"] for row in rows)
    failed = {row["answer_id"] for row in rows if row["outcome"] == FAILED}
    if attempt == 1:
        return [aid for aid in answers if not asked[aid]]
    return [aid for aid in answers if asked[aid] == 1 and aid in failed]


def _complete(rows: Sequence[Mapping], answers: Sequence[str]) -> bool:
    return not _pending(rows, answers, 1) and not _pending(rows, answers, 2)


def _folder() -> Path | None:
    """The one folder of the re-measurement, or None before pass 1."""

    found = sorted(RUNS.glob(FOLDER + "*"))
    if len(found) > 1:
        raise Refused(f"{len(found)} folders {FOLDER}* beside the December run: one is allowed")
    return found[0] if found else None


def _opened(material: Material, folder: Path | None, number: int, head: str, rule_path: Path) -> Path:
    """The folder of the run, new with pass 1; later passes only after the earlier ones and only
    under the rule the run began with."""

    digest = zp.sha256_file(rule_path)
    if folder is None:
        if number != PASSES[0]:
            raise Refused(f"pass {number} comes after pass {number - 1}")
        folder = zq.require_local(RUNS / f"{FOLDER}{zr._stamp()}")
        folder.mkdir()
        begun = {"format": FORMAT, "run_id": folder.name, "commit": head, "rule_sha256": digest}
        (folder / "run.json").write_bytes(zp.render(begun))
        return folder
    _same_rule(folder, digest)
    for n in PASSES:
        done = _complete(_rows(folder, f"pass-{n}"), material.sixty)
        if n < number and not done:
            raise Refused(f"pass {n} is not complete")
        if n == number and done:
            raise Refused(f"pass {n} is complete: no pass is run twice")
    return folder


def _same_rule(folder: Path, digest: str) -> dict:
    begun = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    if begun["rule_sha256"] != digest:
        raise Refused("rule.md is not the one this run began under")
    return begun


def _probe(folder: Path, ask: Callable[..., dict], say: Callable[..., None]) -> None:
    """One invented answer before the first of the 60; the run ends here unless it is judged."""

    before = _rows(folder, "probe")
    if any(row["outcome"] == JUDGED for row in before):
        return
    if any(row["outcome"] == UNUSABLE for row in before):
        raise Refused("the invented answer was sent and not judged: the measurement ended there")
    packet = folder / "probe-packet.json"
    packet.write_bytes(zp.render({"format": zp.PACKET_FORMAT, "items": [PROBE]}))
    row = ask(packet, PROBE["answer_id"], repeat=len(before) + 1, digest=request_sha256(PROBE),
              checked=zp.sha256_file(packet))  # fmt: skip
    _keep(folder, "probe", row)
    if row["outcome"] != JUDGED:
        returned = (row["reply"] or {}).get("model")
        raise Refused(f"the invented answer was not judged ({row['reason']}, model {returned}); "
                      "none of the 60 was sent")  # fmt: skip
    say(f"the invented answer was judged; model returned: {row['reply']['model']}")


def run(
    paths_file: Path,
    number: int,
    *,
    completion: Callable,
    version: str,
    say: Callable[..., None] = print,
) -> None:
    """One pass over the 60 answers, continued where a stopped one ended."""

    with _alone():
        material = load(paths_file)
        checked = check(material, say)
        rule_path = rule(material)
        head = published(rule_path)
        config, settings = zrun.load_judges(JUDGES), _judge_config()
        if f"litellm=={version}" != zrun.LITELLM:
            raise Refused(f"LiteLLM {version} is installed; December ran {zrun.LITELLM}")
        folder = _opened(material, _folder(), number, head, rule_path)
        wire = Wire(completion)
        judge = zrun.live_judges(wire, config, version=version)["reasoning"][settings["name"]]
        ask = functools.partial(
            _ask,
            wire,
            judge,
            books=zb.Books(
                zb.judge_ledger(zrun._provider(settings["key"])),
                limit_usd=POT_USD,
                folder=folder / "books",
            ),
            folder=folder,
        )
        if number == PASSES[0]:
            _probe(folder, ask, say)
        name, silent = f"pass-{number}", 0
        for attempt in (1, 2):
            for answer in _pending(_rows(folder, name), material.sixty, attempt):
                row = ask(
                    material.packet_of(answer),
                    answer,
                    repeat=number if attempt == 1 else number + AGAIN,
                    digest=checked[answer],
                    checked=material.packet_sha256(answer),
                )
                _keep(folder, name, {**row, "attempt": attempt, "commit": head})
                if row["outcome"] != JUDGED:
                    say(f"pass {number}: one answer {row['outcome']} ({row['reason']})")
                silent = silent + 1 if row["outcome"] == FAILED else 0
                if silent == IN_A_ROW:
                    raise Refused(f"{silent} technical failures in a row: the run stops")
                asked = len({r["answer_id"] for r in _rows(folder, name)})
                if attempt == 1 and asked % 10 == 0:
                    say(f"pass {number}: {asked} of {len(material.sixty)} answers asked")
        say(f"pass {number} is complete")


@contextlib.contextmanager
def silenced() -> Iterator[Callable[..., None]]:
    """Only this command's own lines reach the terminal: LiteLLM prints help texts, and a warning
    of its response classes can quote a reply."""

    out = sys.stdout
    logging.disable(logging.CRITICAL)
    try:
        with (
            open(os.devnull, "w", encoding="utf-8") as nowhere,
            warnings.catch_warnings(),
            contextlib.redirect_stdout(nowhere),
            contextlib.redirect_stderr(nowhere),
        ):
            warnings.simplefilter("ignore")
            yield functools.partial(print, file=out, flush=True)
    finally:
        logging.disable(logging.NOTSET)


# --- count -------------------------------------------------------------------------------------


def _calls(rows: Sequence[Mapping]) -> dict:
    """What a pass's calls were: times, tokens, seconds, cost, failures; no answer is named."""

    replied = [row for row in rows if row["reply"] is not None]
    usage = [row["call"].get("usage") or {} for row in replied]
    seconds = [row["call"]["latency_s"] for row in replied if row["call"]["latency_s"] is not None]
    second = {row["answer_id"]: row for row in rows if row["attempt"] == 2}
    failed = [row for row in rows if row["outcome"] == FAILED and row["attempt"] == 1]
    return {
        "first_call": rows[0]["sent_at"],
        "last_reply": rows[-1]["answered_at"],
        "calls": len(rows),
        "replies": len(replied),
        "technical_failures": [
            {
                "class": row["reason"],
                "repeated": second[row["answer_id"]]["outcome"],
                "repeated_class": second[row["answer_id"]]["reason"],
            }
            for row in failed
        ],
        "unusable": dict(sorted(Counter(
            row["reason"] for row in rows if row["outcome"] == UNUSABLE).items())),  # fmt: skip
        "models_returned": dict(sorted(Counter(row["reply"]["model"] for row in replied).items())),
        "input_tokens": sum(u.get("input_tokens") or 0 for u in usage),
        "output_tokens": sum(u.get("output_tokens") or 0 for u in usage),
        "seconds": {  # None: no call of the pass has a measured time
            "median": round(statistics.median(seconds), 1) if seconds else None,
            "max": round(max(seconds), 1) if seconds else None,
            "sum": round(sum(seconds)) if seconds else None,
        },
        "cost_micro_usd": sum(row["call"]["cost_micro_usd"] for row in replied),
    }


def count(paths_file: Path, out: Path, say: Callable[..., None] = print) -> list[Path]:
    """results.json and specialist.json from the stored judgements of three complete passes."""

    material = load(paths_file)
    same = _same_requests(material, check(material, say))
    rule_path, folder = rule(material, finished=True), _folder()
    if folder is None:
        raise Refused("no pass has run")
    begun = _same_rule(folder, zp.sha256_file(rule_path))
    rows = {n: _rows(folder, f"pass-{n}") for n in PASSES}
    given = {}
    for n in PASSES:
        if not _complete(rows[n], material.sixty):
            raise Refused(f"pass {n} is not complete")
        last = {row["answer_id"]: row for row in rows[n]}  # a repeated call follows the failed one
        given[n] = {aid: (last[aid]["judgement"] or {}).get("overall") for aid in material.sixty}
    december, settings = _december(material), _judge_config()
    passes = [
        {"pass": n, **figures(given[n], material), "calls": _calls(rows[n])} for n in PASSES
    ]
    probe = _rows(folder, "probe")
    events = zb.read(folder / "books" / zb.judge_ledger(zrun._provider(settings["key"])))
    began = dt.datetime.fromisoformat(rows[PASSES[0]][0]["sent_at"])
    results = {
        "format": FORMAT,
        "day": began.astimezone(ZoneInfo("Europe/Zurich")).date().isoformat(),
        "judge": {k: settings[k] for k in ("model", "effort", "max_output_tokens")},
        "litellm": zrun.LITELLM.partition("==")[2],
        "run": {"commit": begun["commit"], "rule_sha256": begun["rule_sha256"]},
        "tables": "rows: the author; columns: the judge; both in the order ja, teilweise, nein",
        "thresholds": {"kappa_min": za.KAPPA_MIN, "false_acceptance_max": za.FALSE_ACCEPTANCE_MAX},
        "same_requests_as_december": same,
        "december": {"model": OLD, "day": "2026-12-11", **figures(december, material)},
        "passes": passes,
        "meets_both_thresholds": {
            "passes": sum(p["meets_thresholds"]["both"] for p in passes),
            "of": len(passes),
        },
        "same_verdict_in_every_pass": {
            "answers": sum(
                len({given[n][aid] for n in PASSES}) == 1 and given[PASSES[0]][aid] is not None
                for aid in material.sixty
            ),
            "of": len(material.sixty),
        },
        "pass_1_like_december": {
            "answers": sum(
                given[PASSES[0]][aid] == december[aid] and december[aid] is not None
                for aid in material.sixty
            ),
            "of": len(material.sixty),
        },
        "invented_answer": {
            "calls": len(probe),
            "models_returned": sorted({row["reply"]["model"] for row in probe if row["reply"]}),
            "cost_micro_usd": sum((row["call"] or {}).get("cost_micro_usd", 0) for row in probe),
        },
        "books": {
            "calls": sum(event["event"] == "reserve" for event in events),
            "booked_micro_usd": zb._committed(events),
            "booked_without_a_reply_micro_usd": zb._committed(events) - sum(
                event["cost_micro_usd"] for event in events
                if event["event"] == "settle" and event["basis"] == "usage"
            ),
            "pot_micro_usd": zb.micro(POT_USD),
        },
    }  # fmt: skip
    specialist = {
        "format": FORMAT,
        "december": {"model": OLD, **against_specialist(december, material)},
        "passes": [{"pass": n, **against_specialist(given[n], material)} for n in PASSES],
    }
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, data in (("results.json", results), ("specialist.json", specialist)):
        (out / name).write_bytes(zp.render(data))
        written.append(out / name)
        say(f"{name}: SHA-256 {zp.sha256_file(out / name)}")
    return written


def main(argv: list[str] | None = None) -> int:
    """``check``, ``run --pass N`` or ``count --out FOLDER``; exit 2 when refused, 1 on an error."""

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    commands = {name: sub.add_parser(name) for name in ("check", "run", "count")}
    for command in commands.values():
        command.add_argument("paths", type=Path, help="paths.json: the 13 files, each at its hash")
    commands["run"].add_argument("--pass", dest="number", type=int, choices=PASSES, required=True)
    commands["count"].add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            material = load(args.paths)
            check(material)
            for name, value in listed(material).items():
                print(f"| {name} | `{value}` |")
        elif args.command == "count":
            count(args.paths, args.out)
        else:
            key = _judge_config()["key"]
            if not os.environ.get(key):
                raise Refused(f"not set: {key}")
            with silenced() as say:
                import litellm  # noqa: PLC0415 - only a live run needs the client

                run(
                    args.paths,
                    args.number,
                    completion=litellm.completion,
                    version=importlib.metadata.version("litellm"),
                    say=say,
                )
    except Refused as refused:
        print(f"refused: {refused}")
        return 2
    except KeyboardInterrupt:
        print("interrupted")
        return 1
    except Exception as error:  # noqa: BLE001 - its message may quote a protected row
        print(f"failed: {type(error).__name__}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
