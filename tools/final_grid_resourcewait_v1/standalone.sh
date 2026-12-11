#!/usr/bin/env bash
# Researcher-operated V3 launcher-fix preparation; no resume, retry, or substitution.
set -euo pipefail
cd /home/thilina-jayaranga/Documents/string-isonoise
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src:$PWD"
PKG="$PWD/assessments/rq2-rq4-resource-wait-continuation-v1-20261126/release-authorizable"
CAMPAIGN="$PKG/CONSENT_CAMPAIGN.json"
EVIDENCE=$(realpath -- "${1:?Researcher-owned amendment consent text required}")
if [[ ! -e "$PKG/RESEARCHER_CONSENT.json" ]]; then
  .venv/bin/python -m tools.final_grid_resourcewait_v1.approval --campaign "$CAMPAIGN" --evidence "$EVIDENCE" --researcher H.K.T.Jayaranga
fi
.venv/bin/python -m tools.final_grid_resourcewait_v1.route_check "$CAMPAIGN"
.venv/bin/python - "$CAMPAIGN" <<'PY'
import sys
from tools.final_grid_v2.common import read
from tools.final_grid_resourcewait_v1.route_check import host_idle
from tools.final_grid_v2.resources import host_snapshot,check_health
c=read(sys.argv[1]);host_idle();check_health(host_snapshot(c['output']),read(c['execution_controls']),initial=True)
PY
INPUTS=$(.venv/bin/python - "$CAMPAIGN" <<'PY'
import sys,json
c=json.load(open(sys.argv[1]));print(c['execution_controls']);print(c['environment_sha256'])
PY
)
mapfile -t VALUES <<< "$INPUTS"
RUN_ID=$(.venv/bin/python -c 'import uuid;print(uuid.uuid4().hex)')
RUN_DIR="$PKG/terminal-runs/$RUN_ID"
mkdir -p "$RUN_DIR"
exec > >(tee -a "$RUN_DIR/terminal.log") 2>&1
QUAL="$RUN_DIR/qualification"
BINDING="$PKG/runtime-bindings/$RUN_ID"
bash tools/final_grid_resourcewait_v1/qualify_host.sh "${VALUES[0]}" "$PKG/IMPLEMENTATION_FINGERPRINTS.json" "${VALUES[1]}" "$QUAL"
.venv/bin/python - "$CAMPAIGN" "$QUAL/qualification.json" <<'PY'
import sys
from tools.final_grid_v2.common import read
from tools.final_grid_resourcewait_v1.qualification import validate
c=read(sys.argv[1]);c['host_qualification']=sys.argv[2];validate(c)
PY
.venv/bin/python -m tools.final_grid_resourcewait_v1.runtime_binding --campaign "$CAMPAIGN" --qualification "$QUAL/qualification.json" --output "$BINDING"
RUNTIME="$BINDING/RUNTIME_CAMPAIGN.json"
printf '%s\n' "$RUNTIME" > "$RUN_DIR/runtime-campaign-path.txt"
.venv/bin/python -m tools.final_grid_resourcewait_v1.route_check "$RUNTIME"
bash tools/final_grid_resourcewait_v1/launch.sh "$RUNTIME"
printf 'Status: .venv/bin/python -m tools.final_grid_v2.status %q\n' "$RUNTIME"
