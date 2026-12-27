"""Jarvis's own AI, with a small archive and a stand-in engine served from this computer."""
import hashlib
import io
import json
import os
import re
import sys
import tarfile
import threading
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from stationhouse_jarvis import app, brain, platform, voice

INSIDE = {"ollama.exe": b"engine" * 5000, "lib/ollama/a.dll": b"part" * 3000}


@pytest.fixture(autouse=True)
def own_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(voice, "FOLDER", tmp_path / "jarvis")
    monkeypatch.setattr(brain.time, "sleep", lambda s: None)


@pytest.fixture
def web():
    """A server that holds the archive, and that answers as an engine without a model until one is pulled."""
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("lib/ollama/cuda_v13/huge.dll", b"\1\2\3" * 10)
        for name, data in INSIDE.items():
            z.writestr(name, data)

    class H(BaseHTTPRequestHandler):
        def out(self, body, status=200):
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_HEAD(self):
            self.out(packed.getvalue())

        def do_GET(self):
            s = self.server
            if self.path == "/engine.zip":
                if m := re.match(r"bytes=(\d+)-(\d+)$", self.headers.get("Range", "")) if s.pieces else None:
                    return self.out(packed.getvalue()[int(m[1]):int(m[2]) + 1], 206)
                return self.out(packed.getvalue())
            self.out(json.dumps({"models": [{"name": n} for n in s.models]}).encode())

        def do_POST(self):
            s = self.server
            what = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            s.pulls.append(what["model"])
            lines = s.says.pop(0)
            if lines[-1].get("status") == "success":
                s.models.append(what["model"])
            self.out(b"".join(json.dumps(x).encode() + b"\n" for x in lines))

        def log_message(self, *a):
            pass

    s = ThreadingHTTPServer(("127.0.0.1", 0), H)
    s.pieces, s.models, s.pulls, s.says = True, [], [], []
    s.url = f"http://127.0.0.1:{s.server_port}"
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s
    s.shutdown()


@pytest.fixture
def archive(web, monkeypatch):
    monkeypatch.setattr(brain, "SOURCE", web.url + "/engine.zip")
    monkeypatch.setattr(brain, "FILES", {n: hashlib.sha256(d).hexdigest() for n, d in INSIDE.items()})


DONE = [{"status": "pulling manifest"}, {"status": "pulling", "total": 100, "completed": 40}, {"status": "pulling", "total": 2, "completed": 2}, {"status": "success"}]


def test_only_the_parts_it_needs_are_fetched(archive):
    seen = []
    brain.fetch(seen.append)
    assert {str(p.relative_to(brain.folder()).as_posix()): p.read_bytes() for p in brain.folder().rglob("*") if p.is_file()} == INSIDE
    assert seen[-1] == 1 and seen == sorted(seen)


def test_a_changed_file_never_becomes_the_engine(archive, monkeypatch):
    monkeypatch.setitem(brain.FILES, "lib/ollama/a.dll", "0" * 64)
    with pytest.raises(OSError, match="fingerprint"):
        brain.fetch()
    assert not brain.folder().exists() and not list(voice.FOLDER.rglob("a.dll"))


def test_a_file_that_was_cut_off_is_fetched_again(archive):
    part = brain.folder().with_suffix(".part")
    part.mkdir(parents=True)
    (part / "ollama.exe").write_bytes(b"half")
    brain.fetch()
    assert (brain.folder() / "ollama.exe").read_bytes() == INSIDE["ollama.exe"]


def test_a_server_that_sends_everything_is_refused(archive, web):
    web.pieces = False
    with pytest.raises((OSError, zipfile.BadZipFile)):
        brain.fetch()
    assert not brain.folder().exists()


@pytest.mark.skipif(sys.platform == "win32", reason="Windows needs permission to make links, and doesn't use this")
def test_the_mac_archive_is_read_only_as_far_as_it_is_needed(web, monkeypatch, tmp_path):
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz") as t:
        for name, data in {"ollama": b"engine", "libx.1.dylib": b"part", "evil": b"no", "mlx/huge": os.urandom(3_000_000)}.items():
            one = tarfile.TarInfo(name)
            one.size = len(data)
            t.addfile(one, io.BytesIO(data))
    read = []

    class Slow(io.BytesIO):
        def read(self, n=-1):
            read.append(n)
            return super().read(n)
    monkeypatch.setattr(brain, "SOURCE", "https://x/engine.tgz")
    monkeypatch.setattr(brain, "FILES", {"ollama": hashlib.sha256(b"engine").hexdigest(), "libx.1.dylib": hashlib.sha256(b"part").hexdigest()})
    monkeypatch.setattr(brain, "LINKS", {"libx.dylib": "libx.1.dylib"})
    monkeypatch.setattr(brain.urllib.request, "urlopen", lambda url, timeout: Slow(packed.getvalue()))
    brain.fetch()
    assert sorted(p.name for p in brain.folder().iterdir()) == ["libx.1.dylib", "libx.dylib", "ollama"] and (brain.folder() / "libx.dylib").read_bytes() == b"part"
    assert os.access(brain.folder() / "ollama", os.X_OK) and sum(read) < 200_000
    brain.shutil.rmtree(brain.folder())
    monkeypatch.setitem(brain.FILES, "ollama", "0" * 64)
    with pytest.raises(OSError, match="fingerprint"):
        brain.fetch()
    assert not brain.folder().exists()


@pytest.mark.parametrize("kind,program", [("files", "ollama.exe"), ("windows-arm64", "ollama.exe"), ("mac", "ollama")])
def test_every_list_is_complete_and_stays_in_its_folder(kind, program):
    names = brain._ENGINE[kind]
    assert program in names and any("llama-server" in n for n in names) and any("LICENSE" in n for n in names)
    assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in names.values()) and not any(n.startswith("/") or ".." in n or "\\" in n for n in names)
    assert all("/" not in a + b and (b in brain._ENGINE["mac"] or b in brain._ENGINE["mac-links"]) for a, b in brain._ENGINE["mac-links"].items())


def test_the_real_list_has_the_engine_and_nothing_for_other_graphics_cards():
    names = brain._ENGINE["files"]
    assert "ollama.exe" in names and any("vulkan" in n for n in names) and not any("cuda" in n for n in names)
    assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in names.values())
    assert not any(n.startswith("/") or ".." in n or "\\" in n for n in names)


def jarvis(url, monkeypatch, can=True):
    j = app.Jarvis("m:4b", url)
    monkeypatch.setattr(j.brain, "can", lambda: can)
    return j


def test_the_engine_and_the_model_are_fetched_and_used(archive, web, monkeypatch):
    j = jarvis(brain.USUAL, monkeypatch)
    web.says = [DONE]
    monkeypatch.setattr(brain, "program", lambda: None)
    monkeypatch.setattr(brain, "answers", lambda url: False)
    monkeypatch.setattr(j.brain, "has_model", lambda: "m:4b" in web.models)
    monkeypatch.setattr(brain, "start", lambda graphics: (brain.folder() / "ollama.exe").exists() and web.url)
    assert j.brain.get() and (j.ollama, j.own, web.pulls) == (web.url, True, ["m:4b"])
    assert j.brain.state() == {"doing": "", "percent": 40, "trouble": ""}  # a tiny file at the end doesn't move it


def test_an_interrupted_model_download_goes_on(web, monkeypatch):
    j = jarvis(web.url, monkeypatch)
    web.says = [[{"error": "connection reset"}], [{"status": "pulling", "total": 9, "completed": 1}], DONE]
    assert j.brain.get() and len(web.pulls) == 3 and j.brain.has_model()


def test_a_download_that_keeps_failing_says_so(web, monkeypatch):
    j = jarvis(web.url, monkeypatch)
    web.says = [[{"error": "connection reset"}]] * 3
    assert not j.brain.get() and "try again" in j.brain.trouble and not j.brain.doing


def test_an_old_ollama_is_named_as_the_reason(web, monkeypatch):
    j = jarvis(web.url, monkeypatch)
    web.says = [[{"error": "this model requires a newer version of Ollama"}]]
    assert not j.brain.get() and "Update it" in j.brain.trouble and len(web.pulls) == 1


def test_a_full_disk_is_noticed_before_anything_is_fetched(web, monkeypatch):
    j = jarvis(web.url, monkeypatch)
    monkeypatch.setattr(brain.shutil, "disk_usage", lambda p: type("D", (), {"free": 1e9})())
    assert not j.brain.get() and "room on your disk" in j.brain.trouble and not web.pulls


def test_a_server_that_someone_chose_is_left_alone():
    assert not app.Jarvis("m", "http://192.168.0.9:11434").brain.can()


def test_an_ollama_that_is_not_running_is_started(monkeypatch):
    j = app.Jarvis("m", brain.USUAL)
    monkeypatch.setattr(brain, "answers", lambda url: False)
    monkeypatch.setattr(brain, "program", lambda: "ollama")
    monkeypatch.setattr(brain, "start", lambda graphics: "http://own")
    assert j.brain.wake() and (j.ollama, j.own) == ("http://own", True)


def test_an_engine_that_windows_blocks_is_not_an_error(monkeypatch):
    def blocked(*a, **k):
        raise OSError("blocked by policy")
    monkeypatch.setattr(brain, "answers", lambda url: False)
    monkeypatch.setattr(brain, "program", lambda: "ollama")
    monkeypatch.setattr(brain.subprocess, "Popen", blocked)
    assert brain.start() is None


def test_without_a_model_the_answer_says_how_to_get_one(monkeypatch):
    j = jarvis("http://127.0.0.1:9", monkeypatch)
    with pytest.raises(platform.ModelProblem, match="set up your AI"):
        list(j._chat([{"role": "user", "content": "hi"}], 1))
    j.brain.doing, j.brain.part = "Getting the AI", .41
    with pytest.raises(platform.ModelProblem, match="41 percent"):
        list(j._chat([{"role": "user", "content": "hi"}], 1))


def test_the_page_can_start_it_and_other_websites_cannot(web, monkeypatch):
    j, asked = jarvis(web.url, monkeypatch), threading.Event()
    monkeypatch.setattr(j.brain, "get", asked.set)
    server = app.serve(j)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(urllib.request.Request(url + "/api/setup", b"{}"))
        assert not asked.is_set()
        with urllib.request.urlopen(urllib.request.Request(url + "/api/status", headers={"X-Jarvis": "1"})) as r:
            assert json.load(r)["setup"]["can"] is True
        urllib.request.urlopen(urllib.request.Request(url + "/api/setup", b"{}", {"X-Jarvis": "1"})).close()
        assert asked.wait(5)
    finally:
        server.shutdown()
