"""What each drawing may say: every figure and quotation in it, read again from the evidence. Standard library only.

A drawing keeps its figures beside its layout. Here the same figures come from the evidence files, and three things must hold:
1. the values that decide where something is drawn are those of the evidence (same);
2. every sentence with a figure stands in the drawing as the evidence gives it (says);
3. no figure is left over: a digit or a number word that no sentence of 2 explains is a fault (faults).
A claim without a figure ("none", "at once") is checked with claim().
So that no two figures change places, every figure is also bound to the words around it (follows), and what a point, a curve,
a box or a mark shows is read back from the drawing itself (marks, readback.py).
"""

import json
import re
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import readback

ROOT = Path(__file__).resolve().parents[2]
RUNS = "docs/evidence/2026-12-20-agent-live/stored/runs"
NOTEBOOK = "notebooks/ai-pipeline/gespeichert"
JUDGES = "docs/evidence/2026-12-11-z4-primary-run.md"
SECOND = "docs/evidence/2026-12-26-second-rating/README.md"
SHEET = "docs/evidence/2026-12-18-pair-b/label-sheet-erhan.md"
RATINGS = "docs/evidence/human-ratings.md"
EN = "zero one two three four five six seven eight nine ten eleven twelve".split()
DE = "null eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf".split()
WORDS = re.compile(r"\b(?:" + "|".join(EN[2:] + DE[2:]) + r"|both)\b", re.IGNORECASE)
MONTHS = {
    "en": "January February March April May June July August September October November December".split(),
    "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(),
}
TOPICS = {
    "en": {"4700.00": "order fee", "1368.00": "newborn screening"},
    "de": {"4700.00": "Auftragstaxe", "1368.00": "Neugeborenen- Screening"},
}
MODELS = {"claude-opus-5-5": "Claude Opus 5.5"}
SELECTIONS = {  # what the positions on the sheet of 19 December are about, in English
    "1474.10": "cytokines",
    "1012.00 + 1745.00": "blood group serology",
    "1653.00 + 1744.00": "blood group serology",
    "4700.00 + 1368.00": "order fee, newborn screening",
    "4707.10 + 4707.20": "surcharges",
    "6203.56": "genetic sequencing",
}


def text(path):
    return (ROOT / path).read_text(encoding="utf-8")


def load(path):
    return json.loads(text(path))


def step(number):
    return load(f"{NOTEBOOK}/schritt-{number}.json")


def day(moment, language="en"):
    d = date.fromisoformat(str(moment)[:10])
    return f"{d.day}{'.' if language == 'de' else ''} {MONTHS[language][d.month - 1]} {d.year}"


def table(path, *columns):
    """The rows of the first Markdown table of a page that has all these columns; of two columns with one name the first counts."""
    head, rows = None, []
    for line in text(path).splitlines():
        cells = (
            [c.strip().strip("*") for c in line.strip().strip("|").split("|")]
            if line.lstrip().startswith("|")
            else None
        )
        if head and not cells:
            break
        if head and not set("".join(cells)) <= set("-: "):
            rows.append(dict(reversed([*zip(head, cells)])))
        elif not head and cells and set(columns) <= set(cells):
            head = cells
    if not rows:
        raise SystemExit(f"{path}: no table with the columns {columns}")
    return rows


def once(pattern, where):
    """The numbers of the one place that has this form."""
    found = re.findall(pattern, where)
    if len(found) != 1:
        raise SystemExit(f"{len(found)} places instead of one for: {pattern}")
    return [int(n) for n in (found[0] if isinstance(found[0], tuple) else (found[0],))]


def texts(fig):
    """Every text of a drawing, in drawing order."""
    found = re.findall(r"<text[^>]*>(.*?)</text>", "\n".join(fig.b))
    return [t.replace("&lt;", "<").replace("&amp;", "&") for t in found]


class Evidence:
    def __init__(self):
        self.wrong, self.sentences, self.whole, self.groups, self.drawn = [], [], set(), [], []

    def same(self, what, drawn, read):
        if drawn != read:
            self.wrong.append(f"{what}: drawn {drawn}, evidence {read}")

    def claim(self, what, holds):
        if not holds:
            self.wrong.append(f"the evidence no longer carries: {what}")

    def says(self, *sentences):
        self.sentences += sentences  # must stand in the drawing

    def label(self, *labels):
        self.whole |= {str(label) for label in labels}  # a whole text element, such as a tick or a page

    def follows(self, *texts):
        self.groups.append([str(text) for text in texts])  # text elements drawn one after the other, in this order

    def marks(self, what, how, expected):
        """What a pattern finds in the drawing, or a function of readback.py reads from it."""
        self.drawn.append((what, how, expected))

    def misplaced(self, units):
        """The groups of follows() that these texts, in drawing order, do not hold."""
        lost = lambda group: not any(units[i : i + len(group)] == group for i in range(len(units)))
        return [group for group in self.groups if lost(group)]

    def faults(self, fig):
        svg, units = "\n".join(fig.b), texts(fig)
        said, out = [fig.t, fig.d, *units], list(self.wrong)
        for label in sorted(self.whole - set(units)):
            out.append(f"not in the drawing: {label!r}")
        out += [f"not drawn in this order: {' | '.join(group)!r}" for group in self.misplaced(units)]
        for what, how, expected in self.drawn:
            try:
                found = how(svg) if callable(how) else re.findall(how, svg)
            except (ArithmeticError, LookupError, StopIteration, ValueError) as broken:
                found = f"not to be read back ({broken!r})"
            if found != expected:
                out.append(f"{what}: drawn {found}, evidence {expected}")
        for sentence in self.sentences:
            if not any(sentence in unit for unit in said):
                out.append(f"not in the drawing: {sentence!r}")
        for unit in said:
            if unit in self.whole:
                continue
            rest = unit
            for sentence in sorted(self.sentences, key=len, reverse=True):
                rest = re.sub(r"(?<![\w.,])" + re.escape(sentence) + r"(?!\w|[.,]\d)", "·", rest)
            if re.search(r"\d", rest) or WORDS.search(rest):
                out.append(f"a figure without evidence: {rest!r}")
        return out


def passages(m, e, start, new, cited):
    """The 31 passages of the commentary of July 2026, those of the start, the new ones and the citations, by their place."""
    known = load("docs/evidence/2026-12-21-search-ways/passages.json")
    e.same("the passages of the commentary", sorted(f"2026-07-01/{n}" for n in m.NAMES), sorted(known))
    e.same("passages per page", m.PAGES, sorted(Counter(p["page"] for p in known.values()).items()))
    e.same(
        "their order by page",
        [int(re.match(r"p(\d+)", n)[1]) for n in m.NAMES],
        [page for page, n in m.PAGES for _ in range(n)],
    )
    place = {f"2026-07-01/{name}": i for i, name in enumerate(m.NAMES, 1)}
    at = lambda ids: sorted(place[i] for i in ids)
    e.same("the first passages", m.FIRST, at(start))
    return at(new), {k: at(ids) for k, ids in sorted(cited.items())}, len(known)


def facts_of_july():
    """What the answer built by code says about the two positions: names, values, the sentence on the date and its page."""
    answer = step("09")["daten"]["antwort"]
    parts = {p["position"]: p["elements"] for p in answer["positions"]}
    values = {
        pos: next((x["from_value"], x["to_value"]) for x in elements if x["kind"] == "value")
        for pos, elements in parts.items()
    }
    (dated,) = [x for x in parts["1368.00"] if x["kind"] == "commentary" and x["role"] == "inkrafttreten"]
    return values, dated["text"], dated["segments"][0]["page"]


def run(name):
    r = load(f"{RUNS}/{name}.json")
    v = r["verification"]
    number = lambda s: int(s["name"].removeprefix("Aussage "))
    searched = {p["passage_id"] for s in r["searches"] for p in s["record"]["returned"]}
    held = {number(s): s["cause"] for s in v["not_released"]}
    cites = {number(c): c["citations"] for c in r["answer"]["claims"]} if r["answer"] else {}
    if v["released"] != v["statements"] - len(held) or v["released"] != len(cites):
        raise SystemExit(f"{name}: the statements do not add up")
    return dict(
        r=r,
        start=[p["passage_id"] for p in r["passages"] if p["passage_id"] not in searched],
        new=sorted(searched),
        held=held,
        cites=cites,
        n=v["statements"],
        passed=v["released"],
        judges=v["source_check"]["judges"],
        seconds=f"{r['elapsed_ms'] / 1000:.1f} s",
        calls=len(r["calls"]),
        positions=re.findall(r"\b\d{4}\.\d\d\b", r["question"]),
        words=[s["arguments"]["query"] for s in r["searches"]],
        day=day(r["created_at"]),
        model=MODELS[r["provider"]["model"]],
    )


def _run_as_drawn(m, L, e, language, tiles, n, held, added, cites, whole):
    """One run from the first passages to the answer: every text of the drawing in its order, and its marks and curves read back."""
    values, sentence, page = facts_of_july()
    e.same("names of the positions", {pos: " ".join(name) for pos, name, *_ in L["val"]}, TOPICS[language])
    e.same(
        "values in the answer",
        {pos: (a, b) for pos, _, a, b in L["val"]},
        {pos: values[pos] for pos in ("4700.00", "1368.00")},
    )
    answer = [t for pos, name, *_ in L["val"] for t in (pos, *name, *values[pos])]  # the old value first
    statements = [t for k in range(1, n + 1) for t in ([held[k], k] if k in held else [k])]
    pages = [L["page"].format(p) for p, _ in m.PAGES]
    middle = (*pages, L["enough"], L["asks"], *L["words"], *statements)
    e.follows(*tiles, *middle, *answer, *L["unit"], *L["quote"], *L["src"], L["way"], L["kept"])
    seen = dict(passages=(whole, whole), first=(m.FIRST, m.FIRST), new=added, held=sorted(held), cites=cites)
    e.marks("the marks and curves", readback.cited, seen | dict(passed=[k for k in range(1, n + 1) if k not in held]))
    e.same("the quoted sentence", " ".join(L["quote"]), f"«{sentence}»")
    e.label(*values, *(v for pair in values.values() for v in pair), *L["quote"], *pages)
    e.says(f"page {page}" if language == "en" else f"Seite {page}")


def pipeline(m):
    e, r = Evidence(), run("V02")
    first, new, n, out = len(r["start"]), len(r["new"]), r["n"], len(r["held"])
    added, cites, whole = passages(m, e, r["start"], r["new"], r["cites"])
    e.same("the run", m.V02, dict(added=added, cites=cites, n=n))
    label = {
        "judge_quote_invalid": "no usable verdict",
        "judges_disagree": "judges disagree",
        "unclear_reason": "reason unclear",
    }
    held = {k: label[c] for k, c in r["held"].items()}
    e.same("statements held back", m.EN["held"], held)
    e.same("words of the search", [" ".join(m.EN["words"])], r["words"])
    tiles = (
        *("Code", "First passages", f"{first} of {whole}"),
        *("Tool use, model", "Agent", f"by word and meaning, {new} more"),
        *("Generation, model", "Draft", f"{n} statements"),
        *("Code, LLM judges", "Checks", f"{r['passed']} of {n} pass"),
        *("Code", "Answer", "official wording"),
    )
    _run_as_drawn(m, m.EN, e, "en", tiles, n, held, added, cites, whole)
    e.label(*range(1, n + 1), *(w for w in m.EN["words"] if re.search(r"\d", w)))
    both = " and ".join(r["positions"])
    e.says(
        f"on {day(r['r']['editions'][0])} for tariff positions {both}",
        f"stored run of {r['day']} on tariff positions {both}",
        f"{first} of {whole}",
        f"picks {first} of the {whole} passages",
        f"{EN[first].capitalize()} are not enough",
        f"gets {new} more",
        f"by word and meaning, {new} more",
        f"{n} statements",
        f"{EN[r['judges']]} judge models let {r['passed']} pass and hold {out} back",
        f"{r['passed']} of {n} pass",
        f"one run with {r['model']} on {r['day']}, {r['seconds']}",
    )
    e.claim("one search", len(r["words"]) == 1)
    return e


def pipeline_de(m):
    e, L = Evidence(), m.DE
    s6, s7, s8 = (step(n)["daten"] for n in ("06", "07", "08"))
    number = lambda s: int(s["name"].removeprefix("Aussage "))
    (search,) = s6["suchen"]
    start, new = [row[1] for row in s6["start"]], [row[1] for row in search["neu"]]
    cited = {number(s): s["passagen"] for s in s7["freigegeben"]}
    n = s7["aussagen"]
    added, cites, whole = passages(m, e, start, new, cited)
    e.same("the run", m.NB, dict(added=added, cites=cites, n=n))
    held = {number(z): z["reason"] for z in s8["zeilen"] if not z["released"]}
    label = {
        "Das zweite Prüfmodell bewertet die Aussage als in den zitierten Passagen nur teilweise belegt": "teilweise belegt",
        "Die Prüfung der zitierten Textstellen war nicht vollständig erfolgreich": "kein Ergebnis",
        "Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt": "nicht bestätigt",
        "Die Prüfung konnte die Begründung keiner Position sicher zuordnen": "Position unklar",
    }
    held = {k: label[reason] for k, reason in held.items()}
    e.same("statements held back", L["held"], held)
    e.same("words of the search", " ".join(L["words"]), search["woerter"])
    titles = {}
    for f in sorted((ROOT / NOTEBOOK).glob("schritt-*.json")):
        s = json.loads(f.read_text(encoding="utf-8"))
        if "lokal" not in f.name:
            titles.setdefault(int(re.match(r"\d+", str(s["schritt"]))[0]), s["titel"])
    e.same(
        "the steps of the notebook",
        [i for i, (name, _) in enumerate(L["steps"], 1) if not titles.get(i, "").startswith(name)],
        [],
    )
    e.same(
        "the kinds of the steps",
        [k for _, k in L["steps"]],
        ["code"] * 2 + ["search"] * 3 + ["model"] * 3 + ["code", "search"],
    )
    judges = {name for _, names, _ in s8["ki"] for name in names}
    told = day(step("06")["herkunft"]["zeit"], "de")
    passed = len(cited)
    e.claim(
        "step 4 reads with a small local language model",
        step("04")["daten"]["wer"] == "Code, das Suchmodell und das kleine lokale Sprachmodell",
    )
    steps = [t for i, (name, _) in enumerate(L["steps"], 1) for t in (i, name)]
    tiles = (
        *("Startpassagen", f"{len(start)} von {whole}, von Code"),
        *(f"6 {titles[6]}", f"sucht nach Wort und Sinn, {len(new)} neue"),
        *(f"7 {titles[7]}", f"{n} Aussagen"),
        *(f"8 {titles[8]}", f"{passed} von {n} frei"),
        *(f"9 {titles[9]}", "amtlicher Wortlaut"),
    )
    _run_as_drawn(m, L, e, "de", (*steps, *tiles), n, held, added, cites, whole)
    e.label(
        *range(1, max(n, len(titles)) + 1),
        *(w for w in L["words"] if re.search(r"\d", w)),
        *(f"{i} {titles[i]}" for i in range(6, 10)),
    )
    e.says(
        f"{DE[len(titles)].capitalize()} Schritte vom PDF zur Antwort",
        f"Die {DE[len(titles)]} Schritte",
        "Unten die Schritte 6 bis 9",
        "Code in 1, 2 und 9, das Suchmodell in 3 und mit Code in 4, 5 und 10, ein Sprachmodell mit Code in 6, ein Sprachmodell in 7, "
        f"Code und {DE[len(judges)]} andere Modelle in 8",
        f"Lauf vom {told}",
        f"{len(start)} von {whole}, von Code",
        f"wählt {len(start)} von {whole} Passagen",
        f"{DE[len(start)].capitalize()} genügen ihm nicht",
        f"sucht nach Wort und Sinn, {len(new)} neue",
        f"bekommt {len(new)} neue",
        f"{n} Aussagen",
        f"{passed} von {n} frei",
        f"{passed} bestehen die Prüfungen, {len(held)} werden zurückgehalten",
        "In den Schritten 6 und 8 arbeitet auch Code. In Schritt 4 liest",
        f"mit {MODELS[s7['lauf']['modell']]}",
        "Beides zusammen",
    )
    return e


def _index(m, L, language):
    e = Evidence()
    de = language == "de"
    cut, vec, store, found = (step(n)["daten"] for n in ("02", "03", "04", "05"))
    ids, me, rows, count = cut["alle"], cut["passage"], store["zeilen"], store["anzahl"]
    pages = lambda edition: [
        n for _, n in sorted(Counter(int(re.search(r"/p(\d+)/", i)[1]) for i in ids if i.startswith(edition)).items())
    ]
    e.same("passages per page, January", m.JAN, pages("2026-01-01"))
    e.same("passages per page, July", m.JUL, pages("2026-07-01"))
    import pipeline as order

    e.same("place of the passage", m.ME, order.NAMES.index(me["id"].removeprefix("2026-07-01/")) + 1)
    whole = len(found["plaetze"]["hybrid"])
    places = tuple(found["plaetze"][way][me["id"]] for way in ("bm25", "dense", "hybrid"))
    e.same("its places in the three rankings", m.RANKS, places)
    e.claim("the quoted passage", " ".join(m.QUOTE).strip("«»").removesuffix(" …") in " ".join(me["text"].split()))
    e.same("the first numbers of its vector", m.NUM, [f"{x:.4f}" for x in vec["passage"]])
    short = lambda name, field: rows[name][field][:8] + "…"
    row = {t: rows[t] for t in rows}
    P = "analyst_index_v3_"
    doc, passage, emb, rev = (row[P + t] for t in ("document", "passage", "embedding", "revision"))
    e.claim("one document in both tables", doc["document_sha256"].startswith("fe1856df"))
    n = count[P + "passage"]
    k = vec["zahlen"]
    e.claim(
        "text and embedding of the same passage",
        emb["indexed_sha256"] == ids[me["id"]] and passage["text"].startswith(L["text_"].removesuffix(" …")),
    )
    e.claim("every passage of the page is stored", n == len(ids) and count[P + "embedding"] == len(set(ids.values())))
    e.same("documents", count[P + "document"], 2)
    model = emb["model"].split("@")[0].split("/")[1]
    e.label(
        short(P + "document", "document_sha256"),
        doc["edition"],
        doc["page_count"],
        passage["page"],
        passage["section"],
        passage["tokens"],
        short(P + "embedding", "indexed_sha256"),
        rev["revision_id"],
        rev["created_at"][:10],
        short(P + "revision", "settings_sha256"),
        rows["position_brief"]["code"],
        rows["tariff"]["tariff_code"],
        rows["tariff"]["tax_points"],
        short("audit_log", "record_hash"),
        model,
        "1",
        *(s.replace("-", "−") for s in m.NUM),
        *(q for q in m.QUOTE if re.search(r"\d", q)),
        "document_sha256",
        "indexed_sha256",
        "settings_sha256",
    )
    brief, tariff, log = rows["position_brief"], rows["tariff"], rows["audit_log"]
    document, indexed = short(P + "document", "document_sha256"), short(P + "embedding", "indexed_sha256")
    place = ("page", passage["page"], "section", passage["section"], "tokens", passage["tokens"])
    about, values = L["about"], L["vabout"]
    e.follows(  # every table whole: a value stands behind its own field, in its own table, in its own file
        *(L["stored"], "store.db"),
        *("document", about[0], "document_sha256", document),
        *("edition", doc["edition"], "page_count", doc["page_count"]),
        *("passage", about[1], "document_sha256", document, *place, "text", L["text_"], "indexed_sha256", indexed),
        *("embedding", about[2], "vector", f"{k} {'Zahlen' if de else 'numbers'}", "model", model, "indexed_sha256", indexed),
        *("revision", about[3], "revision_id", rev["revision_id"], "created_at", rev["created_at"][:10]),
        *("settings_sha256", short(P + "revision", "settings_sha256")),
        *("1", "n", "n", "1"),  # one document, many passages; many passages, one vector
        *(L["values"], "al.db", *L["own"]),
        *("position_brief", "store.db", values[0], "code", brief["code"], "status", brief["status"]),
        *("tariff", values[1], "tariff_code", tariff["tariff_code"], "tax_points", tariff["tax_points"]),
        *("audit_log", values[2], "event_type", log["event_type"], "record_hash", short("audit_log", "record_hash")),
        L["same"],
    )
    e.claim(
        "status and event of the tariff rows",
        rows["position_brief"]["status"] == "changed" and rows["audit_log"]["event_type"] == "freeze",
    )
    rest, twice = len(count) - len(rows), n - count[P + "embedding"]
    e.claim("one passage reads the same in both editions", twice == 1)
    files, sides, imported = count[P + "document"], count[P + "page"], day(step("04")["herkunft"]["zeit"], language)
    positions = re.findall(r"\b\d{4}\.\d\d\b", vec["frage_text"])
    both = (" und " if de else " and ").join(positions)
    if de:
        ways, of, more = ("nach Wörtern", "nach Sinn", "verbunden"), "von", f"… {k} im Ganzen"
        loc = f"Seite {me['seite']}, Abschnitt {me['abschnitt']}, {me['tokens']} Tokens"
        tiles = (
            f"{files} Dateien, {sides} Seiten",
            f"{n}, an Abschnitten geschnitten",
            "Zahlen, kein Text",
            "zwei Arten zu suchen",
        )
        months = ("Januar", "Juli")
    else:
        ways, of, more = ("by word", "by meaning", "both joined"), "of", f"… {k:,} in all"
        loc = f"page {me['seite']}, section {me['abschnitt']}, {me['tokens']} tokens"
        tiles = (
            f"{files} PDFs, {sides} pages",
            f"{n}, cut at sections and sentences",
            "numbers, no text",
            "two ways to search",
        )
        months = ("January", "July")
    ranked = [t for way, p in zip(ways, places) for t in (way, f"{p} {of} {whole}")]
    asked = (*L["waynote"][:-1], f"{both}.")
    drawn = [t for (term, name, _), told in zip(L["tiles"], tiles) for t in (term, name, told)]
    numbers = [s.replace("-", "−") for s in m.NUM]
    e.follows(*drawn, *months, loc, *m.QUOTE, *numbers, more, *ranked, *asked)  # the upper half, whole
    e.marks(
        "the marks of the passage",
        readback.followed,
        [(sum(m.JAN), []), (sum(m.JUL), [m.ME]), *((whole, [p]) for p in places)],
    )
    if de:
        e.label(*(f"{p} von {whole}" for p in places))
        e.says(
            f"wird zu {k} Zahlen",
            f"{k} Zahlen",
            f"… {k} im Ganzen",
            f"{DE[files].capitalize()} Kommentare des BAG von 2026",
            f"{DE[files]} PDF",
            f"in {n} Passagen",
            f"{files} Dateien, {sides} Seiten",
            f"{n}, an Abschnitten geschnitten",
            f"Seite {me['seite']}, Abschnitt {me['abschnitt']}, {me['tokens']} Tokens",
            f"{both}.",
            f"{n} Passagen, {count[P + 'embedding']} Vektoren",
            "in beiden Fassungen",
            f"{DE[rest].capitalize()} weitere Tabellen",
            f"Lauf vom {imported}",
            "zwei Arten zu suchen",
            "BM25",
        )
    else:
        e.label(*(f"{p} of {whole}" for p in places), "both joined")
        e.says(
            f"becomes {k:,} numbers",
            f"into {k:,} numbers",
            f"{k} numbers",
            f"… {k:,} in all",
            f"{EN[files].capitalize()} BAG commentaries of 2026",
            f"{EN[files]} PDFs",
            f"into {n} passages",
            f"{files} PDFs, {sides} pages",
            f"{n}, cut at sections",
            f"page {me['seite']}, section {me['abschnitt']}, {me['tokens']} tokens",
            f"{both}.",
            f"{n} passages, {count[P + 'embedding']} vectors",
            "in both editions",
            f"{EN[rest].capitalize()} more tables",
            f"Import of {imported}",
            "two ways to search",
            "BM25",
        )
    return e


def index(m):
    return _index(m, m.EN, "en")


def index_de(m):
    return _index(m, m.DE, "de")


def decision(m):
    e, a, b = Evidence(), run("V02"), run("V04")
    limits = [
        once(pattern, text(f"tools/commentary_rag/{file}"))[0]
        for pattern, file in (
            (r"(?m)^    max_rounds: int = (\d+)", "evidence_search.py"),
            (r"(?m)^    max_passages: int = (\d+)", "evidence_search.py"),
            (r"(?m)^GENERATION_CALLS = (\d+)", "evidence_agent.py"),
        )
    ]
    held = f"at most {EN[limits[0]]} searches, {EN[limits[1]]} passages and {EN[limits[2]]} model calls per attempt"
    first, new = len(a["start"]), len(a["new"])
    e.claim("both runs start with the same number of passages", first == len(b["start"]))
    e.claim("the same model in both", a["model"] == b["model"] and a["day"] == b["day"])
    e.claim("one run searches, the other does not", len(a["words"]) == 1 and not b["words"] and not b["new"])
    e.claim("none of the second run passes", b["passed"] == 0)
    e.claim("the last call has no search tool", a["r"]["calls"][-1]["tool_choice"] == "none")
    e.same("statements held back in the first run", sorted(m.HELD), sorted(k - 1 for k in a["held"]))
    e.same("words of the search", [" ".join(m.ASKED)], a["words"])
    e.label(
        " + ".join(a["positions"]),
        " + ".join(b["positions"]),
        m.ASKED[0],
        m.ASKED[1],
        f"{first} passages",
        f"{new} new ones",
    )
    e.says(
        f"whether {EN[first]} passages are enough",
        f"on {' and '.join(a['positions'])} the model gets {EN[first]} passages",
        f"receives {EN[new]} more",
        f"writes {a['n']} statements, of which {a['passed']} pass",
        f"on {' and '.join(b['positions'])} it writes at once from the {EN[first]} passages, {b['n']} statements, of which none passes",
        held,
        "Two stored runs",
        "Two single runs",
        f"question and {first} passages",
        f"{a['seconds']}, {EN[a['calls']]} model calls",
        f"{b['seconds']}, one model call",
        f"now {first + new} passages",
        f"{a['n']} statements, {a['passed']} pass the checks",
        f"from the {EN[first]}",
        f"{b['n']} statements, none passes",
        f"with {a['model']}, {a['day']}",
        "both happen",
    )
    e.claim("one model call in the second run", b["calls"] == 1)
    ten, start = first + new, f"{first} passages"
    e.follows(
        *("Code", "Sends", f"question and {first} passages"),
        *("Model", "Decides", "is something missing?"),
        *("Code", "Searches", "by word and meaning"),
        *("Model", "Writes", "statements with sources"),
        *(" + ".join(a["positions"]), "order fee and newborn screening"),
        f"{a['seconds']}, {EN[a['calls']]} model calls",
        *(start, "Not enough. It asks for:", *m.ASKED, f"{new} new ones", f"now {ten} passages"),
        f"{a['n']} statements, {a['passed']} pass the checks",
        *(" + ".join(b["positions"]), "blood group serology", f"{b['seconds']}, one model call"),
        *(start, "It does not search.", f"It writes from the {EN[first]}.", "no search"),
        f"{b['n']} statements, none passes",
    )
    held_back = "f-ground s-ink"  # a ring; a statement that passed is a dot
    e.marks(
        "the marks of the statements",
        r'<circle class="([^"]+)"',
        [held_back if k in a["held"] else "f-ink" for k in range(1, a["n"] + 1)] + [held_back] * b["n"],
    )
    both = ["ink"] * first + ["mark"] * new  # the passages of the start and those of the search
    e.marks(
        "the marks of the passages",
        r'<path class="s-(\w+)" d="[^"]+" stroke-width="3"',
        ["ink"] * first + ["mark"] * new + both + ["ink"] * len(b["start"]),
    )
    return e


def judges(m, second=True):
    e = Evidence()
    agree = {r["Judge"]: r for r in table(JUDGES, "Judge", "Cohen's kappa")}
    plant = {r["Judge"]: r for r in table(JUDGES, "Judge", "Valid", "With `teilweise`")}
    other = {r["Modell"]: r for r in table(SECOND, "Modell", "frühere 20: gleich")}
    named = {r["Judge"]: r["Model"].strip("`").split("/")[-1] for r in table(JUDGES, "Judge", "Model")}
    again = load("docs/evidence/2026-12-28-judge-remeasure/results.json")
    passes, limit = again["passes"], again["thresholds"]
    rows = [
        (
            n,
            named.get(n),
            float(agree[n]["Cohen's kappa"]),
            float(other[n]["Kappa"]) if n in other else None,
            int(plant[n]["`teilweise`"]),
            int(plant[n]["Valid"]),
        )
        for n in (r[0] for r in m.ROWS)
    ]
    e.same("the four judges", list(m.ROWS), rows)
    e.claim("no judge of the page is left out", set(agree) == {r[0] for r in m.ROWS})
    later = dict(
        mid=again["judge"]["model"].split("/")[1],
        day=day(again["day"]),
        kappa=tuple(round(p["e1"]["kappa"], 2) for p in passes),
        let=tuple(p["control"]["accepted"]["ja_teilweise"] for p in passes),
        of=tuple(p["control"]["valid"] for p in passes),
    )
    e.same("the later measurement", m.AGAIN, later)
    k, most = limit["kappa_min"], limit["false_acceptance_max"]
    good = [n for n, _, kappa, _, let, of in rows if kappa >= k and let / of <= most]
    e.claim("one of four judges meets both limits", len(good) == 1 and good == ["astra"] and len(rows) == 4)
    e.claim(
        "no judge called a planted error fully right",
        not any(int(r["`ja`"]) for r in plant.values()) and not any(p["control"]["ja"] for p in passes),
    )
    wrong = [again["december"]["author_nein"], *(p["author_nein"] for p in passes)]
    e.claim(
        "neither version of astra called one of five wrong", all(w["answers"] == 5 and w["nein"] == 0 for w in wrong)
    )
    e.claim("no answer without a verdict", not any(p["e1"]["no_judgement"] for p in passes))
    cases = {p["e1"]["answers"] for p in passes} | {again["december"]["e1"]["answers"]}
    e.same("answers", cases, {20})
    review = int(plant["jev"]["`pruefen`"] or 0)
    e.claim(
        "carbon gave no verdict on three, jev asked for one review",
        plant["carbon"]["Missing or invalid"].startswith("3 missing") and review == 1,
    )
    both = [n for n, *_ in rows if n in other]
    line = lambda name, model, kappas, let, of: (name, model, *(f"{v:.2f}" for v in kappas), f"{let}/{of}")
    against = {n: [v] for n, _, _, v, *_ in rows if second and v is not None}  # the second person, where drawn
    e.follows(
        *(f"Agreement on {max(cases)} answers", "Cohen's kappa: 0 is chance, 1 is the same every time"),
        *("Planted errors let through", "one error each, judged partly right"),
        *("0", "1", f"required: {k}", f"allowed: {most:.0%}".replace("%", " %")),
        *(t for n, mid, a, _, let, of in rows for t in line(n, mid, [*against.get(n, []), a], let, of)),
        *line("measured later", later["mid"], later["kappa"][:1], later["let"][0], later["of"][0]),
        "against the author",
        *["against a second person with tariff experience (astra and carbon only)"] * second,
        "passes 2 and 3",
    )
    e.marks(
        "the marks of the judges",
        readback.judged,
        dict(
            limits=(k, most),
            rows=[
                *((n, [a], against.get(n, []), [], let, of) for n, _, a, _, let, of in rows),
                ("measured later", [later["kappa"][0]], [], [*later["kappa"][1:]], later["let"][0], later["of"][0]),
            ],
        ),
    )
    e.label(
        "0",
        "1",
        *(f"{a:.2f}" for _, _, a, *_ in rows),
        *(f"{let}/{of}" for *_, let, of in rows),
        f"{later['let'][0]}/{later['of'][0]}",
        f"{later['kappa'][0]:.2f}",
        *(mid for _, mid, *_ in rows),
        later["mid"],
        f"required: {k}",
        f"allowed: {most:.0%}".replace("%", " %"),
    )
    trio = f"{later['kappa'][0]:.2f}, {later['kappa'][1]:.2f}"
    e.says(
        f"One of {EN[len(rows)]} judge models",
        "Agreement on 20 answers",
        f"required at least {k}",
        "Against the author: " + ", ".join(f"{n} {a:.2f}" for n, _, a, *_ in rows),
        f"allowed at most {most * 100:.0f} percent",
        ", ".join(f"{n} {let} of {of}" for n, _, _, _, let, of in rows),
        f"on {later['day']}, with the same answers: {later['mid']}, kappa {trio} and {later['kappa'][2]:.2f} in {EN[len(passes)]} passes",
        f"planted errors accepted {later['let'][0]}, {later['let'][1]} and {later['let'][2]} times",
        "of five further answers that the author rated wrong",
        "0 is chance, 1 is the same every time",
        "20 answers to 20 frozen questions",
        "passes 2 and 3",
        "gave no verdict on three",
        f"counted as well it is {int(plant['jev']['`teilweise`']) + review}/20",
        f"{later['mid']} judged them on {later['day']}, with the {EN[len(rows)]} values known. {EN[len(passes)].capitalize()} passes: {trio}, {later['kappa'][2]:.2f}, errors let through: {', '.join(map(str, later['let']))}",
    )
    if second:
        early = {r["Gruppe"]: r for r in table(SECOND, "Gruppe", "gleiches Urteil")}["Frühere 20"]
        e.label(*(f"{float(other[n]['Kappa']):.2f}" for n in both))
        e.claim("against the second person no judge meets the limit", all(float(other[n]["Kappa"]) < k for n in both))
        e.says(
            "Against a second person: " + ", ".join(f"{n} {float(other[n]['Kappa']):.2f}" for n in both),
            f"The two people agree on {early['gleiches Urteil'].replace('von', 'of')}, kappa {early['Kappa']}",
            "11 and 26 December 2026",
        )
    else:
        e.says("Four models rated the same 20 answers", "11 December 2026")
    return e


def measure(m):
    e = Evidence()
    sheet = re.split(r"(?m)^## Z\d+$", text(SHEET))[1:]
    kinds = ("belegt", "teilweise", "nicht belegt")
    count = Counter()
    for part in sheet:
        (positions,), (ticked,) = (
            re.findall(r"(?m)^Positionen: (.+)$", part),
            re.findall(r"\[x\] (belegt|teilweise|nicht belegt)", part),
        )
        count[positions.replace(", ", " + "), ticked] += 1
    e.same(
        "statements by selection and verdict",
        {r[0]: r[2:] for r in m.ROWS},
        {r[0]: tuple(count[r[0], k] for k in kinds) for r in m.ROWS},
    )
    n = len(sheet)
    full, partly, none = (sum(c for (_, kind), c in count.items() if kind == k) for k in kinds)
    e.claim("no selection is missing", sum(sum(r[2:]) for r in m.ROWS) == n)
    row = once(
        r"(?m)^\| 14 \| (19)\. Dez\. \|.*\| (\d+) Aussagen \| (\d+) belegt, (\d+) teilweise, (\d+) nicht belegt; (\d+) von \d+ nicht voll belegt",
        text(RATINGS),
    )
    e.same("entry 14", row, [19, n, full, partly, none, partly + none])
    missing = once(
        r"(\d+) der (\d+) Bemerkungen zu nicht voll belegten Aussagen nennen einen fehlenden oder unklaren Bezug zur gefragten Position",
        text(RATINGS),
    )
    same, reread, better = once(
        r"(\d+) von (\d+) gleich in «belegt» gegen «nicht voll belegt»\. Die Regel verlangte \d+\. Die (\d+) anderen waren alle zuerst «teilweise» und jetzt «belegt»",
        text(RATINGS),
    )
    e.same("remarks", missing[1], partly + none)
    e.same("second reading", same + better, reread)
    clean = [r for r in m.ROWS if not r[3] and not r[4]]
    rest = [r for r in m.ROWS if r not in clean]
    ok, a, b = sum(r[2] for r in clean), sum(r[2] for r in rest), sum(sum(r[2:]) for r in rest)
    e.label(*(r[0] for r in m.ROWS), *(f"{r[2]} of {sum(r[2:])}" for r in m.ROWS), full, partly, none)
    words = dict(zip(kinds, ("fully supported", "partly", "not supported")))
    e.marks(  # the legend beside its own marks, and every row read through it
        "the marks of the statements",
        readback.statements,
        (
            {words[kind]: str(c) for kind, c in zip(kinds, (full, partly, none))},
            {r[0]: [words[kind] for kind in kinds for _ in range(count[r[0], kind])] for r in m.ROWS},
        ),
    )
    under = lambda group: [t for r in group for t in (r[0], SELECTIONS[r[0]], f"{r[2]} of {sum(r[2:])}")]
    e.follows(
        *(full, words["belegt"], partly, words["teilweise"], none, words["nicht belegt"]),
        *(f"{EN[len(clean)].capitalize()} selections: {ok} of {ok} fully supported", *under(clean)),
        *(f"{EN[len(rest)].capitalize()} selections: {a} of {b} fully supported", *under(rest)),
        *(f"What was missing, in {missing[0]} of the {missing[1]}:", "a clear tie to the position asked about."),
    )
    e.says(
        f"All {n} statements passed the checks, {partly + none} were not fully supported",
        f"{n} released statements",
        "on 19 December 2026",
        "Verdicts of 19 December 2026",
        f"{full} were fully supported, {partly} partly, {none} not",
        f"In {EN[len(clean)]} of {EN[len(m.ROWS)]} selections all {ok} were fully supported, in the other {EN[len(rest)]} {a} of {b}",
        f"{EN[len(clean)].capitalize()} selections: {ok} of {ok} fully supported",
        f"{EN[len(rest)].capitalize()} selections: {a} of {b} fully supported",
        f"in {missing[0]} of the {missing[1]}",
        f"In a second reading of {reread} of them, {EN[better]} moved from partly to fully supported",
    )
    return e


def counted():
    """What equal_amount.py counts from the stored runs of 21 and 24 December."""
    script = ROOT / "docs/evidence/2026-12-21-search-ways/scripts/equal_amount.py"
    return subprocess.run([sys.executable, str(script)], capture_output=True, text=True, check=True).stdout


def equal(m):
    e = Evidence()
    told = counted()
    row = re.compile(
        r"(?m)^(\S.*): (\d+) agent runs, (\d+) to (\d+) different passages, median ([\d.]+)\n.*first ten +(\d+) of (\d+)\n.*agent +(\d+) of \d+\n.*as many as each +(\d+) of \d+$"
    )
    ranked = once(r"ranked passages per question: \[(\d+)\]", told)[0]
    wholes, seen = [], []
    number = lambda s: float(s) if "." in s else int(s)
    for part, (_, when, curve, whole, one, two) in zip(re.split(r"(?m)^(?=2\d December 2026$)", told)[1:], m.P):
        e.same("day", when, part.split("\n")[0])
        (first, second) = row.findall(part)
        amounts = dict(
            (int(a), int(b))
            for a, b in re.findall(r"(\d+): (\d+)", part.split("simple search, first n")[1].split(":", 1)[1])
        )
        e.same(f"{when}, simple search", (list(range(10, 25)), curve), (list(amounts), list(amounts.values())))
        of = int(first[6])
        e.same(f"{when}, sentences", whole, of)
        e.same(
            f"{when}, first agent",
            one,
            (first[0], int(first[7]), number(first[4]), int(first[2]), int(first[3]), int(first[8])),
        )
        e.same(f"{when}, second agent", two, (second[0], int(second[7]), number(second[4]), int(second[8])))
        e.same(f"{when}, runs", {first[1], second[1]}, {"18"})
        short = when.removesuffix(" 2026")
        name = "agent with " + ("Claude" if first[0].startswith("Claude") else first[0])
        body = [f"simple search {curve[0]} with ten passages", f"{first[8]} with as many as the agent"]
        e.label(when, f"{curve[0]} of {of}", f"{first[8]} of {of}", f"{first[7]} of {of}", f"agent, {first[0]}")
        named = [f"Agent, {who}" + ", local" * (not who.startswith("Claude")) for who in (first[0], second[0])]
        e.follows(  # the whole panel, from its date to its last row
            *(when, "50 %", "75 %", "100 %", "10", "15", "20", "24", f"passages fetched, of {ranked}"),
            *(named[0], "simple search", named[1]),
            *("simple search, first ten passages", f"{curve[0]} of {of}"),
            *("simple search, as many as the agent", f"{first[8]} of {of}"),
            *(f"agent, {first[0]}", f"{first[7]} of {of}"),
        )
        line = [(float(a), float(b)) for a, b in amounts.items()]
        ends = [(float(first[2]), float(first[7])), (float(first[3]), float(first[7]))]
        agents = {name: (float(a[4]), float(a[7])) for name, a in zip(named, (first, second))}
        wholes.append(of)
        seen.append(dict(line=line, dots=line, range=ends) | agents)
        each = "" if seen[1:] else " in each run"  # said once, for the first day
        e.says(f"{short}, of {of}: {body[0]}, {body[1]}{each}, {name} {first[7]}.", first[0], second[0])
        e.claim(f"{when}: with more passages the simple search finds more than with ten", int(first[8]) > curve[0])
        e.claim(f"{when}: at equal count the simple search beats Qwen3-4B", int(second[8]) > int(second[7]))
        e.sentences.append(f"{second[8]} to {second[7]}")
    e.marks("the points of the plots", lambda svg: readback.plots(svg, wholes), seen)
    e.label("50 %", "75 %", "100 %", "10", "15", "20", "24", f"passages fetched, of {ranked}")
    e.says("Six development questions, three runs each", "the agent's 18 runs", "first ten passages")
    return e


FACTS = {
    "ai-pipeline": pipeline,
    "pdf-to-vector": index,
    "agent-decision": decision,
    "judge-models": judges,
    "released-statements": measure,
    "agent-equal-passages": equal,
    "schritte": pipeline_de,
    "datenmodell": index_de,
}
