"""The Change Analyst image holds every manifest the holdout lock reads (deploy/analyst/).

The lock fails closed without a manifest ``holdout.DOCUMENTS`` pins: an image built without one
provisions nothing and answers every request with 503. The Dockerfile copies each manifest by
name, and its build context admits each by name (Dockerfile.dockerignore), so a manifest that is
pinned without both lines is missing from the image. This check reads the two files alone, no
image is built; the image checks itself at build time (the Dockerfile's ``holdout.lock()`` step).
"""

from __future__ import annotations

import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import holdout

DEPLOY = holdout.REPO / "deploy" / "analyst"


def copied(dockerfile: str) -> set[str]:
    """Every source path of the Dockerfile's COPY instructions (continuation lines joined)."""
    sources: set[str] = set()
    for line in dockerfile.replace("\\\n", " ").splitlines():
        words = shlex.split(line, comments=True)
        if words[:1] == ["COPY"]:
            paths = [w for w in words[1:] if not w.startswith("--")]
            sources.update(paths[:-1])  # the last is the destination
    return sources


def admitted(dockerignore: str) -> set[str]:
    """Every path the build context admits by name (its ``!`` lines)."""
    return {
        line[1:].strip() for line in dockerignore.splitlines() if line.startswith("!")
    }


def test_every_manifest_the_lock_pins_is_copied_into_the_image():
    pinned = sorted(str(name) for name in holdout.DOCUMENTS)
    assert pinned, "the lock pins no manifest"
    in_image = copied((DEPLOY / "Dockerfile").read_text(encoding="utf-8"))
    in_context = admitted(
        (DEPLOY / "Dockerfile.dockerignore").read_text(encoding="utf-8")
    )
    assert [name for name in pinned if name not in in_image] == [], (
        "not copied by the Dockerfile"
    )
    assert [name for name in pinned if name not in in_context] == [], (
        "not in the build context"
    )


def test_a_pinned_manifest_the_image_lacks_is_found():
    # the check itself, on stand-in files: one manifest copied and admitted, one only pinned
    dockerfile = "COPY data/manifests/a.json \\\n    data/manifests/b.json /app/data/manifests/\n"
    assert copied(dockerfile) == {"data/manifests/a.json", "data/manifests/b.json"}
    assert admitted("*\n!data/manifests/a.json\n# !data/manifests/c.json\n") == {
        "data/manifests/a.json"
    }
