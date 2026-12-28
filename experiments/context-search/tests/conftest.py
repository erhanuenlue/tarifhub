"""The tests run without a network, a key, Ollama and e5, in the product's environment: scripts/analyst python -m pytest."""

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from common import EVIDENCE  # noqa: E402

sys.path.insert(0, str(EVIDENCE))


@pytest.fixture(autouse=True)
def _alone(monkeypatch):
    """No key reaches a test; pytest-socket (--disable-socket) keeps the network out."""
    for name in ("TARIFHUB_ANTHROPIC_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(name, raising=False)
