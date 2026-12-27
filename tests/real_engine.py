"""Not a pytest file: gets Jarvis's own engine and a 270 MB model over the network and asks it something. The checks on GitHub run it on Windows and on a Mac."""
import time

from stationhouse_jarvis import app, brain

j = app.Jarvis("smollm2:135m", brain.USUAL)
assert brain.program() is None, "this computer has an Ollama already, so nothing would be tested"
assert j.status()["model"] == "off" and j.status()["setup"]["can"]
begun = time.monotonic()
assert j.brain.get(), j.brain.trouble
print(f"engine and model ready after {time.monotonic() - begun:.0f} s: {brain.program()}, {j.ollama}")
app.ROOM = 1  # this model is much smaller than Jarvis's
assert j.status()["model"] == "ready"
words = "".join(j._chat([{"role": "user", "content": "Say hello."}], 20))
assert words.strip()
print(f"it answered: {words!r}")
left = app.memory_left()
assert left and 0.1 < left < 1000
print(f"{left:.1f} GB of memory is free")
