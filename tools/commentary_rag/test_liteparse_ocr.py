"""Offline tests for liteparse_ocr.py, the opt-in LiteParse / OCRia-nano-1 diagnostic.

liteparse is in no environment of this repository, so every test replaces it at the module's
import seam (``LiteParse``, ``ParseError``, ``models`` and the version lookup) with a stand-in
that records what the tool asked for, and replaces the asset pins and the platform with ones that
fit a two-file synthetic package. Nothing is downloaded and nothing is parsed: the PDF bytes are
synthetic and only their SHA-256 matters, the page text is made up. The stand-in parser can write
to file descriptor 2, the only place liteparse reports a page whose OCR failed.
"""

from __future__ import annotations

import argparse
import errno
import hashlib
import io
import json
import os
import platform
import signal
import subprocess
import sys
import unicodedata
from collections.abc import MutableMapping
from pathlib import Path
from types import SimpleNamespace

import pytest

if sys.platform != "win32":
    import resource

sys.path.insert(0, str(Path(__file__).resolve().parent))

import liteparse_ocr

PDF = b"%PDF-1.7\n% synthetic bytes: the stand-in parser never reads them\n"
EDITION = "2019-07-01"  # invented: no committed manifest lists it, and it lies before the seal
NANO = "ocria-nano"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# the synthetic package of package() below, pinned the way the tool pins ocria-nano 1.0.0
PINS = {
    "det.onnx": (8, sha(b"detector")),
    "runtime/libonnxruntime.dylib": (7, sha(b"runtime")),
}
HOST = (sys.platform, platform.machine())
# the variable names the tool refuses (but LITEPARSE_MODEL_DIR), cleared where a test needs a
# clean environment without the lib fixture
REFUSED_PREFIXES = ("DYLD_", "LD_", "PDFIUM_", "LITEPARSE_", "ORT_")
# The OCRia-nano path refuses any variable named DYLD_* or LD_*, and ORT_DYLIB_PATH, when present
# at all, even empty: the names known today and ones no list could foresee.
LOADER = [
    "ORT_DYLIB_PATH",
    "DYLD_LIBRARY_PATH",
    "DYLD_FALLBACK_LIBRARY_PATH",
    "DYLD_INSERT_LIBRARIES",
    "DYLD_FRAMEWORK_PATH",
    "DYLD_FALLBACK_FRAMEWORK_PATH",
    "LD_LIBRARY_PATH",
    "LD_PRELOAD",
    "DYLD_VERSIONED_LIBRARY_PATH",
    "DYLD_IMAGE_SUFFIX",
    "DYLD_NOT_NAMED_YET",
    "LD_AUDIT",
    "LD_NOT_NAMED_YET",
]


class FakeParseError(Exception):
    """Stands in for liteparse.ParseError."""


class FakeModels:
    """Stands in for liteparse.models: what is installed, and a pull that only records."""

    def __init__(self) -> None:
        self.installed: list[SimpleNamespace] = []
        self.pulled: list[str] = []
        self.credentials: list[tuple] = []
        self.seen_dirs: list[
            str | None
        ] = []  # LITEPARSE_MODEL_DIR when list() was asked
        self.pulled_into: list[str | None] = []  # LITEPARSE_MODEL_DIR when pull() ran
        self.on_pull: list = []  # what a pull installs (factories, given the model directory)

    def list(self) -> list[SimpleNamespace]:
        """The installed packages, as liteparse.models.list() returns them: a package moved into
        the model directory is listed there."""
        here = os.environ.get("LITEPARSE_MODEL_DIR")
        self.seen_dirs.append(here)
        listed = []
        for entry in self.installed:
            if here and (Path(here) / entry.name).is_dir():  # a package in the model directory
                entry = SimpleNamespace(**{**vars(entry), "path": str(Path(here) / entry.name)})
            listed.append(entry)
        return listed

    def pull(
        self, spec: str, *, from_dir: str | None = None, quiet: bool = False
    ) -> str:
        """Record the request and the Hugging Face credentials liteparse could have sent."""
        self.pulled.append(spec)
        self.pulled_into.append(os.environ.get("LITEPARSE_MODEL_DIR"))
        home = os.environ.get("HF_HOME")
        stored = sorted(os.listdir(home)) if home else None
        self.credentials.append((os.environ.get("HF_TOKEN"), home is not None, stored))
        here = Path(os.environ["LITEPARSE_MODEL_DIR"])
        self.installed.extend(make(here) for make in self.on_pull)
        return "/models/ocria-nano"


class Library:
    """One stand-in liteparse per test: its parser class, its models and what it reports."""

    def __init__(self) -> None:
        self.models = FakeModels()
        self.built: list = []
        self.report: dict = {}
        self.pages = [page(3)]
        self.total_pages = 4
        self.error: Exception | None = None
        self.native_stderr = b""  # what the native parse writes to file descriptor 2
        self.parse_dirs: list[str | None] = []  # LITEPARSE_MODEL_DIR when parse() ran
        self.parse_files: list = []  # the files in that folder when parse() ran
        self.parse_contents: list = []  # and their bytes, as parse() read them
        library = self

        class Parser:
            def __init__(self, **options) -> None:
                self.options = options
                self.parsed: list[bytes] = []
                library.built.append(self)

            def get_config(self) -> None:
                """As in liteparse 2.21.4: its native config lacks keep_clipped_text."""
                raise AttributeError(
                    "'builtins.PyLiteParseConfig' object has no attribute"
                    " 'keep_clipped_text'"
                )

            @property
            def _native(self) -> SimpleNamespace:
                """The native parser; its config holds the resolved values, unless overridden."""
                resolved = {
                    "ocr_enabled": self.options.get("ocr_enabled", True),
                    "ocr_backend": self.options.get("ocr_backend") or "tesseract",
                    "dpi": 150.0,
                    "table_model": None,
                    "ocr_failure_fatal": True,
                    "target_pages": self.options.get("target_pages"),
                }
                resolved.update(library.report)
                return SimpleNamespace(config=SimpleNamespace(**resolved))

            def parse(self, data: bytes) -> SimpleNamespace:
                """Return the test's pages, or raise the test's error."""
                self.parsed.append(data)
                here = os.environ.get("LITEPARSE_MODEL_DIR")
                library.parse_dirs.append(here)
                library.parse_files.append(
                    sorted(
                        p.relative_to(here).as_posix()
                        for p in Path(here).rglob("*")
                        if p.is_file()
                    )
                    if here and Path(here).is_dir()
                    else None
                )
                library.parse_contents.append(
                    {
                        p.relative_to(here).as_posix(): p.read_bytes()
                        for p in sorted(Path(here).rglob("*"))
                        if p.is_file()
                    }
                    if here and Path(here).is_dir()
                    else None
                )
                if library.native_stderr:
                    os.write(2, library.native_stderr)
                if library.error is not None:
                    raise library.error
                return SimpleNamespace(
                    pages=library.pages, total_pages=library.total_pages
                )

        self.parser = Parser


@pytest.fixture
def lib(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Library:
    library = Library()
    monkeypatch.setattr(liteparse_ocr, "LiteParse", library.parser)
    monkeypatch.setattr(liteparse_ocr, "ParseError", FakeParseError)
    monkeypatch.setattr(liteparse_ocr, "models", library.models)
    monkeypatch.setattr(liteparse_ocr, "liteparse_version", lambda: "2.21.4")
    monkeypatch.setattr(liteparse_ocr, "PACKAGE", PINS, raising=False)
    monkeypatch.setattr(liteparse_ocr, "PLATFORM", HOST, raising=False)
    inherited = [
        n
        for n in os.environ
        if n.startswith(("DYLD_", "LD_", "PDFIUM_", "LITEPARSE_", "ORT_"))
    ]
    for name in inherited:  # a runner's environment must not decide a test
        monkeypatch.delenv(name)
    # absolute, and where package() installs
    monkeypatch.setenv("LITEPARSE_MODEL_DIR", str(tmp_path / "models"))
    return library


def item(text: str, *, confidence: float | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        text=text,
        x=10.0,
        y=20.0,
        width=30.0,
        height=8.0,
        font_name="Synthetic-Bold",
        font_size=1.0,
        font_height=11.0,
        font_weight=700,
        confidence=confidence,
    )


def block(text: str | None, kind: str = "paragraph", **fields) -> SimpleNamespace:
    """A block with every field of liteparse 2.21.4's LayoutBlock; ``fields`` override."""
    shape = {
        "kind": kind,
        "text": text,
        "level": None,
        "bold": False,
        "italic": False,
        "ordered": None,
        "marker": None,
        "lines": None,
        "lang": None,
        "header": None,
        "rows": None,
        "id": None,
        "format": None,
        "bbox": SimpleNamespace(x=10.0, y=20.0, width=30.0, height=8.0),
        "text_item_indices": [0],
    }
    return SimpleNamespace(**{**shape, **fields})


def cell(text: str, x: float | None) -> SimpleNamespace:
    """A table cell; ``x=None`` is a padding cell without ink (no box, no text items)."""
    if x is None:
        return SimpleNamespace(text=text, bbox=None, text_item_indices=[])
    return SimpleNamespace(
        text=text,
        bbox=SimpleNamespace(x=x, y=40.0, width=20.0, height=6.0),
        text_item_indices=[1],
    )


def page(number: int, items=(), blocks=()) -> SimpleNamespace:
    return SimpleNamespace(
        page_num=number,
        page_label=None,
        width=595.32,
        height=841.92,
        text_items=list(items),
        blocks=list(blocks),
    )


def package(
    tmp_path: Path, *, complete: bool = True, base: Path | None = None
) -> SimpleNamespace:
    """An installed ocria-nano package with two synthetic files, as models.list() reports it;
    under ``base`` (default: the fixture's LITEPARSE_MODEL_DIR, tmp_path/models)."""
    folder = (base or tmp_path / "models") / NANO
    (folder / "runtime").mkdir(parents=True)
    (folder / "det.onnx").write_bytes(b"detector")
    (folder / "runtime" / "libonnxruntime.dylib").write_bytes(b"runtime")
    return SimpleNamespace(
        name=NANO, version="1.0.0", path=str(folder), size_bytes=15, complete=complete
    )


def a_pdf(tmp_path: Path) -> str:
    path = tmp_path / "synthetic.pdf"
    path.write_bytes(PDF)
    return str(path)


def edition_tree(tmp_path: Path, shape: str, digest: str) -> tuple[Path, Path]:
    """A checkout root holding one commentary PDF and a manifest in one of the two layouts."""
    root = tmp_path / "root"
    pdf = root / "data" / "raw" / "commentary.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(PDF)
    entry = {"path": "data/raw/commentary.pdf", "sha256": digest}
    if shape == "sources":
        data = {
            "kind": "commentary_sources",
            "sources": [{**entry, "effective_dates": [EDITION]}],
        }
    else:
        data = {
            "editions": [
                {
                    "effective_date": EDITION,
                    "documents": [
                        {
                            **entry,
                            "kind": "full_list_xlsx",
                            "path": "data/raw/list.xlsx",
                        },
                        {**entry, "kind": "commentary_pdf"},
                    ],
                }
            ]
        }
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    return root, manifest


def run(*argv: str) -> int:
    return liteparse_ocr.main(list(argv))


def nano(pdf: str, *extra: str) -> int:
    return run("parse", "--pdf", pdf, "--ocr-backend", NANO, *extra)


def test_the_backend_must_be_chosen_explicitly(lib, tmp_path, capsys) -> None:
    with pytest.raises(SystemExit) as stop:
        run("parse", "--pdf", a_pdf(tmp_path))
    assert stop.value.code == 2
    assert "--ocr-backend" in capsys.readouterr().err
    assert lib.built == []


def test_tesseract_is_not_one_of_the_choices(lib, tmp_path, capsys) -> None:
    with pytest.raises(SystemExit) as stop:
        run("parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "tesseract")
    assert stop.value.code == 2
    assert "invalid choice" in capsys.readouterr().err
    assert lib.built == []


@pytest.mark.parametrize(
    "source",
    [
        [],
        ["--pdf", "a.pdf", "--edition", EDITION],
        ["--pdf", "a.pdf", "--source-id", "first"],
        ["--edition", EDITION, "--source-id", "first"],
    ],
)
def test_the_input_is_one_pdf_or_one_edition(lib, source, capsys) -> None:
    with pytest.raises(SystemExit) as stop:
        run("parse", *source, "--ocr-backend", NANO)
    assert stop.value.code == 2
    assert lib.built == []


@pytest.mark.parametrize("text", ["0", "-1", "3,x", ""])
def test_pages_are_positive_page_numbers(text) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        liteparse_ocr.page_list(text)


def test_pages_come_out_sorted_and_once() -> None:
    assert liteparse_ocr.page_list("4, 3,4") == [3, 4]


def test_without_liteparse_both_commands_exit_2_and_name_the_ephemeral_run(
    monkeypatch, tmp_path, capsys
) -> None:
    real = liteparse_ocr.importlib.util.find_spec  # absent even where a liteparse is installed
    monkeypatch.setattr(
        liteparse_ocr.importlib.util,
        "find_spec",
        lambda name, *rest: None if name == "liteparse" else real(name, *rest),
    )
    for name in [n for n in os.environ if n.startswith(REFUSED_PREFIXES)]:
        monkeypatch.delenv(name)
    monkeypatch.setattr(liteparse_ocr, "LiteParse", None)
    monkeypatch.setattr(liteparse_ocr, "models", None)
    assert nano(a_pdf(tmp_path)) == 2
    assert run("pull") == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert err.count("uv run --no-project --with liteparse==2.21.4") == 2


def test_a_missing_model_refuses_without_a_fallback_or_a_download(
    lib, tmp_path, capsys
) -> None:
    assert nano(a_pdf(tmp_path)) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "ocria-nano is not installed" in err
    assert "liteparse_ocr.py pull" in err
    assert lib.built == []  # no parser at all, so no other OCR engine either
    assert lib.models.pulled == []  # and nothing was downloaded


def test_an_incomplete_model_package_is_refused(lib, tmp_path, capsys) -> None:
    lib.models.installed = [package(tmp_path, complete=False)]
    assert nano(a_pdf(tmp_path)) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "incomplete" in err
    assert lib.built == []
    assert lib.models.pulled == []


def test_the_nano_path_names_its_backend_and_fails_loudly(lib, tmp_path) -> None:
    lib.models.installed = [package(tmp_path)]
    lib.pages = [page(3), page(4)]
    assert nano(a_pdf(tmp_path), "--pages", "4,3") == 0
    options = lib.built[0].options
    assert options["ocr_enabled"] is True
    assert options["ocr_backend"] == NANO
    assert options["ocr_failure_fatal"] is True
    assert options["target_pages"] == "3,4"
    assert lib.built[0].parsed == [PDF]
    assert lib.models.pulled == []


def test_the_native_path_turns_ocr_off_and_keeps_the_model_package_out(
    lib, tmp_path, capsys
) -> None:
    lib.models.installed = [package(tmp_path)]  # installed, and still not used
    assert (
        run("parse", "--pdf", a_pdf(tmp_path), "--pages", "3", "--ocr-backend", "none")
        == 0
    )
    options = lib.built[0].options
    assert options["ocr_enabled"] is False
    # inert while OCR is off; it stops an installed ocria-nano from becoming the resolved backend
    assert options["ocr_backend"] == "tesseract"
    doc = json.loads(capsys.readouterr().out)
    assert doc["backend"] == "none"
    assert doc["model"] is None


def test_the_reported_backend_and_settings_come_from_the_parser(
    lib, tmp_path, capsys
) -> None:
    lib.models.installed = [package(tmp_path)]
    lib.report = {"dpi": 250.0, "table_model": "/synthetic/tablenet.bin"}
    assert nano(a_pdf(tmp_path), "--pages", "3") == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["requested_backend"] == NANO
    assert doc["backend"] == NANO
    assert doc["library_config"]["dpi"] == 250.0
    # liteparse reports only an explicit table model there, never the one ocria-nano brings
    assert doc["library_config"]["table_model_override"] == "/synthetic/tablenet.bin"
    assert "table_model" not in doc["library_config"]
    assert doc["liteparse_version"] == "2.21.4"


@pytest.mark.parametrize(
    ("requested", "reported"),
    [
        (NANO, {"ocr_backend": "tesseract"}),
        (NANO, {"ocr_enabled": False}),
        ("none", {"ocr_enabled": True}),
    ],
)
def test_a_backend_the_parser_does_not_confirm_is_refused_before_parsing(
    lib, tmp_path, capsys, requested, reported
) -> None:
    lib.models.installed = [package(tmp_path)]
    lib.report = reported
    assert run("parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", requested) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "no fallback" in err
    assert lib.built[0].parsed == []


def test_each_item_and_block_keeps_its_source_page(lib, tmp_path, capsys) -> None:
    lib.models.installed = [package(tmp_path)]
    lib.pages = [
        page(
            3,
            [item("Synthetic heading"), item("Position 1234.56", confidence=0.97)],
            [block("Synthetic heading", "heading")],
        ),
        page(4, [item("Synthetic body text")], [block("Synthetic body text")]),
    ]
    assert nano(a_pdf(tmp_path), "--pages", "3,4") == 0
    doc = json.loads(capsys.readouterr().out)
    pages = doc["pages"]
    assert [p["page"] for p in pages] == [3, 4]
    assert [(i["page"], i["text"]) for p in pages for i in p["text_items"]] == [
        (3, "Synthetic heading"),
        (3, "Position 1234.56"),
        (4, "Synthetic body text"),
    ]
    assert [(b["page"], b["kind"]) for p in pages for b in p["blocks"]] == [
        (3, "heading"),
        (4, "paragraph"),
    ]
    assert pages[0]["text_items"][0]["bbox"] == [10.0, 20.0, 40.0, 28.0]
    assert pages[0]["text_items"][1]["confidence"] == 0.97
    assert [p["ocr_items"] for p in pages] == [1, 0]


@pytest.mark.parametrize(("asked", "returned"), [("3", [1]), ("3,4", [3])])
def test_pages_the_request_did_not_name_or_get_are_refused(
    lib, tmp_path, capsys, asked, returned
) -> None:
    lib.models.installed = [package(tmp_path)]
    lib.pages = [page(n) for n in returned]
    assert nano(a_pdf(tmp_path), "--pages", asked) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "attributed" in err


@pytest.mark.parametrize(("returned", "code"), [([1, 2], 0), ([1], 1)])
def test_without_pages_every_page_of_the_document_must_come_back(
    lib, tmp_path, capsys, returned, code
) -> None:
    lib.models.installed = [package(tmp_path)]
    lib.total_pages = 2
    lib.pages = [page(n) for n in returned]
    assert nano(a_pdf(tmp_path)) == code
    assert "target_pages" not in lib.built[0].options
    out = capsys.readouterr().out
    assert (out == "") == bool(code)


@pytest.mark.parametrize("shape", ["sources", "editions"])
def test_an_edition_is_read_from_its_manifest_and_checked(
    lib, tmp_path, capsys, shape
) -> None:
    root, manifest = edition_tree(tmp_path, shape, sha(PDF))
    lib.models.installed = [package(tmp_path)]
    assert (
        run(
            "parse",
            "--edition",
            EDITION,
            "--manifest",
            str(manifest),
            "--root",
            str(root),
            "--pages",
            "3",
            "--ocr-backend",
            NANO,
        )
        == 0
    )
    doc = json.loads(capsys.readouterr().out)
    assert doc["source"] == {
        "path": "data/raw/commentary.pdf",
        "sha256": sha(PDF),
        "edition": EDITION,
        "source_id": None,
        "total_pages": 4,
    }
    assert lib.built[0].parsed == [PDF]  # the verified bytes, not a second read


def test_an_edition_whose_bytes_differ_from_the_manifest_is_refused(
    lib, tmp_path, capsys
) -> None:
    root, manifest = edition_tree(tmp_path, "sources", "0" * 64)
    lib.models.installed = [package(tmp_path)]
    assert (
        run(
            "parse",
            "--edition",
            EDITION,
            "--manifest",
            str(manifest),
            "--root",
            str(root),
            "--ocr-backend",
            NANO,
        )
        == 1
    )
    assert "SHA-256" in capsys.readouterr().err
    assert lib.built == []


def intake_record(tmp_path: Path, path: str, digest: str) -> Path:
    """A commentary_sources manifest with one record of the edition, as intake writes one."""
    manifest = tmp_path / "intake.json"
    record = {
        "source_id": "commentary-a",
        "path": path,
        "sha256": digest,
        "effective_dates": [EDITION],
    }
    manifest.write_text(
        json.dumps({"kind": "commentary_sources", "sources": [record]}),
        encoding="utf-8",
    )
    return manifest


@pytest.mark.parametrize("first", ["intake", "product"])
def test_one_pdf_that_two_manifests_name_for_an_edition_is_one_commentary(
    lib, tmp_path, capsys, first
) -> None:
    # a product manifest lists an edition's commentary, and the commentary's intake record names
    # the same file by the same SHA-256 for the same date: one PDF, whichever is read first
    root, product = edition_tree(tmp_path, "editions", sha(PDF))
    intake = intake_record(tmp_path, "data/raw/commentary.pdf", sha(PDF))
    manifests = [intake, product] if first == "intake" else [product, intake]
    lib.models.installed = [package(tmp_path)]
    assert (
        run(
            "parse",
            "--edition",
            EDITION,
            "--manifest",
            str(manifests[0]),
            "--manifest",
            str(manifests[1]),
            "--root",
            str(root),
            "--pages",
            "3",
            "--ocr-backend",
            NANO,
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["source"] == {
        "path": "data/raw/commentary.pdf",
        "sha256": sha(PDF),
        "edition": EDITION,
        "source_id": "commentary-a",  # the one ID the manifests give the PDF
        "total_pages": 4,
    }


@pytest.mark.parametrize(
    "path, digest",
    [("data/raw/other.pdf", sha(PDF)), ("data/raw/commentary.pdf", "1" * 64)],
    ids=["another file", "another SHA-256"],
)
def test_two_pdfs_for_one_edition_are_still_refused(
    lib, tmp_path, capsys, path, digest
) -> None:
    root, product = edition_tree(tmp_path, "editions", sha(PDF))
    intake = intake_record(tmp_path, path, digest)
    lib.models.installed = [package(tmp_path)]
    assert (
        run(
            "parse",
            "--edition",
            EDITION,
            "--manifest",
            str(intake),
            "--manifest",
            str(product),
            "--root",
            str(root),
            "--ocr-backend",
            NANO,
        )
        == 1
    )
    assert "2 commentary PDFs" in capsys.readouterr().err
    assert lib.built == []


@pytest.mark.parametrize("by", ["edition", "source ID"])
def test_two_records_of_one_manifest_are_refused_even_for_the_same_pdf(
    lib, tmp_path, capsys, by
) -> None:
    # one PDF named twice is one commentary only across manifests (a product manifest and the
    # intake record); two records of ONE manifest for the same edition, or under the same source
    # ID, are that manifest's own ambiguity, whatever file they name
    root, _ = edition_tree(tmp_path, "editions", sha(PDF))
    names = ("commentary-a", "commentary-b") if by == "edition" else ("commentary-a",) * 2
    records = [
        {
            "source_id": name,
            "path": "data/raw/commentary.pdf",
            "sha256": sha(PDF),
            "effective_dates": [EDITION],
        }
        for name in names
    ]
    manifest = tmp_path / "twice.json"
    manifest.write_text(
        json.dumps({"kind": "commentary_sources", "sources": records}), encoding="utf-8"
    )
    lib.models.installed = [package(tmp_path)]
    chosen = ["--edition", EDITION] if by == "edition" else ["--source-id", "commentary-a"]
    assert (
        run(
            "parse",
            *chosen,
            "--manifest",
            str(manifest),
            "--root",
            str(root),
            "--pages",
            "3",
            "--ocr-backend",
            NANO,
        )
        == 1
    )
    assert "2 commentary PDFs in twice.json, expected one" in capsys.readouterr().err
    assert lib.built == []


def test_the_model_identity_is_hashed_from_the_package_the_library_resolved(
    lib, tmp_path, capsys
) -> None:
    lib.models.installed = [package(tmp_path)]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 0
    model = json.loads(capsys.readouterr().out)["model"]
    assert (model["name"], model["version"], model["complete"]) == (NANO, "1.0.0", True)
    assert model["files"] == [
        {"file": "det.onnx", "bytes": 8, "sha256": sha(b"detector")},
        {"file": "runtime/libonnxruntime.dylib", "bytes": 7, "sha256": sha(b"runtime")},
    ]


def test_pull_is_the_one_command_that_downloads_and_it_pins_the_model_version(
    lib, tmp_path, capsys
) -> None:
    lib.models.on_pull = [lambda base: package(tmp_path, base=base)]  # what the pull installs
    assert run("pull") == 0
    assert lib.models.pulled == ["ocria-nano@1.0.0"]
    assert lib.built == []
    model = json.loads(capsys.readouterr().out)["model"]
    assert (model["name"], model["version"]) == (NANO, "1.0.0")


class WatchedEnvironment(MutableMapping):
    """os.environ as the tool sees it, counting each read of HF_TOKEN's value: ``in`` reads it too,
    as on os.environ, and a key that is gone reads nothing."""

    def __init__(self, real: MutableMapping) -> None:
        self.real = real
        self.token_reads = 0

    def __getitem__(self, key: str) -> str:
        value = self.real[key]
        if key == "HF_TOKEN":
            self.token_reads += 1
        return value

    def __setitem__(self, key: str, value: str) -> None:
        self.real[key] = value

    def __delitem__(self, key: str) -> None:
        del self.real[key]

    def __iter__(self) -> object:
        return iter(self.real)

    def __len__(self) -> int:
        return len(self.real)


# pull removes HF_TOKEN without reading its value and does not put it back (the variable is this
# process's own copy, which ends with it); HF_HOME names an empty directory during the pull and is
# put back afterwards.


def test_pull_drops_hf_token_without_reading_it_and_puts_back_only_hf_home(
    lib, tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("HF_TOKEN", "synthetic-token")
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf-home-with-a-stored-token"))
    watched = WatchedEnvironment(os.environ)
    monkeypatch.setattr(liteparse_ocr.os, "environ", watched)
    lib.models.on_pull = [lambda base: package(tmp_path, base=base)]
    assert run("pull") == 0
    assert watched.token_reads == 0  # its value was never read
    # during the pull: no token variable, and HF_HOME names an empty directory
    assert lib.models.credentials == [(None, True, [])]
    assert "HF_TOKEN" not in watched.real  # not put back
    assert watched.real["HF_HOME"] == str(tmp_path / "hf-home-with-a-stored-token")


def test_a_parse_error_is_refused_with_the_librarys_message(
    lib, tmp_path, capsys
) -> None:
    lib.models.installed = [package(tmp_path)]
    lib.error = FakeParseError("synthetic: ocria-nano models not found")
    assert nano(a_pdf(tmp_path)) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "synthetic: ocria-nano models not found" in err


# The model assets must match the pins before anything is parsed.


def test_the_pins_cover_the_sixteen_files_of_ocria_nano_1_0_0_on_macos_arm64() -> None:
    assert sorted(liteparse_ocr.PACKAGE) == [
        "LICENSE",
        "det.meta.json",
        "det.onnx",
        "manifest.json",
        "rec_cjk.charset.json",
        "rec_cjk.onnx",
        "rec_latin.charset.json",
        "rec_latin.onnx",
        "rec_rtl.charset.json",
        "rec_rtl.meta.json",
        "rec_rtl.onnx",
        "rec_world.charset.json",
        "rec_world.onnx",
        "router.onnx",
        "runtime/libonnxruntime.dylib",
        "tablenet.bin",
    ]
    assert liteparse_ocr.PACKAGE["runtime/libonnxruntime.dylib"] == (
        44830288,
        "2685dc296147c47b0dbd8e0615547b12fc0c445d158d1f374cbd0705d9626fdc",
    )
    assert liteparse_ocr.PLATFORM == ("darwin", "arm64")


def test_assets_that_match_their_pins_are_reported_as_matched(
    lib, tmp_path, capsys
) -> None:
    lib.models.installed = [package(tmp_path)]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 0
    model = json.loads(capsys.readouterr().out)["model"]
    assert model["assets_match_pins"] is True
    assert model["directory"] == str(tmp_path / "models")
    assert model["environment"] == {
        "refused_if_set": [
            "DYLD_*",
            "LD_*",
            "PDFIUM_*",
            "ORT_*",
            "LITEPARSE_* but LITEPARSE_MODEL_DIR",
        ],
        "set": [],
    }
    assert "loader_overrides" not in model  # what the loader chose is never claimed


@pytest.mark.parametrize("change", ["altered", "missing", "extra", "version"])
def test_an_asset_that_does_not_match_its_pin_is_refused_before_parsing(
    lib, tmp_path, capsys, change
) -> None:
    entry = package(tmp_path)
    folder = Path(entry.path)
    if change == "altered":
        (folder / "det.onnx").write_bytes(b"detectoR")  # same size, other bytes
    elif change == "missing":
        (folder / "runtime" / "libonnxruntime.dylib").unlink()
    elif change == "extra":
        (folder / "rec_extra.onnx").write_bytes(b"unpinned")
    else:
        entry.version = "1.0.1"
    lib.models.installed = [entry]
    assert nano(a_pdf(tmp_path)) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "pin" in err
    assert lib.built == []


def test_a_runtime_named_by_ort_dylib_path_is_refused(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    monkeypatch.setenv("ORT_DYLIB_PATH", str(tmp_path / "libonnxruntime.dylib"))
    lib.models.installed = [package(tmp_path)]
    assert nano(a_pdf(tmp_path)) == 1
    assert "ORT_DYLIB_PATH" in capsys.readouterr().err
    assert lib.built == []


def test_a_platform_without_verified_pins_is_refused(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    monkeypatch.setattr(
        liteparse_ocr, "this_platform", lambda: ("plan9", "mips"), raising=False
    )
    lib.models.installed = [package(tmp_path)]
    assert nano(a_pdf(tmp_path)) == 1
    assert "macOS arm64" in capsys.readouterr().err
    assert lib.built == []


# Tables, code and grids keep their content, each with its page.


def test_tables_code_and_grids_keep_their_cells_and_lines_with_their_page(
    lib, tmp_path, capsys
) -> None:
    lib.models.installed = [package(tmp_path)]
    table = block(
        None,
        "table",
        header=[cell("Code", 10.0), cell("Name", 30.0)],
        rows=[[cell("1234.56", 10.0), cell("", None)]],
    )
    code = block(
        None, "code", lines=["synthetic line one", "synthetic line two"], lang="text"
    )
    grid = block(None, "grid_fallback", lines=["a  b", "c  d"])
    entry = block("Synthetic item", "list_item", ordered=True, marker="1.", level=1)
    figure = block(None, "figure", id="7", format="png", text_item_indices=[])
    lib.pages = [
        page(3, [item("Code"), item("1234.56")], [table, code, grid, entry, figure])
    ]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 0
    blocks = json.loads(capsys.readouterr().out)["pages"][0]["blocks"]
    first = {
        "page": 3,
        "text": "Code",
        "bbox": [10.0, 40.0, 30.0, 46.0],
        "text_items": [1],
    }
    assert blocks[0]["header"][0] == first
    assert [c["text"] for c in blocks[0]["header"]] == ["Code", "Name"]
    assert blocks[0]["rows"] == [
        [
            {
                "page": 3,
                "text": "1234.56",
                "bbox": [10.0, 40.0, 30.0, 46.0],
                "text_items": [1],
            },
            {"page": 3, "text": "", "bbox": None, "text_items": []},
        ]
    ]
    assert (blocks[1]["lines"], blocks[1]["lang"]) == (
        ["synthetic line one", "synthetic line two"],
        "text",
    )
    assert blocks[2]["lines"] == ["a  b", "c  d"]
    assert (blocks[3]["ordered"], blocks[3]["marker"], blocks[3]["italic"]) == (
        True,
        "1.",
        False,
    )
    assert (blocks[4]["id"], blocks[4]["format"], blocks[4]["text_items"]) == (
        "7",
        "png",
        [],
    )
    assert {b["page"] for b in blocks} == {3}


# A manifest may select only a file inside --root, never a link.


@pytest.mark.parametrize(
    ("where", "reason"),
    [
        ("parent", "outside --root"),
        ("absolute", "outside --root"),
        ("link out", "symbolic link"),
        ("link in", "symbolic link"),
    ],
)
def test_a_manifest_path_that_leaves_the_checkout_or_is_a_link_is_refused(
    lib, tmp_path, capsys, where, reason
) -> None:
    root = tmp_path / "root"
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    outside = tmp_path / "private.pdf"
    outside.write_bytes(PDF)
    path = "data/raw/commentary.pdf"
    if where == "parent":
        path = "../private.pdf"
    elif where == "absolute":
        path = str(outside)
    elif where == "link out":
        (raw / "commentary.pdf").symlink_to(outside)
    else:
        (raw / "real.pdf").write_bytes(PDF)
        (raw / "commentary.pdf").symlink_to(raw / "real.pdf")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "kind": "commentary_sources",
                "sources": [
                    {"path": path, "sha256": sha(PDF), "effective_dates": [EDITION]}
                ],
            }
        ),
        encoding="utf-8",
    )
    lib.models.installed = [package(tmp_path)]
    assert (
        run(
            "parse",
            "--edition",
            EDITION,
            "--manifest",
            str(manifest),
            "--root",
            str(root),
            "--ocr-backend",
            NANO,
        )
        == 1
    )
    out, err = capsys.readouterr()
    assert out == ""
    assert reason in err
    assert lib.built == []


# An OCR failure that liteparse reports only on stderr fails the run.


def test_an_ocr_failure_reported_only_on_native_stderr_refuses_the_run(
    lib, tmp_path, capsys
) -> None:
    lib.models.installed = [package(tmp_path)]
    lib.pages = [page(3), page(4, [item("Synthetic text", confidence=0.9)])]
    lib.native_stderr = (
        b"[ocr] failed for page 3: synthetic engine error\n"
        b"[ocr] 1/2 page(s) failed OCR; continuing with partial results\n"
    )
    assert nano(a_pdf(tmp_path), "--pages", "3,4") == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert (
        "[ocr] failed for page 3: synthetic engine error" in err
    )  # passed on as written
    assert "no report" in err


def test_a_page_without_ocr_text_and_without_a_failure_is_reported(
    lib, tmp_path, capsys
) -> None:
    lib.models.installed = [package(tmp_path)]
    lib.pages = [page(1), page(2, [item("Synthetic text", confidence=0.9)])]
    lib.total_pages = 2
    lib.native_stderr = b"[liteparse] ocr: 10.5ms\n"  # a log line, not a failure
    assert nano(a_pdf(tmp_path), "--pages", "1,2") == 0
    out, err = capsys.readouterr()
    assert [p["ocr_items"] for p in json.loads(out)["pages"]] == [0, 1]
    assert "[liteparse] ocr: 10.5ms" in err


# An unreadable or malformed manifest is an input refusal naming it.


@pytest.mark.parametrize(
    "content", [None, "{not json", '{"sources": [{"path": 1}]}', "[]"]
)
def test_an_unreadable_or_malformed_manifest_is_refused_by_name(
    lib, tmp_path, capsys, content
) -> None:
    manifest = tmp_path / "broken-manifest.json"
    if content is not None:
        manifest.write_text(content, encoding="utf-8")
    assert (
        run(
            "parse",
            "--edition",
            EDITION,
            "--manifest",
            str(manifest),
            "--root",
            str(tmp_path),
            "--ocr-backend",
            NANO,
        )
        == 1
    )
    out, err = capsys.readouterr()
    assert out == ""
    assert "broken-manifest.json" in err
    assert lib.built == []


# A manifest without either section, or with a path no file system can
# take, is refused by name.


def test_a_manifest_without_a_sources_or_editions_section_is_refused_by_name(
    lib, tmp_path, capsys
) -> None:
    root, manifest = edition_tree(tmp_path, "sources", sha(PDF))
    sectionless = tmp_path / "sectionless-manifest.json"
    sectionless.write_text("{}", encoding="utf-8")
    lib.models.installed = [package(tmp_path)]
    assert (
        run(
            "parse",
            "--edition",
            EDITION,
            "--manifest",
            str(manifest),
            "--manifest",
            str(sectionless),
            "--root",
            str(root),
            "--pages",
            "3",
            "--ocr-backend",
            NANO,
        )
        == 1
    )
    out, err = capsys.readouterr()
    assert out == ""
    assert "sectionless-manifest.json" in err
    assert lib.built == []


def test_a_manifest_path_with_an_embedded_nul_is_refused_by_name(
    lib, tmp_path, capsys
) -> None:
    root = tmp_path / "root"
    root.mkdir()
    manifest = tmp_path / "nul-manifest.json"
    source = {
        "path": "data/raw/com\x00mentary.pdf",
        "sha256": sha(PDF),
        "effective_dates": [EDITION],
    }
    manifest.write_text(
        json.dumps({"kind": "commentary_sources", "sources": [source]}),
        encoding="utf-8",
    )
    lib.models.installed = [package(tmp_path)]
    assert (
        run(
            "parse",
            "--edition",
            EDITION,
            "--manifest",
            str(manifest),
            "--root",
            str(root),
            "--ocr-backend",
            NANO,
        )
        == 1
    )
    out, err = capsys.readouterr()
    assert out == ""
    assert "nul-manifest.json" in err
    assert lib.built == []


# There is no output option; the report goes to stdout only.


def test_out_is_no_longer_an_option(lib, tmp_path, capsys) -> None:
    lib.models.installed = [package(tmp_path)]
    with pytest.raises(SystemExit) as stop:
        nano(a_pdf(tmp_path), "--pages", "3", "--out", str(tmp_path / "report.json"))
    assert stop.value.code == 2
    assert "--out" in capsys.readouterr().err
    assert not (tmp_path / "report.json").exists()
    assert lib.built == []


# Any DYLD_* or LD_* variable, or ORT_DYLIB_PATH, set even empty, is refused.


@pytest.mark.parametrize(
    "override", [(name, value) for name in LOADER for value in ("", "/elsewhere")]
)
def test_a_runtime_or_loader_variable_is_refused_by_its_prefix_even_when_empty(
    lib, tmp_path, capsys, monkeypatch, override
) -> None:
    name, value = override
    monkeypatch.setenv(name, value)
    lib.models.installed = [package(tmp_path)]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 1
    assert name in capsys.readouterr().err
    assert lib.built == []


# One absolute model directory, resolved first, used by the checks and liteparse.


@pytest.mark.parametrize("value", ["", "models", "./models"])
def test_an_empty_or_relative_model_directory_is_refused_before_liteparse_is_asked(
    lib, tmp_path, capsys, monkeypatch, value
) -> None:
    monkeypatch.setenv("LITEPARSE_MODEL_DIR", value)
    monkeypatch.chdir(tmp_path)  # a relative folder would find the package here
    lib.models.installed = [package(tmp_path)]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 1
    err = capsys.readouterr().err
    assert "LITEPARSE_MODEL_DIR" in err
    assert "absolute" in err
    assert lib.models.seen_dirs == []
    assert lib.built == []


def test_without_a_model_dir_the_default_under_home_is_used_and_handed_to_liteparse(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    home = tmp_path / "home"
    default = home / ".cache" / "liteparse" / "models"
    monkeypatch.delenv("LITEPARSE_MODEL_DIR")
    monkeypatch.setenv("HOME", str(home))
    lib.models.installed = [package(tmp_path, base=default)]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 0
    assert json.loads(capsys.readouterr().out)["model"]["directory"] == str(default)
    # liteparse listed and parsed with one folder set: the private copy made from this one
    assert lib.models.seen_dirs == lib.parse_dirs
    assert lib.parse_dirs[0] != str(default)
    assert lib.parse_files == [[f"{NANO}/det.onnx", f"{NANO}/runtime/libonnxruntime.dylib"]]


def test_without_a_model_dir_or_home_the_ocr_path_is_refused(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    monkeypatch.delenv("LITEPARSE_MODEL_DIR")
    monkeypatch.delenv("HOME", raising=False)
    lib.models.installed = [package(tmp_path)]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 1
    assert "HOME" in capsys.readouterr().err
    assert lib.built == []


def test_a_package_liteparse_lists_outside_the_resolved_directory_is_refused(
    lib, tmp_path, capsys
) -> None:
    lib.models.installed = [package(tmp_path, base=tmp_path / "elsewhere")]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 1
    assert "elsewhere" in capsys.readouterr().err
    assert lib.built == []


def test_the_native_path_needs_no_model_directory_or_package(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    monkeypatch.delenv("LITEPARSE_MODEL_DIR")
    monkeypatch.delenv("HOME", raising=False)
    assert (
        run("parse", "--pdf", a_pdf(tmp_path), "--pages", "3", "--ocr-backend", "none")
        == 0
    )
    assert json.loads(capsys.readouterr().out)["model"] is None
    assert lib.models.seen_dirs == []


def test_the_missing_model_message_names_the_absolute_directory_and_suggests_pull(
    lib, tmp_path, capsys
) -> None:
    assert nano(a_pdf(tmp_path)) == 1
    err = capsys.readouterr().err
    assert str(tmp_path / "models") in err
    assert "liteparse_ocr.py pull" in err


def test_an_unsupported_platform_is_refused_before_a_missing_model_is_mentioned(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    monkeypatch.setattr(
        liteparse_ocr, "this_platform", lambda: ("plan9", "mips"), raising=False
    )
    assert nano(a_pdf(tmp_path)) == 1  # and no model is installed either
    err = capsys.readouterr().err
    assert "macOS arm64" in err
    assert "pull" not in err


# pull refuses before downloading what it could not verify, then checks the pins.


@pytest.mark.parametrize(
    "hazard",
    [
        "platform",
        "loader variable",
        "engine variable",
        "empty model directory",
        "relative model directory",
        "no home",
    ],
)
def test_pull_refuses_before_downloading_what_it_could_not_verify(
    lib, tmp_path, capsys, monkeypatch, hazard
) -> None:
    if hazard == "platform":
        monkeypatch.setattr(
            liteparse_ocr, "this_platform", lambda: ("plan9", "mips"), raising=False
        )
    elif hazard == "loader variable":
        monkeypatch.setenv("DYLD_VERSIONED_LIBRARY_PATH", "")
    elif hazard == "engine variable":
        monkeypatch.setenv("PDFIUM_LIB_PATH", "")
    elif hazard == "empty model directory":
        monkeypatch.setenv("LITEPARSE_MODEL_DIR", "")
    elif hazard == "relative model directory":
        monkeypatch.setenv("LITEPARSE_MODEL_DIR", "models")
    else:
        monkeypatch.delenv("LITEPARSE_MODEL_DIR")
        monkeypatch.delenv("HOME", raising=False)
    lib.models.installed = [package(tmp_path)]
    assert run("pull") == 1
    assert lib.models.pulled == []  # nothing downloaded, no cache replaced
    assert capsys.readouterr().out == ""


def test_pull_installs_into_the_one_absolute_model_directory(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    home = tmp_path / "home"
    default = home / ".cache" / "liteparse" / "models"
    monkeypatch.delenv("LITEPARSE_MODEL_DIR")
    monkeypatch.setenv("HOME", str(home))
    lib.models.on_pull = [lambda base: package(tmp_path, base=base)]
    assert run("pull") == 0
    assert Path(lib.models.pulled_into[0]).parent == default  # staged inside it, then moved
    assert (default / NANO).is_dir()
    assert json.loads(capsys.readouterr().out)["model"]["directory"] == str(default)


def test_pull_checks_the_pins_after_the_download(lib, tmp_path, capsys) -> None:
    def altered(base: Path) -> SimpleNamespace:
        entry = package(tmp_path, base=base)
        (Path(entry.path) / "det.onnx").write_bytes(b"detectoR")  # same size, other bytes
        return entry

    lib.models.on_pull = [altered]
    assert run("pull") == 1
    assert lib.models.pulled == ["ocria-nano@1.0.0"]  # downloaded, then refused
    out, err = capsys.readouterr()
    assert out == ""
    assert "det.onnx" in err


# A manifest section that is not a list is refused by name.


@pytest.mark.parametrize(
    "bad",
    [
        '{"sources": {}}',
        '{"editions": {}}',
        '{"editions": [{"effective_date": "2031-07-01", "documents": {}}]}',
    ],
)
def test_a_manifest_section_that_is_not_a_list_is_refused_by_name(
    lib, tmp_path, capsys, bad
) -> None:
    root, manifest = edition_tree(tmp_path, "sources", sha(PDF))
    unlisted = tmp_path / "unlisted-manifest.json"
    unlisted.write_text(bad, encoding="utf-8")
    lib.models.installed = [package(tmp_path)]
    assert (
        run(
            "parse",
            "--edition",
            EDITION,
            "--manifest",
            str(manifest),
            "--manifest",
            str(unlisted),
            "--root",
            str(root),
            "--pages",
            "3",
            "--ocr-backend",
            NANO,
        )
        == 1
    )
    out, err = capsys.readouterr()
    assert out == ""
    assert "unlisted-manifest.json" in err
    assert lib.built == []


# A manifest with both sections has both validated, so a valid sources
# section cannot hide a malformed editions section; sources keeps its precedence.

SOURCE = {
    "path": "data/raw/commentary.pdf",
    "sha256": sha(PDF),
    "effective_dates": [EDITION],
}


def parse_edition(root: Path, *manifests: Path) -> int:
    argv = ["parse", "--edition", EDITION]
    for manifest in manifests:
        argv += ["--manifest", str(manifest)]
    return run(*argv, "--root", str(root), "--pages", "3", "--ocr-backend", NANO)


@pytest.mark.parametrize(
    ("sources", "editions"),
    [
        ([], {}),  # the edition comes from the other manifest
        ([SOURCE], {}),
        ([SOURCE], [{"effective_date": EDITION}]),
        (
            [SOURCE],
            [
                {
                    "effective_date": EDITION,
                    "documents": [
                        {"kind": "commentary_pdf", "path": 1, "sha256": sha(PDF)}
                    ],
                }
            ],
        ),
        (
            [SOURCE],
            [
                {
                    "effective_date": EDITION,
                    "documents": [
                        {
                            "kind": "commentary_pdf",
                            "path": "data/raw/com\x00mentary.pdf",
                            "sha256": sha(PDF),
                        }
                    ],
                }
            ],
        ),
    ],
    ids=["empty-sources", "editions-not-a-list", "edition-without-documents",
         "path-not-a-string", "path-with-nul"],
)
def test_a_valid_sources_section_does_not_hide_malformed_editions(
    lib, tmp_path, capsys, sources, editions
) -> None:
    root, other = edition_tree(tmp_path, "sources", sha(PDF))
    mixed = tmp_path / "mixed-manifest.json"
    mixed.write_text(
        json.dumps({"kind": "commentary_sources", "sources": sources, "editions": editions}),
        encoding="utf-8",
    )
    lib.models.installed = [package(tmp_path)]
    manifests = (other, mixed) if not sources else (mixed,)
    assert parse_edition(root, *manifests) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "mixed-manifest.json" in err
    assert "editions" in err
    assert lib.built == []


def test_with_both_sections_valid_the_pdf_still_comes_from_sources(
    lib, tmp_path, capsys
) -> None:
    """Characterization, true before and after the round-4 fix: sources keeps its precedence,
    and an editions document of another kind is not checked."""
    root, _ = edition_tree(tmp_path, "sources", sha(PDF))
    other = root / "data" / "raw" / "other.pdf"
    other.write_bytes(b"%PDF-1.7 another file")
    mixed = tmp_path / "mixed-manifest.json"
    editions = [
        {
            "effective_date": EDITION,
            "documents": [
                {"kind": "full_list_xlsx"},
                {
                    "kind": "commentary_pdf",
                    "path": "data/raw/other.pdf",
                    "sha256": sha(other.read_bytes()),
                },
            ],
        }
    ]
    mixed.write_text(
        json.dumps({"sources": [SOURCE], "editions": editions}), encoding="utf-8"
    )
    lib.models.installed = [package(tmp_path)]
    assert parse_edition(root, mixed) == 0
    assert json.loads(capsys.readouterr().out)["source"]["path"] == SOURCE["path"]
    assert lib.built[0].parsed == [PDF]


# The report does not depend on the stdout encoding. Checked at the command
# line: the script runs in a child process, its stdout redirected into a file, against a
# stand-in liteparse package on PYTHONPATH (with its distribution metadata, which the version
# lookup reads).

SCRIPT = Path(__file__).resolve().parent / "liteparse_ocr.py"
STAND_IN = '''
import sys
from types import SimpleNamespace

print("stdout encoding:", sys.stdout.encoding, file=sys.stderr)


class ParseError(Exception):
    pass


class _Models:
    def list(self):
        return []

    def pull(self, spec, **options):
        raise RuntimeError("the stand-in downloads nothing")


models = _Models()


class LiteParse:
    def __init__(self, **options):
        config = SimpleNamespace(
            ocr_enabled=options["ocr_enabled"],
            ocr_backend=options["ocr_backend"],
            dpi=150.0,
            table_model=None,
            ocr_failure_fatal=True,
            target_pages=options.get("target_pages"),
        )
        self._native = SimpleNamespace(config=config)

    def parse(self, data):
        item = SimpleNamespace(
            text=TEXT, x=10.0, y=20.0, width=30.0, height=8.0, font_name="Synthetic",
            font_size=1.0, font_height=11.0, font_weight=400, confidence=None,
        )
        page = SimpleNamespace(
            page_num=1, page_label=None, width=595.32, height=841.92,
            text_items=[item], blocks=[],
        )
        return SimpleNamespace(pages=[page], total_pages=1)
'''
GERMAN = "Zuschlag für Überzeit, Größe"  # in Windows-1252, not in ASCII


def command_line(  # noqa: PLR0913 - one keyword per switch of the command line
    tmp_path: Path,
    text: str,
    encoding: str,
    *argv: str,
    closed: tuple[int, ...] = (),
    failing_stdout: str | None = None,
    unbuffered: str | None = None,
    stand_in: str = "",
    before: Path | None = None,
    default_bytecode: bool = False,
) -> tuple[subprocess.CompletedProcess, bytes]:
    """Run the script as a command with stdout redirected into a file, and the descriptors in
    closed closed before it starts; return the process and the file's bytes. failing_stdout makes
    the report's write fail: "size-limit" caps any file the command writes at 300 bytes (as a full
    disk would), "closed-pipe" sends stdout into a pipe whose reader is gone instead of the file.
    unbuffered gives the command an unbuffered stdout, by "-u" or by "PYTHONUNBUFFERED=1";
    stand_in is code added at the end of the stand-in liteparse; before is a folder put ahead of
    the stand-in's on PYTHONPATH; default_bytecode leaves PYTHONDONTWRITEBYTECODE unset, so that
    Python's own default (write bytecode) holds."""

    def prepare() -> None:
        for fd in closed:
            os.close(fd)
        if failing_stdout == "size-limit":
            resource.setrlimit(resource.RLIMIT_FSIZE, (300, 300))

    site = tmp_path / "site"
    (site / "liteparse").mkdir(parents=True)
    (site / "liteparse" / "__init__.py").write_text(
        f"TEXT = {text!r}\n" + STAND_IN + stand_in, encoding="utf-8"
    )
    (site / "liteparse-2.21.4.dist-info").mkdir()
    (site / "liteparse-2.21.4.dist-info" / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: liteparse\nVersion: 2.21.4\n", encoding="utf-8"
    )
    checked = ("PYTHON", "DYLD_", "LD_", "PDFIUM_", "LITEPARSE_", "ORT_")  # the tool refuses all but
    env = {k: v for k, v in os.environ.items() if not k.startswith(checked)}  # PYTHON*
    search = [str(site)] if before is None else [str(before), str(site)]
    env.update(PYTHONPATH=os.pathsep.join(search), PYTHONIOENCODING=encoding)
    if not default_bytecode:
        env["PYTHONDONTWRITEBYTECODE"] = "1"
    if unbuffered == "PYTHONUNBUFFERED=1":
        env["PYTHONUNBUFFERED"] = "1"
    python = [sys.executable, "-u"] if unbuffered == "-u" else [sys.executable]
    report = tmp_path / "report.json"
    with report.open("wb") as sink:
        reader, writer = os.pipe() if failing_stdout == "closed-pipe" else (None, None)
        if reader is not None:
            os.close(reader)
        done = subprocess.run(
            [*python, str(SCRIPT), *argv],
            stdin=subprocess.DEVNULL,
            stdout=sink if writer is None else writer,
            stderr=subprocess.PIPE,
            env=env,
            timeout=120,
            check=False,
            preexec_fn=prepare if closed or failing_stdout == "size-limit" else None,
        )
        if writer is not None:
            os.close(writer)
    return done, report.read_bytes()


@pytest.mark.parametrize(
    ("encoding", "text"),
    [("ascii", GERMAN), ("cp1252", GERMAN), ("utf-16", GERMAN), ("ascii", "Zuschlag")],
    ids=["ascii", "cp1252", "utf-16", "ascii-text-control"],
)
def test_the_report_reads_as_utf8_json_whatever_the_stdout_encoding(
    tmp_path, encoding, text
) -> None:
    done, raw = command_line(
        tmp_path, text, encoding, "parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none"
    )
    err = done.stderr.decode(encoding, "replace")  # stderr follows the same setting
    assert f"stdout encoding: {encoding}" in err  # the setting reached the child
    assert done.returncode == 0, err
    report = json.loads(raw.decode("utf-8"))
    assert report["pages"][0]["text_items"][0]["text"] == text


def test_a_refusal_under_an_ascii_stdout_still_exits_1_with_nothing_on_stdout(
    tmp_path,
) -> None:
    missing = tmp_path / "fehlt-ü.pdf"
    done, raw = command_line(
        tmp_path, GERMAN, "ascii", "parse", "--pdf", str(missing), "--ocr-backend", "none"
    )
    assert done.returncode == 1
    assert raw == b""
    assert "liteparse_ocr refused:" in done.stderr.decode("utf-8", "replace")


def test_a_manifest_nested_past_the_json_parser_is_refused_by_name(
    lib, tmp_path, capsys
) -> None:
    """A manifest too deeply nested for the JSON parser cannot be read: refused by name."""
    root, _ = edition_tree(tmp_path, "sources", sha(PDF))
    deep = tmp_path / "deep-manifest.json"
    deep.write_text("[" * 200_000 + "]" * 200_000, encoding="utf-8")
    lib.models.installed = [package(tmp_path)]
    assert parse_edition(root, deep) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "deep-manifest.json" in err
    assert lib.built == []


# Two pinned commentaries share an effective date (2023-01-01 in
# bag-al-commentaries-2021-2023.json), so --source-id selects one by its manifest source_id.

OTHER = b"%PDF-1.7\n% a second synthetic commentary of the same date\n"


def same_date_tree(tmp_path: Path, second_id: str = "second") -> tuple[Path, Path]:
    """A checkout root with two commentary PDFs effective on EDITION, listed as two sources."""
    root = tmp_path / "root"
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    (raw / "first.pdf").write_bytes(PDF)
    (raw / "second.pdf").write_bytes(OTHER)
    sources = [
        {
            "source_id": "first",
            "path": "data/raw/first.pdf",
            "sha256": sha(PDF),
            "effective_dates": [EDITION],
        },
        {
            "source_id": second_id,
            "path": "data/raw/second.pdf",
            "sha256": sha(OTHER),
            "effective_dates": [EDITION],
        },
    ]
    manifest = tmp_path / "same-date-manifest.json"
    manifest.write_text(
        json.dumps({"kind": "commentary_sources", "sources": sources}), encoding="utf-8"
    )
    return root, manifest


def parse_selected(root: Path, manifest: Path, *selector: str) -> int:
    argv = [*selector, "--manifest", str(manifest), "--root", str(root)]
    return run("parse", *argv, "--pages", "3", "--ocr-backend", NANO)


@pytest.mark.parametrize(
    ("source_id", "content"), [("first", PDF), ("second", OTHER)], ids=["first", "second"]
)
def test_a_source_id_selects_one_of_two_commentaries_of_the_same_date(
    lib, tmp_path, capsys, source_id, content
) -> None:
    root, manifest = same_date_tree(tmp_path)
    lib.models.installed = [package(tmp_path)]
    assert parse_selected(root, manifest, "--source-id", source_id) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["source"] == {
        "path": f"data/raw/{source_id}.pdf",
        "sha256": sha(content),
        "edition": None,
        "source_id": source_id,
        "total_pages": 4,
    }
    assert lib.built[0].parsed == [content]


def test_an_edition_two_commentaries_share_is_still_refused(lib, tmp_path, capsys) -> None:
    root, manifest = same_date_tree(tmp_path)
    lib.models.installed = [package(tmp_path)]
    assert parse_selected(root, manifest, "--edition", EDITION) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert f"edition {EDITION}: 2 commentary PDFs" in err
    assert lib.built == []


@pytest.mark.parametrize("case", ["unknown", "repeated", "editions manifest"])
def test_a_source_id_that_names_no_single_pdf_is_refused(
    lib, tmp_path, capsys, case
) -> None:
    if case == "editions manifest":  # editions list no source IDs
        root, manifest = edition_tree(tmp_path, "editions", sha(PDF))
        wanted, count = EDITION, 0
    elif case == "repeated":
        root, manifest = same_date_tree(tmp_path, second_id="first")
        wanted, count = "first", 2
    else:
        root, manifest = same_date_tree(tmp_path)
        wanted, count = "third", 0
    lib.models.installed = [package(tmp_path)]
    assert parse_selected(root, manifest, "--source-id", wanted) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert f"source ID {wanted}: {count} commentary PDFs" in err
    assert lib.built == []


def test_a_source_id_keeps_the_manifest_hash_check(lib, tmp_path, capsys) -> None:
    root, manifest = same_date_tree(tmp_path)
    (root / "data" / "raw" / "second.pdf").write_bytes(b"%PDF-1.7 other bytes")
    lib.models.installed = [package(tmp_path)]
    assert parse_selected(root, manifest, "--source-id", "second") == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "SHA-256" in err
    assert lib.built == []


def test_the_committed_commentary_manifest_tells_its_2023_01_01_sources_apart() -> None:
    """Two sources that share 2023-01-01, read from the committed manifest (its PDFs are
    git-ignored)."""
    manifest = (
        liteparse_ocr.REPO / "data" / "manifests" / "bag-al-commentaries-2021-2023.json"
    )
    docs = liteparse_ocr._manifest_documents(manifest)
    ids = [doc["source_id"] for doc in docs]
    assert None not in ids
    assert len(set(ids)) == len(ids)
    shared = [doc for doc in docs if "2023-01-01" in doc["editions"]]
    assert sorted(doc["source_id"] for doc in shared) == ["2023-01-01", "2023-01-01-urgent"]
    assert len({doc["path"] for doc in shared}) == 2


# liteparse 2.21.4 returns at most 1,000 pages when no target pages are set
# and max_pages is left at its default (seen on 2026-11-28, not a test), so max_pages is set.


@pytest.mark.parametrize("pages", [(), ("--pages", "1")])
def test_the_library_page_cap_is_set_with_or_without_pages(lib, tmp_path, pages) -> None:
    lib.models.installed = [package(tmp_path)]
    lib.pages = [page(1)]
    lib.total_pages = 1
    assert nano(a_pdf(tmp_path), *pages) == 0
    assert lib.built[0].options["max_pages"] == sys.maxsize


# Only PDF bytes reach liteparse. It converts other formats (an image became a
# one-page document on 2026-11-28, not a test) and would number the converted pages.

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


@pytest.mark.parametrize(
    "content", [PNG, b"junk\n" + PDF], ids=["image", "bytes-before-the-header"]
)
def test_a_file_that_is_not_a_pdf_is_refused_before_parsing(
    lib, tmp_path, capsys, content
) -> None:
    path = tmp_path / "not-a.pdf"
    path.write_bytes(content)
    argv = ["--pdf", str(path), "--pages", "3", "--ocr-backend", "none"]
    assert run("parse", *argv) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "not a PDF" in err
    assert lib.built == []


def test_a_manifest_that_pins_bytes_that_are_not_a_pdf_is_refused(
    lib, tmp_path, capsys
) -> None:
    root, manifest = edition_tree(tmp_path, "sources", sha(PNG))
    (root / "data" / "raw" / "commentary.pdf").write_bytes(PNG)
    lib.models.installed = [package(tmp_path)]
    assert parse_edition(root, manifest) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "not a PDF" in err
    assert lib.built == []


# After loading, main() reads the version again for the liteparse actually imported (injected
# here, so the loader is bypassed): another release, or one whose version cannot be read, still
# stops both commands before they act. That the loader refuses another release before any of its
# code runs is checked further down, through the loader itself.


def version_lookup(installed: str | None):
    def lookup() -> str:
        if installed is None:
            raise liteparse_ocr.metadata.PackageNotFoundError("liteparse")
        return installed

    return lookup


@pytest.mark.parametrize(
    "case",
    [("pull", "2.21.5"), ("parse", "2.21.5"), ("pull", None), ("parse", None)],
    ids=["pull-other", "parse-other", "pull-unknown", "parse-unknown"],
)
def test_the_version_check_after_loading_refuses_another_release_before_either_command(
    lib, tmp_path, capsys, monkeypatch, case
) -> None:
    command, installed = case
    monkeypatch.setattr(liteparse_ocr, "liteparse_version", version_lookup(installed))
    lib.models.installed = [package(tmp_path)]
    argv = ["--pdf", a_pdf(tmp_path), "--pages", "3", "--ocr-backend", "none"]
    assert run(command, *(argv if command == "parse" else [])) == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert "liteparse==2.21.4" in err
    assert lib.models.pulled == []
    assert lib.built == []


# liteparse's pull removes an installed package before it moves the new one
# into place, and a fallback runtime it downloads would fail the pins (models.rs at python-v2.21.4,
# read in source), so pull checks an installed package and leaves it in place.


def test_pull_checks_an_installed_package_and_downloads_nothing(
    lib, tmp_path, capsys
) -> None:
    lib.models.installed = [package(tmp_path)]
    assert run("pull") == 0
    assert lib.models.pulled == []
    assert json.loads(capsys.readouterr().out)["model"]["assets_match_pins"] is True


@pytest.mark.parametrize("case", ["fails-its-pins", "not-listed"])
def test_pull_leaves_an_occupied_model_folder_in_place(lib, tmp_path, capsys, case) -> None:
    folder = tmp_path / "models" / NANO
    if case == "fails-its-pins":
        entry = package(tmp_path)
        (folder / "det.onnx").write_bytes(b"detectoR")  # same size, other bytes
        lib.models.installed = [entry]
    else:  # a folder liteparse does not list (no manifest, say)
        folder.mkdir(parents=True)
    lib.models.on_pull = [lambda base: package(tmp_path, base=base)]
    assert run("pull") == 1
    assert lib.models.pulled == []
    out, err = capsys.readouterr()
    assert out == ""
    assert f"pull leaves {folder}" in err
    if case == "fails-its-pins":
        assert (folder / "det.onnx").read_bytes() == b"detectoR"


# The PDF engine and liteparse's own settings come into play on both
# backends, so both refuse a variable named DYLD_*, LD_*, PDFIUM_* or LITEPARSE_* (but the model
# directory), or ORT_DYLIB_PATH, even empty.

ENGINE = [
    "PDFIUM_LIB_PATH",
    "PDFIUM_NOT_NAMED_YET",
    "LITEPARSE_TABLE_MODEL",
    "LITEPARSE_FONT_DB_DIR",
    "LITEPARSE_DEBUG_OCR",
    "LITEPARSE_NOT_NAMED_YET",
    "LD_PRELOAD",
    "DYLD_LIBRARY_PATH",
    "ORT_DISABLE_TELEMETRY",  # an inherited 0 would keep ONNX Runtime's telemetry on
    "ORT_NOT_NAMED_YET",
]


@pytest.mark.parametrize(
    "case",
    [(backend, name) for backend in (NANO, "none") for name in ENGINE],
    ids=[f"{backend}-{name}" for backend in (NANO, "none") for name in ENGINE],
)
def test_an_engine_or_liteparse_variable_is_refused_on_both_backends(
    lib, tmp_path, capsys, monkeypatch, case
) -> None:
    backend, name = case
    monkeypatch.setenv(name, "")
    lib.models.installed = [package(tmp_path)]
    argv = ["--pdf", a_pdf(tmp_path), "--pages", "3", "--ocr-backend", backend]
    assert run("parse", *argv) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert name in err
    assert lib.built == []


# The input must be a regular file, checked before it is read: a FIFO would
# wait for a writer (so this test runs the script as a child process with a time limit).


def test_a_fifo_is_refused_without_waiting_for_a_writer(tmp_path) -> None:
    fifo = tmp_path / "pipe.pdf"
    os.mkfifo(fifo)
    argv = ["parse", "--pdf", str(fifo), "--ocr-backend", "none"]
    done, report = command_line(tmp_path, "unused", "utf-8", *argv)
    assert done.returncode == 1
    assert report == b""
    assert b"not a regular file" in done.stderr


def test_a_folder_is_refused_as_input(lib, tmp_path, capsys) -> None:
    assert run("parse", "--pdf", str(tmp_path), "--ocr-backend", "none") == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "not a regular file" in err
    assert lib.built == []


# pull downloads into a folder of its own inside the model directory and moves
# the package into place only after its pins pass, so a download the pins refuse (liteparse's
# GitHub fallback runtime, say) never reaches the model directory.


def test_a_download_the_pins_refuse_never_reaches_the_model_directory(
    lib, tmp_path, capsys
) -> None:
    def fallback(base: Path) -> SimpleNamespace:
        entry = package(tmp_path, base=base)
        runtime = Path(entry.path) / "runtime" / "libonnxruntime.dylib"
        runtime.write_bytes(b"fallbak")  # same size, other bytes
        return entry

    lib.models.on_pull = [fallback]
    assert run("pull") == 1
    assert lib.models.pulled == ["ocria-nano@1.0.0"]
    assert list((tmp_path / "models").iterdir()) == []  # no package, no staging folder left
    assert "libonnxruntime.dylib" in capsys.readouterr().err


def test_a_download_that_passes_its_pins_is_moved_into_place(lib, tmp_path, capsys) -> None:
    lib.models.on_pull = [lambda base: package(tmp_path, base=base)]
    assert run("pull") == 0
    staged = Path(lib.models.pulled_into[0])
    assert staged.parent == tmp_path / "models"
    assert staged.name.startswith(".liteparse_ocr-pull-")
    assert [entry.name for entry in (tmp_path / "models").iterdir()] == [NANO]
    model = json.loads(capsys.readouterr().out)["model"]
    assert model["path"] == str(tmp_path / "models" / NANO)


# A manifest path is matched on disk component by component by its Unicode
# NFC form, as the corpus loader does (ADR-021): macOS can save a name in NFD, which a byte-exact
# file system (Linux) does not match, and names that differ only in normalisation are refused.

UMLAUT = unicodedata.normalize("NFC", "Kommentar zu den " + chr(0xC4) + "nderungen.pdf")


def test_a_manifest_path_finds_its_nfd_twin_on_any_file_system(tmp_path) -> None:
    nfd = unicodedata.normalize("NFD", UMLAUT)
    (tmp_path / nfd).write_bytes(PDF)
    path, data = liteparse_ocr._read_under(tmp_path, UMLAUT)
    assert path.name == unicodedata.normalize("NFD", path.name)  # the name on disk, in NFD
    assert data == PDF


def test_names_that_differ_only_in_normalisation_are_refused(tmp_path, monkeypatch) -> None:
    names = [UMLAUT, unicodedata.normalize("NFD", UMLAUT)]
    monkeypatch.setattr(liteparse_ocr.os, "listdir", lambda folder: names)
    with pytest.raises(liteparse_ocr.Refused, match="differ only in Unicode normalisation"):
        liteparse_ocr._read_under(tmp_path, UMLAUT)


def test_an_edition_saved_under_an_nfd_name_is_read(lib, tmp_path, capsys) -> None:
    """End to end with a real NFD file name (APFS would match either form; Linux would not)."""
    root = tmp_path / "root"
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    (raw / unicodedata.normalize("NFD", UMLAUT)).write_bytes(PDF)
    path = f"data/raw/{UMLAUT}"
    source = {"path": path, "sha256": sha(PDF), "effective_dates": [EDITION]}
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"kind": "commentary_sources", "sources": [source]}), encoding="utf-8"
    )
    lib.models.installed = [package(tmp_path)]
    assert parse_edition(root, manifest) == 0
    assert json.loads(capsys.readouterr().out)["source"]["path"] == path
    assert lib.built[0].parsed == [PDF]


# A manifest is read like a PDF, from a regular file opened without waiting.


def test_a_manifest_that_is_a_fifo_is_refused_without_waiting(tmp_path) -> None:
    fifo = tmp_path / "manifest.json"
    os.mkfifo(fifo)
    argv = ["parse", "--edition", EDITION, "--manifest", str(fifo), "--ocr-backend", "none"]
    done, report = command_line(tmp_path, "unused", "utf-8", *argv)
    assert done.returncode == 1
    assert report == b""
    assert b"not a regular file" in done.stderr


# The version is read for the liteparse actually imported; a checkout on PYTHONPATH without
# liteparse metadata of its own, which shadows the installed package but not its metadata, gives no
# version, so the check refuses it.


def installed_site(tmp_path: Path) -> Path:
    site = tmp_path / "site"
    (site / "liteparse").mkdir(parents=True)
    (site / "liteparse" / "__init__.py").write_text("", encoding="utf-8")
    (site / "liteparse-2.21.4.dist-info").mkdir()
    (site / "liteparse-2.21.4.dist-info" / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: liteparse\nVersion: 2.21.4\n", encoding="utf-8"
    )
    return site


@pytest.mark.parametrize("imported", ["distribution", "checkout"])
def test_the_version_is_read_for_the_liteparse_actually_imported(
    tmp_path, monkeypatch, imported
) -> None:
    site = installed_site(tmp_path)
    dist = liteparse_ocr.metadata.PathDistribution(site / "liteparse-2.21.4.dist-info")
    monkeypatch.setattr(liteparse_ocr.metadata, "distribution", lambda name: dist)
    module = SimpleNamespace(__file__=str(site / "liteparse" / "__init__.py"))
    if imported == "checkout":
        checkout = tmp_path / "checkout" / "liteparse"
        checkout.mkdir(parents=True)
        (checkout / "__init__.py").write_text("", encoding="utf-8")
        module = SimpleNamespace(__file__=str(checkout / "__init__.py"))
    monkeypatch.setitem(sys.modules, "liteparse", module)
    version = liteparse_ocr.liteparse_version()
    if imported == "distribution":
        assert version == "2.21.4"
    else:
        assert version != "2.21.4"
        assert "outside its distribution" in version


# liteparse's models.list() opens a package's manifest.json without checking
# what it is (a FIFO would make it wait), so a package folder holding anything but regular files
# and folders is refused before liteparse lists it.


@pytest.mark.parametrize("kind", ["fifo", "link"])
def test_a_package_entry_that_is_not_a_regular_file_is_refused_before_listing(
    lib, tmp_path, capsys, kind
) -> None:
    entry = package(tmp_path)
    odd = Path(entry.path) / "manifest.json"
    if kind == "fifo":
        os.mkfifo(odd)
    else:
        odd.symlink_to(Path(entry.path) / "det.onnx")
    lib.models.installed = [entry]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "not a regular file or folder" in err
    assert lib.models.seen_dirs == []  # liteparse was not asked to list it
    assert lib.built == []


# liteparse lists a private copy of the model package, made from the bytes that passed the pins
# and removed after the parse, and loads the model from there when it recognises a page, so OCR uses
# what was checked: the parser finds those very bytes in the copy, not only their names.


def test_the_ocr_parse_uses_a_private_copy_of_the_checked_package(lib, tmp_path, capsys) -> None:
    lib.models.installed = [package(tmp_path)]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 0
    private = Path(lib.parse_dirs[0])
    assert private != tmp_path / "models"
    assert lib.models.seen_dirs == [str(private)]  # liteparse listed the copy
    assert lib.parse_files == [[f"{NANO}/det.onnx", f"{NANO}/runtime/libonnxruntime.dylib"]]
    assert lib.parse_contents == [  # the bytes that passed the pins, as the parser read them
        {f"{NANO}/det.onnx": b"detector", f"{NANO}/runtime/libonnxruntime.dylib": b"runtime"}
    ]
    assert not private.exists()  # removed after the parse
    model = json.loads(capsys.readouterr().out)["model"]
    assert model["directory"] == str(tmp_path / "models")
    assert model["private_copy"] is True


def test_the_private_copy_is_removed_after_a_refused_parse(lib, tmp_path) -> None:
    lib.models.installed = [package(tmp_path)]
    lib.native_stderr = b"[ocr] failed for page 3: synthetic\n"
    assert nano(a_pdf(tmp_path), "--pages", "3") == 1
    assert not Path(lib.parse_dirs[0]).exists()


# An asset whose size differs from its pin is refused before it is read and
# before liteparse lists the package.


def test_an_asset_whose_size_differs_from_its_pin_is_refused_before_listing(
    lib, tmp_path, capsys
) -> None:
    entry = package(tmp_path)
    (Path(entry.path) / "det.onnx").write_bytes(b"detector+")  # 9 bytes, its pin is 8
    lib.models.installed = [entry]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "det.onnx: 9 bytes" in err
    assert lib.models.seen_dirs == []


# liteparse is imported only after the package Python would import is found in the folder that
# the first liteparse metadata on the path names, at 2.21.4, and an import that fails in any way
# exits 2: a checkout ahead on the path without metadata of its own is refused before its code runs.


def without_liteparse(monkeypatch, *paths: Path) -> None:
    for name in [n for n in os.environ if n.startswith(REFUSED_PREFIXES)]:
        monkeypatch.delenv(name)
    for path in paths:
        monkeypatch.syspath_prepend(str(path))
    monkeypatch.delitem(sys.modules, "liteparse", raising=False)
    monkeypatch.setattr(liteparse_ocr, "LiteParse", None)
    monkeypatch.setattr(liteparse_ocr, "models", None)
    # the loader turns bytecode writing off for the rest of a run; this test process gets it back
    monkeypatch.setattr(sys, "dont_write_bytecode", sys.dont_write_bytecode)


def test_a_shadowing_checkout_without_metadata_of_its_own_is_refused_before_it_is_imported(
    tmp_path, monkeypatch, capsys
) -> None:
    site = installed_site(tmp_path)
    checkout = tmp_path / "checkout"
    (checkout / "liteparse").mkdir(parents=True)
    ran = tmp_path / "the checkout ran"
    (checkout / "liteparse" / "__init__.py").write_text(
        f"open({str(ran)!r}, 'w').close()\n", encoding="utf-8"
    )
    without_liteparse(monkeypatch, site, checkout)  # the checkout first, as PYTHONPATH puts it
    assert run("parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none") == 2
    assert "outside its distribution" in capsys.readouterr().err
    assert not ran.exists()  # none of its code ran


def test_a_liteparse_that_fails_to_import_exits_2(tmp_path, monkeypatch, capsys) -> None:
    site = installed_site(tmp_path)
    (site / "liteparse" / "__init__.py").write_text(
        "raise RuntimeError('initialisation failed')\n", encoding="utf-8"
    )
    without_liteparse(monkeypatch, site)
    assert run("parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none") == 2
    err = capsys.readouterr().err
    assert "RuntimeError" in err
    assert "liteparse==2.21.4" in err


# Python loads liteparse's submodules from the folder it imports the package from, so that folder,
# not only its initialiser, must be the liteparse folder beside the metadata the loader reads.


def test_a_checkout_whose_initialiser_links_to_the_distribution_is_refused(
    tmp_path, monkeypatch, capsys
) -> None:
    site = installed_site(tmp_path)
    checkout = tmp_path / "checkout"
    (checkout / "liteparse").mkdir(parents=True)
    (checkout / "liteparse" / "__init__.py").symlink_to(site / "liteparse" / "__init__.py")
    without_liteparse(monkeypatch, site, checkout)
    assert run("parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none") == 2
    assert "outside its distribution" in capsys.readouterr().err


# The loader reads the version from the liteparse metadata beside the package before it imports
# anything, so the initialiser of another release (2.21.5 here, which leaves a mark when it runs)
# never runs, on either command.


@pytest.mark.parametrize("command", ["parse", "pull"])
def test_another_release_is_refused_by_the_loader_before_its_code_runs(
    tmp_path, monkeypatch, capsys, command
) -> None:
    site = tmp_path / "site"
    (site / "liteparse").mkdir(parents=True)
    ran = tmp_path / "the 2.21.5 initialiser ran"
    (site / "liteparse" / "__init__.py").write_text(
        f"open({str(ran)!r}, 'w').close()\n", encoding="utf-8"
    )
    (site / "liteparse-2.21.5.dist-info").mkdir()
    (site / "liteparse-2.21.5.dist-info" / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: liteparse\nVersion: 2.21.5\n", encoding="utf-8"
    )
    without_liteparse(monkeypatch, site)
    argv = ["--pdf", a_pdf(tmp_path), "--ocr-backend", "none"] if command == "parse" else []
    assert run(command, *argv) == 2
    assert not ran.exists()  # none of its code ran
    out, err = capsys.readouterr()
    assert out == ""
    assert "2.21.5 is installed" in err


# What the import check does not show (a documented limit): whether the liteparse metadata it reads
# belongs to an installed wheel. A checkout ahead on PYTHONPATH that carries its own liteparse
# package beside matching 2.21.4 metadata is imported like the installed release: its text, not
# that of the stand-in release behind it, comes back. Checked in a child process, since an import
# here would bind the checkout's names in this one.


def test_a_checkout_with_its_own_matching_metadata_is_imported_like_the_installed_release(
    tmp_path,
) -> None:
    checkout = tmp_path / "checkout"
    (checkout / "liteparse").mkdir(parents=True)
    (checkout / "liteparse" / "__init__.py").write_text(
        "TEXT = 'from the checkout'\n" + STAND_IN, encoding="utf-8"
    )
    (checkout / "liteparse-2.21.4.dist-info").mkdir()
    (checkout / "liteparse-2.21.4.dist-info" / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: liteparse\nVersion: 2.21.4\n", encoding="utf-8"
    )
    argv = ("parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none")
    done, raw = command_line(tmp_path, "from the release", "utf-8", *argv, before=checkout)
    assert done.returncode == 0, done.stderr
    assert json.loads(raw)["pages"][0]["text_items"][0]["text"] == "from the checkout"


# A manifest path is opened from --root one component at a time and no
# component may be a link, so no link introduced after a check can lead outside --root.


def test_a_manifest_path_through_a_linked_folder_is_refused_even_inside_root(
    lib, tmp_path, capsys
) -> None:
    root = tmp_path / "root"
    real = root / "data" / "real"
    real.mkdir(parents=True)
    (real / "commentary.pdf").write_bytes(PDF)
    (root / "data" / "raw").symlink_to(real)
    source = {"path": "data/raw/commentary.pdf", "sha256": sha(PDF), "effective_dates": [EDITION]}
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"kind": "commentary_sources", "sources": [source]}), encoding="utf-8"
    )
    lib.models.installed = [package(tmp_path)]
    assert parse_edition(root, manifest) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "symbolic link" in err
    assert lib.built == []


# The report gives the selected manifest entry's source ID, also for --edition.


def test_an_edition_reports_its_manifest_entrys_source_id(lib, tmp_path, capsys) -> None:
    root = tmp_path / "root"
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    (raw / "only.pdf").write_bytes(PDF)
    source = {
        "source_id": "only",
        "path": "data/raw/only.pdf",
        "sha256": sha(PDF),
        "effective_dates": [EDITION],
    }
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"kind": "commentary_sources", "sources": [source]}), encoding="utf-8"
    )
    lib.models.installed = [package(tmp_path)]
    assert parse_edition(root, manifest) == 0
    assert json.loads(capsys.readouterr().out)["source"]["source_id"] == "only"


# A capture of liteparse's native stderr that cannot be set up is a refusal,
# with no descriptor left open.


def test_a_failed_stderr_capture_setup_is_a_refusal_without_a_leaked_descriptor(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    def no_space(*args, **kwargs):
        raise OSError(errno.ENOSPC, "No space left on device")

    pdf = a_pdf(tmp_path)
    before = len(os.listdir("/dev/fd"))
    monkeypatch.setattr(liteparse_ocr.tempfile, "TemporaryFile", no_space)
    assert run("parse", "--pdf", pdf, "--pages", "3", "--ocr-backend", "none") == 1
    assert len(os.listdir("/dev/fd")) == before
    out, err = capsys.readouterr()
    assert out == ""
    assert "No space left on device" in err


# With no stderr stream (file descriptor 2 closed), diagnostics go nowhere,
# never to stdout, which holds the report only.


@pytest.mark.parametrize("command", ["parse-refused", "pull-installed"])
def test_without_a_stderr_stream_no_diagnostic_reaches_stdout(
    lib, tmp_path, capsys, monkeypatch, command
) -> None:
    monkeypatch.setattr(sys, "stderr", None)
    if command == "parse-refused":
        missing = str(tmp_path / "missing.pdf")
        assert run("parse", "--pdf", missing, "--ocr-backend", "none") == 1
        assert capsys.readouterr().out == ""
    else:
        lib.models.installed = [package(tmp_path)]
        assert run("pull") == 0
        assert json.loads(capsys.readouterr().out)["model"]["name"] == NANO


# A closed file descriptor 2 is bound to the null device before anything runs,
# so neither argparse nor liteparse's runtime takes it and no diagnostic reaches stdout; with
# stdout closed there is nowhere for the report, and nothing runs.


def test_with_stderr_closed_a_usage_error_writes_nothing_to_stdout(tmp_path) -> None:
    done, report = command_line(tmp_path, "unused", "utf-8", "parse", closed=(2,))
    assert done.returncode == 2
    assert report == b""


def test_with_stderr_closed_a_parse_still_writes_its_report(tmp_path) -> None:
    argv = ["parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none"]
    done, report = command_line(tmp_path, "Text", "utf-8", *argv, closed=(2,))
    assert done.returncode == 0
    assert json.loads(report)["pages"]


def test_with_stdout_closed_nothing_runs(tmp_path) -> None:
    argv = ["parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none"]
    done, _ = command_line(tmp_path, "Text", "utf-8", *argv, closed=(1,))
    assert done.returncode == 1
    assert b"no stdout" in done.stderr


# Every value the report repeats is valid JSON: a source ID must be a string
# when given, and a report value JSON cannot carry (NaN, infinity) refuses the run.


def test_a_source_id_that_is_not_a_string_is_refused_by_name(lib, tmp_path, capsys) -> None:
    root = tmp_path / "root"
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    (raw / "only.pdf").write_bytes(PDF)
    manifest = tmp_path / "numeric-id-manifest.json"
    manifest.write_text(
        '{"kind": "commentary_sources", "sources": [{"source_id": 1e400,'
        f' "path": "data/raw/only.pdf", "sha256": "{sha(PDF)}", "effective_dates": ["{EDITION}"]}}]}}',
        encoding="utf-8",
    )
    lib.models.installed = [package(tmp_path)]
    assert parse_edition(root, manifest) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "numeric-id-manifest.json" in err


def test_a_report_value_json_cannot_carry_is_refused(lib, tmp_path, capsys) -> None:
    odd = item("text")
    odd.x = float("nan")
    lib.pages = [page(3, items=[odd])]
    assert run("parse", "--pdf", a_pdf(tmp_path), "--pages", "3", "--ocr-backend", "none") == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "JSON" in err


# A document with no pages is refused, not reported as parsed; argparse
# always has a stderr stream; and a manifest key that is present must have its type.


def test_a_document_without_pages_is_refused(lib, tmp_path, capsys) -> None:
    lib.pages = []
    lib.total_pages = 0
    assert run("parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none") == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "no pages" in err


def test_a_usage_error_without_a_python_stderr_stream_writes_nothing_to_stdout(
    capsys, monkeypatch
) -> None:
    monkeypatch.setattr(sys, "stderr", None)
    with pytest.raises(SystemExit) as stop:
        run("parse")
    assert stop.value.code == 2
    assert capsys.readouterr().out == ""


def test_an_explicit_null_source_id_is_refused_by_name(lib, tmp_path, capsys) -> None:
    root = tmp_path / "root"
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    (raw / "only.pdf").write_bytes(PDF)
    source = {
        "source_id": None,
        "path": "data/raw/only.pdf",
        "sha256": sha(PDF),
        "effective_dates": [EDITION],
    }
    manifest = tmp_path / "null-id-manifest.json"
    manifest.write_text(
        json.dumps({"kind": "commentary_sources", "sources": [source]}), encoding="utf-8"
    )
    lib.models.installed = [package(tmp_path)]
    assert parse_edition(root, manifest) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "null-id-manifest.json" in err


# The variables are checked before liteparse (a native extension) is imported,
# so none of them is in force while its code loads.


def test_a_loader_variable_is_refused_before_liteparse_is_imported(
    tmp_path, monkeypatch, capsys
) -> None:
    site = installed_site(tmp_path)
    ran = tmp_path / "liteparse was imported"
    (site / "liteparse" / "__init__.py").write_text(
        f"open({str(ran)!r}, 'w').close()\n", encoding="utf-8"
    )
    without_liteparse(monkeypatch, site)
    monkeypatch.setenv("PDFIUM_LIB_PATH", "")
    assert run("parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none") == 1
    assert "PDFIUM_LIB_PATH" in capsys.readouterr().err
    assert not ran.exists()


# A stderr stream the tool opens itself escapes what it cannot encode, so a
# diagnostic never stops a run.


def test_a_replacement_stderr_stream_escapes_what_it_cannot_encode(monkeypatch) -> None:
    monkeypatch.setattr(sys, "stderr", None)
    assert liteparse_ocr._standard_streams()
    assert sys.stderr.errors == "backslashreplace"


# A merged table keeps what liteparse 2.21.4's Python binding gives for it (its rows of cells, each
# cell with its text, box and items, and the block's page, box and items) and says that its
# structure is incomplete: the binding's LayoutBlock has no header-row field and its LayoutCell no
# span, so which rows are headers and which columns or rows a cell covers is not in the report. An
# ordinary table is the control: it is not marked.


@pytest.mark.parametrize("backend", [NANO, "none"])
def test_a_merged_table_keeps_its_rows_and_is_marked_structurally_incomplete(
    lib, tmp_path, capsys, backend
) -> None:
    lib.models.installed = [package(tmp_path)]
    merged = block(
        None,
        "merged_table",
        rows=[
            [cell("Synthetic heading", 10.0), cell("Code", 30.0)],
            [cell("Synthetic entry", 10.0), cell("", None)],
        ],
        text_item_indices=[0, 1],
    )
    lib.pages = [page(3, [item("Synthetic heading"), item("Code")], [merged])]
    pdf = a_pdf(tmp_path)
    assert run("parse", "--pdf", pdf, "--ocr-backend", backend, "--pages", "3") == 0
    [reported] = json.loads(capsys.readouterr().out)["pages"][0]["blocks"]
    assert reported["structure_complete"] is False
    assert (reported["page"], reported["kind"], reported["text"], reported["header"]) == (
        3,
        "merged_table",
        None,
        None,
    )
    assert reported["rows"] == [
        [
            {
                "page": 3,
                "text": "Synthetic heading",
                "bbox": [10.0, 40.0, 30.0, 46.0],
                "text_items": [1],
            },
            {
                "page": 3,
                "text": "Code",
                "bbox": [30.0, 40.0, 50.0, 46.0],
                "text_items": [1],
            },
        ],
        [
            {
                "page": 3,
                "text": "Synthetic entry",
                "bbox": [10.0, 40.0, 30.0, 46.0],
                "text_items": [1],
            },
            {"page": 3, "text": "", "bbox": None, "text_items": []},
        ],
    ]
    assert (reported["bbox"], reported["text_items"]) == ([10.0, 20.0, 40.0, 28.0], [0, 1])


def test_an_ordinary_table_is_not_marked(lib, tmp_path, capsys) -> None:
    lib.models.installed = [package(tmp_path)]
    table = block(
        None,
        "table",
        header=[cell("Code", 10.0), cell("Name", 30.0)],
        rows=[[cell("1234.56", 10.0), cell("", None)]],
    )
    lib.pages = [page(3, [item("Code"), item("1234.56")], [table])]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 0
    [reported] = json.loads(capsys.readouterr().out)["pages"][0]["blocks"]
    assert "structure_complete" not in reported
    assert [c["text"] for c in reported["header"]] == ["Code", "Name"]
    assert [[c["text"] for c in row] for row in reported["rows"]] == [["1234.56", ""]]


# pull resolves the model directory to the folder the file system means: with a link in its
# name, the staging folder is made, pulled into, moved from and removed in that one physical
# folder, and the report names that folder, not the name.


def test_pull_stages_and_cleans_up_in_the_physical_model_directory(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    (tmp_path / "real" / "deep").mkdir(parents=True)
    (tmp_path / "link").symlink_to(tmp_path / "real" / "deep")
    physical = tmp_path / "real" / "deep" / "models"  # what the file system reads link/models as
    monkeypatch.setenv("LITEPARSE_MODEL_DIR", f"{tmp_path}/link/models")
    lib.models.on_pull = [lambda base: package(tmp_path, base=base)]
    assert run("pull") == 0
    assert [entry.name for entry in physical.iterdir()] == [NANO]  # no staging folder left
    assert Path(lib.models.pulled_into[0]).parent == physical
    model = json.loads(capsys.readouterr().out)["model"]
    assert (model["directory"], model["path"]) == (str(physical), str(physical / NANO))


# pull installs where parse looks: for every accepted spelling of LITEPARSE_MODEL_DIR, a parse with
# the same variable finds the package pull installed, and a spelling the file system cannot follow
# (a regular file where a folder must be) is refused before anything is downloaded.


@pytest.mark.parametrize("spelling", ["link/models", "missing/models"])
def test_a_parse_finds_the_package_pull_installed_under_the_same_spelling(
    lib, tmp_path, capsys, monkeypatch, spelling
) -> None:
    (tmp_path / "real" / "deep").mkdir(parents=True)
    (tmp_path / "link").symlink_to(tmp_path / "real" / "deep")
    spelled = f"{tmp_path}/{spelling}"
    monkeypatch.setenv("LITEPARSE_MODEL_DIR", spelled)
    lib.models.on_pull = [lambda base: package(tmp_path, base=base)]
    assert run("pull") == 0
    capsys.readouterr()
    monkeypatch.setenv("LITEPARSE_MODEL_DIR", spelled)  # a later run has the same variable
    assert nano(a_pdf(tmp_path), "--pages", "3") == 0, capsys.readouterr().err
    assert lib.parse_files == [[f"{NANO}/det.onnx", f"{NANO}/runtime/libonnxruntime.dylib"]]


def test_pull_refuses_a_model_directory_the_file_system_cannot_follow(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    (tmp_path / "file").write_bytes(b"not a folder")
    monkeypatch.setenv("LITEPARSE_MODEL_DIR", f"{tmp_path}/file/models")
    lib.models.on_pull = [lambda base: package(tmp_path, base=base)]
    assert run("pull") == 1
    assert lib.models.pulled == []
    out, err = capsys.readouterr()
    assert out == ""
    assert "nothing was downloaded" in err
    assert [entry.name for entry in tmp_path.iterdir()] == ["file"]  # nothing was made


# The package folder itself must be a folder in the model directory, not a link to one elsewhere:
# its files would pass their pins, but the package would not be where the report says it is.


def test_a_package_folder_that_is_a_link_is_refused(lib, tmp_path, capsys) -> None:
    elsewhere = package(tmp_path, base=tmp_path / "elsewhere")
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / NANO).symlink_to(elsewhere.path)
    lib.models.installed = [elsewhere]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 1
    assert "not a folder" in capsys.readouterr().err
    assert lib.built == []
    assert run("pull") == 1
    assert "not a folder" in capsys.readouterr().err
    assert lib.models.pulled == []


# A capture of liteparse's native stderr whose redirection fails, or whose stderr cannot be put
# back, is a refusal, with no descriptor left open.


def test_a_failed_stderr_redirection_is_a_refusal_without_a_leaked_descriptor(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    def refused(*args) -> None:
        raise OSError(errno.EBADF, "Bad file descriptor")

    pdf = a_pdf(tmp_path)
    before = len(os.listdir("/dev/fd"))
    monkeypatch.setattr(liteparse_ocr.os, "dup2", refused)
    assert run("parse", "--pdf", pdf, "--pages", "3", "--ocr-backend", "none") == 1
    monkeypatch.undo()
    assert len(os.listdir("/dev/fd")) == before
    out, err = capsys.readouterr()
    assert out == ""
    assert "Bad file descriptor" in err
    assert [parser.parsed for parser in lib.built] == [[]]  # nothing was parsed


def test_a_stderr_that_cannot_be_put_back_is_a_refusal_without_a_leaked_descriptor(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    real_dup2 = os.dup2
    calls = []

    def put_back_fails(fd: int, fd2: int, *args) -> int:
        calls.append(fd2)
        if len(calls) == 1:
            return real_dup2(fd, fd2)  # the capture itself works
        raise OSError(errno.EBADF, "Bad file descriptor")

    pdf = a_pdf(tmp_path)
    keep = os.dup(2)
    before = len(os.listdir("/dev/fd"))
    monkeypatch.setattr(liteparse_ocr.os, "dup2", put_back_fails)
    try:
        code = run("parse", "--pdf", pdf, "--pages", "3", "--ocr-backend", "none")
    finally:
        monkeypatch.undo()
        real_dup2(keep, 2)  # this process's own stderr, put back by the test
        os.close(keep)
    assert code == 1
    assert len(os.listdir("/dev/fd")) == before - 1  # all but the test's own copy, now closed
    out, err = capsys.readouterr()
    assert out == ""
    assert "Bad file descriptor" in err


# A report that cannot be written in full (the file reaches a size limit, as on a full disk, or
# the pipe's reader is gone) is said on stderr and exits 1 without a traceback; what reached the
# file is then incomplete.


@pytest.mark.skipif(sys.platform == "win32", reason="the size limit is a POSIX resource limit")
@pytest.mark.parametrize("sink", ["size-limit", "closed-pipe"])
def test_a_report_that_cannot_be_written_in_full_exits_1_and_says_so(tmp_path, sink) -> None:
    argv = ("parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none")
    done, raw = command_line(tmp_path, "x" * 4000, "utf-8", *argv, failing_stdout=sink)
    err = done.stderr.decode("utf-8", "replace")
    assert done.returncode == 1, err
    assert "could not be written in full" in err
    assert "Traceback" not in err
    assert "Exception ignored" not in err
    assert len(raw) == (300 if sink == "size-limit" else 0)  # what reached the file


# With an unbuffered stdout (python -u, PYTHONUNBUFFERED=1) the report goes out through the raw
# file, whose write() is one system call: at a size limit (as on a full disk) the first call takes
# what fits and reports no error. Such a report is refused all the same (exit 1, said on stderr,
# part of it in the file), and an unbuffered stdout with room for the report gets all of it. The
# closed pipe is a control: its first write already fails.


@pytest.mark.skipif(sys.platform == "win32", reason="the size limit is a POSIX resource limit")
@pytest.mark.parametrize("sink", ["file", "size-limit", "closed-pipe"])
@pytest.mark.parametrize("unbuffered", ["-u", "PYTHONUNBUFFERED=1"])
def test_an_unbuffered_stdout_gets_the_whole_report_or_a_refusal(
    tmp_path, unbuffered, sink
) -> None:
    argv = ("parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none")
    failing = None if sink == "file" else sink
    done, raw = command_line(
        tmp_path, "x" * 4000, "utf-8", *argv, failing_stdout=failing, unbuffered=unbuffered
    )
    err = done.stderr.decode("utf-8", "replace")
    assert "Traceback" not in err
    assert "Exception ignored" not in err
    if sink == "file":
        assert done.returncode == 0, err
        assert json.loads(raw)["pages"][0]["text_items"][0]["text"] == "x" * 4000
    else:
        assert done.returncode == 1, err
        assert "could not be written in full" in err
        assert len(raw) == (300 if sink == "size-limit" else 0)  # what reached the file


class PieceByPiece:
    """A stdout whose binary layer takes at most ``piece`` bytes per write and, once ``room``
    bytes are in (None: no limit), nothing more: a write then returns 0, as a raw file at its size
    limit can. It has no file descriptor, so nothing redirects one."""

    def __init__(self, piece: int, room: int | None) -> None:
        self.piece, self.room = piece, room
        self.taken = bytearray()
        self.buffer = self

    def write(self, data: bytes) -> int:
        """Take up to ``piece`` bytes of ``data``, within the room left, and say how many."""
        left = len(data) if self.room is None else self.room - len(self.taken)
        chunk = bytes(data[: min(self.piece, left)])
        self.taken += chunk
        return len(chunk)

    def flush(self) -> None:
        """Nothing is held back."""

    def fileno(self) -> int:
        """There is none, as for a stream in memory."""
        raise io.UnsupportedOperation("no file descriptor")


# A write to stdout that takes fewer bytes than it was given is followed by the rest: a stdout that
# takes the report in pieces gets all of it (exit 0), and one that stops taking bytes refuses the
# run (exit 1, said on stderr).


@pytest.mark.parametrize("room", [None, 300], ids=["all-in-pieces", "no-room-left"])
def test_a_stdout_that_takes_part_of_a_write_gets_the_rest_or_a_refusal(
    lib, tmp_path, capsys, monkeypatch, room
) -> None:
    stdout = PieceByPiece(100, room)
    pdf = a_pdf(tmp_path)
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", stdout)
        code = run("parse", "--pdf", pdf, "--pages", "3", "--ocr-backend", "none")
    err = capsys.readouterr().err
    if room is None:
        assert code == 0, err
        assert json.loads(bytes(stdout.taken))["pages"][0]["page"] == 3
    else:
        assert code == 1
        assert "could not be written in full" in err
        assert len(stdout.taken) == 300


# The stand-in's parse writes a native line to file descriptor 2, as liteparse does for a failed
# OCR, then makes the os.dup2 call that follows it, the one that puts descriptor 2 back, fail once.
BREAKS_THE_RESTORE = """

import errno as _errno
import os as _os

_parse = LiteParse.parse


def _parse_then_fail_the_restore(self, data):
    _os.write(2, b"[ocr] failed for page 1: a synthetic native diagnostic\\n")
    real = _os.dup2

    def put_back_fails(fd, fd2, *args):
        _os.dup2 = real
        raise OSError(_errno.EBADF, "Bad file descriptor")

    _os.dup2 = put_back_fails
    return _parse(self, data)


LiteParse.parse = _parse_then_fail_the_restore
"""


# When file descriptor 2 cannot be put back after a parse, it still leads into the capture file,
# which goes with the parse: what liteparse wrote there is passed on to the stderr the run started
# with, and so is everything said after it (the refusal, once), and the run exits 1 with nothing
# on stdout.


def test_a_stderr_that_cannot_be_put_back_passes_on_what_liteparse_wrote_and_the_refusal(
    tmp_path,
) -> None:
    argv = ("parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none")
    done, raw = command_line(tmp_path, "Text", "utf-8", *argv, stand_in=BREAKS_THE_RESTORE)
    err = done.stderr.decode("utf-8", "replace")
    assert done.returncode == 1, err
    assert raw == b""
    assert err.count("[ocr] failed for page 1: a synthetic native diagnostic") == 1, err
    assert err.count("stderr could not be put back after the parse") == 1, err
    assert "Traceback" not in err


# A folder this run made that cannot be removed (a permission, a read-only file system) is named on
# stderr, since it can hold the 72 MB model copy or a download, and the run keeps its exit status:
# a parse or pull that succeeded still exits 0 with its report, a refused pull still exits 1. A
# folder that goes leaves no such warning (the control). Root removes the entries of a read-only
# folder, so these run as another user (as on the CI runner).

AS_ROOT = hasattr(os, "geteuid") and os.geteuid() == 0


@pytest.mark.skipif(AS_ROOT, reason="root removes the entries of a read-only folder")
@pytest.mark.parametrize("locked", [False, True], ids=["removable", "locked"])
def test_a_private_copy_that_cannot_be_removed_is_named_and_the_parse_still_succeeds(
    lib, tmp_path, capsys, monkeypatch, locked
) -> None:
    (tmp_path / "tmp").mkdir()  # the temporary directory of this test
    monkeypatch.setenv("TMPDIR", str(tmp_path / "tmp"))
    lib.models.installed = [package(tmp_path)]
    parse = lib.parser.parse
    read_only = []

    def parse_then_lock(self, data: bytes) -> SimpleNamespace:
        result = parse(self, data)
        if locked:  # a folder of the private copy whose entries cannot be removed
            read_only.append(Path(os.environ["LITEPARSE_MODEL_DIR"]) / NANO / "runtime")
            read_only[0].chmod(0o500)
        return result

    monkeypatch.setattr(lib.parser, "parse", parse_then_lock)
    try:
        code = nano(a_pdf(tmp_path), "--pages", "3")
    finally:
        for folder in read_only:
            folder.chmod(0o700)
    out, err = capsys.readouterr()
    private = Path(lib.parse_dirs[0])
    assert private.parent == tmp_path / "tmp"
    assert code == 0, err
    assert json.loads(out)["model"]["private_copy"] is True
    assert private.exists() is locked
    assert (f"{private} could not be removed" in err) is locked


@pytest.mark.skipif(AS_ROOT, reason="root removes the entries of a read-only folder")
@pytest.mark.parametrize("download", ["passes", "fails"])
def test_a_staging_folder_that_cannot_be_removed_is_named_and_pull_keeps_its_exit_status(
    lib, tmp_path, capsys, monkeypatch, download
) -> None:
    def fallback(base: Path) -> SimpleNamespace:
        entry = package(tmp_path, base=base)
        (Path(entry.path) / "runtime" / "libonnxruntime.dylib").write_bytes(b"fallbak")
        return entry

    passes = [lambda base: package(tmp_path, base=base)]
    lib.models.on_pull = passes if download == "passes" else [fallback]
    pull = lib.models.pull
    read_only = []

    def pull_and_leave_a_folder(spec: str, **options) -> str:
        installed = pull(spec, **options)
        partial = Path(os.environ["LITEPARSE_MODEL_DIR"]) / "partial"  # beside the package
        partial.mkdir()
        (partial / "download").write_bytes(b"left by the download")
        partial.chmod(0o500)
        read_only.append(partial)
        return installed

    monkeypatch.setattr(lib.models, "pull", pull_and_leave_a_folder)
    try:
        code = run("pull")
    finally:
        for folder in read_only:
            folder.chmod(0o700)
    out, err = capsys.readouterr()
    stage = Path(lib.models.pulled_into[0])
    assert stage.parent == tmp_path / "models"
    assert stage.exists()
    assert f"{stage} could not be removed" in err
    if download == "passes":
        assert code == 0, err
        assert json.loads(out)["model"]["path"] == str(tmp_path / "models" / NANO)
    else:
        assert code == 1
        assert out == ""
        assert "the pull failed" in err
        assert not (tmp_path / "models" / NANO).exists()


# A page's ocr_items counts its text items that carry an OCR confidence: above zero, recognition
# ran on that page; zero shows nothing either way, since recognition may have been skipped (the
# model then never loaded) or have run and found no text. Every parse report says so beside the
# counts, on either backend.

ZERO_OCR_ITEMS = (
    "ocr_items counts a page's text items that carry an OCR confidence. Above zero, recognition"
    " ran on that page; zero shows nothing either way: it cannot tell a page whose recognition was"
    " skipped from one where recognition ran and found no text."
)


@pytest.mark.parametrize("backend", [NANO, "none"])
def test_every_parse_report_says_what_zero_ocr_items_cannot_show(
    lib, tmp_path, capsys, backend
) -> None:
    lib.models.installed = [package(tmp_path)]
    pdf = a_pdf(tmp_path)
    assert run("parse", "--pdf", pdf, "--pages", "3", "--ocr-backend", backend) == 0
    report = json.loads(capsys.readouterr().out)
    assert [page["ocr_items"] for page in report["pages"]] == [0]
    assert report["ocr_items_note"] == ZERO_OCR_ITEMS


# Importing liteparse writes no bytecode: on a first run Python would otherwise write __pycache__
# files into the environment liteparse is installed in (uv's, for the documented command), outside
# the run's report, model and temporary folders. Checked at the command line with Python's own
# default, PYTHONDONTWRITEBYTECODE unset.


def test_importing_liteparse_writes_no_bytecode_into_its_environment(tmp_path) -> None:
    argv = ("parse", "--pdf", a_pdf(tmp_path), "--ocr-backend", "none")
    done, raw = command_line(tmp_path, "Text", "utf-8", *argv, default_bytecode=True)
    assert done.returncode == 0, done.stderr
    assert json.loads(raw)["pages"]
    assert list((tmp_path / "site").rglob("__pycache__")) == []


# A model directory named with a ".." component is refused on both commands before anything is
# made or asked: pull would make the folder before the ".." (a missing one here) and leave it
# behind, and a parse must not find, through a link followed by "..", what pull would refuse.


@pytest.mark.parametrize("command", ["pull", "parse"])
def test_a_model_directory_named_with_dot_dot_is_refused_before_anything_is_made(
    lib, tmp_path, capsys, monkeypatch, command
) -> None:
    (tmp_path / "real" / "deep").mkdir(parents=True)
    (tmp_path / "link").symlink_to(tmp_path / "real" / "deep")
    if command == "pull":  # a missing folder before ".."
        monkeypatch.setenv("LITEPARSE_MODEL_DIR", f"{tmp_path}/missing/../models")
        lib.models.on_pull = [lambda base: package(tmp_path, base=base)]
        code = run("pull")
    else:  # a package installed where a link followed by ".." leads
        lib.models.installed = [package(tmp_path, base=tmp_path / "real" / "models")]
        monkeypatch.setenv("LITEPARSE_MODEL_DIR", f"{tmp_path}/link/../models")
        code = nano(a_pdf(tmp_path), "--pages", "3")
    out, err = capsys.readouterr()
    assert code == 1, err
    assert out == ""
    assert "'..'" in err
    assert (lib.models.pulled, lib.built) == ([], [])
    assert not (tmp_path / "missing").exists()
    assert not (tmp_path / "models").exists()


# The temporary directory is the one TMPDIR names, as the file system resolves the name: through a
# link followed by "..", Python's own lookup collapses the ".." first and lands in another folder
# (tmp_path/T here, which must stay unused). The private model copy, the capture of native stderr
# and pull's empty HF_HOME are all made where the name leads.


@pytest.mark.parametrize("command", ["parse", "pull"])
def test_temporary_files_go_where_tmpdir_leads_through_a_link_and_dot_dot(
    lib, tmp_path, capsys, monkeypatch, command
) -> None:
    (tmp_path / "real" / "deep").mkdir(parents=True)
    (tmp_path / "real" / "T").mkdir()  # where the name leads
    (tmp_path / "T").mkdir()  # where it leads with ".." collapsed first
    (tmp_path / "link").symlink_to(tmp_path / "real" / "deep")
    for name in ("TEMP", "TMP"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TMPDIR", f"{tmp_path}/link/../T")
    monkeypatch.setattr(liteparse_ocr.tempfile, "tempdir", None)  # Python's lookup, not a cached one
    made = []
    temporary_file = liteparse_ocr.tempfile.TemporaryFile

    def recording(*args, **kwargs) -> object:
        made.append(kwargs.get("dir"))
        return temporary_file(*args, **kwargs)

    monkeypatch.setattr(liteparse_ocr.tempfile, "TemporaryFile", recording)
    if command == "parse":
        lib.models.installed = [package(tmp_path)]
        assert nano(a_pdf(tmp_path), "--pages", "3") == 0, capsys.readouterr().err
        used = [Path(lib.parse_dirs[0]).parent, *(Path(d) if d else None for d in made)]
    else:
        used = []
        pull = lib.models.pull

        def pull_recording_hf_home(spec: str, **options) -> str:
            used.append(Path(os.environ["HF_HOME"]).parent)
            return pull(spec, **options)

        monkeypatch.setattr(lib.models, "pull", pull_recording_hf_home)
        lib.models.on_pull = [lambda base: package(tmp_path, base=base)]
        assert run("pull") == 0, capsys.readouterr().err
    assert used
    assert set(used) == {tmp_path / "real" / "T"}
    assert list((tmp_path / "T").iterdir()) == []


# A TMPDIR the file system cannot follow (a missing folder before "..") is refused before anything
# is made, not collapsed into the folder the name reads as past the missing one.


def test_a_tmpdir_the_file_system_cannot_follow_is_refused(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    (tmp_path / "T").mkdir()  # what "missing/../T" reads as with ".." collapsed
    for name in ("TEMP", "TMP"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TMPDIR", f"{tmp_path}/missing/../T")
    lib.models.installed = [package(tmp_path)]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "TMPDIR" in err
    assert list((tmp_path / "T").iterdir()) == []
    assert not (tmp_path / "missing").exists()
    assert lib.built == []


# Without TMPDIR, TEMP or TMP (as on the CI runner, say), the folder Python chooses is used.


def test_without_tmpdir_temp_or_tmp_the_folder_python_chooses_is_used(
    lib, tmp_path, capsys, monkeypatch
) -> None:
    for name in ("TMPDIR", "TEMP", "TMP"):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / "chosen").mkdir()
    monkeypatch.setattr(liteparse_ocr.tempfile, "tempdir", str(tmp_path / "chosen"))
    lib.models.installed = [package(tmp_path)]
    assert nano(a_pdf(tmp_path), "--pages", "3") == 0, capsys.readouterr().err
    assert Path(lib.parse_dirs[0]).parent == tmp_path / "chosen"


# SIGTERM (a timeout, say) during a command stops it through its finally blocks, so its private
# model copy or staging folder is removed, and the run exits 143 (128 + SIGTERM) with nothing on
# stdout. The folder was named on stderr before the command could be stopped, for a stop that no
# handler sees (SIGKILL, or a SIGTERM while liteparse's native code runs, which Python handles only
# once that returns). The test installs a recording handler of its own first, so that a run without
# a handler of its own cannot stop pytest, and checks that main() puts it back.


@pytest.mark.parametrize("command", ["parse", "pull"])
def test_sigterm_during_a_command_removes_its_temporary_folder_and_exits_143(
    lib, tmp_path, capsys, monkeypatch, command
) -> None:
    received = []

    def record(signum: int, frame: object) -> None:
        received.append(signum)

    folders = []

    def sigterm() -> None:
        folders.append(Path(os.environ["LITEPARSE_MODEL_DIR"]))  # the copy, or the staging folder
        os.kill(os.getpid(), signal.SIGTERM)

    outer = signal.signal(signal.SIGTERM, record)
    try:
        if command == "parse":
            lib.models.installed = [package(tmp_path)]
            parse = lib.parser.parse

            def parse_after_sigterm(self, data: bytes) -> SimpleNamespace:
                sigterm()
                return parse(self, data)

            monkeypatch.setattr(lib.parser, "parse", parse_after_sigterm)
            code = nano(a_pdf(tmp_path), "--pages", "3")
        else:
            lib.models.on_pull = [lambda base: package(tmp_path, base=base)]
            pull = lib.models.pull

            def pull_after_sigterm(spec: str, **options) -> str:
                sigterm()
                return pull(spec, **options)

            monkeypatch.setattr(lib.models, "pull", pull_after_sigterm)
            code = run("pull")
        handler = signal.getsignal(signal.SIGTERM)
    finally:
        signal.signal(signal.SIGTERM, signal.SIG_DFL if outer is None else outer)
    out, err = capsys.readouterr()
    assert code == 143, err
    assert out == ""
    assert "stopped by SIGTERM" in err
    assert str(folders[0]) in err  # named before the command could be stopped
    assert not folders[0].exists()  # removed on the way out
    assert handler is record  # main() put back the handler it found


SEALED = "2027-01-01"  # the frozen split's reserved slot: from here on a commentary is test material


@pytest.mark.parametrize(
    ("shape", "selector"),
    [("sources", "--edition"), ("editions", "--edition"), ("sources", "--source-id")],
)
def test_a_commentary_effective_from_2027_is_test_material_and_is_not_opened(
    lib, tmp_path, capsys, shape, selector
) -> None:
    # the manifest pins a PDF that is not there: a refusal about the file would mean it was read
    entry = {"path": "data/raw/sealed.pdf", "sha256": sha(PDF)}
    if shape == "sources":
        data = {
            "kind": "commentary_sources",
            "sources": [{**entry, "source_id": "sealed", "effective_dates": ["2026-07-01", SEALED]}],
        }
    else:
        data = {
            "editions": [
                {"effective_date": SEALED, "documents": [{**entry, "kind": "commentary_pdf"}]}
            ]
        }
    manifest = tmp_path / "sealed-manifest.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    lib.models.installed = [package(tmp_path)]
    wanted = SEALED if selector == "--edition" else "sealed"

    assert parse_selected(tmp_path / "root", manifest, selector, wanted) == 1

    out, err = capsys.readouterr()
    assert out == ""
    assert "test material" in err and "sealed.pdf" not in err
    assert lib.built == []


def test_the_committed_2027_manifest_gives_this_diagnostic_nothing_to_open(
    lib, tmp_path, capsys
) -> None:
    """The manifests folder is read by default, and since 2026-12-09 it pins the BAG
    pre-publication for 2027 (``bag-al-2027.json``, its PDFs are git-ignored): Z4 test material."""
    assert liteparse_ocr.SEALED_FROM == SEALED
    lib.models.installed = [package(tmp_path)]

    code = run("parse", "--edition", SEALED, "--root", str(tmp_path), "--pages", "1",
               "--ocr-backend", NANO)  # fmt: skip

    out, err = capsys.readouterr()
    assert (code, out) == (1, "")
    assert "test material" in err
    assert lib.built == []
