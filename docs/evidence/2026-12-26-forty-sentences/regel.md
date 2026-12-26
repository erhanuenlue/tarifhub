# Bogen «40 Sätze»: Regel, festgelegt am 25. Dezember 2026

**Erhan: Bitte erst nach dem Bogen lesen.** Diese Datei nennt, welche Sätze schon beurteilt sind.

Festgelegt vor der Ziehung und bevor ein Urteil abgegeben ist.

## Frage

Erhans Urteile sind der Massstab, an dem die Prüfmodelle gemessen werden (Z5). Es gibt keinen zweiten Beurteiler. Wie oft kommt dieselbe Person bei demselben Satz und denselben Belegen später zum selben Urteil?

## Sätze

- Quelle: Eintrag 14 der Handbewertungen, 71 freigegebene Sätze, beurteilt am 19. Dezember 2026 (36 belegt, 31 teilweise, 4 nicht belegt).
- Weggelassen sind Sätze, deren Wortlaut in einem anderen Bogen, einer Freigabe, einer später beurteilten Antwort oder in einer der 174 Antworten des Produkts steht. Es bleiben 59 (28 belegt, 27 teilweise, 4 nicht belegt).
- Gezogen werden 32 davon: 14 belegt, 14 teilweise, alle 4 nicht belegt.
- Dazu 8 Sätze aus denselben Läufen, die das Produkt zurückgehalten hat und die Erhan nie beurteilt hat. Sie verhindern, dass jeder Satz als Wiederholung gelten kann.
- Kein Satz kommt neben einen fast gleichen in den Bogen (Ähnlichkeit ab 0.8).
- Startwert `bogen-40-2026-12-25`, einmal gezogen. Frage, Positionen und Belege sind dieselben wie am 19. Dezember.
- Erhan weiss, dass er einen Teil schon beurteilt hat. Er weiss nicht, welche, wie viele und woher.

## Auswertung (`auswerten.py`)

- Einheit ist der Satz. Verglichen werden nur die 32.
- Hauptzahl: Wie viele der 32 fallen in der Unterscheidung «belegt» gegen «nicht voll belegt» gleich aus? «Teilweise» und «nicht belegt» zählen zusammen, wie überall im Projekt.
- Daneben: gleich in allen drei Stufen, die Tabelle erstes gegen zweites Urteil, die Richtung jeder Abweichung. Eine Schätzung für die 59, gewichtet nach 28/27/4, mit Kappa, als Schätzung gekennzeichnet.
- Die 8 neuen Sätze werden getrennt genannt und nicht verglichen.

## Entscheid

- 28 oder mehr von 32 gleich (untere Grenze des 95-Prozent-Intervalls nach Wilson: 72 Prozent): Im Nachweis steht, dass seine Urteile in dieser Stichprobe stabil waren, mit den Zahlen.
- Weniger als 28: Im Nachweis steht, wie oft er abwich, und dass Unterschiede zwischen Prüfmodellen, die kleiner sind als diese Abweichung, nicht gedeutet werden.
- In beiden Fällen gelten die ersten Urteile weiter. Kein Bogen, keine Freigabe und keine Messung wird rückwirkend geändert.
- Unvollständig ausgefüllt: Es zählen die beurteilten Sätze, die Schwelle bleibt bei 87.5 Prozent, die Zahl der fehlenden wird genannt.

## Grenzen, die im Nachweis stehen

Dieselbe Person, wenige Tage Abstand, Erinnerung an einzelne Sätze ist möglich und würde die Übereinstimmung erhöhen. Seit dem 19. Dezember hat er weitere Sätze zu denselben Themen beurteilt. Übereinstimmung mit sich selbst belegt nicht, dass ein Urteil richtig ist, und ersetzt keine zweite Person.
