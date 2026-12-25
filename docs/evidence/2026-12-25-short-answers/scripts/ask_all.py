"""Ask every changed position and both pairs through the API, and the same API with one thing changed in memory.

    python <this file> answers <answers.json>      revision 2 of all 174 answers and both pairs, and the list of questions
    python <this file> controls <controls.json>    the controls of 24 December 2026 and those of the short statements

The two are independent and can run at the same time. It records what the product shows and judges nothing: oracle.py does,
and shares no code with it. It uses the recorder of 24 December 2026 by import. Each control of a statement changes one
thing (a character of a cell, in the workbook, the stored brief and the bound hashes alike, so that nothing but the rule of
the form can notice it; an approval; a printed page; a row of the commentary's table) and names the form that must be gone.

Run it from the repository root with the commentary venv, TARIFHUB_ANALYST_STORE_URL and TARIFHUB_DB_URL set to a copy of the
stored comparison; no model is loaded and nothing is written but the named file.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
from contextlib import ExitStack, contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
EARLIER = HERE.parents[1] / "2026-12-24-all-changed-positions" / "scripts"
sys.path[:0] = [str(HERE), str(HERE.parents[3] / "tools" / "commentary_rag")]

import analyst_api  # noqa: E402
import analyst_store  # noqa: E402
import build_approvals  # noqa: E402, F401 - this folder's, found by the earlier recorder under the same name
from build_approvals import sha  # noqa: E402

SPEC = importlib.util.spec_from_file_location("ask_all_24_december", EARLIER / "ask_all.py")
earlier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(earlier)
ask, approvals, replaced = earlier.ask, earlier.approvals, earlier.replaced
START, END = "2026-01-01", "2026-07-01"


@contextmanager
def cell(position: str, column: str, side: str, change):
    """One cell reads otherwise, everywhere alike: in the workbook, in the stored brief and in what the approvals bind."""
    edition, field = (START if side == "from" else END), f"text:{column}"
    book = analyst_api._EvidenceFiles(analyst_api.DOCUMENTS.approve()).document("full_list_xlsx", edition)[0]

    def rows(kept):
        def reader(approved):
            read = kept(approved)

            def one(document: str, asked: str):
                held = dict(read(document, asked) or {})
                if (document, asked) == (book, position) and column in held:
                    held[column] = (held[column][0], change(held[column][1]))
                return held or None

            return one
        return reader

    def brief(self, key, code, kept=analyst_store.Store.brief):
        payload = kept(self, key, code)
        if code == position and payload:
            payload = copy.deepcopy(payload)
            for t in payload["item"]["text_changes"]:
                if t["column"] == column:
                    t[f"{side}_text"] = change(t[f"{side}_text"] or "") or None
        return payload

    def bound(body: dict) -> None:
        with analyst_store.Store(analyst_store.url_from_environment()) as store:
            texts = {t["column"]: t for t in store.brief(body["comparison_key"], position)["item"]["text_changes"]}
        digest = {k: sha(v) if (v := texts[column][f"{s}_text"]) else None for k, s in (("before_sha256", "from"), ("after_sha256", "to"))}
        for r in [*body["rows"], *body["notices"]]:
            if r["target"] == [position]:
                for b in r["bound"]:
                    if b["field"] == field:
                        b.update(digest)

    real = analyst_store.Store.brief
    with ExitStack() as stack:
        stack.enter_context(replaced("_evidence_rows", rows))
        analyst_store.Store.brief = brief
        stack.callback(setattr, analyst_store.Store, "brief", real)
        stack.enter_context(approvals(bound))
        yield


def of_form(body: dict, form: str) -> dict:
    """The approved entry of a form."""
    return next(f for f in body["forms"] if f["form"] == form and f["status"] == "approved")


def turned_no(body: dict, form: str) -> None:
    of_form(body, form)["status"] = "nicht zeigen"


def printed(page: int, change):
    """A page of the list's PDF prints other words."""
    def files(kept):
        class Files(kept):
            def words(self, document_sha256, number):
                found = super().words(document_sha256, number)
                served = {self.document("full_list_pdf", e)[0] for e in (START, END)}
                return change(list(found), document_sha256) if found and number == page and document_sha256 in served else found
        return Files
    return replaced("_EvidenceFiles", files)


def table(percent: str):
    """The commentary's table prints another percentage for 1718.10 («» for none), in the passage, on the page and in what the approvals
    bind."""
    stack, change = ExitStack(), swap("1718.10 10", f"1718.10 {percent}".strip())

    def rows_of(body: dict) -> tuple[dict, dict]:
        row = next(r for r in body["rows"] if r["row_id"] == "F12-1718.10")
        return row, row["segments"][2]

    def records(kept):
        def read(*args):
            held = copy.deepcopy(kept(*args))
            passage = next(r for pid, r in held.items() if pid.endswith("/p5/s2.4/1"))
            passage["text"] = change(passage["text"])
            return held
        return read

    def lines(kept):
        def reader(approved):
            read = kept(approved)

            def one(document, page):
                found = read(document, page)
                if page != 5 or found is None:
                    return found
                at = next(i for i, line in enumerate(found) if list(line) == ["1718.10"])  # the page prints each column by itself
                if list(found[at + 1]) != ["10"]:
                    raise SystemExit("the control finds no percentage on the page")
                return [*found[: at + 1], (percent,) if percent else (), *found[at + 2 :]]
            return one
        return reader

    def bound(body: dict) -> None:
        inputs = analyst_api._evidence_inputs(body["comparison_key"], ["1006.00"])
        row, seg = rows_of(body)
        text = inputs["records"][seg["passage_id"]]["text"]
        at = text.index("Thyreotropin (TSH)")
        end = text.index(" Urin, nativ")
        for r in body["rows"]:  # every later row of the table moves with it
            for s in [*r["segments"], *(s for b in r["bridges"] for s in b.get("segments") or [])]:
                if s["passage_id"] == seg["passage_id"] and s["start"] == seg["start"]:
                    s.update(start=at, end=end, sha256=sha(text[at:end]))
        row["text_sha256"] = sha(" ".join(text[s["start"] : s["end"]] for s in row["segments"]))

    stack.enter_context(replaced("_evidence_records", records))
    stack.enter_context(replaced("_evidence_lines", lines))
    stack.enter_context(approvals(bound))
    return stack


def swap(old: str, new: str):
    """One place of a text reads otherwise; it has to be there."""
    def change(text: str) -> str:
        if old not in text:
            raise SystemExit(f"the control finds no «{old}»")
        return text.replace(old, new, 1)
    return change


# per form: an example, a character of a cell that is changed, and the column and side it stands in
CHARACTER = {
    "reference_edition": [("6203.60", "Bemerkungen", "to", swap("Kapiteln 4 bis 8", "Kapiteln 4 bis 9")), ("6206.56", "Bemerkungen", "to", swap("Januar 2026", "Januar 2027")),
                          ("6204.56", "Bemerkungen", "from", swap("Bei Durchführung", "Beu Durchführung"))],
    "sr_number": [("6107.35", "Limitationen", "to", swap("811.11", "811.12")), ("6299.61", "Limitationen", "to", swap("vom 23. Juni", "vom 24. Juni"))],
    "double_word": [("6500.53", "Limitationen", "to", swap("klinischer", "klinischen"))],
    "spelling_workbook_only": [("6279.56", "Bemerkungen", "from", swap("Hochdurchsatz-sSequenzierung", "Hochdurchsatz-tSequenzierung"))],
    "language_workbook_only": [("1762.00", "Gynäkologie und Geburtshilfe", "to", swap("Ja", "Je"))],
    "cumulation_limit": [("4707.10", "Kumulierbarkeit", "to", swap("4707.20", "4707.21"))],
    "position_set": [("1474.10", "Kumulierbarkeit", "to", swap("Nicht", "Nichts")), ("1777.00", "Kumulierbarkeit", "to", swap("1779.00", "1779.00 bis 1780.00"))],
}


def form_controls() -> list[dict]:
    """The controls of the short statements: what was changed, the form that must be gone, and the answer after it."""
    out = []

    def control(name: str, position: str, form: str, context, **more: object) -> None:
        with context:
            out.append({"control": name, "position": position, "form": form, "after": ask([position]), **more})

    for form, cases in CHARACTER.items():
        for position, column, side, change in cases:
            control(f"one character of the cell changed ({side}, {column})", position, form, cell(position, column, side, change), column=column)
    examples = {
        "new_position_columns": "1779.00", "list_text_below": "1474.10", "position_set": "1777.00", "contents_only": "1653.00", "reference_edition": "6206.56",
        "sr_number": "6299.61", "double_word": "6500.53", "spelling_workbook_only": "6279.56", "language_workbook_only": "1762.00",
        "percent_of_commentary": "1374.00", "cumulation_limit": "4707.10",
    }
    for form, position in examples.items():
        control("a «nein» instead of the «ja»", position, form, approvals(lambda body, f=form: turned_no(body, f)))
        control("the position missing from the list of the form", position, form, approvals(lambda body, f=form, p=position: of_form(body, f)["positions"].remove(p)))
    for form, position in (("language_workbook_only", "1762.00"), ("percent_of_commentary", "1374.00")):
        def refused_shown(body: dict, form: str = form) -> None:
            """His «nein» stands as the approved wording: it is not what the code says, so nothing is shown."""
            of_form(body, form)["wording"] = next(f for f in body["forms"] if f["form"] == form and f["status"] == "nicht zeigen")["wording"]
        control("the wording he refused in place of his own", position, form, approvals(refused_shown))

    wrong, right = "Hochdurchsatz-sSequenzierung", "Hochdurchsatz-Sequenzierung"
    control("the January PDF prints the wrong spelling", "6279.56", "spelling_workbook_only", printed(847, lambda words, _: [wrong if w == right else w for w in words]))

    def not_in_the_column(words: list[str], _: str) -> list[str]:
        at = max(i for i in range(len(words)) if words[i : i + 3] == ["Gynäkologie", "und", "Geburtshilfe"])
        return [*words[:at], "Nein", *words[at + 3 :]]  # the limitation above still holds the same words

    control("the page no longer names the title in that column, the limitation unchanged", "1762.00", "language_workbook_only", printed(608, not_in_the_column))
    control("another percentage in the commentary's table", "1718.10", "percent_of_commentary", table("20"))
    control("no percentage in the commentary's table", "1718.10", "percent_of_commentary", table(""))
    control("a percentage the rounding does not give the new value for", "1718.10", "percent_of_commentary", table("10.5"))

    def equal_lines(body: dict) -> None:
        lines = next(r for r in body["rows"] if r["row_id"] == "P7-1653.00")["contents"]["lines"]
        lines[1]["prints"] = lines[0]["prints"]

    control("equal lines in the table of contents", "1653.00", "contents_only", approvals(equal_lines))

    def january_in_july(words: list[str], document: str) -> list[str]:
        line = "24.3 Rhesus und Kell Phänotyp, Bestimmung der Antigene C, c, E, e und K".split()
        return words if line[1] in words else [*words, *line]

    control("the July contents print the January line as well", "1653.00", "contents_only", printed(21, january_in_july))
    control("an empty limitation", "1474.10", "list_text_below", cell("1474.10", "Limitationen", "to", lambda _: ""), column="Limitationen")

    def another_note(body: dict) -> None:
        next(r for r in body["notices"] if r["row_id"] == "N2-hinweis-6299.61")["files"][0]["page"] = 200

    control("the note on the files no longer holds", "6299.61", "sr_number", approvals(another_note))
    control("the date sentence no longer holds", "6206.56", "reference_edition", earlier.approvals(
        lambda body: earlier.row(body, "F20-6206.56").update(text_sha256="0" * 64)))
    return out


def answers() -> dict:
    """Every answer and the list."""
    listed = earlier.CLIENT.get(f"/api/v1/comparisons/{earlier.COMPARISON}/questions")
    listed.raise_for_status()
    codes = [p["code"] for g in listed.json()["groups"] for p in g["positions"]]
    questions = [[c] for c in sorted(codes)] + earlier.PAIRS
    return {"questions": listed.json(), "answers": {"+".join(q): ask(q) for q in questions}}


def main(what: str, target: Path) -> int:
    """Write the recording."""
    body = answers() if what == "answers" else {"controls": earlier.controls(), "form_controls": form_controls()}
    text = json.dumps(body, ensure_ascii=False) + "\n"
    target.write_text(text, encoding="utf-8")
    print(json.dumps({k: len(v) for k, v in body.items()} | {"sha256": hashlib.sha256(text.encode()).hexdigest()[:12]}))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("answers", "controls"):
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1], Path(sys.argv[2])))
