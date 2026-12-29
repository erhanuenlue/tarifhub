"""The passes of the third check over a list of statements: the ledger, going on after a stop, and what is booked. The
scripts lie beside their evidence page. A stand-in for the provider, no network."""

import json
import sys
import threading
from pathlib import Path

import httpx
import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "docs/evidence/2026-12-29-position-check/scripts"
sys.path.insert(0, str(SCRIPTS))

import position_check as pc  # noqa: E402 - after the path
import runner  # noqa: E402
from test_judge_v2 import chat  # noqa: E402
from test_position_check import MOON, MOON_1, MOON_2, RECORDS, SAVES, refusal, says  # noqa: E402

ABOUT = {"format": "test", "pass": 1}


def statements(count, tied=True):
    cited = (MOON_2,) if tied else (SAVES,)
    return [pc.prepare(pc.Case(f"s{n:02}", f"Aussage {n}.", cited, (MOON,)), RECORDS, K1) for n in range(count)]


K1 = pc.question("k1-v1")


class Provider:
    """Answers by the statement's text; ``sent`` holds every text it was asked about."""

    def __init__(self, by_text=None, otherwise=None):
        self.by_text, self.otherwise, self.sent = by_text or {}, otherwise or (lambda: chat(says())), []
        self.lock = threading.Lock()

    def client(self):
        """An HTTP client that reaches only this stand-in."""
        return httpx.Client(transport=httpx.MockTransport(self.handle))

    def handle(self, request):
        """One request: noted, then answered."""
        text = json.loads(json.loads(request.content)["messages"][1]["content"])["aussage"]
        with self.lock:
            self.sent.append(text)
        answer = self.by_text.get(text, self.otherwise)()
        if isinstance(answer, Exception):
            raise answer
        return answer


def run(path, provider, prepared, **more):
    ledger = runner.Ledger(path, ABOUT)
    return runner.run(prepared, K1, ledger, "sk-x", provider.client(), sleep=lambda s: None, **more), ledger


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.fixture(autouse=True)
def _one_at_a_time(monkeypatch):
    monkeypatch.setattr(runner, "WORKERS", 1)


def test_a_reply_is_in_the_ledger_whole_also_when_nobody_can_read_it(tmp_path):
    provider = Provider({"Aussage 1.": lambda: chat("{ not JSON"), "Aussage 2.": lambda: chat(json.dumps(says())[:30], finish="length")})
    found, _ = run(tmp_path / "p.jsonl", provider, statements(3))
    head, *rows = lines(tmp_path / "p.jsonl")
    assert (head["pass"], [r["id"] for r in rows]) == (1, ["s00", "s01", "s02"])
    assert json.loads(rows[1]["raw"])["choices"][0]["message"]["content"] == "{ not JSON"
    assert json.loads(rows[2]["raw"])["choices"][0]["finish_reason"] == "length"
    assert {k: r.outcome for k, r in found.readings.items()} == {"s00": "confirmed", "s01": "technical", "s02": "technical"}
    assert found.complete


def test_a_pass_goes_on_where_it_stopped_and_asks_nothing_twice(tmp_path):
    provider, path = Provider({"Aussage 2.": lambda: chat("no JSON")}), tmp_path / "p.jsonl"
    asked = iter([True, True, True, False])
    first, _ = run(path, provider, statements(8), may_go_on=lambda: next(asked, False))
    assert not first.complete
    before = len(provider.sent)
    second, _ = run(path, provider, statements(8))
    assert second.complete
    assert before < len(provider.sent) == len(set(provider.sent)) == 8  # an unreadable reply is a reply too
    run(path, provider, statements(8))
    assert len(provider.sent) == 8


def test_without_a_tie_nobody_is_asked(tmp_path):
    provider = Provider()
    found, _ = run(tmp_path / "p.jsonl", provider, statements(2, tied=False))
    assert ({r.outcome for r in found.readings.values()}, found.complete, provider.sent) == ({"by_code"}, True, [])


def test_five_errors_in_a_row_stop_the_pass_and_none_of_them_is_booked(tmp_path):
    path, down = tmp_path / "p.jsonl", Provider(otherwise=lambda: refusal(503))
    down.by_text = {"Aussage 0.": lambda: chat(says()), "Aussage 1.": lambda: refusal(400)}
    found, ledger = run(path, down, statements(9))
    assert (found.stopped, found.complete) == (True, False)
    assert list(found.readings) == ["s00"]
    assert ledger.stops[0]["not_booked"] == ["s01", "s02", "s03", "s04", "s05"]
    assert list(ledger.settled) == ["s00"]
    up = Provider()
    found, ledger = run(path, up, statements(9))
    assert found.complete
    assert up.sent == [f"Aussage {n}." for n in range(1, 9)]
    assert {r.outcome for r in found.readings.values()} == {"confirmed"}
    assert len(ledger.stops) == 1  # the page names both times


def test_errors_that_others_do_not_share_are_booked_as_technical_and_not_asked_again(tmp_path):
    path = tmp_path / "p.jsonl"
    provider = Provider({f"Aussage {n}.": (lambda: refusal(500)) for n in (0, 1, 2, 3, 5)} | {"Aussage 6.": lambda: httpx.ReadTimeout("x")})
    found, ledger = run(path, provider, statements(8))
    assert found.complete
    assert not found.stopped
    technical = {k: r.error for k, r in found.readings.items() if r.outcome == "technical"}
    assert technical == {"s00": "busy", "s01": "busy", "s02": "busy", "s03": "busy", "s05": "busy", "s06": "timeout"}
    assert len(ledger.replies["s00"]) == 3  # the retry rule
    before = len(provider.sent)
    run(path, provider, statements(8))
    assert len(provider.sent) == before


def failed(name, error="call_failed", status=400, number=1):
    return {"id": name, "request_sha256": "x", "number": number, "at": f"t-{name}", "seconds": 1.0, "status": status, "error": error, "raw": "no"}


def whole(name):
    return failed(name) | {"status": 200, "error": None, "raw": chat(says()).text}


@pytest.mark.parametrize(("lines", "stopped", "settled"), [
    ("eeeee", True, 0), ("eeeeer", True, 1), ("eeeree", False, 4), ("eeeere", False, 5), ("eeee", False, 0),
    ("eeeete", False, 5),   # a time-out ends the row and is booked itself
    ("eeeeete", True, 1),   # what comes in behind the fifth books no error any more
])  # fmt: skip
def test_the_order_of_the_lines_alone_decides_whether_five_failed_in_a_row(tmp_path, lines, stopped, settled):
    """The review of 8317e9e6: finished calls were read from a set, so the same lines could stop a pass or not."""
    kinds = {"e": failed, "r": whole, "t": lambda name: failed(name, "timeout", None)}
    ledger = runner.Ledger(tmp_path / "p.jsonl", ABOUT)
    for n, kind in enumerate(lines):
        ledger.add(kinds[kind](f"s{n}"))
    for found in (ledger, runner.Ledger(tmp_path / "p.jsonl", ABOUT)):  # as written, and as read again
        assert (found.reached is not None, len(found.settled)) == (stopped, settled)


def test_a_final_error_stays_final_when_the_process_ended_right_behind_it(tmp_path):
    path, prepared = tmp_path / "p.jsonl", statements(3)
    ledger = runner.Ledger(path, ABOUT)
    ledger.add(failed("s00", "timeout", None) | {"request_sha256": prepared[0].sha256})
    provider = Provider()
    found, _ = run(path, provider, prepared)
    assert (found.readings["s00"].outcome, found.complete) == ("technical", True)
    assert provider.sent == ["Aussage 1.", "Aussage 2."]


@pytest.mark.parametrize(("used", "asked"), [(1, 2), (2, 1)])
def test_a_call_interrupted_between_two_requests_has_only_the_rest_of_its_requests(tmp_path, used, asked):
    path, prepared = tmp_path / "p.jsonl", statements(1)
    ledger = runner.Ledger(path, ABOUT)
    for number in range(1, used + 1):
        ledger.add(failed("s00", "busy", 503, number) | {"request_sha256": prepared[0].sha256})
    provider = Provider(otherwise=lambda: refusal(503))
    found, ledger = run(path, provider, prepared)
    assert (len(provider.sent), found.readings["s00"].outcome, found.complete) == (asked, "technical", True)
    assert [r["number"] for r in ledger.replies["s00"]] == [1, 2, 3]


@pytest.mark.parametrize("used", [0, 1])
def test_a_call_that_waits_when_the_pass_stops_is_not_sent_and_keeps_the_rest_of_its_requests(tmp_path, used):
    """The recheck of bdb7e3f3. Four errors stand in the ledger; while the first call waits, a fifth one comes in."""
    path, prepared = tmp_path / "p.jsonl", statements(6)
    ledger = runner.Ledger(path, ABOUT)
    for p in prepared[1:5]:
        ledger.add(failed(p.case.id) | {"request_sha256": p.sha256})
    if used:
        ledger.add(failed("s00", "busy", 503) | {"request_sha256": prepared[0].sha256})
    provider = Provider(otherwise=lambda: refusal(503))

    def meanwhile(seconds):
        ledger.add(failed("s05") | {"request_sha256": prepared[5].sha256})

    found = runner.run(prepared, K1, ledger, "sk-x", provider.client(), sleep=meanwhile)
    assert (found.stopped, provider.sent) == (True, ["Aussage 0."] * (1 - used))
    assert "s00" not in ledger.stops[0]["not_booked"]
    up = Provider()
    found, ledger = run(path, up, prepared)
    assert found.complete
    assert [r["number"] for r in ledger.replies["s00"]] == [1, 2]


def test_a_pass_that_ended_before_it_could_say_it_stopped_says_so_at_the_next_start(tmp_path):
    path, prepared = tmp_path / "p.jsonl", statements(7)
    ledger = runner.Ledger(path, ABOUT)
    for p in prepared[:5]:
        ledger.add(failed(p.case.id) | {"request_sha256": p.sha256})
    provider = Provider()
    found, ledger = run(path, provider, prepared)
    assert (found.complete, len(provider.sent)) == (True, 7)
    assert (ledger.stops[0]["stopped"], len(ledger.stops[0]["not_booked"])) == ("t-s04", 5)


def test_a_ledger_belongs_to_one_pass_and_one_request(tmp_path):
    path = tmp_path / "p.jsonl"
    run(path, Provider(), statements(1))
    with pytest.raises(SystemExit, match="another pass"):
        runner.Ledger(path, ABOUT | {"pass": 2})
    other = [pc.prepare(pc.Case("s00", "Eine andere Aussage.", (MOON_2,), (MOON,)), RECORDS, K1)]
    with pytest.raises(SystemExit, match="another request"):
        run(path, Provider(), other)


def test_a_line_the_process_could_not_finish_is_dropped_and_asked_again(tmp_path):
    path, provider = tmp_path / "p.jsonl", Provider()
    run(path, provider, statements(2))
    whole = path.read_text(encoding="utf-8")
    path.write_text(whole[:-40], encoding="utf-8")
    found, _ = run(path, provider, statements(2))
    assert (found.complete, provider.sent) == (True, ["Aussage 0.", "Aussage 1.", "Aussage 1."])


def test_a_line_that_ended_inside_a_letter_is_dropped_as_well(tmp_path):
    path, provider = tmp_path / "p.jsonl", Provider()
    run(path, provider, statements(1))
    path.write_bytes(path.read_bytes() + '{"id": "s01", "raw": "Prüfung'.encode()[:-5])
    assert path.read_bytes().endswith(b"\xc3")
    found, _ = run(path, provider, statements(2))
    assert (found.complete, len(provider.sent)) == (True, 2)


def test_side_by_side_every_statement_is_asked_once(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "WORKERS", 8)
    provider = Provider()
    found, _ = run(tmp_path / "p.jsonl", provider, statements(40))
    assert (found.complete, len(provider.sent), len(set(provider.sent))) == (True, 40, 40)
    assert MOON_1 in statements(1)[0].envelopes


# --- what the repository holds of the development ---------------------------------------------------


def test_the_recorded_replies_still_read_as_the_recorded_results():
    """The tables come from the ledgers alone, so a change in how a reply is read shows here."""
    import develop  # noqa: PLC0415 - a script beside its evidence page

    held = json.loads((develop.FOLDER / "results.json").read_text(encoding="utf-8"))
    assert json.loads(json.dumps(develop.tables(), ensure_ascii=False)) == held
    assert develop.page(check=True) == 0


def test_a_pass_that_is_not_complete_gives_no_figures(tmp_path):
    import develop  # noqa: PLC0415

    lines = (develop.RUNS / "k1-v1-pass1.jsonl").read_text(encoding="utf-8").splitlines(keepends=True)
    (tmp_path / "part.jsonl").write_text("".join(lines[:-1]), encoding="utf-8")
    made = develop.one_pass("k1-v1", "pass1", tmp_path / "part.jsonl")
    assert (made["complete"], made["good_enough"]) == (False, False)
    assert not {"caught", "lost", "outcomes"} & made.keys()
    assert made["with_a_reply"] == len(lines) - 2  # replies alone, not what code withheld without a call


def test_the_tables_can_be_made_with_a_discarded_pass_that_was_never_completed(tmp_path, monkeypatch, capsys):
    import develop  # noqa: PLC0415

    whole_pass = (develop.RUNS / "k1-v1-pass1.jsonl").read_text(encoding="utf-8")
    (tmp_path / "runs/discarded").mkdir(parents=True)
    (tmp_path / "runs/k1-v1-pass1.jsonl").write_text(whole_pass, encoding="utf-8")
    (tmp_path / "runs/discarded/k1-v1-pass2.jsonl").write_text(
        "".join(whole_pass.replace('"pass": "pass1"', '"pass": "pass2"').splitlines(keepends=True)[:5]), encoding="utf-8")  # fmt: skip
    (tmp_path / "runs/discarded/k1-v1-pass2.txt").write_text("stopped by hand", encoding="utf-8")
    monkeypatch.setattr(develop, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(develop, "FOLDER", tmp_path)
    monkeypatch.setattr(sys, "argv", ["develop.py", "tables"])
    assert develop.main() == 0
    made = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert (made["discarded"][0]["complete"], made["discarded"][0]["why"], len(made["passes"])) == (False, "stopped by hand", 1)


def test_the_class_and_the_request_of_every_known_statement_are_the_recorded_ones():
    import develop  # noqa: PLC0415

    assert develop.requests() == json.loads(develop.REQUESTS.read_text(encoding="utf-8"))
    assert [c["code_class"] for c in develop.cases()] == [r["class"] for r in develop.requests().values()]


def test_the_products_request_differs_from_the_measured_one_in_the_section_title_alone():
    """The product's records hold the whole heading of a section, texts.json its first line. Class, evidence and the rest of
    the request are the same, and the first passage of each section prints the whole heading in both."""
    import re  # noqa: PLC0415

    import develop  # noqa: PLC0415
    import passage_links  # noqa: PLC0415
    import section_reader  # noqa: PLC0415
    import test_all_changed_positions as product  # noqa: PLC0415 - the recorded passages of the product

    records = product.INPUTS["records"]
    printed = {next(iter(records.values()))["document_sha256"]: [section_reader.Heading(7, "3", "3. Abgelehnte Anträge")]}
    given = passage_links.under_refused(records, printed)
    names = json.loads(develop.CASES.read_text(encoding="utf-8"))["designations"]
    title = re.compile(r'abschnittstitel="[^"]*"')
    differing = 0
    for row, measured in zip(develop.cases(), runner.development(K1), strict=True):
        case = pc.Case(row["id"], row["text"], tuple(row["citations"]), tuple((p, names[p]) for p in row["positions"]))
        own = pc.prepare(case, given, K1)
        assert (own.kind, list(own.envelopes)) == (measured.kind, list(measured.envelopes))
        assert {k: title.sub("", e) for k, e in own.envelopes.items()} == {k: title.sub("", e) for k, e in measured.envelopes.items()}
        differing += own.sha256 != measured.sha256
    assert differing > 0  # sections 2.1, 2.2, 2.3 and 2.5 have a heading of more than one line
