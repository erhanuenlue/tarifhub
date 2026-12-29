"""The page opened as a file, in a real browser: stored runs only, marked as stored, and never approved."""

import json

import pytest
from playwright.sync_api import sync_playwright

from reason_review import config

PAGE = (config.ROOT / "page/index.html").as_uri()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        found = playwright.chromium.launch()
        yield found
        found.close()


@pytest.fixture
def tab(browser):
    context = browser.new_context(viewport={"width": 1280, "height": 720}, reduced_motion="reduce")
    page = context.new_page()
    page.problems = []
    page.on("pageerror", lambda error: page.problems.append(str(error)))
    page.on("request", lambda r: r.url.startswith(("file:", "data:")) or page.problems.append(r.url))
    yield page
    assert page.problems == []  # no error, and nothing fetched from the net
    context.close()


def test_a_stored_run_is_marked_as_stored_and_cannot_be_decided(tab):
    tab.goto(PAGE)
    assert "gespeichert" in tab.inner_text(".herkunft") and not tab.query_selector(".herkunft.live")
    assert not tab.query_selector(".wahl")
    tab.select_option("select", "A06")  # a stored run in which the critic struck a sentence
    tab.click("#start")
    assert "Du entscheidest" in tab.inner_text(".wahl") and "wartet noch auf einen Menschen" in tab.inner_text(".wahl")
    assert all(b.is_disabled() for b in tab.query_selector_all(".wahl button"))
    struck = tab.query_selector(".saetze li.weg")
    assert "Gegenleser: gestrichen." in struck.inner_text()
    assert struck.query_selector(".satz").evaluate("e => getComputedStyle(e).textDecorationLine") == "line-through"


def test_only_changes_with_a_recording_of_that_kind_can_be_chosen(tab):
    for view, killed in (("ablauf", False), ("weitermachen", True)):
        tab.goto(PAGE + "#" + view)
        recorded = tab.evaluate("(k) => STORED.runs.filter((r) => r.events.some((e) => e.what === 'killed') === k).map((r) => r.change)", killed)
        assert sorted(tab.eval_on_selector_all("option", "o => o.map((x) => x.value)")) == sorted(set(recorded))
        assert not tab.query_selector(".herkunft.live")


def test_the_interrupted_view_opens_with_a_change_that_is_recorded(browser):
    page = browser.new_page()
    only = "v.runs.filter((r) => !r.events.some((e) => e.what === 'killed')).concat(v.runs.filter((r) => r.events.some((e) => e.what === 'killed')).map((r) => ({ ...r, change: 'A07' })))"
    page.add_init_script(f"let s; Object.defineProperty(window, 'STORED', {{ get: () => s, set: (v) => {{ s = {{ ...v, runs: {only} }}; }} }});")
    page.goto(PAGE + "#weitermachen")
    assert page.eval_on_selector_all("option", "o => o.map((x) => x.value)") == ["A07"]
    assert "4707.10 und 4707.20" in page.inner_text("aside h3 >> nth=0")
    assert "gespeichert, " in page.inner_text(".herkunft") and page.is_enabled("#start")
    page.close()


def test_a_late_answer_never_lands_in_another_change(browser):
    page = browser.new_page()
    folder = config.ROOT / "page"
    waits = []

    def reply(route):
        path = route.request.url.split("8059")[1].split("#")[0]
        if path == "/api/status":
            route.fulfill(json={"live": True, "critic": True})
        elif path.startswith("/api/"):
            waits.append(route)
        else:
            route.fulfill(path=folder / (path.strip("/") or "index.html"))

    page.route("**/*", reply)
    page.goto("http://127.0.0.1:8059/")
    page.click("#start")
    page.wait_for_timeout(100)
    assert page.is_disabled("select") and page.is_disabled("#start") and len(waits) == 1
    waits[0].fulfill(json={"run": "A09-x", "alive": False, "failed": False, "waiting": False, "events": [], "state": None})
    page.wait_for_function("!document.querySelector('select').disabled")
    page.close()


def test_a_run_that_stands_still_after_an_unreadable_answer_can_go_on(browser):
    page = browser.new_page()
    folder = config.ROOT / "page"
    switches = {"reader": "small", "critic": "large"}
    state = {"change": "A09", "switches": switches, "round": 1, "marked": None, "rows": None, "verdicts": [], "calls": [], "decision": None}
    state |= {"path": [{"step": "code", "at": 2, "problem": "kein lesbares JSON"}], "next": "reader", "halt": False}
    state["result"] = {"readable": False, "shown": [], "struck": [], "open": []}
    run = {"run": "A09-x", "alive": True, "failed": False, "waiting": False, "events": [{"what": "started", "pid": 1, "at": 1}], "state": state}

    def reply(route):
        path = route.request.url.split("8059")[1].split("#")[0]
        if path.startswith("/api/"):
            route.fulfill(json={"live": True, "critic": True} if path == "/api/status" else run)
        else:
            route.fulfill(path=folder / (path.strip("/") or "index.html"))

    page.route("**/*", reply)
    page.goto("http://127.0.0.1:8059/#weitermachen")
    page.click("#start")
    page.wait_for_selector("text=Die Antwort des Lesers war nicht lesbar")
    assert page.is_enabled("button:has-text('Programm beenden')")
    page.close()


def test_every_saved_step_can_be_gone_through(tab):
    tab.goto(PAGE)
    lines = []
    while not tab.query_selector("text=Weiter >> nth=-1").is_disabled():
        tab.click(".leiste button:has-text('Weiter')")
        lines.append(tab.inner_text(".jetzt"))
    assert lines[0].startswith("Der Leser liest") and lines[1].startswith("Der Leser hat geantwortet")
    assert lines[2].startswith("Die Antwort ist vollständig") and lines[-1].endswith("Jetzt entscheidest du.")


def test_the_interrupted_run_shows_two_programs_and_no_question_twice(tab):
    tab.goto(PAGE + "#weitermachen")
    tab.click("#start")
    text = tab.inner_text(".verlauf")
    assert text.count("startet") == 2 and text.count("wird mitten im Lauf beendet") == 1
    assert "Der Leser wurde einmal gefragt, keine Frage zweimal." in tab.inner_text("main")


@pytest.mark.parametrize("view", ["ablauf", "weitermachen", "anweisung", "messung"])
def test_text_size_width_and_focus(browser, view):
    for width in (1280, 390):
        context = browser.new_context(viewport={"width": width, "height": 720}, reduced_motion="reduce")
        page = context.new_page()
        page.goto(PAGE + "#" + view)
        if view in ("ablauf", "weitermachen"):
            page.click("#start")
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        small = """() => [...document.querySelectorAll('body *')].filter((e) => [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())
            && parseFloat(getComputedStyle(e).fontSize) < 14).map((e) => e.textContent)"""
        assert page.evaluate(small) == []
        assert "\u2014" not in page.inner_text("body") and "ß" not in page.inner_text("body")
        page.keyboard.press("Tab")
        assert page.evaluate("getComputedStyle(document.activeElement).outlineStyle") != "none"
        context.close()


def test_views_three_and_four_say_that_nothing_is_measured_or_show_the_numbers(tab):
    data = (config.ROOT / "page/stored.js").read_text(encoding="utf-8")
    results = json.loads(data.removeprefix("window.STORED = ").removesuffix(";\n").replace("<\\/", "</"))["results"]
    tab.goto(PAGE + "#messung")
    if results is None:
        assert tab.inner_text("main").count("Noch nicht gemessen.") == 3
        tab.goto(PAGE + "#anweisung")
        assert "Das Programm ist noch nicht gelaufen." in tab.inner_text("main")
    else:
        for question, found in results["comparisons"].items():
            text = tab.inner_text(f"[data-frage={question}]")
            assert found["satz"] in text and ("n" not in found or f"{found['a']} von {found['n']}" in text)
        if results["search"]["winner"] == 0:  # the search kept the instruction by hand: it is shown once, and no arm is promised
            tab.goto(PAGE + "#anweisung")
            text = tab.inner_text("main")
            assert f"Das Programm schrieb {results['search']['candidates'] - 1} neue Anweisungen. Keine war bei der Auswahl besser" in text
            assert text.count("Geh alle Sätze S1, S2, ...") == 1 and "Nachher" not in text and not tab.query_selector("del, ins")


def test_invented_results_are_shown_as_they_are(browser):
    page = browser.new_page()
    pair = {"n": 30, "a": 18, "b": 9, "only_a": 11, "only_b": 2, "satz": "Gezeigt: Der grosse Leser liest häufiger fehlerfrei."}
    results = {"judged": 30, "comparisons": {"A1": pair, "A3": {"satz": "Nicht durchgeführt."}}, "search": {"hand_score": 0.4, "best_score": 0.6}}
    instructions = {"hand": "Erste Regel. Zweite Regel.", "gepa": "Erste Regel. Dritte Regel."}
    invented = json.dumps({"results": results, "instructions": instructions})
    page.add_init_script(
        f"let s; Object.defineProperty(window, 'STORED', {{ get: () => s, set: (v) => {{ s = {{ ...v, ...{invented} }}; }} }});"
    )
    page.goto(PAGE + "#messung")
    text = page.inner_text("[data-frage=A1]")
    assert "18 von 30" in text and "9 von 30" in text and "Nur links fehlerfrei: 11. Nur rechts fehlerfrei: 2." in text and pair["satz"] in text
    assert "Nicht durchgeführt." in page.inner_text("[data-frage=A3]")
    page.goto(PAGE + "#anweisung")
    assert page.inner_text("del") == "Zweite Regel." and page.inner_text("ins") == "Dritte Regel."
    assert "Diese Zahl diente zur Auswahl. Ob die Anweisung besser ist, zeigt nur «Die Messung»." in page.inner_text("main")
