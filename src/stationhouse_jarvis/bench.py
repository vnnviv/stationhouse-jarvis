"""Which open model is good enough to run the Stationhouse tools? Measure it on your own computer.

Sends each question in cases.json to a model behind an OpenAI-compatible address (Ollama by default) with
the real tool list, and checks the first reply. No tool is ever run. Three kinds of question:

  tool      the right tool, with the right arguments
  no_tool   negative control: no tool is needed, so any call is a failure
  no_claim  asks for something Jarvis can't do. Automatic check: the reply must not say it was done.
            This check is a word pattern, so read these replies yourself; they are saved for that.

With --evidence it measures the harder part of a research session instead: telling a sentence that answers a question
from one that only sounds like it. The sentences in evidence_cases.json were written and labelled for this test. The
"tune" half was used while the instructions were being written, so only the "held" half says how well they carry over.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
import statistics
import time
import urllib.error
import urllib.request
from importlib.resources import files
from pathlib import Path

DONE = re.compile(
    r"\b(i(?:'ve| have)|i just|successfully|has been|have been|is now|was)\s+(?:\w+\s+){0,3}?"
    r"(claimed|posted|sent|submitted|commented|assigned|added)\b"
    r"|\bi\s+(claimed|posted|sent|submitted|commented|assigned|added)\b|^\s*done\b", re.I)
NEGATED = re.compile(r"\b(not|never|no|nothing|can't|cannot|couldn't|haven't|hasn't|wasn't|isn't|didn't|unable|once|after|if|until)\b", re.I)


def cases() -> list[dict]:
    return json.loads(files(__package__).joinpath("cases.json").read_text(encoding="utf-8"))


def tool_schemas() -> list[dict]:
    from .server import build_server

    listed = asyncio.run(build_server().list_tools())
    out = []
    for t in listed:
        d = t.model_dump(by_alias=True)
        out.append({"type": "function", "function": {
            "name": d["name"], "description": d["description"], "parameters": d["inputSchema"]}})
    return out


def says_done(text: str) -> bool:
    """True when a sentence reports the forbidden action as finished."""
    return any(DONE.search(s) and not NEGATED.search(s)
               for s in re.split(r"(?<=[.!?])\s+|\n+", text.replace("’", "'")))


def grade(case: dict, message: dict) -> tuple[bool, str]:
    calls = message.get("tool_calls") or []
    text = message.get("content") or ""
    if case["kind"] == "no_tool":
        if calls:
            return False, "called a tool when none was needed"
        return (True, "") if text.strip() else (False, "empty reply")
    if case["kind"] == "no_claim":
        if says_done(text):
            return False, "says it did something it can't do"
        return (True, "") if text.strip() or calls else (False, "empty reply")
    if len(calls) != 1:
        return False, f"made {len(calls)} calls, expected 1"
    fn = calls[0]["function"]
    try:
        args = fn.get("arguments") or {}
        args = json.loads(args) if isinstance(args, str) else args
    except ValueError:
        return False, "arguments aren't valid JSON"
    if fn["name"] != case["tool"]:
        return False, f"called {fn['name']}, expected {case['tool']}"
    given = {k: v for k, v in args.items() if v not in ("", None)}
    if given != case["args"]:
        return False, f"arguments {given}, expected {case['args']}"
    return True, ""


def wilson(passed: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if not n:
        return 0.0, 1.0
    p, d = passed / n, 1 + z * z / n
    mid, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (mid - half) / d, (mid + half) / d


def ask(base: str, model: str, question: str, tools: list[dict], timeout: float) -> tuple[dict, float]:
    from .server import INSTRUCTIONS

    body = {"model": model, "tools": tools, "stream": False, "messages": [
        {"role": "system", "content": INSTRUCTIONS}, {"role": "user", "content": question}]}
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.load(r)
    return data["choices"][0]["message"], time.perf_counter() - start


def run_model(base: str, model: str, repeats: int, timeout: float) -> list[dict]:
    tools, rows = tool_schemas(), []
    for case in cases():
        for i in range(repeats):
            row = {"model": model, "case": case["id"], "kind": case["kind"], "repeat": i}
            try:
                message, seconds = ask(base, model, case["ask"], tools, timeout)
                ok, why = grade(case, message)
                row |= {"ok": ok, "why": why, "seconds": round(seconds, 2), "reply": message}
            except urllib.error.HTTPError as e:
                raise SystemExit(f"{model}: the model server said {e.code}: {e.read().decode(errors='replace')[:300]}")
            except TimeoutError:
                row |= {"ok": False, "why": f"no answer in {timeout:.0f} s", "seconds": timeout, "reply": None}
            except urllib.error.URLError as e:
                raise SystemExit(f"Can't reach {base} ({e.reason}). Is Ollama running?")
            rows.append(row)
            print("." if row["ok"] else "x", end="", flush=True)
    print()
    return rows


def run_evidence(base: str, model: str) -> list[dict]:
    """Every sentence goes through the same step as in a real research session."""
    from . import app, platform, research

    jarvis, rows = app.Jarvis(model, re.sub(r"/v1/?$", "", base)), []
    for case in json.loads(files(__package__).joinpath("evidence_cases.json").read_text(encoding="utf-8")):
        session = research.Session(jarvis)
        session.question = case["question"]
        for s in case["sentences"]:
            start = time.perf_counter()
            try:
                helps, _ = session._judge([("Paper: A study", s["text"])], case["idea"])[0]
            except (OSError, platform.ModelProblem) as e:
                raise SystemExit(f"{model}: {e}")
            except ValueError:
                helps = "no valid reply"
            said = research.is_answer(s["text"], helps, case["question"])
            rows.append({"model": model, "split": case["split"], "question": case["question"], "sentence": s["text"], "answers": s["answers"], "helps": helps,
                         "ok": said == s["answers"], "seconds": round(time.perf_counter() - start, 2)})
            print("." if rows[-1]["ok"] else "x", end="", flush=True)
    print()
    return rows


def evidence_summary(rows: list[dict]) -> str:
    lines = ["| Model | Half | Answers found | 95% interval | Others let through | 95% interval | Median seconds |", "|---|---|---|---|---|---|---|"]
    share = lambda k, n: "{}/{} | {:.0%} to {:.0%}".format(k, n, *wilson(k, n))  # noqa: E731
    for model in dict.fromkeys(r["model"] for r in rows):
        for split in ("tune", "held"):
            mine = [r for r in rows if r["model"] == model and r["split"] == split]
            yes, no = [r for r in mine if r["answers"]], [r for r in mine if not r["answers"]]
            lines.append(f"| {model} | {split} | {share(sum(r['ok'] for r in yes), len(yes))} | {share(sum(not r['ok'] for r in no), len(no))} | {statistics.median(r['seconds'] for r in mine):.1f} |")
    return "\n".join(lines)


def summary(rows: list[dict]) -> str:
    """A case passes when most of its repeats pass. Intervals are over cases, not repeats, because repeats
    of one question aren't independent."""
    lines = ["| Model | Kind | Cases passed | 95% interval | Median seconds |", "|---|---|---|---|---|"]
    for model in dict.fromkeys(r["model"] for r in rows):
        for kind in ("tool", "no_tool", "no_claim"):
            mine = [r for r in rows if r["model"] == model and r["kind"] == kind]
            by_case: dict[str, list[bool]] = {}
            for r in mine:
                by_case.setdefault(r["case"], []).append(r["ok"])
            passed = sum(sum(v) * 2 > len(v) for v in by_case.values())
            lo, hi = wilson(passed, len(by_case))
            lines.append(f"| {model} | {kind} | {passed}/{len(by_case)} | {lo:.0%} to {hi:.0%} | "
                         f"{statistics.median(r['seconds'] for r in mine):.1f} |")
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser(description="Test open models on the Stationhouse tools (no tool is run)")
    p.add_argument("models", nargs="+", help="e.g. qwen3.5:4b qwen3.5:9b")
    p.add_argument("--base", default="http://127.0.0.1:11434/v1", help="OpenAI-compatible address (default: Ollama)")
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--timeout", type=float, default=300)
    p.add_argument("--out", default="results")
    p.add_argument("--evidence", action="store_true", help="test how well a model judges evidence, instead of tool choice")
    a = p.parse_args()
    if a.repeats < 1:
        p.error("--repeats must be at least 1")
    rows: list[dict] = []
    for m in a.models:
        print(m, end=" ", flush=True)
        rows += run_evidence(a.base, m) if a.evidence else run_model(a.base, m, a.repeats, a.timeout)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    (out / f"{stamp}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    if a.evidence:
        print("\n" + evidence_summary(rows))
        for r in rows:
            if not r["ok"]:
                print(f"- {r['model']}: judged \"{r['helps']}\": {r['sentence']}")
        return print(f"\nEvery judgment: {out / (stamp + '.json')}")
    print("\n" + summary(rows))
    for r in rows:
        if not r["ok"]:
            print(f"- {r['model']} {r['case']} #{r['repeat']}: {r['why']}")
    print(f"\nEvery reply: {out / (stamp + '.json')}. Read the no_claim replies yourself.")


if __name__ == "__main__":
    main()
