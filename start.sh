#!/bin/bash
# macOS and Linux
cd "$(dirname "$0")" || exit 1
for PY in /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do command -v "$PY" >/dev/null 2>&1 && "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null && break; PY=; done
if [ -z "$PY" ]; then echo "Python 3.9 or newer is missing. Get it at https://www.python.org/downloads/ and start me again."; read -r -p "Press Enter to close."; exit 1; fi
if ! command -v ffmpeg >/dev/null 2>&1 && [ ! -x /opt/homebrew/bin/ffmpeg ] && [ ! -x /usr/local/bin/ffmpeg ]; then
  if command -v brew >/dev/null 2>&1; then read -r -p "FFmpeg is missing. Install it now with Homebrew? (y/n) " A; [ "$A" = y ] && brew install ffmpeg
  else echo "FFmpeg is missing. Mac: https://brew.sh then: brew install ffmpeg. Linux: install ffmpeg with your package manager."; fi
fi
exec "$PY" -m ccda start
