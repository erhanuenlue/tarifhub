"""Every measured number of this page, from the four files in runs/ and, for the earlier measurement, from its own files. No model, no
network, standard library only.

    python3 docs/evidence/2026-12-26-model-traces/recount.py            compare the page with the files, exit 1 at a difference
    python3 docs/evidence/2026-12-26-model-traces/recount.py --write    write the counted parts into the page

A counted part stands between «<!-- recount: name -->» and «<!-- /recount -->»."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE / "README.md"
NAMES = ("claude-agent", "claude-comparison", "local-cold", "local-warm")
EARLIER = HERE.parent / "2026-12-24-local-model-switch"
_WARM, _COLD = re.search(r"^WARM_S, COLD_S = (\d+), (\d+)", (EARLIER / "scripts" / "design.py").read_text(encoding="utf-8"), re.M).groups()
LIMIT = {"local-cold": int(_COLD), "local-warm": int(_WARM)}  # seconds, fixed on 24 December 2026 (L2 of its plan)
TITLE = {
    "claude-agent": "Lauf 1: Claude, Suchweg «Agent» auf der Produktseite",
    "claude-comparison": "Lauf 2: Claude, Vergleichsseite",
    "local-cold": "Lauf 3: lokales Modell, Vergleichsseite, Modell nicht geladen",
    "local-warm": "Lauf 4: lokales Modell, Vergleichsseite, direkt danach",
}
RUNS = {n: json.loads((HERE / "runs" / f"{n}.json").read_text(encoding="utf-8")) for n in NAMES}


def seconds(ms: float) -> str:
    """Seconds with one decimal."""
    return f"{ms / 1000:.1f} s"


def usd(value: float) -> str:
    """The amount as recorded, to the cent of a cent."""
    return f"{value:.4f}"


def share(part: float, whole: float) -> str:
    """A share in whole percent."""
    return f"{100 * part / whole:.0f} %"


def checks(run: dict) -> tuple[dict, dict]:
    """The source check and the second check of a run of the comparison page."""
    return run["checks"]["source_check"], run["checks"]["second_check"]


def cost(run: dict) -> float:
    """What the check models of a run cost."""
    return sum(c["cost_usd"] for c in checks(run)) if run["checks"] else 0.0


def duration(run: dict) -> int:
    """The root span in milliseconds: on the comparison page the whole request, for «Agent» the search decision alone."""
    return run["trace"][0]["duration_ms"]


def earlier() -> str:
    """What the measurement of 24 December left open."""
    timed = json.loads((EARLIER / "limits.json").read_text(encoding="utf-8"))["limits"]["L2"]
    warm, cold = timed["warm"]["runs"], timed["cold"]["runs"]
    none = "bei keinem" if cold == 0 else f"bei {cold}"
    return (f"Die [Messung vom 24. Dezember](../2026-12-24-local-model-switch.md) stoppte {warm + cold} lokale Läufe ohne V1b, und {none} war das Modell vorher entladen. Ihre Grenzen standen "
            f"vorher fest: höchstens {LIMIT['local-warm']} Sekunden mit geladenem und {LIMIT['local-cold']} Sekunden mit nicht geladenem Modell.")


def measured() -> str:
    """What the duration of a run covers, read from the name of its root span."""
    starts = {"analyst.agent_run": "von der Anfrage an der API bis zur fertigen Antwort", "analyst.agent_search": "nur den Suchentscheid. Die Belegantwort und die einfache Suche davor sind nicht darin"}
    said = [starts[r["trace"][0]["name"]] for r in RUNS.values()]
    if said[1:] != [starts["analyst.agent_run"]] * 3:
        raise SystemExit("another tree than the page describes")
    return f"In den Läufen 2 bis 4 reicht die Dauer {said[1]}. In Lauf 1 umfasst sie {said[0]}. Kosten von 0 heissen: Das Modell lief auf dem eigenen Rechner."


def judges() -> str:
    """Each call of the check models as far as the run's own record holds it."""
    rows = ["| Lauf | Prüfung | Modell | Aufrufe | Tokens ein / aus | Dauer | Kosten, USD |", "|---:|---|---|---:|---:|---:|---:|"]
    for n, run in enumerate(RUNS.values(), start=1):
        if not run["checks"]:
            continue
        source, second = checks(run)
        for j in source["judges"]:
            rows.append(f"| {n} | Quellenprüfung | `{j['model'].partition('/')[2]}` | {j['calls']} zusammen | nicht aufgezeichnet | {j['latency_s']:.1f} s | {usd(j['cost_usd'])} |")
        for a in second["attempts"]:
            rows.append(f"| {n} | V1b | `{second['model']}` | 1 | {a['input_tokens']} / {a['output_tokens']} | {a['latency_s']:.1f} s | {usd(a['cost_usd'])} |")
    return "\n".join(rows)


def result() -> str:
    """The counted sentences at the top."""
    cold, warm = RUNS["local-cold"], RUNS["local-warm"]
    lines = []
    for name, run, words in (("local-cold", cold, "mit nicht geladenem Modell"), ("local-warm", warm, "direkt danach")):
        took = duration(run)
        lines.append(f"- **{words[0].upper()}{words[1:]}: {seconds(took)}.** Erlaubt waren {LIMIT[name]} s, die Grenze ist {'eingehalten' if took <= LIMIT[name] * 1000 else 'überschritten'}.")
    asked, answered = (sum(checks(r)[1][k] for r in (cold, warm)) for k in ("asked", "answered"))
    each = " und ".join(str(checks(r)[1]["asked"]) for r in (cold, warm))
    lines.append(f"- **Die zweite Prüfung antwortete zu {answered} von {asked} Aussagen**, zu denen sie gefragt wurde ({each}).")
    total = sum(r["model_cost_usd"] + cost(r) for r in RUNS.values())
    lines.append(f"- **Alle vier Läufe zusammen kosteten USD {usd(total)}**, gerechnet aus den Tokens zu den im Code hinterlegten Preisen.")
    return "\n".join(lines)


def overview() -> str:
    """One line per run."""
    rows = ["| Lauf | Route und Weg | Modell | Dauer | Tokens ein / aus | Kosten des Modells, USD | Kosten der Prüfmodelle, USD |", "|---|---|---|---:|---:|---:|---:|"]
    for n, (name, run) in enumerate(RUNS.items(), start=1):
        way = TITLE[name].partition(": ")[2]
        tokens = " / ".join(str(sum(c[k] for c in run["calls"])) for k in ("input_tokens", "output_tokens"))
        rows.append(f"| {n} | {way} | `{run['model']}` | {seconds(duration(run))} | {tokens} | {usd(run['model_cost_usd'])} | {usd(cost(run)) if run['checks'] else 'keine Prüfung'} |")
    return "\n".join(rows)


def local() -> str:
    """The two local runs against their limits, with the share of both checks."""
    runs = [RUNS["local-cold"], RUNS["local-warm"]]
    rows = ["| | Lauf 3, Modell nicht geladen | Lauf 4, direkt danach |", "|---|---:|---:|"]

    def row(title: str, cell) -> None:
        rows.append(f"| {title} | " + " | ".join(cell(r) for r in runs) + " |")

    row("Von der Anfrage bis zur fertigen Antwort", lambda r: seconds(duration(r)))
    row("Grenze vom 24. Dezember 2026", lambda r: f"{LIMIT[r['name']]} s")
    row("davon erste Prüfung (Quellenprüfung)", lambda r: f"{checks(r)[0]['latency_s']:.1f} s, {share(checks(r)[0]['latency_s'] * 1000, duration(r))}")
    row("davon zweite Prüfung (V1b)", lambda r: f"{checks(r)[1]['latency_s']:.1f} s, {share(checks(r)[1]['latency_s'] * 1000, duration(r))}")
    row("beide Prüfungen zusammen", lambda r: share(sum(c["latency_s"] for c in checks(r)) * 1000, duration(r)))
    row("Aussagen des Modells", lambda r: str(r["statements"]["written"]))
    row("V1b gefragt / geantwortet / technisch gescheitert", lambda r: " / ".join(str(checks(r)[1][k]) for k in ("asked", "answered", "failed")))
    row("davon stehen gelassen", lambda r: f"{checks(r)[1]['asked'] - checks(r)[1]['withheld']} von {checks(r)[1]['asked']}")
    row("am Ende gezeigt", lambda r: f"{r['statements']['shown']} von {r['statements']['written']}")
    return "\n".join(rows)


def spans(name: str) -> str:
    """The span tree of a run, with the cost of each model call from the run's own record."""
    run = RUNS[name]
    calls = iter(run["calls"])
    rows = ["| Nr. | Schritt | gehört zu | Modell | Tokens ein / aus | Beginn | Dauer | Status | Kosten, USD |", "|---:|---|---:|---|---:|---:|---:|---|---:|"]
    for s in run["trace"]:
        paid = ""
        if s["name"] == "llm.generate":
            paid = usd(next(calls)["cost_usd"])
        elif s["name"] == "claim_verifier.check":
            paid = f"{usd(s['cost_usd'])} und {usd(s['second_check_cost_usd'])}"
        tokens = " / ".join(str(s[k]) for k in ("tokens_input", "tokens_output") if k in s)
        model = f"`{s['model']}`" if "model" in s and s["parent"] else ""
        rows.append(f"| {s['span']} | `{s['name']}` | {s['parent'] or ''} | {model} | {tokens} | {seconds(s['start_ms'])} | {seconds(s['duration_ms'])} | {s['status']} | {paid} |")
    return f"### {TITLE[name]}\n\nLauf-ID `{run['run_id']}`, Spur in [runs/{name}.json](runs/{name}.json).\n\n" + "\n".join(rows)


def gaps() -> str:
    """What the first agent run after a start waits for, which no span shows."""
    run = RUNS["claude-agent"]
    first = run["trace"][1]["start_ms"]
    cold = RUNS["local-cold"]["trace"]
    count = {n: next(s["duration_ms"] for s in RUNS[n]["trace"] if s["name"] == "llm.count_tokens") for n in ("local-cold", "local-warm")}
    return "\n".join([
        f"- **Das Laden des Suchmodells hat keinen eigenen Schritt.** In Lauf 1 vergingen {seconds(first)}, bis das Modell zum ersten Mal gefragt wurde, in Lauf 3 {seconds(cold[1]['start_ms'])} bis zur ersten Suche. "
        f"Beide waren die ersten Läufe nach dem Start der API. Die Konsole nennt für Lauf 1 eine Dauer von {seconds(run['elapsed_ms']['api'])}, weil sie erst nach dem Laden zu zählen beginnt; der ganze Schritt dauerte {seconds(duration(run))}.",
        f"- **Das Laden des lokalen Sprachmodells steckt im Zählen der Tokens.** `llm.count_tokens` dauerte in Lauf 3 {seconds(count['local-cold'])} und in Lauf 4 {seconds(count['local-warm'])}, denn auf der lokalen Route zählt das Modell selbst.",
    ])


PARTS = {"result": result, "earlier": earlier, "overview": overview, "measured": measured, "local": local, "judges": judges, "gaps": gaps, **{n: (lambda n=n: spans(n)) for n in NAMES}}


def main(write: bool) -> int:
    page = PAGE.read_text(encoding="utf-8")
    new, seen = page, []
    for name, held in re.findall(r"<!-- recount: ([\w-]+) -->\n(.*?)\n<!-- /recount -->", page, re.S):
        seen.append(name)
        new = new.replace(f"<!-- recount: {name} -->\n{held}\n<!-- /recount -->", f"<!-- recount: {name} -->\n\n{PARTS[name]()}\n\n<!-- /recount -->")
    if sorted(seen) != sorted(PARTS):
        print("the page does not hold every counted part once")
        return 1
    if write:
        PAGE.write_text(new, encoding="utf-8")
    elif new != page:
        print("the page differs from the files")
        return 1
    print(f"{len(seen)} counted parts agree with the files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:] == ["--write"]))
