"""The PowerShell drawings, on a real Windows screen. A mistake in their markup only shows when they are drawn."""
import sys
import threading
import time

import pytest

if sys.platform != "win32":
    pytest.skip("needs Windows", allow_module_level=True)

from stationhouse_jarvis import desktop

BOX = {"x": .2, "y": .5, "w": .2, "h": .06}


def test_every_part_of_the_overlay_is_drawn(tmp_path):
    overlay = desktop.Helper("overlay.ps1")
    try:
        rows = [["Finished", "done"], ["Now <b>&", "now"], ["Later", "todo"]]  # a title from someone else is never read as markup
        for i, what in enumerate(({"state": "talking", "label": "Answering you", "reply": "Hello", "mark": BOX, "list": {"title": "Steps", "items": rows}},
                                  {"guiding": True, "marks": [{**BOX, "name": "Claim"}]}, {"guiding": "doing", "unmark": True, "unlist": True, "reply": ""})):
            picture = tmp_path / f"{i}.png"
            overlay.send(**what, save=str(picture))  # a part that fails keeps the picture from being saved
            end = time.monotonic() + 20
            while not (picture.exists() and picture.stat().st_size) and time.monotonic() < end:
                time.sleep(.1)
            assert picture.exists() and picture.stat().st_size, what
    finally:
        overlay.close()


@pytest.mark.parametrize("what", [{"do": "type"}, {"do": "confirm", "title": "Press Save?", "detail": "Jarvis would press it.", "yes": "Press it"}])
def test_the_bar_and_the_card_open_and_wait(what):
    bar, answers = desktop.Helper("type.ps1"), []

    def ask():
        try:
            answers.append(bar.ask(**what))
        except (OSError, ValueError) as e:
            answers.append(e)

    try:
        threading.Thread(target=ask, daemon=True).start()
        time.sleep(4)
        assert not any(isinstance(a, Exception) or a.get("yes") for a in answers), answers  # it may lose the front and close, but never say yes
    finally:
        bar.close()
