"""Inert saved-evidence replay with disposable interruption barriers only."""
import time
from pathlib import Path
from tools.final_grid_v2.common import read,require
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resourcewait_v1.domain import disposable

def main(request):
    s=read(request);c=s['campaign'];require(disposable(c),'Inert fixture forbidden in production')
    uid=s['unit_id']
    hold=c.get('fixture_hold_file')
    if hold and Path(hold).read_text().strip()==uid:
        create(Path(s['output'])/'ACTIVE_FIXTURE.json',dict(fixture_only=True))
        while Path(hold).read_text().strip()==uid:time.sleep(.02)
    from tools.final_grid_resourcewait_v1.inert_worker import main as replay
    return replay(request)
