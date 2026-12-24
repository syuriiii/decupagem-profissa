#!/usr/bin/env bash
# Instala dependências da skill decupagem-pro (idempotente).
set -e
if ! command -v ffmpeg >/dev/null 2>&1; then
  (apt-get update -qq && apt-get install -y -qq ffmpeg) || brew install ffmpeg
fi
python3 -m pip install -q --disable-pip-version-check faster-whisper gdown rapidfuzz numpy 2>&1 | grep -v -i "warning" || true
python3 -c "import faster_whisper, gdown, rapidfuzz, numpy; print('decupagem-pro: dependências OK')"
