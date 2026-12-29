"""Tests of tools/journey_numbers.py: python3 -m unittest tools/test_journey_numbers.py"""

import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import journey_numbers as journey

HOME = "/work/tarifhub"
START = datetime(2026, 12, 1, 9, tzinfo=journey.ZURICH)
SINCE, UNTIL = START - timedelta(days=60), START + timedelta(days=30)


def entry(minute: float, kind: str, uuid: str, cwd: str = HOME, session: str = "s1", **message) -> dict:
    return {"type": kind, "uuid": uuid, "sessionId": session, "cwd": cwd, "timestamp": (START + timedelta(minutes=minute)).isoformat(), "message": message}


def answer(minute: float, uuid: str, number: str, new: int, cached: int, **more) -> dict:
    usage = {"input_tokens": 1, "cache_creation_input_tokens": new - 1, "cache_read_input_tokens": cached, "output_tokens": 1}
    return entry(minute, "assistant", uuid, id=number, model="m", usage=usage, **more)


class JourneyNumbers(unittest.TestCase):
    def read(self, files: dict[str, list]) -> dict:
        with tempfile.TemporaryDirectory() as folder:
            for name, entries in files.items():
                path = Path(folder, name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("not json\n[1]\n" + "".join(json.dumps(e) + "\n" for e in entries), encoding="utf-8")
            return journey.transcripts(Path(folder), [HOME, "/work/beside"])

    def test_kinds_of_files(self):
        for path, kind in {
            "tools/commentary_rag/answers.py": "code", "tools/commentary_rag/test_answers.py": "tests", "apps/a/tests/unit/x.test.tsx": "tests",
            "apps/a/app/page.tsx": "code", "services/s/tests/data.json": None, "docs/evidence/2026-12-01-x.md": "documentation", "scripts/analyst": "code",
            "docs/pitch/index.md": None, "apps/a/package-lock.json": None, "notebooks/z/n.ipynb": None, "services/s/tests/conftest.py": "tests",
        }.items():
            with self.subTest(path):
                self.assertEqual(journey.kind(path), kind)

    def test_an_answer_on_several_lines_and_a_branched_copy_count_once(self):
        lines = [entry(0, "user", "a"), answer(1, "b", "m1", 10, 100), answer(1, "c", "m1", 10, 100), entry(2, "user", "d"), answer(3, "e", "m2", 5, 200)]
        found = self.read({"p/s1.jsonl": lines, "p/s2.jsonl": [{**line, "sessionId": "s2"} for line in lines],
                           "p/s1/subagents/agent-x.jsonl": [answer(2, "f", "m3", 7, 0)]})
        self.assertEqual(list(found), ["s1"])
        self.assertEqual(sorted(a[1:] for a in found["s1"]["answers"].values()), [(5, 200), (7, 0), (10, 100)])

    def test_only_sessions_of_this_repository_with_an_answer(self):
        found = self.read({"p/s1.jsonl": [answer(0, "a", "m1", 1, 0, session="s1", cwd=f"{HOME}/.claude/worktrees/w")],
                           "q/s2.jsonl": [answer(0, "b", "m2", 1, 0, session="s2", cwd=f"{HOME}-other")], "p/s3.jsonl": [entry(0, "user", "c", session="s3")],
                           "r/s4.jsonl": [answer(0, "d", "m4", 1, 0, session="s4", cwd="/work/beside/tools")]})
        self.assertEqual(sorted(found), ["s1", "s4"])  # s4 ran in a worktree that lies beside the main folder

    def test_worktrees_beside_the_main_folder_are_homes(self):
        listed = "worktree /work/tarifhub\nHEAD 1\nbranch refs/heads/main\n\nworktree /work/beside\nHEAD 2\ndetached\n"
        with mock.patch.object(journey, "run", return_value=listed):
            self.assertEqual(journey.homes(), ["/work/tarifhub", "/work/beside"])

    def test_pauses_and_the_first_complete_day(self):
        day = 24 * 60
        found = self.read({
            "p/old.jsonl": [answer(0, "a", "m1", 9, 9, session="old")],
            "p/s1.jsonl": [entry(day, "user", "b"), answer(day + 10, "c", "m2", 10, 100), entry(day + 60, "user", "d"), answer(day + 65, "e", "m3", 1, 0)]})
        sums = journey.summed(found, [], SINCE, UNTIL)
        self.assertEqual(sums["from"], "2026-12-02")
        self.assertEqual(sums["weeks"], {"2026-11-30": {"sessions": 1, "minutes": 15, "new_tokens": 11, "cached_tokens": 100}})
        self.assertIsNone(journey.summed(found, [date(2026, 12, 20)], SINCE, UNTIL))  # a landing without a session: nothing before it is complete
        self.assertIsNone(journey.summed({}, [], SINCE, UNTIL))

    def test_the_page_prints_the_counted_numbers(self):
        """The table of docs/journey.md, row by row, with totals(); a million is rounded as the page rounds it."""
        page = (journey.ROOT / "docs/journey.md").read_text(encoding="utf-8")
        rows = {cells[1].strip(): cells[2].strip() for line in page.splitlines() if (cells := line.split("|"))[1:] and len(cells) == 5}
        numbers = json.loads(journey.NUMBERS.read_text(encoding="utf-8"))
        n = journey.totals(numbers)
        december = sum(count for week, count in numbers["pull_requests"].items() if week >= "2026-11-30")
        since = f"since {date.fromisoformat(n['sessions counted from']):%-d %B}"
        millions = lambda name: f"{n[name] / 1e6:,.0f} million"
        for row, told in {
            "Pull requests landed": f"{n['pull requests']}, {december} of them from 30 November on",
            **{f"Lines of {name}": f"{n[f'lines, {name}, until']:,} (base: {n[f'lines, {name}, since']:,})" for name in ("code", "tests", "documentation")},
            "Recorded runs of the answer paths": f"{n['runs']}: {n['runs, ca']} of a change brief with its answer, {n['runs, as']} of the agent's search, {n['runs, eo']} of a model's ordering",
            "Issues": f"{n['issues opened']} opened, {n['issues closed']} closed, {n['issues open']} still open",
            "Coding sessions": f"at least {n['sessions']} {since}",
            "Their running time": f"at least {n['hours']} hours {since}",
            "Tokens (pieces of text) the models read in them": f"at least {millions('new_tokens')} new ones and {millions('cached_tokens')} read again, {since}",
        }.items():
            with self.subTest(row):
                self.assertEqual(rows[row], told)
        self.assertIn(f"Another {journey.ELSEWHERE} ran in other copies of the repository", page)
        self.assertIn(journey.UNTIL[:8], page)

    def test_without_transcripts_the_sums_leave_the_sessions_out(self):
        numbers = json.loads(journey.NUMBERS.read_text(encoding="utf-8")) | {"sessions": None}
        self.assertNotIn("sessions", journey.totals(numbers))


if __name__ == "__main__":
    unittest.main()
