"""Asking in another language: looked up and checked in English, and shown in the person's own language too."""
import copy

import pytest

from stationhouse_jarvis import research
from test_research import GOOD, QUESTION, session  # noqa: F401

ASKED = "¿Cambiar una neurona cambia lo que dice un modelo?"


@pytest.fixture
def abroad(session):  # noqa: F811
    ask, session.sent = session.jarvis.choose, []

    def choose(messages, form, limit=80):
        if "english" in form["properties"]:
            return {"language": "Spanish", "code": "es", "english": QUESTION}
        if "texts" in form["properties"]:
            texts = messages[-1]["content"].removeprefix("<text>").removesuffix("</text>").split("</text>\n<text>")
            session.sent += texts
            return {"texts": ["ES " + t.replace("40 of 100", session.swap) for t in texts]}
        return ask(messages, form, limit)
    session.jarvis.choose, session.swap = choose, "40 de 100"
    return session


def test_the_search_and_the_checks_are_in_english_and_the_answer_is_in_both(abroad):
    s = abroad
    out = s.start(ASKED)
    assert (out["question"], out["language"], out["code"]) == (ASKED, "Spanish", "es") and out["english"] == QUESTION and out["asks"][0]["shown"].startswith("ES ")
    assert "neurona" not in " ".join(out["searches"])
    out = s.look(True, wait=True)
    assert out["step"] == "ready" and out["quotes"] and not out["doing"]
    assert out["result"]["translated"]["answer"] == ["ES " + out["result"]["answer"][0]["text"]]
    assert all(q["translated"].startswith("ES ") and not q["quote"].startswith("ES") for q in out["quotes"])
    assert ASKED in s.text() and "translated by Jarvis" in s.text()


def test_a_translation_that_changes_a_number_is_not_shown(abroad):
    abroad.swap = "60 de 100"
    abroad.start(ASKED)
    out = abroad.look(True, wait=True)
    assert [q["translated"] for q in out["quotes"] if "40 of 100" in q["quote"]] == [""]


def test_nothing_they_say_in_another_language_is_left_out(abroad):
    abroad.start(ASKED)
    abroad.look(True, wait=True)
    abroad.jarvis.say["keep"] = {"keep": [1, 2, 3]}
    said = "Creo que la neurona cambia el tono. Tal vez no cambia nada importante. Probaría con otras neuronas también. Usaría muchas preguntas distintas. No me fío de un solo modelo."
    assert " ".join(n["text"] for n in abroad.think(said)["notes"]) == said


def test_a_model_that_is_off_leaves_the_question_as_it_is(session):  # noqa: F811
    session.jarvis.choose = lambda *a, **k: (_ for _ in ()).throw(OSError("off"))
    out = session.start(ASKED)
    assert out["step"] == "asking" and out["language"] == "" and session.english == ASKED


@pytest.mark.parametrize("text,yes", [(ASKED, True), ("Machen Bilder das Lernen leichter?", True), ("聊天机器人会说人们想听的话吗?", True), ("هل يكذب الذكاء الاصطناعي؟", True),
                                      (QUESTION, False), ("Do chatbots lie to people?", False), ("Can an AI tell when it is being tested?", False), ("Why do models hallucinate", False)])
def test_what_may_be_another_language(text, yes):
    assert research.foreign(text) == yes


def test_an_english_question_costs_no_extra_request(session):  # noqa: F811
    session.start(QUESTION)
    assert len(session.jarvis.sent) == 1
