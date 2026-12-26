"""Counts of the second rating from the three tables in summen.json: equal verdicts, Cohen's kappa, stricter and milder.

    python3 zaehlen.py                print the counts, exit 1 when the tables contradict each other
    python3 zaehlen.py README.md      also check that every counted line stands in that page

Needs Python only. The single verdicts are not in the repository, so the tables are the starting point. The figures of
the two models carry no table: they are shown as stored, not recomputed."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TITLES = {"fruehere_20": "Frühere 20", "alle_40": "Alle 40", "neue_20": "Neue 20"}


def kappa(table):
    """Unweighted Cohen's kappa of a square table, None when both people use one and the same level."""
    n = sum(map(sum, table))
    observed = sum(row[i] for i, row in enumerate(table)) / n
    expected = sum(sum(row) * sum(column) for row, column in zip(table, zip(*table))) / (n * n)
    return None if expected == 1 else (observed - expected) / (1 - expected)


def two_levels(table):
    """«ja» against «teilweise oder nein»."""
    (a, b, c), *rest = table
    return [[a, b + c], [sum(row[0] for row in rest), sum(sum(row[1:]) for row in rest)]]


def counts(table):
    cells = [(i, j, value) for i, row in enumerate(table) for j, value in enumerate(row)]
    coarse = two_levels(table)
    return {
        "n": sum(map(sum, table)),
        "gleich": sum(v for i, j, v in cells if i == j),
        "kappa": kappa(table),
        "gleich_zwei": coarse[0][0] + coarse[1][1],
        "kappa_zwei": kappa(coarse),
        "strenger": sum(v for i, j, v in cells if j > i),
        "milder": sum(v for i, j, v in cells if j < i),
    }


def contradictions(data):
    """What cannot be true of these sums, as a list of sentences."""
    tables, found = data["tabellen"], []
    for name, size in (("fruehere_20", 20), ("neue_20", 20), ("alle_40", 40)):
        if sum(map(sum, tables[name])) != size:
            found.append(f"{name} does not hold {size} answers")
    added = [[a + b for a, b in zip(x, y)] for x, y in zip(tables["fruehere_20"], tables["neue_20"])]
    if added != tables["alle_40"]:
        found.append("the two groups of 20 do not make up the table of 40")
    if [sum(row) for row in tables["fruehere_20"]] != [16, 4, 0]:
        found.append("the author's row sums are not those of the registered reference E1 (16, 4, 0)")
    if sum(data["kontrolle_fachperson"].values()) != 20:
        found.append("the control does not hold 20 answers")
    for name, parts in data["nachtraeglich"].items():
        c = counts(tables[name])
        if [sum(column) for column in zip(*parts.values())] != [c["n"] - c["gleich"], c["n"]]:
            found.append(f"the later count of {name} does not add up to the differing verdicts of its table")
    return found


def lines(data):
    """The counted table rows as the page shows them."""
    rows = []
    for name in TITLES:
        c = counts(data["tabellen"][name])
        rows.append(f"| {TITLES[name]} | {c['gleich']} von {c['n']} | {c['kappa']:.2f} | {c['gleich_zwei']} von {c['n']} | "
                    f"{c['kappa_zwei']:.2f} | {c['strenger']} | {c['milder']} |")
        rows += [f"| {level} | " + " | ".join(map(str, row)) + " |" for level, row in zip(data["stufen"], data["tabellen"][name])]
    forty = data["tabellen"]["alle_40"]
    for verdicts in (map(sum, zip(*forty)), map(sum, forty)):  # columns: the specialist, rows: the author
        rows.append(", ".join(f"{n} {level}" for n, level in zip(verdicts, data["stufen"])))
    k = data["kontrolle_fachperson"]
    rows.append(f"nein {k['nein']}, teilweise {k['teilweise']}, ja {k['ja']}")
    for model, groups in data["modelle_gegen_fachperson"].items():
        rows.append(f"| {model} | " + " | ".join(f"{g['gleich']} von {g['von']} | {g['kappa']:.2f}" for g in groups.values()) + " |")
    for name, parts in data["nachtraeglich"].items():
        rows.append(f"| {TITLES[name]} | " + " | ".join(f"{differing} von {n}" for differing, n in parts.values()) + " |")
    return rows


def missing(data, page):
    """The counted lines the page does not hold as often as the data needs them."""
    rows, held = lines(data), page.splitlines()
    return sorted({r for r in rows if (sum(r == h for h in held) if r[0] == "|" else page.count(r)) < rows.count(r)})


def main(arguments):
    data = json.loads((HERE / "summen.json").read_text(encoding="utf-8"))
    found = contradictions(data)
    print("\n".join(lines(data)))
    if arguments:
        found += [f"not in the page: {row}" for row in missing(data, Path(arguments[0]).read_text(encoding="utf-8"))]
    print("\n".join(found) or "OK")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
