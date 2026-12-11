#!/usr/bin/env bash
# Stop only a live service recorded by this exact immutable consent package.
set -euo pipefail
cd /home/thilina-jayaranga/Documents/string-isonoise
.venv/bin/python - "${1:?CONSENT_CAMPAIGN.json required}" <<'PY'
import re,subprocess,sys
from pathlib import Path
from tools.final_grid_v2.common import read,require
c=read(sys.argv[1]);found=[]
for path in Path(c['runtime_bindings_root']).glob('*/service.txt'):
    runtime=read(path.parent/'RUNTIME_CAMPAIGN.json')
    require(Path(runtime['consent_campaign']).resolve()==Path(sys.argv[1]).resolve(),'Service belongs to another consent')
    name=path.read_text().strip()
    require(re.fullmatch(r'string-isonoise-grid-resumable-[0-9a-f]{32}\.service',name),'Invalid recorded service name')
    result=subprocess.run(['systemctl','--user','is-active','--quiet',name])
    if result.returncode==0:
        subprocess.run(['systemctl','--user','stop',name],check=True);found.append(name)
print('Stopped:',found)
PY
