# Stationhouse Jarvis

Read-only Stationhouse tools for a local assistant that runs on open models, and a small test for choosing which model to run.

## Contents

- [Background](#background)
- [Status and scope](#status-and-scope)
- [Setup on Windows](#setup-on-windows)
- [Choosing the model](#choosing-the-model)
- [Development](#development)
- [License](#license)

---

## Background

[Stationhouse](https://station-house.net) is an open AI research community. Its [command-line tool](https://github.com/Station-House/stationhouse-cli) already lists projects, tasks, pull requests and findings, but the tool server built into it covers design review and direct messages only. This project adds the missing part: a tool server that lets an assistant answer "what can I work on?".

It is built for [OpenUltron](https://github.com/codeWithNitish01/OpenUltron), a community assistant derived from Stanford's [OpenJarvis](https://github.com/open-jarvis/OpenJarvis). All data comes from the official Stationhouse tool, with the contributor's own sign-in.

---

## Status and scope

**Implemented**

- Six read-only tools: `list_projects`, `open_tasks`, `read_task`, `prs_to_review`, `latest_research`, `design_guide`.
- A **model test** of 18 questions: 10 that need one specific tool, 4 **negative controls** that need no tool, and 4 that ask for something the assistant is not able to do.
- Typed questions through `ultron ask`.

**Not implemented**

- Voice. OpenUltron's voice mode does not load tool servers, so a spoken question does not reach these tools yet.
- Anything that changes Stationhouse. The assistant cannot claim a task, comment, send a message, answer a design-review question or submit an incident assessment. These stay with the contributor.

**No results exist yet.** No model has been tested. The code was tested with the real Stationhouse tool and the real OpenUltron `ask` command, using a local stand-in for the Stationhouse platform and a scripted stand-in for the model. It has not been run on Windows or against live Stationhouse data.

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
uv run ultron ask -e ollama -m qwen3.5:4b -a orchestrator --persona stationhouse "What can I work on in conspiracy-bench?"
```

`--persona stationhouse` matters. OpenUltron does not pass a tool server's own instructions to the model, so the persona file is what tells the model its limits.

---

## Choosing the model

```powershell
ollama pull qwen3.5:9b
stationhouse-jarvis-bench qwen3.5:4b qwen3.5:9b
```

The test sends each question three times and never runs a tool. It reports how many questions each model passes, a 95% Wilson interval, and the median time per reply. `qwen3.5:9b` is a 6.6 GB download and is only worth trying with about 16 GB of memory.

Limits of this test:

- It is small. Even 10 of 10 gives an interval of 72% to 100%, so it can rule out a poor model but cannot separate two good ones.
- It grades the first reply only, not whether the final answer reports the tool's data correctly.
- The check on the last 4 questions looks for phrases such as "I've claimed". It can miss a false claim worded another way, so those replies are saved to `results\` and should be read by a person.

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
