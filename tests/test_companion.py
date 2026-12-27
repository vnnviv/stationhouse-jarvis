"""Jarvis on the screen, with stand-ins for the microphone, the screen, the voice and the model."""
import re
import threading
import wave
from pathlib import Path

import pytest

from stationhouse_jarvis import companion, desktop

LINES = [["Marin Neuron Atlas", .1, .1, .2, .02], ["Start my own", .7, .5, .1, .03], ["OK", .5, .9, .02, .02]]


def feed(phrases, levels):
    return [p for p in (phrases.add(b"x", v) for v in levels) if p]


def test_speech_is_cut_at_a_pause_and_keeps_its_first_sound():
    out = feed(companion.Phrases(), [.001] * 20 + [.1] * 20 + [.001] * 30)
    assert len(out) == 1 and len(out[0]) == 20 + companion.Phrases.QUIET + companion.Phrases.PREROLL - companion.Phrases.START


def test_a_click_and_a_steady_hum_are_not_speech():
    assert feed(companion.Phrases(), [.001] * 20 + [.2, .2] + [.001] * 40) == []
    assert feed(companion.Phrases(), [.001] * 20 + [.05] * 1500) == []


def test_sentences_arrive_before_the_answer_ends():
    seen = []

    def pieces():
        for p in ("One is", " 3.5 long. Two", " is next! And", " three"):
            seen.append(p)
            yield p
    it = companion.sentences(pieces())
    assert next(it) == "One is 3.5 long." and len(seen) == 2
    assert list(it) == ["Two is next!", "And three"]


@pytest.mark.parametrize("sentence,said,x", [
    ("[2] This starts your copy.", "This starts your copy.", .7),
    ("Press [2] here.", "Press here.", .7),
    ("Press **Start my own** first.", "Press Start my own first.", .7),
    ("[99] Nothing there.", "Nothing there.", None),
    ("That is OK.", "That is OK.", None),
])
def test_aim_points_at_the_right_line(sentence, said, x):
    words, box = companion.aim(sentence, LINES)
    assert words == said and (box and box["x"]) == x


class Desk:
    """What the screen was told to show, and what was said."""

    def __init__(self):
        self.shown, self.asked, self.played = [], [], []
        desk = self

        class Helper:
            process = type("P", (), {"pid": 1})

            def __init__(self, script):
                pass

            def send(self, **m):
                desk.shown.append(m)

            def ask(self, **m):
                desk.asked.append(m["do"])
                if m["do"] == "read":
                    return {"lines": [*LINES, ["word " * 30, 0, 0, 1, 1]] if desk.much else LINES}
                if m["do"] == "speak":
                    with wave.open(m["to"], "wb") as w:
                        w.setparams((1, 2, 16000, 0, "NONE", ""))
                        w.writeframes(b"\0" * 320)
                else:
                    Path(m["to"]).write_bytes(b"jpg")
                return {"ok": True}
        self.Helper, self.much = Helper, True

    def click_through(self, pid):
        return 6

    def photograph(self, path):
        Path(path).write_bytes(b"bmp")

    def play(self, path, seconds, stop):
        self.played.append(seconds)


class Model:
    def __init__(self, answer):
        self.answer, self.sent = answer, []

    def reply(self, messages):
        self.sent.append(messages)
        yield from self.answer


def jarvis(*answer):
    desk, model = Desk(), Model(answer)
    return companion.Companion(model, "http://guide", desk), desk, model


def test_a_question_is_answered_aloud_with_a_circle_on_the_screen():
    c, desk, model = jarvis("[2] This starts your", " own copy. Try it now.")
    c.hear("where do I start?")
    talk = [m for m in desk.shown if m.get("state") == "talking"]
    assert [m["reply"] for m in talk] == ["This starts your own copy.", "Try it now."]
    assert talk[0]["mark"]["x"] == .7 and talk[1]["unmark"] and len(desk.played) == 2
    assert "2: Start my own" in model.sent[0][-1]["content"] and "images" not in model.sent[0][-1]
    assert not list(Path(c.folder.name).glob("*.bmp"))
    c.hear("and then?")
    assert [m["role"] for m in model.sent[1]] == ["system", "user", "assistant", "user"]


def test_a_picture_goes_along_when_there_are_few_words():
    c, desk, model = jarvis("ok.")
    desk.much = False
    c.hear("what is this chart?")
    assert model.sent[0][-1]["images"] and not list(Path(c.folder.name).glob("*.jpg"))


def test_talk_meant_for_someone_else_is_ignored():
    c, desk, _ = jarvis("SK", "IP")
    c.hear("hey mom what's for dinner")
    assert not desk.played and not c.history


@pytest.mark.parametrize("text", ["", "Thank you.", "Hmm.", "Jarvis, stop.", "never mind"])
def test_noise_and_stop_do_not_reach_the_model(text):
    c, desk, model = jarvis("no.")
    c.hear(text)
    assert not model.sent


def test_pause_closes_the_microphone_and_the_key_opens_it():
    c, _, model = jarvis("no.")
    c.hear("Jarvis, stop listening.")
    assert c.paused and c.mic_stop.is_set() and not model.sent
    c.toggle()
    assert not c.paused


def test_the_key_cuts_off_an_answer_first():
    c, *_ = jarvis()
    c.busy.set()
    c.toggle()
    assert c.stop.is_set() and not c.paused


def test_app_names():
    assert desktop.app_name("C:#Program Files#Zoom#bin#Zoom.exe") == "Zoom"
    assert desktop.app_name("MSTeams_8wekyb3d8bbwe") == "MSTeams"
    assert desktop.app_name("C:#x#pythonw.exe") == "Python"


def test_scripts_never_send_or_click():
    text = " ".join((Path(desktop.__file__).parent / "windows" / f).read_text() for f in ("overlay.ps1", "worker.ps1"))
    assert not re.search(r"SendKeys|mouse_event|Invoke-WebRequest|WebClient|https://", text)
