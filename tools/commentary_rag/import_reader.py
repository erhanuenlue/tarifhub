"""Which reader the import of an edition uses (ADR-035).

``import_reader.json`` holds the decision: ``local``, the small model of section_reader.py, or
``reviewed``, the larger model with a critic (reviewed_reader.py). The reviewed reader reads only
where the API answers with Claude and that route is set up (a key in its environment and a limit
above zero). On the local route nothing leaves the machine, whatever the decision says and also
where a key is present: there the local model reads, and the comparison names it.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import local_provider
import reviewed_reader

LOCAL, REVIEWED = "local", "reviewed"
DECISIONS = (LOCAL, REVIEWED)
SETTINGS = Path(__file__).with_name("import_reader.json")
# the environment's word before the file's, for a trial on a copy of the data and for tests
SWITCH = "TARIFHUB_ANALYST_IMPORT_READER"
WORKERS = 4  # changes read side by side, as in the measurement
# The model a comparison's key names when the reviewed reader has read. The key answers for
# documents, index and briefs, and 1096 approvals hang on its value (docs/evidence/
# 2026-12-20-evidence-answer/approvals.json); neither reader touches a word of what was approved.
# Who has read stands in the comparison itself (summary.reading.reader) and decides, whether a
# stored one still holds (edition_import.stands).
KEY_MODEL = f"ollama/{local_provider.DEFAULT_MODEL}"


@dataclass(frozen=True)
class Chosen:
    """The decision and, where the reviewed reader can read, its model."""

    decision: str = LOCAL
    claude: reviewed_reader.Claude | None = None


def decision(env: Mapping[str, str]) -> str:
    """``local`` or ``reviewed``; any other word is refused."""
    word = (env.get(SWITCH) or "").strip() or json.loads(SETTINGS.read_text("utf-8"))["decision"]
    if word not in DECISIONS:
        raise ValueError(f"{SWITCH}: unknown reader {word}")
    return word


def chosen(env: Mapping[str, str], *, claude_ready: bool, client=None) -> Chosen:
    """The reader of the next import. ``claude_ready`` says whether the API's answers come from
    Claude and that route is set up. The limit of the route holds for each import by itself: a
    guard against a loop, the ledger of the questions does not count it."""
    word = decision(env)
    if word == LOCAL or not claude_ready:
        return Chosen(word)
    limit = float(env["TARIFHUB_ANALYST_LIMIT_USD"])
    return Chosen(
        word, reviewed_reader.Claude(env["ANTHROPIC_API_KEY"], limit_usd=limit, client=client)
    )
