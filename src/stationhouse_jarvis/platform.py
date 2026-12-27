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
    ("tasks",),
    ("mine",),
    ("update", "latest"),
    ("task", "show"),
    ("prs",),
    ("research",),
    ("about",),  # only as `about --project <id>`, which reads
    ("design", "guide"),
    ("design", "check"),  # reads a local file, sends nothing
}
PROJECT_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
MAX_ITEMS = 12
TIMEOUT_S = 45
AT_ONCE = 4  # how many commands one part of Jarvis may run at the same time: most of each one is waiting for the site


class StationhouseError(RuntimeError):
    """A problem the person can act on, in plain words."""


class ModelProblem(StationhouseError):
    """The language model can't answer, and the text says what the person can do. It is meant to be shown and spoken."""


class LowMemory(ModelProblem):
    """The computer has no room for the model."""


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
    if done.returncode != 0 and not (command == ("design", "check") and done.stdout.strip()):  # 1 = not ready yet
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


def _archived(t: dict) -> bool:
    """A template keeps its archive mark on its copies."""
    return bool(t.get("archived") or (t.get("copies") or {}).get("archived"))


def _is_open(t: dict) -> bool:
    return t.get("state") == "open" and not t.get("owners") and not _archived(t)


def _with_note(out: dict) -> dict:
    """An empty list with no explanation invites a small model to invent one."""
    if not out["total"]:
        out["note"] = "No task is open to claim right now. The data does not say why, so don't guess a reason."
    return out


def open_tasks(project: str) -> dict:
    """Tasks nobody owns yet.

    `unclaimed --json` returns every task of a project, taken ones too: only the CLI's printed view
    filters them. So the filter has to happen here.
    """
    data = run(("unclaimed",), "--project", _project(project))
    if data.get("model") != "project_management":  # older projects: the server already filtered
        return _with_note(_listed([
            {"task": t["taskId"], "title": t["title"], "summary": clip(t.get("summary"))}
            for t in data.get("tasks", [])
        ]))
    rows = []
    for group in data.get("groups", []):
        milestone = (group.get("milestone") or {}).get("title")
        for task in group.get("tasks", []):
            for t in [task, *(task.get("subtaskRows") or [])]:
                if _is_open(t):
                    rows.append({"task": t["number"], "title": t["title"], "milestone": milestone, "url": t.get("url"),
                                 "how": "start your own copy" if t.get("template") else "claim it"})
    return _with_note(_listed(rows))


def _task(project: str, number: int) -> dict:
    return run(("task", "show"), f"{_project(project)}#{int(number)}")["task"]


def task(project: str, number: int) -> dict:
    return _brief(_task(project, number))


def _brief(t: dict) -> dict:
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


def research(project: str = "", limit: int = 280) -> dict:
    data = run(("research",), *(("--project", _project(project)) if project else ()))
    out = _listed([
        {"project": c.get("projectTitle"), "kind": c.get("kind"), "date": (c.get("at") or "")[:10],
         "finding": clip(c.get("hook"), limit), "url": c.get("url")}
        for c in data.get("cards", [])
    ])
    return {"written": data.get("generatedAt"), **out}


def about(project: str) -> str:
    """A project's own page: what it is for, how it runs and where to start."""
    out = run(("about",), "--project", _project(project)).get("about") or {}
    return (out.get("body") or "")[:20000]


def design_guide() -> dict:
    return {"guide": run(("design", "guide")).get("guide", "")}


# --- for the Jarvis screen only (not offered to a model as tools) ---

def _row(t: dict, milestone: str | None) -> dict:
    copies = t.get("copies") or {}
    return {
        "task": t["number"], "title": t["title"], "state": t["state"], "milestone": milestone, "url": t.get("url"),
        "template": bool(t.get("template")), "doing": copies.get("doing"), "done": copies.get("done"),
        "owners": [o.get("name") for o in t.get("owners", [])], "updated": (t.get("updatedAt") or "")[:10],
    }


def board(project: str) -> dict:
    """One project sorted by what a person can do next, with finished and archived tasks only counted."""
    data = run(("tasks",), "--project", _project(project))
    if data.get("model") != "project_management":
        raise StationhouseError("This project uses the older task list. Open it on Stationhouse.")
    out: dict = {"open": [], "mine": [], "review": [], "others": 0, "finished": 0, "milestones": []}
    for group in data.get("groups", []):
        m = group.get("milestone") or {}
        done = total = 0
        for parent in group.get("tasks", []):
            for t in [parent, *(parent.get("subtaskRows") or [])]:
                row = _row(t, m.get("title"))
                finished = t["state"] == "completed" or _archived(t)
                if not t.get("template"):
                    total, done = total + 1, done + (t["state"] == "completed")
                if t.get("mine") and not finished:
                    out["mine"].append(row)
                elif finished:
                    out["finished"] += 1
                elif t["state"] == "in_review":
                    out["review"].append(row)
                elif _is_open(t):
                    out["open"].append(row)
                else:
                    out["others"] += 1
        if m:
            out["milestones"].append({"title": m["title"], "completed": bool(m.get("completed")), "done": done, "total": total})
    return out


def latest_update(project: str) -> dict:
    u = run(("update", "latest"), "--project", _project(project)).get("update")
    if not u:
        return {"update": None}
    text = (u.get("text") or "").strip()
    title = u.get("title") or ""
    if title and text.startswith(title):
        text = text[len(title):].strip()
    return {"update": {"title": title, "text": text[:3000], "status": u.get("status"),
                       "date": (u.get("postedAt") or "")[:10]}}


def full_task(project: str, number: int) -> dict:
    t = _task(project, number)
    return {**_brief(t), "description": (t.get("body") or "")[:20000], "template": bool(t.get("template")),
            "milestone": (t.get("milestone") or {}).get("title"),
            "reviews": t.get("reviews"), "mine": bool(t.get("mine")), "archived": _archived(t)}


def check_design(path: str) -> dict:
    out = run(("design", "check"), path)
    return {"ready": out["ready"], "findings": out["findings"]}
