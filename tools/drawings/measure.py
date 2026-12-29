"""The 71 released statements, one mark each, as the author judged them beside the official commentary on 19 December 2026.
Source: docs/evidence/2026-12-18-pair-b/label-sheet-erhan.md, counted in entry 14 of docs/evidence/human-ratings.md."""

from kit import Fig

# positions of the selection, topic, then statements: fully supported, partly, not supported
ROWS = [
    ("1474.10", "cytokines", 10, 0, 0),
    ("1012.00 + 1745.00", "blood group serology", 8, 0, 0),
    ("1653.00 + 1744.00", "blood group serology", 6, 0, 0),
    ("4700.00 + 1368.00", "order fee, newborn screening", 11, 11, 1),
    ("4707.10 + 4707.20", "surcharges", 1, 12, 2),
    ("6203.56", "genetic sequencing", 0, 8, 1),
]
assert [sum(r[i] for r in ROWS) for i in (2, 3, 4)] == [36, 31, 4]


def build():
    f = Fig(
        960,
        590,
        "All 71 statements passed the checks, 35 were not fully supported",
        "71 released statements, read against the original by the author on 19 December 2026. 36 were fully supported, 31 partly, 4 not. In three of six selections all 24 were fully supported, in the other three 12 of 47.",
    )
    f.text(40, 60, "All 71 statements passed the checks, 35 were not fully supported", 26, 600, "ink", ls=-0.4)
    f.text(
        40, 86, "Each mark is one statement a model wrote, read against the official commentary by the author.", 14.5
    )
    X, W, H, P = 270, 14, 22, 19.5

    def mark(x, y, kind):
        if kind == 0:
            return f.rect(x, y, W, H, "ink", 2)
        f.add(
            f'<rect class="f-{"half" if kind == 1 else "ground"} s-ink" x="{x + 0.6:g}" y="{y + 0.6:g}" width="{W - 1.2:g}" height="{H - 1.2:g}" rx="1.6" stroke-width="1.2"/>'
        )

    x = 40
    for kind, (s, n) in enumerate((("fully supported", 36), ("partly", 31), ("not supported", 4))):
        mark(x, 112, kind)
        e = f.text(x + 22, 128, str(n), 14, 600, "ink")
        x = f.text(e + 5, 128, s, 14) + 30

    def group(y, head, rows):
        f.line(f"M40 {y}H920", "line", 1)
        f.text(40, y + 26, head, 14.5, 600, "ink")
        for r, (pos, name, a, b, c) in enumerate(rows):
            yy = y + 48 + r * 42
            f.text(40, yy + 8, pos, 13, 600, "ink", "JetBrains Mono")
            f.text(40, yy + 24, name, 13)
            kinds = [0] * a + [1] * b + [2] * c
            for n, k in enumerate(kinds):
                mark(X + n * P, yy, k)
            f.text(X + len(kinds) * P + 8, yy + 16, f"{a} of {a + b + c}", 13, 400, "ink", "JetBrains Mono")
        return y + 48 + len(rows) * 42

    y = group(158, "Three selections: 24 of 24 fully supported", ROWS[:3])
    y2 = y + 8
    y = group(y2, "Three selections: 12 of 47 fully supported", ROWS[3:])
    for k, s in enumerate(("What was missing, in 33 of the 35:", "a clear tie to the position asked about.")):
        f.text(650, y2 + 48 + 42 + 26 + k * 19, s, 13.5, 600 if k == 0 else 400, "ink" if k == 0 else "text")
    f.text(
        40,
        y + 30,
        "Released statements only, so this gives no pass rate. One reader, who also builds the system. Positions used in development.",
        13,
        400,
        "quiet",
    )
    f.text(
        40,
        y + 48,
        "Verdicts of 19 December 2026. In a second reading of 32 of them, nine moved from partly to fully supported.",
        13,
        400,
        "quiet",
    )
    return f
