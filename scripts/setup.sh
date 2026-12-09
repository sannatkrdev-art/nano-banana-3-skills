#!/bin/bash
# nano-banana-3 setup: checks ffmpeg, Node 18+, Chrome/Chromium; installs puppeteer-core (no browser
# download) into node_modules; makes a private Python environment in .venv with numpy, OpenCV, Pillow
# (and Apple Vision bindings on macOS for the free local mode); says which provider key it can see.
# Safe to run again. Never prints a key.
#   scripts/setup.sh
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
OK=1
say() { printf '%-10s %s\n' "$1" "$2"; }
mac() { [ "$(uname)" = "Darwin" ]; }

FF="${FFMPEG:-$(command -v ffmpeg || true)}"
if [ -n "$FF" ] && command -v ffprobe >/dev/null; then say ffmpeg "ok"
else OK=0; say ffmpeg "MISSING"; if mac; then echo "           install: brew install ffmpeg"; else echo "           install: sudo apt install ffmpeg"; fi; fi

if command -v node >/dev/null && [ "$(node -p 'process.versions.node.split(".")[0]')" -ge 18 ]; then say node "ok ($(node -v))"
else OK=0; say node "MISSING or older than 18"; if mac; then echo "           install: brew install node"; else echo "           install Node 18+ from nodejs.org"; fi; fi

CH="${CHROME:-}"
for p in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "/Applications/Chromium.app/Contents/MacOS/Chromium" /usr/bin/google-chrome /usr/bin/google-chrome-stable /usr/bin/chromium /usr/bin/chromium-browser; do
  [ -z "$CH" ] && [ -x "$p" ] && CH="$p"
done
if [ -n "$CH" ]; then say chrome "ok"; else OK=0; say chrome "MISSING (install Google Chrome, or set CHROME=/path/to/chrome)"; fi

if [ -f "$SKILL/node_modules/puppeteer-core/package.json" ]; then say npm "ok (puppeteer-core present)"
elif command -v npm >/dev/null; then
  echo "npm        installing puppeteer-core (about 30 MB, no browser download) ..."
  (cd "$SKILL" && npm install --no-audit --no-fund --loglevel=error) && say npm ok || { OK=0; say npm "install FAILED"; }
else OK=0; say npm "MISSING"; fi

# Python: $NB3_PY if set, else a private .venv made from python3.12 / 3.13 / 3.11 / 3.10 (OpenCV and the
# macOS Vision bindings ship wheels for these), else the plain python3.
PY="${NB3_PY:-}"
if [ -z "$PY" ]; then
  if [ ! -x "$SKILL/.venv/bin/python" ]; then
    BASE=""
    for v in python3.12 python3.13 python3.11 python3.10 python3; do
      b="$(command -v $v || true)"
      if [ -n "$b" ] && "$b" -c 'import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)' 2>/dev/null; then BASE="$b"; break; fi
    done
    if [ -z "$BASE" ]; then OK=0; say python "MISSING: install Python 3.10 to 3.13 (for example: brew install python@3.12)"
    else
      echo "python     making a private environment in .venv from $("$BASE" -V 2>&1) ..."
      "$BASE" -m venv "$SKILL/.venv" || { OK=0; say python "venv FAILED"; }
    fi
  fi
  [ -x "$SKILL/.venv/bin/python" ] && PY="$SKILL/.venv/bin/python"
fi
if [ -n "$PY" ]; then
  PKGS="numpy opencv-python-headless pillow"
  mac && PKGS="$PKGS pyobjc-framework-Vision pyobjc-framework-Quartz"
  if ! "$PY" -c "import numpy, cv2, PIL" 2>/dev/null || { mac && ! "$PY" -c "import Vision, Quartz" 2>/dev/null; }; then
    if [ "$PY" = "$SKILL/.venv/bin/python" ]; then
      echo "python     installing $PKGS ..."
      "$PY" -m pip install --quiet --disable-pip-version-check $PKGS || { OK=0; say python "pip install FAILED"; }
    else
      echo "           NB3_PY is set to your own Python; install into it: $PY -m pip install $PKGS"
    fi
  fi
  if "$PY" -c "import numpy, cv2, PIL" 2>/dev/null; then say python "ok ($("$PY" -V 2>&1))"; else OK=0; say python "numpy / OpenCV / Pillow missing"; fi
  if mac; then
    if "$PY" -c "import Vision, Quartz" 2>/dev/null; then say vision "ok (free local mode available)"
    else say vision "missing: the free local mode needs pyobjc-framework-Vision and pyobjc-framework-Quartz"; fi
  else say vision "not macOS: the free local mode is not available. Use your own cut-outs (--layers) or a paid provider."; fi
fi

# Provider and key: only says found / not found.
if [ -n "$PY" ] && "$PY" -c "import numpy" 2>/dev/null; then
  echo "provider:"; "$PY" "$SKILL/scripts/nb3.py" provider show | sed 's/^/           /'
fi

if [ $OK = 1 ]; then echo "ready"; echo "next: scripts/test.sh (offline tests), then scripts/nb3 run examples/candle/photo.jpg out/candle"
else echo "fix the lines above, then run this again"; exit 1; fi
