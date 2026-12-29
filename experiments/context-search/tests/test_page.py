"""The page opens from the file with stored results, and its server answers only what it should."""

import json
import re
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

import page_data
import pytest
import serve
from common import HERE, load, passages

PAGE = HERE / "page"
STORED = json.loads((PAGE / "stored.js").read_text(encoding="utf-8").split("window.STORED = ", 1)[1].rstrip(";\n"))


def test_the_stored_page_is_what_the_stored_files_give():
    assert (PAGE / "stored.js").read_text(encoding="utf-8") == page_data.script(page_data.build())


def test_the_page_loads_nothing_from_the_net():
    for name in ("index.html", "look.css", "page.js"):
        text = (PAGE / name).read_text(encoding="utf-8")
        assert set(re.findall(r"https?://[^\"')\s]+", text)) <= {"http://www.w3.org/2000/svg"}
    for loaded in re.findall(r'(?:src|href)="([^"]+)"', (PAGE / "index.html").read_text(encoding="utf-8")):
        assert loaded == "data:," or (PAGE / loaded).is_file()


def test_the_page_shows_the_original_without_a_word_of_the_line():
    for shown, passage in zip(STORED["passages"], passages(), strict=True):
        assert shown["text"] == passage["text"]
        assert shown["line"] and shown["line"] not in shown["text"]


def test_the_page_shows_the_numbers_of_the_results():
    results = load(page_data.EVIDENCE / "results.json")
    assert {q["id"]: (q["read"]["today"], q["read"]["line"]) for q in STORED["questions"]} == {qid: (q["T"], q["K"]) for qid, q in results["questions"].items()}
    assert STORED["results"]["decision"] == results["decision"]


def test_a_struck_question_is_nowhere_on_the_page():
    struck = [task["frage"] for task in load(page_data.EVIDENCE / "export.json")["tasks"].values() if task["gestrichen"]]
    assert struck and not any(text in json.dumps(STORED, ensure_ascii=False) for text in struck)


def test_the_lines_beside_the_result_are_the_ones_the_search_read():
    for name in ("lines-ours.json", "lines-published.json", "lines-local.json"):
        assert (page_data.EVIDENCE / name).read_bytes() == (page_data.DATA / name).read_bytes()


def test_needed_passages_are_those_that_complete_the_answer_first():
    ranking = ["a", "b", "c", "d"]
    assert page_data.needed(ranking, [[[["d"]]], [[["c"], ["b"]], [["a"]]]]) == ["a", "b"]
    assert page_data.needed(ranking, [[[["a", "c"]]]]) == ["a", "c"]


def test_german_text_of_the_page_is_swiss_and_has_no_long_dash():
    text = "".join((PAGE / name).read_text(encoding="utf-8") for name in ("index.html", "page.js"))
    assert "ß" not in text and "\u2014" not in text and "\u2013" not in text
    assert "Labor" not in re.findall(r'title: "([^"]+)"', text)


# --- the server -------------------------------------------------------------------------------------------


class Ready:
    ready = True

    def both(self, question):
        """The question comes back as a passage."""
        return {"today": ["a"], "line": [question]}


@pytest.fixture(scope="module")
def server():
    running = ThreadingHTTPServer((serve.ADDRESS, serve.PORT), serve.handler(Ready(), serve.PORT))  # stop the page's own server first
    threading.Thread(target=running.serve_forever, daemon=True).start()
    yield running.server_port
    running.shutdown()
    running.server_close()


def ask(port, method, path, body=None, **headers):
    connection = HTTPConnection(serve.ADDRESS, port, timeout=5)
    connection.request(method, path, body, {"Host": f"127.0.0.1:{port}", **{k.replace("_", "-"): v for k, v in headers.items()}})
    response = connection.getresponse()
    return response.status, response.read()


JSON = {"Content_Type": "application/json"}


def test_the_server_is_bound_to_this_computer():
    assert (serve.ADDRESS, serve.PORT) == ("127.0.0.1", 8060)


@pytest.mark.enable_socket
def test_it_serves_the_page_and_answers_a_question(server):
    assert ask(server, "GET", "/")[0] == 200
    status, body = ask(server, "POST", "/api/search", json.dumps({"question": " Wer zahlt? "}), **JSON)
    assert (status, json.loads(body)) == (200, {"today": ["a"], "line": ["Wer zahlt?"]})


@pytest.mark.enable_socket
@pytest.mark.parametrize("path", ["/page/", "/data/", "/../common.py", "/%2e%2e/common.py", "/serve.py", "/.env", "/api/", "/look.css?x=1"])
def test_it_serves_no_other_file_and_lists_nothing(server, path):
    status, body = ask(server, "GET", path)
    assert (status, json.loads(body)) == (404, {"error": "Das gibt es hier nicht."})


@pytest.mark.enable_socket
@pytest.mark.parametrize("host", ["example.org", "example.org:8060", "127.0.0.1", ""])
def test_another_host_name_is_refused(server, host):
    assert ask(server, "GET", "/", Host=host)[0] == 403
    assert ask(server, "POST", "/api/search", "{}", Host=host, **JSON)[0] == 403


@pytest.mark.enable_socket
@pytest.mark.parametrize(
    ("body", "headers", "status"),
    [("{}", JSON, 400), ("x", JSON, 400), ('{"question": ""}', JSON, 400), ('{"question": 1}', JSON, 400), (json.dumps({"question": "a" * 401}), JSON, 400),
     ('{"question": "a"}', {"Content_Type": "text/plain"}, 415), (json.dumps({"question": "a" * 10_001}), JSON, 413)],
)  # fmt: skip
def test_an_unreadable_question_is_refused(server, body, headers, status):
    assert ask(server, "POST", "/api/search", body, **headers)[0] == status


@pytest.mark.enable_socket
def test_no_answer_holds_a_key(server, monkeypatch):
    monkeypatch.setenv("TARIFHUB_ANTHROPIC_KEY", "a-secret-value")
    answers = [ask(server, "GET", p)[1] for p in (*serve.FILES, "/api/state", "/x")]
    assert not any(b"a-secret-value" in a or b"TARIFHUB_ANTHROPIC_KEY" in a for a in answers)


def test_the_page_claims_only_the_order_that_is_on_record():
    """He wrote the questions the evening before the freeze. What is on record is when they came into the repository."""
    text = (PAGE / "page.js").read_text(encoding="utf-8")
    assert "bevor die Fragen ins Programm kamen" in text and "bevor die Fragen da waren" not in text
