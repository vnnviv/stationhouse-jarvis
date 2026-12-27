"""What Jarvis brings up by itself, and what it can still do when its model can't run."""
import os
import sys

import pytest
from test_companion import HOME, MARIN, home, jarvis, ready, said  # noqa: F401  (home is a fixture)

from stationhouse_jarvis import companion, desktop, library, offers, platform

PAGE = "https://stationhouse.ai/marin/tasks/2?tab=files"


class Clock:
    def __init__(self):
        self.at = 1000.0

    def __call__(self):
        return self.at


def with_clock(c):
    clock = Clock()
    c.offers = offers.Offers(clock)
    return clock


def test_an_offer_is_rare_and_ends_when_nobody_takes_it():
    clock = Clock()
    o = offers.Offers(clock)
    o.make("a", "start a")
    assert not o.may("b")  # too soon
    clock.at += o.EVERY
    assert not o.may("a") and o.may("b") and o.take() is None  # never twice, and the old one has run out
    o.make("b", "start b")
    clock.at += o.EVERY
    assert not o.may("c")  # two went by without an answer
    o.taken()
    assert o.may("c")


def test_a_task_page_leads_to_one_offer_and_a_yes_starts_it(monkeypatch, home):
    c, desk, model = jarvis("You would write prompts.")
    ready(c, monkeypatch)
    clock = with_clock(c)
    desk.microphone_user = lambda: None
    assert c.bring_up(PAGE) and said(desk) == ["Want me to tell you what this task has you do, in plain words?"]
    assert not c.busy.is_set() and not model.sent  # an offer costs nothing
    clock.at += 20
    desk.address = PAGE
    c.hear("Yes please.")
    assert "About number 2." in model.sent[0][-1]["content"] and said(desk)[-1] == "You would write prompts."  # it's open already, so no "want me to open it"
    clock.at += c.offers.EVERY
    assert not c.bring_up(PAGE) and not home


def test_a_yes_much_later_or_a_no_starts_nothing(monkeypatch):
    c, desk, model = jarvis("x.")
    ready(c, monkeypatch)
    clock = with_clock(c)
    desk.microphone_user = lambda: None
    c.bring_up(PAGE)
    clock.at += c.offers.LASTS + 1
    c.hear("yeah")
    assert not model.sent
    clock.at += c.offers.EVERY
    c.deaf_until = 0.0  # its own voice has faded
    c.bring_up("stationhouse.ai/marin")
    assert said(desk)[-1] == "Want me to find a task that fits you?"
    c.hear("no thanks")
    assert not model.sent and desk.shown[-1] == {"state": "ready", "label": "Okay"}


@pytest.mark.parametrize("busy", ["paused", "asking", "walk", "waiting", "call", "elsewhere", "speaking"])
def test_nothing_is_brought_up_while_they_are_busy(monkeypatch, busy):
    c, desk, _ = jarvis("x.")
    ready(c, monkeypatch)
    desk.microphone_user = lambda: "Zoom" if busy == "call" else None
    if busy == "speaking":
        c.phrases.begin([b"x"])
    elif busy not in ("call", "elsewhere"):
        setattr(c, busy, True)
    assert not c.bring_up("https://stationhouse.ai/profile" if busy == "elsewhere" else PAGE) and not said(desk)


def test_offers_can_be_switched_off_for_good_and_on_again():
    c, desk, model = jarvis("x.")
    c.hear("Stop suggesting things")
    assert c.settings["offers"] is False and c._load("settings.json")["offers"] is False and not model.sent
    assert companion.Companion(model, "g", desk, HOME[0]).settings["offers"] is False
    c.hear("You can suggest things again")
    assert c.settings["offers"] is True


@pytest.mark.parametrize("text", ["Can you suggest a task?", "Don't suggest that task", "Can you suggest something about data?"])
def test_asking_for_a_task_is_not_that_setting(text):
    assert not companion._NO_OFFERS.search(text) and not companion._OFFERS.search(text)


def test_the_greeting_tells_what_changed_and_offers_one_thing(monkeypatch, home):
    c, desk, model = jarvis("x.")
    ready(c, monkeypatch)
    c._save("met.json", {"met": True})
    c._save("known.json", {"open": ["marin/1"], "day": "2000-01-01"})
    c.welcome()
    assert said(desk) == ["Welcome back. You're still on My task. A new task opened since last time: Curate prompts. Want me to open yours, or can I help with something else?"]
    c.welcome()  # the same day, with nothing new
    assert said(desk)[-1] == "What would you like help with?" and not model.sent
    c._save("known.json", {"open": ["marin/1"], "day": companion.time.strftime("%Y-%m-%d")})
    c.welcome()
    c.hear("yes")
    assert home == ["https://stationhouse.ai/marin/tasks/2"]


def test_the_first_greeting_is_not_a_list_of_news(monkeypatch):
    c, desk, _ = jarvis("x.")
    ready(c, monkeypatch)
    c.welcome()
    assert said(desk)[-1].startswith("Hi, I'm Jarvis.")
    c.hear("yes")
    assert not c.offered


def test_research_leads_to_an_open_task_about_the_same_thing(monkeypatch):
    c, _, _ = jarvis("x.")
    ready(c, monkeypatch)
    assert c._onward("What does an evil neuron do in a model?") == " There's an open task close to this: Find the Evil Neuron. Want me to open it?" and c.offered
    assert c._onward("How do whales sleep?") == ""


def test_words_that_most_tasks_share_do_not_match():
    tasks = ["Test the language model on poems", "Test the language model on maths", "Test the language model on maps", "Collect prompts about whales for the language model"]
    assert library.closest("how good is a language model test", tasks) == []
    assert library.closest("collecting whale prompts", tasks) == [3]


def full(*_):
    raise platform.LowMemory("Close something big.")
    yield


def test_without_room_to_think_the_task_speaks_for_itself(monkeypatch):
    c, desk, model = jarvis("x.")
    ready(c, monkeypatch)
    monkeypatch.setattr(platform, "full_task", lambda p, n: {"task": n, "title": "T", "state": "open", "owners": [],
                        "description": "## Goal\nWrite twenty [short prompts](https://x.y/z) about the sea. Then **check** each one by hand. Post them after that."})
    model.reply = full
    desk.address = PAGE
    c.hear("What does this ask for?")
    assert said(desk)[-1] == ("I can't think it through right now, because your computer is short of memory. The task itself says: "
                              "Write twenty short prompts about the sea. Then check each one by hand.")
    desk.address = ""
    with pytest.raises(platform.ModelProblem):  # nothing on Stationhouse fits, so they hear the reason
        c.hear("Why is the sky blue?")


def test_without_room_to_think_a_question_about_a_project_gets_its_own_words(monkeypatch):
    c, desk, model = jarvis("x.")
    model.reply = full
    c.library.add("Marin Neuron Atlas", "About", "# Why\nEach neuron in Marin gets a short label that people check by hand. It runs until spring.")
    c.library.names["Marin Neuron Atlas"], c.library.links["Marin Neuron Atlas"] = {"marin", "neuron", "atla"}, "https://stationhouse.ai/marin"
    c.hear("What does the Marin project do with each neuron label?")
    assert said(desk)[-1].endswith("Stationhouse says: Each neuron in Marin gets a short label that people check by hand.")


def test_without_room_to_think_tasks_are_matched_by_their_words(monkeypatch):
    c, desk, model = jarvis("x.")
    ready(c, monkeypatch)
    model.choose = lambda *a, **k: next(full())
    c.hear("Suggest a task, I like finding neurons")
    assert "The closest match I can see is Find the Evil Neuron." in said(desk)


@pytest.mark.skipif(sys.platform != "win32", reason="asks Windows")
def test_windows_tells_which_program_is_in_front():
    assert desktop.program(os.getpid()).startswith("python") and desktop.program(0) == ""
    assert desktop.front_page() is None or isinstance(desktop.front_page()[1], str)


@pytest.mark.parametrize("why,words", [("The stationhouse command isn't installed. Run: uv", "isn't installed"), ("You are not logged in. Run stationhouse login", "aren't signed in"), ("Timeout", "couldn't reach")])
def test_when_stationhouse_cannot_be_read_they_hear_what_to_do(monkeypatch, why, words):
    c, desk, model = jarvis("x.")
    c.about = "I like maps"
    c.learned.set()

    def fail():
        raise platform.StationhouseError(why)
    monkeypatch.setattr(platform, "projects", fail)
    c.hear("Suggest a task for me")
    assert words in said(desk)[-1] and not model.sent
    monkeypatch.setattr(platform, "projects", lambda: {"items": [{"id": "marin", "title": "Marin"}]})
    monkeypatch.setattr(platform, "board", lambda p: MARIN)
    monkeypatch.setattr(platform, "full_task", lambda p, n: {"description": "About maps."})
    monkeypatch.setattr(c.library, "read", lambda *a: None)
    c.hear("What's open on Stationhouse?")  # it tries again by itself
    assert "2 tasks are open" in said(desk)[-1]


@pytest.mark.parametrize("ask,words", [
    ("Do I need to know how to code for this?", "The task says: Run the length check script."), ("Do I need a GPU?", "The task doesn't say whether it needs a graphics card."),
    ("How long does this take?", "The task says: Plan about 2 hours for it.")])
def test_what_a_task_needs_is_quoted_and_never_guessed(monkeypatch, ask, words):
    c, desk, model = jarvis("No, you don't.")
    ready(c, monkeypatch)
    monkeypatch.setattr(platform, "full_task", lambda p, n: {"task": n, "title": "T", "state": "open", "owners": [],
                        "description": "## Steps\n- Collect posts.\n- Run the length check script.\n\nPlan about 2 hours for it."})
    desk.address = PAGE
    c.hear(ask)
    assert said(desk)[-1].startswith(words) and not model.sent


def test_the_second_half_of_a_sentence_does_not_start_like_a_new_one():
    c, desk, _ = jarvis("The goal is to build a set, where each post has the same length. I like it.")
    c.hear("what is the goal here?")
    assert said(desk) == ["The goal is to build a set,", "where each post has the same length.", "I like it."]


@pytest.mark.parametrize("address, here", [("https://stationhouse.ai/marin/tasks/1", True), ("stationhouse.ai/marin/tasks/1?tab=files", True),
                                           ("https://stationhouse.ai/marin/tasks/13", False), ("", False)])
def test_task_1_is_not_task_13(address, here):
    c, _, _ = jarvis("x.")
    c.address = address
    assert c._is_open_page({"url": "https://stationhouse.ai/marin/tasks/1"}) is here
    assert not companion._inside("stationhouse.ai/marin", "https://stationhouse.ai/marin-neuron-atlas")


def test_a_page_is_looked_at_again_when_the_helper_was_busy(monkeypatch):
    c, desk, _ = jarvis("x.")

    class Busy:
        def acquire(self, timeout):
            return False

    c.scanning = Busy()
    with pytest.raises(TimeoutError):  # "no page" would be remembered until they leave the page
        c._page(1)
