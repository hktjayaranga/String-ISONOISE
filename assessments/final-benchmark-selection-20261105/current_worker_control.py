import json,sys
from pathlib import Path
OUT=Path(__file__).resolve().parent;sys.path.insert(0,str(OUT))
from run_checks import *
from tools.expanded_v9.controller import verify_clean_reference_evidence

def main():
 r=read(OUT/'disposable/118A_recovery/learn_request.json');folder=OUT/'disposable/current-dispatch-source-control'
 result=stages(r['subject'],r['split'],folder,domain=r['domain']);assert result['status']=='PASS'
 package=dict(evidence=str(folder/'evidence'),clean_reference_evidence=str(folder/'clean_reference_evidence.jsonl'),clean_reference_sha256=sha(folder/'clean_reference_evidence.jsonl'))
 verify_clean_reference_evidence(package)
 save('current_worker_controller_schema_test.json',dict(status='PASS',scope='DISPOSABLE_NONFINAL',production_scope_executed=False,stages=result,existing_controller_clean_reference_schema='PASS',implementation_sha256=sha(OUT/'engineering.py'),limitations='Fresh disposable dispatch exercises the same prepare/build/learn/audit implementation. Real production scope and external researcher approval are deliberately not executed.'))
if __name__=='__main__':main()
