#!/usr/bin/env python3
"""Compact, identity-based frozen-44 versus v2/v3 readiness crosswalk."""
import csv,json
from pathlib import Path
OUT=Path(__file__).resolve().parent
def main():
 old=json.loads((OUT/'old_44_identity_crosswalk.json').read_text())
 v3={(x['benchmark_family'],x['subject_identifier']):x for x in json.loads((OUT/'subject_readiness_inventory_348.json').read_text())}
 rows=[]
 for o in old:
  x=v3[o['benchmark_family'],o['subject_identifier']]
  rows.append({'subject_key':o['subject_key'],'benchmark_family':o['benchmark_family'],
               'subject_identifier':o['subject_identifier'],
               'frozen_final_plan_eligibility':o['frozen_final_plan_eligibility'],
               'v2_technical_feasibility':o['v2_technical_feasibility'],
               'v3_assessment_status':x['v3_assessment_status'],
               'frozen_vs_v2_conflict':o['frozen_vs_v2_conflict'],
               'buggy_program_path':x['buggy_program_path'],'golden_program_path':x['golden_program_path'],
               'buggy_sha256':x['buggy_sha256'],'golden_sha256':x['golden_sha256'],
               'input_representation':x['input_representation'],
               'v2_reason':o['v2_reason'],'disagreement_analysis':o['disagreement_analysis'],
               'v3_assessment_notes':x['v3_assessment_notes'],
               'existing_final_units_executed':o['reserved_final_units_executed'],
               'existing_final_unit_ids':o['reserved_final_unit_ids_executed'],
               'clean_evidence_ready':x['clean_evidence_ready'],'noise_ready':x['noise_ready'],
               'proposed_cohort_tier':x['proposed_cohort_tier']})
 assert len(rows)==44 and sum(x['frozen_vs_v2_conflict'] for x in rows)==1
 (OUT/'old_44_v3_readiness_crosswalk.json').write_text(json.dumps(rows,indent=2)+'\n')
 with (OUT/'old_44_v3_readiness_crosswalk.csv').open('w',newline='') as fh:
  writer=csv.DictWriter(fh,fieldnames=list(rows[0]));writer.writeheader()
  for row in rows:writer.writerow({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in row.items()})
 print(len(rows),sum(x['existing_final_units_executed'] for x in rows))
if __name__=='__main__':main()
