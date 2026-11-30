#!/usr/bin/env bash
# Real liver (BodyParts3D) instead of the procedural mock.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(cd ../.. && pwd)"
SLICER="${SLICER:-$HOME/Downloads/Slicer-5.12.3-linux-amd64/Slicer}"
rm -rf out
MESH="${MESH:-assets/liver-bodyparts3d.obj}"

DISPLAY="${DISPLAY:-:100}" "$SLICER" --no-splash --python-script mesh_prep.py -- \
    --mesh "$MESH" --object-name "BodyParts3D liver" --width 110
"$ROOT/.venv/bin/python" make_scene.py --from out/mesh-truth.json
"$ROOT/.venv/bin/python" find_markers.py

DISPLAY="${DISPLAY:-:100}" "$SLICER" --no-splash --python-script rebuild.py
"$ROOT/.venv/bin/python" plot_results.py
