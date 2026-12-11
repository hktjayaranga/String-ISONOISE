#!/usr/bin/env python3
"""List individual subject requirements beyond the fixed-split noise-ready core."""
import csv,json
from collections import Counter
from pathlib import Path
OUT=Path(__file__).resolve().parent
def main():
 rows=json.loads((OUT/'subject_readiness_inventory_348.json').read_text())
 data=[]
 for r in rows:
  if r['noise_ready']:continue
  if r['proposed_cohort_tier']:
   category=r['proposed_cohort_tier'];action=' '.join(r['conditional_requirements'])
  elif r['v3_assessment_status']=='INELIGIBLE':
   category='TERMINAL_INELIGIBLE';action=r['not_proposed_reason']
  elif r['v3_assessment_status']=='REQUIRES_PROTOCOL_DECISION':
   category='PROTOCOL_DECISION';action=' '.join(r['v3_assessment_notes'])
  elif r['v3_assessment_status'] in ('ENGINEERING_GAP','DATA_GAP'):
   category=r['v3_assessment_status'];action=r['not_proposed_reason']
  elif r['clean_preflight_failure_category']:
   category='CLEAN_EVIDENCE_'+r['clean_preflight_failure_category'];action=r['clean_preflight_failure']
  elif (r['validation_overlap_count'] or 0)>0:
   category='VALIDATION_COLLISION';action=r['not_proposed_reason']
  elif not r['clean_evidence_ready']:
   category='CLEAN_OR_VALIDATION_SUPPORT_GAP';action=r['not_proposed_reason']
  else:
   category='RATE_ALIAS';action=r['not_proposed_reason']
  data.append({'benchmark_family':r['benchmark_family'],'subject_identifier':r['subject_identifier'],
               'v3_assessment_status':r['v3_assessment_status'],'category':category,'required_action_or_disposition':action,
               'proposed_cohort_tier':r['proposed_cohort_tier'],
               'legacy_compiler_record':r['legacy_compiler_record'],
               'clean_evidence_path':r['clean_evidence_path'],
               'validation_overlap_count':r['validation_overlap_count'],
               'mutable_training_count':r['mutable_training_count']})
 (OUT/'subject_level_requirements.json').write_text(json.dumps(data,indent=2)+'\n')
 with (OUT/'subject_level_requirements.csv').open('w',newline='') as fh:
  writer=csv.DictWriter(fh,fieldnames=list(data[0]));writer.writeheader();writer.writerows(data)
 print('requirements',len(data),dict(Counter(x['category'] for x in data)))
if __name__=='__main__':main()
