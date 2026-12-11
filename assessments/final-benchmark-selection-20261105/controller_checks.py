import json,sys
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(OUT)]
from reconstruct import save,sha,digest
from tools.expanded_v11 import execution_controller as controller
from tools.expanded_v10.verification import audit_completed
from tools.expanded_v9.common import environment_snapshot
from engineering import read_domain

def main():
 records=[]
 for i,name in enumerate(['118A_recovery','compiler-00']):
  package=OUT/'disposable'/name;req=json.loads((package/'learn_request.json').read_text());receipt=json.loads((package/'source_receipt.json').read_text());validation=json.loads((package/'validation.json').read_text());built=json.loads((package/'build_receipt.json').read_text())
  req['subject']['original_suite_sha256']=req['subject'].get('original_suite_sha256',req['subject'].get('original_test_suite_sha256'))
  folder=OUT/'disposable'/('four-conditions-verified-%d-NOT-FINAL'%i)
  settings=dict(scope='DISPOSABLE_NONFINAL_SMOKE',subject=req['subject'],receipt=receipt,evidence=str(package/'evidence'),validation=validation,build=built.get('build_root'),seed=101,rate=.2,unit_id='DISPOSABLE_FINAL_SELECTION_ENGINEERING_%d'%i,output=str(folder),unit_timeout=120,resource_mode='GC_ONLY',algorithm_sha256=digest({str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/'src').rglob('*.py'))}),environment_sha256=digest(environment_snapshot()))
  old=controller.OUT;controller.OUT=OUT/'disposable'
  try:result=controller.perform(settings,timeout=120)
  finally:controller.OUT=old
  row=dict(subject=[req['subject']['benchmark_family'],req['subject']['subject_identifier']],scope='DISPOSABLE_NONFINAL',result=result)
  if result['status']=='COMPLETED':
   row['raw_audit']=audit_completed(folder);raw=json.loads((folder/'result.json').read_text());row['actual_sison_queries']=raw['conditions']['SISON']['actual_trusted_queries'];row['actual_rnd_queries']=raw['conditions']['RND']['actual_trusted_queries'];row['conditions']=sorted(raw['conditions']);row['N']=raw['N'];row['D']=raw['D'];row['status']='PASS' if row['actual_sison_queries']==row['actual_rnd_queries'] and row['conditions']==['FULL','NC','RND','SISON'] and raw['N']==30 and raw['D']==22 else 'FAIL'
  else:row['status']='FAIL'
  records.append(row);print(json.dumps(row),flush=True)
 save('controller_compatibility.json',dict(status='PASS' if all(r['status']=='PASS' for r in records) else 'FAIL',subjects=records,final_units_executed=0,limitation='Two disposable recovered Codeflaws paths, existing cross-family evidence re-audited separately. GC_ONLY/120s diagnostic resources do not approve final resources.'))
if __name__=='__main__':main()
