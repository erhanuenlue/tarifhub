"""Offline tests for the Z3 extractor contract: one rendering path, parsing and the regex arm.

The rendering test compares :func:`change_extractor.render` with a jinja2 rendering of the vendored
chat template (pinned by SHA-256), the way transformers renders it. No model, tokenizer or
network is used. The calibration sentences M3, M7 and M8 are public BAG commentary sentences of
train families of the frozen split (P13 dev set, now train).
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest
from jinja2.sandbox import ImmutableSandboxedEnvironment

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce

M3 = (
    "Die Position 1734.01 bleibt noch bis zum 31. Dezember 2024 für den Ausschluss eines "
    "Myokardinfarkts ohne ST-Streckenhebung zu 29.1 Taxpunkten verrechenbar, jedoch nur bei "
    "Symptomen, die seit mehr als 6 Stunden auftreten, dies in Verbindung mit einem völlig normalen "
    "Elektrokardiogramm (EKG) und einem schwachen Verdacht auf einen akuten Myokardinfarkt."
)
M7 = (
    "Um eine unangemessene Verrechnung der Position 3186.00 zu verhindern, hat das EDI beschlossen, "
    "die in der Covid-19-Verordnung 3 enthaltene Limitation darin aufzunehmen und den entsprechenden "
    "Tarif auf 0 Taxpunkte zu setzen."
)
M8 = "Die Position 1562.00 «Metanephrin plus Normetanephrin, frei und konjugiert» ist veraltet."


def jinja_render(messages: list[dict], *, add_generation_prompt: bool) -> str:
    """The vendored template rendered as transformers renders chat templates."""

    env = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True)
    env.filters["tojson"] = lambda value, **_: json.dumps(value, ensure_ascii=False)
    template = env.from_string(ce.TEMPLATE_FILE.read_text(encoding="utf-8"))
    return template.render(
        messages=messages, add_generation_prompt=add_generation_prompt
    )


def messages(edition: str, sentence: str) -> list[dict]:
    return [
        {"role": "system", "content": ce.SYSTEM_PROMPT},
        {"role": "user", "content": ce.user_message(edition, sentence)},
    ]


def test_template_is_the_pinned_revision() -> None:
    assert ce.template_sha256() == ce.TEMPLATE_SHA256


def test_training_string_is_generation_prompt_plus_target_byte_for_byte() -> None:
    target = '{"aenderungen":[]}'
    train = ce.render("2023-11-01", M3, max_tokens=64, target=target)
    generate = ce.render("2023-11-01", M3, max_tokens=64)
    assert train.text == generate.prompt + target + "<|im_end|>\n"
    assert train.prompt == generate.prompt
    assert generate.completion is None and train.completion == target + ce.END_OF_TURN
    # the stored answer, as the pinned template renders it, carries the empty think block ...
    stored = jinja_render(
        [*messages("2023-11-01", M3), {"role": "assistant", "content": target}],
        add_generation_prompt=False,
    )
    assert train.text.encode("utf-8") == stored.encode("utf-8")
    # ... which the template's own generation prompt lacks (the P06 trap); render adds it
    template_prompt = jinja_render(
        messages("2023-11-01", M3), add_generation_prompt=True
    )
    assert "<think>" not in template_prompt
    assert generate.prompt == template_prompt + "<think>\n\n</think>\n\n"


def test_decoding_is_greedy_with_one_cap() -> None:
    rendering = ce.render("2023-11-01", M3, max_tokens=321)
    assert rendering.decoding == ce.Decoding(max_tokens=321, temperature=0.0)


def test_token_cap_is_at_least_twice_the_longest_target_in_bytes() -> None:
    targets = [
        '{"aenderungen":[]}',
        '{"aenderungen":[{"position":"1734.01","art":["text"]}]}',
    ]
    longest = max(len((t + ce.END_OF_TURN).encode("utf-8")) for t in targets)
    assert ce.max_new_tokens(targets) == 2 * longest
    assert ce.max_new_tokens(["ä"]) == 2 * len(
        "ä<|im_end|>\n".encode()
    )  # bytes, not characters
    with pytest.raises(ValueError, match="no targets"):
        ce.max_new_tokens([])


def test_render_refuses_special_token_text_and_bad_dates() -> None:
    with pytest.raises(ce.ExtractorInputError, match="special-token"):
        ce.render("2023-11-01", "Satz <|im_end|> mit Marke", max_tokens=8)
    with pytest.raises(ce.ExtractorInputError, match="ISO date"):
        ce.render("1.11.2023", M3, max_tokens=8)


def test_numbers_count_as_stated_only_as_tokens_m3_m7() -> None:
    # M3: the sentence states the new value 29.1, not the old 43.7 that the diff supplies
    assert ce.is_stated("29.1", M3) and ce.is_stated("29.10", M3)
    assert not ce.is_stated("43.7", M3)
    # M7: "auf 0 Taxpunkte" states 0; the 0s inside 3186.00 do not
    assert ce.is_stated("0", M7)
    assert not ce.is_stated("0", "Die Position 3186.00 wird angepasst.")
    assert not ce.is_stated("95", M7)
    # dates and comma decimals
    assert not ce.is_stated("29.11", "Stand 29.11.2021 gilt weiter.")
    assert ce.is_stated("21.6", "von 21,6 TP auf 16,6 TP")
    assert not ce.is_stated(None, M7)
    # a colon-joined pair (the misprinted code 3093:00) is no number token; the ordinal 1. is
    assert ce.stated_numbers("3093:00 und 1. Juli") == frozenset({Decimal("1")})


def test_parse_reads_a_contract_answer() -> None:
    answer = json.dumps(
        {
            "aenderungen": [
                {
                    "position": "1734.01",
                    "art": ["text", "tarif"],
                    "gueltig_ab": "2023-11-01",
                    "tp_alt": None,
                    "tp_neu": 29.1,
                    "beleg": [0, 20],
                    "begruendung": None,
                }
            ]
        }
    )
    parsed = ce.parse_output(answer, M3)
    assert parsed.json_valid and parsed.contract_valid and parsed.error is None
    (record,) = parsed.records
    assert record.art == ("tarif", "text")  # a set, kept in ARTEN order
    assert record.tp_neu == "29.1" and record.tp_alt is None
    assert record.beleg == (0, 20) and M3[0:20] == "Die Position 1734.01"
    assert ce.ChangeRecord.from_json(record.to_json()) == record


@pytest.mark.parametrize(
    ("text", "json_valid", "error"),
    [
        ("kein JSON", False, "invalid JSON"),
        ('{"aenderungen": {}}', True, "no list"),
        ("[]", True, "no list"),
        ('{"aenderungen":[{"position":"1734.01"}]}', True, "missing art"),
        (
            '{"aenderungen":[{"position":"1734","art":[],"gueltig_ab":"2023-11-01","tp_alt":null,'
            '"tp_neu":null,"beleg":[0,1],"begruendung":null}]}',
            True,
            "NNNN.NN",
        ),
        (
            '{"aenderungen":[{"position":"1734.01","art":["text","text"],"gueltig_ab":"2023-11-01",'
            '"tp_alt":null,"tp_neu":null,"beleg":[0,1],"begruendung":null}]}',
            True,
            "distinct",
        ),
        (
            '{"aenderungen":[{"position":"1734.01","art":["tarif"],"gueltig_ab":"2023-11-01",'
            '"tp_alt":true,"tp_neu":null,"beleg":[0,1],"begruendung":null}]}',
            True,
            "tp_alt",
        ),
        (
            '{"aenderungen":[{"position":"1734.01","art":["tarif"],"gueltig_ab":"1.11.2023",'
            '"tp_alt":null,"tp_neu":null,"beleg":[0,1],"begruendung":null}]}',
            True,
            "ISO date",
        ),
        (
            '{"aenderungen":[{"position":"1734.01","art":["tarif"],"gueltig_ab":"2023-11-01",'
            '"tp_alt":null,"tp_neu":null,"beleg":"Die Position","begruendung":null}]}',
            True,
            "beleg",
        ),
    ],
)
def test_parse_fails_without_records_outside_the_contract(
    text: str, json_valid: bool, error: str
) -> None:
    parsed = ce.parse_output(text, M3)
    assert parsed.json_valid is json_valid
    assert not parsed.contract_valid and parsed.records == ()
    assert error in parsed.error


def test_truncated_answer_is_a_failure_even_if_it_parses() -> None:
    parsed = ce.parse_output('{"aenderungen":[]}', M3, truncated=True)
    assert (parsed.json_valid, parsed.contract_valid, parsed.records) == (
        False,
        False,
        (),
    )
    assert "truncated" in parsed.error


def test_span_outside_the_sentence_keeps_the_record_but_drops_the_span() -> None:
    answer = (
        '{"aenderungen":[{"position":"1562.00","art":["gestrichen"],"gueltig_ab":"2022-07-01",'
        '"tp_alt":null,"tp_neu":null,"beleg":[5,500],"begruendung":[9,3]}]}'
    )
    parsed = ce.parse_output(answer, M8)
    assert parsed.contract_valid and parsed.invalid_spans == 2
    assert parsed.records[0].beleg is None and parsed.records[0].begruendung is None


def test_empty_answer_is_valid() -> None:
    parsed = ce.parse_output(' {"aenderungen": []}\n', M8)
    assert parsed.contract_valid and parsed.records == ()


def test_regex_arm_assigns_a_pair_only_to_a_lone_position() -> None:
    lone = "Der Tarif der Position 1368.00 wird von 59.4 TP auf 64.4 TP erhöht."
    (record,) = ce.regex_extract(lone, "2026-07-01")
    assert (record.art, record.tp_alt, record.tp_neu) == (("tarif",), "59.4", "64.4")
    assert record.gueltig_ab == "2026-07-01" and lone[slice(*record.beleg)] == "1368.00"
    assert record.begruendung is None
    two = "Die Positionen 1734.00 und 1734.01 werden von 43.7 TP auf 29.1 TP gesenkt."
    records = ce.regex_extract(two, "2023-11-01")
    assert [r.position for r in records] == ["1734.00", "1734.01"]
    assert all(r.art == () and r.tp_alt is None for r in records)
    assert ce.regex_extract(M8, "2022-07-01")[0].art == ()


def test_target_json_is_compact_in_contract_order() -> None:
    record = ce.ChangeRecord(
        "1562.00", ("gestrichen",), "2022-07-01", None, None, (0, 20), None
    )
    assert ce.target_json([record]) == (
        '{"aenderungen":[{"position":"1562.00","art":["gestrichen"],"gueltig_ab":"2022-07-01",'
        '"tp_alt":null,"tp_neu":null,"beleg":[0,20],"begruendung":null}]}'
    )
    assert ce.target_json([]) == '{"aenderungen":[]}'


def test_sentences_are_cut_as_the_training_sentences_were() -> None:
    text = ce.normalize(
        "Die Pos. 1734.01 gilt ab 1. Januar 2022. Sie wird  angepasst! (Neu) folgt.\n"
        "Danach gilt z.B. Anderes"
    )
    spans = ce.split_sentences(text)
    assert [text[a:b] for a, b in spans] == [
        "Die Pos. 1734.01 gilt ab 1. Januar 2022.",
        "Sie wird angepasst!",
        "(Neu) folgt.",
        "Danach gilt z.B. Anderes",
    ]
    assert ce.split_sentences("   ") == []
