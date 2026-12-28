"""Every test works in a folder of its own, with a lock of its own, and never reaches a model."""

import os
import tempfile

_BOX = tempfile.mkdtemp(prefix="reason-review-")
os.environ["REASON_REVIEW_RUNS"] = os.path.join(_BOX, "runs")
os.environ["REASON_REVIEW_LOCK"] = os.path.join(_BOX, "lock")
os.environ["DSPY_CACHEDIR"] = os.path.join(_BOX, "dspy")
os.environ.pop("REASON_REVIEW_OTLP", None)
os.environ.pop("TARIFHUB_ANTHROPIC_KEY", None)
os.environ.pop("ANTHROPIC_API_KEY", None)

import pytest

from reason_review import models


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a test tried to reach a model")

    monkeypatch.setattr(models, "_ollama", refuse)
    monkeypatch.setattr(models, "_claude", refuse)
