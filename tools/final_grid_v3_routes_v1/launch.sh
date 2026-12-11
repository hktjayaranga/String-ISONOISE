#!/usr/bin/env bash
# V3 verifier entry point; all resource/service policy remains V2's fixed policy.
set -euo pipefail
ROOT=/home/thilina-jayaranga/Documents/string-isonoise
cd "$ROOT"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$ROOT/src:$ROOT"
CAMPAIGN=$(realpath -- "${1:?Exact separately approved campaign JSON required}")
.venv/bin/python -m tools.final_grid_v3_routes_v1.route_check "$CAMPAIGN"
.venv/bin/python -m tools.final_grid_v3_routes_v1.cli check "$CAMPAIGN"
.venv/bin/python -c 'from tools.final_grid_v3_routes_v1.route_check import host_idle;print(host_idle())'
mapfile -t LIMITS < <(.venv/bin/python - "$CAMPAIGN" <<'PY'
import sys,json
from pathlib import Path
c=json.loads(Path(sys.argv[1]).read_text());r=json.loads(Path(c['execution_controls']).read_text())
for key in ['study_memory_bytes','study_pids','cleanup_seconds','campaign_seconds']:print(r[key])
PY
)
SERVICE="string-isonoise-grid-$(date -u +%Y%m%dT%H%M%SZ)-$$.service"
BASE="$ROOT/results/expanded-fixed-v9/v11/standalone-full-grid-launches"
mkdir -p "$BASE"
LOGDIR=$(mktemp -d "$BASE/launch-XXXXXX")
printf '%s\n' "$SERVICE" > "$LOGDIR/service.txt"
printf 'Service: %s\nLog: %s\n' "$SERVICE" "$LOGDIR/execution.log"
systemd-run --user --collect --unit="$SERVICE" \
  --property=Type=exec --property=Delegate=yes --property=Restart=no \
  --property="StandardOutput=append:$LOGDIR/execution.log" --property="StandardError=append:$LOGDIR/execution.log" \
  --property=KillMode=control-group --property="TimeoutStopSec=${LIMITS[2]}s" \
  --property="RuntimeMaxSec=${LIMITS[3]}s" --property="MemoryMax=${LIMITS[0]}" \
  --property="TasksMax=${LIMITS[1]}" --working-directory="$ROOT" \
  --setenv="FINAL_GRID_SERVICE=$SERVICE" --setenv=PYTHONDONTWRITEBYTECODE=1 \
  --setenv="PYTHONPATH=$ROOT/src:$ROOT" \
  "$ROOT/.venv/bin/python" -m tools.final_grid_v3_routes_v1.cli run "$CAMPAIGN"
.venv/bin/python - "$SERVICE" "$LOGDIR/service_identity.json" <<'PYREC'
import sys,subprocess
from tools.final_grid_v2.common import identity
from tools.final_grid_v2.evidence_store import create
invocation=subprocess.check_output(['systemctl','--user','show',sys.argv[1],'-p','InvocationID','--value'],text=True).strip()
create(sys.argv[2],dict(service=sys.argv[1],invocation_id=invocation,boot_id=identity()['boot_id']))
PYREC
printf 'Submitted once. Read status/receipts; submission is not scientific success.\n'
