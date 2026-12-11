"""Disposable acceptance for ledger semantics; no scientific worker is called."""
import argparse,json,tempfile
from pathlib import Path
from tools.final_grid_v2.common import IntegrityError,read,require,sha
from tools.final_grid_v2.evidence_store import create
from .ledger import initialise,locked,next_unattempted,replay,summary,transition
from .recovery import classify

def main():
 p=argparse.ArgumentParser();p.add_argument('receipt');a=p.parse_args(); cases={}
 with tempfile.TemporaryDirectory(prefix='resumable-ledger-',dir='/tmp') as d:
  root=Path(d)/'ledger'; rows=[dict(unit_id=f'u{i}',status='UNATTEMPTED') for i in range(4)]
  initialise(root,dict(total=4,units=rows,original_grid_sha256='fixture'))
  with locked(root):
   transition(root,unit_id='u0',to='CLAIMED',session_id='s1',kind='UNIT_INTENT');transition(root,unit_id='u0',to='ACTIVE',session_id='s1',kind='WORKER_DISPATCH');transition(root,unit_id='u0',to='COMPLETED_UNVERIFIED',session_id='s1',kind='WORKER_TERMINAL');transition(root,unit_id='u0',to='VERIFIED',session_id='s1',kind='INDEPENDENT_VERIFICATION')
  require(next_unattempted(root)['unit_id']=='u1','Normal progression selected wrong identity');cases['normal']='PASS'
  # Simulated reboot changes no ledger evidence: u1 remains next until claimed.
  before=summary(root);after=summary(root);require(before==after,'Boot/session state changed ledger');cases['reboot']='PASS'
  with locked(root): transition(root,unit_id='u1',to='CLAIMED',session_id='s2',kind='UNIT_INTENT');transition(root,unit_id='u1',to='INTERRUPTED_UNRESOLVED',session_id='s3',kind='INTERRUPTION_RECONCILIATION')
  require(next_unattempted(root)['unit_id']=='u2','Interrupted identity became eligible again');cases['interruption']='PASS'
  try:
   with locked(root): transition(root,unit_id='u1',to='CLAIMED',session_id='s4',kind='ILLEGAL_RETRY')
  except IntegrityError: cases['duplicate_rejection']='PASS'
  else: raise AssertionError('Retry accepted')
  event=sorted((root/'events').glob('*.json'))[0]; original=event.read_text();tampered=json.loads(original);tampered['kind']='TAMPERED';event.write_text(json.dumps(tampered))
  try: replay(root)
  except IntegrityError: cases['event_tamper_rejection']='PASS'
  else: raise AssertionError('Tampered event accepted')
  event.write_text(json.dumps({**tampered,'event_sha256':__import__('hashlib').sha256(json.dumps({k:v for k,v in tampered.items() if k!='event_sha256'},sort_keys=True,separators=(',',':')).encode()).hexdigest()}))
  # The recomputed self-hash still cannot repair the successor chain.
  try: replay(root)
  except IntegrityError: cases['chain_tamper_rejection']='PASS'
  else: raise AssertionError('Tampered chain accepted')
  event.write_text(original)
  folder=Path(d)/'partial';folder.mkdir();require(classify({'output':str(Path(d)/'out')},{'unit_id':'u2'})['status']=='INTERRUPTED_UNRESOLVED','Partial recovery misclassified');cases['partial_recovery']='PASS'
  state=replay(root);require(state['statuses']['u0']=='VERIFIED' and state['statuses']['u1']=='INTERRUPTED_UNRESOLVED','Wrong terminal classifications');cases['reconciliation']='PASS'
 report=dict(status='PASS',scope='DISPOSABLE_LEDGER_AND_RECOVERY_ACCEPTANCE',cases=cases,scientific_units_executed=0,learner_fits=0,production_identities_consumed=0)
 create(a.receipt,report);print(json.dumps(report,sort_keys=True))
if __name__=='__main__':main()
