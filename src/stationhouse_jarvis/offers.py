"""When Jarvis may bring something up by itself: rarely, once per thing, and never again when nobody takes it up."""
from __future__ import annotations

import time


class Offers:
    EVERY = 300  # seconds between two offers
    DWELL = 15  # how long a page has to stay open first
    LASTS = 60  # how long a "yes" still counts as the answer
    ENOUGH = 2  # offers in a row that nobody took, before it stays quiet until the next start

    def __init__(self, now=time.monotonic):
        self.now, self.made, self.last, self.passed, self.open = now, set(), float("-inf"), 0, None

    def may(self, key: str) -> bool:
        return key not in self.made and self.passed < self.ENOUGH and self.now() - self.last >= self.EVERY

    def make(self, key: str, do) -> None:
        """An offer was said aloud. `do` is what a yes starts."""
        self.made.add(key)
        self.last, self.open = self.now(), do
        self.passed += 1

    def take(self):
        """What the open offer starts, or None. The next words close it, whatever they are."""
        do, self.open = self.open, None
        return do if do and self.now() - self.last < self.LASTS else None

    def taken(self) -> None:
        self.passed = 0
