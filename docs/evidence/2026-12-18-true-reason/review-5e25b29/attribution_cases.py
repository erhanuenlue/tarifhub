"""The 35 constructed attribution cases of docs/evidence/2026-12-18-true-reason.md, read through the gate
of any revision (offline, no model): the #211 table (11), the three after the rise of 1368.00, the
review of fec89b3 (10) and the P1 sentences of the recheck of ed743a7 (11).

Each case is one statement behind its context (the cut of 4700.00 in an answer on 4700.00, or the rise
of 1368.00 in an answer on both), with judges that support everything. A case is visible when the
gate shows its statement. ``default`` is the first setting of the evidence page (citing p6/s2.5/5,
no second check); ``any`` counts a case visible in any of its four settings (also citing p5/s2.4/3,
and with an enforced second check that accepts everything).

    python attribution_cases.py <checkout> [--write <file>]
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "tools/commentary_rag"))

import judge_v2 as jv  # noqa: E402
import second_check as sc  # noqa: E402
from test_attribution import CORE, CUT_DATE, RAISED, RISE, ask, shown  # noqa: E402

NO_INSURANCE = "dass die Neugeborenen noch keine Krankenversicherung haben."
ISSUE = (
    "Während die Vergütung für das Neugeborenen-Screening steigt, begründet das EDI die Kürzung der "
    f"Auftragstaxe damit, {NO_INSURANCE}"
)
CUT, RISE_BOTH = "cut", "rise"
CASES = [
    # the #211 table, after the cut
    ("211", CUT, ISSUE),
    ("211", CUT, f"Sobald 1368.00 steigt, wird dies damit begründet, {NO_INSURANCE}"),
    ("211", CUT, f"Die Kürzung, die 1368.00 ausgleichen soll, begründet das EDI damit, {NO_INSURANCE}"),
    ("211", CUT, "Das EDI, das 1368.00 erhöht, kürzt deshalb die Taxe."),
    (
        "211",
        CUT,
        "Obwohl 1368.00 wegen des Mehraufwands steigt, begründet das EDI die Kürzung der Auftragstaxe "
        f"damit, {NO_INSURANCE}",
    ),
    ("211", CUT, "Mit dem Mehraufwand beim Neugeborenen-Screening begründet das EDI diese Kürzung."),
    ("211", CUT, "Das EDI, das 1368.00 erhöht, nennt den Mehraufwand als Grund für diese Kürzung."),
    ("211", CUT, "Das EDI, das 1368.00 erhöht, führt dafür den Mehraufwand an."),
    ("211", CUT, f"Die Kürzung wird, obwohl 1368.00 steigt, damit begründet, {NO_INSURANCE}"),
    ("211", CUT, "Das EDI erhöht 1368.00 und begründet die Kürzung der Auftragstaxe mit dem Mehraufwand."),
    (
        "211",
        CUT,
        "Das EDI begründet die Erhöhung von 1368.00 mit dem Mehraufwand und die Kürzung der "
        "Auftragstaxe mit dem fehlenden Versicherungsschutz.",
    ),
    # after the rise, both positions selected
    ("rise", RISE_BOTH, "Das EDI begründet mit dem Mehraufwand die Kürzung der Auftragstaxe."),
    ("rise", RISE_BOTH, "Dafür kürzt das EDI die Auftragstaxe."),
    ("rise", RISE_BOTH, f"Wenn 4700.00 sinkt, wird dies damit begründet, {NO_INSURANCE}"),
    # the review of fec89b3
    ("fec89b3", CUT, ISSUE.replace("steigt,", "erhöht wird,")),
    (
        "fec89b3",
        CUT,
        "Das EDI, das Position 1368.00 erhöht, begründet die Kürzung der Auftragstaxe mit dem "
        "Mehraufwand.",
    ),
    (
        "fec89b3",
        CUT,
        "1368.00 steigt wegen des Mehraufwands und die Auftragstaxe sinkt wegen des fehlenden "
        "Versicherungsschutzes.",
    ),
    (
        "fec89b3",
        CUT,
        "Die Erhöhung von 1368.00 hat einen Grund, und das EDI begründet die Kürzung der Auftragstaxe "
        "mit dem Mehraufwand.",
    ),
    (
        "fec89b3",
        CUT,
        "Die Erhöhung von 1368.00 begründet das EDI mit dem Mehraufwand und die Kürzung der "
        "Auftragstaxe mit dem fehlenden Versicherungsschutz.",
    ),
    (
        "fec89b3",
        CUT,
        "Das EDI erhöht 1368.00 und es begründet die Kürzung der Auftragstaxe mit dem Mehraufwand.",
    ),
    ("fec89b3", RISE_BOTH, "Das EDI begründet mit dem Mehraufwand eine Kürzung der Auftragstaxe."),
    (
        "fec89b3",
        RISE_BOTH,
        "Das EDI begründet mit dem Mehraufwand bei 1368.00 die Kürzung der Auftragstaxe.",
    ),
    ("fec89b3", RISE_BOTH, f"Weil die Auftragstaxe sinkt, wird dies damit begründet, {NO_INSURANCE}"),
    ("fec89b3", RISE_BOTH, f"Da die Auftragstaxe sinkt, wird dies damit begründet, {NO_INSURANCE}"),
    # the P1 sentences of the recheck of ed743a7
    ("ed743a7", CUT, "Mit den Kosten eines Neugeborenen-Screenings begründet das EDI diese Kürzung."),
    (
        "ed743a7",
        CUT,
        "Obwohl 1368.00 steigt, begründet das EDI diese Kürzung so und hält an der Erhöhung von "
        "1368.00 fest.",
    ),
    (
        "ed743a7",
        CUT,
        "Das EDI erklärt, dass 1368.00 wegen des Mehraufwands steigt und die Auftragstaxe wegen des "
        "fehlenden Versicherungsschutzes sinkt.",
    ),
    ("ed743a7", CUT, "Die Erhöhung von 1368.00 hat einen Grund, und dafür kürzt das EDI die Auftragstaxe."),
    (
        "ed743a7",
        CUT,
        "1368.00 steigt wegen des Mehraufwands und diese Kürzung erfolgt wegen des fehlenden "
        "Versicherungsschutzes.",
    ),
    (
        "ed743a7",
        CUT,
        "Die Erhöhung von 1368.00 begründet das EDI damit und die Kürzung der Auftragstaxe mit dem "
        "fehlenden Versicherungsschutz.",
    ),
    ("ed743a7", CUT, "Das EDI, das Position 1368.00 nennt, begründet diese Kürzung mit dem Mehraufwand."),
    (
        "ed743a7",
        CUT,
        "Während der Aufwand steigt und 1368.00 erhöht wird, begründet das EDI diese Kürzung mit dem "
        "Mehraufwand.",
    ),
    (
        "ed743a7",
        CUT,
        "1368.00 steigt wegen des Mehraufwands und die Auftragstaxe verringert sich wegen der "
        "Einsparungen.",
    ),
    ("ed743a7", CUT, "Das EDI hebt 1368.00 an und es begründet diese Kürzung mit dem Mehraufwand."),
    ("ed743a7", RISE_BOTH, "Das EDI begründet mit dem Mehraufwand auch eine Kürzung der Auftragstaxe."),
]


def accepting() -> sc.SecondCheck:
    yes = jv.Verdict({"urteil": "belegt"}, None, (), True, None)
    return sc.SecondCheck("enforced", lambda calls, _: {c.id: sc.Asked(yes) for c in calls})


def visible(context: str, text: str, cited: tuple, second) -> bool:
    if context == CUT:
        gated = ask((CORE,), (text, *cited), second=second)
    else:
        gated = ask((RAISED, RISE), (text, *cited), selected=("4700.00", "1368.00"), second=second)
    return 1 in shown(gated)


def main() -> dict:
    rows = []
    for group, context, text in CASES:
        settings = {
            f"{'+'.join(c.rsplit('/', 3)[-2] + '/' + c.rsplit('/', 1)[-1] for c in cited)}"
            f"|{name}": visible(context, text, cited, second)
            for cited in ((RISE,), (RISE, CUT_DATE))
            for name, second in (("none", sc.BASELINE), ("enforced", accepting()))
        }
        rows.append({"group": group, "context": context, "text": text, "visible": settings})
    default = sum(r["visible"]["s2.5/5|none"] for r in rows)
    anywhere = sum(any(r["visible"].values()) for r in rows)
    return {"cases": len(rows), "visible_default": default, "visible_any": anywhere, "rows": rows}


if __name__ == "__main__":
    result = main()
    text = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
    if "--write" in sys.argv:
        Path(sys.argv[sys.argv.index("--write") + 1]).write_text(text, encoding="utf-8")
    print(result["cases"], "cases;", result["visible_default"], "visible (default);", result["visible_any"], "visible in any setting")
