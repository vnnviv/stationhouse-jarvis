"""A research session, with stand-ins for the model, Stationhouse and the web."""
import copy
import csv
import datetime
import io
import json
import re
import threading
import time

import pytest

from stationhouse_jarvis import app, companion, library, platform, research, web_sources
from test_app import call
from test_companion import HOME, home, jarvis, rows, said  # noqa: F401

QUESTION = "Does steering one neuron change what a language model says about conspiracies?"
PAPER = {"where": "Paper", "title": "Steering single neurons in language models", "url": "https://arxiv.org/abs/1", "date": "2026", "about": "may not be peer reviewed",
         "text": "We steer one neuron in a language model. The model says conspiracies are true in 40 of 100 replies. Random neurons change 2 of 100 replies."}
OTHER = {"where": "Website", "title": "A failed neuron replication", "url": "https://example.org/a", "date": "", "about": "example.org",
         "text": "Steering one neuron did not change what the language model says about conspiracies. We tried 12 prompts only."}
WHEEL = {"where": "Wikipedia", "title": "Steering wheel", "url": "https://en.wikipedia.org/wiki/Steering_wheel", "date": "2026", "about": "", "text": "A steering wheel is a type of steering control in vehicles."}


class Brain:
    """Answers each kind of request from the shape it asks for."""

    def __init__(self, **say):
        self.sent, self.say = [], say

    def choose(self, messages, form, limit=80):
        self.sent.append(messages)
        for kind in ("questions", "helps", "answer", "keep", "question"):
            if kind in form["properties"]:
                got = self.say.get(kind, {"keep": []}) if kind == "keep" else self.say[kind]
                if isinstance(got, Exception):
                    raise got
                if kind == "helps":  # a judgement for the sentence that holds these words
                    line = messages[-1]["content"].split("<sentence>")[1]
                    return next((j for words, j in got if words in line), {"helps": "other", "fit": "background"})
                return got if isinstance(got, dict) else {kind: got}


GOOD = dict(questions={"questions": ["Which kind of model do you mean?"], "searches": ["steering neuron conspiracies language model"]},
            helps=[("40 of 100", {"helps": "answers", "fit": "supports"}), ("did not change", {"helps": "answers", "fit": "against"})],
            answer={"answer": [{"text": "One neuron can change what a model says.", "from": [1, 2]}], "agree": "", "disagree": "One neuron did change what the model says in one test, and did not change it in the other.", "unsure": "Few prompts.", "missing": "Larger models."},
            question={"question": "What would change your mind?"})


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(web_sources, "look", lambda words: ([dict(PAPER), dict(OTHER), dict(WHEEL)], ["Web search: That site is busy."]))
    s = research.Session(Brain(**copy.deepcopy(GOOD)), folder=tmp_path / "Research")
    s.shelf.pages = [("x", "About", "nothing here", {})]
    return s


def test_it_asks_before_it_looks_and_sends_nothing_out(session, monkeypatch):
    monkeypatch.setattr(web_sources, "look", lambda w: pytest.fail("searched without a yes"))
    out = session.start(QUESTION)
    assert out["step"] == "asking" and [a["ask"] for a in out["asks"]] == ["Which kind of model do you mean?", research.EXPECT]
    assert session.look(False, wait=True)["step"] == "ready" and not session.sources


def test_quotes_are_the_sources_own_words_with_a_link(session):
    session.start(QUESTION)
    session.reply(1, "Yes, I think it does")
    out = session.look(True, wait=True)
    assert [s["title"] for s in out["sources"]] == [OTHER["title"], PAPER["title"]] or [s["title"] for s in out["sources"]] == [PAPER["title"], OTHER["title"]]
    for q in out["quotes"]:
        assert q["quote"] in PAPER["text"] + OTHER["text"] and q["link"].startswith(out["sources"][q["source"]]["url"] + "#:~:text=")
    assert {q["fit"] for q in out["quotes"]} == {"supports", "against"} and out["trouble"] == ["Web search: That site is busy."]
    session.jarvis.say["answer"]["disagree"] = ""
    assert "seems to go against it" in session.look(True, wait=True)["result"]["disagree"]  # a difference is never dropped
    assert "Yes, I think it does" in next(m for m in session.jarvis.sent if "<sentence>" in m[1]["content"])[1]["content"]


def test_what_every_check_starts_with_is_read_ahead_once(session):
    """Each check has to go on exactly from what was read, or reading ahead saves nothing."""
    read = []
    session.jarvis.prime = read.append
    session.start(QUESTION)
    session.reply(0, "Small ones")
    session.reply(1, "Yes, I think it does")
    session.look(True, wait=True)
    checks = [m for m in session.jarvis.sent if "<sentence>" in m[-1]["content"]]
    assert len(read) == 1 and len(checks) > 1
    (rules, start), = read
    assert all(m[0] == rules and m[1]["content"].startswith(start["content"] + "<sentence>") for m in checks) and "Small ones" in start["content"]


def test_a_number_that_is_not_in_the_quote_is_not_an_answer():
    quotes = [{"source": 0, "quote": "It changed 40 of 100 replies."}, {"source": 1, "quote": "It changed nothing in replies."}]
    raw = {"answer": [{"text": "It changed 40 of 100 replies.", "from": [1]}, {"text": "It changed 90% of replies.", "from": [1]}, {"text": "Models are smart.", "from": [2]}, {"text": "No source.", "from": []}],
           "agree": "Both a.", "disagree": "One changed 40 replies and the other changed nothing in replies.", "unsure": "u", "missing": "m"}
    out = research.checked(raw, quotes)
    assert [a["text"] for a in out["answer"]] == ["It changed 40 of 100 replies."] and out["loose"] == ["It changed 90% of replies.", "Models are smart."]
    assert out["disagree"] and not out["alone"]
    one = research.checked(raw, quotes[:1])
    assert one["alone"] and not one["agree"] and not one["disagree"]  # one source can't agree with itself


def test_without_an_idea_no_quote_is_said_to_support_it(session):
    session.start(QUESTION)
    assert {q["fit"] for q in session.look(True, wait=True)["quotes"]} == {"answers"}


def test_nothing_found_is_said_and_not_filled_in(session, monkeypatch):
    monkeypatch.setattr(web_sources, "look", lambda w: ([dict(WHEEL)], []))
    session.start(QUESTION)
    out = session.look(True, wait=True)
    assert out["step"] == "ready" and not out["quotes"] and not out["result"]["answer"]
    assert not any("<sentence>" in m[1]["content"] or "<evidence>" in m[1]["content"] for m in session.jarvis.sent)  # it was asked back and shown the title, and nothing was made of it


def test_a_retracted_paper_is_never_evidence():
    assert research.shortlist(QUESTION, [{**PAPER, "retracted": True}]) == ([], [])


def test_the_model_being_off_still_leaves_the_sources(session):
    session.jarvis.say.update(questions=OSError(), helps=OSError())
    out = session.start(QUESTION)
    assert out["asks"][0]["ask"] == research.EXPECT and out["searches"] == ["steering neuron language model conspiracies"]
    out = session.look(True, wait=True)
    assert out["sources"] and "isn't answering" in out["error"]


SAID = ("so um what I am saying is that maybe the random neurons should be the same size. Those two groups are not a fair test. "
        "I had toast this morning. It was good toast with jam. And then I would try two layers.")


def test_notes_are_cut_from_their_words_and_never_reworded():
    assert research.shorten(Brain(keep=[]), "Um, I think random neurons matter.") == ["I think random neurons matter."]
    every = research.parts(SAID)
    assert every[0] == "Maybe the random neurons should be the same size." and "fair test" in every[1]
    assert research.shorten(Brain(keep=[3, 5, 4]), SAID) == every and len(every) == 5  # the parts with a doubt or a "not" stay
    assert research.shorten(Brain(keep=[1, 2, 5]), SAID) == [every[0], every[1], every[4]]
    assert research.shorten(Brain(keep=[5]), SAID) == every and research.shorten(Brain(keep=OSError()), SAID) == every


def test_searches_start_with_the_words_of_the_question(session):
    assert research.main_words("Does steering a single neuron change what a language model says?") == "steering neuron language model"
    assert session.start("Why?!")["searches"]


def test_an_invented_reason_or_order_is_not_shown_as_an_answer():
    quotes = [{"source": 0, "quote": "We still need a matching control on non-conspiracy data, because a model trained on cooking posts also reached 51%."}]
    raw = {"answer": [{"text": "They need a matching control on non-conspiracy data to ensure it doesn't overfit.", "from": [1]}, {"text": "You should compare your model with non-conspiracy data.", "from": [1]},
                      {"text": "A control is needed because a model trained on cooking posts also reached 51%.", "from": [1]}]}
    out = research.checked(raw, quotes)
    assert [a["text"] for a in out["answer"]] == ["They need a matching control on non-conspiracy data.", raw["answer"][2]["text"]] and not out["loose"]


def test_related_lines_without_an_answer_are_not_summed_up(session):
    session.jarvis.say["helps"] = [("40 of 100", {"helps": "partly", "fit": "supports"})]
    session.start(QUESTION)
    out = session.look(True, wait=True)
    assert [q["fit"] for q in out["quotes"]] == ["background"] and out["result"]["near"] and not out["result"]["answer"] and not any("<evidence>" in m[1]["content"] for m in session.jarvis.sent)


def test_a_name_that_no_source_uses_is_said_and_never_answered(session):
    session.jarvis.say["questions"] = {"questions": ["Which?"], "searches": ["steering neuron language model"]}
    session.start("Does steering one neuron in a language model raise the purple elephant score?")
    out = session.look(True, wait=True)
    assert out["result"]["near"] and out["result"]["unseen"] == "purple elephant score" and not out["result"]["answer"] and not any(q["direct"] for q in out["quotes"])
    assert "purple elephant score" in session.text()
    assert research.unseen("Do longer prompts make models more accurate?", [{"title": "Long prompts", "text": "They improve the accuracy of a model."}]) == ""


def test_the_limits_in_a_quote_are_not_dropped():
    quotes = [{"source": 0, "quote": "Steering one neuron of a small model can impose a topic, yet replications show that many published recipes are fragile."},
              {"source": 1, "quote": "This suggests that a stance can be steered without finetuning."}]
    out = research.checked({"answer": [{"text": "Steering one neuron can impose a topic.", "from": [1]}, {"text": "A stance is steered without finetuning.", "from": [2]}]}, quotes)
    assert "yet replications show" in out["but"][0]["text"] and "suggests" in out["but"][1]["text"]
    assert not research.checked({"answer": [{"text": "One neuron can impose a topic, but replications show many published recipes are fragile.", "from": [1]}]}, quotes)["but"]


def test_a_summary_that_says_it_found_nothing_is_not_an_answer():
    quotes = [{"source": 0, "quote": "About 90% of neuron sides have one main job."}, {"source": 1, "quote": "We need a matching control on other data."}]
    out = research.checked({"answer": [{"text": "The evidence does not mention this metric.", "from": [1]}]}, quotes)
    assert out["near"] and not out["answer"] and not out["loose"]
    out = research.checked({"answer": [{"text": "We need a matching control on other data.", "from": [2]}, {"text": "Measure neuron sides with one main job.", "from": [1]}], "agree": "Both need more data."}, quotes)
    assert out["answer"][0]["text"].startswith("The authors need") and len(out["answer"]) == 1 and not out["agree"]


def test_a_warning_in_the_next_sentence_comes_along(session, monkeypatch):
    text = "Steering one neuron raised what the language model says about conspiracies in 40 of 100 replies. These numbers are provisional, because a cooking model did the same."
    monkeypatch.setattr(web_sources, "look", lambda w: ([{**PAPER, "text": text}], []))
    session.start(QUESTION)
    session.jarvis.say["answer"]["answer"] = [{"text": "Steering one neuron raised what the model says about conspiracies.", "from": [1]}]
    assert "provisional" in session.look(True, wait=True)["result"]["but"][0]["text"]


def test_ums_take_their_commas_with_them():
    assert research.parts("I think maybe they agree because, you know, people click on nice answers") == ["I think maybe they agree because people click on nice answers"]


def test_a_further_question_never_suggests_a_design(session):
    session.start(QUESTION)
    session.jarvis.say["question"] = {"question": "Would comparing it with random neurons help?"}
    assert session.push_further("I would compare it with random neurons") in research.NEXT


def test_low_memory_is_said_before_the_model_is_loaded(session, monkeypatch):
    j = app.Jarvis("m", "http://127.0.0.1:9")
    monkeypatch.setattr(app, "memory_left", lambda: 1.5)
    with pytest.raises(platform.LowMemory, match="1.5 GB"):
        j.choose([], {})
    session.start(QUESTION)
    session.jarvis.say["helps"] = platform.LowMemory("Close something big.")
    assert session.look(True, wait=True)["error"].startswith("Close something big. There is no summary")


def test_reading_lists_are_not_evidence():
    shelf = library.Library()
    shelf.add("Marin", "About", "## Reading list\n\nToy models: why one neuron can carry many features.\n\n## Phase 1\n\nWe test whether one neuron can carry many features.")
    assert [s["title"] for s in shelf.look("can one neuron carry many features")] == ["Marin: Phase 1"]


def test_shared_links_step_in_when_the_search_engine_is_busy(monkeypatch):
    monkeypatch.setattr(web_sources, "marginalia", lambda w: (_ for _ in ()).throw(web_sources.WebError("busy")))
    data = {"hits": [{"title": "A blog", "url": "https://example.org/b", "created_at": "2026-01-02"}, {"title": "Ask HN", "url": None}, {"title": "p", "url": "https://e.org/a.pdf"}]}
    monkeypatch.setattr(web_sources, "fetch", lambda *a, **k: ("application/json", json.dumps(data)))
    assert [r["url"] for r in web_sources.websites("x")] == ["https://example.org/b"]


def test_nothing_is_written_until_they_save_and_no_file_is_replaced(session):
    session.start(QUESTION)
    session.reply(1, "Yes\n# Not a heading")
    session.look(True, wait=True)
    session.think("Um, I would test random neurons too.")
    session.write([*[n["text"] for n in session.notes], "And [another] layer."])
    assert not session.folder.exists() and session.unsaved
    one, two = session.save()["saved"], session.save()["saved"]
    assert one != two and not session.unsaved
    text = open(one, encoding="utf-8").read()
    mine, theirs, model = text.index("## My thoughts, in my words"), text.index("## What sources say"), text.index("## What Jarvis suggested, not my words")
    assert mine < text.index("I would test random neurons too.") < theirs < text.index("](https://arxiv.org/abs/1)") < model < text.index("Larger models.")
    assert text.count("\n# ") == 0


def test_an_old_search_cannot_overwrite_a_new_question(session, monkeypatch):
    go = threading.Event()
    monkeypatch.setattr(web_sources, "look", lambda w: (go.wait(5), ([dict(PAPER)], []))[1])
    session.start(QUESTION)
    session.look(True)
    session.start("What is a baseline in an experiment?")
    go.set()
    time.sleep(0.2)
    assert session.step == "asking" and not session.sources and not session.quotes


def test_a_page_they_add_is_used_first(session, monkeypatch):
    session.start(QUESTION)
    session.look(False, wait=True)
    monkeypatch.setattr(web_sources, "page", lambda url: {**OTHER, "url": url})
    session.jarvis.say["helps"] = [("", {"helps": "partly"})]
    out = session.add_page("https://example.org/a", wait=True)
    assert out["sources"][0]["about"] == "you added this" and out["quotes"]


# ---- the web

def test_only_public_https_pages_are_read(monkeypatch):
    for url in ("http://example.org/", "file:///etc/passwd", "https://127.0.0.1/", "https://localhost/", "https://[::1]/", "https://192.168.1.1/", "https://user:x@example.org/", "https://example.org:8080/"):
        with pytest.raises(web_sources.WebError):
            web_sources._public(url)


def test_papers_are_read_from_their_word_lists(monkeypatch):
    data = {"results": [{"display_name": "T", "publication_year": 2026, "is_retracted": False, "cited_by_count": 3, "abstract_inverted_index": {"found": [1], "We": [0], "it.": [2]},
                         "primary_location": {"landing_page_url": "https://arxiv.org/abs/2", "is_published": False}}, {"display_name": "No abstract"}]}
    monkeypatch.setattr(web_sources, "fetch", lambda *a, **k: ("application/json", json.dumps(data)))
    (p,) = web_sources.papers("x")
    assert p["text"] == "We found it." and p["url"] == "https://arxiv.org/abs/2" and "may not be peer reviewed" in p["about"]


def test_a_page_keeps_its_words_and_loses_its_menus(monkeypatch):
    body = "<title>A page</title><nav>Home and About and Contact and More things</nav><p>" + "One neuron was steered in this test. " * 9 + "</p><script>var x = 'one two three four five six seven'</script>"
    monkeypatch.setattr(web_sources, "fetch", lambda url: ("text/html", body))
    p = web_sources.page("https://example.org/x")
    assert p["title"] == "A page" and "neuron" in p["text"] and "var x" not in p["text"] and "Contact" not in p["text"]


def test_one_site_failing_does_not_lose_the_others(monkeypatch):
    monkeypatch.setattr(web_sources, "papers", lambda w, since="": [dict(PAPER)])
    monkeypatch.setattr(web_sources, "wikipedia", lambda w: 1 / 0)
    monkeypatch.setattr(web_sources, "websites", lambda w: (_ for _ in ()).throw(web_sources.WebError("busy")))
    found, trouble = web_sources.look("x")
    assert len(found) == 1 and len(trouble) == 2


def test_a_quote_link_points_at_the_sentence():
    assert research.link("https://a.org/x", "One two-three four, five six.") == "https://a.org/x#:~:text=One%20two%2Dthree%20four%2C%20five%20six."
    assert research.link("https://a.org/x#part", "One two three four five.") == "https://a.org/x#part"


def test_stationhouse_findings_link_to_their_own_page(monkeypatch):
    monkeypatch.setattr(platform, "about", lambda p: "# Research question\n\nWhich neurons make the model say conspiracies are true?")
    monkeypatch.setattr(platform, "latest_update", lambda p: {"update": None})
    monkeypatch.setattr(platform, "research", lambda p, n: {"items": [{"finding": "One neuron raised conspiracy talk.", "url": "https://stationhouse.ai/marin/r/1", "date": "2026-12-20", "project": "Marin"}]})
    shelf = library.Library()
    shelf.read("marin", "Marin Atlas")
    got = shelf.look("which neuron causes conspiracy talk")
    assert got[0]["url"] == "https://stationhouse.ai/marin/r/1" and got[1]["url"] == "https://stationhouse.ai/marin"


# ---- the page's server

def test_the_page_can_run_a_session(monkeypatch, tmp_path):
    j = app.Jarvis("m", "http://127.0.0.1:9")
    j.research = research.Session(Brain(**GOOD), folder=tmp_path)
    server = app.serve(j)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/api/session"
    post = lambda **w: call(url, json.dumps(w).encode())  # noqa: E731
    assert json.loads(call(url)[1])["step"] == "empty"
    assert json.loads(post(do="start", question=QUESTION)[1])["step"] == "asking"
    assert post(do="reply", number=9, said="x")[0] == 400 and post(do="nothing")[0] == 400 and post(do="start", question="")[0] == 400
    assert post(do="page", url="http://x")[0] == 502
    assert call(url, b"{}", **{"X-Jarvis": ""})[0] == 403
    server.shutdown()


# ---- by voice

@pytest.fixture
def talk(session, home):  # noqa: F811
    c, desk, model = jarvis("An ordinary answer.")
    c.session, c.library = session, session.shelf
    return c, desk, home, session


def test_a_whole_session_by_voice(talk):
    c, desk, opened, s = talk
    c.hear("I have a research question")
    assert "What's your question" in said(desk)[-1]
    c.hear(QUESTION)
    assert not opened and "Which kind of model" in said(desk)[-1]
    c.hear("I don't know")
    assert said(desk)[-1] == research.EXPECT
    c.hear("I think it does because the neuron is about evil")
    assert "public web" in said(desk)[-1] and "steering neuron" in said(desk)[-1] and s.step == "asking"
    c.hear("Yes")
    assert s.step == "ready" and s.web and "One neuron can change" in " ".join(said(desk)) and "Now it's your turn" in said(desk)[-1]
    assert any("You don't need to do anything yet" in w for w in said(desk))
    c.hear("Um, I would compare it with random neurons")
    assert [n["text"] for n in s.notes] == ["I would compare it with random neurons"] and said(desk)[-1] == "What would change your mind?"
    c.hear("show me quote one")
    assert "#:~:text=" in opened[-1]
    c.hear("what does steering mean?")
    assert len(s.notes) == 1 and "ordinary answer" in said(desk)[-1]
    c.hear("finish the research")
    assert "Shall I save" in said(desk)[-1] and not s.folder.exists()
    c.hear("yes")
    assert len(list(s.folder.glob("*.md"))) == 1 and not c.researching
    c.hear("I like bananas on toast in the morning")
    assert len(s.notes) == 1


def test_saying_no_saves_nothing_and_only_stationhouse_is_respected(talk, monkeypatch):
    c, desk, _, s = talk
    monkeypatch.setattr(web_sources, "look", lambda w: pytest.fail("used the web"))
    c.hear("research whether steering one neuron changes what a model says")
    assert s.question == "whether steering one neuron changes what a model says"
    c.hear("skip")
    c.hear("skip")
    c.hear("Stationhouse only")
    assert s.step == "ready" and s.web is False
    c.hear("I'm done")
    c.hear("no")
    assert not s.folder.exists() and not c.researching and "nothing is saved" in said(desk)[-1]


def test_closing_warns_once_about_unsaved_words(talk):
    c, desk, _, s = talk
    s.start(QUESTION)
    s.reply(0, "a small one")
    c.hear("goodbye Jarvis")
    assert "aren't saved" in said(desk)[-1]
    with pytest.raises(SystemExit):
        c.hear("goodbye Jarvis")


@pytest.mark.parametrize("text", ["What is research?", "Explain this research to me", "Can you suggest a research project for me?", "Open the research guide", "Where is the research tab?"])
def test_ordinary_talk_does_not_start_a_session(talk, text):
    c, _, _, s = talk
    c._research(text)
    assert s.step == "empty" and c.waiting == ""


def test_a_definition_answers_only_a_question_about_what_something_is():
    line = "Prompt engineering is the practice of designing instructions given to a model to get more accurate outputs."
    assert not research.is_answer(line, "answers", "Do longer prompts make models more accurate?")
    assert research.is_answer(line, "answers", "What is prompt engineering?")
    assert research.is_answer("Longer prompts raised accuracy from 55% to 64%.", "answers", "Do longer prompts make models more accurate?")


def test_a_name_is_given_back_whole_even_when_one_of_its_words_is_known():
    sources = [{"title": "Elephants", "text": "Honesty in language models."}]
    assert research.unseen("Does the purple elephant metric predict honesty in language models?", sources) == "purple elephant metric"


def test_one_word_in_two_forms_counts_as_the_same():
    paper = {"where": "Paper", "title": "Worked examples in prompts", "url": "https://x.org/1", "date": "", "about": "", "for": "longer prompts language model accuracy",
             "text": "Longer prompts with eight worked examples raised accuracy on word problems from 55% to 64%."}
    _, lines = research.shortlist("Do longer prompts make language models more accurate?", [paper])
    assert lines and library._words("conspiracy accurate") == library._words("conspiracies accuracy")


def test_a_difference_is_not_shown_as_agreement():
    quotes = [{"source": 0, "quote": "Accuracy of all models dropped with longer prompts."}, {"source": 1, "quote": "Longer prompts raised accuracy on word problems."}]
    out = research.checked({"answer": [{"text": "Longer prompts changed accuracy.", "from": [1, 2]}], "agree": "Some say longer prompts hurt accuracy, while others say they help.", "disagree": ""}, quotes)
    assert not out["agree"] and out["disagree"].startswith("Some say")


def test_empty_doubts_are_left_out_and_a_misplaced_one_is_moved():
    quotes = [{"source": 0, "quote": "Accuracy of all models dropped with longer prompts."}]
    say = {"answer": [{"text": "Accuracy dropped with longer prompts.", "from": [1]}], "unsure": "This could be wrong or not apply elsewhere.", "missing": "This applies to one small model and may not apply elsewhere."}
    out = research.checked(say, quotes)
    assert out["unsure"] == say["missing"] and not out["missing"]
    twice = "Only five models were tested."
    out = research.checked({**say, "unsure": twice, "missing": twice}, quotes)
    assert out["unsure"] == twice and not out["missing"]


def test_the_searches_run_side_by_side_and_keep_their_order(session, monkeypatch):
    together = threading.Barrier(2, timeout=5)  # opens only when both are searching at the same time
    monkeypatch.setattr(web_sources, "look", lambda words: (together.wait(), ([{**PAPER, "url": f"https://example.org/{words}"}], [words]))[1])
    session.start(QUESTION)
    out = session.look(True, ["first", "second"], wait=True)
    assert out["trouble"] == ["first", "second"] and [s["url"][-6:] for s in session.found] == ["/first", "second"] and not out["error"]


def test_the_page_opens_only_when_asked_for(talk):
    c, _, opened, s = talk
    s.start(QUESTION)
    c.following = True
    c.hear("open the research page")
    assert opened == ["http://guide/#/research"] and s.step == "asking" and not s.asks[0]["said"]


def test_the_quotes_can_be_gone_through_by_voice(talk):
    c, desk, opened, s = talk
    s.start(QUESTION)
    c.following = True
    c.look_up(True)
    s.sources = [{"where": "OpenAlex", "title": "A study", "url": "https://example.org/a"}, {"where": "Wikipedia", "title": "Neuron", "url": "https://example.org/b"}]
    s.quotes = [{"source": 0, "quote": "It changed.", "direct": True, "fit": "against", "link": "https://example.org/a#x"},
                {"source": 1, "quote": "Neurons exist.", "direct": False, "fit": "background", "link": "https://example.org/b#x"}]
    seen = len(said(desk))
    c.hear("yes please")
    first = said(desk)[seen:]
    assert "Quote 1 of 2, from OpenAlex: A study." in first and "\u201cIt changed.\u201d" in first and any("against what you expected" in w for w in first)
    assert [i[1] for i in rows(desk)] == ["now", "todo"] and not s.notes
    c.hear("open it")
    assert opened[-1] == "https://example.org/a#x"
    c.hear("I think they tested a different kind of model")
    assert len(s.notes) == 1
    c.hear("next")
    assert "\u201cNeurons exist.\u201d" in said(desk) and any("don't think it answers you" in w for w in said(desk))
    c.hear("next")
    assert "the part only you can do" in said(desk)[-1]
    c.hear("go back")
    assert c.quote == 1
    c.hear("read quote one")
    assert c.quote == 0 and len(s.notes) == 1
    c.hear("say that again")
    assert c.quote == 0 and len(s.notes) == 1


def test_a_place_that_could_not_be_searched_is_named_aloud(talk):
    c, _, _, s = talk
    s.step, s.trouble, s.result = "ready", ["Marginalia: it is busy.", "Marginalia: it is busy."], {}
    assert "I couldn't search Marginalia this time." in c.summary()


SYCOPHANCY = {"where": "Paper", "title": "Sycophancy in assistants", "url": "https://arxiv.org/abs/2310.13548", "date": "2023", "about": "",
              "text": "We find that assistants often agree with a user even when the user is wrong. We tested 5 assistants on 4 tasks."}


def test_a_paper_that_uses_other_words_is_kept_when_the_model_picks_it(session, monkeypatch):
    """Someone new doesn't know the word "sycophancy", and used to be told that nothing was found."""
    ask = "Do chatbots tell people what they want to hear?"
    assert research.shortlist(ask, [dict(SYCOPHANCY)]) == ([], [])
    monkeypatch.setattr(web_sources, "look", lambda w: ([dict(WHEEL), dict(SYCOPHANCY)], []))
    session.jarvis.say |= {"keep": {"keep": [2, 99]}, "helps": [("often agree", {"helps": "answers"})], "answer": {"answer": [{"text": "Assistants often agree with a user who is wrong.", "from": [1]}], "unsure": "", "missing": ""}}
    session.start(ask)
    out = session.look(True, wait=True)
    assert [s["title"] for s in out["sources"]] == ["Sycophancy in assistants"] and out["quotes"][0]["direct"]


def test_a_failed_choice_keeps_what_shares_the_words(session):
    session.jarvis.say["keep"] = OSError("off")
    session.start(QUESTION)
    assert len(session.look(True, wait=True)["sources"]) == 2


@pytest.fixture
def studying(talk):
    c, desk, opened, s = talk
    s.start(QUESTION)
    c.following = True
    c.look_up(True)
    c.waiting = ""
    return c, desk, s


def test_a_follow_up_is_answered_from_the_evidence_and_not_the_screen(studying):
    c, _, s = studying
    c.read_quote(next(i for i, q in enumerate(s.quotes) if "40 of 100" in q["quote"]))
    c.hear("What was the sample size in that one?")
    sent = c.jarvis.sent[-1]
    assert sent[0]["content"] == companion.STUDY and QUESTION in sent[-1]["content"] and "Random neurons change 2 of 100" in sent[-1]["content"] and "<screen>" not in sent[-1]["content"]
    c.hear("What does this button do on the screen?")
    assert "<screen>" in c.jarvis.sent[-1][-1]["content"]


@pytest.mark.parametrize("kind,noted", [("thought", 1), ("question", 0), (OSError("off"), 1)])
def test_a_thought_that_starts_like_a_question_is_kept(studying, kind, noted):
    c, _, s = studying
    ask = getattr(c.jarvis, "choose", None)

    def choose(messages, form, limit=80):
        if "kind" not in form["properties"]:
            return ask(messages, form, limit)
        if isinstance(kind, OSError):
            raise kind
        return {"kind": kind}
    c.jarvis.choose = choose
    c.hear("How they measured it seems weak to me")
    assert len(s.notes) == noted


def test_a_whole_paper_is_read_only_when_asked_and_used_for_the_next_question(studying, monkeypatch):
    c, desk, s = studying
    monkeypatch.setattr(web_sources, "whole_paper", lambda url, file: "Intro words that say nothing much here.\n" * 400 + "We tested 12 models with 300 prompts each in every run.")
    c.hear("Read the whole paper")
    assert "read all of it" in said(desk)[-1]
    c.hear("How many models did they test?")
    assert "12 models with 300 prompts" in c.jarvis.sent[-1][-1]["content"] and len(c.jarvis.sent[-1][-1]["content"]) < 9000


def test_a_whole_paper_comes_from_arxiv_when_it_is_there(monkeypatch):
    seen = []
    monkeypatch.setattr(web_sources, "page", lambda url, most=0: seen.append(url) or {"text": "words"})
    for url in ("https://arxiv.org/abs/2310.13548", "https://arxiv.org/pdf/2310.13548v2", "https://doi.org/10.48550/arXiv.2310.13548"):
        assert web_sources.whole_paper(url) == "words"
    assert set(seen) == {"https://arxiv.org/html/2310.13548"}
    with pytest.raises(web_sources.WebError, match="no free copy"):
        web_sources.whole_paper("https://example.org/2310.13548")


def test_an_earlier_question_can_be_picked_up_again(studying):
    c, desk, s = studying
    s.write(["# not a heading", "3. a number first", "They used few prompts"])
    s.save()
    s.close()
    c.following = False
    c.hear("Continue my research")
    assert s.question == QUESTION and [n["text"] for n in s.notes] == ["# not a heading", "3. a number first", "They used few prompts"]
    assert "Shall I search again" in said(desk)[-1] and s.step == "asking"
    c.hear("Stationhouse only")
    assert s.step == "ready" and len(s.notes) == 3


def test_picking_up_with_nothing_saved_asks_for_a_question(talk):
    c, desk, _, s = talk
    c.hear("Continue my last research")
    assert "don't have any saved research" in said(desk)[-1] and c.waiting == "question"


class Reader(Brain):
    """Finds each part of a table by its words."""
    FINDS = {"tested": "We steer|We tried", "found": "40 of 100|did not change", "limit": "12 prompts only", "own": "Random"}

    def choose(self, messages, form, limit=80):
        if not {"tested", "own"} & set(form["properties"]):
            return super().choose(messages, form, limit)
        self.sent.append(messages)
        lines = messages[-1]["content"].split("</source>")[0].splitlines()
        return {k: next((int(x.split(".")[0]) for x in lines if re.search(self.FINDS[k], x)), 0) for k in form["properties"]}


def test_the_table_holds_the_sources_own_sentences_and_opens_in_a_spreadsheet(session):
    session.jarvis = Reader(**copy.deepcopy(GOOD))
    session.start(QUESTION)
    session.look(True, wait=True)
    session.sources[0] = {**session.sources[0], "title": "=HYPERLINK(1)", "authors": ["A. One", "B. Two"]}
    out = session.lay_out("random neurons", wait=True)
    assert out["step"] == "ready" and out["table"]["own"] == "random neurons"
    texts = {s["title"]: s["text"] for s in session.sources}
    for r in out["table"]["rows"]:
        for k in ("tested", "found", "limit", "own"):
            assert r[k] in texts[session.sources[r["source"]]["title"]]
    assert "<column>random neurons</column>" in session.jarvis.sent[-1][-1]["content"]
    session.save()
    raw = next(session.folder.glob("*.csv")).read_bytes()
    sheet = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    assert sheet[0][-2:] == ["random neurons (word for word)", "Read from"] and len(sheet) == len(out["table"]["rows"]) + 1
    first = next(r for r in sheet if "HYPERLINK" in r[0])
    assert first[0].startswith("'=") and first[1] == "A. One; B. Two"
    session.look(True, wait=True)
    assert session.table is None


def test_no_table_without_sources(session):
    session.start(QUESTION)
    with pytest.raises(ValueError):
        session.lay_out()


@pytest.mark.parametrize("words,own", [("Make a table", None), ("Put them in a table", None), ("Can you make a table of the papers with which models they used?", "which models they used"), ("Make me a spreadsheet of these", None),
                                       ("make a table, showing how many people took part", "how many people took part"), ("put all of it in a table with a column for the dataset", "the dataset")])
def test_asking_for_a_table(words, own):
    assert companion._TABLE.match(words)["own"] == own


def test_a_table_by_voice(studying):
    c, desk, s = studying
    s.jarvis = Reader(**copy.deepcopy(GOOD))
    c.hear("Put them in a table with random neurons")
    assert s.table["own"] == "random neurons" and "Which row surprises you?" in said(desk)[-1]


def test_someone_who_knows_the_field_goes_straight_to_the_search(session):
    session.jarvis.choose = lambda *a, **k: pytest.fail("asked the model")
    out = session.start(QUESTION, quick=True)
    assert out["step"] == "asking" and out["asks"] == [] and "neuron" in out["searches"][0]


def test_skipping_the_questions_by_voice_and_for_good(talk):
    c, desk, _, s = talk
    c.hear("Research does steering one neuron change what a model says")
    c.hear("Skip the questions please")
    assert "May I search the public web too" in said(desk)[-1] and c.waiting == "web"
    c.hear("Always skip the questions")
    assert s.quick and c.settings["quick"]
    c.hear("Research does steering one neuron change what a model says")
    assert "May I search" in said(desk)[-1] and not s.asks
    c.hear("Ask me questions first")
    assert not s.quick


def test_only_papers_from_a_year_on(talk, monkeypatch):
    c, desk, _, s = talk
    asked = []
    monkeypatch.setattr(web_sources, "look", lambda words, since="": asked.append(since) or ([dict(PAPER)], []))
    c.hear("Research does steering one neuron change what a model says")
    c.hear("Skip the questions")
    c.hear("Yes, but only since 2023")
    assert set(asked) == {"2023-01-01"} and s.quotes and "papers since 2023" in " ".join(said(desk))
    assert "Only papers published since 2023-01-01" in s.text() and all(x["where"] == "Paper" for x in s.sources)
    c.waiting = ""
    asked.clear()
    c.hear("Any year")
    assert set(asked) == {""}
    c.waiting = ""
    asked.clear()
    c.hear("Only papers from the last two years")
    assert set(asked) == {f"{datetime.date.today().year - 2}-01-01"}


@pytest.mark.parametrize("words,day", [("2023", "2023-01-01"), ("2023-05-06", "2023-05-06"), ("", ""), ("soon", ""), ("2023-13-01", ""), ("1850", "")])
def test_a_year_becomes_a_day(words, day):
    assert research.a_day(words) == day


def test_what_is_new_leaves_out_what_they_had(talk, monkeypatch):
    c, desk, _, s = talk
    s.start(QUESTION)
    s.look(True, wait=True)
    s.save()
    s.close()
    asked, new = [], {**PAPER, "title": "A newer test of steering neurons", "url": "https://arxiv.org/abs/2"}
    monkeypatch.setattr(web_sources, "look", lambda words, since="": asked.append(since) or ([dict(PAPER), dict(new)], []))
    c.hear("What's new since last time?")
    assert QUESTION in " ".join(said(desk)) and not asked and "May I search for papers published since" in said(desk)[-1]
    c.hear("Yes")
    assert set(asked) == {str(datetime.date.today() - datetime.timedelta(30))} and [x["url"] for x in s.sources] == [new["url"]]


def test_the_day_is_part_of_both_searches(monkeypatch):
    seen = []
    monkeypatch.setattr(web_sources, "_json", lambda url, **p: seen.append(p) or {"results": []})
    monkeypatch.setattr(web_sources, "fetch", lambda url, *a, **k: seen.append(url) or (url, "<feed xmlns='http://www.w3.org/2005/Atom'/>"))
    monkeypatch.setattr(web_sources.time, "sleep", lambda s: None)
    assert web_sources.any_papers("steering neurons", "2024-02-01") == []
    assert seen[0]["filter"] == "from_publication_date:2024-02-01" and "submittedDate%3A%5B202402010000+TO+" in seen[1]


@pytest.mark.parametrize("words", ["What's new since last time?", "Is there anything new on my question?", "Any new papers since I last looked?", "Check for new papers about my research"])
def test_asking_for_news(words):
    assert companion._NEWS.match(words)


@pytest.mark.parametrize("words", ["What's new?", "What is a new model?", "show me the newest task"])
def test_other_words_are_not_asking_for_news(words):
    assert not companion._NEWS.match(words)


FINDS = {"where": "Paper", "title": "How far one neuron can move a language model", "url": "https://x.org/n", "date": "2026", "about": "", "for": "steering neuron language model",
         "text": "We ask how much steering one neuron changes what a language model says. This paper studies steering one neuron in a language model. "
                 "We propose a way of steering one neuron in a language model. The largest group of neurons pulls every answer toward one topic."}


def test_what_a_paper_found_comes_before_what_it_asked():
    ask = "Does steering one neuron change what a language model says?"
    found = {**FINDS, "text": FINDS["text"].replace("The largest", "Results show that steering one neuron changed 40% of what the model says. The largest")}
    _, lines = research.shortlist(ask, [found])
    assert lines[0][1].startswith("Results show")
    assert research._tells("Coffee was associated with lower blood pressure.", 1) > research._tells("This study examines coffee and blood pressure.", 0)


def test_it_reads_on_when_the_first_sentences_say_nothing(session, monkeypatch):
    """A paper on the topic is not left unquoted because its aim was read and its finding was not."""
    filler = [{**FINDS, "title": f"One neuron in a language model, part {n}", "url": f"https://x.org/{n}"} for n in range(3)]
    monkeypatch.setattr(web_sources, "look", lambda w: (filler, []))
    monkeypatch.setattr(research, "MOST_JUDGED", 2)
    session.start("Does steering one neuron change what a language model says?")
    out = session.look(True, wait=True)
    checks = [m for m in session.jarvis.sent if "<sentence>" in m[-1]["content"]]
    assert not out["quotes"] and len(checks) == 4  # two, two more, and then it says so
    session.jarvis.say["helps"] = [("neuron", {"helps": "answers", "fit": "background"})]
    session.jarvis.sent.clear()
    session.look(True, wait=True)
    assert len([m for m in session.jarvis.sent if "<sentence>" in m[-1]["content"]]) == 2  # enough to go on with
