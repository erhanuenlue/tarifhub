"""Compares the evidence page on data set V2 with the committed files, and those with the runs.

    python3 tools/commentary_rag/extractor_v2_recount.py          # exit 1 on any difference
    python3 tools/commentary_rag/extractor_v2_recount.py --write  # renew the tables of the page
    python3 tools/commentary_rag/extractor_v2_recount.py --from-runs <runs folder>

The last form counts, from the answers and data files that are not committed, how often each span was
written (``written-spans.json``) and what the sentences nobody judged hold (``not-judged.json``).

Every form first compares the freeze record, and the files it lists under ``files`` and ``code_at_run``,
with those of the runs (:func:`frozen_changes`). Split, prompt and template are left to ``verify_freeze``.

Sources: the reports, logs and the sheet check in ``results/2026-12-23-z3-dataset-v2/``, the ledger, the
marks, the hand-check page and the freeze file. A table of the page stands between
``<!-- recount: name -->`` and ``<!-- /recount -->``, once, and must be the one this script builds. In the
text, every sentence part of :func:`phrases` must stand on the page; the verdict comes from the report and
the rule from the freeze record. After these parts, the tables and what ``_NOT_COUNTED`` lists (code,
links, dates, names, the times of the commits) are taken out, no digit and no verdict may be left: a
number nobody counts is a difference too. What the page says in words alone is compared only as far as
:func:`facts` goes.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extractor_dataset_v2 as v2
import extractor_v2_decision as dec

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results" / "2026-12-23-z3-dataset-v2"
REPEAT = HERE / "results" / "2026-12-12-z3-repeat"
RUN_COMMIT = "4651dcf9"
FREEZE_SHA256 = "b4668745418343574ac2c180ec5571212802472da6d9b9d06aa4e7c9d11aebae"  # on RUN_COMMIT
PAGE = HERE.parents[1] / "docs" / "evidence" / "2026-12-23-z3-dataset-v2.md"
ARMS = ("base", *(f"{v}-seed-{s}" for v in dec.VERSIONS for s in dec.SEEDS))
LABEL = {"base": "base model", "regex": "regex"} | {
    f"{v}-seed-{s}": f"{v.upper()} seed {s}" for v in dec.VERSIONS for s in dec.SEEDS
}
CONTROLS = {
    "ganzer_satz": "whole sentence",
    "erste_100": "first 100 characters",
    "regel_v1": "rule E of V1",
    "regel_neu": "corrected rule E",
}
ENGLISH = {
    "besser": "better",
    "nicht besser": "not better",
    "nicht entscheidbar": "not decidable",
}
FIELDS = {
    "beleg": "Evidence span",
    "begruendung": "Reason span",
    "geaendert": "Label (changed or not)",
    "art": "`art`",
    "tp": "TP values",
}


def data(path: Path) -> dict:
    """One committed JSON file."""

    return json.loads(path.read_text(encoding="utf-8"))


def table(head: list[str], rows: list[list[object]]) -> str:
    """A Markdown table; every column after the first is aligned to the right."""

    lines = [head, ["---", *["---:"] * (len(head) - 1)], *rows]
    return "\n".join("| " + " | ".join(str(c) for c in line) + " |" for line in lines)


def f2(value: float) -> str:
    """Two decimals."""

    return f"{value:.2f}"


def f3(value: float) -> str:
    """Three decimals."""

    return f"{value:.3f}"


def signed(value: float, digits: int = 2) -> str:
    """A difference with its sign; zero has none."""

    text = f"{value:+.{digits}f}"
    return text[1:] if float(text) == 0 else text


def frozen_changes() -> list[str]:
    """The freeze record, and each file it names under ``files`` or ``code_at_run``, that is not the
    one of the runs. The frozen evaluation script checks ``code_at_run`` before the runs but not when
    it writes the report, and it does not notice every edit of the record."""

    keep = f"the published result belongs to {RUN_COMMIT}: restore the file, do not renew the hash"
    out = []
    if v2.ds.sha256_file(dec.FREEZE_FILE) != FREEZE_SHA256:
        out.append(f"{dec.FREEZE_FILE.name} changed; {keep}")
    record = data(dec.FREEZE_FILE)
    out += [
        f"{name} is not the file in the freeze record ({key}); {keep}"
        for key in ("files", "code_at_run")
        for name, digest in record[key].items()
        if v2.ds.sha256_file(HERE / name) != digest
    ]
    return out


class Sources:
    """Everything the page is counted from."""

    def __init__(self, results: Path = RESULTS) -> None:
        self.report = data(results / "report.json")
        self.old = data(results / "v1-on-its-own-reference.json")
        self.published = data(REPEAT / "dev-report.json")
        self.sheets = data(results / "sheet-check.json")
        self.written = data(results / "written-spans.json")
        self.not_judged = data(results / "not-judged.json")
        self.freeze = data(dec.FREEZE_FILE)
        self.ledger = v2.load_ledger()
        self.rows = self.ledger["zeilen"]
        self.marks = v2.load_marks()
        self.proof = v2.prove(self.ledger, v2.read_hand_check(), self.marks)
        self.logs = {
            f"{v}-seed-{s}": data(results / v / f"adapter-seed-{s}" / "train-log.json")
            for v in dec.VERSIONS
            for s in dec.SEEDS
        }
        self.before = {
            s: data(REPEAT / f"adapter-seed-{s}" / "train-log.json") for s in dec.SEEDS
        }
        self.seen = {j.sentence_id for j in v2.read_hand_check()}
        self.load = (results / "logs" / "load.txt").read_text(encoding="utf-8")
        self.environment = (results / "logs" / "environment.txt").read_text(
            encoding="utf-8"
        )


def written_spans(runs: Path) -> dict:
    """Per arm, how often each evidence span was written in the development answers and in the
    answers for its own training sentences: offsets and counts, no text. Looked at after the
    result was known."""

    out = {}
    for arm in ARMS:
        version, seed = (arm[:2], arm[-1]) if arm != "base" else ("v2", None)
        folder = runs / ("base" if seed is None else f"{version}/adapter-seed-{seed}")
        out[arm] = {}
        for role, name in (("dev", "dev-answers"), ("train", "train-answers")):
            if seed is None and role == "train":
                continue
            items = dec.load_data(runs / f"data-{version}", version, role)
            sentence = {i["sentence_id"]: i for i in items}
            spans: Counter = Counter()
            for answer in dec.dr.load_answers(folder / f"{name}.jsonl"):
                item = sentence[answer["sentence_id"]]
                if not item["primary"]:
                    continue
                parsed = dec.te.to_prediction(item, answer)
                if not parsed.contract_valid:
                    continue
                for record in json.loads(answer["text"])["aenderungen"]:
                    start, end = record["beleg"]
                    outside = not 0 <= start < end <= len(item["sentence"])
                    spans[f"{start}-{end}" + (" ausserhalb" if outside else "")] += 1
            out[arm][role] = dict(sorted(spans.items(), key=lambda x: (-x[1], x[0])))
    return out


def not_judged(runs: Path) -> dict:
    """Per training sentence nobody judged, its entries and those with a reason of rule R."""

    unused = set(v2.load_ledger()["saetze"]["nicht_beurteilt"])
    return {
        i["sentence_id"]: {
            "eintraege": len(i["gold"]),
            "mit_grund": sum(g["begruendung"] is not None for g in i["gold"]),
        }
        for i in dec.load_data(runs / "data-v2", "v2", "train")
        if i["sentence_id"] in unused
    }


def tables(s: Sources) -> dict[str, str]:
    """Every table of the page, by the name in its marker."""

    return {
        "found": _found(s),
        "difference": _difference(s),
        "families": _families(s),
        "evidence": _evidence(s),
        "training": _training(s),
        "spans": _spans(s),
        "judged": _judged(s),
        "rules": _rules(s),
        "runs": _runs(s),
        "sizes": _sizes(s),
    }


def _found(s: Sources) -> str:
    n, sentences = s.report["referenz"]["eintraege"], s.report["referenz"]["saetze"]
    rows = []
    for name in ("base", *ARMS[1:], "regex"):
        arm = s.report["arme"][name]
        kind = s.report["art_vergeben"].get(name)
        rows.append(
            [
                LABEL[name],
                f"{arm['gefunden']} of {n}",
                f"{kind['gefunden']} of {n}" if kind else "not applied",
                arm["ausgegeben"],
                f"{arm['gueltig']} of {sentences}",
            ]
        )
    head = [
        "Arm",
        "Entries found",
        "Found with `art` as a string forgiven",
        "Entries given",
        "Contract-valid answers",
    ]
    return table(head, rows)


def _difference(s: Sources) -> str:
    d = s.report["entscheid"]
    n = s.report["referenz"]["eintraege"]
    arms = s.report["arme"]
    rows = []
    for seed in dec.SEEDS:
        a, b = arms[f"v1-seed-{seed}"], arms[f"v2-seed-{seed}"]
        rows.append(
            [
                f"seed {seed}",
                f"{a['gefunden']} of {n}",
                f"{b['gefunden']} of {n}",
                signed(d["differenz_je_seed"]["gefunden"][seed], 3),
                f3(a["beleg_f1"]),
                f3(b["beleg_f1"]),
                signed(d["differenz_je_seed"]["beleg_f1"][seed], 3),
            ]
        )
    means = d["mittlere_differenz"]
    rows.append(
        ["mean", "", "", signed(means["gefunden"], 3)]
        + ["", "", signed(means["beleg_f1"], 3)]
    )
    head = ["", "Found, V1", "Found, V2", "Difference"]
    return table([*head, "Evidence F1, V1", "Evidence F1, V2", "Difference"], rows)


def _families(s: Sources) -> str:
    sizes = s.report["referenz"]["eintraege_je_familie"]
    family = {
        (r["satz_id"], r["position"]): r["familie"]
        for r in s.rows
        if r["rolle"] == "dev" and r["primaer"]
    }
    rows = []
    for name in ARMS:
        hits = Counter(family[tuple(k)] for k in s.report["arme"][name]["treffer"])
        rows.append([LABEL[name], *(f"{hits[f]} of {n}" for f, n in sizes.items())])
    return table(["Arm", *(f"`{f}`" for f in sizes)], rows)


def _evidence(s: Sources) -> str:
    rows = [
        [LABEL[a], *(f3(arm[k]) for k in ("beleg_f1", "beleg_f1_ganzer_satz", "beleg_f1_erste_100"))]
        for a in (*ARMS, "regex")
        for arm in [s.report["arme"][a]]
    ]
    head = ["Arm", "Its own spans", "Whole sentence instead", "First 100 characters instead"]
    return table(head, rows)


def _training(s: Sources) -> str:
    rows = []
    for name, facts in s.report["diagnose_training"].items():
        shared, own = facts["gemeinsame_saetze"], facts["eigene_daten"]
        rows.append(
            [
                LABEL[name],
                f"{shared['mit_eintrag']} of {shared['saetze']}",
                f"{shared['gefunden']} of {shared['eintraege']}",
                f"{own['mit_eintrag']} of {own['saetze']}",
                own["ziele_mit_eintrag"],
                f"{own['gefunden']} of {own['eintraege']}",
                own["ungueltig"],
            ]
        )
    head = [
        "Adapter",
        "Shared sentences answered with an entry",
        "Entries of V2 found there",
        "Own sentences answered with an entry",
        "Own targets with an entry",
        "Own entries found",
        "Own answers not contract-valid",
    ]
    return table(head, rows)


def _spans(s: Sources) -> str:
    d = s.report["diagnose_spannen"]
    n = d["arme"]["base"]["n"]
    rows = [
        [LABEL[a], f3(x["f1"]), f3(x["f1_erste"]), f"{x['gleich']} of {n}", f"{x['gueltig']} of {n}"]
        + [f3(d["aufzaehlungen"][a]["f1"])]
        for a in ARMS
        for x in [d["arme"][a]]
    ]
    rows += [
        [f"control: {CONTROLS[c]}", f3(x["f1"]), f3(x["f1_erste"]), f"{x['gleich']} of {n}", ""]
        + [f3(d["kontrollen_aufzaehlungen"][c]["f1"])]
        for c, x in d["kontrollen"].items()
        for c in [c]
    ]
    first, others = d["arme"]["base"]["n_erste"], d["aufzaehlungen"]["base"]["n"]
    head = [
        "Who wrote the two numbers",
        f"Token F1, {n} entries",
        f"First entry of each sentence, {first}",
        "Equal to Erhan's span",
        "Valid span",
        f"Enumerations, {others} entries",
    ]
    return table(head, rows)


def changed_fields(s: Sources, day: str) -> Counter:
    """Per field, the rows of one day in which V2 differs from V1 (discarded rows apart)."""

    out: Counter = Counter()
    for r in s.rows:
        if r["tag"] != day or r["v2"] is None:
            continue
        new = v2._moved(r["v2"], -r["versatz"])
        differ = {f for f in new if new[f] != r["v1"][f]}
        if differ & {"tp_alt", "tp_neu"}:
            differ.add("tp")
        out.update(differ)
    return out


def _judged(s: Sources) -> str:
    days = (v2.FIRST_DAY, v2.SECOND_DAY)
    per_day = [changed_fields(s, d) for d in days]
    verdicts = [Counter(r["urteil"] for r in s.rows if r["tag"] == d) for d in days]
    rows = [["Rows checked", *(c.total() for c in verdicts), len(s.rows)]]
    for verdict, label in (
        (v2.CONFIRMED, "confirmed"),
        (v2.CORRECTED, "corrected"),
        (v2.DISCARDED, "discarded"),
    ):
        each = [c[verdict] for c in verdicts]
        rows.append([f"Rows {label}", *each, sum(each)])
    for field, label in FIELDS.items():
        each = [c[field] for c in per_day]
        rows.append([f"{label}: rows that differ from V1", *each, sum(each)])
    return table(["", "20 December", "22 and 23 December", "Together"], rows)


def agreement(s: Sources, field: str, rows: list[dict]) -> dict[str, tuple]:
    """Per rule or control: equal spans, rows, mean token F1 and the rows with a span of his."""

    given = [r["regeln"][field] for r in rows if r["regeln"][field] is not None]
    out = {}
    for name in CONTROLS:
        scores = [g[name]["f1"] for g in given if g[name]["f1"] is not None]
        equal = sum(g[name]["span"] == g["seine"] for g in given)
        out[name] = (equal, len(given), statistics.fmean(scores), len(scores))
    return out


def rule_rows(s: Sources) -> dict[str, list[dict]]:
    """The confirmed changes of 22 and 23 December: all, and those in sentences no row of 20
    December stands in."""

    rows = [r for r in s.rows if r["regeln"] is not None]
    return {"alle": rows, "neu": [r for r in rows if r["satz_id"] not in s.seen]}


def _rules(s: Sources) -> str:
    groups = rule_rows(s)
    evidence = agreement(s, "beleg", groups["alle"])
    fresh = agreement(s, "beleg", groups["neu"])
    reason = agreement(s, "begruendung", groups["alle"])
    rows = [
        [
            CONTROLS[c].replace("rule E of V1", "rules of V1").replace("corrected rule E", "corrected rules"),
            *(f"{e} of {n}" if k == 0 else f3(f) for e, n, f, _ in [evidence[c]] for k in (0, 1)),
            *(f"{e} of {n}" if k == 0 else f3(f) for e, n, f, _ in [fresh[c]] for k in (0, 1)),
            *(f"{e} of {n}" if k == 0 else f3(f) for e, n, f, _ in [reason[c]] for k in (0, 1)),
        ]
        for c in ("regel_v1", "regel_neu", "ganzer_satz", "erste_100")
    ]
    head = ["", "Evidence equal", "Token F1", "Evidence equal, new sentences", "Token F1"]
    return table([*head, "Reason equal", f"Token F1, {reason['regel_neu'][3]} reasons"], rows)


def _runs(s: Sources) -> str:
    rows = []
    for name, log in s.logs.items():
        train = [r["train_loss"] for r in log["losses"]["train"]]
        valid = [r["val_loss"] for r in log["losses"]["valid"]]
        sha = log["adapter_sha256"]
        seed = int(name[-1])
        same = sha == s.before[seed]["adapter_sha256"]
        rows.append(
            [
                LABEL[name],
                log["iters"],
                f"{log['wall_s']:.1f} s",
                f"{log['peak_mlx_gb']:.2f} GB",
                f"{f3(train[0])}, {f3(train[-1])}",
                f"{f3(valid[0])}, {f3(valid[-1])}",
                f"`{sha[:8]}…{sha[-4:]}`",
                ("yes" if same else "no") if name.startswith("v1") else "",
            ]
        )
    head = ["Adapter", "Steps", "Training", "Peak MLX memory", "Train loss, first and last"]
    head += ["Validation loss, before and after", "Adapter SHA-256", "Equal to 12 December"]
    return table(head, rows)


def _sizes(s: Sources) -> str:
    names = {
        "train": "Training, at most three codes (used)",
        "train_aufzaehlungen": "Training, more than three codes (not judged, not used)",
        "dev_primaer": "Development, at most three codes (the reference)",
        "dev": "Development, all",
    }
    rows = []
    for part, label in names.items():
        for version in dec.VERSIONS:
            x = s.ledger["umfang"][version][part]
            rows.append(
                [f"{label}, {version.upper()}", x["saetze"], x["ohne_aenderung"]]
                + [x["eintraege"], x["mit_grund"]]
            )
    head = ["Set", "Sentences", "Without a change", "Gold entries", "With a reason"]
    return table(head, rows)


def reason_rows(s: Sources) -> tuple[list[int], list[int]]:
    """The rows V2 keeps whose reason only V1 has, and those whose reason only V2 has."""

    kept = [r for r in s.rows if r["v2"] is not None]
    pairs = [(r["zeile"], r["v1"]["begruendung"], r["v2"]["begruendung"]) for r in kept]
    lost = [row for row, old, new in pairs if old is not None and new is None]
    gained = [row for row, old, new in pairs if old is None and new is not None]
    return lost, gained


def rule_text(s: Sources) -> list[str]:
    """The rule of the freeze record in full, one part per verdict, as the page quotes it."""

    parts = re.split(r"(?:^|(?<=\. ))(nicht besser|besser|nicht entscheidbar): ", s.freeze["rule"])
    rule = dict(zip(parts[1::2], parts[2::2], strict=True))
    if set(rule) != set(ENGLISH):
        raise ValueError("the rule does not name the three verdicts once each")
    return [f"**{verdict}:** {text.strip()}" for verdict, text in rule.items()]


def _arms(names: list[str]) -> str:
    """Arms of one version by name: "V2 seed 2", "V2 seeds 1 and 2"."""

    (version,) = {n[:2] for n in names}
    seeds = [n[-1] for n in names]
    if len(seeds) == 1:
        return f"{version.upper()} seed {seeds[0]}"
    return f"{version.upper()} seeds {_row_list(seeds)}"


def _seed_phrases(s: Sources) -> list[str]:
    """What the text says of single adapters, each named by the source and not by the text."""

    arms, long = s.report["arme"], s.report["aufzaehlungen"]
    own = {a: x["eigene_daten"] for a, x in s.report["diagnose_training"].items()}
    mine = [f"v2-seed-{x}" for x in dec.SEEDS]
    slip = s.report["art_vergeben"]["base"]["gefunden"]
    n = s.report["referenz"]["eintraege"]
    below = [a for a in mine if arms[a]["gefunden"] < slip]
    above = [a for a in mine if arms[a]["gefunden"] > slip]
    most = max(x["mit_eintrag"] for a, x in own.items() if a not in mine)
    far = [a for a in mine if own[a]["mit_eintrag"] > most]
    little = [a for a in mine if a not in far]
    (extra,) = [a for a in ARMS if arms[a]["ausgegeben"] > arms[a]["gefunden"]]
    (finder,) = [a for a in ARMS if long[a]["gefunden"]]
    (broken,) = [a for a in own if own[a]["ungueltig"]]
    if extra != broken:
        raise ValueError("the adapter with a wrong entry is not the one that hardly ever abstains")
    all_own, given, targets = (own[broken][k] for k in ("saetze", "mit_eintrag", "ziele_mit_eintrag"))
    empty, without = all_own - given - own[broken]["ungueltig"], all_own - targets
    better = [
        a
        for a in mine
        if min(arms[a]["beleg_f1_ganzer_satz"], arms[a]["beleg_f1_erste_100"])
        > arms[a]["beleg_f1"]
    ]
    first, last = dec.SEEDS[0], dec.SEEDS[-1]
    return [
        f"V1 seeds {first} to {last} (trained again as the control), V2 seeds {first} to {last}",
        f"{_arms([extra])} also names a change in the only development sentence without one",
        f"finds {slip} of {n} once the slip is forgiven: more than every V1 seed and {_arms(below)}, "
        f"fewer than {_arms(above)}",
        f"Of the seven models, only {_arms([finder])} finds anything there: "
        f"{long[finder]['gefunden']} of {long[finder]['eintraege']}",
        f"For {_arms(better)} both controls beat the adapter's own spans",
        f"{_arms(far)} answer far more of what they were trained on, {_arms(little)} as little as V1",
        f"**{_arms([broken])} hardly ever abstains.** Of its own {all_own} training sentences it answered {given} with "
        f"an entry and {own[broken]['ungueltig']} with an answer that breaks the contract. That leaves {empty} valid "
        f"empty answer{'s' * (empty != 1)}. But {without} of the {all_own} sentences have no change, so at most "
        f"{min(empty, without)} of these {without} got the right answer",
        f"The {given} answers with an entry beside {targets} targets with one",
        f"How much of its {arms[broken]['gefunden']} of {n} comes from answering almost always was not measured",
    ]


def phrases(s: Sources) -> list[str]:
    """Every part of the text that states a count, a verdict or the rule, built from the sources."""

    report, decision = s.report, s.report["entscheid"]
    arms = report["arme"]
    n = report["referenz"]["eintraege"]
    sentences = report["referenz"]["saetze"]
    found = {a: arms[a]["gefunden"] for a in arms}
    long = report["aufzaehlungen"]
    spans = report["diagnose_spannen"]
    training = report["diagnose_training"]
    controls = {c: f3(x["f1"]) for c, x in report["kontrollen_beleg"].items()}
    means = decision["mittlere_differenz"]
    v1, new = (s.ledger["umfang"][v]["train"] for v in dec.VERSIONS)
    second = [r for r in s.rows if r["tag"] == v2.SECOND_DAY]
    first = [r for r in s.rows if r["tag"] == v2.FIRST_DAY]
    corrected, gone = s.proof["label_korrigiert"], s.proof["verworfen"]
    back = sorted(
        r["zeile"] for r in s.rows if r["regeln"] and r["regeln"]["begruendung"] is None
    )
    groups = rule_rows(s)
    evidence = agreement(s, "beleg", groups["alle"])["regel_neu"]
    kept = sum(m["grund"] == v2.SAME_REASON for m in s.marks["marken"])
    seen_dev = [r for r in first if r["rolle"] == "dev" and r["primaer"]]
    written = {a: s.written[a]["dev"] for a in ("v2-seed-1", "v2-seed-2")}
    all_written = [(k, c) for w in written.values() for k, c in w.items()]
    total = sum(c for _, c in all_written)
    if any(not k.startswith("0-") for k, _ in all_written):
        raise ValueError("a V2 span does not start at 0")
    end = {
        (a, e): sum(c for k, c in written[a].items() if k.split()[0] == f"0-{e}")
        for a, e in (("v2-seed-1", 100), ("v2-seed-2", 120))
    }
    shared = training["v2-seed-0"]["gemeinsame_saetze"]
    lost, gained = reason_rows(s)
    (without,) = [z for z in lost if z not in back]
    if {m["zeile"]: m["grund"] for m in s.marks["marken"]}[without] != v2.NO_REASON:
        raise ValueError(f"row {without} lost its reason without a mark of his")
    marked = agreement(s, "begruendung", groups["alle"])["regel_neu"]
    mentions = s.sheets["zeilen"]
    unused = s.not_judged
    reasons = sum(x["mit_grund"] for x in unused.values())
    if {
        "eintraege": sum(x["eintraege"] for x in unused.values()),
        "mit_grund": reasons,
        "saetze": len(unused),
        "ohne_aenderung": 0,
    } != s.ledger["umfang"]["v2"]["train_aufzaehlungen"]:
        raise ValueError("the sentences nobody judged differ from the ledger")
    verdict = decision["urteil"]
    (h2,) = {x["verdict"] for x in report["h2_zur_illustration"].values()}
    hypothesis = s.freeze["hypothesis"]
    return [
        f"**The result is «{verdict}» ({ENGLISH[verdict]}):**",
        f"it says «{h2}» for both versions",
        *rule_text(s),
        f"The hypothesis was: {hypothesis[0].lower()}{hypothesis[1:]}",
        *_seed_phrases(s),
        f"{sentences} sentences with at most three position codes, from {len(report['referenz']['eintraege_je_familie'])} families",
        f"The gold entry (sentence and position): {n}, all of one kind",
        f"The mean gain is {f3(means['gefunden'])} in found entries and {f3(means['beleg_f1'])} in evidence F1, both above the required 0.05",
        f"The {decision['zusaetzliche_eintraege']} entries that a V2 seed finds",
        f"does not come from all {len(decision['familien_der_zusaetzlichen'])} families",
        f"Seed 0 falls from {found['v1-seed-0']} of {n} to {found['v2-seed-0']} of {n}",
        f"The two longer development sentences ({long['base']['eintraege']} entries)",
        "there are fewer than 20 gold entries and three kinds of change without any",
        f"over all {n} entries. An entry that was not found counts 0",
        "or its first 100 characters in place of the adapter's own span",
        f"the whole sentence would score {controls['ganzer_satz']}, the first 100 characters {controls['erste_100']}, "
        f"rule E of V1 {controls['regel_v1']} and the corrected rule E {controls['regel_neu']}",
        f"written with {len(seen_dev)} of these {n} entries in view",
        f"All {total} spans of V2 seeds 1 and 2 in these sentences start at 0",
        f"Seed 1 wrote 100 as the end {end['v2-seed-1', 100]} times out of {sum(written['v2-seed-1'].values())}, "
        f"and seed 2 wrote 120 {end['v2-seed-2', 120]} times out of {sum(written['v2-seed-2'].values())}",
        f"Of the {total} spans, {sum(c for k, c in all_written if 'ausserhalb' in k)} end after the end",
        f"On the {shared['saetze']} training sentences whose text is the same",
        f"their mean F1 is {f3(-spans['regel']['mittlere_differenz'])} below V1's",
        f"the mean is {f3(-spans['regel']['mittel_v2_minus_ganzer_satz'])} below the whole sentence",
        "at least 20 percent of the derived labels",
        f"Erhan checked all {len(s.rows)} labels in use, the rows of V1: {len(first)} on 20 December 2026",
        f"the other {len(second)} on 22 and 23 December",
        f"rows {_row_list(corrected)}. V1 called them unchanged",
        f"rows {_row_list(gone)}. They stand in two sentences",
        f"in rows {_row_list(back)} the reason in the sentence explains an earlier decision",
        *_sheet_phrases(s),
        f"compared the {s.sheets['geprueft']} mentions V1 calls unchanged, which cover "
        f"{len({r['position'] for r in mentions})} different positions",
        f"confirms his {len(corrected)} corrections and finds no further one",
        f"the {len(corrected)} corrected rows are change records, the sentence of rows {_row_list(gone[:2])} is gone, "
        f"and of the sentence of rows {gone[2]} and {gone[2] + 1} only the part from character "
        f"{v2.CUTS['2022-01-01/p4/n24']} on is left, with 3093.00 alone",
        "whole without 1734.01 would teach the model that 1734.01 did not change",
        f"The {len(unused)} training sentences with more than three codes",
        f"Rule R gave a reason in {sum(bool(x['mit_grund']) for x in unused.values())} of them, for {reasons} entries",
        f"(`2021-07-01/p3/n11`, {unused['2021-07-01/p3/n11']['mit_grund']} entries)",
        f"from the {len(first)} rows of 20 December",
        f"on the {len(groups['alle'])} changes he confirmed",
        f"rule E misses {evidence[1] - evidence[0]} of {evidence[1]} spans",
        f"the {len(groups['neu'])} rows whose sentence holds none of the {len(first)} rows",
        f"Left out are the {len(corrected)} corrected rows and, for the reasons, rows {_row_list(back)}",
        f"Of the {marked[1]} reason judgements, {marked[3]} mark a span; the others say that the sentence gives no reason",
        f"For {kept} of the {marked[1]} Erhan kept his answer",
        f"{n} gold entries in {len(report['referenz']['eintraege_je_familie'])} families, "
        f"{max(report['referenz']['eintraege_je_familie'].values())} of them in one family",
        f"V2's seeds find {_seeds(found, 'v2')} entries",
        f"V2 changes spans, {len(corrected)} labels and {len(gone) - 1} sentences, takes the reason out of "
        f"{len(lost)} rows it keeps and adds one in {len(gained)}",
        f"V2 has no reason where V1 had one in rows {_row_list(lost)}, and one where V1 had none in rows "
        f"{_row_list(gained)}. In row {without} Erhan marked that the sentence gives none",
        f"V2 keeps {len(s.rows) - len(gone)} of the {len(s.rows)} rows",
        f"falls from {v1['ohne_aenderung']} of {v1['saetze']} to {new['ohne_aenderung']} of {new['saetze']}",
        f"Nobody else checked the {len(s.rows)} rows",
        "misses the amendment sheet of 1778.01",
        f"more than the {len(first)} rows",
        f"which are among the {len(groups['alle'])}",
        f"V2's {_seeds(found, 'v2')} found entries and V1's "
        + _seeds({a: x["eigene_daten"]["mit_eintrag"] for a, x in training.items()}, "v1")
        + " answered training sentences",
        f"freeze version {s.freeze['version']} of {s.freeze['frozen_at'][11:19]}",
        *_order_phrases(s),
    ]


def facts(s: Sources) -> None:
    """What the text says in words: raises when a source says otherwise."""

    report, arms = s.report, s.report["arme"]
    training = {a: x["eigene_daten"] for a, x in report["diagnose_training"].items()}
    checks = {
        "one failed condition": [
            k for k, ok in report["entscheid"]["bedingungen"].items() if not ok
        ]
        == ["jeder_seed_besser"],
        "one wrong entry": {
            a: arms[a]["ausgegeben"] - arms[a]["gefunden"] for a in ARMS
        }
        == dict.fromkeys(ARMS, 0) | {"v2-seed-2": 1},
        "the regular expression finds all": arms["regex"]["gefunden"]
        == report["referenz"]["eintraege"],
        "only V2 seed 2 finds a long one": [
            a for a in ARMS if report["aufzaehlungen"][a]["gefunden"]
        ]
        == ["v2-seed-2"],
        "one of its two answers there is not valid": (
            report["aufzaehlungen"]["v2-seed-2"]["gueltig"],
            report["aufzaehlungen"]["v2-seed-2"]["saetze"],
        )
        == (1, 2),
        "H2 for both": {x["verdict"] for x in report["h2_zur_illustration"].values()}
        == {"nicht entscheidbar"},
        "three kinds without gold": len(
            report["h2_zur_illustration"]["v2"]["kinds_without_gold"]
        )
        == 3,
        "both controls beat the spans of V2 seeds 1 and 2": all(
            arms[a][c] > arms[a]["beleg_f1"]
            for a in ("v2-seed-1", "v2-seed-2")
            for c in ("beleg_f1_ganzer_satz", "beleg_f1_erste_100")
        ),
        "spans not learned, every seed lower": not report["diagnose_spannen"]["regel"][
            "gelernt"
        ]
        and all(d < 0 for d in report["diagnose_spannen"]["regel"]["differenz_je_seed"]),
        "V1 has no invalid training answer": all(
            not training[a]["ungueltig"] for a in training if a != "v2-seed-2"
        ),
        "V1 adapters reproduced": all(
            s.logs[f"v1-seed-{x}"]["adapter_sha256"] == s.before[x]["adapter_sha256"]
            for x in dec.SEEDS
        ),
        "the published V1 figures again": _without_runtime(s.old)
        == _without_runtime(s.published),
        "all runs on one commit": s.environment.startswith(f"commit {RUN_COMMIT}"),
    }
    wrong = [name for name, ok in checks.items() if not ok]
    if wrong:
        raise ValueError(f"the sources no longer say: {wrong}")


def _row_list(rows: list[int]) -> str:
    *head, last = map(str, rows)
    return f"{', '.join(head)} and {last}"


def _seeds(values: dict, version: str) -> str:
    return _row_list([values[f"{version}-seed-{x}"] for x in dec.SEEDS])


def _sheet_phrases(s: Sources) -> list[str]:
    rows = s.sheets["zeilen"]
    new = [r["position"] for r in rows if r["verschieden"].get("Deutsch") == ["neu"]]
    italian = [r["position"] for r in rows if set(r["verschieden"]) == {"Italiano"}]
    value = [r["position"] for r in rows if r["verschieden"].get("Deutsch") == ["TP"]]
    absent = [
        r["position"]
        for r in rows
        if r["verschieden"].get("Deutsch") == ["fehlt in beiden"]
    ]
    if len(new) + len(italian) + len(value) != s.sheets["verschieden"]:
        raise ValueError("the sheet check has another kind of difference")
    return [
        f"{s.sheets['gleich_in_allen_drei']} are equal in all three, and "
        f"{s.sheets['in_keiner_liste']} ({', '.join(absent)}) stands in neither list",
        f"The other {s.sheets['verschieden']} differ",
        f"{len(new)} rows name {', '.join(sorted(set(new)))}, which is new",
        f"{len(italian)} rows ({_row_list(italian)}) differ only in the Italian sheet",
        f"{len(value)} rows ({_row_list(value)}, edition of 1 July 2022) differ in the TP value",
    ]


def _order_phrases(s: Sources) -> list[str]:
    def start(step: str) -> str:
        return re.search(rf"== {step} \| start \S+T([\d:]+)Z", s.load)[1]

    return [
        f"| {start('base-generate')} | first run (base model) |",
        f"| {start('v1-train-seed-0')} | first training (V1 seed 0) |",
        f"| {re.search(r'== done . [^T]+T([0-9:]+)Z', s.load)[1]} | last run finished |",
    ]


def _without_runtime(value: object) -> object:
    if isinstance(value, dict):
        return {
            k: _without_runtime(v)
            for k, v in value.items()
            if k not in {"runtime", "runs"}
        }
    if isinstance(value, list):
        return [_without_runtime(v) for v in value]
    return value


_BLOCK = re.compile(r"<!-- recount: (\w+) -->\n(.*?)<!-- /recount -->", re.S)
_MONTH = r"(?:January|July|August|November|December)"
_NOT_COUNTED = (
    r"```.*?```",  # commands
    r"\]\([^)]*\)",  # link targets
    r"`[^`]*`",  # code, commits, file names
    rf"\b\d{{1,2}}(?: and \d{{1,2}})? {_MONTH}(?: \d{{4}})?",
    r"\| \d\d:\d\d:\d\d \|",  # the times of the commits
    r"\b(?:V[12]|Z3|H2|F1|ADR-034)\b",
    r"Interim report 1 \(4\.1\)",
    r"Apple M1 Pro, 32 GB",
    r"USD 0\b",
    r"[Ii]ssue #257|pull request #256",
    r"from the sentences of rows 8 and 31",  # quoted on the V1 page
    r"\bSHA-256\b",
)


def differences(page: str, s: Sources) -> list[str]:
    """What the page says and the sources do not, or the other way round."""

    facts(s)
    out = []
    built = tables(s)
    stated = _BLOCK.findall(page)
    times = Counter(k for k, _ in stated)
    out += [f"table {k} is missing" for k in built if k not in times]
    out += [f"table {k} stands {n} times" for k, n in times.items() if n > 1]
    out += [f"table {k} differs" for k, t in stated if built.get(k) != t.strip()]
    text = " ".join(_BLOCK.sub(" ", page).replace("\n> ", "\n").split())
    rest = text
    for phrase in sorted(phrases(s), key=len, reverse=True):
        exact = re.compile(rf"(?<!\d){re.escape(phrase)}(?!\d)")
        if not exact.search(text):
            out.append(f"the sources give «{phrase}», the page does not say so")
        rest = exact.sub(" ", rest)
    for pattern in _NOT_COUNTED:
        rest = re.sub(pattern, " ", rest, flags=re.S)
    out += [
        f"nobody counts «{m[0].strip()}»"
        for m in re.finditer(r"(?:\S+ ){0,4}\S*\d\S*(?: \S+){0,3}", rest)
    ]
    out += [
        f"a verdict the report does not give: «{m[0].strip()}»"
        for m in re.finditer(rf"(?:\S+ ){{0,4}}\S*(?:{'|'.join(ENGLISH)})\S*(?: \S+){{0,3}}", rest)
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    """CLI: compare, renew the tables, or count what only a runs folder holds."""

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--from-runs", type=Path, help="a runs folder")
    args = parser.parse_args(argv)
    changed = frozen_changes()
    if changed:
        print(*changed, f"{len(changed)} frozen file(s) changed", sep="\n")
        return 1
    if args.from_runs:
        for name, count in (("written-spans", written_spans), ("not-judged", not_judged)):
            text = json.dumps(count(args.from_runs), ensure_ascii=False, indent=1)
            (RESULTS / f"{name}.json").write_text(text + "\n", encoding="utf-8")
        return 0
    sources = Sources()
    page = PAGE.read_text(encoding="utf-8")
    if args.write:
        built = tables(sources)
        page = _BLOCK.sub(
            lambda m: f"<!-- recount: {m[1]} -->\n{built[m[1]]}\n<!-- /recount -->", page
        )
        PAGE.write_text(page, encoding="utf-8")
    found = differences(page, sources)
    print(*found, f"{len(found)} difference(s)", sep="\n")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
