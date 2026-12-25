"""Write approvals.json of this folder: the approvals of 24 December 2026, and what Erhan decided on the sheet of 25 December.

    python <this file>            write the file
    python <this file> --check    build it and compare it with the committed one byte for byte

It decides nothing. The rows, notices and targets of the earlier file are taken over as they stand; the one row he was asked
again (F05, his «nein») names the later question in ``superseded_by``. To them it adds

* a row per approved sentence and position (P1 to P3, P5, P7, and P9 once per chosen sentence), bound to its spans, the
  change before and after and the place that proves its link;
* ``forms``: per question of the sheet the form of its statement, the exact wording approved, the positions he approved it
  for and the status. Where he worded it himself, the entry names his message of 25 December 2026. Of the two questions he
  answered with «nein» the sheet's wording stays on record as refused, beside his own wording, which alone can be shown;
* the note at the list of positions (P16) in place of N4.

The script stops where a wording of the code is not the one he read or wrote, where a place does not print what a statement
says, or where one approved row does not hold in the sources. The API reads only the file whose SHA-256 it pins
(analyst_api._EVIDENCE_APPROVALS_CHANGED_SHA256): after a new decision, pin the one printed here.

It needs the stored comparison and the checked originals (docs/agents/change-analyst.md); run it from the repository root with
the commentary venv, TARIFHUB_ANALYST_STORE_URL and TARIFHUB_DB_URL set.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FOLDER = HERE.parent
REPO = FOLDER.parents[2]
EARLIER = REPO / "docs" / "evidence" / "2026-12-24-all-changed-positions"
sys.path.insert(0, str(REPO / "tools" / "commentary_rag"))

import analyst_api  # noqa: E402
import evidence_answer as ea  # noqa: E402
import evidence_forms as forms  # noqa: E402

OUT = FOLDER / "approvals.json"
EARLIER_SHA256 = "d98ea6459af43da08af6beb2c2bc789b3f5b1bde292ed056bfe7619652543c1f"
START, END = "2026-01-01", "2026-07-01"
YES = {"P8": {"B"}, "P9": {"beide", "erster"}}
MESSAGE = "kurzfassung-nachricht-erhan.md"
# his words of 25 December 2026 that take the place of the sheet's, as they stand in his message
HIS_WORDS = {
    "P6": ["Nicht kumulierbar mit"],
    "P8": ["Geänderter Verweis auf die «Bonnes Pratiques» ab dem 1. Juli 2026"],
    "P12": ["Der Schreibfehler in Ziffer 1 der Bemerkungen wurde nur in der Excel-Datei korrigiert."],
    "P13": ["In der Excel-Spalte «Gynäkologie und Geburtshilfe» steht ab 1. Juli 2026 «Ja» statt «Oui». Die Bedeutung bleibt gleich. "
            "Im PDF ist das Fachgebiet in beiden Fassungen aufgeführt."],
    "P14": ["Der BAG-Kommentar nennt eine Kürzung um 10 %. Das ergibt 11.79 Taxpunkte, auf eine Dezimalstelle gerundet 11.8."],
}
# what of the sheet's text his words replace, where he kept the rest
REPLACED = {
    "P8": ("Neue Fassung der «Bonnes Pratiques»", "Geänderter Verweis auf die «Bonnes Pratiques»"),
    "P12": ("Nur die Excel-Datei ist berichtigt: In Ziffer 1 der Bemerkungen steht neu",
            "Der Schreibfehler in Ziffer 1 der Bemerkungen wurde nur in der Excel-Datei korrigiert. Dort steht neu"),
}
LINKS = {"P1": "a", "P2": "a", "P3": "b", "P5": "a", "P7": "a", "P9": "f"}
FIELDS = {"P1": ["added"], "P2": ["added"], "P3": ["added"], "P5": ["text:Limitationen"], "P7": [], "P9": ["text:Bemerkungen"]}
# the pages of the list's PDF that the statements on the workbook alone speak of (form_sources proves each)
SPELLED_ON = {"6237.56": 730, "6247.56": 757, "6264.56": 805, "6272.56": 831, "6279.56": 847, "6287.56": 868, "6299.56": 882}
TITLE_ON, CONTENTS_ON = 608, 21


def earlier_module():
    """The script of 24 December 2026, whose links and spans are used as they are."""
    spec = importlib.util.spec_from_file_location("build_approvals_24_december", EARLIER / "scripts" / "build_approvals.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BEFORE = earlier_module()
sha = BEFORE.sha


def read(name: str) -> str:
    """One of the four files, only with the SHA-256 it was handed over with."""
    data = (FOLDER / name).read_bytes()
    sums = dict(reversed(line.split()) for line in (FOLDER / "SHA256SUMS").read_text().splitlines())
    if hashlib.sha256(data).hexdigest() != sums[name]:
        raise SystemExit(f"{name} is not the file that was handed over")
    return data.decode("utf-8")


def contents_line(words: list, position: str) -> str:
    """The line of a position in the table of contents: the words that stand nearer to its number than to another one."""
    middle = {w[0]: (w[2] + w[4]) / 2 for w in words if ea.POSITION_NUMBER.fullmatch(w[0])}
    right = max(w[3] for w in words if w[0] == position)
    mine = [w for w in words if w[1] > right and min(middle, key=lambda n: abs(middle[n] - (w[2] + w[4]) / 2)) == position]
    return " ".join(w[0] for w in sorted(mine, key=lambda w: (w[0] != "24.3", round(w[2]), w[1])))


class Builder(BEFORE.Builder):
    """The earlier builder with the questions of the third sheet."""

    def __init__(self) -> None:
        super().__init__()
        asked, judged = json.loads(read("kurzfassung-fragen.json")), json.loads(read("kurzfassung-urteil-erhan.json"))
        if (asked["sheet"], asked["comparison_key"]) != (judged["sheet"], self.key) or judged["comparison_key"] != self.key:
            raise SystemExit("the sheet and its answers do not belong together")
        self.asked = {q["id"]: q for q in asked["questions"]}
        self.choice = {q: a["wahl"] for q, a in judged["answers"].items()}
        self.third = asked["sheet"]
        self.message = read(MESSAGE).replace("‹", "«").replace("›", "»")
        for q, words in HIS_WORDS.items():
            for text in words:
                if text not in " ".join(self.message.split()):
                    raise SystemExit(f"{q}: his message does not hold «{text}»")
        for q in self.asked.values():
            self.questions[q["id"]] = {**q, "rolle": [q["rolle"]]}
            self.sheet[q["id"]] = self.third
            self.answers[q["id"]] = "ja" if self.choice[q["id"]] in YES.get(q["id"], {"ja"}) else self.choice[q["id"]]

    def segments(self, question: str, position: str, role: str) -> list[dict]:
        """The spans of a sentence: of the third sheet from its own file, of the earlier ones as before."""
        if question in self.asked:
            return [{k: s[k] for k in BEFORE.SPAN} for s in self.asked[question]["segmente"]]
        return super().segments(question, position, role)

    # ---- rows ------------------------------------------------------------------

    def sentences(self) -> list[dict]:
        """One row per approved sentence of the sheet and position; P9 has a row for each of the sentences he chose."""
        out = []
        for q, asked in self.asked.items():
            if not asked["satz"]:
                continue
            spans = self.segments(q, asked["positionen"][0], asked["rolle"])
            parts = [[s] for s in spans[: 2 if self.choice[q] == "beide" else 1]] if q == "P9" else [spans]
            shown = [k["t"] for card in asked["karten"] for k in card["z"] if k["a"] == "zitat"]
            for n, segs in enumerate(parts):
                text = ea._text(segs, self.records)
                if sha(text) != asked["text_sha256"][n] or ea._printed(segs, self.records, self.lines) != shown[n]:
                    raise SystemExit(f"{q}: the stored passage does not hold the sentence he read")
                for position in asked["positionen"]:
                    row_id = f"{q}-{n + 1}-{position}" if q == "P9" else f"{q}-{position}"
                    row = self.common(row_id, q, position, FIELDS[q], sha(text))
                    row |= {"role": asked["rolle"], "segments": segs, "bridges": [self.bridge(q, position, asked["rolle"], LINKS[q])]}
                    if asked["form"]:
                        row["form"] = asked["form"]
                    if q == "P7":
                        row["contents"] = self.contents(position)
                    out.append(row)
        return out

    def contents(self, position: str) -> dict:
        """The lines of the table of contents and the designations an editorial note is bound to."""
        lines, cells = [], []
        for edition in (START, END):
            pdf, book = (self.files.document(kind, edition)[0] for kind in ("full_list_pdf", "full_list_xlsx"))
            data, _ = analyst_api.DOCUMENTS.verified(pdf, self.approved)
            line = contents_line(analyst_api.page_words(data, CONTENTS_ON)[2], position)
            lines.append({"edition": edition, "document_sha256": pdf, "page": CONTENTS_ON, "prints": line})
            cell, text = self.rows(book, position)["Bezeichnung"]
            cells.append({"edition": edition, "document_sha256": book, "cell": cell, "text_sha256": sha(text)})
        return {"lines": lines, "designation": cells}

    # ---- forms -----------------------------------------------------------------

    def form(self, q: str, status: str, wording: dict, **more: object) -> dict:
        """One entry: the form of a question, its wording and the positions it is for."""
        asked = self.asked[q]
        return {
            "form_id": f"{q}-{asked['form']}", "sheet": self.third, "question": q, "form": asked["form"], "comparison_key": self.key,
            "positions": asked["positionen"], "status": status, "wording": wording, **more,
        }

    def named_forms(self) -> list[dict]:
        """The forms of the sheet, each as he answered it; a «nein» with his own wording beside it."""
        his = {"by": "Erhan", "date": "2026-12-25", "source": MESSAGE, "source_sha256": hashlib.sha256((FOLDER / MESSAGE).read_bytes()).hexdigest()}
        out = []
        for q, asked in self.asked.items():
            if asked["form"] is None or q == "P16":
                continue
            wording = forms.WORDING[asked["form"]]
            more: dict = {"worded": his} if q in HIS_WORDS else {}
            if q == "P8":
                more["choice"] = self.choice[q]
            if q in ("P12", "P13"):
                more["files"] = {p: self.pages(q, p) for p in asked["positionen"]}
            if self.answers[q] == "ja":
                out.append(self.form(q, "approved", wording, **more))
            elif self.answers[q] == "nein" and q in HIS_WORDS:
                (refused,) = [k["t"] for k in asked["karten"][0]["z"] if k["a"] == "satz" and k.get("neu")]
                no = self.form(q, "nicht zeigen", {"text": refused})
                out.append(no)
                out.append(self.form(q, "approved", wording, **more) | {"form_id": f"{no['form_id']}-eigene-worte", "in_place_of": no["form_id"]})
            else:
                out.append(self.form(q, BEFORE.STATUS[self.answers[q]], {}))
        return out

    def pages(self, q: str, position: str) -> list[dict]:
        """The pages of the list's PDF a statement speaks of."""
        where = [(START, SPELLED_ON[position])] if q == "P12" else [(START, TITLE_ON), (END, TITLE_ON)]
        return [{"kind": "full_list_pdf", "edition": e, "document_sha256": self.files.document("full_list_pdf", e)[0], "page": page} for e, page in where]

    # ---- the file --------------------------------------------------------------

    def body(self) -> dict:
        """The whole file."""
        text = (EARLIER / "approvals.json").read_text(encoding="utf-8")
        if sha(text) != EARLIER_SHA256:
            raise SystemExit("the earlier approvals are not the file of 24 December 2026")
        body = json.loads(text)
        for r in [*body["rows"], *body["notices"]]:
            r["status"] = BEFORE.STATUS[self.answers[r["question"]]]  # as it stands there, unless a control turns an answer
        (refused,) = [r for r in body["rows"] if r["question"] == "F05"]
        refused["superseded_by"] = ["P5"]
        (told,) = [k["t"] for k in self.asked["P16"]["karten"][0]["z"]]
        if told != ea.PICKER_NOTE:
            raise SystemExit("the sheet's wording is not the note's")
        noted = self.common("P16-hinweis-6299.50", "P16", "6299.50", [], sha(told))
        noted = {k: v for k, v in noted.items() if k not in ("changes", "bound")}
        return {
            **{k: body[k] for k in ("schema", "comparison_key", "sheet", "supplement")}, "short_answers": self.third,
            "targets": body["targets"], "rows": [*body["rows"], *self.sentences()], "notices": body["notices"], "forms": self.named_forms(),
            "picker_note": noted | {"code": "pdf_only", "files": body["picker_note"]["files"]},
            "top_group": body["top_group"], "rejected": body["rejected"],
        }

    # ---- the proof -------------------------------------------------------------

    def answer(self, grants: dict, position: str) -> ea.EvidenceAnswer:
        """The answer of one position with these approvals."""
        return ea.build(
            answer_id="ea-build", revision=1, created_at="", mode="Mock",
            question=ea.Question(positions=[position], from_edition=START, to_edition=END, comparison_key=self.key),
            status=ea.Currency(), briefs=self.briefs, records=self.records, approvals=grants, rows=self.rows,
            search=ea.SearchInfo(state="ausstehend"), lines=self.lines, files=self.files,
        )

    def proven(self, body: dict) -> dict:
        """Stop where the file grants nothing, one approved row does not hold today, a form is not shown at each of its
        positions, or an example of the sheet does not come out as he read it, with his own words where he gave them."""
        problem = ea.second_problem(self.first, body)
        if problem:
            raise SystemExit(f"the file would grant nothing: {problem}")
        grants, failed, held = ea.merged(self.first, body), [], 0
        built = {p: self.answer(grants, p) for p in [*self.positions["positions"], *self.positions["heading_change"]["rows"]]}
        for position, answer in built.items():
            (block,) = answer.positions
            shown = {e.approval.split(":", 1)[1] for e in block.elements if e.kind == "commentary"}
            wanted = {r["row_id"] for r in body["rows"] if r["target"] == [position] and r["status"] == "approved"}
            held += len(shown & wanted)
            if wanted - shown or any(e.kind == "notice" and e.code == "approval_void" for e in block.elements):
                failed.append((position, sorted(wanted - shown)))
            stated = {s.form for s in answer.overview.statements} | {e.form for e in block.elements if e.kind == "commentary"}
            for f in body["forms"]:
                if f["status"] == "approved" and position in f["positions"] and f["form"] not in stated:
                    failed.append((position, f["form"]))
        if failed:
            raise SystemExit(f"approvals that do not hold in the sources: {failed[:8]} ({len(failed)})")
        self.as_read(built)
        return {"approved rows that hold": held, "forms": len(body["forms"])}

    def as_read(self, built: dict[str, ea.EvidenceAnswer]) -> None:
        """Every new text of the sheet stands in the answer of its example, with his words in place of the sheet's."""
        for q, asked in self.asked.items():
            for card in asked["karten"]:
                position = card["pos"] or asked["positionen"][0]
                if q == "P16" or (card["fassung"] or "").startswith("Fassung A"):
                    continue
                answer = built[position].model_dump_json()
                for k in card["z"]:
                    texts = [k[x] for x in ("t", "v", "n", "l") if k.get(x)] if k["a"] != "menge" else [n for _, v in k["z"] for n in re.findall(r"[\d.]{7}", v)]
                    if k["a"] == "tabelle":
                        texts = [*k["k"], *k["z"]]
                    if q in ("P13", "P14") and k["a"] == "satz" and k.get("neu"):
                        texts = HIS_WORDS[q]
                    for text in texts:
                        text = text.replace(*REPLACED[q]) if q in REPLACED else text
                        if json.dumps(text, ensure_ascii=False)[1:-1] not in answer:
                            raise SystemExit(f"{q}: the answer to {position} does not hold «{text}»")


def main(argv: list[str]) -> int:
    """Write the file, or hold the committed one to it."""
    builder = Builder()
    body = copy.deepcopy(builder.body())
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
