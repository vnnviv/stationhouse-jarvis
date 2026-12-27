"""Finding papers when one of the sites doesn't work, with stand-ins for the sites."""
import io
import urllib.error
import urllib.request

import pytest

from stationhouse_jarvis import web_sources as web

ATOM = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
<entry><id>http://arxiv.org/abs/2310.13548v4</id><published>2023-10-20T00:00:00Z</published><title>Towards Understanding\n  Sycophancy</title><summary>We find that assistants agree too much.</summary></entry>
<entry><id>http://arxiv.org/abs/cs/0112017v1</id><published>2001-12-01T00:00:00Z</published><title>Old</title><summary>This paper has been withdrawn by the author.</summary></entry>
<entry><id>http://arxiv.org/api/errors#x</id><title>Error</title><summary>bad query</summary></entry></feed>"""
EMPTY = '<feed xmlns="http://www.w3.org/2005/Atom"></feed>'


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(web.time, "sleep", lambda s: None)


def busy(*a, **k):
    raise web.WebError("Its free searches for today are used up.")


def test_arxiv_answers_become_papers(monkeypatch):
    monkeypatch.setattr(web, "fetch", lambda url: ("application/atom+xml", ATOM))
    first, old = web.arxiv("sycophancy")
    assert first["url"] == "https://arxiv.org/abs/2310.13548" and first["title"] == "Towards Understanding Sycophancy" and first["date"] == "2023" and not first["retracted"]
    assert old["url"].endswith("/cs/0112017") and old["retracted"]


def test_arxiv_tries_any_of_the_words_when_no_paper_has_them_all(monkeypatch):
    asked = []
    monkeypatch.setattr(web, "fetch", lambda url: asked.append(url) or ("application/atom+xml", ATOM if "+OR+" in url else EMPTY))
    assert web.arxiv("sycophancy in chatbots") and len(asked) == 2 and "+AND+" in asked[0]


def test_arxiv_steps_in_when_the_daily_limit_is_used_up_and_it_is_said(monkeypatch):
    monkeypatch.setattr(web, "papers", busy)
    monkeypatch.setattr(web, "arxiv", lambda w, since="": [{"where": "Paper", "title": "T", "url": "https://arxiv.org/abs/1", "text": "x"}])
    monkeypatch.setattr(web, "wikipedia", lambda w: [])
    monkeypatch.setattr(web, "websites", lambda w: [])
    found, trouble = web.look("x")
    assert [f["title"] for f in found] == ["T"] and trouble == ["OpenAlex: Its free searches for today are used up. These papers come from arXiv only."]


def test_both_failing_is_said(monkeypatch):
    monkeypatch.setattr(web, "papers", busy)
    monkeypatch.setattr(web, "arxiv", busy)
    with pytest.raises(web.WebError, match="either"):
        web.any_papers("x")


def test_a_used_up_day_is_not_called_busy(monkeypatch):
    monkeypatch.setattr(web, "_public", lambda url: url)

    class Opener:
        def __init__(self, body):
            self.body = body

        def open(self, req, timeout):
            raise urllib.error.HTTPError(req.full_url, 429, "no", {}, io.BytesIO(self.body))
    for body, words in ((b'{"reason": "daily_budget"}', "midnight"), (b"slow down", "minute")):
        monkeypatch.setattr(urllib.request, "build_opener", lambda *a, body=body: Opener(body))
        with pytest.raises(web.WebError, match=words):
            web.fetch("https://api.openalex.org/works")


def test_a_free_key_is_sent_only_to_openalex(monkeypatch):
    sent = []
    monkeypatch.setattr(web, "fetch", lambda url, headers=None: sent.append(headers) or ("application/json", '{"results": []}'))
    monkeypatch.setenv("OPENALEX_KEY", "k")
    web.papers("x")
    assert sent == [{"Authorization": "Bearer k"}]
    monkeypatch.setattr(web, "_public", lambda url: url)
    req = urllib.request.Request("https://api.openalex.org/works", headers={"Authorization": "Bearer k", "User-Agent": "a"})
    for to, kept in (("https://example.org/x", False), ("https://api.openalex.org/y", True)):
        assert web._Redirects().redirect_request(req, None, 302, "", {}, to).has_header("Authorization") == kept
