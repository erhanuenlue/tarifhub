"""The controls of sessions 46 and 47 on the file in effect, and those of sheet 48b.

    python <this file> <controls.json>

The answers themselves are recorded by session 47's ask_all.py, used as it is. Its controls are asked here through the same
functions. Three of them spoil or name the row F09, which Q16 replaced: they are asked with the row in its place. New are a
word of each new sentence, the footnote behind Q16, a row turned to «nein», and a number taken from footnote 1. Each control
changes one thing in memory and names the rows that must be gone. Run it from the repository root with the commentary venv,
TARIFHUB_ANALYST_STORE_URL and TARIFHUB_DB_URL set; no model is loaded and nothing is written but the named file.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

EARLIER = Path(__file__).resolve().parents[2] / "2026-12-25-short-answers" / "scripts"
SPEC = importlib.util.spec_from_file_location("ask_all_session_47", EARLIER / "ask_all.py")
session_47 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(session_47)
first, ask, approvals, replaced, row = (getattr(session_47.earlier, n) for n in ("controls", "ask", "approvals", "replaced", "row"))


def spoil(row_id: str, **change: object):
    """The file with one row changed."""
    return approvals(lambda body: row(body, row_id).update(change))


def reworded(ending: str, old: str, new: str):
    """One word of the stored passage reads otherwise."""
    def records(kept):
        def read(*args):
            held = copy.deepcopy(kept(*args))
            (passage,) = [r for pid, r in held.items() if pid.endswith(ending) and r["edition"] == "2026-07-01"]
            if old not in passage["text"]:
                raise SystemExit(f"the control finds no «{old}»")
            passage["text"] = passage["text"].replace(old, new)
            return held
        return read
    return replaced("_evidence_records", records)


def controls() -> list[dict]:
    """The earlier ones, F09 told by the row in its place, then the new ones."""
    three = ["Q16-1718.10", "F10-1718.10", "F11-1718.10"]
    kept = [c for c in first() if c["control"] != "F09 void"]
    for c in kept:
        c["must_be_gone"] = [three[0] if r == "F09-1718.10" else r for r in c["must_be_gone"]]
    both = ["Q1-6500.56", "Q2-6500.56"]
    new = [
        ("Q16 void", "1718.10", three, spoil(three[0], text_sha256="0" * 64)),
        ("another word in footnote 3", "1718.10", three, reworded("/p5/s2.4/fn3", "Basisjahr", "Vergleichsjahr")),
        ("another word in the sentence of Q1", "6500.56", both[:1], reworded("/p4/s2.3/1", "auf Wunsch", "auf Antrag")),
        ("another word in the sentence of Q2", "6500.56", both[1:], reworded("/p4/s2.3/2", "präzisiert", "gelockert")),
        ("another word in the sentence of Q13", "4707.10", ["Q13-4707.10"], reworded("/p5/s2.4/3", "monitorisiert", "geschätzt")),
        ("a «nein» on Q2", "6500.56", both[1:], spoil(both[1], status="nicht zeigen")),
        ("6500.56 taken from footnote 1", "6500.56", both, reworded("/p4/s2.3/fn1", "6500.56", "6500.57")),
    ]
    for name, position, gone, context in new:
        with context:
            kept.append({"control": name, "position": position, "must_be_gone": gone, "after": ask([position])})
    return kept


def main(target: Path) -> int:
    """Write the recording."""
    body = {"controls": controls(), "form_controls": session_47.form_controls()}
    target.write_text(json.dumps(body, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: len(v) for k, v in body.items()}))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    raise SystemExit(main(Path(sys.argv[1])))
