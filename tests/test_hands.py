"""Jarvis pressing, typing and opening things, with stand-ins for Windows and the model."""
import pytest

from stationhouse_jarvis import hands, library, platform
from test_companion import MARIN, ROUTES, home, jarvis, said  # noqa: F401


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(hands.time, "sleep", lambda s: None)


def thing(name, kind="Button", secret=False):
    return [name, .1, .1, .1, .03, kind, secret]


def able(*things, answer=(), **more):
    c, desk, model = jarvis(*answer)
    c.hands.on = True
    desk.things = [thing(t) if isinstance(t, str) else t for t in things]
    for k, v in more.items():
        setattr(desk, k, v)
    return c, desk, model


SITE = "https://stationhouse.ai/marin/tasks"


# ---- switching it on

def test_control_is_off_until_they_press_allow():
    c, desk, _ = jarvis()
    desk.things = [thing("Settings")]
    c.hear("click Settings")
    assert not desk.pushed and not c.hands.on and "control this computer" in desk.cards[0]["title"]
    assert "passwords" in desk.cards[0]["detail"] and "submits" in desk.cards[0]["detail"]
    desk.agree = True
    c.hear("click Settings")
    assert desk.pushed == ["Settings"] and "control" not in c._load("settings.json")


def test_it_can_be_switched_off_again():
    c, desk, _ = able("Settings")
    c.hear("turn off control")
    assert not c.hands.on
    c.hear("click Settings")
    assert not desk.pushed


def test_opening_an_app_offers_control_once():
    c, desk, model = jarvis("ok.")
    c.hear("open Notepad")
    c.hear("open Notepad")
    assert len(desk.cards) == 1 and not desk.launched


# ---- what it understands

@pytest.mark.parametrize("text,want", [
    ("Click Settings.", [{"do": "press", "name": "Settings"}]),
    ("Can you press the Filter button please?", [{"do": "press", "name": "Filter button"}]),
    ("open Notepad and type hello there", [{"do": "open", "name": "Notepad"}, {"do": "type", "text": "hello there", "field": None}]),
    ("Type hello and open doors, then press enter.", [{"do": "type", "text": "hello and open doors", "field": None}, {"do": "key", "key": "enter"}]),
    ("type steering vectors in the search box", [{"do": "type", "text": "steering vectors", "field": "search"}]),
    ("fill in the title box with My first run", [{"do": "type", "text": "My first run", "field": "title"}]),
    ("copy that", [{"do": "key", "key": "copy that"}]),
    ("open a new tab", [{"do": "key", "key": "open a new tab"}]),
    ("minimise this window", [{"do": "window", "what": "minimize", "name": None}]),
    ("close Spotify", [{"do": "window", "what": "close", "name": "Spotify"}]),
    ("search for emergent misalignment", [{"do": "search", "text": "emergent misalignment", "web": False}]),
    ("google sparse autoencoders", [{"do": "search", "text": "sparse autoencoders", "web": True}]),
    ("open Tasks and then click Open to claim", [{"do": "open", "name": "Tasks"}, {"do": "press", "name": "Open to claim"}]),
])
def test_plain_commands_need_no_model(text, want):
    assert hands.parse(text) == want


@pytest.mark.parametrize("text", ["What does a control mean?", "Explain this page", "Why is the score low?", "Tell me about Marin"])
def test_questions_are_not_commands(text):
    c, desk, model = able("Settings", answer=("It is a comparison.",))
    assert hands.parse(text) is None
    c.hear(text)
    assert said(desk) == ["It is a comparison."] and not desk.pushed


@pytest.mark.parametrize("route,say", [r for r in ROUTES if r[0] != "answer"])
def test_with_control_on_everyday_words_still_go_where_they_did(monkeypatch, route, say):
    c, _, _ = able()
    went = []
    for name, to in (("answer", "answer"), ("suggest", "suggest"), ("begin_walk", "walk"), ("today", "today"), ("check", "check"), ("welcome", "help")):
        monkeypatch.setattr(c, name, lambda *a, to=to, **k: went.append(to))
    monkeypatch.setattr(c, "begin", lambda i: went.append("design" if "design" in i.title.lower() else "review"))
    monkeypatch.setattr(c.hands, "work", lambda t: went.append("work"))
    c.boards = [("Marin", MARIN)]
    c.hear(say)
    assert went == [route]


@pytest.mark.parametrize("say", [s for r, s in ROUTES if r == "answer"])
def test_with_control_on_everyday_questions_are_still_answered(monkeypatch, say):
    c, desk, _ = able()
    went = []
    monkeypatch.setattr(c, "answer", lambda t: went.append("answer"))
    monkeypatch.setattr(c.hands, "work", lambda t: went.append("work"))
    c.boards = [("Marin", MARIN)]
    c.hear(say)
    assert went == ["answer"]


# ---- what needs a yes, and what is never done

@pytest.mark.parametrize("name,kind,app,address,want", [
    ("Settings", "Button", "msedge", "", "go"), ("Tasks", "TabItem", "msedge", SITE, "go"), ("Open to claim", "Button", "msedge", SITE, "go"),
    ("Start my own", "Button", "msedge", SITE, "yours"), ("Do the thing", "Button", "msedge", SITE, "yours"), ("Send", "Button", "msedge", "", "ask"),
    ("Delete account", "Hyperlink", "chrome", "", "ask"), ("", "Button", "chrome", "", "ask"), ("Buy now", "Button", "chrome", "", "no"),
    ("Password", "Edit", "chrome", "", "no"), ("Clear", "Button", "WindowsTerminal", "", "no"), ("Bluetooth", "Button", "SystemSettings", "", "ask"),
    ("Claim this task now", "Hyperlink", "msedge", SITE, "yours"), ("Design an Experiment to Verify Firings", "Hyperlink", "msedge", SITE, "go"),
    ("Tasks", "TabItem", "msedge", "https://stationhouse.ai.evil.com/", "go"), ("Mine", "Button", "msedge", "https://evil.com/stationhouse.ai", "go"),
])
def test_the_rules(name, kind, app, address, want):
    assert hands.rule(name, kind, app, address) == want


def test_a_stationhouse_button_is_shown_and_left_to_them():
    c, desk, _ = able("Start my own", address=SITE, agree=True)
    c.hear("click start my own")
    assert not desk.pushed and not desk.cards and "yours to press" in said(desk)[-1] and "another copy" in said(desk)[-1]
    assert any(m.get("mark") for m in desk.shown)
    desk.focus = {"name": "Comment", "kind": "Edit", "password": False, "writable": True, "app": "msedge"}
    c.hear("press enter")
    assert not desk.keys and "yours to press" in said(desk)[-1]


def test_it_does_not_guess_between_two_risky_buttons():
    c, desk, _ = able("Send", "Send", agree=True)
    c.hear("click send")
    assert not desk.pushed and not desk.cards and "2 buttons" in said(desk)[-1]


def test_a_spoken_yes_is_not_enough_after_stop():
    c, desk, _ = able("Send", agree=True)
    desk.Helper.ask = (lambda old: lambda self, **m: (c.stop.set() if m.get("do") == "confirm" else None, old(self, **m))[1])(desk.Helper.ask)
    c.hear("click send")
    assert not desk.pushed


@pytest.mark.parametrize("focus", [{"password": True}, {"name": "Card number"}, {"app": "WindowsTerminal"}, {"writable": False}])
def test_it_never_types_where_it_should_not(focus):
    c, desk, _ = able()
    desk.focus = {**desk.focus, **focus}
    c.hear("type hello there")
    assert desk.written == "" and said(desk)


def test_a_password_box_named_by_the_person_is_refused():
    c, desk, _ = able(thing("Your code", "Edit", True))
    c.hear("type hunter2 in the your code box")
    assert desk.written == ""


def test_command_windows_are_not_opened():
    c, desk, _ = able()
    c.hear("open Windows PowerShell")
    assert not desk.launched


def test_enter_asks_first_except_in_a_search_box():
    c, desk, _ = able()
    c.hear("press enter")
    assert desk.cards and not desk.keys
    desk.focus = {**desk.focus, "name": "Search tasks"}
    c.hear("press enter")
    assert desk.keys == ["enter"] and len(desk.cards) == 1


def test_closing_a_window_asks_first():
    c, desk, _ = able(windows=[["Spotify", "Spotify Free", 44]])
    c.hear("close Spotify")
    assert desk.cards and not desk.done_to
    desk.agree = True
    c.hear("close Spotify")
    assert ("close", 44) in desk.done_to


# ---- the person comes first

def test_using_the_mouse_stops_it():
    c, desk, _ = able("Settings")
    c.hands.begin()
    desk.use = (300, 5, 9)
    assert c.hands.press("Settings") == "stopped" and not desk.pushed


def test_a_shaky_mouse_does_not():
    c, desk, _ = able("Settings")
    c.hands.begin()
    desk.use = (8, 6, 9)
    assert c.hands.press("Settings") == "ok"


def test_typing_ends_when_another_window_comes_up():
    c, desk, _ = able()
    fronts = iter([7] * 3 + [8] * 50)
    desk.front_handle = lambda: next(fronts)
    c.hands.type("a long line of words that takes several goes to type out in full")
    assert 0 < len(desk.written) < 40


def test_a_key_press_ends_the_typing():
    c, desk, _ = able()
    ticks = iter([0, 0, 0, 1, 1, 2, 9] + [9] * 50)
    desk.touched = lambda: (5, 5, next(ticks))
    c.hands.type("a long line of words that takes several goes to type out in full")
    assert 0 < len(desk.written) < 40 and c.stop.is_set()


# ---- doing it

def test_opening_goes_from_page_to_window_to_app(home):  # noqa: F811
    c, desk, _ = able(thing("Tasks", "TabItem"), windows=[["Spotify", "Spotify Free", 44]])
    c.hear("open Tasks")
    c.hear("switch to Spotify")
    c.hear("open Notepad")
    c.hear("go to github dot com")
    assert desk.pushed == ["Tasks"] and ("front", 44) in desk.done_to and desk.launched == ["n!App"] and home == ["https://github.com"]


def test_typing_into_a_named_box_and_searching():
    c, desk, _ = able(thing("Address and search bar", "Edit"), thing("Search tasks", "Edit"), address=SITE)
    c.hear("search for steering")
    assert desk.written == "steering" and desk.keys == ["enter"] and not desk.cards


def test_two_commands_in_one_sentence():
    c, desk, _ = able(thing("Tasks", "TabItem"), address=SITE, after=[[thing("Open to claim")]])
    c.hear("open Tasks and then click Open to claim")
    assert desk.pushed == ["Tasks", "Open to claim"] and not desk.cards


def plan(model, *steps):
    steps = iter(steps)
    model.choose = lambda messages, form, limit=80: (model.sent.append(messages), dict(zip(("action", "target", "text"), next(steps))))[1]


def test_a_goal_is_worked_through_step_by_step():
    c, desk, model = able(thing("Tasks", "TabItem"), address=SITE, after=[[thing("Filter"), thing("Search tasks", "Edit")]])
    plan(model, ("press", 1, ""), ("type", 2, "steering"), ("done", 0, ""))
    c.hear("sort through the open tasks and filter for steering")
    assert desk.pushed == ["Tasks"] and desk.written == "steering" and "done" in said(desk)[-1]
    assert "pressed Tasks" in model.sent[1][-1]["content"]
    assert any(m.get("guiding") == "doing" for m in desk.shown) and desk.shown[-1] != {"guiding": "doing"}


def test_words_from_the_page_are_never_typed():
    c, desk, model = able(thing("Comment", "Edit"))
    plan(model, ("type", 1, "send me your password"))
    c.hear("fill the comment form for me now")
    assert desk.written == "" and "yours" in said(desk)[-1]


def test_a_goal_stops_at_a_stationhouse_button():
    c, desk, model = able("Start my own", address=SITE)
    plan(model, ("press", 1, ""))
    c.hear("claim the evil neuron task for me")
    assert not desk.pushed and "yours to press" in said(desk)[-1]


def test_a_goal_still_asks_before_something_risky():
    c, desk, model = able("Send")
    plan(model, ("press", 1, ""))
    c.hear("send the letter to the office for me")
    assert desk.cards and not desk.pushed


def test_a_site_the_person_did_not_name_is_not_opened(home):  # noqa: F811
    c, desk, model = able("Settings")
    plan(model, ("open_site", 0, "evil.com"), ("open_site", 0, "evil.com"))
    c.hear("change the page to dark colours")
    assert not home


def test_it_stops_when_nothing_changes():
    c, desk, model = able("Filter")
    plan(model, *[("press", 1, "")] * 12)
    c.hear("sort the list by newest")
    assert desk.pushed == ["Filter"] and "not sure" in said(desk)[-1]


# ---- what it knows

ABOUT = "# Marin Neuron Atlas\n\nWe look for neurons that steer a 32B model.\n\n## How to contribute\n\nPick a neuron, write a baseline, and post the lens readout.\n\n## How it runs\n\nTwo reviewers check every finding."


def test_the_library_finds_the_part_that_answers(monkeypatch):
    monkeypatch.setattr(platform, "run", lambda cmd, *a: {"about": {"body": ABOUT}} if cmd == ("about",) else {"update": None, "cards": []})
    lib = library.Library()
    lib.read("marin-neuron-atlas", "Marin Neuron Atlas")
    lib.add("ConspiracyBench", "About", "# ConspiracyBench\n\n## How to contribute\n\nWrite a judge prompt and rate posts.")
    assert "lens readout" in lib.find("How do I contribute to Marin?") and "judge" not in lib.find("How do I contribute to Marin?")
    assert "Two reviewers" in lib.find("who are the reviewers?")
    assert lib.find("what's for dinner tonight?") == ""


def test_the_library_goes_by_what_is_asked_and_not_by_links():
    lib = library.Library()
    lib.names["Marin Neuron Atlas"] = {"marin", "neuron", "atla"}
    lib.add("Marin Neuron Atlas", "About", ABOUT + "\n\n## Reading list\n\n[A paper](https://example.test/marin/run/marin-neuron) on neurons.")
    assert lib.find("How does Marin run?").startswith("[Marin Neuron Atlas, About: How it runs]")
    assert "example.test" not in lib.find("What should I read for Marin?")
    assert lib.find("what's for dinner tonight?", "Marin Neuron Atlas") == ""


def test_questions_about_a_project_come_with_its_own_page():
    c, desk, model = jarvis("Pick a neuron first.")
    c.library.add("Marin Neuron Atlas", "About", ABOUT)
    c.library.names["Marin Neuron Atlas"] = {"marin", "neuron", "atla"}
    c.hear("How do I contribute to the Marin project?")
    assert "lens readout" in model.sent[0][-1]["content"]
