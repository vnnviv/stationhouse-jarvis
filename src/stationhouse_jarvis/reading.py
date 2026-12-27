"""Puts a paper together from pictures of the screen, while it is scrolled from top to bottom.

Nothing is opened or imported. The person has the paper open, and Jarvis reads what the screen shows, as they would.
"""
from __future__ import annotations

import re
import statistics

from . import guides, web_sources

MOST = 150  # screens
_DOI = re.compile(r"\b10\.\d{4,9}/[^\s\"<>{}|\\^`]+", re.I)
_ARXIV = re.compile(r"arXiv:\s?(\d{4}\.\d{4,5})")


def _key(text: str) -> str:
    return re.sub(r"[\W_]", "", text).lower()


class Paper:
    """Lines with their places on one long page. Each screen is laid where its lines match the ones before."""

    def __init__(self, name: str = ""):
        self.name, self.rows, self.last, self.at, self.still, self.first = name, [], [], 0.0, set(), 0.0

    def add(self, lines: list, window: tuple | None = None) -> int:
        """One more screen. Gives the number of new lines."""
        now = [s for s in guides.segments(lines) if _key(s[0])]
        if window:
            x, y, x2, y2 = window
            now = [s for s in now if x <= s[1] + s[3] / 2 <= x2 and y <= s[2] + s[4] / 2 <= y2]
        if not now:
            return 0
        before = {(_key(s[0]), round(s[1], 2)): s[2] for s in self.last}
        stayed = [s for s in now if abs(before.get((_key(s[0]), round(s[1], 2)), 9) - s[2]) < 0.003]
        if self.rows:
            moved = [s for s in now if s not in stayed]
            if not moved:
                return 0
            where: dict = {}
            for r in self.rows:
                where.setdefault(_key(r[0]), []).append(r[2])
            votes = [min((y - s[2] for y in where[_key(s[0])]), key=lambda d: abs(d - self.at)) for s in moved if len(_key(s[0])) > 11 and _key(s[0]) in where]
            near = [v for v in votes if abs(v - statistics.median(votes)) < 0.02]
            if near:
                at = statistics.median(near)
                if abs(at - self.at) > 0.01:  # the page moved, and these didn't: they belong to the window
                    self.still |= {(_key(s[0]), round(s[2], 2)) for s in stayed}
            elif len(stayed) > len(moved):  # only a number or a menu changed
                return 0
            else:
                at = max(r[2] + r[4] for r in self.rows) + 0.2 - min(s[2] for s in now)  # nothing in common, so it comes after
                self.still |= {(_key(s[0]), round(s[2], 2)) for s in stayed}
            self.at = at
        self.last = now
        top, bottom = min(s[2] for s in now), max(s[2] + s[4] for s in now)
        self.first = self.first or bottom
        added = 0
        for text, x, y, w, h in now:
            if (_key(text), round(y, 2)) in self.still:
                continue
            row = [text, x, y + self.at, w, h, min(y - top, bottom - y - h)]  # one at the edge may be cut in half
            same = next((i for i, r in enumerate(self.rows) if abs(r[2] + r[4] / 2 - row[2] - h / 2) < 0.6 * max(h, r[4]) and min(r[1] + r[3], x + w) - max(r[1], x) > 0.5 * min(r[3], w)), None)
            if same is None:
                self.rows.append(row)
                added += 1
            elif row[5] > self.rows[same][5]:
                self.rows[same] = row
        return added

    def _kept(self) -> list:
        fixed = {k for k, _ in self.still}
        return [r for r in self.rows if _key(r[0]) not in fixed]

    def lines(self) -> list:
        """The lines in the order they are read, also when the paper has two columns."""
        rows = sorted(self._kept(), key=lambda r: r[2])
        if not rows:
            return []
        wide = [r for r in rows if len(_key(r[0])) > 11] or rows
        left, right = min(r[1] for r in wide), max(r[1] + r[3] for r in wide)
        crossing = lambda g: sum(r[1] < g - 0.004 and r[1] + r[3] > g + 0.004 for r in wide)  # noqa: E731
        gap = min((left + (right - left) * p / 100 for p in range(38, 63)), key=lambda g: (crossing(g), abs(g - (left + right) / 2)))
        sides = [sum(r[1] + r[3] <= gap + 0.004 for r in wide), sum(r[1] >= gap - 0.004 for r in wide)]
        two = min(sides) > 0.25 * len(wide) and crossing(gap) < 0.25 * len(wide)
        tall, out, columns, end = statistics.median(r[4] for r in rows), [], ([], []), None

        def flush():
            for column in columns:
                same: list = []
                for r in column:  # pieces of one line go next to each other
                    if same and abs(r[2] + r[4] / 2 - same[-1][2] - same[-1][4] / 2) > 0.5 * tall:
                        out.append(" ".join(p[0] for p in sorted(same, key=lambda p: p[1])))
                        same = []
                    same.append(r)
                if same:
                    out.append(" ".join(p[0] for p in sorted(same, key=lambda p: p[1])))
                column.clear()

        for r in rows:
            if end is not None and r[2] - end > 3 * tall:  # the end of a page
                flush()
            if two and r[1] < gap - 0.004 and r[1] + r[3] > gap + 0.004:  # a title or a wide figure
                flush()
                out.append(r[0])
            else:
                columns[int(two and r[1] >= gap - 0.004)].append(r)
            end = max(end or 0, r[2] + r[4])
        flush()
        return out

    def title(self) -> str:
        rows = [r for r in self._kept() if r[2] < self.first]
        usual = statistics.median(r[4] for r in rows) if rows else 0
        big = sorted((r for r in rows if len(r[0].split()) > 1 and r[0].count(",") < 2 and r[4] > 1.3 * usual), key=lambda r: -r[4])
        if big:
            near = sorted((r for r in rows if r[0].count(",") < 2 and r[4] > 0.75 * big[0][4] and abs(r[2] - big[0][2]) < 5 * big[0][4]), key=lambda r: r[2])
            words = " ".join(r[0] for r in near)  # the names of the authors may be nearly as big
            if 3 <= len(words.split()) <= 40:
                return words
        name = re.sub(r"\s+(?:and \d+ more pages?\b.*)$|\s+[-\u2013\u2014|]\s+(?:[^-\u2013\u2014|]*\b(?:Edge|Chrome|Firefox|Brave|Opera|Acrobat|Reader|Foxit|SumatraPDF|Word|Profile \d+|Personal|Work)\b.*)$", "", self.name).strip()
        return re.sub(r"\.pdf$", "", name, flags=re.I) or "The paper on your screen"

    def source(self) -> dict:
        """What was read, in the form of any other source."""
        lines = self.lines()
        text = web_sources._paragraphs(["\n".join(lines)])
        top = " ".join(lines[:60])
        doi = m[0].rstrip(".,;)") if (m := _DOI.search(top)) else ""
        url = f"https://arxiv.org/abs/{m[1]}" if (m := _ARXIV.search(" ".join(lines[:200]))) else f"https://doi.org/{doi}" if doi else ""
        return {"where": "Paper", "title": self.title(), "url": url, "date": "", "about": "read from your screen, so check numbers on the page", "text": text[:300_000], "whole": text[:300_000], "doi": doi, "mine": True}
