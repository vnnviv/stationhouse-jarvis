"use strict";
const $ = (id) => document.getElementById(id);
const STOPS = [["find", "Find"], ["understand", "Understand"], ["design", "Design"], ["review", "Review and run"], ["findings", "Findings"]];
const STAGES = [
  ["Claim", "What do you expect to be true? Write one sentence that an experiment could prove wrong."],
  ["Unit and metric", "What single thing are you counting, how many of them, and what number will you report?"],
  ["Controls", "What simple method could score well by accident? Name one, plus a comparison that differs in exactly one way."],
  ["Data", "Which exact version of the data will you use? What do you filter out, and how do you keep test data separate?"],
  ["Noise", "If you ran this twice, how much would the number move? Say how you'll find out, such as seeds or reruns."],
  ["Readout", "Before you run it: which result means yes, and which result means no?"],
];
const STATES = { open: "Open", claimed: "Claimed", doing: "In progress", in_review: "In review", completed: "Finished", proposed: "Proposed" };
const store = { get: (k) => { try { return localStorage.getItem(k) || ""; } catch { return ""; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private window */ } } };
let project = store.get("project"), pageText = "", turn = 0;

// Everything from Stationhouse is written by other people, so it only ever becomes text, never HTML.
function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "on") for (const [e, f] of Object.entries(v)) n.addEventListener(e, f);
    else if (k in n && k !== "list") n[k] = v; else n.setAttribute(k, v);
  }
  n.append(...kids.flat().filter((x) => x != null && x !== false));
  return n;
}
const web = (u) => { try { return new URL(u).protocol === "https:" ? u : null; } catch { return null; } };
const link = (text, u, cls = "") => web(u) && el("a", { href: u, target: "_blank", rel: "noopener noreferrer", className: cls }, text);
async function api(path, body) {
  let r;
  try { r = await fetch(path, { method: body ? "POST" : "GET", body, headers: { "X-Jarvis": "1" } }); }
  catch { throw new Error("Jarvis has stopped. Start it again from the terminal, then reload this page."); }
  const d = await r.json();
  if (!r.ok) throw new Error(d.error || "Something went wrong.");
  return d;
}
const q = (o) => new URLSearchParams(o).toString();

function inline(text) {
  const out = [], re = /\[([^\]]+)\]\((https:[^)\s]+)\)|`([^`]+)`|\*\*([^*]+)\*\*|(https:\/\/[^\s)]+)/g;
  let at = 0;
  for (const m of text.matchAll(re)) {
    out.push(text.slice(at, m.index));
    out.push(m[1] ? link(m[1], m[2]) || m[1] : m[3] ? el("code", {}, m[3]) : m[4] ? el("strong", {}, m[4]) : link(m[5], m[5]) || m[5]);
    at = m.index + m[0].length;
  }
  return [...out, text.slice(at)];
}
function markdown(text) {
  const box = el("div", { className: "body" });
  let list = null, para = [], code = null;
  const flush = () => { if (para.length) box.append(el("p", {}, inline(para.join(" ")))); para = []; };
  for (const line of text.replace(/<!--[\s\S]*?-->/g, "").split("\n")) {
    if (line.trim().startsWith("```")) { flush(); list = null; if (code) { box.append(el("pre", {}, code.join("\n"))); code = null; } else code = []; continue; }
    if (code) { code.push(line); continue; }
    const h = line.match(/^#{1,6}\s+(.*)/), li = line.match(/^\s*(?:[-*]|(\d+)[.)])\s+(.*)/);
    if (h) { flush(); list = null; box.append(el("h3", {}, inline(h[1]))); }
    else if (li) { flush(); const tag = li[1] ? "OL" : "UL"; if (!list || list.tagName !== tag) box.append(list = el(tag)); list.append(el("li", {}, inline(li[2]))); }
    else if (!line.trim()) { flush(); list = null; }
    else if (list && /^\s/.test(line)) list.lastChild.append(" ", ...inline(line.trim()));
    else { list = null; para.push(line.trim()); }
  }
  flush(); if (code) box.append(el("pre", {}, code.join("\n")));
  return box;
}

const go = (...parts) => { location.hash = "/" + parts.map(encodeURIComponent).join("/"); };
const button = (text, f, cls = "") => el("button", { type: "button", className: cls, on: { click: f } }, text);
const section = (title, ...kids) => el("section", {}, el("h2", {}, title), ...kids);

function card(t, action) {
  const facts = [STATES[t.state] && !t.template && STATES[t.state], t.template && t.doing != null && `${t.doing} doing it, ${t.done} finished`, t.owners.length && `With ${t.owners.slice(0, 3).join(", ")}`, t.milestone];
  return el("article", { className: "card" }, el("h3", {}, t.title), el("p", { className: "quiet" }, `#${t.task} · ` + facts.filter(Boolean).join(" · ")),
    el("div", { className: "row" }, button(action, () => go("understand", project, t.task))));
}

const views = {
  async find() {
    const [b, u] = await Promise.all([api("/api/board?" + q({ project })), api("/api/update?" + q({ project })).catch((e) => ({ update: null, error: e.message }))]);
    const name = $("project").selectedOptions[0]?.textContent || project;
    const up = u.update, now = b.milestones.find((m) => !m.completed);
    const text = [`Project: ${name}`, now && `Current milestone: ${now.title}, ${now.done} of ${now.total} tasks finished`, `Open tasks: ${b.open.map((t) => `#${t.task} ${t.title}`).join("; ") || "none"}`,
      `The user's unfinished tasks: ${b.mine.map((t) => `#${t.task} ${t.title} (${STATES[t.state]})`).join("; ") || "none"}`, `Tasks in review: ${b.review.length}`, up && `Latest update (${up.date}): ${up.title}. ${up.text}`].filter(Boolean).join("\n");
    const facts = `${b.open.length ? `${b.open.length} ${b.open.length === 1 ? "task is" : "tasks are"} open to you` : "No task is open to claim right now"}. ${b.finished} finished or archived ${b.finished === 1 ? "task is" : "tasks are"} hidden.`;
    return { text, ideas: ["What does this project need most right now?", "Explain this project like I'm new to AI", b.open.length ? "Which open task suits a beginner?" : "Nothing is open. What could I propose?"], nodes: [
      el("h1", {}, "Find something to work on"), el("p", { className: "quiet" }, facts),
      b.mine.length > 0 && section("Pick up where you left off", el("div", { className: "cards" }, b.mine.map((t) => card(t, "Continue")))),
      b.open.length > 0 && section("Open to you", el("div", { className: "cards" }, b.open.map((t) => card(t, t.template ? "See how to start" : "Look closer")))),
      up && section("Latest from the team", el("div", { className: "note" }, el("p", { className: "quiet" }, `Project update, ${up.date}`), el("h3", {}, up.title), markdown(up.text),
        !b.open.length && el("div", { className: "row" }, button("Design something for this", () => go("design"), "main"), link("Propose a task on Stationhouse", `https://stationhouse.ai/${project}/tasks`, "button")))),
      u.error && section("Latest from the team", el("p", { className: "quiet" }, /sign in/i.test(u.error) ? "Sign in to see the team's latest update: run stationhouse login in a terminal, then reload." : "The latest update didn't load. Reload the page to try again.")),
      b.review.length > 0 && section("Waiting for someone to review", el("div", { className: "cards" }, b.review.slice(0, 6).map((t) => card(t, "Read it")))),
      b.milestones.length > 0 && section("How far the project is", el("ol", {}, b.milestones.map((m) => el("li", {}, m === now ? el("strong", {}, m.title) : m.title, el("span", { className: "quiet" }, m.completed ? "  finished" : m.total ? `  ${m.done} of ${m.total} tasks finished` : ""))))),
    ] };
  },

  async understand(p, n) {
    if (!n) return { text: "No task chosen yet.", ideas: ["What makes a good first research task?"], nodes: [el("h1", {}, "Understand a task"), el("p", {}, "Pick a task first, and I'll lay out what it asks for."), button("Find a task", () => go("find"), "main")] };
    const t = await api("/api/task?" + q({ project: p, number: n }));
    const how = t.archived ? "This task is closed to new people." : t.mine ? "This one is yours." : t.state === "open" ? (t.template ? "Anyone can start their own copy of this task." : "Nobody has taken this task.") : t.owners.length ? `${t.owners.join(", ")} ${t.owners.length > 1 ? "are" : "is"} on this task.` : "";
    return { text: `Task #${t.task}: ${t.title}\nState: ${STATES[t.state] || t.state}. ${how}\n${t.description}`, ideas: ["Explain this task in plain words", "What would I need to know first?", "What does finished look like here?"], nodes: [
      el("p", { className: "quiet" }, `#${t.task} · ${t.template ? "Start your own copy" : STATES[t.state] || t.state}${t.milestone ? " · " + t.milestone : ""}`), el("h1", {}, t.title), el("p", {}, how),
      el("div", { className: "row" }, link(t.mine || t.archived || t.state !== "open" ? "Open on Stationhouse" : "Take it on Stationhouse", t.url, "button main"), button("Plan an experiment", () => go("design")), button("Hear it", () => say(`${t.title}. ${t.description.replace(/[#*`_\[\]]|\(https[^)]*\)/g, "")}`))),
      section("What it asks for", t.description ? el("div", { className: "note" }, markdown(t.description)) : el("p", {}, "The task has no description yet.")),
      t.subtasks.length > 0 && section("Smaller pieces", el("ul", {}, t.subtasks.map((s) => el("li", {}, `#${s.task} ${s.title} (${STATES[s.state] || s.state})`)))),
    ] };
  },

  async design(which) {
    const key = "design:" + project, saved = (() => { try { return JSON.parse(store.get(key)) || {}; } catch { return {}; } })();
    let at = Math.max(0, STAGES.findIndex(([s]) => s === which)), findings = [];
    const box = el("div", { className: "stage" }), result = el("p", { role: "status" });
    const view = { text: "", ideas: ["Ask me a hard question about this step", "What does this step mean?", "What could fool me here?"], nodes: [
      el("h1", {}, "Design your experiment"), el("p", {}, "Six short steps, in your own words. Jarvis asks questions but won't write it for you: Stationhouse reviewers need to hear your thinking."),
      box, el("div", { className: "row" }, button("Check my design", async () => {
        result.className = ""; result.textContent = "Checking…";
        try { const r = await api("/api/check", JSON.stringify(saved)); findings = r.findings; result.textContent = r.ready ? (findings.length ? "Every step is filled in. A reviewer may still ask about the notes below." : "Every step is filled in. It's ready for review.") : "Not ready yet. The marked steps need work."; draw(); }
        catch (e) { result.className = "err"; result.textContent = e.message; }
      }, "main"), button("Save as DESIGN.md", () => {
        const md = "# Experiment design\n\n" + STAGES.map(([s]) => `## ${s}\n\n${(saved[s] || "").trim()}`).join("\n\n") + "\n";
        const a = el("a", { href: "data:text/markdown;charset=utf-8," + encodeURIComponent(md), download: "DESIGN.md" }); document.body.append(a); a.click(); a.remove();
      }), button("Next stop: review", () => go("review"))), result, el("p", { className: "quiet" }, "Your words are saved in this browser only, one design for each project. This check looks for missing pieces. It can't tell whether the idea is good."),
    ] };
    const note = () => { const [s, ask] = STAGES[at]; view.text = `The user is designing an experiment for ${project}. Current step: ${s}. The step asks: ${ask}\nWhat the user has written so far:\n` + STAGES.map(([n]) => `${n}: ${saved[n] || "(empty)"}`).join("\n"); pageText = view.text; };
    function draw() {
      const [s, ask] = STAGES[at], mine = findings.filter((f) => f.section === s);
      const mark = (n) => findings.some((f) => f.section === n) ? "needs work" : (saved[n] || "").trim() ? "written" : "";
      const tabs = STAGES.map(([n], i) => el("button", { type: "button", ...(i === at ? { "aria-current": "step" } : {}), on: { click: () => { at = i; draw(); box.querySelector("textarea").focus(); } } }, `${i + 1}. ${n}`, el("span", { className: "quiet" }, mark(n))));
      const area = el("textarea", { rows: 8, value: saved[s] || "", id: "stage", on: { input: (e) => { saved[s] = e.target.value; store.set(key, JSON.stringify(saved)); note(); } } });
      box.replaceChildren(el("div", { className: "stages" }, tabs), el("div", {}, el("h2", {}, s), el("label", { htmlFor: "stage" }, el("p", {}, ask)), area,
        mine.map((f) => el("p", { className: "finding" }, inline(f.message))), el("div", { className: "row" }, at < 5 && button("Next step", () => { at++; draw(); box.querySelector("textarea").focus(); }))));
      note();
    }
    draw();
    return view;
  },

  async review() {
    const prs = await api("/api/prs?" + q({ project })).catch((e) => ({ items: [], error: e.message }));
    return { text: "The review step. Stationhouse asks three rounds of questions before an experiment runs: 1 the claim and controls, 2 the data and noise, 3 the metric and readout. The contributor answers them personally. Then the experiment runs on computers Stationhouse pays for, and a maintainer reviews the result.\nWork by others waiting for review: " + (prs.items.map((p) => p.title).join("; ") || "none"),
      ideas: ["What do reviewers look for in round 1?", "How do I give a useful review?"], nodes: [
        el("h1", {}, "Get it reviewed, then run it"), el("ol", { className: "big" },
          el("li", {}, el("strong", {}, "Round 1: the claim and its controls. "), "Is it clear what would prove you wrong?"), el("li", {}, el("strong", {}, "Round 2: the data and the noise. "), "Could the result be luck or leaked data?"),
          el("li", {}, el("strong", {}, "Round 3: the metric and the readout. "), "Did you decide what counts before running it?"), el("li", {}, el("strong", {}, "It runs. "), "Approved experiments use computers that Stationhouse pays for. A maintainer checks the result, and it's merged under your name, even if your idea turned out wrong.")),
        el("p", {}, "You answer the questions yourself. To start, save your design as DESIGN.md, then run this from your copy of the project's repository:"), el("pre", { className: "note" }, 'stationhouse design start "Your title"\nstationhouse design round DESIGN.md'),
        section("Help someone else", prs.error ? el("p", { className: "err" }, prs.error) : prs.items.length ? el("div", { className: "cards" }, prs.items.map((p) => el("article", { className: "card" }, el("h3", {}, p.title), el("p", { className: "quiet" }, `By ${p.author || "a contributor"} · ${p.reviewed_by.length ? "Reviewed by " + p.reviewed_by.join(", ") : "No reviews yet"}`), el("div", { className: "row" }, link("Read and review", p.url, "button"))))) : el("p", {}, "Nothing is waiting for a review in this project.")),
      ] };
  },

  async findings() {
    const r = await api("/api/research");
    return { text: "This week's findings:\n" + r.items.map((c) => `${c.project} (${c.date}): ${c.finding}`).join("\n"), ideas: ["Which finding matters most, and why?", "Explain the first one simply"], nodes: [
      el("h1", {}, "What was found this week"), el("p", { className: "quiet" }, r.total ? `${r.shown} of ${r.total} write-ups, across every project.` : "Nothing has been written up this week."),
      el("div", { className: "cards" }, r.items.map((c) => el("article", { className: "card" }, el("p", { className: "quiet" }, `${c.project} · ${c.date}`), el("p", {}, c.finding), el("div", { className: "row" }, link("Read the source", c.url, "button"))))),
    ] };
  },
};

async function show(focus = true) {
  const mine = ++turn, [name = "find", ...args] = location.hash.replace(/^#\//, "").split("/").filter(Boolean).map(decodeURIComponent);
  const view = views[name] ? name : "find", i = STOPS.findIndex(([k]) => k === view);
  $("line").replaceChildren(...STOPS.map(([k, label], j) => el("a", { href: "#/" + k, className: j < i ? "past" : j === i ? "here" : "", ...(j === i ? { "aria-current": "step" } : {}) }, label)));
  $("main").replaceChildren(el("p", { className: "quiet" }, "Getting this from Stationhouse…")); $("ideas").replaceChildren(); pageText = "";
  try {
    const v = await views[view](...args); if (mine !== turn) return;
    pageText = v.text; $("main").replaceChildren(...v.nodes.filter(Boolean)); $("ideas").replaceChildren(...v.ideas.map((t) => button(t, () => ask(t))));
  } catch (e) { if (mine !== turn) return; $("main").replaceChildren(el("h1", {}, "That didn't load"), el("p", { className: "err" }, e.message), button("Try again", () => show())); }
  if (focus) $("main").focus({ preventScroll: true }); window.scrollTo(0, 0);
}

let sound = null, saying = 0;
// Jarvis's own voice, sentence by sentence. The browser's local voice steps in when that one isn't installed.
async function say(text) {
  const mine = ++saying, was = sound; sound = null;
  window.speechSynthesis?.cancel();
  if (was) { was.pause(); return; }
  const make = (t) => fetch("/api/speak", { method: "POST", headers: { "X-Jarvis": "1" }, body: t }).then((r) => (r.ok ? r.blob() : null)).catch(() => null);
  const parts = text.slice(0, 6000).match(/[^.!?]+[.!?]*\s*/g) || [];
  let next = make(parts[0] || "");
  for (let i = 0; i < parts.length; i++) {
    const blob = await next; if (mine !== saying) return;
    if (!blob) return browserSay(parts.slice(i).join(""));
    next = parts[i + 1] ? make(parts[i + 1]) : null;
    const url = URL.createObjectURL(blob); sound = new Audio(url);
    await new Promise((done) => { sound.onended = sound.onpause = sound.onerror = done; sound.play().catch(done); });
    URL.revokeObjectURL(url); if (mine !== saying) return;
  }
  sound = null;
}
function browserSay(text) {
  if (!("speechSynthesis" in window)) return;
  const u = new SpeechSynthesisUtterance(text.slice(0, 3000)), voices = speechSynthesis.getVoices().filter((v) => v.localService && v.lang.startsWith("en"));
  if (voices[0]) u.voice = voices[0]; speechSynthesis.speak(u);
}
let busy = false;
async function ask(question) {
  question = question.trim(); if (!question || busy) return;
  busy = true; $("ask").querySelector("[type=submit]").disabled = true;
  const out = el("p", { className: "answer" }, "Thinking. The first answer can take a minute on a laptop."); $("chat").replaceChildren(el("p", { className: "said" }, question), out);
  try {
    const r = await fetch("/api/ask", { method: "POST", headers: { "X-Jarvis": "1" }, body: JSON.stringify({ question, page: pageText }) });
    if (!r.ok) throw new Error((await r.json()).error);
    const read = r.body.getReader(), dec = new TextDecoder(); let text = "";
    for (;;) { const { done, value } = await read.read(); if (done) break; text += dec.decode(value, { stream: true }); out.textContent = text; }
    if (!text.trim()) throw new Error("Jarvis had no answer. Try asking another way.");
    if ($("aloud").checked) say(text);
  } catch (e) { out.className = "answer err"; out.textContent = e instanceof TypeError ? "Jarvis has stopped. Start it again from the terminal." : e.message; }
  busy = false; $("ask").querySelector("[type=submit]").disabled = false;
}
$("ask").addEventListener("submit", (e) => { e.preventDefault(); const t = $("q").value; $("q").value = ""; ask(t); });
$("q").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("ask").requestSubmit(); } });

let recorder = null;
$("mic").addEventListener("click", async () => {
  if (recorder) { recorder.stop(); return; }
  let stream; try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch { $("model").textContent = "Your browser blocked the microphone. Allow it for this page, or type."; return; }
  const parts = []; recorder = new MediaRecorder(stream); recorder.ondataavailable = (e) => parts.push(e.data);
  recorder.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop()); recorder = null; $("mic").textContent = "Writing it down…"; $("mic").disabled = true;
    try { const r = await api("/api/transcribe", new Blob(parts)); if (r.text) $("q").value = r.text; else $("model").textContent = "I didn't catch any words. Try again a little closer."; } catch (e) { $("model").textContent = e.message; }
    $("mic").textContent = "Speak"; $("mic").disabled = false; $("q").focus();
  };
  recorder.start(); $("mic").textContent = "Stop and use this";
});

(async () => {
  api("/api/status").then((s) => { $("mic").hidden = !s.voice || !navigator.mediaDevices; $("model").textContent = s.model === "ready" ? `Answers come from ${s.name}, on this computer. It can be wrong.` : s.model === "missing" ? `Jarvis needs its model. Run: ollama pull ${s.name}` : "Ollama isn't running, so Jarvis can't answer yet. The rest of the screen works."; }).catch(() => {});
  try {
    const { items } = await api("/api/projects"); $("project").replaceChildren(...items.map((p) => el("option", { value: p.id }, p.title)));
    const linked = decodeURIComponent(location.hash).match(/^#\/understand\/([^/]+)\//)?.[1];
    project = [linked, project].find((p) => items.some((i) => i.id === p)) || items[0]?.id || ""; $("project").value = project;
  } catch (e) { $("main").replaceChildren(el("h1", {}, "I can't reach Stationhouse"), el("p", { className: "err" }, e.message), button("Try again", () => location.reload())); return; }
  $("project").addEventListener("change", (e) => { project = e.target.value; store.set("project", project); if (location.hash.startsWith("#/understand")) go("find"); else show(); });
  window.addEventListener("hashchange", () => show()); show(false);
})();
