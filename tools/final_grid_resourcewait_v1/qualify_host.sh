#!/usr/bin/env bash
# A V3-bound qualification uses the unchanged bounded V2 host probes.
set -euo pipefail
ROOT=/home/thilina-jayaranga/Documents/string-isonoise
cd "$ROOT"
exec bash tools/final_grid_oom_v1/qualify_host.sh "$@"
