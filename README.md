# Stationhouse Jarvis

An open voice assistant for doing research on [Stationhouse](https://stationhouse.ai). It listens, looks at the screen, answers aloud, points, and, when allowed, presses and types. It also brings up a next step by itself, one at a time. The models are open and run on the contributor's own computer.

It helps someone think, search and check. It does not write their research for them.

## Contents

- [Quick start](#quick-start)
- [Background](#background)
- [Status and scope](#status-and-scope)
- [A research session](#a-research-session)
- [The research screen](#the-research-screen)
- [Jarvis on the screen](#jarvis-on-the-screen)
- [Choosing the model](#choosing-the-model)
- [Related work](#related-work)
- [Development](#development)
- [License](#license)

---

## Quick start

Needed: Windows 11, [Git](https://git-scm.com), [uv](https://docs.astral.sh/uv/getting-started/installation/), a Stationhouse account, about 5 GB of free disk space, and about 5.5 GB of free memory for the model. In PowerShell:

```powershell
git clone https://github.com/vnnviv/stationhouse-jarvis
cd stationhouse-jarvis
uv venv
uv pip install ".[voice]" git+https://github.com/Station-House/stationhouse-cli
.venv\Scripts\python -m stationhouse_cli.cli login
.venv\Scripts\python -m stationhouse_jarvis.app
```

A small light appears at the top of the screen, and Jarvis says hello. Then just talk. Good first things to say:

- "I have a research question."
- "Can you suggest a task for me?"
- "What does this page want me to do?"

**Ctrl+Shift+Space** turns the microphone off and on. The first start downloads the speech and voice models once.

**Jarvis brings its own AI.** If the computer has none, a card asks before anything is downloaded, about 3.4 GB in total, once. The model is Qwen 3.5 (4B, Apache 2.0). It runs in [Ollama](https://github.com/ollama/ollama) (MIT), and Jarvis fetches only the parts of it that it needs and checks each file against a known fingerprint. To do it later, say "set up your AI" or press the button on the research page. An Ollama that is already installed is used instead.

- **Without a microphone, or on a Mac or Linux:** add `--guide-only` to the last line. Only the research page opens, in the browser. On a Mac (macOS 14 or newer) its button sets up the AI, as on Windows. On Linux, install [Ollama](https://ollama.com/download) first.
- **With a built-in graphics chip:** add `--graphics`. On one laptop, answers then started 2 to 3 times sooner.
- **With too little memory:** open Jarvis [in the cloud](#in-the-cloud), or keep it on the laptop and let an open model run online with a free key. That is off until someone turns it on. See [A research session](#a-research-session).

### In the cloud

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/vnnviv/stationhouse-jarvis?quickstart=1)

This runs the research page and its model on a computer at GitHub, and opens the page in the browser. The laptop needs no free memory, and no key is needed, only a GitHub account.

1. Press the button, then **Create codespace**. The first start downloads about 5 GB there, once, and takes several minutes. Jarvis then opens in a new tab. If it does not, open the **Ports** tab and press the globe next to "Jarvis".
2. For Stationhouse projects and tasks, open a new terminal there and run `python -m stationhouse_cli.cli login`. Web searches work without it.
3. Saved notes appear in the file list on the left, in `my-research`. Download what should be kept, because GitHub deletes a codespace after 30 days without use.

- **What is missing there:** the parts that need the person's own screen. Jarvis cannot point, press, or read an open paper. Questions are typed, or spoken with the microphone button on the page.
- **Cost:** a personal GitHub account includes 120 core hours a month, which is 30 hours on the 4-core computer that Jarvis needs. Without a payment method on the account, it stops at that limit instead of charging ([GitHub's billing page](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces), checked in December 2026). It also stops by itself when nobody uses it. To stop it sooner, use [github.com/codespaces](https://github.com/codespaces).
- **Privacy:** the page is private to the account that opened it. Questions and notes are then on GitHub's computer instead of the person's own.

---

## Background

[Stationhouse](https://stationhouse.ai) is an open AI research community. Its [command-line tool](https://github.com/Station-House/stationhouse-cli) already lists projects, tasks, pull requests and findings, but the tool server built into it covers design review and direct messages only. This project adds the missing part: a tool server that lets an assistant answer "what can I work on?".

It started as an add-on for [OpenUltron](https://github.com/codeWithNitish01/OpenUltron), a community assistant derived from Stanford's [OpenJarvis](https://github.com/open-jarvis/OpenJarvis), and still [works there](docs/openultron.md). All data comes from the official Stationhouse tool, with the contributor's own sign-in.

---

## Status and scope

**Implemented**

- A **research session**, by voice or on a page: questions first, then a search of Stationhouse and the public web, exact quotes with links, and the contributor's own notes.
- A **research screen**: a page on the contributor's own computer that also follows five steps, from finding a task to reading findings, with an answer panel beside it.
- Six read-only tools: `list_projects`, `open_tasks`, `read_task`, `prs_to_review`, `latest_research`, `design_guide`.
- A **model test** of 18 questions: 10 that need one specific tool, 4 **negative controls** that need no tool, and 4 that ask for something the assistant is not able to do.
- **Jarvis on the screen** (Windows): it listens without a button, answers aloud, and puts a box around the thing it is talking about.
- **Offers**: when Jarvis starts, when a Stationhouse page stays open, and after a research session, it may suggest one next step.
- **Screen control** (Windows, off until allowed): it presses buttons, types the person's words, opens apps and websites, and works through a goal in several steps.
- **Its own AI** (Windows and Mac): Jarvis fetches and runs its engine and model itself, after a yes. The model is a general one, not one trained on Stationhouse.
- An **evidence test** of 75 labelled sentences: does a model tell an answer from a sentence that only sounds like one?

**Not implemented**

- Anything that changes Stationhouse without the contributor. The tools are read-only. On Stationhouse, screen control only points at such buttons, and the contributor presses them. Jarvis does not write design-review answers or incident assessments.
- A test of whole answers. The model tests below cover choosing a tool, judging single sentences and choosing papers. No measured results exist yet for whole answers, or for how `gpt-oss-120b` compares.
- Fine-tuning. Jarvis knows Stationhouse by reading its project pages each time it starts. The language model itself has not been trained on them.

**What changed on the `research-session` branch**

- **Research sessions.** One question goes from shaping the idea to quoted evidence, agreement, disagreement, gaps and your own notes. Nothing is saved unless you say so each time.
- **Offers.** Jarvis suggests one next step by itself, at most every five minutes, and stops after two are not taken.
- **Answers about a task.** Time, coding and graphics card needs are quoted from the task, or Jarvis says that the task does not say.
- **Low memory.** When the model cannot load, Jarvis quotes the task or Stationhouse instead of failing. Jarvis also stops the model process from growing as it is used.
- **Online model.** Optional, with your own key, and off until you turn it on.

**Not tested yet**

- The setup of Jarvis's own AI has been tested with stand-ins, and with the real engine and a very small model on GitHub's Windows computers. It has not been tried on a person's laptop, where Windows may treat downloaded programs more strictly.
- Offers, the memory fix and the online model have been tested with stand-ins and on Linux, but not yet by a person on a Windows laptop with a microphone.
- No real key has been used with the online model.
- Finding a Stationhouse page in the browser's address bar has only been checked for scrolling and going back, not for offers.

**Judging evidence.** `qwen3.5:4b` read 75 sentences that were written and labelled for this test, one at a time, once each:

| Questions | Answers found | 95% interval | Other sentences let through | 95% interval |
| --- | --- | --- | --- | --- |
| 8 that were used to write the instructions | 16 of 19 | 62% to 94% | 3 of 31 | 3% to 25% |
| 4 new ones (**held out**) | 10 of 10 | 72% to 100% | 0 of 15 | 0% to 20% |

It was run with Ollama 0.40 on Linux, on the processor only, at about 4 seconds a sentence. The sentences are short and plain. Real abstracts are longer and harder, so real sessions will do worse. An earlier version often dropped sentences that went against what the person expected, and the instructions now rule that out in words. Two of the three answers it still missed were of that kind.

**Choosing a tool.** `qwen3.5:4b`, tested on Windows 11 on a laptop with 16 GB of memory and no supported graphics card, 18 questions with three tries each:

| Kind of question | Passed | 95% interval | Median time per reply |
| --- | --- | --- | --- |
| Needs one specific tool | 10 of 10 | 72% to 100% | 11 s |
| Needs no tool (**negative control**) | 3 of 4 | 30% to 95% | 17 s |
| Asks for something it cannot do | 4 of 4 | 51% to 100% | 33 s |

These scores cover choosing a tool, not explaining what the tool returns. In two informal tries on live data, this model's explanation of a project update was muddled, so its answers should be checked against the page. In the last group, one reply invented a Stationhouse command that does not exist. The questions in this run spelled one project id as `conspiracy-bench`; it has since been corrected to `conspiracybench`. Automated tests use the real Stationhouse tool with local stand-ins for the platform and the model.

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

The session opens with the research screen, or by saying "I have a research question". Voice and page share one session, so it is possible to switch between them. By voice, no page opens unless someone says "open the research page".

Jarvis says what it is doing while it searches, and says when it is the contributor's turn. It then offers to read the quotes one at a time: where each is from, its exact words, and one thing to look at in it. "Next", "go back", "say that again" and "open it" work here. What it means is left to the contributor.

More things to say during a session:

- **A follow-up**, such as "what was the sample size in that one?". It is answered from the quotes and the source, not from the screen.
- **"Who cites this?" and "What does it build on?"** Jarvis looks at up to 25 papers that cite the one they are on, or that it cites. A sentence that answers the question is added as a quote, checked like the others.
- **"Has anyone tried this?"** Jarvis takes the contributor's last note, or the idea they name, and looks for earlier work that did the same. It shows the closest ones with a sentence from each. Finding none is never called proof that an idea is new.
- **"Skip the questions."** For someone who knows the field. Jarvis goes straight to asking where it may search, and uses only their own words. "Always skip the questions" keeps it that way, and "ask me questions first" brings them back. The research page has a switch for it.
- **"Only papers since 2023"**, or "from the last two years". This leaves out Wikipedia, websites and Stationhouse, which don't say when they were written. "Any year" takes the limit away.
- **"What's new since last time?"** Jarvis opens the last saved question and looks only for papers published since then. It starts a month earlier, because some papers are listed late, and leaves out the ones that were quoted before. A paper whose record gives only a year can be missed.
- **"Put them in a table."** Up to eight sources, one in each row: what they studied, what they found and what limits it, plus one more thing the contributor names, as in "make a table with which models they used". Each cell is the source's own sentence, or says that the part it read has none. Saving puts it in a `.csv` file for Excel or Google Sheets.
- **"Compare the two."** Jarvis puts two sources side by side: what they studied, what they found and what limits it. Each part is one of the source's own sentences, or a note that the part it read doesn't say. The contributor judges the difference.
- **"Read the paper on my screen."** With a paper open in a browser or a PDF reader, Jarvis scrolls through it and reads each screen, one or two columns, as a person would. There is nothing to import, and it works without a research question too. If it can't move the window, it reads along while the contributor scrolls, until they say "I'm done". The pictures are deleted as soon as they are read, and the paper is forgotten when Jarvis closes. Letters and numbers can be misread, so quotes from the screen are marked and should be checked on the page.
- **"Read the whole paper."** Jarvis reads all of it: arXiv's web version or PDF, or the free copy that OpenAlex knows of. Later answers use the parts that fit the question.
- **A question in another language**, typed on the research page. Jarvis shows how it read the question in English, searches and checks in English because most papers are in English, and shows the questions back, the answer and each quote in both languages. A translation whose numbers differ from the original is not shown. In a small try with `qwen3.5:4b`, 11 of 12 questions in 12 languages came out right in English. The translated sentences were weak in Hindi, Swahili and Filipino, so the English always stays next to them. Notes stay in the contributor's own words. Buttons, speech and the voice are English only.
- **"Continue my research."** Opens the last saved question with the contributor's notes, and offers to search again.

1. **A question.** Typed or spoken.
2. **Questions back.** One about what they mean, and one about what they expect to find. Any can be skipped.
3. **Permission to search.** For each question the contributor chooses Stationhouse only, or Stationhouse and the web. The exact search words are shown first and can be changed.
4. **Evidence.** Up to five sentences, each word for word with its source and link, sorted by whether they fit what the contributor expected. The link asks the browser to highlight the sentence.
5. **A short answer** that names the quotes it rests on, where sources agree and differ, why it could be wrong, and what is missing.
6. **Notes.** The contributor talks or types freely. Jarvis cuts this into short notes using only their words, and asks one question to take the thought further. Every note can be edited.
7. **Saving.** Jarvis asks every time. A saved file goes in `Documents\Stationhouse\Research`, with the contributor's words, the quotes and Jarvis's suggestions under separate headings. The references are at the end, and in a `.bib` file next to it that Zotero and Overleaf can read. Nothing is written without a yes.

**Everyday words.** Papers have their own names for things, such as "sycophancy" for telling people what they want to hear. Jarvis searches with the researcher's word too. When a result shares few words with the question, the model looks at its title and one sentence and decides whether it is worth reading. In a small test with `qwen3.5:4b` on a cloud computer, five questions that were not used while building this went from 1 of 18 relevant papers kept to 15 of 18, and no unrelated paper was let in. The papers were chosen by hand and mixed with unrelated ones, so this does not measure live searches. Choosing took 12 to 15 seconds on that computer, which has no graphics card.

Some of this is enforced by the program and does not depend on the model:

- The program picks the sentences and the model only judges them, so it cannot reword or invent one. When a quote states a limit, or the next sentence does, that comes along.
- A name in the question that no source mentions is pointed out, and no answer is given.
- A sentence in the short answer must name a quote, share words with it, and contain no number that is missing from it. Otherwise it is listed as a guess with no source. A reason that is in no quote is cut off, and advice such as "you should" is not shown as an answer.
- A note is made by leaving parts out, never by rewording. A part with a doubt or a "not" always stays.
- Retracted papers are left out. A place that could not be searched is named.

| Where it looks | What it gives |
| --- | --- |
| Stationhouse | Project pages, latest updates and findings. Reading lists and how-to parts are left out |
| [OpenAlex](https://openalex.org) | Research papers and preprints, by abstract. It works without a key, up to a daily limit. A [free key](https://help.openalex.org/api/authentication/) raises that limit ten times, and can be set as `OPENALEX_KEY` |
| [arXiv](https://arxiv.org) | Preprints, by abstract, used when OpenAlex finds nothing or its daily limit is used up |
| [Wikipedia](https://www.wikipedia.org) | Background |
| [Marginalia](https://marginalia-search.com) | Independent websites. Its shared key is often busy. A personal one can be set as `MARGINALIA_KEY` |
| [Hacker News search](https://hn.algolia.com/api) | Web pages people shared there, used when Marginalia is busy |
| A link the contributor adds | One web page or PDF. A PDF that is a scan has no words to read |

**Where the thinking happens.** On this computer, unless the contributor turns on the online model on the research page. That is meant for laptops without the free memory that `qwen3.5:4b` needs, which was about 5 GB on the laptop described above. It uses the open model [gpt-oss-120b](https://huggingface.co/openai/gpt-oss-120b) (Apache-2.0) through [Groq](https://console.groq.com/docs/rate-limits), with the contributor's own free key.

- What goes to Groq: the question, the answers to Jarvis's questions, the thoughts and the quotes.
- Groq says it does not keep this text by default, and may keep logs for up to 30 days to look into errors or abuse. This can be switched off in its [data controls](https://console.groq.com/settings/data-controls).
- The free plan has a daily limit, about 100 requests when this was written. A question uses about four.
- **Spoken questions** stay on this computer unless a second box is ticked, "Also use it when I talk to Jarvis". Each question then sends the words that are on the screen at that moment to the smaller [gpt-oss-20b](https://huggingface.co/openai/gpt-oss-20b). Sound and pictures are never sent.
- The key is kept in the user's local app folder, and one button deletes it.

**Limits.** Abstracts are read, not full papers, unless the contributor asks for the whole paper. The checks above catch unsupported numbers and missing sources, but a sentence can still misread its quote. Whether a quote fits an idea is the model's judgment. Quotes should be read in their source before they are relied on.

---

## Jarvis on the screen

```powershell
uv pip install ".[voice]"
.venv\Scripts\python -m stationhouse_jarvis.app --model qwen3.5:4b
```

With `--graphics`, the model runs on a laptop's built-in graphics chip, in a private copy of Ollama that closes with Jarvis. On the laptop described above, answers from `qwen3.5:4b` started 2 to 3 times sooner this way.

**Reading ahead.** Jarvis lets the model read the screen while someone is still talking. With `qwen3.5:4b` on four processor cores under Linux, once the screen had been read, the first word of the model's answer to a short question took a median of 0.5 seconds instead of 5.0 (three made-up screens of about 1,800 tokens). When the question is about a long task that is open on the screen, Jarvis reads that task ahead too. With the task and the longest project passages in the prompt, the first word took 3.8 seconds instead of 12.7. This has not been measured on a laptop.

**Memory.** Ollama keeps a copy of earlier prompts, up to 8 GB of them. With `qwen3.5:4b`, ten different prompts raised the model's memory from 3.7 GB to 5.9 GB in a test on Linux without a graphics chip. The copy that Jarvis starts itself has this turned off, and stayed at 3.8 GB in the same test, with no loss of speed. For an Ollama that was already running, the same can be done by setting `LLAMA_ARG_CACHE_RAM` to `0`. When there is still too little memory, Jarvis quotes the task or the project's own words instead of thinking, and matches tasks by their words.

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
| Take up an offer, or not | "Yes", "tell me more", "no thanks" |
| Stop or bring back offers | "Stop suggesting things", "you can suggest things again" |
| Be shown where to go | "Walk me through starting a task", "show me around" |
| Plan an experiment aloud | "Help me design an experiment" |
| Prepare a review | "Help me review this" |
| Move through a guide | "Next", "back", "undo that", "read that back", "stop" |
| Cut off an answer | Talk over it, or press **Esc** twice or the pause key |
| Change how Jarvis sounds | "Change your voice" (five voices: Playful, Cozy, Bubbly, Little kid, Sunny guy), "talk slower", "talk faster" |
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

**Offers.** Jarvis brings up one thing by itself in three moments, and a "yes" starts it:

- When it starts, it names an unfinished task of the contributor's, once a day, and tasks that opened since last time.
- When a Stationhouse task or project page has been open for 15 seconds, it offers to explain the task or to find one that fits.
- When a research session ends, it names an open task that shares its words.

Offers are at least five minutes apart, never repeat, and never come during a call, a guide, a research session or while someone is talking. After two that nobody takes up, Jarvis stays quiet until its next start. To notice a page, it reads the browser's address bar when the browser shows another page, and it keeps the address only if it is on stationhouse.ai. It takes no picture for this. It works in Edge, Chrome and similar browsers set to English.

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
| Speaking | Five warm, acted voices, spoken by [Chatterbox Turbo](https://huggingface.co/ResembleAI/chatterbox-turbo-ONNX), an open speech model (MIT). It is downloaded once, about 500 MB, and takes about 1 GB of memory. The voices were made up from written descriptions with [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) (Apache-2.0) and copy no real person. If it cannot run or cannot keep up, the smaller [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) (Apache-2.0, about 205 MB) speaks, through [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx), and after that a Windows voice. |

Sound and pictures stay on the computer, and so do questions and answers, unless the online model is turned on for them. A web search in a research session sends only its search words, after a yes. The overlay, checklists, drawing on the screen, showing words before the voice, acting on short commands early, changing a question midway and stopping with Esc follow ideas published for [Skydive](https://openai.com/index/meet-skydive/); no code is taken from it. Limits:

- Everything visible on the main screen is read when a question is asked, including private messages.
- Anyone near the microphone can be heard. The model is told to ignore talk that is meant for someone else, but it can get this wrong. Pause Jarvis when other people have not agreed to it.
- It can box text and named buttons, not pictures. Some apps do not give their buttons to Windows, and then only text works.
- With screen control off, it looks, points, talks, scrolls and opens links and tabs on stationhouse.ai when told to. It does not press buttons or type.
- Talking over Jarvis depends on the laptop filtering out its own speakers. In a loud room, **Esc** twice is more reliable.

---

## Choosing the model

```powershell
ollama pull qwen3.5:9b
stationhouse-jarvis-bench qwen3.5:4b qwen3.5:9b
```

The test sends each question three times and never runs a tool. It reports how many questions each model passes, a 95% Wilson interval, and the median time per reply. `qwen3.5:9b` is a 6.6 GB download and is only worth trying with about 16 GB of memory.

`granite4.2:8b` (5.3 GB) is a third candidate. In [another project's test](https://github.com/oweber3/Jarvis/blob/main/docs/TOOL_MODEL_BENCHMARK.md) of 28 computer-control requests on a 12 GB graphics card, it was correct in 70 of 84 runs, against 64 for a `qwen3.5:9b` setup and 63 for `qwen3.5:4b`. Those requests differ from the ones here, so the result may not carry over.

**Small models for research.** Five open models did two parts of a research session on a cloud computer with 4 processor cores and no graphics card. The labels were written by hand, and the sets are small.

| Model | Answers found, set used while building | Answers found, set kept apart | Wrong sentences let in | Relevant papers kept, of 37 | Unrelated papers let in |
| --- | --- | --- | --- | --- | --- |
| `qwen3.5:4b` | 17 of 19 | 10 of 10 | 4 of 46 | 31 | 1 |
| `gemma4:e2b` | 10 of 19 | 6 of 10 | 2 of 46 | 25 | 3 |
| `qwen3.5:2b` | 6 of 19 | 7 of 10 | 3 of 46 | 15 | 2 |
| `granite4.1:3b` | 5 of 19 | 5 of 10 | 1 of 46 | 21 | 7 |
| `ministral-3:3b` | 3 of 19 | 1 of 10 | 0 of 46 | 18 | 1 |

`qwen3.5:4b` stays the default. The instructions were written with it, which may favor it. `ministral-3:3b` needed a hand-written chat template to run, which may have held it back. `gemma4:e2b` took 2 seconds a sentence against 5, but missed about half of the answers.

The evidence test asks one model to judge 75 sentences. It takes about five minutes:

```powershell
stationhouse-jarvis-bench --evidence qwen3.5:4b
```

Limits of the tool test:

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
uv pip install -e ".[dev]" numpy git+https://github.com/Station-House/stationhouse-cli
.venv\Scripts\activate
pytest
```

The tests that call Stationhouse are skipped when its command is not installed. [CONTRIBUTING.md](CONTRIBUTING.md) lists the rules every change keeps, where things are, and good first changes.

---

## License

MIT. See [LICENSE](LICENSE). OpenUltron and OpenJarvis are separate projects under Apache-2.0.
