"""Jarvis on the screen, with stand-ins for the microphone, the screen, the voice and the model."""
import re
import threading
import time
import wave
from pathlib import Path

import pytest

from stationhouse_jarvis import companion, desktop, guides, platform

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
                self.script = script

            def close(self):
                pass

            def patient(self):
                pass

            def send(self, **m):
                desk.shown.append(m)

            def ask(self, **m):
                desk.asked.append(m.get("do"))
                if m.get("do") == "confirm":
                    desk.cards.append(m)
                    return {"yes": desk.agree}
                if self.script == "hands.ps1":
                    return desk.hand(m)
                if m.get("do") == "read":
                    return {"lines": [*desk.lines, ["word " * 30, 0, .5, 1, 1]] if desk.much else desk.lines}
                if m.get("do") == "type":
                    return {"text": desk.typed}
                if "window" in m:
                    return {"controls": desk.buttons, "address": desk.address}
                if m.get("do") == "speak":
                    with wave.open(m["to"], "wb") as w:
                        w.setparams((1, 2, 16000, 0, "NONE", ""))
                        w.writeframes(b"\0" * 320)
                else:
                    Path(m["to"]).write_bytes(b"jpg")
                return {"ok": True}
        self.Helper, self.much, self.lines = Helper, True, LINES
        self.buttons, self.address, self.typed = [], "", ""
        self.cards, self.agree, self.things, self.app, self.pushed, self.keys, self.written = [], False, [], "msedge", [], [], ""
        self.focus, self.use, self.windows = {"name": "Notes", "kind": "Edit", "password": False, "writable": True, "app": "msedge"}, (5, 5, 0), []
        self.apps, self.launched, self.after, self.done_to = [["Notepad", "n!App"], ["Windows PowerShell", "p"], ["Spotify", "s"]], [], None, []

    def hand(self, m):
        if m["do"] == "things":
            return {"things": self.things, "round": 1, "address": self.address, "title": "A page", "app": self.app}
        if m["do"] in ("push", "field"):
            if m["do"] == "push":
                self.pushed.append(m["name"])
                if self.after:
                    self.things = self.after.pop(0)
            else:
                self.focus = {**self.focus, "name": m["name"]}
            return {"ok": True}
        if m["do"] == "app":
            self.launched.append(m["id"])
            return {"ok": True}
        return {"focus": self.focus, "windows": {"windows": self.windows}, "apps": {"apps": self.apps}}[m["do"]]

    def touched(self):
        return self.use

    def bring_front(self, window):
        self.done_to.append(("front", window))
        return True

    def window_do(self, window, what):
        self.done_to.append((what, window))

    def press_keys(self, names):
        self.keys.append("+".join(names))

    def write_text(self, text):
        self.written += text

    def click_through(self, pid):
        return 6

    def let_front(self, pid):
        pass

    def front_handle(self):
        return 7

    def screen_width(self):
        return 1536

    def front_window(self):
        return None

    def title(self, window):
        return "kind-words.pdf - Personal - Microsoft Edge"

    def screen_changed(self, path, before):
        now = str(self.lines).encode()
        return now != before, now

    def photograph(self, path):
        Path(path).write_bytes(b"bmp")

    def play(self, path, seconds, stop):
        self.played.append(seconds)


class Model:
    def __init__(self, answer):
        self.answer, self.sent = answer, []

    class voice:
        """The natural voice isn't installed here, so the Windows one is used."""
        save = None

    def prime(self, messages):
        self.primed = messages

    picked = {"tasks": [2]}

    def choose(self, messages, form, limit=80):
        self.sent.append(messages)
        return self.picked

    def reply(self, messages):
        self.sent.append(messages)
        yield from self.answer


HOME = []


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    HOME[:] = [tmp_path]
    opened = []
    monkeypatch.setattr(companion.webbrowser, "open", opened.append)
    monkeypatch.setattr(companion.Companion, "_follow", lambda *a: None)
    return opened


def jarvis(*answer):
    desk, model = Desk(), Model(answer)
    return companion.Companion(model, "http://guide", desk, HOME[0]), desk, model


def said(desk):
    return [m["reply"] for m in desk.shown if m.get("state") == "talking"]


def rows(desk):
    return next(m["list"]["items"] for m in reversed(desk.shown) if m.get("list"))


def words(text, y=.1):
    """One line as Windows reads it: each entry is a word group, with a wide gap after it."""
    out, x = [], .1
    for group in text.split("|"):
        for w in group.split():
            out.append([w, x, y, .01 * len(w), .02])
            x += .01 * len(w) + .005
        x += .04
    return [" ".join(w[0] for w in out), .1, y, x, .02, out]


def test_no_room_for_the_model_does_not_stop_suggestions(monkeypatch):
    c, _, model = jarvis("x")
    monkeypatch.setattr(companion.platform, "full_task", lambda *a: {"description": "Time: about two hours"})

    def full(messages):
        raise companion.platform.LowMemory("Close something big.")
        yield

    model.reply = full
    c._open = lambda: [("p", {"task": 1, "title": "Label replies"}, "P")]
    c._describe()
    assert c._why("p", {"task": 1, "title": "Label replies"}, False) == "" and "two hours" in c._why("p", {"task": 1, "title": "Label replies"}, True)


def test_a_question_is_answered_aloud_with_a_box_on_the_screen():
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
    text = " ".join((Path(desktop.__file__).parent / "windows" / f).read_text() for f in ("overlay.ps1", "worker.ps1", "controls.ps1", "type.ps1"))
    assert not re.search(r"SendKeys|mouse_event|Invoke-WebRequest|WebClient|https://", text)
    controls = (Path(desktop.__file__).parent / "windows" / "controls.ps1").read_text()
    assert not re.search(r"SetValue|SetFocus|TogglePattern|ExpandCollapse", controls)
    assert controls.count("$p.Invoke()") == 2 and controls.count("-not (Test-Site $root)") == 2  # a link or Back, on Stationhouse only
    assert "$T::Hyperlink, $T::TabItem | ForEach" in controls


MENU = words("Overview|Activity|Tasks|Posts|Polls|Results")


def test_a_menu_read_as_one_line_is_split_into_its_buttons():
    parts = guides.segments([MENU])
    assert [p[0] for p in parts] == ["Overview", "Activity", "Tasks", "Posts", "Polls", "Results"]
    assert guides.locate(parts, ("Tasks",))["x"] == parts[2][1]
    assert guides.locate(guides.segments([words("Open to claim|Propose a task")]), ("Open to claim",))["w"] < .2


def test_a_walk_starts_from_the_page_that_is_open_and_circles_the_button(home):
    c, desk, model = jarvis()
    desk.lines = [words("All projects"), MENU]
    c.hear("Walk me through starting a task")
    assert rows(desk)[:2] == [["Pick a project", "done"], ["Open its tasks", "now"]]
    assert next(m["mark"] for m in reversed(desk.shown) if m.get("mark")) == guides.locate(guides.segments([MENU]), ("Tasks",))
    assert not model.sent and not home
    c.hear("next")
    assert rows(desk)[2][1] == "now"
    c.hear("stop")
    assert c.walk is None and desk.shown[-1]["state"] == "ready"


def test_a_walk_opens_the_site_when_it_is_not_on_the_screen(home):
    c, desk, _ = jarvis()
    desk.lines = [["Inbox", .1, .1, .1, .02]]
    c.hear("show me how to claim a task")
    assert home == [guides.SITE] and c.walk.at == 0


def test_the_design_guide_keeps_the_persons_own_words(monkeypatch):
    c, desk, model = jarvis("What would prove you wrong? You should use seeds.")
    c.hear("Help me design an experiment")
    c.hear("Cooking posts raise the score as much.")
    assert said(desk)[-1] == "What would prove you wrong?"
    c.hear("next")
    c.hear("Fifty prompts.")
    c.hear("Undo that.")
    monkeypatch.setattr(platform, "check_design", lambda p: {"ready": False, "findings": [{"section": "Noise"}]})
    c.hear("That's all.")
    assert "Shall I save" in said(desk)[-1] and c.interview is None and not (HOME[0] / "DESIGN.md").exists()
    c.hear("Yes please.")
    text = (HOME[0] / "DESIGN.md").read_text()
    assert "## Claim\n\nCooking posts raise the score as much." in text and "Fifty" not in text
    assert said(desk)[-1].endswith("Still to do: Noise.")
    again, desk2, _ = jarvis()
    again.hear("let's continue my design")
    assert again.interview.at == 1 and "Welcome back" in said(desk2)[0]


def test_a_question_during_a_guide_is_answered_and_not_written_down():
    c, desk, model = jarvis("It is a comparison.")
    c.hear("Let's design something")
    c.hear("What is a control?")
    assert not c.interview.answers and "Experiment design" in model.sent[-1][-1]["content"]


MARIN = {"id": "marin", "open": [{"task": 1, "title": "Find the Evil Neuron", "url": "https://stationhouse.ai/marin/tasks/1"},
                                {"task": 2, "title": "Curate prompts", "url": "https://stationhouse.ai/marin/tasks/2"}],
         "mine": [{"task": 9, "title": "My task"}], "review": []}


def ready(c, monkeypatch):
    c.boards = [("CB", {"id": "cb", "open": [], "mine": [], "review": []}), ("Marin", MARIN)]
    c.learned.set()
    monkeypatch.setattr(platform, "full_task", lambda p, n: {"task": n, "title": "T", "state": "open", "owners": [], "description": f"About number {n}."})


def test_whats_open_comes_from_stationhouse_and_not_the_model(monkeypatch):
    c, desk, model = jarvis("no.")
    ready(c, monkeypatch)
    c.hear("What's open on Stationhouse?")
    assert rows(desk) == [["My task", "now"], ["Find the Evil Neuron", "todo"], ["Curate prompts", "todo"]] and not model.sent


@pytest.mark.parametrize("ask", ["Can you suggest specific tasks for me?", "What can I work on?", "Help me find a task", "Which task should I try?"])
def test_suggestions_start_with_the_person_and_not_a_script(monkeypatch, home, ask):
    c, desk, model = jarvis("You would collect prompts, which uses your writing.")
    ready(c, monkeypatch)
    c.hear(ask)
    assert not model.sent and c.walk is None and "What are you interested in" in said(desk)[-1]
    c.hear("I like writing and I have two hours")
    sent = model.sent[0][-1]["content"]
    assert "<person>I like writing and I have two hours</person>" in sent and "[2] Curate prompts" in sent and "My task" not in sent
    assert said(desk)[-3:-1] == ["The closest match I can see is Curate prompts.",
                                 "You would collect prompts, which uses your writing. It doesn't say how long it takes."]
    assert rows(desk) == [["Curate prompts", "todo"]] and said(desk)[-1].startswith("Want me to open it") and not home
    c.hear("tell me more about that one")
    assert "About number 2." in model.sent[2][-1]["content"] and said(desk)[-1] == "Want me to open it?"
    c.hear("yes please")
    assert home == ["https://stationhouse.ai/marin/tasks/2"] and c.walk is None
    c.hear(ask)  # it remembers, so it doesn't ask twice
    assert len(model.sent) == 4 and not companion.Companion(model, "g", desk, HOME[0]).about  # but not on disk, unless they say so
    c.hear("remember that")
    assert companion.Companion(model, "g", desk, HOME[0]).about == "I like writing and I have two hours"


def test_nothing_is_written_when_they_say_no():
    c, desk, _ = jarvis("Why?")
    c.hear("Help me design an experiment")
    c.hear("Cooking posts raise the score.")
    c.hear("I'm finished")
    c.hear("Um, what?")
    assert "yes or no" in said(desk)[-1]
    c.hear("No thanks.")
    assert not (HOME[0] / "DESIGN.md").exists() and c.keeping is None


def test_a_claim_the_task_does_not_make_is_dropped(monkeypatch):
    c, desk, model = jarvis("It is easy and takes two hours.")
    ready(c, monkeypatch)
    model.picked = {"tasks": [2, 2]}
    c.hear("Suggest something about data for a beginner")
    assert said(desk)[:-1] == ["Let me look at what's open.", "The closest match I can see is Curate prompts."]


def test_being_lost_leads_to_a_question_and_on_a_task_page_to_an_answer():
    c, desk, model = jarvis("Start by reading it.")
    c.hear("I'm confused, where should I begin?")
    assert "What are you interested in" in said(desk)[-1] and not c.about
    c.asking, c.address = False, "https://stationhouse.ai/marin/tasks/2"
    c.hear("Where should I start?")
    assert said(desk)[-1] == "Start by reading it."


def test_what_they_say_in_the_request_is_enough(monkeypatch):
    c, _, model = jarvis("[1] Find the Evil Neuron is close.")
    ready(c, monkeypatch)
    c.hear("Suggest a task about neurons for a beginner")
    assert len(model.sent) == 2


def test_yes_means_nothing_without_an_offer(home):
    c, _, model = jarvis("ok.")
    c.hear("Yeah")
    assert not home and not model.sent


def test_a_question_back_is_not_kept_as_an_interest():
    c, _, model = jarvis("ok.")
    c.asking = True
    c.hear("What do you mean by that?")
    assert not c.about and len(model.sent) == 1


def test_a_guide_looks_different_and_a_question_in_it_does_not():
    c, desk, model = jarvis("It is a project page.")
    desk.lines = [words("All projects"), MENU]
    c.hear("show me around")
    assert {"guiding": True} in desk.shown and "Showing you around" in desk.shown[-1]["label"]
    desk.shown.clear()
    c.hear("What is this page for?")
    talk = next(m for m in desk.shown if m.get("state") == "talking")
    assert talk["label"] == "Answering you" and any(m.get("guiding") is False for m in desk.shown)
    assert {"guiding": True} in desk.shown and "Showing you around" in desk.shown[-1]["label"]
    c.hear("stop")
    assert desk.shown[-1]["label"] == "" and any(m.get("guiding") is False for m in desk.shown[-3:])


def test_it_opens_by_asking_what_they_need():
    c, desk, model = jarvis()
    c.welcome()
    assert "What would you like help with?" in said(desk)[-1] and len(rows(desk)) == 6 and c.walk is None
    c.welcome()
    assert said(desk)[-1] == "What would you like help with?" and not model.sent


def test_words_added_while_thinking_change_the_question():
    c, desk, model = jarvis("ok.")
    c.busy.set()
    c.jarvis.words = lambda sound: "the second one"
    c.steer(None)
    assert c.stop.is_set() and c.added == "the second one"
    c.deaf_until, c.added = float("inf"), ""  # while it talks, it would only hear itself
    c.steer(None)
    assert not c.added


def test_captions_only_and_text_size_are_remembered():
    c, desk, _ = jarvis()
    c.stop.set()
    c.hear("Captions only please")
    c.hear("Make the text bigger")
    assert not desk.played
    again, desk2, _ = jarvis()
    assert (again.settings["aloud"], again.settings["font"]) == (False, 20) and {"font": 20} in desk2.shown


def test_the_checklist_is_not_read_back_as_part_of_the_page():
    c, desk, _ = jarvis()
    desk.lines = [["Tasks", .85, .15, .05, .02], ["Tasks", .3, .15, .05, .02]]
    assert len(c.look()[0]) == 3
    c.walk = guides.start_a_task(None)
    assert [line[1] for line in c.look()[0]] == [.3, 0]


def test_a_changed_screen_is_noticed(tmp_path):
    p = tmp_path / "a.bmp"
    p.write_bytes(bytes(54) + bytes(4_000_000))
    changed, first = desktop.screen_changed(str(p), None)
    assert changed and not desktop.screen_changed(str(p), first)[0]
    p.write_bytes(bytes(54) + b"\xff" * 400_000 + bytes(3_600_000))
    assert desktop.screen_changed(str(p), first)[0]


def test_the_voice_and_its_speed_can_be_changed():
    c, desk, model = jarvis("ok.")
    used = []

    class Natural:
        def save(self, text, path, name, speed):
            used.append((name, speed))
            desk.Helper("").ask(do="speak", to=path)
    model.voice = Natural()
    c.hear("Can you change your voice?")
    c.hear("Talk slower")
    assert used == [("Cozy", 1.0), ("Cozy", .85)] and not model.sent and len(desk.played) == 2


def test_the_windows_voice_steps_in():
    c, desk, _ = jarvis("Hello there.")
    c.hear("hello Jarvis")
    assert "speak" in desk.asked and len(desk.played) == 1


def test_stopping_an_answer_ends_it_and_does_not_hang():
    c, desk, _ = jarvis("One. Two. Three. Four. ", "Five.")
    desk.play = lambda *a: c.stop.set()
    c.hear("count")
    assert said(desk) == ["One."]


def test_a_tampered_voice_file_is_refused(monkeypatch, tmp_path):
    import io

    from stationhouse_jarvis import voice
    monkeypatch.setattr(voice, "FOLDER", tmp_path)
    monkeypatch.setattr(voice.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"not the model"))
    with pytest.raises(OSError):
        voice.fetch("voices-v1.0.bin")
    with pytest.raises(OSError):
        voice.fetch("language_model_q4.onnx")
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


@pytest.mark.parametrize("ask", ["Where is start my own?", "Jarvis, show me the Start my own button.", "point to start my own"])
def test_naming_something_on_the_screen_boxes_it_without_the_model(ask):
    c, desk, model = jarvis("no.")
    desk.buttons = [["Start my own", .69, .49, .12, .05], ["Settings", .9, .01, .02, .03]]
    c.hear(ask)
    assert not model.sent and [m["mark"] for m in desk.shown if m.get("mark")] == [{"x": .69, "y": .49, "w": .12, "h": .05}]
    c.hear("where's settings?")  # an icon: no words to read, but Windows knows its name
    assert not model.sent and desk.shown[-2]["mark"]["x"] == .9


def test_something_not_on_the_screen_goes_to_the_model_with_one_look():
    c, desk, model = jarvis("I can't see that here.")
    c.hear("where is the export menu?")
    assert len(model.sent) == 1 and desk.asked.count("read") == 1


def test_a_slow_window_does_not_hold_up_the_answer():
    c, desk, _ = jarvis("ok.")
    gate = threading.Event()
    c.controls.ask = lambda **m: gate.wait(5) and {"controls": [], "address": "x"}
    began = companion.time.monotonic()
    assert c._scan(.1)() == [] and c._scan()() == [] and companion.time.monotonic() - began < 1
    gate.set()


def task_board(monkeypatch, n=1):
    asked = []

    def full(project, number):
        asked.append((project, number))
        return {"task": number, "title": "Curate data", "state": "open", "owners": [], "description": "Collect 200 rows."}
    monkeypatch.setattr(platform, "full_task", full)
    row = {"task": 214, "title": "Curate data", "url": "https://stationhouse.ai/cb/tasks/214"}
    return asked, [(f"P{i}", {"id": f"p{i}", "open": [row], "mine": [], "review": []}) for i in range(n)]


def test_the_open_task_is_read_from_stationhouse_once(monkeypatch):
    c, desk, model = jarvis("ok.")
    asked, c.boards = task_board(monkeypatch)
    desk.address = "stationhouse.ai/cb/tasks/214?tab=files"
    c.hear("what does this ask for?")
    c.hear("how long is it?")
    assert asked == [("p0", 214)] and all("Collect 200 rows." in m[-1]["content"] for m in model.sent)
    desk.address = "example.com"
    c.hear("what does this ask for?")
    assert "<task>" not in model.sent[-1][-1]["content"]
    c.hear("explain task 214 to me")
    assert "Collect 200 rows." in model.sent[-1][-1]["content"]


def test_the_open_task_is_read_ahead_while_they_talk(monkeypatch):
    """The answer has to go on exactly from what was read, or reading ahead saves nothing."""
    c, desk, model = jarvis("ok.")
    read, model.prime = [], lambda messages: read.append(messages)
    _, c.boards = task_board(monkeypatch)
    c.library.find = lambda *a: "What the project says."
    desk.address = "stationhouse.ai/p0/tasks/214"
    c.boards[0][1]["open"][0]["url"] = "https://stationhouse.ai/p0/tasks/214"
    c.glance()
    until = time.monotonic() + 5
    while len(read) < 2 and time.monotonic() < until:
        time.sleep(.02)
    c.hear("what does this ask for?")
    screen, task = (m[-1]["content"].strip() for m in read)
    sent = model.sent[0][-1]["content"]
    assert "Collect 200 rows." in task and task.startswith(screen) and sent.startswith(task) and "What the project says." in sent


def test_a_task_number_in_two_projects_is_not_guessed(monkeypatch):
    c, _, model = jarvis("ok.")
    asked, c.boards = task_board(monkeypatch, 2)
    c.hear("explain task 214 to me")
    assert not asked and "<task>" not in model.sent[0][-1]["content"]


def test_an_unfinished_sentence_gets_time_to_go_on():
    c, _, _ = jarvis("ok.")
    assert c._more(.05) is False
    threading.Timer(.1, lambda: (setattr(c, "added", "the second one"), c.stop.set())).start()
    assert c._more(3) is True
    assert companion._UNFINISHED.search("Can you explain the") and companion._UNFINISHED.search("I want to...")
    assert not companion._UNFINISHED.search("Can you explain this?") and not companion._UNFINISHED.search("What does this ask for?")


def test_line_numbers_are_never_spoken():
    lines = [["Tasks", 0, 0, 0.1, 0.1]] * 3
    assert companion.aim("Look at the lines marked with [1], [2], and [3].", lines)[0] == "Look at this."
    assert companion.aim("It has 74 tasks, listed at line [2].", lines)[0] == "It has 74 tasks, listed."
    assert companion.aim("[2] Open Tasks.", lines)[0] == "Open Tasks."
    assert companion.aim("You can look at line 2 of the screen to see more.", lines)[0] == "You can look here to see more."
    assert companion.aim("Line 2 starts a task.", lines)[0] == "This starts a task."
    assert companion.aim("You can see it on line 2.", lines) == ("You can see it.", {"x": 0, "y": 0, "w": 0.1, "h": 0.1})


def test_only_the_window_in_use_is_read():
    c, desk, _ = jarvis("ok.")
    desk.front_window = lambda: (0, 0, 0.5, 1)
    c.worker.ask = lambda **m: {"lines": [["Here", 0.1, 0.1, 0.1, 0.1], ["Behind", 0.8, 0.1, 0.1, 0.1]]}
    assert [x[0] for x in c._read("none.bmp")] == ["Here"]


def test_the_words_named_beat_a_wrong_number():
    lines = [["Related tasks", 0, 0, 0.1, 0.1], ["Claim this task", 0.5, 0.5, 0.1, 0.1]]
    assert companion.aim('[1] Click "Claim this task" to start.', lines)[1]["x"] == 0.5
    assert companion.aim("[1] is where the others are.", lines) == ("This is where the others are.", {"x": 0, "y": 0, "w": 0.1, "h": 0.1})


def test_it_never_listens_without_a_pause_key():
    c, desk, model = jarvis("ok.")
    model.warm = lambda: None
    c._learn = lambda: None
    c.listen = lambda: pytest.fail("listened")
    desk.pause_key = lambda pressed, chosen, typed: chosen(None)
    desk.escape_twice = lambda *a: None
    c.run()
    assert desk.shown[-1]["state"] == "paused"


def test_talking_over_it_is_noticed_but_its_own_voice_is_not():
    own = [.02, .04, .03, .05, .01] * 40
    i = companion.Interrupt()
    assert not any(i.add(b"x", v) for v in own)
    assert any(i.add(b"x", v) for v in [.25] * 6) and len(i.recent) == 10
    quiet = companion.Interrupt()  # a laptop that filters out its own speakers
    assert not any(quiet.add(b"x", v) for v in [.001] * 100 + [.3, .3])  # a click
    assert any(quiet.add(b"x", v) for v in [.05] * 6)


def moves(c, desk, answer=None):
    done = []
    look = c.controls.ask

    def ask(**m):
        if "do" not in m:
            return look(**m)
        done.append({k: v for k, v in m.items() if k != "window"})
        return answer or {"ok": True, "moved": True}
    c.controls.ask = ask
    return done


@pytest.mark.parametrize("say,to", [("Scroll down.", "down"), ("can you scroll down a bit", "down"), ("Scroll up please", "up"), ("scroll", "down"),
                                    ("go to the top", None), ("scroll to the bottom", "bottom"), ("scroll all the way up", "up"), ("keep scrolling", "down"),
                                    ("page down", "down")])
def test_scrolling_is_quick_and_silent(say, to):
    c, desk, model = jarvis("no.")
    done = moves(c, desk)
    c.hear(say)
    if to:
        assert done == [{"do": "scroll", "to": to}] and not desk.played and not model.sent
        assert desk.shown[-1]["label"].startswith("Scrolled")


def test_opening_a_page_uses_the_link_on_the_screen_then_the_project(home):
    c, desk, model = jarvis("no.")
    done = moves(c, desk)
    c.boards = [("Marin Neuron Hunt", {"id": "marin", "open": [], "mine": [], "review": []})]
    desk.lines = [MENU]
    c.hear("open the Tasks tab")
    assert done == [{"do": "open", "name": "Tasks"}] and desk.shown[-1]["label"] == "Opened Tasks" and not home
    c.hear("Go to Marin neuron hunt")
    c.hear("open Stationhouse")
    assert home == ["https://stationhouse.ai/marin/tasks", guides.SITE] and not model.sent
    c.hear("go back")
    assert done[-1] == {"do": "back"}


@pytest.mark.parametrize("say", ["click start my own", "Open claim this task", "click on submit review", "press"])
def test_buttons_that_change_something_are_never_pressed(say):
    c, desk, _ = jarvis("no.")
    done = moves(c, desk)
    c.hear(say)
    assert not done


def test_the_box_moves_with_the_page_and_goes_when_its_words_do(monkeypatch):
    c, desk, _ = jarvis("ok.")
    c.lines, c.marked = [list(x) for x in LINES], dict(zip("xywh", LINES[1][1:]))
    seen = iter([(True, b""), (True, b""), (True, b""), (True, b"")])
    desk.screen_changed = lambda p, b: next(seen, (False, b""))
    monkeypatch.setattr(companion.time, "sleep", lambda s: threading.Event().wait(.02))
    pages = iter([[["Start my own", .7, .2, .1, .03]], [["Other", .1, .1, .1, .03]]])
    c._read = lambda shot: next(pages)
    c._keep_box(0, .3)
    assert [m for m in desk.shown if "mark" in m or "unmark" in m][-2:] == [{"mark": {"x": .7, "y": .2, "w": .1, "h": .03}}, {"unmark": True}]


ROUTES = [(part.split("\n")[0], s) for part in Path(__file__).with_name("everyday_words.txt").read_text().strip()[2:].split("\n\n# ")
          for s in part.split("\n")[1:]]


@pytest.mark.parametrize("route,say", ROUTES)
def test_everyday_words_go_to_the_right_place(monkeypatch, route, say):
    c, _, _ = jarvis("ok.")
    went = []
    monkeypatch.setattr(c, "answer", lambda t: went.append("answer"))
    monkeypatch.setattr(c, "suggest", lambda t: went.append("suggest"))
    monkeypatch.setattr(c, "begin_walk", lambda: went.append("walk"))
    monkeypatch.setattr(c, "begin", lambda i: went.append("design" if "design" in i.title.lower() else "review"))
    monkeypatch.setattr(c, "today", lambda: went.append("today"))
    monkeypatch.setattr(c, "check", lambda: went.append("check"))
    c.boards = [("Marin", MARIN)]
    monkeypatch.setattr(c, "welcome", lambda again=False: went.append("help"))
    c.hear(say)
    assert went == [route]


def test_typing_works_with_the_microphone_off():
    c, desk, model = jarvis("ok.")
    c.paused, desk.typed = True, "What is a control?"
    c._typed()
    assert c.heard.get_nowait() == "What is a control?" and c.busy.is_set() and c.front == 7
    c.busy.clear()
    desk.typed = ""  # Esc
    c._typed()
    assert c.heard.empty() and not c.busy.is_set() and c.front is None


@pytest.mark.parametrize("say,start", [("Can you claim the first task for me?", "That one is yours"), ("Please submit my review for me", "That one is yours"),
                                       ("Can you write my review for me?", "That part has to be"), ("Do my experiment design", "That part has to be")])
def test_what_only_they_may_do_gets_a_clear_answer(say, start):
    c, desk, model = jarvis("SKIP")
    c.hear(say)
    assert said(desk)[-1].startswith(start) and not model.sent


def test_a_length_of_time_nobody_gave_is_left_out():
    c, desk, _ = jarvis("It is a reading task. It usually takes a few hours.")
    c.hear("What does this ask for?")
    assert said(desk) == ["It is a reading task."]


def test_spoken_line_numbers_are_left_out():
    assert companion.aim("You can see these on lines two, three, and four of the screen.", [])[0] == "You can see these."


@pytest.mark.parametrize("raw,words", [("You claim the task at [4] to join.", "You claim the task here to join."), ("The results are shown through [2].", "The results are shown here."),
                                       ("[2] and [3] show that it helps.", "These show that it helps.")])
def test_places_in_a_sentence_stay_readable(raw, words):
    assert companion.aim(raw, [])[0] == words


def test_guesses_about_code_and_time_need_words_on_the_page():
    c, desk, model = jarvis("No, you never need to code.")
    c.hear("Do I need to code for this?")
    assert said(desk)[-1].startswith("I can't see that on this page") and not model.sent


@pytest.mark.parametrize("raw,words", [("You find that definition on line [2].", "You find that definition here."), ("It is at line number 3 of your screen.", "It is here."),
                                       ("According to [2] on the screen, it helps.", "According to your screen, it helps.")])
def test_lines_become_plain_words(raw, words):
    assert companion.aim(raw, [])[0] == words


def test_a_quiet_voice_is_heard_and_can_interrupt():
    p = companion.Phrases()
    out = [p.add(b"x", 0.00015) for _ in range(40)] + [p.add(b"v", 0.004) for _ in range(20)] + [p.add(b"x", 0.00015) for _ in range(20)]
    assert any(out)
    i = companion.Interrupt()
    assert not any(i.add(b"e", 0.001 + 0.001 * (n % 3)) for n in range(200))
    assert any(i.add(b"v", 0.012 if n % 4 else 0.004) for n in range(30))


def test_a_long_first_sentence_starts_early():
    assert list(companion.sentences(iter(["A control is a comparison, where the thing ", "tested is left out. It helps."]), soon=True)) == [
        "A control is a comparison,", "where the thing tested is left out.", "It helps."]
    assert list(companion.sentences(iter(["Yes. It helps, and so on."]), soon=True)) == ["Yes.", "It helps, and so on."]


def test_a_cut_off_question_waits_even_with_a_question_mark():
    assert companion._UNFINISHED.search("Can you explain what a?") and not companion._UNFINISHED.search("What is this for?")


RESULT = [[t, .1, .1 + i * .05, .4, .02] for i, t in enumerate([
    "Results", "Every claim needs a control and a baseline", "We found the neuron rises for honest answers", "Random neurons (control): 65%",
    "n = 200 prompts", "Limits: one model, one seed"])]


def test_checking_a_result_marks_its_parts_and_names_the_gap():
    c, desk, model = jarvis("nothing")
    c.look = lambda: (RESULT, None)
    c.hear("Check this result")
    marks = [m["marks"] for m in desk.shown if m.get("marks")][-1]
    assert [m["name"] for m in marks] == ["Claim", "Control", "Size", "Limits"] and marks[0]["y"] == pytest.approx(.2)
    assert "I can't see a baseline in this part of the page." in said(desk)[-1] and not model.sent


def test_a_page_without_a_result_is_not_checked():
    assert guides.parts_of_a_result(RESULT[:2]) == {}


def test_the_words_come_before_the_voice():
    c, desk, _ = jarvis("ok.")
    c.settings["aloud"] = True
    seen = []
    c._voice = lambda words, path: (seen.append(said(desk)[-1:]), (None, 0))[1]
    c.say("Right here.", None)
    assert seen == [["Right here."]] and said(desk).count("Right here.") == 1


def test_only_a_whole_command_is_done_early():
    import queue
    c, _, _ = jarvis("ok.")
    box = queue.Queue()
    box.put(([["Tasks", .1, .1, .1, .02]], None))
    c.early = (0, box)
    for text, now in (("Scroll down.", True), ("Stop.", True), ("Where is Tasks?", True), ("Where is the", False), ("Where is Overview?", False),
                      ("What does a control mean?", False), ("Open Tasks", False)):
        assert c._clear_command(text) is now, text


def test_projects_are_read_side_by_side_and_keep_their_order(monkeypatch):
    c, _, _ = jarvis("ok.")
    together = threading.Barrier(2, timeout=5)  # opens only when two are being read at the same time

    def board(project):
        if project in ("a", "b"):
            together.wait()
        if project == "c":
            raise platform.StationhouseError("an older project")
        return {"open": [], "mine": [], "review": []}
    monkeypatch.setattr(platform, "projects", lambda: {"items": [{"id": i, "title": i.upper()} for i in "abcd"]})
    monkeypatch.setattr(platform, "board", board)
    read, done = [], threading.Event()
    c.library.read = lambda project, title: (project in "ab" and together.wait(), read.append((project, title)), len(read) == 4 and done.set())
    c._learn()
    assert [b["id"] for _, b in c.boards] == ["a", "b", "d"] and c.notes.index("A:") < c.notes.index("B:") < c.notes.index("D:") and not c.trouble
    assert done.wait(5) and sorted(read) == [("a", "A"), ("b", "B"), ("c", "C"), ("d", "D")]  # one without a board still has pages


class Brain:
    """A computer that has no AI yet."""

    def __init__(self, works=True):
        self.doing, self.part, self.trouble, self.there, self.got, self.works = "", 0.0, "", False, 0, works

    def has_model(self):
        return self.there

    def can(self):
        return True

    def get(self):
        self.got += 1
        self.there, self.trouble = self.works, "" if self.works else "The download stopped."
        return self.works


def without_ai(agree, works=True):
    c, desk, model = jarvis("ok.")
    c.brain, desk.agree = Brain(works), agree
    model.online = type("O", (), {"talking": False})()
    model.wake_model = lambda: None
    return c, desk


def until(true):
    end = time.monotonic() + 5
    while not true() and time.monotonic() < end:
        time.sleep(0.02)
    return true()


def test_its_ai_is_fetched_only_after_a_press_on_the_card():
    c, desk = without_ai(agree=False)
    c.settle_in()
    assert "3.4 GB" in desk.cards[0]["detail"] and c.brain.got == 0
    c.settle_in()  # the next start doesn't ask again
    assert len(desk.cards) == 1
    desk.agree = True
    c.hear("Set up your AI, please.")
    assert len(desk.cards) == 2 and until(lambda: any("My AI is ready" in s for s in said(desk))) and c.brain.got == 1


def test_a_failed_download_says_why_and_how_to_go_on():
    c, desk = without_ai(agree=True, works=False)
    c.settle_in()
    assert until(lambda: any("The download stopped." in s and "set up your AI" in s for s in said(desk)))


def test_talking_about_models_does_not_start_a_download():
    c, desk = without_ai(agree=True)
    for words in ("How do I set up the model in this task?", "What is an AI model?", "Download the model weights"):
        assert not companion._SETUP.search(words)
    c.brain.there = True
    c.settle_in()
    assert not desk.cards and not said(desk)


def test_a_long_talk_never_sends_more_than_the_model_can_read():
    """It would lose the rules at the start without saying so."""
    c, _, _ = jarvis("ok.")
    c.history = [{"role": r, "content": "word " * 160} for r in ("user", "assistant")] * 3
    lines = [["some words on the screen", .1, .1, .1, .1]] * 300
    sent = c._messages(lines, None, "<task>first</task>" + "page " * 3000 + "What is my question?")
    assert sum(len(m["content"]) for m in sent) <= companion.MOST_SENT + 10
    assert "<task>first" in sent[-1]["content"] and sent[-1]["content"].endswith("What is my question?")
    ahead = c._messages(lines, None, "<task>first</task>")  # what is read ahead has to be the start of it
    assert ahead[:-1] == sent[:-1] and sent[-1]["content"].startswith(ahead[-1]["content"])
    assert len(c._messages([["Hi", 0, 0, 1, 1]], None, "Short?")) == 8
