"""What Jarvis has read about the Stationhouse projects, and how it finds the part that answers a question.

The language model itself isn't changed. Jarvis reads every project's own pages each time it starts, and gives the
model the few passages that fit the question. That keeps answers current and tied to what a project really says.
"""
from __future__ import annotations

import math
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from . import platform

_COMMON = set("a an and are as at be been but by can could did do does for from had has have how i if in into is it its me my of on or our out so than that the their "
              "them then there these they this those to up us was we were what when where which who why will with would you your about please tell explain jarvis "
              "stationhouse station house project projects mean means work works".split())

# Parts of a project's page that tell where to go or what to read. They are not evidence for anything.
_NO_EVIDENCE = re.compile(r"reading|resources|going further|start here|how to contribute|how it runs|links|get involved|questions\?", re.I)

# What people ask in their own words, and the headings that answer it.
_KINDS = [(re.compile(q, re.I), re.compile(h, re.I)) for q, h in (
    (r"\bwho\b.*\bfor\b", r"who it"),
    (r"\b(what('s| is| are| does)|about|purpose|goal|question)\b", r"research question|why this project|^About$"),
    (r"\b(why|matters?|important|point of)\b", r"why this project|research question"),
    (r"\b(start|begin|beginners?|new|first|easy|easiest)\b", r"start here|how to contribute"),
    (r"\b(contribute|help|join|take part|get involved|do i)\b", r"how to contribute|start here"),
    (r"\b(runs?|rules?|guidelines?|review(ed|ers?|s)?|how does|organi[sz]ed|allowed)\b", r"how it runs|how to contribute"),
    (r"\b(plan|phases?|next|stages?|roadmap|milestones?)\b", r"plan|phase"),
    (r"\b(read|papers?|reading|resources?|learn)\b", r"reading list|resources"),
    (r"\b(find|found|findings?|results?|discover(ed)?|learned|shown)\b", r"finding|latest update"),
    (r"\b(latest|news|recent(ly)?|updates?|changed|moved|happening)\b", r"latest update|moved"))]


def _without_links(text: str) -> str:
    """Keep the words of a link and drop its address, which would match questions by accident."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)\s]*(?:\s+\"[^\"]*\")?\)", r"\1", text)
    return re.sub(r"\(?https?://[^\s)]+\)?", "", text)


def _words(text: str) -> list:
    """Plain word stems, so that 'controls' finds 'control'."""
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w not in _COMMON and len(w) > 1:
            w = re.sub(r"(ies|ing|ed|es|s)$", "", w) if len(w) > 4 else w.rstrip("s") if len(w) == 4 else w
            w = w.rstrip("e") if len(w) > 3 else w  # so that "tune" finds "tuned"
            out.append(re.sub(r"ac$", "at", w.rstrip("y")) if len(w) > 4 else w)  # "conspiracies" and "conspiracy", "accuracy" and "accurate"
    return out


def passages(text: str, size: int = 700) -> list:
    """Cut a page at its headings and paragraphs. Returns (heading, words) pairs."""
    out, head, held = [], "", ""

    def keep():
        nonlocal held
        if held.strip():
            out.append((head, held.strip()))
        held = ""

    for block in re.split(r"\n\s*\n|\n(?=#)", text):
        if m := re.match(r"#+\s*(.+)", block.strip()):
            keep()
            head, block = m[1].strip(" #*"), block.strip()[m.end():]
        for piece in re.findall(rf".{{1,{size}}}(?:\s|$)", block.strip(), re.S):
            if len(held) + len(piece) > size:
                keep()
            held += piece.strip() + "\n"
    keep()
    return out


def closest(words: str, texts: list, least: int = 2) -> list:
    """Which texts share the most telling words with these, best first. A word that most of them use tells nothing."""
    bags = [set(_words(t)) for t in texts]
    seen = Counter(w for bag in bags for w in bag)
    want = {w for w in _words(words) if len(texts) < 4 or seen[w] <= len(texts) / 2}
    scored = [(sum(math.log(1 + len(texts) / seen[w]) for w in want & bag), -i) for i, bag in enumerate(bags) if len(want & bag) >= least]
    return [-i for _, i in sorted(scored, reverse=True)]


class Library:
    def __init__(self):
        self.pages: list = []  # (project title, what it is, text, its words)
        self.names: dict = {}  # words of a project's name to its title
        self.links: dict = {}  # a project's title to its page
        self.cards: list = []  # findings, each with a link

    def add(self, project: str, kind: str, text: str) -> None:
        for head, words in passages(_without_links(text)):
            self.pages.append((project, f"{kind}: {head}" if head else kind, words, Counter(_words(f"{head} {head} {kind} {words}"))))

    def _findings(self, title: str, project: str) -> str:
        cards = [c for c in platform.research(project, 900)["items"] if c["finding"]]
        self.cards += [{**c, "project": title} for c in cards if str(c.get("url", "")).startswith("https://")]
        return "\n\n".join(c["finding"] for c in cards)

    def read(self, project: str, title: str) -> None:
        """Everything a project says about itself: its purpose and rules, its latest news and what it found."""
        self.links[title] = f"https://stationhouse.ai/{project}"
        self.names[title] = set(_words(title)) | set(_words(project.replace("-", " ")))
        for kind, get in (("About", lambda: platform.about(project)),
                          ("Latest update", lambda: "{title}\n{text}".format(**(platform.latest_update(project)["update"] or {"title": "", "text": ""}))),
                          ("Finding", lambda: self._findings(title, project))):
            try:
                self.add(title, kind, get())
            except platform.StationhouseError:
                continue  # some projects have no updates or findings

    def read_all(self, projects: list) -> None:
        """Read several (project, title) at the same time, because each one takes three requests."""
        with ThreadPoolExecutor(platform.AT_ONCE) as pool:
            list(pool.map(lambda p: self.read(*p), projects))

    def fill(self) -> None:
        """Read every project."""
        try:
            self.read_all([(p["id"], p["title"]) for p in platform.projects()["items"]])
        except platform.StationhouseError as e:
            print(f"reading Stationhouse: {e}", file=sys.stderr)

    def look(self, question: str, most: int = 5) -> list:
        """The same passages, as sources with a link. A finding links to its own write-up."""
        ranked = [r for r in self._ranked(question, "") if r[2] != "Finding" and not _NO_EVIDENCE.search(r[2])]
        want = set(_words(question))
        cards = sorted(((len(want & set(_words(c["finding"]))), n) for n, c in enumerate(self.cards)), reverse=True)
        found = [{"where": "Stationhouse", "title": f"{self.cards[n]['project']}: finding", "url": self.cards[n]["url"], "date": self.cards[n]["date"], "about": "a finding posted there",
                  "text": self.cards[n]["finding"]} for hits, n in cards[:3] if hits > 1 or hits and len(want) < 3]
        return found + [{"where": "Stationhouse", "title": f"{project}: {kind.split(': ', 1)[-1]}", "url": self.links.get(project, "https://stationhouse.ai/projects"),
                 "date": "", "about": "written by the project", "text": text} for score, project, kind, text in ranked[:most] if score >= ranked[0][0] * 0.4]

    def find(self, question: str, here: str = "", most: int = 3, size: int = 1700) -> str:
        """The passages that share the most telling words with the question, or nothing when none really do."""
        scored = self._ranked(question, here)
        out, used = [], 0
        for score, project, kind, text in scored[:most]:
            if used + len(text) > size and out or score < scored[0][0] * 0.4:
                break
            out.append(f"[{project}, {kind}] {text}")
            used += len(text)
        return "\n".join(out)[:size + 200]

    def _ranked(self, question: str, here: str) -> list:
        asked = set(_words(question))
        if not self.pages:
            return []
        named = {t for t, n in self.names.items() if n & asked}
        kinds = [h for q, h in _KINDS if q.search(question)]
        if not named and here and re.search(r"\b(this|the) project\b|\b(does|is) it\b", question, re.I):
            named = {here}  # they are on its page
        asked -= set().union(*(self.names.get(t, set()) for t in named))  # its name is on every page, so it tells nothing
        seen = Counter(w for _, _, _, words in self.pages for w in words)
        scored = []
        for project, kind, text, words in self.pages:
            if named and project not in named:
                continue
            score = sum(math.log(1 + len(self.pages) / seen[w]) * min(words[w], 3) for w in asked if w in words)
            hits = sum(w in words for w in asked)
            score += 6 * any(h.search(kind.split(": ", 1)[-1]) or h.search(kind) for h in kinds) if named or hits or re.search(r"\bprojects?\b", question, re.I) else 0
            if named and not score and kind.startswith("About"):
                score = 0.1  # "tell me about Marin": the start of its own page
            if score > 0:
                scored.append((score * (1.3 if project == here else 1) / (1 + len(text) / 4000), project, kind, text))
        scored.sort(key=lambda s: -s[0])
        return scored
