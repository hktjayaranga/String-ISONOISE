#!/usr/bin/env python3
"""Noise capacity for isolated QuixBugs seed/filter alternatives, without condition runs."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.core.trusted_set import general_inputs
from string_isonoise.experiment.noise_injection import plan_noise,apply_manifest
from string_isonoise.randomness import derive_seed
from string_isonoise.io import evidence_digest
from string_isonoise.models import Label
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 items=[('longest_common_subsequence',OUT/'disposable_clean_evidence/lcs-historical-seed'),
        ('levenshtein',OUT/'disposable_clean_evidence/levenshtein-filtered-suite')]
 out=[]
 for sid,path in items:
  e=load_evidence(path);eligible=general_inputs(e.T,e.context);rates=[]
  for rate in (.05,.10,.20):
   seed=derive_seed(17,'v3-conditional-quix-nonfinal-noise',evidence_digest(e.T),rate)
   m=plan_noise(e.T,e.context,subject=sid,run_id=e.metadata['run_id'],rate=rate,seed=seed)
   replay=plan_noise(e.T,e.context,subject=sid,run_id=e.metadata['run_id'],rate=rate,seed=seed)
   noisy=apply_manifest(e.T,e.context,m);protected=set(e.T)-set(eligible)
   rates.append({'requested_rate':rate,'requested_flips':m.number_requested,
                 'realized_flips':m.number_applied,'realized_rate_over_mutable':m.number_applied/len(eligible),
                 'noise_seed':seed,'deterministic_replay':m==replay,
                 'protected_inputs_unchanged':all(noisy[x]==e.T[x] for x in protected),
                 'fixed_training_identity':set(noisy)==set(e.T)})
  out.append({'subject_identifier':sid,'evidence_path':str(path),'evidence_sha256':sha(path/'evidence.jsonl'),
              'training_count':len(e.T),'mutable_count':len(eligible),
              'clean_pass_count':sum(x is Label.PASS for x in e.T.values()),
              'clean_fail_count':sum(x is Label.FAIL for x in e.T.values()),
              'three_distinct_flip_counts':len({x['realized_flips'] for x in rates})==3,'rates':rates})
 (OUT/'conditional_quix_noise_audit.json').write_text(json.dumps(out,indent=2)+'\n')
 print([(x['subject_identifier'],x['training_count'],x['mutable_count'],x['three_distinct_flip_counts']) for x in out])
if __name__=='__main__':main()
