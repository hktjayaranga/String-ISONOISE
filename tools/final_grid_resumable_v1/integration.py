"""Actual disposable controller/worker/verifier integration, never science."""
import argparse,json,tempfile
from pathlib import Path
from tools.final_grid_v2.common import identity,read,sha,require
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resourcewait_v1.disposable import build
from .ledger import initialise,summary
from .controller import run

def main():
 p=argparse.ArgumentParser();p.add_argument('receipt');a=p.parse_args()
 with tempfile.TemporaryDirectory(prefix='resumable-integration-',dir='/tmp') as d:
  root=Path(d); fixture=root/'fixture'; base_path=build(fixture);base=read(base_path)
  c=dict(base,ledger_root=str(fixture/'ledger'),session_root=str(fixture/'sessions'),runtime_bindings_root=str(fixture/'bindings-new'),researcher_consent=str(fixture/'CONSENT2.json'),consent_terms=str(fixture/'TERMS2.json'),consent_request=str(fixture/'REQUEST2.md'))
  initialise(c['ledger_root'],dict(total=4,units=[dict(unit_id=u,status='UNATTEMPTED') for u in read(c['remaining_manifest'])['unit_ids']],original_grid_sha256='fixture',inventory_sha256=sha(c['history_inventory']),remaining_manifest_sha256=sha(c['remaining_manifest'])))
  consent=fixture/'CONSENT_CAMPAIGN2.json';create(consent,c)
  terms=dict(model='resumable-final-grid-consent-v1',campaign=c,bindings=dict(manifest=dict(path=c['remaining_manifest'],sha256=sha(c['remaining_manifest'])),implementation=dict(path=c['implementation'],sha256=sha(c['implementation'])),controls=dict(path=c['execution_controls'],sha256=sha(c['execution_controls']))))
  create(c['consent_terms'],terms);Path(c['consent_request']).write_text('CONSENT_TERMS_SHA256: '+sha(c['consent_terms']))
  create(c['researcher_consent'],dict(status='CONSENT_RECORDED_NOT_RUNTIME_AUTHORITY',consent_terms_sha256=sha(c['consent_terms'])))
  bind=fixture/'BINDING2.json';create(bind,dict(boot_id=identity()['boot_id'],consent_sha256=sha(consent),qualification_sha256=sha(c['host_qualification'])))
  runtime=dict(c,consent_campaign=str(consent),runtime_binding=str(bind),session_id='fixture-session')
  runtime_path=fixture/'RUNTIME2.json';create(runtime_path,runtime)
  status=run(runtime_path)
  error=Path(c['session_root'])/'fixture-session'/'ERROR.json'
  require(status=='FINITE_CAMPAIGN_ACCOUNTED','Disposable controller did not finish: '+(error.read_text() if error.exists() else status))
  result=summary(c['ledger_root']);require(result['counts']=={'VERIFIED':4},'Wrong ledger final disposition')
  for uid in read(c['remaining_manifest'])['unit_ids']:
   require((Path(c['output'])/uid/'inert_worker_entry.json').exists(),'Worker boundary not reached')
   require((Path(c['session_root'])/'fixture-session'/'units'/uid/'audit.json').exists(),'Verifier boundary not reached')
 report=dict(status='PASS',scope='ACTUAL_DISPOSABLE_RESUMABLE_CONTROLLER_WORKER_VERIFIER',final=status,ledger=result,scientific_worker_called=False,learner_fits=0,production_identities_consumed=0)
 create(a.receipt,report);print(json.dumps(report,sort_keys=True))
if __name__=='__main__':main()
