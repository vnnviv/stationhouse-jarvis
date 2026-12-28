"""Run inside the cloud computer, not by pytest: Jarvis starts as it does there, serves its page, and its own model answers."""
import json
import subprocess
import sys
import time
import urllib.request

URL = "http://127.0.0.1:8737"


def call(path: str, body: dict | None = None) -> str:
    req = urllib.request.Request(URL + path, json.dumps(body).encode() if body else None, {"X-Jarvis": "1", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read().decode()


jarvis = subprocess.Popen([sys.executable, "-m", "stationhouse_jarvis.app", "--guide-only"])
try:
    for left in reversed(range(60)):
        try:
            assert "<html" in call("/").lower()
            break
        except OSError:
            if not left:
                raise
            time.sleep(1)
    print(call("/api/status"))
    begun = time.monotonic()
    got = json.loads(call("/api/session", {"do": "start", "question": "Do longer prompts make language models more accurate?"}))
    print(f"{time.monotonic() - begun:.0f} seconds:", [a["ask"] for a in got["asks"]], got["searches"])
    assert len(got["asks"]) > 1 and got["searches"], "the model didn't answer"
finally:
    jarvis.terminate()
