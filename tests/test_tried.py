"""Whether someone already did what the person has in mind."""
import pytest

from stationhouse_jarvis import companion, web_sources
from test_companion import home, jarvis, said  # noqa: F401
from test_research import OTHER, PAPER, WHEEL, session, studying, talk  # noqa: F401


@pytest.fixture
def checking(studying, monkeypatch):  # noqa: F811
    c, desk, s = studying
    ask, c.how = s.jarvis.choose, "same"

    def choose(messages, form, limit=80):
        if "search" in form["properties"]:
            return {"search": "single neuron steering"}
        if "how" in form["properties"]:
            return {"does": "x", "how": c.how if "40 of 100" in messages[-1]["content"] else "other"}
        return ask(messages, form, limit)
    s.jarvis.choose = choose
    c.asked = []
    monkeypatch.setattr(web_sources, "any_papers", lambda w: c.asked.append(w) or [dict(PAPER), dict(OTHER), dict(WHEEL)])
    s.write(["I would steer one neuron in a language model and count the conspiracies"])
    return c, desk, s


def test_the_closest_earlier_work_is_shown_with_its_own_words(checking):
    c, desk, s = checking
    quotes = s.quotes
    c.hear("Has anyone tried this before?")
    (row,) = s.tried["rows"]
    assert row["title"] == PAPER["title"] and row["quote"] in PAPER["text"] and c.asked[-1] == "single neuron steering"
    assert PAPER["title"] in " ".join(said(desk)) and "yours" in said(desk)[-1] and len(s.notes) == 1 and s.quotes == quotes
    s.save()
    assert "## Earlier work like my idea" in open(s.saved, encoding="utf-8").read()


def test_finding_nothing_is_not_called_new(checking):
    c, desk, s = checking
    c.how = "other"
    c.hear("Is my idea new?")
    assert "doesn't prove it's new" in said(desk)[-1]


def test_stationhouse_only_stays_that_way(checking):
    c, desk, s = checking
    s.web = False
    c.hear("Has this been done before?")
    assert not c.asked and "not on the web" in said(desk)[-1]


def test_an_idea_can_be_named_and_none_is_asked_for(checking):
    c, desk, s = checking
    c.hear("Has anyone tested rude prompts on small models?")
    assert s.tried["idea"] == "rude prompts on small models"
    s.write([])
    c.hear("Has anyone done this?")
    assert "Tell me your idea first" in said(desk)[-1]


@pytest.mark.parametrize("text,yes", [("Did somebody already test this", True), ("Has it been studied", True), ("check whether anyone has tried it", True), ("They tried this with only 12 prompts", False), ("Has the model been trained on it?", False)])
def test_which_words_mean_it(text, yes):
    assert bool(companion._TRIED.match(text)) == yes
