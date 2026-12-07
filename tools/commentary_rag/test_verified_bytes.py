"""Offline regressions of "the bytes consumed are the bytes verified" (issue #103, Round 7).

The original-file routes (the file, a page's word boxes, a page's image, a workbook row) and the
edition import's footnote reader each read a document the manifest pins by its SHA-256. Each must
consume exactly the bytes whose SHA-256 it checked, never a file reopened by its path after the
check: a local file replaced between the check and the read, or replaced by bytes of the same size
and time that a cache keyed by path, size and time would take for the checked ones, is either not
read or read as the bytes it was before.

Each test replaces the synthetic file through a deterministic seam (right after the check returns,
or between two requests) with bytes that carry the sentinel, and looks at what the route or the
job let out. The synthetic split of test_holdout is in force; the replaced document belongs to a
permitted edition, so only the byte check stands between the request and the replacement.

    UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run \\
        --project services/ingestion --frozen --extra ai --extra dev --extra trace \\
        python -m pytest tools/commentary_rag/test_verified_bytes.py -q
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import edition_import
from test_analyst_import_api import Reader, wait_for_job
from test_change_brief import JUL
from test_corpus import make_pdf
from test_holdout import SENTINEL, workbook
import test_holdout
from test_section_reader import BODY, HEAD, NOTE, styled_pdf

# the shared fixtures (pytest finds them by these names)
fresh, mixed = test_holdout.fresh, test_holdout.mixed

MARK = f"{SENTINEL}BYTES"  # in the replacement only


def july(setup: SimpleNamespace, kind: str) -> tuple[dict, Path]:
    """July's document of ``kind``: its manifest entry and its local file."""
    entry = setup.documents[(JUL, kind)]
    return entry, setup.root / entry["path"]


def replaced_after_check(monkeypatch, target: Path, data: bytes) -> list[int]:
    """Replace ``target`` with ``data`` each time the API's byte check returns (the seam between
    the check and whatever reads the document after it). Returns the list of replacements."""
    done: list[int] = []
    check = analyst_api.DOCUMENTS.verified

    def then_replaced(*args, **kwargs):
        checked = check(*args, **kwargs)
        target.write_bytes(data)
        done.append(1)
        return checked

    monkeypatch.setattr(analyst_api.DOCUMENTS, "verified", then_replaced)
    return done


def other_pdf(*lines: str) -> bytes:
    """A one-page PDF whose every line carries MARK."""
    return make_pdf([[f"{line} {MARK}" for line in lines]])


# --------------------------------------------------------------------------- #
# 1. The original file
# --------------------------------------------------------------------------- #


def test_the_file_served_is_the_one_checked_even_if_replaced_right_after(
    mixed, monkeypatch
):
    entry, path = july(mixed, "commentary_pdf")
    original = path.read_bytes()
    done = replaced_after_check(monkeypatch, path, other_pdf("Ersatz"))
    answer = mixed.api.get(f"/api/v1/sources/{entry['sha256']}")
    assert done, "the seam never ran: the check was not reached"
    assert answer.status_code == 200, answer.text
    assert hashlib.sha256(answer.content).hexdigest() == entry["sha256"]
    assert answer.content == original and MARK.encode() not in answer.content
    assert answer.headers["x-content-sha256"] == entry["sha256"]


def same_size_and_time(path: Path, data: bytes) -> bytes:
    """``data`` cut or padded to the size of ``path`` and written there with its time kept:
    the bytes a cache keyed by path, size and modification time cannot tell apart."""
    stat = path.stat()
    size = stat.st_size
    replacement = (data + b"%" * size)[:size]
    path.write_bytes(replacement)
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    after = path.stat()
    assert (after.st_size, after.st_mtime_ns) == (size, stat.st_mtime_ns)
    return replacement


def test_a_replacement_of_the_same_size_and_time_is_refused_not_served(mixed):
    entry, path = july(mixed, "commentary_pdf")
    first = mixed.api.get(f"/api/v1/sources/{entry['sha256']}")
    assert first.status_code == 200, first.text  # checked once: a cache would hold it now
    same_size_and_time(path, other_pdf("Ersatz gleicher Grösse"))
    again = mixed.api.get(f"/api/v1/sources/{entry['sha256']}")
    assert MARK.encode() not in again.content
    assert again.status_code == 409, again.text
    assert again.json()["title"] == "Quelle weicht ab"


# --------------------------------------------------------------------------- #
# 2. A page's word boxes and image, a workbook's row
# --------------------------------------------------------------------------- #


def test_a_pages_word_boxes_come_from_the_bytes_checked(mixed, monkeypatch):
    entry, path = july(mixed, "commentary_pdf")
    url = f"/api/v1/sources/{entry['sha256']}/pages/1"
    before = mixed.api.get(url, params={"mode": "text", "find": [MARK]})
    assert before.status_code == 200, before.text
    assert before.json()["found"] is False  # the checked bytes do not hold the mark
    replaced_after_check(monkeypatch, path, other_pdf("Ersatzseite", "zweite Zeile"))
    after = mixed.api.get(url, params={"mode": "text", "find": [MARK]})
    assert after.status_code == 200, after.text
    assert {k: after.json()[k] for k in ("found", "pages", "width", "height")} == {
        k: before.json()[k] for k in ("found", "pages", "width", "height")
    }


def rendered(data: bytes, page: int) -> bytes:
    """``page`` of the PDF ``data`` rendered as the API renders it (pdftoppm, its resolution)."""
    return subprocess.run(
        [
            "pdftoppm", "-f", str(page), "-l", str(page), "-r", str(analyst_api._RENDER_DPI),
            "-png", "-singlefile", "-",
        ],
        input=data,
        capture_output=True,
        check=True,
        timeout=60,
    ).stdout  # fmt: skip


def test_a_pages_image_is_rendered_from_the_bytes_checked(mixed, monkeypatch):
    entry, path = july(mixed, "commentary_pdf")
    expected = rendered(path.read_bytes(), 1)
    replaced_after_check(monkeypatch, path, other_pdf("Ersatzbild"))
    image = mixed.api.get(f"/api/v1/sources/{entry['sha256']}/pages/1/image")
    assert image.status_code == 200, image.text
    assert image.content == expected, "the image shows other bytes than the ones checked"


def test_an_image_an_earlier_version_cached_from_the_path_is_not_served(mixed):
    entry, path = july(mixed, "commentary_pdf")
    expected = rendered(path.read_bytes(), 1)
    # what an earlier version cached under the checked SHA-256, rendered from other bytes
    stale = rendered(other_pdf("veraltet"), 1)
    folder = analyst_api.cache_dir()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{entry['sha256']}-1-{analyst_api._RENDER_DPI}.png").write_bytes(stale)
    image = mixed.api.get(f"/api/v1/sources/{entry['sha256']}/pages/1/image")
    assert image.status_code == 200, image.text
    assert image.content == expected != stale


def test_a_workbook_row_comes_from_the_bytes_checked(mixed, monkeypatch):
    entry, path = july(mixed, "full_list_xlsx")
    url = f"/api/v1/sources/{entry['sha256']}/cells"
    before = mixed.api.get(url, params={"position": "4700.00"})
    assert before.status_code == 200, before.text
    replaced_after_check(monkeypatch, path, workbook(JUL, 99.5, f"Auftragstaxe {MARK}"))
    after = mixed.api.get(url, params={"position": "4700.00"})
    assert after.status_code == 200, after.text
    assert MARK not in after.text
    assert after.json()["cells"] == before.json()["cells"]


# --------------------------------------------------------------------------- #
# 3. The import's footnotes
# --------------------------------------------------------------------------- #

# a commentary page with a footnote: its marker in section 2.5, the footnote set smaller at the
# page's foot (section_reader.footnotes reads it); July's own commentary has no footnote
WITH_FOOTNOTE = [
    [
        ("2.5 Position 1368.00 Neugeborenen-Screening", HEAD, 0),
        (f"Die Position 1368.00 wird angepasst |^1| {MARK}.", BODY, 0),
        (f"|^1| 1368.00 {MARK}", NOTE, 0),
        ("Seite 1 von 1", BODY, 0),
    ]
]


def test_the_imports_footnotes_come_from_the_bytes_it_checked(fresh, monkeypatch):
    entry, path = july(fresh, "commentary_pdf")
    prompts: list[str] = []

    class Recording(Reader):
        def __call__(self, prompt: str) -> tuple[str, dict]:
            prompts.append(prompt)
            return super().__call__(prompt)

    monkeypatch.setattr(analyst_api, "_reader", Recording)
    found = edition_import._commentary
    replacements: list[int] = []

    def then_replaced(manifest, edition):  # the reading step's first look at the commentary
        located = found(manifest, edition)
        if located is not None and located[1].sha256 == entry["sha256"]:
            path.write_bytes(styled_pdf(WITH_FOOTNOTE))
            replacements.append(1)
        return located

    monkeypatch.setattr(edition_import, "_commentary", then_replaced)
    started = fresh.api.post("/api/v1/imports", json={"edition": JUL})
    assert started.status_code == 202, started.text
    job = wait_for_job(fresh.api)
    assert replacements, (
        "the seam never ran: the reading step did not look for the commentary"
    )
    reading = next(s for s in job["steps"] if s["step"] == "reading")
    assert (reading.get("counts") or {}).get("footnotes", 0) == 0, (
        "the reading step parsed footnotes of bytes it never checked"
    )
    assert (job["status"], reading["status"]) == ("failed", "failed"), reading
    assert reading["error"] == {"code": "reading_failed", "exception": "SourceChanged"}
    assert MARK not in json.dumps(job) and not [p for p in prompts if MARK in p]
    with open(fresh.store, "rb") as handle:
        assert MARK.encode() not in handle.read()
