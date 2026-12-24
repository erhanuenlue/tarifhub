"""Build the tables of docs/evidence/2026-12-24-section-reader.md from the committed files and compare.

    python3 docs/evidence/2026-12-24-section-reader/recount.py            # exit 1 on any difference
    python3 docs/evidence/2026-12-24-section-reader/recount.py --write    # write the tables into the page

The counts come from result.json, the sentences from reading.json, the answers and reasons from Erhan's
two files, the names of the ten changes from rule.md. The step at which a sentence was lost or let
through comes from links.json (what the model answered) beside the roles that code gave it afterwards.
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE.parent / "2026-12-24-section-reader.md"
sys.path.insert(0, str(HERE.parents[2] / "tools" / "commentary_rag"))
sys.dont_write_bytecode = True

import change_evidence  # noqa: E402 - from the path above


def load(name: str):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


RESULT, READING, LINKS = load("result.json"), load("reading.json"), load("links.json")["sections"]
ANSWERS = load("44-urteil-erhan.json")["tasks"]
WORDS = (HERE / "begruendung-erhan.md").read_text(encoding="utf-8")
A, B = RESULT["part_a"], RESULT["part_b"]
TASKS = {t["task"]: t for t in READING["tasks"]}
ROWS = {r["task"]: r for r in A["tasks"]}
NAMES = dict(re.findall(r"^\| (A\d\d) \| (.+?) \|", (HERE / "rule.md").read_text(encoding="utf-8"), re.M))
STATUS = {
    "documented": "«Grund genannt»",
    "described": "«beschrieben, Grund nicht genannt»",
    "not_found": "«nicht im Kommentar gefunden»",
}
BOTH = "Satz 5 begründet die verursachergerechtere Umsetzung und beschreibt gleichzeitig die Kürzung."
LATER = "Die Sätze 10–12 erklären Mengenzunahme, Skaleneffekte, Automatisierung und Zentralisierung."
TEN = "Satz 5 identifiziert den Fehler, Satz 6 beschreibt dessen Behebung."
HIS = {  # his reason for a sentence, word for word, where he gave one
    ("A01", "S3"): "Die Sätze 1–4 sind medizinischer Hintergrund.",
    ("A01", "S6"): "Satz 5 liefert den EDI-Entscheid als Voraussetzung, Satz 6 die konkrete Begründung und Aufnahme.",
    ("A05", "S8"): "Satz 8 beschreibt die Anpassung in der AL.",
    ("A06", "S5"): BOTH,
    ("A06", "S9"): "Die Sätze 8–9 betreffen hingegen die Auftragstaxe.",
    ("A06", "S10"): LATER,
    ("A06", "S11"): LATER,
    ("A06", "S12"): LATER,
    ("A07", "S6"): "Satz 6 enthält bereits die vollständige Ursache und die konkrete Änderung von 18 auf 13 Taxpunkte.",
    ("A10", "S5"): TEN,
    ("A10", "S6"): TEN,
}


def in_order(sids) -> list[str]:
    return sorted(sids, key=lambda s: int(s[1:]))


def listed(sids) -> str:
    return ", ".join(in_order(sids)) or "none"


def text(task: str, sid: str) -> str:
    (found,) = [s["text"] for s in READING["sentences"][TASKS[task]["section"]] if s["sid"] == sid]
    return found


def named(task: str) -> dict[str, list[str]]:
    """What the model named for the change in its section: the same for every group of the task."""
    links = [k for k in LINKS[TASKS[task]["section"]]["links"] if k["gid"] in TASKS[task]["groups"]]
    answers = {(tuple(k["change"]), tuple(k["reason"])) for k in links}
    if len(answers) > 1 or (links and len(links) != len(TASKS[task]["groups"])):
        raise ValueError(f"{task}: the model answered differently for its groups")
    change, reason = next(iter(answers), ((), ()))
    return {"statements": list(change), "reasons": list(reason)}


def step(task: str, sid: str, role: str, shown: bool) -> str:
    """At which step the sentence was let through or lost, from the model's answer and the shown roles."""
    model, other = named(task), {"reasons": "statements", "statements": "reasons"}[role]
    words = {"reasons": "as the reason", "statements": "as the description", "background": "as background"}
    roles = READING["groups"][TASKS[task]["groups"][0]]["roles"]
    stands = [r for r in words if [TASKS[task]["section"], sid] in roles[r]]
    if sid not in model[role]:
        if sid in model[other]:
            return f"The model named it for the other role only, {words[other]}. The console shows it there."
        return "The model did not name the sentence."
    said = "for both roles" if sid in model[other] else words[role]
    cue = change_evidence.rationale_cue(text(task, sid))
    if shown:
        why = f"it holds a word that gives a reason («{cue}»)" if role == "reasons" else "it found the change named in it"
        return f"The model named it {said}. Code kept it, because {why}."
    if (role == "reasons" and cue is not None) or not stands:
        raise ValueError(f"{task} {sid}: the stored roles do not show the step")
    why = "it holds no word of the list that gives a reason" if role == "reasons" else "it did not find the change named in it"
    return f"The model named it {said}. Code gave it another role, because {why}. The console shows it {words[stands[0]]}."


def differences(role: str) -> str:
    out = ["| Change | Sentence | He ticked | His reason, word for word | What became of it |", "|---|---|---|---|---|"]
    for shown, key in ((True, "shown_not_confirmed"), (False, "judged_not_shown")):
        for task, row in ROWS.items():
            for sid in row[role][key]:
                ticks = [name for name, k in (("reason", "grund"), ("description", "aenderung")) if sid in ANSWERS[task][k]]
                own = HIS.get((task, sid))
                if own and own not in WORDS:
                    raise ValueError(f"{task} {sid}: not his words")
                quoted = f"«{own}»" if own else "none given for this sentence"
                out.append(
                    f"| {task}, {NAMES[task]} | {sid} «{text(task, sid)}» | {' and '.join(ticks) or 'neither'} | "
                    f"{quoted} | {step(task, sid, role, shown)} |"
                )
    if len(out) - 2 != A[role]["shown_not_confirmed"] + A[role]["judged_not_shown"]:
        raise ValueError(f"{role}: the rows do not add up to result.json")
    return "\n".join(out)


def counts() -> str:
    names = {
        "reasons": "«Grund (direkt)», main result",
        "statements": "«Beschreibt die Änderung»",
        "word_rule": "simple word rule, no model",
    }
    out = ["| Shown as | Shown | Confirmed | Ticked by Erhan | Of these shown |", "|---|---:|---:|---:|---:|"]
    for key, name in names.items():
        n = A[key]
        out.append(
            f"| {name} | {n['shown']} | {n['confirmed']} of {n['shown']} | {n['judged']} | {n['confirmed']} of {n['judged']} |"
        )
    return "\n".join(out)


def changes() -> str:
    def shown(c: dict) -> str:
        return listed(c["confirmed"] + c["shown_not_confirmed"])

    out = [
        "| Change | Positions | Section | Shown as the reason | His reasons | Shown as the description | His descriptions | "
        "Status in the console | Word rule |",
        "|---|---:|---|---|---|---|---|---|---|",
    ]
    for task, r in ROWS.items():
        (state,) = r["status_reader"]
        out.append(
            f"| {task}, {NAMES[task]} | {r['positions']} | {TASKS[task]['section']} | {shown(r['reasons'])} | "
            f"{listed(ANSWERS[task]['grund'])} | {shown(r['statements'])} | {listed(ANSWERS[task]['aenderung'])} | "
            f"{STATUS[state]} | {shown(r['word_rule'])} |"
        )
    return "\n".join(out)


def status() -> str:
    def cell(reader: str, erhan: str) -> str:
        c = A["status"].get(f"reader: {reader}; Erhan: {erhan}", {"changes": 0, "positions": 0})
        return f"{c['changes']} ({c['positions']})"

    said = [set(TASKS[n]["positions"]) for n, r in ROWS.items() if r["status_reader"] == ["documented"]]
    every = [set(t["positions"]) for t in TASKS.values()]
    return "\n".join([
        "| Console | Erhan ticked a reason | Erhan ticked none |",
        "|---|---:|---:|",
        f"| «Grund genannt» | {cell('documented', 'reason')} | {cell('documented', 'no reason')} |",
        f"| another status | {cell('no reason given', 'reason')} | {cell('no reason given', 'no reason')} |",
        "",
        "A position counts once for each of its changes, so the brackets do not count different positions. The five changes with",
        f"«Grund genannt» stand {sum(map(len, said))} times at {len(set.union(*said))} different positions, all ten changes "
        f"{sum(map(len, every))} times at {len(set.union(*every))}.",
    ])


def part_b() -> str:
    names = {"grund": "a reason", "vorgeschichte": "«Vorgeschichte»", "nicht zeigen": "«nicht zeigen», no statement on the role"}

    def by_section(rows: list[dict]) -> str:
        found: dict[str, list[str]] = {}
        for r in rows:
            section, sid = r["sentence"].split("/")
            found.setdefault(section, []).append(sid)
        return "; ".join(f"{section} {listed(sids)}" for section, sids in found.items()) or "none"

    out = [
        "| Position | Shown as the reason | Filed by Erhan as | In his rows filed as a reason | Rows | Sentences of these shown |",
        "|---|---|---|---|---:|---:|",
    ]
    for position, p in B.items():
        filed: dict[str, list[str]] = {}
        for r in p["shown_reasons"]:
            filed.setdefault(names[r["filed_as"]], []).append(r["sentence"].split("/")[1])
        roles = "; ".join(f"{listed(sids)}: {name}" for name, sids in filed.items()) or "not applicable"
        found = sum(r["shown_as_reason"] for r in p["filed_reasons"])
        out.append(
            f"| {position} | {by_section(p['shown_reasons'])} | {roles} | {by_section(p['filed_reasons'])} | "
            f"{len({r['row'] for r in p['filed_reasons']})} | {found} of {len(p['filed_reasons'])} |"
        )
    return "\n".join(out)


BLOCKS = {
    "counts": counts,
    "changes": changes,
    "status": status,
    "part-b": part_b,
    "differences-reasons": lambda: differences("reasons"),
    "differences-statements": lambda: differences("statements"),
}


def main() -> int:
    page, bad, write = PAGE.read_text(encoding="utf-8"), [], "--write" in sys.argv
    for name, build in BLOCKS.items():
        block = re.compile(rf"(<!-- recount: {name} -->\n)(.*?)(\n?<!-- /recount -->)", re.S)
        (found,) = block.finditer(page)
        table = build()
        if write:
            page = page[: found.start()] + found[1] + table + "\n<!-- /recount -->" + page[found.end() :]
        elif found[2] != table:
            bad.append(name)
    if write:
        PAGE.write_text(page, encoding="utf-8")
    print(f"{len(BLOCKS)} tables, {len(bad)} difference(s)", *bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
