"""Causes of the Z4 answers the human reference did not accept: the rater's local sheet and
the publishable count per cause.

The unit is the answers of a protected run that the registered reference E1 rated other than
``ja``, and the answers the rater rechecked after registration (post hoc, outside E1). The
rater assigns exactly one cause of a closed list to each (``CAUSES``, the list of interim
report 1 and "keine davon"). Published is the count per cause over these answers together:
never per answer, per variant or per family; the rater's remarks stay in the sheet.

* ``sheet <run folder> ...``: writes ``ursachen-E1.csv`` into a new local folder: the
  definitions, the path of the packet's reading copy, and one row per answer with its ID, the
  verdict, hints computed from the run's records (how many passages the question's sources
  name, how many of them were supplied to the generator and cited by the answer, the searches,
  the extractor's records and errors) and an empty cause and remark. It prints the sheet's path
  and its row count only.
* ``count <run folder> ... --sheet <filled sheet> --out <file>``: checks the filled sheet (the
  rows and their fixed columns as written, exactly one cause of the list per row, a remark
  where "keine davon" is chosen, "Extraktion" only on an answer of variant C) and writes the
  publishable count per cause with the sheet's SHA-256, the date and the definitions used. A
  problem is printed by row number, never by answer, and "Extraktion" on an answer of another
  variant without its row (a row number would tell which rows are of C). The post-hoc answers are
  published as a number, not by ID. Over the answers assigned to "Retrieval" together it also
  writes what the run's records show of the passages their questions' sources name: how many
  answers lacked at least one of them, how many had all of them supplied, and how many have
  sources that name no passage key. An answer with all of them supplied contradicts the
  definition of "Retrieval": the three counts are printed and nothing is written. Before that,
  and before it writes, it checks that the counts, read with what the evidence page already
  publishes per variant, do not tell the variant of a post-hoc answer (the one answer of the
  unit the page names) or of the answers any count is about; if they do, it stops without
  printing a count.

The run folder holds the test itself, so this module reads, besides the cell records, only the
registered rating, the blinding key and the frozen question file (Erhan, 20 December 2026),
and prints nothing of them. An error is printed by its class only.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from itertools import combinations, combinations_with_replacement
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_questions as zq
import z4_usage as zu

RATER = "E1"
SHEET = f"ursachen-{RATER}.csv"
# The closed list of causes with the definitions the rater assigns by (interim report 1, Table
# "Fehlerkatalog nach Ursache", and "keine davon"). Reworded only before the rater assigns.
CAUSES = (
    ("Quelle", "Was die Frage braucht, steht nicht in den zugelassenen Dokumenten, oder das "
               "Dokument selbst ist unklar oder falsch."),
    ("Retrieval", "Die nötige Passage ist im Index und war nicht unter den Passagen, die der "
                  "Generator erhielt."),
    ("Version", "Die Antwort nutzt die falsche Fassung oder vermischt Gültigkeitsdaten."),
    ("Extraktion", "Ein Datensatz des Änderungsextraktors war falsch oder fehlte, und die "
                   "Antwort folgt ihm (nur Variante C)."),
    ("Schlussfolgerung", "Die nötigen Passagen waren geliefert, und die Antwort lässt trotzdem "
                         "etwas aus, liest es falsch oder behauptet zu viel."),
    ("Richter", "Beim Wiederlesen war das Urteil selbst zu streng oder zu milde. E1 bleibt wie "
                "registriert."),
    ("keine davon", "Keine dieser Ursachen. Eine Bemerkung sagt, welche."),
)  # fmt: skip
FIXED = ("answer_id", "urteil", "passagen_der_quellen", "davon_geliefert", "davon_zitiert",
         "quellen_ohne_passagenschluessel", "suchen", "extraktor")  # fmt: skip
COLUMNS = (*FIXED, "ursache", "bemerkung")
VERDICTS = ("ja", "teilweise", "nein")
FORMAT = "tarifhub-z4-causes/1"
NONE_OF_THESE = "keine davon"


VARIANT_ONLY = {"Extraktion": {"C"}}  # a cause that, by its definition, only one variant can have
# The variants whose citation recall the evidence page publishes as complete (section 4: under both
# typed judges each required statement of B's answers stands in a passage they cite). Read
# strictly, no answer of theirs lacked a passage it needed.
RECALL_COMPLETE = {"B"}
RETRIEVAL = "Retrieval"
LACKED = "a_named_passage_not_supplied"
SUPPLIED = "every_named_passage_supplied"
NO_KEY = "no_passage_key_named"


class Refused(ValueError):
    """A filled sheet that cannot be counted; the message names rows by number only."""


class Disclosure(ValueError):
    """Counts that would tell the variant of an answer, read with the published page."""


class Contradiction(ValueError):
    """Answers assigned to Retrieval that had every named passage; the message holds counts only."""


def _possible(sizes: Mapping[str, int], allowed: Mapping[str, set], answers: Counter) -> bool:
    """Whether ``answers`` (a number per variant) can fill groups of these sizes, each only from
    its allowed variants: no union of groups may need more answers than its variants hold."""

    return all(
        sum(sizes[g] for g in some)
        <= sum(answers[v] for v in set().union(*(allowed[g] for g in some)))
        for k in range(1, len(sizes) + 1)
        for some in combinations(sizes, k)
    )


def tells_a_variant(
    counts: Mapping[str, int], lacked: int, e1_variants: Sequence[str], post_hoc: int
) -> bool:
    """Whether a reader can tell the variant of a post-hoc answer, or the one variant of all
    answers a count is about, from the counts per cause, the number of Retrieval answers that
    lacked a named passage, and what the page publishes: the numbers per variant of the unit's E1
    answers, the definitions, and the variants with complete citation recall.

    Every distribution of the variants over the answers that leaves the counts possible is one a
    reader must reckon with; a variant is told when only one is left. It is asked three times: by
    the definitions alone, and with the variants of complete recall barred from the answers that
    lacked a named passage, then from every Retrieval answer (by its definition each lacked a
    passage it needed). A reading the counts contradict tells nothing. A cause of one variant by
    its own definition (``VARIANT_ONLY``) tells nothing new.
    """

    sizes = {**counts, RETRIEVAL: counts.get(RETRIEVAL, 0) - lacked, LACKED: lacked}
    sizes = {group: n for group, n in sizes.items() if n}
    for barred in ((), (LACKED,), (LACKED, RETRIEVAL)):
        allowed = {
            group: VARIANT_ONLY.get(
                group, set(zu.VARIANTS) - (RECALL_COMPLETE if group in barred else set())
            )
            for group in sizes
        }
        worlds = [
            (guess, Counter([*e1_variants, *guess]))
            for guess in combinations_with_replacement(zu.VARIANTS, post_hoc)
            if _possible(sizes, allowed, Counter([*e1_variants, *guess]))
        ]
        seen = [{v for guess, _ in worlds for v in guess}] if post_hoc else []
        seen += [
            {v for _, answers in worlds for v in allowed[group]
             if answers[v] and _possible({**sizes, group: sizes[group] - 1}, allowed,
                                         answers - Counter([v]))}
            for group in sizes if group not in VARIANT_ONLY
        ]  # fmt: skip
        if any(len(variants) == 1 for variants in seen):
            return True
    return False


def retrieval_supply(fixed: Sequence[Mapping], causes: Sequence[str]) -> dict[str, int]:
    """Over the answers assigned to Retrieval together: how many lacked at least one passage their
    question's sources name, how many had every one, how many have no passage key to look for."""

    supply = {LACKED: 0, SUPPLIED: 0, NO_KEY: 0}
    for row, cause in zip(fixed, causes, strict=True):
        if cause == RETRIEVAL:
            named, supplied = int(row["passagen_der_quellen"]), int(row["davon_geliefert"])
            supply[NO_KEY if not named else SUPPLIED if supplied == named else LACKED] += 1
    return supply


def _json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line]


def registered(rating_path: Path, register_path: Path) -> dict:
    """The rating file, refused unless its bytes are the ones the register holds for it."""

    entries = [e for e in _jsonl(register_path) if e["rater_id"] == RATER]
    digest = hashlib.sha256(Path(rating_path).read_bytes()).hexdigest()
    if len(entries) != 1 or entries[0]["sha256"] != digest:
        raise ValueError("the rating is not the registered one")
    rating = _json(rating_path)
    if rating["rater_id"] != RATER or rating["packet_sha256"] != entries[0]["packet_sha256"]:
        raise ValueError("the rating is not the registered one")
    return rating


def rows(folder: Path, questions_path: Path, rating_path: Path, register_path: Path,
         post_hoc: Sequence[tuple[str, str]]) -> list[dict]:  # fmt: skip
    """The sheet's fixed columns, one row per answer of the unit, computed from the run."""

    run = _json(folder / "matrix" / "run.json")
    raw = Path(questions_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != run["questions_sha256"]:
        raise ValueError("not the run's frozen question file")
    sources = {q["question_id"]: q["sources"] for q in json.loads(raw)["questions"]}
    rating = registered(rating_path, register_path)
    rated = {r["answer_id"]: r["overall"] for r in rating["ratings"]}
    if any(v not in VERDICTS for v in rated.values()):
        raise ValueError("a rating outside the codes")
    unit = [(aid, verdict) for aid, verdict in rated.items() if verdict != "ja"]
    if len({aid for aid, _ in post_hoc}) != len(post_hoc):
        raise ValueError("a post-hoc answer given twice")
    for aid, verdict in post_hoc:
        if aid in rated or verdict not in VERDICTS[1:]:
            raise ValueError("a post-hoc answer must lie outside the reference and not be ja")
        unit.append((aid, f"{verdict} (post hoc, ausserhalb {RATER})"))
    key = {e["answer_id"]: e for e in _json(folder / "key.json")["items"]}
    records = {
        (r["question_id"], r["variant"], r["repetition"]): r
        for r in _jsonl(folder / "matrix" / "records.jsonl")
        if r["run_id"] == run["run_id"]
    }
    named_anywhere = {s["passage_key"] for q in sources.values() for s in q if s.get("passage_key")}
    supplied_anywhere = {k for r in records.values() for k in r["supplied_passage_keys"]}
    if named_anywhere and not named_anywhere & supplied_anywhere:  # another key space
        raise Refused("no passage key of a source was ever supplied in a cell of the run")
    out = []
    for aid, verdict in unit:
        entry = key[aid]
        record = records[(entry["question_id"], entry["variant"], entry["repetition"])]
        named = {s["passage_key"] for s in sources[entry["question_id"]] if s.get("passage_key")}
        without = sum(not s.get("passage_key") for s in sources[entry["question_id"]])
        extractor = record["extractor"]
        out.append({
            "answer_id": aid,
            "urteil": verdict,
            "passagen_der_quellen": str(len(named)),
            "davon_geliefert": str(len(named & set(record["supplied_passage_keys"]))),
            "davon_zitiert": str(len(named & set(record["cited_passage_keys"]))),
            "quellen_ohne_passagenschluessel": (
                str(without) if sources[entry["question_id"]] else "keine Quelle"
            ),
            "suchen": str(len(record["searches"])),
            "extraktor": (
                "kein Extraktor" if extractor is None
                else f"Datensätze {extractor['records']}, Fehler {len(extractor['errors'])}"
            ),
        })  # fmt: skip
    return out


def render(fixed: Sequence[Mapping], packet_md: Path) -> str:
    """The sheet: the definitions and the packet's path above the rows (CSV, semicolons)."""

    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(["Ursachen", "genau eine je Zeile in die Spalte ursache, wörtlich wie hier"])
    writer.writerows(CAUSES)
    writer.writerow(["Paket", str(packet_md)])
    writer.writerow([
        "Veröffentlicht",
        "nur die Zahl je Ursache über alle Zeilen zusammen; nie je Antwort, je Variante oder je "
        "Familie; die Bemerkungen bleiben lokal",
    ])  # fmt: skip
    writer.writerow([])
    writer.writerow(COLUMNS)
    writer.writerows([[row[c] for c in FIXED] + ["", ""] for row in fixed])
    return buffer.getvalue()


def read_sheet(path: Path) -> tuple[dict[str, str], list[dict]]:
    """The definitions and the rows of a filled sheet, as a spreadsheet may save it again
    (semicolons or commas, with or without a byte order mark)."""

    text = Path(path).read_bytes().decode("utf-8-sig")
    lines = text.splitlines()
    start = next((n for n, line in enumerate(lines) if line.startswith("answer_id")), None)
    if start is None:
        raise Refused("the sheet has no row of column names")
    delimiter = ";" if lines[start].count(";") >= lines[start].count(",") else ","
    preamble = list(csv.reader(lines[:start], delimiter=delimiter))
    names = {name for name, _ in CAUSES}
    definitions = {row[0].strip(): row[1].strip() for row in preamble if row and row[0] in names}
    table = [
        {k: (v or "").strip() for k, v in row.items() if k}
        for row in csv.DictReader(lines[start:], delimiter=delimiter)
        if any((v or "").strip() for v in row.values())
    ]
    return definitions, table


def checked(fixed: Sequence[Mapping], definitions: Mapping, table: Sequence[Mapping],
            variants: Sequence[str]) -> list[str]:  # fmt: skip
    """The cause of each row, or the sheet refused with every problem by row number."""

    if definitions != dict(CAUSES):
        raise Refused("the definitions differ from the ones the sheet was written with")
    if [{c: row.get(c, "") for c in FIXED} for row in table] != [dict(r) for r in fixed]:
        raise Refused(
            f"the rows differ from the {len(fixed)} written ones (a row, an answer ID or a "
            "hint was changed)"
        )
    names, problems, wrong_extraction = [name for name, _ in CAUSES], [], False
    for n, (row, variant) in enumerate(zip(table, variants, strict=True), start=1):
        cause = row.get("ursache", "")
        if not cause:
            problems.append(f"row {n}: no cause")
        elif cause not in names:
            problems.append(f"row {n}: not exactly one cause of the list")
        elif cause == NONE_OF_THESE and not row.get("bemerkung"):
            problems.append(f"row {n}: '{NONE_OF_THESE}' needs a remark")
        elif cause == "Extraktion" and variant != "C":
            wrong_extraction = True
    if wrong_extraction:
        problems.append("'Extraktion' on an answer without extractor (rows not named: the sheet's "
                        "column extraktor shows them)")  # fmt: skip
    if problems:
        raise Refused("; ".join(problems))
    return [row["ursache"] for row in table]


def count(folder: Path, fixed: Sequence[Mapping], sheet: Path, post_hoc: Sequence[str],
          date: str) -> dict:  # fmt: skip
    """The publishable count per cause over the unit's answers together."""

    key = {e["answer_id"]: e["variant"] for e in _json(folder / "key.json")["items"]}
    definitions, table = read_sheet(sheet)
    causes = checked(fixed, definitions, table, [key[row["answer_id"]] for row in fixed])
    counts = {name: causes.count(name) for name, _ in CAUSES}
    supply = retrieval_supply(fixed, causes)
    e1 = [key[row["answer_id"]] for row in fixed if row["answer_id"] not in post_hoc]
    if tells_a_variant(counts, supply[LACKED], e1, len(post_hoc)):
        raise Disclosure
    if supply[SUPPLIED]:
        raise Contradiction(
            f"of the answers assigned to {RETRIEVAL}, with a named passage not supplied "
            f"{supply[LACKED]}, with every named passage supplied {supply[SUPPLIED]}, without a "
            f"named passage key {supply[NO_KEY]}"
        )
    from_e1: dict[str, int] = {}
    for row in fixed:
        if row["answer_id"] not in post_hoc:
            from_e1[row["urteil"]] = from_e1.get(row["urteil"], 0) + 1
    return {
        "format": FORMAT,
        "run_id": _json(folder / "matrix" / "run.json")["run_id"],
        "rater": RATER,
        "assigned_on": date,
        "unit": {"answers": len(fixed), "from_e1": dict(sorted(from_e1.items())),
                 "post_hoc": len(post_hoc)},  # fmt: skip
        "definitions": [{"cause": c, "definition": d} for c, d in CAUSES],
        "counts": counts,
        "retrieval_supply": supply,
        "sheet_sha256": hashlib.sha256(Path(sheet).read_bytes()).hexdigest(),
        "code_commit": zu.code_commit(),
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    sheet = commands.add_parser("sheet", help="write the rater's local sheet")
    sheet.add_argument("folder", type=Path)
    sheet.add_argument("--questions", type=Path, required=True)
    sheet.add_argument("--reference", type=Path, required=True)
    sheet.add_argument("--register", type=Path, required=True)
    sheet.add_argument("--post-hoc", action="append", default=[], help="<answer ID>:<verdict>")
    sheet.add_argument("--out", type=Path, required=True, help="a new local folder")
    tally = commands.add_parser("count", help="check the filled sheet and count per cause")
    tally.add_argument("folder", type=Path)
    tally.add_argument("--questions", type=Path, required=True)
    tally.add_argument("--reference", type=Path, required=True)
    tally.add_argument("--register", type=Path, required=True)
    tally.add_argument("--post-hoc", action="append", default=[], help="<answer ID>:<verdict>")
    tally.add_argument("--sheet", type=Path, required=True)
    tally.add_argument("--date", required=True, help="the day the rater assigned the causes")
    tally.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        post_hoc = [tuple(item.split(":", 1)) for item in args.post_hoc]
        if args.folder.resolve() in [args.out.resolve(), *args.out.resolve().parents]:
            raise Refused("the output lies in the run folder")
        if args.command == "sheet":
            fixed = rows(args.folder, args.questions, args.reference, args.register, post_hoc)
            out = zq.require_local(args.out)
            out.mkdir(parents=True)  # a new folder: an earlier sheet is never overwritten
            path = out / SHEET
            path.write_text(render(fixed, args.folder / "paket" / "paket.md"), encoding="utf-8-sig")
            print(f"wrote {path}")
            print(f"rows {len(fixed)}")
        elif args.command == "count":
            fixed = rows(args.folder, args.questions, args.reference, args.register, post_hoc)
            doc = count(args.folder, fixed, args.sheet, [aid for aid, _ in post_hoc], args.date)
            args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n",
                                encoding="utf-8")  # fmt: skip
            print(f"wrote {args.out}")
    except Disclosure:
        print(
            "stopped: disclosure: with what the page already publishes per variant, these "
            "counts tell the variant of an answer"
        )
        return 4
    except Contradiction as error:  # three counts, nothing of a row
        print(f"stopped: contradiction: {error}")
        return 5
    except Refused as error:  # names rows by number, nothing of a row
        print(f"refused: {error}")
        return 2
    except Exception as error:  # noqa: BLE001 - a message may quote a row: the class only
        print(f"stopped: {type(error).__name__}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
