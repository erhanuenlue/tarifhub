"""LiteParse with OCRia-nano-1: an opt-in, local OCR diagnostic beside the commentary pilot.

The pilot never imports this module and it changes nothing. It parses one PDF (a file, or a
commentary edition or source read from a manifest) with LiteParse and prints its report to stdout as
ASCII-only JSON bytes (every other character as a JSON escape), written past Python's text layer
so that they read as UTF-8 whatever encoding stdout is set to. The report holds every text item
and layout block (table cells, code and grid lines included; a merged table marked as
structurally incomplete) with its text, bounding box (PDF
points, top-left origin, ``[x0, top, x1, bottom]``) and 1-based source page; per page, the count
of OCR items, with a note that zero cannot tell skipped recognition from recognition that found no
text; the backend the parser reports it resolved; the liteparse version; and, for OCRia-nano-1, the
model directory, the
sixteen files with their pinned size and SHA-256, and the environment check. There is no output
option, and the report goes nowhere but stdout: redirect it into a new file under the git-ignored
``tools/commentary_rag/local/`` or outside the repository. Other writes: with either backend, a
parse captures liteparse's native stderr in a file from Python's ``tempfile.TemporaryFile`` in the
temporary directory (on macOS and Linux it keeps no name there, on Windows it does until it is
closed; it is gone when the parse ends) and then passes it on to stderr. The temporary directory
is the one ``TMPDIR`` (else ``TEMP``, else ``TMP``) names, resolved as the file system resolves
the name, through its links (a name it cannot follow, such as a missing folder before ``..``, is
refused); without any of them, the one Python chooses (where it may first write and remove a small
probe file). There is no fallback to another folder. With
OCRia-nano-1, a parse also copies the checked model package (about 72 MB) into a private folder from
``tempfile.mkdtemp`` there, which liteparse lists and, when it recognises a page, loads, and
removes it when the parse ends.
``pull`` downloads with ``HF_HOME`` naming an empty temporary directory and lets liteparse install
the model files into a staging folder inside the model directory, resolved first to the folder the
file system means (``.liteparse_ocr-pull-*``), removed when ``pull`` finishes or is refused.
A folder of these that cannot be removed (a permission, a read-only file system) is named on
stderr, and the run keeps its exit status. Each of these folders is named on stderr when it is
made, so that a run stopped before its cleanup (by SIGKILL, say) leaves a folder the user knows.
A SIGTERM stops a command through its cleanup and exits 143, but only once Python runs again:
during liteparse's native parse it takes effect when the parse returns. Importing liteparse writes
no bytecode
(``sys.dont_write_bytecode`` is set first), so no ``__pycache__`` lands in the environment it is
installed in.

liteparse is not a dependency of this repository. Run the tool in an ephemeral environment, from a
checkout that holds the git-ignored BAG PDFs (or name that checkout with ``--root``):

    uv run --no-project --with liteparse==2.21.4 python tools/commentary_rag/liteparse_ocr.py pull
    mkdir -p tools/commentary_rag/local &&
        out=$(mktemp -d tools/commentary_rag/local/liteparse-XXXXXX) &&
        uv run --no-project --with liteparse==2.21.4 python tools/commentary_rag/liteparse_ocr.py \\
        parse --edition 2021-07-01 --pages 3,4 --ocr-backend ocria-nano \\
        > "$out/2021-07-01-p3-4.json"

Each report goes into a new folder, so a repeat never overwrites an earlier one. The folder steps
are chained with the parse, so a failed ``mkdir`` or ``mktemp`` stops before the redirect; a
refused run (after a failed ``pull``, say) leaves its file empty and exits 1. A report that cannot
be written in full (a full disk, a closed pipe) also exits 1 and says so on stderr, with a buffered
stdout or an unbuffered one (``python -u``, ``PYTHONUNBUFFERED``); its file then holds part of the
report.

``uv run --with`` fetches liteparse when uv's cache lacks it, and ``uv --offline`` stops only uv's
own fetches. A parse without network was observed under the network-denying sandbox
(``sandbox-exec -p "(version 1)(allow default)(deny network*)" uv run --offline ...``), which no test
covers.

What the offline tests check (with liteparse replaced at its import seam): the backend must be
named (``--ocr-backend ocria-nano`` or ``none``, no Tesseract), and a parser that resolves another
backend is refused before it parses. The PDF an edition or a source ID names (a source ID tells two
commentaries of one date apart) must be the only one it names, be opened from ``--root`` one
component at a time, each found by its NFC form (a name saved in NFD too; names that differ only in
normalisation are refused) and none a link, and match its manifest's SHA-256, the report giving
the entry's source ID; a manifest that cannot be read, has neither a ``sources`` nor an
``editions`` list, or names a commentary path with a NUL is refused by name, and
so is a malformed ``editions`` section beside a valid ``sources`` section (with both sections
valid, the PDF comes from ``sources``). A commentary that a manifest lists as effective on or
after 2027-01-01 is Z4 test material (the frozen split's reserved slot, ADR-036): an edition or a
source ID that names one is refused before its file is opened. Both backends refuse any variable named ``DYLD_*``,
``LD_*``, ``PDFIUM_*``, ``ORT_*`` or ``LITEPARSE_*`` (but ``LITEPARSE_MODEL_DIR``), even empty,
before liteparse is imported.
The OCRia-nano path also refuses another platform than macOS arm64, an empty or relative
``LITEPARSE_MODEL_DIR`` and a model directory with a ``..`` component. It then uses one absolute model directory (``LITEPARSE_MODEL_DIR``, else
``$HOME/.cache/liteparse/models``), whose package is checked before liteparse is asked: a folder (not a
link to one) holding only folders and regular files, exactly the sixteen files pinned below, each read only when its size
matches its pin and then matching its SHA-256. A parse has liteparse list (and, when it
recognises a page, load) a private copy made from those checked bytes (ocria-nano 1.0.0, complete), removed afterwards, also after a
refusal. An OCR failure that liteparse reports only on native stderr (file descriptor 2 is
captured during the parse) refuses the run, and so do pages the request did not name or did not
get; the parser is always handed ``max_pages``. ``--ocr-backend none`` needs no model. ``pull``
refuses the platform, variable and directory cases before it calls liteparse's
pull, calls it for ``ocria-nano@1.0.0`` with a staging folder inside the model directory set as
liteparse's, ``HF_TOKEN`` removed unread (and not put back) and ``HF_HOME`` naming an empty
directory, and moves the package into
place only after its pins pass there (a refused download leaves no staging or package folder
behind); an occupied
package folder is checked instead and left in place, without that call. A PDF or manifest that is
not a regular file (a FIFO is refused without waiting) or does not start with ``%PDF-`` is refused
before a parser exists, and so is a capture of native stderr that cannot be set up, redirected
or put back (descriptor 2 then still leads into the capture file, so what liteparse wrote there,
that refusal and every later diagnostic go to the stderr the run started with). liteparse is
imported only when the package folder Python would import from is the ``liteparse`` folder beside
the first liteparse metadata on the import path, and that metadata says 2.21.4 (both read before
any of its code runs): another release, one without metadata, a package from another folder than
its metadata names (a checkout on PYTHONPATH without metadata of its own, say) or one that fails to
import exits 2 before either command acts. Whether that metadata is an installed wheel's, and the
files the wheel's, is not checked: a checkout ahead on the path with its own matching 2.21.4
metadata is imported like the installed release. A refusal
exits 1 with nothing on stdout. Diagnostics go to stderr: a closed file descriptor 2 is bound to the
null device before anything runs (diagnostics then go nowhere), a closed stdout is refused before
anything runs, and a report value JSON cannot carry (NaN, infinity) is refused, as is a document
liteparse returns without pages.

Supported workflow: one user, on their own account, with their own private temporary directory
(``TMPDIR``) and their own model directory, which no other account writes and no other process
changes during a run. Two cases outside it are documented limits, not handled (see
docs/agents/dev-tooling.md): another writer that changes the model directory between the check and
liteparse's own listing of it (``pull``, or a package found missing) can leave liteparse waiting on
``manifest.json``; and a ``TMPDIR`` that other accounts can write, without the sticky bit, lets one
of them replace the private copy's folder, so OCR could load unchecked files while the report says
the pins matched.

Limits, accepted and documented in docs/agents/dev-tooling.md; every other statement of this
docstring holds subject to them. A ``TMPDIR`` with a regular file before ``..`` depends on the
Python version: 3.13 refuses it, while 3.12's strict resolution steps past the file to its folder
although the file system itself refuses to follow that name, so the run then uses that folder. A
SIGTERM in the instant between making a temporary folder and naming it, or while a folder is being
removed, can leave that folder behind (in the user's own temporary or model directory; unnamed in
the first case). A SIGTERM that arrives while descriptor 2 is being put back stops the run (exit
143), and what the capture holds, and the termination message, are lost. A SIGTERM that arrives
while the report is being written ends the run by the signal itself, with part of the report on
stdout and nothing said on stderr. ``pull``'s temporary empty ``HF_HOME`` is not named. The
captured bytes are passed on as liteparse wrote them (UTF-8), so under a stderr encoding that is
not ASCII-compatible, such as UTF-16, they and what follows them may not decode. With none of
``TMPDIR``, ``TEMP`` or ``TMP`` set and no folder Python can write, a parse stops with a traceback
(exit 1), not a refusal; and a ``pull`` that cannot use its temporary directory can refuse with a
message that names the package folder instead. liteparse loads its recognizer's weights lazily,
for the whole document: the first selected page that reaches recognition loads them, so they stay
unloaded only if no selected page does; the package's table model (TableNet) is a separate matter,
which the parser loads on its own.

The weights have their own licence (OCRia-nano-1 Model License, a modified OpenRAIL-M): see
docs/agents/dev-tooling.md, and keep their output out of the corpus.

Exit codes: 0 done, 1 refused, 2 without liteparse 2.21.4 or on a usage error, 143 stopped by
SIGTERM (after the command's cleanup).
"""

from __future__ import annotations

import argparse
import errno
import hashlib
import importlib.util
import json
import os
import platform
import shutil
import signal
import stat
import sys
import tempfile
import unicodedata
from contextlib import nullcontext, suppress
from importlib import metadata
from pathlib import Path

# Bound by _load_liteparse() in main(), once the package's origin and version are checked (the
# tests replace them with stand-ins); liteparse is in no environment of the pilot.
LiteParse = ParseError = models = None

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
# From this date on a commentary is Z4 test material, never development material (the frozen
# split's reserved slot; holdout.py's SEALED_FROM is the product's copy of the date, ADR-036).
SEALED_FROM = "2027-01-01"
# A variable named with one of these prefixes could make the dynamic loader or liteparse load other
# native code (a PDFium or ONNX Runtime) or change the settings liteparse or ONNX Runtime run with
# (an inherited ORT_DISABLE_TELEMETRY=0 would keep ONNX Runtime's telemetry client on: liteparse
# turns it off only when the variable is unset), on either backend: present at all, even empty, it
# refuses the run. LITEPARSE_MODEL_DIR is the one exception, the model directory the OCRia-nano path
# resolves and checks. Prefixes, not a list, so that names no list foresaw are refused too.
LOADER_PREFIXES = ("DYLD_", "LD_", "PDFIUM_", "ORT_", "LITEPARSE_")
MODEL_DIR_VARIABLE = "LITEPARSE_MODEL_DIR"
CHECKED_VARIABLES = [
    "DYLD_*",
    "LD_*",
    "PDFIUM_*",
    "ORT_*",
    "LITEPARSE_* but LITEPARSE_MODEL_DIR",
]  # as the report names the check
COMMENTARY_KIND = "commentary_pdf"
ABSENT = object()  # a manifest key left out, which a present null is not
PIN = "2.21.4"  # the liteparse release this tool was checked against; main() refuses any other
PDF_HEADER = b"%PDF-"
# Opening a manifest path from a folder descriptor, one component at a time, without links.
FOLDER_DESCRIPTORS = os.open in os.supports_dir_fd and os.listdir in os.supports_fd
MODEL = "ocria-nano"
MODEL_VERSION = "1.0.0"  # the package liteparse 2.21.4 installs and pins file by file
BACKENDS = (MODEL, "none")
RUN = f"uv run --no-project --with liteparse=={PIN} python tools/commentary_rag/liteparse_ocr.py"
REFUSAL = (
    "liteparse_ocr needs liteparse, which no environment of this repository installs (by design)."
    f" Run it in an ephemeral environment instead:\n  {RUN} parse --edition 2021-07-01 --pages 3,4"
    " --ocr-backend ocria-nano"
)
# ocria-nano 1.0.0 as liteparse 2.21.4 installs it on macOS arm64, file by file (bytes, SHA-256),
# checked on 2026-11-28: the model files equal liteparse's release pins and Hugging Face's files at
# revision v1.0.0, the ONNX Runtime library equals liteparse's NuGet pin, LICENSE equals Hugging
# Face's git object, and manifest.json is the one liteparse's pull writes. Other platforms get
# other files (tablenet.onnx, another ONNX Runtime build), which nobody has checked here.
PLATFORM = ("darwin", "arm64")
PACKAGE = {
    "LICENSE": (
        18383,
        "f1cee1fc810a9ba0553df347ca1238eb43efb4c9c87f590a8b17a06af6dcfd46",
    ),
    "det.meta.json": (
        17,
        "ada6b3c5de0800eb43fa81dbec714d47cd2a712a22952ef23cf38c805b27350e",
    ),
    "det.onnx": (
        347580,
        "70ea641d74c4d7d3acb734002cc1507350d8350ad44aeedc6f8ac6017dbcff7a",
    ),
    "manifest.json": (
        65,
        "60671d4fa7fae946d76bb8679c69b1377f2a6e165c66ffe8b6e25100c667346e",
    ),
    "rec_cjk.charset.json": (
        43274,
        "0e48eca81c1c0afa5a3e081fdf5fcbdc669e746e7e0a7f264e85ac76c496035b",
    ),
    "rec_cjk.onnx": (
        5077778,
        "ad7154b54a549dbfead48dd49142bcc76ee168cb0cd874f6efacab543f0b9262",
    ),
    "rec_latin.charset.json": (
        4933,
        "d386eea5691a4f3d9e40f48a3979cf859caf626c3ec43214c7911a713e1f4ed0",
    ),
    "rec_latin.onnx": (
        943530,
        "7ac8f6815b4b127f244c14f86c51f65224c82e022c1ee71f867f2be955be4da4",
    ),
    "rec_rtl.charset.json": (
        1876,
        "8ad9b8f6c1bdc17b42a2351948e84a73c487f5bed7f783bc5e8474efad126a80",
    ),
    "rec_rtl.meta.json": (
        20,
        "31fd2893cc4d48ec50b4b21a1f113f527ae9a4ac1b3ea395b0cc5969f56d46b5",
    ),
    "rec_rtl.onnx": (
        2842451,
        "9ccee36bb07b81ef310c6b50e707adabe8c6b92caea61105213686ea8977f4cf",
    ),
    "rec_world.charset.json": (
        11602,
        "ebfd39142cec3f267eda2b81b42966ac9b0f73841a52285770f4db40a016d689",
    ),
    "rec_world.onnx": (
        3913987,
        "c57d01a945d741886d356bdedc636f0572d0810c6a7c2f26dbb9ce0466b92220",
    ),
    "router.onnx": (
        159029,
        "daccb2e3ce3891b7cb95037ada3861e05fd288d7678d2a1e662d9483e04dd361",
    ),
    "runtime/libonnxruntime.dylib": (
        44830288,
        "2685dc296147c47b0dbd8e0615547b12fc0c445d158d1f374cbd0705d9626fdc",
    ),
    "tablenet.bin": (
        17084482,
        "27b5f3ff2d6842d397a21954026b1e6411e8b35085b0b32c616e67e33852d1b4",
    ),
}
# What a page's ocr_items can show, said in every parse report.
OCR_ITEMS_NOTE = (
    "ocr_items counts a page's text items that carry an OCR confidence. Above zero, recognition"
    " ran on that page; zero shows nothing either way: it cannot tell a page whose recognition was"
    " skipped from one where recognition ran and found no text."
)
# What the output reports of the parser's resolved configuration (output key: config field).
# liteparse reports only an explicit table model; the one ocria-nano brings is not shown there.
REPORTED = {
    "ocr_enabled": "ocr_enabled",
    "ocr_backend": "ocr_backend",
    "dpi": "dpi",
    "table_model_override": "table_model",
    "ocr_failure_fatal": "ocr_failure_fatal",
    "target_pages": "target_pages",
}


class Refused(RuntimeError):
    """The run cannot go ahead: bad input or output, the model, or a parser that disagrees."""


class Terminated(BaseException):
    """SIGTERM during a command (a timeout, say), raised in the main thread so that the command's
    finally blocks remove what it made; main() then exits 143 (128 + SIGTERM). A BaseException,
    so that no except clause meant for errors stops it."""


def _on_sigterm(signum: int, frame: object) -> None:
    raise Terminated


def page_list(text: str) -> list[int]:
    """``--pages``: comma-separated 1-based page numbers, returned sorted and once each."""

    try:
        pages = {int(part) for part in text.split(",") if part.strip()}
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"not a list of page numbers: {text!r}"
        ) from exc
    if not pages or min(pages) < 1:
        raise argparse.ArgumentTypeError(f"pages are numbered from 1: {text!r}")
    return sorted(pages)


def liteparse_version() -> str:
    """The version of the first liteparse distribution metadata on the import path, when the
    liteparse imported comes from the folder that metadata names (a checkout on PYTHONPATH without
    metadata of its own can shadow the package); otherwise a description that is no version, so
    that the version check refuses it."""

    dist = metadata.distribution("liteparse")
    own = Path(dist.locate_file("liteparse")).resolve()
    imported = getattr(sys.modules.get("liteparse"), "__file__", None)
    if imported is None or Path(imported).parent.resolve() != own:
        return f"{dist.version} imported from outside its distribution ({imported})"
    return dist.version


def this_platform() -> tuple[str, str]:
    """The operating system and machine, as the pins name them."""

    return sys.platform, platform.machine()


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fd_bytes(fd: int, path: Path, *, pdf: bool) -> bytes:
    """The bytes of the file open as ``fd``, which is closed here: it must be a regular file, and
    for a PDF its first bytes are checked before the rest is read (liteparse converts other
    formats, an image into a one-page document, and would number the pages of the conversion,
    not the source's). An OSError passes on to the caller."""

    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Refused(f"{path}: not a regular file")
        with os.fdopen(fd, "rb") as handle:
            fd = -1  # the handle closes it
            head = handle.read(len(PDF_HEADER)) if pdf else b""
            if pdf and head != PDF_HEADER:
                raise Refused(
                    f"{path}: not a PDF (it does not start with %PDF-); liteparse would convert"
                    " it and number the pages of the conversion"
                )
            return head + handle.read()
    finally:
        if fd >= 0:
            os.close(fd)


def _regular_bytes(path: Path, *, pdf: bool) -> bytes:
    """A regular file's bytes (see _fd_bytes), opened without waiting (a FIFO would wait for a
    writer). An OSError passes on to the caller."""

    return _fd_bytes(os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)), path, pdf=pdf)


def _read(path: Path) -> bytes:
    """A PDF's bytes (see _regular_bytes), or Refused."""

    try:
        return _regular_bytes(path, pdf=True)
    except OSError as exc:
        raise Refused(
            f"{path}: {exc.strerror} (the BAG PDFs are git-ignored; --root names the"
            " checkout that holds them)"
        ) from exc


def _is_link(name: str, folder: int) -> bool:
    """Whether the entry name in the folder open as folder is a link (macOS refuses a linked
    folder opened with O_NOFOLLOW as not a directory, not as a loop)."""

    try:
        return stat.S_ISLNK(os.stat(name, dir_fd=folder, follow_symlinks=False).st_mode)
    except OSError:
        return False


def _read_under(root: Path, relative: str) -> tuple[Path, bytes]:
    """The PDF a manifest path names under ``root``, opened from an open descriptor of ``root`` one
    component at a time. Each name is matched among its folder's entries by its Unicode NFC form,
    as the corpus loader does (ADR-021): a name macOS saved in NFD is found on any file system,
    case must match, and names that differ only in normalisation are refused. No component may be
    a link: none is followed, so none introduced after a check can lead outside ``root``. The file
    is read as _fd_bytes reads it. A path that is absolute or steps through ``.`` or ``..`` is
    refused, and so is every manifest path on a platform that cannot open relative to a folder
    descriptor."""

    parts = relative.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise Refused(f"{relative}: not a plain relative path, so it could lead outside --root")
    if not FOLDER_DESCRIPTORS:
        raise Refused(f"{relative}: this platform cannot open it from --root without following links")
    hint = "(the BAG PDFs are git-ignored; --root names the checkout that holds them)"
    try:
        fd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    except OSError as exc:
        raise Refused(f"{root}: {exc.strerror} {hint}") from exc
    path = root
    try:
        for index, part in enumerate(parts):
            wanted = unicodedata.normalize("NFC", part)
            try:
                names = os.listdir(fd)
            except OSError as exc:
                raise Refused(f"{relative}: {path} cannot be listed ({exc.strerror})") from exc
            matches = [name for name in names if unicodedata.normalize("NFC", name) == wanted]
            if len(matches) > 1:
                raise Refused(
                    f"{relative}: {len(matches)} entries in {path} differ only in Unicode"
                    " normalisation; keep one"
                )
            if not matches:
                raise Refused(f"{relative}: not found under {root} {hint}")
            path = path / matches[0]
            last = index == len(parts) - 1
            kind = getattr(os, "O_NONBLOCK", 0) if last else getattr(os, "O_DIRECTORY", 0)
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | kind
            try:
                child = os.open(matches[0], flags, dir_fd=fd)
            except OSError as exc:
                if exc.errno == errno.ELOOP or _is_link(matches[0], fd):
                    raise Refused(
                        f"{relative}: {path} is a symbolic link; the manifest must name the file"
                        " itself, inside --root"
                    ) from exc
                raise Refused(f"{path}: {exc.strerror}") from exc
            os.close(fd)
            fd = child
        owned, fd = fd, -1
        try:
            return path, _fd_bytes(owned, path, pdf=True)
        except OSError as exc:
            raise Refused(f"{path}: {exc.strerror}") from exc
    finally:
        if fd >= 0:
            os.close(fd)


def _sources(section: object) -> list[tuple]:
    if not isinstance(section, list):
        raise ValueError("the sources section is not a list")
    return [
        (s["path"], s["sha256"], s["effective_dates"], s.get("source_id", ABSENT))
        for s in section
    ]


def _editions(section: object) -> list[tuple]:
    if not isinstance(section, list) or not all(
        isinstance(e, dict) and isinstance(e.get("documents"), list) for e in section
    ):
        raise ValueError("the editions section is not a list of editions with documents")
    return [
        (d["path"], d["sha256"], [e["effective_date"]], ABSENT)
        for e in section
        for d in e["documents"]
        if d["kind"] == COMMENTARY_KIND
    ]


def _checked(name: str, listed: list[tuple]) -> list[tuple]:
    if not all(
        isinstance(path, str)
        and "\x00" not in path
        and isinstance(digest, str)
        and isinstance(dates, list)
        and (source_id is ABSENT or isinstance(source_id, str))
        for path, digest, dates, source_id in listed
    ):
        raise ValueError(
            f"in the {name} section, a path (an embedded NUL included), SHA-256, list of"
            " effective dates or source ID is malformed"
        )
    return listed


def documents(data: dict) -> list[dict]:
    """A manifest's commentary PDFs, from ``sources[]`` (with each ``source_id``, None where it
    is missing) or from ``editions[].documents[]`` (no source ID).

    ``data`` is the manifest as ``json.loads`` decodes it, so of a repeated key only the last value
    is here. ``sources`` and ``editions``, whichever ``data`` holds, are each checked by their own
    structure, so a valid ``sources`` section cannot hide an ``editions`` section that fails its
    checks; when both are present and valid, the PDFs come from ``sources``. Documents of other
    kinds are checked only for having a ``kind``; the values of the dates are not checked. A
    manifest without either section, or whose structure fails, raises ValueError, KeyError or
    TypeError, each of which the manifest reader refuses by name.
    """

    if not isinstance(data, dict) or not ("sources" in data or "editions" in data):
        raise ValueError("neither a sources nor an editions section")
    readers = {"sources": _sources, "editions": _editions}
    sections = {
        name: _checked(name, read(data[name]))
        for name, read in readers.items()
        if name in data
    }
    listed = sections["sources"] if "sources" in sections else sections["editions"]
    return [
        {
            "path": path,
            "sha256": digest,
            "editions": dates,
            "source_id": None if source_id is ABSENT else source_id,
        }
        for path, digest, dates, source_id in listed
    ]


def _manifest_documents(manifest: Path) -> list[dict]:
    try:
        return documents(json.loads(_regular_bytes(manifest, pdf=False).decode("utf-8")))
    # RecursionError: nested past the JSON parser's depth, a manifest that cannot be read
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as exc:
        raise Refused(
            f"{manifest}: not a readable manifest ({type(exc).__name__}: {exc})"
        ) from exc


def pdf_input(args: argparse.Namespace) -> tuple[dict, bytes]:
    """The PDF to parse, read once from a regular file and refused unless it starts with %PDF-;
    the file an edition or source ID names is opened from --root without following a link (see
    _read_under), and its bytes must match the manifest's SHA-256."""

    if args.pdf is not None:
        content = _read(args.pdf)
        return {
            "path": str(args.pdf),
            "sha256": _sha256(content),
            "edition": None,
            "source_id": None,
        }, content
    manifests = args.manifest or sorted((REPO / "data" / "manifests").glob("*.json"))
    chosen = (
        f"edition {args.edition}"
        if args.edition is not None
        else f"source ID {args.source_id}"
    )
    found = []
    for manifest in manifests:
        matching = [
            doc
            for doc in _manifest_documents(manifest)
            if (
                args.edition in doc["editions"]
                if args.edition is not None
                else doc["source_id"] == args.source_id
            )
        ]
        # Two records of one manifest for the edition, or under the source ID, are that
        # manifest's own ambiguity, whatever file they name: refused, in the words used before
        # manifests were read together, before records of different manifests are compared.
        if len(matching) > 1:
            raise Refused(
                f"{chosen}: {len(matching)} commentary PDFs in {manifest.name}, expected one"
            )
        found += matching
    # Test material is not a development tool's to open, whichever manifest pins it: the
    # manifests folder is read by default, and it lists the pre-publication for 2027.
    if any(
        isinstance(date, str) and date >= SEALED_FROM
        for doc in found
        for date in doc["editions"]
    ):
        raise Refused(
            f"{chosen}: a commentary effective from {SEALED_FROM} on is test material, which "
            "this diagnostic does not open"
        )
    # One PDF that several manifests name (a product manifest lists an edition's commentary, and
    # its intake record names the same file for the same date) is one commentary: the same path
    # pinned by the same SHA-256. Another path or another SHA-256 is another PDF.
    pdfs = {(doc["path"], doc["sha256"]) for doc in found}
    if len(pdfs) != 1:
        names = ", ".join(manifest.name for manifest in manifests)
        raise Refused(
            f"{chosen}: {len(pdfs)} commentary PDFs in {names}, expected one"
        )
    # its source ID is the one the manifests give it: none where none does or where they differ
    ids = {doc["source_id"] for doc in found} - {None}
    entry = {**found[0], "source_id": ids.pop() if len(ids) == 1 else None}
    _, content = _read_under(args.root, entry["path"])
    digest = _sha256(content)
    if digest != entry["sha256"]:
        raise Refused(
            f"{entry['path']}: SHA-256 {digest}, the manifest pins {entry['sha256']}"
        )
    return {
        "path": entry["path"],
        "sha256": digest,
        "edition": args.edition,
        "source_id": entry["source_id"],
    }, content


def check_variables() -> None:
    """Refuse, on either backend, any variable that could change the native code or the settings
    liteparse runs with: named DYLD_*, LD_*, PDFIUM_*, ORT_* or LITEPARSE_* (but
    LITEPARSE_MODEL_DIR), present at all, even empty."""

    present = sorted(
        name
        for name in os.environ
        if name.startswith(LOADER_PREFIXES) and name != MODEL_DIR_VARIABLE
    )
    if present:
        raise Refused(
            f"{', '.join(present)} set (any DYLD_*, LD_*, PDFIUM_*, ORT_* or LITEPARSE_* variable"
            " but LITEPARSE_MODEL_DIR, even empty): the dynamic loader, liteparse or ONNX Runtime"
            " could load native code this run does not report, or change its settings; unset it"
        )


def check_runtime_environment() -> Path:
    """Check what the OCRia-nano path needs before anything else, and return the one absolute
    model directory of this run.

    Refused (after check_variables): another platform than the pins cover; an empty or relative
    LITEPARSE_MODEL_DIR; a model directory with a ``..`` component, since pull would make the folder
    before it and leave it behind, and one name must mean one folder for both commands. Without
    LITEPARSE_MODEL_DIR, the folder is liteparse's default under an absolute HOME.
    Written back to LITEPARSE_MODEL_DIR, the folder is the one liteparse then lists (a parse then
    points it at its private copy).
    """

    if this_platform() != PLATFORM:
        raise Refused(
            f"the asset pins of {MODEL} {MODEL_VERSION} are verified for macOS arm64"
            f" only, not for {' '.join(this_platform())}"
        )
    if "LITEPARSE_MODEL_DIR" in os.environ:
        value = os.environ["LITEPARSE_MODEL_DIR"]
        if not value or not os.path.isabs(value):
            raise Refused(
                f"LITEPARSE_MODEL_DIR is {value!r}: it must name an absolute folder, the one"
                " this run checks and liteparse lists"
            )
        folder = Path(value)
    else:
        home = os.environ.get("HOME", "")
        if not os.path.isabs(home):
            raise Refused(
                "neither LITEPARSE_MODEL_DIR nor an absolute HOME is set: set"
                " LITEPARSE_MODEL_DIR to an absolute folder"
            )
        folder = Path(home) / ".cache" / "liteparse" / "models"
    if ".." in folder.parts:
        raise Refused(
            f"the model directory {folder} has a '..' component: pull would make the folder"
            " before it and leave it behind; name the folder without '..'"
        )
    os.environ["LITEPARSE_MODEL_DIR"] = str(folder)  # liteparse reads this very folder
    return folder


def _package_files(package: Path) -> list[str]:
    """The relative paths of the regular files in a package folder, refused when the folder is not
    itself a folder (a link to one included: its files could pass their pins from elsewhere) or
    holds anything but folders and regular files (a FIFO, a link, a device): liteparse's
    models.list() reads its manifest.json unchecked, and a FIFO would make it wait."""

    def unreadable(exc: OSError) -> None:
        raise Refused(f"{exc.filename}: {exc.strerror}") from exc

    try:
        root = package.lstat().st_mode
    except OSError as exc:
        raise Refused(f"{package}: {exc.strerror}") from exc
    if not stat.S_ISDIR(root):
        raise Refused(
            f"{package}: not a folder (a link to one counts as none); {MODEL} must be installed"
            f" in {package.parent} itself"
        )
    files = []
    for top, folders, names in os.walk(package, onerror=unreadable):  # follows no link
        for name in folders + names:
            path = Path(top, name)
            try:
                mode = path.lstat().st_mode
            except OSError as exc:
                raise Refused(f"{path}: {exc.strerror}") from exc
            if stat.S_ISREG(mode):
                files.append(path.relative_to(package).as_posix())
            elif not stat.S_ISDIR(mode):
                raise Refused(
                    f"{path}: not a regular file or folder; {MODEL} in {package} does not match"
                    " its pins"
                )
    return sorted(files)


def _hash_pinned(path: Path, size: int, copy: Path | None) -> tuple[int, str | None]:
    """Size and SHA-256 of a regular file, read only when its size is the pinned one (opened
    without waiting, read in chunks, never past one byte more than the pin); with ``copy``, the
    bytes read are written there too."""

    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise Refused(f"{path}: not a regular file or folder; {MODEL} does not match its pins")
        if info.st_size != size:
            return info.st_size, None
        digest = hashlib.sha256()
        read = 0
        with os.fdopen(fd, "rb") as handle:
            fd = -1  # the handle closes it
            if copy is not None:
                copy.parent.mkdir(parents=True, exist_ok=True)
            with copy.open("xb") if copy is not None else nullcontext() as sink:
                while chunk := handle.read(min(1 << 20, size + 1 - read)):
                    digest.update(chunk)
                    read += len(chunk)
                    if sink is not None:
                        sink.write(chunk)
        return read, digest.hexdigest()
    finally:
        if fd >= 0:
            os.close(fd)


def _listed(where: Path) -> object:
    """The ocria-nano package liteparse lists while LITEPARSE_MODEL_DIR names ``where``, refused
    unless it lies in ``where``, is complete and is version 1.0.0."""

    found = [entry for entry in models.list() if entry.name == MODEL]
    if not found:
        raise Refused(
            f"{MODEL} is not installed in {where}; install it once with: {RUN}"
            " pull. No fallback: no other OCR engine runs instead"
        )
    entry = found[0]
    if Path(entry.path) != where / MODEL:
        raise Refused(
            f"liteparse lists {MODEL} in {entry.path}, not in {where / MODEL}, the folder this"
            " run resolved and checks"
        )
    if not entry.complete:
        raise Refused(f"{MODEL} in {entry.path} is incomplete; remove it, then run {RUN} pull")
    if entry.version != MODEL_VERSION:
        raise Refused(
            f"{MODEL} {entry.version} is installed; the asset pins are for"
            f" {MODEL_VERSION}"
        )
    return entry


def installed_model(folder: Path, copy_to: Path | None = None) -> dict:
    """The ocria-nano package in ``folder``, checked file by file before liteparse is asked about
    it: only folders and regular files, exactly the pinned names, each read only when its size is
    the pinned one and hashed in chunks. With ``copy_to``, the checked bytes are copied there as
    they are read, and liteparse lists the copy (LITEPARSE_MODEL_DIR is set to it; the caller
    restores it). Refused unless liteparse then lists the package where it was checked, complete
    and at version 1.0.0."""

    package = folder / MODEL
    if not os.path.lexists(package):
        _listed(folder)  # refuses: not installed there, or listed elsewhere
    present = _package_files(package)
    missing, extra = (
        sorted(set(PACKAGE) - set(present)),
        sorted(set(present) - set(PACKAGE)),
    )
    if missing or extra:
        raise Refused(
            f"{MODEL} in {package} does not match its pins: missing {missing or 'none'},"
            f" not pinned {extra or 'none'}"
        )
    files = []
    for name in sorted(PACKAGE):
        size, digest = PACKAGE[name]
        copy = copy_to / MODEL / name if copy_to is not None else None
        try:
            found, sha = _hash_pinned(package / name, size, copy)
        except OSError as exc:
            raise Refused(f"{package / name}: {exc.strerror}") from exc
        if found != size or sha != digest:
            raise Refused(
                f"{MODEL} file {name}: {found} bytes, SHA-256 {sha or 'not read'};"
                f" its pin is {size} bytes, {digest}"
            )
        files.append({"file": name, "bytes": size, "sha256": digest})
    if copy_to is not None:
        os.environ["LITEPARSE_MODEL_DIR"] = str(copy_to)
    entry = _listed(copy_to or folder)
    # only what was checked on disk and in the environment, never which runtime was loaded
    return {
        "name": entry.name,
        "version": entry.version,
        "directory": str(folder),
        "path": str(package),
        "complete": entry.complete,
        "assets_match_pins": True,
        "private_copy": copy_to is not None,
        "environment": {"refused_if_set": CHECKED_VARIABLES, "set": []},
        "files": files,
    }


def options(backend: str, pages: list[int] | None) -> dict:
    """The LiteParse settings this tool chooses for one backend; the others keep liteparse's
    defaults."""

    chosen = {
        "output_format": "json",
        "extract_blocks": True,
        "extract_text_metadata": True,
        "quiet": True,
        # liteparse 2.21.4 otherwise returns at most 1,000 pages when no target pages are set
        "max_pages": sys.maxsize,
    }
    if pages:
        chosen["target_pages"] = ",".join(map(str, pages))
    if backend == MODEL:
        return {
            **chosen,
            "ocr_enabled": True,
            "ocr_backend": MODEL,
            "ocr_failure_fatal": True,
        }
    # OCR off. The backend setting is inert then, but naming one keeps an installed ocria-nano
    # package from becoming the resolved backend, which would bring its table model along.
    return {**chosen, "ocr_enabled": False, "ocr_backend": "tesseract"}


def _box(x: float, y: float, width: float, height: float) -> list[float]:
    return [x, y, x + width, y + height]


def _rect(rect: object) -> list[float] | None:
    return None if rect is None else _box(rect.x, rect.y, rect.width, rect.height)


def _cells(cells: list | None, number: int) -> list[dict] | None:
    if cells is None:
        return None
    return [
        {
            "page": number,
            "text": cell.text,
            "bbox": _rect(cell.bbox),
            "text_items": list(cell.text_item_indices),
        }
        for cell in cells
    ]


def _structure(kind: str) -> dict:
    """``{"structure_complete": False}`` for a merged table, nothing for any other block.

    liteparse 2.21.4's Python binding gives a merged table as rows of cells only: its LayoutBlock
    has no field for header rows and its LayoutCell none for a row or column span. So which rows
    are headers, and which columns or rows a cell covers, is not in the report, and the block says
    so instead of passing for a complete table.
    """

    return {"structure_complete": False} if kind == "merged_table" else {}


def page_record(page: object) -> dict:
    """One parsed page: its text items and blocks (every field of liteparse's LayoutBlock, table
    cells with their boxes, a merged table marked as structurally incomplete), each carrying the
    page's source number."""

    number = page.page_num
    items = [
        {
            "page": number,
            "text": item.text,
            "bbox": _box(item.x, item.y, item.width, item.height),
            "confidence": item.confidence,  # None for native PDF text; OCR output carries one
            "font": {
                "name": item.font_name,
                "size": item.font_size,
                "height": item.font_height,
                "weight": item.font_weight,
            },
        }
        for item in page.text_items
    ]
    blocks = [
        {
            "page": number,
            "kind": block.kind,
            "level": block.level,
            "bold": block.bold,
            "italic": block.italic,
            "ordered": block.ordered,
            "marker": block.marker,
            "text": block.text,
            "lines": None if block.lines is None else list(block.lines),
            "lang": block.lang,
            "header": _cells(block.header, number),
            "rows": None
            if block.rows is None
            else [_cells(row, number) for row in block.rows],
            "id": block.id,
            "format": block.format,
            "bbox": _rect(block.bbox),
            # indices into this page's text_items
            "text_items": list(block.text_item_indices),
            **_structure(block.kind),
        }
        for block in page.blocks or []
    ]
    return {
        "page": number,
        "page_label": page.page_label,
        "width": page.width,
        "height": page.height,
        "ocr_items": sum(i["confidence"] is not None for i in items),
        "text_items": items,
        "blocks": blocks,
    }


def resolved_config(parser: object) -> object:
    """The parser's resolved settings, as liteparse itself reports them.

    ``LiteParse.get_config()`` fails in liteparse 2.21.4 (AttributeError: its native config has no
    ``keep_clipped_text``), so this reads the native config object that get_config() reads; it
    exposes every value the output reports, among them the resolved ``ocr_backend``.
    """

    return parser._native.config


def _temporary_folder() -> str:
    """The folder for this run's temporary files and folders: the one TMPDIR (else TEMP, else TMP)
    names, resolved as the file system resolves the name, through each link before a ``..``
    (Python's own lookup collapses ``..`` first, which after a link is another folder), and refused
    when the file system cannot follow it (a missing folder before ``..``, say); without any of
    them, the folder Python chooses. The stderr capture, the private model copy and pull's empty
    HF_HOME are made there (pull's staging folder is made in the model directory), so there is no
    fallback to another folder: one that cannot be written refuses the run."""

    for name in ("TMPDIR", "TEMP", "TMP"):
        value = os.environ.get(name)
        if value:
            try:
                return os.path.realpath(value, strict=True)
            except OSError as exc:
                raise Refused(
                    f"{name} is {value!r}, which the file system cannot follow ({exc.strerror}):"
                    " it must name an existing folder for this run's temporary files"
                ) from exc
    return tempfile.gettempdir()


def parse_watching_stderr(parser: object, content: bytes) -> tuple[object, list[str]]:
    """Parse ``content`` with file descriptor 2 captured, and return the result with liteparse's
    OCR failure lines.

    liteparse 2.21.4 reports a page whose OCR failed only there (``[ocr] failed for page N: ...``
    for the first, then ``[ocr] k/n page(s) failed OCR; continuing with partial results``), not to
    Python, and returns the page anyway; every ``[ocr] `` line it prints is such a failure. What
    was captured is passed on to stderr. When file descriptor 2 cannot be put back, it still leads
    into the capture file: what liteparse wrote there is passed on to the stderr the run started
    with, and Python's stderr, when it wrote to descriptor 2, writes there from then on, so that
    the refusal and what follows it are not lost.
    """

    if sys.stderr is not None:
        sys.stderr.flush()
    scratch = _temporary_folder()
    try:
        sink = tempfile.TemporaryFile(dir=scratch)  # made before stderr is touched
    except OSError as exc:
        raise Refused(
            f"no temporary file for liteparse's native stderr in {scratch}: {exc.strerror}"
        ) from exc
    with sink:
        try:
            saved = os.dup(2)
        except OSError as exc:
            raise Refused(f"stderr cannot be captured: {exc.strerror}") from exc
        try:
            os.dup2(sink.fileno(), 2)
        except OSError as exc:
            os.close(saved)
            raise Refused(f"stderr cannot be captured: {exc.strerror}") from exc
        try:
            result = parser.parse(content)
        finally:
            try:
                os.dup2(saved, 2)
            except OSError as exc:
                # descriptor 2 still leads into the capture file, which goes with this parse: what
                # liteparse wrote there goes to the stderr the run started with (saved), and so does
                # Python's stderr from now on, when it wrote to descriptor 2
                _pass_on(sink, saved)
                if not _adopt_as_stderr(saved):
                    os.close(saved)
                raise Refused(
                    f"stderr could not be put back after the parse: {exc.strerror}"
                ) from exc
            os.close(saved)
            sink.seek(0)
            native = sink.read().decode("utf-8", "replace")
            if sys.stderr is not None:
                sys.stderr.write(native)
    return result, [line for line in native.splitlines() if line.startswith("[ocr] ")]


def _remove(folder: Path) -> None:
    """Remove a folder this run made (the private model copy, a staging folder) as far as it goes,
    and name it on stderr when it stays, since it can hold up to about 72 MB of model files.

    The run keeps its exit status: a parse or pull that succeeded still exits 0 with its report,
    which is complete (what stays takes disk space in the user's own folders), and a refused one
    still exits 1.
    """

    try:
        shutil.rmtree(folder)
    except OSError as exc:
        shutil.rmtree(folder, ignore_errors=True)  # whatever else can go
        if os.path.lexists(folder):
            _say(
                f"liteparse_ocr: {folder} could not be removed ({exc.strerror or exc}); it can"
                " hold up to about 72 MB of model files, remove it by hand"
            )


def parse(args: argparse.Namespace) -> dict:
    """Parse the requested pages with the requested backend, or refuse. On the OCRia-nano path
    liteparse lists a private copy of the model package, made from the bytes that passed the pins
    and removed after the parse, and loads the model from there when it recognises a page, so OCR
    uses what was checked."""

    check_variables()
    folder = check_runtime_environment() if args.ocr_backend == MODEL else None
    source, content = pdf_input(args)
    if folder is None:
        return _parse(args, source, content, None)
    scratch = _temporary_folder()
    try:
        private = Path(tempfile.mkdtemp(prefix="liteparse_ocr-model-", dir=scratch))
    except OSError as exc:
        raise Refused(f"no private folder for the model copy in {scratch}: {exc.strerror}") from exc
    try:
        _say(
            f"liteparse_ocr: the model copy of this parse is in {private}, removed when the parse"
            " ends (by hand if the run is killed)"
        )
        return _parse(args, source, content, installed_model(folder, copy_to=private))
    finally:
        os.environ["LITEPARSE_MODEL_DIR"] = str(folder)
        _remove(private)


def _parse(args: argparse.Namespace, source: dict, content: bytes, model: dict | None) -> dict:
    """The parse itself, with the model package (if any) already checked."""

    parser = LiteParse(**options(args.ocr_backend, args.pages))
    config = resolved_config(parser)
    backend = config.ocr_backend if config.ocr_enabled else "none"
    if backend != args.ocr_backend:
        raise Refused(
            f"--ocr-backend {args.ocr_backend} was requested and liteparse resolved"
            f" {backend}: no fallback, nothing was parsed"
        )
    try:
        result, failures = parse_watching_stderr(parser, content)
    except ParseError as exc:
        raise Refused(f"liteparse could not parse {source['path']}: {exc}") from exc
    if failures:
        raise Refused(
            f"liteparse reported failed OCR ({' / '.join(failures)}); it returns such"
            " a page anyway, as if it had no text, so no report is written"
        )
    if not result.pages:
        raise Refused(f"liteparse returned no pages for {source['path']}: nothing was parsed")
    numbers = sorted(page.page_num for page in result.pages)
    expected = args.pages or list(range(1, result.total_pages + 1))
    if numbers != expected:
        raise Refused(
            f"liteparse returned pages {numbers} for pages {expected}: the text cannot"
            " be attributed to its source page"
        )
    return {
        "tool": "liteparse_ocr",
        "liteparse_version": liteparse_version(),
        "requested_backend": args.ocr_backend,
        "backend": backend,
        "library_config": {
            key: getattr(config, field) for key, field in REPORTED.items()
        },
        "model": model,
        "source": {**source, "total_pages": result.total_pages},
        "ocr_items_note": OCR_ITEMS_NOTE,
        "pages": [page_record(page) for page in result.pages],
    }


def pull() -> dict:
    """Install ocria-nano through liteparse's checked pull, the only command that downloads, then
    check the installed files against the pins.

    The model repository is public. liteparse would send HF_TOKEN, or the token stored under
    HF_HOME, so the pull runs without the first (removed from this process's environment without
    its value being read, and not put back: the process ends with it) and with the second naming an
    empty directory (put back afterwards).
    What could not be verified afterwards (a variable, the platform, the model directory) is
    refused before anything is downloaded. An installed package is checked and left in place:
    liteparse's pull removes it before it moves the new one in, and a fallback runtime it may
    download would fail the pins. The model directory (a name without ``..``, see
    check_runtime_environment) is made through the name as given, so that the file system follows
    each link in it as a later parse with that name does (a name it cannot follow, such as a file
    where a folder must be, is refused before anything is downloaded), and then resolved to that
    folder: the staging folder is made, pulled into, checked, moved from and removed there, and
    the report names it.
    """

    check_variables()
    named = check_runtime_environment()
    # made through the name, so that the file system follows each link in it, then resolved to the
    # folder it made: the staging folder and the report use that one folder
    try:
        named.mkdir(parents=True, exist_ok=True)
        folder = Path(os.path.realpath(named, strict=True))
    except OSError as exc:
        raise Refused(f"{named}: {exc.strerror}; nothing was downloaded") from exc
    os.environ["LITEPARSE_MODEL_DIR"] = str(folder)
    package = folder / MODEL
    if os.path.lexists(package):
        try:
            model = installed_model(folder)
        except Refused as exc:
            raise Refused(
                f"pull leaves {package} as it is, since it fails the check ({exc}): remove it,"
                " then pull"
            ) from exc
        _say(f"{MODEL} in {package} matches its pins; nothing was downloaded")
        return {
            "tool": "liteparse_ocr",
            "liteparse_version": liteparse_version(),
            "model": model,
        }
    try:
        stage = Path(tempfile.mkdtemp(prefix=".liteparse_ocr-pull-", dir=folder))
    except OSError as exc:
        raise Refused(f"{folder}: {exc.strerror}; nothing was downloaded") from exc
    with suppress(KeyError):  # removed unread, and not put back
        del os.environ["HF_TOKEN"]
    home = os.environ.pop("HF_HOME", None)
    try:
        _say(
            f"liteparse_ocr: pull stages the download in {stage}, removed when pull ends (by hand"
            " if the run is killed)"
        )
        with tempfile.TemporaryDirectory(dir=_temporary_folder()) as empty:
            os.environ["HF_HOME"] = empty
            os.environ["LITEPARSE_MODEL_DIR"] = str(stage)
            models.pull(f"{MODEL}@{MODEL_VERSION}")
        installed_model(stage)  # the pins, checked before anything reaches the model directory
        os.rename(stage / MODEL, package)
    except RuntimeError as exc:
        raise Refused(f"the pull failed: {exc}") from exc
    except OSError as exc:
        raise Refused(f"{package}: {exc.strerror}; the download was not moved there") from exc
    finally:
        os.environ["LITEPARSE_MODEL_DIR"] = str(folder)
        os.environ.pop("HF_HOME", None)
        if home is not None:
            os.environ["HF_HOME"] = home
        _remove(stage)
    _say(f"installed {MODEL}@{MODEL_VERSION} into {package}")
    return {
        "tool": "liteparse_ocr",
        "liteparse_version": liteparse_version(),
        "model": installed_model(folder),
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "pull", help=f"install {MODEL} {MODEL_VERSION} (the only download)"
    )
    parse_cmd = commands.add_parser(
        "parse", help="parse one PDF with the chosen backend"
    )
    source = parse_cmd.add_mutually_exclusive_group(required=True)
    source.add_argument("--pdf", type=Path, help="a PDF file")
    source.add_argument(
        "--edition", help="a commentary's effective date, e.g. 2021-07-01"
    )
    source.add_argument(
        "--source-id",
        help="a commentary's source_id in a sources manifest, e.g. 2023-01-01-urgent",
    )
    parse_cmd.add_argument(
        "--pages",
        type=page_list,
        default=None,
        help="1-based source pages, e.g. 3,4 (default: all)",
    )
    parse_cmd.add_argument(
        "--ocr-backend",
        required=True,
        choices=BACKENDS,
        help="ocria-nano, or none for the native PDF text",
    )
    parse_cmd.add_argument(
        "--root", type=Path, default=REPO, help="checkout holding data/raw"
    )
    parse_cmd.add_argument(
        "--manifest",
        type=Path,
        action="append",
        help="manifest for --edition or --source-id (repeatable; default data/manifests/*)",
    )
    return parser


def _say(text: str) -> None:
    """A diagnostic on stderr, or nowhere when there is no stderr stream (file descriptor 2
    closed): never on stdout, which holds the report only."""

    if sys.stderr is not None:
        print(text, file=sys.stderr)


def _pass_on(capture: object, fd: int) -> None:
    """What the capture file holds, written as it is to a file descriptor, as far as that goes; a
    failure is dropped, since there is nowhere else to write it."""

    try:
        capture.seek(0)
        data = memoryview(capture.read())
        while data:
            written = os.write(fd, data)
            if not written:
                return
            data = data[written:]
    except OSError:
        return


def _adopt_as_stderr(fd: int) -> bool:
    """Make Python's stderr write to ``fd`` from now on, when it wrote to file descriptor 2 (which a
    failed restore leaves in the capture file), and say whether it took ``fd`` over. A stream on no
    descriptor or on another one (a test's capture, say) is left as it is."""

    try:
        if sys.stderr is None or sys.stderr.fileno() != 2:
            return False
        encoding = sys.stderr.encoding
        sys.stderr.flush()
    except (AttributeError, OSError, ValueError):
        return False
    try:
        sys.stderr = open(  # stays open as this process's stderr; buffering=1: line by line
            fd, "w", buffering=1, encoding=encoding, errors="backslashreplace"
        )
    except OSError:
        return False
    return True


def _wrong_release(found: str) -> str:
    return (
        f"liteparse_ocr was checked against liteparse {PIN} only, and {found} is installed;"
        f" nothing was run. Run it with that release:\n  {RUN} ..."
    )


def _load_liteparse() -> str | None:
    """Import liteparse, and bind its names, only when the package Python would import (its
    initialiser and its submodule folder) is the ``liteparse`` folder beside the first liteparse
    distribution metadata on the import path, and that metadata says 2.21.4. Both are read before
    any of its code runs, so a checkout on PYTHONPATH without metadata of its own is refused.
    Whether the metadata is an installed wheel's, and the package's files the wheel's, is not
    checked: a checkout ahead on the path with its own matching metadata passes. Returns the
    refusal otherwise; an import that fails in any way is one."""

    global LiteParse, ParseError, models
    try:
        spec = importlib.util.find_spec("liteparse")
    except (ImportError, ValueError):
        spec = None
    if spec is None or spec.origin is None:
        return REFUSAL
    try:
        dist = metadata.distribution("liteparse")
    except metadata.PackageNotFoundError:
        return _wrong_release("a release without metadata")
    own = Path(dist.locate_file("liteparse")).resolve()
    folders = [Path(place).resolve() for place in spec.submodule_search_locations or []]
    if Path(spec.origin).parent.resolve() != own or folders != [own]:
        return _wrong_release(f"{dist.version} from outside its distribution ({spec.origin})")
    if dist.version != PIN:
        return _wrong_release(dist.version)
    # importing writes no bytecode into the environment liteparse is installed in, outside this
    # run's report, model and temporary folders; it stays off for the rest of the run
    sys.dont_write_bytecode = True
    try:
        from liteparse import LiteParse, ParseError, models  # noqa: PLC0415 - only once checked
    except Exception as exc:  # noqa: BLE001 - an import that fails in any way leaves no liteparse
        return _wrong_release(f"{PIN} that fails to import ({type(exc).__name__}: {exc})")
    return None


def _standard_streams() -> bool:
    """Bind a closed file descriptor 2 to the null device before anything else opens a file: a
    closed one would be reused (by liteparse's runtime among others), the stderr capture would then
    replace that live descriptor, and argparse would print its usage to stdout. Diagnostics then go
    nowhere. Python gets a stream for descriptor 2 whenever it has none. Returns whether stdout is
    open, which the report needs."""

    try:
        os.fstat(2)
    except OSError:
        null = os.open(os.devnull, os.O_WRONLY)
        if null != 2:
            os.dup2(null, 2)
            os.close(null)
        sys.stderr = None  # rebound to the null device below
    if sys.stderr is None:  # a Python stream for file descriptor 2, which argparse writes to
        # the process's stderr, kept open; what it cannot encode is escaped, never fatal
        sys.stderr = open(2, "w", errors="backslashreplace", closefd=False)
    try:
        os.fstat(1)
    except OSError:
        return False
    return sys.stdout is not None


def main(argv: list[str] | None = None) -> int:
    """Run one command: 0 done, 1 refused, 2 without liteparse 2.21.4, 143 stopped by SIGTERM."""

    if not _standard_streams():
        _say("liteparse_ocr refused: no stdout to write the report to; nothing was run")
        return 1
    args = _parser().parse_args(argv)
    try:
        check_variables()  # before liteparse, a native extension, is imported
    except Refused as exc:
        _say(f"liteparse_ocr refused: {exc}")
        return 1
    if LiteParse is None or models is None:
        refusal = _load_liteparse()
        if refusal is not None:
            _say(refusal)
            return 2
    try:
        installed = liteparse_version()
    except metadata.PackageNotFoundError:
        installed = "a release without metadata"
    if installed != PIN:
        _say(_wrong_release(installed))
        return 2
    # SIGTERM stops the command through its finally blocks, which remove what it made
    previous = signal.signal(signal.SIGTERM, _on_sigterm)
    try:
        report = pull() if args.command == "pull" else parse(args)
    except Refused as exc:
        _say(f"liteparse_ocr refused: {exc}")
        return 1
    except Terminated:
        _say("liteparse_ocr: stopped by SIGTERM; nothing was written to stdout")
        return 128 + signal.SIGTERM
    finally:
        signal.signal(signal.SIGTERM, signal.SIG_DFL if previous is None else previous)
    # the report, on stdout as bytes: ASCII-only JSON (any other character as a \u escape),
    # written past the text layer, so it reads as UTF-8 whatever encoding stdout is set to
    try:
        text = json.dumps(report, ensure_ascii=True, indent=1, allow_nan=False)
    except ValueError as exc:  # NaN or infinity, which JSON cannot carry
        _say(f"liteparse_ocr refused: the report holds a value JSON cannot carry ({exc})")
        return 1
    data = text.encode("ascii") + b"\n"
    try:
        sys.stdout.flush()
        _write_all(sys.stdout.buffer, data)
    except OSError as exc:  # a full disk, a closed pipe: part of the report may have gone out
        _say(
            "liteparse_ocr: the report could not be written in full"
            f" ({exc.strerror or exc}); what reached stdout is incomplete"
        )
        _drop_stdout()
        return 1
    return 0


def _write_all(stream: object, data: bytes) -> None:
    """Write all of ``data`` to a binary stream, or raise OSError.

    A buffered stdout takes it all or raises. An unbuffered one (``python -u``, ``PYTHONUNBUFFERED``)
    is the raw file, whose write() is one system call and may take only part of it without an
    error: at a size limit or on a full disk the first call takes what fits. So the rest follows
    until it is taken or refused, and a write that takes nothing (0, or None when it would block)
    is a failure too.
    """

    view = memoryview(data)
    while view:
        taken = stream.write(view)
        if not taken:
            raise OSError(f"stdout took {len(data) - len(view)} of its {len(data)} bytes")
        view = view[taken:]
    stream.flush()


def _drop_stdout() -> None:
    """Point file descriptor 1 at the null device, so that what stdout still holds goes nowhere when
    Python flushes it at exit: a flush that failed there would change the exit status."""

    try:
        null = os.open(os.devnull, os.O_WRONLY)
    except OSError:
        return
    try:
        os.dup2(null, sys.stdout.fileno())
    except (OSError, ValueError):  # no descriptor behind this stdout
        pass
    finally:
        os.close(null)


if __name__ == "__main__":
    sys.exit(main())
