"""Every table and counted sentence of this page, from orders.json, sides.json, verdict.json and result.json, and the author's reasons from
message-erhan.md. No model, no network.

    python3 docs/evidence/2026-12-26-model-order/recount.py            compare the page with the files, exit 1 at a difference
    python3 docs/evidence/2026-12-26-model-order/recount.py --write    write the counted parts into the page

It holds the two files that were hidden until the verdict to the hashes committed before it, counts the verdicts with order_code.py and
compares the count with result.json. While the files are missing, every counted part says that the verdict is pending."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import order_code  # noqa: E402

PAGE = HERE / "README.md"
SHEET = HERE.parent / "2026-12-20-evidence-answer" / "approval-sheet.md"  # the approved sentences in full
PENDING = "*Das Urteil steht noch aus. Bis dahin steht hier nichts, damit es unbeeinflusst bleibt.*"
ANSWER = {"pair-a": "Paar 4700.00 + 1368.00", "4700.00": "4700.00", "1368.00": "1368.00"}
ROUTE = {"claude": "Claude", "local": "lokal"}
ROLE = {"grund": "Grund der Änderung", "inkrafttreten": "Inkrafttreten", "zusammenhang": "Zusammenhang", "folge": "Folge und weiteres Vorgehen", "vorgeschichte": "Vorgeschichte"}
READING = {"model": "häufiger besser lesbar", "fixed": "häufiger schlechter lesbar", "none": "kein klarer Unterschied"}
MONTH = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember")


def load(name: str) -> dict:
    """A file of this folder."""
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def local_time(at: str) -> datetime:
    """A recorded time as it was in Switzerland."""
    return datetime.fromisoformat(at.replace("Z", "+00:00")).astimezone(ZoneInfo("Europe/Zurich"))


def written(at: datetime) -> str:
    """A date in words."""
    return f"{at.day}. {MONTH[at.month - 1]} {at.year}"


class Counted:
    """The four files, held to one another."""

    def __init__(self) -> None:
        for line in (HERE / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
            digest, name = line.split()
            if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != digest:
                raise SystemExit(f"{name} is not the file whose hash was committed before the verdict")
        self.orders, self.sides, self.verdict, self.result = (load(f"{n}.json") for n in ("orders", "sides", "verdict", "result"))
        if order_code.score(self.orders, self.sides, self.verdict) != self.result:
            raise SystemExit("result.json is not what order_code.py counts")
        self.total = self.result["total"]
        self.different = sum(c["moved"] > 0 for c in self.orders["cells"])
        if self.different != sum(len(k["routes"]) for k in self.sides["comparisons"].values()):
            raise SystemExit("the orders that differ are not the ones that were compared")

    def day(self) -> str:
        """The day of the verdict in Switzerland."""
        return written(local_time(self.verdict["exported"]))


def result(c: Counted) -> str:
    """The reading by the rule, then the numbers it rests on."""
    t, n = c.total, c.total["comparisons"]
    if not n:
        return "**Es gab nichts zu vergleichen.** Keine brauchbare Reihenfolge des Modells wich von der festen ab."
    if c.result["reading"] == "none":
        say = f"**Kein klarer Unterschied in {n} Vergleichen.**"
    else:
        say = f"**Die Reihenfolge des Modells war {READING[c.result['reading']]}, in {t[c.result['reading']]} von {n} Vergleichen.**"
    return f"""{say}

| Urteil von Erhan | Vergleiche |
|---|---:|
| Reihenfolge des Modells besser lesbar | {t['model']} von {n} |
| feste Reihenfolge besser lesbar | {t['fixed']} von {n} |
| kein Unterschied | {t['same']} von {n} |
| nicht entscheidbar | {t['undecided']} von {n} |

In {t['recognised']} von {n} Vergleichen setzte er das Häkchen, dass er eine Fassung wiedererkennt."""


def denominators(c: Counted) -> str:
    """The four denominators, and when the cells were asked."""
    asked = sorted(local_time(x["date"]) for x in c.orders["cells"])
    unusable = [f"{ANSWER[x['answer']]} ({ROUTE[x['route']]})" for x in c.orders["cells"] if x["status"] != "ordered"]
    rest = f"\n\nNicht brauchbar: {', '.join(unusable)}." if unusable else ""
    return f"""Gefragt am {written(asked[0])} zwischen {asked[0]:%H.%M.%S} und {asked[-1]:%H.%M.%S} Uhr.

| | Anzahl |
|---|---:|
| gefragt | {c.result['cells']} |
| brauchbar | {c.result['ordered']} von {c.result['cells']} |
| verschieden von der festen Reihenfolge | {c.different} von {c.result['ordered']} |
| verglichen, gleiche Reihenfolgen beider Routen nur einmal | {c.total['comparisons']} |{rest}"""


def cells(c: Counted) -> str:
    """The six cells with every attempt."""
    rows = ["| Antwort | Route | Modell | Status | Versuche | Gruppen umgeordnet | Dauer | Kosten, USD | Lauf-ID |", "|---|---|---|---|---:|---:|---:|---:|---|"]
    for x in c.orders["cells"]:
        moved = f"{x['moved']} von {len(c.orders['fixed'][x['answer']])}" if x["status"] == "ordered" else "nicht brauchbar"
        took = sum(a["elapsed_ms"] for a in x["attempts"]) / 1000
        rows.append(f"| {ANSWER[x['answer']]} | {ROUTE[x['route']]} | `{x['model']}` | `{x['status']}` | {len(x['attempts'])} | {moved} | {took:.1f} s | {x['cost_usd']:.4f} | `{x['run_id']}` |")
    return "\n".join(rows)


def verdicts(c: Counted) -> str:
    """Each comparison with what stood behind A and B and what he said; his reasons came with the result, beside the page."""
    message = HERE / "message-erhan.md"
    beside = dict(re.findall(r"^- Vergleich (\d), \w+: (.+)$", message.read_text(encoding="utf-8"), re.M)) if message.exists() else {}
    side = {"model": "Modell", "fixed": "fest"}
    rows = ["| Vergleich | Antwort | Route | A | B | Sein Urteil | besser war | Häkchen «wiedererkannt» | Seine Begründung |", "|---|---|---|---|---|---|---|---|---|"]
    for name, k in c.sides["comparisons"].items():
        v = c.verdict["verdicts"][name]
        said = {"A": "A", "B": "B", "gleich": "Kein Unterschied", "offen": "Kann ich nicht entscheiden"}[v["urteil"]]
        better = {"A": side[k["A"]], "B": side[k["B"]], "gleich": "keine", "offen": "offen"}[v["urteil"]]
        words = " ".join((v["warum"] or beside.get(name[1:], "keine")).split()).replace("|", "\\|")
        routes = " und ".join(ROUTE[r] for r in k["routes"])
        rows.append(f"| {name} | {ANSWER[k['answer']]} | {routes} | {side[k['A']]} | {side[k['B']]} | {said} | {better} | {'ja' if v['erkannt'] else 'nein'} | {words} |")
    return "\n".join(rows)


def orders(c: Counted) -> str:
    """The groups that differ, fixed and model side by side, and the beginning of each sentence."""
    sheet = SHEET.read_text(encoding="utf-8")
    texts = dict(re.findall(r"^### (T\d+) .*\n\n> (.+)", sheet, re.M))
    begins = {z: " ".join(texts[s].split()[:9]) + " …" for z, s in re.findall(r"^#### (Z\d+) · Satz (T\d+) ", sheet, re.M)}
    found = {(x["answer"], x["route"]): x for x in c.orders["cells"]}
    rows, used, parts = ["| Vergleich | Teil der Antwort | feste Reihenfolge | Reihenfolge des Modells |", "|---|---|---|---|"], set(), []
    for name, k in c.sides["comparisons"].items():
        fixed = c.orders["fixed"][k["answer"]]
        for group, order in found[k["answer"], k["routes"][0]]["groups"].items():
            if order != fixed[group]:
                block, role = group.split("/")
                rows.append(f"| {name} | {'' if block == 'pair' else block + ', '}{ROLE[role]} | {', '.join(fixed[group])} | {', '.join(order)} |")
                used |= set(order)
                parts.append((group, tuple(order)))
    twice = sum(parts.count(p) > 1 for p in set(parts))
    rows += ["", f"{twice} dieser Teile stehen mit derselben Umstellung in zwei Vergleichen. Die Vergleiche sind darum nicht unabhängig voneinander."] if twice else []
    return "\n".join([*rows, "", "| Satz | beginnt mit |", "|---|---|", *(f"| {z} | {begins[z]} |" for z in sorted(used))])


def console(c: Counted) -> str:
    """The sentence of the console, by the same rule as its own test."""
    t, n = c.total, c.total["comparisons"]
    end = "Die feste Reihenfolge bleibt die Vorgabe. Der Inhalt bleibt gleich."
    if not n:
        usable = c.result["ordered"]
        cases = "in allen Fällen" if usable == c.result["cells"] else f"in {usable} von {c.result['cells']} Fällen"
        rest = "" if usable == c.result["cells"] else f", in {c.result['cells'] - usable} war sein Ergebnis nicht brauchbar"
        return f"> Am {c.day()} geprüft: Das Modell liess die feste Reihenfolge {cases} stehen{rest}, es gab nichts zu vergleichen. {end}"
    undecided = f", {t['undecided']} nicht entscheidbar" if t["undecided"] else ""
    return (f"> Am {c.day()} vom Autor verglichen, ohne Angabe der Herkunft: In {t['model']} von {n} Vergleichen war die Reihenfolge des Modells besser lesbar, "
            f"in {t['fixed']} die feste, in {t['same']} gab es keinen Unterschied{undecided}. Wenige Fälle, ein Bewerter. {end}")


PARTS = {f.__name__: f for f in (result, denominators, cells, verdicts, orders, console)}


def main(write: bool) -> int:
    held = [(HERE / f"{n}.json").exists() for n in ("orders", "sides", "verdict", "result")]
    if any(held) and not all(held):
        print("some of the four files are missing")
        return 1
    counted = Counted() if all(held) else None
    page = PAGE.read_text(encoding="utf-8")
    found = re.findall(r"<!-- recount: (\w+) -->\n(.*?)\n<!-- /recount -->", page, re.S)
    if sorted(n for n, _ in found) != sorted(PARTS):
        print("the page does not hold every counted part once")
        return 1
    new = page
    for name, said in found:
        part = PARTS[name](counted) if counted else PENDING
        new = new.replace(f"<!-- recount: {name} -->\n{said}\n<!-- /recount -->", f"<!-- recount: {name} -->\n\n{part}\n\n<!-- /recount -->")
    if write:
        PAGE.write_text(new, encoding="utf-8")
    elif new != page:
        print("the page differs from the files")
        return 1
    print(f"{len(found)} counted parts {'agree with the files' if counted else 'wait for the verdict'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:] == ["--write"]))
