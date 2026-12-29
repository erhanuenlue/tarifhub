"""The third check inside the release gate and the API: the fault it is built for, what it may and may not change, and
that nothing changes while it is off. Invented commentary, stand-ins for every model, no network."""

import json
import threading
from types import SimpleNamespace

import httpx
import pytest

import analyst_api
import answer_gate
import decision_export
import position_check as pc
import second_check as sc
from test_analyst_api import CitingOllama, _local
from test_analyst_api import api  # noqa: F401 - the shared API fixture
from test_answer_gate import Judge, judges, refused, released
from test_brief_confirmation import TAXE
from test_change_brief import JAN, JUL
from test_change_brief import env  # noqa: F401 - the shared repository fixture
from test_judge_v2 import answer as v1b
from test_judge_v2 import chat

KEY = {"OPENAI_API_KEY": "sk-test-not-a-key"}
REASON = "Die Prüfung konnte nicht bestätigen, dass die Aussage für die gefragte Position gilt"
# one section on two positions, whose heading names neither: today's gate cannot tell them apart
TEXTS = {
    f"{JUL}/p3/s2.2/1": "2.2 Anpassungen im Nachtlabor Die Ausschreibung soll Fehlanreize beseitigen und wird vom Nachtlabor begleitet.",
    f"{JUL}/p3/s2.2/2": "Der Zuschlag 9003.00 wird auf Vollmondnächte beschränkt.",
    f"{JUL}/p4/s2.2/1": "Von der Ausschreibung betroffen ist die Position 9001.00.",
    f"{JUL}/p5/s2.6/1": "2.6 Handbuch Das Handbuch wird aktualisiert.",
}
REASONED, OTHER, TIE, MANUAL = TEXTS
RECORDS = {
    pid: {
        "passage_id": pid, "edition": JUL, "page": int(pid.split("/")[1][1:]), "section": pid.split("/")[2][1:],
        "section_title": "Handbuch" if pid == MANUAL else "Anpassungen im Nachtlabor", "text": text, "context": "",
        "document_title": "Kommentar", "page_label": "", "document_sha256": "0" * 64,
    }
    for pid, text in TEXTS.items()
}  # fmt: skip
POSITION = {**TAXE, "bag_code": "9001.00", "designation": "Mondstaub", "text_changes": [], "commentary": [], "content": [], "in_force": []}
RIGHT = "Die Ausschreibung soll Fehlanreize beseitigen."  # its passage prints no number: the tie stands on the next page
WRONG = "Der Zuschlag wird auf Vollmondnächte beschränkt."  # true of 9003.00, the other position of the section
UNTIED = "Das Handbuch wird aktualisiert."  # another section, which names 9001.00 nowhere
CLAIMS = [{"text": RIGHT, "citations": [REASONED]}, {"text": WRONG, "citations": [OTHER]}, {"text": UNTIED, "citations": [MANUAL]}]
BOTH = {"Aussage 1", "Aussage 2", "Aussage 3"}


class Models:
    """The provider behind both checks: V1b finds everything «belegt» but what ``partly`` names; the third check answers as
    a reader of what it was given would, or with ``third``."""

    def __init__(self, partly=(), third=None):
        self.partly, self.third, self.asked = partly, third, []
        self.client = httpx.Client(transport=httpx.MockTransport(self.handle))

    def handle(self, request):
        """One call of either check."""
        told = json.loads(json.loads(request.content)["messages"][1]["content"])
        if "passagen" in told:
            pid, envelope = next(iter(told["passagen"].items()))
            quote = " ".join(pc.jv.body(envelope).split()[:3])
            return chat(v1b("b", "teilweise" if told["aussage"] in self.partly else "belegt", [(pid, quote)]))
        self.asked.append(told["aussage"])
        if self.third is not None:
            answer = self.third() if callable(self.third) else self.third
            if isinstance(answer, Exception):
                raise answer
            return answer
        tied = told["aussage"] == RIGHT and TIE in told["weitere"]
        return chat({
            "meint": "x", "urteil": "ja" if tied else "nein", "begruendung": "x",
            "bindung": [{"id": TIE, "zitat": "betroffen ist die Position 9001.00"}] if tied else [],
        })  # fmt: skip


def gate(mode, models=None, *, second="enforced", claims=CLAIMS, by=None):
    models = models or Models()
    return answer_gate.gate(
        {"status": "answered", "claims": list(claims), "missing_evidence": ["etwas"]},
        positions=[POSITION], records=RECORDS, supplied=[REASONED, OTHER, MANUAL], excerpts={}, anchors=[], editions=[JUL],
        earlier=JAN, judges=by or judges(),
        second=sc.configured({**KEY, sc.SWITCH: second}, "claude", client=models.client, sleep=lambda s: None),
        third=pc.configured({**KEY, pc.SWITCH: mode}, "claude", client=models.client, sleep=lambda s: None),
    )  # fmt: skip


def test_todays_gate_shows_what_is_said_of_another_position_and_the_check_withholds_it():
    assert set(released(gate("baseline"))) == BOTH  # the fault: both judges and the second check let all three pass

    gated = gate("enforced")

    assert released(gated) == {"Aussage 1": "judges"}  # right, although its passage does not print the number
    assert refused(gated) == dict.fromkeys(("Aussage 2", "Aussage 3"), ("unconfirmed", "position_unconfirmed"))
    assert {n["reason"] for n in gated.verification["not_released"]} == {REASON}
    assert gated.verification["position_check"] | {"latency_s": 0} == {
        "mode": "enforced", "status": "ran", "asked": 3, "withheld": 2, "latency_s": 0, "cost_usd": 0.056,
    }  # fmt: skip


def test_without_the_completed_evidence_the_right_statement_would_be_lost():
    alone = {pid: r for pid, r in RECORDS.items() if pid != TIE}
    case = pc.Case("x", RIGHT, (REASONED,), (("9001.00", "Mondstaub"),))
    assert (pc.prepare(case, RECORDS).kind, pc.prepare(case, alone).kind) == ("completed", "none")


def test_where_both_withhold_the_reader_sees_the_second_checks_reason_and_both_count_it():
    gated = gate("enforced", Models(partly=[WRONG]))
    assert refused(gated)["Aussage 2"] == ("unconfirmed", "judge_partly")
    held = next(n for n in gated.verification["not_released"] if n["name"] == "Aussage 2")
    assert held["reason"] == answer_gate.REASONS["judge_partly"]
    assert (gated.verification["second_check"]["withheld"], gated.verification["position_check"]["withheld"]) == (1, 2)


def test_it_brings_nothing_back_that_another_check_withheld():
    yes = lambda: chat({"meint": "x", "urteil": "ja", "begruendung": "x",  # noqa: E731
                        "bindung": [{"id": TIE, "zitat": "Position 9001.00"}]})  # fmt: skip
    unsure = judges({"claims:0": ("says_nothing", 0.5)})
    before = gate("baseline", Models(partly=[WRONG]), by=unsure)
    models = Models(partly=[WRONG], third=yes)
    after = gate("enforced", models, by=unsure)
    assert set(released(before)) == {"Aussage 3"}
    assert set(released(after)) <= set(released(before))
    assert RIGHT not in models.asked  # what the judges did not release is not asked


def test_what_the_attribution_withholds_today_stays_withheld_when_the_check_takes_the_statement_before_it():
    """The attribution reads a statement by the ones shown before it. Without the first statement here the second one would
    count as said of the asked position, and the veto of today would be gone (the review of 8317e9e6)."""
    foreign = f"{JUL}/p6/s2.7/1"
    records = RECORDS | {foreign: RECORDS[MANUAL] | {
        "passage_id": foreign, "page": 6, "section": "2.7", "section_title": "Position 9001.00 Mondstaub",
        "text": "2.7 Position 9001.00 Mondstaub Die Prüfung im Nachtlabor entfällt.",
    }}  # fmt: skip
    claims = [{"text": "Der Zuschlag 9003.00 wird auf Vollmondnächte beschränkt.", "citations": [OTHER]},
              {"text": "Die Prüfung im Nachtlabor entfällt.", "citations": [foreign]}]  # fmt: skip

    class Second(Models):
        """The third check confirms the second statement alone."""

        def handle(self, request):
            told = json.loads(json.loads(request.content)["messages"][1]["content"])
            said = "ja" if told["aussage"] == claims[1]["text"] else "nein"
            tie = [{"id": foreign, "zitat": "Position 9001.00"}]
            self.third = chat({"meint": "x", "urteil": said, "begruendung": "x", "bindung": tie if said == "ja" else []})
            return super().handle(request)

    def over(mode):
        models = Second()
        return answer_gate.gate(
            {"status": "answered", "claims": claims, "missing_evidence": []}, positions=[POSITION, {**POSITION, "bag_code": "9003.00"}],
            records=records, supplied=[OTHER, foreign], excerpts={}, anchors=[], editions=[JUL], earlier=JAN, judges=judges(),
            second=sc.configured({**KEY, sc.SWITCH: "enforced"}, "claude", client=models.client),
            third=pc.configured({**KEY, pc.SWITCH: mode}, "claude", client=models.client),
        )  # fmt: skip

    today, enforced = over("baseline"), over("enforced")
    assert refused(today) == {"Aussage 2": ("withheld", "foreign_section")}
    assert refused(enforced) == {"Aussage 1": ("unconfirmed", "position_unconfirmed"), "Aussage 2": ("withheld", "foreign_section")}


def without_time(gated):
    shown = json.loads(json.dumps([gated.answer, gated.verification], ensure_ascii=False))
    for name in ("source_check", "second_check"):
        shown[1][name].pop("latency_s")
    return shown


@pytest.mark.parametrize("second", ["baseline", "enforced"])
def test_off_or_in_shadow_the_answer_is_the_one_of_today(second):
    models = Models()
    off, shadow = gate("baseline", models, second=second), gate("shadow", Models(), second=second)
    assert not models.asked
    assert without_time(off) == without_time(shadow)
    assert "position_check" not in off.verification
    assert off.protocol["position_check"] == {"mode": "baseline"}
    assert shadow.protocol["position_check"]["withheld"] == 2


def test_a_caller_that_names_no_third_check_gets_the_gate_of_before():
    models = Models()
    named = gate("baseline", models)
    unnamed = answer_gate.gate(
        {"status": "answered", "claims": CLAIMS, "missing_evidence": ["etwas"]},
        positions=[POSITION], records=RECORDS, supplied=[REASONED, OTHER, MANUAL], excerpts={}, anchors=[], editions=[JUL],
        earlier=JAN, judges=judges(), second=sc.configured({**KEY}, "claude", client=models.client),
    )  # fmt: skip
    assert without_time(named) == without_time(unnamed)


@pytest.mark.parametrize("failure", [
    httpx.Response(400, json={"error": {"message": "no"}}), httpx.Response(500), httpx.ConnectError("x"), httpx.ReadTimeout("x"),
    RuntimeError("a bug"), chat("{"), chat({"urteil": "ja"}), chat(""), chat("x", finish="length"),
])  # fmt: skip
def test_whatever_goes_wrong_with_the_model_withholds_every_statement_it_was_asked_about(failure):
    gated = gate("enforced", Models(third=failure))
    assert gated.answer == {"claims": []}
    assert {n["cause"] for n in gated.verification["not_released"]} == {"position_unconfirmed"}


def test_both_checks_run_at_the_same_time():
    """The second check answers only once the third one has been asked, and the other way round."""
    here = threading.Barrier(2, timeout=5)

    class Waiting(Models):
        def handle(self, request):
            here.wait()
            return super().handle(request)

    assert set(released(gate("enforced", Waiting(), claims=CLAIMS[:1]))) == {"Aussage 1"}


# --- through the API --------------------------------------------------------------------------------

BODY = {"positions": ["4700.00", "1368.00"], "from": JAN, "to": JUL}


def asked(api, monkeypatch, mode, models, **settings):  # noqa: F811
    _local(monkeypatch, CitingOllama())
    for name, value in {**KEY, pc.SWITCH: mode, **settings}.items():
        monkeypatch.setenv(name, value) if value is not None else monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(sc.cv, "shared_client", lambda: models.client)
    monkeypatch.setattr(analyst_api.claim_verifier, "configured", lambda environ, **more: ([Judge("luna"), Judge("astra")], None))
    return api.post("/api/v1/agent-runs", json=BODY)


def test_the_api_asks_the_third_check_with_the_whole_commentary_and_keeps_what_it_said(api, monkeypatch, tmp_path):  # noqa: F811
    seen = {}
    real = pc.PositionCheck.read

    def read(self, answer, rows, positions, records):
        seen.update(positions=[p["bag_code"] for p in positions], records=records, mode=self.mode)
        return real(self, answer, rows, positions, records)

    monkeypatch.setattr(pc.PositionCheck, "read", read)
    nein = lambda: chat({"meint": "x", "bindung": [], "urteil": "nein", "begruendung": "Geheimwort"})  # noqa: E731
    run = asked(api, monkeypatch, "enforced", Models(third=nein)).json()
    assert (seen["mode"], seen["positions"]) == ("enforced", BODY["positions"])
    assert len(seen["records"]) > len(run["passages"])  # more than the answering model was given
    entry = run["verification"]["position_check"]
    assert (entry["mode"], entry["asked"], entry["withheld"]) == ("enforced", entry["asked"], entry["asked"])
    assert "Geheimwort" not in json.dumps(run)
    record = json.loads((analyst_api.runs_dir() / f"{run['run_id']}.json").read_text(encoding="utf-8"))
    assert record["position_check"]["statements"][0]["outcome"] in ("no", "by_code")
    exported = decision_export.rows(SimpleNamespace(protocol=record), BODY["positions"])
    held = [r for r in exported if r["cause"] == "position_unconfirmed"]
    assert len(held) == entry["withheld"] > 0
    assert {(r["group"], r["reason"]) for r in held} == {("position_unconfirmed", REASON)}


@pytest.mark.parametrize("mode", ["", "baseline"])
def test_switched_off_the_response_is_the_one_without_the_check(api, monkeypatch, mode):  # noqa: F811
    models = Models()
    assert "position_check" not in asked(api, monkeypatch, mode, models).json()["verification"]
    assert not models.asked


def test_an_unknown_mode_refuses_the_run_and_no_request_can_set_one(api, monkeypatch):  # noqa: F811
    refusal = asked(api, monkeypatch, "on", Models())
    assert refusal.status_code == 503
    assert refusal.json()["title"] == "Dritte Prüfung falsch eingestellt"
    monkeypatch.setenv(pc.SWITCH, "")
    run = api.post("/api/v1/agent-runs", json=BODY | {"position_check": "enforced", pc.SWITCH: "enforced"}).json()
    assert "position_check" not in run["verification"]


def test_how_many_models_can_be_asked_counts_a_model_once():
    set_to = {**KEY, sc.SWITCH: "enforced", pc.SWITCH: "enforced"}
    second, third = sc.configured(set_to, "claude"), pc.configured(set_to, "claude")
    assert analyst_api._check_models([], second, third) == 1  # the same model asks both questions
    assert analyst_api._check_models([], sc.BASELINE, third) == 1
    assert analyst_api._check_models([], sc.BASELINE, pc.BASELINE) == 0
    assert analyst_api._check_models([], sc.BASELINE, pc.configured({pc.SWITCH: "enforced"}, "claude")) == 0  # no key


def test_the_check_keeps_to_the_time_of_the_whole_question(api, monkeypatch):  # noqa: F811
    given = {}
    real = pc.configured

    def configured(environ, route, **more):
        given.update(more, route=route)
        return real(environ, route, **more)

    monkeypatch.setattr(pc, "configured", configured)
    asked(api, monkeypatch, "baseline", Models())
    assert given["route"] == "local"
    assert 0 < given["left"]() < analyst_api.QUESTION_S


def test_a_stored_run_is_served_as_before_while_the_check_is_enforced(monkeypatch, tmp_path):
    """The runs of 20 December are the fallback of the demonstration: committed files, served without the gate."""
    import test_stored_runs as stored  # noqa: PLC0415 - its module fixtures are not for this file

    monkeypatch.setenv("TARIFHUB_ANALYST_STORE_URL", f"sqlite:///{tmp_path / 'none.db'}")
    from fastapi.testclient import TestClient  # noqa: PLC0415

    def served():
        client = TestClient(analyst_api.app)
        listed = client.get("/api/v1/stored-runs").json()["runs"]
        return {r["cell"]: r["state"] for r in listed}, client.get("/api/v1/stored-runs/V02").content

    monkeypatch.setenv(pc.SWITCH, "baseline")
    before = served()
    monkeypatch.setenv(pc.SWITCH, "enforced")
    assert served() == before
    assert before[0]["V02"] == "shown"
    assert json.loads(before[1])["served"]["run"]["run_id"] == stored.saved("V02")["run_id"]
