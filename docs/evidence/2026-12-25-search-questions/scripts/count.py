"""Counts every number of this measurement from the committed files. Standard library only, no model, no BAG file.

    python3 docs/evidence/2026-12-25-search-questions/scripts/count.py          # exit 1 if results.json differs
    python3 docs/evidence/2026-12-25-search-questions/scripts/count.py write    # writes results.json

The rules are in ../plan.md. This file and the plan were committed before the first search. Two defects were corrected
after the independent review, and the whole run was repeated: see README.md, «Unabhängige Prüfung».
"""

from __future__ import annotations

import hashlib
import json
import random
import re
import statistics
import sys
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import comb
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
FROZEN = {
    "set-a.json": "b1f96702e5b5c3f5ff810bfbb0defab85fd6e0cefa08cbd30ec2d28cf7cb9a8a",
    "set-b.json": "4c5f1a9abdc36a185cbda8851d34a0fb0a10c86a1263e7080be4c44a735f14ec",
}
ARMS = ("K", "H", "R")
SEED, SEED_LOOKUP, DRAWS = 20261225, 20261224, 10_000
LEVEL = Fraction(5, 100)
MOST_SHORT_DESIGNATION = 40  # product_evidence.SHORT_DESIGNATION, checked by rank.py checks
JOINED_CHAPTER = "2023-07-01"  # its printed 2.1 to 2.3 are filed under «2» (addendum 2, H)

_BLANK_OR_HYPHEN = re.compile("[\\s\\-\u00ad\u2010\u2011]")
_TERM = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+")  # retrieval.terms
_MARKER = re.compile(r"(?:(?<=[^\W\d_])|\s)\d{1,2}(?![\w.,])")  # product_index._SMALL_NUMBER

Place = tuple[str, ...]  # the passages that hold one sentence together


# --- the sets ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Sets:
    """Set A, the 36 questions of set B that count, and the three that are described only."""

    a: list[dict]
    b: list[dict]
    cases: list[dict]

    @property
    def main(self) -> list[dict]:
        """The 76 questions of the main comparison."""
        return self.a + self.b

    @property
    def all(self) -> list[dict]:
        """The 76 and the three described only."""
        return self.main + self.cases


def canonical_sha256(frozen: object) -> str:
    text = json.dumps(frozen, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load(folder: Path, name: str) -> dict:
    return json.loads((folder / name).read_text(encoding="utf-8"))


def load_sets(folder: Path = FOLDER) -> Sets:
    """Both sets, refused unless they are the frozen ones and hold what Erhan exported."""
    held = {name: load(folder, name) for name in FROZEN}
    for name, frozen in held.items():
        if canonical_sha256(frozen) != FROZEN[name]:
            raise SystemExit(f"refused: {name} is not the frozen set")
        exported = (folder / name.replace("set-", "export-")).read_bytes()
        if hashlib.sha256(exported).hexdigest() != frozen["export_sha256"]:
            raise SystemExit(f"refused: the export beside {name} is another one")
    a = [q | {"set": "A"} for q in held["set-a.json"]["questions"]]
    b = [q | {"set": "B"} for q in held["set-b.json"]["questions"]]
    return Sets(a, [q for q in b if q["in_main_comparison"]], [q for q in b if not q["in_main_comparison"]])


def query(question: Mapping) -> str:
    """What every arm is asked: the question, with number and official designation if it names a position."""
    if not question["position"]:
        return question["question"]
    return f"{question['question']} (Position {question['position']}, {question['designation']})"


def filed(question: Mapping) -> str:
    """The number the passages of the question's own section are filed under."""
    number = question["section"].split()[1]
    return number.split(".")[0] if question["edition"] == JOINED_CHAPTER else number


# --- texts and places --------------------------------------------------------------------------------


def squash(text: str) -> str:
    """The comparison of texts: NFC, without white space and hyphens. Nothing else is levelled."""
    return _BLANK_OR_HYPHEN.sub("", unicodedata.normalize("NFC", text))


def places(passages: Iterable[Mapping], section: str, text: str, *, markers: bool = True) -> list[Place]:
    """Where a sentence stands in its own section: for each occurrence the passages it needs, in order.

    With ``markers=False`` the small digits of footnote markers are left out on both sides (the product's
    cut takes them out of the text)."""

    def form(value: str) -> str:
        return squash(value if markers else _MARKER.sub("", value))

    run, spans = "", []
    for p in passages:
        if p["section"] == section:
            body = form(p["text"])
            spans.append((len(run), len(run) + len(body), p["id"]))
            run += body
    wanted, found = form(text), []
    at = run.find(wanted) if wanted else -1
    while at >= 0:
        found.append(tuple(pid for start, end, pid in spans if start < at + len(wanted) and end > at))
        at = run.find(wanted, at + 1)
    return found


def rank(where: Sequence[Place], ranking: Sequence[str]) -> int | None:
    """The rank at which the sentence is whole: that of its last passage, at its best place."""
    at = {pid: n for n, pid in enumerate(ranking, start=1)}
    whole = [max(at[pid] for pid in place) for place in where if all(pid in at for pid in place)]
    return min(whole, default=None)


def complete(sentences: Sequence[Sequence[Place]], ranking: Sequence[str], k: int) -> bool:
    return all((r := rank(where, ranking)) is not None and r <= k for where in sentences)


def recall(sentences: Sequence[Sequence[Place]], ranking: Sequence[str], k: int) -> Fraction:
    ranks = [rank(where, ranking) for where in sentences]
    return Fraction(sum(r is not None and r <= k for r in ranks), len(ranks))


# --- the comparison of two arms ----------------------------------------------------------------------


def by_section(rows: Sequence[Mapping], arm: str, base: str = "H") -> dict[str, Fraction]:
    """Per section the mean of complete(arm) - complete(base) over its questions."""
    grouped: dict[str, list[int]] = {}
    for r in rows:
        grouped.setdefault(r["section"], []).append(int(r[arm]) - int(r[base]))
    return {section: Fraction(sum(v), len(v)) for section, v in grouped.items()}


def signs(values: Mapping[str, Fraction]) -> tuple[int, int, int]:
    """Sections won, lost and tied."""
    v = list(values.values())
    return sum(x > 0 for x in v), sum(x < 0 for x in v), sum(x == 0 for x in v)


def sign_test(won: int, lost: int) -> Fraction:
    """The exact two-sided p of the sign test over the won and lost sections."""
    n = won + lost
    return min(Fraction(1), Fraction(2 * sum(comb(n, i) for i in range(min(won, lost) + 1)), 2**n))


def holm(p: Mapping[str, Fraction]) -> dict[str, Fraction]:
    """Holm's step-down adjustment."""
    out, before = {}, Fraction(0)
    for n, name in enumerate(sorted(p, key=lambda k: p[k])):
        before = max(before, min(Fraction(1), (len(p) - n) * p[name]))
        out[name] = before
    return {name: out[name] for name in p}


def interval(rows: Sequence[Mapping], arm: str, base: str, seed: int, draws: int) -> tuple[list[int], list[float]]:
    """95 % percentile intervals of the difference in complete questions, whole sections drawn with
    replacement: in questions, and in points of the questions drawn."""
    grouped: dict[str, list[int]] = {}
    for r in rows:
        grouped.setdefault(r["section"], []).append(int(r[arm]) - int(r[base]))
    sections = [(sum(grouped[s]), len(grouped[s])) for s in sorted(grouped)]
    dice = random.Random(seed)
    counts, points = [], []
    for _ in range(draws):
        drawn = [sections[int(dice.random() * len(sections))] for _ in sections]
        total = sum(d for d, _ in drawn)
        counts.append(total)
        points.append(100 * total / sum(n for _, n in drawn))
    counts.sort()
    points.sort()
    low, high = max(0, draws * 25 // 1000 - 1), draws * 975 // 1000 - 1
    return [counts[low], counts[high]], [round(points[low], 1), round(points[high], 1)]


def compare(rows: Sequence[Mapping], arm: str, base: str = "H", *, seed: int, draws: int = DRAWS) -> dict:
    """One arm against another on complete questions, with the section as the unit."""
    won, lost, tied = signs(by_section(rows, arm, base))
    difference = sum(int(r[arm]) - int(r[base]) for r in rows)
    in_questions, in_points = interval(rows, arm, base, seed, draws)
    return {
        "won": won,
        "lost": lost,
        "tied": tied,
        "differing": won + lost,
        "fewer_than_six_differ": won + lost < 6,
        "p": round(float(sign_test(won, lost)), 6),
        "difference": difference,
        "interval": in_questions,
        "difference_points": round(100 * difference / len(rows), 1),
        "interval_points": in_points,
        "questions_won": [r["id"] for r in rows if r[arm] and not r[base]],
        "questions_lost": [r["id"] for r in rows if r[base] and not r[arm]],
    }


def judged(facts: Mapping) -> str:
    """Rule 4 of addendum 1: ``better``, ``worse`` or ``open``."""
    if facts["p_holm"] >= LEVEL:
        return "open"
    if facts["lost"] > facts["won"]:
        return "worse"
    enough = facts["complete10"] >= facts["complete10_H"]
    no_set_loses = all(s["lost"] <= s["won"] for s in facts["by_set"].values())
    return "better" if facts["won"] > facts["lost"] and enough and no_set_loses else "open"


def decide(facts: Mapping[str, Mapping]) -> str:
    """Rule 5 of addendum 1: the arm to recommend; H stays unless another is clearly better."""
    better = [arm for arm in ("K", "R") if judged(facts[arm]) == "better"]
    return max(better, key=lambda arm: facts[arm]["complete5"], default="H")  # on a tie the first: K


# --- the lookup (rules of 24 December) ----------------------------------------------------------------


def names(text: str, question: Mapping) -> bool:
    """product_evidence.names: by number, or by a designation of 6 to 40 characters."""
    if re.search(rf"(?<![\d.]){re.escape(question['position'])}(?![\d])", text):
        return True
    designation = question["designation"].strip()
    return 6 <= len(designation) <= MOST_SHORT_DESIGNATION and designation.casefold() in text.casefold()


def section_text(section: Mapping) -> str:
    return " ".join([section["number"], section["title"], *(s["text"] for s in section["sentences"])])


def chapters(edition: Mapping) -> dict[str, str]:
    """Chapter number to its printed heading, which stands before the heading of its first section."""
    out = {}
    for p in edition["passages"]:
        found = re.match(r"(\d)\. (.+?) \1\.1 ", p["text"])
        if found:
            out.setdefault(found[1], f"{found[1]}. {found[2]}")
    return out


def looked_up(edition: Mapping, question: Mapping) -> tuple[list[dict], bool]:
    """The whole sections that name the position, and whether any does (else the whole commentary)."""
    named = [s for s in edition["sections"] if question["position"] and names(section_text(s), question)]
    return (named, True) if named else (list(edition["sections"]), False)


def named_by(edition: Mapping, question: Mapping) -> str:
    texts = [section_text(s) for s in edition["sections"]]
    if any(names(t, question | {"designation": ""}) for t in texts):
        return "number"
    return "designation" if any(names(t, question) for t in texts) else "none"


def handed(edition: Mapping, question: Mapping, way: str, ranking: Sequence[str], k: int) -> dict:
    """What one way hands on for a question: words, marked and unmarked sentences, sections."""
    own, marked = filed(question), {e["sentence"]: e["text"] for e in question["evidence"]}
    if way in ("N", "G"):
        sections, named = looked_up(edition, question) if way == "N" else (list(edition["sections"]), False)
        head = chapters(edition)
        above = {n.split(".")[0] for n in (s["number"] for s in sections) if "." in n}
        words = sum(len(section_text(s).split()) for s in sections) + sum(len(head[c].split()) for c in above)
        whole = {(s["number"], x["sid"]) for s in sections for x in s["sentences"]}
        shown = {s["number"]: len(s["sentences"]) for s in sections}
    else:
        top, named = ranking[:k], None
        held = {p["id"]: p for p in edition["passages"]}
        words = sum(len(held[pid]["text"].split()) for pid in top)
        whole = {
            (s["number"], x["sid"])
            for s in edition["sections"]
            for x in s["sentences"]
            if (r := rank(places(edition["passages"], s["number"], x["text"]), top)) is not None and r <= k
        }
        shown = dict(Counter(held[pid]["section"] for pid in top))
    found = [sid for sid in marked if (own, sid) in whole]
    return {
        "complete": len(found) == len(marked),
        "found": len(found),
        "found_sentences": found,
        "words": words,
        "marked_words": sum(len(marked[sid].split()) for sid in found),
        "unmarked_sentences": len(whole) - len(found),
        "sections": shown,
        "named": named,
    }


def way_summary(rows: Sequence[Mapping], of: Mapping[str, Mapping]) -> dict:
    """One way over some questions of set A."""
    mine = [of[q["id"]] for q in rows]
    words = [m["words"] for m in mine]
    return {
        "questions": len(mine),
        "complete": sum(m["complete"] for m in mine),
        "sentences_found": sum(m["found"] for m in mine),
        "sentences": sum(len(q["evidence"]) for q in rows),
        "words_median": statistics.median(words),
        "words_largest": max(words),
        "marked_share": round(100 * sum(m["marked_words"] for m in mine) / sum(words), 1),
        "unmarked_sentences": sum(m["unmarked_sentences"] for m in mine),
        "unmarked_sentences_median": statistics.median(m["unmarked_sentences"] for m in mine),
    }


def lookup(sets: Sets, texts: Mapping, rankings: Mapping) -> dict:
    """Evaluation 3 of 24 December on set A, and the description of the lookup on set B."""
    ways = {"S5": ("H", 5), "S10": ("H", 10), "R5": ("R", 5), "N": (None, 0), "G": (None, 0)}
    of = {
        way: {q["id"]: handed(texts[q["edition"]], q, way, rankings.get((q["id"], arm), ()), k) for q in sets.main}
        for way, (arm, k) in ways.items()
    }
    by_name = {q["id"]: named_by(texts[q["edition"]], q) for q in sets.main if q["position"]}
    groups = {
        "all": sets.a,
        "prepared": [q for q in sets.a if q["group"] == "prepared"],
        "added": [q for q in sets.a if q["group"] == "added"],
        "refused_application": [q for q in sets.a if q["refused_application"]],
        "named_by_number": [q for q in sets.a if by_name[q["id"]] == "number"],
        "named_by_designation_only": [q for q in sets.a if by_name[q["id"]] == "designation"],
        "not_named": [q for q in sets.a if by_name[q["id"]] == "none"],
    }
    rows = [
        {"id": q["id"], "section": q["section"], "group": q["group"], "N": of["N"][q["id"]]["complete"],
         "S10": of["S10"][q["id"]]["complete"]}
        for q in sets.a
    ]
    main = compare(rows, "N", "S10", seed=SEED_LOOKUP)
    in_groups = {}
    for group in ("prepared", "added"):
        mine = [r for r in rows if r["group"] == group]
        in_groups[group] = {
            "won": sum(r["N"] and not r["S10"] for r in mine),
            "lost": sum(r["S10"] and not r["N"] for r in mine),
        }
    main["by_group"] = in_groups
    main["clearly_better"] = (
        main["p"] < LEVEL and main["won"] > main["lost"] and all(g["lost"] <= g["won"] for g in in_groups.values())
    )
    summary = {way: {g: way_summary(q, of[way]) for g, q in groups.items() if q} for way in ways}
    enough = [way for way in ways if summary[way]["all"]["complete"] >= 38]
    several = {
        q["id"]: list(of["N"][q["id"]]["sections"])
        for q in sets.a
        if of["N"][q["id"]]["named"] and len(of["N"][q["id"]]["sections"]) > 1
    }
    five = {
        q["id"]: {
            "position": q["position"],
            "own_section": filed(q),
            "handed": {way: {k: of[way][q["id"]][k] for k in ("complete", "found", "sections")} for way in ways if way != "G"},
        }
        for q in sets.a
        if (q["edition"], q["position"]) in {("2024-07-01", "1368.00"), ("2025-07-01", "1619.00")}
    }
    with_position = [q for q in sets.b if q["position"]]
    return {
        "ways": summary,
        "N_against_S10": main,
        "recommended_input": min(enough, key=lambda way: summary[way]["all"]["words_median"], default=None),
        "complete_for_38": enough,
        "groups": {g: [q["id"] for q in qs] for g, qs in groups.items() if g != "all"},
        "several_sections": several,
        "five_cases": five,
        "set_b": {
            "without_position_whole_commentary": sum(not q["position"] for q in sets.b),
            "with_position_questions": len(with_position),
            "with_position_complete": sum(of["N"][q["id"]]["complete"] for q in with_position),
            "with_position": {
                q["id"]: {"named_by": by_name[q["id"]], **{k: of["N"][q["id"]][k] for k in ("complete", "sections", "named")}}
                for q in with_position
            },
        },
        "missing": {
            way: {
                q["id"]: [e["sentence"] for e in q["evidence"] if e["sentence"] not in of[way][q["id"]]["found_sentences"]]
                for q in sets.a
                if not of[way][q["id"]]["complete"]
            }
            for way in ways
        },
    }


# --- the three rankings (addenda 1 and 2) --------------------------------------------------------------


def located(q: Mapping, edition: Mapping, cut: str) -> list[list[Place]]:
    """The places of each marked sentence of a question; a missing one stops the count."""
    out = []
    for e in q["evidence"]:
        where = places(edition[cut], filed(q), e["text"])
        if not where and cut == "product_passages":
            where = places(edition[cut], filed(q), e["text"], markers=False)
        if not where:
            raise SystemExit(f"stop: {q['id']} {e['sentence']} does not stand in its own section ({cut})")
        out.append(where)
    return out


def rankings_of(sets: Sets, texts: Mapping, rankings: Mapping, cut: str = "passages") -> dict:
    """K, H and R by the rules of addendum 1, on the measured passages or on the product's cut."""
    where = {q["id"]: located(q, texts[q["edition"]], cut) for q in sets.main}

    def done(k: int, chosen: Sequence[Mapping]) -> list[dict]:
        return [
            {"id": q["id"], "set": q["set"], "section": q["section"]}
            | {arm: complete(where[q["id"]], rankings[q["id"], arm], k) for arm in ARMS}
            for q in chosen
        ]

    at5, at10 = done(5, sets.main), done(10, sets.main)
    facts = {}
    p = holm({arm: sign_test(*signs(by_section(at5, arm))[:2]) for arm in ("K", "R")})
    for arm in ("K", "R"):
        facts[arm] = compare(at5, arm, seed=SEED) | {
            "p_holm": round(float(p[arm]), 6),
            "complete5": sum(r[arm] for r in at5),
            "complete10": sum(r[arm] for r in at10),
            "complete10_H": sum(r["H"] for r in at10),
            "by_set": {
                s: {
                    "won": sum(r[arm] and not r["H"] for r in at5 if r["set"] == s),
                    "lost": sum(r["H"] and not r[arm] for r in at5 if r["set"] == s),
                }
                for s in ("A", "B")
            },
        }
        facts[arm]["verdict"] = judged(facts[arm] | {"p_holm": p[arm]})
    several = {q["id"] for q in sets.main if len(q["evidence"]) > 1}
    long = {name for name, e in texts.items() if len(e[cut]) > 10}
    parts = {
        "all": sets.main,
        "set_a": sets.a,
        "set_b": sets.b,
        "a_prepared": [q for q in sets.a if q["group"] == "prepared"],
        "a_added": [q for q in sets.a if q["group"] == "added"],
        "b_without_position": [q for q in sets.b if not q["position"]],
        "b_position_not_in_evidence": [q for q in sets.b if q["position"] and not q["position_in_evidence"]],
        "one_sentence": [q for q in sets.main if q["id"] not in several],
        "several_sentences": [q for q in sets.main if q["id"] in several],
        "sections_where_10_can_differ": [q for q in sets.main if q["edition"] in long],
    }
    counted = {
        part: {
            "questions": len(qs),
            "sections": len({q["section"] for q in qs}),
            "sentences": sum(len(q["evidence"]) for q in qs),
            **{
                f"complete{k}": {arm: sum(complete(where[q["id"]], rankings[q["id"], arm], k) for q in qs) for arm in ARMS}
                for k in (5, 10)
            },
            **{
                f"sentences{k}": {
                    arm: sum(int(recall(where[q["id"]], rankings[q["id"], arm], k) * len(q["evidence"])) for q in qs)
                    for arm in ARMS
                }
                for k in (5, 10)
            },
        }
        for part, qs in parts.items()
    }
    return {
        "parts": counted,
        "against_H": facts,
        "decision": decide({arm: f | {"p_holm": p[arm]} for arm, f in facts.items()}),
        "rule_of_2_december": reranker_rule(sets, where, rankings),
    }


def reranker_rule(sets: Sets, where: Mapping, rankings: Mapping) -> dict:
    """Mean Recall@5 of R against H up by at least 0.05, and the temporal error rate not up."""
    means = {
        part: {arm: sum(recall(where[q["id"]], rankings[q["id"], arm], 5) for q in qs) / len(qs) for arm in ARMS}
        for part, qs in {"all": sets.main, "set_a": sets.a, "set_b": sets.b}.items()
    }
    wrong = {arm: sum(pid.split("/")[0] != q["edition"] for q in sets.main for pid in rankings[q["id"], arm][:5]) for arm in ("H", "R")}
    gain = means["all"]["R"] - means["all"]["H"]
    return {
        "recall5": {part: {arm: round(float(v), 3) for arm, v in m.items()} for part, m in means.items()},
        "gain": round(float(gain), 3),
        "passages_of_another_edition_in_first_5": wrong,
        "passages_in_first_5": {arm: sum(len(rankings[q["id"], arm][:5]) for q in sets.main) for arm in ("H", "R")},
        "holds": gain >= Fraction(5, 100) and wrong["R"] <= wrong["H"],
    }


def terms(text: str) -> set[str]:
    return set(_TERM.findall(unicodedata.normalize("NFC", text).casefold()))


def overlap(questions: Sequence[Mapping]) -> dict:
    """The mean share of a question's different words that its marked sentences hold as well."""

    def share(least: int) -> float:
        shares = []
        for q in questions:
            asked = {t for t in terms(q["question"]) if least == 1 or (t.isalpha() and len(t) >= least)}
            held = terms(" ".join(e["text"] for e in q["evidence"]))
            if asked:
                shares.append(len(asked & held) / len(asked))
        return round(100 * sum(shares) / len(shares), 1)

    return {"all_words": share(1), "words_of_five_letters_or_more": share(5)}


def seconds(rows: Sequence[Mapping], counted: set[str]) -> dict:
    """Median and largest seconds per arm over the main searches of the questions that count."""
    of = {arm: [r["seconds"] for r in rows if r["form"] == "main" and r["arm"] == arm and r["question"] in counted] for arm in ARMS}
    return {arm: {"median": round(statistics.median(v), 3), "largest": round(max(v), 3)} for arm, v in of.items() if v}


# --- what needs no search ------------------------------------------------------------------------------


def checks(sets: Sets, texts: Mapping) -> dict:
    """The lists of addendum 2, D and F, counted from the sets and the passages."""
    for q in sets.all:
        edition = texts[q["edition"]]
        if q["source_sha256"] != edition["source_sha256"]:
            raise SystemExit(f"stop: {q['id']} was marked on another file")
        (section,) = [s for s in edition["sections"] if s["number"] == filed(q)]
        read = {s["sid"]: s for s in section["sentences"]}
        for e in q["evidence"]:
            held = read.get(e["sentence"])
            if held is None or squash(held["text"]) != squash(e["text"]) or held["page"] != e["pdf_page"]:
                raise SystemExit(f"stop: {q['id']} {e['sentence']} is not the sentence of its section")
    where = {q["id"]: located(q, texts[q["edition"]], "passages") for q in sets.all}
    in_product = {q["id"]: located(q, texts[q["edition"]], "product_passages") for q in sets.all}
    needed = {n: sorted({pid for w in ws for pid in w[0]}) for n, ws in where.items()}
    main = [q["id"] for q in sets.main]
    elsewhere = [
        f"{q['id']} {e['sentence']}"
        for q in sets.all
        for e in q["evidence"]
        if any(p["section"] != filed(q) and squash(e["text"]) in squash(p["text"]) for p in texts[q["edition"]]["passages"])
    ]
    per_section = Counter(q["section"] for q in sets.main)
    return {
        "passages_per_edition": {e: len(t["passages"]) for e, t in texts.items()},
        "product_passages_per_edition": {e: len(t["product_passages"]) for e, t in texts.items()},
        "questions": {"set_a": len(sets.a), "set_b_main": len(sets.b), "described_only": [q["id"] for q in sets.cases]},
        "sections": len(per_section),
        "sections_of_set_a": len({q["section"] for q in sets.a}),
        "sections_with_one_two_three_questions": [Counter(per_section.values())[n] for n in (1, 2, 3)],
        "sections_where_10_can_differ": len({s for s in per_section if len(texts[s.split()[0]]["passages"]) > 10}),
        "sentences": {"set_a": sum(len(q["evidence"]) for q in sets.a), "set_b_main": sum(len(q["evidence"]) for q in sets.b)},
        "several_sentences": {"set_a": sum(len(q["evidence"]) > 1 for q in sets.a), "set_b_main": sum(len(q["evidence"]) > 1 for q in sets.b)},
        "all_in_one_passage": sum(len(needed[n]) == 1 for n in main),
        "in_two_passages": {n: needed[n] for n in main if len(needed[n]) == 2},
        "in_more_passages": {n: needed[n] for n in main if len(needed[n]) > 2},
        "split_sentences": [
            f"{q['id']} {e['sentence']}" for q in sets.all for e, w in zip(q["evidence"], where[q["id"]], strict=True) if len(w[0]) > 1
        ],
        "more_than_one_place_in_own_section": [n for n, ws in where.items() if any(len(w) > 1 for w in ws)],
        "same_words_in_another_section": elsewhere,
        "sentences_the_sections_hold_but_no_passage": [
            f"{name} {s['number']} {x['sid']}"
            for name, t in texts.items()
            for s in t["sections"]
            for x in s["sentences"]
            if not places(t["passages"], s["number"], x["text"])
        ],
        "marked_sentences_found_in_the_product_cut": sum(len(w) for w in in_product.values()),
    }


# --- all of it -----------------------------------------------------------------------------------------


def read_rankings(folder: Path, sets: Sets, texts: Mapping) -> tuple[dict, dict, dict, dict]:
    """The committed rankings by question and arm: measured, bare question, product's cut; and the seconds of the 76."""
    record = load(folder, "rankings.json")
    for name, value in record["files_sha256"].items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != value:
            raise SystemExit(f"stop: {name} is not the file the run read")
    known = {q["id"]: q for q in sets.all}
    main, bare, product = {}, {}, {}
    for r in record["rows"]:
        q = known[r["question"]]
        cut = "product_passages" if r["form"] == "product" else "passages"
        if sorted(r["ranking"]) != sorted(p["id"] for p in texts[q["edition"]][cut]):
            raise SystemExit(f"stop: {r['question']} {r['arm']}: not every passage exactly once")
        if r["query"] != (q["question"] if r["form"] == "bare" else query(q)):
            raise SystemExit(f"stop: {r['question']} was asked something else")
        target = {"main": main, "bare": bare, "product": product}[r["form"]]
        if target.setdefault((r["question"], r["arm"]), r["ranking"]) is not r["ranking"]:
            raise SystemExit(f"stop: {r['question']} {r['arm']} was ranked twice")
    if set(main) != {(n, arm) for n in known for arm in ARMS} or set(bare) != {(q["id"], "H") for q in sets.a}:
        raise SystemExit("stop: a ranking is missing")
    # where the product cuts an edition into the same passages, its ranking is the measured one
    same = {e for e, t in texts.items() if t["passages"] == t["product_passages"]}
    for (n, arm), ranking in main.items():
        if known[n]["edition"] in same:
            product[n, arm] = ranking
    if set(product) != set(main):
        raise SystemExit("stop: a ranking on the product's cut is missing")
    return main, bare, product, seconds(record["rows"], {q["id"] for q in sets.main})


def results(folder: Path = FOLDER) -> dict:
    """Every number, from the committed files alone."""
    sets, texts = load_sets(folder), load(folder, "texts.json")["editions"]
    main, bare, product, clock = read_rankings(folder, sets, texts)

    def ranks(q: Mapping, given: Mapping, cut: str = "passages") -> list[dict]:
        return [
            {"sentence": e["sentence"], **{arm: rank(w, given[q["id"], arm]) for arm in ARMS if (q["id"], arm) in given}}
            for e, w in zip(q["evidence"], located(q, texts[q["edition"]], cut), strict=True)
        ]

    bare_places = {q["id"]: located(q, texts[q["edition"]], "passages") for q in sets.a}
    return {
        "schema": "search-questions-results/1",
        "checks": checks(sets, texts),
        "rankings": rankings_of(sets, texts, main),
        "product_cut": rankings_of(sets, texts, product, "product_passages"),
        "lookup": lookup(sets, texts, main),
        "bare_question_H": {
            f"complete{k}": sum(complete(bare_places[q["id"]], bare[q["id"], "H"], k) for q in sets.a) for k in (5, 10)
        },
        "word_overlap": {"set_a": overlap(sets.a), "set_b": overlap(sets.b)},
        "seconds": clock,
        "ranks": {q["id"]: ranks(q, main) for q in sets.all},
    }


def main() -> int:
    counted = json.dumps(results(), ensure_ascii=False, indent=1) + "\n"
    path = FOLDER / "results.json"
    if sys.argv[1:] == ["write"]:
        path.write_text(counted, encoding="utf-8")
    elif sys.argv[1:]:
        raise SystemExit(__doc__)
    if not path.exists() or path.read_text(encoding="utf-8") != counted:
        print("results.json is not what the committed files give")
        return 1
    print("results.json is what the committed files give")
    return 0


if __name__ == "__main__":
    sys.exit(main())
