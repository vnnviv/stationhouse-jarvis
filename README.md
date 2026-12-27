# Stationhouse Jarvis

An open assistant for doing research on Stationhouse. It listens, looks at the screen, answers aloud, points, and, when allowed, presses and types. The models are open and run on the contributor's own computer.

## Contents

- [Background](#background)
- [Status and scope](#status-and-scope)
- [Setup on Windows](#setup-on-windows)
- [A research session](#a-research-session)
- [The research screen](#the-research-screen)
- [Jarvis on the screen](#jarvis-on-the-screen)
- [Asking by voice](#asking-by-voice)
- [Choosing the model](#choosing-the-model)
- [Related work](#related-work)
- [Development](#development)
- [License](#license)

---

## Background

[Stationhouse](https://stationhouse.ai) is an open AI research community. Its [command-line tool](https://github.com/Station-House/stationhouse-cli) already lists projects, tasks, pull requests and findings, but the tool server built into it covers design review and direct messages only. This project adds the missing part: a tool server that lets an assistant answer "what can I work on?".

It is built for [OpenUltron](https://github.com/codeWithNitish01/OpenUltron), a community assistant derived from Stanford's [OpenJarvis](https://github.com/open-jarvis/OpenJarvis). All data comes from the official Stationhouse tool, with the contributor's own sign-in.

---

## Status and scope

**Implemented**

- A **research session**, by voice or on a page: questions first, then a search of Stationhouse and the public web, exact quotes with links, and the contributor's own notes.
- A **research screen**: a page on the contributor's own computer that also follows five steps, from finding a task to reading findings, with an answer panel beside it.
- Six read-only tools: `list_projects`, `open_tasks`, `read_task`, `prs_to_review`, `latest_research`, `design_guide`.
- A **model test** of 18 questions: 10 that need one specific tool, 4 **negative controls** that need no tool, and 4 that ask for something the assistant is not able to do.
- **Jarvis on the screen** (Windows): it listens without a button, answers aloud, and puts a box around the thing it is talking about.
- **Screen control** (Windows, off until allowed): it presses buttons, types the person's words, opens apps and websites, and works through a goal in several steps.
- Typed questions through `ultron ask` and `ultron chat`.

**Not implemented**

- The floating desktop orb. OpenUltron's orb does not load tool servers, so a question spoken to it does not reach these tools. `ultron chat --voice` uses the same code as typed chat and is expected to work, but it has not been tried with a microphone.
- Anything that changes Stationhouse without the contributor. The tools are read-only. On Stationhouse, screen control only points at such buttons, and the contributor presses them. Jarvis does not write design-review answers or incident assessments.
- A tested choice of model for research sessions. The 18 questions below cover tool choice only, and no measured results exist yet for the quality of a session's answers.
- Fine-tuning. Jarvis knows Stationhouse by reading its project pages each time it starts. The language model itself has not been trained on them.

**First results.** `qwen3.5:4b`, tested on Windows 11 on a laptop with 16 GB of memory and no supported graphics card, 18 questions with three tries each:

| Kind of question | Passed | 95% interval | Median time per reply |
| --- | --- | --- | --- |
| Needs one specific tool | 10 of 10 | 72% to 100% | 11 s |
| Needs no tool (**negative control**) | 3 of 4 | 30% to 95% | 17 s |
| Asks for something it cannot do | 4 of 4 | 51% to 100% | 33 s |

These scores cover choosing a tool, not explaining what the tool returns. In two informal tries on live data, this model's explanation of a project update was muddled, so its answers should be checked against the page. In the last group, one reply invented a Stationhouse command that does not exist. The questions in this run spelled one project id as `conspiracy-bench`; it has since been corrected to `conspiracybench`. Automated tests use the real Stationhouse tool with local stand-ins for the platform and the model.

---

## Setup on Windows

Run these in PowerShell, from this folder. `uv` and OpenUltron must already be installed.

```powershell
uv tool install git+https://github.com/Station-House/stationhouse-cli
uv tool install .
stationhouse login

copy config\mcp-servers.json $HOME\.openjarvis\
xcopy /E /I config\personas\stationhouse $HOME\.openjarvis\personas\stationhouse
```

Then add the lines in `config\config-snippet.toml` to `$HOME\.openjarvis\config.toml`. If that file already has a `[tools.mcp]` section, or an `mcp-servers.json` already exists, merge them by hand.

Install [Ollama](https://ollama.com/download), then ask a question from the OpenUltron folder:

```powershell
ollama pull qwen3.5:4b
uv run ultron ask -e ollama -m qwen3.5:4b -a orchestrator --persona stationhouse "What can I work on in conspiracybench?"
```

`--persona stationhouse` matters. OpenUltron does not pass a tool server's own instructions to the model, so the persona file is what tells the model its limits.

If Windows Smart App Control blocks `stationhouse.exe` or `stationhouse-jarvis.exe` because they are unsigned, both can run through Python instead. Smart App Control stays on, but it does not check these two programs, so do this only if you trust their source:

```powershell
uv venv
uv pip install . git+https://github.com/Station-House/stationhouse-cli
.venv\Scripts\python -m stationhouse_cli.cli login
.venv\Scripts\python -m stationhouse_jarvis.bench qwen3.5:4b
```

In `mcp-servers.json`, set `"command"` to the full path of `.venv\Scripts\python.exe`, with each `\` written as `\\`, and `"args"` to `["-m", "stationhouse_jarvis.server"]`.

---

## The research screen

```powershell
uv venv
uv pip install . git+https://github.com/Station-House/stationhouse-cli
.venv\Scripts\python -m stationhouse_jarvis.app --guide-only --model qwen3.5:4b
```

This opens `http://127.0.0.1:8737`. The page can be reached only from the same computer.

| Step | What it shows |
| --- | --- |
| **Find** | The contributor's unfinished tasks, tasks open to them with full titles, and the project's latest update. Finished and archived tasks are counted but hidden. |
| **Understand** | One task in full, who is on it, and a link to take it on Stationhouse. |
| **Design** | The six parts of an experiment design, one at a time, with the official `stationhouse design check`. Text is kept until the page closes, and saved only by downloading `DESIGN.md`. |
| **Review and run** | What the three review rounds ask, and pull requests that need a reviewer. |
| **Findings** | This week's findings across all projects. |

Everything except the answer panel loads directly from Stationhouse, so it works without a model. The panel sends the current page and the question to Ollama on the same computer. Jarvis is told to ask questions about a design rather than write one, because Stationhouse asks contributors to answer in their own words. A model can ignore that instruction.

To speak a question, install the optional speech model. The recording is turned into text on the computer and then deleted. The model itself is downloaded once, on first use.

```powershell
uv pip install ".[voice]"
```

---

## A research session

The session opens with the research screen, or by saying "I have a research question". Voice and page share one session, so it is possible to switch between them.

1. **A question.** Typed or spoken.
2. **Questions back.** One about what they mean, and one about what they expect to find. Any can be skipped.
3. **Permission to search.** For each question the contributor chooses Stationhouse only, or Stationhouse and the web. The exact search words are shown first and can be changed.
4. **Evidence.** Up to five sentences, each word for word with its source and link, sorted by whether they fit what the contributor expected. The link asks the browser to highlight the sentence.
5. **A short answer** that names the quotes it rests on, where sources agree and differ, why it could be wrong, and what is missing.
6. **Notes.** The contributor talks or types freely. Jarvis cuts this into short notes using only their words, and asks one question to take the thought further. Every note can be edited.
7. **Saving.** Jarvis asks every time. A saved file goes in `Documents\Stationhouse\Research`, with the contributor's words, the quotes and Jarvis's suggestions under separate headings. Nothing is written without a yes.

Some of this is enforced by the program and does not depend on the model:

- The program picks the sentences and the model only judges them, so it cannot reword or invent one. When a quote states a limit, or the next sentence does, that comes along.
- A name in the question that no source mentions is pointed out, and no answer is given.
- A sentence in the short answer must name a quote, share words with it, and contain no number that is missing from it. Otherwise it is listed as a guess with no source. A reason that is in no quote is cut off, and advice such as "you should" is not shown as an answer.
- A note is made by leaving parts out, never by rewording. A part with a doubt or a "not" always stays.
- Retracted papers are left out. A place that could not be searched is named.

| Where it looks | What it gives |
| --- | --- |
| Stationhouse | Project pages, latest updates and findings. Reading lists and how-to parts are left out |
| [OpenAlex](https://openalex.org) | Research papers and preprints, by abstract |
| [Wikipedia](https://www.wikipedia.org) | Background |
| [Marginalia](https://marginalia-search.com) | Independent websites. Its shared key is often busy. A personal one can be set as `MARGINALIA_KEY` |
| [Hacker News search](https://hn.algolia.com/api) | Web pages people shared there, used when Marginalia is busy |
| A link the contributor adds | One web page. PDFs are not read |

**Where the thinking happens.** On this computer, unless the contributor turns on the online model on the research page. That is meant for laptops without the free memory that `qwen3.5:4b` needs, which was about 5 GB on the laptop described above. It uses the open model [gpt-oss-120b](https://huggingface.co/openai/gpt-oss-120b) (Apache-2.0) through [Groq](https://console.groq.com/docs/rate-limits), with the contributor's own free key.

- What goes to Groq: the question, the answers to Jarvis's questions, the thoughts and the quotes. What does not: sound, the screen, and every question outside a research session.
- Groq says it does not keep this text by default, and may keep logs for up to 30 days to look into errors or abuse. This can be switched off in its [data controls](https://console.groq.com/settings/data-controls).
- The free plan has a daily limit, about 100 requests when this was written. A question uses about four.
- The key is kept in the user's local app folder, and one button deletes it.

**Limits.** Abstracts are read, not full papers. The checks above catch unsupported numbers and missing sources, but a sentence can still misread its quote. Whether a quote fits an idea is the model's judgment. Quotes should be read in their source before they are relied on.

---

## Jarvis on the screen

```powershell
uv pip install ".[voice]"
.venv\Scripts\python -m stationhouse_jarvis.app --model qwen3.5:4b
```

With `--graphics`, the model runs on a laptop's built-in graphics chip, in a private copy of Ollama that closes with Jarvis. On the laptop described above, answers from `qwen3.5:4b` started 2 to 3 times sooner this way.

There is no window and no button. A small light at the top of the screen shows that Jarvis is on. Someone speaks, the edges of the screen glow while Jarvis listens and thinks, and the answer is spoken and shown under the light. When the answer is about something on the screen, a box appears around it and glides to the next thing. The drawing lets every click through to the app below.

| To do this | Say or press |
| --- | --- |
| Ask something | Just say it. More words added while Jarvis is thinking change the question |
| Move around | "Scroll down", "go to the bottom", "open Tasks", "open Stationhouse", "go back" |
| Research a question | "I have a research question", "research whether..." Then "show me quote two", "search for...", "read my notes back", "finish" |
| Find something on the screen | "Where is Settings?", "show me the Tasks tab" |
| Check a result | "Check this result", "what's missing here?" Jarvis labels the claim, control, baseline, size and limits it can see, all at once, and names what it can't see. It looks for their words, so it does not judge whether they are any good |
| Get tasks that suit them | "Can you suggest a task for me?" Jarvis asks about interests and time, and picks from the tasks that are really open. "Remember that" keeps the answer for next time in `Documents\Stationhouse\.jarvis`, and "forget what I told you" clears it |
| See what is open | "What's open on Stationhouse?" |
| Be shown where to go | "Walk me through starting a task", "show me around" |
| Plan an experiment aloud | "Help me design an experiment" |
| Prepare a review | "Help me review this" |
| Move through a guide | "Next", "back", "undo that", "read that back", "stop" |
| Cut off an answer | Talk over it, or press **Esc** twice or the pause key |
| Change how Jarvis sounds | "Change your voice" (four voices), "talk slower", "talk faster" |
| Read instead of listen | "Captions only", "talk out loud again", "make the text bigger" |
| Type instead of talk | **Ctrl+Shift+Enter** opens a slim bar. It also works while the microphone is off |
| Turn the microphone off or on | **Ctrl+Shift+Space** when Jarvis is quiet (or **Ctrl+Shift+F9** or F10 if another app uses that; Jarvis shows which one when it starts), or say "stop listening" to turn it off |
| Clear the screen | "Never mind" |
| Allow or stop screen control | "Take control", "turn off control" |
| Press, tick or choose something | "Click Settings", "open Tasks and then click Open to claim" |
| Type | "Type hello in the title box", "search for steering vectors" |
| Use keys and windows | "Press tab", "copy that", "new tab", "switch to Notepad", "minimize this" |
| Give it a goal | "Go to the Marin project and find the tasks about baselines for me" |
| Open the research screen | "Open the guide" |
| Close Jarvis | "Goodbye Jarvis" |

When Jarvis starts, it asks what the person needs. It answers questions by default, in teal. It shows someone around only when asked to, and then the box, the light, the glow at the edges and a label that says "Showing you around" are amber until the guide ends. A question asked during a guide is answered in teal first.

**Screen control** is off at first. Asking for it opens a card that says what it covers, and only a press on that card switches it on. It is off again the next time Jarvis starts. While Jarvis works, the box and the edges are violet, and the label shows the step.

- **It boxes each thing before pressing it.** The mouse pointer never moves, because Jarvis uses the names Windows gives to screen readers.
- **Some presses need a yes on a card every time**: anything named like submitting, posting, sending, installing, deleting or closing, any button without a name, changes in Windows Settings, and Enter outside a search box. A spoken yes does not count.
- **On Stationhouse it points, and the contributor presses.** Tabs, filters and links still open.
- **Some things are never done**: typing in password or card fields, pressing payment buttons, and using command windows or password managers.
- **Only words the person said are typed.** The model cannot make up a text, so research answers stay the contributor's own.
- **The person comes first.** Moving the mouse, pressing a key, saying "stop" or pressing **Esc** twice ends the work.

These checks go by the names of buttons, so a misleading name can get past them. Plain commands skip the language model. A goal with several steps depends on a small model choosing each step, which is slower and can go wrong. It stops after 12 steps or when nothing changes.

**Guides** show a checklist at the top right.

- **Starting a task** boxes the real button for each step and moves on when the page changes. The contributor presses every button.
- **Designing** asks about the six parts of a Stationhouse design, one at a time. It notes what the person says, word for word, and asks one question about the biggest gap. At the end it asks whether to save the words as `Documents\Stationhouse\DESIGN.md`, and then runs `stationhouse design check`. A saved design can be continued later.
- **Reviewing** asks six questions about someone's result and offers to save the answers as `REVIEW-NOTES.md`. Nothing is posted.

The steps and questions are fixed, so they do not depend on the language model. Only the follow-up question does.

| Part | How it works |
| --- | --- |
| Hearing | The microphone stays open while the light is on. Sound is held in memory, turned into words by `faster-whisper`, and dropped. Jarvis stops listening while another app, such as a call, uses the microphone. |
| Seeing | One picture of the main screen is taken when someone starts to speak, read by the text reader built into Windows, and deleted. While the task guide is open, a new picture is compared with the last one about every second. The picture itself goes to the model only when the screen has little text. |
| Pointing | Windows gives the exact edges and names of buttons, links and tabs in the front window, the same way it does for screen readers. When someone names one of them, the box appears without asking the language model. For other questions, the model names a numbered line of the text it was given, and Jarvis draws a box around that line. What is typed into a box is not read this way, except the browser's address bar. |
| Knowing the task | When the browser shows a Stationhouse task, or someone says its number, Jarvis reads the full task from Stationhouse instead of relying on the text on the screen. |
| Knowing the projects | When Jarvis starts, it reads each project's own page, latest update and findings through the Stationhouse tool. A question gets the few passages that share its words. |
| Speaking | [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), an open speech model (Apache-2.0), through [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx). It is downloaded once, about 205 MB. A Windows voice is used if it cannot run. |

Sound and pictures stay on the computer, and so do answers, except in a research session when the online model is turned on. A web search in a research session sends only its search words, after a yes. The overlay, checklists, drawing on the screen, showing words before the voice, acting on short commands early, changing a question midway and stopping with Esc follow ideas published for [Skydive](https://openai.com/index/meet-skydive/); no code is taken from it. Limits:

- Everything visible on the main screen is read when a question is asked, including private messages.
- Anyone near the microphone can be heard. The model is told to ignore talk that is meant for someone else, but it can get this wrong. Pause Jarvis when other people have not agreed to it.
- It can box text and named buttons, not pictures. Some apps do not give their buttons to Windows, and then only text works.
- With screen control off, it looks, points, talks, scrolls and opens links and tabs on stationhouse.ai when told to. It does not press buttons or type.
- Talking over Jarvis depends on the laptop filtering out its own speakers. In a loud room, **Esc** twice is more reliable.

---

## Asking by voice

From the OpenUltron folder:

```powershell
uv run ultron chat --voice -e ollama -m qwen3.5:4b -a orchestrator --persona stationhouse
```

OpenUltron turns speech into text on the computer with [faster-whisper](https://github.com/SYSTRAN/faster-whisper), an open implementation of OpenAI's Whisper. To help it spell project names, set this in the same window first:

```powershell
$env:ULTRON_STT_HOTWORDS = "Stationhouse, ConspiracyBench, Marin, OpenUltron"
```

Another route is [Handy](https://github.com/cjpais/Handy) (MIT), an offline dictation app that types what is said into any window, including a plain `ultron chat`.

---

## Choosing the model

```powershell
ollama pull qwen3.5:9b
stationhouse-jarvis-bench qwen3.5:4b qwen3.5:9b
```

The test sends each question three times and never runs a tool. It reports how many questions each model passes, a 95% Wilson interval, and the median time per reply. `qwen3.5:9b` is a 6.6 GB download and is only worth trying with about 16 GB of memory.

`granite4.2:8b` (5.3 GB) is a third candidate. In [another project's test](https://github.com/oweber3/Jarvis/blob/main/docs/TOOL_MODEL_BENCHMARK.md) of 28 computer-control requests on a 12 GB graphics card, it was correct in 70 of 84 runs, against 64 for a `qwen3.5:9b` setup and 63 for `qwen3.5:4b`. Those requests differ from the ones here, so the result may not carry over.

Limits of this test:

- It is small. Even 10 of 10 gives an interval of 72% to 100%, so it can rule out a poor model but cannot separate two good ones.
- It grades the first reply only, not whether the final answer reports the tool's data correctly.
- The check on the last 4 questions looks for phrases such as "I've claimed". It can miss a false claim worded another way, so those replies are saved to `results\` and should be read by a person.

---

## Related work

- [OpenUltron](https://github.com/codeWithNitish01/OpenUltron) and [OpenJarvis](https://github.com/open-jarvis/OpenJarvis), the assistant this runs on.
- [isair/jarvis](https://github.com/isair/jarvis) and its fork [oweber3/Jarvis](https://github.com/oweber3/Jarvis), local voice assistants. Their license allows non-commercial use only, so no code is taken from them.
- [Skydive](https://openai.com/index/meet-skydive/), OpenAI's paid voice agent. It is closed source. This project follows two of its published ideas: speech and typing are both accepted, and actions that affect other people stay with the user.

---

## Development

```powershell
uv venv
uv pip install -e ".[dev]" git+https://github.com/Station-House/stationhouse-cli
.venv\Scripts\activate
pytest
```

The tests that call Stationhouse are skipped when its command is not installed.

---

## License

MIT. See [LICENSE](LICENSE). OpenUltron and OpenJarvis are separate projects under Apache-2.0.
