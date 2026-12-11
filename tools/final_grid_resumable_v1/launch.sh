#!/usr/bin/env bash
# The same entry point performs consent preflight, qualification, binding and submission.
set -euo pipefail
ROOT=/home/thilina-jayaranga/Documents/string-isonoise
cd "$ROOT"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$ROOT/src:$ROOT"
DISPOSABLE=0
if [[ "${1:-}" == --disposable ]]; then DISPOSABLE=1; shift; fi
CONSENT=$(realpath -- "${1:?Immutable resumable CONSENT_CAMPAIGN.json required}")
ARGS=()
if [[ "$DISPOSABLE" == 1 ]]; then
  ARGS+=(--disposable)
  : "${FINAL_GRID_FIXTURE_SYSTEMD_RUN:?Disposable service runner required}"
  SYSTEMD_RUN="$FINAL_GRID_FIXTURE_SYSTEMD_RUN"
else
  [[ -z "${FINAL_GRID_FIXTURE_SYSTEMD_RUN:-}${FINAL_GRID_FIXTURE_QUALIFICATION:-}" ]] || { echo 'Fixture capabilities forbidden in production' >&2; exit 2; }
  SYSTEMD_RUN=systemd-run
fi
.venv/bin/python -m tools.final_grid_resumable_v1.cli inspect "$CONSENT" "${ARGS[@]}"
mapfile -t INPUTS < <(.venv/bin/python - "$CONSENT" <<'PY'
import sys,json
c=json.load(open(sys.argv[1]))
for key in ('execution_controls','implementation','environment_sha256','runtime_bindings_root','ledger_root'):print(c[key])
PY
)
# The launch lock rejects concurrent preparation before any qualification.
exec 9>"${INPUTS[4]}/.launch.lock"
flock -n 9 || { echo 'Another resumable launch is active' >&2; exit 2; }
RUN_ID=$(.venv/bin/python -c 'import uuid;print(uuid.uuid4().hex)')
RUN="${INPUTS[3]}/terminal-runs/$RUN_ID";mkdir -p "$RUN"
exec > >(tee -a "$RUN/terminal.log") 2>&1
QUAL="$RUN/qualification"
if [[ "$DISPOSABLE" == 1 ]]; then
  .venv/bin/python -m tools.final_grid_resumable_v1.fixture_host "$CONSENT" "$QUAL"
else
  bash tools/final_grid_resourcewait_v1/qualify_host.sh "${INPUTS[0]}" "${INPUTS[1]}" "${INPUTS[2]}" "$QUAL"
fi
RUNTIME=$(.venv/bin/python -m tools.final_grid_resumable_v1.runtime_binding --consent "$CONSENT" --qualification "$QUAL/qualification.json")
printf '%s\n' "$RUNTIME" > "$RUN/runtime-campaign-path.txt"
.venv/bin/python -m tools.final_grid_resumable_v1.cli check "$RUNTIME" "${ARGS[@]}"
mapfile -t LIMITS < <(.venv/bin/python - "$RUNTIME" <<'PY'
import sys,json
c=json.load(open(sys.argv[1]));r=json.load(open(c['execution_controls']))
for k in ('study_memory_bytes','study_pids','cleanup_seconds','campaign_seconds'):print(r[k])
PY
)
SERVICE="string-isonoise-grid-resumable-${RUN_ID}.service"
printf '%s\n' "$SERVICE" > "$(dirname "$RUNTIME")/service.txt"
"$SYSTEMD_RUN" --user --collect --unit="$SERVICE" --property=Type=exec --property=Delegate=yes --property=Restart=no --property=KillMode=control-group --property="TimeoutStopSec=${LIMITS[2]}s" --property="RuntimeMaxSec=${LIMITS[3]}s" --property="MemoryMax=${LIMITS[0]}" --property="TasksMax=${LIMITS[1]}" --property="StandardOutput=append:$RUN/execution.log" --property="StandardError=append:$RUN/execution.log" --working-directory="$ROOT" --setenv="FINAL_GRID_SERVICE=$SERVICE" --setenv=PYTHONDONTWRITEBYTECODE=1 --setenv="PYTHONPATH=$ROOT/src:$ROOT" "$ROOT/.venv/bin/python" -m tools.final_grid_resumable_v1.cli resume "$RUNTIME" "${ARGS[@]}"
printf 'Submitted once: %s\nRuntime: %s\n' "$SERVICE" "$RUNTIME"
