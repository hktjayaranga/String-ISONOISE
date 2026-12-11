"""Researcher entry points; no command dispatches without current authority."""
import argparse,json
from tools.final_grid_v2.common import read,require
from tools.final_grid_resourcewait_v1.domain import disposable
from .authorization import validate_consent,validate_terms,execution_gate
from .safety import prior_sessions,idle
from .controller import install_signals,run
from .ledger import summary,locked
from tools.final_grid_v2.evidence_store import study_lock
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['inspect','preflight','check','resume','status']);p.add_argument('campaign');p.add_argument('--disposable',action='store_true');a=p.parse_args();c=read(a.campaign)
    require(a.disposable==disposable(c),'Disposable and production CLI domains differ')
    if a.command=='preflight':
        validate_terms(c);print('Static scientific/environment/bootstrap preflight PASS; no authority granted')
    elif a.command=='inspect':
        validate_consent(c);prior_sessions(c)
        with study_lock(c['study_lock']),locked(Path(c['ledger_root'])):idle(c)
        print('Consent and operational absence PASS; no unit started')
    elif a.command=='check':execution_gate(c);print('Current runtime, environment, startup resources and ledger PASS; no unit started')
    elif a.command=='status':print(json.dumps(summary(c['ledger_root']),sort_keys=True))
    else:
        install_signals();status=run(a.campaign);print(status);raise SystemExit(0 if status in {'FINITE_CAMPAIGN_ACCOUNTED','INTERRUPTED','RESOURCE_WAIT_EXPIRED'} else 1)
if __name__=='__main__':main()
