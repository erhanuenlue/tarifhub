"""Recount the lookup time measurement of 26 December 2026 and compare it with the evidence page.

    python3 docs/evidence/2026-12-26-lookup-time/check.py
    scripts/analyst python docs/evidence/2026-12-26-lookup-time/check.py --originals

The first call needs Python alone. With --originals every answer is also checked against the two
workbooks and the July commentary of the BAG in data/raw/ (step 2 of the start puts them there).
Exit 1 at the first difference.
"""

import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PAGE = HERE.with_suffix(".md")
RAW = ROOT / "data" / "raw" / "bag" / "al"
# (what the pair asks, task by hand, task with TarifHub), in the order of the page
PAIRS = [
    ("Acht Nummern: Welche sind geändert?", "a01", "a06"),
    ("Tarif geändert", "a07", "a02"),
    ("Keine Änderung", "a05", "a10"),
    ("Eine Textangabe geändert", "a09", "a04"),
    ("Eine Textangabe geändert", "a12", "a11"),
    ("Eine Textangabe geändert", "a03", "a08"),
]
KIND = {"Tarif geändert": ["Taxpunkte"], "Keine Änderung": [], "Eine Textangabe geändert": ["Bemerkungen"]}


def stop(text):
    raise SystemExit("STOP: " + text)


def rows(tasks):
    """The table of the page, built from the stored answers alone."""
    out = []
    for asks, by_hand, with_tool in PAIRS:
        cells = [asks]
        for name, way in ((by_hand, "hand"), (with_tool, "tarifhub")):
            task = tasks[name]
            if task["weg"] != way or task["status"] != "fertig":
                stop(f"{name} is not a finished task of the way «{way}»")
            if asks in KIND:
                if len(task["positionen"]) != 1 or task["antwort"]["angaben"] != KIND[asks]:
                    stop(f"{name} does not answer «{asks}»")
                cells.append(task["positionen"][0])
            else:
                if len(task["positionen"]) != 8 or len(task["antwort"]["positionen"]) != 3:
                    stop(f"{name} is not the task with eight positions and three answers")
                cells.append("drei geänderte gefunden")
            cells.append(f"{task['dauer_ms'] / 1000:.1f} s")
        out.append("| " + " | ".join(cells) + " |")
    return out


def workbook(edition):
    import openpyxl

    file = next((RAW / edition).glob("Analysenliste*Excel-Format.xlsx"))
    sheet = list(openpyxl.load_workbook(file, read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True))
    start = next(i for i, row in enumerate(sheet) if row and "Pos.-Nr." in [str(c).strip() for c in row if c])
    head = [str(c).strip() if c else "" for c in sheet[start]]
    code = head.index("Pos.-Nr.")
    book = {}
    for row in sheet[start + 1 :]:
        if row[code] is None:
            continue
        position = str(row[code]).strip()
        position = f"{float(position):.2f}" if re.fullmatch(r"\d+(\.\d+)?", position) else position
        book[position] = {
            k: "" if v is None else re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(v))).replace("\u00ad", "")
            for k, v in zip(head, row)
            if k and "Datum" not in k
        }
    return book


def against_originals(tasks):
    """What changed between the two workbooks, and the pages of the commentary that print the number."""
    january, july = workbook("2026-01-01"), workbook("2026-07-01")
    commentary = next((RAW / "2026-07-01").glob("Kommentar*.pdf"))
    text = subprocess.run(["pdftotext", "-layout", str(commentary), "-"], capture_output=True, text=True, check=True).stdout
    pages = text.split("\f")

    def changed(position):
        return sorted(k for k in july[position] if january[position].get(k) != july[position][k])

    right = {"hand": 0, "tarifhub": 0}
    for name, task in tasks.items():
        answer, positions = task["antwort"], task["positionen"]
        if len(positions) > 1:
            good = sorted(answer["positionen"]) == sorted(p for p in positions if changed(p))
        else:
            position = positions[0]
            good = changed(position) == sorted("TP" if a == "Taxpunkte" else a for a in answer["angaben"])
            if answer["angaben"]:
                good = good and position in pages[answer["seite"] - 1]
            if "tarif" in answer:
                good = good and [float(january[position]["TP"]), float(july[position]["TP"])] == answer["tarif"]
        if not good:
            stop(f"{name}: the answer is not what the files of the BAG say")
        right[task["weg"]] += 1
    return right


def main():
    record = json.loads((HERE / "answers.json").read_text(encoding="utf-8"))
    tasks = record["tasks"]
    if not record["finished"] or sorted(tasks) != sorted(name for _, *pair in PAIRS for name in pair):
        stop("the record is not the finished measurement of twelve tasks")
    page = PAGE.read_text(encoding="utf-8")
    table = re.search(r"<!-- check: table -->\n\n(.*?)\n\n<!-- /check -->", page, re.S)
    if not table or table.group(1).split("\n")[2:] != rows(tasks):
        stop("the table of the page is not the recount")
    faster = sum(tasks[tool]["dauer_ms"] < tasks[hand]["dauer_ms"] for _, hand, tool in PAIRS)
    words = {5: "In fünf von sechs Aufgabenpaaren brauchte der Autor mit TarifHub weniger Zeit als von Hand."}
    if words.get(faster, "-") not in page:
        stop(f"the page does not say {faster} of {len(PAIRS)} pairs")
    print(f"less time with TarifHub: {faster} of {len(PAIRS)} pairs; the table of the page is the recount")
    if "--originals" in sys.argv[1:]:
        right = against_originals(tasks)
        if right != {"hand": 6, "tarifhub": 6}:
            stop(f"right answers: {right}")
        print("against the files of the BAG: 6 of 6 answers right by hand, 6 of 6 with TarifHub")


if __name__ == "__main__":
    main()
