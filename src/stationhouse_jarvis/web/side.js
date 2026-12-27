"use strict";
const $ = (id) => document.getElementById(id);
const post = (path, body) => fetch(path, { method: "POST", headers: { "X-Jarvis": "1" }, body });
const history_ = [], QUIET_MS = 1100, MIN_LEVEL = 0.012;
let shared = null, mic = null, talking = false, busy = false, stopAnswer = null, whisper = false, ready = false;

function state(name, text) { document.body.dataset.state = name; $("state").textContent = text; if (name !== "listening") $("lamp").style.setProperty("--level", 0); }
const rest = () => state("idle", ready ? "Ready when you are" : "I need the local model to answer");
function line(cls, text) { const p = document.createElement("p"); p.className = cls; p.textContent = text; $("log").append(p); $("log").scrollTop = $("log").scrollHeight; return p; }

// ---- Speaking: one sentence at a time, so Jarvis starts talking before the whole answer is written.
const voice = () => { const v = speechSynthesis.getVoices().filter((x) => x.localService && x.lang.startsWith("en")); return v.find((x) => /natural|aria|jenny|guy/i.test(x.name)) || v[0]; };
function speaker() {
  let rest_ = "", waiting = 0, closed = false, done; const finished = new Promise((r) => { done = r; });
  const check = () => { if (closed && !waiting) done(); };
  const say = (t) => {
    if (!t.trim() || !$("aloud").checked || !window.speechSynthesis || !voice()) return;
    const u = new SpeechSynthesisUtterance(t.replace(/[*_`#]/g, "")); u.voice = voice(); waiting++;
    u.onstart = () => state("speaking", "Talking. Press Stop to cut in");
    u.onend = u.onerror = () => { waiting--; check(); }; speechSynthesis.speak(u);
  };
  return { add(t) { rest_ += t; let m; while ((m = rest_.match(/^[\s\S]*?[.!?](?=\s)/))) { say(m[0]); rest_ = rest_.slice(m[0].length); } },
    end() { say(rest_); closed = true; check(); return finished; }, stop() { closed = true; waiting = 0; speechSynthesis?.cancel(); done(); } };
}

// ---- Seeing: a still picture of the shared screen, taken only when a question is asked.
function still(max, type, quality) {
  const v = shared.video, k = Math.min(1, max / Math.max(v.videoWidth, v.videoHeight)), c = document.createElement("canvas");
  c.width = Math.round(v.videoWidth * k); c.height = Math.round(v.videoHeight * k);
  const g = c.getContext("2d"); g.drawImage(v, 0, 0, c.width, c.height);
  // When the whole screen is shared, cover Jarvis's own window so it doesn't read itself.
  if (shared.whole) { const s = c.width / screen.width; g.fillStyle = "#888"; g.fillRect((window.screenX - (screen.availLeft || 0)) * s, window.screenY * s, outerWidth * s, outerHeight * s); }
  return { canvas: c, data: c.toDataURL(type, quality).split(",")[1] };
}
function unshare() { shared?.stream.getTracks().forEach((t) => t.stop()); shared = null; $("share").textContent = "Show my screen"; $("share").setAttribute("aria-pressed", "false"); $("seen").hidden = true; ideas(); }
$("share").addEventListener("click", async () => {
  if (shared) return unshare();
  let stream;
  try { stream = await navigator.mediaDevices.getDisplayMedia({ video: { displaySurface: "monitor", frameRate: 2 }, audio: false, monitorTypeSurfaces: "include" }); }
  catch { line("quiet", "I can't see your screen yet. Press the button again and pick what to show me."); return; }
  const video = document.createElement("video"); video.muted = true; video.srcObject = stream; await video.play();
  const track = stream.getVideoTracks()[0]; track.addEventListener("ended", unshare);
  shared = { stream, video, whole: track.getSettings().displaySurface === "monitor" };
  $("share").textContent = "Stop showing"; $("share").setAttribute("aria-pressed", "true"); preview(); $("seen").hidden = false; ideas();
});
function preview() { const c = still(720, "image/jpeg", 0.5).canvas, t = $("thumb"); t.width = c.width; t.height = c.height; t.getContext("2d").drawImage(c, 0, 0); }

// ---- Answering
async function ask(question) {
  question = question.trim(); if (!question || busy) return;
  busy = true; $("ideas").replaceChildren(); line("said", question);
  const body = { question, history: history_.slice(-6) }, out = speaker(), stop = new AbortController(); let text = "", p = null;
  stopAnswer = () => { stop.abort(); out.stop(); }; $("talk").textContent = "Stop";
  try {
    if (shared) { state("thinking", "Looking at your screen"); preview(); Object.assign(body, { screen: still(4096, "image/png").data, small: still(1024, "image/jpeg", 0.8).data, closely: $("closely").checked }); }
    else state("thinking", "Thinking");
    const r = await fetch("/api/talk", { method: "POST", headers: { "X-Jarvis": "1" }, body: JSON.stringify(body), signal: stop.signal });
    if (!r.ok) throw new Error((await r.json()).error);
    const read = r.body.getReader(), dec = new TextDecoder();
    for (;;) { const { done, value } = await read.read(); if (done) break; const t = dec.decode(value, { stream: true }); if (!t) continue; text += t; p = p || line("reply", ""); p.textContent = text; $("log").scrollTop = $("log").scrollHeight; out.add(t); }
    if (!text.trim()) throw new Error("I had no answer to that. Try asking another way.");
    await out.end();
  } catch (e) { out.stop(); if (e.name !== "AbortError") line("err", e instanceof TypeError ? "Jarvis has stopped running. Start it again, then reopen this window." : e.message); }
  if (text.trim()) history_.push({ role: "user", content: question }, { role: "assistant", content: text });
  busy = false; stopAnswer = null; label(); ideas(); if (talking) listen(); else rest();
}
const label = () => { $("talk").textContent = talking ? "Stop listening" : "Talk to Jarvis"; $("talk").setAttribute("aria-pressed", String(talking)); };
function ideas() {
  const list = busy ? [] : shared ? ["What am I looking at?", "Explain this simply", "What should I do next here?"] : ["What can you help me with?"];
  $("ideas").replaceChildren(...list.map((t) => { const b = document.createElement("button"); b.type = "button"; b.textContent = t; b.addEventListener("click", () => ask(t)); return b; }));
}

// ---- Listening: on this computer only, through faster-whisper or the browser's own local speech model.
const Local = window.SpeechRecognition || window.webkitSpeechRecognition;
async function browserSpeech() {
  if (!Local?.available) return false;
  const want = { langs: ["en-US"], processLocally: true };
  try { const a = await Local.available(want); if (a === "available") return true; if (a === "unavailable") return false; state("thinking", "Downloading the speech model, once"); return await Local.install(want); } catch { return false; }
}
function heard(text) { if (busy) return; text = text.trim(); if (!talking) return rest(); if (/\w/.test(text)) ask(text); else listen(); }
function listenWithBrowser() {
  const r = new Local(); r.lang = "en-US"; r.processLocally = true; r.interimResults = false; let text = "", failed = "";
  r.onresult = (e) => { text = [...e.results].map((x) => x[0].transcript).join(" "); };
  r.onerror = (e) => { if (!["no-speech", "aborted"].includes(e.error)) failed = e.error; };
  r.onend = () => { mic = null; if (failed) { talking = false; label(); rest(); line("err", failed === "not-allowed" ? "Allow the microphone for this window, then press Talk again." : `Listening stopped (${failed}). You can type instead.`); } else heard(text); };
  mic = { stop: () => r.abort() }; r.start();
}
async function listenWithWhisper() {
  let stream; try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
  catch { talking = false; label(); rest(); line("err", "Allow the microphone for this window, then press Talk again."); return; }
  if (!talking) { stream.getTracks().forEach((t) => t.stop()); return; }
  const audio = new AudioContext(), meter = audio.createAnalyser(), data = new Float32Array(1024), rec = new MediaRecorder(stream), parts = [];
  meter.fftSize = 1024; audio.createMediaStreamSource(stream).connect(meter);
  let floor = MIN_LEVEL, loudAt = 0, loud = 0, dropped = false; const began = performance.now();
  rec.ondataavailable = (e) => parts.push(e.data);
  rec.onstop = async () => {
    clearInterval(timer); stream.getTracks().forEach((t) => t.stop()); audio.close(); mic = null;
    if (dropped) return; if (loud < 3) return talking ? listen() : rest();
    state("thinking", "Writing down what you said");
    try { const r = await post("/api/transcribe", new Blob(parts)), d = await r.json(); if (!r.ok) throw new Error(d.error); heard(d.text); }
    catch (e) { talking = false; label(); rest(); line("err", e.message); }
  };
  const timer = setInterval(() => {
    meter.getFloatTimeDomainData(data); let sum = 0; for (const x of data) sum += x * x; const level = Math.sqrt(sum / data.length), now = performance.now();
    $("lamp").style.setProperty("--level", Math.min(1, level * 9).toFixed(2));
    if (level > Math.max(MIN_LEVEL, floor * 2.5)) { loud++; loudAt = now; } else floor = floor * 0.95 + level * 0.05;
    if ((loud >= 3 && now - loudAt > QUIET_MS) || now - began > 45000) rec.stop();
  }, 50);
  mic = { stop: () => { dropped = true; if (rec.state !== "inactive") rec.stop(); } }; rec.start();
}
function listen() { state("listening", "Listening"); if (whisper) listenWithWhisper(); else listenWithBrowser(); }
$("talk").addEventListener("click", async () => {
  if (busy) { stopAnswer?.(); return; }
  if (talking) { talking = false; mic?.stop(); label(); rest(); return; }
  if (!whisper && !(await browserSpeech())) { rest(); line("err", "This browser can't turn speech into text on your computer. Type below and I'll still answer aloud."); return; }
  talking = true; label(); listen();
});
$("ask").addEventListener("submit", (e) => { e.preventDefault(); const t = $("q").value; if (busy || !t.trim()) return; $("q").value = ""; mic?.stop(); ask(t); });
$("q").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("ask").requestSubmit(); } });
$("aloud").addEventListener("change", () => { if (!$("aloud").checked) window.speechSynthesis?.cancel(); });

window.speechSynthesis?.getVoices(); ideas();
fetch("/api/status", { headers: { "X-Jarvis": "1" } }).then((r) => r.json()).then((s) => {
  whisper = s.voice; ready = s.model === "ready"; rest();
  if (!ready) line("quiet", s.model === "missing" ? `Run this once in a terminal, then reopen me: ollama pull ${s.name}` : "Start Ollama, then ask me anything.");
}).catch(() => state("idle", "Jarvis isn't running"));
