"""The whole pipeline, drawn from one real run. EN: run V02 of 20 December 2026
(docs/evidence/2026-12-20-agent-live/stored/runs/V02.json). DE: the notebook's run of 28 December 2026
(notebooks/ai-pipeline/gespeichert/schritt-06 to schritt-09.json)."""

from kit import Fig

M = "JetBrains Mono"
PAGES = [(3, 5), (4, 8), (5, 4), (6, 6), (7, 5), (8, 3)]  # passages per page, 31 in all
NAMES = [
    "p3/s1/1",
    "p3/s2.1/1",
    "p3/s2.1/2",
    "p3/s2.1/3",
    "p3/s2.2/1",
    "p4/s2.2/1",
    "p4/s2.3/1",
    "p4/s2.3/2",
    "p4/s2.3/fn1",
    "p4/s2.4/1",
    "p4/s2.4/2",
    "p4/s2.4/fn2",
    "p4/s2.4/3",
    "p5/s2.4/1",
    "p5/s2.4/2",
    "p5/s2.4/3",
    "p5/s2.4/fn3",
    "p6/s2.5/1",
    "p6/s2.5/2",
    "p6/s2.5/3",
    "p6/s2.5/4",
    "p6/s2.5/fn4",
    "p6/s2.5/5",
    "p7/s2.5/1",
    "p7/s2.6/1",
    "p7/s3.1/1",
    "p7/s3.1/2",
    "p7/s3.1/3",
    "p8/s3.1/1",
    "p8/s4.1/1",
    "p8/s4.2/1",
]
FIRST = [16, 19, 20, 23, 24]
V02 = dict(
    added=[10, 11, 13, 15, 21],
    cites={
        1: [23],
        2: [23],
        4: [24],
        5: [10, 20],
        6: [11, 21],
        7: [15],
        8: [13],
        10: [20],
        12: [21],
        13: [23],
        14: [23, 24],
        15: [24],
    },
    n=15,
)
NB = dict(
    added=[10, 11, 13, 14, 15],
    cites={1: [23], 2: [23], 3: [10], 4: [10, 20], 6: [15], 7: [13], 9: [19], 11: [20], 16: [24], 17: [24]},
    n=17,
)
assert sum(n for _, n in PAGES) == 31 == len(NAMES) and len(V02["cites"]) == 12 and len(NB["cites"]) == 10
EN = dict(
    title="A model searches and writes, code builds the answer",
    sub="What changed on 1 July 2026 for tariff positions 4700.00 and 1368.00? Drawn from a stored run.",
    desc="One stored run of 20 December 2026 on tariff positions 4700.00 and 1368.00. Code picks 5 of the 31 passages of the commentary. The model finds them not enough, searches by word and meaning in its own words and gets 5 more. It writes 15 statements, each tied to passages. Code and two judge models let 12 pass and hold 3 back. The answer does not use this draft: code takes the official values and quotes sentences that a person approved.",
    cols=[
        ("Code", "First passages", "5 of 31"),
        ("Tool use, model", "Agent", "by word and meaning, 5 more"),
        ("Generation, model", "Draft", "15 statements"),
        ("Code, LLM judges", "Checks", "12 of 15 pass"),
        ("Code", "Answer", "official wording"),
    ],
    page="p. {}",
    enough="Five are not enough.",
    asks="It asks in its own words:",
    words=["4700.00 Auftragstaxe", "Reduktion 5 TP", "Runder Tisch", "fees for service", "Begründung"],
    held={3: "no usable verdict", 9: "judges disagree", 11: "reason unclear"},
    val=[("4700.00", ["order fee"], "21.6", "16.6"), ("1368.00", ["newborn screening"], "59.4", "64.4")],
    unit=["points, official table"],
    quote=["«Diese Änderung", "tritt per 1. Juli", "2026 in Kraft.»"],
    src=["page 7, approved", "by a person"],
    kept="kept as a draft",
    way="The answer takes its own way: same commentary, no language model.",
    foot=[
        "Each short line is one passage of the commentary, each curve into the draft a citation. Statements held back are stored without theirs.",
        "Left of the vertical line: one run with Claude Opus 5.5 on 20 December 2026, 62.6 s. Right of it: the answer as code builds it since then.",
    ],
)
DE = dict(
    title="Ein Modell sucht und schreibt, Code baut die Antwort",
    sub="Zehn Schritte vom PDF zur Antwort. Unten die Schritte 6 bis 9, gezeichnet aus dem Lauf dieses Notebooks.",
    desc="Die zehn Schritte und wer in jedem arbeitet: Code in 1, 2 und 9, das Suchmodell in 3 und mit Code in 4, 5 und 10, ein Sprachmodell mit Code in 6, ein Sprachmodell in 7, Code und zwei andere Modelle in 8. Darunter der Lauf vom 28. Dezember 2026: Code wählt 5 von 31 Passagen, das Modell sucht einmal weiter und bekommt 5 neue, schreibt 17 Aussagen, 10 bestehen die Prüfungen, 7 werden zurückgehalten. Die Antwort verwendet den Entwurf nicht.",
    steps=[
        ("PDF", "code"),
        ("Passagen", "code"),
        ("Vektoren", "search"),
        ("Index", "search"),
        ("Suche", "search"),
        ("Agent", "model"),
        ("Entwurf", "model"),
        ("Prüfung", "model"),
        ("Antwort", "code"),
        ("Messung", "search"),
    ],
    cols=[
        ("", "Startpassagen", "5 von 31, von Code"),
        ("", "6 Agent", "sucht nach Wort und Sinn, 5 neue"),
        ("", "7 Entwurf", "17 Aussagen"),
        ("", "8 Prüfung", "10 von 17 frei"),
        ("", "9 Antwort", "amtlicher Wortlaut"),
    ],
    page="S. {}",
    enough="Fünf genügen ihm nicht.",
    asks="Seine Suchwörter:",
    words=[
        "Auftragstaxe 4700.00",
        "Reduktion 5 TP",
        "Runder Tisch",
        "Begründung",
        "fees for service",
        "Zentralisierung",
    ],
    held={
        5: "teilweise belegt",
        8: "kein Ergebnis",
        10: "nicht bestätigt",
        12: "teilweise belegt",
        13: "nicht bestätigt",
        14: "nicht bestätigt",
        15: "Position unklar",
    },
    val=[("4700.00", ["Auftragstaxe"], "21.6", "16.6"), ("1368.00", ["Neugeborenen-", "Screening"], "59.4", "64.4")],
    unit=["Taxpunkte aus der", "amtlichen Liste"],
    quote=["«Diese Änderung", "tritt per 1. Juli", "2026 in Kraft.»"],
    src=["Seite 7, vom Autor", "freigegeben"],
    kept="bleibt ein Entwurf",
    way="Die Antwort nimmt einen eigenen Weg: gleicher Kommentar, kein Sprachmodell.",
    foot=[
        "Gefüllt ist Code, gestrichelt ein Sprachmodell. Beides zusammen: Code mit dem Suchmodell, es rechnet Zahlen und schreibt keinen Text.",
        "In den Schritten 6 und 8 arbeitet auch Code. In Schritt 4 liest ein kleines lokales Sprachmodell mit, die Antwort nutzt das nicht.",
        "Jeder kurze Strich ist eine Passage. Eine Kurve zeigt, welche das Modell als Beleg nennt. Lauf vom 28. Dezember 2026 mit Claude Opus 5.5.",
    ],
)


def build(L, D):
    st = L.get("steps")
    o = 72 if st else 0
    f = Fig(960, 676 + o + (19 if st else 0), L["title"], L["desc"])
    f.text(40, 60, L["title"], 26, 600, "ink", ls=-0.4, maxw=880)
    f.text(40, 87, L["sub"], 15, maxw=880)
    X = [40, 208, 492, 632, 782]
    W = [148, 264, 122, 128, 138]
    T = 136
    if st:
        for i, (n, k) in enumerate(st):
            x = 40 + i * 88.6
            f.text(x, T - 10, str(i + 1), 13, 400, "quiet")
            w = 82.6
            if k != "model":
                f.rect(x, T, w, 36, "fill", 8)
            if k != "code":
                f.add(
                    f'<rect class="f-{"fill" if k == "search" else "ground"} s-text" x="{x + 0.6:g}" y="{T + 0.6:g}" width="{w - 1.2:g}" height="34.8" rx="7.4" stroke-width="1.2" stroke-dasharray="4 3.5"/>'
                )
            f.text(x + 9, T + 23, n, 14, 600, "ink", maxw=w - 12)
        f.line(f"M40 {T + 58}H920", "line", 1)
        for x, w, (term, name, det) in zip(X, W, L["cols"]):
            f.text(x, T + 90, name, 15.5, 600, "ink")
            f.text(x, T + 110, det, 13.5, maxw=w + 8)
    else:
        for x, w, (term, name, det), k in zip(X, W, L["cols"], ("code", "model", "model", "model", "code")):
            f.tile(x, T, w, 57, k, name, det, term)
    f.line(f"M770 {T - 20 if not st else T + 76}V{540 + o}", "line", 1)
    Y0, P, G = 226 + o, 9, 6
    y = {}
    yy = Y0
    n = 0
    for pg, k in PAGES:
        f.text(40, yy + 4.5, L["page"].format(pg), 13, 400, "quiet")
        for _ in range(k):
            n += 1
            y[n] = yy
            yy += P
        yy += G
    A, B = 84, 132
    C, E = 430, 474
    add = D["added"]
    for i in range(1, 32):
        f.line(f"M{A} {y[i]}H{B}", "ink" if i in FIRST else "line", 3 if i in FIRST else 1.5)
        f.line(
            f"M{C} {y[i]}H{E}", "ink" if i in FIRST else "mark" if i in add else "line", 3 if i in FIRST + add else 1.5
        )
    for i in FIRST:
        f.line(f"M{B + 6} {y[i]}H{C - 6}", "ink", 1)
    f.text(208, Y0 + 8, L["enough"], 14.5, 600, "ink")
    f.text(208, Y0 + 28, L["asks"], 13.5)
    qw = L["words"]
    ls = 18 if len(qw) < 6 else 16
    for k, s in enumerate(qw):
        f.text(208, Y0 + 51 + k * ls, s, 13.2, 400, "ink", M)
    bx, by0, by1 = 376, Y0 + 40, Y0 + 40 + len(qw) * ls - 2
    f.line(f"M{bx} {by0}V{by1}", "mark", 1.5)
    for k, i in enumerate(add):
        s = by0 + (k + 0.5) * (by1 - by0) / 5
        f.line(f"M{bx} {s:g}C{bx + 28} {s:g} {C - 32} {y[i]} {C - 6} {y[i]}", "mark", 1)
    S0, S1, N = Y0, yy - G - P, D["n"]
    sy = {k: S0 + (k - 1) * (S1 - S0) / (N - 1) for k in range(1, N + 1)}
    Z = 592
    for k, src in D["cites"].items():
        for i in src:
            f.line(
                f"M{E + 6} {y[i]}C{E + 62} {y[i]} {Z - 60} {sy[k]:.1f} {Z - 5} {sy[k]:.1f}",
                "ink" if i in FIRST else "mark",
                1,
            )
    for k in range(1, N + 1):
        Yk = sy[k]
        if k in L["held"]:
            f.ring(Z, Yk)
            f.line(f"M632 {Yk:.1f}H643M643 {Yk - 4:.1f}V{Yk + 4:.1f}", "ink", 1.25)
            f.text(650, Yk + 4.5, L["held"][k], 13, maxw=114)
        else:
            f.dot(Z, Yk)
            f.line(f"M632 {Yk:.1f}H748", "ink", 1)
            f.dot(751, Yk)
        f.text(613, Yk + 4.6, str(k), 13, 400, "quiet", M, "middle")
    assert set(L["held"]) | set(D["cites"]) == set(range(1, N + 1))
    x = 782
    yv = Y0 + 8
    for pos, name, a, b in L["val"]:
        f.text(x, yv, pos, 13.5, 600, "ink", M)
        for s in name:
            yv += 18
            f.text(x, yv, s, 13.5, maxw=138)
        yv += 24
        e = f.text(x, yv, a, 17, 600, "ink", M)
        f.arrow(e + 7, yv - 6, e + 25)
        f.text(e + 33, yv, b, 17, 600, "ink", M)
        yv += 32
    yv -= 10
    for s in L["unit"]:
        f.text(x, yv, s, 13, 400, "quiet", maxw=140)
        yv += 17
    yv += 18
    for s in L["quote"]:
        f.text(x, yv, s, 14, 400, "ink")
        yv += 19
    yv += 2
    for s in L["src"]:
        f.text(x, yv, s, 13, 400, "quiet", maxw=140)
        yv += 17
    yb = 582 + o
    top = yv - 4
    f.line(
        f"M108 {yy + 2}V{yb - 10}Q108 {yb} 118 {yb}H841Q851 {yb} 851 {yb - 10}V{top}M847.5 {top + 3.5}L851 {top}L854.5 {top + 3.5}",
        "ink",
        1.25,
    )
    f.text(208, yb - 10, L["way"], 13.5)
    f.text(752, 552 + o, L["kept"], 13, 400, "quiet", anchor="end")
    for i, s in enumerate(L["foot"]):
        f.text(40, 624 + o + i * 19, s, 13, 400, "quiet", maxw=880)
    return f
