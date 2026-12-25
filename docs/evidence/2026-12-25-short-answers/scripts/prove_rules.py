"""Three rules have one position each in this comparison. Try them on everything else the originals hold.

    scripts/analyst python <this file> <answers.json> [--write <proof.json>]

* ``sets``: from every cell of the column Kumulierbarkeit of both workbooks that is nothing but a list of exclusions, pairs are
  built by adding, removing, exchanging and reordering numbers, by another separator, and against an empty cell. What the
  product computes must be exactly what was done. Every other cell with numbers, changed at one number, must give no set and
  name no changed words. No text of the result may set two numbers against each other.
* ``new``: thirty rows of the July list, chosen by a fixed rule (evidence_fixtures.chosen_rows), are asked through the API as if
  January did not hold them. Every filled cell must stand verbatim with its place, an empty one nowhere.
* ``coverage``: the check over the commentary (evidence_coverage.py) on the committed answers, on a passage with an invented
  sentence, without one approved row, without a number of footnote 1, without a card whose sentence he had first refused, and
  without one answer altogether.

What is expected is read by the oracle of 24 December 2026 from the workbooks' XML, not by the product's reader. The same rules
run in CI on recorded inputs (test_short_answers.py). It needs the stored comparison and the originals, as ask_all.py does.
"""

from __future__ import annotations

import collections
import copy
import json
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[3] / "tools" / "commentary_rag")]

import oracle  # noqa: E402 - first: the earlier recorder puts the folder of the earlier oracle before this one
import ask_all  # noqa: E402
import analyst_api  # noqa: E402
import analyst_store  # noqa: E402
import evidence_answer as ea  # noqa: E402
import evidence_coverage  # noqa: E402
import evidence_fixtures  # noqa: E402
import evidence_forms  # noqa: E402

NUMBER = re.compile(r"\d{4}\.\d{2}")
PAIRED = re.compile(r"\d{4}\.\d{2}[^\n]{0,60}?(?:→|wird durch|statt|anstelle)[^\n]{0,60}?\d{4}\.\d{2}")


def books() -> dict[str, oracle.old.Workbook]:
    """Both workbooks, read from their XML."""
    found = oracle.old.files()
    return {e: oracle.old.Workbook(found[("full_list_xlsx", e)][1]) for e in (oracle.JAN, oracle.JUL)}


def sets(workbooks: dict) -> dict:
    """Every list changed in seven known ways, every other cell in three."""
    pick, counts, wrong = random.Random(2026), collections.Counter(), []
    cells = [r["Kumulierbarkeit"][1] for book in workbooks.values() for r in book.rows.values() if re.search(r"\d{4}\.\d", r.get("Kumulierbarkeit", ("", ""))[1])]
    pure = [t for t in cells if oracle.exclusions(t)]
    pool = sorted({n for t in pure for n in NUMBER.findall(t)})
    write = lambda ns, sep=", ": "Nicht kumulierbar mit " + (f"{sep.join(ns[:-1])} und {ns[-1]}" if len(ns) > 1 else ns[0])  # noqa: E731
    for text in pure:
        numbers = NUMBER.findall(text)
        others = pick.sample([n for n in pool if n not in numbers], 3)
        gone = pick.sample(numbers, max(1, len(numbers) // 2))
        rest = [n for n in numbers if n not in gone]
        for name, after in {
            "added": write(pick.sample(numbers, len(numbers)) + others[:2]), "removed": write(rest) if rest else None,
            "exchanged": write(rest + others[: len(gone)]), "reordered": write(numbers[::-1]), "separators": write(numbers, "; "),
            "emptied": "", "filled": None,
        }.items():
            before = "" if name == "filled" else text
            after = text if name == "filled" else after
            if after is None:
                continue
            old, new = set(NUMBER.findall(before)), set(NUMBER.findall(after))
            d = ea.word_difference(before, after)
            counts[name] += 1
            done = (new - old, new & old, old - new)
            shown = tuple(map(set, (d.sets.added, d.sets.kept, d.sets.removed))) if d.sets else None
            if " ".join(before.split()) == " ".join(after.split()):
                ok = d.state == "same_words"
            else:
                ok = shown == done and not d.runs and d.text is None
            told = [s["text"] for f, slots in evidence_forms.text_forms("Kumulierbarkeit", before, after, "9999.99")
                    if (s := evidence_forms.said(f, slots, day="1. Juli 2026", start="1. Januar 2026", end="1. Juli 2026"))]
            if not ok or PAIRED.search(d.model_dump_json() + " ".join(told)) or bool(told) != bool(done[0] and not done[2]):
                wrong.append([name, before, after])
    other = [t for t in cells if not oracle.exclusions(t)]
    for text in other:
        one = pick.choice(NUMBER.findall(text))
        for after in (text.replace(one, pick.choice(pool)), text.replace(one, f"{one}, {pick.choice(pool)}"), text.replace(one, "Kapitel B2")):
            d = ea.word_difference(text, after)
            counts["another text"] += 1
            if d.sets or any(NUMBER.search(r.before + r.after) for r in d.runs) or PAIRED.search(d.model_dump_json()):
                wrong.append(["another text", text, after])
    return {"lists": len(pure), "other cells with numbers": len(other), "pairs": dict(counts), "wrong": wrong[:5]}


def new_rows(workbooks: dict) -> dict:
    """Thirty rows through the API, as if January did not hold them."""
    july = workbooks[oracle.JUL].rows
    with analyst_store.Store(analyst_store.url_from_environment()) as store:
        model = store.brief(ask_all.earlier.COMPARISON, "1779.00")
        changed = set(store.briefs(ask_all.earlier.COMPARISON))
    approved = analyst_api.DOCUMENTS.approve()
    book = analyst_api._EvidenceFiles(approved).document("full_list_xlsx", oracle.JUL)[0]
    analyst_api._evidence_rows(approved)(book, "1779.00")  # reads the sheet
    in_code = {p: r for p, r in analyst_api._EVIDENCE_SHEETS[book].items() if re.fullmatch(r"\d{4}\.\d{2}", p)}
    chosen = evidence_fixtures.chosen_rows(in_code, changed)
    real, wrong, cells, patterns = analyst_store.Store.brief, [], 0, collections.Counter()

    def not_there(kept):
        class Files(kept):
            def lacks(self, sha, position):
                return True
        return Files

    for position in chosen:
        points = july[position]["TP"][1]
        payload = json.loads(json.dumps(model).replace("1779.00", position))
        payload["records"][0]["tax_points"] = points
        for c in payload["item"]["changes"]:
            if c["field"] == "tax_points":
                c["to_value"] = points
        for c in [*payload["item"]["checks"], *payload["anchors"]]:
            if c.get("stated"):
                c["stated"] = points
        analyst_store.Store.brief = lambda self, key, code, payload=payload: payload
        try:
            with ask_all.replaced("_EvidenceFiles", not_there), ask_all.approvals(
                lambda body, p=position: ask_all.of_form(body, "new_position_columns")["positions"].append(p)
            ):
                response = ask_all.earlier.CLIENT.post("/api/v1/evidence-answers", json={"comparison": ask_all.earlier.COMPARISON, "positions": [position]})
                response.raise_for_status()
        finally:
            analyst_store.Store.brief = real
        answer = response.json()
        card = answer["positions"][0]["elements"][0]
        top = [(s["column"], s["sources"][0]["cells"][0], s["text"]) for s in answer["overview"]["statements"] if s["form"] == "new_position_columns"]
        shown = top + [(c["column"], c["cell"], c["text"]) for c in card.get("cells", [])]
        filled = [(column, cell, text) for column, (cell, text) in july[position].items() if text.strip()]
        empty = [column for column, (_, text) in july[position].items() if not text.strip()]
        cells += len(filled)
        patterns[" + ".join(c for c in ("Limitationen", "Kumulierbarkeit", "Bemerkungen") if july[position][c][1].strip()) or "none of the three"] += 1
        if sorted(shown) != sorted(filled) or {c for c, *_ in shown} & set(empty) or [c for c, *_ in top] != [
            c for c in ("Limitationen", "Kumulierbarkeit", "Bemerkungen") if july[position][c][1].strip()
        ]:
            wrong.append(position)
    return {"rows": len(chosen), "filled cells shown verbatim": cells, "filled at the top": dict(patterns), "positions": chosen, "wrong": wrong}


def changed_positions(workbooks: dict) -> list[str]:
    """The positions that differ between the two workbooks, in any column but the date of the last change, or are new."""
    jan, jul = (workbooks[e] for e in (oracle.JAN, oracle.JUL))
    words = lambda book, p: {c: " ".join(t.split()) for c, (_, t) in book.rows[p].items() if c not in ("TP", "Pos.-Nr.", oracle.old.TOUCHED)}  # noqa: E731
    return sorted(p for p in jul.rows if p not in jan.rows or jan.points(p) != jul.points(p) or words(jan, p) != words(jul, p))


def coverage(answers: dict, workbooks: dict) -> dict:
    """The check on the committed state and on five spoiled ones."""
    inputs = analyst_api._evidence_inputs(ask_all.earlier.COMPARISON, ["1012.00"])
    records = {k: r for k, r in inputs["records"].items() if r["edition"] == oracle.JUL}
    files = [json.loads(p.read_text(encoding="utf-8")) for p in (analyst_api._EVIDENCE_APPROVALS, analyst_api._EVIDENCE_APPROVALS_CHANGED)]
    single = {p: a for p, a in answers.items() if "+" not in p}
    changed = changed_positions(workbooks)
    found = lambda a=single, r=records: evidence_coverage.report(r, changed, a, files)  # noqa: E731
    name = lambda body: [f"{f['position']}, page {f['page']}, section {f['section']}, {f['kind']}" for f in body["left_out"]]  # noqa: E731
    invented = copy.deepcopy(records)
    where = next(p for p in invented if p.endswith("/p7/s2.6/1"))
    invented[where]["text"] += " Auch die Position 6500.53 wird im Handbuch genannt."
    with ask_all.approvals(lambda body: body["rows"].remove(ask_all.earlier.row(body, "P7-1653.00"))):
        without_row = {**single, "1653.00": ask_all.ask(["1653.00"])}

    def shorter(kept):
        def read(*args):
            held = copy.deepcopy(kept(*args))
            note = next(r for p, r in held.items() if p.endswith("/p4/s2.3/fn1"))
            note["text"] = note["text"].replace("6203.56, ", "")
            return held
        return read

    without_card = copy.deepcopy(single)  # a sentence he first refused and then approved: the old «nein» decides nothing
    (own,) = without_card["1474.10"]["positions"]
    own["elements"] = [e for e in own["elements"] if not e.get("list_text")]
    with ask_all.replaced("_evidence_records", shorter):
        without_number = {**single, "6203.56": ask_all.ask(["6203.56"])}
    return {
        "committed": found(), "an invented sentence": name(found(r=invented)), "one approved row taken away": name(found(without_row)),
        "a number removed from footnote 1": name(found(without_number)), "the card of P5 taken away": name(found(without_card)),
        "the answer to 1779.00 missing altogether": name(found({p: a for p, a in single.items() if p != "1779.00"})),
        "sentences without a number that no sheet asked about": evidence_coverage.unasked(records, files),
    }


def main(argv: list[str]) -> int:
    """All three; fails where a rule does not hold."""
    workbooks = books()
    body = {"sets": sets(workbooks), "new": new_rows(workbooks), "coverage": coverage(json.loads(Path(argv[0]).read_text(encoding="utf-8"))["answers"], workbooks)}
    c = body["coverage"]
    ok = not body["sets"]["wrong"] and not body["new"]["wrong"] and not c["committed"]["left_out"] and all(
        len(c[k]) == n for k, n in (("an invented sentence", 1), ("one approved row taken away", 1), ("a number removed from footnote 1", 1),
                                    ("the card of P5 taken away", 1), ("the answer to 1779.00 missing altogether", 4)))
    text = json.dumps(body, ensure_ascii=False, indent=1)
    if "--write" in argv:
        Path(argv[argv.index("--write") + 1]).write_text(text + "\n", encoding="utf-8")
    short = {**c, "sentences without a number that no sheet asked about": {k: len(v) for k, v in c["sentences without a number that no sheet asked about"].items()}}
    print(json.dumps({**body, "coverage": short}, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
