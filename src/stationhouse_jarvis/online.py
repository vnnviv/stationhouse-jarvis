"""An open model on someone else's computers, for a laptop that has no room for a good one.

Off until the person turns it on with their own free key. It gets the text of a research session. Spoken questions, which
bring the words on the screen with them, are a second choice of their own. Sound and pictures never leave this computer.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import platform
from .web_sources import AGENT

SERVICE, URL = "Groq", "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-120b"  # open weights, Apache-2.0
TALK = "openai/gpt-oss-20b"  # its faster sibling, with a free limit of its own, for answers that are spoken


def strict(form: dict) -> dict:
    """The same shape in the narrower schema that the service accepts. Lengths are checked by whoever asked."""
    out = {k: v for k, v in form.items() if k not in ("minItems", "maxItems", "minLength", "maxLength")}
    if "properties" in form:
        out |= {"properties": {k: strict(v) for k, v in form["properties"].items()}, "required": list(form["properties"]), "additionalProperties": False}
    if "items" in form:
        out["items"] = strict(form["items"])
    return out


class Online:
    def __init__(self, folder: Path | None = None):
        base = os.environ.get("LOCALAPPDATA")  # not Documents, which is often copied to a cloud drive
        self.file = (folder or (Path(base) / "StationhouseJarvis" if base else Path.home() / ".config" / "stationhouse-jarvis")) / "online.json"
        try:
            kept = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            kept = {}
        self.key, self.on = str(kept.get("key") or ""), kept.get("on") is True and bool(kept.get("key"))
        self.talk = kept.get("talk") is True

    @property
    def talking(self) -> bool:
        """Whether spoken questions go online too."""
        return self.on and self.talk

    def state(self) -> dict:
        """What the page may know. Never the key."""
        return {"on": self.on, "has_key": bool(self.key), "service": SERVICE, "model": MODEL.split("/")[-1], "talk": self.talking}

    def turn(self, on: bool, key: str = "", forget: bool = False, talk: bool | None = None) -> dict:
        """The person's own choice. A new key is tried before it is kept. Turning it off also ends the choice about talking."""
        key = "".join(str(key).split())
        if on and (key or not self.on):
            if not (key or self.key):
                raise platform.ModelProblem("Paste your key first.")
            old, self.key = self.key, key or self.key
            try:
                self.choose([{"role": "user", "content": "Say yes."}], {"type": "object", "properties": {"say": {"type": "string"}}}, 20)
            except (platform.ModelProblem, ValueError):
                self.key = old
                raise
        self.on = bool(on) and not forget
        self.talk = self.on and (self.talk if talk is None else talk is True)
        if forget:
            self.key = ""
            self.file.unlink(missing_ok=True)
            return self.state()
        self.file.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"on": self.on, "key": self.key, "talk": self.talk}, f)
        return self.state()

    def choose(self, messages: list, form: dict, limit: int = 80) -> dict:
        with self._ask(MODEL, messages, limit * 2 + 900, temperature=0, response_format={"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": strict(form)}}) as r:
            try:
                return json.loads(json.load(r)["choices"][0]["message"]["content"])
            except (OSError, KeyError, IndexError, TypeError) as e:
                raise _unreached(e) from None

    def reply(self, messages: list, limit: int):
        """An answer piece by piece. Only text is sent, never a picture."""
        plain = [{"role": m["role"], "content": m["content"] + ("\n(There is a picture on the screen that you can't see.)" if m.get("images") else "")} for m in messages]
        with self._ask(TALK, plain, limit + 600, stream=True) as r:
            try:
                for line in r:
                    if line.startswith(b"data:") and b"[DONE]" not in line and (some := json.loads(line[5:]).get("choices")):
                        yield some[0].get("delta", {}).get("content") or ""
            except (OSError, ValueError) as e:
                raise _unreached(e) from None

    def _ask(self, model: str, messages: list, most: int, **more):
        body = {"model": model, "messages": messages, "reasoning_effort": "low", "include_reasoning": False, "max_completion_tokens": most, **more}
        req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": AGENT, "Authorization": f"Bearer {self.key}"})
        for last in (False, True):
            try:
                return urllib.request.urlopen(req, timeout=60)
            except urllib.error.HTTPError as e:
                print(f"online model: error {e.code}", file=sys.stderr)  # never the request, which holds the key
                wait = _seconds(e.headers.get("retry-after"))
                if e.code == 429 and wait <= 25 and not last:
                    time.sleep(wait)
                    continue
                raise platform.ModelProblem(
                    f"{SERVICE} didn't accept your key. Check it on the research page." if e.code in (401, 403) else
                    f"The free limit of the online model is used up for now. Try again in about {max(round(wait / 60), 1)} minutes, or turn it off to use the model on this computer." if e.code == 429 else
                    f"The online model had a problem (error {e.code}). Try again in a moment.") from None
            except OSError as e:
                raise _unreached(e) from None
        raise AssertionError("unreachable")


def _unreached(e: Exception) -> platform.ModelProblem:
    print(f"online model: {type(e).__name__}", file=sys.stderr)
    return platform.ModelProblem("I couldn't reach the online model. Check your internet connection, or turn it off to use the model on this computer.")


def _seconds(text: str | None) -> float:
    try:
        return max(float(text or 60), 1)
    except ValueError:
        return 60


class Thinker:
    """Who thinks during a research session: the online model when the person turned it on, otherwise this computer."""

    def __init__(self, here, online: Online):
        self.here, self.online = here, online

    @property
    def strong(self) -> bool:
        return self.online.on

    @property
    def where(self) -> str:
        return SERVICE if self.online.on else ""

    def choose(self, messages: list, form: dict, limit: int = 80) -> dict:
        return (self.online if self.online.on else self.here).choose(messages, form, limit)

    def prime(self, messages: list) -> None:
        """Only the model on this computer gains from reading ahead."""
        if not self.online.on:
            self.here.prime(messages)
