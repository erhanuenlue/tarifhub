"""The Change Analyst image holds every manifest the holdout lock reads (deploy/analyst/).

The lock fails closed without a manifest ``holdout.DOCUMENTS`` pins: an image built without one
provisions nothing and answers every request with 503. The Dockerfile copies each manifest by
name, and its build context admits each by name (Dockerfile.dockerignore), so a manifest that is
pinned without both lines is missing from the image, and so is one copied to another folder than
the lock reads or excluded again by a later rule of the context. This check reads the two files
alone, no image is built; the image checks itself at build time (the Dockerfile's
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


def landed(dockerfile: str) -> dict[str, str]:
    """Where each path of the build context lands in the image: the sources of the last stage's
    COPY instructions with their absolute paths there (continuation lines joined, a relative
    destination under the WORKDIR). A COPY ``--from`` another stage copies nothing of the context."""
    workdir, paths = "/", {}
    for line in dockerfile.replace("\\\n", " ").splitlines():
        words = shlex.split(line, comments=True)
        keyword = words[0].upper() if words else ""
        if keyword == "FROM":  # a new stage: nothing of an earlier one is in it
            workdir, paths = "/", {}
        elif keyword == "WORKDIR":
            workdir = posixpath.join(workdir, words[1])
        elif keyword == "COPY" and not any(w.startswith("--from") for w in words[1:]):
            *sources, destination = [w for w in words[1:] if not w.startswith("--")]
            into = destination.endswith("/") or len(sources) > 1  # a folder: each under its name
            destination = posixpath.normpath(posixpath.join(workdir, destination))
            for source in sources:
                paths[source] = (
                    posixpath.join(destination, posixpath.basename(source)) if into else destination
                )
    return paths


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
    image = landed((DEPLOY / "Dockerfile").read_text(encoding="utf-8"))
    # holdout.REPO is two folders above holdout.py: in the image, where the pilot's folder lands
    module = "tools/commentary_rag"
    assert image.get(module, "").endswith("/" + module), "the pilot's folder is not copied"
    root = image[module][: -len(module)]
    assert [name for name in pinned if image.get(name) != root + name] == [], (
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
    assert landed(dockerfile) == {
        "tools/commentary_rag": "/app/tools/commentary_rag",
        "data/manifests/a.json": "/app/data/manifests/a.json",
        "data/manifests/b.json": "/app/data/manifests/b.json",
        "data/manifests/c.json": "/app/unread/c.json",  # copied, but not where the lock reads
        "data/manifests/d.json": "/app/data/manifests/d.json",  # under the WORKDIR
    }  # z.json: copied in an earlier stage only, and from it, never from the context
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
