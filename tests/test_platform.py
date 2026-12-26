"""Runs the real `stationhouse` command against a local stand-in for the platform."""
import json
import shutil
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from stationhouse_jarvis import platform, server

P = "marin-neuron-atlas"


def t(n, state="open", owners=(), subs=(), **kw):
    return {"number": n, "title": f"Task {n}", "state": state, "owners": [{"name": o} for o in owners],
            "subtaskRows": list(subs), "url": f"https://example.test/{n}", "projectId": P, "archived": False, **kw}


ROUTES = {
    "/api/v1/projects": {"projects": [{"id": P, "title": "Marin Neuron Atlas", "summary": "Explain neurons"}]},
    f"/api/v1/projects/{P}": {"project": {"id": P, "taskModel": "project_management"}},
    f"/api/v1/projects/{P}/unclaimed": {"model": "project_management", "project": {"id": P}, "milestones": [], "proposals": [],
        "groups": [{"milestone": {"title": "M1"}, "tasks": [
            t(1, "doing", ["ada"], [t(7)]), t(2), t(3, "open", ["bo"]), t(4, "completed"), t(5, archived=True)]}]},
    f"/api/v1/projects/{P}/tasks/2": {"task": {**t(2), "body": "word " * 1000}},
    f"/api/v1/projects/{P}/prs": {"prs": [{"num": 9, "title": "PR", "author": "ada", "reviewers": [], "url": "u"}]},
    "/api/v1/research": {"generatedAt": "2026-12-26T06:00:00Z", "cards": [
        {"projectTitle": "CB", "kind": "pr", "at": "2026-12-25T01:00:00Z", "hook": f"Finding {i}", "url": "u"} for i in range(20)]},
}
seen = []


@pytest.fixture(autouse=True)
def fake_platform(monkeypatch, tmp_path):
    if not shutil.which("stationhouse"):
        pytest.skip("stationhouse-cli isn't installed")

    class H(BaseHTTPRequestHandler):
        def _any(self):
            seen.append(self.command)
            body = ROUTES.get(self.path.split("?")[0])
            data = json.dumps(body or {"error": "Unknown task."}).encode()
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _any

        def log_message(self, *a):
            pass
    seen.clear()
    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setenv("STATIONHOUSE_API_URL", f"http://127.0.0.1:{s.server_port}")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("STATIONHOUSE_NO_VERSION_CHECK", "1")
    yield
    s.shutdown()


def test_open_tasks_leaves_out_taken_finished_and_archived_ones():
    assert [i["task"] for i in platform.open_tasks(P)["items"]] == [7, 2]


def test_task_is_trimmed():
    out = platform.task(P, 2)
    assert out["task"] == 2 and len(out["description"]) == 1500


def test_long_lists_say_how_many_there_are():
    out = platform.research()
    assert (out["total"], out["shown"], len(out["items"])) == (20, 12, 12)


def test_projects_prs_and_guide():
    assert platform.projects()["items"][0]["id"] == P
    assert platform.pull_requests(P)["items"][0]["number"] == 9
    assert "ontrol" in platform.design_guide()["guide"]


def test_only_reads_reach_the_platform():
    platform.projects(), platform.open_tasks(P), platform.task(P, 2), platform.pull_requests(P), platform.research()
    assert seen and set(seen) == {"GET"}


@pytest.mark.parametrize("command", [("claim",), ("message",), ("assess", "submit"), ("design", "answer"), ("inbox",)])
def test_other_commands_are_refused(command):
    with pytest.raises(platform.StationhouseError):
        platform.run(command)
    assert not seen


@pytest.mark.parametrize("project", ["--json", "", "a b", "x;rm", "../x"])
def test_odd_project_ids_never_reach_the_command(project):
    with pytest.raises(platform.StationhouseError):
        platform.open_tasks(project)
    assert not seen


def test_errors_come_back_as_words_not_crashes():
    out = json.loads(server._answer(platform.task, P, 99))
    assert out["ok"] is False and out["error"]


def test_the_persona_file_carries_the_same_rules_as_the_server():
    """OpenUltron ignores a server's own instructions, so the persona is what the model really reads."""
    from pathlib import Path

    soul = Path(__file__).parents[1] / "config/personas/stationhouse/SOUL.md"
    assert soul.read_text(encoding="utf-8").strip() == server.INSTRUCTIONS
