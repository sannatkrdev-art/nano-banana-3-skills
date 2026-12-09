#!/bin/sh
# Offline tests (no network, no key, no cost). Uses the same Python as scripts/nb3.
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
PY="${NB3_PY:-}"
[ -z "$PY" ] && [ -x "$SKILL/.venv/bin/python" ] && PY="$SKILL/.venv/bin/python"
[ -z "$PY" ] && PY="$(command -v python3)"
cd "$SKILL" && "$PY" -W ignore::ResourceWarning -m unittest discover -s tests -v
