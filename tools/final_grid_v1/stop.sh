#!/usr/bin/env bash
set -euo pipefail
cd /home/thilina-jayaranga/Documents/string-isonoise
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:.
exec .venv/bin/python -m tools.final_grid_v1.stop "${1:?Recorded service_identity.json required}"
