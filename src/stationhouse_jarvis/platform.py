"""Calls the official `stationhouse` command-line tool and trims its answers for a small model.

Only the commands in READ_COMMANDS can run. Nothing here claims, posts, sends or submits anything.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

READ_COMMANDS = {
    ("projects",),
    ("unclaimed",),
    ("task", "show"),
    ("prs",),
    ("research",),
    ("design", "guide"),
}
PROJECT_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
MAX_ITEMS = 12
TIMEOUT_S = 45


class StationhouseError(RuntimeError):
    """A problem the person can act on, in plain words."""


def _project(project: str) -> str:
    if not PROJECT_ID.fullmatch(project or ""):
        raise StationhouseError(f"{project!r} is not a project id. Use list_projects to see them.")
    return project


def _program() -> list[str]:
    """How to start the Stationhouse tool.

    When it is installed beside this package, it runs through the same Python. That matters on Windows
    computers where Smart App Control refuses the unsigned stationhouse.exe launcher.
    """
    if importlib.util.find_spec("stationhouse_cli"):
        return [sys.executable, "-m", "stationhouse_cli.cli"]
    exe = shutil.which("stationhouse")
    return [exe] if exe else []


def run(command: tuple[str, ...], *args: str) -> dict:
    """Run one allowed read command and return its JSON."""
    if command not in READ_COMMANDS:
        raise StationhouseError(f"`{' '.join(command)}` is not a read-only command, so Jarvis can't run it.")
    program = _program()
    if not program:
        raise StationhouseError(
            "The stationhouse command isn't installed. Run: "
            "uv tool install git+https://github.com/Station-House/stationhouse-cli"
        )
    env = {**os.environ, "STATIONHOUSE_NO_TRAIN": "1", "PYTHONIOENCODING": "utf-8"}
    try:
        done = subprocess.run(
            [*program, *command, *args, "--json"], capture_output=True, encoding="utf-8", errors="replace",
            timeout=TIMEOUT_S, env=env, stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        raise StationhouseError("Stationhouse didn't answer in time. Try again.") from None
    if done.returncode != 0:
        raise StationhouseError((done.stderr or done.stdout).strip()[:400] or "The stationhouse command failed.")
    try:
        return json.loads(done.stdout)
    except ValueError:
        raise StationhouseError("Stationhouse sent an answer that isn't JSON.") from None


def clip(text: str | None, limit: int = 280) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _listed(rows: list[dict]) -> dict:
    """The first MAX_ITEMS rows, always saying how many there really are."""
    return {"total": len(rows), "shown": min(len(rows), MAX_ITEMS), "items": rows[:MAX_ITEMS]}


def projects() -> dict:
    return _listed([
        {"id": p["id"], "title": p.get("title"), "summary": clip(p.get("summary"))}
        for p in run(("projects",)).get("projects", [])
    ])


def open_tasks(project: str) -> dict:
    """Tasks nobody owns yet.

    `unclaimed --json` returns every task of a project, taken ones too: only the CLI's printed view
    filters them. So the filter has to happen here.
    """
    data = run(("unclaimed",), "--project", _project(project))
    if data.get("model") != "project_management":  # older projects: the server already filtered
        return _listed([
            {"task": t["taskId"], "title": t["title"], "summary": clip(t.get("summary"))}
            for t in data.get("tasks", [])
        ])
    rows = []
    for group in data.get("groups", []):
        milestone = (group.get("milestone") or {}).get("title")
        for task in group.get("tasks", []):
            for t in [task, *(task.get("subtaskRows") or [])]:
                if t.get("state") == "open" and not t.get("owners") and not t.get("archived"):
                    rows.append({"task": t["number"], "title": t["title"], "milestone": milestone, "url": t.get("url")})
    return _listed(rows)


def task(project: str, number: int) -> dict:
    t = run(("task", "show"), f"{_project(project)}#{int(number)}")["task"]
    return {
        "task": t["number"], "title": t["title"], "state": t["state"], "url": t.get("url"),
        "owners": [o.get("name") for o in t.get("owners", [])],
        "description": clip(t.get("body"), 1500),
        "subtasks": [{"task": s["number"], "title": s["title"], "state": s["state"]}
                     for s in (t.get("subtaskRows") or [])[:MAX_ITEMS]],
    }


def pull_requests(project: str) -> dict:
    return _listed([
        {"number": p["num"], "title": p["title"], "author": p.get("author"),
         "reviewed_by": p.get("reviewers") or [], "url": p.get("url")}
        for p in run(("prs",), "--project", _project(project)).get("prs", [])
    ])


def research(project: str = "") -> dict:
    data = run(("research",), *(("--project", _project(project)) if project else ()))
    out = _listed([
        {"project": c.get("projectTitle"), "kind": c.get("kind"), "date": (c.get("at") or "")[:10],
         "finding": clip(c.get("hook")), "url": c.get("url")}
        for c in data.get("cards", [])
    ])
    return {"written": data.get("generatedAt"), **out}


def design_guide() -> dict:
    return {"guide": run(("design", "guide")).get("guide", "")}
