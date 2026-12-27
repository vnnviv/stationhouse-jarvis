"""The online model, with a stand-in for the service."""
import io
import json
import urllib.error

import pytest

from stationhouse_jarvis import app, online, platform, research
from test_research import GOOD, OTHER, PAPER, QUESTION, Brain

FORM = {"type": "object", "properties": {"say": {"type": "array", "maxItems": 2, "items": {"type": "string", "maxLength": 9}}}}


@pytest.fixture
def service(monkeypatch):
    """Records what is sent. `answers` holds an error code, or the words to answer with."""
    sent, answers = [], []

    def urlopen(req, timeout=0):
        sent.append((dict(req.headers), json.loads(req.data)))
        got = answers.pop(0) if answers else {"say": ["yes"]}
        if isinstance(got, int):
            raise urllib.error.HTTPError(req.full_url, got, "", {"retry-after": "2" if got == 429 else ""}, None)
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": json.dumps(got)}}]}).encode())

    monkeypatch.setattr(online.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(online.time, "sleep", lambda s: None)
    return sent, answers


def test_it_is_off_until_a_key_works_and_never_shows_the_key(service, tmp_path):
    sent, answers = service
    o = online.Online(tmp_path)
    assert not o.on and not sent
    with pytest.raises(platform.ModelProblem, match="key first"):
        o.turn(True)
    answers.append(401)
    with pytest.raises(platform.ModelProblem, match="didn't accept"):
        o.turn(True, "wrong")
    assert not o.on and not o.key and not o.file.exists()
    out = o.turn(True, " my-secret\n")
    assert out["on"] and "my-secret" not in json.dumps(out) and sent[-1][0]["Authorization"] == "Bearer my-secret"
    assert online.Online(tmp_path).on
    assert not o.turn(False)["on"] and online.Online(tmp_path).key == "my-secret"
    assert not o.turn(False, forget=True)["has_key"] and not o.file.exists()


def test_the_shape_is_the_one_the_service_takes():
    assert online.strict(FORM) == {"type": "object", "properties": {"say": {"type": "array", "items": {"type": "string"}}}, "required": ["say"], "additionalProperties": False}


def test_a_short_wait_is_waited_out_and_a_long_one_is_said(service, tmp_path):
    _, answers = service
    o = online.Online(tmp_path)
    answers += [429, {"say": ["yes"]}]
    assert o.choose([], FORM) == {"say": ["yes"]}
    answers += [429, 429]
    with pytest.raises(platform.ModelProblem, match="free limit"):
        o.choose([], FORM)


def test_the_choice_decides_who_thinks(service, tmp_path):
    sent, _ = service
    o, here = online.Online(tmp_path), Brain(answer={"answer": []})
    t = online.Thinker(here, o)
    t.choose([], {"properties": {"answer": 1}})
    assert not sent and len(here.sent) == 1 and not t.where
    o.turn(True, "k")
    t.choose([], FORM)
    assert len(sent) == 2 and len(here.sent) == 1 and t.where == "Groq"


def test_only_research_goes_online(service, monkeypatch):
    sent, _ = service
    j = app.Jarvis("m", "http://127.0.0.1:9")
    j.online.on, j.online.key = True, "k"
    monkeypatch.setattr(j, "_chat", lambda *a, **k: iter(['{"here": 1}']))
    assert j.choose([], FORM) == {"here": 1} and list(j.reply([])) and list(j.ask("q", "p")) and not sent


def test_a_strong_model_judges_all_sentences_in_one_go(monkeypatch, tmp_path):
    class Strong(Brain):
        strong, where = True, "Groq"

        def choose(self, messages, form, limit=80):
            if "sentences" in form["properties"]:
                self.sent.append(messages)
                text = messages[1]["content"].split("<sentence number=")[1:]
                return {"sentences": [{"number": n, "helps": "answers", "fit": "supports"} for n, line in enumerate(text, 1) if "40 of 100" in line]}
            return super().choose(messages, form, limit)

    monkeypatch.setattr(research.web_sources, "look", lambda w: ([dict(PAPER), dict(OTHER)], []))
    s = research.Session(Strong(**GOOD), folder=tmp_path)
    s.shelf.pages = [("x", "About", "nothing", {})]
    s.start(QUESTION)
    out = s.look(True, wait=True)
    assert len(s.jarvis.sent) == 3 and ["40 of 100" in q["quote"] for q in out["quotes"]] == [True] and out["thinks"] == "Groq"


def test_talking_goes_online_only_as_a_second_choice(service, monkeypatch):
    sent, _ = service
    monkeypatch.setattr(online, "TALK", "small")
    j = app.Jarvis("m", "http://127.0.0.1:9")
    monkeypatch.setattr(j, "_chat", lambda *a, **k: iter(["here"]))
    j.online.turn(True, "k")
    assert not j.online.talking and list(j.reply([])) == ["here"] and len(sent) == 1
    assert j.online.turn(True, talk=True)["talk"] and online.Online().talking
    stream = b'data: {"choices": [{"delta": {"role": "assistant"}}]}\n\ndata: {"choices": [{"delta": {"content": "Hello"}}]}\ndata: {"choices": []}\ndata: [DONE]\n'
    monkeypatch.setattr(online.urllib.request, "urlopen", lambda req, timeout=0: sent.append(json.loads(req.data)) or io.BytesIO(stream))
    assert "".join(j.reply([{"role": "user", "content": "Look", "images": ["secret"]}])) == "Hello"
    assert sent[-1]["model"] == "small" and "secret" not in json.dumps(sent[-1]) and "picture on the screen" in sent[-1]["messages"][0]["content"]
    before = len(sent)
    j.prime([{"role": "user", "content": "x"}])
    assert len(sent) == before
    assert not j.online.turn(False)["talk"]
    monkeypatch.setattr(online.urllib.request, "urlopen", lambda req, timeout=0: io.BytesIO(b"{}"))
    j.online.on = True
    assert not j.online.talking  # turning it off forgot that choice
