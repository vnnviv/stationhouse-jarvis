#!/usr/bin/env bash
# Sets up Jarvis on a computer in the cloud: Jarvis itself, the engine and the model. About 5 GB is downloaded, once.
set -euo pipefail
cd "$(dirname "$0")/.."

# Notes are saved in Documents/Stationhouse. Here that is a folder in the file list, so that it can be seen and downloaded. Git ignores it.
mkdir -p my-research ~/Documents
[ -e ~/Documents/Stationhouse ] || ln -s "$PWD/my-research" ~/Documents/Stationhouse

pip install -q --no-warn-script-location --disable-pip-version-check zstandard ".[voice]" git+https://github.com/Station-House/stationhouse-cli

if ! command -v ollama >/dev/null; then
  version=0.40.26
  known=af4d3fd9162092b20626fcf1c28903d45fffe4b32a58a10343121467122a802d
  echo "Getting the engine"
  got=$(mktemp -d)
  curl -fsSL --retry 3 -o "$got/engine" "https://github.com/ollama/ollama/releases/download/v$version/ollama-linux-amd64.tar.zst"
  echo "$known  $got/engine" | sha256sum -c -
  python -c 'import sys, zstandard; zstandard.ZstdDecompressor().copy_stream(open(sys.argv[1], "rb"), sys.stdout.buffer)' "$got/engine" |
    sudo tar -C /usr/local --exclude='*cuda*' --exclude='*vulkan*' -xf -  # there is no graphics card here
  rm -rf "$got"
fi

echo "Getting the model"
OLLAMA_HOST=127.0.0.1:11435 ollama serve >/dev/null 2>&1 &
engine=$!
trap 'kill $engine' EXIT
for _ in $(seq 60); do curl -fs http://127.0.0.1:11435/api/version >/dev/null && break; sleep 0.5; done
OLLAMA_HOST=127.0.0.1:11435 ollama pull "${JARVIS_MODEL:-qwen3.5:4b}" >/dev/null 2>&1 || echo "The model didn't arrive. Press the button on Jarvis's page to try again."
echo "Ready"
