"""Jarvis's voice: Kokoro, an open speech model that runs on this computer.

The model is downloaded once, about 205 MB, and checked against a known fingerprint before it is used. Nothing Jarvis
says is sent anywhere. If the model can't run, the caller uses a Windows voice.
"""
from __future__ import annotations

import hashlib
import os
import re
import threading
import urllib.request
import wave
from pathlib import Path

SOURCE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
PARTS = {"kokoro-v1.0.fp16.onnx": "c1610a859f3bdea01107e73e50100685af38fff88f5cd8e5c56df109ec880204",
         "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"}
VOICES = {"Heart": "af_heart", "Bella": "af_bella", "Emma": "bf_emma", "Michael": "am_michael"}
FOLDER = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache") / "stationhouse-jarvis"


def fetch(name: str) -> Path:
    path = FOLDER / name
    if path.exists():
        return path
    FOLDER.mkdir(parents=True, exist_ok=True)
    part, seen = path.with_suffix(".part"), hashlib.sha256()
    with urllib.request.urlopen(SOURCE + name, timeout=60) as r, open(part, "wb") as f:
        while piece := r.read(1 << 20):
            seen.update(piece)
            f.write(piece)
    if seen.hexdigest() != PARTS[name]:
        part.unlink()
        raise OSError(f"{name} did not match its fingerprint, so it was deleted")
    part.replace(path)
    return path


def readable(text: str) -> str:
    """Spell out what a voice would stumble over."""
    text = re.sub(r"#(\d+)", r"number \1", text)
    text = re.sub(r"https?://\S+", "the link", text)
    return text.replace("%", " percent").replace("ConspiracyBench", "Conspiracy Bench").replace("DESIGN.md", "your design file")


class Voice:
    def __init__(self):
        self._model, self._lock = None, threading.Lock()

    def load(self) -> None:
        with self._lock:
            if self._model is None:
                from kokoro_onnx import Kokoro

                self._model = Kokoro(*(str(fetch(name)) for name in PARTS))

    def save(self, text: str, path: str, voice: str = "Heart", speed: float = 1.0) -> None:
        """Write `text` as a sound file."""
        import numpy as np

        self.load()
        name = VOICES.get(voice, VOICES["Heart"])
        with self._lock:
            sound, rate = self._model.create(readable(text), voice=name, speed=speed, lang="en-gb" if name[0] == "b" else "en-us")
        with wave.open(path, "wb") as w:
            w.setparams((1, 2, rate, 0, "NONE", ""))
            w.writeframes((sound / max(float(np.abs(sound).max()), 0.01) * 0.85 * 32767).astype("<i2").tobytes())
