"""The voice, with a stand-in for the speech models."""
import wave

import pytest

np = pytest.importorskip("numpy")

from stationhouse_jarvis import voice  # noqa: E402


class Model:
    def __init__(self, fail=False):
        self.fail, self.asked = fail, []

    def create(self, text, name, speed=1.0):
        self.asked.append((text, name, speed))
        if self.fail:
            raise MemoryError
        return np.ones(2400, np.float32), 24000


@pytest.fixture
def models(monkeypatch):
    class Acted(Model):
        pass

    class Small(Model):
        pass
    monkeypatch.setattr(voice, "Acted", Acted)
    monkeypatch.setattr(voice, "Small", Small)
    return Acted, Small


def test_every_voice_comes_with_jarvis():
    for name in voice.VOICES.values():
        with np.load(voice.Path(voice.__file__).parent / "voices" / f"{name}.npz") as f:
            assert f["cond"].shape == (1, 151, 1024) and f["features"].shape == (1, 500, 80) and f["speaker"].shape == (1, 192)


@pytest.mark.parametrize("chosen, speaks", [("Playful", "playful"), ("Sunny guy", "sunny-guy"), ("Heart", "playful")])
def test_playful_is_the_voice_unless_someone_picks_another(models, tmp_path, chosen, speaks):
    v = voice.Voice()
    v.save("See #12.", str(tmp_path / "a.wav"), chosen)
    v.save("Hi.", str(tmp_path / "b.wav"))
    assert v._model.asked == [("See number 12.", speaks, 1.0), ("Hi.", "playful", 1.0)]
    with wave.open(str(tmp_path / "a.wav")) as w:
        assert w.getframerate() == 24000 and w.getnframes() == 2400


def test_the_small_voice_steps_in_when_the_acted_one_fails(models, monkeypatch, tmp_path):
    acted, small = models
    v = voice.Voice()
    v.load()
    v._model.fail = True
    v.save("Hi.", str(tmp_path / "a.wav"))
    assert isinstance(v._model, small)

    def no(self):
        raise OSError("no internet")
    monkeypatch.setattr(acted, "__init__", no)
    v = voice.Voice()
    v.save("Hi.", str(tmp_path / "a.wav"))
    assert isinstance(v._model, small)


def test_the_small_voice_steps_in_only_when_every_sentence_is_late(models, monkeypatch, tmp_path):
    clock = [0.0]
    monkeypatch.setattr(voice.time, "monotonic", lambda: clock[0])
    took = iter([9, 9, 0, 9, 9, 9])
    real = models[0].create

    def slow(self, *a):
        clock[0] += next(took)
        return real(self, *a)
    monkeypatch.setattr(models[0], "create", slow)
    v, kinds = voice.Voice(), []
    for _ in range(6):
        v.save("Hi.", str(tmp_path / "a.wav"))
        kinds.append(type(v._model).__name__)
    assert kinds == ["Acted"] * 5 + ["Small"]


def test_text_is_cut_where_a_person_would_breathe():
    assert voice.pieces("Okay. Let's look at it") == ["Okay. Let's look at it."]
    assert voice.pieces("…") == voice.pieces("  ") == []
    long = "This sentence keeps going, " * 30
    got = voice.pieces(long + "x" * 500)
    assert all(len(p) <= 222 for p in got) and "".join(got).replace(" ", "").replace(".", "") == (long + "x" * 500).replace(" ", "")


def test_a_voice_that_loses_its_way_is_stopped_and_tried_again():
    v = voice.Acted.__new__(voice.Acted)
    v.known, tries, seen = {}, [], []

    def tokens(text, manner, most, dice):
        tries.append(most)
        return [5] * most if len(tries) < 3 else [5, 6, voice.STOP]
    v._tokens = tokens
    v.decoder = type("D", (), {"run": lambda self, _, given: (seen.append(given["speech_tokens"][0]), [np.zeros((1, 10))])[1]})()
    v.create("Hi there.", "playful")
    assert len(tries) == 3 and max(tries) < 100 and list(seen[0][-5:]) == [5, 6] + [voice.HUSH] * 3
