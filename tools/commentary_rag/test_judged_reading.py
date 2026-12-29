"""The count of confirmed reasons stands only beside the reading Erhan judged (judged_reading.py).

The judged comparison is built from the committed copy of its reading (docs/evidence/
2026-12-24-section-reader/reading.json) with its real sentences, kept in the store of the test
repository and asked through the API's two routes. Its briefs hold only what the routes read.
"""

from __future__ import annotations

import copy
import json
import re
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_store
import judged_reading
import section_reader
from test_analyst_import_api import api, wait_for_job  # noqa: F401 - the shared fixtures
from test_change_brief import JAN, JUL
from test_change_brief import env  # noqa: F401 - the shared repository fixture

EVIDENCE = Path(__file__).resolve().parents[2] / "docs" / "evidence" / "2026-12-24-section-reader"
READING = json.loads((EVIDENCE / "reading.json").read_text(encoding="utf-8"))
TEXTS = {(n, s["sid"]): s for n, listed in READING["sentences"].items() for s in listed}
KEY = READING["comparison_key"]
COLUMN = re.compile(r"Spalte (.+?): entfernt «")


def judged() -> tuple[list[dict], dict[str, list[dict]]]:
    """The change groups and each position's changes as the judged comparison stores them."""
    groups, changes = [], {}
    for gid, g in READING["groups"].items():
        column = COLUMN.match(g["label"])
        field = column[1] if column else ("tax_points" if g["kind"] == "tax_points" else None)
        groups.append({"gid": gid, "kind": g["kind"], "field": field, "positions": list(g["positions"])})
        for code in g["positions"]:
            quotes = {
                role: [
                    {"section": n, "sid": sid, "page": TEXTS[n, sid]["page"], "text": TEXTS[n, sid]["text"]}
                    for n, sid in listed
                ]
                for role, listed in g["roles"].items()
            }
            change = {"gid": gid, "kind": g["kind"], "label": g["label"], "status": g["status"], **quotes}
            changes.setdefault(code, []).append(copy.deepcopy(change))
    return groups, changes


def at(changes: dict, code: str, column: str = "") -> dict:
    (change,) = [c for c in changes[code] if c["label"].startswith(column)]
    return change


@pytest.fixture()
def asked(api):  # noqa: F811 - the fixture imported above
    """Stores a comparison under the judged one's key and asks both routes whether it is the
    judged reading. Its documents are those of the test repository's own import."""
    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    assert wait_for_job(api)["status"] == "done"
    (own,) = api.get("/api/v1/comparisons").json()

    def ask(groups: list[dict], changes: dict, *codes: str, job: str = "imp-judged") -> set[bool]:
        briefs = [
            {
                "code": code,
                "status": "changed",
                "reason_status": "documented",
                "changes": {"kinds": [], "counts": {}},
                "payload": {
                    "item": {}, "anchors": [], "records": [], "excerpts": [], "from": JAN, "to": JUL,
                    "reason": {"status": "documented", "changes": own_changes},
                },
            }
            for code, own_changes in changes.items()
        ]
        with analyst_store.Store(analyst_store.url_from_environment()) as store:
            store.save_comparison(
                KEY, from_edition=JAN, to_edition=JUL, job_id=job, briefs=briefs, replace=True,
                summary={**own["summary"], "reading": {"groups": groups, "readings": []}},
            )
            before = store.counts()
        view = api.get(f"/api/v1/comparisons/{KEY}").json()
        said = {view["reading_judged"]}
        for code in codes or ("1779.00", "4700.00"):
            said.add(api.get(f"/api/v1/comparisons/{KEY}/positions/{code}").json()["reading_judged"])
        with analyst_store.Store(analyst_store.url_from_environment()) as store:
            assert store.counts() == before  # asked at read time, written nowhere
        return said

    def replaced(groups: list[dict], changes: dict) -> None:
        """Another import's connection replaces the stored comparison's briefs."""
        with analyst_store.Store(analyst_store.url_from_environment()) as store:
            rows = {r["code"]: r for r in store.positions(KEY)}
            briefs = [
                {
                    "code": code, "status": "changed", "reason_status": "documented",
                    "changes": {"kinds": [], "counts": {}},
                    "payload": {**store.brief(KEY, code), "reason": {"status": "documented", "changes": changes[code]}},
                }
                for code in rows
            ]
            store.save_comparison(
                KEY, from_edition=JAN, to_edition=JUL, job_id="imp-retry", briefs=briefs, replace=True,
                summary={**own["summary"], "reading": {"groups": groups, "readings": []}},
            )

    ask.own, ask.replaced = own["comparison_key"], replaced
    return ask


def test_the_digest_is_that_of_the_committed_reading() -> None:
    groups, changes = judged()
    assert (len(groups), len(changes), sum(len(c) for c in changes.values())) == (24, 174, 187)
    assert judged_reading.digest(groups, changes) == judged_reading.JUDGED
    assert judged_reading.digest(groups, changes, numbered=True) == judged_reading.JUDGED_NUMBERED


def test_the_same_sentences_under_other_numbers_are_not_the_judged_reading(asked) -> None:
    """The console finds a mark by the sentence's number. A reading that says the same but counts
    the sentences of a section otherwise would put Erhan's judgement beside the wrong one."""
    groups, changes = judged()
    for change in (c for own in changes.values() for c in own):
        for quote in (q for role in judged_reading.ROLES for q in change[role]):
            if quote["section"] == "2.4":  # its first sentence was cut off the heading: one less
                quote["sid"] = f"S{int(quote['sid'][1:]) - 1}"
    assert judged_reading.digest(groups, changes) == judged_reading.JUDGED  # word for word the same
    assert asked(groups, changes, "1006.00", "1779.00") == {False}


def test_the_judged_reading_is_known_at_every_position_also_one_not_judged(asked) -> None:
    assert asked(*judged(), "1779.00", "1474.10", "4700.00") == {True}


def test_the_same_key_with_one_role_changed_is_not_the_judged_reading(asked) -> None:
    groups, changes = judged()
    cut = at(changes, "1006.00")
    cut["background"].append(cut["reasons"].pop())  # 2.4 S9 is background now
    assert asked(groups, changes, "1006.00", "1779.00") == {False}


def test_a_fresh_import_with_the_same_roles_and_the_corrected_label_is_the_judged_reading(asked) -> None:
    groups, changes = judged()
    old = at(changes, "1374.00")["label"]
    assert old.startswith("Erythrozyten, ") and old.endswith("»: Taxpunkte 13.1 → 11.8")
    at(changes, "1374.00")["label"] = section_reader.ChangeGroup(
        "G5", "tax_points", "tax_points", "13.1", "11.8", ("1374.00",), "Hämatogramm V: Erythrozyten"
    ).what()
    assert at(changes, "1374.00")["label"] == "Taxpunkte 13.1 → 11.8"
    for g in [*groups, *(c for own in changes.values() for c in own)]:  # and other group IDs
        g["gid"] = f"G{100 - int(g['gid'][1:])}"
    for change in (c for own in changes.values() for c in own):  # the model named them in another order
        change["reasons"].reverse()
    assert asked(groups[::-1], changes, "1374.00", "4700.00", job="imp-later") == {True}


@pytest.mark.parametrize("route,after", [("", "positions"), ("/positions/1006.00", "comparison")])
def test_an_import_that_replaces_the_comparison_during_the_request_changes_nothing_of_it(asked, api, monkeypatch, route, after) -> None:  # noqa: F811
    groups, changes = judged()
    failed = copy.deepcopy(changes)
    for role in judged_reading.ROLES:
        at(failed, "1006.00")[role] = []  # its section was not read; the retry gives the judged reading
    assert asked(groups, failed) == {False}
    retry = threading.Thread(target=asked.replaced, args=(groups, changes))
    read = getattr(analyst_store.Store, after)

    def slow(self, key):
        found = read(self, key)
        if threading.current_thread() is not retry and retry.ident is None:
            retry.start()
            retry.join(1.5)  # long enough to replace the comparison, if nothing keeps it waiting
        return found

    monkeypatch.setattr(analyst_store.Store, after, slow)
    body = api.get(f"/api/v1/comparisons/{KEY}{route}").json()
    retry.join(30)
    assert not retry.is_alive()
    job = body["comparison"]["job_id"] if "comparison" in body else ("imp-judged" if not body["reason"]["changes"][0]["reasons"] else "imp-retry")
    assert (job, body["reading_judged"]) == ("imp-judged", False)  # all of it from before the retry
    monkeypatch.setattr(analyst_store.Store, after, read)
    assert api.get(f"/api/v1/comparisons/{KEY}{route}").json()["reading_judged"] is True


def _text(groups, changes):
    for code in READING["groups"]["G22"]["positions"]:
        at(changes, code, "Spalte Limitationen")["reasons"][0]["text"] += " "


def _section(groups, changes):
    at(changes, "1779.00")["reasons"][0]["section"] = "2.2"


def _one_position(groups, changes):
    at(changes, "4707.20")["reasons"].pop()


def _columns(groups, changes):
    first, second = (g for g in groups if g["positions"] == ["1474.10"])
    first["field"], second["field"] = second["field"], first["field"]


def _position(groups, changes):
    groups[0]["positions"], changes["1006.10"] = ["1006.10"], changes.pop("1006.00")


def _kind(groups, changes):
    groups[12]["kind"] = at(changes, "1779.00")["kind"] = "field"


def _no_group(groups, changes):
    changes["1779.00"].append({**at(changes, "1779.00"), "gid": "G99"})


def _missing(groups, changes):
    changes["1762.00"].clear()


@pytest.mark.parametrize("spoil", [_text, _section, _one_position, _columns, _position, _kind, _no_group, _missing])
def test_any_other_content_is_another_reading(spoil) -> None:
    groups, changes = judged()
    spoil(groups, changes)
    assert judged_reading.digest(groups, changes) != judged_reading.JUDGED


def test_another_import_and_one_stored_before_the_roles_are_not_the_judged_reading(asked, api) -> None:  # noqa: F811
    view = api.get(f"/api/v1/comparisons/{asked.own}").json()
    position = api.get(f"/api/v1/comparisons/{asked.own}/positions/1368.00").json()
    assert (view["reading_judged"], position["reading_judged"]) == (False, False)
    groups, changes = judged()
    for change in (c for own in changes.values() for c in own):
        del change["background"], change["validity"]
    assert asked(groups, changes) == {False}
    assert not judged_reading.is_judged({}, {}) and not judged_reading.is_judged({"reading": {}}, {"1": {}})
