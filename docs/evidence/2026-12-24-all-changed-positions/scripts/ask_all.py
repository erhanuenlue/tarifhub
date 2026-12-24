"""Ask every changed position and the two pairs through the API, and the same API with one thing changed.

    python <this file> <answers.json>

It records what the product shows and judges nothing: oracle.py does, and shares no code with it. The file holds
revision 2 of each answer (its cards are those of revision 1, checked here), the list of questions, and under
``controls`` what the same API showed after one approval, passage, workbook cell or file was changed in memory.

Run it from the repository root with the commentary venv, TARIFHUB_ANALYST_STORE_URL and TARIFHUB_DB_URL set to a
copy of the stored comparison; no model is loaded and nothing is written but the named file.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[3] / "tools" / "commentary_rag")]

import analyst_api  # noqa: E402
import build_approvals  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"
PAIRS = [["1368.00", "4700.00"], ["1012.00", "1745.00"]]
CLIENT = TestClient(analyst_api.app)


def ask(positions: list[str]) -> dict:
    """Revision 2 of the answer; its cards must be those of revision 1."""
    first = CLIENT.post("/api/v1/evidence-answers", json={"comparison": COMPARISON, "positions": positions})
    first.raise_for_status()
    second = CLIENT.post(f"/api/v1/evidence-answers/{first.json()['answer_id']}/search")
    second.raise_for_status()

    def cards(answer: dict) -> str:
        blocks = copy.deepcopy([answer["overview"], answer["positions"], answer["pair"]])
        for block in [*blocks[1], *([blocks[2]] if blocks[2] else [])]:
            for e in block["elements"]:
                e.pop("found", None)
        return json.dumps(blocks)

    if cards(first.json()) != cards(second.json()):
        raise SystemExit(f"{positions}: the search changed what is shown")
    return second.json()


@contextmanager
def approvals(change, repin: bool = True):
    """The API with the second approvals file changed."""
    body = json.loads(analyst_api._EVIDENCE_APPROVALS_CHANGED.read_text(encoding="utf-8"))
    kept = analyst_api._EVIDENCE_APPROVALS_CHANGED, analyst_api._EVIDENCE_APPROVALS_CHANGED_SHA256
    text = json.dumps(change(body) or body, ensure_ascii=False)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "approvals.json"
        path.write_text(text, encoding="utf-8")
        # pinned as well, so that the row's own check is what fails, not the pin of the file
        pin = hashlib.sha256(text.encode("utf-8")).hexdigest() if repin else kept[1]
        analyst_api._EVIDENCE_APPROVALS_CHANGED, analyst_api._EVIDENCE_APPROVALS_CHANGED_SHA256 = path, pin
        try:
            yield
        finally:
            analyst_api._EVIDENCE_APPROVALS_CHANGED, analyst_api._EVIDENCE_APPROVALS_CHANGED_SHA256 = kept


@contextmanager
def replaced(name: str, value):
    """The API with one of its readers replaced."""
    kept = getattr(analyst_api, name)
    setattr(analyst_api, name, value(kept))
    try:
        yield
    finally:
        setattr(analyst_api, name, kept)


def row(body: dict, row_id: str) -> dict:
    return next(r for r in [*body["rows"], *body["notices"]] if r["row_id"] == row_id)


def off_by_one(text: str) -> str:
    return ("0" if text[0] != "0" else "1") + text[1:]


def controls() -> list[dict]:
    """Each control: the question, what was changed, what must be gone, and the answer after the change."""
    out = []

    def control(name: str, position: str, gone: list[str], context) -> None:
        with context:
            out.append({"control": name, "position": position, "must_be_gone": gone, "after": ask([position])})

    def edit(row_id: str, change):
        return approvals(lambda body: change(row(body, row_id)) and None)

    control("a changed text hash", "6203.56", ["F06-6203.56"], edit(
        "F06-6203.56", lambda r: r["bound"][0].update(after_sha256=off_by_one(r["bound"][0]["after_sha256"]))))
    control("a before-text that differs", "6107.35", ["N1-grund-6107.35", "N1-datum-6107.35"], edit(
        "N1-grund-6107.35", lambda r: r["bound"][0].update(before_sha256=hashlib.sha256(b"another text").hexdigest())))
    control("a before-value that differs", "1718.10", ["F08-1718.10"], edit("F08-1718.10", lambda r: r["bound"][0].update(before="8.2")))
    control("a sentence hash off by one character", "1779.00", ["F02-1779.00"], edit(
        "F02-1779.00", lambda r: r.update(text_sha256=off_by_one(r["text_sha256"]))))

    def shorter_note(kept):
        def records(*args):
            held = copy.deepcopy(kept(*args))
            note = next(r for pid, r in held.items() if pid.endswith("/p4/s2.3/fn1"))
            note["text"] = note["text"].replace("6203.56, ", "")
            return held
        return records

    control("a position number removed from footnote 1", "6203.56", ["F06-6203.56", "F07-6203.56", "F20-6203.56"],
            replaced("_evidence_records", shorter_note))

    def added(body: dict) -> dict:
        """6500.50 beside the 25: its own text change is another one («und» taken out)."""
        new = copy.deepcopy(row(body, "N1-grund-6107.35"))
        own = row(body, "F15-6500.50")
        new |= {"row_id": "N1-grund-6500.50", "target": ["6500.50"], "changes": own["changes"], "bound": own["bound"],
                "bridges": [{"kind": "g", "position": "6500.50"}]}
        body["rows"].append(new)
        return body

    control("a position added to the 25", "6500.50", ["N1-grund-6500.50"], approvals(added))

    def with_a_no(body: dict) -> dict:
        builder = build_approvals.Builder()
        builder.answers["F06"] = "nein"  # his answers with one «ja» turned, built by the same script
        return builder.body()

    control("a «nein» in the answers", "6203.56", ["F06-6203.56"], approvals(with_a_no))
    for q in ("F09", "F10", "F11"):
        control(f"{q} void", "1718.10", ["F09-1718.10", "F10-1718.10", "F11-1718.10"], edit(
            f"{q}-1718.10", lambda r: r.update(text_sha256=off_by_one(r["text_sha256"]))))

    def another_file(kind: str, edition: str):
        def files(kept):
            class Files(kept):
                def document(self, k, e):
                    found = super().document(k, e)
                    return (off_by_one(found[0]), found[1]) if (k, e) == (kind, edition) else found
            return Files
        return replaced("_EvidenceFiles", files)

    for position, question, kind, edition in (
        ("6299.61", "N2", "amendment_pdf", "2026-07-01"), ("6299.61", "N2", "full_list_pdf", "2026-07-01"),
        ("6299.61", "N2", "full_list_xlsx", "2026-07-01"), ("6206.55", "N3", "full_list_pdf", "2026-01-01"),
        ("6206.55", "N3", "full_list_xlsx", "2026-01-01"),
    ):
        gone = [f"{question}-{part}-{position}" for part in ("grund", "datum", "hinweis")]
        control(f"another file behind a note of {question}: {kind} {edition}", position, gone, another_file(kind, edition))

    def empty_twice(kept):
        def rows(approved):
            read = kept(approved)
            def one(sha, position):
                held = dict(read(sha, position) or {})
                if position == "1777.00" and held.get("Kumulierbarkeit", ("", None))[1] == "":
                    held["Kumulierbarkeit"] = (held["Kumulierbarkeit"][0], None)  # the file holds no such cell
                return held or None
            return one
        return rows

    control("the empty cell missing from the workbook", "1777.00", ["F03-1777.00", "F19-1777.00", "text"], replaced("_evidence_rows", empty_twice))

    def not_absent(kept):
        class Files(kept):
            def lacks(self, sha, position):
                return False
        return Files

    control("the new position's number found in the January files", "1779.00", ["F01-1779.00", "F02-1779.00", "F19-1779.00", "new"],
            replaced("_EvidenceFiles", not_absent))
    control("a «nein» turned into a «ja» by hand", "1474.10", ["N6-1474.10", "F19-1474.10"], approvals(
        lambda body: row(body, "F05-1474.10").update(status="approved"), repin=False))
    control("a sentence beside a link without its approval", "1777.00", ["F03-1777.00", "F19-1777.00"],
            edit("F03-1777.00", lambda r: r.update(status="nicht zeigen")))
    control("the second file names a prepared position", "6203.56", ["F06-6203.56", "F07-6203.56", "F20-6203.56"],
            approvals(lambda body: body["targets"].append(["4700.00"])))
    return out


def main(target: Path) -> int:
    """Write the recording."""
    listed = CLIENT.get(f"/api/v1/comparisons/{COMPARISON}/questions")
    listed.raise_for_status()
    codes = [p["code"] for g in listed.json()["groups"] for p in g["positions"]]
    questions = [[c] for c in sorted(codes)] + PAIRS
    body = {"questions": listed.json(), "answers": {"+".join(q): ask(q) for q in questions}, "controls": controls()}
    target.write_text(json.dumps(body, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"answers": len(body["answers"]), "controls": len(body["controls"])}))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    raise SystemExit(main(Path(sys.argv[1])))
