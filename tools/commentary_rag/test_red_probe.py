"""Temporary probe for PR #266: this test fails on purpose, so that `commentary-rag` must be red."""


def test_red_probe() -> None:
    raise AssertionError("red probe of PR #266")
