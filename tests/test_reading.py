"""Reading a paper from pictures of the screen, with made-up screens."""
import time
from pathlib import Path

import pytest
from test_companion import home, jarvis, said  # noqa: F401
from test_research import session, studying, talk  # noqa: F401

from stationhouse_jarvis import companion, reading, research

WORDS = "models prompts answers people tests scores papers tasks labels errors".split()


def sentence(n):
    return f"Number {n} says that {WORDS[n % 10]} and {WORDS[n * 7 % 10]} change after step {n * 13}."


def page(columns, first=0, top=0.0, rows=30):
    """The lines of one page: text, left, top, width, height."""
    return [(sentence(first + c * rows + r), .1 + c * .41, top + r * .03, .37 if columns == 2 else .7, .018) for c in range(columns) for r in range(rows)]


def screens(rows, step=.6, stays=()):
    y, end = 0.0, max(r[2] for r in rows)
    while y <= end:
        yield [*stays, *([t, x, top - y + .06, w, h] for t, x, top, w, h in rows if 0 <= top - y <= .84)]
        y += step


def read(rows, name="", **how):
    paper = reading.Paper(name)
    for lines in screens(rows, **how):
        paper.add([list(line) for line in lines])
    return paper


def test_screens_that_overlap_become_one_text():
    paper = read(page(1, rows=90))
    assert paper.lines() == [sentence(n) for n in range(90)]


def test_two_columns_are_read_one_after_the_other_on_every_page():
    title = ("A wide title that stands above both of the columns", .15, 0, .7, .03)
    paper = read([title, *page(2, top=.05), *page(2, first=60, top=1.1)])
    assert paper.lines() == [title[0], *(sentence(n) for n in range(120))]


def test_what_stays_still_is_the_window_and_not_the_paper():
    bar = [["File Edit View and other buttons", .02, .005, .3, .02], ["Reading your paper", .4, .96, .2, .02]]
    lines = read(page(1, rows=90), stays=bar).lines()
    assert lines == [sentence(n) for n in range(90)]


def test_a_part_that_was_skipped_leaves_the_rest_in_order():
    paper, rows = reading.Paper(), page(1, rows=100)
    parts = list(screens(rows))
    for lines in (parts[0], parts[3], parts[4]):
        paper.add(lines)
    got = paper.lines()
    assert got == sorted(got, key=lambda t: int(t.split()[1])) and got[0] == sentence(0) and got[-1] == sentence(99)


def test_going_back_up_adds_nothing_twice():
    paper, rows = reading.Paper(), page(1, rows=90)
    parts = list(screens(rows))
    for lines in (*parts, *reversed(parts)):
        paper.add(lines)
    assert paper.lines() == [sentence(n) for n in range(90)]


def test_other_windows_are_left_out():
    paper = reading.Paper()
    paper.add([["A private message in another window", .8, .3, .15, .02], ["A line of the paper itself", .1, .3, .4, .02]], (0, 0, .7, 1))
    assert paper.lines() == ["A line of the paper itself"]


def test_the_title_is_the_big_print_and_otherwise_the_window():
    big = [("Do kind words help", .2, 0, .5, .035), ("Chatbots?", .3, .045, .2, .035), ("Ann One, Bo Two, Cy Three", .2, .075, .4, .03)]
    assert read([*big, *((t, x, y + .1, w, h) for t, x, y, w, h in page(1))]).title() == "Do kind words help Chatbots?"
    for name in ("kind-words.pdf - Personal - Microsoft\u200b Edge", "kind-words.pdf - Google Chrome", "kind-words.pdf - Adobe Acrobat Reader (64-bit)", "kind-words.pdf and 3 more pages - Personal - Microsoft Edge"):
        assert read(page(1), name).title() == "kind-words"


def test_the_link_comes_from_the_paper():
    rows = [("arXiv:2510.04950v1 [cs.CL] 6 Oct 2025", .1, 0, .4, .02), *((t, x, y + .1, w, h) for t, x, y, w, h in page(1))]
    source = read(rows).source()
    assert source["url"] == "https://arxiv.org/abs/2510.04950" and source["mine"] and source["whole"]
    assert read(page(1)).source()["url"] == ""


class Judge:
    """Says that every sentence with 'polite' in it answers the question."""

    def choose(self, messages, form, limit=80):
        raise RuntimeError("no model in this test")


def paper(title="Kind words", text="Polite prompts raised the scores by 4 points in our test of 250 questions."):
    return {"where": "Paper", "title": title, "url": "", "date": "", "about": "read from your screen", "text": text, "whole": text, "doi": "", "mine": True}


def test_a_paper_read_before_the_question_is_kept_and_can_be_forgotten():
    s = research.Session(Judge())
    s.add_read(paper())
    s.add_read(paper(title="Kind  words."))
    assert [p["words"] for p in s.state()["mine"]] == [14]
    s.drop_mine()
    assert s.state()["mine"] == []


def opened(c, desk, rows, moves=True):
    """A paper on the stand-in screen, which Jarvis can scroll or not."""
    parts, at = [[list(line) for line in lines] for lines in screens(rows)], [0]
    desk.much, desk.lines = False, parts[0]

    def move(limit=4, **what):
        if not moves:
            return {"ok": False}
        before, at[0] = at[0], 0 if what["to"] == "top" else min(at[0] + 1, len(parts) - 1)
        desk.lines = parts[at[0]]
        return {"ok": True, "moved": at[0] != before}
    c._do = move
    return parts


@pytest.mark.parametrize("words", ["Read this paper", "Can you read the PDF on my screen?", "Jarvis, read the paper I have open", "look at this PDF for me", "Read what's on my screen", "read along with me", "Read the paper on my screen please"])
def test_asking_to_read_the_open_paper(words):
    assert companion._READ_SCREEN.match(words)


@pytest.mark.parametrize("words", ["read paper 2", "Read that again", "What does this paper say?", "read the quotes", "look at this button", "Is this paper any good?"])
def test_other_words_do_not_start_the_reading(words):
    assert not companion._READ_SCREEN.match(words)


def test_the_open_paper_is_read_to_its_end_and_answers_questions():
    c, desk, model = jarvis("It says so.")
    rows = page(1, rows=120)
    rows[110] = ("We asked 312 students about their homework habits.", *rows[110][1:])
    opened(c, desk, rows)
    c.hear("Read this paper")
    assert "I've read kind-words" in " ".join(said(desk))
    assert not list(Path(c.folder.name).glob("*.bmp"))
    c.hear("How many students did they ask about homework?")
    sent = model.sent[-1][-1]["content"]
    assert "312 students" in sent and "<screen>" not in sent
    c.front = 99  # another window
    c.hear("How many students did they ask about homework?")
    assert "<screen>" in model.sent[-1][-1]["content"]


def test_a_window_that_cannot_be_moved_is_read_along():
    c, desk, _ = jarvis("x")
    parts = opened(c, desk, page(1, rows=90), moves=False)
    c.hear("Read this paper")
    assert "own pace" in " ".join(said(desk)) and c.along
    c.busy.clear()
    for lines in parts:
        desk.lines = lines
        time.sleep(1)
    c.hear("I'm done")
    assert c.along is None and sentence(89) in c.paper["text"]


def test_an_empty_screen_is_not_called_a_paper():
    c, desk, _ = jarvis("x")
    opened(c, desk, [("Hello", .1, .1, .1, .02)])
    c.hear("Read this paper")
    assert "couldn't find a paper" in " ".join(said(desk)) and c.paper is None


def test_the_open_paper_joins_the_research(studying, tmp_path):  # noqa: F811
    c, desk, s = studying
    rows = page(1, rows=60)
    rows[20] = ("In our own test, random neurons change 40 of 100 answers.", *rows[20][1:])
    opened(c, desk, rows)
    c.hear("Read this paper")
    assert any(x.get("mine") for x in s.sources) and any("our own test" in q["quote"] for q in s.quotes)
    assert "read from my screen, so check the words" in s.text()
