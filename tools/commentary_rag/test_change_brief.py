"""Offline tests for the Change Brief (ADR-029): ``change_brief.main`` end to end.

A temporary repository holds the committed ingestion fixture workbooks of 1 January and 1 July
2026 (real BAG rows: 1000 unchanged at 76.5 TP, 1368 from 59.4 to 64.4 TP, 4700 "Auftragstaxe"
from 21.6 to 16.6 TP, 1779 new at 73.3 TP), imported into a temporary SQLite database by the real
manifest import, and generated PDFs for the two full lists, the July amendment and the two
commentaries, read by the real ``pdftotext``. Only the e5 model is a stand-in (a word count for
tokens, a vector per text). Expected values are the BAG figures of the fixture workbooks and the
texts of the generated PDFs, never recomputed by the code under test.

    UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run \\
        --project services/ingestion --frozen --extra ai --extra dev \\
        python -m pytest tools/commentary_rag/test_change_brief.py -q
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_brief
import run_question
from test_corpus import make_pdf, title_of

from tarifhub_ingest.ingestion.manifest import import_manifest
from tarifhub_ingest.storage.db import Database

HERE = Path(__file__).resolve().parent
FIXTURES = HERE.parents[1] / "services" / "ingestion" / "tests" / "fixtures" / "eal"
JAN, JUL = "2026-01-01", "2026-07-01"
TEXT_WORKBOOKS = {
    JAN: "Analysenliste per 1. Januar 2026_text_fixture.xlsx",
    JUL: "Analysenliste per 1. Juli 2026_text_fixture.xlsx",
}
WORKBOOKS = {
    JAN: "Analysenliste per 1. Januar 2026_fixture.xlsx",
    JUL: "Analysenliste per 1. Juli 2026_fixture.xlsx",
}
BAG = "https://www.bag.admin.ch/dam/test/"


def sheet(code: str, tp: str, *more: str) -> list[str]:
    """One position sheet of a full list or of the amendment, as BAG prints it."""
    return ["Pos. Nr.", code, "TP", tp, *more, "Bezeichnung", "Text", "Limitationen"]


LISTS = {
    JAN: [
        ["Analysenliste", "Ausgabe vom 1. Januar 2026"],
        [
            "Krankenpflege-Leistungsverordnung KLV, Anhang 3",
            "Pos. Nr.",
            "1000.00",
            "TP",
            "76.5",
            "1368.00",
            "59.4",
            "4700.00",
            "21.6",
        ],
        sheet("1000.00", "76.5"),
        sheet("1368.00", "59.4"),
        sheet("4700.00", "21.6"),
    ],
    JUL: [
        ["Analysenliste", "Ausgabe vom 1. Juli 2026"],
        [
            "Krankenpflege-Leistungsverordnung KLV, Anhang 3",
            "Pos. Nr.",
            "1000.00",
            "TP",
            "76.5",
            "1368.00",
            "64.4",
            "1779.00",
            "73.3",
            "4700.00",
            "16.6",
        ],
        sheet("1000.00", "76.5"),
        sheet("1368.00", "64.4"),
        sheet("1779.00", "73.3"),
        sheet("4700.00", "16.6"),
    ],
}
AMENDMENT = [
    ["Verordnung des EDI", "Anhang 3 der KLV wird wie folgt geändert:"],
    sheet("1368.00", "59.4", "64.4"),
    sheet("1779.00", "73.3"),
    sheet("4700.00", "21.6", "16.6"),
]
JANUARY_COMMENTARY = [
    [
        "Bundesamt für Gesundheit BAG",
        "Kommentar zu den Änderungen des Anhangs 3 KLV vom",
        "2. Dezember 2025 per 1. Januar 2026 (AS 2025 851 vom 19. Dezember 2025)",
    ],
    [
        "2.1 Position 1619.00 Procalcitonin",
        "Der Tarif der Position 1619.00 sinkt.",
        "Seite 2 von 2",
    ],
]
JULY_COMMENTARY = [
    [
        "Bundesamt für Gesundheit BAG",
        "Kommentar zu den Änderungen des Anhangs 3 KLV vom",
        "9. Juni 2026 per 1. Juli 2026 (AS 2026 336 vom 24. Juni 2026)",
    ],
    [
        "2.4 Tarifanpassung Auftragstaxe",
        "Der Runde Tisch empfiehlt, den Tarif der Auftragstaxe zu senken.",
        "Die Kumulierbarkeit der Zuschläge 4707.10 und 4707.20 wird von 18 auf",
        "13 Taxpunkte (TP) pro Tag angepasst.",
        "Diese Änderungen treten per 1. Juli 2026 in Kraft.",
        "2.5 Position 1368.00 Neugeborenen-Screening",
        "Der Tarif für die Position 1368.00 wird von 59.4 TP auf 64.4 TP erhöht, da die",
        "Auftragstaxe 4700.00 um 5 TP von 21.6 TP auf 16.6 TP reduziert wird.",
        "Seite 2 von 3",
    ],
    [
        "Der Tarif der Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation.",
        "Diese Änderung tritt per 1. Juli 2026 in Kraft.",
        "Seite 3 von 3",
    ],
]


def _document(root: Path, edition: str, kind: str, name: str, data: bytes) -> dict:
    """The manifest entry of a document written under the edition's folder. A commentary's entry
    declares the title its first page states, and the test's synthetic intake records the
    commentary (record_intake): the holdout admits it on that record, which the entry's title
    must agree with, before the document is opened."""
    relative = f"data/raw/bag/al/{edition}/{name}"
    (root / relative).parent.mkdir(parents=True, exist_ok=True)
    (root / relative).write_bytes(data)
    entry = {
        "kind": kind,
        "path": relative,
        "sha256": hashlib.sha256(data).hexdigest(),
        "source_url": f"{BAG}{edition}/{name.replace(' ', '%20')}",
    }
    if kind != "commentary_pdf":
        return entry
    title = title_of(data)
    record_intake(entry["sha256"], edition, title)
    return entry if title is None else {**entry, "title": title}


def record_intake(
    sha256: str, edition: str, title: str | None, dates: tuple[str, ...] | None = None
) -> Path | None:
    """The synthetic intake record of a commentary, as an intake records a BAG commentary: its
    SHA-256 and every date its title states it is effective on (its edition's date when the
    title states none and the folder is dated; no record when a date it names cannot be read),
    or ``dates`` as the intake recorded them when given.
    One commentary-source manifest per commentary in the test's intake folder
    (conftest._synthetic_intake), pinned with the lock's metadata in this process and read by the
    test's child processes. Outside a test (no intake folder) nothing is recorded. Returns the
    record's path."""
    import holdout  # noqa: PLC0415 - the module under test

    folder = os.environ.get("HOLDOUT_TEST_INTAKE")
    if dates is None:
        dates = holdout.effective_dates(title) if title else ()
    if dates == () and _iso(edition):
        dates = (edition,)
    if not folder or not dates:
        return None
    # the record's own title states the dates it records (the lock reads one against the other);
    # where they differ from the commentary's title, a title stating the record's dates is used
    stated = holdout.effective_dates(title) if title else None
    source = {
        "source_id": f"synthetic-{sha256[:12]}",
        "effective_dates": list(dates),
        "title": title if stated is not None and set(stated) == set(dates) else title_stating(dates),
        "path": f"data/raw/bag/al/{edition}/{sha256[:12]}.pdf",
        "sha256": sha256,
        "source_url": f"{BAG}{edition}/{sha256[:12]}.pdf",
    }
    body = {"manifest_version": 1, "kind": "commentary_sources", "tariff_system": "EAL"}
    path = Path(folder) / f"{sha256}.json"
    path.write_text(json.dumps({**body, "sources": [source]}, ensure_ascii=False), "utf-8")
    holdout.DOCUMENTS[path] = hashlib.sha256(path.read_bytes()).hexdigest()
    return path


_MONTH_NAMES = (
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
)  # fmt: skip


def title_stating(dates: tuple[str, ...] | list[str], start: str = "Synthetischer Kommentar") -> str:
    """A commentary title stating exactly ``dates`` (ISO) as its effective dates, written out:
    the title a synthetic intake record carries, which the lock reads against the dates the
    record states (holdout._listed)."""
    written = [
        f"{int(d[8:10])}. {_MONTH_NAMES[int(d[5:7]) - 1]} {d[:4]}"
        if 1 <= int(d[5:7]) <= 12
        else f"{d[8:10]}.{d[5:7]}.{d[:4]}"  # no month: as written, for metadata the lock refuses
        for d in dates
    ]
    return f"{start} per {' und per '.join(written)}" if written else start


def _iso(day: str) -> bool:
    """Whether a folder name is an ISO date (an edition's date, not a folder such as "ersatz")."""
    try:
        date.fromisoformat(day)
    except ValueError:
        return False
    return True


def build_repo(
    root: Path,
    *,
    july_commentary: list[list[str]] = JULY_COMMENTARY,
    workbooks: dict[str, str] = WORKBOOKS,
    without: tuple[tuple[str, str], ...] = (),
    july_pdf: bytes | None = None,
) -> Path:
    """The repository with its manifest and a database the real import filled; the manifest.
    ``without`` names (edition, kind) documents left out of the manifest; ``july_pdf`` is a July
    commentary given as bytes (one with type sizes, test_section_reader.styled_pdf)."""
    editions = []
    for edition in (JAN, JUL):
        documents = [
            _document(
                root,
                edition,
                "full_list_xlsx",
                workbooks[edition],
                (FIXTURES / workbooks[edition]).read_bytes(),
            ),
            _document(
                root,
                edition,
                "full_list_pdf",
                f"Analysenliste {edition}.pdf",
                make_pdf(LISTS[edition]),
            ),
            _document(
                root,
                edition,
                "commentary_pdf",
                f"Kommentar {edition}.pdf",
                make_pdf(JANUARY_COMMENTARY)
                if edition == JAN
                else july_pdf or make_pdf(july_commentary),
            ),
        ]
        if edition == JUL:
            documents.append(
                _document(
                    root,
                    edition,
                    "amendment_pdf",
                    "Änderungen.pdf",
                    make_pdf(AMENDMENT),
                )
            )
        documents = [d for d in documents if (edition, d["kind"]) not in without]
        editions.append({"effective_date": edition, "documents": documents})
    manifest = root / "data" / "manifests" / "bag-al.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(
        json.dumps(
            {"manifest_version": 1, "tariff_system": "EAL", "editions": editions},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    db = Database.from_url(f"sqlite:///{root / 'al.db'}")
    conn = db.connect()
    try:
        db.init_schema(conn)
        import_manifest(manifest, conn, db)
    finally:
        conn.close()
    return manifest


class StandInE5:
    """The e5 boundary: one token per word plus two, a vector per text from two terms."""

    limit = 512
    provenance = {"model": "stand-in e5 (tests)"}

    @property
    def embedder(self):
        """The port the retriever embeds with: this stand-in itself."""
        return self

    def embed(self, text: str) -> list[float]:
        """A passage vector from its counts of the two terms."""
        return [float(text.count("Auftragstaxe")), float(text.count("1368.00")) + 1.0]

    def embed_query(self, text: str) -> list[float]:
        """The query vector, the same for every question."""
        return [1.0, 1.0]

    def count(self, text: str, kind: str) -> int:
        """Stand-in tokens: one per word plus two."""
        return len(text.split()) + 2


def _tree(folder: Path) -> dict[str, str]:
    return {
        str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """A built repository, its database as TARIFHUB_DB_URL, the stand-in e5 and temporary
    run_question outputs; the repository's own results/ is checked unchanged (local/ is never
    touched, conftest.py)."""
    real = _tree(HERE / "results")
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TARIFHUB_EMBEDDINGS", "stub")
    root = tmp_path / "repo"
    manifest = build_repo(root)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{root / 'al.db'}")
    loads: list[int] = []
    e5 = StandInE5()
    monkeypatch.setattr(run_question, "_e5", lambda: loads.append(1) or e5)
    monkeypatch.setattr(run_question, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(run_question, "LOCAL", tmp_path / "local")
    yield {"tmp": tmp_path, "root": root, "manifest": manifest, "loads": loads}
    assert _tree(HERE / "results") == real


def select(env, *positions: str, start: str = JAN, end: str = JUL) -> list[str]:
    return [
        "--manifest",
        str(env["manifest"]),
        "--from",
        start,
        "--to",
        end,
        *(a for p in positions for a in ("--position", p)),
    ]


def brief(env, capsys, *positions: str, **options) -> dict:
    """The JSON brief of one successful invocation."""
    code = change_brief.main([*select(env, *positions, **options), "--format", "json"])
    captured = capsys.readouterr()
    assert code == 0, captured.err
    return json.loads(captured.out)


def test_each_selected_position_gets_its_values_from_the_two_editions(env, capsys):
    out = brief(env, capsys, "4700.00", "1368.00")

    assert [(p["requested"], p["code"], p["status"]) for p in out["positions"]] == [
        ("4700.00", "4700", "changed"),
        ("1368.00", "1368", "changed"),
    ]
    first, second = out["positions"]
    assert first["changes"] == [{"field": "tax_points", "from_value": "21.6", "to_value": "16.6"}]
    assert second["changes"] == [{"field": "tax_points", "from_value": "59.4", "to_value": "64.4"}]
    assert (
        out["from_edition"]["effective_date"],
        out["to_edition"]["effective_date"],
    ) == (JAN, JUL)


JULY_PDF = f"{BAG}{JUL}/Kommentar%20{JUL}.pdf"
SENTENCE_1368 = (
    "Der Tarif für die Position 1368.00 wird von 59.4 TP auf 64.4 TP erhöht, da die "
    "Auftragstaxe 4700.00 um 5 TP von 21.6 TP auf 16.6 TP reduziert wird."
)


def test_commentary_sentences_naming_a_position_are_quoted_with_their_checked_page_and_link(
    env, capsys
):
    out = brief(env, capsys, "4700.00", "1368.00")
    auftragstaxe, screening = out["positions"]

    assert [
        (e["page"], e["section"], e["match"], e["text"], e["page_verified"], e["url"])
        for e in screening["commentary"]
    ] == [
        (
            2,
            "2.5",
            "number",
            "2.5 Position 1368.00 Neugeborenen-Screening",
            True,
            f"{JULY_PDF}#page=2",
        ),
        (2, "2.5", "number", SENTENCE_1368, True, f"{JULY_PDF}#page=2"),
        (
            3,
            "2.5",
            "number",
            "Der Tarif der Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation.",
            True,
            f"{JULY_PDF}#page=3",
        ),
    ]
    assert auftragstaxe["designation"] == "Auftragstaxe"
    assert [
        (e["page"], e["section"], e["match"], e["part"], e["text"])
        for e in auftragstaxe["commentary"]
    ] == [
        (2, "2.4", "designation", "heading", "2.4 Tarifanpassung Auftragstaxe"),
        (
            2,
            "2.4",
            "designation",
            "sentence",
            "Der Runde Tisch empfiehlt, den Tarif der Auftragstaxe zu senken.",
        ),
        (2, "2.5", "number", "sentence", SENTENCE_1368),
    ]
    assert [e["part"] for e in screening["commentary"]] == [
        "heading",
        "sentence",
        "sentence",
    ]


AMENDMENT_PDF = f"{BAG}{JUL}/Änderungen.pdf"  # the manifest's URL, verbatim


def test_sources_keep_their_roles_and_the_dates_keep_decision_publication_and_effect_apart(
    env, capsys
):
    out = brief(env, capsys, "1368.00")

    assert [(s["role"], s["kind"], s["edition"]) for s in out["sources"]] == [
        ("official_list", "full_list_xlsx", JAN),
        ("official_list", "full_list_pdf", JAN),
        ("official_list", "full_list_xlsx", JUL),
        ("official_list", "full_list_pdf", JUL),
        ("official_amendment", "amendment_pdf", JUL),
        ("commentary", "commentary_pdf", JUL),
    ]
    commentary = out["sources"][-1]
    assert commentary["url"] == JULY_PDF
    assert commentary["dates"] == {
        "decided": "2026-06-09",
        "published": "2026-06-24",
        "published_in": "AS 2026 336",
        "effective": JUL,
    }
    assert commentary["effective_matches_edition"] is True
    assert [s["dates"] for s in out["sources"][:4]] == [{"effective": JAN}] * 2 + [
        {"effective": JUL}
    ] * 2


def coverage(position: dict) -> dict[str, str]:
    return {part["part"]: part["status"] for part in position["coverage"]}


def test_each_value_is_checked_against_the_commentary_the_amendment_and_the_list_pdfs(env, capsys):
    auftragstaxe, screening = brief(env, capsys, "4700.00", "1368.00")["positions"]

    assert [(c["source"], c["status"], c["stated"], c["page"]) for c in auftragstaxe["checks"]] == [
        # a commentary figure is quoted beside the frozen step, never a verdict
        ("commentary", "to_check", "21.6 -> 16.6", 2),
        ("official_amendment", "confirmed", "21.6 -> 16.6", 4),
        ("list_pdf_from", "confirmed", "21.6", 5),
        ("list_pdf_to", "confirmed", "16.6", 6),
    ]
    assert auftragstaxe["checks"][1]["url"] == f"{AMENDMENT_PDF}#page=4"
    assert [c["stated"] for c in screening["checks"]] == [
        "59.4 -> 64.4",
        "59.4 -> 64.4",
        "59.4",
        "64.4",
    ]
    assert auftragstaxe["valid_from"] == JUL
    assert [(e["section"], e["text"]) for e in auftragstaxe["in_force"]] == [
        ("2.4", "Diese Änderungen treten per 1. Juli 2026 in Kraft."),
        ("2.5", "Diese Änderung tritt per 1. Juli 2026 in Kraft."),
    ]
    assert coverage(screening) == {
        "values": "supported",
        "commentary_values": "to_check",  # its pair stands in a sentence naming 4700.00 too
        "official_amendment": "supported",
        "list_pdf": "supported",
        "reason": "found",
        "effective_date": "supported",
        "in_force": "supported",
        "pages": "supported",
    }
    # 4700.00 has no section of its own: the quotes name it, they do not prove the reason
    assert {part: coverage(auftragstaxe)[part] for part in ("reason", "in_force")} == {
        "reason": "to_check",
        "in_force": "to_check",
    }
    assert any("2.4" in p and "4700.00" in p for p in auftragstaxe["open_points"])
    assert screening["notes"] == [
        "Der Tarif der Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation."
    ]


def test_a_contradicting_commentary_value_and_missing_evidence_are_named_not_smoothed_over(
    tmp_path, env, capsys, monkeypatch
):
    july = july_with("Die Position 4700.00 sinkt von 21.6 TP auf 15.0 TP.")
    conflicting = build_repo(tmp_path / "conflict", july_commentary=july)
    env["manifest"] = conflicting
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'conflict' / 'al.db'}")

    auftragstaxe, new, unchanged = brief(env, capsys, "4700.00", "1779.00", "1000.00")["positions"]

    assert {
        key: value
        for key, value in auftragstaxe["checks"][0].items()
        if key not in ("url", "text", "detail")
    } == {
        "source": "commentary",
        "edition": JUL,
        "status": "to_check",
        "stated": "21.6 -> 16.6",  # the pair closest to the step first
        "expected": "21.6 -> 16.6",
        "page": 2,
    }
    assert "«von 21.6 auf 15.0»" in auftragstaxe["checks"][0]["detail"]  # the differing one too
    assert coverage(auftragstaxe)["commentary_values"] == "to_check"
    assert any("15.0" in p and "16.6" in p for p in auftragstaxe["open_points"])
    assert new["status"] == "added"
    assert [(c["source"], c["status"], c["stated"]) for c in new["checks"]] == [
        ("official_amendment", "confirmed", "73.3"),
        ("list_pdf_to", "confirmed", "73.3"),
    ]
    assert {k: v for k, v in coverage(new).items() if v != "supported"} == {
        "commentary_values": "not_applicable",
        "reason": "open",
        "in_force": "open",
        "pages": "not_applicable",
    }
    assert any("1779.00" in p for p in new["open_points"])
    assert unchanged["status"] == "unchanged"
    assert coverage(unchanged) == {
        "values": "supported",
        "commentary_values": "not_applicable",
        "official_amendment": "not_applicable",
        "list_pdf": "supported",
        "reason": "not_applicable",
        "effective_date": "supported",
        "in_force": "not_applicable",
        "pages": "not_applicable",
    }


CASES = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
D1_QUESTION = next(case["question"] for case in CASES["cases"] if case["id"] == "D1")


def test_a_published_text_change_is_shown_verbatim_and_explained_like_a_value_change(
    tmp_path, env, capsys, monkeypatch
):
    env["manifest"] = build_repo(tmp_path / "text", workbooks=TEXT_WORKBOOKS)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'text' / 'al.db'}")

    (supplement,) = brief(env, capsys, "4707.10")["positions"]

    assert (supplement["code"], supplement["status"]) == ("4707.1", "unchanged")
    [(column, before, after)] = [
        (t["column"], t["from_text"], t["to_text"]) for t in supplement["text_changes"]
    ]
    assert column == "Kumulierbarkeit"
    assert "maximal 18 Taxpunkte pro Tag" in before and "maximal 13 Taxpunkte pro Tag" in after
    assert [e["text"] for e in supplement["commentary"]] == [
        "Die Kumulierbarkeit der Zuschläge 4707.10 und 4707.20 wird von 18 auf 13 Taxpunkte (TP) "
        "pro Tag angepasst."
    ]
    # named in a sentence of section 2.4, which is not its own: to be checked, not supported
    assert coverage(supplement)["reason"] == "to_check"
    assert coverage(supplement)["in_force"] == "to_check"


def test_the_brief_asks_the_d1_question_and_ranks_it_afresh_offline_without_a_model_call(
    env, capsys
):
    out = brief(env, capsys, "4700.00", "1368.00")

    retrieval = out["retrieval"]
    assert retrieval["question"] == D1_QUESTION
    assert retrieval["question_sha256"] == hashlib.sha256(D1_QUESTION.encode()).hexdigest()
    assert (retrieval["condition"], retrieval["method"], retrieval["editions"]) == (
        "fixed10",
        "hybrid",
        [JUL],
    )
    assert retrieval["sent"] == "nothing"
    ranked = retrieval["passages"]
    assert [p["rank"] for p in ranked] == list(range(1, len(ranked) + 1))
    assert {p["passage_id"] for p in ranked} == {
        f"{JUL}/p2/s2.4/1",
        f"{JUL}/p2/s2.5/1",
        f"{JUL}/p3/s2.5/1",
    }
    assert all(p["url"] == f"{JULY_PDF}#page={p['page']}" for p in ranked)
    assert all(p["linked"] for p in ranked)
    assert env["loads"] == [1]  # one model load serves the corpus and the ranking


RECORDED = {
    "status": "partial",
    "claims": [
        {
            "text": "Die Auftragstaxe sinkt von 21.6 TP auf 16.6 TP.",
            "citations": [f"{JUL}/p2/s2.5/1"],
        }
    ],
    "missing_evidence": ["Kein ausdrücklicher Satz zum Inkrafttreten für Abschnitt 2.4."],
}


def recorded_run(  # noqa: PLR0913 - keyword-only variants of one record
    env,
    question: str,
    *,
    answer: dict = RECORDED,
    local: dict | None = None,
    tag: str = "2026-11-20",
    case: str = "D1",
) -> str:
    """A public record and a local answer as an earlier run_question.py run left them; the
    record names what the run read (the served manifest and July's commentary, which the frozen
    holdout permits), as run_question.py records it."""
    stem = f"{tag}-question-{case}"
    listed = json.loads(env["manifest"].read_text(encoding="utf-8"))
    read = [
        {"edition": e["effective_date"], "sha256": d["sha256"]}
        for e in listed["editions"]
        if e["effective_date"] == JUL
        for d in e["documents"]
        if d["kind"] == "commentary_pdf"
    ]
    manifest = hashlib.sha256(env["manifest"].read_bytes()).hexdigest()
    record = {
        "run": {
            "case": case,
            "tag": tag,
            "editions": [JUL],
            "question_sha256": hashlib.sha256(question.encode()).hexdigest(),
            "corpus": {"manifest": {"sha256": manifest}, "documents": read},
        },
        "answer": {
            "status": answer["status"],
            "claims": len(answer["claims"]),
            "cited_passages": [f"{JUL}/p2/s2.5/1"],
            "missing_evidence_items": len(answer["missing_evidence"]),
            "answer_sha256": hashlib.sha256(
                json.dumps(answer, sort_keys=True).encode()
            ).hexdigest(),
        },
        "status": {"execution": "answer", "answer": "partial", "accounting": "priced"},
    }
    (env["tmp"] / "results").mkdir(exist_ok=True)
    (env["tmp"] / "results" / f"{stem}.json").write_text(json.dumps(record), encoding="utf-8")
    (env["tmp"] / "local" / stem).mkdir(parents=True, exist_ok=True)
    (env["tmp"] / "local" / stem / "answer.json").write_text(
        json.dumps(local or answer), encoding="utf-8"
    )
    return stem


def test_a_recorded_answer_to_the_same_question_is_shown_as_recorded_never_as_a_new_run(
    env, capsys
):
    recorded_run(env, D1_QUESTION)
    recorded_run(env, "Eine andere Frage?", case="D9")

    (shown,) = brief(env, capsys, "4700.00", "1368.00")["recorded_answers"]

    assert (shown["record"], shown["tag"], shown["condition"], shown["status"]) == (
        "2026-11-20-question-D1.json",
        "2026-11-20",
        "agent",
        "partial",
    )
    assert shown["text_verified"] is True
    assert shown["claims"] == RECORDED["claims"]
    assert shown["missing_evidence"] == RECORDED["missing_evidence"]


def test_a_recorded_answer_whose_text_does_not_match_its_record_shows_no_text(env, capsys):
    recorded_run(env, D1_QUESTION, local={**RECORDED, "status": "answered"})

    (shown,) = brief(env, capsys, "4700.00", "1368.00")["recorded_answers"]

    assert (shown["text_verified"], shown["claims"], shown["missing_evidence"]) == (
        False,
        None,
        None,
    )
    assert shown["status"] == "partial"  # what the public record says


def test_the_readable_brief_labels_each_kind_of_statement_and_links_the_bag_pages(env, capsys):
    recorded_run(env, D1_QUESTION)

    assert change_brief.main(select(env, "4700.00", "1368.00")) == 0
    text = capsys.readouterr().out

    for expected in (
        "# Change Brief: 4700.00, 1368.00",
        "1. Januar 2026 → 1. Juli 2026",
        "## 4700.00 Auftragstaxe",
        "Taxpunkte: 21.6 → 16.6",
        "## 1368.00 ",
        "Taxpunkte: 59.4 → 64.4",
        "[Berechnet]",
        "[Amtlich geprüft]",
        "[Originaltext]",
        "[Offline-Suche]",
        "[Aufgezeichnet]",
        f"({JULY_PDF}#page=3)",
        f"({AMENDMENT_PDF}#page=4)",
        "publiziert in AS 2026 336 vom 24. Juni 2026",
        "beschlossen am 9. Juni 2026",
        "gültig ab 1. Juli 2026",
        "Der Tarif der Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation.",
        "kein neuer Lauf",
        "Die Auftragstaxe sinkt von 21.6 TP auf 16.6 TP.",
    ):
        assert expected in text, expected


@pytest.mark.parametrize(
    ("positions", "start", "end", "message"),
    [
        (("47x0",), JAN, JUL, "is not an AL position number"),
        (("4700.00", "4700"), JAN, JUL, "named twice"),
        (("4700.00",), JUL, JAN, "comes first"),
        (("4700.00",), JAN, "2026-04-01", "not listed in the manifest"),
    ],
)
def test_input_that_cannot_be_briefed_is_refused_before_the_model_loads(  # noqa: PLR0913
    env, capsys, positions, start, end, message
):
    code = change_brief.main(select(env, *positions, start=start, end=end))

    assert code == 2
    assert message in capsys.readouterr().err
    assert env["loads"] == []


def test_a_position_in_neither_edition_is_refused(env, capsys):
    assert change_brief.main(select(env, "9999.00")) == 2
    assert "9999.00" in capsys.readouterr().err


def test_a_database_without_the_editions_is_refused_and_left_as_it_was(
    tmp_path, env, capsys, monkeypatch
):
    empty = tmp_path / "empty.db"
    db = Database.from_url(f"sqlite:///{empty}")
    conn = db.connect()
    db.init_schema(conn)
    conn.close()
    before = empty.read_bytes()
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{empty}")

    assert change_brief.main(select(env, "4700.00")) == 3
    assert "refused" in capsys.readouterr().err
    assert empty.read_bytes() == before


def test_a_brief_writes_nothing_anywhere_in_the_repository(env, capsys):
    before = _tree(env["root"])

    assert change_brief.main(select(env, "4700.00", "1368.00", "1779.00", "1000.00")) == 0

    assert _tree(env["root"]) == before
    assert not (env["tmp"] / "results").exists() and not (env["tmp"] / "local").exists()


def test_long_published_texts_are_shown_around_their_difference_on_one_line_each():
    before = "Erster Absatz.\n" + "a" * 200 + " maximal 18 Taxpunkte pro Tag " + "b" * 200
    after = "Erster Absatz.\n" + "a" * 200 + " maximal 13 Taxpunkte pro Tag " + "b" * 200

    shown = change_brief.text_excerpts(before, after)

    # 80 characters before the first differing one (70 a, then " maximal 1") and 80 after the
    # last ( " Taxpunkte pro Tag " and 61 b)
    assert shown == (
        "…" + "a" * 70 + " maximal 18 Taxpunkte pro Tag " + "b" * 61 + "…",
        "…" + "a" * 70 + " maximal 13 Taxpunkte pro Tag " + "b" * 61 + "…",
    )
    assert change_brief.text_excerpts("kurz", None) == ("kurz", "")


def test_a_text_change_reads_as_one_line_in_the_readable_brief(tmp_path, env, capsys, monkeypatch):
    env["manifest"] = build_repo(tmp_path / "text", workbooks=TEXT_WORKBOOKS)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'text' / 'al.db'}")

    assert change_brief.main(select(env, "4707.10")) == 0
    lines = [
        line for line in capsys.readouterr().out.splitlines() if "Text «Kumulierbarkeit»" in line
    ]

    assert len(lines) == 1
    assert (
        "maximal 18 Taxpunkte pro Tag» → «" in lines[0]
        and "maximal 13 Taxpunkte pro Tag»" in lines[0]
    )


def test_a_brief_builds_no_model_client_and_renders_recorded_text_inert(env, capsys, monkeypatch):
    def no_client(config):
        raise AssertionError("a brief builds no provider client")

    monkeypatch.setattr(run_question, "_client", no_client)
    monkeypatch.setattr(run_question.generation, "client", no_client)
    hostile = {
        **RECORDED,
        "claims": [
            {
                "text": "[klick](https://example.org) <b>fett</b> |x|",
                "citations": [f"{JUL}/p2/s2.5/1"],
            }
        ],
    }
    recorded_run(env, D1_QUESTION, answer=hostile)

    assert change_brief.main(select(env, "4700.00", "1368.00")) == 0
    text = capsys.readouterr().out

    assert "- «\\[klick\\](https://example.org) \\<b\\>fett\\</b\\> \\|x\\|»" in text
    assert "[klick](" not in text


def july_with(*lines: str) -> list[list[str]]:
    """The July commentary with lines added at the end of section 2.4."""
    july = [page[:] for page in JULY_COMMENTARY]
    at = july[1].index("2.5 Position 1368.00 Neugeborenen-Screening")
    july[1][at:at] = list(lines)
    return july


def styled_july(*, twice: bool = False) -> bytes:
    """July set as the BAG prints it where the parser's reading of a page goes wrong (F08 of the
    review of 352d7ce): a footnote at the foot of a page whose marker stands in another section, a
    heading over two lines whose second names the position, and a sentence that ends its page with
    a colon and goes on with a list on the next. ``twice``: sections 2.3 and 2.4 of page 2 each
    end with the same in-force sentence, as sections 2.2 and 2.3 do on page 4 of July 2026 (F05)."""
    from test_section_reader import BODY, styled_pdf  # noqa: PLC0415

    pages = july_pages()
    if twice:
        for after in ("In der AL wird die Referenzierung", "der Zuschläge pro Tag angepasst."):
            at = next(n for n, line in enumerate(pages[1]) if line[0].startswith(after))
            pages[1].insert(at + 1, (TWICE, BODY, 0))
    return styled_pdf(pages)


TWICE = "Diese Änderungen treten per 1. Juli 2026 in Kraft."


def july_pages() -> list[list[tuple[str, float, int]]]:
    from test_section_reader import BODY, HEAD, NOTE  # noqa: PLC0415

    return (
        [
            [(line, BODY, 0) for line in JULY_COMMENTARY[0]],
            [
                ("2.3 Genetische Positionen", HEAD, 0),
                ("In der AL wird die Referenzierung in den Positionen |^1| angepasst.", BODY, 0),
                ("2.4 Tarifanpassung Auftragstaxe", HEAD, 0),
                ("Der Runde Tisch empfiehlt, den Tarif der Auftragstaxe zu senken.", BODY, 0),
                ("Aufgrund der Tarifkürzung der Auftragstaxe wird die Kumulierbarkeit", BODY, 0),
                ("der Zuschläge pro Tag angepasst.", BODY, 0),
                ("|^1| 6203.56, 6203.60, 6204.56", NOTE, 0),
                ("Seite 2 von 4", BODY, 0),
            ],
            [
                ("2.5 Anpassung des Tarifs der Position", HEAD, 0),
                ("1368.00 Neugeborenen-Screening", HEAD, 0),
                ("Der Tarif für die Position 1368.00 wird von 59.4 TP auf 64.4 TP erhöht, da die", BODY, 0),
                ("Auftragstaxe 4700.00 um 5 TP von 21.6 TP auf 16.6 TP reduziert wird.", BODY, 0),
                ("Der Runde Tisch hat dies empfohlen (Medienmitteilung |^2|).", BODY, 0),
                ("Die Begründung dafür ist, dass die Argumente zur Reduktion der Auftragstaxe", BODY, 0),
                ("im Falle des Neugeborenen-Screenings nicht zutreffen:", BODY, 0),
                ("|^2| Medienmitteilung > https://www.bag.admin.ch/de/newnsb/x", NOTE, 0),
                ("Seite 3 von 4", BODY, 0),
            ],
            [
                ("• Als einziger Anbieter entrichtet das Labor keine fees for service.", BODY, 0),
                ("• Das Argument der Zentralisierung trifft nicht zu.", BODY, 0),
                ("Der Tarif der Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation.", BODY, 0),
                ("Diese Änderung tritt per 1. Juli 2026 in Kraft.", BODY, 0),
                ("Seite 4 von 4", BODY, 0),
            ],
        ]
    )


def test_a_sentence_printed_twice_on_a_page_is_quoted_at_its_own_occurrence(
    tmp_path, env, capsys, monkeypatch
):
    """F05: the brief counts, in reading order, how often its quote stands on the page before it;
    the anchor carries that occurrence to the viewer."""
    env["manifest"] = build_repo(tmp_path / "twice", july_pdf=styled_july(twice=True))
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'twice' / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]

    (second,) = [e for e in auftragstaxe["in_force"] if e["text"] == TWICE]
    assert (second["section"], second["page"], second["occurrence"]) == ("2.4", 2, 1)
    once = [e for e in auftragstaxe["in_force"] if e["text"] != TWICE]
    assert once and {e["occurrence"] for e in once} == {0}  # the control: printed once
    assert {e["occurrence"] for e in auftragstaxe["commentary"]} == {0}


def test_the_brief_reads_the_page_as_printed(tmp_path, env, capsys, monkeypatch):
    """F08: the brief reads the passages the agent reads. No quote carries a footnote's text, a
    position named in a heading's second line owns its section, and a sentence that ends its page
    with a colon brings the list the next page continues it with."""
    env["manifest"] = build_repo(tmp_path / "styled", july_pdf=styled_july())
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'styled' / 'al.db'}")

    auftragstaxe, screening = brief(env, capsys, "4700.00", "1368.00")["positions"]

    quotes = [e for e in auftragstaxe["commentary"]]
    assert quotes and [e["text"] for e in quotes if "6203.56" in e["text"] or "https://" in e["text"]] == []
    assert any(e["text"].endswith("der Zuschläge pro Tag angepasst.") for e in quotes)
    (opened,) = [e for e in quotes if e["text"].endswith("nicht zutreffen:")]
    assert opened["continued"] == {
        "passage_id": f"{JUL}/p4/s2.5/1",
        "page": 4,
        "page_label": "Seite 4 von 4",
        "text": "• Als einziger Anbieter entrichtet das Labor keine fees for service. "
        "• Das Argument der Zentralisierung trifft nicht zu.",
        "page_verified": True,
        "url": f"{BAG}{JUL}/Kommentar%20{JUL}.pdf#page=4",
        "occurrence": 0,  # the list stands once on its page (F05)
    }
    assert all(e["continued"] is None for e in quotes if e is not opened)  # closed sentences
    own = [e for e in screening["commentary"] if e["section"] == "2.5"]
    assert own and all(e["own_section"] for e in own)
    assert own[0]["part"] == "heading"
    assert own[0]["text"] == "2.5 Anpassung des Tarifs der Position 1368.00 Neugeborenen-Screening"
    assert not any("kein Abschnitt ist der Position gewidmet" in c["detail"] for c in screening["coverage"])


def test_a_text_not_found_on_its_page_confirms_and_supports_nothing(env, capsys, monkeypatch):
    monkeypatch.setattr(change_brief, "on_page", lambda text, page: False)

    auftragstaxe, screening = brief(env, capsys, "4700.00", "1368.00")["positions"]

    assert [c["source"] for c in auftragstaxe["checks"]] == [
        "official_amendment",
        "list_pdf_from",
        "list_pdf_to",
    ]
    assert coverage(auftragstaxe)["commentary_values"] == "open"
    assert coverage(auftragstaxe)["pages"] == "open"
    assert {part: coverage(screening)[part] for part in ("reason", "in_force")} == {
        "reason": "to_check",
        "in_force": "open",
    }


def test_the_page_check_ignores_line_breaks_but_not_signs():
    assert change_brief.on_page("Neugeborenen-Screening Labor", "Neugeborenen-\nScreening Labor")
    assert change_brief.on_page("NeugeborenenScreening Labor", "Neugeborenen-\nScreening Labor")
    assert change_brief.on_page("die Auftrags­taxe", "die Auftragstaxe")
    assert not change_brief.on_page("Abzug -5 TP", "Abzug 5 TP")


def test_sheet_numbers_are_read_as_printed_and_never_as_a_silent_confirmation(
    tmp_path, env, capsys, monkeypatch
):
    amendment = [
        AMENDMENT[0],
        sheet("1368.00", "59.4", "64.4", "99.9"),  # three numbers: not one or two tax points
        sheet("1779.00", "70.0", "73.3"),
        sheet("4700.00", "21.6", "1000.00"),  # read as printed: a second value of 1000.00
    ]
    monkeypatch.setattr(sys.modules[__name__], "AMENDMENT", amendment)
    env["manifest"] = build_repo(tmp_path / "sheets")
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'sheets' / 'al.db'}")

    auftragstaxe, screening, new = brief(env, capsys, "4700.00", "1368.00", "1779.00")["positions"]

    def amendment_check(position: dict) -> tuple[str, str]:
        found = next(c for c in position["checks"] if c["source"] == "official_amendment")
        return found["status"], found["stated"]

    assert amendment_check(auftragstaxe) == ("conflict", "21.6 -> 1000.00")
    assert coverage(auftragstaxe)["official_amendment"] == "conflict"
    assert amendment_check(screening) == ("unreadable", "59.4 64.4 99.9")
    assert coverage(screening)["official_amendment"] == "open"
    assert amendment_check(new)[0] == "not_checked"  # no January value to compare 70.0 with
    assert coverage(new)["official_amendment"] == "open"


def test_a_sheet_printed_with_its_tp_label_first_and_two_decimals_is_read(
    tmp_path, env, capsys, monkeypatch
):
    amendment = [
        AMENDMENT[0],
        sheet("1368.00", "59.4", "64.4"),
        sheet("1779.00", "73.3"),
        ["Pos. Nr.", "TP", "4700.00", "21.60", "16.60", "Bezeichnung", "Text", "Limitationen"],
    ]
    monkeypatch.setattr(sys.modules[__name__], "AMENDMENT", amendment)
    env["manifest"] = build_repo(tmp_path / "layout")
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'layout' / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]

    found = next(c for c in auftragstaxe["checks"] if c["source"] == "official_amendment")
    assert (found["status"], found["stated"], found["page"]) == ("confirmed", "21.60 -> 16.60", 4)


def test_a_position_stored_in_the_bag_notation_is_found_in_either_notation():
    assert change_brief.resolve(["4700", "1368.00"], {"4700.00", "1368"}) == [
        "4700.00",
        "1368",
    ]
    assert change_brief.resolve(["1446.10"], {"1446.1"}) == ["1446.1"]
    with pytest.raises(change_brief.BriefInputError, match="neither edition"):
        # two stored spellings of one number, neither of them the requested one
        change_brief.resolve(["4700.00"], {"4700", "4700.0"})


def test_a_database_file_without_the_tables_is_refused_without_a_traceback(
    tmp_path, env, capsys, monkeypatch
):
    bare = tmp_path / "bare.db"
    bare.write_bytes(b"")
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{bare}")

    assert change_brief.main(select(env, "4700.00")) == 3
    assert "lacks the required schema" in capsys.readouterr().err
    assert bare.read_bytes() == b""


def test_a_date_that_is_not_a_calendar_date_is_left_out_of_the_title_dates():
    assert change_brief.title_dates(
        "Kommentar zu den Änderungen des Anhangs 3 KLV vom 31. Juni 2026 per 1. Juli 2026 "
        "(AS 2026 1 vom 2. Juli 2026)"
    ) == {
        "published": "2026-07-02",
        "published_in": "AS 2026 1",
        "effective": "2026-07-01",
    }


def test_recorded_text_stays_on_its_line_and_a_foreign_manifest_is_named(env, capsys):
    multiline = {
        **RECORDED,
        "claims": [
            {
                "text": "Erste Zeile.\n\n# Überschrift\n- Punkt",
                "citations": [f"{JUL}/p2/s2.5/1"],
            }
        ],
    }
    stem = recorded_run(env, D1_QUESTION, answer=multiline)
    record = env["tmp"] / "results" / f"{stem}.json"
    data = json.loads(record.read_text(encoding="utf-8"))
    data["run"]["corpus"]["manifest"] = {"sha256": "0" * 64}  # what it read stays named
    record.write_text(json.dumps(data), encoding="utf-8")

    assert change_brief.main(select(env, "4700.00", "1368.00")) == 0
    lines = capsys.readouterr().out.splitlines()

    assert "- «Erste Zeile. # Überschrift - Punkt» (2026-07-01/p2/s2.5/1)" in lines
    assert not any(line.startswith("# Überschrift") for line in lines)
    assert any(
        line.startswith("Achtung: aufgezeichnet gegen ein anderes Manifest") for line in lines
    )


LARGE_JULY = [
    JULY_COMMENTARY[0],
    [
        *(
            line
            for n in range(1, 12)
            for line in (
                f"2.{n} Abschnitt {n}",
                f"Die Auftragstaxe wird im Abschnitt {n} " + "erläutert. " * n,
            )
        ),
        "Seite 2 von 2",
    ],
]


def test_the_fresh_ranking_is_the_one_question_runner_s_own(tmp_path, env, capsys, monkeypatch):
    env["manifest"] = build_repo(tmp_path / "large", july_commentary=LARGE_JULY)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'large' / 'al.db'}")

    retrieval = brief(env, capsys, "4700.00")["retrieval"]
    prepared = run_question._prepare(
        argparse.Namespace(
            condition="fixed10",
            manifest=env["manifest"],
            question=retrieval["question"],
            editions=[JUL],
        )
    )

    assert retrieval["complete"] is True
    assert [(p["passage_id"], p["score"]) for p in retrieval["passages"]] == [
        (hit.passage_id, hit.score) for hit in prepared.ranking
    ]
    assert len(prepared.ranking) == 10


APR = "2026-04-01"


def workbook_with_4700_at(edition: str, tax_points: float) -> bytes:
    """A fixture workbook with 4700 at another TP, for editions this test makes up."""
    book = openpyxl.load_workbook(FIXTURES / WORKBOOKS[edition])
    for row in book["Deutsch"].iter_rows():
        if len(row) > 2 and row[1].value == 4700:
            row[2].value = tax_points
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def build_three(  # noqa: PLR0913 - keyword-only variants of one repository
    root: Path,
    *,
    july_tp: float | None = None,
    april_tp: float = 19.0,
    april_sheet: tuple[str, ...] = ("21.6", "19.0"),
    july_sheet: tuple[str, ...] | None = ("19.0", "16.6"),
    july_pair: str | None = "von 19.0 TP auf 16.6 TP",
    import_april: bool = True,
) -> Path:
    """January, April and July: by default 4700 goes from 21.6 to 19.0 to 16.6 TP, and each
    document states its own step. With import_april False the database holds January and July
    only, imported from a second manifest without April; with july_sheet None July's amendment
    does not list 4700."""
    title = "Kommentar zu den Änderungen des Anhangs 3 KLV vom"
    april_commentary = [
        [
            "Bundesamt für Gesundheit BAG",
            title,
            "3. März 2026 per 1. April 2026 (AS 2026 100 vom 20. März 2026)",
        ],
        [
            "2.1 Position 4700.00 Auftragstaxe",
            f"Der Tarif der Position 4700.00 sinkt von 21.6 TP auf {april_tp} TP.",
            "Diese Änderung tritt per 1. April 2026 in Kraft.",
            "Seite 2 von 2",
        ],
    ]
    july = [page[:] for page in JULY_COMMENTARY]
    july[1] = [line.replace("von 21.6 TP auf 16.6 TP", july_pair or "um 5 TP") for line in july[1]]
    july_xlsx = (
        (FIXTURES / WORKBOOKS[JUL]).read_bytes()
        if july_tp is None
        else workbook_with_4700_at(JUL, july_tp)
    )
    plan = {
        JAN: [
            ("full_list_xlsx", WORKBOOKS[JAN], (FIXTURES / WORKBOOKS[JAN]).read_bytes()),
            ("full_list_pdf", "Liste.pdf", make_pdf(LISTS[JAN])),
            ("commentary_pdf", "Kommentar.pdf", make_pdf(JANUARY_COMMENTARY)),
        ],
        APR: [
            ("full_list_xlsx", "Liste April.xlsx", workbook_with_4700_at(JAN, april_tp)),
            ("commentary_pdf", "Kommentar.pdf", make_pdf(april_commentary)),
            (
                "amendment_pdf",
                "Änderungen.pdf",
                make_pdf([AMENDMENT[0], sheet("4700.00", *april_sheet)]),
            ),
        ],
        JUL: [
            ("full_list_xlsx", WORKBOOKS[JUL], july_xlsx),
            ("full_list_pdf", "Liste.pdf", make_pdf(LISTS[JUL])),
            ("commentary_pdf", "Kommentar.pdf", make_pdf(july)),
            (
                "amendment_pdf",
                "Änderungen.pdf",
                make_pdf(
                    [
                        AMENDMENT[0],
                        sheet("1368.00", "59.4", "64.4"),
                        sheet("1779.00", "73.3"),
                        *([sheet("4700.00", *july_sheet)] if july_sheet else []),
                    ]
                ),
            ),
        ],
    }
    editions = [
        {
            "effective_date": edition,
            "documents": [
                _document(root, edition, kind, name, data) for kind, name, data in documents
            ],
        }
        for edition, documents in plan.items()
    ]
    manifests = root / "data" / "manifests"
    manifests.parent.mkdir(parents=True, exist_ok=True)
    manifests.mkdir(exist_ok=True)
    manifest = manifests / "bag-al.json"
    manifest.write_text(
        json.dumps(
            {"manifest_version": 1, "tariff_system": "EAL", "editions": editions},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    imported = manifest
    if not import_april:
        imported = manifests / "import.json"
        imported.write_text(
            json.dumps(
                {
                    "manifest_version": 1,
                    "tariff_system": "EAL",
                    "editions": [e for e in editions if e["effective_date"] != APR],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    db = Database.from_url(f"sqlite:///{root / 'al.db'}")
    conn = db.connect()
    try:
        db.init_schema(conn)
        import_manifest(imported, conn, db)
    finally:
        conn.close()
    return manifest


def test_each_document_between_the_editions_is_checked_against_its_own_step(
    tmp_path, env, capsys, monkeypatch
):
    env["manifest"] = build_three(tmp_path / "three")
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'three' / 'al.db'}")

    out = brief(env, capsys, "4700.00")
    (auftragstaxe,) = out["positions"]

    assert auftragstaxe["changes"] == [
        {"field": "tax_points", "from_value": "21.6", "to_value": "16.6"}
    ]
    assert [
        (c["source"], c["edition"], c["status"], c["stated"], c["expected"])
        for c in auftragstaxe["checks"]
        if c["source"] != "commentary"
    ] == [
        (
            "official_amendment",
            APR,
            "confirmed",
            "21.6 -> 19.0",
            "21.6 -> 19",
        ),  # frozen: 19
        ("official_amendment", JUL, "confirmed", "19.0 -> 16.6", "19 -> 16.6"),
        ("list_pdf_from", JAN, "confirmed", "21.6", "21.6"),
        ("list_pdf_to", JUL, "confirmed", "16.6", "16.6"),
    ]
    assert next(c for c in auftragstaxe["checks"] if c["source"] == "commentary")["status"] == (
        "to_check"
    )
    assert out["commentary_editions"] == [APR, JUL]
    assert {
        part: coverage(auftragstaxe)[part]
        for part in ("commentary_values", "official_amendment", "reason", "in_force")
    } == {
        "commentary_values": "to_check",  # July's pair stands in a sentence naming 1368.00
        "official_amendment": "supported",
        # April has a section of 4700.00's own, July only mentions it in 1368.00's section
        "reason": "to_check",
        "in_force": "to_check",
    }
    assert any(JUL in p and "fehlt" in p for p in auftragstaxe["open_points"])


def test_a_return_to_the_starting_value_still_shows_a_contradicting_step(
    tmp_path, env, capsys, monkeypatch
):
    env["manifest"] = build_three(
        tmp_path / "back",
        july_tp=21.6,
        april_sheet=("21.6", "18.0"),
        july_sheet=("19.0", "21.6"),
        july_pair=None,
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'back' / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]

    assert (auftragstaxe["status"], auftragstaxe["changes"]) == ("unchanged", [])
    assert coverage(auftragstaxe)["official_amendment"] == "conflict"
    assert any("18.0" in p and "19" in p for p in auftragstaxe["open_points"])
    # April's sentence confirms its step; July's only pair stands in a sentence naming 1368.00 too,
    # so it is left to check rather than read as the figure of 4700.00's step back to 21.6
    assert coverage(auftragstaxe)["commentary_values"] == "to_check"
    assert any(JUL in p for p in auftragstaxe["open_points"])


def test_an_edition_in_between_that_the_database_lacks_is_refused(
    tmp_path, env, capsys, monkeypatch
):
    env["manifest"] = build_three(tmp_path / "gap", import_april=False)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'gap' / 'al.db'}")

    assert change_brief.main(select(env, "4700.00")) == 3
    assert "comparison refused" in capsys.readouterr().err


LONE = chr(0xD800)  # a lone surrogate: JSON can hold it escaped, UTF-8 cannot encode it


def test_a_recorded_answer_with_a_lone_surrogate_is_written_with_an_escape(env, monkeypatch):
    surrogate = {
        **RECORDED,
        "claims": [{"text": f"Zeichen {LONE} im Text", "citations": [f"{JUL}/p2/s2.5/1"]}],
    }
    recorded_run(env, D1_QUESTION, answer=surrogate)
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, encoding="utf-8"))

    assert change_brief.main(select(env, "4700.00", "1368.00")) == 0

    assert "Zeichen " + "\\" + "ud800 im Text" in raw.getvalue().decode("utf-8")


def test_running_the_brief_leaves_no_bytecode_cache_beside_its_modules(tmp_path):
    copy = tmp_path / "commentary_rag"  # the pilot without its tests, local data or caches
    shutil.copytree(
        HERE,
        copy,
        ignore=shutil.ignore_patterns(
            "local", "__pycache__", "test_*.py", "conftest.py", ".pytest_cache"
        ),
    )
    environment = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}

    done = subprocess.run(
        [sys.executable, str(copy / "change_brief.py"), "--help"],
        env=environment,
        capture_output=True,
        check=False,
    )

    assert done.returncode == 0, done.stderr.decode()
    assert not list(copy.rglob("__pycache__"))


def test_two_documents_of_one_kind_for_one_edition_are_refused(tmp_path, env, capsys, monkeypatch):
    env["manifest"] = build_repo(tmp_path / "twice")
    manifest = json.loads(env["manifest"].read_text(encoding="utf-8"))
    july = next(e for e in manifest["editions"] if e["effective_date"] == JUL)
    second = _document(
        tmp_path / "twice",
        JUL,
        "amendment_pdf",
        "Änderungen 2.pdf",
        make_pdf([*AMENDMENT, ["Nachtrag"]]),
    )
    july["documents"].append(second)
    env["manifest"].write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'twice' / 'al.db'}")

    assert change_brief.main(select(env, "4700.00")) == 3
    assert "several documents of one kind" in capsys.readouterr().err


def test_a_long_sentence_is_quoted_as_a_marked_excerpt(tmp_path, env, capsys, monkeypatch):
    filler = ["Dieser lange Satz enthält viele Wörter über die Analysenliste und ihre Tarife"] * 8
    env["manifest"] = build_repo(
        tmp_path / "long",
        july_commentary=july_with(
            *filler, "und nennt die Position 4700.00 erst hier,", *filler[:4], "bevor er endet."
        ),
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'long' / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]
    (excerpt,) = [e for e in auftragstaxe["commentary"] if e["shortened"]]
    assert "4700.00" in excerpt["text"] and excerpt["page_verified"] is True
    assert change_brief.main(select(env, "4700.00")) == 0
    assert "Ausschnitt eines langen Satzes): «…" in capsys.readouterr().out


def test_a_list_printing_a_position_its_edition_lacks_and_an_amendment_without_it(
    tmp_path, env, capsys, monkeypatch
):
    lists = {**LISTS, JAN: [*LISTS[JAN], sheet("1779.00", "73.3")]}
    monkeypatch.setattr(sys.modules[__name__], "LISTS", lists)
    env["manifest"] = build_repo(tmp_path / "lists", workbooks=TEXT_WORKBOOKS)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'lists' / 'al.db'}")

    new, supplement = brief(env, capsys, "1779.00", "4707.10")["positions"]

    january = next(c for c in new["checks"] if c["source"] == "list_pdf_from")
    assert (january["status"], january["expected"]) == ("conflict", "nicht gelistet")
    assert coverage(new)["list_pdf"] == "conflict"
    amendment = next(c for c in supplement["coverage"] if c["part"] == "official_amendment")
    assert amendment["status"] == "not_applicable"
    assert "kein solches Dokument" not in amendment["detail"]


def test_a_heading_that_ends_a_page_still_makes_its_section_the_position_s_own(
    tmp_path, env, capsys, monkeypatch
):
    july = [page[:] for page in JULY_COMMENTARY]
    july[1] = [*july[1][:-1], "2.7 Position 4700.00 Auftragstaxe", july[1][-1]]
    july[2] = [
        "Die Auftragstaxe sinkt, weil der Runde Tisch es empfiehlt.",
        "Diese Änderung tritt per 1. Juli 2026 in Kraft.",
        *july[2],
    ]
    env["manifest"] = build_repo(tmp_path / "foot", july_commentary=july)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'foot' / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]

    assert any(e["section"] == "2.7" and e["own_section"] for e in auftragstaxe["commentary"])
    assert {part: coverage(auftragstaxe)[part] for part in ("reason", "in_force")} == {
        "reason": "found",
        "in_force": "supported",
    }


def test_an_edition_outside_the_span_needs_no_commentary(tmp_path, env, capsys, monkeypatch):
    root = tmp_path / "later"
    env["manifest"] = build_repo(root)
    manifest = json.loads(env["manifest"].read_text(encoding="utf-8"))
    manifest["editions"].append(
        {
            "effective_date": "2027-01-01",
            "documents": [
                _document(
                    root,
                    "2027-01-01",
                    "full_list_xlsx",
                    "Liste 2027.xlsx",
                    workbook_with_4700_at(JUL, 15.0),
                )
            ],
        }
    )
    env["manifest"].write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    db = Database.from_url(f"sqlite:///{root / 'al.db'}")
    conn = db.connect()
    try:
        import_manifest(env["manifest"], conn, db)
    finally:
        conn.close()
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{root / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]

    assert auftragstaxe["changes"] == [
        {"field": "tax_points", "from_value": "21.6", "to_value": "16.6"}
    ]


FILLER = "und weitere Worte über die Analysenliste und ihre Tarife ohne eine Nummer"


def test_a_sentence_the_corpus_cut_at_words_is_attributed_as_a_whole(
    tmp_path, env, capsys, monkeypatch
):
    words = len(FILLER.split())
    lines = [FILLER] * (run_question.TOKEN_BUDGET // words + 1)  # the sentence exceeds the budget
    july = july_with(
        "Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP",
        *lines,
        "wie bei der Position 1368.00 beschlossen.",
    )  # section 2.5 below gives 4700.00 no pair of its own here
    july[1] = [line.replace("um 5 TP von 21.6 TP auf 16.6 TP", "um 5 TP") for line in july[1]]
    env["manifest"] = build_repo(tmp_path / "cut", july_commentary=july)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'cut' / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]

    commentary = next(c for c in auftragstaxe["checks"] if c["source"] == "commentary")
    assert commentary["status"] == "to_check"
    (excerpt,) = [e for e in auftragstaxe["commentary"] if e["shortened"]]  # quoted once, whole
    assert "4700.00" in excerpt["text"] and excerpt["page_verified"] is True


def test_a_pair_beyond_the_shown_excerpt_is_still_checked(tmp_path, env, capsys, monkeypatch):
    env["manifest"] = build_repo(
        tmp_path / "beyond",
        july_commentary=july_with(
            "Die Position 4700.00 bleibt Gegenstand der Beratung",
            *[FILLER] * 8,
            "und sinkt von 22.0 TP auf 15.0 TP.",
        ),
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'beyond' / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]

    commentary = next(c for c in auftragstaxe["checks"] if c["source"] == "commentary")
    assert commentary["status"] == "to_check"
    assert "«von 22.0 auf 15.0»" in commentary["detail"]
    assert any("von 22.0 TP auf 15.0 TP" in e["text"] for e in auftragstaxe["commentary"])


def test_tax_point_amounts_are_not_read_as_position_numbers(tmp_path, env, capsys, monkeypatch):
    env["manifest"] = build_repo(
        tmp_path / "amounts",
        july_commentary=july_with(
            "Die Position 1000.00 sinkt von 1076.50 TP auf 1070.00 TP.",
            "Ein anderer Tarif steigt von 1000.00 TP auf 1001.00 TP.",
        ),
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'amounts' / 'al.db'}")

    (unchanged,) = brief(env, capsys, "1000.00")["positions"]

    commentary = next(c for c in unchanged["checks"] if c["source"] == "commentary")
    assert (commentary["status"], commentary["stated"]) == ("to_check", "1076.50 -> 1070.00")
    assert not any("1001.00" in e["text"] for e in unchanged["commentary"])


def workbook_with(edition: str, code: int = 4700, *, designation: str | None = None) -> bytes:
    """A fixture workbook with one position's German designation changed."""
    book = openpyxl.load_workbook(FIXTURES / WORKBOOKS[edition])
    for row in book["Deutsch"].iter_rows():
        if len(row) > 3 and row[1].value == code and designation is not None:
            row[3].value = designation
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def build_plan(root: Path, plan: dict[str, list[tuple[str, str, bytes]]]) -> Path:
    """A repository from each edition's (kind, file name, bytes), imported whole; the manifest."""
    editions = [
        {
            "effective_date": edition,
            "documents": [_document(root, edition, k, name, data) for k, name, data in documents],
        }
        for edition, documents in plan.items()
    ]
    manifest = root / "data" / "manifests" / "bag-al.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(
        json.dumps(
            {"manifest_version": 1, "tariff_system": "EAL", "editions": editions},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    db = Database.from_url(f"sqlite:///{root / 'al.db'}")
    conn = db.connect()
    try:
        db.init_schema(conn)
        import_manifest(manifest, conn, db)
    finally:
        conn.close()
    return manifest


APRIL_TITLE = [
    "Bundesamt für Gesundheit BAG",
    "Kommentar zu den Änderungen des Anhangs 3 KLV vom",
    "3. März 2026 per 1. April 2026 (AS 2026 100 vom 20. März 2026)",
]


def test_every_edition_into_which_a_position_changed_needs_its_own_evidence(
    tmp_path, env, capsys, monkeypatch
):
    renamed = "Auftragstaxe (Labor)"  # April renames 4700, July lowers its TP
    april = [
        APRIL_TITLE,
        ["2.1 Position 1619.00 Procalcitonin", "Kein Wort dazu.", "Seite 2 von 2"],
    ]
    july = [
        JULY_COMMENTARY[0],
        [
            "2.6 Position 4700.00 Auftragstaxe",
            "Der Tarif der Position 4700.00 sinkt, weil der Runde Tisch es empfiehlt.",
            "Diese Änderung tritt per 1. Juli 2026 in Kraft.",
            "Seite 2 von 2",
        ],
    ]
    root = tmp_path / "renamed"
    env["manifest"] = build_plan(
        root,
        {
            JAN: [
                ("full_list_xlsx", "Liste.xlsx", (FIXTURES / WORKBOOKS[JAN]).read_bytes()),
                ("full_list_pdf", "Liste.pdf", make_pdf(LISTS[JAN])),
                ("commentary_pdf", "Kommentar.pdf", make_pdf(JANUARY_COMMENTARY)),
            ],
            APR: [
                ("full_list_xlsx", "Liste.xlsx", workbook_with(JAN, designation=renamed)),
                ("commentary_pdf", "Kommentar.pdf", make_pdf(april)),
            ],
            JUL: [
                ("full_list_xlsx", "Liste.xlsx", workbook_with(JUL, designation=renamed)),
                ("full_list_pdf", "Liste.pdf", make_pdf(LISTS[JUL])),
                ("commentary_pdf", "Kommentar.pdf", make_pdf(july)),
                ("amendment_pdf", "Änderungen.pdf", make_pdf(AMENDMENT)),
            ],
        },
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{root / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]

    assert {part: coverage(auftragstaxe)[part] for part in ("reason", "in_force")} == {
        "reason": "to_check",
        "in_force": "to_check",
    }
    assert all(
        APR in c["detail"] for c in auftragstaxe["coverage"] if c["part"] in ("reason", "in_force")
    )


def test_a_conflicting_edition_does_not_hide_another_edition_without_evidence(
    tmp_path, env, capsys, monkeypatch
):
    april = [
        APRIL_TITLE,
        [
            "2.1 Position 4700.00 Auftragstaxe",
            "Der Tarif der Position 4700.00 sinkt von 21.6 TP auf 19.0 TP.",
            "Diese Änderung tritt per 1. Mai 2026 in Kraft.",
            "Seite 2 von 2",
        ],
    ]
    root = tmp_path / "may"
    env["manifest"] = build_plan(
        root,
        {
            JAN: [
                ("full_list_xlsx", "Liste.xlsx", (FIXTURES / WORKBOOKS[JAN]).read_bytes()),
                ("full_list_pdf", "Liste.pdf", make_pdf(LISTS[JAN])),
                ("commentary_pdf", "Kommentar.pdf", make_pdf(JANUARY_COMMENTARY)),
            ],
            APR: [
                ("full_list_xlsx", "Liste.xlsx", workbook_with_4700_at(JAN, 19.0)),
                ("commentary_pdf", "Kommentar.pdf", make_pdf(april)),
            ],
            JUL: [
                ("full_list_xlsx", "Liste.xlsx", (FIXTURES / WORKBOOKS[JUL]).read_bytes()),
                ("full_list_pdf", "Liste.pdf", make_pdf(LISTS[JUL])),
                ("commentary_pdf", "Kommentar.pdf", make_pdf(JULY_COMMENTARY)),
            ],
        },
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{root / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]

    in_force = next(c for c in auftragstaxe["coverage"] if c["part"] == "in_force")
    assert in_force["status"] == "conflict"
    assert "1. Mai 2026" in in_force["detail"] and JUL in in_force["detail"]


def test_a_section_that_only_mentions_the_position_names_the_edition_left_open(env, capsys):
    auftragstaxe, _ = brief(env, capsys, "4700.00", "1368.00")["positions"]

    details = {c["part"]: c["detail"] for c in auftragstaxe["coverage"]}
    assert JUL in details["reason"] and JUL in details["in_force"]


def test_an_own_section_continued_without_the_number_still_gives_its_in_force_sentence(
    tmp_path, env, capsys, monkeypatch
):
    july = [page[:] for page in JULY_COMMENTARY]
    july[1] = [*july[1][:-1], "2.7 Position 4700.00 Auftragstaxe", july[1][-1]]
    july[2] = [
        "Der Tarif sinkt, weil der Runde Tisch es empfiehlt.",
        "Diese Änderung tritt per 1. Juli 2026 in Kraft.",
        "Seite 3 von 3",
    ]
    env["manifest"] = build_repo(tmp_path / "continued", july_commentary=july)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'continued' / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]

    assert any(e["section"] == "2.7" and e["own_section"] for e in auftragstaxe["in_force"])
    assert coverage(auftragstaxe)["in_force"] == "supported"


def test_a_list_pdf_missing_from_the_manifest_is_named_beside_a_conflict(
    tmp_path, env, capsys, monkeypatch
):
    env["manifest"] = build_repo(tmp_path / "nojuly", without=((JUL, "full_list_pdf"),))
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'nojuly' / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]

    listed = next(c for c in auftragstaxe["coverage"] if c["part"] == "list_pdf")
    assert listed["status"] == "open" and JUL in listed["detail"]

    lists = {**LISTS, JAN: [*LISTS[JAN][:-1], sheet("4700.00", "22.0")]}
    monkeypatch.setattr(sys.modules[__name__], "LISTS", lists)
    env["manifest"] = build_repo(tmp_path / "both", without=((JUL, "full_list_pdf"),))
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'both' / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]

    listed = next(c for c in auftragstaxe["coverage"] if c["part"] == "list_pdf")
    assert listed["status"] == "conflict"
    assert "22.0" in listed["detail"] and JUL in listed["detail"]


def test_a_title_date_that_disagrees_is_not_cited_as_support(tmp_path, env, capsys, monkeypatch):
    july = [page[:] for page in JULY_COMMENTARY]
    july[0] = [*july[0][:2], "9. Juni 2026 per 1. August 2026 (AS 2026 336 vom 24. Juni 2026)"]
    env["manifest"] = build_repo(tmp_path / "august", july_commentary=july)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'august' / 'al.db'}")
    # its intake recorded it effective on 1 July and 1 August, and its entry declares no title:
    # the holdout admits it under July by that record, and its own title names August only
    body = json.loads(env["manifest"].read_text(encoding="utf-8"))
    (entry,) = [
        d
        for e in body["editions"]
        if e["effective_date"] == JUL
        for d in e["documents"]
        if d["kind"] == "commentary_pdf"
    ]
    del entry["title"]
    env["manifest"].write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    record_intake(entry["sha256"], JUL, None, dates=(JUL, "2026-08-01"))

    (new,) = brief(env, capsys, "1779.00")["positions"]

    in_force = next(c for c in new["coverage"] if c["part"] == "in_force")
    assert in_force["status"] == "open"
    assert "1. August 2026" in in_force["detail"] and "und Titel" not in in_force["detail"]


def test_a_commentary_without_passages_still_gives_the_brief(tmp_path, env, capsys, monkeypatch):
    july = [JULY_COMMENTARY[0], ["Ein Text ohne nummerierte Überschrift.", "Seite 2 von 2"]]
    env["manifest"] = build_repo(tmp_path / "flat", july_commentary=july)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'flat' / 'al.db'}")

    out = brief(env, capsys, "4700.00")

    assert (out["retrieval"]["passages"], out["retrieval"]["complete"]) == ([], False)
    assert change_brief.main(select(env, "4700.00")) == 0


def july_without_the_auftragstaxe_pair() -> list[list[str]]:
    """The July commentary whose section 2.5 gives 4700.00 no TP pair of its own."""
    july = [page[:] for page in JULY_COMMENTARY]
    july[1] = [line.replace("um 5 TP von 21.6 TP auf 16.6 TP", "um 5 TP") for line in july[1]]
    return july


def with_lines(july: list[list[str]], page: int, at: int, *lines: str) -> list[list[str]]:
    pages = [p[:] for p in july]
    pages[page][at:at] = list(lines)
    return pages


def brief_of(tmp_path, env, capsys, monkeypatch, name, july, *positions, **options):  # noqa: PLR0913
    env["manifest"] = build_repo(tmp_path / name, july_commentary=july, **options)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / name / 'al.db'}")
    return brief(env, capsys, *positions)["positions"]


def commentary_check(position: dict) -> dict | None:
    return next((c for c in position["checks"] if c["source"] == "commentary"), None)


def test_a_sentence_running_over_a_page_break_or_a_heading_confirms_no_pair(
    tmp_path, env, capsys, monkeypatch
):
    base = july_without_the_auftragstaxe_pair()
    broken = with_lines(
        base, 1, len(base[1]) - 1, "Der Tarif der Position 4700.00 sinkt von 21.6 TP auf 16.6 TP,"
    )
    broken = with_lines(broken, 2, 0, "während für die Position 1368.00 eine andere Regel gilt.")
    (auftragstaxe,) = brief_of(tmp_path, env, capsys, monkeypatch, "break", broken, "4700.00")
    assert commentary_check(auftragstaxe)["status"] == "to_check"

    headed = with_lines(
        base, 2, 2, "2.7 Position 4700.00 von 21.6 TP auf 16.6 TP", "Ohne weitere Angaben."
    )
    (auftragstaxe,) = brief_of(tmp_path, env, capsys, monkeypatch, "heading", headed, "4700.00")
    check = commentary_check(auftragstaxe)  # only section 2.5's shared sentence, never the heading
    assert check["status"] == "to_check" and "2.7" not in (check["text"] or "")


def test_a_range_without_units_is_an_amount_not_a_position(tmp_path, env, capsys, monkeypatch):
    july = with_lines(
        july_without_the_auftragstaxe_pair(),
        1,
        6,
        "Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP, die Obergrenze wird von 2000.00 auf",
        "2001.00 gesenkt.",
        "Ein Wert steigt von 4700.00 auf 5000.00.",
    )
    (auftragstaxe,) = brief_of(tmp_path, env, capsys, monkeypatch, "range", july, "4700.00")

    (sentence,) = [e for e in auftragstaxe["commentary"] if "Obergrenze" in e["text"]]
    assert sentence["match"] == "number"
    assert not any("5000.00" in e["text"] for e in auftragstaxe["commentary"])


def three_editions(
    root: Path, *, april: list, april_list: list | None, renamed: str | None = None
) -> Path:
    """January, April and July; 1000 renamed in April (and July) when renamed is given."""
    april_xlsx = workbook_with_4700_at(JAN, 19.0)
    if renamed:
        book = openpyxl.load_workbook(io.BytesIO(april_xlsx))
        for row in book["Deutsch"].iter_rows():
            if len(row) > 3 and row[1].value == 1000:
                row[3].value = renamed
        out = io.BytesIO()
        book.save(out)
        april_xlsx = out.getvalue()
    april_docs = [
        ("full_list_xlsx", "Liste.xlsx", april_xlsx),
        ("commentary_pdf", "Kommentar.pdf", make_pdf(april)),
    ]
    if april_list is not None:
        april_docs.append(("full_list_pdf", "Liste.pdf", make_pdf(april_list)))
    july_xlsx = (
        workbook_with(JUL, 1000, designation=renamed)
        if renamed
        else (FIXTURES / WORKBOOKS[JUL]).read_bytes()
    )
    return build_plan(
        root,
        {
            JAN: [
                ("full_list_xlsx", "Liste.xlsx", (FIXTURES / WORKBOOKS[JAN]).read_bytes()),
                ("full_list_pdf", "Liste.pdf", make_pdf(LISTS[JAN])),
                ("commentary_pdf", "Kommentar.pdf", make_pdf(JANUARY_COMMENTARY)),
            ],
            APR: april_docs,
            JUL: [
                ("full_list_xlsx", "Liste.xlsx", july_xlsx),
                ("full_list_pdf", "Liste.pdf", make_pdf(LISTS[JUL])),
                ("commentary_pdf", "Kommentar.pdf", make_pdf(JULY_COMMENTARY)),
            ],
        },
    )


APRIL_PLAIN = [
    APRIL_TITLE,
    ["2.1 Position 1619.00 Procalcitonin", "Kein Wort dazu.", "Seite 2 von 2"],
]


def april_list(tax_points: str) -> list[list[str]]:
    return [
        ["Analysenliste", "Ausgabe vom 1. April 2026"],
        sheet("1000.00", "76.5"),
        sheet("1368.00", "59.4"),
        sheet("4700.00", tax_points),
    ]


def test_a_change_only_in_an_edition_between_falls_back_to_that_edition_s_date(
    tmp_path, env, capsys, monkeypatch
):
    root = tmp_path / "april-only"
    env["manifest"] = three_editions(
        root, april=APRIL_PLAIN, april_list=april_list("19.0"), renamed="Vitamin D (neu)"
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{root / 'al.db'}")

    (vitamin,) = brief(env, capsys, "1000.00")["positions"]

    in_force = next(c for c in vitamin["coverage"] if c["part"] == "in_force")
    assert in_force["status"] == "open"
    assert "1. April 2026" in in_force["detail"] and "1. Juli 2026" not in in_force["detail"]


def test_the_list_of_an_edition_between_is_checked_too(tmp_path, env, capsys, monkeypatch):
    root = tmp_path / "april-list"
    env["manifest"] = three_editions(root, april=APRIL_PLAIN, april_list=april_list("20.0"))
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{root / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]
    listed = next(c for c in auftragstaxe["coverage"] if c["part"] == "list_pdf")
    assert listed["status"] == "conflict" and APR in listed["detail"]

    root = tmp_path / "april-nolist"
    env["manifest"] = three_editions(root, april=APRIL_PLAIN, april_list=None)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{root / 'al.db'}")

    (auftragstaxe,) = brief(env, capsys, "4700.00")["positions"]
    listed = next(c for c in auftragstaxe["coverage"] if c["part"] == "list_pdf")
    assert listed["status"] == "open" and APR in listed["detail"]


def july_with_a_new_position_without_tax_points() -> bytes:
    """The July workbook with 1780 added and its TP cell left as BAG prints a cost-based tariff."""
    book = openpyxl.load_workbook(FIXTURES / WORKBOOKS[JUL])
    sheet_de = book["Deutsch"]
    template = next(r for r in sheet_de.iter_rows() if len(r) > 1 and r[1].value == 1779)
    sheet_de.append(
        ["A", 1780, "nach Aufwand", "Testanalyse nach Aufwand", *[c.value for c in template[4:]]]
    )
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def test_a_new_position_without_numeric_tax_points_still_expects_its_amendment_sheet(
    tmp_path, env, capsys, monkeypatch
):
    root = tmp_path / "cost"
    env["manifest"] = build_plan(
        root,
        {
            JAN: [
                ("full_list_xlsx", "Liste.xlsx", (FIXTURES / WORKBOOKS[JAN]).read_bytes()),
                ("full_list_pdf", "Liste.pdf", make_pdf(LISTS[JAN])),
                ("commentary_pdf", "Kommentar.pdf", make_pdf(JANUARY_COMMENTARY)),
            ],
            JUL: [
                ("full_list_xlsx", "Liste.xlsx", july_with_a_new_position_without_tax_points()),
                ("full_list_pdf", "Liste.pdf", make_pdf(LISTS[JUL])),
                ("commentary_pdf", "Kommentar.pdf", make_pdf(JULY_COMMENTARY)),
            ],
        },
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{root / 'al.db'}")

    (new,) = brief(env, capsys, "1780.00")["positions"]

    assert new["status"] == "added"
    amendment = next(c for c in new["coverage"] if c["part"] == "official_amendment")
    assert amendment["status"] == "open" and "fehlt im Manifest" in amendment["detail"]


def test_an_unreadable_amendment_sheet_of_an_unchanged_position_stays_open(
    tmp_path, env, capsys, monkeypatch
):
    monkeypatch.setattr(
        sys.modules[__name__], "AMENDMENT", [*AMENDMENT, sheet("1000.00", "76.5", "76.5", "1")]
    )
    (unchanged,) = brief_of(tmp_path, env, capsys, monkeypatch, "three", JULY_COMMENTARY, "1000.00")

    amendment = next(c for c in unchanged["coverage"] if c["part"] == "official_amendment")
    assert amendment["status"] == "open"


COMMENTARY_SHAPES = [
    # a sentence naming only 4700.00 whose pair equals the frozen step
    (("Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP.",), "21.6 -> 16.6"),
    # a sentence naming only 4700.00 whose pair differs from the frozen step
    (("Die Position 4700.00 sinkt von 22.0 TP auf 15.0 TP.",), "22.0 -> 15.0"),
    # a sentence naming two positions
    (("Die Positionen 4700.00 und 1000.00 sinken von 22.0 TP auf 15.0 TP.",), "22.0 -> 15.0"),
]


@pytest.mark.parametrize(("lines", "stated"), COMMENTARY_SHAPES)
def test_a_commentary_figure_is_quoted_to_check_and_never_decides(  # noqa: PLR0913
    tmp_path, env, capsys, monkeypatch, lines, stated
):
    july = with_lines(july_without_the_auftragstaxe_pair(), 1, 6, *lines)
    (auftragstaxe,) = brief_of(tmp_path, env, capsys, monkeypatch, "shape", july, "4700.00")

    check = commentary_check(auftragstaxe)
    assert (check["status"], check["stated"], check["expected"]) == (
        "to_check",
        stated,
        "21.6 -> 16.6",
    )
    assert coverage(auftragstaxe)["commentary_values"] == "to_check"
    official = [c["status"] for c in auftragstaxe["checks"] if c["source"] != "commentary"]
    assert official == ["confirmed", "confirmed", "confirmed"]


def test_a_commentary_figure_for_an_unchanged_value_is_shown_beside_the_step(
    tmp_path, env, capsys, monkeypatch
):
    july = with_lines(JULY_COMMENTARY, 1, 6, "Die Position 1000.00 sinkt von 76.5 TP auf 70.0 TP.")
    (unchanged,) = brief_of(tmp_path, env, capsys, monkeypatch, "still2", july, "1000.00")

    check = commentary_check(unchanged)
    assert (check["status"], check["stated"], check["expected"]) == (
        "to_check",
        "76.5 -> 70.0",
        "76.5 -> 76.5",
    )
    assert coverage(unchanged)["commentary_values"] == "to_check"


def test_a_commentary_figure_for_a_position_without_numeric_tax_points_is_shown(
    tmp_path, env, capsys, monkeypatch
):
    july = with_lines(
        JULY_COMMENTARY, 1, 6, "Die neue Position 1780.00 geht von 10.0 TP auf 12.0 TP."
    )
    root = tmp_path / "cost2"
    env["manifest"] = build_plan(
        root,
        {
            JAN: [
                ("full_list_xlsx", "Liste.xlsx", (FIXTURES / WORKBOOKS[JAN]).read_bytes()),
                ("full_list_pdf", "Liste.pdf", make_pdf(LISTS[JAN])),
                ("commentary_pdf", "Kommentar.pdf", make_pdf(JANUARY_COMMENTARY)),
            ],
            JUL: [
                ("full_list_xlsx", "Liste.xlsx", july_with_a_new_position_without_tax_points()),
                ("full_list_pdf", "Liste.pdf", make_pdf(LISTS[JUL])),
                ("commentary_pdf", "Kommentar.pdf", make_pdf(july)),
            ],
        },
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{root / 'al.db'}")

    (new,) = brief(env, capsys, "1780.00")["positions"]

    check = commentary_check(new)
    assert (check["status"], check["stated"]) == ("to_check", "10.0 -> 12.0")


def test_a_signed_number_in_a_sheet_s_tax_point_field_makes_it_unreadable(
    tmp_path, env, capsys, monkeypatch
):
    signed = [AMENDMENT[0], *AMENDMENT[1:-1], sheet("4700.00", "21.6", "16.6", "-0.1")]
    monkeypatch.setattr(sys.modules[__name__], "AMENDMENT", signed)
    (auftragstaxe,) = brief_of(
        tmp_path, env, capsys, monkeypatch, "signed", JULY_COMMENTARY, "4700.00"
    )

    amendment = next(c for c in auftragstaxe["checks"] if c["source"] == "official_amendment")
    assert amendment["status"] == "unreadable"
    assert coverage(auftragstaxe)["official_amendment"] == "open"



def medbg_workbooks(tmp_path: Path) -> dict[str, str]:
    """The text fixture workbooks with one MedBG reference corrected in July, as for 6107.35 on
    1 July 2026: 1762's Limitationen end "(MedBG, SR 11.11)." in January and "(MedBG, SR
    811.11)." in July."""
    out = {}
    for edition, reference in ((JAN, "SR 11.11)."), (JUL, "SR 811.11).")):
        book = openpyxl.load_workbook(FIXTURES / TEXT_WORKBOOKS[edition])
        for row in book["Deutsch"].iter_rows():
            if str(row[1].value) == "1762":
                row[8].value = f"{row[8].value} (Medizinalberufegesetz, MedBG, {reference}"
        (tmp_path / "books").mkdir(exist_ok=True)
        book.save(tmp_path / "books" / f"{edition}-medbg.xlsx")
        out[edition] = f"{edition}-medbg.xlsx"
    return out


JULY_WITH_CORRECTIONS = [
    *JULY_COMMENTARY[:-1],
    [
        *JULY_COMMENTARY[-1][:-1],
        "4.1 Diverse Änderungen",
        "In einigen Positionen fehlte die Ziffer 8 in den Verweisen auf das Bundesgesetz",
        "über die universitären Medizinalberufe (MedBG; SR 811.11).",
        "Die Änderungen treten per 1. Juli 2026 in Kraft.",
        JULY_COMMENTARY[-1][-1],
    ],
]


def test_a_sentence_carrying_the_exact_text_change_links_it_by_content_without_naming_it(
    tmp_path, env, capsys, monkeypatch
):
    # Erhan's decision of 2026-12-03: section 4.1 explains the MedBG correction of 6107.35 by
    # content; a passage without the position number may support this specific match
    workbooks = medbg_workbooks(tmp_path)
    monkeypatch.setattr(sys.modules[__name__], "FIXTURES", tmp_path / "books")
    env["manifest"] = build_repo(
        tmp_path / "medbg", workbooks=workbooks, july_commentary=JULY_WITH_CORRECTIONS
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'medbg' / 'al.db'}")

    (percoll,) = brief(env, capsys, "1762.00")["positions"]

    assert percoll["commentary"] == []  # no sentence names 1762.00
    [carried] = percoll["content"]
    assert carried["text"] == (
        "In einigen Positionen fehlte die Ziffer 8 in den Verweisen auf das Bundesgesetz über die "
        "universitären Medizinalberufe (MedBG; SR 811.11)."
    )
    assert (carried["section"], carried["page"], carried["match"]) == ("4.1", 3, "content")
    assert carried["matched"] == ["811.11"] and carried["page_verified"]
    reason = next(c for c in percoll["coverage"] if c["part"] == "reason")
    assert reason["status"] == "to_check"
    assert "über ihren Inhalt" in reason["detail"] and "811.11" in reason["detail"]
    in_force = [e["text"] for e in percoll["in_force"]]
    assert in_force == ["Die Änderungen treten per 1. Juli 2026 in Kraft."]
