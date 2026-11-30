#!/usr/bin/env bash
# Render the scene, find the markers, and rebuild the surface inside Slicer.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(cd ../.. && pwd)"
SLICER="${SLICER:-$HOME/Downloads/Slicer-5.12.3-linux-amd64/Slicer}"
rm -rf out

"$ROOT/.venv/bin/python" make_scene.py
"$ROOT/.venv/bin/python" find_markers.py

if [[ ! -x "$SLICER" ]]; then
    echo "Slicer not found at $SLICER; set SLICER=/path/to/Slicer" >&2
    exit 1
fi
DISPLAY="${DISPLAY:-:100}" "$SLICER" --no-splash --python-script rebuild.py
"$ROOT/.venv/bin/python" plot_results.py
