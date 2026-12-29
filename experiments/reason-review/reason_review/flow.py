"""The flow as a LangGraph StateGraph: reader, code, critic, person. One model call per step, every state saved.

    reader -> code -> critic (once per marked sentence) -> person
      ^         |        |
      |         +--------+-- an unreadable answer is asked for once more
      +-- a second reading, at most once, only if the critic left no sentence and the switch is on
"""

import operator
import time
from collections.abc import Callable
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from . import cases, config, request, trace

TRIES = 2
SWITCHES = {
    "reader": "small",  # small or large
    "instruction": "hand",  # hand, gepa or product
    "critic": "large",  # large, small or None (off)
    "code_line": True,  # the critic sees which positions code found in the sentence
    "reread": False,
    "pass": 1,
}


class Case(TypedDict, total=False):
    change: str
    switches: dict
    round: int  # 1, or 2 for the second reading
    tries: int  # unreadable answers of the reader in this round
    answer: dict  # the reader's last answer, as it came
    answers: Annotated[list, operator.add]  # every answer of a model, whole and as it came; never shown and never traced
    marked: list | None  # sentences the reader calls a reason; None while its answer cannot be read
    rows: list  # the reader's answer per sentence, with the positions code found
    verdicts: Annotated[list, operator.add]  # one per answer of the critic
    calls: Annotated[list, operator.add]  # every model call: who, model, seconds, tokens, cost
    path: Annotated[list, operator.add]  # every step that happened
    decision: dict


def seed(switches: dict, attempt: int) -> int:
    return switches["pass"] + (100 if attempt == 2 else 0)


def _pending(case: Case) -> list[tuple[str, int]]:
    """The marked sentences of this round without a readable verdict, and the number of the next try."""
    now = [v for v in case.get("verdicts", []) if v["round"] == case["round"]]
    done = {v["sid"] for v in now if v["urteil"] != "unlesbar" or v["attempt"] == TRIES}
    return [(sid, 1 + sum(v["sid"] == sid for v in now)) for sid in case["marked"] or [] if sid not in done]


def result(case: Case) -> dict:
    """What the flow shows, what it struck and what stays open. Without the critic every marked sentence is shown."""
    marked = case.get("marked")
    if marked is None:
        return {"readable": False, "shown": [], "struck": [], "open": []}
    if not case["switches"]["critic"]:
        return {"readable": True, "shown": marked, "struck": [], "open": []}
    last = {v["sid"]: v for v in case.get("verdicts", [])}  # the latest word on each sentence; the earlier ones stay in the state
    now = {sid: v["urteil"] for sid, v in last.items() if v["round"] == case["round"]}
    return {
        "readable": "unlesbar" not in now.values(),
        "shown": [sid for sid in marked if now.get(sid) == "bleibt"],
        "struck": [v for v in last.values() if v["urteil"] == "weg"],
        "open": [v for v in last.values() if v["urteil"] in ("unklar", "unlesbar")],
    }


def build(ask: Callable[..., dict], saver):
    """``ask(role, model, text, schema, change_id, seed, at)`` answers one request; ``at`` says where in the run it stands."""

    def call(role: str, model: str, text: str, schema: dict, case: Case, at: dict) -> tuple[dict, dict, dict]:
        """The answer, what the page shows of the call, and the answer whole with its place in the run."""
        switches = case["switches"]
        full = {"role": role, "pass": switches["pass"], **at}
        answer = ask(role, config.MODELS[model], text, schema, case["change"], seed(switches, at["attempt"]), full)
        kept = ("model", "seconds", "waited_s", "input_tokens", "output_tokens", "cost_usd", "stop")
        return answer, full | {key: answer[key] for key in kept}, full | answer

    def reader(case: Case) -> dict:
        again = case.get("marked") is not None  # a readable reading lies behind us, so this is the second one
        round_ = 2 if again else case.get("round", 1)
        attempt = 1 if again else case.get("tries", 0) + 1
        struck = [v["sid"] for v in case.get("verdicts", []) if v["round"] == 1 and v["urteil"] != "unlesbar"]
        text = request.reader_text(
            config.instruction(case["switches"]["instruction"]), case["change"], struck if round_ == 2 else None
        )
        name = "Leser" if round_ == 1 else "Leser (zweiter Blick)"
        with _step(name, "invoke_agent", case, gen_ai__agent__name=name):
            schema = request.reader_schema(cases.sids(case["change"]))
            answer, record, whole = call("reader", case["switches"]["reader"], text, schema, case, {"round": round_, "attempt": attempt})
        return {"round": round_, "answer": answer, "answers": [whole], "marked": None, "calls": [record], "path": [_at("reader")]}

    def code(case: Case) -> dict:
        with _step("Satznummern prüfen", "execute_tool", case, gen_ai__tool__name="Satznummern prüfen"):
            rows, problem = request.read_reader(case["answer"], cases.sids(case["change"]))
        if rows is None:
            return {"tries": case.get("tries", 0) + 1, "path": [_at("code", problem=problem)]}
        named = cases.table(case["change"])
        return {
            "tries": 0,
            "marked": [row["s"] for row in rows if row["grund"]],
            "rows": [row | {"nennt": named[row["s"]]} for row in rows],
            "path": [_at("code")],
        }

    def critic(case: Case) -> dict:
        sid, attempt = _pending(case)[0]
        switches = case["switches"]
        text = request.critic_text(config.instruction("critic"), case["change"], sid, switches["code_line"])
        with _step("Gegenleser", "invoke_agent", case, gen_ai__agent__name="Gegenleser", reason_review__sentence=sid):
            at = {"round": case["round"], "attempt": attempt, "sid": sid}
            answer, record, whole = call("critic", switches["critic"], text, request.CRITIC_SCHEMA, case, at)
        read, problem = request.read_critic(answer)
        verdict = {"sid": sid, "round": case["round"], "attempt": attempt, **(read or {"urteil": "unlesbar"})}
        return {"verdicts": [verdict], "answers": [whole], "calls": [record], "path": [_at("critic", sid=sid, problem=problem)]}

    def person(case: Case) -> dict:
        decision = interrupt({"change": case["change"], **result(case)})
        with _step("Mensch entscheidet", None, case, reason_review__step="person"):
            return {"decision": decision, "path": [_at("person")]}

    def after_code(case: Case) -> str:
        if case["marked"] is None:
            return "reader" if case["tries"] < TRIES else "person"
        return "critic" if case["switches"]["critic"] and case["marked"] else "person"

    def after_critic(case: Case) -> str:
        if _pending(case):
            return "critic"
        now = result(case)
        return "reader" if case["switches"]["reread"] and case["round"] == 1 and now["readable"] and not now["shown"] else "person"

    graph = StateGraph(Case)
    for node in (reader, code, critic, person):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "reader")
    graph.add_edge("reader", "code")
    graph.add_conditional_edges("code", after_code, ["reader", "critic", "person"])
    graph.add_conditional_edges("critic", after_critic, ["critic", "reader", "person"])
    graph.add_edge("person", END)
    return graph.compile(checkpointer=saver)


def _at(step: str, **more) -> dict:
    return {"step": step, "at": round(time.time(), 3)} | {k: v for k, v in more.items() if v}


def _step(name: str, operation: str | None, case: Case, **attributes):
    return trace.span(f"{operation or 'step'} {name}", operation, **attributes)


def config_of(run: str) -> dict:
    return {"configurable": {"thread_id": run}, "recursion_limit": 200}


def halt(app, run: str) -> dict | None:
    """What the run shows a person while it waits for a decision, or None."""
    return next((i.value for task in app.get_state(config_of(run)).tasks for i in task.interrupts), None)


def advance(app, run: str, change_id: str, switches: dict, pause_after: str | None = None) -> None:
    """Start a run, or go on from its last saved step. A run that waits for a person stays where it is."""
    if change_id not in cases.changes():
        raise SystemExit(f"STOP: unknown change {change_id!r}")
    given = SWITCHES | switches
    if set(given) != set(SWITCHES) or given["reader"] not in config.MODELS or given["critic"] not in (None, *config.MODELS):
        raise SystemExit("STOP: unknown switch")
    state = app.get_state(config_of(run))
    if halt(app, run) is not None or (state.values and not state.next):
        return
    start = None if state.next else {"change": change_id, "switches": given, "round": 1}
    with trace.span("invoke_workflow Grund finden", "invoke_workflow", gen_ai__workflow__name="Grund finden", gen_ai__conversation__id=run):
        app.invoke(start, config_of(run), durability="sync", interrupt_after=[pause_after] if pause_after else None)


def decide(app, run: str, decision: dict) -> bool:
    """Carry a person's decision into the run. Only a halt that was shown can be answered."""
    if halt(app, run) is None:
        return False
    with trace.span("invoke_workflow Grund finden", "invoke_workflow", gen_ai__workflow__name="Grund finden", gen_ai__conversation__id=run):
        app.invoke(Command(resume=decision), config_of(run), durability="sync")
    return True
