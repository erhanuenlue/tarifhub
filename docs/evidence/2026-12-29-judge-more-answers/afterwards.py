"""Counts for the section «Described afterwards» of this page. Offline, standard library only, no model.

    python3 docs/evidence/2026-12-29-judge-more-answers/afterwards.py          # writes the two files
    python3 docs/evidence/2026-12-29-judge-more-answers/afterwards.py --check  # exit 1 when a file is not what it counts

It was written after the author's ratings were known and before a judge's verdict or a figure of the position
check was read. It decides nothing. It reads the author's exports, the keys of the two sheets, the answers, the
closed list of statements (position/statements.json) and one file made by hand, afterwards-reasons.json: which of
his remarks says what. Main answers (part 1), part 2 and the product's answers stand apart and are never added.
The constructed statements stand in no figure. The supplement is counted into position/afterwards.json alone.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUPPORT, FITS = ("belegt", "teilweise", "nicht belegt"), ("ja", "unklar", "nein")
VERDICTS = ("ja", "teilweise", "nein")
SETS = {"main": "main answers, part 1", "reserve": "reserve, part 2", "product": "the product's answers, part 1"}
VALUE = re.compile(r"\d\s*(?:TP\b|Taxpunkt)")  # a number of Taxpunkte
MARK = re.compile(r"passage\s*id\s*=|</?passage\b|\d{4}-\d{2}-\d{2}/p\d", re.IGNORECASE)  # the name of a passage
CUT = re.compile(r"passage\s*id\s*=\s*$", re.IGNORECASE)  # the text ends where the name would begin


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def share(k: int, n: int) -> dict:
    return {"count": k, "of": n, "share": round(k / n, 3) if n else None}


# --- joining ------------------------------------------------------------------------------------


def told(exports: Sequence[Mapping], key: Mapping, answers: Mapping) -> list[dict]:
    """His rows with the answer each is about, without the constructed statements."""
    ident, by_id = {i["id"]: i["answer"] for i in key["items"]}, {a["id"]: a for a in answers["answers"]}
    rows = [r | {"answer": by_id[ident[r["id"]]]} for e in exports for r in e["antworten"]]
    for r in rows:
        if len(r["aussagen"]) != len(r["answer"]["claims"]):
            raise ValueError(f"number {r['nummer']}: his row and the answer do not have the same statements")
    return [r for r in rows if r["answer"]["set"] != "control"]


def statements(rows: Sequence[Mapping], route_of: Mapping, listed: Sequence[Mapping]) -> list[dict]:
    """One row per statement he read: his two answers, the route, and what the closed list holds of its checks."""
    checks = {(s["sheet"]["answer"], s["sheet"]["claim"]): s for s in listed}
    out = []
    for r in rows:
        a = r["answer"]
        for n, (claim, said) in enumerate(zip(a["claims"], r["aussagen"], strict=True)):
            out.append({"number": r["nummer"], "set": a["set"], "route": route_of[a["id"]], "text": claim["text"],
                        "citations": claim["citations"], "position": bool(a["positions"]), "support": said["beleg"],
                        "fits": said.get("bezug"), "checks": checks.get((a["id"], n))})  # fmt: skip
    return out


# --- a: his two answers ---------------------------------------------------------------------------


def two_answers(rows: Sequence[Mapping]) -> dict:
    """Support by position: how many statements got each pair of answers."""
    pairs = Counter((r["support"], r["fits"]) for r in rows)
    return {"statements": len(rows), "support": {s: sum(pairs[s, f] for f in FITS) for s in SUPPORT},
            "table": {s: {f: pairs[s, f] for f in FITS} for s in SUPPORT},
            "supported_but_not_for_the_position": pairs["belegt", "nein"]}  # fmt: skip


def support_only(rows: Sequence[Mapping]) -> dict:
    said = Counter(r["support"] for r in rows)
    return {"statements": len(rows), "support": {s: said[s] for s in SUPPORT}}


def per_route(rows: Sequence[Mapping], count) -> dict:
    return {route: count([r for r in rows if r["route"] == route]) for route in ("claude", "local")}


def answers_on(rows: Sequence[Mapping]) -> dict:
    """a for one set: the statements to a question with a position, those to one without, and what the product shows today."""
    with_one, without = [r for r in rows if r["position"]], [r for r in rows if not r["position"]]
    listed = [r for r in with_one if r["checks"]]
    out = {"asked_about_a_position": per_route(with_one, two_answers)}
    if without:
        out["no_position_in_the_question"] = per_route(without, support_only)
    if listed:
        shown = [r for r in listed if r["checks"]["shown_today"]]
        out["shown_today"] = {"statements_with_checks": {k: v["statements"] for k, v in per_route(listed, support_only).items()},
                              **per_route(shown, two_answers)}  # fmt: skip
    return out


# --- b: repeated statements -------------------------------------------------------------------------


def once(rows: Sequence[Mapping]) -> dict:
    """Each statement once per route, whatever the position asked about. Marked in two ways: apart, in no cell."""
    equal = defaultdict(list)
    for r in rows:
        equal[r["route"], " ".join(r["text"].split()), tuple(sorted(set(r["citations"])))].append(r["support"])
    out = {}
    for route in ("claude", "local"):
        mine = [marks for (of, *_), marks in equal.items() if of == route]
        agreed = Counter(marks[0] for marks in mine if len(set(marks)) == 1)
        out[route] = {"statements": sum(map(len, mine)), "different_ones": len(mine),
                      "standing_more_than_once": sum(len(m) > 1 for m in mine),
                      "support_each_once": {s: agreed[s] for s in SUPPORT},
                      "marked_in_two_ways": sum(len(set(m)) > 1 for m in mine)}  # fmt: skip
    return out


# --- c: the statement against the whole answer --------------------------------------------------------


def whole_answers(rows: Sequence[Mapping], reasons: Mapping) -> dict:
    """The share of supported statements beside the share of answers `ja`, and the answers where the two part."""
    said = [a["beleg"] for r in rows for a in r["aussagen"]]
    silent = [r for r in rows if not r["aussagen"]]
    whole = [r for r in rows if r["aussagen"] and all(a["beleg"] == "belegt" for a in r["aussagen"])]
    parted = {r["nummer"]: r["urteil"] for r in whole if r["urteil"] != "ja"}
    sorted_as = {why: sorted(n for n in numbers if n in parted) for why, numbers in reasons.items()}
    if sorted(n for numbers in sorted_as.values() for n in numbers) != sorted(parted):
        raise ValueError("afterwards-reasons.json does not hold each of these answers once")

    def verdicts(of: Sequence[Mapping]) -> dict:
        given = Counter(r["urteil"] for r in of)
        return {v: given[v] for v in VERDICTS}

    return {
        "statements_belegt": share(said.count("belegt"), len(said)),
        "answers_ja": share(verdicts(rows)["ja"], len(rows)),
        "every_statement_belegt": {"answers": len(whole), "verdicts": verdicts(whole)},
        "without_a_statement": {"answers": len(silent), "verdicts": verdicts(silent)},
        "every_statement_belegt_and_not_ja": {why: {"answers": len(numbers), "numbers": numbers}
                                              for why, numbers in sorted_as.items() if numbers},
    }  # fmt: skip


# --- d: not supported -------------------------------------------------------------------------------


def not_supported(rows: Sequence[Mapping]) -> dict:
    """The statements he marked «nicht belegt»; of those that state a value in Taxpunkte, how many code had confirmed."""
    mine = [r for r in rows if r["support"] == "nicht belegt"]
    values = [r for r in mine if VALUE.search(r["text"])]
    known = [r for r in values if r["checks"]]
    return {"not_supported": len(mine), "numbers": [r["number"] for r in mine], "state_a_value": len(values),
            "of_these_with_checks": len(known), "code_confirmed": sum(r["checks"]["code_confirmed"] for r in known)}  # fmt: skip


# --- e: the names of passages ------------------------------------------------------------------------


def marks(rows: Sequence[Mapping], route_of: Mapping) -> dict:
    """Answers whose text holds the name of a passage, and those whose text ends where the name would begin."""
    out = {"in_a_statement": sum(bool(MARK.search(c["text"])) for r in rows for c in r["answer"]["claims"])}
    for route in ("claude", "local"):
        mine = [r for r in rows if route_of[r["answer"]["id"]] == route]
        held = [r for r in mine if any(MARK.search(t) for t in r["answer"]["missing_evidence"])]
        cut = [r for r in held if any(CUT.search(t) for t in r["answer"]["missing_evidence"])]
        out[route] = {"answers": len(mine), "with_a_mark": len(held), "numbers": sorted(r["nummer"] for r in held),
                      "ending_at_the_mark": sorted(r["nummer"] for r in cut)}  # fmt: skip
    return out


# --- all of it ----------------------------------------------------------------------------------------


def counted(rows: Sequence[Mapping], route_of: Mapping, listed: Sequence[Mapping], reasons: Mapping) -> dict:
    of = statements(rows, route_of, listed)
    by_set = {name: [r for r in of if r["set"] == name] for name in SETS}
    rated = {name: [r for r in rows if r["answer"]["set"] == name] for name in ("main", "reserve")}
    return {
        "format": "tarifhub-more-answers-afterwards/1",
        "a_his_two_answers": {SETS[n]: answers_on(r) for n, r in by_set.items()},
        "b_repeated_statements": {SETS[n]: once(r) for n, r in by_set.items()},
        "c_statement_and_whole_answer": {SETS[n]: whole_answers(r, reasons) for n, r in rated.items()},
        "d_not_supported": {SETS[n]: not_supported(r) for n, r in by_set.items()},
        "e_names_of_passages": {SETS[n]: marks(r, route_of) for n, r in rated.items()},
        "f_required_statements_in_his_words": [r["nummer"] for r in rows if r["frage"] == "geaendert"],
    }


def routes(cases: Mapping, selections: Sequence[Mapping]) -> dict[str, str]:
    """The route of every answer by its id: main by the lot, reserve by the other generator, product as asked."""
    out = {s["id"]: s["route"] for s in selections}
    for c in cases["cases"]:
        out[f"main-{c['id']}"] = c["route"]
        if c["reserve"]:
            out[f"reserve-{c['id']}"] = c["reserve"]["route"]
    return out


def files(root: Path = HERE) -> dict[Path, str]:
    """The two files as this script counts them."""
    route_of, listed = routes(load(root / "cases.json"), load(root / "auswahlen-p.json")), load(root / "position/statements.json")
    reasons = load(root / "afterwards-reasons.json")["reasons"]
    exports = [load(root / f) for f in ("ratings-1.json", "ratings-2.json")]
    main = counted(told(exports, load(root / "bogen.key.json"), load(root / "answers.json")), route_of, listed, reasons)
    more = told([load(root / "position/ratings-supplement.json")], load(root / "position/supplement.key.json"),
                load(root / "position/supplement-answers.json"))  # fmt: skip
    of = statements(more, route_of, listed)
    supplement = {"format": "tarifhub-more-answers-afterwards-supplement/1", "a_his_two_answers": answers_on(of),
                  "d_not_supported": not_supported(of)}  # fmt: skip
    return {root / name: json.dumps(data, ensure_ascii=False, indent=1) + "\n"
            for name, data in (("afterwards.json", main), ("position/afterwards.json", supplement))}  # fmt: skip


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="write nothing, compare")
    check, wrong = parser.parse_args(argv).check, 0
    for path, text in files().items():
        if check:
            same = path.is_file() and path.read_text(encoding="utf-8") == text
            wrong += not same
            print(f"{path.name}: {'the same' if same else 'DIFFERENT'}")
        else:
            path.write_text(text, encoding="utf-8")
            print(f"written: {path.name}")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
