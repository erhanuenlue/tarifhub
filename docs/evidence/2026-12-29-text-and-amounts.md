# 29 December 2026 · The check of the text

A model can stop before it finishes a sentence or copy a mark of the prompt into its answer.
A reader could see «… zu kürzen (`<passage id=`» at «Entwurf» and «Prüfung» on the main page
or on the comparison page. Code builds the valid answer on the main page separately.

## What a reader sees

Both product routes use the check of the text. A statement with an unfinished ending, an open bracket
or quotation, a passage identifier or a prompt tag is withheld whole. Its public reason is
«Der Text der Aussage ist abgebrochen oder enthält technische Zeichen». A reader sees no part of
the rejected statement in the response. The run record keeps the original draft.

If the next statement starts with «Mit dieser Reduktion …», it can now appear to explain a different
position. The check also withholds references it recognises in the first sentence of that statement
and follows the chain until a fresh start. A pronoun can occur anywhere in the sentence. A noun
such as «der Schritt» counts when the sentence names no position. This can remove a correct statement,
and the check can miss a reference or a broken ending in unfamiliar wording.

The gate preserves the earlier attribution vetoes first. It repeats attribution and the check of the text
until no further statement disappears. The checks only withhold. A statement confirmed against the brief
skips the check of the text. The comparison page introduces the list with «bei jeder Aussage», which
does not spell out this exception. A simulation of a live answer shows the product list even when the mock
uses earlier data. A stored run marked as a replay lists only the earlier checks.

*Added on 31 December 2026. The comparison page now names the exception in the seventh check. A stored run still lists only the earlier checks.*

## Development evidence

Before the change, a test with scripted providers and judges that confirm everything showed both a broken
sentence and one with a passage identifier on the local and Claude routes. The same test now withholds
both (`test_a_broken_text_reaches_no_reader_on_either_route`). Further tests cover a reference after
a broken statement, an intervening fresh subject and an earlier veto that must stand.

[count.py](2026-12-29-text-and-amounts/count.py) treats all 1375 statements in 189 recorded development
answers about 1 January and 1 July 2026 as visible before the check of the text. It finds 8 broken texts
and one reference after a removal ([counts.json](2026-12-29-text-and-amounts/counts.json)).
Of the eight broken texts, six contain a passage number and two copy a table without its ending. These counts describe the drafts.
They say nothing about the truth of the statements or the frequency of errors on new answers.

## Two faults with amounts remain open

Both faults can still appear in model text at «Entwurf» and «Prüfung» on the main page and on the comparison
page. Neither can occur in the valid answer through this path. Code builds that answer from the brief.

- Behind the cut of 1245.00, «Mit dieser Massnahme sollen jährlich rund CHF 85 Millionen eingespart werden»
  appears to give the saving to that position. The commentary gives it to the proposed cut of the Auftragstaxe.
- «Die Auftragstaxe wird um CHF 10.- reduziert» presents the recommendation as the decision. The decision
  was CHF 5.

Two rounds of finer word rules failed. Each repair opened the other direction. A forecast could hide a
decision, and a comma could separate a correct amount from its verb. The next attempt started from the
owners of the amounts in the cited passages and accepted only a few forms of proposal. It withheld
correct statements in unfamiliar forms on purpose.

A prototype withheld 49 of 1375 development statements for the two amount causes, compared with 11 at
`9c4f99d4`. Another session tried that prototype on 176 July statements the earlier product showed.
It withheld 10. Six were among the nine that missed the asked position and the author had judged four
right. Removing every following statement without its own named position withheld 19 of 176 and about
20 more of the 1375. These figures helped choose the rule. They describe the prototype and give no
independent measurement. Chapter 10 keeps the earlier product results at `6925c886`.

The candidate at `672f9555` withheld 69 of 1375 for those two causes. With supporting judges it withheld
all 119 wrong examples in two development sets and showed all 18 right ones. Separate tests documented
38 correct wordings withheld on purpose. A further review found seven ways through, reproduced in nine
examples. These included a comparison mistaken for the subject and «10-Franken-Kürzung», which the code
did not recognise as an amount. Even removing all accepted proposal forms left that example visible
and withheld a correct report. The amount rule was therefore left out.

The gate version stays `answer-gate/7`. Replays keep `answer_gate.RECORDED` as the default. Official
values, prompts, thresholds, approvals and recorded answers stay unchanged.
