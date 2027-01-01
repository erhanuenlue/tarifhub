"""What a finished drawing shows, read back from its marks. Standard library only.

A point is read through the ticks beside it, a box through the legend, a curve through the marks at its two ends.
evidence.py compares the result with the evidence files: a mark in the wrong place is a fault even when every figure is right.
"""

import re
import xml.etree.ElementTree as ET
from math import dist


def parts(svg):
    """Every element with its place: a circle by its centre, a text or a box by its corner, a line by the numbers of its path."""
    corner = {"circle": ("cx", "cy"), "text": ("x", "y"), "rect": ("x", "y")}
    out = []
    for el in ET.fromstring(f"<g>{svg}</g>"):
        place = re.findall(r"-?[\d.]+", el.get("d")) if el.tag == "path" else map(el.get, corner[el.tag])
        out.append((el.tag, el.attrib, [float(n) for n in place], el.text or ""))
    return out


def scale(ticks):
    """From a place on an axis to its value, by the first and the last tick; the ticks between must stand on the same scale."""
    (v0, p0), (v1, p1) = min(ticks.items()), max(ticks.items())
    value = lambda p: v0 + (p - p0) * (v1 - v0) / (p1 - p0)
    if any(abs(value(p) - v) > 0.01 for v, p in ticks.items()):
        raise ValueError(f"the ticks {sorted(ticks)} do not stand on one scale")
    return value


def plots(svg, wholes):
    """agent-equal-passages, one plot after the other: (passages fetched, sentences found) of the line, of its dots and of both agents."""
    every, out = parts(svg), []
    starts = [i - 1 for i, (*_, words) in enumerate(every) if words == "50 %"]
    for whole, start, end in zip(wholes, starts, [*starts[1:], None]):
        plot = every[start:end]
        up = {int(words[:-2]): plot[i - 1][2][1] for i, (*_, words) in enumerate(plot) if re.fullmatch(r"\d+ %", words)}
        across = {int(words): at[0] for *_, at, words in plot if words.isdigit()}
        share, read = scale(up), scale(across)
        point = lambda x, y: (round(read(x), 1), round(share(y) * whole / 100, 1))
        texts = [(at, words) for tag, _, at, words in plot if tag == "text"]
        shown = {}
        for tag, a, at, _ in plot:
            if tag == "path" and a["stroke-width"] == "2":
                shown["line"] = [point(*p) for p in zip(at[::2], at[1::2])]
            elif tag == "path" and a["class"] == "s-mark":
                shown["range"] = [point(at[0], at[1]), point(at[2], at[1])]
            elif tag == "circle" and a["r"] == "2.4":
                shown.setdefault("dots", []).append(point(*at))
            elif tag == "circle":
                shown[min(texts, key=lambda t, at=at: dist(t[0], at))[1]] = point(*at)
        out.append(shown)
    return out


def statements(svg):
    """released-statements: the legend as {word: figure}, then each row as {positions: the word of the legend for every mark}."""
    every, lines = parts(svg), {}
    for tag, a, (x, y), _ in (p for p in every if p[0] == "rect"):
        lines.setdefault(int(y), []).append((x, a["class"]))
    texts = [(at, words) for tag, _, at, words in every if tag == "text"]
    top, *rows = sorted(lines)
    legend, words_of = {}, {}
    marks = sorted(lines[top])
    for (x, kind), (end, _) in zip(marks, [*marks[1:], (float("inf"), "")]):
        figure, word = [words for at, words in sorted(texts) if x < at[0] < end and 0 < at[1] - top < 22]
        legend[word], words_of[kind] = figure, word
    name = lambda y: next(words for at, words in texts if at[0] == 40 and 0 < at[1] - y < 12)
    return legend, {name(y): [words_of[kind] for _, kind in sorted(lines[y])] for y in rows}


def judged(svg):
    """judge-models: the two limits, then per row its name, kappa against the author and against the second person, the later passes,
    and of its boxes how many are filled. The second limit is the share of the boxes left of its line, in a row of twenty."""
    every = parts(svg)
    value = scale({int(w): at[0] for tag, a, at, w in every if tag == "text" and w in ("0", "1")})
    kappa = lambda x: round(value(x), 2)
    axes = [at for tag, a, at, _ in every if tag == "path" and a["class"] == "s-line" and "H560" in a["d"]]
    lines = [at for tag, _, at, _ in every if tag == "path" and at[1] == 190]
    rows, share = [], None
    for _, y, _ in axes:
        at_row = lambda tag, kind="", y=y: [
            at[0] for t, a, at, _ in every if t == tag and a["class"].startswith(kind) and abs(at[1] - y) < 8
        ]
        name = next(w for t, _, at, w in every if t == "text" and at == [40, y + 1])
        later = [kappa(at[0]) for t, a, at, _ in every if t == "path" and at[1:] == [y - 10, y + 10]]
        author, second = ([kappa(x) for x in at_row("circle", kind)] for kind in ("f-ink", "f-ground"))
        boxes = at_row("rect")
        rows.append((name, author, second, later, len(at_row("rect", "f-ink")), len(boxes)))
        share = share or sum(x < lines[1][0] for x in boxes) / len(boxes)
    return dict(limits=(kappa(lines[0][0]), share), rows=rows)


def cited(svg):
    """ai-pipeline and schritte: the passages picked first, those of the search, the statements held back, and what each one cites."""
    every = parts(svg)
    lines = [(a["class"], at) for tag, a, at, _ in every if tag == "path" and "C" not in a["d"]]
    column = lambda left, right: [(kind, at[1]) for kind, at in lines if (at[0], at[2]) == (left, right)]
    left, right = column(84, 132), column(430, 474)
    spots = [(a["class"], at[1]) for tag, a, at, _ in every if tag == "circle" and at[0] == 592]
    near = lambda y, places: min(range(len(places)), key=lambda i: abs(places[i][1] - y)) + 1
    curves = {}
    for tag, a, at, _ in every:
        if tag == "path" and at[0] == 480 and "C" in a["d"]:
            curves.setdefault(near(at[-1], spots), []).append(near(at[1], right))
    kind = lambda places, name: [i for i, (c, _) in enumerate(places, 1) if c == name]
    return dict(
        passages=(len(left), len(right)),
        first=(kind(left, "s-ink"), kind(right, "s-ink")),
        new=kind(right, "s-mark"),
        passed=[near(at[1], spots) for tag, _, at, _ in every if tag == "circle" and at[0] == 751],
        held=kind(spots, "f-ground s-ink"),
        cites={k: sorted(v) for k, v in sorted(curves.items())},
    )


def followed(svg):
    """pdf-to-vector and datenmodell: of how many passages the marked one is which, in the two documents and in the three rankings."""
    rows = {}
    for tag, a, at, _ in parts(svg):
        if tag == "path" and a["stroke-width"] in ("1.5", "3") and a["class"] in ("s-line", "s-mark"):
            rows.setdefault(at[0] if "H" in a["d"] else -at[1], []).append(a["class"] == "s-mark")
    return [(len(row), [i for i, on in enumerate(row, 1) if on]) for row in rows.values() if len(row) > 1]
