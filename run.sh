#!/bin/sh
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
"$SCRIPT_DIR/.venv/bin/python" "$SCRIPT_DIR/ffmpeg_setup.py"
exec "$SCRIPT_DIR/.venv/bin/python" "$SCRIPT_DIR/app.py"
