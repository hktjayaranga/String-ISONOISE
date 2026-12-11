import importlib.util,json,shutil,sys
from pathlib import Path
OUT=Path(__file__).resolve().parent;sys.path.insert(0,str(OUT))
from run_checks import *

def main():
 first=OUT/'disposable/118A_recovery';r=read(first/'learn_request.json');second=OUT/'disposable/118A_determinism_confirmation'
 result=read(second/'audit_result.json') if second.exists() else stages(r['subject'],r['split'],second,domain=r['domain'])
 assert result['status']=='PASS',result
 from string_isonoise.grammar2fix.evidence_loader import load_evidence
 a=load_evidence(first/'evidence');b=load_evidence(second/'evidence')
 assert a.T==b.T and a.context.f==b.context.f and a.context.fmin==b.context.fmin and a.provenance==b.provenance
 path=ROOT/'external/grammar2fix/Drivers/CodeflawsDriver.py';spec=importlib.util.spec_from_file_location('unmodified_original_codeflaws_driver',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 root=OUT/'disposable/original-driver-parity-corrected';sid=r['subject']['subject_identifier'];folder=root/sid;folder.mkdir(parents=True,exist_ok=False)
 from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject,CProgramTrustedOracle
 receipt=read(first/'source_receipt.json');build=read(first/'build_receipt.json');cspec=resolve_c_subject('Codeflaws',Path(receipt['mirror_root']),sid,build_root=build['build_root']);oracle=CProgramTrustedOracle(cspec,timeout_seconds=2)
 shutil.copyfile(cspec.buggy_binary,folder/cspec.buggy_source.stem);shutil.copyfile(cspec.golden_binary,folder/cspec.golden_source.stem)
 for p in folder.iterdir():p.chmod(0o700)
 driver=module.CodeflawsDriver(str(root));rows=[]
 for x in sorted(a.T):
  bug=driver.run_test(sid,x[0]);gold=driver.run_test(sid,x[0],correct=True)
  assert bug==oracle.run('buggy',x) and gold==oracle.run('golden',x)
  assert ('Pass' if bug==gold else 'Fail')==a.T[x].value
  rows.append(dict(input=list(x),buggy_output=bug,golden_output=gold,label=a.T[x].value))
 save('original_driver_parity_and_determinism.json',dict(status='PASS',unmodified_original_driver_sha256=sha(path),identity_count=len(rows),raw_outputs=rows,exact_clean_T_reproduced=True,exact_query_provenance_reproduced=True,protected_f_and_fmin_reproduced=True,seed=17,limitation='Defined-input path equivalence only; error suppression and unsupported-input continuation are deliberately not reproduced as semantic labels. No claim of all-subject/all-seed original equivalence.'))
if __name__=='__main__':main()
