"""Invariants shared by the serial driver and offline recount. No product imports."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[2]


def read(path):
    return json.loads(path.read_bytes())


def price(usage, rates):
    hour = usage["cache_creation_1h_input_tokens"]
    short = usage["cache_creation_input_tokens"] - hour
    if (
        min(
            hour,
            short,
            usage["input_tokens"],
            usage["output_tokens"],
            usage["cache_read_input_tokens"],
        )
        < 0
    ):
        raise ValueError("Invalid token count")
    total = (
        usage["input_tokens"] * rates["input"]
        + usage["output_tokens"] * rates["output"]
        + hour * rates["cache_write_1h"]
        + short * rates["cache_write_5m"]
        + usage["cache_read_input_tokens"] * rates["cache_read"]
    ) / 1e6
    return round(total * (1.1 if usage["us_inference"] else 1), 6)


def halt(records, spent):
    streak = {}
    for r in records:
        if r.get("stop"):
            return r["stop"]
        route = r["route"]
        streak[route] = streak.get(route, 0) + 1 if r.get("failure") else 0
        if streak[route] >= 3:
            return "three technical failures"
    if spent >= 25:
        return "budget"
    return None


def provider(record, manifest):
    answer, facts = record["answer"], record["agent"]
    if (
        answer["mode"] != "LIVE"
        or record["state"]["mode"] != "LIVE"
        or answer["model"] != "ohne Modell"
    ):
        return "unexpected answer mode or model"
    if facts:
        model = manifest["routes"][record["route"]]["model"]
        if (
            facts["outcome"] == "model_mismatch"
            or facts["route"] not in (None, record["route"])
            or facts["model"] not in (None, model)
            or any(s["model"] != model for s in facts["steps"])
        ):
            return "unexpected agent model"
        if facts["outcome"] == "budget":
            return "budget"
    return None


def verify(r, manifest):
    answer, facts = r["answer"], r["agent"]
    question = answer["question"]
    if (
        provider(r, manifest)
        or question["comparison_key"] != manifest["comparison"]
        or question["positions"] != sorted(manifest["questions"][r["selection"]])
        or [question["from_edition"], question["to_edition"]] != manifest["editions"]
        or answer["search"]["index_revision"] != manifest["index"]["index_revision"]
        or answer["search"]["index_schema"] != manifest["index"]["index_schema"]
        or r["state"]["revision"] != "2"
        or r["state"]["phase"] != "done"
        or r["state"]["search_failure"]
        or r["state"]["order_failure"]
        or r["server_ms"] != round(sum(r["server_ns"]) / 1e6, 3)
        or len(r["server_ns"]) != 2
    ):
        raise ValueError("Wrong question, mode, timing or final answer")
    if not facts:
        if r["usage"] or r["state"]["agent_outcome"]:
            raise ValueError("Unexpected model usage")
        return
    if (
        facts["answer_id"] != answer["answer_id"]
        or not facts["model"]
        or r["state"]["agent_outcome"] != facts["outcome_text"]
    ):
        raise ValueError("Agent facts not displayed for this answer")
    rates = read(ROOT / "tools/commentary_rag/pricing.json")
    for usage, step in zip(r["usage"], facts["steps"], strict=True):
        if any(
            usage[k] != step[k]
            for k in (
                "input_tokens",
                "output_tokens",
                "cache_creation_input_tokens",
                "cache_read_input_tokens",
            )
        ):
            raise ValueError("Token mismatch between step and priced usage")
        if step["cost_usd"] != (price(usage, rates) if r["route"] == "claude" else 0):
            raise ValueError("Step price does not match token counts")
