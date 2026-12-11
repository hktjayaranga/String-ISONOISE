#!/usr/bin/env python3
"""Independent structural and file-integrity audit of the versioned v3 assessment."""
import csv,hashlib,json
from collections import Counter
from pathlib import Path
OUT=Path(__file__).resolve().parent
def read(name):return json.loads((OUT/name).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def key(x):return x['benchmark_family']+':'+x['subject_identifier']
def main():
 identity=read('all_348_fingerprint_recheck.json');inv=read('subject_readiness_inventory_348.json')
 split=read('prospective_train_validation_splits.json');plan=read('expanded_clean_preflight_plan.json')
 results=[json.loads(z) for z in (OUT/'expanded_clean_preflight_results.jsonl').read_text().splitlines()]
 noise=read('expanded_noise_preflight_audit.json');manifest=read('proposed_expanded_cohort_manifest.json')
 old=read('old_44_identity_crosswalk.json');old_v3=read('old_44_v3_readiness_crosswalk.json');seven=read('previous_seven_preservation_audit.json')
 c=[x for x in (json.loads(z) for name in ('full_original_suite_summaries.jsonl','legacy_compiler_suite_summaries.jsonl') for z in (OUT/name).read_text().splitlines()) if x['status']=='COMPLETE']
 q=read('quix_original_full_recheck.json')
 assert identity['candidate_count']==identity['unique_count']==348 and not identity['mismatches']
 assert len(inv)==len({key(x) for x in inv})==348
 assert len(split['subjects'])==len({key(x) for x in split['subjects']})==348
 assert len(plan['subjects'])==len({key(x) for x in plan['subjects']})==222
 assert len(results)==len({key(x) for x in results})==222
 assert len(noise)==len({key(x) for x in noise})==222
 assert len(c)==len({key(x) for x in c})==344 and sum(x['probed_cases'] for x in c)==11835
 assert len(q)==29 and all(x['stable'] for x in q)
 assert len(old)==len({key(x) for x in old})==44 and sum(x['frozen_vs_v2_conflict'] for x in old)==1
 assert len(old_v3)==len({key(x) for x in old_v3})==44 and sum(x['frozen_vs_v2_conflict'] for x in old_v3)==1
 assert seven['published_unit_count']==7 and seven['all_preserved']
 assert len(manifest['subjects'])==len({key(x) for x in manifest['subjects']})==187
 assert all(x['final_protocol_ready'] is False for x in inv)
 assert all(not x['noise_ready'] or x['clean_evidence_ready'] for x in inv)
 assert all(not x['clean_evidence_ready'] or x['technically_ready'] for x in inv)
 assert sum(x['technically_ready'] for x in inv)==224
 assert sum(x['clean_evidence_ready'] for x in inv)==148
 assert sum(x['noise_ready'] for x in inv)==135
 assert sum(x['proposed_final_cohort'] for x in inv)==187
 assert {key(x) for x in manifest['subjects']}=={key(x) for x in inv if x['proposed_final_cohort']}
 assert manifest['conditional_planned_units']==187*3*30==16830
 with (OUT/'subject_readiness_inventory_348.csv').open(newline='') as fh:
  csv_rows=list(csv.DictReader(fh))
 assert len(csv_rows)==348 and len({key(x) for x in csv_rows})==348
 for x in inv:
  if x['clean_evidence_ready']:
   p=Path(x['clean_evidence_path'])/'evidence.jsonl'
   assert p.is_file() and sha(p)==x['clean_evidence_sha256']
 report={'verification_passed':True,'unique_archive_subjects':348,'verified_fingerprints':348,
         'original_c_subjects_full_suite_complete':344,'original_c_cases':11835,
         'quix_original_cases_repeated':29,'old_crosswalk_subjects':44,
         'old_conflicts':1,'seven_preserved':True,
         'clean_preflight_subjects':222,'clean_evidence_ready':148,'noise_ready':135,
         'proposed_manifest_subjects':187,'conditional_units':16830,
         'v3_status_counts':dict(Counter(x['v3_assessment_status'] for x in inv)),
         'manifest_sha256':sha(OUT/'proposed_expanded_cohort_manifest.json'),
         'inventory_sha256':sha(OUT/'subject_readiness_inventory_348.json'),
         'readiness_report_sha256':sha(OUT/'readiness_report.md'),
         'protocol_draft_sha256':sha(OUT/'prospective_protocol_draft.md')}
 (OUT/'v3_output_verification.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()
