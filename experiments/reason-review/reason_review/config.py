"""Every model, parameter, price and path of the experiment, in one place."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
DATA = ROOT / "data"
RUNS = Path(os.environ.get("REASON_REVIEW_RUNS", ROOT / "runs"))  # local working state, ignored by Git
EVIDENCE = REPO / "docs/evidence/2026-12-28-reason-review"
ANSWERS = EVIDENCE / "answers"  # the only folder that may change while an arm runs

SMALL = "qwen3:4b-instruct-2507-q4_K_M"
LARGE = "claude-sonnet-5-6"
WRITER = "claude-opus-5-6"
MODELS = {"small": SMALL, "large": LARGE}  # what a reader or critic may be; the writer is no part of the flow

OLLAMA = "http://127.0.0.1:11434"
NUM_CTX = 8192
NUM_PREDICT = 4096  # the most the small model may write: several times a long reading, and far from the end of the context
SMALL_TURN = ("<|im_start|>user\n", "<|im_end|>\n<|im_start|>assistant\n")  # its own chat marks around one request
EFFORT = {LARGE: "medium", WRITER: "high"}
MAX_TOKENS = 16000
USD_PER_MILLION = {LARGE: (2.0, 10.0), WRITER: (4.0, 20.0)}  # input, output; Anthropic's list prices of December 2026
MAX_USD = 40.0  # all runs together, a guard against a loop
SPEND = Path(os.environ.get("REASON_REVIEW_SPEND", RUNS / "spend.jsonl"))

LOCK = Path(os.environ.get("REASON_REVIEW_LOCK", "/tmp/tarifhub-schwere-laeufe.lock"))  # shared with other sessions

INSTRUCTIONS = {
    "hand": DATA / "leser-von-hand.txt",
    "gepa": DATA / "leser-gepa.txt",
    "product": DATA / "leser-produkt.txt",
    "critic": DATA / "gegenleser-von-hand.txt",
}
CASES = DATA / "cases.json"
CASES_SHA256 = "5d40801a499fe27f71a93edd1b206f774a9d72b1bd5c085a3dabcbb20de06481"
KNOWN_JUDGEMENT = REPO / "docs/evidence/2026-12-24-section-reader/44-urteil-erhan.json"
SHEET = "gruende-fedf2f4377b5"


def instruction(name: str) -> str:
    return INSTRUCTIONS[name].read_text(encoding="utf-8").strip()


def cost(model: str, input_tokens: int, output_tokens: int) -> float:
    per_input, per_output = USD_PER_MILLION.get(model, (0.0, 0.0))
    return (input_tokens * per_input + output_tokens * per_output) / 1_000_000
