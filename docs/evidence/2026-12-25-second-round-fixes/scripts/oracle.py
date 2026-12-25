"""Hold every recorded answer against the official files and Erhan's answers of all sheets, with the standard library alone.

    python3 <this file> <answers.json> <controls.json> <store.db> [--write <results.json>]

It is the oracle of session 47 by import, and it keeps its rule: nothing of the product is imported, and a difference is
reported, never smoothed out. What sheet 48b changes it learns from erwartet-48b.json, which was made outside this repository
from his answers, and from the spans of the sheet's own file: which cards come, under which heading, with which words, and
which quote goes. It never takes a row from an answer or from the new approvals file; it holds that file to what it learnt.
A new sentence belongs to the change, and is linked the way, that the approved date of its own section is at that position.

New checks beside the earlier ones: the quotes of a role stand in the order of the commentary, the count of the sheet is the
number of quotes shown, and no sentence he refused on this sheet is quoted at a position he refused it for.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("oracle_session_47", FOLDER.parent / "2026-12-25-short-answers" / "scripts" / "oracle.py")
before = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = before
SPEC.loader.exec_module(before)
old = before.old


def __getattr__(name: str) -> object:
    """The texts of session 47's oracle, which its spoils ask for by name."""
    return getattr(before, name)


def load(name: str) -> dict:
    return json.loads((FOLDER / name).read_text(encoding="utf-8"))


def squeezed(text: str) -> str:
    return re.sub(r"[\s-]", "", text)


class Oracle(before.Oracle):
    """The files and approvals up to session 47, and what sheet 48b adds and takes away."""

    def __init__(self, store: Path) -> None:
        super().__init__(store)
        self.round, asked = load("erwartet-48b.json"), load("fragen-48b.json")
        self.now = {q["id"]: q for q in asked["questions"]}
        self.gone, self.come = {}, {}
        for position, wanted in self.round["positions"].items():
            rows = super().approved([position])
            quoted = {squeezed("".join(self.sentence(r))): r for r in rows}
            self.gone[position] = {quoted[squeezed(t)]["row_id"] for t in wanted["removed"]}
            self.come[position] = [self.learnt(position, card, rows, quoted) for card in wanted["added"]]
        self.held_to_the_file()

    def learnt(self, position: str, card: dict, rows: list[dict], quoted: dict[str, dict]) -> dict:
        """One expected card as a row: its spans from the sheet, or from the quote it takes the place of."""
        (q,) = card["questions"]
        segments = []
        for text in card["sentences"]:
            own = quoted.get(squeezed(text)) if text in self.round["positions"][position]["removed"] else None
            segments += own["segments"] if own else self.now[q]["segmente"]
        (date,) = [r for r in rows if r["role"] == "inkrafttreten" and r["segments"][0]["section"] == segments[0]["section"]]
        parts = [self.passages[(s["document_sha256"], s["passage_id"])]["text"][s["start"] : s["end"]] for s in segments]
        if [squeezed(p) for p in parts] != [squeezed(t) for t in card["sentences"]] or position not in self.now[q]["positionen"]:
            raise SystemExit(f"{q} at {position}: the store does not hold the sentences of erwartet-48b.json")
        return {"row_id": f"{q}-{position}", "sheet": self.round["sheet"], "question": q, "target": [position], "role": card["role"], "status": "approved",
                "changes": date["changes"], "bridges": date["bridges"], "segments": segments, "text_sha256": old.sha(" ".join(parts)), "texts": card["sentences"]}

    def approved(self, target: list[str]) -> list[dict]:
        """The rows up to session 47 without the ones replaced, and the learnt ones."""
        (position, *more) = target
        if more or not hasattr(self, "come"):
            return super().approved(target)
        return [r for r in super().approved(target) if r["row_id"] not in self.gone.get(position, ())] + self.come.get(position, [])

    def held_to_the_file(self) -> None:
        """The approvals in effect hold exactly the learnt rows, and a refusal at every other position he answered with «nein»."""
        same = ("row_id", "question", "target", "role", "changes", "text_sha256")
        spans = lambda r: [[s[k] for k in ("passage_id", "start", "end", "sha256")] for s in r["segments"]]  # noqa: E731
        mine = [r for r in load("approvals.json")["rows"] if r["sheet"] == self.round["sheet"]]
        shown = sorted(([r[k] for k in same] + [spans(r), [b["kind"] for b in r["bridges"]]] for r in mine if r["status"] == "approved"), key=str)
        learnt = sorted(([r[k] for k in same] + [spans(r), [b["kind"] for b in r["bridges"]]] for rows in self.come.values() for r in rows), key=str)
        refused = {(r["question"], *r["target"]) for r in mine if r["status"] == "nicht zeigen"}
        no = {(q, p) for q, a in self.round["answers"].items() if a == "nein" for p in self.now[q]["positionen"]}
        if shown != learnt or refused != no or len(mine) != len(learnt) + len(no):
            raise SystemExit("the approvals of sheet 48b are not what erwartet-48b.json and his answers say")


class Checked(before.Checked):
    """One answer against the oracle, sheet 48b included."""

    def run(self) -> Checked:
        """As before, then the order of the quotes, the count of the sheet and the refusals."""
        super().run()
        for block in self.answer["positions"]:
            self.second_round(block)
        return self

    def second_round(self, block: dict) -> None:
        """What sheet 48b asks of the block of one position."""
        o, position = self.o, block["position"]
        cards = [e for e in block["elements"] if e["kind"] == "commentary"]
        place = lambda c: [(s["page"], "/fn" in s["passage_id"], s["passage_id"], s["start"]) for s in c["segments"]]  # noqa: E731
        for role in {c["role"] for c in cards} - {"grund"}:  # the reasons of a changed value begin with its own step
            own = [place(c) for c in cards if c["role"] == role and not c.get("list_text")]
            self.expect(f"{role}: the order of the commentary", sorted(own), own)
        counts = block["check"]["counts"] or {"shown": 0, "void": 0}
        self.expect("the count of the quotes shown", (len(o.approved([position])), 0), (counts["shown"], counts["void"]))
        said = squeezed(json.dumps(block, ensure_ascii=False))
        for q, answer in o.round["answers"].items():
            if answer == "nein" and position in o.now[q]["positionen"]:
                self.expect(f"{q}, which he refused, is quoted nowhere", False, squeezed(o.now[q]["satz"][0]) in said)

    def wording(self, name: str, row: dict, parts: list[str], card: dict) -> None:
        """A new quote is word for word the one of erwartet-48b.json; the others as before."""
        if row.get("sheet") != self.o.round["sheet"]:
            return super().wording(name, row, parts, card)
        self.expect(f"{name}: wording", " ".join(row["texts"]), card["text"])


def main(argv: list[str]) -> int:
    """The run of session 47 with this oracle, its result kept without the list of every statement."""
    before.Oracle, before.Checked = Oracle, Checked
    with tempfile.TemporaryDirectory() as tmp:
        whole = Path(tmp) / "results.json"
        code = before.main([*argv[:3], "--write", str(whole)])
        body = json.loads(whole.read_text(encoding="utf-8"))
    if "--write" in argv:
        body["statements"]["listed"] = sum(len(v) for v in body.pop("positions").values())
        Path(argv[argv.index("--write") + 1]).write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return code


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
