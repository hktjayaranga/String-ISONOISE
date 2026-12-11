"""Receipt-only qualification fixture. Never claims to qualify the real host."""
import sys
from pathlib import Path
from tools.final_grid_v2.common import read,require,sha
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resourcewait_v1.domain import disposable
from .safety import boot

def main(campaign,output):
    c=read(campaign);require(disposable(c),'Fixture qualification forbidden in production')
    out=Path(output).resolve();require(out.is_relative_to(Path(c['fixture_root']).resolve()),'Fixture escaped /tmp namespace')
    q=read(c['host_qualification']);q.update(implementation_sha256=sha(c['implementation']),simulated_boot=boot(c),evidence_kind='SIMULATED_RECEIPT_NOT_REAL_HOST_QUALIFICATION')
    create(out/'qualification.json',q)
if __name__=='__main__':main(*sys.argv[1:])
