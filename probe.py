import os, re, subprocess, sys, time, urllib.request
from PIL import Image
from pypdf import PdfReader
from stationhouse_jarvis import desktop, reading
os.makedirs("out", exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")
pdf = os.path.abspath("paper.pdf")
urllib.request.urlretrieve("https://raw.githubusercontent.com/mozilla/pdf.js/master/web/compressed.tracemonkey-pldi-09.pdf", pdf)
which = sys.argv[1]
exe = {"edge": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe", "firefox": r"C:\Program Files\Mozilla Firefox\firefox.exe"}[which]
subprocess.Popen([exe, *(["--no-first-run", "--no-default-browser-check", "--start-maximized"] if which != "firefox" else []), "file:///" + pdf.replace("\\", "/")])
time.sleep(15)
w = desktop.front_handle()
print("front", w, desktop.title(w), desktop.front_window(), "width", desktop.screen_width())
worker, controls = desktop.Helper("worker.ps1"), desktop.Helper("controls.ps1")
def shot(n):
    desktop.photograph("s.bmp"); Image.open("s.bmp").save(f"out/{n}.png")
    return worker.ask(do="read", path=os.path.abspath("s.bmp"), large=os.path.abspath("l.bmp"))["lines"]
t = time.time(); ls = shot(0); print("read", len(ls), "lines in", time.time() - t); print([l[0] for l in ls[:25]])
for n in range(3):
    t = time.time(); print("top", controls.ask(window=w, do="scroll", to="top"), time.time() - t); time.sleep(2)
paper = reading.Paper(desktop.title(w)); t = time.time()
for n in range(1, 60):
    time.sleep(.35); ls = shot(n); new = paper.add(ls, desktop.front_window())
    m = controls.ask(window=w, do="scroll", to="down"); print(n, len(ls), "new", new, m)
    if not m.get("moved"): break
print("whole", time.time() - t); s = paper.source(); print(s["title"], "|", s["url"], len(s["text"].split()))
toks = lambda x: re.findall(r"[a-z]{3,}", x.lower())
true = " ".join(p.extract_text() for p in PdfReader(pdf).pages)
a, b = toks(s["text"]), toks(true); g = lambda x: set(zip(x, x[1:], x[2:]))
print("words", len(set(a) & set(b)) / len(set(b)), "3-word runs", len(g(a) & g(b)) / len(g(b)), "of ours in paper", len(g(a) & g(b)) / max(1, len(g(a))))
print(s["text"][:3000])
