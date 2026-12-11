#!/usr/bin/env bash
# Disposable host tests only; never accepts a scientific campaign.
set -euo pipefail
ROOT=/home/thilina-jayaranga/Documents/string-isonoise
cd "$ROOT"
CONTROLS=$(realpath -- "${1:?controls JSON required}")
IMPLEMENTATION=$(realpath -- "${2:?implementation inventory required}")
ENV_SHA=${3:?frozen environment digest required}
OUTPUT=$(realpath -m -- "${4:?new create-only qualification output required}")
SERVICE="string-isonoise-grid-qualification-$(date -u +%Y%m%dT%H%M%SZ)-$$.service"
MEMORY=$(.venv/bin/python -c 'import json,sys;print(json.load(open(sys.argv[1]))["study_memory_bytes"])' "$CONTROLS")
exec systemd-run --user --wait --pipe --collect --unit="$SERVICE" \
 --property=Type=exec --property=Delegate=yes --property=Restart=no \
 --property=KillMode=control-group --property=TimeoutStopSec=2s --property=RuntimeMaxSec=1800s \
 --property="MemoryMax=$MEMORY" --property=TasksMax=8192 \
 --setenv="FINAL_GRID_SERVICE=$SERVICE" --setenv=PYTHONDONTWRITEBYTECODE=1 \
 --setenv="PYTHONPATH=$ROOT/src:$ROOT" --working-directory="$ROOT" \
 "$ROOT/.venv/bin/python" -m tools.final_grid_oom_v1.qualify_host "$CONTROLS" "$IMPLEMENTATION" "$ENV_SHA" "$OUTPUT"
