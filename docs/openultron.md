# Using the Stationhouse tools in OpenUltron

The six read-only tools of this project also work inside [OpenUltron](https://github.com/codeWithNitish01/OpenUltron), a community assistant derived from Stanford's [OpenJarvis](https://github.com/open-jarvis/OpenJarvis). This is separate from Jarvis on the screen and is not needed for it.

OpenUltron's floating orb does not load tool servers, so a question spoken to it does not reach these tools. `ultron chat --voice` uses the same code as typed chat and is expected to work, but it has not been tried with a microphone.

---

## Setup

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
