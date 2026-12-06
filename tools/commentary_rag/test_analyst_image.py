"""The Change Analyst image holds every manifest the holdout lock reads (deploy/analyst/).

The lock fails closed without a manifest ``holdout.DOCUMENTS`` pins: an image built without one
provisions nothing and answers every request with 503. The Dockerfile copies each manifest by
name, and its build context admits each by name (Dockerfile.dockerignore), so a manifest that is
pinned without both lines is missing from the image, and so is one copied to another folder than
the lock reads, one a later COPY writes another file over, or one excluded again by a later rule
of the context. This check reads the two files alone, no image is built, and of the Dockerfile
only its COPY instructions; the image checks itself at build time (the Dockerfile's
``holdout.lock()`` step).
"""

from __future__ import annotations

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


def copies(dockerfile: str, is_folder=_is_folder) -> list[tuple[str, str, bool]]:
    """What the last stage copies from the build context, in the Dockerfile's order: each source
    with the absolute path it is written to, and whether it is a folder (continuation lines
    joined, a relative destination under the WORKDIR). Docker writes a folder's contents into the
    destination, with or without a slash after it; a file goes under its own name into a
    destination that ends with a slash, takes several sources or is a folder the stage made
    before, and else becomes the destination itself. A COPY ``--from`` another stage copies
    nothing of the context. Only COPY is read: no wildcard, no ADD and no RUN."""
    workdir, found, folders = "/", [], {"/"}

    def made(folder: str) -> None:  # the folder and those above it are folders of the image
        while folder not in folders:
            folders.add(folder)
            folder = posixpath.dirname(folder)

    for line in dockerfile.replace("\\\n", " ").splitlines():
        words = shlex.split(line, comments=True)
        keyword = words[0].upper() if words else ""
        if keyword == "FROM":  # a new stage: nothing of an earlier one is in it
            workdir, found, folders = "/", [], {"/"}
        elif keyword == "WORKDIR":
            workdir = posixpath.normpath(posixpath.join(workdir, words[1]))
            made(workdir)
        elif keyword == "COPY" and not any(w.startswith("--from") for w in words[1:]):
            *sources, destination = [w for w in words[1:] if not w.startswith("--")]
            place = posixpath.normpath(posixpath.join(workdir, destination))
            into = destination.endswith("/") or len(sources) > 1 or place in folders
            for source in map(posixpath.normpath, sources):
                if is_folder(source):
                    found.append((source, place, True))
                    made(place)
                else:
                    target = posixpath.join(place, posixpath.basename(source)) if into else place
                    found.append((source, target, False))
                    made(posixpath.dirname(target))
    return found


def written_to(copied: list[tuple[str, str, bool]], path: str) -> list[str]:
    """Every place of the image a COPY writes ``path`` of the build context to: by its own name,
    or inside a folder that is copied."""
    places = []
    for source, target, folder in copied:
        if not folder and source == path:
            places.append(target)
        elif folder and source == ".":
            places.append(posixpath.join(target, path))
        elif folder and path.startswith(source + "/"):
            places.append(posixpath.join(target, path[len(source) + 1 :]))
    return places


def held_at(copied: list[tuple[str, str, bool]], place: str, exists=_exists) -> str | None:
    """The path of the build context whose bytes the image holds at ``place`` once every COPY
    ran: the last one that writes there decides, a file by its destination, a folder by what it
    holds at that place (``exists``). None where no COPY writes."""
    for source, target, folder in reversed(copied):
        if not folder and target == place:
            return source
        if folder and place.startswith(target.rstrip("/") + "/"):
            inside = posixpath.normpath(
                posixpath.join(source, place[len(target.rstrip("/")) + 1 :])
            )
            if exists(inside):
                return inside
    return None


def misplaced(
    dockerfile: str, pinned: list[str], is_folder=_is_folder, exists=_exists
) -> list[str]:
    """The pinned manifests the image does not hold where its lock reads them. ``holdout.REPO``
    is two folders above holdout.py, so each place the image holds that module at names a root,
    and under each root every pinned manifest must be the manifest of that name: what a later
    COPY writes over it counts, a further copy of it to another place does not."""
    copied = copies(dockerfile, is_folder)
    roots = [
        posixpath.dirname(posixpath.dirname(posixpath.dirname(place)))
        for place in written_to(copied, LOCK)
        if held_at(copied, place, exists) == LOCK
    ]
    assert roots, "the lock's module is not copied into the image"
    return [
        name
        for name in pinned
        if any(held_at(copied, posixpath.join(root, name), exists) != name for root in roots)
    ]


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
    assert misplaced((DEPLOY / "Dockerfile").read_text(encoding="utf-8"), pinned) == [], (
        "not copied by the Dockerfile to where the lock reads it"
    )
    context = (DEPLOY / "Dockerfile.dockerignore").read_text(encoding="utf-8")
    assert [name for name in pinned if not in_context(context, name)] == [], (
        "not in the build context"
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
    ]  # z.json: copied in an earlier stage only, and from it, never from the context
    assert written_to(copied, LOCK) == ["/app/" + LOCK]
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
    # the image without the lock's module has no place the lock reads at
    try:
        misplaced("FROM base\nCOPY data/manifests/a.json /app/data/manifests/\n", names)
    except AssertionError as refused:
        assert "not copied" in str(refused)
    else:
        raise AssertionError("an image without the lock's module passed")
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
STAND_IN = (
    "FROM base\n"
    "WORKDIR /app\n"
    "COPY tools/commentary_rag /app/tools/commentary_rag\n"
    "COPY data/manifests/a.json data/manifests/b.json /app/data/manifests/\n"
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
