"""Judge models: agreement with two people, and planted errors accepted.
Sources: docs/evidence/2026-12-11-z4-primary-run.md (sections 1 to 3), docs/evidence/2026-12-26-second-rating/README.md,
and for the row below the line results.json of the re-measurement (docs/evidence/2026-12-28-judge-remeasure/)."""

from kit import Fig

M = "JetBrains Mono"
ROWS = (
    ("astra", "gpt-6.2-astra", 0.69, 0.36, 2, 20),
    ("carbon", "gemini-4-carbon", 0.41, 0.30, 0, 17),
    ("jev", "jev-1.14.0", 0.26, None, 4, 20),
    ("luna", "gpt-6-luna", 0.13, None, 4, 20),
)
# Pass 1, 2 and 3: kappa against the author, planted errors accepted (yes or partly) and out of how many. None draws a question mark: never land one.
AGAIN = dict(mid="gpt-6.3-astra", day="28 December 2026", kappa=(0.83, 0.69, 0.69), let=(1, 2, 1), of=(20, 20, 20))
# Same file, author_nein: of five further answers rated `nein` by the author, `nein` from gpt-6.2-astra 0 times and from gpt-6.3-astra 0, 0 and 0 times.
MISSED = "Neither measure shows this: of five further answers that the author rated wrong, neither version of astra called one wrong."


def said(v, form="{}"):
    return "?" if v is None else form.format(v)


def build(again=AGAIN, second=True):
    """second=False draws the picture with the author's ratings alone: no ring, no second value, no word about a second person."""
    k3 = [said(v, "{:.2f}") for v in again["kappa"]]
    let3 = [said(v) for v in again["let"]]
    day = said(again["day"])
    f = Fig(
        960,
        638,
        "One of four judge models agrees closely enough with the author",
        "Agreement on 20 answers, Cohen's kappa, required at least 0.6. Against the author: astra 0.69, carbon 0.41, jev 0.26, luna 0.13. "
        + ("Against a second person: astra 0.36, carbon 0.30. " if second else "")
        + "Planted errors accepted at least partly, allowed at most 20 percent: astra 2 of 20, carbon 0 of 17, jev 4 of 20, luna 4 of 20. "
        f"Measured later, on {day}, with the same answers: {again['mid']}, kappa {k3[0]}, {k3[1]} and {k3[2]} in three passes, planted errors accepted {let3[0]}, {let3[1]} and {let3[2]} times. "
        + MISSED,
    )
    f.text(40, 60, f.t, 26, 600, "ink", ls=-0.4, maxw=880)
    f.text(
        40,
        87,
        "Measured against a second person, even that one misses the limit."
        if second
        else "Four models rated the same 20 answers as the author.",
        15,
    )
    f.text(40, 134, "Agreement on 20 answers", 15, 600, "ink")
    f.text(40, 154, "Cohen's kappa: 0 is chance, 1 is the same every time", 13.5)
    f.text(620, 134, "Planted errors let through", 15, 600, "ink")
    f.text(620, 154, "one error each, judged partly right", 13.5, maxw=300)
    x0, x1 = 170, 560
    sx = lambda v: x0 + v * (x1 - x0)
    y0, dy = 226, 56
    ya = y0 + 4 * dy + 14
    for v in (0, 1):
        f.line(f"M{sx(v):g} {y0 - 5}V{ya + 5}", "line", 1)
        f.text(sx(v), ya + 22, str(v), 13, 400, "quiet", anchor="middle")
    f.line(f"M{sx(0.6):.1f} 190V{ya + 22}", "ink", 1.25)
    f.text(sx(0.6), 183, "required: 0.6", 13, 600, "ink", anchor="middle")
    lx = 620 + 4 * 12.6 - 1.3
    f.line(f"M{lx:.1f} 190V{ya + 22}", "ink", 1.25)
    f.text(lx, 183, "allowed: 20 %", 13, 600, "ink", anchor="middle")

    def boxes(y, k, v):
        for j in range(v):
            xx = 620 + j * 12.6
            if k is not None and j < k:
                f.rect(xx, y - 7, 10, 14, "ink", 2)
            else:
                f.add(
                    f'<rect class="f-ground s-line" x="{xx + 0.5:g}" y="{y - 6.5:g}" width="9" height="13" rx="1.6" stroke-width="1"/>'
                )
        f.text(882, y + 5, f"{said(k)}/{v}", 13.5, 400, "ink", M)

    for i, (n, mid, a, b, k, v) in enumerate(ROWS):
        y = y0 + i * dy
        f.text(40, y + 1, n, 14.5, 600, "ink")
        f.text(40, y + 18, mid, 13, 400, "quiet", M)
        f.line(f"M{x0} {y}H{x1}", "line", 1)
        if second and b is not None:
            f.line(f"M{sx(b):.1f} {y}H{sx(a):.1f}", "ink", 1.5)
            f.ring(sx(b), y, 5.5, "ink", 1.5)
            f.text(sx(b), y - 13, f"{b:.2f}", 14, 600 if i == 0 else 400, "ink", anchor="middle")
        f.dot(sx(a), y, 6)
        f.text(sx(a), y - 13, f"{a:.2f}", 14, 600 if i == 0 else 400, "ink", anchor="middle")
        boxes(y, k, v)
    f.line(f"M40 {y0 + 3 * dy + 33}H920", "line", 1)
    f.text(40, ya + 1, "measured later", 14.5, 600, "ink")
    f.text(40, ya + 18, again["mid"], 13, 400, "quiet", M)
    f.line(f"M{x0} {ya}H{x1}", "line", 1)
    for v in again["kappa"][1:]:
        if v is not None:
            f.line(f"M{sx(max(v, 0)):.1f} {ya - 10}V{ya + 10}", "ink", 1.25)
    first = again["kappa"][0]
    if first is None:
        f.text(sx(0.3), ya - 9, "?", 14, 400, "ink", anchor="middle")
    else:  # a negative kappa stands at 0 and shows its number; beside the line of the limit the number steps aside
        x = sx(max(first, 0))
        near = abs(x - sx(0.6)) < 22
        f.dot(x, ya, 6)
        f.text(
            sx(0.6) + (6 if first >= 0.6 else -6) if near else x,
            ya - 14,
            k3[0],
            14,
            400,
            "ink",
            anchor=("start" if first >= 0.6 else "end") if near else "middle",
        )
    boxes(ya, again["let"][0], again["of"][0])
    y = ya + 52
    f.dot(46, y - 5, 6)
    xe = f.text(60, y, "against the author", 13.5)
    if second:
        f.ring(196, y - 5, 5.5, "ink", 1.5)
        xe = f.text(210, y, "against a second person with tariff experience (astra and carbon only)", 13.5)
    f.line(f"M{xe + 22:.1f} {y - 13}V{y + 3}", "ink", 1.25)
    f.text(xe + 31, y, "passes 2 and 3", 13.5)
    one, two = (
        ("The two people agree on 14 of 20, kappa 0.45. No judge called a planted", "error fully right. ")
        if second
        else ("No judge called a planted error fully right.", "")
    )
    f.text(
        40,
        y + 36,
        "20 answers to 20 frozen questions. The author builds the system. " + one,
        13,
        400,
        "quiet",
        maxw=880,
    )
    f.text(
        40,
        y + 55,
        two
        + "carbon gave no verdict on three. jev asked for a review of one more, counted as well it is 5/20. "
        + ("11 and 26" if second else "11")
        + " December 2026.",
        13,
        400,
        "quiet",
        maxw=880,
    )
    f.text(
        40,
        y + 74,
        f"{again['mid']} judged them on {day}, with the four values known. Three passes: {', '.join(k3)}, errors let through: {', '.join(let3)}.",
        13,
        400,
        "quiet",
        maxw=880,
    )
    f.text(40, y + 97, MISSED, 13.5, 400, "ink", maxw=880)
    return f
