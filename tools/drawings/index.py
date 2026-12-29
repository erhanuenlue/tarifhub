"""From the PDF to the vector, with the data model. One real passage, one real row per table.
Source: notebooks/ai-pipeline/gespeichert/schritt-02 to schritt-05.json (run of 28 December 2026, main 40690cf0)."""

from kit import Fig, width

JAN = [4, 5, 3]
JUL = [5, 8, 4, 6, 5, 3]
ME = 23  # passages per page; p6/s2.5/5 is the 23rd of July
assert sum(JAN) == 12 and sum(JUL) == 31
RANKS = (6, 8, 5)  # word, meaning, joined, of 31 (schritt-05.json)
EN = dict(
    title="Every passage keeps its place and becomes 1,024 numbers",
    sub="Two BAG commentaries of 2026 made searchable, followed with one real passage.",
    desc="Code reads two PDFs and cuts them into 43 passages, each with page and section. A search model turns each passage into 1,024 numbers. The index is searched by word and by meaning. Below, one real row of each table: document, passage, embedding, revision. Tariff values lie in a file of their own and are looked up by position number, never by similarity.",
    tiles=[
        ("Parsing, code", "Document", "2 PDFs, 13 pages"),
        ("Chunking, code", "Passages", "43, cut at sections and sentences"),
        ("Embedding, search model", "Vectors", "numbers, no text"),
        ("Vector index, BM25, code", "Index", "two ways to search"),
    ],
    jan="January",
    jul="July",
    loc="page 6, section 2.5, 141 tokens",
    more="… 1,024 in all",
    ways=("by word", "by meaning", "both joined"),
    rank=lambda n: f"{n} of 31",
    waynote=("Place of this passage", "for the question on", "4700.00 and 1368.00."),
    stored="What is stored, one real row each",
    about=("one commentary", "a piece of text and its place", "its vector", "one fixed state"),
    numbers="1024 numbers",
    text_="Basierend auf dem …",
    values="A tariff value is looked up by its number, never by similarity",
    vabout=("what changed", "a frozen tariff value", "when and from what"),
    own=("From the official Excel", "list, in a file of its", "own. This store is", "inherited base."),
    same="same number",
    foot=(
        "Filled is code. Filled and dashed is the search model: it computes numbers and writes no text. 43 passages, 42 vectors, because one passage",
        "reads the same in both editions. Eight more tables hold pages, jobs, model calls and links. Import of 28 December 2026.",
    ),
)
DE = dict(
    title="Jede Passage behält ihren Ort und wird zu 1024 Zahlen",
    sub="Zwei Kommentare des BAG von 2026, durchsuchbar gemacht. Gezeigt an einer echten Passage.",
    desc="Code liest zwei PDF und schneidet sie in 43 Passagen, jede mit Seite und Abschnitt. Ein Suchmodell macht aus jeder Passage 1024 Zahlen. Der Index wird nach Wörtern und nach Sinn durchsucht. Darunter eine echte Zeile je Tabelle: document, passage, embedding, revision. Tarifwerte liegen in einer eigenen Datei und werden über die Nummer der Position nachgeschlagen, nie über Ähnlichkeit.",
    tiles=[
        ("Parsing, Code", "PDF", "2 Dateien, 13 Seiten"),
        ("Chunking, Code", "Passagen", "43, an Abschnitten geschnitten"),
        ("Embedding, Suchmodell", "Vektoren", "Zahlen, kein Text"),
        ("Vektorindex, BM25, Code", "Index", "zwei Arten zu suchen"),
    ],
    jan="Januar",
    jul="Juli",
    loc="Seite 6, Abschnitt 2.5, 141 Tokens",
    more="… 1024 im Ganzen",
    ways=("nach Wörtern", "nach Sinn", "verbunden"),
    rank=lambda n: f"{n} von 31",
    waynote=("Platz dieser Passage", "für die Frage zu", "4700.00 und 1368.00."),
    stored="Was gespeichert wird, je eine echte Zeile",
    about=("ein Kommentar", "ein Stück Text mit Ort", "sein Vektor", "ein fester Stand"),
    numbers="1024 Zahlen",
    text_="Basierend auf dem …",
    values="Ein Tarifwert wird über seine Nummer nachgeschlagen, nie über Ähnlichkeit",
    vabout=("was sich geändert hat", "ein fester Tarifwert", "wann und woraus"),
    own=("Aus der amtlichen", "Excel-Liste, in einer", "eigenen Datei. Dieser", "Speicher ist über-", "nommene Basis."),
    same="gleiche Nummer",
    foot=(
        "Gefüllt ist Code. Gefüllt und gestrichelt ist das Suchmodell: Es rechnet Zahlen und schreibt keinen Text. 43 Passagen, 42 Vektoren,",
        "weil eine Passage in beiden Fassungen gleich lautet. Acht weitere Tabellen fehlen hier. Lauf vom 28. Dezember 2026.",
    ),
)
QUOTE = [
    "«Basierend auf dem per 1. Juli 2025 in Kraft",
    "getretenen plausibilisierten Tarif von 59.4 TP",
    "für die Position 1368.00 sowie dem",
    "ursprünglichen Tarif von 21.6 TP für 4700.00,",
    "wird die gesamte Vergütung für das",
    "Neugeborenen-Screening Schweiz",
    "beibehalten, …»",
]
NUM = ["0.0058", "0.0029", "-0.0273", "-0.0103", "0.0481"]
M = "JetBrains Mono"


def build(L):
    f = Fig(960, 884, L["title"], L["desc"])
    f.text(40, 60, L["title"], 26, 600, "ink", ls=-0.4, maxw=880)
    f.text(40, 87, L["sub"], 15)
    X = [40, 212, 546, 740]
    W = [150, 314, 172, 180]
    T = 136
    for (term, name, det), x, w, k in zip(L["tiles"], X, W, ("code", "code", "search", "code")):
        f.tile(x, T, w, 57, k, name, det, term)
    # the two documents, one short line per passage
    top = 246

    def doc(x, pages, me=None):
        y, n, at = top, 0, None
        for k in pages:
            for _ in range(k):
                n += 1
                on = n == me
                f.line(f"M{x} {y:g}H{x + 48}", "mark" if on else "line", 3 if on else 1.5)
                if on:
                    at = y
                y += 5.4
            y += 4.6
        return at

    f.text(40, 226, L["jan"], 13, 400, "quiet")
    f.text(116, 226, L["jul"], 13, 400, "quiet")
    doc(40, JAN)
    y = doc(116, JUL, ME)
    # the passage
    q0 = 236
    q1 = q0 + len(QUOTE) * 20 + 18
    f.line(f"M212 {q0 - 14}V{q1}", "mark", 1.5)
    f.line(f"M170 {y:g}C194 {y:g} 188 {(q0 + q1) / 2:g} 212 {(q0 + q1) / 2:g}", "mark", 1)
    f.text(226, q0 - 4, L["loc"], 13.5, 400, "quiet")
    for i, s in enumerate(QUOTE):
        f.text(226, q0 + 20 + i * 20, s, 14, 400, "ink", maxw=308)
    # its numbers
    for i, s in enumerate(NUM):
        s2 = s.replace("-", "−")
        f.text(546 + (0 if s2[0] == "−" else 8.7), q0 - 4 + i * 21, s2, 14.5, 400, "ink", M)
    f.text(546, q0 + 5 * 21, L["more"], 13.5, 400, "quiet")
    # its places
    for i, (s, n) in enumerate(zip(L["ways"], RANKS)):
        yy = q0 - 4 + i * 42
        f.text(740, yy, s, 14, 600 if i == 2 else 400, "ink")
        f.text(920, yy, L["rank"](n), 13.5, 400, "ink", M, "end")
        for k in range(1, 32):
            on = k == n
            xx = 741 + (k - 1) * 5.93
            f.line(f"M{xx:.1f} {yy + 9}V{yy + (20 if on else 18)}", "mark" if on else "line", 3 if on else 1.5)
    for i, s in enumerate(L["waynote"]):
        f.text(740, q0 + 126 + i * 18, s, 13, 400, "quiet")
    # what is stored
    r = 446
    f.line(f"M40 {r}H920", "line", 1)
    f.text(40, r + 28, L["stored"], 15, 600, "ink")
    f.text(920, r + 28, "store.db", 13.5, 400, "quiet", M, "end")

    def table(x, y, name, about, rows, where=None):
        e = f.text(x, y, name, 14.5, 600, "ink", M)
        if where:
            f.text(e + 10, y, where, 13, 400, "quiet", M)
        f.text(x, y + 19, about, 13.5)
        for i, row in enumerate(rows):
            cx = x
            for s, c in row:
                cx = f.text(cx, y + 45 + i * 20, s, 13.2, 400, c, M) + 7.9

    a = L["about"]
    H = r + 62
    table(
        40,
        H,
        "document",
        a[0],
        [
            [("document_sha256", "quiet")],
            [("fe1856df…", "ink")],
            [("edition", "quiet"), ("2026-07-01", "ink")],
            [("page_count", "quiet"), ("8", "ink")],
        ],
    )
    table(
        212,
        H,
        "passage",
        a[1],
        [
            [("document_sha256", "quiet"), ("fe1856df…", "ink")],
            [
                ("page", "quiet"),
                ("6", "ink"),
                ("section", "quiet"),
                ("2.5", "ink"),
                ("tokens", "quiet"),
                ("141", "ink"),
            ],
            [("text", "quiet"), (L["text_"], "ink")],
            [("indexed_sha256", "quiet"), ("e9b02f4b…", "ink")],
        ],
    )
    table(
        546,
        H,
        "embedding",
        a[2],
        [
            [("vector", "quiet"), (L["numbers"], "ink")],
            [("model", "quiet")],
            [("multilingual-e5-large", "ink")],
            [("indexed_sha256", "quiet")],
            [("e9b02f4b…", "ink")],
        ],
    )
    table(
        740,
        H,
        "revision",
        a[3],
        [
            [("revision_id", "quiet"), ("1", "ink")],
            [("created_at", "quiet"), ("2026-12-28", "ink")],
            [("settings_sha256", "quiet")],
            [("696faf1e…", "ink")],
        ],
    )

    def link(x1, x2, y, l, rr):
        f.line(f"M{x1:g} {y:g}H{x2:g}", "ink", 1)
        f.text(x1 + 1, y - 5, l, 13, 400, "quiet")
        f.text(x2 - 1, y - 5, rr, 13, 400, "quiet", anchor="end")

    m = lambda s: width(s, 13.2, 400, M)
    link(40 + m("document_sha256") + 6, 206, H + 40.5, "1", "n")
    link(212 + m("indexed_sha256 e9b02f4b…") + 8, 540, H + 100.5, "n", "1")
    # tariff values
    v = 668
    f.line(f"M40 {v}H920", "line", 1)
    f.text(40, v + 28, L["values"], 15, 600, "ink")
    f.text(920, v + 28, "al.db", 13.5, 400, "quiet", M, "end")
    for i, s in enumerate(L["own"]):
        f.text(40, v + 62 + i * 19, s, 13, 400, "text", maxw=158)
    b = L["vabout"]
    V = v + 62
    table(
        212,
        V,
        "position_brief",
        b[0],
        [[("code", "quiet"), ("1368.00", "ink")], [("status", "quiet"), ("changed", "ink")]],
        "store.db",
    )
    table(
        546,
        V,
        "tariff",
        b[1],
        [[("tariff_code", "quiet"), ("1368", "ink")], [("tax_points", "quiet"), ("64.4000", "ink")]],
    )
    table(
        740,
        V,
        "audit_log",
        b[2],
        [[("event_type", "quiet"), ("freeze", "ink")], [("record_hash", "quiet"), ("3a30f1eb…", "ink")]],
    )
    e = 212 + m("code 1368.00") + 8
    f.line(f"M{e:g} {V + 40.5}H540", "ink", 1)
    f.text((e + 540) / 2, V + 35.5, L["same"], 13, 400, "quiet", anchor="middle")
    for i, s in enumerate(L["foot"]):
        f.text(40, 836 + i * 19, s, 13, 400, "quiet", maxw=880)
    return f
