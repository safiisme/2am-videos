#!/usr/bin/env bash
# One-time setup for a fresh run. Safe to re-run.
set -e
cd "$(dirname "$0")"
pip install --break-system-packages -q kokoro-onnx playwright cairocffi soundfile scipy pillow numpy >/dev/null
(cd engine && npm install --silent >/dev/null 2>&1)
mkdir -p models
[ -s models/kokoro.onnx ] || curl -sSL -o models/kokoro.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
[ -s models/voices.bin ]  || curl -sSL -o models/voices.bin  https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
command -v google-chrome >/dev/null || command -v chromium >/dev/null || python3 -m playwright install chromium
fc-list | grep -qi "Inter" || echo "WARNING: Inter font missing; text will fall back to sans-serif"
echo SETUP_OK
