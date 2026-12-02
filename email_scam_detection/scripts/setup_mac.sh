#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
python_bin=${PYTHON:-python3.12}
"$python_bin" -c 'import platform,sys; assert sys.platform == "darwin" and platform.machine() == "arm64" and sys.version_info[:2] in {(3,11),(3,12)}, "Use a native arm64 Python 3.11 or 3.12 on macOS."'
"$python_bin" -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
