"""The 20 fresh cases of the evidence page: drawn with a fixed seed from the earlier statements that recount.py counts, drawn again
until at least five of them have a line «findet der Code … nicht». Prints each statement with its lines. No model call.

    scripts/analyst python docs/evidence/2026-12-26-position-link/scripts/draw.py
"""

from __future__ import annotations

import json
import random

import recount

SEED, SIZE, SILENT = 20261226, 20, 5


def earlier() -> list[tuple[tuple[str, ...], str, tuple[str, ...]]]:
    """The statements in the order recount.py reads them, each wording once."""
    found: dict[tuple, None] = {}
    for file in sorted(recount.EVIDENCE.rglob("*.json")):
        if file.relative_to(recount.EVIDENCE).parts[0].startswith(recount.EARLIER):
            for positions, cited, text in recount.claims(json.loads(file.read_text(encoding="utf-8"))):
                found.setdefault((tuple(positions), text, tuple(cited)))
    return list(found)


def main() -> None:
    rows, pick, draws = earlier(), random.Random(SEED), 0
    while True:
        draws += 1
        chosen = [rows[i] for i in pick.sample(range(len(rows)), SIZE)]
        lines = [recount.position_link.links(cited, [recount.POSITIONS[p] for p in positions], recount.RECORDS) for positions, _, cited in chosen]
        if sum(any(line["kind"] == "none" for line in own) for own in lines) >= SILENT:
            break
    print(f"{len(rows)} statements, seed {SEED}, draw {draws}")
    for n, ((positions, text, cited), own) in enumerate(zip(chosen, lines, strict=True), start=1):
        print(f"\n{n}. {' and '.join(positions)}, cites {', '.join(cited)}\n   {text}")
        print("\n".join(f"   {line['kind']}: {line['text']}" for line in own))


if __name__ == "__main__":
    main()
