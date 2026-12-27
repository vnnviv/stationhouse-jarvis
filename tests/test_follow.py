"""Following a paper to the ones that cite it and the ones it cites."""
import json

import pytest

from stationhouse_jarvis import companion, web_sources
from test_companion import home, jarvis, said  # noqa: F401
from test_research import PAPER, session, studying, talk  # noqa: F401

LATER = {"where": "Paper", "title": "A larger neuron study", "url": "https://arxiv.org/abs/9", "date": "2027", "about": "cited 4 times", "retracted": False, "id": "W9",
         "text": "Steering one neuron in 12 language models did not change what they say about conspiracies in 90 of 100 replies."}
WORK = {"id": "https://openalex.org/W9", "display_name": "Later", "publication_year": 2027, "abstract_inverted_index": {"We": [0], "agree.": [1]}, "primary_location": {"landing_page_url": "https://e.org/9"}}


def test_the_right_papers_are_asked_for(monkeypatch):
    asked = []

    def get(url, headers=None):
        asked.append(web_sources.urllib.parse.unquote_plus(url))
        return "application/json", json.dumps({"id": "https://openalex.org/W5", "referenced_works": ["https://openalex.org/W1", "https://openalex.org/W2"]} if "/works/" in url else {"results": [WORK]})
    monkeypatch.setattr(web_sources, "fetch", get)
    (p,) = web_sources.related({"url": "https://arxiv.org/abs/2310.13548v2"}, True)
    assert p["id"] == "W9" and "/works/doi:10.48550/arxiv.2310.13548?" in asked[0] and "filter=cites:W5&" in asked[1]
    web_sources.related({"id": "W5"}, False)
    assert "/works/W5?" in asked[2] and "filter=openalex:W1|W2&" in asked[3]
    with pytest.raises(web_sources.WebError):
        web_sources.related({"url": "https://example.org/blog"}, True)


def test_a_later_paper_adds_its_own_words_and_keeps_the_rest(studying, monkeypatch):  # noqa: F811
    c, desk, s = studying
    before, source = list(s.quotes), []
    monkeypatch.setattr(web_sources, "related", lambda src, later: source.append((src["title"], later)) or [dict(LATER), dict(PAPER, retracted=False)])
    s.jarvis.say["helps"] = [("90 of 100", {"helps": "answers", "fit": "against"})]
    c.hear("Did anyone follow up on this?")
    assert source == [(s.sources[before[0]["source"]]["title"], True)] or source == [(PAPER["title"], True)]
    assert s.quotes[:len(before)] == before and s.quotes[-1]["quote"] == LATER["text"] and len(s.quotes) == len(before) + 1
    assert "cites" in s.sources[s.quotes[-1]["source"]]["about"] and not s.notes
    assert f"quote {len(s.quotes)}" in said(desk)[-1]
    c.hear("yes")
    assert any("90 of 100" in w for w in said(desk)[-3:])


def test_nothing_useful_is_said_plainly_and_a_failure_keeps_the_evidence(studying, monkeypatch):  # noqa: F811
    c, desk, s = studying
    before = list(s.quotes)
    monkeypatch.setattr(web_sources, "related", lambda src, later: [])
    c.hear("Which later papers cite this")
    assert "no papers that cite it" in said(desk)[-1]
    monkeypatch.setattr(web_sources, "related", lambda src, later: (_ for _ in ()).throw(web_sources.WebError("That site didn't answer.")))
    c.hear("What does it build on?")
    assert "That site didn't answer." in said(desk)[-1] and s.quotes == before and s.step == "ready"


@pytest.mark.parametrize("text,way", [("Who cites this?", "later"), ("Has this been repeated?", "later"), ("Find newer papers", "later"), ("What came after this paper", "later"),
                                      ("What is this based on?", "before"), ("Show me earlier work", "before"), ("What does this paper cite?", "before"),
                                      ("I think later papers would disagree", ""), ("What did they find?", ""), ("Newer work might be better", "")])
def test_which_words_mean_following_a_paper(text, way):
    m = companion._FOLLOW.match(text)
    assert (next(k for k, v in m.groupdict().items() if v) if m else "") == way
