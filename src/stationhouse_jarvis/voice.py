"""How Jarvis sounds: warm, acted voices, spoken by an open model that runs on this computer.

Each voice in `voices/` was made up from a written description, so none of them copies a real person. Chatterbox Turbo
speaks in it. When it can't run here, or is too slow to keep up, the smaller Kokoro takes over, and after that the caller
uses a Windows voice. The models are downloaded once and checked against known fingerprints. Nothing Jarvis says is sent
anywhere.
"""
from __future__ import annotations

import hashlib
import os
import re
import sys
import threading
import time
import urllib.request
import wave
from pathlib import Path

ACTED = "https://huggingface.co/ResembleAI/chatterbox-turbo-ONNX/resolve/d21799bd0354adb85e348b8a0442a8405110a2cf/"
SMALL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
PARTS = {"kokoro-v1.0.fp16.onnx": "c1610a859f3bdea01107e73e50100685af38fff88f5cd8e5c56df109ec880204",
         "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"}
ACTED_PARTS = {"conditional_decoder_q4.onnx": "dccb7a6cea3472dc7f7d070eeb70ade18e6327fb4ec61a3d62cf211bfed90ea2",
               "conditional_decoder_q4.onnx_data": "b5c5317e0b79a1a19dd3d5e2b2091ea06b15716716ab801a54eaeb906c6971ec",
               "language_model_q4.onnx": "b39d03d3f8b943b9e60c6fce3fb41191dbc1df4589f913291db1e214eef669b1",
               "language_model_q4.onnx_data": "2c029dc0acf48752473d8c74c72b5ceaaad76b9886fe106eaf2022142d5b5d5e",
               "embed_tokens_q4.onnx": "fd6ba1d22902e8f539d3dd6d7c1c44b98ebb4c84ebbb5e47fcb826ddcf667561",
               "embed_tokens_q4.onnx_data": "f54a51e234b509b64c3a03bb79e1149fba7e2eba6c2d9c222f18883379e1f5d8",
               "tokenizer.json": "3f04e34bea22f9144d1a19151154095bc9ce0430bf421304f5797e716288a906"}
VOICES = {"Playful": "playful", "Cozy": "cozy", "Bubbly": "bubbly", "Little kid": "little-kid", "Sunny guy": "sunny-guy"}
DEFAULT = "Playful"
FOLDER = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache") / "stationhouse-jarvis"
RATE, START, STOP, HUSH = 24000, 6561, 6562, 4299
TOO_SLOW = 2.0  # seconds of work for each second of speech


def fetch(name: str) -> Path:
    acted = name in ACTED_PARTS
    path = FOLDER / "acted-voice" / name if acted else FOLDER / name
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (ACTED + ("" if name == "tokenizer.json" else "onnx/") if acted else SMALL) + name
    part, seen = path.with_suffix(path.suffix + ".part"), hashlib.sha256()
    with urllib.request.urlopen(source, timeout=60) as r, open(part, "wb") as f:
        while piece := r.read(1 << 20):
            seen.update(piece)
            f.write(piece)
    if seen.hexdigest() != {**PARTS, **ACTED_PARTS}[name]:
        part.unlink()
        raise OSError(f"{name} did not match its fingerprint, so it was deleted")
    part.replace(path)
    return path


def readable(text: str) -> str:
    """Spell out what a voice would stumble over."""
    text = re.sub(r"#(\d+)", r"number \1", text)
    text = re.sub(r"https?://\S+", "the link", text)
    return text.replace("%", " percent").replace("ConspiracyBench", "Conspiracy Bench").replace("DESIGN.md", "your design file")


def pieces(text: str, most: int = 220) -> list[str]:
    """Sentences, with short ones kept together and very long ones cut at a comma or a space. The model loses its way in long text."""
    out = [""]
    for part in re.split(r"(?<=[.!?…])\s+", " ".join(text.split())):
        while len(part) > most:
            cut = max(part.rfind(", ", 40, most) + 1, 0) or max(part.rfind(" ", 1, most), 0) or most
            out.append(part[:cut])
            part = part[cut:].lstrip()
        if len(out[-1]) + len(part) < most / 2:
            out[-1] = f"{out[-1]} {part}".strip()
        else:
            out.append(part)
    return [p if p[-1] in ".!?…," else p + "." for p in out if re.search(r"\w", p)]


def faster(sound, speed: float):
    """The same voice, slower or faster, without changing its pitch."""
    import av
    import numpy as np

    if abs(speed - 1) < 0.01:
        return sound
    graph = av.filter.Graph()
    source = graph.add_abuffer(sample_rate=RATE, format="flt", layout="mono", time_base="1/24000")
    graph.link_nodes(source, graph.add("atempo", f"{speed:.2f}"), graph.add("abuffersink")).configure()
    frame = av.AudioFrame.from_ndarray(np.ascontiguousarray(sound, np.float32)[None], format="flt", layout="mono")
    frame.sample_rate, frame.pts = RATE, 0
    graph.push(frame)
    graph.push(None)
    out = []
    while True:
        try:
            out.append(graph.pull().to_ndarray().reshape(-1))
        except (av.error.EOFError, av.error.BlockingIOError):
            return np.concatenate(out)


class Acted:
    """Chatterbox Turbo in its ONNX form, about 500 MB on disk and 1 GB in memory."""

    def __init__(self):
        import onnxruntime
        from tokenizers import Tokenizer

        files = {name: str(fetch(name)) for name in ACTED_PARTS}
        how = onnxruntime.SessionOptions()
        how.log_severity_level = 3
        self.embed, self.model, self.decoder = (onnxruntime.InferenceSession(files[f"{name}_q4.onnx"], how, providers=["CPUExecutionProvider"])
                                                for name in ("embed_tokens", "language_model", "conditional_decoder"))
        self.words = Tokenizer.from_file(files["tokenizer.json"])
        self.memory = {i.name: i.type for i in self.model.get_inputs() if "past_key_values" in i.name}
        self.known = {}

    def create(self, text: str, voice: str, speed: float = 1.0):
        import numpy as np

        gap = np.zeros(int(RATE * 0.18), np.float32)
        sound = [s for p in pieces(text) for s in (self._one(p, voice), gap)][:-1]
        return faster(np.concatenate(sound or [gap]), speed), RATE

    def _one(self, text: str, voice: str):
        import numpy as np

        if voice not in self.known:
            with np.load(Path(__file__).parent / "voices" / f"{voice}.npz") as f:
                self.known[voice] = f["cond"].astype(np.float32), f["tokens"].astype(np.int64), f["speaker"], f["features"].astype(np.float32)
        manner, before, speaker, features = self.known[voice]
        most = 40 + 3 * len(text)  # 25 to a second, about twice what the words need
        for seed in range(3):
            said = self._tokens(text, manner, most, np.random.default_rng(seed))
            if said[-1] == STOP:  # otherwise it was still going, which means it lost its way
                break
        tokens = np.concatenate((before, np.array([[t for t in said if t < START] + [HUSH] * 3], np.int64)), 1)
        return self.decoder.run(None, {"speech_tokens": tokens, "speaker_embeddings": speaker, "speaker_features": features})[0].reshape(-1)

    def _tokens(self, text: str, manner, most: int, dice) -> list[int]:
        import numpy as np

        now = np.concatenate((manner, self.embed.run(None, {"input_ids": np.array([self.words.encode(text).ids], np.int64)})[0]), 1)
        past = {k: np.zeros((1, 16, 0, 64), np.float16 if "16" in kind else np.float32) for k, kind in self.memory.items()}
        said, length = [], 0
        while len(said) < most:
            where = np.arange(length, length + now.shape[1], dtype=np.int64)[None]
            length += now.shape[1]
            scores, *kept = self.model.run(None, {"inputs_embeds": now, "attention_mask": np.ones((1, length), np.int64), "position_ids": where, **past})
            past = dict(zip(past, kept))
            score = scores[0, -1].astype(np.float64)
            used = list({START, *said})
            score[used] = np.where(score[used] < 0, score[used] * 1.2, score[used] / 1.2)
            best = np.argsort(-score)[:1000]
            chance = np.exp((score[best] - score[best[0]]) / 0.8)
            keep = np.searchsorted(np.cumsum(chance / chance.sum()), 0.95) + 1
            said.append(int(dice.choice(best[:keep], p=chance[:keep] / chance[:keep].sum())))
            if said[-1] == STOP:
                break
            now = self.embed.run(None, {"input_ids": np.array([[said[-1]]], np.int64)})[0]
        return said


class Small:
    """Kokoro, for computers where the acted voice can't keep up."""

    def __init__(self):
        from kokoro_onnx import Kokoro

        self.model = Kokoro(*(str(fetch(name)) for name in PARTS))

    def create(self, text: str, voice: str, speed: float = 1.0):
        return self.model.create(text, voice="am_michael" if voice == "sunny-guy" else "af_heart", speed=speed, lang="en-us")


class Voice:
    def __init__(self):
        self._model, self._lock, self._late = None, threading.Lock(), 0

    def load(self) -> None:
        with self._lock:
            self._load()

    def _load(self) -> None:
        if self._model is None:
            try:
                self._model = Acted()
            except Exception as e:  # too little memory, no download: the small one may still work
                self._smaller(f"{type(e).__name__}: {e}")

    def _smaller(self, why: str) -> None:
        print(f"the acted voice isn't available, so the small one speaks: {why}", file=sys.stderr)
        self._model = None  # give the memory back first
        self._model = Small()

    def save(self, text: str, path: str, voice: str = DEFAULT, speed: float = 1.0) -> None:
        """Write `text` as a sound file."""
        import numpy as np

        text, name = readable(text), VOICES.get(voice, VOICES[DEFAULT])
        with self._lock:
            self._load()
            began = time.monotonic()
            try:
                sound, rate = self._model.create(text, name, speed)
            except Exception as e:
                if isinstance(self._model, Small):
                    raise
                self._smaller(f"{type(e).__name__}: {e}")
                sound, rate = self._model.create(text, name, speed)
            if isinstance(self._model, Acted):
                self._late = self._late + 1 if time.monotonic() - began > TOO_SLOW * len(sound) / rate + 1 else 0
                if self._late == 3:  # not one busy moment: this computer can't keep up
                    try:
                        self._smaller("it is too slow on this computer")
                    except Exception:  # keep the slow one, it still works
                        self._late = 0
        with wave.open(path, "wb") as w:
            w.setparams((1, 2, rate, 0, "NONE", ""))
            w.writeframes((sound / max(float(np.abs(sound).max()), 0.01) * 0.85 * 32767).astype("<i2").tobytes())
