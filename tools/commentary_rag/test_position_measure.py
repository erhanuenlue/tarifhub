"""measure.py and score.py of the third check on invented statements: known verdicts give the known counts and decision,
nothing on the screen tells what the check would show, and nothing that failed makes a figure nicer. The passages are
the public ones of the search questions; a stand-in for the model, no network."""

import json
import subprocess
import sys
from pathlib import Path

import httpx
import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "docs/evidence/2026-12-29-position-check/scripts"
sys.path.insert(0, str(SCRIPTS))

import measure  # noqa: E402 - after the path
import position_check as pc  # noqa: E402
import runner  # noqa: E402
import score  # noqa: E402
from test_judge_v2 import chat  # noqa: E402
from test_position_check import refusal  # noqa: E402

TIED, POSITION, NAME = "2026-07-01/p3/s2.1/2", "1474.10", "Zytokine/Adhäsionsmoleküle/-Rezeptoren/-Inhibitoren"
NOWHERE = "2026-07-01/p7/s2.6/1"


def answered(request):
    """The model's part, played by the statement's last word."""
    told = json.loads(json.loads(request.content)["messages"][1]["content"])
    text = json.dumps(told, ensure_ascii=False)
    assert not any(word in text for word in ("search", "control", "claude", "local", "belegt", "shown"))
    word = told["aussage"].split()[-1]
    if word == "KAPUTT":
        return chat("{")
    if word == "WEG":
        return refusal(500)
    yes = pc.question().quotes
    quote = [] if word == "OHNE" else [{"id": TIED, "zitat": "Position 1474.10"}]
    verdict = {"JA": "ja", "OHNE": "ja", "NEIN": "nein", "OFFEN": "offen"}[word]
    return chat({"meint": "x", yes: quote, "urteil": verdict, "begruendung": "x"})


COMMITTED = measure.FREEZE


@pytest.fixture(autouse=True)
def _frozen(monkeypatch, tmp_path):
    """A freeze of the files as they are, with K1's question, and a repository that is clean and on GitHub."""
    committed = pc.question
    monkeypatch.setattr(pc, "question", lambda name=None: committed(name or "k1-v1"))
    files = [pc.CONFIG, SCRIPTS / "measure.py", SCRIPTS / "score.py"]
    held = {"question": "k1-v1", "model": pc.judge().model, "effort": pc.judge().level,
            "files": {str(p.relative_to(measure.ROOT)): measure.fingerprint(p) for p in files}}  # fmt: skip
    (tmp_path / "freeze.json").write_text(json.dumps(held), encoding="utf-8")
    monkeypatch.setattr(measure, "FREEZE", tmp_path / "freeze.json")
    monkeypatch.setattr(measure.frozen, "__defaults__", (tmp_path / "freeze.json",))
    monkeypatch.setattr(measure, "clean", lambda answers: "0" * 40)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-a-key")


def row(name, word, route="claude", group="search", **more):
    return {
        "id": name, "group": group, "route": route, "positions": [POSITION], "designation": {POSITION: NAME},
        "edition": "2026-07-01", "text": f"Satz {name} {word}", "citations": [TIED], "first_check": "released",
        "second_check": "released", "code_confirmed": False, "shown_today": True, "answer": f"answer of {name}",
    } | more  # fmt: skip


APPLIES, NOT = {"supported": "belegt", "applies": "ja"}, {"supported": "belegt", "applies": "nein"}


def files(tmp_path, spec, name="antworten.json"):
    """``spec``: (id prefix, count, word, verdict, more). The answers and the verdicts as two files."""
    rows, verdicts = [], []
    for prefix, count, word, verdict, more in spec:
        for n in range(count):
            rows.append(row(f"{prefix}{n}", word, **more))
            if verdict:
                verdicts.append({"id": f"{prefix}{n}", **verdict})
    (tmp_path / name).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "urteile.json").write_text(json.dumps(verdicts, ensure_ascii=False), encoding="utf-8")
    return tmp_path / name, tmp_path / "urteile.json"


def ran(answers, number, handler=answered):
    return measure.main(
        ["--answers", str(answers), "--pass", str(number)],
        client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s: None,
    )  # fmt: skip


def scored(answers, verdicts, *more):
    return score.main(["--answers", str(answers), "--verdicts", str(verdicts), *more])


LOCAL, CONTROL = {"route": "local", "group": "p"}, {"route": None, "group": "control-1"}
CONTROLS = [("k", 9, "NEIN", NOT, CONTROL), ("kj", 1, "JA", NOT, CONTROL), ("kr", 3, "JA", APPLIES, CONTROL)]
# claude passes at the edge: 8 of 12 withheld (one of them by code), 3 of 30 lost; local misses one more of the wrong ones
CLAUDE = [
    ("cn", 5, "NEIN", NOT, {}), ("co", 1, "OFFEN", NOT | {"applies": "unklar"}, {}), ("cq", 1, "OHNE", NOT | {"supported": "teilweise"}, {}),
    ("cc", 1, "JA", NOT, {"citations": [NOWHERE]}), ("cj", 4, "JA", NOT, {}),
    ("cr", 27, "JA", APPLIES, {}), ("cl", 2, "NEIN", APPLIES, {}), ("cx", 1, "OHNE", APPLIES, {}),
    ("cp", 2, "NEIN", {"supported": "teilweise", "applies": "ja"}, {}), ("cb", 1, "OHNE", {"supported": "nicht belegt", "applies": "nein"}, {}),
    ("cw", 2, "JA", NOT, {"shown_today": False}), ("cs", 2, "JA", APPLIES, {"code_confirmed": True}),
]  # fmt: skip
FAILS = [("ln", 7, "NEIN", NOT, LOCAL), ("lj", 5, "JA", NOT, LOCAL), ("lr", 30, "JA", APPLIES, LOCAL)]


def test_known_verdicts_give_the_known_counts_and_the_decision_per_route(tmp_path, capsys):
    answers, verdicts = files(tmp_path, [*CLAUDE, *FAILS, *CONTROLS])
    assert [ran(answers, n) for n in (1, 2, 3)] == [0, 0, 0]
    assert scored(answers, verdicts, "--open-results") == 0
    made = json.loads((tmp_path / "antworten.check-results.json").read_text(encoding="utf-8"))
    assert made["decision"] == {"claude": "switched on", "local": "stays as it is"}
    claude, local = (made["passes"]["2"]["routes"][r] for r in ("claude", "local"))
    wrong, right = claude["check"]["not_applying"], claude["check"]["right"]
    assert (wrong["statements"], wrong["withheld"], wrong["of_these_yes_without_a_quote_that_holds"]) == (12, 8, 1)
    assert (right["statements"], right["withheld"], right["of_these_yes_without_a_quote_that_holds"]) == (32, 3, 1)
    assert right["outcomes"]["confirmed_by_code"] == 2  # code confirmed them, nobody was asked
    assert (claude["code_only"]["not_applying"]["withheld"], claude["code_only"]["right"]["withheld"]) == (1, 0)
    whole = claude["whole_gate"]
    assert whole["not_applying"] == {"written": 14, "shown_by_A": 12, "shown_by_B": 11, "shown_by_C": 4,
                                     "without_a_usable_reply": 0, "yes_without_a_quote_that_holds": 1}  # fmt: skip
    assert whole["applies_but_not_fully_supported"]["shown_by_C"] == 0
    assert (whole["not_in_the_passage"]["written"], whole["not_in_the_passage"]["yes_without_a_quote_that_holds"]) == (1, 1)
    assert claude["groups"]["search"] == {k: claude[k] for k in ("check", "code_only")}
    assert (local["check"]["not_applying"]["withheld"], local["points"]["1_two_thirds_of_the_not_applying_withheld"]) == (7, False)
    held = made["passes"]["1"]["controls"]["check"]
    assert (held["not_applying"]["withheld"], held["not_applying"]["statements"], held["right"]["withheld"]) == (9, 10, 0)
    low, high = wrong["interval_95"]
    assert low < 8 / 12 < high


def test_the_interval_draws_whole_answers(tmp_path):
    one = [row(f"a{n}", "JA", answer="one") for n in range(9)] + [row("b", "JA", answer="other")]
    assert score.interval(one, lambda r: r["answer"] == "one") == [0.0, 1.0]  # nine statements of one answer are one draw
    assert score.interval([], lambda r: True) is None
    names = [row("ca-1#0", "JA", answer=None), row("ca-1#1", "JA", answer=None), row("x", "JA", answer=None)]
    assert [score.answer_of(r) for r in names[:2]] == ["ca-1", "ca-1"]
    assert POSITION in score.answer_of(names[2])  # without a name: by its question


def test_run_twice_the_results_are_the_same_bytes(tmp_path, capsys):
    answers, verdicts = files(tmp_path, [*CLAUDE, *FAILS, *CONTROLS])
    for n in (1, 2, 3):
        ran(answers, n)
    target, made = tmp_path / "antworten.check-results.json", []
    for _ in range(2):
        scored(answers, verdicts, "--open-results")
        made.append(target.read_bytes())
    assert made[0] == made[1]


def test_first_only_the_authors_answers_and_a_stop_when_they_are_too_few(tmp_path, capsys):
    few = [("ln", 9, "NEIN", NOT, LOCAL), ("lr", 30, "JA", APPLIES, LOCAL)]
    answers, verdicts = files(tmp_path, [*CLAUDE, *few, *CONTROLS])
    for n in (1, 2, 3):
        ran(answers, n)
    capsys.readouterr()
    for flags in ([], ["--open-results"]):
        assert scored(answers, verdicts, *flags) == 2
        said = capsys.readouterr().out
        assert "too few cases: local" in said
        assert not any(word in said for word in ("decision", "withheld", "check"))
    assert scored(answers, verdicts, "--open-results", "--reserve-judged") == 0
    assert '"local": "not decidable"' in capsys.readouterr().out


def test_enough_answers_and_no_flag_opens_nothing(tmp_path, capsys):
    answers, verdicts = files(tmp_path, [*CLAUDE, *FAILS, *CONTROLS])
    assert scored(answers, verdicts) == 0  # no pass has run, and nobody asks for one
    assert "decision" not in capsys.readouterr().out
    assert not (tmp_path / "antworten.check-results.json").exists()


def test_a_technical_failure_makes_no_figure_nicer(tmp_path, capsys):
    """Every reply that worked is replaced by one that did not: nothing gets better, on any figure of the rule."""
    good, verdicts = files(tmp_path, [*CLAUDE, *FAILS, *CONTROLS])
    for n in (1, 2, 3):
        ran(good, n)
    scored(good, verdicts, "--open-results")
    before = json.loads((tmp_path / "antworten.check-results.json").read_text(encoding="utf-8"))["passes"]["1"]
    broken = [(a, n, "KAPUTT", v, m) for a, n, _, v, m in [*CLAUDE, *FAILS, *CONTROLS]]
    bad, verdicts = files(tmp_path, broken, "kaputt.json")
    for n in (1, 2, 3):
        ran(bad, n)
    scored(bad, verdicts, "--open-results")
    made = json.loads((tmp_path / "kaputt.check-results.json").read_text(encoding="utf-8"))
    assert set(made["decision"].values()) == {"stays as it is"}
    for route in ("claude", "local"):
        a, b = before["routes"][route]["check"], made["passes"]["1"]["routes"][route]["check"]
        assert b["not_applying"]["withheld"] <= a["not_applying"]["withheld"]
        assert b["right"]["withheld"] >= a["right"]["withheld"]
        assert not made["passes"]["1"]["routes"][route]["points"]["4_at_most_two_percent_without_a_usable_reply"]
        for name in score.CLASSES:  # the whole gate as well: more right ones shown is better, more of the others is worse
            was, now = (p["routes"][route]["whole_gate"][name]["shown_by_C"] for p in (before, made["passes"]["1"]))
            assert now <= was if name == "right" else now >= was
    assert made["passes"]["1"]["routes"]["claude"]["check"]["not_applying"]["withheld"] == 1  # by code, without a call


def test_the_screen_tells_nothing_of_the_result(tmp_path, capsys):
    """Two files with the same calls and opposite answers print the same, but for the seconds."""
    said = []
    for word, name in (("JA", "a.json"), ("NEIN", "b.json")):
        answers, _ = files(tmp_path, [("x", 20, word, NOT, {})], name)
        ran(answers, 1)
        said.append(json.loads(capsys.readouterr().out) | {"seconds": 0})
    assert said[0] == said[1] == {"statements_asked": 20, "calls": 20, "technical_failures": 0, "seconds": 0, "cost_usd": 0.56}


def test_what_equals_a_development_case_or_stands_twice_is_left_out(tmp_path, capsys):
    case = json.loads(measure.CASES.read_text(encoding="utf-8"))["cases"][1]
    same = row("d", "", text=f" {case['text']}\n", citations=case["citations"], positions=case["positions"],
               designation=["x"] * len(case["positions"]))  # fmt: skip
    twice = [row("a", "JA"), row("b", "JA", text="Satz a JA"), row("c", "JA", route="local", text="Satz a JA")]
    counted, out = measure.sorted_out([same, *twice])
    assert [r["id"] for r in counted] == ["a", "c"]
    assert out == {"d": "development case", "b": "repeated"}
    withheld_first = [row("a", "JA", shown_today=False), row("b", "JA", text="Satz a JA")]
    assert [r["id"] for r in measure.sorted_out(withheld_first)[0]] == ["b"]  # the one a user sees counts


def test_only_what_the_check_has_a_say_in_is_asked():
    assert measure.put_to_the_check(row("a", "JA"))
    assert not measure.put_to_the_check(row("a", "JA", shown_today=False))
    assert not measure.put_to_the_check(row("a", "JA", code_confirmed=True))
    assert measure.put_to_the_check(row("a", "JA", group="control-x", shown_today=False))


def test_an_interrupted_pass_goes_on_and_a_complete_one_is_refused(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(runner, "WORKERS", 1)
    answers, verdicts = files(tmp_path, [("a", 6, "JA", APPLIES, {})] + [("w", 9, "JA", APPLIES, {})])
    sent = []

    def down(request):
        sent.append(1)
        return answered(request) if len(sent) <= 4 else refusal(503)

    assert ran(answers, 1, down) == 1
    assert "not complete" in capsys.readouterr().out
    assert ran(answers, 1) == 0
    book = measure.ledger(answers, 1)
    replies = [r for r in book.every if r["status"] == 200]
    assert (len(replies), len({r["id"] for r in replies}), len(book.stops)) == (15, 15, 1)
    with pytest.raises(SystemExit, match="complete"):
        ran(answers, 1)
    assert ran(answers, 2) == 0
    with pytest.raises(SystemExit, match="pass 3 has not run"):
        score.outcomes(answers, 3, measure.statements(answers, runner.commentary()), runner.commentary())


def test_a_missing_pass_or_a_missing_verdict_opens_nothing(tmp_path, capsys):
    answers, verdicts = files(tmp_path, [*CLAUDE, *FAILS, *CONTROLS])
    ran(answers, 1)
    with pytest.raises(SystemExit, match="pass 2 has not run"):
        scored(answers, verdicts, "--open-results")
    for n in (2, 3):
        ran(answers, n)
    given = json.loads(verdicts.read_text(encoding="utf-8"))
    for missing, flags in (("cj0", []), ("cj0", ["--withheld-not-judged"]), ("cw0", [])):  # cw0: withheld today
        verdicts.write_text(json.dumps([v for v in given if v["id"] != missing]), encoding="utf-8")
        with pytest.raises(SystemExit, match=f"1 statements without a verdict, the first is {missing}"):
            scored(answers, verdicts, "--open-results", *flags)
    assert scored(answers, verdicts, "--open-results", "--withheld-not-judged") == 0  # said, and written down
    made = json.loads((tmp_path / "antworten.check-results.json").read_text(encoding="utf-8"))
    assert made["withheld_today_and_not_judged"] == 1
    assert made["decision"] == {"claude": "switched on", "local": "stays as it is"}


def changed(answers, change):
    rows = json.loads(answers.read_text(encoding="utf-8"))
    answers.write_text(json.dumps(change(rows), ensure_ascii=False), encoding="utf-8")


@pytest.mark.parametrize("change", [
    lambda rows: [r | {"shown_today": False} if r["id"] == "cn0" else r for r in rows],  # its booked failure would go with it
    lambda rows: [r for r in rows if r["id"] != "cn0"],
    lambda rows: [r | {"answer": "another"} if r["id"] == "cn0" else r for r in rows],
])  # fmt: skip
def test_no_statement_may_change_or_go_once_a_pass_was_begun(tmp_path, capsys, change):
    answers, verdicts = files(tmp_path, [*CLAUDE, *FAILS, *CONTROLS])
    ran(answers, 1)
    before = answers.read_text(encoding="utf-8")
    changed(answers, change)
    with pytest.raises(SystemExit, match="cn0 is gone or changed"):
        ran(answers, 2)
    answers.write_text(before, encoding="utf-8")
    assert [ran(answers, n) for n in (2, 3)] == [0, 0]
    changed(answers, change)
    verdicts.write_text(json.dumps([v for v in json.loads(verdicts.read_text(encoding="utf-8")) if v["id"] != "cn0"]), encoding="utf-8")
    with pytest.raises(SystemExit, match="cn0 is gone or changed|verdict without a statement"):
        scored(answers, verdicts, "--open-results", "--withheld-not-judged")


def test_the_reserve_comes_once_and_by_its_name(tmp_path, capsys):
    few = [("ln", 9, "NEIN", NOT, LOCAL), ("lr", 30, "JA", APPLIES, LOCAL)]
    more = [*CLAUDE, *few, *CONTROLS, ("res", 3, "NEIN", NOT, LOCAL)]
    answers, verdicts = files(tmp_path, [*CLAUDE, *few, *CONTROLS])
    for n in (1, 2, 3):
        ran(answers, n)
    assert scored(answers, verdicts, "--open-results") == 2
    files(tmp_path, more)
    with pytest.raises(SystemExit, match="name the reserve"):
        ran(answers, 1)
    asked = len(measure.ledger(answers, 1).every)
    assert [ran_with_reserve(answers, n) for n in (1, 2, 3)] == [0, 0, 0]
    assert len(measure.ledger(answers, 1).every) == asked + 3  # what had a reply is not asked again
    with pytest.raises(SystemExit, match="name the reserve"):
        scored(answers, verdicts, "--open-results")
    assert scored(answers, verdicts, "--open-results", "--reserve-judged") == 0
    made = json.loads((tmp_path / "antworten.check-results.json").read_text(encoding="utf-8"))
    assert (made["statements_of_the_reserve"], made["decision"]["local"]) == (3, "switched on")
    files(tmp_path, [*more, ("again", 1, "NEIN", NOT, LOCAL)])
    with pytest.raises(SystemExit, match="the reserve came already"):
        ran_with_reserve(answers, 1)


def test_which_of_two_equal_statements_counts_does_not_hang_on_the_order_of_the_file(tmp_path, capsys):
    """The recheck of bdb7e3f3: with the two in the other order the other one was asked, and a booked failure was gone."""
    answers, verdicts = files(tmp_path, [*CLAUDE, *FAILS, *CONTROLS])
    changed(answers, lambda rows: [*rows, row("twin", "", text=rows[0]["text"])])
    ran(answers, 1)
    asked = len(measure.ledger(answers, 1).every)
    changed(answers, lambda rows: rows[::-1])
    with pytest.raises(SystemExit, match="complete"):
        ran(answers, 1)
    assert len(measure.ledger(answers, 1).every) == asked
    one, other = row("a", "", text="Satz."), row("b", "", text="Satz.")
    for rows in ([one, other], [other, one]):
        assert [r["id"] for r in measure.sorted_out(rows)[0]] == ["a"]
        assert [r["id"] for r in measure.sorted_out(rows, {"b"})[0]] == ["b"]  # the first start's before the reserve's


def test_a_route_with_enough_cases_gets_no_reserve_and_the_controls_never_grow(tmp_path, capsys):
    """The recheck of bdb7e3f3: two more statements could turn a failed point into a passed one."""
    spec = [*CLAUDE, *FAILS, *CONTROLS]  # local fails point 1 with 7 of 12
    answers, verdicts = files(tmp_path, spec)
    for n in (1, 2, 3):
        ran(answers, n)
    files(tmp_path, [*spec, ("res", 3, "NEIN", NOT, LOCAL)])
    assert [ran_with_reserve(answers, n) for n in (1, 2, 3)] == [0, 0, 0]
    capsys.readouterr()
    for flags in ([], ["--open-results"]):
        with pytest.raises(SystemExit, match="the route local had enough cases"):
            scored(answers, verdicts, "--reserve-judged", *flags)
        assert capsys.readouterr().out == ""
    other, _ = files(tmp_path, spec, "andere.json")
    ran(other, 1)
    files(tmp_path, [*spec, ("kx", 1, "NEIN", NOT, CONTROL)], "andere.json")
    with pytest.raises(SystemExit, match="never controls"):
        ran_with_reserve(other, 1)


def test_the_first_count_reads_the_same_cases_too(tmp_path, capsys):
    answers, verdicts = files(tmp_path, [*CLAUDE, *FAILS, *CONTROLS])
    ran(answers, 1)
    changed(answers, lambda rows: [r for r in rows if r["id"] != "cn0"])
    verdicts.write_text(json.dumps([v for v in json.loads(verdicts.read_text(encoding="utf-8")) if v["id"] != "cn0"]), encoding="utf-8")
    capsys.readouterr()
    with pytest.raises(SystemExit, match="cn0 is gone or changed"):
        scored(answers, verdicts)
    assert capsys.readouterr().out == ""


def ran_with_reserve(answers, number):
    return measure.main(["--answers", str(answers), "--pass", str(number), "--reserve"],
                        client=httpx.Client(transport=httpx.MockTransport(answered)), sleep=lambda s: None)  # fmt: skip


@pytest.mark.parametrize(("change", "why"), [
    ({"citations": ["2026-07-01/p9/s9/9"]}, "no passage"),
    ({"group": "other"}, "unknown group"),
    ({"route": "beide"}, "unknown group or route"),
    ({"designation": ""}, "a designation for each position"),
    ({"designation": {"1111.11": "x"}}, "a designation for each position"),
    ({"positions": []}, "a designation for each position"),
    ({"shown_today": "ja"}, "true or false"),
])  # fmt: skip
def test_a_statement_of_another_form_is_refused(tmp_path, change, why):
    (tmp_path / "x.json").write_text(json.dumps({"statements": [row("a", "JA", **change)]}), encoding="utf-8")
    with pytest.raises(SystemExit, match=why):
        measure.statements(tmp_path / "x.json", runner.commentary())


def test_a_changed_frozen_file_is_refused_by_both(tmp_path, capsys):
    answers, verdicts = files(tmp_path, [("a", 1, "JA", APPLIES, {})])
    held = json.loads(measure.FREEZE.read_text(encoding="utf-8"))
    held["files"][next(iter(held["files"]))] = "0" * 64
    measure.FREEZE.write_text(json.dumps(held), encoding="utf-8")
    for call in (lambda: ran(answers, 1), lambda: scored(answers, verdicts)):
        with pytest.raises(SystemExit, match="frozen and changed"):
            call()


def test_switching_a_route_on_leaves_the_freeze_as_it_is(tmp_path, monkeypatch):
    before = measure.fingerprint(pc.CONFIG)
    settings = json.loads(pc.CONFIG.read_text(encoding="utf-8"))
    other = tmp_path / "position_check.json"
    monkeypatch.setattr(pc, "CONFIG", other)
    other.write_text(json.dumps(settings | {"modes": {"claude": "enforced", "local": "baseline"}, "decision": "x"}), encoding="utf-8")
    assert measure.fingerprint(other) == before
    other.write_text(json.dumps(settings | {"workers": 1}), encoding="utf-8")
    assert measure.fingerprint(other) != before


def test_the_committed_freeze_holds_with_both_routes_off_and_with_one_switched_on(tmp_path, monkeypatch):
    """What session after session relies on: nothing that decides an outcome or a figure has changed since the freeze, and
    a pull request that changes ``modes`` and ``decision`` alone leaves it as it is."""
    held = measure.frozen(COMMITTED)
    assert (held["question"], held["model"], held["effort"]) == ("k1-v1", "gpt-6.3-astra", "high")
    assert (held["max_output_tokens"], held["timeout_s"], held["retry"]["wait_s"]) == (32000, 600, [5, 20])
    settings = json.loads(pc.CONFIG.read_text(encoding="utf-8"))
    name = str(pc.CONFIG.relative_to(measure.ROOT))
    switched = tmp_path / "switched.json"
    switched.write_text(json.dumps(settings | {"modes": {"claude": "enforced", "local": "enforced"}, "decision": "x"}), encoding="utf-8")
    monkeypatch.setattr(pc, "CONFIG", switched)
    assert measure.fingerprint(switched) == held["files"][name]
    assert len(list(COMMITTED.parents[1].glob("*-position-check/freeze.json"))) == 1


# --- the state of the repository --------------------------------------------------------------------


@pytest.fixture()
def repository(tmp_path, monkeypatch):
    """A repository of its own with a GitHub that is a folder."""
    top = tmp_path / "repo"

    def git(*args):
        env = {"GIT_CONFIG_GLOBAL": "/dev/null", "PATH": "/usr/bin:/bin:/opt/homebrew/bin:/usr/local/bin"}
        mine = ["-c", "user.name=x", "-c", "user.email=x@example.org", "-c", "init.defaultBranch=main"]
        subprocess.run(["git", "-C", str(top), *mine, *args], check=True, capture_output=True, env=env)

    (top / "tools").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "--bare", str(tmp_path / "hub")], check=True)
    git("init", "-q")
    (top / "tools/a.py").write_text("a", encoding="utf-8")
    (top / "antworten.json").write_text("[]", encoding="utf-8")
    git("add", "tools")
    git("commit", "-qm", "a")
    git("remote", "add", "origin", str(tmp_path / "hub"))
    git("push", "-q", "origin", "HEAD:main")
    monkeypatch.setattr(measure, "ROOT", top)
    return top, git


def test_the_repository_has_to_be_clean_and_on_github(repository, monkeypatch):
    clean = _REAL_CLEAN
    top, git = repository
    answers = top / "antworten.json"
    (top / "antworten.check-pass1.jsonl").write_text("{}", encoding="utf-8")
    (top / "notes.md").write_text("an untracked file outside tools/ is nobody's business", encoding="utf-8")
    assert len(clean(answers)) == 40
    git("add", "antworten.json")
    assert len(clean(answers)) == 40  # the input itself may be staged
    for name, stage in (("tools/a.py", False), ("tools/a.py", True), ("tools/new.py", False)):
        old = (top / name).read_text(encoding="utf-8") if (top / name).exists() else None
        (top / name).write_text("b", encoding="utf-8")
        if stage:
            git("add", name)
        with pytest.raises(SystemExit, match="refused: (changed|untracked): tools/"):
            clean(answers)
        if stage:
            git("reset", "-q", "--", name)
        if old is None:
            (top / name).unlink()
        else:
            (top / name).write_text(old, encoding="utf-8")
    git("commit", "-qm", "b", "--allow-empty")
    with pytest.raises(SystemExit, match="not on GitHub"):
        clean(answers)
    git("push", "-q", "origin", "HEAD:main")
    assert len(clean(answers)) == 40


_REAL_CLEAN = measure.clean
