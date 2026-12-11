"""Independent read-only release verification plus diagnostic assignment ledger."""
import csv,hashlib,json,subprocess,sys,zipfile
from collections import Counter,defaultdict
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];sys.path[:0]=[str(OUT),str(ROOT),str(ROOT/'src')]
from reconstruct import sha,save,key
from production import authorize,OUTPUT,digest
from tools.expanded_v7.packaging import verify_split
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.experiment.noise_injection import plan_noise,apply_manifest
from string_isonoise.randomness import derive_seed
from string_isonoise.io import evidence_digest

def read(p):return json.loads(Path(p).read_text())
def main():
 summary=read(OUT/'summary.json');selected=read(OUT/'selected_subject_manifest.json')['subjects'];excluded=read(OUT/'exclusion_report.json')['subjects'];unresolved=read(OUT/'unresolved_candidates.json')['subjects'];splits={key(s):s for s in read(OUT/'bound_splits.json')['subjects']};sources={key(s):s for s in read(OUT/'bound_source_subjects.json')['subjects']}
 keys=[key(s) for s in selected+excluded+unresolved];assert len(keys)==len(set(keys))==390;assert (len(selected),len(excluded),len(unresolved))==(98,121,171)
 assert len({s['configuration_sha256'] for s in selected})==93
 noise_summary=[];repeats=[];production_count=0
 with (OUT/'noise_assignment_ledger.jsonl').open('x') as ledger:
  for s in selected:
   checked=verify_split(sources[key(s)],splits[key(s)]);p=Path(s['production_evidence_package'])/'evidence' if s['production_evidence_package'] else Path(s['clean_evidence_path']);e=load_evidence(p)
   assert not set(e.T)&set(checked['validation']);assert e.T[e.context.f].value=='Fail';assignments=defaultdict(list);dose=defaultdict(list);count=0
   if s['production_evidence_package']:production_count+=90
   for seed in range(101,3031,101):
    for rate in [.05,.10,.20]:
     noise_seed=derive_seed(seed,'noise',evidence_digest(e.T),rate);m=plan_noise(e.T,e.context,subject=s['subject_identifier'],run_id=e.metadata['run_id'],rate=rate,seed=noise_seed);new=apply_manifest(e.T,e.context,m)
     xs=sorted(x for x in e.T if e.T[x]!=new[x]);assert xs==sorted(c.input for c in m.selected);assert e.context.f not in xs
     identities=[digest(list(x)) for x in xs];sig=digest(identities);assignments[(rate,sig)].append(seed);dose[seed].append(len(xs));count+=1
     ledger.write(json.dumps(dict(subject=list(key(s)),base_seed=seed,noise_seed=noise_seed,requested_rate=rate,realized_flips=len(xs),mutable_count=len(m.eligible),realized_over_mutable=len(xs)/len(m.eligible),realized_over_all_training=len(xs)/len(e.T),selected_input_identity_sha256=identities,assignment_sha256=sig,infeasible=False,scope='VERIFIED_EXISTING_PRODUCTION_CANDIDATE' if s['production_evidence_package'] else 'DISPOSABLE_DIAGNOSTIC_NOT_FUTURE_PRODUCTION',evidence=str(p)),sort_keys=True)+'\n')
   assert count==90
   aliases=sum(len(set(v))<3 for v in dose.values());groups=[dict(rate=rate,assignment_sha256=sig,base_seeds=seeds) for (rate,sig),seeds in assignments.items() if len(seeds)>1]
   for g in groups:repeats.append(dict(subject=list(key(s)),**g))
   noise_summary.append(dict(subject=list(key(s)),distinct_rate_assignment_pairs=len(assignments),dose_alias_repetitions=aliases,repeated_assignment_groups=len(groups),infeasible_assignments=0,scope='EXISTING_PRODUCTION_CANDIDATE' if s['production_evidence_package'] else 'DISPOSABLE_DIAGNOSTIC'))
 save('noise_assignment_summary.json',dict(subjects=noise_summary,repeated_assignment_groups=repeats,ledger_sha256=sha(OUT/'noise_assignment_ledger.jsonl'),verified_existing_package_assignments=production_count,disposable_diagnostic_assignments=8820-production_count,future_production_assignments_unverified=89*90))
 # Verify selected Codeflaws source bytes against the supplied benchmark ZIP itself.
 archive=Path('/home/thilina-jayaranga/Documents/codeflaws.zip');matches=[]
 with zipfile.ZipFile(archive) as z:
  names=z.namelist()
  for s in selected:
   if s['benchmark_family']!='Codeflaws':continue
   for role in ['buggy','golden']:
    source=Path(s[role+'_program_path']);suffix='/'+s['subject_identifier']+'/'+source.name;hits=[n for n in names if n.endswith(suffix)]
    if len(hits)==1:
     actual=hashlib.sha256(z.read(hits[0])).hexdigest();assert actual==s[role+'_sha256'];matches.append(dict(subject=list(key(s)),role=role,archive_member=hits[0],sha256=actual,status='MATCH'))
    else:matches.append(dict(subject=list(key(s)),role=role,status='UNRESOLVED_ARCHIVE_MEMBER_MAPPING',matches=hits))
 save('selected_source_archive_reconciliation.json',dict(archive=str(archive),subjects=matches,limitation='An archive byte match authenticates source identity, not exact original-paper inclusion. Original test-file contents are separately hash-bound in candidate_inventory.json.'))
 preserv=read(OUT/'preservation_before.json');mismatches=[]
 for name,expected in preserv.items():
  p=ROOT/name
  if not p.is_file() or sha(p)!=expected:mismatches.append(name)
 assert not mismatches,mismatches
 save('historical_preservation_verification.json',dict(status='PASS',files_checked=len(preserv),mismatches=mismatches,scope='Every existing file in assessments/data/results/docs/config/src/external/tools/tests at snapshot time, excluding Python caches and this newly created workspace.'))
 assert not OUTPUT.exists()
 try:authorize(OUT/'RESEARCHER_APPROVAL_PENDING.json')
 except ValueError as e:assert str(e)=='D1 is pending researcher approval';reason=str(e)
 else:raise AssertionError('Pending approval was unexpectedly accepted')
 assert not OUTPUT.exists()
 control=read(OUT/'controller_compatibility.json');assert control['status']=='PASS'
 for r in control['subjects']:assert r['actual_sison_queries']==r['actual_rnd_queries'] and r['N']==30 and r['D']==22
 parity=read(OUT/'original_driver_parity_and_determinism.json');assert parity['status']=='PASS'
 result=dict(status='PASS',candidate_accounting=dict(discovered=390,selected=98,confirmed_exclusions=121,unresolved=171),source_split_checks=98,noise_assignments_replayed=8820,existing_production_candidate_assignments_verified=production_count,controller_compatibility='PASS',original_driver_defined_input_parity='PASS',deterministic_clean_trajectory='PASS',historical_preservation='PASS',pending_approval_gate=dict(expected_exit_code=2,reason=reason),production_output_exists=False,final_units_executed=0,experiment_ready=False,limitations=['171 unresolved candidates prevent a claim of exhaustive maximality','43 selected residual warnings require finite-evidence interpretation and production acceptance review','Only two new controller paths exercised afresh; no complete final campaign certified','No exact original-paper membership reconstructed'])
 save('final_readiness_validation.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':main()
