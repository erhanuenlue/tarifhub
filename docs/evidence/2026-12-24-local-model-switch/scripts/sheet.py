"""The blind sheet: which statements are eligible, the two groups, the seeded draws, the two files Erhan's
page is built from, and the check that they hold nothing else.

    python sheet.py            # from the exported runs in the scratch folder; offline

``claims`` of the last try of each question of R1, in the arm that stays. A statement is a row once per words
and citations. Group 1: V0 releases it on the judges' word in at least one of the row's places. Group 2:
every other. Left out and counted: what the code confirmed (V1b is never asked about it), what cites nothing,
what Erhan has judged before with the same words and citations, and every statement of a run in which a judge
of V0 failed twice.
"""

from __future__ import annotations

import json
import random
import re
from collections.abc import Mapping, Sequence

import earlier
from design import DRAW_SEED, ORDER_SEED, PART_1, PART_2, ROOT

STRICT_LINE = [  # Erhan's line of 16 December 2026
    "**belegt**: Jede wesentliche Angabe und ihre Verknüpfung steht in den zitierten Passagen.",
    "**teilweise**: Der Kern ist gestützt, aber mindestens ein wesentliches Detail fehlt, ist verschärft, falsch zugeordnet "
    "oder anders verknüpft. Auch: eine weggelassene Einschränkung, Werte ohne ihre Gruppe, ein Ziel als Ergebnis, "
    "«unter anderem» vor einer vollständigen Liste.",
    "**unbelegt**: Die zentrale Behauptung steht nicht in den zitierten Passagen.",
]
PASSAGE = ("passage_id", "edition", "document", "document_sha256", "url", "page", "section", "section_title", "text")
# Names of models, checks and runs: they stand nowhere in the two files.
NAMES = re.compile(
    r"qwen|gemma|mistral|\bgpt\b|gpt-|claude|opus|ollama|openai|anthropic|\bluna\b|\bastra\b|\bV0\b|\bV1[ab]\b|"
    r"\bca-\d{8}T|\b(?:new|old)-r\d", re.IGNORECASE)  # fmt: skip
# What the text around the statements and passages may not say either: where a row comes from, what a check
# said, a count or a proposal. A statement or a passage may use such a word in its own sense.
FRAME = re.compile(
    r"modell|route|lokal|frage|lauf|läufe|gruppe|prüf|freigegeben|zurückgehalten|vorschlag|hinweis|grenz|limit|anzahl|"
    r"\b\d+ (?:zeilen|aussagen)|minuten", re.IGNORECASE)  # fmt: skip


# --- who is eligible, and in which group ---------------------------------------------------------------


def released_by(row: Mapping) -> str | None:
    """Who confirmed a statement before the attribution read the answer as a whole."""
    held = row.get("attribution")
    return held["released_before"] if held else row["confirmed_by"]


def statements(run: Mapping) -> list[dict]:
    """Each claim of a run with who confirmed it and whether the answer released it."""
    rows = {r["index"]: r for r in run["gate"]["statements"] if r["where"] == "claims"}
    return [
        {"run": run["id"], "index": n, "text": c["text"], "citations": list(dict.fromkeys(c["citations"])),
         "by": released_by(rows[n]), "released": rows[n]["released"], "cause": rows[n]["cause"]}
        for n, c in enumerate((run["answer"] or {"claims": []})["claims"])
    ]  # fmt: skip


def eligible(runs: Sequence[Mapping], known: Mapping | None = None) -> dict:
    """The rows by group, sorted by words and citations, and how many places were left out and why."""
    known = earlier.judged() if known is None else known
    left = {"without a citation": 0, "confirmed by code": 0, "judged before": 0, "a judge of V0 failed twice": 0}
    found: dict[tuple, list[dict]] = {}
    for run in runs:
        for s in statements(run):
            if run["judge_failed"]:
                left["a judge of V0 failed twice"] += 1
            elif not s["citations"]:
                left["without a citation"] += 1
            elif s["by"] == "brief":
                left["confirmed by code"] += 1
            elif (earlier.same_words(s["text"]), frozenset(s["citations"])) in known:
                left["judged before"] += 1
            else:
                found.setdefault((s["text"], tuple(s["citations"])), []).append(s)
    groups: dict[int, list[dict]] = {1: [], 2: []}
    for (text, citations), places in sorted(found.items()):
        group = 1 if any(p["released"] and p["by"] == "judges" for p in places) else 2
        members = [{k: p[k] for k in ("run", "index", "released", "cause")} for p in places]
        groups[group].append({"text": text, "citations": list(citations), "group": group, "places": members})
    return {"groups": groups, "left_out": left, "places": sum(map(len, found.values()))}


# --- the draws -------------------------------------------------------------------------------------------


def draw(groups: Mapping[int, Sequence[Mapping]]) -> list[dict]:
    """The rows of both parts in the order Erhan sees them, numbered from 1.

    One generator draws: group 1's share of part 1, group 2's, what one group lacks from the rest of the
    other, then part 2 from the rest of group 1 and after it of group 2. A second one orders each part."""
    draws, orders = random.Random(DRAW_SEED), random.Random(ORDER_SEED)
    rest = {g: list(rows) for g, rows in groups.items()}

    def take(group: int, number: int) -> list[Mapping]:
        chosen = draws.sample(rest[group], min(number, len(rest[group])))
        rest[group] = [r for r in rest[group] if r not in chosen]
        return chosen

    first = [*take(1, PART_1[1]), *take(2, PART_1[2])]
    for other in (1, 2):
        first += take(other, sum(PART_1.values()) - len(first))
    second = take(1, PART_2)
    second += take(2, PART_2 - len(second))
    out = []
    for part, rows in ((1, first), (2, second)):
        orders.shuffle(rows)
        out += [{"part": part, **r} for r in rows]
    return [{"row": n, **r} for n, r in enumerate(out, start=1)]


# --- the two files ------------------------------------------------------------------------------------------


def documents() -> dict[str, dict]:
    """File name and address of every commentary of 2026, by its SHA-256."""
    listed = json.loads((ROOT / "data/manifests/bag-al-commentaries-2026.json").read_text(encoding="utf-8"))
    return {d["sha256"]: {"document": d["path"].rpartition("/")[2], "url": d["source_url"]} for d in listed["sources"]}


def as_json(drawn: Sequence[Mapping], passages: Mapping[str, Mapping]) -> dict:
    """The sheet as data: per row its number, part and words, and the cited passages as the answer had them."""
    files = documents()

    def passage(pid: str) -> dict:
        held = passages[pid]
        both = {**held, **files[held["document_sha256"]]}
        return {k: both[k] for k in PASSAGE}

    return {
        "sheet": "45",
        "rows": [
            {"row": r["row"], "part": r["part"], "statement": r["text"], "passages": [passage(p) for p in r["citations"]]}
            for r in drawn
        ],
    }


def as_markdown(made: Mapping) -> str:
    """The same for readers, Erhan's strict line at the top."""
    lines = ["# Blatt 45", "", "Beurteile jede Aussage nur an den Passagen ihrer eigenen Zeile.", ""]
    lines += [f"- {rule}" for rule in STRICT_LINE]
    part = None
    for r in made["rows"]:
        if r["part"] != part:
            part = r["part"]
            lines += ["", f"## Teil {part}"]
        lines += ["", f"### Zeile {r['row']}", "", f"Aussage: {r['statement']}"]
        for p in r["passages"]:
            title = f" «{p['section_title']}»" if p["section_title"] else ""
            lines += [
                "",
                f"Passage `{p['passage_id']}`, Fassung {p['edition']}, S. {p['page']}, Abschnitt {p['section']}{title}, "
                f"[{p['document']}](<{p['url']}>), SHA-256 `{p['document_sha256']}`:",
                "",
                "> " + p["text"].replace("\n", "\n> "),
            ]
    return "\n".join(lines) + "\n"


# --- the check -------------------------------------------------------------------------------------------------


def problems(made: Mapping, markdown: str, key: Sequence[Mapping], runs: Sequence[Mapping]) -> list[str]:
    """What is wrong with the two files: another field, a forbidden word, the order, a difference between them,
    or a row that is not word for word the statement of exactly the runs its key names."""
    found = []
    if set(made) != {"sheet", "rows"} or made["sheet"] != "45":
        found.append("fields of the sheet")
    numbers = [r["row"] for r in made["rows"]]
    parts = [r["part"] for r in made["rows"]]
    if numbers != list(range(1, len(numbers) + 1)) or parts != sorted(parts) or not set(parts) <= {1, 2}:
        found.append("the order of the rows")
    for r in made["rows"]:
        if list(r) != ["row", "part", "statement", "passages"] or any(tuple(p) != PASSAGE for p in r["passages"]):
            found.append(f"row {r['row']}: another field")
    if as_markdown(made) != markdown:
        found.append("the two files do not say the same")
    said = [markdown, *(p["text"] for r in made["rows"] for p in r["passages"])]
    if hit := sorted({m.group().lower() for m in NAMES.finditer("\n".join(said))}):
        found.append(f"names of a model, a check or a run: {', '.join(hit)}")
    bare = [{**r, "statement": "", "passages": [{**p, "text": "", "document": "", "url": "", "section_title": ""} for p in r["passages"]]}
            for r in made["rows"]]  # fmt: skip
    frame = as_markdown({"sheet": "45", "rows": bare})
    for rule in STRICT_LINE:  # Erhan's own words
        frame = frame.replace(rule, "")
    if hit := sorted({m.group().lower() for m in FRAME.finditer(frame)}):
        found.append(f"words around the rows: {', '.join(hit)}")
    held: dict[tuple, set] = {}
    for run in runs:
        if not run["judge_failed"]:
            for s in statements(run):
                if s["by"] != "brief":
                    held.setdefault((s["text"], tuple(s["citations"])), set()).add((run["id"], s["index"]))
    if [k["row"] for k in key] != numbers:
        found.append("the key names other rows")
    for r, k in zip(made["rows"], key, strict=False):
        said = (r["statement"], tuple(p["passage_id"] for p in r["passages"]))
        if held.get(said) != {(p["run"], p["index"]) for p in k["places"]} or k["part"] != r["part"]:
            found.append(f"row {r['row']}: not the statement of the runs its key names")
    return found
