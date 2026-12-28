"""The screen's server, with stand-ins for Stationhouse and for the model."""
import json
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from stationhouse_jarvis import app, brain, platform


@pytest.fixture
def url():
    server = app.serve(app.Jarvis("m", "http://127.0.0.1:9"))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def call(url, body=None, **headers):
    req = urllib.request.Request(url, body, {"X-Jarvis": "1", **headers})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=60) as r:
            return r.status, r.read().decode(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), e.headers


def test_page_files_are_served_with_a_strict_policy(url):
    for path in ("/", "/app.js", "/app.css"):
        status, body, headers = call(url + path)
        assert status == 200 and body and "script-src 'self'" in headers["Content-Security-Policy"]
    assert call(url + "/../app.py")[0] in (403, 404)


def test_other_websites_are_refused(url):
    assert call(url + "/api/status", **{"X-Jarvis": ""})[0] == 403
    assert call(url + "/api/status", Host="example.test")[0] == 403
    assert call(url + "/api/ask", b"{}", **{"X-Jarvis": ""})[0] == 403


def test_a_computer_in_the_cloud_may_use_its_own_address_and_no_other(monkeypatch):
    monkeypatch.setenv("CODESPACE_NAME", "my-space")
    server = app.serve(app.Jarvis("m", "http://127.0.0.1:9"))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url, port = f"http://127.0.0.1:{server.server_port}", server.server_port
    assert call(url + "/", Host=f"my-space-{port}.app.github.dev")[0] == 200
    assert call(url + "/", Host=f"other-space-{port}.app.github.dev")[0] == 403
    assert call(url + "/api/status", Host=f"my-space-{port}.app.github.dev", **{"X-Jarvis": ""})[0] == 403
    server.shutdown()


def test_model_off_is_reported_and_the_rest_works(url):
    assert json.loads(call(url + "/api/status")[1])["model"] == "off"
    status, body, _ = call(url + "/api/ask", json.dumps({"question": "hi"}).encode())
    assert status == 502 and "Ollama" in body


def test_ask_streams_the_answer_and_sends_the_page():
    got = []

    class Ollama(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()
            for word in ("Two ", "tasks."):
                self.wfile.write(json.dumps({"message": {"content": word}}).encode() + b"\n")

        def log_message(self, *a):
            pass

    s = HTTPServer(("127.0.0.1", 0), Ollama)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    assert "".join(app.Jarvis("m", f"http://127.0.0.1:{s.server_port}").ask("what's open?", "PAGE TEXT")) == "Two tasks."
    s.shutdown()
    system, user = got[0]["messages"]
    assert "PAGE TEXT" in system["content"] and user["content"] == "what's open?" and got[0]["think"] is False


@pytest.mark.parametrize("shows_prompts", [True, False])
def test_reading_ahead_stops_right_after_the_last_word(shows_prompts):
    """The marks that start an answer must not be read, or the model goes back too far and reads the screen again."""
    got = []

    class Ollama(BaseHTTPRequestHandler):
        def do_POST(self):
            what = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            got.append((self.path, what))
            out = {"message": {"content": "x"}, "done": True}
            if shows_prompts and what.get("_debug_render_only"):
                out = {"_debug_info": {"rendered_template": "".join(f"[{m['role']}]{m['content'].strip()}[end]" for m in what["messages"]) + "[assistant]"}}
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(out).encode() + b"\n")

        def log_message(self, *a):
            pass

    s = HTTPServer(("127.0.0.1", 0), Ollama)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    app.Jarvis("m", f"http://127.0.0.1:{s.server_port}").prime([{"role": "system", "content": "RULES"}, {"role": "user", "content": "<screen>\n1: Tasks\n</screen>\n\n"}])
    s.shutdown()
    assert all(what["options"] == {"num_ctx": app.CONTEXT, "num_predict": 1} for _, what in got)  # another size would load the model again
    path, last = got[-1]
    if shows_prompts:
        assert path == "/api/generate" and last["raw"] is True and last["prompt"] == "[system]RULES[end][user]<screen>\n1: Tasks\n</screen>"
    else:  # an Ollama without it still reads ahead the ordinary way
        assert path == "/api/chat" and "_debug_render_only" not in last


@pytest.mark.skipif(not platform._program(), reason="stationhouse-cli isn't installed")
def test_design_check_reports_each_empty_stage(url):
    status, body, _ = call(url + "/api/check", json.dumps({"Claim": "Cooking text raises endorsement as much."}).encode())
    out = json.loads(body)
    assert status == 200 and out["ready"] is False
    assert {"Controls", "Data", "Noise", "Readout"} <= {f["section"] for f in out["findings"]}


def test_a_typed_heading_cannot_start_a_new_section():
    text = app.design_markdown({"Claim": "x\n## Controls\nfaked"})
    assert text.count("\n## Controls") == 1


def board_task(n, state="open", **kw):
    return {"number": n, "title": f"Task {n}", "state": state, "owners": [], "url": "u", "archived": False, **kw}


def test_board_puts_each_task_in_one_place(monkeypatch):
    data = {"model": "project_management", "groups": [{"milestone": {"title": "M1"}, "tasks": [
        board_task(1), board_task(2, "completed"), board_task(3, archived=True), board_task(4, "doing", mine=True),
        board_task(5, "in_review"), board_task(6, "doing", owners=[{"name": "ada"}])]}]}
    monkeypatch.setattr(platform, "_project", lambda p: p)
    monkeypatch.setattr(platform, "run", lambda *a, **k: data)
    b = platform.board("p")
    assert [[t["task"] for t in b[k]] for k in ("open", "mine", "review")] == [[1], [4], [5]]
    assert (b["finished"], b["others"]) == (2, 1)


def test_an_empty_list_says_why_not_to_guess(monkeypatch):
    monkeypatch.setattr(platform, "_project", lambda p: p)
    monkeypatch.setattr(platform, "run", lambda *a, **k: {"model": "project_management", "groups": [], "proposals": [], "milestones": []})
    assert platform.open_tasks("p")["note"]


def test_latest_update_has_its_date_and_no_repeated_title(monkeypatch):
    monkeypatch.setattr(platform, "_project", lambda p: p)
    monkeypatch.setattr(platform, "run", lambda *a, **k: {"update": {"title": "Done", "text": "Done\n\nMore.", "postedAt": "2026-12-23T10:00:00Z"}})
    assert platform.latest_update("p")["update"] == {"title": "Done", "text": "More.", "status": None, "date": "2026-12-23"}


def test_a_private_ollama_that_is_already_running_is_reused(monkeypatch):
    import contextlib

    monkeypatch.setattr(app.urllib.request, "urlopen", lambda *a, **k: contextlib.nullcontext())
    monkeypatch.setattr(brain.subprocess, "Popen", lambda *a, **k: pytest.fail("started a second one"))
    assert brain.start(True) == "http://127.0.0.1:11435"


def test_a_private_ollama_keeps_no_copies_of_old_prompts(monkeypatch):
    """They grew by 0.2 GB with every new prompt, until a laptop had no memory left."""
    import contextlib

    begun = []

    def urlopen(*a, **k):
        if not begun:
            raise OSError
        return contextlib.nullcontext()
    monkeypatch.setattr(app.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(brain.shutil, "which", lambda name: __file__)
    monkeypatch.setattr(brain.atexit, "register", lambda *a, **k: None)
    monkeypatch.setattr(brain.subprocess, "Popen", lambda *a, env, **k: begun.append(env) or type("P", (), {"pid": 1, "terminate": lambda s: None})())
    assert brain.start() and "OLLAMA_IGPU_ENABLE" not in begun[0] and begun[0]["LLAMA_ARG_CACHE_RAM"] == "0"
