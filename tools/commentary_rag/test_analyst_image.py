"""The Change Analyst image holds every manifest the holdout lock reads (deploy/analyst/).

The lock fails closed without a manifest ``holdout.DOCUMENTS`` pins: an image built without one
provisions nothing and answers every request with 503. The Dockerfile copies each manifest by
name, and its build context admits each by name (Dockerfile.dockerignore), so a manifest that is
pinned without both lines is missing from the image, and so is one copied to another folder than
the lock reads, one a later instruction writes other bytes over, or one excluded again by a later
rule of the context.

This check reads the two files alone, and no image is built. It reads the Dockerfile's lines as
Docker's reader does (continued lines, comment and empty lines inside them, the blanks after a
keyword), and of its last stage what COPY, ADD and WORKDIR write and the folder its CMD imports
from. What Docker reads by further rules is not guessed at: a Dockerfile with a here-document, an
escape directive or an ENTRYPOINT, a COPY, ADD or WORKDIR written with quotes, a backslash, a
variable or as a JSON list, and a rule of the build context with a character class or a backslash
are refused. Not read at all: what a RUN does to the files, and what the base image brings. The
image checks itself at build time (the Dockerfile's ``holdout.lock()`` step). Each rule written
here was observed on Docker itself (BuildKit, images built from scratch on 2026-12-07).
"""

from __future__ import annotations

import json
import posixpath
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import holdout

DEPLOY = holdout.REPO / "deploy" / "analyst"


LOCK = "tools/commentary_rag/holdout.py"  # the module whose place in the image names its root

# What Docker's reader takes for the blanks between a keyword and the rest of its line.
_BLANKS = re.compile(r"[\t\v\f\r ]+")
# A line goes on with the next where it ends in one backslash, blanks after it or not.
_GOES_ON = re.compile(r"([^\\])\\[ \t]*$|^\\[ \t]*$")
# COPY flags that change neither which bytes are written nor where.
_PLAIN_FLAGS = ("--chown=", "--chmod=", "--link")


def _is_folder(source: str) -> bool:
    return (holdout.REPO / source).is_dir()


def _exists(path: str) -> bool:
    return (holdout.REPO / path).exists()


def _beneath(place: str, folder: str) -> str | None:
    """``place`` relative to ``folder`` when it lies beneath it."""
    start = folder.rstrip("/") + "/"
    return place[len(start) :] if place.startswith(start) else None


def _instructions(dockerfile: str) -> list[tuple[str, str]]:
    """Every instruction of the Dockerfile as Docker's reader takes it: its keyword in capitals
    and the rest of its line. A line that ends in a backslash goes on with the next, blanks after
    the backslash or not, and comment lines and empty lines inside it are left out without ending
    it; the pieces are joined as they are. A line ends at a line feed, with or without a carriage
    return before it. Refused: an ``escape`` directive, which changes that backslash, and a
    here-document, whose lines Docker does not read as instructions."""
    lines = [line[:-1] if line.endswith("\r") else line for line in dockerfile.split("\n")]
    assert not any(re.match(r"\s*#\s*escape\s*=", line, re.IGNORECASE) for line in lines), (
        "the Dockerfile names its own escape character: its lines are not read"
    )

    def piece(line: str) -> tuple[str, bool]:  # the line without its backslash, and whether it ends
        if going_on := _GOES_ON.search(line):
            return line[: going_on.start()] + (going_on.group(1) or ""), False
        return line, True

    found, at = [], 0
    while at < len(lines):
        first = lines[at].lstrip()
        line, ended = piece("" if first.startswith("#") else first)
        at += 1
        while not ended and at < len(lines):
            following, at = lines[at], at + 1
            if following.strip() and not following.lstrip().startswith("#"):
                more, ended = piece(following)
                line += more
        if not line.strip():
            continue
        keyword, rest = (_BLANKS.split(line.strip(), maxsplit=1) + [""])[:2]
        keyword = keyword.upper()
        assert not (keyword in ("RUN", "COPY", "ADD", "ONBUILD") and "<<" in rest), (
            f"{keyword} {rest}: a here-document, whose lines this check does not read"
        )
        found.append((keyword, rest.strip()))
    return found


def _last_stage(dockerfile: str) -> list[tuple[str, str]]:
    """The instructions of the last stage: nothing of an earlier stage is in the image unless a
    COPY ``--from`` brings it."""
    stage: list[tuple[str, str]] = []
    for keyword, rest in _instructions(dockerfile):
        if keyword == "FROM":
            stage = []
        else:
            stage.append((keyword, rest))
    return stage


def _words(keyword: str, rest: str) -> list[str]:
    """The words of a COPY, an ADD or a WORKDIR, where they are written plainly. Docker also
    reads quotes, backslashes, variables and a JSON list there, each by rules of its own: this
    check reads none of them, and refuses the line rather than place its bytes by guess."""
    assert not (set(rest) & set("\"'\\$") or rest.startswith("[")), (
        f"{keyword} {rest}: written with quotes, a backslash, a variable or as a JSON list, "
        "which this check does not read"
    )
    return rest.split()


def _workdir(workdir: str, rest: str) -> str:
    words = _words("WORKDIR", rest)
    assert len(words) == 1, f"WORKDIR {rest}: not one folder"
    return posixpath.normpath(posixpath.join(workdir, words[0]))


def copies(
    dockerfile: str, is_folder=_is_folder, dockerignore: str = ""
) -> list[tuple[str | None, str, bool]]:
    """What the last stage writes into the image, in the Dockerfile's order: each source of the
    build context with the absolute path it is written to, and whether it is a folder (a relative
    destination under the WORKDIR). Docker writes a folder's contents into the destination, with
    or without a slash after it; a file goes under its own name into a destination that ends with
    a slash or a dot, takes several sources or is a folder of the image, and else becomes the
    destination itself. A folder of the image is one the stage made before or one an earlier
    folder COPY brought with it, and a folder COPY brings only the folders the build context
    holds: those its rules do not exclude, and those with a member the rules admit again. This
    check does not list the checkout, so where the rules exclude a folder and admit anything
    again, it does not know whether the image has that folder.

    Bytes this check cannot name have the source None and count for their destination and
    everything beneath it: a COPY ``--from`` another stage or with a flag other than ``--chown``,
    ``--chmod`` and ``--link``, an ADD, a source with a wildcard, and a file copied without a
    slash to a place where such bytes may have made a folder or where it is not known whether a
    folder is. RUN is not read."""
    workdir, found, folders = "/", [], {"/"}
    readmits = any(
        rule.strip().startswith("!") for rule in dockerignore.splitlines() if rule[:1] != "#"
    )

    def made(folder: str) -> None:  # the folder and those above it are folders of the image
        while folder not in folders:
            folders.add(folder)
            folder = posixpath.dirname(folder)

    def brought(place: str) -> bool | None:
        """Whether an earlier folder COPY brought a folder to ``place``; None: not known."""
        known = True
        for source, target, folder in found:
            inside = _beneath(place, target) if source is not None and folder else None
            member = inside and posixpath.normpath(posixpath.join(source, inside))
            if member and is_folder(member):
                if in_context(dockerignore, member):
                    return True
                known = known and not readmits  # excluded itself: a member may be admitted again
        return False if known else None

    def unnamed(place: str) -> bool:  # bytes this check cannot name were written here or above
        return any(
            source is None and (place == target or _beneath(place, target) is not None)
            for source, target, _ in found
        )

    for keyword, rest in _last_stage(dockerfile):
        if keyword == "WORKDIR":
            workdir = _workdir(workdir, rest)
            made(workdir)
        elif keyword in ("COPY", "ADD"):
            words = _words(keyword, rest)
            flags = []
            while words and words[0].startswith("--"):  # flags stand before the first source
                flags.append(words.pop(0))
            assert len(words) > 1, f"{keyword} {rest}: no source and destination"
            *sources, destination = words
            place = posixpath.normpath(posixpath.join(workdir, destination))
            named = (
                keyword == "COPY"
                and all(flag.startswith(_PLAIN_FLAGS) for flag in flags)
                and not any(sign in source for source in sources for sign in "*?[")
            )
            into = (
                destination.endswith("/")
                or posixpath.basename(destination) in (".", "..")
                or len(sources) > 1
            )
            if not named:
                found.append((None, place, True))
                made(place if into else posixpath.dirname(place))
                continue
            for written in sources:
                # a source is a path of the build context, from its root, however it is written
                source = posixpath.normpath("/" + written).lstrip("/") or "."
                if is_folder(source):
                    found.append((source, place, True))
                    made(place)
                elif into or place in folders or (there := brought(place)):
                    found.append((source, posixpath.join(place, posixpath.basename(source)), False))
                    made(place)
                elif there is None or unnamed(place):  # a folder or not: not known
                    found.append((None, place, True))
                else:
                    found.append((source, place, False))
                    made(posixpath.dirname(place))
    return found


def imported_from(dockerfile: str) -> str | None:
    """The folder the image's command imports its modules from: the ``--app-dir`` of the last
    CMD of the last stage, a relative one under the WORKDIR the command runs in. None when the
    command names none. Refused: an ENTRYPOINT, with which the CMD is not the command."""
    workdir, named = "/", None
    for keyword, rest in _last_stage(dockerfile):
        assert keyword != "ENTRYPOINT", (
            "the image has an ENTRYPOINT: its command is not its CMD alone, and is not read"
        )
        if keyword == "WORKDIR":
            workdir = _workdir(workdir, rest)
        elif keyword == "CMD":
            words = json.loads(rest) if rest.startswith("[") else shlex.split(rest)
            named = None
            for word, following in zip(words, [*words[1:], None]):
                if word == "--app-dir":
                    named = following
                elif word.startswith("--app-dir="):
                    named = word.partition("=")[2]
    assert "$" not in (named or ""), f"the image's command names its --app-dir by a variable: {named}"
    return posixpath.normpath(posixpath.join(workdir, named)) if named else None


def held_at(
    copied: list[tuple[str | None, str, bool]], place: str, dockerignore: str = "", exists=_exists
) -> str | None:
    """The path of the build context whose bytes the image holds at ``place`` once every
    instruction ran: the last one that writes there decides, a file by its destination, a folder
    by what the build context holds of it at that place (what the checkout holds, ``exists``,
    and the context's rules admit). None where nothing writes, where the bytes written last
    cannot be named, and where a file is copied by name that the build context excludes."""
    for source, target, folder in reversed(copied):
        inside = _beneath(place, target)
        if source is None:
            if place == target or inside is not None:
                return None
        elif not folder:
            if place == target:
                return source if in_context(dockerignore, source) else None
        elif inside is not None:
            member = posixpath.normpath(posixpath.join(source, inside))
            if exists(member) and in_context(dockerignore, member):
                return member
    return None


def misplaced(
    dockerfile: str, pinned: list[str], dockerignore: str = "", is_folder=_is_folder, exists=_exists
) -> list[str]:
    """The pinned manifests the image does not hold where its lock reads them. The image imports
    the lock from the folder its command names (``--app-dir``), and ``holdout.REPO`` is two
    folders above that module, so that one place names the root: under it every pinned manifest
    must be the manifest of that name. What a later instruction writes over it counts; a further
    copy of the manifest, or of the lock's module, to another place does not."""
    copied = copies(dockerfile, is_folder, dockerignore)
    folder = imported_from(dockerfile)
    assert folder, "the image's command names no --app-dir: where it imports the lock from"

    def held(place: str) -> str | None:
        return held_at(copied, place, dockerignore, exists)

    module = posixpath.join(folder, posixpath.basename(LOCK))
    assert held(module) == LOCK, f"the image does not hold the lock's module at {module}"
    root = posixpath.dirname(posixpath.dirname(folder))
    return [name for name in pinned if held(posixpath.join(root, name)) != name]


def _matches(pattern: str, path: str) -> bool:
    """A dockerignore pattern against a whole path, as Docker matches it: ``*`` and ``?`` stay
    inside one name; ``**`` spans folders, any number of them and none, and at the end of a
    pattern everything (so ``a/**`` is everything beneath ``a``, and not ``a`` itself)."""
    regex, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**", i):
            i += 3 if pattern.startswith("/", i + 2) else 2
            regex += ".*" if i >= len(pattern) else "(?:.*/)?"
        elif pattern[i] == "*":
            regex, i = regex + "[^/]*", i + 1
        elif pattern[i] == "?":
            regex, i = regex + "[^/]", i + 1
        else:
            regex, i = regex + re.escape(pattern[i]), i + 1
    return re.fullmatch(regex, path) is not None


def _rules(dockerignore: str) -> list[tuple[bool, str]]:
    """The rules of a dockerignore file as Docker reads them: whether each admits (``!``), and
    its pattern as a path from the context's root. A line is a comment only where ``#`` is its
    first character; blanks around a rule do not count, nor a ``./`` or a slash before it or a
    slash after it. Refused: a pattern with a character class or a backslash, which this check
    does not read, and one that leaves the context."""
    rules = []
    for line in dockerignore.removeprefix("﻿").splitlines():
        rule = line.strip()
        if not rule or line.startswith("#"):
            continue
        admits = rule.startswith("!")
        pattern = (rule[1:] if admits else rule).strip()
        assert not set(pattern) & set("[]\\"), (
            f"the build context's rule {rule}: a character class or a backslash, "
            "which this check does not read"
        )
        if pattern:
            pattern = posixpath.normpath(re.sub("/+", "/", pattern))
            pattern = pattern[1:] if len(pattern) > 1 and pattern.startswith("/") else pattern
        assert pattern not in ("", ".", "/") and not pattern.startswith(".."), (
            f"the build context's rule {rule}: not a path inside the context"
        )
        rules.append((admits, pattern))
    return rules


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

def test_every_manifest_the_lock_pins_is_in_the_image_where_the_lock_reads_it():
    pinned = sorted(str(name) for name in holdout.DOCUMENTS)
    assert pinned, "the lock pins no manifest"
    context = (DEPLOY / "Dockerfile.dockerignore").read_text(encoding="utf-8")
    assert [name for name in pinned if not in_context(context, name)] == [], (
        "not in the build context"
    )
    dockerfile = (DEPLOY / "Dockerfile").read_text(encoding="utf-8")
    assert misplaced(dockerfile, pinned, context) == [], (
        "not copied by the Dockerfile to where the lock reads it"
    )


def test_a_pinned_manifest_the_image_lacks_is_found():
    # the checks themselves, on stand-in files
    dockerfile = (
        "FROM base AS build\n"
        "COPY data/manifests/z.json /app/data/manifests/\n"
        "FROM base\n"
        "WORKDIR /app\n"
        "COPY tools/commentary_rag /app/tools/commentary_rag\n"
        "COPY data/manifests/a.json \\\n    data/manifests/b.json /app/data/manifests/\n"
        "COPY data/manifests/c.json /app/unread/\n"
        "COPY data/manifests/d.json data/manifests/d.json\n"
        "COPY --from=build /app/data/manifests/z.json /app/data/manifests/z.json\n"
        'CMD ["uvicorn", "analyst_api:app", "--app-dir", "/app/tools/commentary_rag"]\n'
    )
    # a stand-in context: the pilot's folder with the lock's module in it, every other path a file
    folder = "tools/commentary_rag"
    copied = copies(dockerfile, is_folder=folder.__eq__)
    assert copied == [
        (folder, "/app/tools/commentary_rag", True),
        ("data/manifests/a.json", "/app/data/manifests/a.json", False),
        ("data/manifests/b.json", "/app/data/manifests/b.json", False),
        ("data/manifests/c.json", "/app/unread/c.json", False),  # not where the lock reads
        ("data/manifests/d.json", "/app/data/manifests/d.json", False),  # under the WORKDIR
        (None, "/app/data/manifests/z.json", True),  # from the other stage: bytes not named
    ]  # the earlier stage's own COPY of z.json is not in the image
    assert imported_from(dockerfile) == "/app/tools/commentary_rag"
    assert held_at(copied, "/app/" + LOCK, exists=LOCK.__eq__) == LOCK
    assert held_at(copied, "/app/tools/commentary_rag/absent.py", exists=LOCK.__eq__) is None
    assert held_at(copied, "/app/data/manifests/z.json") is None
    names = [f"data/manifests/{letter}.json" for letter in "abcdz"]
    assert misplaced(dockerfile, names, is_folder=folder.__eq__, exists=LOCK.__eq__) == [
        "data/manifests/c.json",
        "data/manifests/z.json",
    ]
    # a file copied without a slash to a folder the stage made before goes into that folder
    again = dockerfile + "COPY data/manifests/e.json /app/data/manifests\n"
    assert copies(again, is_folder=folder.__eq__)[-1] == (
        "data/manifests/e.json",
        "/app/data/manifests/e.json",
        False,
    )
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
    assert in_context("", "data/manifests/a.json")  # no rule: everything is in the context


# An image like the Analyst's, on stand-in manifests: the pilot's folder and two manifests the
# lock is taken to pin, copied by name to where it reads them.
COMMAND = 'CMD ["uvicorn", "analyst_api:app", "--app-dir", "/app/tools/commentary_rag"]\n'
STAND_IN = (
    "FROM base\n"
    "WORKDIR /app\n"
    "COPY tools/commentary_rag /app/tools/commentary_rag\n"
    "COPY data/manifests/a.json data/manifests/b.json /app/data/manifests/\n" + COMMAND
)
PINNED = ["data/manifests/a.json", "data/manifests/b.json"]


def test_a_manifest_another_file_is_copied_over_is_found():
    assert misplaced(STAND_IN, PINNED) == []
    # the path the lock reads holds the bytes of another file: the last COPY onto it decides
    over = STAND_IN + "COPY data/manifests/other.json /app/data/manifests/b.json\n"
    assert misplaced(over, PINNED) == ["data/manifests/b.json"]


def test_a_manifest_copied_once_more_to_another_place_stays_where_the_lock_reads_it():
    twice = STAND_IN + "COPY data/manifests/b.json /app/archive/b.json\n"
    assert misplaced(twice, PINNED) == []


def test_a_folder_copied_to_a_destination_with_a_slash_lands_as_without_one():
    # Docker copies a folder's contents into the destination, with or without the slash
    slash = STAND_IN.replace("/app/tools/commentary_rag\n", "/app/tools/commentary_rag/\n")
    assert slash != STAND_IN
    assert misplaced(slash, PINNED) == []


def test_a_file_copied_into_a_folder_that_an_earlier_folder_copy_installed_is_found():
    # data/ is copied whole, so /app/data/manifests is a folder of the image: a file copied there
    # later, without a slash, goes into it and writes over the manifest of its name
    whole = (
        "FROM base\n"
        "WORKDIR /app\n"
        "COPY tools/commentary_rag /app/tools/commentary_rag\n"
        "COPY data /app/data\n" + COMMAND
    )
    folders = {"tools/commentary_rag", "data", "data/manifests", "over"}.__contains__
    files = {LOCK, *PINNED, "over/b.json"}.__contains__
    assert misplaced(whole, PINNED, is_folder=folders, exists=files) == []
    over = whole + "COPY over/b.json /app/data/manifests\n"
    assert copies(over, is_folder=folders)[-1] == (
        "over/b.json",
        "/app/data/manifests/b.json",
        False,
    )
    assert misplaced(over, PINNED, is_folder=folders, exists=files) == ["data/manifests/b.json"]


def test_a_manifest_that_a_copy_from_another_stage_writes_over_is_found():
    # what another stage holds is not known here: where it writes, nothing is taken for pinned
    build = "FROM base AS build\nRUN touch /tmp/other.json\n"
    onto = build + STAND_IN + "COPY --from=build /tmp/other.json /app/data/manifests/b.json\n"
    assert misplaced(onto, PINNED) == ["data/manifests/b.json"]
    into = build + STAND_IN + "COPY --from=build /tmp/other.json /app/data/manifests/\n"
    assert misplaced(into, PINNED) == PINNED
    # elsewhere it writes over nothing, and a manifest copied after it is the manifest again
    assert misplaced(build + STAND_IN + "COPY --from=build /tmp/other.json /opt/\n", PINNED) == []
    again = onto + "COPY data/manifests/b.json /app/data/manifests/\n"
    assert misplaced(again, PINNED) == []
    # without the slash it is not known whether the other stage left a folder of that name
    unsure = onto + "COPY data/manifests/b.json /app/data/manifests/b.json\n"
    assert misplaced(unsure, PINNED) == ["data/manifests/b.json"]
    # an ADD and a wildcard write bytes this check cannot name either
    for unnamed in ("ADD over.tar /app/data/manifests/\n", "COPY over/*.json /app/data/manifests/\n"):
        assert misplaced(STAND_IN + unnamed, PINNED) == PINNED


def test_a_folder_member_that_the_build_context_excludes_writes_over_nothing():
    # over/ is copied onto the manifests' folder: its a.json replaces the pinned one, and its
    # b.json would, but the context excludes that file, so the image keeps the pinned b.json
    over = STAND_IN + "COPY over /app/data/manifests/\n"
    folders = {"tools/commentary_rag", "over"}.__contains__
    files = {LOCK, *PINNED, "over/a.json", "over/b.json"}.__contains__
    assert misplaced(over, PINNED, "", is_folder=folders, exists=files) == PINNED
    assert misplaced(over, PINNED, "over/b.json\n", is_folder=folders, exists=files) == [
        "data/manifests/a.json"
    ]
    # and a manifest copied by name that the context excludes is not in the image
    assert misplaced(STAND_IN, PINNED, "data/manifests/b.json\n") == ["data/manifests/b.json"]


def test_a_second_copy_of_the_lock_module_names_no_second_root():
    # the image imports the lock from its --app-dir alone: a further copy of the module, kept
    # elsewhere, is read by nothing and needs no manifests beside it
    twice = STAND_IN + (
        "COPY tools/commentary_rag/holdout.py /archive/tools/commentary_rag/holdout.py\n"
    )
    assert misplaced(twice, PINNED) == []


def test_an_image_that_does_not_hold_the_lock_where_it_imports_it_is_refused():
    module = "COPY tools/commentary_rag /app/tools/commentary_rag\n"
    for broken, reason in [
        (STAND_IN.replace(COMMAND, ""), "names no --app-dir"),
        (STAND_IN.replace(module, ""), "does not hold the lock's module"),
        (STAND_IN.replace(module, module.replace("/app/tools", "/srv/tools")), "does not hold"),
        (STAND_IN + "COPY --from=build /x /app/tools/commentary_rag/\n", "does not hold"),
    ]:
        try:
            misplaced(broken, PINNED)
        except AssertionError as refused:
            assert reason in str(refused), str(refused)
        else:
            raise AssertionError("passed: " + reason)


def test_the_folder_the_image_imports_from_is_the_one_its_last_command_names():
    assert imported_from(STAND_IN) == "/app/tools/commentary_rag"
    relative = "FROM base\nWORKDIR /app\nCMD uvicorn analyst_api:app --app-dir=tools/commentary_rag\n"
    assert imported_from(relative) == "/app/tools/commentary_rag"
    # the last command decides, and this one names no folder
    assert imported_from(STAND_IN + 'CMD ["python", "-m", "http.server"]\n') is None


def _refused(reason: str, check, *given) -> None:
    """``check`` refuses what it is given, and says why."""
    try:
        check(*given)
    except AssertionError as refused:
        assert reason in str(refused), str(refused)
    else:
        raise AssertionError("passed: " + reason)


# What each of the tests below expects was built with Docker on 2026-12-07 (BuildKit, an image
# from scratch for every case) and read from the image: evidence page, second recheck.


def test_the_dockerfile_is_read_line_by_line_as_docker_reads_it():
    # the blanks after a keyword: a tab or a form feed, and the keyword in small letters
    other = "data/manifests/other.json /app/data/manifests/b.json\n"
    for keyword in ("COPY\t", "COPY\f", "copy ", "Copy \t "):
        assert misplaced(STAND_IN + keyword + other, PINNED) == ["data/manifests/b.json"], keyword
    # a line that goes on takes the next one with it: the COPY below is then no instruction
    only_a = STAND_IN.replace(" data/manifests/b.json", "")
    later = "COPY data/manifests/b.json /app/data/manifests/\n"
    assert misplaced(only_a, PINNED) == ["data/manifests/b.json"]
    assert misplaced(only_a + later, PINNED) == []
    for told, run in {
        "a backslash": "RUN true \\\n",
        "a backslash and blanks after it": "RUN true \\ \t\n",
        "a backslash before a carriage return": "RUN true \\\r\n",
        "a comment line inside": "RUN true \\\n  # a remark\n",
        "empty lines inside": "RUN true \\\n\n   \n",
    }.items():
        assert misplaced(only_a + run + later, PINNED) == ["data/manifests/b.json"], told
    # two backslashes are a backslash of the command's own: the line ends there
    assert misplaced(only_a + "RUN echo \\\\\n" + later, PINNED) == []
    # a Dockerfile with carriage returns reads as without them
    assert misplaced(STAND_IN.replace("\n", "\r\n"), PINNED) == []
    assert _instructions("# a remark\n\n  run true \\\n   && false\nCOPY\ta b\n") == [
        ("RUN", "true    && false"),
        ("COPY", "a b"),
    ]


def test_a_dockerfile_in_a_form_this_check_does_not_read_is_refused():
    over = "data/manifests/other.json /app/data/manifests/b.json\n"
    for unread, reason in [
        # Docker reads no instruction inside a here-document, and the name of its end is its own
        (STAND_IN + "RUN cat > /tmp/notes <<EOF\nCOPY " + over + "EOF\n", "a here-document"),
        (STAND_IN + "COPY <<EOF /app/notes\nCOPY " + over + "EOF\n", "a here-document"),
        ("# escape=`\n" + STAND_IN, "its own escape character"),
        # Docker puts a value in a variable's place, and this check has none
        (STAND_IN + "ENV NAME=b.json\nCOPY data/x.json /app/data/manifests/${NAME}\n", "a variable"),
        (STAND_IN + "ARG FROM=data/manifests\nCOPY $FROM/other.json /app/data/\n", "a variable"),
        (STAND_IN.replace("WORKDIR /app", "ENV ROOT=/srv\nWORKDIR $ROOT"), "a variable"),
        (STAND_IN + 'COPY "data/manifests/other.json" /app/data/manifests/b.json\n', "quotes"),
        (STAND_IN + "COPY data/manifests/other.json /app/data/manifests/b\\.json\n", "a backslash"),
        (STAND_IN + 'COPY ["data/manifests/other.json", "/app/b.json"]\n', "a JSON list"),
        (STAND_IN + "COPY data/manifests/other.json\n", "no source and destination"),
        (STAND_IN + "WORKDIR /app /srv\n", "not one folder"),
        # with an ENTRYPOINT the CMD is what that program is given, not what runs
        (STAND_IN + 'ENTRYPOINT ["python", "-m", "elsewhere"]\n', "an ENTRYPOINT"),
    ]:
        _refused(reason, misplaced, unread, PINNED)


def test_a_copy_with_a_flag_this_check_does_not_know_names_no_bytes():
    by_name = "COPY data/manifests/a.json data/manifests/b.json /app/data/manifests/\n"
    assert by_name in STAND_IN
    # who owns the bytes, their mode and how the layer is linked change no byte and no place
    for flags in ("--chown=1001:1001", "--chmod=644 --link", "--link"):
        flagged = STAND_IN.replace(by_name, by_name.replace("COPY", "COPY " + flags))
        assert misplaced(flagged, PINNED) == [], flags
    # --parents keeps the source's folders under the destination, --exclude leaves files out,
    # --from takes another stage's files: where such a COPY writes, nothing is named
    for flags in ("--parents", "--exclude=*.json", "--from=build", "--link --parents"):
        flagged = STAND_IN.replace(by_name, by_name.replace("COPY", "COPY " + flags))
        assert misplaced(flagged, PINNED) == PINNED, flags


def test_a_destination_that_ends_in_a_dot_is_a_folder_and_a_source_is_a_path_of_the_context():
    a = "data/manifests/a.json"
    start = "FROM base\nWORKDIR /app\n"
    # a file goes into a destination that names a folder by a dot, as into one with a slash
    for destination in ("data/manifests/.", "/app/data/manifests/.", "data/manifests/"):
        assert copies(f"{start}COPY {a} {destination}\n")[-1] == (a, "/app/" + a, False)
    assert copies(f"{start}COPY {a} .\n")[-1] == (a, "/app/a.json", False)
    # and becomes the destination itself where that names no folder
    assert copies(f"{start}COPY {a} data/manifests\n")[-1] == (a, "/app/data/manifests", False)
    # however a source is written, it is the path from the context's root
    for written in ("/" + a, "./" + a, "data/elsewhere/../manifests/a.json"):
        assert copies(f"{start}COPY {written} data/manifests/\n")[-1] == (a, "/app/" + a, False)


def test_a_folder_the_build_context_excludes_is_no_folder_of_the_image():
    # skeleton/ is copied onto /app/data and holds a folder manifests/; a manifest is then copied
    # to /app/data/manifests, without a slash
    skeleton = (
        "FROM base\n"
        "WORKDIR /app\n"
        "COPY tools/commentary_rag /app/tools/commentary_rag\n"
        "COPY skeleton /app/data\n"
        "COPY data/manifests/b.json /app/data/manifests\n" + COMMAND
    )
    folders = {"tools/commentary_rag", "skeleton", "skeleton/manifests"}.__contains__
    files = {LOCK, "data/manifests/b.json", "skeleton/readme", "skeleton/manifests/keep"}
    b = ["data/manifests/b.json"]

    def lacks(rules: str) -> list[str]:
        return misplaced(skeleton, b, rules, is_folder=folders, exists=files.__contains__)

    # the context holds the folder, with its members or without them: the image has the folder,
    # and the manifest goes into it under its own name
    for rules in ("", "skeleton/manifests/*\n", "skeleton/manifests/**\n"):
        assert lacks(rules) == [], rules
    # the context excludes the folder, though the checkout holds it: the image has none there,
    # and the manifest becomes a file of the folder's name
    excluded = "skeleton/manifests\n"
    assert copies(skeleton, folders, excluded)[-1] == (b[0], "/app/data/manifests", False)
    assert lacks(excluded) == b
    # excluded, and a rule admits something again: Docker then brings the folder if a member of
    # it is admitted. This check does not list the checkout and cannot tell: nothing is named
    for rules in ("skeleton/manifests\n!skeleton/manifests/keep\n", "skeleton\n!skeleton/readme\n"):
        assert copies(skeleton, folders, rules)[-1] == (None, "/app/data/manifests", True), rules
        assert lacks(rules) == b, rules


def test_the_rules_of_the_build_context_are_read_as_docker_reads_them():
    b = "data/manifests/b.json"
    # a ./ or a slash before a rule, a slash after it and blanks around it do not count
    for rule in ("./data/manifests/b.json", "/data/manifests/b.json/", "  data/manifests/b.json \t"):
        assert not in_context(rule + "\n", b), rule
        assert in_context("*\n ! " + rule + "\n", b), rule
    # a line is a comment only where # is its first character
    assert in_context("#x\n", "#x")
    assert not in_context(" #x\n", "#x")
    # ** spans folders, any number and none; at the end of a rule it is everything beneath
    assert not in_context("**/b.json\n", b)
    assert not in_context("**/b.json\n", "b.json")
    assert not in_context("data/**/b.json\n", b)
    assert not in_context("data/**/b.json\n", "data/b.json")
    assert not in_context("data/**\n", b)
    assert in_context("data/**\n", "data")
    assert in_context("data/*\n", "data") and not in_context("data/*\n", "data/manifests")
    # a rule this check does not read is refused, not passed over as matching nothing
    for rule in ("data/manifests/[b].json", "!data/manifests/[ab].json", "data/manifests/b\\.json"):
        _refused("a character class or a backslash", in_context, "*\n" + rule + "\n", b)
    for rule in ("..", "../data", "./", "!"):
        _refused("not a path inside the context", in_context, rule + "\n", b)
