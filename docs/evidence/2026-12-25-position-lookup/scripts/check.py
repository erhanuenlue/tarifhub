"""The status of every position number in the two editions of the stored comparison, the controls, and the reading notes.

    python <this file> run <results.json>    all 1280 positions, 50 numbers that do not exist, the four that a file prints without
                                             their being a position, the controls; exit 1 at a deviation
    python <this file> record                the recorded pages and rows of the tests, and the console's fixtures

``run`` compares what the product says (tools/commentary_rag/list_check.py, through the API) with erwartet.json beside this
folder. That file was made outside this repository by other code and is never an input of the product. A deviation is
reported with both sides: look at the files and name the cause, whoever is wrong.

Run it from the repository root with the commentary venv, the checked originals under data/raw/ and TARIFHUB_ANALYST_STORE_URL
and TARIFHUB_DB_URL set to a copy of the stored comparison. No model, key or network is used and nothing is written but the
named files.
"""

from __future__ import annotations

import collections
import dataclasses
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / "tools" / "commentary_rag"))

import analyst_api  # noqa: E402
import list_check as lc  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"
CLIENT = TestClient(analyst_api.app)
WORDS = {"unverändert": "unverändert", "geändert": "geändert", "neu": "neu", "nur PDF geändert": "nur im PDF geändert"}  # theirs: ours
START, END = "2026-01-01", "2026-07-01"
PAGES = REPO / "tools" / "commentary_rag" / "position_lookup_pages.json"
FIXTURES = REPO / "apps" / "tarifguard" / "tests" / "fixtures"
LISTS, CONSOLE, NOTES = FIXTURES / "list-check.json", FIXTURES / "position-lookup.json", FIXTURES / "reading-notes.json"
# the four numbers that are no position and that a file prints: per number the column and per edition each position with its page or
# cell. Counted outside this repository by other code, like erwartet.json, and never an input of the product
PRINTED = {
    "2520.00": ("TP", {START: {"6400.66": 909, "6401.66": 917}, END: {"6400.66": 916, "6401.66": 924}}),
    "2610.00": ("TP", {START: {"6230.60": 715}, END: {"6230.60": 716}}),
    "6225.56": ("Limitationen", {START: {"6225.60": "I1083"}, END: {"6225.60": "I1084"}}),
    "6230.61": ("Kumulierbarkeit", {START: {"6232.56": "K1091"}, END: {"6232.56": "K1092"}}),
}
# unchanged, unchanged with a notice, in no file, changed in the PDF alone, and those four
LOOKED_UP = ["1021.00", "3451.00", "1999.00", "6299.50", *PRINTED]
# unchanged, changed in the workbook alone, unchanged with a notice, a position whose workbook text names 6225.56, one of 2610.00
# tax points over two pages, the one changed in the PDF alone, one whose workbook text names 6230.61, and the two of 2520.00
RECORDED = ["1021.00", "1762.00", "3451.00", "6225.60", "6230.60", "6299.50", "6232.56", "6400.66", "6401.66"]


def questions() -> list[str]:
    """Every question the page offers: the 174 changed positions and both pairs."""
    listed = get(f"comparisons/{COMPARISON}/questions")["groups"]
    return [*sorted(p["code"] for g in listed for p in g["positions"]), "1368.00+4700.00", "1012.00+1745.00"]


def edition(of: str):
    """The two files of one edition, read as the API reads them."""
    approved = analyst_api.DOCUMENTS.approve()
    return analyst_api._edition(approved, analyst_api._EvidenceFiles(approved), of)


def get(address: str, **asked: object) -> dict:
    """One answer of the API."""
    reply = CLIENT.get(f"/api/v1/{address}", params=asked)
    reply.raise_for_status()
    return reply.json()


def looked_up(numbers: list[str]) -> tuple[dict[str, dict], dict[str, dict]]:
    """The status of each number and the comparison of the two files of July, ten numbers a request."""
    status, notices = {}, {}
    for i in range(0, len(numbers), 10):
        body = get(f"comparisons/{COMPARISON}/list-check", position=numbers[i : i + 10])
        status |= {s["position"]: s for s in body["status"]}
        notices |= {p["position"]: p for p in body["positions"]}
    return status, notices


def places(position: str, sources: list[dict], held: dict) -> list[str]:
    """What does not open as it should: the cells with the tax points and the name in the position's own row, the page with its mark
    on exactly the position's number, at the left under «Pos. Nr.», in each edition that holds the position."""
    wanted = [(k, e) for e in (START, END) if position in held[e].rows for k in ("full_list_xlsx", "full_list_pdf")]
    if [(s["kind"], s["edition"]) for s in sources] != wanted:
        return [f"{position}: not its places in both editions"]
    problems = []
    for s in sources:
        if s["kind"] == "full_list_xlsx":
            row = held[s["edition"]].rows[position]
            by_cell = {ref: (column, text) for column, (ref, text) in row.items()}
            if [by_cell[c][0] for c in s["cells"]] != ["TP", "Bezeichnung"] or len({"".join(filter(str.isdigit, c)) for c in [*s["cells"], row["Pos.-Nr."][0]]}) != 1:
                problems.append(f"{position}: other cells")
            continue
        words = held[s["edition"]].printed.pages[s["page"] - 1]
        found, boxes = analyst_api.mark_text(words, s["find"][0], occurrence=s["occurrence"])
        marked = [w for w in words if w[1:] in boxes]
        if not found or [w[0] for w in marked] != [position] or marked[0][1] > 100:
            problems.append(f"{position}, page {s['page']}: the mark is not on its number")
    return problems


def opened(position: str, sources: list[dict]) -> list[str]:
    """The same through the API, as the viewer asks for it."""
    problems = []
    for s in sources:
        address = f"sources/{s['document_sha256']}"
        if s["mode"] == "cells":
            cells = {c["cell"]: c for c in get(f"{address}/cells", position=s["position"], cell=s["cells"])["cells"]}
            if not all(cells.get(c, {}).get("raw") for c in s["cells"]):
                problems.append(f"{position}: a cell opens empty")
        elif len(get(f"{address}/pages/{s['page']}", mode="text", find=s["find"], occurrence=s["occurrence"])["boxes"]) != 1:
            problems.append(f"{position}: page {s['page']} opens without its one mark")
    return problems


def other(text: str) -> str:
    """The text with its last character changed."""
    return text[:-1] + ("8" if text[-1] != "8" else "9")


def spoiled(position: str, n: int, held: dict) -> dict[str, tuple]:
    """Both editions with one thing changed in memory, per control; ``n`` turns the place that is changed through the row and the entry."""
    out: dict[str, tuple] = {}
    for of in (START, END):
        was = held[of]

        def with_(changed: lc.Edition, of: str = of) -> tuple:
            return (changed, held[END]) if of == START else (held[START], changed)

        def row(column: str, was: lc.Edition = was) -> lc.Edition:
            ref, text = was.rows[position][column]
            return dataclasses.replace(was, rows={**was.rows, position: {**was.rows[position], column: (ref, other(text))}})

        def entry(change, was: lc.Edition = was) -> lc.Edition:
            """Its own pages alone, one word printed otherwise, read again."""
            first = was.printed.entries[position].number[0]
            pages: list[list] = [[] for _ in was.printed.pages]
            for page in range(first, len(pages) + 1):
                if page > first and any(w[0] == "Pos." and w[1] < 70 for w in was.printed.pages[page - 1]):
                    break
                pages[page - 1] = list(was.printed.pages[page - 1])
            change(pages, first)
            printed = lc.PrintedList(was.printed.pages, {**was.printed.entries, position: lc.entries(pages).get(position)})
            return dataclasses.replace(was, printed=printed)

        def word(pages: list[list], first: int) -> None:
            everything = [(p, i) for p in range(first - 1, len(pages)) for i in range(len(pages[p]))]
            p, i = everything[n * 7 % len(everything)]
            pages[p][i] = (other(pages[p][i][0]), *pages[p][i][1:])

        def tariff(pages: list[list], first: int) -> None:
            at = pages[first - 1].index(next(w.word for w in was.printed.entries[position].columns["TP"].words))
            pages[first - 1][at] = (other(pages[first - 1][at][0]), *pages[first - 1][at][1:])

        filled = [c for c, (_, text) in was.rows[position].items() if text]
        dates = [c for c in filled if c.endswith("(Datum)")]
        out[f"a character of a cell, {of}"] = with_(row(filled[n % len(filled)]))
        out[f"a character of the printed entry, {of}"] = with_(entry(word))
        out[f"the tax points of the workbook, {of}"] = with_(row("TP"))
        out[f"the tax points of the PDF, {of}"] = with_(entry(tariff))
        if dates:
            out[f"a date of the workbook, {of}"] = with_(row(dates[n % len(dates)]))
        out[f"the entry is missing, {of}"] = with_(dataclasses.replace(was, printed=lc.PrintedList(was.printed.pages, {**was.printed.entries, position: None})))
        out[f"a file that cannot be read, {of}"] = (None, held[END]) if of == START else (held[START], None)
    return out


def controls_of(share: list[tuple[int, str]]) -> list[tuple[str, str, str]]:
    """Of these positions every control: the position, what was changed, and what the product says then."""
    held = {of: edition(of) for of in (START, END)}
    return [
        (position, what, lc.status(position, None, editions, analyst_api._marks)["state"])
        for n, position in share for what, editions in spoiled(position, n, held).items()
    ]


def invented(known: set[str]) -> list[str]:
    """Fifty numbers that exist in no file: of every 25th position the number one hundredth higher that is no position."""
    out = []
    for position in sorted(known)[::25]:
        number = Decimal(position) + Decimal("0.01")
        while f"{number}" in known:
            number += Decimal("0.01")
        out.append(f"{number}")
    return out[:50]


def rounded(held: dict, known: set[str]) -> list[str]:
    """The numbers that are no position and that a workbook's stored cell begins with, as 1024.0999999999999 (1024.10) with 1024.09."""
    stored = {text or "" for of in (START, END) for row in held[of].rows.values() for _, text in row.values()}
    return sorted({m[1] for text in stored if (m := re.match(r"(\d{4}\.\d{2})\d+$", text))} - known)


def standing(number: str, found: dict, held: dict) -> list[str]:
    """What the product says of one of the four numbers otherwise than counted: the state, the positions, the column, and per place a
    link to exactly that cell, or to that page with its mark on exactly the printed tax points of the position."""
    column, at = PRINTED[number]
    wanted = [(of, position, place) for of in (START, END) for position, place in at[of].items()]
    if (found["state"], found["stands_at"]) != (lc.NO_POSITION, {"positions": list(at[START]), "column": column}):
        return [f"{number}: {found['state']}, {found['stands_at']}"]
    if [(s["edition"], s["page"] or s["cells"][0]) for s in found["sources"]] != [(of, place) for of, _, place in wanted]:
        return [f"{number}: other places"]
    problems = opened(number, found["sources"])
    for s, (of, position, place) in zip(found["sources"], wanted, strict=True):
        if s["mode"] == "cells":
            ref, text = held[of].rows[position][column]
            right = (s["kind"], s["position"], s["cells"]) == ("full_list_xlsx", position, [ref]) and number in text
        else:
            words = held[of].printed.pages[place - 1]
            hit, boxes = analyst_api.mark_text(words, s["find"][0], occurrence=s["occurrence"])
            points = [w.word for w in held[of].printed.entries[position].columns["TP"].words]
            right = s["kind"] == "full_list_pdf" and hit and [w for w in words if w[1:] in boxes] == points and [w[0] for w in points] == [number]
        if not right:
            problems.append(f"{number}: the link to {place} opens something else")
    return problems


def otherwise(number: str, held: dict) -> dict[str, list[tuple]]:
    """Per control both editions with one thing about the number changed in memory, once in each edition."""
    column, at = PRINTED[number]
    out: dict[str, list[tuple]] = collections.defaultdict(list)
    for of in (START, END):
        was = held[of]
        (position, place), free = next(iter(at[of].items())), len(was.printed.pages)

        def put(what: str, row: tuple[str, dict] | None = None, page: tuple[int, list] | None = None, was: lc.Edition = was, of: str = of) -> None:
            pages = list(was.printed.pages)
            if page:
                pages[page[0] - 1] = page[1]
            changed = lc.Edition(was.files, {**was.rows, row[0]: row[1]} if row else was.rows, lc.PrintedList(pages, lc.entries(pages)) if page else was.printed)
            out[what].append((changed, held[END]) if of == START else (held[START], changed))

        for what, instead in (("gone from its place", "1000.01"), ("a longer number in its place", f"{number}1")):
            if column == "TP":
                put(what, page=(place, [(instead, *w[1:]) if w[0] == number else w for w in was.printed.pages[place - 1]]))
            else:
                row = {**was.rows[position], column: (place, was.rows[position][column][1].replace(number, instead))}
                rows = {code: row if bag == position else kept for code, kept in was.rows.items() for bag in [analyst_api.change_brief.bag_code(code)]}
                changed = dataclasses.replace(was, rows=rows)
                out[what].append((changed, held[END]) if of == START else (held[START], changed))
        same = was.rows["1021.00"]
        entry = was.printed.entries["1021.00"].number[0]
        put("one more place in the workbook", row=("1021.00", {**same, "Bemerkungen": (same["Bemerkungen"][0], f"siehe {number}")}))
        put("one more place in the PDF", page=(entry, [*was.printed.pages[entry - 1], (number, 300.0, 700.0, 330.0, 710.0)]))
        put("a row of the workbook", row=(number, same))
        put("an entry of the PDF", page=(free, [(number, *w[1:]) if w[0] == "1021.00" else w for w in was.printed.pages[entry - 1]]))
    return out


def printed() -> tuple[dict, list[str]]:
    """The numbers that a file prints without their being a position, which are those four and no others, and what is said of them
    after each control."""
    held = {of: edition(of) for of in (START, END)}
    texts = [t or "" for of in (START, END) for row in held[of].rows.values() for _, t in row.values()]
    texts += [w[0] for of in (START, END) for page in held[of].printed.pages for w in page]
    numbers = {n for t in texts for n in re.findall(r"(?<![0-9])[0-9]{4}\.[0-9]{2}(?![0-9])", t)}
    others = numbers - {p for of in (START, END) for p in held[of].rows} - set(PRINTED)
    out, problems = {}, [f"{n}: a file prints it, it is no position, and it is not one of the four" for n in sorted(others)]
    said, _ = looked_up([*PRINTED])
    for number in PRINTED:
        found = said[number]
        problems += standing(number, found, held)
        after = {what: [lc.status(number, None, editions, analyst_api._marks)["state"] for editions in both] for what, both in otherwise(number, held).items()}
        after["a file that cannot be read"] = []
        out[number] = {
            "state": found["state"], **(found["stands_at"] or {}),
            "places": [f"{s['edition']}, " + (f"PDF, page {s['page']}" if s["page"] else f"workbook, cell {s['cells'][0]}") for s in found["sources"]],
            "controls": after,
        }
    present = analyst_api._present
    for file in (f for of in (START, END) for f in held[of].files):
        analyst_api._present = lambda approved, sha256, gone=file.sha256: None if sha256 == gone else present(approved, sha256)
        for number, found in looked_up([*PRINTED])[0].items():
            out[number]["controls"]["a file that cannot be read"].append(found["state"])
    analyst_api._present = present
    for number, body in out.items():
        for what, states in body["controls"].items():
            if set(states) != {lc.UNREADABLE if what.startswith("a file") else lc.OPEN}:
                problems.append(f"{number}: {what}, and it says {states}")
        body["controls"] = {what: dict(collections.Counter(states)) for what, states in body["controls"].items()}
    return out, problems


def run(target: Path) -> int:
    """The status of all positions against the second opinion, the numbers that do not exist, every place, and the controls."""
    wanted = json.loads((HERE.parent / "erwartet.json").read_text(encoding="utf-8"))["positionen"]
    pool = ProcessPoolExecutor(5)
    ours, four = pool.submit(looked_up, sorted(wanted)), pool.submit(printed)
    shares = [pool.submit(controls_of, [(n, p) for n, p in enumerate(p for p, v in wanted.items() if v["status"] == "unverändert") if n % 3 == k]) for k in range(3)]
    status, notices = ours.result()
    reading, note_problems = notes()
    held = {of: edition(of) for of in (START, END)}
    problems = [*note_problems]
    for position, theirs in wanted.items():
        mine, july = status[position], theirs[END]
        if mine["state"] != WORDS[theirs["status"]]:
            problems.append(f"{position}: {mine['state']}, the second opinion says {theirs['status']}")
        if mine["designation"] != " ".join(july["bezeichnung"].split()) or Decimal(mine["tax_points"]) != Decimal(july["taxpunkte"]):
            problems.append(f"{position}: another name or other tax points: {mine['designation']}, {mine['tax_points']}")
        if [s["page"] for s in mine["sources"] if s["page"]] != [theirs[e]["pdf_seite"] for e in (START, END) if theirs.get(e)]:
            problems.append(f"{position}: other pages")
    unchanged = [p for p, s in status.items() if s["state"] == lc.UNCHANGED]
    for position in status:
        problems += places(position, status[position]["sources"], held)
    sample = unchanged[::55]
    for position in sample:
        problems += opened(position, status[position]["sources"])

    nowhere = invented(set(wanted))
    remainders = rounded(held, set(wanted))
    absent, _ = looked_up(nowhere)
    problems += [f"{p}: {s['state']} instead of nowhere" for p, s in absent.items() if s["state"] != lc.ABSENT or s["designation"] or s["sources"]]
    near, _ = looked_up(remainders)
    problems += [f"{p}: {s['state']}, and only a rounding remainder begins like it" for p, s in near.items() if s["state"] != lc.ABSENT]
    named, printed_problems = four.result()
    problems += printed_problems

    controls: collections.Counter = collections.Counter()
    for position, what, state in (one for share in shares for one in share.result()):
        controls[what, state] += 1
        if state == lc.UNCHANGED or (what.startswith("a file") and state != lc.UNREADABLE):
            problems.append(f"{position}: {what}, and it says {state}")
    pool.shutdown()
    for position in nowhere:
        for editions in ((None, held[END]), (held[START], None)):
            state = lc.status(position, None, editions, analyst_api._marks)["state"]
            controls["a number of no file while a file cannot be read", state] += 1
            if state != lc.UNREADABLE:
                problems.append(f"{position}: a file cannot be read, and it says {state}")
    whole = [w for of in (START, END) for w in unnamed(of)]
    problems += [f"the row of {w} holds something under no heading" for w in whole]

    with_notice = sorted(p for p in unchanged if notices[p]["columns"])
    results = {
        "what": "the status of every position of the Analysenliste between 1 January and 1 July 2026, by tools/commentary_rag/list_check.py",
        "files": {of: {f.kind: f.sha256 for f in held[of].files} for of in (START, END)},
        "positions": len(status),
        "states": dict(collections.Counter(s["state"] for s in status.values()).most_common()),
        "names_tax_points_and_pages_compared": len(wanted),
        "places": {"checked": sum(len(s["sources"]) for s in status.values()), "opened_through_the_api": 4 * len(sample)},
        "in_no_file": {"asked": len(nowhere), "rule": invented.__doc__.split(": ")[1].rstrip("."), "said_so": sum(s["state"] == lc.ABSENT for s in absent.values()), "numbers": nowhere},
        "beginning_of_a_rounding_remainder": {p: s["state"] for p, s in near.items()},
        "printed_but_no_position": named,
        "unchanged_with_a_notice": {"count": len(with_notice), "positions": with_notice},
        "reading_notes": reading,
        "controls": {what: {state: n for (w, state), n in sorted(controls.items()) if w == what} for what in sorted({w for w, _ in controls})},
        "deviations": sorted(problems),
    }
    target.write_text(json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in results.items() if k not in ("files", "in_no_file", "unchanged_with_a_notice")}, ensure_ascii=False, indent=1))
    return 1 if problems else 0


TEN = ["1006.00", "1245.00", "1314.00", "1374.00", "1446.10", "1718.10", "1727.10", "1749.00", "3333.00", "3396.00"]
NOTED = {"vorschlag": TEN, "monitoring": [*TEN, "4700.00", "4707.10", "4707.20", "1368.00+4700.00"], "fehler": ["6500.56"]}


def notes() -> tuple[dict, list[str]]:
    """At which questions each reading note stands, and what its links mark: exactly the words of its place."""
    said = {q: get(f"comparisons/{COMPARISON}/reading-notes", position=q.split("+"))["notes"] for q in questions()}
    found = {note: [q for q, held in said.items() if note in [n["id"] for n in held]] for note in NOTED}
    problems = [f"note {note}: at {found[note]}" for note, at in NOTED.items() if found[note] != at]
    problems += [f"{q}: a note twice" for q, held in said.items() if len({n["id"] for n in held}) != len(held)]
    sources = {json.dumps(s["source"], sort_keys=True): s for held in said.values() for n in held for s in n["sources"]}
    pages: dict = {}
    for one in sources.values():
        ref = one["source"]
        if ref["page"] not in pages:
            pages[ref["page"]] = analyst_api.page_words(analyst_api.DOCUMENTS.verified(ref["document_sha256"])[0], ref["page"])[2]
        hit, boxes = analyst_api.mark_text(pages[ref["page"]], ref["find"][0], occurrence=ref["occurrence"])
        plain = lambda text: "".join(c for c in text if c.isalnum())  # noqa: E731 - a hyphen at a line's end is not in the stored text
        if not hit or plain("".join(w[0] for w in pages[ref["page"]] if w[1:] in boxes)) != plain(ref["find"][0]):
            problems.append(f"{one['where']}: the mark is not on the words of the place")
    return {"asked": len(said), "at": found, "places_marked": len(sources)}, problems


def unnamed(of: str) -> list[str]:
    """The rows that hold something in a column without a heading, which the product does not read."""
    _, header, rows = analyst_api._german_rows(analyst_api.DOCUMENTS.verified(edition(of).files[0].sha256)[0])
    read = {i for i, name in enumerate(header) if name and header.index(name) == i}
    return [code for code, (_, values) in rows.items() if any(v not in (None, "") for i, v in enumerate(values) if i not in read)]


def record() -> int:
    """The pages of the recorded positions as poppler reads them and their whole rows, in both editions; and for the console's mock
    what the API says of the numbers its tests look up and of the positions it has an answer to."""
    body: dict = {"what": f"Recorded from the BAG's originals of both editions (public) by {Path(__file__).relative_to(REPO)}", "files": {}, "pages": {}, "rows": {}}
    for of in (START, END):
        held = edition(of)
        starts = {p: min(c.page for c in e.columns.values()) for p, e in held.printed.entries.items()}
        order = sorted(set(starts.values())) + [len(held.printed.pages) + 1]
        pages = sorted({n for p in RECORDED for n in range(starts[p], order[order.index(starts[p]) + 1])})
        body["files"][of] = {f.kind: {"sha256": f.sha256, "url": f.url} for f in held.files}
        body["pages"][of] = {str(n): [[w[0], *(round(v, 2) for v in w[1:])] for w in held.printed.pages[n - 1]] for n in pages}
        body["rows"][of] = {p: {c: list(cell) for c, cell in held.rows[p].items()} for p in RECORDED}
    write(PAGES, body)
    asked = [*json.loads(LISTS.read_text(encoding="utf-8"))["positions"], *LOOKED_UP]
    status, notices = looked_up(asked)
    write(CONSOLE, {"_provenance": f"{body['what']} record, through GET /api/v1/comparisons/<key>/list-check", "status": status, "positions": {p: notices[p] for p in LOOKED_UP}})
    said = {q: get(f"comparisons/{COMPARISON}/reading-notes", position=q.split("+")) for q in questions()}
    whole = {k: v for k, v in next(iter(said.values())).items() if k not in ("comparison_key", "positions", "notes")}
    write(NOTES, {"_provenance": f"{body['what']} record, through GET /api/v1/comparisons/<key>/reading-notes", "body": whole, "notes": {q: b["notes"] for q, b in said.items() if b["notes"]}})
    return 0


def write(target: Path, body: dict) -> None:
    """One line per page and row, so that a change can be read."""
    def drawn(held: object, depth: int) -> str:
        if depth and isinstance(held, dict):
            pad = " " * (4 - depth)
            return "{\n" + ",\n".join(f"{pad}{json.dumps(k, ensure_ascii=False)}: {drawn(v, depth - 1)}" for k, v in held.items()) + "\n" + pad[1:] + "}"
        return json.dumps(held, ensure_ascii=False, separators=(",", ":"))

    text = drawn(body, 3 if "pages" in body else 2) + "\n"
    if json.loads(text) != body:
        raise SystemExit(f"{target.name}: not written as it is")
    target.write_text(text, encoding="utf-8")
    print(f"{target.relative_to(REPO)}: {len(text) // 1024} KB")


if __name__ == "__main__":
    command, *names = sys.argv[1:] or [""]
    if command == "run" and len(names) == 1:
        raise SystemExit(run(Path(names[0])))
    if command == "record" and not names:
        raise SystemExit(record())
    print(__doc__)
    raise SystemExit(2)
