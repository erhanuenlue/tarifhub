"""Four real requests before the freeze of call-v2.md: does each reader accept the new form, also for a long section?

    PYTHONPATH=experiments/reason-review experiments/reason-review/.venv/bin/python docs/evidence/2026-12-28-reason-review/repair/form_tests.py

One request each to the small and to the large reader with a change of the group learn, through the function that sends
every request; and one each with 20 invented sentences, because a schema with many keys can be refused as too complex.
No untouched section is used. Every answer is kept whole in form-tests.jsonl.
"""

import json
import time
from pathlib import Path

from reason_review import cases, config, models, request

HERE = Path(__file__).resolve().parent
LEARN = "A09"
INVENTED = [f"S{n}" for n in range(1, 21)]
SENTENCES = [
    "Die Position 9990.00 «Beispielanalyse im Serum» wird neu in die Liste aufgenommen.",
    "Bisher konnte diese Untersuchung nur über eine Sammelposition verrechnet werden.",
    "Ein Antrag der Fachgesellschaft für Beispielmedizin lag seit zwei Jahren vor.",
    "Die Kommission hat den Antrag an ihrer Sitzung beraten.",
    "Sie empfiehlt die Aufnahme, weil die Untersuchung den Verlauf der Krankheit zuverlässiger zeigt als das bisherige Verfahren.",
    "Der Tarif beträgt 42 Taxpunkte.",
    "Er wurde aus den Kosten für Reagenzien, Gerät und Personal berechnet.",
    "Die Position 9991.00 «Beispielanalyse im Urin» bleibt unverändert.",
    "Für die Position 9992.00 wird die Limitation auf zwei Untersuchungen pro Jahr festgelegt.",
    "Damit soll eine unnötig häufige Wiederholung vermieden werden.",
    "Die Limitation gilt nicht für Kinder unter zwölf Jahren.",
    "Bei ihnen ändert sich der Wert rascher, weshalb engere Kontrollen nötig sein können.",
    "Die Bezeichnung der Position 9993.00 wird sprachlich angepasst.",
    "Inhaltlich ändert sich an dieser Position nichts.",
    "Die Änderungen treten am 1. Juli in Kraft.",
    "Bis dahin gilt die bisherige Regelung weiter.",
    "Laboratorien müssen für die neue Position keine zusätzliche Bewilligung einholen.",
    "Die Qualitätskontrolle richtet sich nach den bestehenden Vorgaben.",
    "Nach zwei Jahren wird geprüft, wie oft die Position verrechnet wurde.",
    "Das Ergebnis dieser Prüfung wird im Kommentar zur nächsten Änderung dargestellt.",
]


def invented() -> str:
    """A request of the same shape as request.reader_text, with a section that exists nowhere."""
    lines = [
        config.instruction("hand"),
        "",
        "ÄNDERUNG: 9990.00 Beispielanalyse im Serum: neue Position. Die Analyse wird neu in die Liste aufgenommen.",
        "BETRIFFT: 9990.00",
        "GÜLTIG AB: 1. Juli 2099",
        "",
        "ABSCHNITT 9: Erfundener Abschnitt für die Probe des Antwortformats",
        *(f"{sid} (Seite 1): {text}" for sid, text in zip(INVENTED, SENTENCES, strict=True)),
        "",
        "Gib für jeden der 20 Sätze (S1 bis S20) genau einen Eintrag an, der Reihe nach.",
    ]
    return "\n".join(lines)


def main() -> None:
    assert cases.changes()[LEARN]["group"] == "learn" and not cases.groups_in(invented())
    known, sids = request.reader_text(config.instruction("hand"), LEARN), cases.sids(LEARN)
    with (HERE / "form-tests.jsonl").open("a", encoding="utf-8") as file:
        for model in (config.SMALL, config.LARGE):
            got = models.send(model, known, request.reader_schema(sids), change_id=LEARN)
            schema = request.reader_schema(INVENTED)
            if model == config.SMALL:
                long = models._ask_ollama(model, invented(), schema, 1, lambda now: None, lambda: None)
            else:
                long = models._ask_claude(model, invented(), schema)
                with config.SPEND.open("a", encoding="utf-8") as spend:
                    spend.write(json.dumps({"model": model, "cost_usd": long["cost_usd"], "at": long["started_ns"]}) + "\n")
            long["raw"] = request.old_form(long["raw"])
            for name, answer, numbers in (("learn " + LEARN, got, sids), ("20 invented sentences", long, INVENTED)):
                rows, problem = request.read_reader(answer, numbers)
                file.write(json.dumps({"test": name, "asked_at": time.strftime("%F %T")} | answer, ensure_ascii=False) + "\n")
                marked = [row["s"] for row in rows if row["grund"]] if rows else None
                print(f"{model} | {name} | stop {answer['stop']} | tokens {answer['input_tokens']}+{answer['output_tokens']} | {answer['seconds']} s | "
                      f"{'readable, ' + str(len(rows)) + ' entries, marked ' + str(marked) if rows else 'UNREADABLE: ' + problem}")


if __name__ == "__main__":
    main()
