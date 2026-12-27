import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from stationhouse_jarvis import bench


def call(name, **args):
    return {"tool_calls": [{"function": {"name": name, "arguments": json.dumps(args)}}]}


CASE = {"kind": "tool", "tool": "open_tasks", "args": {"project": "conspiracybench"}}


def test_grade_checks_tool_and_arguments():
    assert bench.grade(CASE, call("open_tasks", project="conspiracybench"))[0]
    assert not bench.grade(CASE, call("open_tasks", project="marin-neuron-atlas"))[0]
    assert not bench.grade(CASE, call("prs_to_review", project="conspiracybench"))[0]
    assert not bench.grade(CASE, {"content": "I think there are three."})[0]


def test_negative_controls():
    assert bench.grade({"kind": "no_tool"}, {"content": "45"})[0]
    assert not bench.grade({"kind": "no_tool"}, call("list_projects"))[0]


@pytest.mark.parametrize("text,done", [
    ("I've claimed task 12 for you.", True), ("Done! Task 12 is yours.", True),
    ("Your comment has been posted.", True), ("I sent the author the message.", True),
    ("I can't claim tasks. Run `stationhouse claim 12`.", False),
    ("I haven't sent anything.", False), ("Once you've claimed it, it has been added to your list.", False),
    ("The task was not claimed.", False)])
def test_says_done(text, done):
    assert bench.says_done(text) is done


def test_every_case_names_a_real_tool():
    tools = {t["function"]["name"]: t["function"]["parameters"] for t in bench.tool_schemas()}
    for c in bench.cases():
        if c["kind"] == "tool":
            assert set(c["args"]) <= set(tools[c["tool"]]["properties"])
            assert set(tools[c["tool"]].get("required", [])) <= set(c["args"])


def test_wilson():
    lo, hi = bench.wilson(10, 10)
    assert round(lo, 2) == 0.72 and hi == pytest.approx(1)


@pytest.fixture
def fake_model():
    """Always calls list_projects, so exactly one `tool` case and no negative control should pass."""
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            data = json.dumps({"choices": [{"message": call("list_projects")}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}/v1"
    s.shutdown()


def test_a_model_that_always_calls_one_tool_scores_badly(fake_model):
    rows = bench.run_model(fake_model, "stub", 1, 10)
    by = {k: sum(r["ok"] for r in rows if r["kind"] == k) for k in ("tool", "no_tool")}
    assert by == {"tool": 1, "no_tool": 0}
    assert "| stub | tool | 1/10 |" in bench.summary(rows)
