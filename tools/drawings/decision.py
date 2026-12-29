"""The agent's decision: two stored runs of 20 December 2026, one that searched and one that did not.
Source: docs/evidence/2026-12-20-agent-live/stored/runs/V02.json and V04.json; limits: chapter 6, "Search loops and their limits"."""

from kit import Fig

M = "JetBrains Mono"
ASKED = ["4700.00 Auftragstaxe", "Reduktion 5 TP", "Runder Tisch", "fees for service", "Begründung"]
HELD = (2, 8, 10)  # places of statements 3, 9 and 11, held back


def build():
    f = Fig(
        960,
        650,
        "The model decides whether five passages are enough",
        "Two stored runs with the same model. In the run on 4700.00 and 1368.00 the model gets five passages, asks for a search in its own words, receives five more and writes 15 statements, of which 12 pass the checks. In the run on 1012.00 and 1745.00 it writes at once from the five passages, 3 statements, of which none passes. Code holds the limits: at most two searches, ten passages and three model calls per attempt.",
    )
    f.text(40, 60, f.t, 26, 600, "ink", ls=-0.4)
    f.text(40, 87, "Two stored runs with the same model. In one it searches again, in the other it writes at once.", 15)
    X = [40, 256, 484, 700]
    W = [196, 208, 196, 220]
    T = 136
    for x, w, t in zip(
        X,
        W,
        (
            ("Code", "code", "Sends", "question and 5 passages"),
            ("Model", "model", "Decides", "is something missing?"),
            ("Code", "code", "Searches", "by word and meaning"),
            ("Model", "model", "Writes", "statements with sources"),
        ),
    ):
        f.tile(x, T, w, 57, t[1], t[2], t[3], t[0])

    def stack(x, y, n, new=0):
        for i in range(n + new):
            f.line(f"M{x} {y + i * 9}H{x + 48}", "mark" if i >= n else "ink", 3)

    def row(r, codes, name, sec):
        f.line(f"M40 {r}H920", "line", 1)
        e = f.text(40, r + 28, codes, 14.5, 600, "ink", M)
        f.text(e + 12, r + 28, name, 13.5)
        f.text(920, r + 28, sec, 13, 400, "quiet", anchor="end")

    r = 222
    row(r, "4700.00 + 1368.00", "order fee and newborn screening", "62.6 s, two model calls")
    y = r + 66
    stack(40, y, 5)
    f.text(100, y + 22, "5 passages", 13.5)
    f.line(f"M178 {y + 18}H246", "ink", 1)
    f.text(256, y + 4, "Not enough. It asks for:", 14.5, 600, "ink")
    for i, s in enumerate(ASKED):
        f.text(256, y + 27 + i * 18, s, 13.2, 400, "ink", M)
    f.arrow(430, y + 45, 474, "mark")
    stack(484, y, 0, 5)
    f.text(544, y + 22, "5 new ones", 13.5)
    f.arrow(634, y + 18, 690, "mark")
    stack(700, y, 5, 5)
    f.text(760, y + 22, "now 10 passages", 13.5)
    for i in range(15):
        (f.ring if i in HELD else f.dot)(704 + i * 13.5, y + 107)
    f.text(700, y + 134, "15 statements, 12 pass the checks", 13.5)
    r = 446
    row(r, "1012.00 + 1745.00", "blood group serology", "25.3 s, one model call")
    y = r + 66
    stack(40, y, 5)
    f.text(100, y + 22, "5 passages", 13.5)
    f.line(f"M178 {y + 18}H246", "ink", 1)
    f.text(256, y + 4, "It does not search.", 14.5, 600, "ink")
    f.text(256, y + 27, "It writes from the five.", 13.5)
    f.arrow(430, y + 18, 690, "ink")
    f.text(484, y + 8, "no search", 13, 400, "quiet")
    for i in range(3):
        f.ring(704 + i * 13.5, y + 18)
    f.text(700, y + 45, "3 statements, none passes", 13.5)
    f.line("M40 578H920", "line", 1)
    f.text(
        40,
        605,
        "Code holds the limits: at most two searches, ten passages and three model calls per attempt. The last call has no search tool.",
        13,
        400,
        "text",
        maxw=880,
    )
    f.text(
        40,
        625,
        "Two single runs with Claude Opus 5.5, 20 December 2026. They show that both happen, not which is better.",
        13,
        400,
        "quiet",
        maxw=880,
    )
    return f
