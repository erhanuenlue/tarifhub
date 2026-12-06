"""The Change Analyst image holds every manifest the holdout lock reads (deploy/analyst/).

The lock fails closed without a manifest ``holdout.DOCUMENTS`` pins: an image built without one
provisions nothing and answers every request with 503. The Dockerfile copies each manifest by
name, and its build context admits each by name (Dockerfile.dockerignore), so a manifest that is
pinned without both lines is missing from the image, and so is one copied to another folder than
the lock reads, one a later instruction writes other bytes over, or one excluded again by a later
rule of the context. This check reads the two files alone, no image is built, and of the
Dockerfile only what its last stage copies and the folder its command imports from; the image
checks itself at build time (the Dockerfile's ``holdout.lock()`` step).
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


def _is_folder(source: str) -> bool:
    return (holdout.REPO / source).is_dir()


def _exists(path: str) -> bool:
    return (holdout.REPO / path).exists()


def _beneath(place: str, folder: str) -> str | None:
    """``place`` relative to ``folder`` when it lies beneath it."""
    start = folder.rstrip("/") + "/"
    return place[len(start) :] if place.startswith(start) else None


def _last_stage(dockerfile: str) -> list[tuple[str, str]]:
    """The instructions of the last stage, each as its keyword and the rest of its line
    (continuation lines joined, comment lines left out): nothing of an earlier stage is in the
    image unless a COPY ``--from`` brings it."""
    stage: list[tuple[str, str]] = []
    for line in dockerfile.replace("\\\n", " ").splitlines():
        keyword, _, rest = line.strip().partition(" ")
        if keyword.upper() == "FROM":
            stage = []
        elif keyword and not keyword.startswith("#"):
            stage.append((keyword.upper(), rest.strip()))
    return stage


def copies(dockerfile: str, is_folder=_is_folder) -> list[tuple[str | None, str, bool]]:
    """What the last stage writes into the image, in the Dockerfile's order: each source of the
    build context with the absolute path it is written to, and whether it is a folder (a relative
    destination under the WORKDIR). Docker writes a folder's contents into the destination, with
    or without a slash after it; a file goes under its own name into a destination that ends with
    a slash, takes several sources or is a folder of the image, and else becomes the destination
    itself. A folder of the image is one the stage made before or one an earlier folder COPY
    brought with it. Bytes this check cannot name have the source None and count for their
    destination and everything beneath it: a COPY ``--from`` another stage, an ADD, a source with
    a wildcard, and a file copied without a slash to a place where such bytes may have made a
    folder. RUN is not read."""
    workdir, found, folders = "/", [], {"/"}

    def made(folder: str) -> None:  # the folder and those above it are folders of the image
        while folder not in folders:
            folders.add(folder)
            folder = posixpath.dirname(folder)

    def brought(place: str) -> bool:  # a folder that an earlier folder COPY brought with it
        return any(
            source is not None
            and folder
            and (inside := _beneath(place, target)) is not None
            and is_folder(posixpath.normpath(posixpath.join(source, inside)))
            for source, target, folder in found
        )

    def unnamed(place: str) -> bool:  # bytes this check cannot name were written here or above
        return any(
            source is None and (place == target or _beneath(place, target) is not None)
            for source, target, _ in found
        )

    for keyword, rest in _last_stage(dockerfile):
        if keyword == "WORKDIR":
            workdir = posixpath.normpath(posixpath.join(workdir, shlex.split(rest)[0]))
            made(workdir)
        elif keyword in ("COPY", "ADD"):
            words = shlex.split(rest, comments=True)
            *sources, destination = [w for w in words if not w.startswith("--")]
            place = posixpath.normpath(posixpath.join(workdir, destination))
            named = (
                keyword == "COPY"
                and not any(w.startswith("--from") for w in words)
                and not any(sign in source for source in sources for sign in "*?[")
            )
            if not named:
                found.append((None, place, True))
                made(place if destination.endswith("/") else posixpath.dirname(place))
                continue
            into = destination.endswith("/") or len(sources) > 1
            for source in map(posixpath.normpath, sources):
                if is_folder(source):
                    found.append((source, place, True))
                    made(place)
                elif into or place in folders or brought(place):
                    found.append((source, posixpath.join(place, posixpath.basename(source)), False))
                    made(place)
                elif unnamed(place):  # a folder or not: not known, so nothing here is named
                    found.append((None, place, True))
                else:
                    found.append((source, place, False))
                    made(posixpath.dirname(place))
    return found


def imported_from(dockerfile: str) -> str | None:
    """The folder the image's command imports its modules from: the ``--app-dir`` of the last
    CMD of the last stage, a relative one under the WORKDIR the command runs in. None when the
    command names none."""
    workdir, named = "/", None
    for keyword, rest in _last_stage(dockerfile):
        if keyword == "WORKDIR":
            workdir = posixpath.normpath(posixpath.join(workdir, shlex.split(rest)[0]))
        elif keyword == "CMD":
            words = json.loads(rest) if rest.startswith("[") else shlex.split(rest)
            named = None
            for word, following in zip(words, [*words[1:], None]):
                if word == "--app-dir":
                    named = following
                elif word.startswith("--app-dir="):
                    named = word.partition("=")[2]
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
    copied = copies(dockerfile, is_folder)
    folder = imported_from(dockerfile)
    assert folder, "the image's command names no --app-dir: where it imports the lock from"

    def held(place: str) -> str | None:
        return held_at(copied, place, dockerignore, exists)

    module = posixpath.join(folder, posixpath.basename(LOCK))
    assert held(module) == LOCK, f"the image does not hold the lock's module at {module}"
    root = posixpath.dirname(posixpath.dirname(folder))
    return [name for name in pinned if held(posixpath.join(root, name)) != name]


def _matches(pattern: str, path: str) -> bool:
    """A dockerignore pattern against a whole path: ``*`` and ``?`` stay inside one name, ``**``
    spans folders (character classes are not read: these files use none)."""
    regex, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            regex, i = regex + "(?:[^/]+/)*", i + 3
        elif pattern.startswith("/**", i) and i + 3 == len(pattern):
            regex, i = regex + "(?:/.*)?", i + 3
        elif pattern.startswith("**", i):
            regex, i = regex + ".*", i + 2
        elif pattern[i] == "*":
            regex, i = regex + "[^/]*", i + 1
        elif pattern[i] == "?":
            regex, i = regex + "[^/]", i + 1
        else:
            regex, i = regex + re.escape(pattern[i]), i + 1
    return re.fullmatch(regex, path) is not None


def in_context(dockerignore: str, path: str) -> bool:
    """Whether the build context holds ``path``: of the rules that match it or a folder above it,
    the last one decides (a ``!`` rule admits, any other excludes); without one it is in. A path
    admitted by name is out again when a later rule excludes it."""
    parts = path.split("/")
    above = ["/".join(parts[: n + 1]) for n in range(len(parts))]
    inside = True
    for line in dockerignore.splitlines():
        rule = line.strip()
        if not rule or rule.startswith("#"):
            continue
        admits = rule.startswith("!")
        pattern = (rule[1:] if admits else rule).strip().strip("/")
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
