# Contributing

Thank you for helping. Small changes are welcome without asking first. For something larger, please open an issue so that it can be talked through before the work starts.

---

## Rules that every change keeps

1. **The contributor is the author.** Jarvis asks, searches and points. It never writes a finished design, review, assessment or conclusion for someone.
2. **Three things stay visibly apart:** what a source says, what the model suggests, and what the person thinks.
3. **The person decides each time.** Saving, searching the web and anything that reaches other people need a yes for that one case.
4. **On Stationhouse, the person presses the buttons.**
5. **Sound and pictures stay on the computer.** A change that sends anything new out of it has to be off by default and say on the screen what is sent and where.
6. **What can be checked by the program is checked by the program.** Instructions to a model are a help, not a guarantee.

---

## Setting up

```powershell
uv venv
uv pip install -e ".[dev]" numpy git+https://github.com/Station-House/stationhouse-cli
.venv\Scripts\python -m pytest
```

The tests need no model, microphone, screen or Stationhouse account, and also run on a Mac or Linux. The few that use the Stationhouse command are skipped when it is not installed. Every pull request runs them on Windows and Linux.

---

## Where things are

| File in `src/stationhouse_jarvis` | What it does |
| --- | --- |
| `app.py` | Starts everything, talks to the model, serves the page |
| `companion.py` | Hears, looks, answers aloud and points |
| `voice.py`, `voices/` | How Jarvis sounds |
| `offers.py` | Decides when Jarvis may bring something up by itself |
| `hands.py` | Screen control, and what it may never do |
| `guides.py` | The fixed step-by-step guides |
| `research.py` | A research session: questions, evidence, short answer, notes |
| `web_sources.py`, `library.py` | Reading the web, and reading Stationhouse |
| `online.py` | The optional online model |
| `platform.py`, `server.py` | The official Stationhouse command, and the read-only tools |
| `web/` | The page. Plain JavaScript, with nothing to build |
| `windows/` | PowerShell helpers for drawing, reading the screen and finding buttons |
| `bench.py`, `cases.json`, `evidence_cases.json` | Tests for choosing a model |

---

## Good first changes

- Add questions and labelled sentences to `evidence_cases.json`. Write the sentences yourself, and mark them `"held"`.
- Run the model tests on another computer and share the table with the hardware, the model and its size.
- Make the page work better with a screen reader or a keyboard.
- Read the browser's address bar in other languages. `controls.ps1` only knows its English name.

---

## Sending a change

- Add a test that fails without the change.
- Keep it as small as it can be. A new dependency needs a reason.
- Describe results only if they were measured, and say on what computer and with which model.
- Do not commit keys, recordings, screenshots with private content, or files from `Documents\Stationhouse`.
