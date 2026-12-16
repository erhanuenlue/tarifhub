"""The second judge's tables as text (#184): every table of ``judge_eval.report`` in Markdown, so no
figure on the evidence page is typed by hand. Three values in a cell are the three passes."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

ROUTE = {"claude": "Claude", "local": "Local"}
PART = {"written": "written", "altered": "altered", "all": "all", "sheet": "sheet"}
READING = {"own": "own", "on_top": "on top", "in_place": "in place"}


def table(head: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    """One Markdown table."""
    lines = [head, ["---"] * len(head), *rows]
    return "\n".join("| " + " | ".join(str(c) for c in line) + " |" for line in lines)


def passes(values: Sequence[object]) -> str:
    """The values of the passes in order, once when they agree in all of them."""
    texts = [str(v) for v in values]
    return texts[0] if len(set(texts)) == 1 else " / ".join(texts)


def counts(cells: Sequence[Mapping]) -> str:
    """``k of n`` per pass, with the interval in percent where the denominator allows one."""
    (n,) = {c["n"] for c in cells} if len({c["n"] for c in cells}) == 1 else (None,)
    if n is None:  # the denominator differs between the passes (a precision)
        return passes([_one(c) for c in cells])
    said = f"{passes([c['k'] for c in cells])} of {n}"
    if "wilson" not in cells[0]:
        return said
    return f"{said} ({passes([_interval(c) for c in cells])} %)"


def _one(cell: Mapping) -> str:
    said = f"{cell['k']} of {cell['n']}"
    return f"{said} ({_interval(cell)} %)" if "wilson" in cell else said


def _interval(cell: Mapping) -> str:
    low, high = cell["wilson"]
    return f"{low * 100:.0f} to {high * 100:.0f}"


def _merged(cells: Sequence[Mapping[str, int]]) -> str:
    """Counts by name, each name with its passes."""
    names = sorted({name for c in cells for name in c})
    return ", ".join(f"{n} {passes([c.get(n, 0) for c in cells])}" for n in names) or "none"


def markdown(report: Mapping) -> str:
    """Every table of a set, each under its heading."""
    level = report["statement_level"]
    cells = [
        (route, part, variant, reading, cell)
        for route, of_route in level.items()
        for part, of_part in of_route.items()
        for variant, of_variant in of_part.items()
        for reading, cell in of_variant.items()
        if any(c["n"] for c in (cell["passes"][0]["false_releases"], cell["stability"]))
    ]
    waiting = report["not_complete"]
    out = [
        f"Not in the tables, because not every call has an answer yet: {', '.join(waiting)}.\n"
    ] * bool(waiting)

    def add(title: str, head: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
        out.append(f"### {title}\n\n{table(head, rows)}\n")

    for reading, title in (
        ("own", "The variant's own decision"),
        ("on_top", "On top of today's gate"),
        ("in_place", "In the place of today's judges"),
    ):
        add(
            title,
            (
                "Route",
                "Statements",
                "Variant",
                "False releases",
                "False withholdings",
                "Precision of the releases",
                "Same decision in all passes",
            ),
            [
                (
                    ROUTE[r],
                    PART[p],
                    v,
                    counts([c["false_releases"] for c in cell["passes"]]),
                    counts([c["false_withholdings"] for c in cell["passes"]]),
                    counts([c["precision"] for c in cell["passes"]]),
                    counts([cell["stability"]]),
                )
                for r, p, v, rd, cell in cells
                if rd == reading
            ],
        )
    whole = [c for c in cells if c[3] == "own" and c[1] in ("all", "sheet")]
    add(
        "False releases over distinct texts (own decision)",
        ("Route", "Variant", "False releases"),
        [
            (ROUTE[r], v, counts([c["false_releases_distinct_texts"] for c in cell["passes"]]))
            for r, _, v, _, cell in whole
        ],
    )
    add(
        "False releases by defect (own decision)",
        ("Route", "Defect", *dict.fromkeys(v for _, _, v, *_ in whole)),
        _by_defect(whole),
    )
    add(
        "Why supported statements were withheld (own decision)",
        ("Route", "Variant", "Group of causes"),
        [
            (ROUTE[r], v, _merged([c["withheld_by_group"] for c in cell["passes"]]))
            for r, _, v, _, cell in whole
        ],
    )
    add(
        "Diagnosis: Erhan's label against the judge's verdict",
        (
            "Route",
            "Statements",
            "Variant",
            "Label",
            "belegt",
            "teilweise",
            "unbelegt",
            "no verdict",
        ),
        [
            (
                ROUTE[r],
                PART[part],
                v,
                label,
                *(
                    passes([p[label][c] for p in runs])
                    for c in ("belegt", "teilweise", "unbelegt", "none")
                ),
            )
            for v, r, part, runs in _cells(report["diagnosis"])
            for label in runs[0]
        ],
    )
    add(
        "Technical errors and quotes",
        (
            "Route",
            "Statements",
            "Variant",
            "Calls",
            "No usable verdict",
            "Quotes",
            "Withheld for a quote",
        ),
        [
            (
                ROUTE[r],
                PART[part],
                v,
                passes([c["calls"] for c in runs]),
                _merged([c["no_usable_verdict"] for c in runs]),
                _merged([c["quotes"] for c in runs]),
                passes([c["withheld_for_a_quote"] for c in runs]),
            )
            for v, r, part, runs in _cells(report["technical"])
        ],
    )
    add(
        "Form b: overall «belegt» against its own checks",
        (
            "Route",
            "Statements",
            "Variant",
            "Overall «belegt»",
            "Of these contradicted",
            "Contradicted and insufficiently supported",
            "Stricter reading: false releases",
            "Stricter reading: false withholdings",
        ),
        [
            (
                ROUTE[r],
                PART[part],
                v,
                passes([c["belegt"] for c in runs]),
                passes([len(c["contradicted"]) for c in runs]),
                passes([sum(x["label"] != "supported" for x in c["contradicted"]) for c in runs]),
                *(
                    counts([c["stricter_reading"][k] for c in runs])
                    for k in ("false_releases", "false_withholdings")
                ),
            )
            for v, r, part, runs in _cells(report["contradictions"])
        ],
    )
    add(
        "Objections to statements the code confirmed from the brief",
        ("Route", "Statements", "Variant", "Withheld"),
        [
            (
                ROUTE[r],
                PART[part],
                v,
                f"{passes([c['withheld'] for c in runs])} of {runs[0]['code_confirmed']}",
            )
            for v, r, part, runs in _cells(report["objections_to_code"])
        ],
    )
    fields = ("both", "only_left", "only_right", "neither")
    add(
        "Fixed pairs: who withholds (own decisions)",
        ("Pair (left, right)", "Route", "Statements", "Both", "Only left", "Only right", "Neither"),
        [
            (
                name.replace("-", ", "),
                ROUTE[r],
                said,
                *(passes([p[k][f] for p in runs]) for f in fields),
            )
            for name, routes in report["pairs"].items()
            for r, runs in routes.items()
            for k, said in (
                ("caught", "insufficiently supported"),
                ("lost", "supported"),
            )
        ],
    )
    out.append(_rules(report))
    if "h5" in report:
        add(
            "H5: «teilweise» statements only one form withholds",
            ("Forms", "Claude: only a, only b", "Local: only a, only b", "Holds in the pass"),
            [
                (
                    pair.replace("-", ", "),
                    *(
                        ", ".join(passes([p[pair][r][k] for p in report["h5"]]) for k in _ONLY)
                        for r in ROUTE
                    ),
                    passes([_said(p[pair]["holds"]) for p in report["h5"]]),
                )
                for pair in report["h5"][0]
            ],
        )
    add(
        "Cost and latency",
        ("Variant", "Unit", "Number", "USD mean", "USD max", "Seconds mean", "Seconds max"),
        [
            (
                v,
                unit,
                c["n"],
                c["usd_mean"],
                *(_stored(c[k]) for k in ("usd_max", "seconds_mean", "seconds_max")),
            )
            for v, of in report["costs"].items()
            for unit, c in (
                ("call", of["per_call"]),
                *((f"call, {judge}", c) for judge, c in of.get("per_call_of", {}).items()),
                ("answer", of["per_answer"]),
            )
            if c
        ],
    )
    if "answer_level" in report:
        add(*_answers(report))
    return "\n".join(out)


def placed(page: str, name: str, text: str) -> str:
    """The page with the tables of a set between its two marks."""
    start, end = f"<!-- tables {name} -->\n", "<!-- end -->"
    before, _, rest = page.partition(start)
    _, found, after = rest.partition(end)
    if not found:
        raise ValueError(f"the page has no place for the tables of {name}")
    return f"{before}{start}\n{text}\n{end}{after}"


_ONLY = ("only_a", "only_b")


def _cells(of: Mapping) -> list[tuple]:
    """Variant, route, group of statements and the passes, in the order of the statement tables."""
    return [
        (v, r, part, of[v][r][part]) for r in ROUTE for part in PART for v in of if part in of[v][r]
    ]


def _stored(value: float | None) -> object:
    return "not stored" if value is None else value


def _said(holds: bool | None) -> str:
    return "not read (fewer than 20)" if holds is None else "yes" if holds else "no"


def _by_defect(whole: Sequence[tuple]) -> list[list[str]]:
    rows = []
    for route in dict.fromkeys(r for r, *_ in whole):
        of = [cell["passes"] for r, _, _, _, cell in whole if r == route]
        for defect in of[0][0]["false_releases_by_defect"]:
            found = [
                [p["false_releases_by_defect"].get(defect, [0, 0]) for p in runs] for runs in of
            ]
            rows.append(
                [
                    ROUTE[route],
                    defect,
                    *(f"{passes([k for k, _ in f])} of {f[0][1]}" for f in found),
                ]
            )
    return rows


def _rules(report: Mapping) -> str:
    """The rules with what each pass counted; a rule holds only when it holds in every pass."""
    rows = []
    for variant, readings in report["rules"].items():
        for reading, runs in readings.items():
            if "1" in runs[0]:
                rows.append(
                    (
                        variant,
                        READING[reading],
                        f"{_of([r['1']['originals_withheld'] for r in runs])}, "
                        f"{_of([r['1']['corrected_withheld'] for r in runs])}",
                        _every([r["1"]["holds"] for r in runs]),
                        _of([r["2"]["withheld"] for r in runs]),
                        _every([r["2"]["holds"] for r in runs]),
                        _of([r["3"]["withheld"] for r in runs]),
                        _every([r["3"]["holds"] for r in runs]),
                    )
                )
                continue
            for route in runs[0]:
                of = [r[route] for r in runs]
                fourth = ("4", "released") if "4" in of[0] else ()
                read = [k for k in (fourth, ("5", "withheld")) if k]
                rows.append(
                    (
                        variant,
                        READING[reading],
                        ROUTE[route],
                        *(
                            cell
                            for rule, counted in read
                            for cell in (
                                _of([r[rule][counted] for r in of]),
                                _every([r[rule]["holds"] for r in of]),
                            )
                        ),
                    )
                )
    if report["set"] == "s1":
        title = "Rules 1 to 3"
        head = (
            "Variant", "Reading", "1: originals, corrected withheld", "1 met", "2: withheld",
            "2 met", "3: withheld", "3 met",
        )  # fmt: skip
    else:
        fourth = ("4: «teilweise» released", "4 met") if report["set"] == "s2" else ()
        title = "Rules 4 and 5" if fourth else "Rule 5"
        head = ("Variant", "Reading", "Route", *fourth, "5: «belegt» withheld", "5 met")
    return f"### {title}\n\n{table(head, rows)}\n"


def _of(cells: Sequence[Sequence[int]]) -> str:
    return f"{passes([k for k, _ in cells])} of {cells[0][1]}"


def _every(holds: Sequence[bool | None]) -> str:
    return _said(None if None in holds else all(holds))


def _answers(report: Mapping) -> tuple[str, tuple, list]:
    keys = (
        "answers", "statements", "shown_partly", "shown_false", "answers_without_supported",
        "answers_with_nothing_shown",
    )  # fmt: skip
    return (
        "Per answer, summed over the route",
        ("Variant", "Reading", "Route", *(k.replace("_", " ") for k in keys), "retention"),
        [
            (
                v,
                READING[reading],
                ROUTE[r],
                *(passes([p["routes"][r][k] for p in runs]) for k in keys),
                _of([p["routes"][r]["retention"] for p in runs]),
            )
            for v, readings in report["answer_level"].items()
            for reading, runs in readings.items()
            for r in ROUTE
        ],
    )
