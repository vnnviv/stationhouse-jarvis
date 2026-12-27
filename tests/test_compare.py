"""Two sources side by side, in their own words."""
import pytest

from stationhouse_jarvis import companion
from test_companion import home, jarvis, said  # noqa: F401
from test_research import session, studying, talk  # noqa: F401


@pytest.fixture
def picking(studying):  # noqa: F811
    c, desk, s = studying
    ask = s.jarvis.choose
    c.facts = []

    def choose(messages, form, limit=80):
        if "tested" in form["properties"]:
            c.facts.append(messages[-1]["content"])
            return {"tested": 1, "found": 2, "limit": 99} if len(c.facts) == 1 else {"tested": 2, "found": 1, "limit": 2}
        return ask(messages, form, limit)
    s.jarvis.choose = choose
    return c, desk, s


def test_every_part_is_the_sources_own_sentence_or_nothing(picking):
    c, desk, s = picking
    c.hear("Compare the two papers")
    texts = [s.sources[n]["text"] for n in s.compared["sources"]]
    assert len(s.compared["rows"]) == 3 and len(set(s.compared["sources"])) == 2
    for row in s.compared["rows"]:
        assert all(q in text for q, text in zip(row["quotes"], texts))
    assert s.compared["rows"][2]["quotes"][0] == ""  # a number that isn't there says nothing
    assert "Neither one names its limits" in " ".join(said(desk)) and "which one would you trust" in said(desk)[-1] and not s.notes
    s.save()
    assert "## Two sources side by side, word for word" in open(s.saved, encoding="utf-8").read()


def test_quotes_from_one_source_are_not_compared(picking):
    c, desk, s = picking
    s.quotes = [s.quotes[0], dict(s.quotes[0])]
    c.hear("Compare quotes one and two")
    assert "same source" in said(desk)[-1] and s.compared is None


def test_a_model_that_is_off_keeps_the_quotes(picking):
    c, desk, s = picking
    s.jarvis.choose = lambda *a, **k: (_ for _ in ()).throw(OSError("off"))
    before = s.quotes
    c.hear("How do they differ?")
    assert "still here" in said(desk)[-1] and s.quotes == before and s.step == "ready"


@pytest.mark.parametrize("text,yes", [("Can you compare them", True), ("Put them side by side", True), ("What's the difference between the two", True), ("Compare quotes 1 and 3", True),
                                      ("I would compare it with random neurons", False), ("They differ because one used more prompts", False)])
def test_which_words_mean_comparing(text, yes):
    assert bool(companion._COMPARE.match(text)) == yes
