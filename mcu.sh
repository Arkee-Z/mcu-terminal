#!/bin/sh
# Cross-platform MCU Terminal Kit launcher for Linux/macOS.
# It only locates a Python 3 interpreter and runs mcu.py next to this file.
set -eu

SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)

if command -v python3 >/dev/null 2>&1; then
    PYTHON=python3
elif command -v python >/dev/null 2>&1; then
    PYTHON=python
else
    echo "ERROR: Python 3 not found. Install Python 3 and reopen the terminal." >&2
    exit 1
fi

exec "$PYTHON" "$SCRIPT_DIR/mcu.py" "$@"
