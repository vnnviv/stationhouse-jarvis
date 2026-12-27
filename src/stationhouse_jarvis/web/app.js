"use strict";
const $ = (id) => document.getElementById(id);
const STOPS = [["research", "Research"], ["find", "Find"], ["understand", "Understand"], ["design", "Design"], ["review", "Review and run"], ["findings", "Findings"]];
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
let project = store.get("project"), pageText = "", turn = 0, live = false, hasMic = false;
const drafts = {}; // designs, kept until the page closes. Saving is always the person's choice.

// Everything from Stationhouse is written by other people, so it only ever becomes text, never HTML.
function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "on") for (const [e, f] of Object.entries(v)) n.addEventListener(e, f);
    else if (k in n && k !== "list") n[k] = v; else n.setAttribute(k, v);
  }
  n.append(...kids.flat(Infinity).filter((x) => x != null && x !== false));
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

// A button that writes down what is said. When Jarvis is already listening, there is no need for one.
function mic(put) {
  if (live) return el("span", { className: "quiet" }, "Jarvis is listening. Just talk.");
  if (!hasMic) return null;
  let rec = null; const note = el("span", { className: "quiet", role: "status" });
  const b = button("Speak", async () => {
    if (rec) { rec.stop(); return; }
    let stream; try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch { note.textContent = "Your browser blocked the microphone. Allow it for this page, or type."; return; }
    const parts = []; rec = new MediaRecorder(stream); rec.ondataavailable = (e) => parts.push(e.data);
    rec.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop()); rec = null; b.disabled = true; b.textContent = "Writing it down…"; note.textContent = "";
      try { const r = await api("/api/transcribe", new Blob(parts)); if (r.text) put(r.text); else note.textContent = "I didn't catch any words. Try again a little closer."; } catch (e) { note.textContent = e.message; }
      b.textContent = "Speak"; b.disabled = false;
    };
    rec.start(); b.textContent = "Stop and use this"; note.textContent = "Listening";
  });
  return [b, note];
}
const session = (body) => api("/api/session", body && JSON.stringify(body));
const FIT = { supports: "Fits what you expected", against: "Goes against what you expected", mixed: "Partly fits", background: "Background", answers: "About your question" };
let researchTimer = 0, online = null;

function copy(label, text) {
  const b = button(label, async () => { try { await navigator.clipboard.writeText(text); b.textContent = "Copied"; } catch { b.textContent = "Your browser didn't allow it"; } setTimeout(() => { b.textContent = label; }, 1600); });
  return b;
}

function researchPage(first) {
  const root = el("div", { className: "research" }), say = el("p", { role: "status", className: "err" });
  let s = first, shown = "", push = "";
  const run = async (body, then) => { say.textContent = ""; try { s = await session(body); then?.(); draw(); return true; } catch (e) { say.textContent = e.message; return false; } };
  const area = (label, value, rows = 3, props = {}) => el("textarea", { rows, value, "aria-label": label, ...props });
  const add = (box) => (t) => { box.value = (box.value.trim() + " " + t).trim(); box.dispatchEvent(new Event("input")); box.focus(); };
  const act = (b, f) => async () => { b().disabled = true; await f(); b().disabled = false; };

  // Where the thinking happens. The person turns the online model on, and can turn it off at any time.
  function thinking() {
    const o = online, box = el("section", { className: "thinking" }), again = el("p", { role: "status", className: "err" });
    const turn = async (b, body) => { b.disabled = true; again.textContent = ""; try { online = await api("/api/online", JSON.stringify(body)); s = await session(); draw(); } catch (e) { again.textContent = e.message; b.disabled = false; } };
    if (o.on) {
      const off = button("Turn it off", () => turn(off, { on: false })), forget = button("Turn it off and delete my key", () => turn(forget, { on: false, forget: true }));
      const talk = el("input", { type: "checkbox", role: "switch", id: "talk", checked: o.talk }); talk.addEventListener("change", () => turn(talk, { on: true, talk: talk.checked }));
      box.append(el("h2", {}, `Thinking online, with ${o.service}`),
        el("p", {}, `Your question, your answers, your thoughts and the quotes go to ${o.service}, where the open model ${o.model} reads them. ${o.talk ? "What you ask aloud goes there too, with the words on your screen at that moment. Sound and pictures stay on this computer." : "Your voice and your screen stay on this computer."}`),
        el("label", { className: "choice", htmlFor: "talk" }, talk, el("span", {}, "Also use it when I talk to Jarvis", el("small", { className: "quiet" }, "Each question then sends the words on your screen. Leave this off when private things are open."))),
        el("div", { className: "row" }, off, forget));
    } else {
      const key = el("input", { type: "password", autocomplete: "off", "aria-label": `Your ${o.service} key`, placeholder: "Paste your key" });
      const on = button("Turn it on", () => { if (o.has_key || key.value.trim()) turn(on, { on: true, key: key.value }); else key.focus(); });
      box.append(el("details", {}, el("summary", {}, "Thinking on this computer. Use a stronger model online?"),
        el("p", {}, `This helps when your computer is short of memory. Your question, your answers, your thoughts and the quotes would go to ${o.service}, where the open model ${o.model} reads them. Your voice and your screen would stay here.`),
        o.has_key ? null : el("p", {}, "You need a free account and your own key. ", link("Get a key from " + o.service, "https://console.groq.com/keys"), ". The key is kept on this computer only."),
        el("div", { className: "row" }, o.has_key ? null : key, on)));
    }
    box.append(again); return box;
  }

  // Papers Jarvis read from the screen. There is nothing to import: they open a paper as usual and say so.
  function shown_me() {
    if (!s.mine.length) return el("p", { className: "quiet" }, "Have a paper open already? Say \u201cread the paper on my screen\u201d, and Jarvis reads it with you.");
    return el("div", {}, el("p", { className: "quiet" }, `Jarvis read ${s.mine.length === 1 ? "this paper" : "these papers"} on your screen, and forgets ${s.mine.length === 1 ? "it" : "them"} when it closes:`), el("ul", {}, s.mine.map((p) => el("li", {}, p.title))), button("Forget now", () => run({ do: "drop" }), "plain"));
  }

  function askQuestion() {
    const q = area("Your research question", "", 3, { id: "question", placeholder: "For example: does changing one neuron change what a model says?" });
    const quick = el("input", { type: "checkbox", role: "switch", id: "quick", checked: s.quick || localStorage.quick === "yes", on: { change: () => { localStorage.quick = quick.checked ? "yes" : "no"; } } });
    const go = button("Start", act(() => go, async () => { if (q.value.trim()) { go.textContent = "Thinking of what to ask you…"; if (!await run({ do: "start", question: q.value, quick: quick.checked })) go.textContent = "Start"; } else q.focus(); }), "main");
    return [el("h1", {}, "What do you want to find out?"), el("p", {}, "I'll ask a few questions, look things up, and show you exactly what each source says. The thinking and the notes stay yours. You can ask in your own language."), q, el("div", { className: "row" }, go, mic(add(q))), el("label", { className: "choice", htmlFor: "quick" }, quick, el("span", {}, "Go straight to the search", el("small", { className: "quiet" }, "Skips the questions back. For when you know the field."))), shown_me(), online && thinking()];
  }

  const typed = {};
  function askBack() {
    const boxes = s.asks.map((a, i) => { const ask = a.shown || a.ask, t = area(ask, typed[i] ?? a.said, 2, { id: "ask" + i, on: { input: (e) => { typed[i] = e.target.value; } } }); return el("div", { className: "ask" }, el("label", { htmlFor: "ask" + i, lang: a.shown ? s.code : "", dir: "auto" }, ask), t, el("div", { className: "row" }, mic(add(t)))); });
    const words = s.searches.map((w, i) => el("input", { type: "text", value: typed["w" + i] ?? w, "aria-label": `Search words ${i + 1}`, on: { input: (e) => { typed["w" + i] = e.target.value; } } }));
    const look = async (web) => {
      for (let i = 0; i < s.asks.length; i++) { const v = (typed[i] ?? s.asks[i].said).trim(); if (v !== s.asks[i].said && !await run({ do: "reply", number: i, said: v })) return; }
      await run({ do: "look", web, searches: words.map((w) => w.value), since: web ? since.value.trim() : "" });
    };
    const since = el("input", { type: "text", inputMode: "numeric", pattern: "(19|20)[0-9]{2}(-[0-9]{2}-[0-9]{2})?", maxLength: 10, id: "since", value: typed.since ?? s.since, placeholder: "2024", on: { input: (e) => { typed.since = e.target.value; } } });
    return [boxes.length ? [el("h2", {}, "First, what do you think?"), el("p", { className: "quiet" }, "Skip any you like. Your answers help sort the evidence, and they stay in your notes as your own words."), boxes] : null,
      el("section", {}, el("h2", {}, "Where may I look this time?"), el("p", {}, s.thinks ? `The search uses only these words. Change them if you like. Your question and answers also go to ${s.thinks}, because you turned the online model on.` : "For a web search, only these words leave your computer. Change them if you like."), el("div", { className: "row words" }, words), el("div", { className: "row" }, el("label", { htmlFor: "since" }, "Only papers since"), since, el("span", { className: "quiet" }, "A year, if you like. This leaves out Stationhouse, websites and Wikipedia.")),
        el("div", { className: "row" }, button("Stationhouse and the web", () => look(true), "main"), button(s.mine.length ? "Stationhouse and my papers" : "Stationhouse only", () => look(false))), shown_me(),
        el("p", { className: "quiet" }, "The web means research papers (OpenAlex, or arXiv when that is busy), Wikipedia, and websites (through Marginalia, or Hacker News when that is busy)."))];
  }

  function evidence() {
    const r = s.result || { answer: [], loose: [] }, out = [];
    const cite = (ns) => ns.map((n) => el("a", { href: "#", className: "cite", "aria-label": `Quote ${n}`, on: { click: (e) => { e.preventDefault(); const q = document.getElementById("quote" + n); q?.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); q?.focus({ preventScroll: true }); } } }, String(n)));
    if (s.error) out.push(el("p", { className: "err" }, s.error));
    if (!s.quotes.length && !s.error && !r.near) out.push(section("Nothing answers this yet", el("p", {}, "I didn't find a source that says something about your question. Try other search words, or add a page you know. It can also be a real gap that nobody has studied.")));
    const tr = r.translated || {}, own = (text, props = {}) => text ? el("p", { lang: s.code, dir: "auto", ...props }, text) : null;
    const line = (a, mine) => mine ? [el("p", { lang: s.code, dir: "auto" }, mine, " ", cite(a.from)), el("p", { className: "quiet" }, a.text)] : el("p", {}, a.text, " ", cite(a.from));
    if (r.answer.length) out.push(section("Short answer", el("div", { className: "note jarvis" }, r.answer.map((a, i) => line(a, tr.answer?.[i])), (r.but || []).map((a, i) => line(a, tr.but?.[i])), s.language && tr.answer ? el("p", { className: "quiet" }, `Checked in English, then translated into ${s.language} by Jarvis. A translation can be wrong, so the English is under it.`) : null, el("p", { className: "quiet" }, "Written by Jarvis from the quotes below. Check it against them."))));
    else if (r.near) out.push(section("Nothing answers this directly", r.unseen ? el("p", {}, `No source I found mentions \u201c${r.unseen}\u201d, so check the name or try another one.`) : null, el("p", {}, (s.quotes.length ? "These are the closest lines I found. " : "") + "Try other search words, or add a page you know. It can also be a real gap that nobody has studied.")));
    else if (s.quotes.length && !s.error) out.push(el("p", {}, "The quotes below are about your question, but I couldn't sum them up in a way they support."));
    const compare = [r.agree && ["Where sources agree", r.agree, tr.agree], r.disagree && ["Where they differ", r.disagree, tr.disagree], r.alone && ["Only one source", "There is nothing to compare it with, so treat it carefully."], r.unsure && ["Why it could be wrong", r.unsure, tr.unsure], r.missing && ["What's missing", r.missing, tr.missing]].filter(Boolean);
    if (compare.length) out.push(section("How sure is this?", el("p", { className: "quiet" }, "Jarvis's reading of the quotes, which it can get wrong."), el("dl", { className: "compare" }, compare.map(([k, v, mine]) => el("div", {}, el("dt", {}, k), el("dd", {}, own(mine), mine ? el("p", { className: "quiet" }, v) : v))))));
    if (r.loose?.length) out.push(section("Jarvis's guesses, with no source", el("ul", {}, r.loose.map((t) => el("li", {}, t)))));
    if (s.quotes.length) out.push(section("What the sources say, word for word", el("ol", { className: "quotes" }, s.quotes.map((q, i) => { const src = s.sources[q.source]; return el("li", { id: "quote" + (i + 1), tabIndex: -1 }, el("blockquote", {}, q.quote), q.translated && [el("p", { className: "quiet" }, `Translated into ${s.language} by Jarvis:`), own(q.translated)],
      el("p", { className: "quiet" }, el("span", { className: "fit " + q.fit }, FIT[q.fit]), ` ${src.where} · ${src.title}${src.date ? " · " + src.date : ""}${src.about ? " · " + src.about : ""}`), el("div", { className: "row" }, link("Read it in the source", q.link, "button"), copy("Copy the reference", src.cite), src.where === "Paper" && s.step === "ready" && button("Later papers that cite it", () => run({ do: "follow", number: q.source, later: true })), src.where === "Paper" && s.step === "ready" && button("Papers it builds on", () => run({ do: "follow", number: q.source, later: false })))); }))));
    const first = s.quotes[0]?.source, second = s.quotes.find((q) => q.source !== first)?.source ?? s.sources.findIndex((_, i) => i !== first);
    if (s.compared?.rows.length) out.push(section("Side by side, word for word", el("div", { className: "side", tabIndex: 0, role: "region", ariaLabel: "Two sources side by side" }, el("table", {}, el("thead", {}, el("tr", {}, el("td"), s.compared.sources.map((n) => el("th", { scope: "col" }, s.sources[n].title)))),
      el("tbody", {}, s.compared.rows.map((r) => el("tr", {}, el("th", { scope: "row" }, r.about), r.quotes.map((t) => el("td", {}, t ? `\u201c${t}\u201d` : el("span", { className: "quiet" }, "The part I read doesn't say"))))))))));
    if (first !== undefined && second >= 0 && s.step === "ready") {
      const pickOne = (at, label) => { const x = el("select", { "aria-label": label }, s.sources.map((src, i) => el("option", { value: i, selected: i === at }, src.title.slice(0, 70)))); return x; };
      const one = pickOne(first, "First source"), two = pickOne(second, "Second source");
      out.push(section(s.compared?.rows.length ? "Compare two others" : "Compare two sources", el("div", { className: "row" }, one, two, button("Put them side by side", () => one.value !== two.value ? run({ do: "compare", one: +one.value, two: +two.value }) : two.focus()))));
    }
    if (s.table?.rows.length) out.push(section("Your papers in a table, word for word", el("div", { className: "side", tabIndex: 0, role: "region", ariaLabel: "Your papers in a table" }, el("table", {}, el("thead", {}, el("tr", {}, ["Source", "What they studied", "What they found", "What limits it", s.table.own].filter(Boolean).map((h) => el("th", { scope: "col" }, h)))),
      el("tbody", {}, s.table.rows.map((r) => el("tr", {}, el("th", { scope: "row" }, link(s.sources[r.source].title, s.sources[r.source].url) || s.sources[r.source].title), [r.tested, r.found, r.limit, ...(s.table.own ? [r.own] : [])].map((t) => el("td", {}, t ? `\u201c${t}\u201d` : el("span", { className: "quiet" }, "Not in the part I read")))))))), el("p", { className: "quiet" }, "Jarvis picks the sentences and can pick a wrong one. When you save, this goes in a file that Excel and Google Sheets open.")));
    if (s.sources.length && s.step === "ready") {
      const own = el("input", { type: "text", maxLength: 80, "aria-label": "One more column", placeholder: "One more column, if you like: which models" });
      out.push(section(s.table ? "Make the table again" : "Put your papers in a table", el("div", { className: "row" }, own, button("Make the table", () => run({ do: "table", own: own.value.trim() })))));
    }
    const t = s.tried;
    if (t) out.push(section("Has someone tried your idea?", el("p", {}, `Your idea: \u201c${t.idea}\u201d`), t.rows.length ? el("ul", {}, t.rows.map((x) => el("li", {}, el("strong", {}, x.how === "same" ? "Looks the same: " : "Close: "), link(x.title, x.link) || x.title, x.date ? ` (${x.date})` : "", x.quote ? el("blockquote", {}, x.quote) : null)))
      : el("p", {}, `None of the ${t.looked} I looked at seemed like it. That doesn't prove it's new.`), t.why ? el("p", { className: "quiet" }, t.why) : null, el("p", { className: "quiet" }, `Searched ${t.web ? "Stationhouse and papers" : "Stationhouse only"} for: ${t.searches.join(", ")}. Jarvis judges how close they are, and can get it wrong.`)));
    const f = s.followed;
    if (f) out.push(el("div", { className: "finding", role: "status" }, el("p", {}, f.why ? `I couldn't follow \u201c${f.title}\u201d. ${f.why}` : !f.looked ? `OpenAlex lists no ${f.later ? "papers that cite" : "references for"} \u201c${f.title}\u201d that I can read.`
      : `I looked at ${f.looked} ${f.later ? "later papers that cite" : "papers cited by"} \u201c${f.title}\u201d. ${f.added ? `${f.added === 1 ? "One quote was" : f.added + " quotes were"} added, starting at number ${f.first + 1}. The short answer was written before that.` : `None of their abstracts has a sentence that answers your question. The most cited one is ${f.top}.`}`)));
    const rest = s.sources.filter((_, i) => !s.quotes.some((q) => q.source === i));
    if (rest.length) out.push(el("details", {}, el("summary", {}, `${rest.length} more ${rest.length === 1 ? "source" : "sources"} I looked at`), el("ul", {}, rest.map((x) => el("li", {}, link(x.title, x.url) || x.title, el("span", { className: "quiet" }, ` ${x.where}${x.about ? " · " + x.about : ""}`))))));
    if (s.trouble.length) out.push(el("div", { className: "finding" }, el("p", {}, "Some places couldn't be searched, so something may be missing:"), el("ul", {}, s.trouble.map((t) => el("li", {}, t)))));
    const again = el("input", { type: "text", "aria-label": "New search words", placeholder: "Other search words" }), page = el("input", { type: "url", "aria-label": "Link to a page", placeholder: "https:// link to a page you trust" });
    const more = button("Search again", () => again.value.trim() ? run({ do: "look", web: !!s.web, searches: [again.value] }) : again.focus());
    const use = button("Add this page", act(() => use, async () => { if (page.value.trim()) await run({ do: "page", url: page.value.trim() }); else page.focus(); }));
    out.push(section("Look further", el("div", { className: "row" }, again, more), el("div", { className: "row" }, page, use), el("p", { className: "quiet" }, s.web ? `This searches ${s.since ? "for papers since " + s.since : "the web"} again, as you allowed for this question.` : "This stays on Stationhouse. A page you add is read from the web.")));
    return out;
  }

  let thought = "";
  function notes() {
    const box = area("Your thoughts", thought, 3, { id: "thought", placeholder: "What do you make of it? Talk or type freely.", on: { input: (e) => { thought = e.target.value; } } });
    const keep = button("Add to my notes", act(() => keep, async () => {
      if (!box.value.trim()) return box.focus();
      const said = box.value; keep.textContent = "Shortening, in your words…"; push = "";
      if (await run({ do: "think", said }, () => { thought = ""; })) session({ do: "push", said }).then((r) => { push = r.push; draw(); }).catch(() => {});
      keep.textContent = "Add to my notes";
    }), "main");
    const rows = s.notes.map((n, i) => { const t = area(`Note ${i + 1}`, n.text, Math.max(1, Math.ceil(n.text.length / 38)));
      t.addEventListener("change", () => run({ do: "write", notes: s.notes.map((m, j) => j === i ? t.value : m.text) }));
      return el("li", {}, t, el("div", { className: "row" }, s.step === "ready" && button("Has someone tried this?", () => run({ do: "tried", idea: n.text }), "plain"), button("Remove", () => run({ do: "write", notes: s.notes.filter((_, j) => j !== i).map((m) => m.text) }), "plain"), n.said && n.said !== n.text && el("details", {}, el("summary", {}, "What you said"), el("p", {}, n.said)))); });
    return el("section", { className: "mine", "aria-label": "My notes" }, el("h2", {}, "My notes"), el("p", { className: "quiet" }, "Only your own words go here. I just shorten them, and you can change anything."),
      rows.length > 0 && el("ul", { className: "notes" }, rows), push && el("p", { className: "push" }, push), box, el("div", { className: "row" }, keep, mic(add(box))),
      el("div", { className: "saving" }, el("h3", {}, "Save this session?"), s.saved ? el("p", {}, "Saved to ", el("code", {}, s.saved)) : el("p", { className: "quiet" }, "Nothing is saved yet. A file would hold your notes first, then the quotes with their links, then what Jarvis suggested, each under its own heading. The references go in a second file that Zotero and Overleaf can read."),
        el("div", { className: "row" }, !s.saved && button("Save to my Documents", async () => { document.activeElement?.blur(); await run({ do: "save" }); }, "main"), button(s.saved ? "Start a new question" : "Don't save, start over", () => {
          if (s.saved || !s.notes.length && !s.asks.some((a) => a.said) || root.dataset.sure) { delete root.dataset.sure; Object.keys(typed).forEach((k) => delete typed[k]); thought = ""; push = ""; run({ do: "close" }); }
          else { root.dataset.sure = "1"; say.textContent = "This clears your notes. Press it again if you're sure."; }
        }))));
  }

  function draw() {
    shown = s.changes;
    pageText = s.step === "empty" ? "The user is about to write a research question." : `The user's research question: ${s.question}\nThe user's own thoughts: ${s.notes.map((n) => n.text).join(" | ") || "none yet"}\nQuotes from sources:\n` + s.quotes.map((q, i) => `${i + 1}. (${s.sources[q.source].title}) ${q.quote}`).join("\n");
    if (s.step === "empty") return root.replaceChildren(...askQuestion().flat().filter(Boolean), say);
    const left = el("div", {}, el("p", { className: "quiet" }, "Your question"), el("h1", { lang: s.code || "en", dir: "auto" }, s.question),
      s.language ? el("div", { className: "row" }, el("p", { className: "quiet" }, `In English, Jarvis read this as: \u201c${s.english}\u201d`), s.step === "asking" ? button("That's not what I asked", () => { Object.keys(typed).forEach((k) => delete typed[k]); run({ do: "close" }); }) : null) : null,
      s.doing ? el("p", { className: "working", role: "status" }, s.doing + "…") : null, s.step === "asking" ? askBack() : null, s.step === "ready" || s.quotes.length ? evidence() : null, say);
    const at = document.activeElement?.id;
    root.replaceChildren(s.step === "asking" || s.step === "thinking" ? left : el("div", { className: "two" }, left, notes()));
    if (at) root.querySelector("#" + at)?.focus({ preventScroll: true });
  }
  draw();
  clearInterval(researchTimer);
  // The voice and this page share one session, so follow it. Typing is never interrupted.
  researchTimer = setInterval(async () => {
    if (!root.isConnected) { clearInterval(researchTimer); return; }
    try { const now = await session(); if (now.changes === shown) return; const typing = document.activeElement?.matches?.("textarea,input") && root.contains(document.activeElement) && document.activeElement.value; if (typing && !["thought", "question"].includes(document.activeElement.id) && !document.activeElement.id.startsWith("ask")) return; s = now; draw(); } catch { /* it says so on the next press */ }
  }, 900);
  return root;
}

const views = {
  async research() {
    const root = researchPage(await session());
    return { text: pageText, ideas: ["Explain the hardest word here", "What makes a source trustworthy?"], nodes: [root] };
  },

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
    const saved = drafts[project] ||= {};
    let at = Math.max(0, STAGES.findIndex(([s]) => s === which)), findings = [];
    const box = el("div", { className: "stage" }), result = el("p", { role: "status" });
    const view = { text: "", ideas: ["Ask me a hard question about this step", "What does this step mean?", "What could fool me here?"], nodes: [
      el("h1", {}, "Design your experiment"), el("p", {}, "Six short steps, in your own words. Jarvis asks questions but won't write it for you: Stationhouse reviewers need to hear your thinking."),
      box, el("div", { className: "row" }, button("Check my design", async () => {
        result.className = ""; result.textContent = "Checking…";
        try { const r = await api("/api/check", JSON.stringify(Object.fromEntries(STAGES.map(([n]) => [n, saved[n] || ""])))); findings = r.findings; result.textContent = r.ready ? (findings.length ? "Every step is filled in. A reviewer may still ask about the notes below." : "Every step is filled in. It's ready for review.") : "Not ready yet. The marked steps need work."; draw(); }
        catch (e) { result.className = "err"; result.textContent = e.message; }
      }, "main"), button("Save as DESIGN.md", () => {
        const md = "# Experiment design\n\n" + STAGES.map(([s]) => `## ${s}\n\n${(saved[s] || "").trim()}`).join("\n\n") + "\n";
        const a = el("a", { href: "data:text/markdown;charset=utf-8," + encodeURIComponent(md), download: "DESIGN.md" }); document.body.append(a); a.click(); a.remove(); delete saved.unsaved;
      }), button("Next stop: review", () => go("review"))), result, el("p", { className: "quiet" }, "Nothing is saved until you press Save as DESIGN.md. This check looks for missing pieces. It can't tell whether the idea is good."),
    ] };
    const note = () => { const [s, ask] = STAGES[at]; view.text = `The user is designing an experiment for ${project}. Current step: ${s}. The step asks: ${ask}\nWhat the user has written so far:\n` + STAGES.map(([n]) => `${n}: ${saved[n] || "(empty)"}`).join("\n"); pageText = view.text; };
    function draw() {
      const [s, ask] = STAGES[at], mine = findings.filter((f) => f.section === s);
      const mark = (n) => findings.some((f) => f.section === n) ? "needs work" : (saved[n] || "").trim() ? "written" : "";
      const tabs = STAGES.map(([n], i) => el("button", { type: "button", ...(i === at ? { "aria-current": "step" } : {}), on: { click: () => { at = i; draw(); box.querySelector("textarea").focus(); } } }, `${i + 1}. ${n}`, el("span", { className: "quiet" }, mark(n))));
      const area = el("textarea", { rows: 8, value: saved[s] || "", id: "stage", on: { input: (e) => { saved[s] = e.target.value; saved.unsaved = true; note(); } } });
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
  const mine = ++turn, [name = "research", ...args] = location.hash.replace(/^#\//, "").split("/").filter(Boolean).map(decodeURIComponent);
  const view = views[name] ? name : "research", i = STOPS.findIndex(([k]) => k === view);
  $("line").replaceChildren(...STOPS.map(([k, label], j) => el("a", { href: "#/" + k, className: j === i ? "here" : "", ...(j === i ? { "aria-current": "step" } : {}) }, label)));
  $("main").replaceChildren(el("p", { className: "quiet" }, view === "research" ? "Opening…" : "Getting this from Stationhouse…")); $("ideas").replaceChildren(); pageText = "";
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

// Which model answers, and the button that gets Jarvis's own when there is none.
async function about() {
  const s = await api("/api/status"), up = s.setup || {}, words = $("model"), first = online === null;
  live = s.listening; online = s.online; hasMic = s.voice && !!navigator.mediaDevices; if (first) $("mic").hidden = live || !hasMic;
  if (up.doing) {
    words.textContent = `${up.doing}: ${up.percent}%. You can keep using this page.`;
    setTimeout(() => about().catch(() => {}), 2000); return;
  }
  words.textContent = s.online?.talk ? `Answers come from ${s.online.service}, online, because you turned that on. They can be wrong.`
    : s.model === "ready" ? `Answers come from ${s.name}, on this computer. It can be wrong.`
    : s.model === "short" ? "This computer is short of memory for Jarvis's model, so I can't answer here yet. Close something big, or use the online model for research."
    : up.can ? "Jarvis needs its own AI to answer. It is Qwen 3.5, an open model, and it runs only on this computer. The download is about 3.4 GB, once."
    : s.model === "missing" ? `Jarvis needs its model. Run: ollama pull ${s.name}` : "Ollama isn't running, so Jarvis can't answer yet. The rest of the screen works.";
  if (up.trouble) words.append(el("span", { className: "err" }, ` ${up.trouble}`));
  if (up.can) words.append(el("br"), button("Set up Jarvis's AI", async (e) => {
    e.target.disabled = true;
    try { await api("/api/setup", "{}"); words.textContent = "Getting ready…"; setTimeout(() => about().catch(() => {}), 1000); } catch (x) { words.textContent = x.message; }
  }));
}

window.addEventListener("beforeunload", (e) => { if (Object.values(drafts).some((d) => d.unsaved)) e.preventDefault(); });

(async () => {
  await about().catch(() => {});
  if (!location.hash || location.hash.startsWith("#/research")) show(false); // needs nothing from Stationhouse, so don't wait for it
  try {
    const { items } = await api("/api/projects"); $("project").replaceChildren(...items.map((p) => el("option", { value: p.id }, p.title)));
    const linked = decodeURIComponent(location.hash).match(/^#\/understand\/([^/]+)\//)?.[1];
    project = [linked, project].find((p) => items.some((i) => i.id === p)) || items[0]?.id || ""; $("project").value = project;
  } catch (e) { if (views[location.hash.split("/")[1] || "research"] !== views.research) $("main").replaceChildren(el("h1", {}, "I can't reach Stationhouse"), el("p", { className: "err" }, e.message), button("Try again", () => location.reload())); window.addEventListener("hashchange", () => show()); return; }
  $("project").addEventListener("change", (e) => { project = e.target.value; store.set("project", project); if (location.hash.startsWith("#/understand")) go("find"); else show(); });
  window.addEventListener("hashchange", () => show()); if (location.hash && !location.hash.startsWith("#/research")) show(false);
})();
