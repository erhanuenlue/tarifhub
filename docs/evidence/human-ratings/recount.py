"""Counts the committed sheets behind entries 9 to 17, 21 to 43 and 46 to 52 and compares them with the page.

    python3 docs/evidence/human-ratings/recount.py

Every count becomes the phrase the page uses, with its place: the opening, the entry's row of the
overview, the entry's own section or the list of overlaps. In each place the phrase has to stand,
and no phrase of the same words may stand there with another number. So a changed mark and a changed
number on the page both end with exit 1. A sheet that contradicts its own copy, key or label file
raises an error, which is exit 1 too. Entry 15 is counted by its own count_sheet.py, entry 21 by the
counting function of its own recount. The filled sheets of entries 24 and 25 are compared row by row
with the blank ones, with the file of the verdicts and, where a row keeps an earlier verdict, with the
sheet of entry 12. Entry 29 is counted from the file of Erhan's marks, which has to agree with the list
of all 132 rows; what that list alone holds, the rows data set V2 keeps, is counted there. Entry 30 is counted
from Erhan's answers beside the committed copy of what the section reader shows, entry 31 from the text he
pasted, the key of the sheet and the logged answers of the second check. Entries 32 and 33 are counted from
his answers to the two sheets of 24 December, entry 34 from the one of 25 December and his message, each file only with the
SHA-256 it was handed over with; his remarks stand on the page word for word. Of entry 34 the texts he worded himself are looked
for in his message and in the approvals file, and the two he refused stand there as refused. Entry 16 has an addendum: the
log of the three passes over its 51 statements is counted here with code of its own and compared with results.json, and
results.json with the addendum, with the tables and the drawing of the evidence page and with that page's sentences. Its
controls are looked for on the sheet of entry 12, by their words and their citations.
Entries 35 and 36 are counted from what he exported for the two sets of search questions, compared with the frozen sets.
Entry 37 is counted from his pasted result with the script of the comparison, which was committed before the first request; the orders and the drawn
sides are held to the hashes committed before the verdict.
Entries 38 to 40 and 42 are counted by the recount of their evidence page, which holds each export to the draw, to the hashes of that round and to the numbers
in his message. Entry 41 is counted from his answers to the sheet of sentences, entry 43 by the recount of its page, which runs the rule's own script again.
Entry 46 is counted like entry 28, from the one line of his verdict. Entry 47 is counted from his export beside the cases of the experiment.
Entry 48 is counted from his export alone. Entry 49 is counted from his three exports with the keys of the two sheets.
Entry 50 is counted from his export beside the cases of the measurement, whose SHA-256 the export names.
Entry 51 is counted from his three exports, one per round. Each has to name the rule that is committed.
Entry 52 is counted from his export with the key of the sheet, and compared with the count of its page.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent
JUDGE = EVIDENCE / "2026-12-16-judge-v2"
LIVE = EVIDENCE / "2026-12-20-agent-live"
WAYS = EVIDENCE / "2026-12-21-search-ways"
SENTENCES = EVIDENCE / "2026-12-22-missing-sentences"
SECTIONS = EVIDENCE / "2026-12-23-section-sentences"
WHOLE = EVIDENCE / "2026-12-23-section-2-5"
AGAIN = EVIDENCE / "2026-12-23-two-sentences"
FIRST = EVIDENCE / "2026-12-23-reader-first"
READER = EVIDENCE / "2026-12-24-section-reader"
SWITCH = EVIDENCE / "2026-12-24-local-model-switch"
CHANGED = EVIDENCE / "2026-12-24-all-changed-positions"
SHORT = EVIDENCE / "2026-12-25-short-answers"
CAUSAL = EVIDENCE / "2026-12-25-causal-judges"
SEARCH = EVIDENCE / "2026-12-25-search-questions"
ORDER = EVIDENCE / "2026-12-26-model-order"
SECOND = EVIDENCE / "2026-12-25-second-round-fixes"
ANSWERS = EVIDENCE / "2026-12-26-product-answers"
FORTY = EVIDENCE / "2026-12-26-forty-sentences"
PLAIN = EVIDENCE / "2026-12-27-plain-console"
REVIEW = EVIDENCE / "2026-12-28-reason-review"
CASES = EVIDENCE.parents[1] / "experiments/reason-review/data/cases.json"
CONTEXT = EVIDENCE / "2026-12-29-context-search"
MORE = EVIDENCE / "2026-12-29-judge-more-answers"
LARGER = EVIDENCE / "2026-12-29-reviewed-reader"
ROUNDS = EVIDENCE / "2026-12-30-short-answers-judged"
OWN = EVIDENCE / "2026-12-31-own-section-first"
PLACES = EVIDENCE / "2026-12-16-source-place"
FRESH = EVIDENCE / "2026-12-17-judge-v2-evaluation/live"
S2 = JUDGE / "erhan/facts-guard-mixed-erhan-final.md"
VERDICTS = HERE / "open-sheets-erhan.json"
MARKS = EVIDENCE.parents[1] / "tools/commentary_rag/extractor_v2_marks.json"
LABELS = EVIDENCE.parents[1] / "tools/commentary_rag/extractor_v2_rows.json"
IN_EFFECT = "23. Dezember"  # the day of the approval sheet in effect; a later state needs a copy of this one
DECIDED_AGAIN = ("Z18",)  # the rows Erhan decided a second time after the state with 42 rows
DECIDED_SINCE = ("Z48", "Z53")  # the rows he decided a second time after the first state with 53 rows; they name the one in effect

OPENING, ROW, SECTION, OVERLAP = "Was die Bewertungen zeigen", "row", "section", "Überschneidungen"
BOTH = (ROW, SECTION)
NAMES = {"supported": "belegt", "partly": "teilweise", "false": "unbelegt"}
ORIGIN = {"new": "neu", "carried": "übernommen vom 16. Dezember"}


# --- reading -----------------------------------------------------------------------------------------


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def data(path: Path):
    return json.loads(text(path))


def cells(sheet: str, first: str) -> list[list[str]]:
    """The cells of every table row whose first cell matches ``first``."""
    split = ([c.strip() for c in line.split("|")[1:-1]] for line in sheet.splitlines() if line.startswith("|"))
    return [row for row in split if re.fullmatch(first, row[0])]


def blocks(sheet: str, heading: str) -> dict[str, str]:
    """Block ID to block text, for headings such as ``## Z01``."""
    parts = re.split(rf"^#+ `?({heading})\b", sheet, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def one(pattern: str, block: str) -> str:
    """The single match of ``pattern``: a second or a missing mark is an error."""
    (found,) = re.findall(pattern, block, flags=re.MULTILINE)
    return found.strip()


def same(what: str, left, right) -> None:
    if left != right:
        raise ValueError(f"{what} differ")


def three(c: Counter, last: str = "unbelegt") -> str:
    if set(c) - {"belegt", "teilweise", last}:
        raise ValueError(f"unknown verdict in {dict(c)}")
    return f"{c['belegt']} belegt, {c['teilweise']} teilweise, {c[last]} {last}"


# --- the entries: (place or places, phrase) ----------------------------------------------------------


def entry_9():
    folder = EVIDENCE / "2026-12-14-local-answer-input"
    sheet = blocks(text(folder / "sample-sheet-reviewed.md"), "[0-9a-f]{6}")
    mine = {k: one(r"^Verdict: \*\*(.+)\*\*$", b) for k, b in sheet.items()}
    table = cells(text(folder / "sample-comparison.md"), "`[0-9a-f]{6}`")
    key = {row[0].strip("`"): row for row in table if len(row) == 8}
    same("entry 9: sheet and comparison", {i: row[5] for i, row in key.items()}, mine)
    c, n = Counter(mine.values()), len(mine)
    equal = sum(mine[i] == row[6] for i, row in key.items())
    as_true = sum((mine[i] == "TRUE") == (row[6] == "TRUE") for i, row in key.items())
    lenient = sum(mine[i] != "TRUE" and row[6] == "TRUE" for i, row in key.items())
    yield BOTH, f"{n} Aussagen"
    yield BOTH, f"{c['TRUE']} richtig, {c['FALSE']} falsch, {c['FALSE IN A DETAIL']} in einem Detail falsch"
    yield SECTION, f"{equal} von {n} Urteilen"
    yield SECTION, f"sind es {as_true} von {n}"
    yield (OPENING, *BOTH), f"in {lenient} von {n} Fällen zu milde"


def entry_10():
    folder = EVIDENCE / "2026-12-15-verify-display"
    marks = {
        run: [(row[0].split()[1], row[-1]) for row in cells(block, r"Aussage \d+")]
        for run, block in blocks(text(folder / "s4-pruefblatt-bewertet.md"), r"(?:Claude|Lokal), Lauf \d|Lauf vom 14").items()
    }
    table = cells(text(folder / "s4-pruefblatt-BAG-Abgleich.md"), r"\d+")
    with_all = [(row[0], row[3].strip("*")) for row in table]
    same("entry 10: sheet and comparison", [m for run in marks.values() for m in run], with_all)
    c, passage = Counter(v for _, v in with_all), Counter(row[2] for row in table)
    before = len(marks["Lauf vom 14"])
    yield ROW, f"{c.total()} Aussagen"
    yield SECTION, f"{c.total()} gezeigte Aussagen"
    yield SECTION, f"{c.total() - before} Aussagen, die die Konsole"
    yield SECTION, f"{before} Aussage vom Vortag"
    yield BOTH, three(c)
    yield OPENING, f"{c['teilweise']} von {c.total()} Aussagen nur teilweise belegt"
    yield OPENING, f"| Eintrag 10 | erste Prüfung, luna und astra | {c['teilweise'] + c['unbelegt']} Aussagen |"
    yield SECTION, f"An der zitierten Passage allein: {three(passage)}"
    yield SECTION, f"alle {c['teilweise']} teilweise belegten"


def entry_11():
    labels = data(JUDGE / "bundle/devset/labels.json")
    pairs = data(JUDGE / "bundle/devset/contrast_pairs.json")["pairs"]
    of = defaultdict(Counter)
    for v in labels.values():
        of[v["label_source"]][NAMES[v["label"]]] += 1
    blind, shown, s4 = of["erhan_blind_16dec"], of["erhan_open_16dec"], of["erhan_s4"]
    originals = {p["original_id"]: p["erhan_verdict_original"] for p in pairs}
    partly = {i: v["label"] for i, v in labels.items() if v["label_source"] == "erhan_blind_16dec" and v["label"] != "supported"}
    same("entry 11: contrast pairs and labels", originals, partly)
    fixed = sum(p["erhan_verdict_corrected"] == "supported" for p in pairs)
    mine = blind.total() + shown.total()
    yield ROW, f"{mine} Urteile, {len(pairs)} Neufassungen"
    yield SECTION, f"{blind.total()} Aussagen blind, {shown.total()} offen und {len(pairs)} Neufassungen"
    yield BOTH, f"{blind.total()} blind: {three(blind)}"
    yield BOTH, f"{shown.total()} offen: {three(shown)}"
    yield SECTION, f"{fixed} von {len(pairs)} Neufassungen"
    yield SECTION, f"Von {len(labels)} Labels stammen {mine} aus diesem Eintrag und {s4.total()} aus Eintrag 10"
    yield OVERLAP, f"Die {s4.total()} Urteile aus Eintrag 10, die in S1 stehen, und die {mine} aus Eintrag 11 gehören zum selben Satz von {len(labels)} Labels"


def judged(path: Path) -> dict[int, tuple[str, bool]]:
    """Row number to verdict and whether the row cites a passage."""
    return {int(row[0]): (row[3], "`2026-" in row[2]) for row in cells(text(path), r"\d+")}


def blind_sheet(name: str, file: str) -> tuple[Counter, int, dict[str, Counter], dict[str, int], int]:
    """Counts of S2 or S3: all rows, rows without a passage, per route, flawed with a passage, on both routes."""
    sheet = judged(JUDGE / "erhan" / file)
    labels = {int(k[1:]): NAMES[v] for k, v in data(JUDGE / f"labels-{name}.json")["labels"].items()}
    same(f"{name}: sheet and labels", {n: v for n, (v, _) in sheet.items()}, labels)
    routes = {r: {n for ns in v.values() for n in ns} for r, v in data(JUDGE / "erhan/zuordnung-je-route.json")[name]["je_route"].items()}
    per_route = {r: Counter(sheet[n][0] for n in ns) for r, ns in routes.items()}
    flawed = {r: sum(sheet[n][0] != "belegt" and sheet[n][1] for n in ns) for r, ns in routes.items()}
    uncited = [v for v, cited in sheet.values() if not cited]
    same(f"{name}: verdicts without a passage and «unbelegt»", set(uncited), {"unbelegt"})
    return Counter(labels.values()), len(uncited), per_route, flawed, len(routes["claude"] & routes["local"])


def route_lines(per_route: dict[str, Counter], both: int):
    for route, label in (("claude", "Claude"), ("local", "Lokal")):
        c = per_route[route]
        yield SECTION, f"| {label} | {c.total()} | {c['belegt']} | {c['teilweise']} | {c['unbelegt']} |"
    yield SECTION, f"Zu beiden Routen gehören {both} Zeilen"
    yield OVERLAP, f"gehören je {both} Zeilen zu beiden Routen"


def entry_12():
    c, uncited, per_route, flawed, both = blind_sheet("s2", "facts-guard-mixed-erhan-final.md")
    yield ROW, f"{c.total()} Aussagen"
    yield SECTION, f"{c.total()} freigegebene Aussagen"
    yield SECTION, f"{c.total()} verschiedene Aussagen"
    yield BOTH, three(c)
    yield SECTION, f"Die {uncited} unbelegten nennen keine Passage"
    yield OPENING, f"| Eintrag 12, Claude | erste Prüfung | {flawed['claude']} Aussagen |"
    yield from route_lines(per_route, both)


def entry_13():
    file, originals = "blind-sheet-new-questions-erhan-v1.md", JUDGE / "erhan/erhan-originale"
    same("entry 13: V1 and its original", text(JUDGE / "erhan" / file), text(originals / "blind-sheet-new-questions-bewertet-v1.md"))
    c, uncited, per_route, flawed, both = blind_sheet("s3", file)
    later = {v: Counter(m for m, _ in judged(originals / f"blind-sheet-new-questions-bewertet-{v}.md").values()) for v in ("v2", "v3")}
    texts = [row for row in cells(text(originals / "blind-sheet-new-questions-referenz-v4.md"), r"\d+") if len(row) == 3]
    yield ROW, f"{c.total()} Aussagen"
    yield SECTION, f"{c.total()} Aussagen zu fünf neuen Fragen"
    yield SECTION, f"alle {c.total()} verschiedenen Aussagen"
    yield BOTH, three(c)
    yield SECTION, f"die {uncited} Zeilen ohne Zitat, dann die {later['v2'].total() - later['v2']['belegt']} noch nicht voll belegten"
    for version, count in later.items():
        yield SECTION, f"{version.upper()}: {three(count)}"
    yield SECTION, f"V4: {len(texts)} Referenztexte"
    yield SECTION, f"Von den {c['unbelegt']} unbelegten nennen {uncited} keine Passage"
    yield OPENING, f"| Eintrag 13, Claude | erste Prüfung, drei Durchgänge | {flawed['claude']} Aussagen |"
    yield OPENING, f"| Eintrag 13, lokal | erste Prüfung, drei Durchgänge | {flawed['local']} Aussagen |"
    yield from route_lines(per_route, both)


def entry_14():
    folder = EVIDENCE / "2026-12-18-pair-b"
    sheet = blocks(text(folder / "label-sheet-erhan.md"), r"Z\d+")
    marks = {k: one(r"\[x\] ([^·\n]+)", b) for k, b in sheet.items()}
    by = {r["row"]: r["confirmed_by"] for r in data(folder / "label-key.json")["rows"]}
    same("entry 14: sheet and key", set(by), set(sheet))
    c = Counter(marks.values())
    remarks = Counter(marks[k] for k, b in sheet.items() if re.search(r"\*\*Bemerkung\*\*\s+\S", b))
    flawed = Counter(by[k] for k, v in marks.items() if v != "belegt")
    n = flawed.total()
    yield ROW, f"{c.total()} Aussagen"
    yield SECTION, f"{c.total()} freigegebene Aussagen"
    yield SECTION, f"{c.total()} Aussagen, die die Freigabe"
    yield BOTH, three(c, "nicht belegt")
    yield BOTH, f"{n} von {c.total()} nicht voll belegt"
    yield OPENING, f"{n} von {c.total()} freigegebenen Aussagen nicht voll belegt"
    yield OPENING, (
        f"| Eintrag 14 | ganze Freigabe, mit V1b | {n} Aussagen | {n} von {n}, davon {flawed['judges']} durch die "
        f"Prüfmodelle und {flawed['brief']} durch den Code |"
    )
    read_otherwise = ("Z48", "Z70")  # the two remarks that name something else than the tie to the position, by reading
    same("entry 14: a remark at every statement not fully supported", remarks["teilweise"] + remarks["nicht belegt"], n)
    same("entry 14: the two exceptions are among them", {marks[z] for z in read_otherwise}, {"teilweise"})
    yield SECTION, f"{n - len(read_otherwise)} der {n} Bemerkungen zu nicht voll belegten Aussagen"
    yield SECTION, (
        f"{remarks.total()} Zeilen tragen eine Bemerkung ({remarks['teilweise']} teilweise, "
        f"{remarks['nicht belegt']} nicht belegt, {remarks['belegt']} belegt)"
    )


def entry_15():
    run = subprocess.run([sys.executable, str(LIVE / "scripts/count_sheet.py")], capture_output=True, text=True, check=True)
    rows, units = cells(run.stdout, "alle")
    same("entry 15: ticks outside their denominator and 0", one(r"^Kreuze ausserhalb ihres Nenners: (\d+)", run.stdout), "0")
    paths = Counter(b["path"] for b in data(LIVE / "sheet-key.json")["blocks"])
    yield ROW, f"{rows[2]} Zeilen, {units[2]} verschiedene Einheiten"
    yield SECTION, f"{paths.total()} Antworten mit {rows[2]} Zeilen, die {units[2]} verschiedene Einheiten zeigen"
    yield SECTION, f"{paths['produkt']} Antworten sind Belegantworten, in {paths['vergleich']} schrieb"
    yield (OPENING, *BOTH), f"{rows[3]} Zeilen mit Quelle"
    yield BOTH, f"{units[3]} verschiedenen Einheiten"
    yield SECTION, f"Zur Frage passen {rows[4]} Zeilen ({units[4]} Einheiten)"
    yield SECTION, f"Unvollständige Hinweise: {rows[5]} Zeilen ({units[5]} Einheiten)"
    yield (OPENING, *BOTH), f"{rows[6]} Antworten"
    yield OVERLAP, f"zeigen {rows[2]} Zeilen nur {units[2]} verschiedene Einheiten"


def entry_16():
    sheet = blocks(text(HERE / "causal-support-sheet-erhan.md"), r"b\d+")
    groups = data(HERE / "causal-support-key.json")["groups"]
    same("entry 16: sheet and key", sorted(i for ids in groups.values() for i in ids), sorted(sheet))
    marks = {k: one(r"^Urteil: *(.+)$", b) for k, b in sheet.items()}
    remarks = sum(bool(re.search(r"^Bemerkung: *\S", b, flags=re.MULTILINE)) for b in sheet.values())
    yield ROW, f"{len(sheet)} Aussagen"
    yield SECTION, f"{len(sheet)} Begründungen einer Tarifänderung"
    yield SECTION, f"{len(sheet)} Aussagen zur Ausgabe"
    yield BOTH, three(Counter(marks.values()), "nicht belegt")
    yield from controls_seen_before({i: sheet[i] for i in groups["control"]}, marks)
    labels = {"wrong_attribution": "Falsche Zuordnung", "wrong_reason": "Falscher Grund", "control": "Kontrolle"}
    for group, label in labels.items():
        c = Counter(marks[i] for i in groups[group])
        yield SECTION, f"| {label} | {c.total()} | {c['belegt']} | {c['teilweise']} | {c['nicht belegt']} |"
    yield SECTION, f"{remarks} von {len(sheet)} Zeilen tragen eine Bemerkung"
    results = causal_log(CAUSAL)
    tables, rows = results["tables"], results["rows"]
    of = lambda check, name, said: "{}, {} und {}".format(*tables[check][name][said])  # noqa: E731
    for label, name in (("nur die falschen Gründe", "false"), ("alle nicht voll belegten", "not_fully_supported")):
        n = tables["first"][name]["of"]
        both, luna, astra, all_ = (of(c, name, "accepted") for c in ("first", "luna", "astra", "product"))
        yield OPENING, (
            f"| Eintrag 16, {label} | erste Prüfung, drei Durchgänge | {n} Aussagen | {both} von {n}, luna allein {luna}, "
            f"astra allein {astra}; mit V1b {all_} von {n} |"
        )
    false = [i for i, r in rows.items() if r["group"] != "control"]
    alone = len(results["code_alone_withholds"])
    same("entry 16: the code alone withholds no control", set(results["code_alone_withholds"]) <= set(false), True)
    yield SECTION, f"| Code allein | {len(false) - alone} | 0 |"
    named = {"luna": "luna allein", "astra": "astra allein", "first": "erste Prüfung, luna und astra", "second": "zweite Prüfung V1b", "product": "alle Prüfungen zusammen"}
    for check, label in named.items():
        yield SECTION, f"| {label} | {of(check, 'false', 'accepted')} | {of(check, 'control', 'withheld')} |"
    missing = [n for c in tables.values() for s in c.values() for n in (*s["no_verdict"], *s["a_model_gave_no_verdict"])]
    same("entry 16: every call gave a verdict", (set(missing), results["no_verdicts"]), ({0}, []))
    same("entry 16: none of the false reasons passes all checks", tables["product"]["false"]["accepted_in_any_pass"], 0)
    single = [i for i in false if any("accepted" in rows[i][c] for c in ("luna", "astra", "second"))]
    yield SECTION, f"nahm {len(single)} der {len(false)} mindestens einmal an"
    (weak,) = {*tables["product"]["not_fully_supported"]["accepted"]}
    yield SECTION, f"nahmen alle Prüfungen zusammen in jedem Durchgang {weak} an, eine Kontrolle"
    held = Counter(r["verdict"] for r in rows.values() if r["group"] == "control" and set(r["product"]) == {"withheld"})
    yield SECTION, f"Von den {held.total()} zurückgehaltenen Kontrollen hatte er {held['belegt']} voll und {held['teilweise']} teilweise belegt gefunden"


def controls_seen_before(controls: dict[str, str], marks: dict[str, str]):
    """The controls of entry 16 that stand on the sheet of entry 12 with the same words and the same citations."""
    cited = lambda cell: frozenset(re.findall(r"2026-\d\d-\d\d/p\d+/s[\d.]+/\w+", cell))  # noqa: E731
    before = {(row[1], cited(row[2])): row[3] for row in cells(text(S2), r"\d+")}
    asked = {i: (one(r"^\*\*Aussage:\*\* *(.+)$", b), cited(" ".join(re.findall(r"^> \*\*(\S+)\*\*:", b, flags=re.MULTILINE)))) for i, b in controls.items()}
    again = {i: before[key] for i, key in asked.items() if key in before}
    same("entry 16: verdicts of the controls that entry 12 holds as well", {marks[i] for i in again} | set(again.values()), {"belegt"})
    yield OVERLAP, (
        f"{len(again)} der {len(controls)} Kontrollen aus Eintrag 16 stehen mit denselben Worten und Zitaten schon auf dem Bogen von "
        "Eintrag 12. Beide haben in beiden Einträgen das Urteil «belegt»")


CAUSAL_CHECKS = ("luna", "astra", "first", "second", "product")


def causal_log(folder: Path) -> dict:
    """What the log of the 51 says, counted here from its lines and compared with results.json: one final line per
    row, check and pass, every line bound to the plan, the rows and the script beside it, one commit."""
    held = {r["id"]: r for r in data(folder / "cases.json")["rows"]}
    sheet = blocks(text(HERE / "causal-support-sheet-erhan.md"), r"b\d+")
    groups = {i: g for g, ids in data(HERE / "causal-support-key.json")["groups"].items() for i in ids}
    same("entry 16: rows, group and verdict of the cases and the sheet", {i: (r["group"], r["verdict"]) for i, r in held.items()},
         {i: (groups[i], one(r"^Urteil: *(.+)$", b)) for i, b in sheet.items()})
    logs = {n: [json.loads(line) for line in text(folder / f"raw/{n}.jsonl").splitlines()] for n in ("started", "first", "second")}
    files = {"plan": folder / "plan.md", "cases": folder / "cases.json", "script": folder / "scripts/causal.py"}
    pins = {f"{n}_sha256": hashlib.sha256(f.read_bytes()).hexdigest() for n, f in files.items()}
    lines = [line for log in logs.values() for line in log]
    same("entry 16: the plan, the rows and the script of the log", {k: {line[k] for line in lines} for k in pins}, {k: {v} for k, v in pins.items()})
    commits = {line["commit"] for line in lines}
    final = {n: {(e["pass"], e["row"]): e for e in logs[n] if e["final"]} for n in ("first", "second")}
    asked = sorted((p, i) for p in (1, 2, 3) for i in held)
    for name, found in final.items():
        same(f"entry 16: one final line per row and pass, {name}", (sorted(found), sum(e["final"] for e in logs[name])), (asked, len(asked)))
    said = {c: {i: [] for i in held} for c in CAUSAL_CHECKS}
    silent = {c: {i: [] for i in held} for c in CAUSAL_CHECKS}
    for number, i in asked:
        early, late, code = final["first"][number, i]["judges"], final["second"][number, i], held[i]["code"]
        read = {n: early[n]["verdict"]["relation"] for n in ("luna", "astra")}
        now = {n: {None: "no verdict", "supports": "accepted"}.get(r, "withheld") for n, r in read.items()}
        both = set(read.values())
        now["first"] = "accepted" if both == {"supports"} else "no verdict" if None in both and "contradicts" not in both else "withheld"
        now["second"] = "accepted" if late["released"] else "no verdict" if late["cause"] == "judge_no_verdict" else "withheld"
        # the code reads a value of the brief before the models and whose reason a passage gives after them
        steps = [now["first"], now["second"], "accepted" if code["released"] else "withheld"]
        before = code["cause"] == "brief_unconfirmed"
        now["product"] = "withheld" if before else next((s for s in steps if s != "accepted"), "accepted")
        none = {n: now[n] == "no verdict" for n in ("luna", "astra", "second")}
        none["first"] = none["luna"] or none["astra"]
        none["product"] = not before and (none["first"] or (now["first"] == "accepted" and none["second"]))
        for c in CAUSAL_CHECKS:
            said[c][i].append(now[c])
            silent[c][i].append(none[c])
    of = {g: [i for i in held if held[i]["group"] == g] for g in ("wrong_attribution", "wrong_reason", "control")}
    known = ("on_an_earlier_sheet", "in_the_calibration_set")
    sets = {
        **of,
        "false": of["wrong_attribution"] + of["wrong_reason"],
        "not_fully_supported": [i for i in held if held[i]["verdict"] != "belegt"],
        "fully_supported": [i for i in held if held[i]["verdict"] == "belegt"],
        "control_not_used_before": [i for i in of["control"] if not any(held[i][k] for k in known)],
        "all": list(held),
    }
    tables = {
        c: {
            name: {
                "of": len(ids),
                **{k: [sum(said[c][i][p] == v for i in ids) for p in range(3)] for k, v in (("accepted", "accepted"), ("withheld", "withheld"), ("no_verdict", "no verdict"))},
                "a_model_gave_no_verdict": [sum(silent[c][i][p] for i in ids) for p in range(3)],
                "changed_between_passes": sum(len(set(said[c][i])) > 1 for i in ids),
                "accepted_in_every_pass": sum(set(said[c][i]) == {"accepted"} for i in ids),
                "accepted_in_any_pass": sum("accepted" in said[c][i] for i in ids),
            }
            for name, ids in sets.items()
        }
        for c in CAUSAL_CHECKS
    }
    results = data(folder / "results.json")
    same("entry 16: the tables of results.json and the log", results["tables"], tables)
    same("entry 16: the rows of results.json and the log", results["rows"], {i: {c: said[c][i] for c in CAUSAL_CHECKS} | {k: held[i][k] for k in ("group", "verdict")} for i in held})
    same("entry 16: the commit and the files of results.json", results["log"], {"commit": sorted(commits), **pins})
    same("entry 16: what the code alone withholds", results["code_alone_withholds"], sorted(i for i in held if not held[i]["code"]["released"]))
    same("entry 16: the cost", results["cost_usd"], round(sum(e["cost_usd"] for n in ("first", "second") for e in logs[n]), 4))
    quoted = [
        {
            "id": i, "passes": [p for p in (1, 2, 3) if said["product"][i][p - 1] == "accepted"],
            **{k: held[i][k] for k in ("group", "positions", "text", "citations", "verdict", "remark")},
            "quotes": {str(p): [q["quote"] for q in final["second"][p, i]["quotes"]] for p in (1, 2, 3) if final["second"][p, i]["released"]},
        }
        for i in sets["false"] if "accepted" in said["product"][i]
    ]
    same("entry 16: the false statements shown", results["false_statements_shown"], quoted)
    return results


def causal_page(results: dict) -> list[str]:
    """What the evidence page of the addendum says otherwise than results.json and the log: its tables and drawing
    through its own generator, its sentences here."""
    spec = importlib.util.spec_from_file_location("causal_page", CAUSAL / "scripts/page.py")
    made = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(made)
    page, cases = text(made.PAGE), data(made.CASES)
    out = [] if made.filled(page, results, cases) == page else ["causal page: a table differs from results.json"]
    out += [] if text(made.DRAWING) == made.drawing(results, cases) else ["causal page: the drawing differs from results.json"]
    tables, rows = results["tables"], results["rows"]
    n, false, control = len(rows), tables["luna"]["false"]["of"], tables["luna"]["control"]["of"]
    luna, astra = (tables[c]["false"]["accepted"] for c in ("luna", "astra"))
    code = false - len(results["code_alone_withholds"])
    held = {c: tables[c]["control"]["withheld"] for c in ("luna", "second", "product")}
    same("causal page: the same count in every pass", {len({*v}) for v in (luna, *held.values())}, {1})
    logged = [json.loads(line) for line in text(CAUSAL / "raw/first.jsonl").splitlines()]
    sure = {(e["row"], j): [] for e in logged for j in ("luna", "astra")}
    for e in sorted(logged, key=lambda e: e["pass"]):
        for j in ("luna", "astra"):
            sure[e["row"], j].append(f"{e['judges'][j]['verdict']['probability']:.2f}")
    same("causal page: luna on b07 in every pass", len({*sure["b07", "luna"]}), 1)
    points = [json.loads(line) for line in text(CAUSAL / "raw/second.jsonl").splitlines()]
    wrong = {i for i, r in rows.items() if r["group"] != "control"}
    actor = Counter(e["pass"] for e in points if e["row"] in wrong and e["answer"]["pruefpunkte"]["p09_actor"] == "unsupported")
    same("causal page: the point on who acts in every pass", len({actor[p] for p in (1, 2, 3)}), 1)
    single = sum(any("accepted" in rows[i][c] for c in ("luna", "astra", "second")) for i in wrong)
    weak = tables["product"]["not_fully_supported"]
    (through,) = {phrase for _, phrase in entry_31() if phrase.startswith("in drei Durchgängen")}
    a, b, c, seven = re.findall(r"\d+", through)
    texts = len({r["text"] for r in cases["rows"]})
    drawn = (
        f"of {false} false statements the code alone lets {code} through, luna {luna[0]}, {luna[1]} and {luna[2]}, "
        f"astra {astra[0]}, {astra[1]} and {astra[2]}, both together, V1b and the product 0 in every pass"
    )
    phrases = {
        f"accepted none of {false} false reasons, in each of three passes",
        f"luna {luna[0]} of {false} in every pass, astra {astra[0]}, {astra[1]} and {astra[2]} of {false}",
        f"Of the {control} controls, whose reason the passage does give, all checks together withheld {held['product'][0]} in every pass",
        f"{n} statements constructed for",
        f"{false} with a false reason, {control} controls",
        f"3 passes, {3 * n} final answers per check, none missing, USD {results['cost_usd']:.2f} at",
        f"({code} of {false} pass it)",
        drawn,
        f"Of {control} controls luna and V1b withhold {held['luna'][0]} each and the product {held['product'][0]} in every pass",
        f"astra gave it {sure['b15', 'astra'][0]}, {sure['b15', 'astra'][1]} and {sure['b15', 'astra'][2]}",
        f"luna gave b07 a probability of {sure['b07', 'luna'][0]} in every pass",
        f"At {actor[1]} of the {false} it also objected",
        f"For those {actor[1]} this run",
        f"accepted {single} of these {false} false reasons at least once",
        f"accepted {weak['accepted'][0]} of the {weak['of']} statements that Erhan did not find fully supported",
        f"let through {a}, {b} and {c} of {seven} that",
        f"{n} rows hold {texts} different texts",
        f"the bound is these {false} statements",
    }
    known = " ".join(text(EVIDENCE / "2026-12-18-true-reason.md").split())
    note = {f"asked about {n} statements built", f"none of the {false} false ones", f"accepted {single} of them at least once"}
    return out + compare("causal page", phrases, " ".join(page.split())) + compare("known limit", note, known.replace(" > ", " "))


def bridge(b: dict) -> tuple[str, str, list[str]]:
    """Kind, position and, for a bridge over another sentence (d, e), the SHA-256 of each part of that sentence."""
    return b["kind"], b["position"], [s["sha256"] for s in b["segments"]] if b["kind"] in "de" else []


def sheet_rows() -> dict[str, dict]:
    """The rows of approvals.json in effect, after a check that they say what the sheet's ticks say."""
    folder = EVIDENCE / "2026-12-20-evidence-answer"
    sheet = blocks(text(folder / "approval-sheet.md"), r"Z\d+")
    rows = {r["row_id"]: r for r in data(folder / "approvals.json")["rows"]}
    same("entry 17: rows of sheet and approvals.json", set(sheet), set(rows))
    # each box with a bridge as the sheet's generated state offers it: its text and what it binds
    offered = {
        (r["row_id"], f"bruecke.{b['option']}"): b
        for r in data(folder / "sheet-state.json")["rows"]
        for options in r["bridges"].values()
        for b in options
    }
    for k, block in sheet.items():
        lines = re.findall(rf"^- \[x\] {k}\.(\S+?): *(.*)$", block, flags=re.MULTILINE)
        found = [t.removeprefix("rolle.").split("-")[0] for t, _ in lines if t.startswith("rolle.")]
        if len(found) > 1:
            raise ValueError(f"entry 17: two roles ticked in {k}")
        row, bridges = rows[k], rows[k].get("bridges") or []
        if found:
            status = "nicht zeigen" if found == ["nicht"] else "approved"
        else:
            status = "undecided" if "- [ ]" in block else "blocked"
        same(f"entry 17: status of {k}", status, row["status"])
        same(f"entry 17: role of {k}", found if status == "approved" else [], [row["role"]] if "role" in row else [])
        # An approval needs one bridge per position, the sentence and, for a bridge over another sentence, that one too.
        ticked = [(offered[k, t], line) for t, line in lines if t.startswith("bruecke.")]
        same(f"entry 17: bridge texts of {k}", [b["shown"] for b, _ in ticked], [line for _, line in ticked])
        same(f"entry 17: bridges of {k}", sorted(bridge(b) for b, _ in ticked), sorted(map(bridge, bridges)))
        marks = sorted(t for t, _ in lines if not t.startswith(("rolle.", "bruecke.")))
        needs = (["brueckensatz"] if {b["kind"] for b in bridges} & {"d", "e"} else []) + ["satz"]
        same(f"entry 17: confirmations of {k}", marks, needs if status == "approved" else [])
    return rows


def entry_17():
    """Five states: 21, 22 and 23 December (42 rows, then 53), each read from the copy kept of it, and the sheet in effect."""
    dated = [
        ("21. Dezember", data(WAYS / "approvals-2026-12-21.json")["rows"]),
        ("22. Dezember", data(SENTENCES / "approvals-2026-12-22.json")["rows"]),
        ("23. Dezember", data(SECTIONS / "approvals-2026-12-23.json")["rows"]),
        ("23. Dezember", data(WHOLE / "approvals-2026-12-23-53-zeilen.json")["rows"]),
        (IN_EFFECT, list(sheet_rows().values())),
    ]
    # states of one day are told apart by their number of rows, the one in effect by the rows decided again for it
    days = Counter(day for day, _ in dated)
    names = [f"{day}, {len(rows)} Zeilen" if days[day] > 1 else day for day, rows in dated]
    names[-1] += f", {' und '.join(DECIDED_SINCE)} neu entschieden"
    states = {name: rows for name, (_, rows) in zip(names, dated, strict=True)}
    same("entry 17: every state has a name of its own", len(states), len(dated))
    first, second, third, fourth, now = ({r["row_id"]: {**r, "sheet": None} for r in rows} for rows in states.values())
    same("entry 17: rows of 21 and 22 December", list(first), list(second))
    changed = [k for k in second if second[k] != first[k]]
    yield SECTION, f"Neu entschieden sind {len(changed)} Zeilen: {', '.join(changed)}"
    # since 22 December rows were only added, behind the earlier ones, which hold every decision but the ones named
    same("entry 17: the rows of 22 December in the copy of 23 December", list(third.items())[: len(second)], list(second.items()))
    same("entry 17: the 42 rows of 23 December in the copy with 53", list(fourth)[: len(third)], list(third))
    same("entry 17: the 53 rows of 23 December in the sheet in effect", list(now), list(fourth))
    for earlier, later, expected in ((third, fourth, DECIDED_AGAIN), (fourth, now, DECIDED_SINCE)):
        again = [k for k in earlier if later[k] != earlier[k]]
        same("entry 17: the rows decided again", again, list(expected))
        counted_as = f"ist {len(again)} Zeile" if len(again) == 1 else f"sind {len(again)} Zeilen"
        yield SECTION, f"Noch einmal entschieden {counted_as}: {', '.join(again)}"
    for earlier, later in ((second, third), (third, fourth)):
        added = list(later)[len(earlier) :]
        yield SECTION, f"Neu auf dem Bogen sind {len(added)} Zeilen: {', '.join(added)}"
    yield ROW, f"{len(now)} Zeilen"
    yield SECTION, f"{len(now)} Zeilen für vier Positionen"
    shown = None
    for date, rows in states.items():
        status, c = Counter(r["status"] for r in rows), Counter(r["role"] for r in rows if r["status"] == "approved")
        approved, hidden, blocked, undecided = (status[k] for k in ("approved", "nicht zeigen", "blocked", "undecided"))
        same("entry 17: every row is counted", approved + hidden + blocked + undecided, len(rows))
        sentences = len({r["text_sha256"] for r in rows if r["status"] in ("approved", "nicht zeigen")})
        yield SECTION, f"{approved + hidden} Entscheide zu {sentences} verschiedenen Sätzen, dazu {blocked} Zeilen"
        left = f", {undecided} offen" if undecided else ""
        yield BOTH, f"{date}: {approved} freigegeben, {hidden} «nicht zeigen», {blocked} gesperrt{left}"
        roles = {"vorgeschichte": "Vorgeschichte", "grund": "Grund", "inkrafttreten": "Inkrafttreten", "folge": "Folge", "zusammenhang": "Zusammenhang"}
        same("entry 17: known roles", set(c) - set(roles), set())
        yield SECTION, f"{date}: " + ", ".join(f"{name} {c[role]}" for role, name in roles.items() if c[role])
        if approved != shown:
            yield SECTION, f"{approved} seit dem {date.split(',')[0]}"
        shown = approved


def entry_21():
    sys.path.insert(0, str(WAYS / "scripts"))
    import sheet

    ratings = sheet.count_current()
    final, first = ratings["version_2"], ratings["version_1"]
    units, whole, size = final["unique"], final["total"]["B"], final["sheet"]
    same("entry 21: parts A and B of the two versions", (first["unique"], first["total"]["B"]), (units, whole))
    same("entry 21: notices without a mark", units["without_belegt_all"] + units["incomplete"], units["notices_and_checks"])
    pairs = data(WAYS / "sheet-key.json")["C"]
    drawn = size["sample"]["simple"]

    def count(verdict: str, version: dict) -> int:
        return sum(version["total"]["C"][origin][verdict] for origin in ("agent_only", "simple"))

    missing, surplus = "fehlt in der Antwort", "nicht nötig"
    yield ROW, f"{units['rows']} Einheiten, {whole['rows']} Antworten, {size['C']} Paare aus Frage und Passage"
    yield SECTION, f"Teil A {units['rows']} verschiedene Einheiten, Teil B {whole['rows']} ganze Antworten, Teil C {size['C']} Paare"
    yield SECTION, f"mit {len({p['passage_id'] for p in pairs})} verschiedenen Passagen"
    yield SECTION, f"{size['A']} Einheiten legte der Bogen neu vor, {size['carried']} von {units['rows']} behielten"
    yield BOTH, f"{units['sources'] - units['not_supported']} von {units['sources']} Einheiten mit Quelle belegt"
    yield SECTION, f"{units['relevant']} von {units['sources']} passen auch zur Frage"
    yield SECTION, f"Die {units['notices_and_checks']} Hinweise tragen kein Kreuz"
    yield (OPENING, *BOTH), (
        f"{whole['brauchbar']} von {whole['rows']} Antworten brauchbar, {whole['vollständig']} von {whole['rows']} vollständig"
    )
    yield BOTH, f"bei {count(missing, final)} von {size['C']} Paaren fehlt etwas in der Antwort (Version 1: {count(missing, first)})"
    yield SECTION, f"{count(surplus, final)} sind nicht nötig (Version 1: {count(surplus, first)})"
    yield SECTION, "Nur die Zeilen " + " und ".join(sorted(ratings["changed"])) + " änderten sich"
    for label, origin, route in (
        ("Nur vom Agenten gefunden, lokal", "agent_only", "local"),
        ("Nur vom Agenten gefunden, Claude", "agent_only", "claude"),
        ("Einfache Suche, Stichprobe", "simple", "claude"),
    ):
        now, before = (v["total"]["C_by_route"][route][origin] for v in (final, first))
        yield SECTION, f"| {label} | {now['rows']} | {now[missing]} | {before[missing]} |"
    yield SECTION, f"zusammen sind es {final['total']['C']['agent_only']['rows']} verschiedene Paare"
    yield SECTION, f"Die Stichprobe umfasst {drawn['selected']} von {drawn['eligible']}"
    yield OVERLAP, f"{size['carried']} der {units['rows']} Einheiten aus Eintrag 21"


def on_one_line(entry: int, folder: Path, questions: list[str]):
    """The verdicts Erhan wrote on one line each, with or without a number before the question."""
    stated = text(folder / "urteil-erhan.md")
    verdicts = re.findall(r"^(?:\d\. )?(.+): vollständig (ja|nein), brauchbar (ja|nein)\.$", stated, flags=re.MULTILINE)
    same(f"entry {entry}: answers judged", [v[0] for v in verdicts], questions)
    n, whole, useful = len(verdicts), sum(v[1] == "ja" for v in verdicts), sum(v[2] == "ja" for v in verdicts)
    answers = "Antwort" if n == 1 else "Antworten"
    yield BOTH, f"{n} {answers}"
    yield (OPENING, *BOTH), f"{useful} von {n} {answers} brauchbar, {whole} von {n} vollständig"
    for question, complete, use in verdicts:
        yield SECTION, f"| {question} | {complete} | {use} |"


def entry_22():
    yield from on_one_line(22, SENTENCES, ["Paar 4700.00 + 1368.00", "4700.00", "1368.00"])


def entry_23():
    stated = text(EVIDENCE / "2026-12-23-section-sentences/urteil-erhan.md")
    marks = [re.findall(rf"^ *{word}: (ja|nein)$", stated, flags=re.MULTILINE) for word in ("vollständig", "brauchbar")]
    questions = re.findall(r"^\d\. Frage «(.+)»$", stated, flags=re.MULTILINE)
    same("entry 23: answers judged", questions, ["4700.00", "Paar 4700.00 + 1368.00"])
    verdicts = list(zip(questions, *marks, strict=True))
    n, whole, useful = len(verdicts), sum(v[1] == "ja" for v in verdicts), sum(v[2] == "ja" for v in verdicts)
    yield BOTH, f"{n} Antworten"
    yield (OPENING, *BOTH), f"{useful} von {n} Antworten brauchbar, {whole} von {n} vollständig"
    for question, complete, use in verdicts:
        yield SECTION, f"| {question} | {complete} | {use} |"


def entry_26():
    yield from on_one_line(26, WHOLE, ["1368.00", "Paar 4700.00 + 1368.00"])


def entry_27():
    yield from on_one_line(27, AGAIN, ["1368.00", "Paar 4700.00 + 1368.00"])


def entry_28():
    yield from on_one_line(28, FIRST, ["1368.00", "Paar 4700.00 + 1368.00"])


def entry_29():
    names = {"angaben_stimmen": "bestaetigt", "angaben_falsch": "korrigiert", "verwerfen": "verworfen"}
    marks, rows = data(MARKS)["marken"], data(LABELS)["zeilen"]
    mine = {m["zeile"]: names[m["urteil"]] for m in marks}
    same("entry 29: marks and row numbers", len(mine), len(marks))
    same("entry 29: marks and list of rows", mine, {r["zeile"]: r["urteil"] for r in rows if r["tag"] != "2026-12-20"})
    c, n, changed = Counter(mine.values()), len(marks), sum(m["geaendert"] for m in marks)
    corrected, gone = ([str(z) for z, v in mine.items() if v == word] for word in ("korrigiert", "verworfen"))
    yield BOTH, f"{n} von {len(rows)} Zeilen"
    yield SECTION, f"{n} Trainingslabels"
    yield SECTION, f"Zeilen in {len({m['satz_id'] for m in marks})} Sätzen, {changed} als Änderung und {n - changed} als unverändert"
    yield SECTION, f"Mit den {len(rows) - n} Zeilen aus Eintrag 18"
    yield BOTH, f"{c['bestaetigt']} bestätigt, {c['korrigiert']} korrigiert, {c['verworfen']} verworfen"
    yield SECTION, f"Korrigiert sind die Zeilen {', '.join(corrected)}: Sie"
    yield SECTION, f"Verworfen sind die Zeilen {', '.join(gone)}, weil"
    yield SECTION, f"behält {sum(r['v2'] is not None for r in rows)} von {len(rows)} Zeilen"
    yield SECTION, f"Die {len(corrected)} Korrekturen"
    yield OVERLAP, f"Bei {sum(m['grund'] == 'am_20_12_geprueft' for m in marks)} der {n} Zeilen aus Eintrag 29"


# --- entries 24 and 25: the two sheets that stayed blank until 23 December ----------------------------


def statements(path: Path) -> dict[str, list[str]]:
    """Row number to the other cells of a sheet; a number that stands twice is an error."""
    rows = cells(text(path), r"\d+(?:\.\d+)?")
    same(f"rows and row numbers of {path.name}", len({row[0] for row in rows}), len(rows))
    return {row[0]: row[1:] for row in rows}


def filled_sheet(folder: Path) -> dict[str, dict]:
    """Row number to the row of a filled copy, once every cell agrees with the blank sheet, with the file of the
    verdicts and, for a verdict kept from 16 December, with sheet S2. ``from`` is the row of S2, else empty."""
    blank, copy, s2 = statements(folder / "blind-sheet.md"), statements(folder / "blind-sheet-erhan.md"), statements(S2)
    name = (folder / "blind-sheet.md").relative_to(EVIDENCE.parents[1]).as_posix()
    (given,) = [sheet["rows"] for sheet in data(VERDICTS)["sheets"] if sheet["sheet"] == name]
    same(f"{name}: rows of the blank sheet, the copy and the verdicts", (list(blank), list(copy)), ([g["row"] for g in given],) * 2)
    rows = {}
    for g in given:
        row, cell = g["row"], copy[g["row"]]
        same(f"{name}: statement and places of row {row}", cell[:2], blank[row][:2])
        same(f"{name}: verdict, reason and origin of row {row}", cell[2:], [g["verdict"], g["reason"], ORIGIN[g["origin"]]])
        file, _, line = g.get("from", "").rpartition(" Zeile ")
        same(f"{name}: origin of row {row}", file, S2.relative_to(EVIDENCE.parents[1]).as_posix() if g["origin"] == "carried" else "")
        if line:
            same(f"{name}: row {row} and row {line} of S2", cell[:4], s2[line])
        rows[row] = {"statement": cell[0], "places": cell[1], "verdict": cell[2], "reason": cell[3], "from": line, "card": g.get("card")}
    return rows


def share(part: int, whole: int) -> str:
    return f"{part} von {whole}" if whole else "nicht auswertbar"


def counted(rows: list[dict]) -> str:
    c = Counter(r["verdict"] for r in rows)
    three(c)  # refuses an unknown verdict
    return f"{c['belegt']} / {c['teilweise']} / {c['unbelegt']}"


def flawed(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r["verdict"] != "belegt"]


def short(places: str) -> str:
    """The places of a cell in the words of the page's table."""
    amendment = [f"Änderungsdokument S. {n}" for n in re.findall(r"\[Änderungsdokument, Ausgabe 2026-07-01, S\. (\d+),", places)]
    passages = [f"Kommentar S. {n}" for n in re.findall(r"`2026-07-01/\S+` \(S\. (\d+),", places)]
    return " und ".join(amendment + passages) or places


def entry_24():
    rows = filled_sheet(PLACES)
    earlier = statements(EVIDENCE / "2026-12-16-facts-guard/blind-sheet.md")  # the same rows with the places of that day
    same("entry 24: statements of both sheets", [r["statement"] for r in rows.values()], [cell[0] for cell in earlier.values()])
    new = {n: r for n, r in rows.items() if not r["from"]}
    same("entry 24: rows judged anew and rows with other places", list(new), [n for n, r in rows.items() if r["places"] != earlier[n][1]])
    judged = {(r["card"], r["statement"], r["places"], r["verdict"]) for r in new.values()}
    same("entry 24: one verdict per statement and places", len(judged), len({(r["statement"], r["places"]) for r in new.values()}))
    different, kept = {(r["statement"], r["places"]) for r in rows.values()}, len(rows) - len(new)
    yield BOTH, f"{len(rows)} Zeilen mit {len(different)} verschiedenen Aussagen"
    yield SECTION, f"{len(rows)} freigegebene Aussagen"
    yield SECTION, f"Bei {kept} Zeilen"
    yield SECTION, f"{len(new)} Zeilen beurteilte er am 23. Dezember neu, das sind {len(judged)} Urteile"
    yield BOTH, three(Counter(r["verdict"] for r in rows.values()))
    route_of = {}
    for number, block in blocks(text(PLACES / "blind-sheet-erhan.md"), r"\d").items():
        route_of[number] = one(r"\A\. .+, Route (Claude|lokal)$", block)
    for route in ("Claude", "lokal"):
        mine = [r for n, r in rows.items() if route_of[n.split(".")[0]] == route]
        yield SECTION, f"| {route.capitalize()} | {len(mine)} | {counted(mine)} |"
    for n, r in new.items():
        (before,) = [cell[2] for cell in statements(S2).values() if cell[:2] == earlier[n][:2]]
        yield SECTION, f"| {n} | {r['statement']} | {short(earlier[n][1])} | {before} | {short(r['places'])} | {r['verdict']} |"
    bad = {n: r for n, r in rows.items() if r["verdict"] != "belegt"}
    yield SECTION, f"Nicht voll belegt sind {len(bad)} von {len(rows)} Zeilen: {', '.join(bad)}"
    yield SECTION, f"die Zeilen {', '.join(r['from'] for r in bad.values())} aus Eintrag 12"
    yield SECTION, f"| | {' | '.join(f'Zeile {n}' for n in bad)} |"
    yield SECTION, f"| Aussage | {' | '.join(r['statement'] for r in bad.values())} |"
    yield SECTION, f"| Quellenort | {' | '.join(short(r['places']) for r in bad.values())} |"
    yield SECTION, f"| Grund in Erhans Worten | {' | '.join(r['reason'] for r in bad.values())} |"
    yield (SECTION, OVERLAP), f"{kept} der {len(rows)} Zeilen"


def fresh_statements(rows: dict[str, dict]) -> list[dict]:
    """The generated statements behind the rows of the sheet, once sheet, key and run records agree: the key's
    entry, Erhan's verdict, the positions asked about, whether the code released it and which judges of the first check
    supported it."""
    key = data(FRESH / "blind-sheet-key.json")["rows"]
    in_key = {str(k["nr"]): [" ".join(k["text"].replace("|", "/").split()), "<br>".join(k["places"])] for k in key}
    same("entry 25: statements and places of sheet and key", {n: [r["statement"], r["places"]] for n, r in rows.items()}, in_key)
    runs, made = {run["run_id"]: run for run in data(FRESH / "runs.json")["runs"]}, []
    for row, m in ((str(k["nr"]), m) for k in key for m in k["members"]):
        run, by_code = runs[m["run"]], m["released by today's gate"] and not m["second judge asked"]
        shown = {c["index"]: c["confirmed_by"] for c in run["shown"]}
        same(f"entry 25: row {row} in key and run record", (m["released"], by_code), (m["index"] in shown, shown.get(m["index"]) == "brief"))
        first = run["verdicts"].get(f"claims:{m['index']}", {})  # what the two judges of the first check said, if asked
        support = {judge for judge, v in first.items() if v["relation"] == "supports"}
        asked = " und ".join(run["positions"])
        made.append({**m, "row": row, "verdict": rows[row]["verdict"], "by_code": by_code, "first asked": bool(first), "support": support, "question": asked})
    return made


def per_route(made: list[dict]):
    """The lines of the three tables of entry 25 and of the opening's table."""
    for label, routes in (("Claude", ("claude",)), ("Lokal", ("local",)), ("Zusammen", ("claude", "local"))):
        mine = [m for m in made if m["route"] in routes]
        out, held = [m for m in mine if m["released"]], [m for m in mine if not m["released"]]
        size, shown, kept = (f"{len(group)} ({len({m['row'] for m in group})})" for group in (mine, out, held))
        yield SECTION, f"| {label} | {size} | {shown} | {counted(out)} | {kept} | {counted(held)} |"
        yield SECTION, f"| {label} | {share(len(flawed(out)), len(out))} | {share(len(held) - len(flawed(held)), len(held))} |"
        # each check over the statements it was asked about; where the code had confirmed one, the first check did not decide
        asked = [m for m in mine if m["first asked"]]
        first, second = [m for m in asked if not m["by_code"]], [m for m in mine if m["second judge asked"]]
        code = [m for m in mine if m["by_code"]]
        by_first = share(sum(m["released by today's gate"] for m in flawed(first)), len(flawed(first)))
        by_second = share(sum(m["released"] for m in flawed(second)), len(flawed(second)))
        by_code = share(len(flawed(code)), len(code))
        yield SECTION, f"| {label} | {len(asked)} | {len(first)} | {by_first} | {len(second)} | {by_second} | {by_code} |"
        if label != "Zusammen":
            n, name = len(flawed(first)), label if label == "Claude" else label.lower()
            yield OPENING, f"| Eintrag 25, {name} | erste Prüfung | {n} {'Aussage' if n == 1 else 'Aussagen'} | {by_first}; mit V1b {by_second} |"


def entry_25():
    rows = filled_sheet(FRESH)
    made = fresh_statements(rows)
    out, held = [m for m in made if m["released"]], [m for m in made if not m["released"]]
    lost = [m for m in held if m["verdict"] == "belegt"]
    kept = sum(bool(r["from"]) for r in rows.values())
    yield BOTH, f"{len(made)} Aussagen in {len(rows)} Zeilen"
    yield SECTION, f"{len(rows) - kept} Zeilen beurteilte er am 23. Dezember neu, {kept} behält sein Urteil"
    answers = {run["run_id"]: run["answer"] for run in data(FRESH / "runs.json")["runs"]}
    yield SECTION, f"Die {sum(len(answers[run]['missing_evidence']) for run in {m['run'] for m in made})} Einträge derselben Antworten"
    yield SECTION, f"auch die {sum(m['by_code'] and m['first asked'] for m in made)} Aussagen, die der Code"
    yield SECTION, f"Zu beiden Routen gehören {sum(len({m['route'] for m in made if m['row'] == n}) > 1 for n in rows)} Zeilen"
    yield BOTH, three(Counter(m["verdict"] for m in made))
    yield from per_route(made)
    yield (OPENING, *BOTH), f"{len(flawed(out))} von {len(out)} freigegebenen Aussagen nicht voll belegt"
    yield (OPENING, *BOTH), f"{len(lost)} von {len(held)} zurückgehaltenen Aussagen voll belegt"
    yield SECTION, f"{len(lost)} der {len(made) - len(flawed(made))} voll belegten Aussagen"
    # who held them back: one judge of the first check against the other, or the second check
    split = [m for m in lost if m["cause"] == "judges_disagree"]
    by_second = [m for m in held if m["second judge asked"]]
    same("entry 25: every supported statement held back has one of the two causes", len(split) + len(by_second), len(lost))
    alone = [sum(m["support"] == {judge} for m in split) for judge in ("astra", "luna")]
    yield SECTION, (
        f"Bei {len(split)} dieser {len(lost)} waren sich die zwei Prüfmodelle der ersten Prüfung uneinig: "
        f"{alone[0]}-mal stimmte nur astra zu, {alone[1]}-mal nur luna"
    )
    yield SECTION, f"Die zweite Prüfung hielt {len(by_second)} von {sum(m['second judge asked'] for m in made)} Aussagen zurück"
    for m in lost:
        by = "zweite Prüfung" if m in by_second else f"erste Prüfung, nur {' und '.join(m['support'])} stimmte zu"
        yield SECTION, f"| {m['row']} | {'Claude' if m['route'] == 'claude' else 'Lokal'}, {m['question']} | {by}"
    by_run = defaultdict(list)
    for m in made:
        by_run[m["run"]].append(m)
    (silent,) = [mine for mine in by_run.values() if not any(m["released"] for m in mine)]
    supported = share(len(silent) - len(flawed(silent)), len(silent))
    yield SECTION, f"In 1 von {len(by_run)} Läufen erschien keine Aussage, obwohl {supported} voll belegt waren"
    bad = flawed(made)
    same("entry 25: insufficiently supported statements the first check let through", [m["row"] for m in bad if m["released by today's gate"]], [])
    yield SECTION, (
        f"Die {len(bad)} teilweise belegten Aussagen, Zeilen {', '.join(m['row'] for m in bad)}, hielt die erste Prüfung alle zurück. "
        f"Bei {sum(len(m['support']) == 1 for m in bad)} von ihnen hatte eines ihrer zwei Prüfmodelle zugestimmt"
    )
    yield OVERLAP, f"{kept} der {len(rows)} Zeilen"
    file = [r["origin"] for sheet in data(VERDICTS)["sheets"] for r in sheet["rows"]]
    yield OVERLAP, f"zusammen {file.count('carried')} von {len(file)} Zeilen"


def entry_30():
    answers, reading = data(READER / "44-urteil-erhan.json")["tasks"], data(READER / "reading.json")
    tasks = {t["task"]: t for t in reading["tasks"]}
    same("entry 30: answers and the changes on the sheet", list(answers), list(tasks))
    same("entry 30: changes read in full and decided", {(a["gelesen"], a["nicht_entscheidbar"]) for a in answers.values()}, {(True, False)})

    def shown(role: str) -> set:
        return {(n, sid) for n, t in tasks.items() for g in t["groups"]
                for section, sid in reading["groups"][g]["roles"][role] if section == t["section"]}

    ticked = {tick: {(n, sid) for n, a in answers.items() for sid in a[tick]} for tick in ("grund", "aenderung")}
    reasons, descriptions, shows, describes = ticked["grund"], ticked["aenderung"], shown("reasons"), shown("statements")
    pairs = sum(len(t["sids"]) for t in tasks.values())
    sentences = {(t["section"], sid) for t in tasks.values() for sid in t["sids"]}
    yield BOTH, f"{len(tasks)} Änderungen, {pairs} Paare aus Satz und Änderung"
    yield SECTION, f"{len(sentences)} verschiedene Sätze"
    yield BOTH, f"{len(reasons)} Gründe, {len(descriptions)} Beschreibungen"
    yield SECTION, f"{len(reasons & descriptions)} Sätze tragen beides"
    yield SECTION, f"Zu {len({n for n, _ in reasons})} von {len(tasks)} Änderungen fand er mindestens einen Grund"
    yield BOTH, f"{len(reasons & shows)} von {len(shows)} gezeigten Gründen"
    yield BOTH, f"{len(reasons & shows)} von {len(reasons)} Gründen"
    yield SECTION, f"{len(descriptions & describes)} von {len(describes)} gezeigten und {len(descriptions & describes)} von {len(descriptions)}"
    yield OPENING, f"{len(reasons & shows)} von {len(shows)} als Grund gezeigten Sätzen"
    yield OPENING, f"{len(reasons & shows)} von {len(reasons)} (Eintrag 30)"


def entry_31():
    mine = {n: verdict for n, verdict, _ in data(SWITCH / "verdicts-erhan.json")["rows"]}
    key = data(SWITCH / "key.json")["rows"]
    group = {k["row"]: k["group"] for k in key if k["part"] == 1}
    same("entry 31: rows judged and rows of part 1", sorted(mine), sorted(group))
    first, other = ([n for n in mine if group[n] == g] for g in (1, 2))
    yield BOTH, f"{len(mine)} Aussagen"
    yield BOTH, three(Counter(mine.values()))
    yield BOTH, f"{sum(mine[n] != 'belegt' for n in first)} von {len(first)} freigegebenen Aussagen nicht voll belegt"
    yield ROW, f"{sum(mine[n] == 'belegt' for n in other)} von {len(other)} anderen voll belegt"
    yield SECTION, f"und {sum(mine[n] == 'belegt' for n in other)} von {len(other)} anderen voll belegt"
    runs = data(SWITCH / "runs-comparison.json")["runs"]
    asked = [r for r in runs if r["arm"] == "new"]
    places = {p["run"] for k in key if k["row"] in mine for p in k["places"]}
    yield SECTION, f"aus {len(places)} von {len(asked)} Läufen, einem je Frage"
    old = {(c["text"], frozenset(c["citations"])) for r in runs if r["arm"] == "old" for c in r["tries"][-1]["record"]["answer"]["claims"]}
    twins = sum((k["text"], frozenset(k["citations"])) in old for k in key if k["row"] in mine)
    yield SECTION, f"{twins} der {len(mine)} Zeilen stehen Wort für Wort"
    yield SECTION, f"zog {len(first)} Aussagen"
    yield SECTION, f"und {len(other)} andere. Jede"
    yield SECTION, f"Ein zweiter Teil mit {len(key) - len(mine)} Zeilen"
    for label, rows in (("von der ersten Prüfung freigegeben", first), ("alle anderen", other)):
        c = Counter(mine[n] for n in rows)
        yield SECTION, f"| {label} | {len(rows)} | {c['belegt']} | {c['teilweise']} | {c['unbelegt']} |"
    logged = [json.loads(line) for line in text(SWITCH / "raw/sheet.jsonl").splitlines()]
    released = {(e["pass"], int(e["statement"][1:])): e["released"] for e in logged if e["final"]}
    same("entry 31: one answer of the second check per row and pass", sorted(released), sorted((p, n) for p in (1, 2, 3) for n in mine))
    weak, good = [n for n in first if mine[n] == "teilweise"], [n for n in mine if mine[n] == "belegt"]
    through = [sum(released[p, n] for n in weak) for p in (1, 2, 3)]
    held = [sum(not released[p, n] for n in good) for p in (1, 2, 3)]
    same("entry 31: rule 4 fails, rule 5 holds", (max(through) * 4 > len(weak), max(held) * 20 <= len(good)), (True, True))
    a, b, c = through
    yield OPENING, f"Unter {len(first)} freigegebenen fand er {len(weak)} nur teilweise belegt"
    yield OPENING, f"in drei Durchgängen {a}, {b} und {c} von {len(weak)} durch"
    same("entry 31: the same count in every pass of rule 5", len(set(held)), 1)
    yield OPENING, f"{held[0]} von {len(good)} in jedem Durchgang"
    yield OPENING, f"| Eintrag 31, lokal, neues Modell | erste Prüfung | {len(weak)} Aussagen | {len(weak)} von {len(weak)}; mit V1b in drei Durchgängen {a}, {b} und {c} von {len(weak)} |"
    cells_4, cells_5 = (" | ".join(f"{k} von {len(of)}" for k in counts) for counts, of in ((through, weak), (held, good)))
    yield SECTION, f"| 4, teilweise belegte freigegeben | {len(weak)} freigegebenen Aussagen | höchstens ein Viertel | {cells_4} | verfehlt |"
    yield SECTION, f"| 5, voll belegte zurückgehalten | allen {len(good)} voll belegten | höchstens 5 % | {cells_5} | erfüllt |"


def handed_over(folder: Path, *names: str) -> None:
    """Each file is the one the folder's SHA256SUMS names."""
    sums = dict(reversed(line.split()) for line in text(folder / "SHA256SUMS").splitlines())
    for name in names:
        same(f"{name}: the file handed over", hashlib.sha256((folder / name).read_bytes()).hexdigest(), sums[name])


def answered(sheet: str, folder: Path = CHANGED, asks: str = "{}-fragen.json", says: str = "{}-urteil-erhan.json") -> tuple[dict, dict]:
    """The questions of one sheet and his answers, both as they were handed over."""
    names = asks.format(sheet), says.format(sheet)
    handed_over(folder, *names)
    asked, said = (data(folder / name) for name in names)
    questions = {q["id"]: q for q in asked["questions"]}
    same(f"{sheet}: sheet and questions answered", (asked["sheet"], list(questions)), (said["sheet"], list(said["answers"])))
    return questions, said["answers"]


def sheet_of_24_december(sheet: str):
    questions, answers = answered(sheet)
    c = Counter(a["wahl"] for a in answers.values())
    positions = {p for q in questions.values() for p in q["positionen"]}
    yield BOTH, f"{len(questions)} Fragen zu {len(positions)} Positionen"
    yield BOTH, f"{c['ja']} ja, {c['nein']} nein, {c['unsicher']} unsicher"
    for name, a in answers.items():
        if a["wahl"] != "ja" or (sheet == "nachtrag" and a["bemerkung"]):
            yield SECTION, f"| {name} | {a['wahl']} | {a['bemerkung']} |"


def entry_32():
    yield from sheet_of_24_december("freigabe")
    questions, answers = answered("freigabe")
    fixed = sum(q["rolle"] == "fester_text" for q in questions.values())
    yield SECTION, f"{len(questions) - fixed} Fragen gelten je einem Satz des Kommentars, {fixed} einem festen Text"
    c = Counter(a["wahl"] for a in answers.values())
    yield OPENING, f"{len(questions)} Fragen mit {c['ja']} ja, {c['nein']} nein und {c['unsicher']} unsicher (Eintrag 32)"


def entry_33():
    yield from sheet_of_24_december("nachtrag")
    said = {name: a["wahl"] for sheet in ("freigabe", "nachtrag") for name, a in answered(sheet)[1].items()}
    held = data(CHANGED / "positions.json")["positions"]
    pairs = sum(said[s["question"]] == "ja" and s["role"] != "fester_text" for p in held.values() for s in p["sentences"])
    rows = [r for r in data(CHANGED / "approvals.json")["rows"] if r["status"] == "approved"]
    same("entry 33: the approved rows beside the two of N8", sum("replaces" not in r for r in rows), pairs)
    same("entry 33: the rows he read again", sorted(r["replaces"] for r in rows if "replaces" in r), ["Z26", "Z28"])
    yield SECTION, f"{pairs} Paare aus Satz und Position"
    yield OPENING, f"die {len(answered('nachtrag')[0])} Fragen eines Nachtrags"


def entry_34():
    handed_over(SHORT, "kurzfassung-nachricht-erhan.md")
    questions, answers = answered("kurzfassung", SHORT)
    message = " ".join(text(SHORT / "kurzfassung-nachricht-erhan.md").replace("‹", "«").replace("›", "»").split())
    held = data(SHORT / "approvals.json")
    c = Counter(a["wahl"] for a in answers.values())
    positions = {p for q in questions.values() for p in q["positionen"]}
    result = f"{c['ja']} ja, {c['B']} Fassung B, {c['beide']} beide"
    yield BOTH, f"{len(questions)} Fragen zu {len(positions)} Positionen"
    yield BOTH, f"{result}, {c['nein']} nein"
    yield OPENING, f"antwortete er auf {len(questions)} Fragen"
    yield OPENING, f"{result} und {c['nein']} nein"
    sentences = [q for q in questions.values() if q["satz"]]
    yield SECTION, f"{len(sentences)} Fragen legten Sätze des Kommentars vor, {len(questions) - len(sentences)} eine Form der Anzeige"
    for name, a in answers.items():
        if a["bemerkung"]:
            yield SECTION, f"| {name} | {a['wahl']} | {a['bemerkung']} |"
    chosen = {"beide": 2, "erster": 1}
    pairs = sum(len(q["positionen"]) * chosen.get(answers[q["id"]]["wahl"], 1) for q in sentences)
    rows = [r for r in held["rows"] if r["sheet"] == held["short_answers"]]
    same("entry 34: the rows of the approvals", (len(rows), {r["status"] for r in rows}), (pairs, {"approved"}))
    yield SECTION, f"{pairs} neue Zeilen aus Satz und Position"
    forms = [q["id"] for q in questions.values() if q["form"] and q["id"] != "P16"]
    yes = [f for f in held["forms"] if f["status"] == "approved"]
    same("entry 34: the forms of the approvals", [f["question"] for f in yes], forms)
    yield SECTION, f"dazu {len(yes)} freigegebene Formen"
    # his «nein» twice: the sheet's text stays refused, and the one shown is his own, as his message holds it
    refused = [f for f in held["forms"] if f["status"] == "nicht zeigen"]
    same("entry 34: the two refusals", [f["question"] for f in refused], [n for n, a in answers.items() if a["wahl"] == "nein"])
    for no in refused:
        (own,) = [f for f in yes if f["question"] == no["question"]]
        same(f"entry 34: {no['question']} was on the sheet", no["wording"]["text"] in json.dumps(questions[no["question"]], ensure_ascii=False), True)
        same(f"entry 34: {no['question']} names his message", own["worded"]["source"], "kurzfassung-nachricht-erhan.md")
    filled = {
        "language_workbook_only": {"end": "1. Juli 2026"}, "percent_of_commentary": {"percent": "10", "exact": "11.79", "rounded": "11.8"},
        "reference_edition": {"day": "1. Juli 2026"},
    }
    for form, slots in filled.items():
        (wording,) = [f["wording"] for f in yes if f["form"] == form]
        shown = wording.get("text") or wording.get("rounded") or wording["general"].removesuffix(" ({place})")
        same(f"entry 34: his words for {form}", shown.format(**slots) in message, True)


def search_questions(name: str) -> tuple[dict, dict]:
    """The frozen questions of one set and his answers. The export is the one the set names, and both agree."""
    handed_over(SEARCH, f"set-{name}.json", f"export-{name}.json", f"message-{name}.md")
    frozen, said = data(SEARCH / f"set-{name}.json"), data(SEARCH / f"export-{name}.json")
    exported = hashlib.sha256((SEARCH / f"export-{name}.json").read_bytes()).hexdigest()
    same(f"set {name}: the export the frozen set names", exported, frozen["export_sha256"])
    questions, answers = {q["id"]: q for q in frozen["questions"]}, said["answers"]
    same(f"set {name}: sheet and questions answered", (frozen["sheet"], sorted(questions)), (said["sheet"], sorted(answers)))
    for n, q in questions.items():
        same(f"set {name}: the sentences of {n}", [e["sentence"] for e in q["evidence"]], answers[n]["saetze"])
        if answers[n].get("frage_ok") == "um":
            same(f"set {name}: the wording of {n}", q["question"], answers[n]["text"])
    return questions, answers


def entry_35():
    questions, answers = search_questions("a")
    drafted = {n: q for n, q in questions.items() if q["group"] == "prepared"}
    c = Counter(answers[n]["frage_ok"] for n in drafted)
    marked = sum(len(q["evidence"]) for q in questions.values())
    corrected = [n for n, q in drafted.items() if q.get("draft_evidence")]
    same("entry 35: a corrected draft is another choice", [n for n in corrected if questions[n]["draft_evidence"] == answers[n]["saetze"]], [])
    yield (OPENING, *BOTH), f"{len(questions)} Fragen mit {marked} Belegsätzen"
    yield BOTH, f"{len(drafted)} Entwürfe: {c['ja']} übernommen, {c['um']} präzisiert"
    yield BOTH, f"bei {len(corrected)} der {len(drafted)}"
    yield SECTION, f"{len(questions) - len(drafted)} Fragen sind mit KI formuliert"
    yield SECTION, f"in {len({q['section'] for q in questions.values()})} Abschnitten"
    yield SECTION, f"({', '.join(corrected)})"


def entry_36():
    questions, answers = search_questions("b")
    c, whole = (Counter(a[k] for a in answers.values()) for k in ("frage_ok", "beleg_ok"))
    before = {n: q.get("draft_evidence") or answers[n]["saetze"] for n, q in questions.items()}
    longer = [n for n in questions if before[n] != answers[n]["saetze"]]
    same("entry 36: he only added sentences", [n for n in longer if not set(before[n]) < set(answers[n]["saetze"])], [])
    same("entry 36: the questions that count", {n for n, q in questions.items() if q["in_main_comparison"]}, {n for n, a in answers.items() if a["beleg_ok"] == "ja"})
    marked = sum(len(a["saetze"]) for a in answers.values())
    yield (OPENING, *BOTH), f"{len(questions)} Fragen mit {marked} Belegsätzen"
    yield BOTH, f"{c['ja']} übernommen, {c['um']} umformuliert, {len(questions) - c['ja'] - c['um']} gestrichen"
    yield BOTH, f"{whole['ja']} ganz beantwortet, {whole['nein']} nicht ganz"
    yield SECTION, f"bei {len(longer)} Fragen erweitert, von {sum(map(len, before.values()))} auf {marked} Sätze"
    for n, a in answers.items():
        if a["beleg_ok"] == "nein":
            yield SECTION, f"| {n} | {a['bemerkung']} |"


def entry_37():
    handed_over(ORDER, "orders.json", "sides.json")
    orders, sides, said, kept = (data(ORDER / f"{n}.json") for n in ("orders", "sides", "verdict", "result"))
    spec = importlib.util.spec_from_file_location("order_code", ORDER / "order_code.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    same("entry 37: result.json and the count", script.score(orders, sides, said), kept)
    c, n = kept["total"], kept["total"]["comparisons"]
    yield OPENING, f"in {c['model']} von {n} Vergleichen besser"
    yield BOTH, f"{n} Vergleiche aus {kept['cells']} Anfragen"
    yield BOTH, f"Modell besser lesbar in {c['model']}, feste besser in {c['fixed']}, kein Unterschied in {c['same']}, nicht entscheidbar in {c['undecided']}"
    yield SECTION, f"{kept['ordered']} von {kept['cells']} Reihenfolgen waren brauchbar"
    yield SECTION, f"In {c['recognised']} von {n} Vergleichen setzte er das Häkchen"
    yield SECTION, f"Code `{said['code']}`"
    reasons = dict(re.findall(r"^- Vergleich (\d), [AB]: (.+)$", text(ORDER / "message-erhan.md"), re.M))
    names = {"pair-a": "Paar 4700.00 + 1368.00"}
    for number, (key, drawn) in enumerate(sides["comparisons"].items(), start=1):
        side = said["verdicts"][key]["urteil"]
        better = {"model": "Modell", "fixed": "feste"}[drawn[side]]
        yield SECTION, f"| {number} | {names.get(drawn['answer'], drawn['answer'])} | {side} | {better} | {reasons[str(number)]} |"


@cache
def recount_of(script: Path):
    """The recount of an evidence page as a module, and what it counts. A file that contradicts another raises."""
    spec = importlib.util.spec_from_file_location(f"recount_{script.parent.name}_{script.stat().st_ino}", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    same(f"{script.relative_to(EVIDENCE)}: the page and its files", module.differences(), [])
    return module, module.counted()


def judged_answers(name: str) -> tuple[dict, dict, dict]:
    """One round of the product's answers: the marks per answer, the counts per group and the page's module."""
    module, c = recount_of(ANSWERS / "scripts/recount.py")
    return c["rounds"][name]["answers"], c["rounds"][name]["groups"], module


def three_marks(group: dict) -> str:
    return ", ".join(f"{word} {group[m]} von {group['asked'][m]}" for word, m in (("korrekt", "korrekt"), ("vollständig", "vollstaendig"), ("brauchbar", "brauchbar")))


def answer_rows(module, answers: dict, names: list[str]):
    """A row of the entry's table per answer, with his remark in a table of its own where he wrote one."""
    for n in names:
        yield SECTION, f"| {module.label(n)} | " + " | ".join(answers[n][m] or "Eintrag 28" for m in module.MARKS) + " |"
        if answers[n]["bemerkung"]:
            yield SECTION, f"| {module.label(n)} | {answers[n]['bemerkung']} |"


def read_today(name: str) -> str:
    _, c = recount_of(ANSWERS / "scripts/recount.py")
    held = c["today"]["rounds"][name]
    return f"Heute lauten {len(held['same'])} von {len(held['same']) + len(held['changed'])} Antworten noch gleich"


def entry_38():
    answers, groups, module = judged_answers("24-december")
    marks = sum(a[m] is not None for a in answers.values() for m in module.MARKS)
    yield BOTH, f"{len(answers)} Antworten, {marks} Urteile"
    yield BOTH, three_marks(groups["all"])
    yield from answer_rows(module, answers, list(answers))
    yield SECTION, read_today("24-december")


def entry_39():
    answers, groups, module = judged_answers("round-1")
    no = [n for n, a in answers.items() if "nein" in (a[m] for m in module.MARKS)]
    yield BOTH, f"{len(answers)} Antworten"
    yield BOTH, three_marks(groups["all"])
    yield SECTION, f"{len(no)} Antworten hatten mindestens ein «nein»"
    yield from answer_rows(module, answers, no)
    before = judged_answers("24-december")[0]
    again = [n for n in answers if n in before]
    same("entry 39: four answers of entry 38, three of them with new words", (len(again), sum(answers[n]["sha256"] != before[n]["sha256"] for n in again)), (4, 3))
    yield OVERLAP, "Eintrag 39 beurteilt vier der sechs Antworten aus Eintrag 38 noch einmal, drei davon mit neuem Wortlaut"


def entry_40():
    answers, groups, module = judged_answers("round-2")
    _, c = recount_of(ANSWERS / "scripts/recount.py")
    no = [n for n, a in answers.items() if a["vollstaendig"] == "nein"]
    yield BOTH, f"dieselben {groups['again']['of']} Antworten und {groups['new']['of']} nie gezeigte"
    yield BOTH, f"dieselben: {three_marks(groups['again'])}; nie gezeigte: {three_marks(groups['new'])}"
    yield from ((where, phrase) for where, phrase in answer_rows(module, answers, no) if "Aus Ziff." not in phrase)
    (reason,) = {answers[n]["bemerkung"] for n in no}
    yield SECTION, f"Bei allen {len(no)} steht derselbe Grund: «{reason}»"
    moved = c["turned"]["vollstaendig"]
    yield SECTION, f"von «nein» auf «ja» bei {module.listed(moved['nein_zu_ja'])}, und von «ja» auf «nein» bei {module.listed(moved['ja_zu_nein'])}"
    yield SECTION, f"bei genau {len(c['places']['two_sentences'])} Positionen"
    same("the opening: ten answers without two sentences", (len(no), module.lead_holds(c)), (10, True))
    yield SECTION, f"aus den vier Arten mit zusammen {sum(c['of_kind'].values())} Positionen"
    yield OPENING, module.LEAD
    before = judged_answers("round-1")[0]
    same("entry 40: four answers with the words of round 1", sum(answers[n]["sha256"] == before[n]["sha256"] for n in before), 4)
    yield OVERLAP, f"Eintrag 40 beurteilt alle {len(before)} aus Eintrag 39 noch einmal, vier davon mit demselben Wortlaut"


def entry_41():
    questions, answers = answered("48b", SECOND, "fragen-{}.json", "antworten-{}.json")
    c = Counter(a["wahl"] for a in answers.values())
    positions = {p for q in questions.values() for p in q["positionen"]}
    yield BOTH, f"{len(questions)} Fragen zu {len(positions)} Positionen"
    yield BOTH, f"{c['ja']} ja, {c['nein']} nein, {c['A']} Wahl der Darstellung"
    yield SECTION, f"«ja» sind {', '.join(n for n, a in answers.items() if a['wahl'] == 'ja').replace(', Q16', ' und Q16')}"
    yield SECTION, f"{sum(bool(q['satz']) for q in questions.values())} Fragen legten je einen Satz"
    yield SECTION, f"{sum(bool(a['bemerkung']) for a in answers.values())} der {len(answers)} Antworten"
    title = text(SECOND / "nachricht-48b.md").split("\n", 1)[0]
    same("entry 41: the title line of the message file", title.startswith("# Nachricht von Erhan zum Bogen 48b"), True)
    yield SECTION, "trägt zusätzlich eine Titelzeile, die nicht von ihm stammt"
    status = Counter(r["status"] for r in data(SECOND / "approvals.json")["rows"] if r["sheet"] == "ergaenzung-bd2b797d3054")
    yield SECTION, f"{status['approved']} Zeilen aus Satz und Position freigegeben, {status['nicht zeigen']} abgelehnt"
    yield SECTION, f"{data(SECOND / 'display.json')['differ']} der 174 Antworten änderten sich"
    # the sentences of this sheet that stood on an earlier one, by the hash of their words
    held = {r["text_sha256"]: r["target"] for r in data(EVIDENCE / "2026-12-20-evidence-answer/approvals.json")["rows"]}
    again = {n: held[h] for n, q in questions.items() for h in q["text_sha256"] if h in held}
    same("entry 41: the sentences of entry 17", (list(again), {p for t in again.values() for p in t}), ([f"Q{n}" for n in range(10, 15)], {"4700.00"}))
    yield OVERLAP, f"Eintrag 41 legt {len(again)} Sätze aus Eintrag 17 noch einmal vor, dort für 4700.00, hier für zwölf andere Positionen (Q10 bis Q14)"
    earlier = [q for sheet, folder in (("freigabe", CHANGED), ("nachtrag", CHANGED), ("kurzfassung", SHORT)) for q in answered(sheet, folder)[0].values()]
    cut = lambda q: {s["sha256"] for s in q["segmente"] or []}  # noqa: E731
    same("entry 41: no sentence of entries 32 to 34", [n for n, q in questions.items() for e in earlier if cut(q) & cut(e)], [])


def entry_42():
    answers, groups, module = judged_answers("round-3")
    sizes = [g["of"] for g in groups.values()]
    same("entry 42: «ja» everywhere", {a[m] for a in answers.values() for m in module.MARKS}, {"ja"})
    yield BOTH, "{} Antworten in vier Gruppen von {}, {}, {} und {}".format(len(answers), *sizes)
    yield BOTH, "in jeder Gruppe überall «ja»: {0} von {0}, {1} von {1}, {2} von {2} und {3} von {3}".format(*sizes)
    titles = ("die zehn, die in Eintrag 40 unvollständig waren (dort 0 von 10 vollständig)", "1374.00 und 4707.20, deren Anzeige sich geändert hatte",
              "fünf nie gezeigte aus denselben 132 Positionen", "1314.00, nie gezeigt, aus den zehn gesenkten Analysen")
    for title, group in zip(titles, groups.values(), strict=True):
        yield SECTION, f"| {title} | " + " | ".join(f"{group[m]} von {group['of']}" for m in module.MARKS) + " |"
    for n, a in answers.items():
        if a["bemerkung"]:
            yield SECTION, f"| {n} | {a['bemerkung']} |"
    _, c = recount_of(ANSWERS / "scripts/recount.py")
    yield SECTION, f"{len(c['places']['notes'])} Positionen und am Paar 1368.00 mit 4700.00"
    yield SECTION, read_today("round-3")
    five, one_more = (f"{groups[g]['korrekt']} von {groups[g]['of']}" for g in ("new", "lowered"))
    yield OPENING, f"zwei Gruppen mit eigenem Nenner, {five} und {one_more}, jede Antwort mit dreimal «ja»"
    before = judged_answers("round-2")[0]
    again = [n for n in answers if n in before]
    same("entry 42: twelve answers of entry 40, all with new words", (len(again), sum(answers[n]["sha256"] == before[n]["sha256"] for n in again)), (12, 0))
    yield OVERLAP, f"Eintrag 42 zwölf der {len(before)} aus Eintrag 40, alle mit neuem Wortlaut"


def entry_43():
    _, c = recount_of(FORTY / "recount.py")
    r, of = c["result"], c["result"]["erstes_gegen_zweites"]
    n, equal, new = r["wiederholt"], r["gleich_belegt_oder_nicht"], r["neue_saetze"]
    drawn = Counter(v for v in c["first"].values() if v)
    decision = (f"«Bei {n} wiederholten Sätzen fiel das Urteil {equal}-mal gleich aus und {n - equal}-mal anders. Unterschiede zwischen Prüfmodellen, die kleiner sind als diese Abweichung, "
                "werden nicht gedeutet.»")
    yield ROW, f"{n} und {sum(new.values())} Aussagen"
    yield BOTH, f"{equal} von {n} gleich in «belegt» gegen «nicht voll belegt»"
    yield BOTH, f"ie {sum(new.values())} nie beurteilten: {new['belegt']} belegt, {new['teilweise']} teilweise, {new['nicht belegt']} nicht belegt"
    yield SECTION, f"({three(drawn, 'nicht belegt')})"
    yield SECTION, f"Die {len(c['turned'])} anderen waren alle zuerst «teilweise» und jetzt «belegt»"
    for first, row in of.items():
        yield SECTION, f"| {first} | " + " | ".join(str(row[k]) for k in ("belegt", "teilweise", "nicht belegt")) + " |"
    yield (OPENING, SECTION), decision
    yield (OPENING, SECTION), f"lle {len(c['turned'])} ander"
    same("entry 43: the nine stand where the page to open names more", (sorted(c["groups"]["more"]), len(c["turned"])), (sorted(c["turned"]), len(c["groups"]["more"])))
    yield OVERLAP, f"{n} der {len(c['second'])} Aussagen aus Eintrag 43 stammen aus Eintrag 14"


def entry_46():
    yield from on_one_line(46, PLAIN, ["Paar 4700.00 + 1368.00"])


def entry_47():
    answers, cases = data(REVIEW / "judgement.json")["tasks"], data(CASES)
    changes = {c["id"]: c for c in cases["changes"]}
    sentences = {(s["edition"], s["section"]): len(s["sentences"]) for s in cases["sections"]}
    at = {n: (changes[n]["edition"], changes[n]["section"]) for n in answers}
    same("entry 47: changes read in full", {a["gelesen"] for a in answers.values()}, {True})
    measured = {n: a for n, a in answers.items() if changes[n]["group"] == "untouched"}

    def reasons(of: dict) -> int:
        return sum(len(a["grund"]) for a in of.values())

    def found(of: dict) -> str:
        return f"{sum(bool(a['grund']) for a in of.values())} von {len(of)} Änderungen"

    yield BOTH, f"{len(answers)} Änderungen, {sum(sentences[p] for p in at.values())} Paare aus Satz und Änderung"
    yield SECTION, f"{sum(sentences[p] for p in set(at.values()))} verschiedene Sätze aus {len(set(at.values()))} Abschnitten"
    yield SECTION, f"{len(measured)} der Änderungen dienen der Messung, {len(answers) - len(measured)} dem Schreiben"
    yield BOTH, f"{reasons(answers)} Gründe"
    yield BOTH, f"u {found(answers)}"
    yield ROW, f"{sum(a['nicht_entscheidbar'] for a in answers.values())} nicht entscheidbar"
    yield SECTION, f"{sum(a['nicht_entscheidbar'] for a in answers.values())} waren nicht entscheidbar"
    yield SECTION, f"{reasons(measured)} Gründe zu {found(measured)}"
    yield SECTION, f"Zu {sum(bool(a['bemerkung'].strip()) for a in answers.values())} Änderungen schrieb er eine Bemerkung"


def entry_48():
    """A question counts by the rule of the experiment: finished, not struck, worded, with at least one marked sentence."""
    tasks = data(CONTEXT / "export.json")["tasks"]
    proposed = [t for t in tasks.values() if t["vorschlag"]]
    kept = [t for t in proposed if not t["gestrichen"]]
    unchanged = sum(t["frage"].strip() == t["vorschlag"].strip() for t in kept)
    counted = [t for t in tasks.values() if t["fertig"] and not t["gestrichen"] and t["frage"].strip() and any(t["auswahl"])]
    own = [t for t in counted if not t["vorschlag"]]
    marked = [sentence for t in counted for chosen in t["auswahl"] for sentence in chosen]
    kinds = Counter(t["art"] for t in counted)
    names = {"alltag": "Alltag", "abgelehnt": "abgelehnt oder mit Bedingung", "zeit": "Zeit", "verlauf": "Verlauf"}

    yield BOTH, f"{len(counted)} von {len(tasks)} Fragen zählen"
    yield BOTH, f"{len(proposed)} Vorschläge: {unchanged} unverändert, {len(kept) - unchanged} umformuliert, {len(proposed) - len(kept)} gestrichen"
    yield ROW, f"{len(marked)} markierte Belegsätze"
    yield SECTION, f"{len(marked)} markierten Belegsätzen in {len({s.rsplit('/', 1)[0] for s in marked})} Abschnitten"
    yield SECTION, f"{len(own)} selbst geschrieben"
    yield SECTION, "; ".join(f"{name} {kinds[key]}" for key, name in names.items())



def entry_49():
    """Every number of both sheets, by the set its answer belongs to: his verdict on the answer, his two answers on each statement."""
    sets, exports = defaultdict(list), {}
    for key, answers, files in (("bogen.key.json", "answers.json", ("ratings-1.json", "ratings-2.json")),
                                ("position/supplement.key.json", "position/supplement-answers.json", ("position/ratings-supplement.json",))):
        ident = {i["id"]: i["answer"] for i in data(MORE / key)["items"]}
        kind = {a["id"]: a["set"] if len(files) == 2 else "supplement" for a in data(MORE / answers)["answers"]}
        for name in files:
            exports[name] = data(MORE / name)
            same(f"entry 49: the sheet of {name}", exports[name]["bogen"], data(MORE / key)["sheet"])
            for r in exports[name]["antworten"]:
                sets[kind[ident[r["id"]]]].append(r)
    verdicts = {name: Counter(r["urteil"] for r in sets[name]) for name in ("main", "reserve")}
    marks = {name: [a for r in rows for a in r["aussagen"]] for name, rows in sets.items()}
    asked = {q["id"] for f in ("set-a.json", "set-b.json") for q in data(SEARCH / f)["questions"]}
    cases = data(MORE / "cases.json")["cases"]

    yield SECTION, f"Teil 1 mit {len(exports['ratings-1.json']['antworten'])} Nummern"
    yield SECTION, f"{len(sets['main'])} Antworten auf {len(cases)} Fragen mit {len(marks['main'])} Aussagen"
    yield BOTH, f"{len(sets['product'])} Antworten des Produkts mit {len(marks['product'])} Aussagen"
    yield BOTH, f"{len(marks['control'])} konstruierte Aussagen"
    yield SECTION, f"Teil 2 mit {len(sets['reserve'])} weiteren Antworten auf dieselben Fragen, {len(marks['reserve'])} Aussagen"
    yield SECTION, f"{len(sets['supplement'])} Antworten des Produkts, {len(marks['supplement'])} Aussagen"
    yield ROW, f"{len(sets['main'])} und {len(sets['reserve'])} Antworten mit {len(marks['main'])} und {len(marks['reserve'])} Aussagen"
    yield ROW, f"Zusatz: {len(sets['supplement'])} Antworten mit {len(marks['supplement'])} Aussagen"
    known = sum(c["id"] in asked for c in cases)
    yield SECTION, f"{known} der Fragen stammen aus den Einträgen 35 und 36, {len(cases) - known} entwarf ein Modell"
    yield OVERLAP, f"Eintrag 49 stellt {known} Fragen aus den Einträgen 35 und 36"
    every = [r for name in ("main", "reserve") for r in sets[name]]
    same("entry 49: no question struck", sum(r["frage"] == "steht drin" for r in every), 0)
    yield SECTION, f"bei {sum(r['frage'] == 'geaendert' for r in sets['main'])} Frage schrieb er die Pflichtaussage um"
    for name, where in (("main", "ie 100"), ("reserve", "ie 60")):
        v = verdicts[name]
        said = f"{v['ja']} ja, {v['teilweise']} teilweise, {v['nein']} nein"
        yield ROW, f"{where}: {said}"
        yield SECTION, f"{where} {'Antworten' if name == 'main' else 'weiteren'}: {said}"
    for name, words in (("main", "der 100 Antworten"), ("reserve", "der 60 weiteren"), ("product", "des Produkts"), ("control", "konstruiert"), ("supplement", "des Zusatzes")):
        of = Counter(a["beleg"] for a in marks[name])
        elsewhere = sum(a["beleg"] == "belegt" and a.get("bezug") == "nein" for a in marks[name])
        yield SECTION, f"| {words} | {of['belegt']} | {of['teilweise']} | {of['nicht belegt']} | {elsewhere} |"


def entry_50():
    export = data(LARGER / "judgement.json")
    answers, cases = export["tasks"], data(LARGER / "cases.json")
    same("entry 50: the cases the sheet was built from", hashlib.sha256((LARGER / "cases.json").read_bytes()).hexdigest(), export["cases_sha256"])
    at = {c["id"]: (c["edition"], c["section"]) for c in cases["new"]}
    same("entry 50: the cases on the sheet", set(answers), set(at))
    same("entry 50: cases read in full", {a["gelesen"] for a in answers.values()}, {True})
    sentences = {(s["edition"], s["section"]): len(s["sentences"]) for s in cases["sections"]}
    editions = Counter(edition for edition, _ in at.values())
    ticked = [a for a in answers.values() if a["grund"]]
    empty = [a for a in answers.values() if not a["grund"]]
    reasons = sum(len(a["grund"]) for a in ticked)
    changes = Counter(tuple(g["key"] for g in c["groups"]) for c in cases["new"])
    asked = {(c["edition"], c["section"], g["gid"]) for c in (*cases["new"], *cases["known"]) for g in c["groups"]}  # every pair of January the import asks about
    named = {n: re.search(r"Abschnitt (\d+\.\d+)", a["anderswo"])[1] for n, a in answers.items() if a["anderswo"].strip()}
    same("entry 50: another section only where nothing is ticked", {n for n in named if answers[n]["grund"] or named[n] == at[n][1]}, set())
    too = sum(all((at[c["id"]][0], named[c["id"]], g["gid"]) in asked for g in c["groups"]) for c in cases["new"] if c["id"] in named)
    yield SECTION, f"{len(answers)} Fälle, je eine Änderung mit einem Abschnitt, {sum(sentences[p] for p in at.values())} Paare aus Satz und Änderung"
    yield ROW, f"{len(answers)} Fälle, {sum(sentences[p] for p in at.values())} Paare aus Satz und Änderung"
    yield SECTION, f"{sum(sentences[p] for p in set(at.values()))} verschiedene Sätze aus {len(set(at.values()))} Abschnitten"
    yield SECTION, f"{len(changes)} verschiedene Änderungen, {sum(n == 2 for n in changes.values())} davon mit zwei Abschnitten"
    yield SECTION, f"{editions['2026-01-01']} der Fälle brachte die Fassung vom 1. Januar 2026, {editions['2026-07-01']} die vom 1. Juli 2026"
    yield (OPENING, *BOTH), f"{reasons} Gründe in {len(ticked)} von {len(answers)} Fällen"
    yield ROW, f"{sum(a['nicht_entscheidbar'] for a in answers.values())} nicht entscheidbar"
    yield SECTION, f"{sum(a['nicht_entscheidbar'] for a in answers.values())} waren nicht entscheidbar"
    yield SECTION, f"In {len(empty)} Fällen kreuzte er im gezeigten Abschnitt nichts an"
    yield SECTION, f"Zu {len(named)} davon nannte er einen anderen Abschnitt"
    yield SECTION, f"Bei {too} fragt der Import auch nach diesem Abschnitt, bei {len(named) - too} nicht"
    yield SECTION, f"In den {len(named) - too} Fällen, in denen der Import nach dem richtigen Abschnitt nicht fragt"
    known = {(c["edition"], c["section"]) for c in data(CASES)["changes"]}
    same("entry 50: its sections stand in entry 47 too", set(at.values()) - known, set())
    yield OVERLAP, f"Die {len(set(at.values()))} Abschnitte sind dieselben wie bei einem Teil von Eintrag 47"


def entry_51():
    rounds = [json.loads((ROUNDS / f"round-{n}.txt").read_text(encoding="utf-8").partition("\n")[2]) for n in (1, 2, 3)]
    rule = hashlib.sha256((ROUNDS / "rule.md").read_bytes()).hexdigest()
    same("entry 51: the rule each export names", {r["regel_sha256"] for r in rounds}, {rule})
    same("entry 51: the rounds, nothing left open", [(r["runde"], r["offen"]) for r in rounds], [(1, []), (2, []), (3, [])])
    words = {"korrekt": "korrekt", "vollstaendig": "vollständig", "brauchbar": "brauchbar"}
    shown, failed = {}, None
    for r in rounds:
        answers = r["antworten"]
        # A later round holds what had not passed, and only answers whose display had changed.
        if failed is not None:
            same(f"entry 51: the answers of round {r['runde']}", set(answers), failed)
            same(f"entry 51: unchanged displays in round {r['runde']}", {n for n, a in answers.items() if shown[n] == a["hash"]}, set())
        shown |= {n: a["hash"] for n, a in answers.items()}
        failed = {n for n, a in answers.items() if any(a[f] != "ja" for f in words)}
        yield SECTION, f"Stand `{r['stand'][:8]}`"
        yield SECTION, f"`{r['sheet']}`"
        said = [f"{word} {sum(a[f] == 'ja' for a in answers.values())} von {len(answers)}" for f, word in words.items()]
        yield ROW, f"Runde {r['runde']}: {', '.join(said)}"
        if len(answers) > 1:
            yield SECTION, f"Runde {r['runde']}: {', '.join(said)}, bestanden {len(answers) - len(failed)} von {len(answers)}"
        if r["runde"] == 1:
            yield OPENING, f"{said[0]}, {said[1]}, {said[2]}"
        if r["runde"] == 2:
            yield OPENING, f"In der zweiten Runde bestanden {len(answers) - len(failed)} von {len(answers)}"
    same("entry 51: what never passed", failed, set())
    same("entry 51: the answer of round 3", set(rounds[2]["antworten"]), {"4700.00"})


def entry_52():
    export, key, result = data(OWN / "judgement.json"), data(OWN / "sheet.json"), data(OWN / "result.json")
    answers = export["antworten"]
    same("entry 52: the sheet", export["sheet"], key["sheet"])
    same("entry 52: the drafts on the sheet", set(answers), {d["id"] for d in key["answers"]})
    same("entry 52: nothing left open", (export["offen"], {a[f] for a in answers.values() for f in ("korrekt", "vollstaendig", "brauchbar")} <= {"ja", "nein"}), ([], True))
    yield SECTION, f"`{export['sheet']}`"
    yield SECTION, f"{len(answers)} Entwürfe aus {sum(arm['runs'] for route in result['routes'].values() for arm in (route['before'], route['with_rule']))} gezählten Läufen"
    by_model = Counter(d["route"] for d in key["answers"])
    yield SECTION, f"{by_model['claude']} von Claude Opus 5.5, {by_model['local']} vom lokalen Modell"
    yield ROW, f"{len(answers)} Entwürfe"
    for route, model in (("claude", "Claude"), ("local", "lokal")):
        for arm, version in (("before", "bisher"), ("with_rule", "geändert")):
            own = [answers[d["id"]] for d in key["answers"] if (d["route"], d["arm"]) == (route, arm)]
            yes = {f: sum(a[f] == "ja" for a in own) for f in ("korrekt", "vollstaendig", "brauchbar")}
            same(f"entry 52: {model}, {version}, as its page counts it", result["judgement"][route][arm], {"answers": len(own), **yes})
            yield SECTION, f"| {model}, {version} | " + " | ".join(f"{n} von {len(own)}" for n in yes.values()) + " |"
            yield ROW, f"{model}, {version}: korrekt {yes['korrekt']} von {len(own)}, vollständig {yes['vollstaendig']} von {len(own)}, brauchbar {yes['brauchbar']} von {len(own)}"


ENTRIES = {n: globals()[f"entry_{n}"] for n in (*range(9, 18), *range(21, 44), 46, 47, 48, 49, 50, 51, 52)}


# --- the comparison ----------------------------------------------------------------------------------


def places(page: str) -> dict:
    """Place to its text, line breaks folded: a named section, or (row or section, entry number)."""
    named = {part.split("\n", 1)[0]: part for part in page.split("\n## ")[1:]}
    found = {name: named[name] for name in (OPENING, OVERLAP)}
    for row in cells(named["Übersicht"], r"\d+"):
        found[ROW, int(row[0])] = " | ".join(row)
    for number, block in blocks(page, r"\d+").items():
        found[SECTION, int(number)] = block.split("\n## ")[0]
    return {place: " ".join(content.split()) for place, content in found.items()}


def compare(place, phrases: set[str], said: str) -> list[str]:
    """The phrases that do not stand in ``said``, and what stands there in the same words with another number."""
    out = []
    for phrase in sorted(phrases):
        exact = re.escape(phrase)
        words = re.sub(r"\d+", r"\\d+", exact)
        if not re.search(rf"(?<!\d){exact}(?!\d)", said):
            out.append(f"{place}: the sheets give «{phrase}», the page does not say so")
        for stated in re.findall(rf"(?<!\d){words}(?!\d)", said):
            part = re.compile(rf"(?<!\d){re.escape(stated)}(?!\d)")
            if not any(part.search(counted) for counted in phrases):  # or part of a longer counted phrase
                out.append(f"{place}: the page says «{stated}», the sheets do not")
    return out


def differences(page: str) -> list[str]:
    expected = defaultdict(set)
    for number, count in ENTRIES.items():
        for where, phrase in count():
            for place in (where,) if isinstance(where, str) else where:
                expected[place if place in (OPENING, OVERLAP) else (place, number)].add(phrase)
    out, contents = [], places(page)
    for place, phrases in expected.items():
        out += compare(place, phrases, contents[place])
    return list(dict.fromkeys(out))


def main() -> int:
    found = differences(text(EVIDENCE / "human-ratings.md")) + causal_page(data(CAUSAL / "results.json"))
    print(*found, f"{len(ENTRIES)} entries counted, {len(found)} difference(s)", sep="\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
