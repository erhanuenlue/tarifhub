#!/usr/bin/env python3
"""Builds cases.json: the 100 questions, their required statements and the lot for the route. No model, no call.

    python3 fragen_bauen.py <folder docs/evidence/2026-12-25-search-questions> <cases.json>

79 questions come from set-a.json and set-b.json, with the sentences Erhan marked there. The short required statements and
the 21 questions the commentary does not answer are drafts of a model (28 December 2026); Erhan confirms or corrects each
on the rating sheet before he sees the answer.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

SEED = "more-answers-2026-12-28"
S = {  # question: required statements, drafted from the marked sentences
"q01": ["Der Nachweis eines Erregers ist im Multiplex-Ansatz weniger aufwendig als im Monoplex-Ansatz und wird deshalb anders vergütet.", "Darum gibt es zu jedem Keim eine Position für den ersten und eine für einen zusätzlichen Keim. Für SARS-CoV-2 fehlte die zweite bisher."],
"q02": ["Nein. Die Limitation, welche die Reihenfolge der Untersuchungen festlegte, ist ab 1. Juli 2022 aufgehoben."],
"q03": ["1562.00 wird durch 1563.00 «freie Metanephrine» und 1564.00 «Metanephrine gesamt» ersetzt.", "1563.00 (im Plasma) ist die Erstlinienanalyse.", "1564.00 (im Plasma oder Urin) ist der Bestätigungstest, oder die Erstlinienanalyse, wenn die freien Metanephrine im Plasma nicht bestimmt werden können."],
"q04": ["Methoxytyramin zirkuliert nur in sehr geringen Mengen im Blut.", "Die Vergütung der Position 1563.00 ist deshalb auf hochempfindliche Methoden beschränkt."],
"q05": ["Ja, die Position ist auf präventive Indikationen ausgeweitet.", "Es geht um die Gene STK11, PTEN, CDH1 und PALB2."],
"q06": ["Die Laboratorien für klinische Immunologie."],
"q07": ["Höchstens einmal pro drei Monate."],
"q08": ["Die Begriffe «humanes Gewebe» und «humane Zellen» liessen Interpretationsspielraum."],
"q09": ["Der Begriff «positiv» wird durch «qualitativ» ersetzt."],
"q10": ["Nicht am ersten Tag: Verlangt ist ein negativer Bakterienkulturnachweis nach zwei Tagen.", "Es gilt nur für Proben aus primär sterilen Körperkompartimenten."],
"q11": ["Höchstens 9 Mal bei niedriger bis mittlerer Auflösung und höchstens 14 Mal bei hoher Auflösung.", "Die serologische Typisierung (1419.00 und 1420.00) ist nicht zusätzlich verrechenbar."],
"q12": ["Bei einer Reinfektion oder einer Infektion nach Impfung ist keine Genotypisierung mehr erforderlich, weil diese Situationen zur Norm geworden sind."],
"q13": ["Nein, seit dem 1. Juli 2024 ist es zeitlich unbeschränkt."],
"q14": ["Die Praxislaboratorien der Ärztinnen und Ärzte mit dem Weiterbildungstitel Hämatologie und medizinische Onkologie."],
"q15": ["Nein, der Antrag wurde abgelehnt."],
"q16": ["Der Antrag wurde abgelehnt.", "Grund: Die Tarife aller Positionen werden im Projekt transAL-2 revidiert."],
"q17": ["Die Abklärung muss einer zielgerichteten medikamentösen Therapie dienen, die bei einer Keimbahnmutation der BRCA-Gene eingesetzt wird.", "Diese Therapie muss von der OKP vergütet werden."],
"q18": ["«Biochemische Dosierung» wurde durch «Biochemische Bestimmung» ersetzt.", "Grund: Der bisherige Begriff ist nicht gebräuchlich."],
"q19": ["Eine Methode mit einer Quantifizierungsgrenze (LoQ) unter 0.1 μg/l."],
"q20": ["Nein, der Antrag für das Praxislaboratorium wurde abgelehnt."],
"q21": ["Korrigiert wurde die italienische Fassung.", "Der korrigierte Ausdruck lautet «un’altra cultura batteriologica»."],
"q22": ["Bis 74 Jahre.", "Alle zwei Jahre."],
"q23": ["Ja, bei einem negativen Resultat kann die andere Analysentechnik auf derselben Probe zulasten der OKP verrechnet werden."],
"q24": ["An die entsprechende Regelung der anderen genetischen Positionen der Analysenliste."],
"q25": ["Bei asymptomatischen Schwangeren im ersten Trimester, zum Screening auf Präeklampsie."],
"q26": ["Höchstens 13 Taxpunkte pro Tag.", "Grund ist die Tarifkürzung der Auftragstaxe."],
"q27": ["Nein, der Antrag auf Aufnahme von GAAD samt Risikobewertung wurde abgelehnt."],
"q28": ["Die aktualisierten «Bonnes Pratiques» für die klinische Anwendung der Hochdurchsatz-Sequenzierung.", "Grund sind die technologischen Fortschritte und die gestiegenen Anforderungen seit 2014."],
"q29": ["Nein, als präventive Leistung wird die Position 1006.00 nicht von der OKP übernommen."],
"q30": ["1531.00 für den ersten Spender.", "1530.00 für jeden weiteren Spender."],
"q31": ["Stationär fällt sie unter die DRG-Fallpauschale.", "Ambulant kann sie zulasten der OKP verrechnet werden."],
"q32": ["Ab dem 1. Juli 2023."],
"q33": ["Bei unklaren Resultaten mit der automatisierten Methode.", "Unter der Position 1648.00."],
"q34": ["Ja, gewisse Methoden ergeben bei der gleichen Probe einen zu tiefen Wert, andere einen im Normbereich.", "Bei Verlaufskontrollen sollte immer mit der gleichen Methode gemessen werden."],
"q35": ["Unter der Position 1619.00 mit 75.6 Taxpunkten."],
"q36": ["In der KLV seit dem 1. Juli 2025.", "In der Analysenliste ab dem 1. Januar 2026."],
"q37": ["Mit den Hochdurchsatz-Sequenzierungspositionen für seltene genetische Krankheiten anderer Gewebe."],
"q38": ["Die Befunde, die sie gemäss Einverständniserklärung erfahren möchte."],
"q39": ["Das Wort «und» stand zweimal.", "Ja, der Fehler wird auch im Excel-Format behoben."],
"q40": ["Die neue Fassung gilt seit dem 1. Februar 2026.", "Die Analysenliste verweist ab dem 1. Juli 2026 darauf."],
"n01": ["Der Aufwand je Erreger ist im Multiplex-Ansatz geringer als im Monoplex-Ansatz."],
"n02": ["Die Aussagen von Liquormarkern und FDG-PET sind teilweise überlappend und teilweise ergänzend."],
"n03": ["Angepasst wurden 1011.00, 1424.00, 1489.00 und 1742.00.", "Der Tarif ändert sich nicht."],
"n04": ["STK11, TP53, PTEN, CDH1 und PALB2.", "Seit dem 1. Januar 2021."],
"n05": ["Fibronectin (1326.00), Haemopexin (1369.00), Homocystein (1422.00) und Ersttrimester-Test (6700.90/6701.90).", "Grund: Dieser Laborbereich führt sie nicht durch."],
"n06": ["«Humanes Gewebe» und «humane Zellen»."],
"n07": ["Nur wenn die Analysenliste sie ausdrücklich als Massnahme der Prävention aufführt.", "Zusätzlich muss sie in Artikel 12d oder 12e der KLV aufgeführt sein."],
"n08": ["Die Bezeichnung wird an die neue Struktur der Analysenliste angepasst, die seit dem 1. Januar 2021 in Kraft ist."],
"n09": ["Die Bezeichnung der Position wird angepasst.", "In der Rubrik «Resultat» wird «positiv» durch «qualitativ» ersetzt."],
"n10": ["Die Version des Epidemiengesetzes, auf die sich die Positionen beziehen, wurde aktualisiert."],
"n11": ["Ja, sie weist auch Bakterien nach, die durch eine Antibiotika-Behandlung abgestorben sind."],
"n12": ["Es gibt weniger Komplikationen, Transplantatabstossungen und Rezidive."],
"n13": ["Der Bund.", "Die Positionen galten de facto ab dem 1. Januar 2023."],
"n14": ["Vorbeugende Massnahmen und Therapien können früher beginnen.", "Die Prognose verbessert sich, mit niedrigerer Mortalität und Morbidität."],
"n15": ["Ja, es gibt erste spezifische, krankheitsmodifizierende Medikamente.", "Die OKP übernimmt sie."],
"n16": ["Sie zeigt, ob genügend rote Blutkörperchen gebildet werden.", "Sie erlaubt eine Einschätzung zur Ursache der Blutarmut."],
"n17": ["PARP-Inhibitoren wirken besonders gut, wenn eine BRCA-Genveränderung vorliegt.", "Darum ist ihr Nachweis bei einigen Tumorerkrankungen eine Vorbedingung."],
"n18": ["Das ergäbe ein Monopol und würde die wirtschaftliche Freiheit der anderen Hersteller erheblich einschränken.", "Das dafür nötige überwiegende öffentliche Interesse lässt sich derzeit nicht belegen."],
"n19": ["Das Neugeborenen-Screening Labor am Universitäts-Kinderspital Zürich."],
"n20": ["Geändert hat sich nur die Bezeichnung: «Biochemische Dosierung» heisst neu «Biochemische Bestimmung»."],
"n21": ["Das Labor führt nur diese eine Analyse durch, andere Analysen können sie nicht mitfinanzieren.", "Die Menge ist an die Geburtenzahl gebunden und lässt sich nicht ausweiten."],
"n22": ["Der Bezug der sensitiven Methode war nicht eindeutig.", "Auf die Schweizerische Gesellschaft für Klinische Chemie (SGKC)."],
"n23": ["Bei etwa 70 % dieser Infektionen.", "Nein, dann sind Antibiotika wirkungslos."],
"n24": ["In den Positionen 3340.00 und 3341.00."],
"n25": ["Früher «una avvelenamento», jetzt «un avvelenamento»."],
"n26": ["Weil das Alter ein wichtiger Risikofaktor für Darmkrebs ist."],
"n27": ["Die Schweizerische Gesellschaft für Klinische Chemie wies die Kosten aus, sie wurden plausibilisiert und daraus wurde der Tarif berechnet.", "63.3 Taxpunkte."],
"n28": ["Die PCR liefert das Resultat innert 24 bis 48 Stunden.", "Die Kultur kann 4 bis 6 Wochen dauern."],
"n29": ["Facharzttitel wurden vereinheitlicht, Links zu Referenzdokumenten aktualisiert und vereinheitlicht, per 1. Januar 2026."],
"n30": ["Einen konsekutiven Master-Abschluss.", "In Medizin, Zahnmedizin, Veterinärmedizin, Pharmazie, Chemie, Biologie, Mikrobiologie, Biochemie oder einem gleichwertigen Fach im Bereich der Life Sciences."],
"n31": ["Die Verabreichung von niedrig dosiertem Aspirin."],
"n32": ["Die SVMT und die B-CH SRK."],
"n33": ["Ja, der Umgang mit Varianten von unklarer klinischer Bedeutung wurde präzisiert."],
"n34": ["TSH gehört zu den zehn umsatzstärksten Analysepositionen.", "Diese profitieren am stärksten von Skaleneffekten, Automatisation und Zentralisierung."],
"n35": ["Rückfragen, weil Neugeborene häufig noch keinen Vornamen und manchmal keinen endgültigen Nachnamen haben.", "Viele Papierrechnungen an die Eltern, weil die Neugeborenen noch keine Krankenversicherung haben."],
"n36": ["Ja, das Handbuch wurde revidiert (Version 2.0) und gilt ab dem 1. Juli 2026.", "Grund sind die geltenden gesetzlichen Vorgaben und die geltende Verwaltungspraxis."],
"n37": ["Ultraschall, mit oder ohne die Analyse Alpha-Fetoprotein (AFP, Position 1034.00)."],
"n38": ["Die Ziffer 8."],
"n39": ["Artikel 48 KVG wurde aufgehoben."],
}
OPEN = {  # Erhan's own remark of 25 December, as a point the commentary leaves open
"n02": ["Welche zusätzliche Information die Liquoruntersuchung liefert."],
"n09": ["Der neue Wortlaut der Bezeichnung."],
"n29": ["Ob das Labor zu einer Prüfung verpflichtet ist."],
}
U = [  # edition, section, position, designation, question, what the commentary does not state
("2022-07-01", "2.1", "3186.10", "SARS-Coronavirus-2 (SARS-CoV-2), zusätzlicher Keim", "Wie viele Taxpunkte erhalten wir für SARS-CoV-2 als zusätzlichen Keim?", "der Tarif der Position"),
("2022-07-01", "2.3", "1563.00", "freie Metanephrine", "Ab welchem Wert der freien Metanephrine besteht der Verdacht auf ein Phäochromozytom?", "ein Grenzwert"),
("2022-07-01", "2.7", "1006.00", "Vitamin D", "Ab welchem Blutwert gilt ein Vitamin-D-Mangel?", "ein Grenzwert"),
("2022-07-01", "3.1", "3147.00", "Poliovirus, Ig", "Wie lautet die neue Bezeichnung der Position im genauen Wortlaut?", "der neue Wortlaut"),
("2022-07-01", "2.6", "1901.10", "Hochspezialisierte biochemische Protein-/Enzymaktivitätsbestimmung für seltene angeborene Stoffwechselkrankheit (Orphan Disease)", "Welcher Text steht neu in der Rubrik «Analysematerial»?", "der neue Wortlaut"),
("2023-07-01", "2.1", "3565.00", "Bakterielle DNA (16S rRNA Gen)", "Wie lange dauert es, bis das Resultat der Breitspektrum-PCR vorliegt?", "die Dauer bis zum Resultat"),
("2023-07-01", "2.3", "3188.00", "SARS-Coronavirus-2 (SARS-CoV-2), Genotypisierung", "Welche neuen Medikamente gegen SARS-CoV-2 sind gemeint, wenn von neuen Therapien die Rede ist?", "die Namen der Therapien"),
("2023-07-01", "2.2", "6605.64", "Molekulare Genotypisierung humaner leukozytärer Antigene (HLA)", "Warum liegt die Höchstzahl bei hoher Auflösung genau bei 14 und nicht höher?", "der Grund für die Zahl 14"),
("2024-07-01", "2.2", "1368.00", "Neugeborenen-Screening", "Wie viele Kinder kommen in der Schweiz pro Jahr mit einer spinalen Muskelatrophie zur Welt?", "eine Fallzahl"),
("2024-07-01", "2.3", "1649.00", "Retikulozyten, automatisiert", "Mit wie vielen Taxpunkten kann das Praxislabor die automatisierte Zählung abrechnen?", "der Tarif der Position"),
("2024-07-01", "2.4", "6241.60", "Hereditärer Brust- und Eierstockkrebs, Gene BRCA1 und BRCA2", "Wie heissen die zwei PARP-Inhibitoren, die in der Schweiz vergütet werden?", "die Namen der zwei Medikamente"),
("2024-07-01", "3.1", "1314.00", "Ferritin", "Von welchem Hersteller stammt der Ferritin-Test, der als präzise genug gilt?", "der Name des Herstellers"),
("2025-07-01", "2.1", "1368.00", "Neugeborenen-Screening", "Wie viele Taxpunkte galten für das Neugeborenen-Screening unmittelbar vor der Erhöhung?", "der frühere Tarif"),
("2025-07-01", "2.2", "1619.00", "Procalcitonin", "Welche Geräte erreichen die verlangte Quantifizierungsgrenze?", "die Namen von Geräten"),
("2025-07-01", "3.1", "1619.00", "Procalcitonin", "Welche Institution leitet das Forschungsprojekt, in dessen Rahmen der Antrag für die Praxislabors gestellt wurde?", "der Name der Institution"),
("2026-01-01", "2.1", "1583.01", "Okkultes Blut", "Wie viele Taxpunkte erhält das Praxislabor für den Test auf okkultes Blut im Stuhl?", "der Tarif der Position"),
("2026-01-01", "2.2", "1619.00", "Procalcitonin", "Welchen Anteil haben die Reagenzien an den Kosten, aus denen der neue Tarif berechnet wurde?", "die Aufteilung der Kosten"),
("2026-01-01", "2.3", "3489.00", "Dermatophyten", "Wie viele Taxpunkte erhalten wir für die neue Dermatophyten-PCR?", "der Tarif der Position 3489.00 (genannt sind nur 3417.00 und 3418.00)"),
("2026-07-01", "2.1", "1779.00", "Placental Growth Factor (PlGF)", "Ab welchem PlGF-Wert gilt das Risiko für eine Präeklampsie als erhöht?", "ein Grenzwert"),
("2026-07-01", "2.4", "3396.00", "Chlamydia trachomatis, 1 Keim oder 1. Keim", "Wie oft wurde diese Analyse im Jahr 2023 verrechnet?", "die Anzahl Verrechnungen"),
("2026-07-01", "3.1", "1034.00", "Alpha-Fetoprotein (AFP)", "Welche Firma stellt den GAAD-Test her, in den auch der AFP-Wert einfliesst?", "der Name der Firma"),
]


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def rank(purpose, name):
    return sha(f"{SEED}|{purpose}|{name}")


def with_position(question, position, designation):
    return f"{question} (Position {position}, {designation})" if position else question


def build(folder):
    texts = json.loads((folder / "texts.json").read_text(encoding="utf-8"))["editions"]
    cases = []
    for name in ("a", "b"):
        for q in json.loads((folder / f"set-{name}.json").read_text(encoding="utf-8"))["questions"]:
            cases.append({"id": q["id"], "group": f"set-{name}", "edition": q["edition"], "section": q["section"].split()[1],
                          "position": q["position"] or None, "designation": q["designation"] or None,
                          "question": with_position(q["question"], q["position"], q["designation"]),
                          "statements": S[q["id"]], "open_points": OPEN.get(q["id"], []), "not_stated": None,
                          "marked": [{"page": e["pdf_page"], "text": e["text"]} for e in q["evidence"]]})
    for n, (edition, section, position, designation, question, missing) in enumerate(U, start=1):
        numbers = {s["number"] for s in texts[edition]["sections"]}
        assert section in numbers or section.split(".")[0] in numbers, section
        assert position in " ".join(p["text"] + (p["context"] or "") for p in texts[edition]["passages"]) or position in ("1901.10", "1314.00"), position  # the commentary prints a range, or the name alone
        cases.append({"id": f"u{n:02d}", "group": "not-answered", "edition": edition, "section": section, "position": position,
                      "designation": designation, "question": with_position(question, position, designation),
                      "statements": [], "open_points": [], "not_stated": missing, "marked": []})
    for group in ("set-a", "set-b", "not-answered"):  # half and half in every group, the odd one to the smaller side
        names = sorted((c["id"] for c in cases if c["group"] == group), key=lambda x: rank("route", x))
        half = (len(names) + (group == "set-b")) // 2
        for c in cases:
            if c["group"] == group:
                c["route"] = "claude" if names.index(c["id"]) < half else "local"
    # The reserve: the same question by the other generator. Step 1 holds the questions without an answer; steps 2 to 5, ten each in the order of a
    # lot, the answered questions that Claude had, because more errors are expected from the local model. The steps are rated only while `nein` are missing.
    later = sorted((c["id"] for c in cases if c["statements"] and c["route"] == "claude"), key=lambda x: rank("reserve", x))
    for c in cases:
        c["reserve"] = {"route": "local" if c["route"] == "claude" else "claude", "step": 1} if not c["statements"] else \
                       {"route": "local", "step": 2 + later.index(c["id"]) // 10} if c["id"] in later else None
    return cases


def main():
    folder, out = Path(sys.argv[1]), Path(sys.argv[2])
    cases = build(folder)
    assert len(cases) == 100 and len({c["question"] for c in cases}) == 100
    assert not any(re.search("[ß—–]", json.dumps([c["statements"], c["not_stated"]], ensure_ascii=False)) for c in cases)
    inputs = {n: hashlib.sha256((folder / n).read_bytes()).hexdigest() for n in ("set-a.json", "set-b.json", "texts.json")}
    out.write_text(json.dumps({"schema": "more-answers-cases/1", "seed": SEED, "inputs_sha256": inputs, "cases": cases}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    from collections import Counter
    print(Counter((c["group"], c["route"]) for c in cases), Counter(c["route"] for c in cases))
    print("reserve:", sorted(Counter((c["reserve"]["step"], c["reserve"]["route"]) for c in cases if c["reserve"]).items()))
    print("with position:", sum(bool(c["position"]) for c in cases), Counter(c["route"] for c in cases if c["position"]))
    print("sections:", len({(c["edition"], c["section"]) for c in cases}), "statements:", sum(len(c["statements"]) for c in cases))


if __name__ == "__main__":
    main()
