"""Prints one SHA-256 per judged answer: `python3 sample_state.py answers.json` with {name: answer of the API}.

The hash covers what the reader sees of the answer itself: the asked positions and editions, notices, overview, the part on the
pair and the positions. Left out are the ID and time of an answer, the search run and, per sentence, `found`: they describe the
search, which never decides what an answer says. «suche-6299.50» holds the `note` of GET /api/v1/comparisons/<key>/questions, hashed whole.
"""
import hashlib
import json
import sys

PARTS = ("notices", "overview", "pair", "positions")
ASKED = ("positions", "from_edition", "to_edition")


def _seen(value):
    if isinstance(value, dict):
        return {k: _seen(v) for k, v in value.items() if k != "found"}
    return [_seen(v) for v in value] if isinstance(value, list) else value


def state(answer: dict) -> str:
    seen = answer
    if "question" in answer:
        seen = {"question": {k: answer["question"][k] for k in ASKED}, **{k: _seen(answer[k]) for k in PARTS}}
    text = json.dumps(seen, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


if __name__ == "__main__":
    print(json.dumps({name: state(a) for name, a in json.load(open(sys.argv[1], encoding="utf-8")).items()}, indent=1))
