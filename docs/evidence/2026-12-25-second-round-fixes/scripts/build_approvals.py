"""Write approvals.json and not-asked.json of this folder: the approvals of session 47, and what Erhan decided on sheet 48b.

    python <this file>            write both files
    python <this file> --check    build them and compare them with the committed ones byte for byte

It decides nothing. Every row, notice and form of the earlier file is taken over as it stands, with one exception he decided
himself (Q16): the ten rows F09 name the later question in ``superseded_by``, and the rows F10 and F11 beside them need the
new row in its place. To them it adds one row per answered sentence and position, each with his remark word for word:

* «ja» is approved and bound like the row at the same position that proves its link (``LIKE``): Q1 and Q2 through footnote 1
  as P9, Q13 as the date of section 2.4 (F21), Q16 as F09, whose sentence it quotes first and the footnote second;
* «nein» is «nicht zeigen». Such a row states no link, so it could not be shown even by mistake, and says ``counted: false``:
  the sentence is decided for the position (evidence_coverage.py), and the count on the page stays one of the sentences shown.

``display`` holds his answer Q5. not-asked.json takes over what the sheet's file lists as not put before him, with its reasons
and the place of each sentence; two entries are of this session and say so. A reason is no decision of his.

The script stops where a stored sentence is not the one he read, or where one approved row does not hold in the sources. The
API reads only the file whose SHA-256 it pins (analyst_api._EVIDENCE_APPROVALS_CHANGED_SHA256): after a new decision, pin the
one printed here. It needs the stored comparison and the checked originals (docs/agents/change-analyst.md); run it from the
repository root with the commentary venv, TARIFHUB_ANALYST_STORE_URL and TARIFHUB_DB_URL set.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FOLDER = HERE.parent
REPO = FOLDER.parents[2]
EARLIER = REPO / "docs" / "evidence" / "2026-12-25-short-answers"
EARLIER_SHA256 = "f31b3e2603326728f86cac5e25a934de21b3f0684789612e63a2115da2e95bc1"
sys.path.insert(0, str(REPO / "tools" / "commentary_rag"))

import evidence_answer as ea  # noqa: E402
import evidence_coverage  # noqa: E402

OUT, NOT_ASKED = FOLDER / "approvals.json", FOLDER / "not-asked.json"
# the row at the same position whose change, and for a «ja» whose link, the sentence has as well
LIKE = {
    **dict.fromkeys(("Q1", "Q2", "Q3", "Q4"), ["P9-1"]), **dict.fromkeys(("Q6", "Q7", "Q8", "Q9"), ["P3"]),
    **dict.fromkeys(("Q10", "Q11", "Q12", "Q13", "Q14"), ["F21"]), "Q15": ["F09"], "Q16": ["F09"],
    "Q17": ["N1-datum", "N2-datum", "N3-datum", "N5"],
}
# two footnotes the sheet's file does not list: the new rule of the coverage check found them, nobody decided on them
WEB_ADDRESS = "Die Fussnote nennt nur eine Fundstelle im Internet und sagt nichts über eine Änderung."
ADDED = [("2.4", "fn2", WEB_ADDRESS), ("2.5", "fn4", WEB_ADDRESS)]


def earlier_module():
    """The script of session 47, whose readers and proofs are used as they are."""
    spec = importlib.util.spec_from_file_location("build_approvals_session_47", EARLIER / "scripts" / "build_approvals.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BEFORE = earlier_module()
sha = BEFORE.sha


def read(name: str) -> str:
    """One of the files handed over, only with its SHA-256."""
    data = (FOLDER / name).read_bytes()
    sums = dict(reversed(line.split()) for line in (FOLDER / "SHA256SUMS").read_text().splitlines())
    if hashlib.sha256(data).hexdigest() != sums[name]:
        raise SystemExit(f"{name} is not the file that was handed over")
    return data.decode("utf-8")


class Builder(BEFORE.Builder):
    """The builder of session 47 with the questions of sheet 48b."""

    def __init__(self) -> None:
        super().__init__()
        asked, judged = json.loads(read("fragen-48b.json")), json.loads(read("antworten-48b.json"))
        if (asked["sheet"], asked["comparison_key"], asked["document_sha256"]) != (judged["sheet"], self.key, judged["document_sha256"]):
            raise SystemExit("the sheet and its answers do not belong together")
        self.fourth, self.list = asked["sheet"], asked["nicht_vorgelegt"]
        self.asked_now = {q["id"]: q for q in asked["questions"]}
        self.said = judged["answers"]
        if set(self.said) != set(self.asked_now) or any(a["wahl"] not in self.asked_now[q]["antworten"] for q, a in self.said.items()):
            raise SystemExit("an answer is missing or is none the sheet offers")

    # ---- rows ------------------------------------------------------------------

    def earlier_rows(self) -> dict[str, dict]:
        """The rows of session 47, F09 replaced and named by its neighbours as Q16 says."""
        rows = {r["row_id"]: copy.deepcopy(r) for r in self.before["rows"]}
        for position in self.asked_now["Q16"]["positionen"]:
            rows[f"F09-{position}"]["superseded_by"] = ["Q16"]
            for beside in ("F10", "F11"):
                needs = rows[f"{beside}-{position}"]["needs"]
                needs[needs.index(f"F09-{position}")] = f"Q16-{position}"
        return rows

    def sentence_rows(self) -> list[dict]:
        """One row per answered sentence and position."""
        earlier, out = {r["row_id"]: r for r in self.before["rows"]}, []
        for q, asked in self.asked_now.items():
            if not asked["satz"]:
                continue
            choice, own = self.said[q]["wahl"], [{k: s[k] for k in BEFORE.BEFORE.SPAN} for s in asked["segmente"]]
            if choice not in ("ja", "nein") or [s["sha256"] for s in own] != asked["text_sha256"]:
                raise SystemExit(f"{q}: neither «ja» nor «nein», or other spans than the sheet's")
            for position in asked["positionen"]:
                (like,) = [r for name in LIKE[q] if (r := earlier.get(f"{name}-{position}"))]
                spans = [*like["segments"], *own] if q == "Q16" else own
                self.as_he_read(q, asked, spans)
                row = {
                    "row_id": f"{q}-{position}", "sheet": self.fourth, "question": q, "comparison_key": self.key, "target": [position],
                    "text_sha256": sha(ea._text(spans, self.records)), "status": BEFORE.BEFORE.STATUS[choice],
                    "changes": like["changes"], "bound": like["bound"], "role": asked["rolle"], "segments": spans,
                    "bridges": like["bridges"] if choice == "ja" else [], "remark": self.said[q]["bemerkung"],
                }
                if choice == "nein":
                    row["counted"] = False
                if q == "Q16":
                    row |= {"needs": like["needs"], "in_order": like["in_order"]}
                out.append(copy.deepcopy(row))
        return out

    def as_he_read(self, q: str, asked: dict, spans: list[dict]) -> None:
        """Stop where the page does not print the quote as the preview of the sheet showed it."""
        shown = [" ".join(part["t"] for part in z["teile"]) for card in asked["karten"] for z in card["z"] if z["a"] == "zitat" and any(p["neu"] for p in z["teile"])]
        if [ea._printed(spans, self.records, self.lines)] != shown:
            raise SystemExit(f"{q}: the stored passage does not hold the sentence he read")

    # ---- what was not put before him -------------------------------------------

    def not_asked(self) -> dict:
        """The list of the sheet's file, each sentence with its place, and the two entries of this session."""
        july = {k: r for k, r in self.records.items() if r["edition"] == BEFORE.END}
        places = {(section, f"S{n}"): u for section, own in evidence_coverage._by_section(july).items() for n, u in enumerate(own, 1)}
        places |= {(u.section, u.passage.rsplit("/", 1)[1]): u for u in evidence_coverage.units(july) if u.kind == "footnote"}

        def entry(section: str, sentence: str, positions: list[str], reason: str, source: str) -> dict:
            unit = places[(section, sentence)]
            start, end = evidence_coverage._bounds(unit)
            return {"section": section, "sentence": sentence, "positions": positions, "reason": reason, "from": source,
                    "segments": [{"passage_id": unit.passage, "start": start, "end": end, "sha256": sha(july[unit.passage]["text"][start:end])}]}

        citing = {section: sorted({r["target"][0] for r in [*self.first["rows"], *self.before["rows"]] if r["status"] == "approved" and len(r["target"]) == 1
                                   and any(s["section"] == section for s in r["segments"])}) for section, *_ in ADDED}
        return {
            "sheet": self.fourth, "note": "Reasons why a sentence was not put before Erhan for a position. No entry is a decision of his.",
            "entries": [entry(n["ziffer"], s, n["positionen"], n["grund"], "fragen-48b.json") for n in self.list for s in n["saetze"]]
            + [entry(section, sentence, citing[section], reason, "this session") for section, sentence, reason in ADDED],
        }

    # ---- the file --------------------------------------------------------------

    def body(self) -> dict:
        """The whole file."""
        text = (EARLIER / "approvals.json").read_text(encoding="utf-8")
        if sha(text) != EARLIER_SHA256:
            raise SystemExit("the earlier approvals are not the file of session 47")
        self.before = json.loads(text)
        said = self.said["Q5"]
        display = {"question": "Q5", "sheet": self.fourth, "form": self.asked_now["Q5"]["form"], "choice": said["wahl"],
                   "positions": self.asked_now["Q5"]["positionen"], "remark": said["bemerkung"]}
        rows = {"rows": [*self.earlier_rows().values(), *self.sentence_rows()]}
        return {k: rows.get(k, v) for k, v in self.before.items()} | {"second_round": self.fourth, "display": display}

    # ---- the proof -------------------------------------------------------------

    def proven(self, body: dict) -> dict:
        """Stop where the file grants nothing, where an approved row in effect does not hold today, or where one of the 132
        does not show its descriptions of section 2.3 as he chose, one card per sentence in the order of the original."""
        problem = ea.second_problem(self.first, body)
        if problem:
            raise SystemExit(f"the file would grant nothing: {problem}")
        grants, held, failed = ea.merged(self.first, body), 0, []
        for position in [*self.positions["positions"], *self.positions["heading_change"]["rows"]]:
            (block,) = self.answer(grants, position).positions
            cards = [e for e in block.elements if e.kind == "commentary"]
            shown = {e.approval.split(":", 1)[1] for e in cards}
            wanted = {r["row_id"] for r in body["rows"] if r["target"] == [position] and r["status"] == "approved" and not ea._asked_again(r, body["rows"])}
            held += len(shown & wanted)
            if wanted != shown & {r["row_id"] for r in body["rows"]} or any(e.kind == "notice" and e.code == "approval_void" for e in block.elements):
                failed.append((position, sorted(wanted ^ shown)))
            if position in body["display"]["positions"]:
                spans = [[(s.passage_id, s.start) for s in e.segments] for e in cards if e.role == "beschreibung" and e.segments[0].section == "2.3"]
                if body["display"]["choice"] != "A" or len(spans) != 5 or spans != sorted(spans) or any(len(s) != 1 for s in spans):
                    failed.append((position, "the descriptions of section 2.3"))
        if failed:
            raise SystemExit(f"approvals that do not hold in the sources: {failed[:8]} ({len(failed)})")
        return {"approved rows in effect that hold": held}


def main(argv: list[str]) -> int:
    """Write the files, or hold the committed ones to them."""
    builder = Builder()
    body = builder.body()
    text = json.dumps(body, ensure_ascii=False, indent=1) + "\n"
    listed = json.dumps(builder.not_asked(), ensure_ascii=False, indent=1) + "\n"
    counts: dict[str, dict[str, int]] = {}
    for r in body["rows"]:
        of = counts.setdefault("sheet 48b" if r["sheet"] == builder.fourth else "taken over", {})
        of[r["status"]] = of.get(r["status"], 0) + 1
    print(json.dumps(builder.proven(body) | {"rows": counts, "sha256 to pin": sha(text)}))
    if "--check" in argv:
        return 0 if (OUT.read_text(encoding="utf-8"), NOT_ASKED.read_text(encoding="utf-8")) == (text, listed) else 1
    OUT.write_text(text, encoding="utf-8")
    NOT_ASKED.write_text(listed, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
