#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "Checking SketchyStudio dependencies in: $SKILL_DIR"

for bin in python3 ffmpeg ffprobe; do
  if ! command -v "$bin" >/dev/null 2>&1; then
    echo "Missing required binary: $bin" >&2
    exit 1
  fi
done

if ! python3 -c "import numpy, PIL, requests, edge_tts" >/dev/null 2>&1; then
  echo "Installing Python requirements from $SKILL_DIR/requirements.txt..."
  python3 -m pip install -r "$SKILL_DIR/requirements.txt"
fi

python3 -m py_compile "$SKILL_DIR/sketchy_studio.py" "$SKILL_DIR/commons_fetcher.py"
echo "SketchyStudio setup OK."
