"""The Change Analyst image holds every manifest the holdout lock reads (deploy/analyst/).

The lock fails closed without a manifest ``holdout.DOCUMENTS`` pins: an image built without one
provisions nothing and answers every request with 503. The Dockerfile copies each manifest by
name, and its build context admits each by name (Dockerfile.dockerignore), so a manifest that is
pinned without both lines is missing from the image, and so is one copied to another folder than
the lock reads or one excluded again by a later rule of the context.

This check reads the two files and looks up some paths in the checkout (below); no image is
built. It does not read a Dockerfile as Docker does: it reads the forms the committed Dockerfile
and its ignore file are written in, and refuses every other form with a message that names it (in
the last stage alone where a form is of COPY, WORKDIR or CMD: below). Those forms are: printable
ASCII and line feeds, no line ending in a blank; an instruction that begins its line with one of
the keywords the committed file uses, in capitals, and goes on over indented lines after a blank
and a backslash; a stage that begins ``FROM image@sha256:digest AS name``; a COPY without a flag,
of plain paths of the build context to an absolute destination, either files into a folder
written with a slash at its end or one folder to a destination without one; no two COPY that
write to one place or one beneath the other; one CMD, the JSON list ``uvicorn analyst_api:app
--app-dir folder --host address --port number``; and a rule of the build context that is a plain
path, with ``*`` in its last name only, or ``**/`` before one name. A Dockerfile or an ignore
file that needs another form fails this check, on purpose, until the form is added here with a
test of its own.

The forms of COPY, WORKDIR and CMD are held to in the last stage alone, the one a build without
a target makes. Of a stage before it nothing is in the image. Such a stage is read for how it
begins (FROM) and for the form of its lines (their characters, the keyword that begins an
instruction, how an instruction goes on over lines). What its instructions say is not read, so
a COPY with a flag there is not refused.

Of the checkout the build copies from, the paths this check needs are looked up and no others:
the sources of the last stage's COPY, the lock's module and the pinned manifests. Each is looked
up by the names the checkout's folders list, since a checkout that does not tell capitals from
small letters opens a file under another spelling than its own. A manifest and the module count
only where they are files. One of these paths that is a link, or lies beneath one, is refused,
since this check would read what the link points to. What else a copied folder holds is not
looked at, a link among it included.

The forms that are read are read as Docker's reference states them: a file copied to a
destination that ends in a slash lands in that folder under its own name, of a folder the
contents are copied to the destination, and the last rule of the ignore file that matches a
path decides. That a rule which matches a folder holds for what is in the folder was seen on
images built with BuildKit (2026-12-06 and 2026-12-07 UTC).

Not read at all: what a RUN does to the files, what an ENV sets, what the base image brings,
who may read a file (its owner and mode), which stage a build is told to make (the last one is
read, the one a build without a target makes), and which folder a build is given as its context
(the repository's root is taken for it, the folder deploy/docker-compose.analyst.yml names). The
image checks itself at build time (the Dockerfile's ``holdout.lock()`` step), and the last test
below holds the CI job ``images`` to building every tracked Dockerfile in the context its Compose
file gives it, so that step runs before a merge (issue #99).
"""

from __future__ import annotations

import json
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import holdout

DEPLOY = holdout.REPO / "deploy" / "analyst"


LOCK = "tools/commentary_rag/holdout.py"  # the module whose place in the image names its root

# The instructions the committed Dockerfile is written with.
_KEYWORDS = ("FROM", "RUN", "ENV", "WORKDIR", "COPY", "USER", "EXPOSE", "HEALTHCHECK", "CMD")
# Its one parser directive: another one names another reader or another escape character.
_SYNTAX = "# syntax=docker/dockerfile:1"
_NAME = re.compile(r"[A-Za-z0-9._-]+")
# A stage as the committed file begins its two: an image pinned by digest, and a name.
_STAGE = re.compile(r"[a-z0-9][a-z0-9./:_-]*@sha256:[0-9a-f]{64} AS [a-z][a-z0-9_-]*")
# The command of the committed file, word for word but for the folder, the address and the port.
_COMMAND = ("uvicorn", "analyst_api:app", "--app-dir", None, "--host", None, "--port", None)


def _read(path: Path) -> str:
    """The file as its bytes are, one character a byte: nothing is decoded and no line end is
    translated, so what is refused below is refused of the bytes Docker is given."""
    return path.read_bytes().decode("latin-1")


def _in_checkout(path: str) -> Path | None:
    """``path`` in the checkout the build copies from, by the names its folders list; None
    where a folder lists no such name. Whether the path can be opened is not asked: a checkout
    that does not tell capitals from small letters opens ``B.json`` for ``b.json``, and a path
    counts here only under the name its folder lists. Refused where the path is a link or lies
    beneath one: this check would read what the link points to, and what a COPY writes for a
    link is not read here."""
    at = holdout.REPO
    for name in path.split("/"):
        if not at.is_dir() or name not in os.listdir(at):
            return None
        at = at / name
        assert not at.is_symlink(), (
            f"{at.relative_to(holdout.REPO).as_posix()} is a link in the checkout, which this "
            "check does not read"
        )
    return at


def _is_folder(source: str) -> bool:
    at = _in_checkout(source)
    return at is not None and at.is_dir()


def _is_file(path: str) -> bool:
    at = _in_checkout(path)
    return at is not None and at.is_file()


def _beneath(place: str, folder: str) -> str | None:
    """``place`` relative to ``folder`` when it lies beneath it."""
    start = folder.rstrip("/") + "/"
    return place[len(start) :] if place.startswith(start) else None


def _lines(text: str, what: str) -> list[str]:
    """The lines of a file this check reads: printable ASCII, parted by line feeds, none ending
    in a blank. A tab, a carriage return, a byte order mark and every other character are
    refused before anything is taken from the file."""
    odd = sorted({sign for sign in text if not (" " <= sign <= "~" or sign == "\n")})
    assert not odd, (
        f"{what}: characters other than printable ASCII and line feeds "
        f"({', '.join(repr(sign) for sign in odd)}), which this check does not read"
    )
    lines = text.split("\n")
    assert not any(line.endswith(" ") for line in lines), (
        f"{what}: a line that ends in a blank, which this check does not read"
    )
    return lines


def _is_name(name: str) -> bool:
    """One name of a path: letters, digits, dots, hyphens and underscores, and not ``.`` or
    ``..``, which name no file."""
    return _NAME.fullmatch(name) is not None and name not in (".", "..")


def _plain_path(written: str, absolute: bool) -> bool:
    """Whether ``written`` is a path of names between single slashes, from the root when
    ``absolute`` and else from where it is read. A word that begins with a hyphen is a flag."""
    if written.startswith("-") or written.startswith("/") != absolute:
        return False
    return all(_is_name(name) for name in written.removeprefix("/").split("/"))


def _instructions(dockerfile: str) -> list[tuple[str, str]]:
    """Every instruction of the Dockerfile: its keyword, and the rest of it with its lines
    joined by one blank. An instruction begins its line with a keyword the committed file uses,
    in capitals, one blank after it. It goes on with the next line where its line ends in a blank
    and a backslash, and that next line is indented and neither empty nor a comment. A comment
    begins its line with ``#``. Everything else is refused, and so are a here-document and a
    parser directive other than the committed file's."""
    lines, found, at = _lines(dockerfile, "the Dockerfile"), [], 0
    while at < len(lines):
        line, at = lines[at], at + 1
        if not line:
            continue
        if line.startswith("#"):
            directive = re.match(r"#\s*(syntax|escape|check)\s*=", line, re.IGNORECASE)
            assert not directive or line == _SYNTAX, (
                f"{line!r}: a parser directive other than {_SYNTAX!r}, with which the "
                "Dockerfile may be read by other rules"
            )
            continue
        keyword, _, rest = line.partition(" ")
        assert keyword in _KEYWORDS and rest and not rest.startswith(" "), (
            f"{line!r}: not an instruction as the committed Dockerfile writes them (one of "
            f"{', '.join(_KEYWORDS)} at the start of its line, one blank, its words)"
        )
        pieces = [rest]
        while pieces[-1].endswith("\\"):
            assert pieces[-1].endswith(" \\"), (
                f"{keyword} {pieces[-1]}: a backslash at the end of a line without a blank "
                "before it, which this check does not read"
            )
            following = lines[at] if at < len(lines) else ""
            assert following.startswith(" ") and not following.strip(" ").startswith("#"), (
                f"{keyword} {pieces[-1]} goes on with {following!r}: not an indented line "
                "of the instruction (an empty line, a comment or a line that is not indented)"
            )
            pieces[-1] = pieces[-1][:-2].rstrip(" ")
            pieces.append(following.strip(" "))
            at += 1
        rest = " ".join(pieces)
        assert "<<" not in rest, (
            f"{keyword} {rest}: a here-document, which this check does not read"
        )
        found.append((keyword, rest))
    return found


def _last_stage(dockerfile: str) -> list[tuple[str, str]]:
    """The instructions of the last stage. A stage begins as the committed file's two do, with
    an image pinned by its digest and a name: ``FROM image@sha256:digest AS name``. So no stage
    is built on another one, and the last stage copies from none, since a COPY with a flag is
    refused in it (``copies``): nothing an earlier stage copies is in the image. What an earlier
    stage's instructions say is not read."""
    stage: list[tuple[str, str]] | None = None
    for keyword, rest in _instructions(dockerfile):
        if keyword == "FROM":
            assert _STAGE.fullmatch(rest), (
                f"FROM {rest}: not 'FROM image@sha256:digest AS name', the one form in which "
                "the committed Dockerfile begins a stage"
            )
            stage = []
        else:
            assert stage is not None, f"{keyword} {rest}: before the first FROM"
            stage.append((keyword, rest))
    assert stage is not None, "the Dockerfile has no FROM"
    return stage


def copies(dockerfile: str, is_folder=_is_folder) -> list[tuple[str, str, bool]]:
    """What the last stage's COPY instructions write into the image: each source of the build
    context with the absolute path it is written to, and whether it is a folder. Two forms are
    read, the two the committed file uses: files into a destination written with a slash at its
    end, each under its own name, and one folder to a destination without a slash, its contents
    at that path. Refused: a flag, a path that is not written plainly (quotes, a variable, a
    wildcard, ``.`` or ``..``, a JSON list), a relative destination, any other pairing of files,
    folders and slash, and two COPY that write to one place or one beneath the other, so that
    no place of the image is written twice and nothing has to be known of what Docker does
    then. RUN is not read."""
    found: list[tuple[str, str, bool]] = []
    for keyword, rest in _last_stage(dockerfile):
        if keyword == "WORKDIR":
            assert _plain_path(rest, absolute=True), (
                f"WORKDIR {rest}: not one absolute folder written plainly"
            )
        elif keyword == "COPY":
            *sources, destination = rest.split(" ")
            assert not any(word.startswith("-") for word in [*sources, destination]), (
                f"COPY {rest}: a flag, and the committed Dockerfile copies without one"
            )
            assert (
                sources
                and all(_plain_path(source, absolute=False) for source in sources)
                and _plain_path(destination.removesuffix("/"), absolute=True)
            ), (
                f"COPY {rest}: not plain paths of the build context and an absolute "
                "destination, each word parted from the next by one blank"
            )
            folders = [is_folder(source) for source in sources]
            if destination.endswith("/"):
                assert not any(folders), (
                    f"COPY {rest}: a folder copied to a destination written with a slash, "
                    "which the committed Dockerfile does not do"
                )
                found += [
                    (source, destination + posixpath.basename(source), False) for source in sources
                ]
            else:
                assert folders == [True], (
                    f"COPY {rest}: to a destination without a slash at its end the committed "
                    "Dockerfile copies one folder, and nothing else is read"
                )
                found.append((sources[0], destination, True))
    targets = [target for _, target, _ in found]
    for n, target in enumerate(targets):
        for other in targets[:n] + targets[n + 1 :]:
            assert target != other and _beneath(target, other) is None, (
                f"two COPY write to one place or one beneath the other ({other} and {target}): "
                "what the image then holds there is not read"
            )
    return found


def imported_from(dockerfile: str) -> str:
    """The folder the image's command imports its modules from: the ``--app-dir`` of the one
    CMD of the last stage. The command is read in the committed file's form alone: a JSON list
    written as ``json.dumps`` writes it, of the words ``uvicorn analyst_api:app --app-dir folder
    --host address --port number``, the folder an absolute path. Refused: no CMD or more than
    one, a CMD in shell form (a shell reads it when the image starts), another program, another
    module, a word more or less, and a list written with escapes or other blanks. An ENTRYPOINT
    is no instruction this check reads."""
    commands = [rest for keyword, rest in _last_stage(dockerfile) if keyword == "CMD"]
    assert len(commands) == 1, (
        f"the last stage has {len(commands)} CMD, not the one this check reads"
    )
    try:
        words = json.loads(commands[0])
    except ValueError:
        words = None
    assert (
        isinstance(words, list)
        and all(isinstance(word, str) for word in words)
        and commands[0] == json.dumps(words)
    ), f"CMD {commands[0]}: not a JSON list of words written plainly, the one form this check reads"
    assert (
        len(words) == len(_COMMAND)
        and all(fixed in (None, word) for fixed, word in zip(_COMMAND, words))
        and _plain_path(words[3], absolute=True)
        and re.fullmatch(r"[0-9.]+", words[5])
        and re.fullmatch(r"[0-9]+", words[7])
    ), (
        f"CMD {commands[0]}: not the committed command (uvicorn analyst_api:app --app-dir "
        "<absolute folder> --host <address> --port <number>), the one this check reads"
    )
    return words[3]


def held_at(
    copied: list[tuple[str, str, bool]], place: str, dockerignore: str = "", is_file=_is_file
) -> str | None:
    """The path of the build context whose bytes a COPY writes to ``place``: a file by its
    destination, a folder by the path beneath it that lands at that place. No place is written
    twice (``copies``), so one COPY at most answers. None where none writes, where the checkout
    does not hold that path as a file (``is_file``: a name it lacks is no file, and neither is a
    folder of that name), and where the build context excludes it."""
    for source, target, folder in copied:
        member = source if place == target and not folder else None
        if folder and (inside := _beneath(place, target)) is not None:
            member = posixpath.join(source, inside)
        if member is not None:
            return member if is_file(member) and in_context(dockerignore, member) else None
    return None


def misplaced(
    dockerfile: str,
    pinned: list[str],
    dockerignore: str = "",
    is_folder=_is_folder,
    is_file=_is_file,
) -> list[str]:
    """The pinned manifests the image does not hold where its lock reads them. The image imports
    the lock from the folder its command names (``--app-dir``), and ``holdout.REPO`` is two
    folders above that module, so that one place names the root: under it every pinned manifest
    must be the manifest of that name. A further copy of a manifest to another place does not
    count. A folder with only the root above it names no such root, and is refused."""
    copied = copies(dockerfile, is_folder)
    folder = imported_from(dockerfile)

    def held(place: str) -> str | None:
        return held_at(copied, place, dockerignore, is_file)

    module = posixpath.join(folder, posixpath.basename(LOCK))
    assert held(module) == LOCK, f"the image does not hold the lock's module at {module}"
    assert folder.count("/") > 1, (
        f"--app-dir {folder}: the lock reads under the folder two above the one it is imported "
        "from (HERE.parents[1]), and this one has only the root above it"
    )
    root = posixpath.dirname(posixpath.dirname(folder))
    return [name for name in pinned if held(posixpath.join(root, name)) != name]


def _rules(dockerignore: str) -> list[tuple[bool, str]]:
    """The rules of the ignore file: whether each admits (``!`` before it) and its pattern. A
    rule is one of the forms the committed file uses: a path of names from the context's root,
    with ``*`` in its last name only, or ``**/`` before one name. A comment begins its line with
    ``#``. Refused: every other form, among them ``?``, a character class, a backslash, ``**``
    anywhere else, a blank, a slash at the start or the end, and ``.`` or ``..`` as a name. A
    name that only begins with two dots is a name."""
    rules = []
    for line in _lines(dockerignore, "the build context's rules"):
        if not line or line.startswith("#"):
            continue
        admits = line.startswith("!")
        pattern = line[1:] if admits else line
        anywhere = pattern.startswith("**/")
        *folders, last = pattern.removeprefix("**/").split("/")
        assert (
            all(_is_name(name) for name in folders)
            and _is_name(last.replace("*", "x"))
            and "**" not in last
            and not (anywhere and folders)
        ), (
            f"the build context's rule {line!r}: not of a form the committed ignore file uses "
            "(a plain path with * in its last name only, or **/ before one name)"
        )
        rules.append((admits, pattern))
    return rules


def _matches(pattern: str, path: str) -> bool:
    """A rule's pattern against a whole path: ``*`` stands for any characters of one name, and
    ``**/`` before a name for any folders above it, or none."""
    names = "[^/]*".join(re.escape(piece) for piece in pattern.removeprefix("**/").split("*"))
    return re.fullmatch(("(?:.*/)?" if pattern.startswith("**/") else "") + names, path) is not None


def in_context(dockerignore: str, path: str) -> bool:
    """Whether the build context holds ``path``: of the rules that match it or a folder above it,
    the last one decides (a ``!`` rule admits, any other excludes); without one it is in. A path
    admitted by name is out again when a later rule excludes it."""
    parts = path.split("/")
    above = ["/".join(parts[: n + 1]) for n in range(len(parts))]
    inside = True
    for admits, pattern in _rules(dockerignore):
        if any(_matches(pattern, name) for name in above):
            inside = admits
    return inside


def missing_from(deploy: Path, pinned: list[str]) -> list[str]:
    """The pinned manifests the image built from ``deploy``'s Dockerfile and its ignore file
    does not hold where the lock reads them. Both files are read as their bytes are."""
    return misplaced(
        _read(deploy / "Dockerfile"), pinned, _read(deploy / "Dockerfile.dockerignore")
    )


def _refused(reason: str, check, *given) -> None:
    """``check(*given)`` refuses, and for ``reason``."""
    with pytest.raises(AssertionError, match=re.escape(reason)):
        check(*given)


def _checkout(folder: Path) -> Path:
    """A checkout of synthetic files and folders that holds what the stand-in images copy: the
    lock's module, three manifests, a folder ``other`` with a file of the module's name and one
    of a manifest's, and two folders of another service."""
    for name in ("tools/commentary_rag", "data/manifests", "other"):
        (folder / name).mkdir(parents=True)
    for name in ("services/ingestion/src", "services/ingestion/tests"):
        (folder / name).mkdir(parents=True)
    for name in (LOCK, "other/holdout.py"):
        (folder / name).write_text("")
    for name in ("data/manifests/a.json", "data/manifests/b.json", "data/manifests/c.json"):
        (folder / name).write_text("{}")
    (folder / "other/c.json").write_text("{}")
    return folder


@pytest.fixture(autouse=True)
def checkout(tmp_path, monkeypatch):
    """The checkout a test's image copies from: synthetic files made for that test, so that a
    stand-in manifest is a file that is there. The two tests of the committed files read the
    repository itself instead (``committed``)."""
    monkeypatch.setattr(holdout, "REPO", _checkout(tmp_path / "checkout"))


@pytest.fixture
def committed(monkeypatch):
    """The repository itself as the checkout, for the tests of the committed files."""
    monkeypatch.setattr(holdout, "REPO", DEPLOY.parents[1])


def test_every_manifest_the_lock_pins_is_in_the_image_where_the_lock_reads_it(committed):
    pinned = sorted(str(name) for name in holdout.DOCUMENTS)
    assert pinned, "the lock pins no manifest"
    assert missing_from(DEPLOY, pinned) == [], (
        "not in the build context, or not copied by the Dockerfile to where the lock reads it"
    )
    # read of the committed command and of the pilot's folder, not of nothing
    dockerfile = _read(DEPLOY / "Dockerfile")
    assert imported_from(dockerfile) == "/app/tools/commentary_rag"
    assert ("tools/commentary_rag", "/app/tools/commentary_rag", True) in copies(dockerfile)


def test_a_manifest_taken_out_of_the_committed_files_is_found(committed):
    pinned = sorted(str(name) for name in holdout.DOCUMENTS)
    dockerfile = _read(DEPLOY / "Dockerfile")
    context = _read(DEPLOY / "Dockerfile.dockerignore")
    for gone in pinned:
        assert f"!{gone}\n" in context and f"{gone}" in dockerfile
        # no longer admitted to the build context
        assert misplaced(dockerfile, pinned, context.replace(f"!{gone}\n", "")) == [gone]
        # excluded again by a last rule
        assert misplaced(dockerfile, pinned, context + gone + "\n") == [gone]
        # another file copied in its stead
        other = dockerfile.replace(gone, "data/manifests/absent.json")
        assert misplaced(other, pinned, context) == [gone]


# An image like the Analyst's, on stand-in manifests: the pilot's folder and two manifests the
# lock is taken to pin, copied by name to where it reads them.
BASE = "FROM base@sha256:" + "0" * 64 + " AS runtime\n"
WORDS = ["uvicorn", "analyst_api:app", "--app-dir", "/app/tools/commentary_rag"]
WORDS += ["--host", "0.0.0.0", "--port", "8090"]
COMMAND = "CMD " + json.dumps(WORDS) + "\n"
MANIFESTS = "COPY data/manifests/a.json data/manifests/b.json /app/data/manifests/"
PINNED = ["data/manifests/a.json", "data/manifests/b.json"]


def image(*lines: str, command: str = COMMAND) -> str:
    """A Dockerfile that copies the pilot's folder, then holds ``lines``, then its command."""
    pilot = "WORKDIR /app\nCOPY tools/commentary_rag /app/tools/commentary_rag\n"
    return BASE + pilot + "".join(line + "\n" for line in lines) + command


STAND_IN = image(MANIFESTS)


def test_the_stand_in_is_written_as_the_committed_file_is():
    # the committed command, word for word: the stand-in's is that one
    assert COMMAND in _read(DEPLOY / "Dockerfile")
    assert misplaced(STAND_IN, PINNED) == []
    assert imported_from(STAND_IN) == "/app/tools/commentary_rag"
    assert copies(STAND_IN) == [
        ("tools/commentary_rag", "/app/tools/commentary_rag", True),
        ("data/manifests/a.json", "/app/data/manifests/a.json", False),
        ("data/manifests/b.json", "/app/data/manifests/b.json", False),
    ]
    # an instruction that goes on over indented lines is one instruction
    continued = "COPY data/manifests/a.json \\\n    data/manifests/b.json \\\n"
    continued += "    /app/data/manifests/"
    assert copies(image(continued)) == copies(STAND_IN)
    # comments, empty lines and the committed parser directive change nothing
    commented = "# syntax=docker/dockerfile:1\n\n# the image\n" + STAND_IN
    assert copies(commented) == copies(STAND_IN)


def test_a_pinned_manifest_the_image_lacks_is_found():
    c = "data/manifests/c.json"
    assert misplaced(STAND_IN, [*PINNED, c]) == [c]  # copied nowhere
    unread = image(MANIFESTS, f"COPY {c} /app/unread/")
    assert misplaced(unread, [*PINNED, c]) == [c]  # copied to another folder than the lock reads
    # a file of that name from another folder at the place the lock reads: other bytes
    other = image(MANIFESTS, "COPY other/c.json /app/data/manifests/")
    assert misplaced(other, [*PINNED, c]) == [c]
    # a manifest only an earlier stage copies is not in the image
    earlier = BASE.replace("AS runtime", "AS build") + MANIFESTS + "\n"
    later = earlier + image("COPY data/manifests/a.json /app/data/manifests/")
    assert misplaced(later, PINNED) == ["data/manifests/b.json"]


def test_a_manifest_the_checkout_does_not_hold_as_a_file_is_found():
    b = "data/manifests/b.json"
    with_its_folder = STAND_IN.replace(MANIFESTS, "COPY data /app/data")
    assert misplaced(STAND_IN, PINNED) == [] and misplaced(with_its_folder, PINNED) == []
    # the checkout has no such file: copied by its name, and with the folder around it
    (holdout.REPO / b).unlink()
    assert misplaced(STAND_IN, PINNED) == [b]
    assert misplaced(with_its_folder, PINNED) == [b]
    # a folder of the manifest's name is copied with the folder around it, and is no manifest
    (holdout.REPO / b).mkdir()
    assert misplaced(with_its_folder, PINNED) == [b]
    # the same holds for the lock's module
    (holdout.REPO / LOCK).unlink()
    (holdout.REPO / LOCK).mkdir()
    _refused("the image does not hold the lock's module", misplaced, with_its_folder, PINNED)


def test_a_path_is_looked_up_under_the_spelling_the_checkout_lists():
    repo, b = holdout.REPO, "data/manifests/b.json"
    with_its_folder = STAND_IN.replace(MANIFESTS, "COPY data /app/data")
    # A checkout that does not tell capitals from small letters opens B.json when it is asked
    # for b.json. The check goes by the names the checkout lists, and b.json is not among them.
    (repo / b).rename(repo / "data/manifests/B.json")
    assert misplaced(with_its_folder, PINNED) == [b]
    assert misplaced(STAND_IN, PINNED) == [b]
    (repo / "data/manifests/B.json").rename(repo / b)
    assert misplaced(with_its_folder, PINNED) == []
    # the lock's module under another spelling is not the module
    (repo / LOCK).rename(repo / "tools/commentary_rag/Holdout.py")
    _refused("the image does not hold the lock's module", misplaced, STAND_IN, PINNED)
    (repo / "tools/commentary_rag/Holdout.py").rename(repo / LOCK)
    # nor is a folder above a manifest that folder
    (repo / "data").rename(repo / "Data")
    assert misplaced(STAND_IN, PINNED) == PINNED


def test_a_manifest_the_build_context_does_not_admit_is_found():
    rules = "*\n!tools/commentary_rag/*.py\n!data/manifests/a.json\n"
    b = "data/manifests/b.json"
    assert misplaced(STAND_IN, PINNED, rules) == [b]  # never admitted
    assert misplaced(STAND_IN, PINNED, rules + f"!{b}\n") == []
    assert misplaced(STAND_IN, PINNED, rules + f"!{b}\n{b}\n") == [b]  # admitted, then excluded
    assert misplaced(STAND_IN, PINNED, rules + f"!{b}\n**/b.json\n") == [b]  # by a pattern
    assert misplaced(STAND_IN, PINNED, rules + f"!{b}\ndata\n") == PINNED  # by its folder


def test_a_manifest_copied_once_more_to_another_place_stays_where_the_lock_reads_it():
    twice = image(MANIFESTS, "COPY data/manifests/b.json /app/archive/")
    assert misplaced(twice, PINNED) == []


def test_no_place_of_the_image_is_written_twice():
    twice = "two COPY write to one place or one beneath the other"
    for more in (
        "COPY other/b.json /app/data/manifests/",  # another file onto a manifest
        "COPY data/manifests/b.json /app/data/manifests/",  # the same file again
        "COPY data/manifests/c.json /app/tools/commentary_rag/",  # into a folder a COPY wrote
        "COPY services/ingestion/src /app/tools/commentary_rag/sub",  # a folder into that folder
        "COPY services/ingestion/src /app/tools",  # a folder around that folder
        "COPY services/ingestion/src /app/data/manifests/a.json",  # a folder onto a file
    ):
        _refused(twice, misplaced, image(MANIFESTS, more), PINNED)
    # two sources of one name in one COPY
    _refused(twice, copies, image("COPY data/manifests/a.json other/a.json /app/data/manifests/"))


def test_an_image_that_does_not_hold_the_lock_where_it_imports_it_is_refused():
    lacking = "the image does not hold the lock's module at /app/tools/commentary_rag/holdout.py"
    # the pilot's folder copied to another place than the command imports from
    elsewhere = STAND_IN.replace("/app/tools/commentary_rag\n", "/app/pilot\n")
    assert elsewhere != STAND_IN
    _refused(lacking, misplaced, elsewhere, PINNED)
    # a file of the module's name from another folder is not the module
    other = BASE + "COPY other/holdout.py /app/tools/commentary_rag/\n" + MANIFESTS + "\n" + COMMAND
    _refused(lacking, misplaced, other, PINNED)
    # the module not admitted to the build context, or admitted and excluded again
    admitted = "*\n!data/manifests/a.json\n!data/manifests/b.json\n"
    _refused(lacking, misplaced, STAND_IN, PINNED, admitted)
    again = admitted + "!tools/commentary_rag/*.py\ntools/commentary_rag/hold*.py\n"
    _refused(lacking, misplaced, STAND_IN, PINNED, again)
    assert misplaced(STAND_IN, PINNED, admitted + "!tools/commentary_rag/*.py\n") == []
    # a folder of the checkout that does not hold the module
    empty = STAND_IN.replace("COPY tools/commentary_rag ", "COPY services/ingestion/src ")
    _refused(lacking, misplaced, empty, PINNED)


def test_the_root_the_lock_reads_under_is_two_folders_above_the_folder_the_command_names():
    words = [*WORDS[:3], "/srv/pilot/tools/commentary_rag", *WORDS[4:]]
    moved = (
        BASE
        + "COPY tools/commentary_rag /srv/pilot/tools/commentary_rag\n"
        + "COPY data/manifests/a.json data/manifests/b.json /srv/pilot/data/manifests/\n"
        + "CMD "
        + json.dumps(words)
        + "\n"
    )
    assert imported_from(moved) == "/srv/pilot/tools/commentary_rag"
    assert misplaced(moved, PINNED) == []
    # under /app the lock of this image does not read
    assert misplaced(moved.replace("/srv/pilot/data/", "/app/data/"), PINNED) == PINNED
    # With two folders above the command's folder the root may be the image's own. With one,
    # holdout.py has no root to read under (HERE.parents[1]) and fails as it is imported.
    at_the_top = moved.replace("/srv/pilot/tools/commentary_rag", "/srv/pilot")
    at_the_top = at_the_top.replace("/srv/pilot/data/", "/data/")
    assert imported_from(at_the_top) == "/srv/pilot"
    assert misplaced(at_the_top, PINNED) == []
    shallow = at_the_top.replace("/srv/pilot", "/pilot")
    assert imported_from(shallow) == "/pilot"
    _refused("has only the root above it", misplaced, shallow, PINNED)


def test_the_command_is_read_in_the_committed_form_alone():
    def commanded(words: list[str]) -> str:
        return image(MANIFESTS, command="CMD " + json.dumps(words) + "\n")

    assert imported_from(commanded(WORDS)) == "/app/tools/commentary_rag"
    committed = "not the committed command"
    for words in (
        ["python", *WORDS[1:]],  # another program
        ["uvicorn", "other:app", *WORDS[2:]],  # another module
        [*WORDS[:3], "tools/commentary_rag", *WORDS[4:]],  # a folder that is not absolute
        [*WORDS[:3], "/app/tools/../elsewhere", *WORDS[4:]],
        [*WORDS, "--app-dir", "/elsewhere"],  # the folder named once more
        [*WORDS[:2], "--app-dir=/elsewhere", *WORDS[2:]],
        [*WORDS, "--reload"],  # a word more
        WORDS[:4],  # words fewer
        ["sh", "-c", "uvicorn analyst_api:app --app-dir /elsewhere", *WORDS[3:]],
        [*WORDS[:5], "localhost", *WORDS[6:]],
        [*WORDS[:7], "http"],
        [],
    ):
        _refused(committed, imported_from, commanded(words))
    plainly = "not a JSON list of words written plainly"
    for written in (
        "CMD " + " ".join(WORDS),  # shell form: a shell reads it when the image starts
        "CMD " + json.dumps(WORDS, separators=(",", ":")),  # written with other blanks
        "CMD " + json.dumps(WORDS).replace("--app-dir", "--app\\u002ddir"),  # with an escape
        "CMD " + json.dumps(WORDS).replace("[", "[ "),
        "CMD " + json.dumps(WORDS[:-1] + [8090]),  # a number among the words
        "CMD " + json.dumps({"--app-dir": "/app/tools/commentary_rag"}),
        "CMD " + json.dumps(WORDS).replace('"', "'"),
    ):
        _refused(plainly, imported_from, image(MANIFESTS, command=written + "\n"))
    _refused("the last stage has 0 CMD", imported_from, image(MANIFESTS, command=""))
    _refused("the last stage has 2 CMD", imported_from, image(MANIFESTS, COMMAND.strip()))
    # the command of an earlier stage is not the image's
    earlier = STAND_IN.replace("AS runtime", "AS build") + BASE + "WORKDIR /app\n"
    _refused("the last stage has 0 CMD", imported_from, earlier)
    form = "not an instruction as the committed Dockerfile writes them"
    _refused(form, imported_from, image(MANIFESTS, 'ENTRYPOINT ["sh", "-c"]'))


def _files(folder: Path, dockerfile: bytes, context: bytes = b"") -> Path:
    folder.mkdir()
    (folder / "Dockerfile").write_bytes(dockerfile)
    (folder / "Dockerfile.dockerignore").write_bytes(context)
    return folder


def test_the_two_files_are_read_as_their_bytes_are(tmp_path):
    plain = STAND_IN.encode()
    rules = b"*\n!tools/commentary_rag/*.py\n!data/manifests/a.json\n!data/manifests/b.json\n"
    assert missing_from(_files(tmp_path / "plain", plain, rules), PINNED) == []
    other = "characters other than printable ASCII and line feeds"
    # A lone carriage return between a RUN and the COPY of the manifests. A reader of text
    # takes it for the end of a line and finds the COPY; in the file the two are one line.
    one_line = STAND_IN.replace(MANIFESTS, "RUN echo checking\r" + MANIFESTS).encode()
    assert one_line != plain
    odd = {
        "a lone carriage return": one_line,
        "lines ended by carriage return and line feed": plain.replace(b"\n", b"\r\n"),
        "a byte order mark": b"\xef\xbb\xbf" + plain,
        "a control character before a keyword": plain.replace(b"COPY data", b"\x1fCOPY data"),
        "a tab after a keyword": plain.replace(b"COPY data", b"COPY\tdata"),
        "a tab before a keyword": plain.replace(b"COPY data", b"\tCOPY data"),
        "a no-break space between two names": plain.replace(b"a.json data", b"a.json\xc2\xa0data"),
        "a vertical tab between two names": plain.replace(b"a.json data", b"a.json\x0bdata"),
        "a form feed between two names": plain.replace(b"a.json data", b"a.json\x0cdata"),
        "a zero byte": plain + b"\x00",
        "a letter that is not ASCII": plain.replace(b"a.json", b"\xc3\xa4.json"),
    }
    for told, dockerfile in odd.items():
        assert dockerfile != plain, told
        folder = _files(tmp_path / told, dockerfile)
        _refused(f"the Dockerfile: {other}", missing_from, folder, PINNED)
    odd_rules = {
        "rules ended by carriage return and line feed": rules.replace(b"\n", b"\r\n"),
        "a lone carriage return in a rule": rules.replace(b"b.json\n", b"b.json\rjunk\n"),
        "a rule after a byte order mark": b"\xef\xbb\xbf" + rules,
        "a rule after a no-break space": rules.replace(b"!data", b"\xc2\xa0!data"),
        "a rule after a tab": rules.replace(b"!data", b"\t!data"),
        "a form feed in a rule": rules.replace(b"b.json\n", b"b.json\x0cjunk\n"),
    }
    for told, context in odd_rules.items():
        assert context != rules, told
        folder = _files(tmp_path / told, plain, context)
        _refused(f"the build context's rules: {other}", missing_from, folder, PINNED)
    # a blank at the end of a line, which a reader may or may not drop
    blank = "a line that ends in a blank"
    trailing = _files(tmp_path / "blank", plain.replace(b"WORKDIR /app\n", b"WORKDIR /app \n"))
    _refused(f"the Dockerfile: {blank}", missing_from, trailing, PINNED)
    trailing = _files(tmp_path / "blank rule", plain, rules.replace(b"a.json\n", b"a.json \n"))
    _refused(f"the build context's rules: {blank}", missing_from, trailing, PINNED)


def test_a_link_in_the_checkout_is_refused(tmp_path, monkeypatch):
    link = "is a link in the checkout, which this check does not read"
    monkeypatch.setattr(holdout, "REPO", _checkout(tmp_path / "plain"))
    assert misplaced(STAND_IN, PINNED) == []  # plain files and folders are read
    # a manifest that is a link to a file elsewhere
    linked = _checkout(tmp_path / "a manifest")
    (tmp_path / "elsewhere.json").write_text("{}")
    (linked / "data/manifests/b.json").unlink()
    (linked / "data/manifests/b.json").symlink_to(tmp_path / "elsewhere.json")
    monkeypatch.setattr(holdout, "REPO", linked)
    _refused(f"data/manifests/b.json {link}", misplaced, STAND_IN, PINNED)
    # the lock's module a link, in a folder that is none
    linked = _checkout(tmp_path / "the module")
    (tmp_path / "elsewhere.py").write_text("")
    (linked / "tools/commentary_rag/holdout.py").unlink()
    (linked / "tools/commentary_rag/holdout.py").symlink_to(tmp_path / "elsewhere.py")
    monkeypatch.setattr(holdout, "REPO", linked)
    _refused(f"tools/commentary_rag/holdout.py {link}", misplaced, STAND_IN, PINNED)
    # the pilot's folder a link to a folder elsewhere that holds the module
    linked = _checkout(tmp_path / "the folder")
    (linked / "tools/commentary_rag").rename(tmp_path / "pilot")
    (linked / "tools/commentary_rag").symlink_to(tmp_path / "pilot", target_is_directory=True)
    monkeypatch.setattr(holdout, "REPO", linked)
    _refused(f"tools/commentary_rag {link}", misplaced, STAND_IN, PINNED)
    # a folder above the manifests a link
    linked = _checkout(tmp_path / "a folder above")
    (linked / "data").rename(tmp_path / "data")
    (linked / "data").symlink_to(tmp_path / "data", target_is_directory=True)
    monkeypatch.setattr(holdout, "REPO", linked)
    _refused(f"data {link}", misplaced, STAND_IN, PINNED)
    # Only the paths this check looks up are looked at: a link among the other files of a
    # copied folder is not, although the build copies it.
    linked = _checkout(tmp_path / "another file")
    (linked / "tools/commentary_rag/helper.py").symlink_to(tmp_path / "elsewhere.py")
    monkeypatch.setattr(holdout, "REPO", linked)
    assert misplaced(STAND_IN, PINNED) == []


def test_a_copy_with_a_flag_is_refused_whatever_the_flag():
    flag = "a flag, and the committed Dockerfile copies without one"
    # After WORKDIR /app/data/manifests a linked COPY to that path does not write into the
    # folder as a COPY without the flag does: where a flag puts a file is not read here.
    linked = (
        BASE
        + "WORKDIR /app/data/manifests\n"
        + "COPY tools/commentary_rag /app/tools/commentary_rag\n"
        + "COPY data/manifests/a.json /app/data/manifests/\n"
        + "COPY --link data/manifests/b.json /app/data/manifests\n"
        + COMMAND
    )
    _refused(flag, misplaced, linked, PINNED)
    for flagged in (
        "--link",
        "--linkother",  # no flag of Docker's
        "--link=false",
        "--from=build",
        "--chown=1001:1001",
        "--chmod=644",
        "--parents",
        "--exclude=*.json",
        "-x",
    ):
        with_flag = STAND_IN.replace("COPY data", f"COPY {flagged} data")
        assert with_flag != STAND_IN
        _refused(flag, misplaced, with_flag, PINNED)
    # In the last stage alone: of a stage before it nothing is in the image, and what its
    # instructions say is not read, a COPY with a flag included.
    before_it = BASE.replace("AS runtime", "AS build") + "COPY --link anything /tmp/\n"
    assert misplaced(before_it + STAND_IN, PINNED) == []
    # after the first source, and in the place of the destination
    _refused(flag, misplaced, STAND_IN.replace("a.json data", "a.json --link data"), PINNED)
    _refused(flag, misplaced, image("COPY data/manifests/a.json --link"), PINNED)


def test_a_copy_in_another_form_than_the_committed_two_is_refused():
    plain = "not plain paths of the build context and an absolute destination"
    for line in (
        "COPY data/manifests/a.json data/manifests/",  # a destination that is not absolute
        "COPY data/manifests/a.json .",
        "COPY data/manifests/a.json ./",
        "COPY data/manifests/a.json /app/data/manifests/.",
        "COPY data/manifests/a.json /app/data/../data/manifests/",
        "COPY data/manifests/a.json /app/data/manifests//",
        "COPY data/manifests/a.json /",
        "COPY data/manifests/a.json $HOME/",  # a variable
        "COPY data/manifests/a.json /app/${DATA}/manifests/",
        "COPY $MANIFEST /app/data/manifests/",
        "COPY data/manifests/*.json /app/data/manifests/",  # a wildcard
        "COPY data/manifests/?.json /app/data/manifests/",
        "COPY data/manifests/[ab].json /app/data/manifests/",
        'COPY "data/manifests/a.json" /app/data/manifests/',  # quotes
        "COPY 'data/manifests/a.json' /app/data/manifests/",
        'COPY ["data/manifests/a.json", "/app/data/manifests/"]',  # a JSON list
        "COPY /data/manifests/a.json /app/data/manifests/",  # a source from a root
        "COPY ./data/manifests/a.json /app/data/manifests/",
        "COPY data/../data/manifests/a.json /app/data/manifests/",
        "COPY data/manifests/ /app/data/manifests/",  # a source written with a slash
        "COPY data//manifests/a.json /app/data/manifests/",
        "COPY data\\manifests\\a.json /app/data/manifests/",
        "COPY data/manifests/a.json  /app/data/manifests/",  # two blanks between two words
        "COPY /app/data/manifests/",  # no source
    ):
        _refused(plain, copies, image(line))
    # To a destination without a slash a file is written as a file of that name, or into a
    # folder of that name where the image has one: which of the two is not read here.
    one_folder = "to a destination without a slash at its end the committed Dockerfile copies one"
    for line in (
        "COPY data/manifests/a.json /app/data/manifests",
        "COPY data/manifests/a.json data/manifests/b.json /app/data/manifests",
        "COPY services/ingestion/src data/manifests/a.json /app/data/manifests",
        "COPY services/ingestion/src services/ingestion/tests /app/both",
    ):
        _refused(one_folder, copies, image(line))
    with_slash = "a folder copied to a destination written with a slash"
    _refused(with_slash, copies, image("COPY services/ingestion/src /app/services/ingestion/src/"))
    _refused(with_slash, copies, image("COPY data/manifests/a.json services/ingestion/src /app/x/"))


def test_an_instruction_in_another_form_than_the_committed_file_s_is_refused():
    form = "not an instruction as the committed Dockerfile writes them"
    for line in (
        "copy data/manifests/c.json /app/data/manifests/",  # small letters
        "Copy data/manifests/c.json /app/data/manifests/",
        " COPY data/manifests/c.json /app/data/manifests/",  # not at the start of its line
        "COPY  data/manifests/c.json /app/data/manifests/",  # two blanks after the keyword
        "COPY",  # nothing after the keyword
        "ADD data/manifests/c.json /app/data/manifests/",  # keywords the committed file lacks
        "ARG ROOT=/app",
        "ONBUILD COPY data/manifests/c.json /app/data/manifests/",
        'SHELL ["/bin/sh", "-c"]',
        "LABEL lock=held",
        "VOLUME /app/data",
        "STOPSIGNAL SIGTERM",
        "data/manifests/c.json /app/data/manifests/",
    ):
        _refused(form, misplaced, image(MANIFESTS, line), PINNED)
    goes_on = "not an indented line of the instruction"
    a, rest = "COPY data/manifests/a.json \\\n", "data/manifests/b.json /app/data/manifests/"
    for lines in (
        a + rest,  # the next line not indented
        a + "\n    " + rest,  # an empty line inside
        a + "    # data/manifests/c.json \\\n    " + rest,  # a comment inside
        a + "# data/manifests/c.json\n    " + rest,
        MANIFESTS + "\nRUN true \\",  # the last line of an instruction, and the next one follows
    ):
        _refused(goes_on, misplaced, image(lines), PINNED)
    assert misplaced(image(a + "    " + rest), PINNED) == []
    no_blank = "a backslash at the end of a line without a blank before it"
    _refused(no_blank, misplaced, image(a.replace(" \\", "\\") + "    " + rest), PINNED)
    _refused(no_blank, misplaced, image(MANIFESTS, "RUN echo \\\\", "    true"), PINNED)
    document = "a here-document, which this check does not read"
    hidden = "RUN cat <<EOF\nCOPY data/manifests/b.json /app/data/manifests/\nEOF"
    within = image("COPY data/manifests/a.json /app/data/manifests/", hidden)
    _refused(document, misplaced, within, PINNED)
    _refused(document, misplaced, image(MANIFESTS, "COPY <<EOF /app/data/manifests/c.json"), PINNED)
    directive = "a parser directive other than '# syntax=docker/dockerfile:1'"
    for first in (
        "# escape=`",
        "#escape=`",
        "# ESCAPE = `",
        "# syntax=example/other:1",
        "# syntax = docker/dockerfile:1",
        "# check=skip=all",
    ):
        _refused(directive, misplaced, first + "\n" + STAND_IN, PINNED)
    assert misplaced("# syntax=docker/dockerfile:1\n" + STAND_IN, PINNED) == []
    folder = "not one absolute folder written plainly"
    for to in ("app", "/app /srv", "$HOME", '"/app"', "/app/", "/app/../srv", "."):
        _refused(folder, misplaced, image(MANIFESTS, "WORKDIR " + to), PINNED)


def test_a_stage_begins_as_the_committed_file_s_two_do():
    stage = "not 'FROM image@sha256:digest AS name'"
    digest = "base@sha256:" + "0" * 64
    for first in (
        "FROM base",
        "FROM base AS runtime",  # an image that is not pinned
        f"FROM {digest}",  # a stage without a name
        f"FROM {digest} as runtime",
        f"FROM --platform=linux/amd64 {digest} AS runtime",
        "FROM $BASE AS runtime",
        f"FROM {digest[:-1]} AS runtime",  # a digest one digit short
        f"FROM {digest}  AS runtime",
    ):
        _refused(stage, misplaced, STAND_IN.replace(BASE, first + "\n"), PINNED)
    # A stage built on an earlier one would hold what that one copies. A stage is named by
    # its name alone, never by a digest, so the form admits none.
    build = BASE.replace("AS runtime", "AS build") + MANIFESTS + "\n"
    on_it = build + STAND_IN.replace(BASE, "FROM build AS runtime\n").replace(MANIFESTS + "\n", "")
    _refused(stage, misplaced, on_it, PINNED)
    _refused("before the first FROM", misplaced, "WORKDIR /app\n" + STAND_IN, PINNED)
    _refused("the Dockerfile has no FROM", misplaced, "# no image\n\n# " + COMMAND, PINNED)
    _refused("the Dockerfile has no FROM", misplaced, "", PINNED)


def test_the_rules_of_the_build_context_are_read_in_the_committed_forms_alone():
    rules = (
        "*\n"
        "!data/manifests/a.json\n"
        "# !data/manifests/c.json\n"
        "!data/manifests/e.json\n"
        "data/manifests/e.json\n"
        "!data/manifests/f.json\n"
        "**/f.json\n"
        "!tools/commentary_rag/*.py\n"
        "tools/commentary_rag/test_*.py\n"
    )
    assert in_context(rules, "data/manifests/a.json")
    assert not in_context(rules, "data/manifests/b.json")  # never admitted
    assert not in_context(rules, "data/manifests/c.json")  # admitted in a comment only
    assert not in_context(rules, "data/manifests/e.json")  # admitted, then excluded by name
    assert not in_context(rules, "data/manifests/f.json")  # admitted, then excluded by a pattern
    assert in_context(rules, "tools/commentary_rag/holdout.py")
    assert not in_context(rules, "tools/commentary_rag/test_holdout.py")
    assert not in_context(rules, "tools/commentary_rag/split/holdout.py")  # * is of one name
    assert in_context("", "data/manifests/a.json")  # no rule: everything is in the context
    # a rule for a folder holds for what is in it, until a later rule matches
    assert not in_context("tools\n", LOCK)
    assert in_context("tools\n!tools/commentary_rag\n", LOCK)
    assert not in_context("tools\n!tools/commentary_rag\n**/holdout.py\n", LOCK)
    assert not in_context("**/commentary_rag\n", LOCK)
    assert in_context("commentary_rag\nholdout.py\n", LOCK)  # a path is from the context's root
    # a name that begins with two dots is a name of the context
    assert in_context("*\n!data/manifests/a.json\n..cache\n", "data/manifests/a.json")
    assert not in_context("..cache\n", "..cache")
    form = "not of a form the committed ignore file uses"
    for rule in (
        "..",  # leaves the context
        "../data",
        "data/../manifests",
        "!../data/manifests/a.json",
        ".",
        "./data",
        "/data",
        "data/",
        "data//manifests",
        "?.json",
        "[ab].json",
        "data\\manifests",
        "**",
        "data/**",
        "**/data/a.json",
        "data/**/a.json",
        "*/a.json",  # * in another name than the last
        "da*/a.json",
        "***",
        " data",
        "data manifests",
        "!",
        "!!data",
        "! data",
    ):
        _refused(form, in_context, rule + "\n", "data/manifests/a.json")


# Every tracked Dockerfile is built by the CI job ``images`` (issue #99), with the build context
# the Compose files give it. The job's build steps run in bash with ``docker`` replaced by a
# function that records its arguments, so the check reads what the job would build, whatever
# shell form the step takes, and builds nothing.

ROOT = DEPLOY.parents[1]  # the repository itself: the autouse fixture moves holdout.REPO
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"


def _tracked(pattern: str) -> list[str]:
    listed = subprocess.run(
        ["git", "ls-files", pattern], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return listed.stdout.split()


class _ComposeLoader(yaml.SafeLoader):
    """Compose's merge tags (``!override``, ``!reset``) read as the plain value they tag."""


_ComposeLoader.add_multi_constructor(
    "!",
    lambda loader, suffix, node: (
        loader.construct_sequence(node)
        if isinstance(node, yaml.SequenceNode)
        else loader.construct_mapping(node)
        if isinstance(node, yaml.MappingNode)
        else loader.construct_scalar(node)
    ),
)


def compose_contexts() -> dict[str, set[str]]:
    """Each Dockerfile a tracked Compose file builds, with the contexts it builds it in, both as
    paths from the repository's root. A build without a context (an override) adds nothing."""
    found: dict[str, set[str]] = {}
    for name in _tracked("*compose*.yml"):
        text = (ROOT / name).read_text(encoding="utf-8")
        services = (yaml.load(text, Loader=_ComposeLoader) or {}).get("services") or {}
        for service in services.values():
            build = service.get("build")
            if isinstance(build, str):
                build = {"context": build}
            if not build or "context" not in build:
                continue
            context = posixpath.normpath(posixpath.join(posixpath.dirname(name), build["context"]))
            dockerfile = posixpath.normpath(
                posixpath.join(context, build.get("dockerfile", "Dockerfile"))
            )
            found.setdefault(dockerfile, set()).add(context)
    return found


def _build(arguments: list[str]) -> tuple[str, str]:
    """The Dockerfile and the context of one ``docker build``, in the forms the job uses."""
    assert arguments[:1] == ["build"], f"the images job runs docker {arguments[:1]}"
    dockerfile, given = None, []
    rest = iter(arguments[1:])
    for word in rest:
        if word in ("-f", "--file"):
            dockerfile = next(rest)
        elif word in ("-t", "--tag"):
            next(rest)
        else:
            assert not word.startswith("-"), f"a docker build flag this check does not read: {word}"
            given.append(word)
    assert len(given) == 1, f"a docker build without exactly one context: {arguments}"
    return posixpath.normpath(dockerfile or posixpath.join(given[0], "Dockerfile")), (
        posixpath.normpath(given[0])
    )


def ci_builds(calls: Path, workflow: Path = WORKFLOW) -> dict[str, set[str]]:
    """Each Dockerfile the job ``images`` builds, with the contexts it builds it in; ``calls`` is
    a scratch file for the recorded arguments."""
    steps = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]["images"]["steps"]
    record = (
        'docker() { printf \'%s\\n\' "$@" >>"$DOCKER_CALLS"; echo \'--\' >>"$DOCKER_CALLS"; }\n'
    )
    found: dict[str, set[str]] = {}
    for step in steps:
        script = step.get("run", "")
        if "docker build" not in script:
            continue
        calls.write_text("")
        subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", record + script],
            cwd=ROOT,
            env={"PATH": os.environ["PATH"], "DOCKER_CALLS": str(calls)},
            check=True,
        )
        words = calls.read_text().splitlines()
        call: list[str] = []
        for word in words:
            if word != "--":
                call.append(word)
                continue
            dockerfile, context = _build(call)
            found.setdefault(dockerfile, set()).add(context)
            call = []
    return found


def test_every_tracked_dockerfile_is_built_in_ci_with_the_context_compose_gives_it(tmp_path):
    compose = compose_contexts()
    expected = {
        dockerfile: compose.get(dockerfile, {posixpath.dirname(dockerfile)})
        for dockerfile in _tracked("*Dockerfile")
    }
    assert ci_builds(tmp_path / "docker-calls") == expected
