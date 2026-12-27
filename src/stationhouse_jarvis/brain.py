"""Jarvis's own AI: an engine that runs the language model, and the model itself, both on this computer.

Nothing is downloaded until the person says yes, on a card or with a button. The engine is Ollama. One that is already on the
computer is used first. Otherwise Jarvis fetches the parts it needs, about 38 of 1,800 MB on Windows and 63 of 200 MB on a Mac, from Ollama's own release, and checks
each file against a known fingerprint before it can run. The engine then fetches the model, and checks it too.
"""
from __future__ import annotations

import atexit
import hashlib
import io
import json
import os
import platform as computer
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from importlib.resources import files
from pathlib import Path

from . import platform, voice

USUAL = "http://127.0.0.1:11434"  # where someone's own Ollama answers
PORT = 11435  # where the one that Jarvis starts answers
_ENGINE = json.loads(files(__package__).joinpath("engine.json").read_text(encoding="utf-8"))
MAC = sys.platform == "darwin"
_ARM = sys.platform == "win32" and computer.machine().upper() == "ARM64"  # Windows laptops with a Snapdragon chip
SOURCE = f"https://github.com/ollama/ollama/releases/download/v{_ENGINE['version']}/" + ("ollama-darwin.tgz" if MAC else "ollama-windows-arm64.zip" if _ARM else "ollama-windows-amd64.zip")
FILES: dict[str, str] = _ENGINE["mac" if MAC else "windows-arm64" if _ARM else "files"]  # name in the download: SHA-256
LINKS: dict[str, str] = _ENGINE["mac-links"] if MAC else {}  # other names for some of them
SPACE = 5  # GB on the disk for the engine and the model, with some to spare
TRIES = 3  # an interrupted download goes on where it stopped


def folder() -> Path:
    return voice.FOLDER / f"engine-{_ENGINE['version']}"


def program() -> str | None:
    """The engine on this computer: the person's own Ollama, or the one that Jarvis fetched."""
    for path in (shutil.which("ollama"), os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe"), "/Applications/Ollama.app/Contents/Resources/ollama", folder() / ("ollama" if MAC else "ollama.exe")):
        if path and os.path.exists(path):
            return str(path)
    return None


class _Far(io.RawIOBase):
    """A file on the web that is read in pieces, so that a few files can be taken out of a large archive."""

    def __init__(self, url: str):
        self.url, self.at = url, 0
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60) as r:
            self.size = int(r.headers["Content-Length"])

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.at

    def seek(self, to: int, start: int = 0) -> int:
        self.at = {0: 0, 1: self.at, 2: self.size}[start] + to
        return self.at

    def readinto(self, room) -> int:
        end = min(self.at + len(room), self.size)
        if self.at >= end:
            return 0
        with urllib.request.urlopen(urllib.request.Request(self.url, headers={"Range": f"bytes={self.at}-{end - 1}"}), timeout=60) as r:
            if r.status != 206:  # it would send all of it
                raise OSError("the download can't be read in pieces")
            piece = r.read(len(room))
        room[:len(piece)] = piece
        self.at += len(piece)
        return len(piece)


def fetch(tell=lambda part: None) -> None:
    """Get the engine. Its folder gets its final name only when every file in it has been checked."""
    if folder().exists():
        return
    part = folder().with_suffix(".part")
    if SOURCE.endswith(".tgz"):
        _unpack(part, tell)
        part.replace(folder())
        return
    with zipfile.ZipFile(io.BufferedReader(_Far(SOURCE), 4 << 20)) as z:
        done, total = 0, sum(z.getinfo(name).compress_size for name in FILES)
        for name, known in FILES.items():
            path = part / name
            if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != known:
                _keep(path, z.read(name), known)
            done += z.getinfo(name).compress_size
            tell(done / total)
    part.replace(folder())


def _keep(path: Path, data: bytes, known: str) -> None:
    if hashlib.sha256(data).hexdigest() != known:
        raise OSError(f"{path.name} did not match its fingerprint, so it was not saved")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _unpack(part: Path, tell) -> None:
    """The Mac archive has to be read from its start, so stop as soon as everything that is needed has come. The large parts at its end aren't."""
    left = dict(FILES)
    with urllib.request.urlopen(SOURCE, timeout=60) as r:
        with tarfile.open(fileobj=r, mode="r|gz") as t:
            for one in t:
                name = one.name.removeprefix("./")
                if not one.isfile() or name not in left:
                    continue
                _keep(part / name, t.extractfile(one).read(), left.pop(name))
                (part / name).chmod(0o755)
                tell(1 - len(left) / len(FILES))
                if not left:
                    break
    if left:
        raise OSError("the download has parts missing")
    for name, to in LINKS.items():  # from Jarvis's own list, never from the archive
        (part / name).unlink(missing_ok=True)
        (part / name).symlink_to(to)


def answers(url: str) -> bool:
    try:
        with urllib.request.urlopen(url + "/api/version", timeout=1):
            return True
    except OSError:
        return False


def start(graphics: bool = False, port: int = PORT) -> str | None:
    """Start an engine that belongs to Jarvis and closes with it. The person's own Ollama and their Windows settings stay as they are.

    With `graphics` it may use a laptop's built-in graphics chip, which Ollama leaves off by default.
    """
    url = f"http://127.0.0.1:{port}"
    if answers(url):
        return url
    if not (path := program()):
        return None
    # One answer at a time, and no copies of earlier prompts. Those copies grew by about 0.2 GB with every new kind of question, up to 8 GB.
    env = {**os.environ, "OLLAMA_HOST": f"127.0.0.1:{port}", "OLLAMA_NUM_PARALLEL": "1", "OLLAMA_MAX_LOADED_MODELS": "1",
           "LLAMA_ARG_CACHE_RAM": "0", "LLAMA_ARG_CTX_CHECKPOINTS": "4", **({"OLLAMA_IGPU_ENABLE": "1"} if graphics else {})}
    try:
        server = subprocess.Popen([path, "serve"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as e:  # Windows can refuse to run a program
        print(f"the engine didn't start: {e}", file=sys.stderr)
        return None
    if sys.platform == "win32":  # the model runs in a child process, so end that as well
        atexit.register(lambda: subprocess.run(["taskkill", "/PID", str(server.pid), "/T", "/F"], capture_output=True,
                                               creationflags=subprocess.CREATE_NO_WINDOW))
    else:
        atexit.register(server.terminate)
    for _ in range(180):  # a busy laptop took 40 seconds
        if answers(url):
            return url
        if server.poll() is not None:
            break
        time.sleep(0.5)
    return None


class Brain:
    """Whether Jarvis can think yet, and getting what it needs for that."""

    def __init__(self, jarvis):
        self.jarvis = jarvis
        self.doing, self.part, self.trouble = "", 0.0, ""
        self._one = threading.Lock()

    def has_model(self) -> bool | None:
        """None when no engine answers."""
        try:
            with urllib.request.urlopen(self.jarvis.ollama + "/api/tags", timeout=2) as r:
                return self.jarvis.model in [m.get("name") for m in json.load(r).get("models", [])]
        except (OSError, ValueError):
            return None

    def can(self) -> bool:
        """Whether Jarvis can get what is missing. A server that someone chose themselves is left alone."""
        if self.jarvis.ollama not in (USUAL, f"http://127.0.0.1:{PORT}"):
            return False
        return bool(program()) or answers(self.jarvis.ollama) or MAC or (sys.platform == "win32" and computer.machine().upper() in ("AMD64", "ARM64"))

    def state(self) -> dict:
        return {"doing": self.doing, "percent": int(self.part * 100), "trouble": self.trouble}

    def wake(self) -> bool:
        """Start an engine that is on this computer already, if none is running."""
        if self.jarvis.ollama != USUAL or answers(USUAL) or not program():
            return False
        if url := start(self.jarvis.graphics):
            self.jarvis.ollama, self.jarvis.own = url, True
        return bool(url)

    def get(self) -> bool:
        """Get whatever is missing. Call this only after the person agreed to the download."""
        if not self._one.acquire(blocking=False):
            return False
        try:
            self.trouble, self.part, self.doing = "", 0.0, "Getting ready"
            self._get()
            return True
        except (OSError, ValueError, KeyError, zipfile.BadZipFile, tarfile.TarError, EOFError, zlib.error, platform.StationhouseError) as e:
            print(f"getting the AI failed: {type(e).__name__}: {e}", file=sys.stderr)
            self.trouble = str(e) if isinstance(e, platform.StationhouseError) else "The download stopped. Check your internet connection, then try again. It goes on where it stopped."
            return False
        finally:
            self.doing = ""
            self._one.release()

    def _tell(self, part: float) -> None:
        self.part = part

    def _get(self) -> None:
        if not self.can():
            raise platform.ModelProblem("I can't set up the engine on this kind of computer. Install Ollama from ollama.com, then start me again.")
        if self.has_model():
            return
        voice.FOLDER.mkdir(parents=True, exist_ok=True)
        if min(shutil.disk_usage(p).free for p in (voice.FOLDER, Path.home())) < SPACE * 1e9:
            raise platform.ModelProblem(f"There isn't enough room on your disk. I need about {SPACE} GB free.")
        if not answers(self.jarvis.ollama):
            if not program():
                self.doing = "Getting the engine"
                self._again(lambda: fetch(self._tell))
            self.doing, self.part = "Starting the engine", 0.0
            if not (url := start(self.jarvis.graphics)):
                raise platform.ModelProblem("The engine for my AI didn't start. Your computer may have blocked it, or the computer may be very busy.")
            self.jarvis.ollama, self.jarvis.own = url, True
        if not self.has_model():
            self.doing, self.part = "Getting the AI", 0.0
            self._again(self._pull)

    @staticmethod
    def _again(step) -> None:
        for left in reversed(range(TRIES)):
            try:
                return step()
            except (OSError, zipfile.BadZipFile, tarfile.TarError, EOFError, zlib.error) as e:
                if not left or isinstance(e, urllib.error.HTTPError) and e.code < 500:
                    raise
                print(f"trying again: {e}", file=sys.stderr)
                time.sleep(2)

    def _pull(self) -> None:
        req = urllib.request.Request(self.jarvis.ollama + "/api/pull", json.dumps({"model": self.jarvis.model}).encode(), {"Content-Type": "application/json"})
        largest = 0  # the model comes with a few tiny files, whose progress says nothing
        with urllib.request.urlopen(req, timeout=300) as r:
            for line in r:
                news = json.loads(line)
                if error := news.get("error"):
                    if "newer version" in error:
                        raise platform.ModelProblem("Your Ollama is too old for my AI. Update it from ollama.com, then try again.")
                    raise OSError(error)
                if (total := news.get("total") or 0) >= largest and total:
                    largest = total
                    self._tell((news.get("completed") or 0) / total)
                if news.get("status") == "success":
                    return
        raise OSError("the model stopped arriving")
