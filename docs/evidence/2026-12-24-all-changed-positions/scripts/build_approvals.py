"""Write approvals.json of this folder from Erhan's two sheets of 24 December 2026 and his answers.

    python <this file>            write the file
    python <this file> --check    build it and compare it with the committed one byte for byte

It decides nothing. Per position and sentence of positions.json one row takes the answer its question got: «ja»
is approved, «nein» is «nicht zeigen», «unsicher» stays undecided. The spans, their hashes and the state of the
change before and after come from the sheets' files; the script adds the places that prove each link, in the kind
positions.json names, and stops where one of them does not hold in the sources (evidence_answer.valid). The
fixed notices stand apart from the rows, so no count of sentences holds them. The API reads only the file whose
SHA-256 it pins (analyst_api._EVIDENCE_APPROVALS_CHANGED_SHA256): after a new decision, pin the one printed here.

It needs the stored comparison and the checked originals (docs/agents/change-analyst.md); run it from the
repository root with the commentary venv, TARIFHUB_ANALYST_STORE_URL and TARIFHUB_DB_URL set.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FOLDER = HERE.parent
REPO = FOLDER.parents[2]
sys.path.insert(0, str(REPO / "tools" / "commentary_rag"))

import analyst_api  # noqa: E402
import analyst_store  # noqa: E402
import evidence_answer as ea  # noqa: E402

OUT = FOLDER / "approvals.json"
FIRST = REPO / "docs" / "evidence" / "2026-12-20-evidence-answer" / "approvals.json"
STATUS = {"ja": "approved", "nein": "nicht zeigen", "unsicher": "undecided"}
START, END = "2026-01-01", "2026-07-01"
SPAN = ("document_sha256", "edition", "section", "page", "occurrence", "passage_id", "start", "end", "sha256")
CODES = {"F23": "described_only", "F24": "not_named", "N2": "amendment_prints_old", "N3": "workbook_only", "N7": "described_only"}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read(name: str) -> dict:
    """One of the sheet files, only with the SHA-256 it was handed over with."""
    data = (FOLDER / name).read_bytes()
    sums = dict(reversed(line.split()) for line in (FOLDER / "SHA256SUMS").read_text().splitlines())
    if hashlib.sha256(data).hexdigest() != sums[name]:
        raise SystemExit(f"{name} is not the file that was handed over")
    return json.loads(data)


class Builder:
    """The rows and notices of one comparison, each link proven from the stored passages and the originals."""

    def __init__(self) -> None:
        sheets = [(read(f"{name}-fragen.json"), read(f"{name}-urteil-erhan.json")) for name in ("freigabe", "nachtrag")]
        self.positions = read("positions.json")
        self.act = {r[0]: r[1:] for r in read("sr-vergleich.json")["rows"]}
        self.key = self.positions["comparison_key"]
        self.questions, self.answers, self.sheet = {}, {}, {}
        for asked, judged in sheets:
            if (asked["sheet"], asked["comparison_key"]) != (judged["sheet"], self.key):
                raise SystemExit("a sheet and its answers do not belong together")
            for q in asked["questions"]:
                self.questions[q["id"]] = q
                self.answers[q["id"]] = judged["answers"][q["id"]]["wahl"]
                self.sheet[q["id"]] = asked["sheet"]
        inputs = analyst_api._evidence_inputs(self.key, ["1012.00", "1745.00"])
        self.records, self.approved = inputs["records"], inputs["approved"]
        self.rows, self.lines = analyst_api._evidence_rows(self.approved), analyst_api._evidence_lines(self.approved)
        self.files = analyst_api._EvidenceFiles(self.approved)
        with analyst_store.Store(analyst_store.url_from_environment()) as store:
            self.briefs = store.briefs(self.key)
        self.first = json.loads(FIRST.read_text(encoding="utf-8"))

    # ---- spans ---------------------------------------------------------------

    def span(self, passage_id: str, start: int, end: int) -> dict:
        """One part of a passage as an approval binds it."""
        rec = self.records[passage_id]
        seg = {"document_sha256": rec["document_sha256"], "edition": rec["edition"], "section": rec["section"],
               "page": rec["page"], "occurrence": 0, "passage_id": passage_id, "start": start, "end": end,
               "sha256": sha(rec["text"][start:end])}
        seg["occurrence"] = ea._occurrence(seg, self.records)
        return seg

    def title(self, section: str) -> dict:
        """The section's title where its first passage prints it, behind the chapter's title if there is one."""
        (found,) = [
            self.span(pid, at, at + len(heading))
            for pid, rec in self.records.items()
            if rec["edition"] == END and rec["section"] == section and "/fn" not in pid
            for heading in [f"{section} {rec['section_title']}"]
            if (at := rec["text"].find(heading)) >= 0
        ]
        return found

    def segments(self, question: str, position: str, role: str) -> list[dict]:
        """The sentence a question asks about, as the sheet's file holds its spans."""
        said = next(s for s in self.positions["positions"][position]["sentences"] if (s["question"], s["role"]) == (question, role))
        spans = said.get("segments") or self.questions[question]["segmente"]
        return [{k: s[k] for k in SPAN} for s in spans]

    # ---- links ---------------------------------------------------------------

    def bridge(self, question: str, position: str, role: str, link: str) -> dict:
        """The proof of a sentence's link to a position, of the kind positions.json names."""
        segs = self.segments(question, position, role)
        section = segs[0]["section"]
        if link == "a":
            return {"kind": "a", "position": position}
        if link == "b":
            return {"kind": "b", "position": position, "segments": [self.title(section)]}
        if link == "d":  # F16 stands right behind F15, which names the four positions
            return {"kind": "d", "position": position, "carries": "a", "segments": self.segments("F15", position, "grund")}
        if link == "f":
            (note,) = [r for pid, r in self.records.items() if re.fullmatch(rf"{END}/p{segs[0]['page']}/s{section}/fn\d+", pid)]
            at = note["text"].index(position)
            return {"kind": "f", "position": position, "call": int(note["passage_id"].rsplit("fn", 1)[1]),
                    "heading": [self.title(section)], "segments": [self.span(note["passage_id"], at, at + len(position))]}
        if link == "g":
            return {"kind": "g", "position": position}
        if link in ("e", "e+g"):
            other = {"kind": "e", "position": position, "carries": "a", "heading": [self.title(section)]}
            if link == "e+g":  # the sentence of the same question that names the missing digit
                return {**other, "carries": "g", "segments": self.segments(question if question[0] == "N" else "F14", position, "grund")}
            if position in self.questions["F12"]["positionen"]:  # the position's own row of the commentary's table
                return {**other, "lines": True, "segments": self.segments("F12", position, "beschreibung")}
            return {**other, "segments": self.segments("F13" if section == "2.4" else "F15", position, "grund")}
        if link == "h":  # both sentences of N6 for 1474.10: Erhan does not want its second one alone
            beside = "F03" if position == "1777.00" else "N6"
            return {"kind": "h", "position": position, "carries": "a", "heading": [self.title(section)],
                    "segments": self.segments(beside, position, "beschreibung")}
        raise SystemExit(f"no link of kind {link}")

    # ---- rows and notices ----------------------------------------------------

    def bound(self, position: str, fields: list[str]) -> list[dict]:
        """The change before and after: as positions.json holds it, for the two rows of N8 from the brief."""
        known = self.positions["positions"].get(position)
        if known:
            return [c for c in known["changes"] if c["field"] in fields]
        texts = self.briefs[position]["item"]["text_changes"] if fields else []
        return [{"field": f"text:{t['column']}", "before_sha256": sha(t["from_text"]), "after_sha256": sha(t["to_text"])}
                for t in texts if f"text:{t['column']}" in fields]

    def common(self, row_id: str, question: str, position: str, fields: list[str], text_sha256: str) -> dict:
        """What a row and a notice have alike."""
        return {
            "row_id": row_id, "sheet": self.sheet[question], "question": question, "comparison_key": self.key,
            "target": [position], "text_sha256": text_sha256, "status": STATUS[self.answers[question]],
            "changes": [{"position": position, "field": f, "from_edition": START, "to_edition": END} for f in fields],
            "bound": self.bound(position, fields),
        }

    def row(self, position: str, sentence: dict) -> dict:
        """One sentence of one position."""
        question, role = sentence["question"], sentence["role"]
        segs = self.segments(question, position, role)
        row_id = self.row_id(question, position, role)
        out = self.common(row_id, question, position, sentence["changes"], sha(ea._text(segs, self.records)))
        out |= {"role": role, "segments": segs, "bridges": [self.bridge(question, position, role, sentence["link"])]}
        if question == "F12":
            out["lines"] = True
        if sentence.get("together"):
            out |= {"needs": [self.row_id(q, position, role) for q in sentence["together"] if q != question], "in_order": True}
        if question in ("N2", "N3"):  # both sentences and the note beside them, or none of the three
            other = "inkrafttreten" if role == "grund" else "grund"
            out["needs"] = [self.row_id(question, position, other), self.row_id(question, position, "fester_text")]
        if sentence.get("superseded_by"):
            out["superseded_by"] = sentence["superseded_by"]
        return out

    def row_id(self, question: str, position: str, role: str) -> str:
        """The question and the position, and the role where a question asks about more than one card."""
        several = len(self.questions[question]["rolle"]) > 1 if question[0] == "N" else False
        part = {"grund": "-grund", "inkrafttreten": "-datum", "beschreibung": "-satz", "fester_text": "-hinweis"}[role]
        return f"{question}{part if several else ''}-{position}"

    def notice(self, question: str, position: str, fields: list[str], text: str) -> dict:
        """One fixed notice of one change, worded as on the sheet, with what proves it."""
        code = CODES.get(question, "described_only")
        if text != ea.NOTICES[code]:
            raise SystemExit(f"{question}: the sheet's wording is not the notice's")
        out = []
        for field in fields:
            suffix = f"-{field.removeprefix('text:')}" if len(fields) > 1 else ""
            one = self.common(self.row_id(question, position, "fester_text") + suffix, question, position, [field], sha(text))
            one["code"] = code
            if code == "not_named":
                (doc,) = {r["document_sha256"] for r in self.records.values() if r["edition"] == END}
                one["absent_from"] = {"document_sha256": doc, "edition": END}
            elif code == "described_only":
                section = "2.2" if question in ("N7", "N8") else "2.1"
                place = self.title(section)
                link = {"kind": "b", "position": position, "segments": [place]}
                one["segments"] = [place]
                one["bridges"] = [link if section == "2.2" else self.bridge("F19", position, "inkrafttreten", "h")]
                if section == "2.2":
                    one["needs"] = [self.row_id(question, position, "beschreibung")]
            else:
                one["files"] = self.printed(code, position)
                one["needs"] = [self.row_id(question, position, r) for r in ("grund", "inkrafttreten")]
            out.append(one)
        return out

    def printed(self, code: str, position: str) -> list[dict]:
        """The files a note speaks of, each with the place sr-vergleich.json names and what it prints there."""
        column = {("full_list_pdf", START): 0, ("full_list_xlsx", START): 1, ("amendment_pdf", END): 2,
                  ("full_list_pdf", END): 3, ("full_list_xlsx", END): 4}
        out = []
        for kind, side, act in ea.FILE_PROOFS[code]:
            edition = START if side == "from" else END
            stated = self.act[position][column[(kind, edition)]]
            prints, place = re.match(r"(\S+) \((?:S\. )?(\w+)", stated).groups()
            if prints != act:
                raise SystemExit(f"{position}: {kind} {edition} prints {prints}, the note says {act}")
            out.append({"kind": kind, "edition": edition, "document_sha256": self.files.document(kind, edition)[0],
                        "prints": act, **({"cell": place} if kind == "full_list_xlsx" else {"page": int(place)})})
        return out

    def body(self) -> dict:
        """The whole file."""
        rows, notices = [], []
        for position, held in self.positions["positions"].items():
            for s in held["sentences"]:
                if s["role"] == "fester_text":
                    text = s.get("text") or self.questions[s["question"]]["text"]
                    notices += self.notice(s["question"], position, s["changes"], text)
                else:
                    rows.append(self.row(position, s))
        change = self.positions["heading_change"]
        if self.answers[change["question"]] == "ja":
            old = {r["row_id"]: r for r in self.first["rows"]}
            for position, was in change["rows"].items():
                same = {k: old[was][k] for k in ("changes", "segments", "bridges")}
                fields = [c["field"] for c in same["changes"]]
                if old[was]["role"] != change["from_role"] or old[was]["text_sha256"] != change["text_sha256"]:
                    raise SystemExit(f"{was} is not the row Erhan read again")
                rows.append(self.common(self.row_id("N8", position, "beschreibung"), "N8", position, fields, change["text_sha256"])
                            | same | {"role": change["to_role"], "replaces": was})
                notices += self.notice("N8", position, fields, change["fixed_text"])
        picker = self.positions["picker_note"]
        if picker["text"] != ea.PICKER_NOTE:
            raise SystemExit("the sheet's wording is not the note's")
        noted = self.common("N4-hinweis-6299.50", "N4", picker["position"], [], sha(picker["text"]))
        noted = {k: v for k, v in noted.items() if k not in ("changes", "bound")}
        return {
            "schema": ea.APPROVALS_SCHEMA, "comparison_key": self.key, "sheet": self.sheet["F01"], "supplement": self.sheet["N1"],
            "targets": [[p] for p in self.positions["positions"]], "rows": rows, "notices": notices,
            "picker_note": noted | {"code": "pdf_only", "files": self.printed("pdf_only", picker["position"])},
            "top_group": "F12", "rejected": [],
        }

    def proven(self, body: dict) -> dict:
        """Stop where the file grants nothing or one approved row or notice does not hold today."""
        problem = ea.second_problem(self.first, body)
        if problem:
            raise SystemExit(f"the file would grant nothing: {problem}")
        grants = ea.merged(self.first, body)
        failed, held = [], 0
        for position in [*self.positions["positions"], *self.positions["heading_change"]["rows"]]:
            built = ea.build(
                answer_id="ea-build", revision=1, created_at="", mode="Mock",
                question=ea.Question(positions=[position], from_edition=START, to_edition=END, comparison_key=self.key),
                status=ea.Currency(), briefs=self.briefs, records=self.records, approvals=grants, rows=self.rows,
                search=ea.SearchInfo(state="ausstehend"), lines=self.lines, files=self.files,
            )
            (block,) = built.positions
            shown = {e.approval.split(":", 1)[1] for e in block.elements if e.kind == "commentary"}
            wanted = {r["row_id"] for r in body["rows"] if r["target"] == [position] and r["status"] == "approved"}
            held += len(shown & wanted)
            if wanted - shown or any(e.kind == "notice" and e.code == "approval_void" for e in block.elements):
                failed.append((position, sorted(wanted - shown)))
        if failed:
            raise SystemExit(f"approvals that do not hold in the sources: {failed[:8]} ({len(failed)} positions)")
        return {"approved rows that hold": held}


def main(argv: list[str]) -> int:
    """Write the file, or hold the committed one to it."""
    builder = Builder()
    body = builder.body()
    text = json.dumps(body, ensure_ascii=False, indent=1) + "\n"
    counts: dict[str, int] = {}
    for r in body["rows"]:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print(json.dumps(builder.proven(body) | {"rows": counts, "notices": len(body["notices"]), "sha256 to pin": sha(text)}))
    if "--check" in argv:
        return 0 if OUT.read_text(encoding="utf-8") == text else 1
    OUT.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
