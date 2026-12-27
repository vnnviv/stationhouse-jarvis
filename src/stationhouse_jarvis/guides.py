"""Step-by-step help for Stationhouse research, shown as a checklist on the screen.

A Walk points at real buttons and moves on when the page changes. An Interview asks one question at a time and
writes down the person's own words. Neither one needs the language model to know what comes next.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

SITE = "https://stationhouse.ai/projects"


@dataclass
class Step:
    title: str   # on the checklist
    say: str
    find: tuple = ()  # the words to box, best first
    here: tuple = ()  # all of these are on the page once this step is the one to do


@dataclass
class Walk:
    title: str
    steps: list
    at: int = -1

    def place(self, lines: list) -> int | None:
        """The furthest step the page has reached, or None when this isn't a Stationhouse page."""
        reached = [i for i, s in enumerate(self.steps) if all(locate(lines, (w,)) for w in s.here)]
        return max(reached, default=None)


@dataclass
class Interview:
    title: str
    file: str
    stages: list  # (name, question)
    hello: str
    answers: dict = field(default_factory=dict)
    at: int = 0

    @property
    def stage(self) -> str:
        return self.stages[self.at][0]

    @property
    def question(self) -> str:
        return self.stages[self.at][1]

    def add(self, words: str) -> None:
        self.answers.setdefault(self.stage, []).append(words)

    def undo(self) -> bool:
        return bool(self.answers.get(self.stage)) and bool(self.answers[self.stage].pop())

    def first_gap(self) -> int:
        return next((i for i, (name, _) in enumerate(self.stages) if not self.answers.get(name)), len(self.stages) - 1)

    def text(self) -> str:
        parts = [f"# {self.title}"]
        for name, _ in self.stages:
            own = re.sub(r"^#", r"\\#", " ".join(self.answers.get(name, [])), flags=re.M)
            parts.append(f"## {name}\n\n{own}".rstrip())
        return "\n\n".join(parts) + "\n"


def start_a_task(project: str | None) -> Walk:
    return Walk("Start a task", [
        Step("Pick a project", f"Pick a project. {project} has the most open tasks right now." if project else "Pick a project that interests you.",
             tuple(filter(None, [project, "All projects"])), ("All projects",)),
        Step("Open its tasks", "Now open Tasks to see what the project needs.", ("Tasks",), ("Tasks", "Polls")),
        Step("Show open ones", "Press Open to claim. That hides everything that's finished or taken.", ("Open to claim",), ("Open to claim", "Propose a task")),
        Step("Choose one", "Each of these is free to start. Read one that interests you, and when you're sure, press Start my own just once. Each press makes another copy. "
             "Ask me to explain any of them first.", ("Start my own",), ("Start my own",)),
    ])


def design() -> Interview:
    return Interview("Experiment design", "DESIGN.md", [
        ("Claim", "What do you expect to be true? Say one sentence that an experiment could prove wrong."),
        ("Unit and metric", "What single thing are you counting, how many of them, and what number will you report?"),
        ("Controls", "What simple method could score well by accident? And what comparison differs in exactly one way?"),
        ("Data", "Which exact version of the data will you use, and how do you keep the test data separate?"),
        ("Noise", "If you ran this twice, how much would the number move? How will you find out?"),
        ("Readout", "Before you run it, which result means yes, and which result means no?"),
    ], "Let's design your experiment. Talk it through, and I'll write down your own words. Say next when a step is done.")


def review() -> Interview:
    return Interview("Review notes", "REVIEW-NOTES.md", [
        ("What it claims", "In your own words, what does this work say is true?"),
        ("Fair comparison", "What is the result compared with? Do the two sides differ in exactly one way?"),
        ("Clean data", "Could the model have seen the test data before, or did the data change partway?"),
        ("Luck", "How many examples and repeats are there? Could this be chance?"),
        ("Decided first", "Did they say what would count as a yes before they ran it?"),
        ("Your question", "What one question would you ask the author?"),
    ], "Let's review this together. I'll ask six questions and keep your answers as notes. I won't post anything.")


def segments(lines: list) -> list:
    """Split a line where there's a wide gap. A menu such as 'Overview  Tasks  Results' is read as a single line."""
    out = []
    for line in lines:
        words = line[5] if len(line) > 5 else None
        if not words:
            out.append(line[:5])
            continue
        group = [words[0]]
        for a, b in zip(words, words[1:]):
            # Widths are shares of the screen's width and heights of its height, so allow for a wide screen.
            if b[1] - (a[1] + a[3]) > 0.5 * max(a[4], b[4]) or b[1] < a[1]:
                out.append(_join(group))
                group = []
            group.append(b)
        out.append(_join(group))
    return out


def _join(words: list) -> list:
    x, y = min(w[1] for w in words), min(w[2] for w in words)
    return [" ".join(w[0] for w in words), x, y, max(w[1] + w[3] for w in words) - x, max(w[2] + w[4] for w in words) - y]


def with_controls(lines: list, controls: list, extra: int = 25) -> list:
    """Give each button its true edges, and add the ones that have no readable words, such as icons."""
    lines = [line[:5] for line in lines]
    added = []
    for name, x, y, w, h in controls:
        name = " ".join(name.split())
        if not _plain(name) or len(name) > 80 or w * h > 0.2 or not (0 <= x and x + w <= 1.001 and 0 <= y and y + h <= 1.001):
            continue
        inside = [i for i, (_, a, b, c, d) in enumerate(lines) if x <= a + c / 2 <= x + w and y <= b + d / 2 <= y + h]
        same = [i for i in inside if _plain(lines[i][0]) == _plain(name)]
        if same:
            lines[same[0]] = [lines[same[0]][0], x, y, w, h]
        elif not inside and len(added) < extra and [name, x, y, w, h] not in added:
            added.append([name, x, y, w, h])
    return lines + added


def _plain(text: str) -> str:
    return re.sub(r"[^\w ]+", "", text).strip().lower()


def locate(lines: list, names: tuple) -> dict | None:
    """The box of the first name that is on the screen: exactly, or with a little around it such as a count."""
    for name in names:
        want = _plain(name)
        for fits in (lambda t: t == want, lambda t: want in t and len(t) <= len(want) + 6):
            for line in lines:
                if fits(_plain(line[0])):
                    return dict(zip("xywh", line[1:5]))
    return None


# What to look for in a result: (how to say it, what it is, the question to ask when it isn't there, the words that show it).
PARTS = {
    "Claim": ("the claim", "what they say they found", "What exactly is being claimed?",
              r"\b(we (find|found|show|claim)|claims?|result|finding|conclu\w+|suggests?|improve[sd]?|increase[sd]?|caus(e|es|ed))\b"),
    "Control": ("a control", "the same test without the key part", "Ask what happened when the key part was left out.",
                r"\bcontrols?\b|\bplacebo\b|\brandom (neurons?|features?|directions?|prompts?)\b|\bshuffled\b"),
    "Baseline": ("a baseline", "the ordinary score to compare with", "Ask what the ordinary score is without any change.",
                 r"\bbaselines?\b|\b(neuron|steering|feature) (is )?off\b|\bunmodified\b|\bwithout (steering|the neuron|any change)\b"),
    "Size": ("how much was tested", "how many tries or examples", "Ask how many examples were tested.",
             r"\bn\s*=\s*\d|\b\d[\d,]*\s+(\w+\s+)?(prompts|samples|examples|runs|seeds|trials|tries|sentences|questions|participants)\b"),
    "Limits": ("the limits", "what the result does not show", "Ask what this result does not show.",
               r"\blimits?\b|\blimitations?\b|\bcaveats?\b|\bonly tested\b|\bone (model|seed)\b|\bmay not (hold|generali[sz]e)\b"),
}
_ADVICE = re.compile(r"\b(every|needs?|must|should|require[sd]?|please|how to|remember)\b", re.I)  # advice about controls is not a control


def parts_of_a_result(lines: list) -> dict:
    """Which parts of a sound result are on the screen, and where. A menu word such as 'Results' doesn't count, and no line counts twice."""
    found, used = {}, set()
    for name in ("Size", "Limits", "Control", "Baseline", "Claim"):  # the most telling words first
        for i, line in enumerate(lines):
            text = line[0]
            if i in used or _ADVICE.search(text) or (len(text.split()) < 4 and not re.search(r"\d", text)):
                continue
            if re.search(PARTS[name][3], text, re.I):
                found[name] = dict(zip("xywh", line[1:5]))
                used.add(i)
                break
    return found
