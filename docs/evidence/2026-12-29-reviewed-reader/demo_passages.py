"""The demo question (4700.00 and 1368.00) under both readers: the first check of «Before switching on» in rule.md.

    python demo_passages.py <store with today's reading> <store with the reviewed reading>

The agent of a question starts from the passages that hold the sentences the import's reading gave a position as a
reason or as the description of its change (analyst_api._persisted). So another reading can hand it other passages.
Read from the two stores, without a model, for 4700.00, for 1368.00 and for both together:

- **wrong role**: a sentence shown as a reason that the author filed on his approval sheet as earlier history
  («vorgeschichte») or as not to be shown («nicht zeigen»), by the same matching as on 24 December;
- **missing**: a passage that holds a sentence he approved as the reason of the position's change, that the agent starts
  from today, and that it would not start from with the reviewed reading.

Either one stops the switch, and the last line says so.

The rule says that none of the passages he released may be missing. The agent starts from five passages, and today some of
them hold a sentence he approved in another role (earlier history, context). A reader that gave exactly his own judgement
of July 2026 puts the reasons of 4700.00 in their place and would be stopped by those words. So only passages with an
approved reason stop, and every other approved passage that goes is named as ``other_approved_gone``. This was tried out with
that judgement and written down before a model had read a case and before his answers of 29 December were opened here.
Named without stopping, too: reasons he filed under another word or on no sheet, and approved reasons the agent starts
from under neither reader. The passages are those of the selection in code (product_evidence.seed and assemble); where
they are fewer than five, a search by similarity fills up, which neither reader changes.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(REPO / p) for p in ("tools/commentary_rag", "services/ingestion/src", "services/api/src")]
sys.dont_write_bytecode = True

import analyst_store  # noqa: E402 - from the paths above
import evidence_answer  # noqa: E402
import passage_links  # noqa: E402
import product_evidence  # noqa: E402
import product_index  # noqa: E402

FIRST = REPO / "docs/evidence/2026-12-24-section-reader"
SHEET = REPO / "docs/evidence/2026-12-20-evidence-answer"
QUESTIONS = (("4700.00",), ("1368.00",), ("4700.00", "1368.00"))
ROLES = ("reasons", "statements", "background", "validity")
STOPS = ("vorgeschichte", "nicht zeigen")


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _first_score():
    """The matching of 24 December between a sentence of the reader and a row of the approval sheet."""
    spec = importlib.util.spec_from_file_location("score_of_24_december", FIRST / "score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(store: Path, key: str) -> tuple[dict, dict[str, dict], dict[str, dict], dict]:
    """Of one store: who read the comparison, its briefs, its commentary passages and its reading, as the count of
    24 December takes it."""
    if not store.is_file():  # sqlite would make an empty one
        raise SystemExit(f"STOP: no store at {store}")
    url = f"sqlite:///{store.resolve()}"
    with analyst_store.Store(url) as db:
        found, briefs = db.comparison(key), db.briefs(key)
    if found is None:
        raise SystemExit(f"STOP: {store} does not hold the comparison of the approvals")
    no_model = evidence_answer.NoModel()
    index = product_index.ProductIndex.open(url, embedder=no_model, count_passage_tokens=no_model, count_query_tokens=no_model, settings=None)
    try:
        records = product_index.records(index, found["summary"]["index"]["revision"])
    finally:
        index.close()
    groups = {}
    for group in found["summary"]["reading"]["groups"]:
        (change,) = [c for c in briefs[group["positions"][0]]["reason"]["changes"] if c["gid"] == group["gid"]]
        roles = {role: [[q["section"], q["sid"]] for q in change[role]] for role in ROLES}
        groups[group["gid"]] = {"positions": group["positions"], "status": change["status"], "roles": roles}
    reading = {"comparison_key": key, "groups": groups, "sentences": _load(FIRST / "reading.json")["sentences"]}
    return found["summary"]["reading"], briefs, records, reading


def starts(briefs: dict[str, dict], records: dict[str, dict], codes: tuple[str, ...]) -> list[str]:
    """The passages the agent starts from, as analyst_api and passage_replay.start choose them."""
    items = [briefs[c]["item"] for c in codes]
    quotes = [[q for change in briefs[c]["reason"]["changes"] for q in (*change["reasons"], *change["statements"])] for c in codes]
    first = [product_index.quoted_passages(records, q) for q in quotes]
    placed = passage_links.resolved(items, records)
    dated = [passage_links.validity(p, records) for p in placed]
    seeded = product_evidence.seed(placed, records, (briefs[codes[0]]["to"],), product_evidence.CANDIDATES, first=first)
    chosen = product_evidence.assemble(
        seeded,
        [],
        [],
        positions=placed,
        first=first,
        validity=[d.passage_id for d in dated if d],
        continued=passage_links.continuations(records),
        linking=product_evidence.linking(placed, seeded, records),
    )
    return [pid for pid, _ in chosen]


def compare(today: Path, reviewed: Path) -> dict:
    """Both readers on the demo question."""
    approvals, state = _load(SHEET / "approvals.json"), _load(SHEET / "sheet-state.json")
    key, part_b = approvals["comparison_key"], _first_score().part_b
    stores = {"today": read(today, key), "reviewed": read(reviewed, key)}
    if stores["today"][0].get("reader") or not stores["reviewed"][0].get("reader"):
        raise SystemExit("STOP: the first store must hold today's reading, the second one the reviewed reading")
    codes = sorted({c for asked in QUESTIONS for c in asked})

    def approved(asked: tuple[str, ...], *, reasons: bool) -> set[str]:
        """The passages with a sentence he approved for one of the positions, as its reason or in any role."""
        rows = [r for r in approvals["rows"] if r["status"] == "approved" and {*r["target"]} & {*asked}]
        return {s["passage_id"] for r in rows if r["role"] == "grund" or not reasons for s in r["segments"]}

    out = {"reasons": {}, "starts": {}, "stops": []}
    for name, (_, _, _, reading) in stores.items():
        filed = part_b(reading, approvals, state)
        out["reasons"][name] = {c: [[r["sentence"], r["filed_as"]] for r in filed[c]["shown_reasons"]] for c in codes}
    for code, shown in out["reasons"]["reviewed"].items():
        out["stops"] += [f"{code}: {sentence} stands as a reason, filed as «{role}»" for sentence, role in shown if role in STOPS]
    for asked in QUESTIONS:
        name = " and ".join(asked)
        now, new = (starts(briefs, records, asked) for _, briefs, records, _ in (stores["today"], stores["reviewed"]))
        reasons = approved(asked, reasons=True)
        gone = [pid for pid in now if pid not in new]
        out["starts"][name] = {
            "today": now,
            "reviewed": new,
            "other_approved_gone": [pid for pid in gone if pid in approved(asked, reasons=False) - reasons],
            "reasons_in_neither": sorted(reasons - {*now, *new}),
        }
        out["stops"] += [f"{name}: the agent no longer starts from {pid}, which holds an approved reason" for pid in gone if pid in reasons]
    return out


def main(paths: list[str]) -> None:
    """Print the comparison; end with 1 where the switch must stay off."""
    if len(paths) != 2:
        raise SystemExit(__doc__)
    found = compare(*map(Path, paths))
    print(json.dumps(found, ensure_ascii=False, indent=1))
    if found["stops"]:
        raise SystemExit(f"STOPS THE SWITCH: {len(found['stops'])} findings")
    print("NOTHING STOPS THE SWITCH in the demo question")


if __name__ == "__main__":
    main(sys.argv[1:])
