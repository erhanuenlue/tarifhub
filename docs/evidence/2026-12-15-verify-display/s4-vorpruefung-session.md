# Vorprüfung der Session zu S4 (bitte erst nach dem eigenen Urteil lesen)

Das ist die Lesung des Modells, das den Code geschrieben hat, kein unabhängiges Urteil. Das Urteil zu S4 gehört Erhan ([Prüfblatt](s4-pruefblatt.md)). Verglichen wurde jede Aussage nur mit den zitierten Passagen.

| Lauf | Aussage | Vorprüfung | Grund |
| --- | --- | --- | --- |
| Claude 1 | 2, 3, 4, 5, 6, 9 | belegt | Inhalt, Beträge und Zuordnung stehen so in den Passagen. |
| Claude 1 | 10 | belegt | Die steigenden Kosten pro Analyse stehen im eigenen Satz und sind nicht als Grund für den Aufwand bei der Auftragstaxe angegeben. |
| Claude 2 | 2, 3, 4, 5, 6, 7, 8 | belegt | In Aussage 6 fehlt, dass 22,0 % für Privat- und 28,5 % für Spitallaboratorien gilt («bzw.» lässt es offen). |
| Claude 3 | 3, 4, 5, 6, 10 | belegt | In Aussage 4 steht «deshalb»; die Passage sagt «in diesem Zusammenhang». |
| Claude 3 | 7 | belegt, ungenau | «unter anderem» lässt weitere Positionen mit 10 % vermuten; die Aussage nennt aber alle sieben. |
| Claude 3 | 11 | **teilweise** | Die Aussage nennt sinkende Geburtenzahlen als Grund für den höheren Aufwand bei der Auftragstaxe. Die Passage sagt: «Mit sinkenden Geburtenzahlen steigen die Kosten pro Analyse». Beide Prüfmodelle haben sie bestätigt. |
| Lokal 1, 2, 3 | 2 | belegt | Die drei Läufe sind wortgleich. |
| 14. Dezember, Claude 1 | 10 | **teilweise** | Gleiches Muster: «Hinzu kommen ... sinkende Geburtenzahlen» reiht sie unter den Aufwand bei der Auftragstaxe ein. |

Zusammen: 24 gezeigte Aussagen, davon nach dieser Lesung 23 belegt (eine mit ungenauem Wort), 1 teilweise, 0 unbelegt. Dazu die Aussage vom 14. Dezember: teilweise.

Das Muster «sinkende Geburtenzahlen als Grund» kann der Code dieses Tickets nicht fangen: Die Zahlen stehen in der Passage, und das Wort «Gründe» verbindet mehrere Sätze. Es braucht eine Frage nach der Verknüpfung in den Prüfmodellen (Ticket «Prüfer v2»).
