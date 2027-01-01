"""Agent against simple search with the same number of passages.
Source: docs/evidence/2026-12-21-search-ways/scripts/equal_amount.py, which counts the stored runs of 21 and 24 December."""

from kit import Fig

M = "JetBrains Mono"
# Sentences found by the simple search with its first 10, 11 … 24 passages: December 21, then December 24.
A = [87, 93, 93, 99, 99, 102, 108, 111, 111] + [114] * 6
B = [129, 150, 150, 165, 165, 192, 198, 201, 201] + [204] * 5 + [210]
assert len(A) == len(B) == 15
# One panel each: left edge, date, simple search, all sentences to find, then the two agents: sentences found, median
# passages fetched, (fewest, most,) and what the simple search finds with as many passages as the agent took in each run.
P = (
    (40, "21 December 2026", A, 114, ("Claude Opus 5.5", 112, 17.5, 13, 22, 109), ("Qwen3-4B", 87, 13, 99)),
    (500, "24 December 2026", B, 210, ("Qwen3.5-9B", 153, 13.5, 11, 15, 177), ("Qwen3-4B", 129, 13, 165)),
)


def build():
    f = Fig(
        960,
        612,
        "The agent finds more mainly because it fetches more",
        "Sentences of the commentary found, by number of passages fetched. 21 December, of 114: simple search 87 with ten passages, 109 with as many as the agent in each run, agent with Claude 112. 24 December, of 210: simple search 129 with ten passages, 177 with as many as the agent, agent with Qwen3.5-9B 153.",
    )
    f.text(40, 60, f.t, 26, 600, "ink", ls=-0.4)
    f.text(
        40,
        87,
        "Sentences of the commentary found, by number of passages fetched. Six development questions, three runs each.",
        15,
        maxw=880,
    )
    for x, day, C, N, (nm, av, med, lo, hi, eq), (_, av2, med2, _) in P:
        L, R, t, b = x + 44, x + 410, 160, 392  # the plot: left, right, top, bottom
        sx = lambda p: L + (p - 10) * (R - L) / 14  # passages fetched, 10 to 24
        sy = lambda v: b - (v / N - 0.5) * (b - t) / 0.5  # sentences found, 50 to 100 %
        f.text(x, 132, day, 15, 600, "ink")
        for q in (50, 75, 100):
            y = sy(N * q / 100)
            f.line(f"M{L} {y:g}H{R}", "hair" if q != 50 else "line", 1)
            f.text(L - 8, y + 4.5, f"{q} %", 13, 400, "quiet", anchor="end")
        for p in (10, 15, 20, 24):
            f.text(sx(p), b + 20, str(p), 13, 400, "quiet", anchor="middle")
        f.text(R, b + 40, "passages fetched, of 31", 13, 400, "quiet", anchor="end")
        d = "M" + "L".join(f"{sx(10 + i):.1f} {sy(v):.1f}" for i, v in enumerate(C))
        f.line(d, "ink", 2)
        for i, v in enumerate(C):
            f.dot(sx(10 + i), sy(v), 2.4)
        y = sy(av)
        f.line(
            f"M{sx(lo):.1f} {y:.1f}H{sx(hi):.1f}M{sx(lo):.1f} {y - 4:.1f}V{y + 4:.1f}M{sx(hi):.1f} {y - 4:.1f}V{y + 4:.1f}",
            "mark",
            1.5,
        )
        f.dot(sx(med), y, 6, "mark")
        if N == 114:
            f.text(sx(med), y - 14, "Agent, Claude Opus 5.5", 13.5, 600, "ink", anchor="middle")
            f.text(sx(15.4), sy(97), "simple search", 13.5, 600, "ink")
        else:
            f.text(sx(hi) + 8, y + 5, "Agent, Qwen3.5-9B, local", 13.5, 600, "ink")
            f.text(sx(16.4), sy(188), "simple search", 13.5, 600, "ink")
        f.ring(sx(med2), sy(av2), 4.5, "text", 1.5)
        f.text(sx(med2) + 10, sy(av2) + 5, "Agent, Qwen3-4B, local", 13)
        r = 468
        f.line(f"M{x} {r - 22}H{x + 410 + (10 if x == 500 else 0)}", "line", 1)
        E = x + (420 if x == 500 else 410)
        for i, (s, v, w) in enumerate(
            (
                ("simple search, first ten passages", C[0], 400),
                ("simple search, as many as the agent", eq, 600),
                (f"agent, {nm}", av, 600),
            )
        ):
            f.text(x, r + i * 24, s, 14, w, "ink" if w == 600 else "text")
            f.text(E, r + i * 24, f"{v} of {N}", 14, w, "ink", M, "end")
    f.text(
        40,
        566,
        "Blue: median and range over the agent's 18 runs. At equal count the simple search beats Qwen3-4B, 99 to 87 and 165 to 129.",
        13,
        400,
        "quiet",
        maxw=880,
    )
    f.text(
        40,
        585,
        "Counted afterwards, with the results known. This agent only searches, it writes no text. Nothing follows for other questions.",
        13,
        400,
        "quiet",
        maxw=880,
    )
    return f
