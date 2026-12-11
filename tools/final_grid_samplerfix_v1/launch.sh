#!/usr/bin/env bash
set -euo pipefail
cd /home/thilina-jayaranga/Documents/string-isonoise
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:$PWD"
exec .venv/bin/python -B -m tools.final_grid_samplerfix_v1.entry launch "$@"
