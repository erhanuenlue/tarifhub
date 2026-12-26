"""Puts the counted numbers into README.md and writes questions.md and SHA256SUMS. Standard library only.

    python3 docs/evidence/2026-12-25-search-questions/scripts/page.py          # exit 1 if one of them differs
    python3 docs/evidence/2026-12-25-search-questions/scripts/page.py write    # writes them

A counted part of README.md stands between ``<!-- count: name -->`` and ``<!-- /count -->``. The numbers come from
results.json and afterwards.json, which count.py and afterwards.py give from the committed files. This file only formats.
"""

from __future__ import annotations

import hashlib
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import count  # noqa: E402

FOLDER = count.FOLDER
NAMES = {"K": "K, nur Stichwörter", "H": "H, heutige Suche", "R": "R, H mit Reranker"}
WAYS = {
    "S5": "S5: heutige Suche, erste 5",
    "S10": "S10: heutige Suche, erste 10",
    "R5": "R5: mit Reranker, erste 5",
    "N": "N: Position nachschlagen",
    "G": "G: ganzer Kommentar",
}
PARTS = {
    "all": "**alle**",
    "set_a": "Satz A",
    "set_b": "Satz B",
    "a_prepared": "A, von Claude entworfen, von Erhan geprüft",
    "a_added": "A, mit KI formuliert",
    "b_without_position": "B, Frage ohne Position",
    "b_position_not_in_evidence": "B, Position steht nicht im Beleg",
    "one_sentence": "ein Belegsatz",
    "several_sentences": "mehrere Belegsätze",
    "sections_where_10_can_differ": "Abschnitte, in denen die ersten 10 abweichen können",
}


def table(head: Sequence[str], rows: Sequence[Sequence[object]], left: int = 1) -> str:
    """A Markdown table; the first ``left`` columns are texts, the others numbers."""
    rule = ["---"] * left + ["---:"] * (len(head) - left)
    return "\n".join("| " + " | ".join(str(c) for c in line) + " |" for line in [head, rule, *rows])


def signed(n: float) -> str:
    return f"+{n}" if n > 0 else str(n).replace("-", "\N{MINUS SIGN}")


def span(pair: Sequence[float]) -> str:
    return f"{signed(pair[0])} bis {signed(pair[1])}"


def p_value(p: float) -> str:
    return f"{p:.4f}".rstrip("0").rstrip(".")


class Page:
    """The counted parts, by the name of their marker in README.md."""

    def __init__(self) -> None:
        self.r = count.load(FOLDER, "results.json")
        self.after = count.load(FOLDER, "afterwards.json")
        self.sets = count.load_sets(FOLDER)
        self.questions = {q["id"]: q for q in self.sets.all}
        self.main = self.r["rankings"]

    def decision(self) -> str:
        """The first lines of the page."""
        done, against = self.main["parts"]["all"], self.main["against_H"]
        if self.main["decision"] != "H":
            raise SystemExit("the text of the page is written for the standard that stays")
        five, n = done["complete5"], done["questions"]
        return (
            "**Kein klarer Unterschied, darum bleibt der heutige Standard.**\n\n"
            f"Die heutige Suche fand unter den ersten fünf Treffern bei {five['H']} von {n} Fragen alle Sätze, die Erhan als Beleg markiert hatte. Die reine Stichwortsuche "
            f"schaffte {five['K']}, die heutige Suche mit nachgeschaltetem Reranker {five['R']}. Entschieden hat eine Regel, die vor der ersten Suche feststand: Eine andere "
            f"Rangfolge muss in deutlich mehr Abschnitten gewinnen als verlieren. Das gelang keiner.\n\n"
            + table(
                ("Gegen die heutige Suche, erste 5", "Abschnitte gewonnen", "verloren", "gleich", "p", "p nach Holm", "Differenz in Fragen", "95-%-Intervall"),
                [
                    (NAMES[a], c["won"], c["lost"], c["tied"], p_value(c["p"]), p_value(c["p_holm"]), signed(c["difference"]), span(c["interval"]))
                    for a, c in against.items()
                ],
            )
        )

    def room(self) -> str:
        """How much an arm could have gained at all, looked at after the first run (afterwards.py)."""
        n, left = self.main["parts"]["all"]["questions"], self.after["left_open_by_H"]
        sections = left["sections"]
        return (
            f"**Nach oben war kaum Platz.** Das wurde erst nach dem Lauf gerechnet und entscheidet nichts: H liess auf den ersten 5 nur {left['questions']} von {n} Fragen offen, in {sections} "
            f"Abschnitten. Selbst eine fehlerlose Rangfolge hätte also höchstens {sections} Abschnitte gewonnen, und mit {sections} zu 0 ist p = {p_value(left['smallest_p'])}. Mit diesen "
            f"Fragen konnte keine Rangfolge «deutlich besser» werden. Die Messung zeigt, dass die heutige Suche hier wenig offen lässt. Sie zeigt nicht, wie die drei bei schwierigeren Fragen abschneiden."
        )

    def intervals(self) -> str:
        """What the intervals leave open."""
        k, r = (self.main["against_H"][a] for a in "KR")
        return (
            f"- **Reranker:** Das Intervall reicht von {signed(r['interval'][0])} bis {signed(r['interval'][1])} Fragen ({signed(r['interval_points'][0])} bis "
            f"{signed(r['interval_points'][1])} Prozentpunkte). Ein kleiner Gewinn bleibt möglich, ein kleiner Verlust auch.\n"
            f"- **Stichwörter:** K fand {-k['difference']} Fragen weniger und gewann keine. Das Intervall liegt ganz unter null ({signed(k['interval'][0])} bis {signed(k['interval'][1])} Fragen, "
            f"{signed(k['interval_points'][0])} bis {signed(k['interval_points'][1])} Prozentpunkte). Der festgelegte Test nennt K trotzdem nicht «deutlich schlechter»: Nur "
            f"{k['differing']} Abschnitte unterscheiden sich, und unter sechs kann er nichts entscheiden. Das spricht gegen K, beweist es aber nicht."
        )

    def parts(self) -> str:
        """Complete questions on the first 5 and first 10, together and apart."""
        rows = []
        for name, label in PARTS.items():
            c = self.main["parts"][name]
            rows.append((label, c["questions"], *(c["complete5"][a] for a in "KHR"), *(c["complete10"][a] for a in "KHR")))
        return table(("Vollständig gefundene Fragen", "von", "K, erste 5", "H, erste 5", "R, erste 5", "K, erste 10", "H, erste 10", "R, erste 10"), rows)

    def sentences(self) -> str:
        """The single sentences found."""
        rows = []
        for name, label in (("all", "**alle**"), ("set_a", "Satz A"), ("set_b", "Satz B")):
            c = self.main["parts"][name]
            rows.append((label, c["sentences"], *(c["sentences5"][a] for a in "KHR"), *(c["sentences10"][a] for a in "KHR")))
        return table(("Einzelne Belegsätze gefunden", "von", "K, erste 5", "H, erste 5", "R, erste 5", "K, erste 10", "H, erste 10", "R, erste 10"), rows)

    def missing(self) -> str:
        """Every marked sentence of the 76 that one arm has not among its first 5, word for word."""
        rows = []
        for q in self.sets.main:
            texts = {e["sentence"]: e["text"] for e in q["evidence"]}
            for s in self.r["ranks"][q["id"]]:
                if any((s[a] or 99) > 5 for a in "KHR"):
                    shown = [f"**{s[a]}**" if s[a] > 5 else s[a] for a in "KHR"]
                    rows.append((q["id"], q["question"], f"{s['sentence']}: {texts[s['sentence']]}", *shown))
        return table(("Nr.", "Frage", "Belegsatz im Wortlaut", "Rang K", "Rang H", "Rang R"), rows, left=3)

    def three(self) -> str:
        """The ranks of the three questions that no count includes."""
        rows = []
        for q in self.sets.cases:
            for s in self.r["ranks"][q["id"]]:
                text = next(e["text"] for e in q["evidence"] if e["sentence"] == s["sentence"])
                rows.append((q["id"], q["question"], f"{s['sentence']}: {text}", *(s[a] for a in "KHR")))
        return table(("Nr.", "Frage", "Belegsatz im Wortlaut", "Rang K", "Rang H", "Rang R"), rows, left=3)

    def december(self) -> str:
        """The rule of 2 December with its own numbers."""
        d = self.main["rule_of_2_december"]
        if d["holds"]:
            raise SystemExit("the text of the page is written for a rule that does not hold")
        rows = [
            (label, *(f"{d['recall5'][part][a]:.3f}" for a in "HR"))
            for part, label in (("all", "**alle 76 Fragen**"), ("set_a", "Satz A"), ("set_b", "Satz B"))
        ]
        wrong, of = d["passages_of_another_edition_in_first_5"], d["passages_in_first_5"]
        return (
            table(("Mittlerer Recall@5", "H, heutige Suche", "R, mit Reranker"), rows)
            + f"\n\nVerlangt ist ein Gewinn von mindestens 0.05. Gemessen sind {signed(d['gain'])}. **Die Regel ist nicht erfüllt, der Reranker wird nicht übernommen.** Die zweite Hälfte der "
            f"Regel hält durch die Bauart: Gesucht wird nur in der Ausgabe der Frage, darum kann keine Passage einer anderen Ausgabe auftauchen ({wrong['H']} von {of['H']} bei H, "
            f"{wrong['R']} von {of['R']} bei R). Beide Regeln kommen zum gleichen Schluss."
        )

    def lookup(self) -> str:
        """The main comparison of 24 December."""
        look = self.r["lookup"]
        c, ways = look["N_against_S10"], look["ways"]
        if not c["fewer_than_six_differ"] or c["clearly_better"] or look["recommended_input"] != "N":
            raise SystemExit("the text of the page is written for another result of the lookup")
        n = ways["N"]["all"]
        return (
            f"Das Nachschlagen fand bei {n['complete']} von {n['questions']} Fragen alle Belege, die heutige Suche mit zehn Treffern bei {ways['S10']['all']['complete']}. Nach Abschnitten: "
            f"{c['won']} gewonnen, {c['lost']} verloren, {c['tied']} gleich, p = {p_value(c['p'])}. Die Differenz ist {signed(c['difference'])} Fragen, das 95-%-Intervall reicht von "
            f"{signed(c['interval'][0])} bis {signed(c['interval'][1])}. **Weniger als sechs Abschnitte unterscheiden sich, darum entscheidet dieser Satz den Vergleich nicht.**\n\n"
            + table(
                ("Weg, Satz A", "vollständig von 40", "von 28", "von 12", "Belegsätze von 70", "Wörter, Median", "Wörter, grösster Wert", "Anteil markierter Sätze", "nicht markierte ganze Sätze"),
                [
                    (
                        label,
                        *(ways[w][g]["complete"] for g in ("all", "prepared", "added")),
                        ways[w]["all"]["sentences_found"],
                        f"{ways[w]['all']['words_median']:g}",
                        ways[w]["all"]["words_largest"],
                        f"{ways[w]['all']['marked_share']} %",
                        ways[w]["all"]["unmarked_sentences"],
                    )
                    for w, label in WAYS.items()
                ],
            )
            + f"\n\nVon den Wegen, die mindestens 38 der 40 Fragen vollständig bedienen, braucht das Nachschlagen am wenigsten Text: im Median {n['words_median']:g} Wörter. Nach der Regel vom "
            "24. Dezember ist es damit der empfohlene Weg, einer Antwort ihren Text zu geben. Das ist ein Befund, das Produkt ändert sich hier nicht."
        )

    def lookup_groups(self) -> str:
        """Refused applications, and positions the commentary names by designation only or not at all."""
        look = self.r["lookup"]
        labels = {
            "refused_application": "Fragen zu abgelehnten Anträgen",
            "named_by_designation_only": "Position nur mit ihrer Bezeichnung genannt",
            "not_named": "Position für die Regel gar nicht genannt",
        }
        rows = [
            (label, ", ".join(look["groups"][g]), look["ways"]["S10"][g]["questions"], *(look["ways"][w][g]["complete"] for w in ("S5", "S10", "R5", "N")))
            for g, label in labels.items()
        ]
        bare = self.r["bare_question_H"]
        return (
            table(("Eigens gezählt", "Fragen", "Anzahl", "S5", "S10", "R5", "N"), rows, left=2)
            + f"\n\nOhne Nummer und Bezeichnung, nur mit der Frage selbst, findet die heutige Suche auf den ersten 5 {bare['complete5']} und auf den ersten 10 {bare['complete10']} "
            "von 40 Fragen vollständig."
        )

    def five_cases(self) -> str:
        """The five questions on a position with several sections: what every way hands on."""
        look, rows = self.r["lookup"], []

        def shown(way: Mapping) -> str:
            return ", ".join(f"{n} ({k})" for n, k in sorted(way["sections"].items()))

        for n, c in look["five_cases"].items():
            ranks = "; ".join(f"{s['sentence']}: {s['H']} / {s['R']}" for s in self.r["ranks"][n])
            rows.append((n, c["position"], c["own_section"], ranks, *(shown(c["handed"][w]) for w in ("S5", "S10", "R5", "N"))))
        others = [f"{n} (Abschnitte {' und '.join(s)})" for n, s in look["several_sections"].items() if n not in look["five_cases"]]
        return (
            table(
                ("Nr.", "Position", "Beleg in", "Rang H / R", "S5, Passagen", "S10, Passagen", "R5, Passagen", "N, Sätze"),
                rows,
                left=8,
            )
            + "\n\nIn Klammern steht, wie viele Passagen oder Sätze eines Abschnitts mitkamen. Sonst findet das Nachschlagen auf Satz A die Position nur noch bei einer Frage in mehreren "
            f"Abschnitten: {', '.join(others)}."
        )

    def set_b(self) -> str:
        """The lookup on set B, described only."""
        b = self.r["lookup"]["set_b"]
        return (
            f"Auf Satz B lässt sich das Nachschlagen nur beschreiben. {b['without_position_whole_commentary']} der 36 Fragen nennen keine Position, dort gibt es den ganzen Kommentar zurück. Bei den "
            f"{b['with_position_questions']} anderen lagen die Belege in {b['with_position_complete']} Fällen in den nachgeschlagenen Abschnitten."
        )

    def product(self) -> str:
        """The same count on the product's own cut."""
        other = self.r["product_cut"]
        if other["decision"] != self.main["decision"]:
            raise SystemExit("the text of the page is written for a cross-check that agrees")
        rows = [
            (label, *(cut["parts"]["all"]["complete5"][a] for a in "KHR"), *(cut["parts"]["all"]["complete10"][a] for a in "KHR"),
             *(f"{cut['against_H'][a]['won']} zu {cut['against_H'][a]['lost']}" for a in "KR"))
            for label, cut in (("gemessene Passagen", self.main), ("Passagen des Produkts", other))
        ]
        return table(
            ("Vollständig von 76", "K, erste 5", "H, erste 5", "R, erste 5", "K, erste 10", "H, erste 10", "R, erste 10", "Abschnitte K gegen H", "Abschnitte R gegen H"), rows
        )

    def aside(self) -> str:
        """Word overlap and seconds, both over the 76 questions."""
        w, s = self.r["word_overlap"], self.r["seconds"]
        return (
            f"- **Wortüberschneidung:** Von den verschiedenen Wörtern einer Frage stehen im Mittel {w['set_a']['all_words']} % (Satz A) und {w['set_b']['all_words']} % (Satz B) auch in ihren "
            f"Belegsätzen, ab fünf Buchstaben {w['set_a']['words_of_five_letters_or_more']} % und {w['set_b']['words_of_five_letters_or_more']} %. Von solchen Überschneidungen lebt die Stichwortsuche.\n"
            f"- **Zeit je Suche** auf diesem Mac über die 76 Fragen, Median und grösster Wert: K {s['K']['median']} und {s['K']['largest']} s, H {s['H']['median']} und {s['H']['largest']} s, "
            f"R {s['R']['median']} und {s['R']['largest']} s. Der Index berechnet auch für K den Vektor der Frage, eine reine Stichwortsuche wäre also schneller."
        )

    def runs(self) -> str:
        """The first run beside the repeated one."""
        two = self.after["two_runs"]
        return (
            f"Auch das wurde erst nach dem Lauf verglichen und entscheidet nichts: Beide Läufe stellten dieselben {two['searches']} Suchen. Bei {two['same_order']} von {two['searches']} ist die Reihenfolge gleich, bei {two['same_scores']} von {two['searches']} sind es "
            "auch die Punkte. Der erste Lauf liegt als [rankings-first-run.json](rankings-first-run.json) daneben."
        )


PLACES = {
    "decision": Page.decision, "room": Page.room, "intervals": Page.intervals, "parts": Page.parts, "sentences": Page.sentences, "missing": Page.missing,
    "three": Page.three, "december": Page.december, "lookup": Page.lookup, "lookup-groups": Page.lookup_groups, "five-cases": Page.five_cases,
    "set-b": Page.set_b, "product": Page.product, "aside": Page.aside, "runs": Page.runs,
}


def filled(text: str, page: Page) -> str:
    """README.md with every counted part as results.json gives it."""
    found = re.findall(r"<!-- count: ([\w-]+) -->", text)
    if sorted(found) != sorted(PLACES):
        raise SystemExit(f"README.md has other parts: {sorted(set(found) ^ set(PLACES))}")
    for name, part in PLACES.items():
        block = f"<!-- count: {name} -->\n\n{part(page)}\n\n<!-- /count -->"
        text = re.sub(rf"<!-- count: {name} -->.*?<!-- /count -->", lambda _, b=block: b, text, count=1, flags=re.DOTALL)
    return text


def every_question(page: Page) -> str:
    """questions.md: per question the rank of each marked sentence in the three arms, and what is missing."""
    missing = page.r["lookup"]["missing"]
    out = [
        "# Alle 79 Fragen mit dem Rang jedes Belegsatzes",
        "",
        "Geschrieben von `scripts/page.py` aus den [Zählwerten](results.json). Zur [Auswertung](README.md).",
        "",
        "Der Rang ist der Platz der Passage, mit der der Satz vollständig ist. K sucht nur Stichwörter, H ist die heutige Suche, R ordnet deren erste 20 Treffer mit dem Reranker neu. Unter "
        "jeder Frage steht, welche Belegsätze auf den ersten 5 und den ersten 10 fehlen, bei Satz A auch beim Nachschlagen (N). Der Wortlaut steht in der Tabelle darüber.",
        "",
    ]
    for title, questions in (("Satz A", page.sets.a), ("Satz B, die 36 gezählten Fragen", page.sets.b), ("Satz B, die drei beschriebenen Fragen", page.sets.cases)):
        out += [f"## {title}", ""]
        for q in questions:
            texts = {e["sentence"]: e["text"] for e in q["evidence"]}
            ranks = page.r["ranks"][q["id"]]
            position = f", Position {q['position']}" if q["position"] else ", ohne Position"
            out += [f"### {q['id']} · Abschnitt {q['section']}{position}", "", q["question"], ""]
            out += [table(("Belegsatz im Wortlaut", "K", "H", "R"), [(f"{s['sentence']}: {texts[s['sentence']]}", *(s[a] for a in "KHR")) for s in ranks]), ""]
            gaps = []
            for k in (5, 10):
                for a in "KHR":
                    late = [s["sentence"] for s in ranks if s[a] is None or s[a] > k]
                    gaps += [f"{a} auf den ersten {k}: {', '.join(late)}"] if late else []
            if q["set"] == "A" and q["id"] in missing["N"]:
                gaps.append(f"N: {', '.join(missing['N'][q['id']])}")
            out += [f"Es fehlt: {'; '.join(gaps)}." if gaps else "Es fehlt nichts.", ""]
    return "\n".join(out).rstrip("\n") + "\n"


def sums() -> str:
    """SHA-256 of every file of this folder but the list itself."""
    files = sorted(
        p.relative_to(FOLDER).as_posix() for p in FOLDER.rglob("*") if p.is_file() and p.name != "SHA256SUMS" and "__pycache__" not in p.parts
    )
    return "".join(f"{hashlib.sha256((FOLDER / f).read_bytes()).hexdigest()}  {f}\n" for f in files)


def main(argv: list[str]) -> int:
    page, readme, all_, listed = Page(), FOLDER / "README.md", FOLDER / "questions.md", FOLDER / "SHA256SUMS"
    text = filled(readme.read_text(encoding="utf-8"), page)
    if argv == ["write"]:
        readme.write_text(text, encoding="utf-8")
        all_.write_text(every_question(page), encoding="utf-8")
        listed.write_text(sums(), encoding="utf-8")
    elif argv:
        raise SystemExit(__doc__)
    wrong = [
        name
        for name, same in (
            ("README.md", readme.read_text(encoding="utf-8") == text),
            ("questions.md", all_.exists() and all_.read_text(encoding="utf-8") == every_question(page)),
            ("SHA256SUMS", listed.exists() and listed.read_text(encoding="utf-8") == sums()),
        )
        if not same
    ]
    print(f"differs from the counted numbers: {', '.join(wrong)}" if wrong else "README.md, questions.md and SHA256SUMS agree with the counted numbers")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
