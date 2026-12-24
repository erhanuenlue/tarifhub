"""What is fixed before the first counted run, and the check that it still is.

    python freeze.py write     # offline; needs Ollama's list of models
    python freeze.py check

Pinned are the plan, the questions and every script by SHA-256, the product code by the Git trees of its
folders, the frozen files of V1b, the models by the digest Ollama lists, the prompts, the stores and the tools.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import urllib.request
from importlib.metadata import version

from design import ARMS, COMPARISON, FOLDER, HERE, READER, ROOT

FILE = FOLDER / "freeze.json"
TREES = ("tools/commentary_rag", "services/ingestion", "apps/tarifguard", "data/manifests")
FROZEN = (
    "tools/commentary_rag/judge_v2.json", "tools/commentary_rag/second_check.json",
    "docs/evidence/2026-12-16-judge-v2/freeze.json", "docs/evidence/2026-12-16-judge-v2/measurement-plan.md",
    "docs/evidence/2026-12-20-evidence-answer/approvals.json", "docs/evidence/2026-12-18-pair-b/scripts/smoke.py",
    "docs/evidence/2026-12-21-search-ways/scripts/metrics.py", "docs/evidence/2026-12-21-search-ways/sheet-erhan.md",
    "docs/evidence/2026-12-21-search-ways/sheet-key.json",
)  # fmt: skip


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def commit() -> str:
    """The commit the runs are made from."""
    return _git("rev-parse", "HEAD")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pinned() -> dict:
    """What can be read again offline at any later commit."""
    own = [FOLDER / "plan.md", FOLDER / "questions.json", *sorted(HERE.glob("*.py")), *sorted(HERE.glob("*.cjs"))]
    return {
        "files": {f.relative_to(FOLDER).as_posix(): _sha(f.read_bytes()) for f in own},
        "frozen": {f: _sha((ROOT / f).read_bytes()) for f in FROZEN},
    }


def installed() -> dict:
    """Models, tools, prompts and stores of this machine."""
    sys.path.insert(0, str(ROOT / "tools/commentary_rag"))
    import agent_search  # noqa: PLC0415
    import claim_verifier  # noqa: PLC0415
    import evidence_agent  # noqa: PLC0415
    import evidence_order  # noqa: PLC0415
    import generation  # noqa: PLC0415
    import product_evidence  # noqa: PLC0415
    import section_reader  # noqa: PLC0415

    with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=15) as answer:
        listed = {m["name"]: m["digest"] for m in json.loads(answer.read())["models"]}
    with urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=15) as answer:
        ollama = json.loads(answer.read())["version"]
    vectors = json.loads((ROOT / "tools/commentary_rag/evidence_queries.json").read_text(encoding="utf-8"))
    said = subprocess.run(["pdftotext", "-v"], capture_output=True, text=True, check=False).stderr.splitlines()[0]
    return {
        "models": {tag: listed[tag] for tag in (*(a["model"] for a in ARMS.values()), READER.removeprefix("ollama/"))},
        "tools": {
            "ollama": ollama, "pdftotext": said.rpartition(" ")[2], "transformers": version("transformers"),
            "sentence-transformers": version("sentence-transformers"), "python": platform.python_version(), "macos": platform.mac_ver()[0],
        },
        "prompts_sha256": {
            "comparison path, system": _sha(generation.SYSTEM_PROMPT.encode()),
            "comparison path, instruction": _sha(evidence_agent.INSTRUCTION.encode()),
            "comparison path, facts": product_evidence.facts_version(),
            "agent of the product page": _sha(agent_search.SYSTEM_PROMPT.encode()),
            "model order": _sha(evidence_order.SYSTEM_PROMPT.encode()),
            "source check V0": claim_verifier.wording_sha256(),
            "section reader": section_reader.PROMPT_VERSION,
        },
        "comparison": COMPARISON,
        "index": {k: vectors[k] for k in ("index_schema", "index_revision", "settings_sha256", "model")},
        "stores_sha256": {n: _sha((ROOT / ".scratch/inst" / n).read_bytes()) for n in ("store.db", "al.db")},
    }  # fmt: skip


def trees() -> dict[str, str]:
    """The Git tree of each folder of product code at HEAD."""
    return {folder: _git("rev-parse", f"HEAD:{folder}") for folder in TREES}


def check() -> None:
    """Refuse a counted run when the freeze is not pushed or anything it pins has changed."""
    held = json.loads(FILE.read_text(encoding="utf-8"))
    changed = [k for k, v in {**pinned(), "trees": trees()}.items() if held[k] != v]
    here = installed()
    changed += [k for k in here if held[k] != here[k]]
    if changed:
        raise SystemExit(f"changed since the freeze: {', '.join(changed)}")
    name = FILE.relative_to(ROOT).as_posix()
    upstream = _git("rev-parse", "--abbrev-ref", "HEAD@{upstream}")
    if _git("status", "--porcelain", "--", *TREES, FOLDER.relative_to(ROOT).as_posix()):
        raise SystemExit("the tree is not committed")
    if json.loads(_git("show", f"{upstream}:{name}")) != held:
        raise SystemExit("the freeze is not pushed")


if __name__ == "__main__":
    if sys.argv[1:] == ["write"]:
        text = json.dumps({"format": "tarifhub-model-switch-freeze/1", **pinned(), "trees": trees(), **installed()}, ensure_ascii=False, indent=1)
        FILE.write_text(text + "\n", encoding="utf-8")
    else:
        check()
        print("nothing the freeze pins has changed")
