"""Separate read-only acceptance of saved fixture evidence; no runtime authority."""
import argparse,json,hashlib,pathlib

def read(p):return json.loads(pathlib.Path(p).read_text())
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def require(value,message):
 if not value:raise AssertionError(message)

def main():
 ap=argparse.ArgumentParser();ap.add_argument('receipt');ap.add_argument('output');a=ap.parse_args();r=read(a.receipt)
 require(r['status']=='PASS' and r['production_identities_consumed']==r['production_learner_fits']==0,'Non-disposable acceptance')
 require(set(r['cases'])=={'normal','timeout','future-unknown','future-integrity','transient','persistent','scientific_equivalence'},'Missing actual-path cases')
 for p in r['implementation']:require(sha(p['path'])==p['sha256'],'Implementation changed since tests')
 checks={};files=[]
 for name,case in r['cases'].items():
  require(case['status']=='PASS','Failed case '+name)
  if name=='scientific_equivalence':
   require(case['baseline_sha256']==case['corrected_sha256'],'Scientific difference')
   checks[name]=case;continue
  root=pathlib.Path(case['fixture_root']);amended=root/'sampler-amendment';plan=read(amended/'RECOVERY_AMENDMENT.json');decision=read(plan['decision_path'])
  require(case['unauthorized']['returncode']!=0 and case['authorized']['returncode']==0,'Authorization boundary untested')
  require(plan['ledger_head'] in pathlib.Path(decision['evidence_path']).read_text(),'Attestation omits historical head')
  require(sha(amended/'RECOVERY_AMENDMENT.json')==decision['amendment_sha256'],'Decision unbound')
  for item in plan['bindings'].values():require(sha(item['path'])==item['sha256'],'Historical fixture evidence changed')
  terminal=read(plan['terminal_path']);audit=read(plan['audit_path']);require(terminal['resume_allowed'] is False and audit['status']=='STOP' and audit['policy_class']=='UNKNOWN_WORKER_FAILURE','Original stop erased')
  c=read(amended/'CONSENT_CAMPAIGN.json');events=[read(p) for p in sorted((pathlib.Path(c['ledger_root'])/'events').glob('*.json'))]
  claims=[e['unit_id'] for e in events if e['kind']=='UNIT_INTENT'];require(len(claims)==len(set(claims)),'Consumed identity repeated')
  corrected=[]
  for p in pathlib.Path(c['output']).glob('*/sampler_amendment.json'):
   uid=p.parent.name;require(uid in plan['remaining_ids'],'Executed outside recovery scope')
   require(read(p)['policy']=='TIMED_BACKGROUND_TRACEBACK_DISABLED','Timed policy absent')
   completion=read(p.parent/'completion.json');argv=completion['execution']['argv'];require('tools.final_grid_samplerfix_v1.entry' in argv and 'worker' in argv,'Actual corrected child not supervised')
   corrected.append(uid)
  for p in (amended/'runtime-bindings').glob('*/RUNTIME_BINDING.json'):
   binding=read(p);require(binding['sampler_recovery_sha256']==decision['amendment_sha256'] and binding['sampler_decision_sha256']==sha(plan['decision_path']),'Runtime proof not specific')
  if name=='future-unknown':require(case['terminal']['resume_allowed'] is False and case['counts']=={'FAILED':2,'VERIFIED':1,'UNATTEMPTED':1},'Future unknown not STOP')
  if name=='future-integrity':require(case['terminal']['resume_allowed'] is False and case['counts']=={'FAILED':1,'COMPLETED_UNVERIFIED':1,'UNATTEMPTED':2},'Future verifier failure not STOP')
  if name=='timeout':require(case['counts']=={'FAILED':2,'VERIFIED':2},'Audited timeout handling changed')
  if name in {'normal','transient'}:require(case['counts']=={'FAILED':1,'VERIFIED':3},'Continuation changed scope')
  if name=='persistent':require(case['counts']=={'FAILED':1,'UNATTEMPTED':3} and case['terminal']['status']=='RESOURCE_WAIT_EXPIRED','RAM wait consumed scope')
  checks[name]=dict(status='PASS',corrected_workers=corrected,historical_files_preserved=case['historical_files_preserved'],claims=claims)
  for p in sorted(root.rglob('*')):
   if p.is_file():files.append(dict(path=str(p),sha256=sha(p)))
 output=dict(status='PASS',independent_process=True,method='Read-only reconstruction from actual fixture worker/timeout/audit/session/ledger artifacts; no acceptance assertions imported',checker_sha256=sha(__file__),acceptance_receipt_sha256=sha(a.receipt),implementation=r['implementation'],checks=checks,evidence_files=files,disposable_only=True,production_identities_consumed=0)
 pathlib.Path(a.output).write_text(json.dumps(output,indent=2));print('PASS independent reconstruction',len(files),'fixture files')
if __name__=='__main__':main()
