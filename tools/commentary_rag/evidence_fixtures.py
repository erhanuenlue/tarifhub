"""The evidence answer's recorded fixtures, from the stored comparison (run by hand).

``console``: the mocked console journey (apps/tarifguard/e2e) shows answers the real API built
from the prepared comparison of January to July 2026: once with TEST approvals (ticks this script
sets on the blank sheet, never Erhan's: ``TEST_TICKS``), once with none, the two stale cases and
the pair whose 1368.00 has no brief. With the approvals in effect (both files, Erhan's) it shows the two
pairs (``real-*``), one position of each kind of the other 170 (``changed-*``) and the list of questions.
A recorded file is written again only where more than its answer IDs and times changed.
The answers are recorded through the route itself (TestClient), with every model port refused.

``block1``: the inputs the answer is built from, for the offline regression tests of the approved
block 1 (test_evidence_block1.py): the four positions' stored briefs, the July commentary's stored
passages, the page lines and the exact footnote calls on those pages, and the four positions' workbook
rows. All of it is the public BAG material of the development comparison.

``changed``: the inputs of all changed positions' answers, for the offline tests of the second approvals
file (test_all_changed_positions.py, test_short_answers.py): per position what the answer reads of its brief and of both
workbook rows, the July commentary's passages, the page lines its approvals name, and the words of every page of the
official files that a note or a statement speaks of. For the rules that only one position of this comparison needs it
holds as well every cell of the column Kumulierbarkeit of both workbooks that names a position (``lists``), and thirty
whole rows of the July list (``whole_rows``, ``chosen_rows``). A text that stands in more than one place is stored once.

    TARIFHUB_ANALYST_STORE_URL=sqlite:///... TARIFHUB_DB_URL=sqlite:///... \\
        python tools/commentary_rag/evidence_fixtures.py console|block1|changed
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import approval_sheet  # noqa: E402
import evidence_answer  # noqa: E402

OUT = HERE.parent.parent / "apps" / "tarifguard" / "tests" / "fixtures" / "evidence"
BLOCK1 = HERE / "evidence_block1.json"
CHANGED = HERE / "evidence_changed.json"
CHANGED_APPROVALS = HERE.parent.parent / "docs" / "evidence" / "2026-12-25-second-round-fixes" / "approvals.json"
_TICKED = re.compile(r"^- \[[xX]\] ", re.MULTILINE)
SELECTIONS = {
    "pair-a": ["1368.00", "4700.00"],
    "pair-b": ["1012.00", "1745.00"],
    "4700.00": ["4700.00"],
    "1368.00": ["1368.00"],
    "1012.00": ["1012.00"],
    "1745.00": ["1745.00"],
}
# TEST approvals for the mocked journey only: chosen to show every role once, not judged by anyone
TEST_TICKS = {
    "Z03": ("c-4700.00", "folge"),
    "Z05": ("e-4700.00-1", "inkrafttreten-taxpunkte"),  # the section bridge e, confirmed below
    "Z13": ("c-4700.00", "grund"),
    "Z17": ("a-1368.00", "vorgeschichte"),
    "Z25": ("b-1368.00", "inkrafttreten-taxpunkte"),
    "Z26": ("a-1012.00", "grund"),
    "Z27": ("b-1012.00", "inkrafttreten-text-bemerkungen"),
    "Z29": ("b-1745.00", "inkrafttreten-text-bemerkungen"),
    "Z33": (("a-1368.00", "a-4700.00"), "zusammenhang"),
    "Z36": (("a-1012.00", "a-1745.00"), "zusammenhang"),
}


def decided(sheet: str, ticks: Mapping[str, Iterable[str]]) -> str:
    """A copy of the sheet's text in which each named block holds these TEST ticks and no other
    (none: the block is open); every other block stays as it is. Nothing is written."""
    for row_id, boxes in ticks.items():
        sheet = re.sub(rf"^- \[[xX]\] (?={row_id}\.)", "- [ ] ", sheet, flags=re.MULTILINE)
        for box in boxes:
            line = f"- [ ] {row_id}.{box}:"
            if sheet.count(line) != 1:
                raise SystemExit(f"the sheet offers no box {row_id}.{box}")
            sheet = sheet.replace(line, f"- [x] {row_id}.{box}:")
    return sheet


# the six prepared questions with the approvals in effect, and one position of each kind of the other changed ones
REAL = SELECTIONS
KINDS = (
    "1779.00", "1777.00", "1474.10", "1653.00", "6203.56", "6204.56", "6206.56", "6279.56", "6299.61", "1718.10", "1374.00", "1749.00",
    "4707.10", "6107.35", "6500.50", "6500.53", "6500.56", "1013.00", "1762.00",
)
QUESTION_LIST = OUT.parent / "evidence-questions.json"


def test_approvals() -> dict:
    """The approvals the TEST ticks give, read back through the sheet's own reader. Z26 stands as Erhan decided
    on his second sheet (N8, 24 December 2026): as a description, with the notice under the reason."""
    state = json.loads(approval_sheet.STATE.read_text(encoding="utf-8"))
    sheet = _TICKED.sub("- [ ] ", approval_sheet.SHEET.read_text(encoding="utf-8"))  # blank first
    for row_id, (bridges, role) in TEST_TICKS.items():
        picked = (bridges,) if isinstance(bridges, str) else bridges
        confirmed = ["brueckensatz"] if any(b.startswith(("d-", "e-")) for b in picked) else []
        sheet = decided(sheet, {row_id: [*(f"bruecke.{b}" for b in picked), f"rolle.{role}", "satz", *confirmed]})
    approvals = approval_sheet.read(sheet, state)
    approved = [r["row_id"] for r in approvals["rows"] if r["status"] == "approved"]
    if sorted(approved) != sorted(TEST_TICKS):
        raise SystemExit(f"not every TEST tick approved its row: {approved}")
    label = f"TEST-{approvals['sheet']}"
    second = json.loads(CHANGED_APPROVALS.read_text(encoding="utf-8"))
    (instead,) = [r for r in second["rows"] if r.get("replaces") == "Z26"]
    rows = [{**(instead if r["row_id"] == "Z26" else r), "sheet": label} for r in approvals["rows"]]
    return {**approvals, "sheet": label, "rows": rows, "notices": [n for n in second["notices"] if n["target"] == instead["target"]]}


def _same(old: list[dict], new: list[dict]) -> bool:
    """Two recordings of one question that differ in nothing but the answer's ID and time."""
    plain = [[{**a, "answer_id": "", "created_at": ""} for a in answers] for answers in (old, new)]
    return json.dumps(plain[0]) == json.dumps(plain[1])


def _record(client, positions: list[str], key: str) -> list[dict]:
    first = client.post("/api/v1/evidence-answers", json={"comparison": key, "positions": positions})
    first.raise_for_status()
    answers = [first.json()]
    if answers[0]["search"]["state"] == "ausstehend":
        second = client.post(f"/api/v1/evidence-answers/{answers[0]['answer_id']}/search")
        second.raise_for_status()
        answers.append(second.json())
    return answers


def block1() -> int:
    """Record the block-1 regression inputs into ``BLOCK1``."""
    import analyst_api  # noqa: PLC0415 - the recording only
    import analyst_store  # noqa: PLC0415
    import evidence_cut  # noqa: PLC0415
    import product_index  # noqa: PLC0415

    key = approval_sheet.COMPARISON
    state = json.loads(approval_sheet.STATE.read_text(encoding="utf-8"))
    approved = analyst_api.DOCUMENTS.approve()
    url = analyst_store.url_from_environment()
    with analyst_store.Store(url) as store:
        comparison = store.comparison(key)
        analyst_api._refuse_locked(comparison, approved)
        briefs = {p: store.brief(key, p) for p in approval_sheet.SINGLES}
    revision = comparison["summary"]["index"]["revision"]
    index = product_index.ProductIndex.open(
        url,
        embedder=evidence_answer.NoModel(),
        count_passage_tokens=evidence_answer.NoModel(),
        count_query_tokens=evidence_answer.NoModel(),
        settings=None,
    )
    try:
        records = product_index.records(index, revision, lock=approved.lock)
    finally:
        index.close()
    named = {
        (s["document_sha256"], s["page"])
        for row in state["rows"]
        for s in [
            *row["segments"],
            *(
                seg
                for options in row["bridges"].values()
                for b in options
                for seg in [*(b.get("segments") or []), *(b.get("heading") or [])]
            ),
        ]
    }
    documents = {sha for sha, _ in named}
    records = {k: r for k, r in records.items() if r["document_sha256"] in documents}
    layout = evidence_cut.PdfLayout({sha: analyst_api.DOCUMENTS.verified(sha, approved)[0] for sha in documents})
    lines = {}
    markers = {}
    for sha, page in sorted(named):
        page_key = f"{sha}/{page}"
        lines[page_key] = [list(line.words) for line in layout.lines(sha, page)]
        words = (w for line in lines[page_key] for w in line)
        markers[page_key] = [(i, str(w)) for i, w in enumerate(words) if isinstance(w, evidence_cut.FootnoteMark)]
    rows = {}
    for position, brief in briefs.items():
        for anchor in brief["anchors"]:
            if anchor.get("claim") != "workbook":
                continue
            data, document = analyst_api.DOCUMENTS.verified(anchor["document_sha256"], approved)
            view = analyst_api.workbook_row(data, document, position)
            rows[f"{anchor['document_sha256']}/{position}"] = {c.column: [c.cell, c.raw] for c in view.cells}
    body = {
        "comparison_key": key,
        "from_edition": comparison["from_edition"],
        "to_edition": comparison["to_edition"],
        "index": comparison["summary"]["index"],
        "briefs": briefs,
        "records": dict(sorted(records.items())),
        "lines": lines,
        "markers": markers,
        "rows": rows,
    }
    BLOCK1.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"briefs": len(briefs), "records": len(records), "pages": len(lines), "rows": len(rows)}))
    return 0


_BRIEF_ITEM = ("bag_code", "status", "changes", "tax_point_steps", "text_changes", "checks", "designation")
_BRIEF_CHECK = ("source", "edition", "status", "stated", "page")
_BRIEF_ANCHOR = ("claim", "edition", "document_sha256", "kind", "page", "stated", "bag_url")
_BRIEF_CLAIMS = ("official_amendment", "list_pdf_from", "list_pdf_to", "workbook")
_PASSAGE = ("passage_id", "document_sha256", "edition", "page", "section", "section_title", "source_url", "text")


class _Texts:
    """Each longer text once: a value of the fixture names it by its place, ``{"text": 12}``."""

    def __init__(self) -> None:
        self.held: list[str] = []
        self._at: dict[str, int] = {}

    def put(self, value: object) -> object:
        """The value with every longer text replaced by its place."""
        if isinstance(value, dict):
            return {k: self.put(v) for k, v in value.items()}
        if isinstance(value, list | tuple):
            return [self.put(v) for v in value]
        if not isinstance(value, str) or len(value) < 40:
            return value
        if value not in self._at:
            self._at[value] = len(self.held)
            self.held.append(value)
        return {"text": self._at[value]}


def restored(body: dict) -> dict:
    """The recorded inputs with every text back in its places."""
    texts = body["texts"]

    def back(value: object) -> object:
        if isinstance(value, dict):
            return texts[value["text"]] if set(value) == {"text"} and isinstance(value["text"], int) else {k: back(v) for k, v in value.items()}
        return [back(v) for v in value] if isinstance(value, list) else value

    return {k: back(v) for k, v in body.items() if k != "texts"}


WHOLE_ROWS = 30


def chosen_rows(rows: Mapping[str, Mapping[str, tuple[str, str | None]]], beside: Iterable[str]) -> list[str]:
    """Thirty rows of a list by a fixed rule, none of ``beside``: grouped by which of the three columns of a new position
    are filled, from each group in turn the next of its positions, spread evenly over the group from its first to its last."""
    groups: dict[tuple, list[str]] = {}
    for position in sorted(set(rows) - set(beside)):
        filled = tuple(bool((rows[position].get(c) or ("", ""))[1]) for c in evidence_answer.forms.TOP_COLUMNS)
        groups.setdefault(filled, []).append(position)
    share = -(-WHOLE_ROWS // len(groups))
    spread = [list(dict.fromkeys(g[round(i * (len(g) - 1) / (share - 1))] for i in range(share))) for _, g in sorted(groups.items())]
    turns = [g[i] for i in range(share) for g in spread if i < len(g)]
    return sorted(turns[:WHOLE_ROWS])


def changed() -> int:
    """Record the inputs of every changed position's answer into ``CHANGED``."""
    import analyst_api  # noqa: PLC0415 - the recording only
    import analyst_store  # noqa: PLC0415
    import evidence_cut  # noqa: PLC0415

    key = approval_sheet.COMPARISON
    granted = json.loads(CHANGED_APPROVALS.read_text(encoding="utf-8"))
    inputs = analyst_api._evidence_inputs(key, ["1012.00"])
    approved = inputs["approved"]
    files, row = analyst_api._EvidenceFiles(approved), analyst_api._evidence_rows(approved)
    with analyst_store.Store(analyst_store.url_from_environment()) as store:
        briefs = store.briefs(key)
    entries = [*granted["rows"], *granted["notices"]]
    default = set(analyst_api._ROW_COLUMNS)
    spans = [s for e in entries for s in [*(e.get("segments") or []), *(
        s for b in e.get("bridges") or [] for s in [*(b.get("segments") or []), *(b.get("heading") or [])])]]
    (commentary,) = {s["document_sha256"] for s in spans}
    layout = evidence_cut.PdfLayout({commentary: analyst_api.DOCUMENTS.verified(commentary, approved)[0]})
    lines, markers = {}, {}
    for page in sorted({s["page"] for s in spans}):
        read = [list(line.words) for line in layout.lines(commentary, page)]
        lines[f"{commentary}/{page}"] = [[str(w) for w in line] for line in read]
        words = [w for line in read for w in line]
        markers[f"{commentary}/{page}"] = [
            (i, str(w)) for i, w in enumerate(words) if isinstance(w, evidence_cut.FootnoteMark | evidence_cut.RaisedSuffix)
        ]
    documents = {
        f"{kind}/{edition}": files.document(kind, edition)
        for kind in ("amendment_pdf", "full_list_pdf", "full_list_xlsx")
        for edition in (inputs["start"], inputs["end"])
    }
    named = [f for e in [*granted["notices"], granted["picker_note"]] for f in e.get("files") or []]
    named += [f for e in granted["forms"] for one in (e.get("files") or {}).values() for f in one]
    named += [f for r in granted["rows"] for f in (r.get("contents") or {}).get("lines") or []]
    pages = {f"{f['document_sha256']}/{f['page']}": files.words(f["document_sha256"], f["page"]) for f in named if "page" in f}
    workbooks = [documents[f"full_list_xlsx/{e}"][0] for e in (inputs["start"], inputs["end"])]
    new = [p for p, b in briefs.items() if b["item"]["status"] == "added"]
    earlier = [documents[f"{kind}/{inputs['start']}"][0] for kind in ("full_list_xlsx", "full_list_pdf")]
    for sha in workbooks:
        row(sha, "4700.00")  # reads the whole sheet once
    in_code = {sha: {p: r for p, r in analyst_api._EVIDENCE_SHEETS[sha].items() if evidence_answer.POSITION_NUMBER.fullmatch(p)} for sha in workbooks}
    number = re.compile(r"\d{4}\.\d")
    texts = _Texts()
    body = {
        "comparison_key": key,
        "from_edition": inputs["start"],
        "to_edition": inputs["end"],
        "briefs": texts.put({
            p: {
                "item": {k: b["item"][k] for k in _BRIEF_ITEM} | {"checks": [{k: c[k] for k in _BRIEF_CHECK} for c in b["item"]["checks"]]},
                "anchors": [{k: a.get(k) for k in _BRIEF_ANCHOR} for a in b["anchors"] if a["claim"] in _BRIEF_CLAIMS],
                "records": b["records"],
            }
            for p, b in briefs.items()
        }),
        "rows": texts.put({
            f"{sha}/{p}": held if held is None or p in new else {c: v for c, v in held.items() if c in default}
            for p in [*briefs, granted["picker_note"]["target"][0]] for sha in workbooks for held in [row(sha, p)]
        }),
        "lists": texts.put({
            f"{sha}/{p}": list(cell) for sha in workbooks for p, r in sorted(in_code[sha].items())
            for cell in [r.get("Kumulierbarkeit") or ("", "")] if number.search(cell[1] or "")
        }),
        "whole_rows": texts.put({p: in_code[workbooks[1]][p] for p in chosen_rows(in_code[workbooks[1]], briefs)}),
        "records": texts.put({
            pid: {k: r[k] for k in _PASSAGE} for pid, r in inputs["records"].items() if r["document_sha256"] == commentary
        }),
        "lines": lines,
        "markers": markers,
        "documents": documents,
        "pages": pages,
        "lacks": {f"{sha}/{p}": files.lacks(sha, p) for p in new for sha in earlier},
        "texts": texts.held,
    }
    CHANGED.write_text(_by_entry(body), encoding="utf-8")
    print(json.dumps({"briefs": len(briefs), "rows": len(body["rows"]), "pages": len(pages), "texts": len(texts.held), "bytes": CHANGED.stat().st_size}))
    return 0


def _by_entry(body: dict) -> str:
    """The file's text with one line per entry, so that a diff shows which one changed."""
    def one(value: object) -> str:
        return json.dumps(value, ensure_ascii=False)

    parts = []
    for name, value in body.items():
        if isinstance(value, dict):
            parts.append(f' "{name}": {{\n' + ",\n".join(f"  {one(k)}: {one(v)}" for k, v in value.items()) + "\n }")
        elif isinstance(value, list):
            parts.append(f' "{name}": [\n' + ",\n".join(f"  {one(v)}" for v in value) + "\n ]")
        else:
            parts.append(f' "{name}": {one(value)}')
    return "{\n" + ",\n".join(parts) + "\n}\n"


def console() -> int:
    """Record every console fixture into ``OUT``."""
    from fastapi.testclient import TestClient  # noqa: PLC0415 - the recording only

    import analyst_api  # noqa: PLC0415
    import analyst_store  # noqa: PLC0415

    OUT.mkdir(parents=True, exist_ok=True)
    key = approval_sheet.COMPARISON
    client = TestClient(analyst_api.app)
    with tempfile.TemporaryDirectory() as tmp:
        granted = Path(tmp) / "test-approvals.json"
        granted.write_text(json.dumps(test_approvals(), ensure_ascii=False), encoding="utf-8")
        empty = Path(tmp) / "empty.json"
        empty.write_text(
            json.dumps({"schema": evidence_answer.APPROVALS_SCHEMA, "comparison_key": key, "rows": []}),
            encoding="utf-8",
        )
        recorded: dict[str, list[dict]] = {}
        for variant, path in (("test", granted), ("empty", empty)):
            os.environ["TARIFHUB_EVIDENCE_APPROVALS"] = str(path)
            for name, positions in SELECTIONS.items():
                recorded[f"{variant}-{name}"] = _record(client, positions, key)
        os.environ["TARIFHUB_EVIDENCE_APPROVALS"] = str(granted)
        original_comparison, original_brief = analyst_store.Store.comparison, analyst_store.Store.brief

        def earlier_index(self, wanted):
            found = original_comparison(self, wanted)
            index = {**found["summary"]["index"], "schema": "analyst_index_v2"}
            return {**found, "summary": {**found["summary"], "index": index}}

        def earlier_brief(self, wanted, code):
            payload = original_brief(self, wanted, code)
            if code == "1368.00":
                payload = {**payload, "reason": {**payload["reason"], "brief_version": 4}}
            return payload

        analyst_store.Store.comparison = earlier_index
        recorded["stale-comparison"] = _record(client, SELECTIONS["pair-a"], key)
        analyst_store.Store.comparison = original_comparison
        analyst_store.Store.brief = earlier_brief
        recorded["stale-position"] = _record(client, SELECTIONS["pair-a"], key)

        def no_brief(self, wanted, code):
            return None if code == "1368.00" else original_brief(self, wanted, code)

        analyst_store.Store.brief = no_brief
        recorded["missing-position"] = _record(client, SELECTIONS["pair-a"], key)
        analyst_store.Store.brief = original_brief
    del os.environ["TARIFHUB_EVIDENCE_APPROVALS"]  # from here on the approvals in effect
    for name, positions in REAL.items():
        recorded[f"real-{name}"] = _record(client, positions, key)
    for position in KINDS:
        recorded[f"changed-{position}"] = _record(client, [position], key)
    written = []
    for name, answers in recorded.items():
        path = OUT / f"{name}.json"
        if path.is_file():
            old = json.loads(path.read_text(encoding="utf-8"))
            if _same(old, answers):
                continue
            if len(old) == len(answers):  # the diff shows what changed, not a new ID and time
                answers = [{**a, "answer_id": o["answer_id"], "created_at": o["created_at"]} for a, o in zip(answers, old, strict=True)]
        path.write_text(json.dumps(answers, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        written.append(name)
    listed = client.get(f"/api/v1/comparisons/{key}/questions")
    listed.raise_for_status()
    QUESTION_LIST.write_text(json.dumps(listed.json(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"recorded": {name: [a["revision"] for a in answers] for name, answers in recorded.items()}, "written": written}))
    return 0


if __name__ == "__main__":
    COMMANDS = {"console": console, "block1": block1, "changed": changed}
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(COMMANDS[sys.argv[1]]())
