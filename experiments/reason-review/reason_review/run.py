"""One live run in a process of its own. It keeps nothing in memory that the saved state does not hold: kill it at any
moment and the same command goes on from the last saved step.

    python -m reason_review.run <run> --change A07 [--switches '{"critic": null}'] [--pause-after code]
    python -m reason_review.run <run> --decide bestätigt
"""

import argparse
import json
import os
import time

from langgraph.checkpoint.sqlite import SqliteSaver

from . import config, flow, models

DATABASE = "live.sqlite"
DECISIONS = ("bestätigt", "abgelehnt")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("--change")
    parser.add_argument("--switches", type=json.loads, default={})
    parser.add_argument("--pause-after", choices=("reader", "code", "critic"))
    parser.add_argument("--decide", choices=DECISIONS)
    args = parser.parse_args()
    config.RUNS.mkdir(parents=True, exist_ok=True)
    flag = config.RUNS / f"{args.run}.waiting"  # there while the run waits for the local model

    def waiting(now: bool) -> None:
        flag.touch() if now else flag.unlink(missing_ok=True)

    def ask(role, model, text, schema, change_id, seed, at) -> dict:
        return models.send(model, text, schema, change_id=change_id, seed=seed, waiting=waiting)

    with SqliteSaver.from_conn_string(str(config.RUNS / DATABASE)) as saver:
        app = flow.build(ask, saver)
        if args.decide:
            if not flow.decide(app, args.run, {"urteil": args.decide, "von": os.environ.get("REASON_REVIEW_PERSON", "Mensch"), "at": round(time.time(), 3)}):
                raise SystemExit("STOP: this run does not wait for a decision")
        else:
            flow.advance(app, args.run, args.change, args.switches, args.pause_after)
            while args.pause_after and flow.halt(app, args.run) is None:  # stands still until it is stopped from outside
                time.sleep(1)


if __name__ == "__main__":
    main()
