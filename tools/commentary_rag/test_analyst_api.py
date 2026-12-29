"""Offline tests for the Change Analyst API (ADR-030): the HTTP contract over
``change_brief.build``.

The API runs in-process (FastAPI's TestClient, no socket) against the temporary repository of
``test_change_brief``: the committed fixture workbooks of January and July 2026 (4700 from 21.6 to
16.6 TP, 1368 from 59.4 to 64.4 TP), imported by the real manifest import, and generated PDFs read
by the real poppler tools (pdftotext, pdfinfo, pdftoppm). Only e5 is a stand-in. Expected values are
the fixture figures and the generated documents, never recomputed by the code under test.

    scripts/analyst python -m pytest tools/commentary_rag/test_analyst_api.py -q
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import re
import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import anthropic
import anyio
import httpx
import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import analyst_trace
import claim_verifier
import generation
import local_provider
import product_evidence
import second_check
import section_reader
from test_change_brief import JAN, JUL, _tree
from test_change_brief import brief as cli_brief
from test_change_brief import env  # noqa: F401 - the shared repository fixture
from test_product_evidence import OLD_ANSWER

AMENDMENT = "data/raw/bag/al/2026-07-01/Änderungen.pdf"


@pytest.fixture()
def api(env, tmp_path, monkeypatch):  # noqa: F811 - the fixture imported above
    """The API over the fixture repository, with its own cache and runs folders."""
    monkeypatch.setenv("TARIFHUB_ANALYST_MANIFEST", str(env["manifest"]))
    monkeypatch.setenv("TARIFHUB_ANALYST_CACHE", str(tmp_path / "cache"))
    monkeypatch.setenv("TARIFHUB_ANALYST_RUNS", str(tmp_path / "runs"))
    monkeypatch.setattr(analyst_api, "_STATE", {"briefs": 0})
    monkeypatch.setattr(analyst_api, "DOCUMENTS", analyst_api._Documents())
    return TestClient(analyst_api.app)


def get_brief(api, *positions: str, start: str = JAN, end: str = JUL):
    return api.get(
        "/api/v1/brief", params={"position": list(positions), "from": start, "to": end}
    )


def sha(env, relative: str) -> str:  # noqa: F811
    return hashlib.sha256((env["root"] / relative).read_bytes()).hexdigest()


def test_a_brief_carries_the_official_values_its_run_id_and_its_timings(api):
    response = get_brief(api, "4700.00", "1368.00")
    assert response.status_code == 200, response.text
    body = response.json()
    assert re.fullmatch(r"ca-\d{8}T\d{6}Z-[0-9a-f]{8}", body["run_id"])
    changes = {p["bag_code"]: p["changes"] for p in body["brief"]["positions"]}
    assert changes == {
        "4700.00": [{"field": "tax_points", "from_value": "21.6", "to_value": "16.6"}],
        "1368.00": [{"field": "tax_points", "from_value": "59.4", "to_value": "64.4"}],
    }
    assert body["timings"]["cold"] is True
    assert 0 <= body["timings"]["build_ms"] <= body["timings"]["total_ms"]
    assert get_brief(api, "4700.00").json()["timings"]["cold"] is False


def test_each_official_value_names_its_frozen_records(api):
    records = get_brief(api, "4700.00").json()["records"]["4700.00"]
    assert [(r["edition"], r["tax_points"]) for r in records] == [
        (JAN, "21.6"),
        (JUL, "16.6"),
    ]
    assert all(
        r["version"] >= 1 and re.fullmatch(r"[0-9a-f]{64}", r["record_hash"])
        for r in records
    )
    assert records[0]["record_hash"] != records[1]["record_hash"]


def test_the_api_serves_the_command_line_brief_unchanged(api, env, capsys):  # noqa: F811
    assert get_brief(api, "4700.00", "1368.00").json()["brief"] == cli_brief(
        env, capsys, "4700.00", "1368.00"
    )


def test_an_official_value_points_at_the_amendment_page_and_line_that_state_it(
    api,
    env,  # noqa: F811 - the fixture imported above
):
    body = get_brief(api, "4700.00").json()
    (anchor,) = [a for a in body["anchors"] if a["claim"] == "official_amendment"]
    assert anchor["document_sha256"] == sha(env, AMENDMENT)
    assert (
        anchor["page"] == 4
    )  # the generated amendment prints 4700.00 on its fourth page
    assert anchor["find"] == ["4700.00", "21.6", "16.6"]
    assert (anchor["role"], anchor["status"], anchor["edition"]) == (
        "official_amendment",
        "confirmed",
        JUL,
    )
    assert anchor["bag_url"].endswith("#page=4")

    view = api.get(
        f"/api/v1/sources/{anchor['document_sha256']}/pages/4",
        params={"mode": "row", "find": anchor["find"]},
    ).json()
    assert view["found"] is True
    assert len(view["boxes"]) == 3
    assert all(
        0 <= b["x0"] < b["x1"] <= 1 and 0 <= b["y0"] < b["y1"] <= 1
        for b in view["boxes"]
    )
    image = api.get(view["image"])
    assert image.status_code == 200
    assert image.content.startswith(b"\x89PNG")


def test_a_number_on_no_line_of_the_page_is_not_reported_as_found(api, env):  # noqa: F811
    view = api.get(
        f"/api/v1/sources/{sha(env, AMENDMENT)}/pages/4",
        params={"mode": "row", "find": ["4700.00", "99.9"]},
    ).json()
    assert view["found"] is False


def test_a_quote_over_a_page_break_opens_both_pages_at_their_own_words(
    api, env, tmp_path, monkeypatch  # noqa: F811 - the fixture imported above
):
    """F08: "... nicht zutreffen:" ends page 3 and the list that continues it stands on page 4."""
    import test_change_brief  # noqa: PLC0415 - the generated July of that test

    manifest = test_change_brief.build_repo(tmp_path / "styled", july_pdf=test_change_brief.styled_july())
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'styled' / 'al.db'}")
    monkeypatch.setenv("TARIFHUB_ANALYST_MANIFEST", str(manifest))
    body = get_brief(api, "4700.00").json()
    opened = [
        a
        for a in body["anchors"]
        if a["claim"] == "commentary"
        and (a["text"].endswith("nicht zutreffen:") or a["text"].startswith("• Als einziger"))
    ]
    assert [(a["page"], a["status"]) for a in opened] == [
        (3, "verified_on_page"),
        (4, "verified_on_page"),
    ]
    for anchor in opened:
        view = api.get(
            f"/api/v1/sources/{anchor['document_sha256']}/pages/{anchor['page']}",
            params={"mode": "text", "find": anchor["find"]},
        ).json()
        assert view["found"] is True and view["boxes"], anchor["page"]


# --- one sentence printed twice on a page (F05 of the review of 352d7ce) ---------------------------

SENTENCE = "Diese Änderungen treten per 1. Juli 2026 in Kraft."


def _line(text: str, y: float) -> list[tuple[str, float, float, float, float]]:
    x, out = 50.0, []
    for word in text.split():
        out.append((word, x, y, x + 6 * len(word), y + 12))
        x += 6 * len(word) + 4
    return out


TWICE_ON_A_PAGE = [
    *_line("2.2 Immunhämatologie", 50),
    *_line(SENTENCE, 64.4),
    *_line("2.3 Genetische Positionen", 290),
    *_line(SENTENCE, 307.5),
]


@pytest.mark.parametrize(("occurrence", "y"), [(None, 64.4), (0, 64.4), (1, 307.5)])
def test_a_quote_is_marked_at_the_occurrence_the_brief_counted(occurrence, y):
    found, boxes = analyst_api.mark_text(TWICE_ON_A_PAGE, SENTENCE, occurrence=occurrence)
    assert found and len(boxes) == len(SENTENCE.split())
    assert {b[1] for b in boxes} == {y}


@pytest.mark.parametrize("occurrence", [2, 7])
def test_an_occurrence_the_page_does_not_hold_is_not_found_and_marks_nothing(occurrence):
    assert analyst_api.mark_text(TWICE_ON_A_PAGE, SENTENCE, occurrence=occurrence) == (False, [])


def test_the_page_view_marks_the_occurrence_it_is_asked_for(
    api, env, tmp_path, monkeypatch  # noqa: F811 - the fixture imported above
):
    import test_change_brief  # noqa: PLC0415 - the generated July of that test

    manifest = test_change_brief.build_repo(
        tmp_path / "twice", july_pdf=test_change_brief.styled_july(twice=True)
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'twice' / 'al.db'}")
    monkeypatch.setenv("TARIFHUB_ANALYST_MANIFEST", str(manifest))
    body = get_brief(api, "4700.00").json()
    (anchor,) = [
        a for a in body["anchors"] if a["claim"] == "in_force" and a["text"] == test_change_brief.TWICE
    ]
    assert (anchor["page"], anchor["occurrence"]) == (2, 1)

    def view(**extra):
        params = {"mode": "text", "find": anchor["find"], **extra}
        return api.get(
            f"/api/v1/sources/{anchor['document_sha256']}/pages/2", params=params
        ).json()

    first, second, impossible = view(), view(occurrence=1), view(occurrence=2)
    assert first["found"] and second["found"]
    assert min(b["y0"] for b in second["boxes"]) > max(b["y1"] for b in first["boxes"])
    assert view(occurrence=0)["boxes"] == first["boxes"]  # no occurrence: the first, as before
    assert (impossible["found"], impossible["boxes"]) == (False, [])


def test_a_commentary_quote_is_marked_on_its_page_across_its_lines(api):
    body = get_brief(api, "1368.00").json()
    quote = next(
        a
        for a in body["anchors"]
        if a["claim"] == "commentary"
        and "von 59.4 TP auf 64.4 TP erhöht" in (a["text"] or "")
    )
    assert quote["status"] == "verified_on_page"
    view = api.get(
        f"/api/v1/sources/{quote['document_sha256']}/pages/{quote['page']}",
        params={"mode": "text", "find": quote["find"]},
    ).json()
    assert view["found"] is True
    assert (
        len({round(b["y0"], 3) for b in view["boxes"]}) == 2
    )  # the sentence spans two lines


def test_a_quote_broken_by_a_line_hyphen_is_still_marked():
    words = [
        ("Neugeborenen-", 0.0, 0.0, 10.0, 10.0),
        ("Screen-", 0.0, 12.0, 10.0, 22.0),
        ("ing", 0.0, 24.0, 5.0, 34.0),
        ("bleibt", 6.0, 24.0, 12.0, 34.0),
    ]
    found, boxes = analyst_api.mark_text(words, "Neugeborenen-Screening bleibt")
    assert found is True
    assert len(boxes) == 4


# page 3 of the commentary of July 2026 as printed: the brief's sentence of section 2.2 starts with
# «Empfehlungen», broken at the line's end ("Emp-" / "fehlungen"), which the introduction prints
# whole at the end of a line, followed by "der" (the pair B ticket of 2026-12-18)
FRAGMENT = (
    "Empfehlungen der SVMT und der B-CH SRK für Fachpersonen, Laboratorien und medizinische "
    "Institutionen zu immunhämatologischen und molekularen Untersuchungen an Patientenblutproben» "
    "zu den immunhämatologischen Positionen 1012.00, 1013.00, 1281.10, 1288.00, 1653.00, 1744.00 "
    "und 1745.00 wird auf die neue seit 01.02.2026 gültige Version aktualisiert."
)
PAGE_3 = [
    *_line("neuen Gegebenheiten anzupassen. Das EDI berücksichtigt dabei die Beurteilungen und Empfehlungen", 143.4),
    *_line("der zuständigen beratenden Kommissionen. Dabei handelt es sich um die Eidgenössische Kommission", 156.3),
    *_line("Das Referenzdokument «Transfusionsmedizinische Laboruntersuchungen an Patientenproben. Emp-", 701.0),
    *_line("fehlungen der SVMT und der B-CH SRK für Fachpersonen, Laboratorien und medizinische Institutionen", 714.1),
    *_line("zu immunhämatologischen und molekularen Untersuchungen an Patientenblutproben» zu den immun-", 727.0),
    *_line("hämatologischen Positionen 1012.00, 1013.00, 1281.10, 1288.00, 1653.00, 1744.00 und 1745.00 wird", 740.0),
    *_line("auf die neue seit 01.02.2026 gültige Version aktualisiert.", 753.2),
]


@pytest.mark.parametrize("occurrence", [None, 0])
def test_a_quote_whose_first_word_is_broken_at_a_line_end_is_marked_where_it_stands(occurrence):
    """The quote's first word may start a run where the page breaks it ("Emp-" + "fehlungen"): its
    two words earlier on the page, whole, are not the quote (they marked 143.4 and 156.3)."""
    found, boxes = analyst_api.mark_text(PAGE_3, FRAGMENT, occurrence=occurrence)

    assert found is True
    assert sorted({b[1] for b in boxes}) == [701.0, 714.1, 727.0, 740.0, 753.2]
    broken = next(w for w in PAGE_3 if w[0] == "Emp-")
    assert [w for w in PAGE_3 if w[2] == 701.0 and w[1:] in boxes] == [broken]


# page 5 of the commentary of July 2026 as printed, and two entries of the list's PDF
PAGE_5 = [
    *_line("Von 2019 bis 2023 nahmen die von Privat- und Spitallaboratorien durchgeführten Laboranaly-", 100.0),
    *_line("sen um 22,0 % respektive 28,5 % zu. Dies zeigt", 113.0),
    *_line("• eine Senkung um 10 % mit Ausnahme", 126.0),
]
PRINTED_SIGNS = [
    *_line("bei Patienten und Patientinnen ≥ 65 Jahre", 100.0),
    *_line("Referenz ≤ 0.03 nmol/l", 200.0),
    *_line("bei ≥ 400 gesunden Probanden", 300.0),
]


def _marked(words, text, occurrence=None):
    found, boxes = analyst_api.mark_text(words, text, occurrence=occurrence)
    assert len(boxes) == len(set(boxes))
    return found, [(w[0], w[2]) for w in words if w[1:] in boxes]


@pytest.mark.parametrize(
    ("words", "text"),
    [
        (PAGE_5, "Von 2019 bis 2023 nahmen die von Privat- und Spitallaboratorien durchgeführten Laboranaly- sen um 22,0 % respektive 28,5 % zu."),
        (PAGE_5, "um 22,0 % respektive 28,5 %"),  # the quote ends with the sign
        (PAGE_5, "% respektive 28,5 % zu."),  # and begins with it
        (PAGE_5, "• eine Senkung um 10 % mit Ausnahme"),
        (PRINTED_SIGNS, "Patientinnen ≥ 65 Jahre"),
        (PRINTED_SIGNS, "≤ 0.03 nmol/l"),
        (PRINTED_SIGNS, "bei ≥ 400 gesunden"),
    ],
)
def test_a_sign_that_stands_alone_is_marked_with_the_words_beside_it(words, text):
    found, marked = _marked(words, text)
    assert found and [w for w, _ in marked] == text.split()


def test_a_sign_is_marked_only_where_the_quote_prints_it():
    """Not the page's other signs, not one the quote leaves out, and none the page does not print there."""
    assert _marked(PAGE_5, "respektive 28,5 % zu.")[1] == [("respektive", 113.0), ("28,5", 113.0), ("%", 113.0), ("zu.", 113.0)]
    assert [w for w, _ in _marked(PAGE_5, "um 22,0 respektive 28,5 zu.")[1]] == ["um", "22,0", "respektive", "28,5", "zu."]
    assert [w for w, _ in _marked(PAGE_5, "um 22,0 % ≥ respektive 28,5 % zu.")[1]] == "um 22,0 % respektive 28,5 % zu.".split()


def test_a_sign_decides_neither_whether_a_quote_is_found_nor_where():
    twice = [*_line("um 10 zu", 50), *_line("um 10 % zu", 80)]
    assert _marked(twice, "um 10 % zu") == (True, [("um", 50), ("10", 50), ("zu", 50)])
    assert _marked(twice, "um 10 % zu", 1) == (True, [("um", 80), ("10", 80), ("%", 80), ("zu", 80)])


@pytest.mark.parametrize(("occurrence", "y"), [(None, 100.0), (0, 100.0), (1, 300.0), (2, None)])
def test_a_text_of_signs_alone_is_marked_at_its_occurrence(occurrence, y):
    assert _marked(PRINTED_SIGNS, "≥", occurrence) == ((True, [("≥", y)]) if y else (False, []))


@pytest.mark.parametrize("text", ["", " ", "§", "≥ ≤"])
def test_signs_the_page_does_not_print_so_are_not_found(text):
    assert _marked(PRINTED_SIGNS, text) == (False, [])


def test_a_quote_continued_in_a_footnote_is_marked_in_both_regions():
    sentence = "Die Argumente treffen im Falle des Screenings nicht zu".split()
    footnote = "Medienmitteilung Runder Tisch einigt sich".split()
    filler = "Weitere Zeilen des Textes stehen dazwischen".split()
    words = [
        (w, float(i * 10), 100.0, float(i * 10 + 8), 110.0)
        for i, w in enumerate(sentence)
    ]
    words += [
        (w, float(i * 10), 200.0, float(i * 10 + 8), 210.0)
        for i, w in enumerate(filler)
    ]
    words += [
        (w, float(i * 10), 700.0, float(i * 10 + 8), 710.0)
        for i, w in enumerate(footnote)
    ]
    found, boxes = analyst_api.mark_text(words, " ".join(sentence + footnote))
    assert found is True
    assert {b[1] for b in boxes} == {
        100.0,
        700.0,
    }  # the sentence and the footnote, not the filler
    assert len(boxes) == len(sentence) + len(footnote)


def test_a_workbook_row_shows_the_stored_text_beside_the_contract_value(api):
    anchor = next(
        a
        for a in get_brief(api, "4700.00").json()["anchors"]
        if a["claim"] == "workbook" and a["edition"] == JUL
    )
    cells = f"/api/v1/sources/{anchor['document_sha256']}/cells"
    view = api.get(cells, params={"position": "4700.00"}).json()
    assert (view["sheet"], view["position"], view["edition"]) == (
        "Deutsch",
        "4700.00",
        JUL,
    )
    tp = next(c for c in view["cells"] if c["column"] == "TP")
    assert tp["contract_value"] == "16.6"
    # The cell text exactly as the fixture's XML stores it (<v>16.6</v>), compared as a string. The
    # fixture stores the shortest spelling, so this cannot tell the stored text from a re-rendered float.
    assert tp["raw"] == "16.6"
    assert re.fullmatch(rf"[A-Z]+{view['row']}", tp["cell"])
    assert api.get(cells, params={"position": "1234.00"}).status_code == 404


def test_an_original_is_served_only_while_it_has_its_manifest_hash(api, env):  # noqa: F811
    digest = sha(env, AMENDMENT)
    path = env["root"] / AMENDMENT
    served = api.get(f"/api/v1/sources/{digest}")
    assert served.status_code == 200
    assert served.content == path.read_bytes()
    assert served.headers["x-content-sha256"] == digest
    assert served.headers["content-type"] == "application/pdf"

    path.write_bytes(
        path.read_bytes() + b"\n% altered after the manifest was written\n"
    )
    refused = api.get(f"/api/v1/sources/{digest}")
    assert refused.status_code == 409
    assert refused.headers["content-type"].startswith("application/problem+json")
    assert refused.json()["title"] == "Quelle weicht ab"
    assert api.get(f"/api/v1/sources/{digest}/pages/4").status_code == 409


def test_a_selection_that_cannot_be_briefed_is_refused_with_a_problem(api, env):  # noqa: F811
    cases = [
        (get_brief(api, "47OO.00"), 422),
        (get_brief(api, "4700.00", start=JUL, end=JAN), 422),
        (get_brief(api, "4700.00", start="2025-01-01"), 422),
        (api.get(f"/api/v1/sources/{'0' * 64}"), 404),
        (api.get(f"/api/v1/sources/{'Z' * 64}"), 422),
        (api.get(f"/api/v1/sources/{sha(env, AMENDMENT)}/pages/99"), 404),
    ]
    for response, status in cases:
        assert response.status_code == status, response.text
        assert response.headers["content-type"].startswith("application/problem+json")
        assert {"title", "status", "detail"} <= set(response.json())


def test_each_brief_is_recorded_under_its_run_id(api, tmp_path):
    body = get_brief(api, "4700.00").json()
    record = json.loads(
        (tmp_path / "runs" / f"{body['run_id']}.json").read_text(encoding="utf-8")
    )
    assert record["request"] == {"positions": ["4700.00"], "from": JAN, "to": JUL}
    assert record["timings"] == body["timings"]
    served = json.dumps(body["brief"], ensure_ascii=False, sort_keys=True)
    assert record["brief_sha256"] == hashlib.sha256(served.encode("utf-8")).hexdigest()


def test_the_api_writes_nothing_beside_its_cache_and_runs(api, env):  # noqa: F811
    before = _tree(env["root"])
    body = get_brief(api, "4700.00", "1368.00").json()
    for anchor in body["anchors"]:
        digest = anchor["document_sha256"]
        if anchor["mode"] == "cells":
            api.get(f"/api/v1/sources/{digest}/cells", params={"position": "4700"})
        else:
            api.get(f"/api/v1/sources/{digest}/pages/{anchor['page']}/image")
    assert _tree(env["root"]) == before


def test_health_and_editions_name_the_served_manifest(api, env):  # noqa: F811
    health = api.get("/api/v1/health").json()
    assert health["editions"] == [JAN, JUL]
    assert health["manifest_sha256"] == sha(env, "data/manifests/bag-al.json")
    listed = api.get("/api/v1/editions").json()["editions"]
    roles = {
        (d["edition"], d["kind"]): d["role"] for e in listed for d in e["documents"]
    }
    assert roles[(JUL, "amendment_pdf")] == "official_amendment"
    assert roles[(JUL, "commentary_pdf")] == "commentary"
    assert roles[(JAN, "full_list_xlsx")] == "official_list"


class CitingOllama:
    """Ollama's /api/chat, scripted: counts, then one answer citing the first passage it was given."""

    def __init__(self) -> None:
        self.requests: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        """A token count, or an answer that cites the first passage of the user message."""
        body = json.loads(request.content)
        self.requests.append(body)
        if body["options"]["num_predict"] == 1:  # the count
            return httpx.Response(200, json={"prompt_eval_count": 900, "eval_count": 1})
        first = re.search(
            r'<passage id="([^"]+)"', body["messages"][1]["content"]
        ).group(1)
        answer = {
            "status": "partial",
            "claims": [{"text": "Der Tarif steigt.", "citations": [first]}],
            "missing_evidence": ["die Begründung"],
        }
        return httpx.Response(
            200,
            json={
                "message": {"role": "assistant", "content": json.dumps(answer)},
                "prompt_eval_count": 900,
                "eval_count": 40,
                "done_reason": "stop",
            },
        )


def test_a_fresh_local_answer_is_booked_in_the_product_books_and_recorded(
    api, tmp_path, monkeypatch
):
    ollama = CitingOllama()
    monkeypatch.setattr(analyst_api, "_LOADED", {})
    original = local_provider.client
    monkeypatch.setattr(
        analyst_api.local_provider,
        "client",
        lambda url, **options: original(
            url, upstream=httpx.MockTransport(ollama), **options
        ),
    )
    brief = get_brief(api, "4700.00", "1368.00").json()
    response = api.post(
        "/api/v1/agent-runs",
        json={
            "positions": ["4700.00", "1368.00"],
            "from": JAN,
            "to": JUL,
            "brief_run_id": brief["run_id"],
        },
    )
    assert response.status_code == 200, response.text
    run = response.json()
    assert (run["outcome"], run["provider"]["route"]) == ("answer", "local")
    assert "status" not in run  # the model's own word is no status of the answer (#182)
    assert run["cost_usd"] == 0.0 and run["brief_run_id"] == brief["run_id"]
    assert run["question"] == brief["brief"]["retrieval"]["question"]
    record = run_record(tmp_path, run)
    assert (record["status"], run["answer"]["claims"]) == ("partial", [])  # no judge, no claim
    cited = record["answer"]["claims"][0]["citations"][0]
    (passage,) = [p for p in run["passages"] if p["passage_id"] == cited]
    assert passage["how"] == "brief" and passage["document_sha256"] == sha(
        env_root(tmp_path), "data/raw/bag/al/2026-07-01/Kommentar 2026-07-01.pdf"
    )
    ledger = [
        json.loads(line)
        for line in (tmp_path / "runs" / "books" / "analyst-local-ledger.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert ledger[0]["event"] == "books" and ledger[0]["budget_usd"] == 0.0
    assert {e["event"] for e in ledger[1:]} == {"reserve", "settle"}
    assert record["kind"] == "agent" and record["record"]["outcome"] == "answer"


def test_a_passage_under_the_refused_applications_reaches_the_model_and_the_page_with_that_heading(
    api, monkeypatch
):
    """The chapter's heading stands with one passage of the chapter or, as here, with none: the model
    read of a refused application like of a change (passage_links.under_refused)."""
    ollama = CitingOllama()
    monkeypatch.setattr(analyst_api, "_LOADED", {})
    monkeypatch.setattr(analyst_api, "_HEADINGS", {})
    chapter = section_reader.Heading(1, "2", "2. Abgelehnte Anträge")
    monkeypatch.setattr(section_reader, "headings", lambda data: [chapter] if b"2.5 Position" in data else [])
    original = local_provider.client
    monkeypatch.setattr(
        analyst_api.local_provider,
        "client",
        lambda url, **options: original(url, upstream=httpx.MockTransport(ollama), **options),
    )
    run = api.post("/api/v1/agent-runs", json={"positions": ["1368.00"], "from": JAN, "to": JUL}).json()
    assert run["outcome"] == "answer"
    given = re.findall(r'<passage id="([^"]+)"[^>]*abschnittstitel="([^"]*)"', ollama.requests[-1]["messages"][1]["content"])
    of_july = [title for pid, title in given if pid.startswith(JUL)]
    assert of_july and all(title.startswith("Abgelehnte Anträge: ") for title in of_july)
    assert not any("Abgelehnte" in title for pid, title in given if pid.startswith(JAN))
    assert {p["section_title"] for p in run["passages"] if p["passage_id"].startswith(JUL)} <= set(of_july)


def test_the_headings_of_a_document_that_cannot_be_read_stop_no_run_and_the_log_says_so(monkeypatch, caplog):
    def gone(sha256, approved):
        raise analyst_api._Refusal(503, "Quelle nicht verfügbar", "k.pdf is not on this installation")

    monkeypatch.setattr(analyst_api, "_HEADINGS", {})
    monkeypatch.setattr(analyst_api, "DOCUMENTS", SimpleNamespace(verified=gone))
    records = {"p": {"document_sha256": "ab" * 32, "section": "3.1", "section_title": "GAAD", "text": "Kein Nutzen."}}
    with caplog.at_level("WARNING", logger="uvicorn.error"):
        assert analyst_api._for_a_model(records, None)["p"] is records["p"]
    assert "abababababab" in caplog.text and "Quelle nicht verfügbar" in caplog.text
    assert analyst_api._HEADINGS == {}  # read at the next question


def test_the_claude_route_needs_a_key_and_a_limit(api, monkeypatch):
    monkeypatch.setenv("TARIFHUB_ANALYST_PROVIDER", "claude")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    response = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    )
    assert response.status_code == 503
    assert response.json()["title"] == "Claude nicht freigegeben"
    assert response.json()["detail"] == (
        "Es braucht einen Schlüssel für Claude (ANTHROPIC_API_KEY) und eine Kostengrenze über 0 (TARIFHUB_ANALYST_LIMIT_USD)."
    )


def run_record(tmp_path: Path, run: dict) -> dict:
    """The run's record on disk: the protocol, with the raw answer the response leaves out."""
    return json.loads((tmp_path / "runs" / f"{run['run_id']}.json").read_text(encoding="utf-8"))


def env_root(tmp_path: Path) -> dict:
    return {"root": tmp_path / "repo"}


def test_a_brief_and_an_answer_are_each_one_trace_named_by_their_run_id(
    api, monkeypatch
):

    exported = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exported))
    monkeypatch.setattr(analyst_trace, "_TRACER", provider.get_tracer("test"))
    monkeypatch.setattr(analyst_trace, "_READY", True)
    run_id = get_brief(api, "4700.00").json()["run_id"]
    spans = exported.get_finished_spans()
    assert {s.name for s in spans} == {
        "analyst.brief",
        "change_brief.build",
        "analyst.anchors_and_records",
    }
    assert len({s.context.trace_id for s in spans}) == 1  # one trace for the run
    (root,) = [s for s in spans if s.parent is None]
    assert root.attributes["tarifhub.run_id"] == run_id
    assert root.attributes["openinference.span.kind"] == "CHAIN"
    assert not any(
        "cost" in key for s in spans for key in s.attributes
    )  # the books hold costs


def test_tracing_is_off_without_an_endpoint(monkeypatch):

    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    monkeypatch.setattr(analyst_trace, "_TRACER", None)
    monkeypatch.setattr(analyst_trace, "_READY", False)
    with analyst_trace.span("x", "CHAIN", a=1) as current:
        assert current is None
    assert analyst_trace.tracer() is None


class SearchingOllama(CitingOllama):
    """Ollama, scripted: the first generation asks for one search, the second answers citing the
    last passage the search brought (the last passage of the tool turn)."""

    def __call__(self, request: httpx.Request) -> httpx.Response:
        """A count, a search request, then an answer citing what the search found."""
        body = json.loads(request.content)
        self.requests.append(body)
        if body["options"]["num_predict"] == 1:  # the count
            return httpx.Response(200, json={"prompt_eval_count": 900, "eval_count": 1})
        tools = [m for m in body["messages"] if m["role"] == "tool"]
        if not tools:
            call = {
                "function": {
                    "name": "search_commentary",
                    "arguments": {
                        "query": "Neugeborenen-Screening Tarif",
                        "seeking": "Begründung",
                    },
                }
            }
            return httpx.Response(
                200,
                json={
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [call],
                    },
                    "prompt_eval_count": 900,
                    "eval_count": 30,
                    "done_reason": "stop",
                },
            )
        found = (
            re.findall(r'<passage id="([^"]+)"', tools[-1]["content"])
            or re.findall(r'<passage id="([^"]+)"', body["messages"][1]["content"])
        )  # nothing new found in the small fixture corpus: cite a passage given at the start
        answer = {
            "status": "answered",
            "claims": [{"text": "Gefunden.", "citations": [found[-1]]}],
            "missing_evidence": [],
        }
        return httpx.Response(
            200,
            json={
                "message": {"role": "assistant", "content": json.dumps(answer)},
                "prompt_eval_count": 1200,
                "eval_count": 40,
                "done_reason": "stop",
            },
        )


def _local(monkeypatch, ollama) -> None:
    monkeypatch.setattr(analyst_api, "_LOADED", {})
    original = local_provider.client
    monkeypatch.setattr(
        analyst_api.local_provider,
        "client",
        lambda url, **options: original(
            url, upstream=httpx.MockTransport(ollama), **options
        ),
    )


def test_a_search_of_the_agent_is_shown_with_what_it_found(api, monkeypatch, tmp_path):
    _local(monkeypatch, SearchingOllama())
    run = api.post(
        "/api/v1/agent-runs", json={"positions": ["1368.00"], "from": JAN, "to": JUL}
    ).json()
    assert (run["outcome"], len(run["searches"])) == ("answer", 1), (
        run["detail"],
        run["calls"],
    )
    # the search terms, and not what the model says it is seeking: that is a sentence about the
    # tariff no check reads (#182), so it stays in the run record
    assert run["searches"][0]["arguments"] == {"query": "Neugeborenen-Screening Tarif"}
    kept = run_record(tmp_path, run)["searches"][0]["arguments"]
    assert kept == {"query": "Neugeborenen-Screening Tarif", "seeking": "Begründung"}
    cited = run_record(tmp_path, run)["answer"]["claims"][0]["citations"][0]
    assert cited in {
        p["passage_id"] for p in run["passages"]
    }  # given at the start or found
    assert run["searches"][0]["record"]  # the search's public record: codes and counts
    assert [c["tool_choice"] for c in run["calls"]] == ["auto", "auto"]


def test_the_local_and_the_claude_route_keep_separate_books(api, tmp_path, monkeypatch):
    _local(monkeypatch, CitingOllama())
    local = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    ).json()
    assert local["outcome"] == "answer"
    monkeypatch.setenv("TARIFHUB_ANALYST_PROVIDER", "claude")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-secret")
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "10")

    def claude_api(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if request.url.path == "/v1/messages/count_tokens":
            return httpx.Response(200, json={"input_tokens": 1500})
        first = re.search(
            r'<passage id="([^"]+)"', body["messages"][0]["content"]
        ).group(1)
        text = json.dumps(
            {
                "status": "partial",
                "claims": [{"text": "Ja.", "citations": [first]}],
                "missing_evidence": [],
            }
        )
        return httpx.Response(
            200,
            json={
                "id": "msg_test",
                "type": "message",
                "role": "assistant",
                "model": generation.MODEL,
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "content": [{"type": "text", "text": text}],
                "usage": {
                    "input_tokens": 1500,
                    "output_tokens": 900,
                    "cache_creation_input_tokens": 0,
                    "cache_read_input_tokens": 0,
                },
            },
        )

    monkeypatch.setattr(
        analyst_api.generation,
        "client",
        lambda key, config, **_: generation_client(claude_api),
    )
    claude = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    ).json()
    assert claude["outcome"] == "answer", claude
    assert claude["cost_usd"] > 0 and claude["provider"]["route"] == "claude"
    books = tmp_path / "runs" / "books"
    assert sorted(p.name for p in books.iterdir()) == [
        "analyst-claude-comparison-hold-ledger.jsonl",  # the run's worst case, held and given back
        "analyst-claude-ledger.jsonl",
        "analyst-claude-limit.json",  # the route's one recorded limit
        "analyst-claude-model-steps.lock",
        "analyst-local-ledger.jsonl",
        "analyst-local-model-steps.lock",  # the free route reads its steps' books under its lock
    ]
    claude_pin = json.loads(
        (books / "analyst-claude-ledger.jsonl").read_text("utf-8").splitlines()[0]
    )
    assert claude_pin["budget_usd"] == 10.0


ORIGINAL_CLIENT = generation.client  # kept before any test patches it


def generation_client(handler):
    """The pilot's own Anthropic client with a fake key, answered by ``handler``, no network."""
    return ORIGINAL_CLIENT(
        "test-key",
        generation.Config(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


class ThinkingClaude:
    """The Messages API, scripted: a request at an effort in ``exhausted`` spends the whole output
    allowance on thinking and ends ``max_tokens`` with no text, as call 2 of run
    ca-20261214T205017Z-d7efa5e8 did (Q3, effort max: 32,000 output tokens, all thinking); any
    other effort answers citing the first passage it was given, or, at an effort in ``empty``,
    with a valid answer that holds no statement at all (Codex review of #178, finding 1). At an
    effort in ``searches`` it first asks for that many searches, each with words of its own."""

    def __init__(
        self,
        exhausted: set[str],
        empty: frozenset[str] = frozenset(),
        searches: dict[str, int] | None = None,
    ) -> None:
        self.exhausted = exhausted
        self.empty = empty
        self.searches = searches or {}
        self.efforts: list[str] = []  # the effort of every generation request, in order

    def __call__(self, request: httpx.Request) -> httpx.Response:
        """A token count, a call lost to thinking, or an answer citing the first passage."""
        body = json.loads(request.content)
        if request.url.path == "/v1/messages/count_tokens":
            return httpx.Response(200, json={"input_tokens": 1500})
        effort = body["output_config"]["effort"]
        self.efforts.append(effort)
        cap = body["max_tokens"]
        message = {
            "id": "msg_test",
            "type": "message",
            "role": "assistant",
            "model": generation.MODEL,
            "stop_sequence": None,
        }
        searched = sum(isinstance(m["content"], list) for m in body["messages"] if m["role"] == "user")
        if searched < self.searches.get(effort, 0):
            asked = {"query": f"Tarif {effort} {searched + 1}", "seeking": f"Begründung {effort} {searched + 1}"}
            return httpx.Response(
                200,
                json={
                    **message,
                    "stop_reason": "tool_use",
                    "content": [
                        {"type": "thinking", "thinking": "", "signature": "s"},
                        {"type": "tool_use", "id": f"toolu_{searched + 1}", "name": "search_commentary", "input": asked},
                    ],
                    "usage": {
                        "input_tokens": 1500,
                        "output_tokens": 100,
                        "cache_creation_input_tokens": 0,
                        "cache_read_input_tokens": 0,
                    },
                },
            )
        if effort in self.exhausted:
            return httpx.Response(
                200,
                json={
                    **message,
                    "stop_reason": "max_tokens",
                    "content": [{"type": "thinking", "thinking": "", "signature": "s"}],
                    "usage": {
                        "input_tokens": 1500,
                        "output_tokens": cap,
                        "output_tokens_details": {"thinking_tokens": cap},
                        "cache_creation_input_tokens": 0,
                        "cache_read_input_tokens": 0,
                    },
                },
            )
        first = re.search(
            r'<passage id="([^"]+)"', body["messages"][0]["content"]
        ).group(1)
        claims = [] if effort in self.empty else [{"text": "Der Tarif steigt.", "citations": [first]}]
        text = json.dumps(
            {
                "status": "answered" if effort in self.empty else "partial",
                "claims": claims,
                "missing_evidence": [],
            }
        )
        return httpx.Response(
            200,
            json={
                **message,
                "stop_reason": "end_turn",
                "content": [
                    {"type": "thinking", "thinking": "", "signature": "s"},
                    {"type": "text", "text": text},
                ],
                "usage": {
                    "input_tokens": 1500,
                    "output_tokens": 2000,
                    "output_tokens_details": {"thinking_tokens": 1200},
                    "cache_creation_input_tokens": 0,
                    "cache_read_input_tokens": 0,
                },
            },
        )


def _claude(monkeypatch, handler) -> None:
    monkeypatch.setenv("TARIFHUB_ANALYST_PROVIDER", "claude")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-secret")
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "25")
    monkeypatch.setattr(
        analyst_api.generation,
        "client",
        lambda key, config, **_: generation_client(handler),
    )


def test_the_claude_route_asks_for_a_bounded_effort_not_the_uncapped_max(
    api, monkeypatch
):
    """#179: at effort max, Opus 5.5 spent all 32,000 output tokens of a call on thinking in 3
    of 6 runs; the route asks at a bounded effort and keeps the allowance."""
    claude = ThinkingClaude(exhausted=set())
    _claude(monkeypatch, claude)
    run = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    ).json()
    assert run["outcome"] == "answer", run
    assert claude.efforts and set(claude.efforts) == {analyst_api.CLAUDE_EFFORTS[0]}
    assert "max" not in analyst_api.CLAUDE_EFFORTS
    assert [a["effort"] for a in run["attempts"]] == ["high"]


def test_an_answer_lost_to_thinking_is_asked_again_at_the_lowest_effort(
    api, monkeypatch, tmp_path
):
    """The empty answer of Q3 (stop max_tokens, thinking only), replayed: the route asks the
    question once more at the lowest effort, and the run ends with that attempt's answer, both
    attempts booked and shown."""
    claude = ThinkingClaude(exhausted={"high"})
    _claude(monkeypatch, claude)
    run = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    ).json()
    assert run["outcome"] == "answer", run
    raw = run_record(tmp_path, run)["answer"]
    assert raw["claims"][0]["text"] == "Der Tarif steigt."
    assert claude.efforts == ["high", "low"]
    assert [(a["effort"], a["outcome"], a["detail"]) for a in run["attempts"]] == [
        ("high", "incomplete_generation", "stop_max_tokens"),
        ("low", "answer", None),
    ]
    assert run["notice"] is None
    costs = [a["cost_usd"] for a in run["attempts"]]
    assert all(c > 0 for c in costs)
    assert run["cost_usd"] == pytest.approx(sum(costs))
    assert [c["effort"] for c in run["calls"]] == ["high", "low"]
    ledger = [
        json.loads(line)
        for line in (tmp_path / "runs" / "books" / "analyst-claude-ledger.jsonl")
        .read_text("utf-8")
        .splitlines()
    ]
    settled = [e for e in ledger if e["event"] == "settle"]
    assert [e["case"] for e in settled] == [run["run_id"], f"{run['run_id']}-low"]


@pytest.mark.parametrize(
    ("positions", "first", "second"),
    [
        (["4700.00"], 1, 0),
        (["4700.00"], 1, 1),
        (["4700.00"], 2, 2),
        (["1368.00", "1000.00"], 1, 1),  # no passage names 1000.00: the service searches once itself
    ],
)
def test_the_searches_of_every_attempt_are_counted_once_and_named_by_their_attempt(  # noqa: PLR0913 - three fixtures and the case
    api, monkeypatch, tmp_path, positions, first, second
):
    """Audit of 22 December 2026, B2: an attempt lost to thinking had searched, and the response, the
    run file and the trace counted the last attempt's searches alone."""
    exported = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exported))
    monkeypatch.setattr(analyst_trace, "_TRACER", provider.get_tracer("test"))
    monkeypatch.setattr(analyst_trace, "_READY", True)
    claude = ThinkingClaude(exhausted={"high"}, searches={"high": first, "low": second})
    _claude(monkeypatch, claude)
    run = api.post(
        "/api/v1/agent-runs", json={"positions": positions, "from": JAN, "to": JUL}
    ).json()
    assert run["outcome"] == "answer", run
    assert claude.efforts == ["high"] * (first + 1) + ["low"] * (second + 1)
    asked = [("high", n) for n in range(1, first + 1)] + [("low", n) for n in range(1, second + 1)]
    words = [f"Tarif {effort} {n}" for effort, n in asked]
    stored = run_record(tmp_path, run)

    # every search once, under the attempt that asked for it
    for held in (run, stored):
        assert [s["arguments"]["query"] for s in held["searches"]] == words
        assert [held["attempts"][s["attempt"] - 1]["effort"] for s in held["searches"]] == [e for e, _ in asked]
        assert [a["searches"] for a in held["attempts"]] == [first, second]
    # what a search says it seeks stays out of the response, a lost attempt's too; the run file has it
    assert "Begründung high" not in json.dumps(run, ensure_ascii=False)
    assert [s["arguments"]["seeking"] for s in stored["searches"]] == [f"Begründung {e} {n}" for e, n in asked]

    # the limit holds for each attempt, the service's own searches counted in it
    service = len(run["evidence"]["follow_ups"])
    assert service == len(positions) - 1
    counted = run["evidence"]["searches"]
    assert counted == {"budget": 2, "service": service, "model": first + second, "left": 2 - service - second, "attempts": 2}
    assert stored["evidence"]["searches"] == counted
    assert all(0 <= service + a["searches"] <= counted["budget"] for a in run["attempts"])
    assert run["evidence"]["agent_search_rounds"] == 2 - service

    # the answer's passages are those of the attempt that answered
    assert {p["passage_id"] for p in run["passages"]} == set(stored["record"]["supplied"])

    spans = exported.get_finished_spans()
    (root,) = [s for s in spans if s.name == "analyst.agent_run"]
    assert root.attributes["tarifhub.searches"] == root.attributes["tarifhub.searches.model"] == first + second
    assert json.loads(root.attributes["tarifhub.searches.by_attempt"]) == [first, second]
    assert root.attributes["tarifhub.stop_condition"].startswith(
        f"answer: Modell {first + second} Suche{'' if first + second == 1 else 'n'} in 2 Versuchen (Versuch 1: {first} von {2 - service}, "
        f"Versuch 2: {second} von {2 - service}), Dienst {service} Nachsuche"
    )
    searched = [s for s in spans if s.name == "tool.search_commentary"]
    assert [s.attributes["tarifhub.search.attempt"] for s in searched] == [1] * first + [2] * second


@pytest.mark.parametrize("asked", [0, 1, 2])
def test_a_run_with_one_attempt_keeps_its_numbers_and_its_trace_line(api, monkeypatch, asked):
    exported = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exported))
    monkeypatch.setattr(analyst_trace, "_TRACER", provider.get_tracer("test"))
    monkeypatch.setattr(analyst_trace, "_READY", True)
    _claude(monkeypatch, ThinkingClaude(exhausted=set(), searches={"high": asked}))
    run = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    ).json()
    assert run["outcome"] == "answer", run
    counted = run["evidence"]["searches"]
    assert {k: counted[k] for k in ("budget", "service", "model", "left")} == {
        "budget": 2, "service": 0, "model": asked, "left": 2 - asked,
    }
    (root,) = [s for s in exported.get_finished_spans() if s.name == "analyst.agent_run"]
    assert root.attributes["tarifhub.stop_condition"] == (
        f"answer: Modell {asked} von 2 Suchen, Dienst 0 Nachsuchen, "
        f"letzter Aufruf tool_choice={'none' if asked == 2 else 'auto'}, stop_reason=end_turn"
    )


def _timed(monkeypatch, seconds: float, *, searches: dict[str, int] | None = None, before: float = 0.0):
    """Claude lost to thinking at ``high``, every generation call taking ``seconds`` of a stand-in clock
    that shows ``before`` seconds once the request is in; the clock, the model and what each call was
    allowed to take."""
    now, allowed = [0.0], []
    claude = ThinkingClaude(exhausted={"high"}, searches=searches)

    def slow(request: httpx.Request) -> httpx.Response:
        """The scripted model; a call allowed less than it takes ends at its limit."""
        if request.url.path.endswith("/count_tokens"):
            return claude(request)
        limit = request.extensions["timeout"]["read"]
        allowed.append(limit)
        now[0] += min(seconds, limit)
        if seconds > limit:
            raise httpx.ReadTimeout("the stand-in's limit", request=request)
        return claude(request)

    _claude(monkeypatch, slow)
    ticks = iter([0.0])  # the first reading is the request's arrival
    monkeypatch.setattr(
        analyst_api,
        "time",
        SimpleNamespace(monotonic=lambda: next(ticks, before + now[0]), perf_counter=time.perf_counter),
    )
    return now, claude, allowed


ASKED = {"positions": ["4700.00"], "from": JAN, "to": JUL}


@pytest.mark.parametrize(
    ("seconds", "searches", "ends", "took", "allowed"),
    [
        # the first attempt keeps its 600 seconds; the second gets what is left of the question's 750
        (300, {}, ("answer", None), 600, [600, 450]),
        (120, {"high": 2, "low": 2}, ("answer", None), 720, [600, 480, 360, 390, 270, 150]),
        (400, {}, ("deadline", "after_generation"), 750, [600, 350]),
        # nothing was lost to thinking: a first attempt over its own deadline is not asked again
        (700, {}, ("deadline", "after_generation"), 600, [600]),
    ],
)
def test_one_deadline_holds_for_the_whole_question_and_the_two_searches_for_each_attempt(  # noqa: PLR0913 - two fixtures and the case
    api, monkeypatch, seconds, searches, ends, took, allowed
):
    """Audit of 22 December 2026, B1: a question asked again after an answer lost to thinking had
    another 600 seconds, more than the console waits for. The searches stay those of each attempt."""
    now, claude, given = _timed(monkeypatch, seconds, searches=searches)
    run = api.post("/api/v1/agent-runs", json=ASKED).json()
    assert (run["outcome"], run["detail"]) == ends, run
    assert (now[0], given) == (took, allowed)
    asked = {e: claude.efforts.count(e) - 1 for e in set(claude.efforts)}
    assert all(asked[e] <= searches.get(e, 0) for e in asked)
    # the deadline pinned with the books is the attempt's, as before: earlier books stay valid
    assert all(r["budget_s"] == 600.0 for r in _records(run))


def _records(run: dict) -> list[dict]:
    """The loop's own record of every attempt, from the run record."""
    kept = json.loads((analyst_api.runs_dir() / f"{run['run_id']}.json").read_text(encoding="utf-8"))
    return [*kept["earlier_records"], kept["record"]]


def test_the_console_waits_longer_than_a_question_can_take():
    """The question's time holds the checks too; what is left over is for the way there and back."""
    route = Path(analyst_api.__file__).parents[2] / "apps/tarifguard/app/api/analyst/[...path]/route.ts"
    (waits,) = re.findall(r"^const AGENT_TIMEOUT_MS = ([\d_]+);", route.read_text(encoding="utf-8"), re.MULTILINE)
    assert analyst_api.QUESTION_S + 30 <= int(waits.replace("_", "")) / 1000
    assert analyst_api.AGENT_BUDGET_S < analyst_api.QUESTION_S - analyst_api.CHECK_S
    # the checks' own time holds one full call of the second check beside the source check
    slowest = max(j.timeout_s for j in claim_verifier.configured({"OPENAI_API_KEY": "k", "TYPESAFE_API_KEY": "k"})[0])
    assert slowest + claim_verifier.GRACE + second_check.variant().timeout_s <= analyst_api.CHECK_S


BODY = {"model": "m", "max_tokens": 9, "messages": [{"role": "user", "content": "x"}]}
FORM = {"type": "object", "properties": {"status": {"type": "string"}}, "required": ["status"], "additionalProperties": False}


@pytest.mark.parametrize("route", ["claude", "local"])
def test_the_limit_of_a_call_holds_for_the_whole_call_and_not_for_each_phase_of_it(api, monkeypatch, route):
    """httpx bounds the connection and every single read by it, so a call that hangs in one phase and then in the next
    could take the time of a question several times over: here a transport that keeps to no limit at all."""
    held, asked = threading.Event(), []

    class Hanging(httpx.BaseTransport):
        """A connection on which nothing comes for five seconds."""

        def handle_request(self, request: httpx.Request) -> httpx.Response:
            """Late."""
            asked.append(request.url.path)
            held.wait(5)
            return httpx.Response(200, json={"input_tokens": 1, "prompt_eval_count": 1})

    monkeypatch.setenv("TARIFHUB_ANALYST_PROVIDER", route)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-secret")
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "25")
    if route == "claude":
        monkeypatch.setattr(analyst_api.httpx, "HTTPTransport", Hanging)
    else:
        original = local_provider.client
        monkeypatch.setattr(local_provider, "client", lambda url, **o: original(url, upstream=Hanging(), **o))
    client = analyst_api._provider()[1]
    began = time.monotonic()
    with pytest.raises(anthropic.APITimeoutError):
        client.messages.count_tokens(model="m", messages=BODY["messages"], timeout=0.2)
    assert time.monotonic() - began < 3
    assert len(asked) == 1
    held.set()


def test_the_local_model_keeps_to_the_limit_of_its_call_over_both_passes_and_between_two_words():
    """The transport to Ollama had 900 seconds of its own for each pass, whatever the caller allowed."""
    given, slow = [], [False]

    def words() -> Iterator[bytes]:
        """Each chunk comes in time, the answer as a whole does not."""
        for _ in range(100):
            time.sleep(0.05)
            yield json.dumps({"message": {"content": " "}, "done": False}).encode() + b"\n"

    def ollama(request: httpx.Request) -> httpx.Response:
        given.append(request.extensions["timeout"]["read"])
        if slow[0]:
            return httpx.Response(200, content=words())
        time.sleep(0.2)
        said = {"message": {"content": "kein JSON" if len(given) == 1 else '{"status": "answered"}'}, "done": True, "done_reason": "stop"}
        return httpx.Response(200, content=json.dumps({**said, "prompt_eval_count": 1, "eval_count": 1}).encode() + b"\n")

    client = local_provider.client("http://ollama.test", upstream=httpx.MockTransport(ollama))
    asked = {
        **BODY,
        "tools": [{"name": "search_commentary", "description": "d", "input_schema": {"type": "object"}}],
        "tool_choice": {"type": "auto"},
        "extra_body": {"output_config": {"format": {"type": "json_schema", "schema": FORM}}},
    }
    assert client.messages.create(**asked, timeout=30).stop_reason == "end_turn"
    first, second = given  # the answer was off its form, so it was asked again within what was left
    assert first <= 30 and second <= first - 0.2
    slow[0], began = True, time.monotonic()
    with pytest.raises(anthropic.APITimeoutError):
        client.messages.create(**asked, timeout=0.5)
    assert time.monotonic() - began < 3


def test_a_second_attempt_without_time_for_it_is_not_sent_and_the_page_is_told(api, monkeypatch):
    """The answer lost to thinking came after 595 seconds of a question that had waited for 100."""
    now, claude, given = _timed(monkeypatch, 595, before=100)
    run = api.post("/api/v1/agent-runs", json=ASKED).json()
    assert (run["outcome"], run["detail"]) == ("incomplete_generation", "stop_max_tokens")
    assert (claude.efforts, given) == (["high"], [600])
    assert [a["effort"] for a in run["attempts"]] == ["high"]
    assert run["notice"] == (
        "Keine Antwort: Claude hat das Ausgabelimit von 32'000 Tokens mit Nachdenken ausgeschöpft, bevor die "
        "Antwort vollständig war. Für einen zweiten Versuch reichte die Zeit nicht. Der Versuch ist verbucht."
    )


def test_a_question_whose_time_went_by_waiting_is_refused_before_anything_is_sent_or_booked(api, monkeypatch, tmp_path):
    books = tmp_path / "books"
    monkeypatch.setenv("TARIFHUB_ANALYST_BOOKS", str(books))
    _, claude, given = _timed(monkeypatch, 1, before=700)
    refused = api.post("/api/v1/agent-runs", json=ASKED)
    assert (refused.status_code, refused.json()["title"]) == (503, "Zu lange gewartet, das Modell wurde nicht gefragt")
    assert refused.json()["detail"] == "Die Frage kann neu gestellt werden. Es ist nichts verbucht."
    assert (claude.efforts, given) == ([], [])
    assert not books.exists() or not [p for p in books.iterdir() if not p.name.endswith(".lock")]


@pytest.mark.parametrize(("waited", "allowed"), [(500, [250]), (700, None)])
def test_waiting_for_the_books_counts_as_time_of_the_question(api, monkeypatch, waited, allowed):
    """Another process may hold the route's lock: what is left is read once the lock is there, not before."""
    now, claude, given = _timed(monkeypatch, 1)
    claude.exhausted = set()
    hold = analyst_api._comparison_hold

    @contextlib.contextmanager
    def slow(*args):
        with hold(*args) as beside:
            now[0] += waited
            yield beside

    monkeypatch.setattr(analyst_api, "_comparison_hold", slow)
    answered = api.post("/api/v1/agent-runs", json=ASKED)
    assert (given or None) == allowed
    if allowed is None:
        assert (answered.status_code, answered.json()["title"]) == (503, "Zu lange gewartet, das Modell wurde nicht gefragt")


@pytest.mark.parametrize("lock", ["_BUILD_LOCK", "_E5_LOCK"])
def test_an_import_that_holds_a_lock_keeps_no_question_past_its_time(api, monkeypatch, lock):
    claude = ThinkingClaude(exhausted=set())
    _claude(monkeypatch, claude)
    monkeypatch.setattr(analyst_api, "QUESTION_S", analyst_api.CHECK_S + analyst_api.ATTEMPT_MIN_S + 0.2)
    held, go = threading.Event(), threading.Event()

    def importing():
        with getattr(analyst_api, lock):
            held.set()
            go.wait(4)

    other = threading.Thread(target=importing)
    other.start()
    held.wait(5)
    began = time.monotonic()
    refused = api.post("/api/v1/agent-runs", json=ASKED)
    took = time.monotonic() - began
    go.set()
    other.join()
    assert (refused.status_code, refused.json()["title"]) == (503, "Zu lange gewartet, das Modell wurde nicht gefragt")
    assert took < 2 and claude.efforts == []


def test_a_ranking_waits_for_the_search_model_only_as_long_as_the_question_has_time():
    held, go = threading.Event(), threading.Event()

    def importing():
        with analyst_api._E5_LOCK:
            held.set()
            go.wait(4)

    other = threading.Thread(target=importing)
    other.start()
    held.wait(5)
    began = time.monotonic()
    with pytest.raises(analyst_api._Refusal, match="nichts verbucht"):
        analyst_api._Serialized(SimpleNamespace(rank=lambda *a, **k: []), lambda: 0.2).rank("q")
    took = time.monotonic() - began
    go.set()
    other.join()
    assert took < 2


@pytest.mark.parametrize(("late", "ends"), [(False, ("answer", None)), (True, ("persistence_error", "settlement_not_saved"))])
def test_an_unsettled_answer_goes_on_only_when_nothing_else_is_wrong_with_it(api, monkeypatch, late, ends):
    """An answer that comes after its limit ends as before: what could not be saved is named, not the time."""
    now, _, _ = _timed(monkeypatch, 1)
    claude = ThinkingClaude(exhausted=set())

    def slow(request: httpx.Request) -> httpx.Response:
        if late and not request.url.path.endswith("/count_tokens"):
            now[0] += 700
        return claude(request)

    _claude(monkeypatch, slow)
    write = generation._append

    def full(path, event):
        if event["event"] == "settle":
            raise OSError(28, "No space left on device")
        write(path, event)

    monkeypatch.setattr(generation, "_append", full)
    run = api.post("/api/v1/agent-runs", json=ASKED).json()
    assert (run["outcome"], run["detail"]) == ends


def test_a_paid_answer_stays_when_its_settlement_cannot_be_written(api, monkeypatch, tmp_path):
    """The books keep the call at its reservation, the higher amount, and the reader gets what was paid for."""
    monkeypatch.setenv("TARIFHUB_ANALYST_BOOKS", str(tmp_path / "books"))
    _claude(monkeypatch, ThinkingClaude(exhausted=set()))
    write = generation._append

    def full(path, event):
        if event["event"] == "settle":
            raise OSError(28, "No space left on device")
        write(path, event)

    monkeypatch.setattr(generation, "_append", full)
    run = api.post("/api/v1/agent-runs", json=ASKED).json()
    assert run["outcome"] == "answer", run
    ledger = (tmp_path / "books" / "analyst-claude-ledger.jsonl").read_text("utf-8").splitlines()
    assert [json.loads(line)["event"] for line in ledger] == ["books", "reserve"]


def test_a_search_whose_call_cannot_be_settled_sends_no_other_call(api, monkeypatch, tmp_path):
    monkeypatch.setenv("TARIFHUB_ANALYST_BOOKS", str(tmp_path / "books"))
    claude = ThinkingClaude(exhausted=set(), searches={"high": 1})
    _claude(monkeypatch, claude)
    write = generation._append

    def full(path, event):
        if event["event"] == "settle":
            raise OSError(28, "No space left on device")
        write(path, event)

    monkeypatch.setattr(generation, "_append", full)
    run = api.post("/api/v1/agent-runs", json=ASKED).json()
    assert (run["outcome"], run["detail"], claude.efforts) == ("persistence_error", "settlement_not_saved", ["high"])


def test_a_run_behind_another_one_waits_no_longer_than_its_question_has_time(api, monkeypatch):
    claude = ThinkingClaude(exhausted=set())
    _claude(monkeypatch, claude)
    # 0.2 seconds to wait, then an attempt would have less than it needs
    monkeypatch.setattr(analyst_api, "QUESTION_S", analyst_api.CHECK_S + analyst_api.ATTEMPT_MIN_S + 0.2)
    with analyst_api._AGENT_LOCK:
        refused = api.post("/api/v1/agent-runs", json=ASKED)
    assert (refused.status_code, refused.json()["title"]) == (503, "Zu lange gewartet, das Modell wurde nicht gefragt")
    assert claude.efforts == []


@pytest.mark.parametrize("held_s", [None, 100])
def test_the_time_of_a_question_runs_while_it_waits_for_its_thread(api, monkeypatch, held_s):
    """Every thread of the runs is taken, longer than the question has or for 100 seconds of a stand-in clock: nothing is asked after its time,
    and what it waited is missing from the attempt."""
    claude, given, shift = ThinkingClaude(exhausted=set()), [], [0.0]
    _claude(monkeypatch, claude)
    call = analyst_api.evidence_agent.run_case

    class Taken:
        """The runs' threads, none of them free."""

        def acquire_on_behalf_of_nowait(self, _):
            raise analyst_api.WouldBlock

        async def acquire_on_behalf_of(self, _):
            if held_s is None:
                await anyio.sleep(10)  # far beyond this question's time, and an end where nobody watches it
            shift[0] = held_s or 0.0

        def release_on_behalf_of(self, _):
            """Nothing."""

    monkeypatch.setattr(analyst_api, "_RUN_THREADS", Taken())
    monkeypatch.setattr(analyst_api, "time", SimpleNamespace(monotonic=lambda: time.monotonic() + shift[0], perf_counter=time.perf_counter))
    monkeypatch.setattr(analyst_api.evidence_agent, "run_case", lambda *a, **k: given.append(k["until"] - analyst_api.time.monotonic()) or call(*a, **k))
    if held_s is None:
        monkeypatch.setattr(analyst_api, "QUESTION_S", analyst_api.CHECK_S + analyst_api.ATTEMPT_MIN_S + 0.2)
    asked = time.monotonic()
    answered = api.post("/api/v1/agent-runs", json=ASKED)
    if held_s is None:
        assert time.monotonic() - asked < 9  # it did not wait for a thread any longer than its time
        assert (answered.status_code, answered.json()["title"]) == (503, "Zu lange gewartet, das Modell wurde nicht gefragt")
        assert claude.efforts == given == []
    else:
        assert (answered.status_code, claude.efforts) == (200, ["high"])
        assert 600 < given[0] <= analyst_api.QUESTION_S - analyst_api.CHECK_S - held_s


def test_a_second_attempt_that_no_longer_fits_the_limit_is_refused_unbooked_and_shown(
    api, monkeypatch, tmp_path
):
    """The worst case of an attempt (USD 4.4352) must fit beside what the first one cost (ADR-026,
    addendum): under USD 5 the second is refused before any call."""
    claude = ThinkingClaude(exhausted={"high"}, searches={"high": 1})
    _claude(monkeypatch, claude)
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "5")
    run = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    ).json()
    assert (run["outcome"], run["detail"]) == ("refused", "admission_budget"), run
    assert claude.efforts == ["high", "high"]
    assert [(a["effort"], a["outcome"], a["searches"]) for a in run["attempts"]] == [
        ("high", "incomplete_generation", 1),
        ("low", "refused", 0),
    ]
    books = (tmp_path / "runs" / "books" / "analyst-claude-ledger.jsonl").read_text("utf-8")
    booked = [json.loads(line) for line in books.splitlines()]
    assert {e["case"] for e in booked if e["event"] == "settle"} == {run["run_id"]}
    assert run["notice"] == "Lauf verweigert: Kostengrenze erreicht: kein weiterer Modellaufruf."


@pytest.mark.parametrize(("detail", "says"), [
    ("admission_budget", "Kostengrenze erreicht"), ("budget", "Kostengrenze erreicht"),
    ("budget_changed", "Kostengrenze geändert, die Kostenbücher gelten noch für die alte"),
    ("ledger_damaged", "Kostenbücher nicht lesbar"), ("books_unreadable", "Kostenbücher nicht lesbar"),
    ("locked", "Kostenbücher nicht beschreibbar"), ("already_run", None), ("request_not_saved", None),
    ("reservation_not_saved", "Kostenbücher nicht beschreibbar"), ("books_not_saved", "Kostenbücher nicht beschreibbar"),
    ("release_not_saved", "Kostenbücher nicht beschreibbar"), ("settlement_not_saved", "Kostenbücher nicht beschreibbar"),
])
def test_a_run_its_books_refuse_says_so_in_the_words_of_the_product_page(api, monkeypatch, caplog, detail, says):
    """The loop reads the books itself and ends with the outcome ``refused``: the reader gets the product
    page's sentence, the server's log the cause. A line that cannot be written ends a run that has begun, so the
    reader also learns that it is not booked whole. Any other end keeps its code."""
    claude = ThinkingClaude(exhausted=set(), searches={})
    _claude(monkeypatch, claude)
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "1")  # one attempt's worst case is USD 4.4352
    call = analyst_api.evidence_agent.run_case

    def refused(*args, **kwargs):
        ended = call(*args, **kwargs)
        assert (ended.outcome, ended.detail) == ("refused", "admission_budget")
        return replace(ended, outcome=outcome, detail=detail)

    outcome = "persistence_error" if detail.endswith("_not_saved") else "refused"
    monkeypatch.setattr(analyst_api.evidence_agent, "run_case", refused)
    with caplog.at_level("WARNING", logger="uvicorn.error"):
        run = api.post("/api/v1/agent-runs", json=ASKED).json()
    assert (run["outcome"], run["detail"], run["cost_usd"], claude.efforts) == (outcome, detail, 0, [])
    told = f"{says}: kein weiterer Modellaufruf."
    assert run["notice"] == (says and (
        f"Lauf verweigert: {told}" if outcome == "refused"
        else f"Keine Antwort: {told} Der Lauf ist nicht vollständig verbucht und aufgezeichnet."
    ))
    assert (f"The books stopped a run: {detail}" in caplog.text) == (says is not None)


def test_a_second_attempt_does_not_wait_again_for_books_the_first_could_not_reach(api, monkeypatch):
    """Another process takes the books while the first attempt runs and does not let go."""
    claude, waited = ThinkingClaude(exhausted={"high"}), []
    _claude(monkeypatch, claude)
    take = analyst_api.agent_search._locked

    def busy(lock):
        if not claude.efforts:
            return take(lock)
        waited.append(lock)
        raise TimeoutError("another process holds the lock of the books")

    monkeypatch.setattr(analyst_api.agent_search, "_locked", busy)
    refused = api.post("/api/v1/agent-runs", json=ASKED)
    assert (refused.status_code, refused.json()["title"]) == (409, "Lauf verweigert")
    assert refused.json()["detail"] == "Kostenbücher nicht beschreibbar: kein weiterer Modellaufruf."
    assert (claude.efforts, len(waited)) == (["high"], 1)


@pytest.mark.parametrize(("outcome", "detail", "expected"), [
    ("provider_error", "model_mismatch", analyst_api.agent_search.OUTCOMES["model_mismatch"]),
    ("incomplete_generation", "stop_refusal", analyst_api.agent_search.OUTCOMES["refused_by_model"]),
    ("refused", "input_over_limit", analyst_api.agent_search.OUTCOMES["input_too_long"]),
    ("spending_stop", "cost_above_reservation", "Aufruf teurer als vorgesehen: kein weiterer Modellaufruf"),
])
def test_missing_record_does_not_hide_the_actual_end(outcome, detail, expected):
    assert analyst_api._ended(outcome, detail) == expected


@pytest.mark.parametrize(("limit", "fails", "outcome", "notice"), [
    ("25", False, "answer", None),  # it is paid for and whole
    ("1", False, "refused", "Lauf verweigert: Kostengrenze erreicht: kein weiterer Modellaufruf."),
    ("25", True, "provider_error", "Keine Antwort: Modell nicht erreichbar. Der Lauf ist nicht vollständig verbucht und aufgezeichnet."),
])
def test_a_run_whose_record_cannot_be_saved_still_says_how_it_ended(  # noqa: PLR0913 - one row per way a run ends
    api, monkeypatch, caplog, limit, fails, outcome, notice
):
    claude = ThinkingClaude(exhausted=set())
    _claude(monkeypatch, (lambda request: httpx.Response(500, json={})) if fails else claude)
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", limit)
    write = Path.write_text

    def full(path, *args, **kwargs):
        if path.parent == analyst_api.runs_dir() and path.name.startswith("ca-"):
            write(path, args[0][:40], **kwargs)  # the disk takes the beginning
            raise OSError(28, "No space left on device")
        return write(path, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", full)
    with caplog.at_level("WARNING", logger="uvicorn.error"):
        answered = api.post("/api/v1/agent-runs", json=ASKED)
    assert answered.status_code == 200
    assert [p.name for p in analyst_api.runs_dir().iterdir() if p.is_file()] == []  # no half record
    run = answered.json()
    assert (run["outcome"], run["notice"]) == (outcome, notice)
    assert f"The record of the run {run['run_id']} cannot be saved" in caplog.text


def test_an_answer_lost_to_thinking_twice_ends_with_a_stated_outcome_not_an_empty_one(
    api, monkeypatch
):
    """Every effort exhausted, the uncapped max included: before the fix this is the empty
    answer of Q3 itself (one attempt at max, no answer, no word why)."""
    claude = ThinkingClaude(exhausted={"max", "high", "low"})
    _claude(monkeypatch, claude)
    run = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    ).json()
    assert (run["outcome"], run["detail"], run["answer"]) == (
        "incomplete_generation",
        "stop_max_tokens",
        None,
    )
    assert claude.efforts == ["high", "low"]  # no third attempt
    assert "Ausgabelimit" in run["notice"] and run["notice"].startswith("Keine Antwort")


@pytest.mark.parametrize(
    "case",  # (efforts lost to thinking, efforts that answer empty, efforts asked)
    [({"high"}, frozenset({"low"}), ["high", "low"]), (set(), frozenset({"high"}), ["high"])],
)
def test_a_valid_answer_without_any_statement_is_no_answer_on_the_claude_route(
    api, monkeypatch, tmp_path, case
):
    """Codex review of #178, finding 1: the retry at low (or the first attempt) returns
    {"status": "answered", "claims": [], "missing_evidence": []}, which the schema accepts. The run
    must not show it as an answer: it ends with a stated outcome and a notice, every attempt still
    listed and booked as it was."""
    exhausted, empty, efforts = case
    claude = ThinkingClaude(exhausted=exhausted, empty=empty)
    _claude(monkeypatch, claude)
    run = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    ).json()
    assert (run["outcome"], run["detail"], run["answer"]) == (
        "invalid_answer",
        "empty_answer",
        None,
    ), run
    assert claude.efforts == efforts
    assert run["notice"].startswith("Keine Antwort") and "keine Aussage" in run["notice"]
    assert [a["effort"] for a in run["attempts"]] == efforts
    assert run["cost_usd"] == pytest.approx(sum(a["cost_usd"] for a in run["attempts"]))
    ledger = [
        json.loads(line)
        for line in (tmp_path / "runs" / "books" / "analyst-claude-ledger.jsonl")
        .read_text("utf-8")
        .splitlines()
    ]
    settled = [e["case"] for e in ledger if e["event"] == "settle"]
    assert settled == [run["run_id"], *(f"{run['run_id']}-{e}" for e in efforts[1:])]


class ReplayingOllama(CitingOllama):
    """Ollama, scripted: answers with the local model's D1 answer of run
    ca-20261202T114422Z-d4efb1a9 (before the fix), verbatim but for its citations, which name
    the first passage given (the fixture corpus has its own passage IDs)."""

    def __call__(self, request: httpx.Request) -> httpx.Response:
        """A token count, or the old answer citing the first passage given."""
        body = json.loads(request.content)
        self.requests.append(body)
        if body["options"]["num_predict"] == 1:  # the count
            return httpx.Response(200, json={"prompt_eval_count": 900, "eval_count": 1})
        first = re.search(
            r'<passage id="([^"]+)"', body["messages"][1]["content"]
        ).group(1)
        answer = {
            **OLD_ANSWER,
            "claims": [{**OLD_ANSWER["claims"][0], "citations": [first]}],
        }
        return httpx.Response(
            200,
            json={
                "message": {"role": "assistant", "content": json.dumps(answer)},
                "prompt_eval_count": 900,
                "eval_count": 300,
                "done_reason": "stop",
            },
        )


def test_the_agent_gets_the_brief_s_evidence_and_a_contradicting_negative_is_withheld(
    api, tmp_path, monkeypatch
):
    ollama = ReplayingOllama()
    _local(monkeypatch, ollama)
    run = api.post(
        "/api/v1/agent-runs",
        json={"positions": ["4700.00", "1368.00"], "from": JAN, "to": JUL},
    ).json()
    assert run["outcome"] == "answer", run["detail"]
    assert run["evidence"]["mode"] == "brief"
    given = [p for p in run["passages"] if p["how"] != "search"]
    assert given[0]["how"] == "brief"
    assert (
        "von 59.4 TP auf 64.4 TP" in given[0]["text"]
    )  # the fixture's section 2.5 sentence
    sent = ollama.requests[-1]["messages"][1]["content"]
    assert "Verifizierte Angaben des Briefs" in sent
    assert "- 4700.00 (Auftragstaxe): Taxpunkte 21.6 → 16.6" in sent
    assert re.search(r"- 1368\.00 \([^)]*\): Taxpunkte 59\.4 → 64\.4", sent)
    assert (
        run["question"] == run["evidence"]["question"]
    )  # the brief's question, as asked
    verification = run["verification"]
    assert verification["status"] == "contradicted"
    assert run["answer"]["claims"] == []
    (refused,) = verification["not_released"]
    assert (refused["name"], refused["mark"], refused["reason"]) == (
        "Aussage 1",
        "withheld",
        # true of the one passage it cites, whose header names «1. Juli 2026»; no longer
        # «Widerspricht den amtlichen Belegen» (#207)
        "Die Angaben 1012.00 · 1013.00 · 1281.10 und 6 weitere stehen in keiner der zitierten Passagen",
    )
    assert OLD_ANSWER["claims"][0]["text"] not in json.dumps(run, ensure_ascii=False)
    record = run_record(tmp_path, run)
    withheld = {
        (w["where"], w["index"]): w["kind"] for w in record["verification"]["withheld"]
    }
    assert withheld[("claims", 0)] == "change"
    assert withheld[("missing_evidence", 0)] == "mention"
    assert record["answer"]["claims"][0]["text"] == OLD_ANSWER["claims"][0]["text"]  # as sent


def test_without_a_judge_key_the_run_records_that_only_the_code_checks_ran(
    api, tmp_path, monkeypatch
):
    _local(monkeypatch, ReplayingOllama())
    run = api.post(
        "/api/v1/agent-runs",
        json={"positions": ["4700.00", "1368.00"], "from": JAN, "to": JUL},
    ).json()

    source = run["verification"]["source_check"]
    assert (source["status"], source["judges"]) == ("off", 0)
    assert "kein Schlüssel" in source["reason"]
    recorded = run_record(tmp_path, run)["verification"]["source_check"]
    assert (recorded["status"], recorded["reason"]) == ("off", "no judge key set")


class StandInJudge:
    """A judge for the API test: it contradicts missing evidence 2 of the replayed answer with
    its first passage and finds nothing on the others."""

    name, model, threshold, timeout_s = "stand-in", "stub/stand-in", 0.7, 5.0

    def judge(self, items, texts):
        """One reading per group of passages."""
        def spread(item, n):
            if (item.where, item.index, n) == ("missing_evidence", 2, 0):
                return {"supports": 0.05, "contradicts": 0.9, "says_nothing": 0.05}
            return {"supports": 0.2, "contradicts": 0.1, "says_nothing": 0.7}

        readings = {
            i.key: [claim_verifier.Reading(g, spread(i, n), None) for n, g in enumerate(i.groups)]
            for i in items
        }
        return claim_verifier.JudgeRun(self.name, self.model, readings, latency_s=0.1, calls=1)


def test_the_source_check_runs_after_the_code_checks_and_its_verdicts_are_recorded(
    api, tmp_path, monkeypatch
):
    _local(monkeypatch, ReplayingOllama())
    monkeypatch.setattr(
        analyst_api.claim_verifier, "configured", lambda environ: ([StandInJudge()], None)
    )
    run = api.post(
        "/api/v1/agent-runs",
        json={"positions": ["4700.00", "1368.00"], "from": JAN, "to": JUL},
    ).json()

    record = run_record(tmp_path, run)
    verification = record["verification"]
    kinds = {(w["where"], w["index"]): w["kind"] for w in verification["withheld"]}
    assert kinds == {  # the code checks' three first, then the source check's
        ("claims", 0): "change",
        ("missing_evidence", 0): "mention",
        ("missing_evidence", 1): "relationship",
        ("missing_evidence", 2): "gap_stated_by_source",
    }
    assert [(u["where"], u["index"]) for u in verification["unconfirmed"]] == [
        ("missing_evidence", 3)]
    source = verification["source_check"]
    assert (source["status"], [j["name"] for j in source["judges"]]) == ("ran", ["stand-in"])
    assert source["skipped"] == 3
    assert run["verification"]["source_check"]["judges"] == 1  # a number, no name
    assert "stand-in" not in json.dumps(run, ensure_ascii=False)


def test_an_unknown_judge_in_the_switch_refuses_the_run_before_any_model_call(
    api, monkeypatch
):
    ollama = ReplayingOllama()
    _local(monkeypatch, ollama)
    monkeypatch.setenv("TARIFHUB_ANALYST_VERIFIER", "luna,oracle")
    response = api.post(
        "/api/v1/agent-runs",
        json={"positions": ["4700.00"], "from": JAN, "to": JUL},
    )

    assert response.status_code == 503
    assert "oracle" in response.json()["detail"]
    assert ollama.requests == []


def test_a_run_records_the_version_of_its_facts_and_the_dates_that_found_no_place(
    api, monkeypatch
):
    _local(monkeypatch, CitingOllama())
    body = {"positions": ["4700.00", "1368.00"], "from": JAN, "to": JUL}
    runs = [api.post("/api/v1/agent-runs", json=body).json()]
    # the control above has a place for every date; with one place in all there is none
    full = product_evidence.assemble
    monkeypatch.setattr(
        product_evidence, "assemble", lambda *a, **by: full(*a, **{**by, "limit": 1})
    )
    runs.append(api.post("/api/v1/agent-runs", json=body).json())

    for run in runs:
        evidence = run["evidence"]
        stored = json.loads((analyst_api.runs_dir() / f"{run['run_id']}.json").read_text())
        assert stored["evidence"] == evidence
        assert evidence["facts_version"] == product_evidence.facts_version()
        assert evidence["validity"]
        given = {p["passage_id"] for p in run["passages"] if p["how"] != "search"}
        assert evidence["dates_without_place"] == [
            {"position": v["position"], "passage_id": v["passage_id"], "reason": "no free place"}
            for v in evidence["validity"]
            if v["passage_id"] not in given
        ]
    assert [bool(r["evidence"]["dates_without_place"]) for r in runs] == [False, True]


def test_a_position_no_passage_names_gets_a_follow_up_within_the_loop_s_two_searches(
    api, tmp_path, monkeypatch
):
    _local(monkeypatch, CitingOllama())
    run = api.post(
        "/api/v1/agent-runs",
        json={"positions": ["1368.00", "1000.00"], "from": JAN, "to": JUL},
    ).json()
    assert run["outcome"] == "answer", run["detail"]
    (done,) = run["evidence"]["follow_ups"]
    assert (done["position"], done["added"]) == ("1000.00", [])
    assert done["query"].startswith("1000.00")
    assert run["evidence"]["agent_search_rounds"] == 1  # two rounds in all
    assert "fand keine Kommentarstelle" in run["evidence"]["facts"]


def test_without_the_brief_s_evidence_the_fresh_ranking_alone_is_given(
    api, monkeypatch
):
    _local(monkeypatch, CitingOllama())
    run = api.post(
        "/api/v1/agent-runs",
        json={
            "positions": ["4700.00", "1368.00"],
            "from": JAN,
            "to": JUL,
            "evidence": "search_only",
        },
    ).json()
    assert run["outcome"] == "answer", run["detail"]
    assert run["evidence"]["mode"] == "search_only"
    assert {p["how"] for p in run["passages"]} <= {"initial", "followup", "search"}


def test_every_ranking_of_an_agent_run_holds_the_e5_lock():
    seen = []

    class Probe:
        def rank(self, *args, **kwargs):
            """Record whether the e5 lock is held while ranking."""
            seen.append(analyst_api._E5_LOCK._is_owned())
            return []

    analyst_api._Serialized(Probe()).rank("q", method="hybrid", editions=[])
    assert seen == [True]


def test_the_trace_and_the_record_tell_the_model_s_searches_from_the_service_s(
    api, monkeypatch
):
    # review S6: the service's follow-up for 1000.00 (which no passage names) and the model's own
    # search shared one span name and kind; the record and the trace must say who searched, and
    # the two together stay within the loop's two searches
    exported = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exported))
    monkeypatch.setattr(analyst_trace, "_TRACER", provider.get_tracer("test"))
    monkeypatch.setattr(analyst_trace, "_READY", True)
    _local(monkeypatch, SearchingOllama())
    run = api.post(
        "/api/v1/agent-runs",
        json={"positions": ["1368.00", "1000.00"], "from": JAN, "to": JUL},
    ).json()
    assert run["outcome"] == "answer", run["detail"]
    assert run["evidence"]["searches"] == {
        "budget": 2,
        "service": 1,
        "model": 1,
        "left": 0,
        "attempts": 1,
    }
    spans = exported.get_finished_spans()
    by_initiator = {
        s.attributes.get("tarifhub.search.initiator"): (
            s.name,
            s.attributes["openinference.span.kind"],
        )
        for s in spans
        if "tarifhub.search.initiator" in s.attributes
    }
    assert by_initiator == {
        "service": ("service.search_commentary", "RETRIEVER"),
        "model": ("tool.search_commentary", "TOOL"),
    }
    (root,) = [s for s in spans if s.name == "analyst.agent_run"]
    assert root.attributes["tarifhub.searches.model"] == 1
    assert root.attributes["tarifhub.searches.service"] == 1
    assert root.attributes["tarifhub.stop_condition"].startswith(
        "answer: Modell 1 von 1 Suchen, Dienst 1 Nachsuche"
    )
    assert (
        "Dienst" in run["evidence"]["facts"] and "Nachsuche" in run["evidence"]["facts"]
    )


def _words_of_lines(*lines: str) -> list:
    """Page words as page_words gives them (text, x0, y0, x1, y1), one line per string."""
    out = []
    for row, line in enumerate(lines):
        for col, text in enumerate(line.split(" ")):
            out.append(
                (text, col * 40.0, row * 12.0, col * 40.0 + 35.0, row * 12.0 + 10.0)
            )
    return out


def test_a_quote_with_a_substituted_position_number_is_not_found_on_its_page():
    # review S7: page 3 of July 2026 names 1777.00 and 1474.10; the sentence on 1474.10 with
    # 1777.00 put in its place was "found" because 80 % of its words stand on the page
    page = _words_of_lines(
        "Die Position 1779.00 ist nicht kumulierbar mit der Position 1777.00 «Soluble».",
        "Sie ist auch nicht mit der Position 1474.10 kumulierbar.",
        "Die Position 1474.10 kann nicht mehr für PlGF zu Lasten der OKP verrechnet werden.",
    )
    real = "Die Position 1474.10 kann nicht mehr für PlGF zu Lasten der OKP verrechnet werden."
    assert analyst_api.mark_text(page, real)[0] is True
    swapped = real.replace("1474.10", "1777.00")
    assert analyst_api.mark_text(page, swapped)[0] is False
    assert analyst_api.mark_text(page, real.replace("PlGF", "Präeklampsie"))[0] is True


# --------------------------------------------------------------------------- #
# Issue #163: a refused answer names its failing checks by kind (a closed vocabulary with counts,
# never a string the model chose), in the response and in the run's record; the loop's own record
# keeps only its integer count.
# --------------------------------------------------------------------------- #

# the shape the local model returned in #163: the answer nested in the schema's own keys (a
# synthetic double, not the model's text)
SCHEMA_ECHO = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["answered"]},
        "claims": [{"text": "Synthetisch.", "citations": ["jul/k"]}],
        "missing_evidence": ["synthetisch"],
    },
    "required": ["status", "claims", "missing_evidence"],
    "additionalProperties": False,
}


class FixedOllama(CitingOllama):
    """Ollama, scripted: counts, and the same text for every generation."""

    def __init__(self, content: str) -> None:
        super().__init__()
        self.content = content

    def __call__(self, request: httpx.Request) -> httpx.Response:
        """A token count, or the fixed text."""
        body = json.loads(request.content)
        self.requests.append(body)
        if body["options"]["num_predict"] == 1:  # the count
            return httpx.Response(200, json={"prompt_eval_count": 900, "eval_count": 1})
        return httpx.Response(
            200,
            json={
                "message": {"role": "assistant", "content": self.content},
                "prompt_eval_count": 900,
                "eval_count": 40,
                "done_reason": "stop",
            },
        )


def _agent_run(api, tmp_path) -> tuple[dict, dict]:
    run = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    ).json()
    record = json.loads(
        (tmp_path / "runs" / f"{run['run_id']}.json").read_text(encoding="utf-8")
    )
    return run, record


def test_an_answer_in_the_schema_s_shape_is_refused_with_its_kinds(
    api, tmp_path, monkeypatch
):
    _local(monkeypatch, FixedOllama(json.dumps(SCHEMA_ECHO)))
    run, record = _agent_run(api, tmp_path)
    assert (run["outcome"], run["detail"]) == ("invalid_answer", "schema_invalid")
    kinds = {"missing_key": 3, "unexpected_key": 4, "schema_copied": 1}
    assert run["answer_problems"] == kinds
    assert record["answer_problems"] == kinds
    assert record["record"]["schema_problems"] == 7  # the loop's count stays an integer


def test_the_kinds_name_no_key_the_model_chose(api, tmp_path, monkeypatch):
    content = json.dumps(
        {"status": "answered", "claims": [], "missing_evidence": [], "Begründung": 1}
    )
    _local(monkeypatch, FixedOllama(content))
    run, record = _agent_run(api, tmp_path)
    assert run["answer_problems"] == {"unexpected_key": 1}
    assert set(run["answer_problems"]) <= set(analyst_api.ANSWER_PROBLEM_KINDS)
    assert "Begründung" not in json.dumps(record["answer_problems"], ensure_ascii=False)


@pytest.mark.parametrize(
    ("content", "kinds"),
    [
        ("Die Pauschale sinkt.", {"not_json": 1}),
        ("[1, 2]", {"not_an_object": 1}),
        (
            json.dumps({"status": "sicher", "claims": [], "missing_evidence": []}),
            {"status_value": 1},
        ),
        (
            json.dumps(
                {"status": "partial", "claims": [{"text": "x"}], "missing_evidence": [1]}
            ),
            {"missing_evidence_shape": 1, "claim_shape": 1},
        ),
        (
            json.dumps(
                {
                    "status": "partial",
                    "claims": [{"text": 1, "citations": []}],
                    "missing_evidence": [],
                }
            ),
            {"claim_type": 1},
        ),
        (
            json.dumps(
                {"status": "partial", "claims": "keine", "missing_evidence": []}
            ),
            {"claims_shape": 1},
        ),
        (
            json.dumps(
                {
                    "status": "partial",
                    "claims": [{"text": "x", "citations": ["erfunden/p1"]}],
                    "missing_evidence": [],
                }
            ),
            {"citation_not_supplied": 1},
        ),
    ],
)
def test_each_failing_check_has_its_kind(api, tmp_path, monkeypatch, content, kinds):
    _local(monkeypatch, FixedOllama(content))
    run, _ = _agent_run(api, tmp_path)
    assert run["outcome"] == "invalid_answer"
    assert run["answer_problems"] == kinds


def test_an_accepted_answer_has_no_problem_kinds(api, tmp_path, monkeypatch):
    _local(monkeypatch, CitingOllama())
    run, record = _agent_run(api, tmp_path)
    assert run["outcome"] == "answer"
    assert run["answer_problems"] is None and record["answer_problems"] is None


# --------------------------------------------------------------------------- #
# The comparison of larger local models (2026-12-13): the agent's model, thinking, output length,
# temperature and seed are read from the environment of the API process, sent to Ollama and
# written into the run's provider record. Unset, the local route asks its default model with that
# model's own settings (since 2026-12-24, ADR-033); any other tag is asked as before.
# --------------------------------------------------------------------------- #

NEW_SETTINGS = (
    "TARIFHUB_ANALYST_AGENT_MODEL",
    "TARIFHUB_ANALYST_THINK",
    "TARIFHUB_ANALYST_MAX_OUTPUT",
    "TARIFHUB_ANALYST_TEMPERATURE",
    "TARIFHUB_ANALYST_SEED",
)
PINNED = "qwen3:4b-instruct-2507-q4_K_M"  # the section reader's model, the agent's until 2026-12-24
AGENT = "qwen3.5:9b-q4_K_M"  # the agent's default: thinks for minutes unless told not to
LARGER = "gemma4:12b-it-q4_K_M"


@pytest.fixture()
def no_settings(monkeypatch):
    for name in (*NEW_SETTINGS, "TARIFHUB_ANALYST_LOCAL_MODEL", "TARIFHUB_ANALYST_NUM_CTX"):
        monkeypatch.delenv(name, raising=False)


def test_with_no_setting_the_local_route_asks_its_default_model_with_its_settings(
    api, tmp_path, monkeypatch, no_settings
):
    ollama = CitingOllama()
    _local(monkeypatch, ollama)
    run, record = _agent_run(api, tmp_path)
    assert run["outcome"] == "answer"
    assert len(ollama.requests) == 2  # the count and the one generation
    for request in ollama.requests:
        assert (request["model"], request["think"]) == (AGENT, False)
        assert set(request) == {"model", "messages", "stream", "options", "tools", "think"}
    count, generated = (json.dumps(r["options"]) for r in ollama.requests)
    # the count stops after one token (issue #175; before, num_predict 0)
    assert count == '{"temperature": 0, "seed": 0, "num_ctx": 16384, "num_predict": 1}'
    assert generated == '{"temperature": 0, "seed": 0, "num_ctx": 16384, "num_predict": 8192}'
    assert run["provider"] == record["provider"] == {
        "route": "local",
        "model": AGENT,
        "base": "http://127.0.0.1:11434",
        "num_ctx": 16384,
        "schema_hint": "schema",
        "think": False,
        "max_output": 8192,
        "temperature": 0,
        "seed": 0,
    }


@pytest.mark.parametrize("setting", ["TARIFHUB_ANALYST_AGENT_MODEL", "TARIFHUB_ANALYST_LOCAL_MODEL"])
@pytest.mark.parametrize("tag", [PINNED, LARGER, "qwen3.5:9b"])
def test_a_run_that_asks_any_other_tag_sends_the_request_of_before(  # noqa: PLR0913 - four fixtures and the case
    api, tmp_path, monkeypatch, no_settings, setting, tag
):
    monkeypatch.setenv(setting, tag)
    ollama = CitingOllama()
    _local(monkeypatch, ollama)
    run, record = _agent_run(api, tmp_path)
    assert run["outcome"] == "answer"
    count, generated = ollama.requests
    # every key in its order: the settings of the default model reach no other tag
    assert [list(r) for r in (count, generated)] == [
        ["model", "messages", "stream", "options", "tools"],  # the count is sent whole
        ["model", "messages", "stream", "options", "tools"],
    ]
    assert generated["stream"] is True and count["stream"] is False
    assert json.dumps(count["options"]) == (
        '{"temperature": 0, "seed": 0, "num_ctx": 16384, "num_predict": 1}'
    )
    assert json.dumps(generated["options"]) == (
        '{"temperature": 0, "seed": 0, "num_ctx": 16384, "num_predict": 2048}'
    )
    sent = {"model": tag, "think": None, "max_output": 2048, "temperature": 0, "seed": 0}
    assert {k: run["provider"][k] for k in sent} == sent
    assert record["provider"] == run["provider"]


@pytest.mark.parametrize(
    ("name", "value", "think", "num_predict"),
    [
        ("TARIFHUB_ANALYST_THINK", "true", True, 8192),
        ("TARIFHUB_ANALYST_THINK", "low", "low", 8192),
        ("TARIFHUB_ANALYST_MAX_OUTPUT", "2048", False, 2048),
    ],
)
def test_a_setting_wins_over_the_default_model_s_own(  # noqa: PLR0913 - three fixtures and the case
    api, tmp_path, monkeypatch, no_settings, name, value, think, num_predict
):
    monkeypatch.setenv(name, value)
    ollama = CitingOllama()
    _local(monkeypatch, ollama)
    run, _ = _agent_run(api, tmp_path)
    count, generated = ollama.requests
    assert {r["model"] for r in ollama.requests} == {AGENT}
    assert count["think"] == generated["think"] == think
    assert generated["options"]["num_predict"] == num_predict
    assert (run["provider"]["think"], run["provider"]["max_output"]) == (think, num_predict)


def test_the_new_settings_reach_ollama_and_the_provider_record(
    api, tmp_path, monkeypatch, no_settings
):
    for name, value in zip(NEW_SETTINGS, (LARGER, "false", "8192", "1.0", "3"), strict=True):
        monkeypatch.setenv(name, value)
    ollama = CitingOllama()
    _local(monkeypatch, ollama)
    run, record = _agent_run(api, tmp_path)
    assert run["outcome"] == "answer", run
    count, generated = ollama.requests
    assert count["model"] == generated["model"] == LARGER
    assert count["think"] is False and generated["think"] is False
    assert generated["options"] == {
        "temperature": 1.0,
        "seed": 3,
        "num_ctx": 16384,
        "num_predict": 8192,
    }
    sent = {"model": LARGER, "think": False, "max_output": 8192, "temperature": 1.0, "seed": 3}
    assert {k: run["provider"][k] for k in sent} == sent
    assert record["provider"] == run["provider"]
    # every request's timing is saved with the call's raw response (the count, the generation)
    saved = tmp_path / "runs" / "agent" / run["run_id"] / "responses"
    (response,) = sorted(saved.iterdir())
    timing = json.loads(response.read_text("utf-8"))["local_timing"]
    assert [t["request"] for t in timing] == ["count", "generate"]


@pytest.mark.parametrize(
    ("value", "sent"),
    [("true", True), ("false", False), ("low", "low"), ("high", "high")],
)
@pytest.mark.usefixtures("no_settings")
def test_think_is_sent_as_a_switch_or_as_a_level(api, tmp_path, monkeypatch, value, sent):
    monkeypatch.setenv("TARIFHUB_ANALYST_THINK", value)
    ollama = CitingOllama()
    _local(monkeypatch, ollama)
    run, _ = _agent_run(api, tmp_path)
    assert [r["think"] for r in ollama.requests] == [sent, sent]
    assert run["provider"]["think"] == sent


@pytest.mark.parametrize(
    "chosen",  # the agent's setting, the local model's setting, the model asked
    [
        (None, None, AGENT),  # local_provider.AGENT_DEFAULT_MODEL
        (None, "mistral:latest", "mistral:latest"),  # the setting of before still chooses
        (LARGER, "mistral:latest", LARGER),  # the agent's own setting comes first
    ],
)
@pytest.mark.usefixtures("no_settings")
def test_the_agent_s_model_is_its_own_setting_then_the_local_model_then_the_default(
    api, tmp_path, monkeypatch, chosen
):
    agent, local, asked = chosen
    if agent:
        monkeypatch.setenv("TARIFHUB_ANALYST_AGENT_MODEL", agent)
    if local:
        monkeypatch.setenv("TARIFHUB_ANALYST_LOCAL_MODEL", local)
    assert (local_provider.AGENT_DEFAULT_MODEL, local_provider.DEFAULT_MODEL) == (AGENT, PINNED)
    ollama = CitingOllama()
    _local(monkeypatch, ollama)
    run, _ = _agent_run(api, tmp_path)
    assert {r["model"] for r in ollama.requests} == {asked}
    assert run["provider"]["model"] == asked


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("TARIFHUB_ANALYST_THINK", "ja"),
        ("TARIFHUB_ANALYST_MAX_OUTPUT", "viel"),
        ("TARIFHUB_ANALYST_MAX_OUTPUT", "0"),
        ("TARIFHUB_ANALYST_MAX_OUTPUT", "16384"),  # prompt and output must fit num_ctx
        ("TARIFHUB_ANALYST_TEMPERATURE", "-1"),
        ("TARIFHUB_ANALYST_TEMPERATURE", "warm"),
        ("TARIFHUB_ANALYST_SEED", "1.5"),
    ],
)
def test_a_setting_that_cannot_be_read_refuses_the_run_before_any_call(
    api, monkeypatch, no_settings, name, value
):
    monkeypatch.setenv(name, value)
    ollama = CitingOllama()
    _local(monkeypatch, ollama)
    refused = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    )
    assert refused.status_code == 503
    assert refused.json()["title"] == "Provider falsch konfiguriert"
    assert name in refused.json()["detail"]
    assert ollama.requests == []


# --- each citation names the document of its own passage (F17 of the review of 352d7ce) ----------

STALE = "ab" * 32  # a document this installation does not serve


def _served_commentaries(repository: dict) -> dict[str, str]:
    manifest = json.loads(Path(repository["manifest"]).read_text(encoding="utf-8"))
    return {
        e["effective_date"]: d["sha256"]
        for e in manifest["editions"]
        for d in e["documents"]
        if d["kind"] == "commentary_pdf"
    }


def test_a_passage_of_a_fresh_cut_links_its_own_document_and_its_page_opens(
    api, env, monkeypatch  # noqa: F811 - the fixture imported above
):
    """The in-memory path: each passage of the response names the document it was cut from (its
    record's own SHA-256, never looked up by its edition), and that page opens with the text."""
    _local(monkeypatch, CitingOllama())
    run = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    )
    assert run.status_code == 200, run.text
    body = run.json()
    assert body["evidence"]["search"]["source"] == "in_memory_corpus"
    served = _served_commentaries(env)
    assert body["passages"] and all(
        p["document_sha256"] == served[p["edition"]] for p in body["passages"]
    )
    for p in body["passages"]:  # each one the console can open, cited or not
        page = api.get(
            f"/api/v1/sources/{p['document_sha256']}/pages/{p['page']}",
            params={"mode": "text", "find": [p["text"]]},
        )
        assert page.status_code == 200, page.text
        assert page.json()["found"]


def test_a_cut_of_a_document_the_installation_does_not_serve_is_refused_before_any_call(
    api, monkeypatch
):
    """The in-memory path: passages whose document is not the one served (an earlier file of the
    edition) are refused with 409, before the model is asked; no link could open them."""
    ollama = CitingOllama()
    _local(monkeypatch, ollama)
    import product_index  # noqa: PLC0415
    from dataclasses import replace  # noqa: PLC0415

    real = product_index.in_memory

    def earlier(built, root, e5):
        made = real(built, root, e5)
        moved = tuple(
            replace(p, document_sha256=STALE) if p.edition == JUL else p for p in made.passages
        )
        return replace(made, passages=moved)

    monkeypatch.setattr(analyst_api.product_index, "in_memory", earlier)
    import retrieval  # noqa: PLC0415

    embedded: list[str] = []  # the passages of the stale cut a retriever embedded
    own = retrieval.Retriever.__init__

    def spied(self, passages, embedder=None):
        if embedder is not None:
            embedded.extend(p.passage_id for p in passages if p.document_sha256 == STALE)
        own(self, passages, embedder)

    monkeypatch.setattr(retrieval.Retriever, "__init__", spied)
    run = api.post(
        "/api/v1/agent-runs", json={"positions": ["4700.00"], "from": JAN, "to": JUL}
    )
    assert run.status_code == 409, run.text
    assert run.json()["title"] == "Passagen veraltet"
    assert STALE[:12] in run.json()["detail"]
    assert ollama.requests == []  # refused before the model was asked
    assert embedded == []  # and before a passage of the stale cut was embedded
