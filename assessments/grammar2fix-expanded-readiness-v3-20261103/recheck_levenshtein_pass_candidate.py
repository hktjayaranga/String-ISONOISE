#!/usr/bin/env python3
"""Boundedly verify a new disjoint Levenshtein PASS validation candidate."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.oracle.trusted_oracle import QuixBugsOracle
from string_isonoise.grammar2fix.evidence_loader import load_evidence
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 sid='levenshtein';base=Path('/home/thilina-jayaranga/Documents/QuixBugs')
 x=('','prospective-validation-v3');expected=len(x[1])
 e=load_evidence(OUT/'disposable_clean_evidence/levenshtein-filtered-suite')
 originals=[tuple(json.loads(line)[0]) for line in (base/'json_testcases'/f'{sid}.json').read_text().splitlines()]
 assert x not in e.T and x not in originals
 oracle=QuixBugsOracle(base,sid,timeout_seconds=2)
 records=[]
 for _ in range(3):
  buggy=oracle.run('buggy',x);golden=oracle.run('golden',x)
  records.append({'buggy_outcome':buggy[0],'buggy_value':buggy[1],
                  'golden_outcome':golden[0],'golden_value':golden[1]})
 fail_x=('electron','neutron')
 assert fail_x not in e.T and fail_x in originals
 fail_records=[]
 for _ in range(3):
  buggy=oracle.run('buggy',fail_x);golden=oracle.run('golden',fail_x)
  fail_records.append({'buggy_outcome':buggy[0],'buggy_value':buggy[1],
                       'golden_outcome':golden[0],'golden_value':golden[1]})
 body={'subject_identifier':sid,'input_components':list(x),'expected_value':expected,
       'expected_basis':'Empty source requires one insertion per target character.',
       'original_suite_nonoverlap':x not in originals,'clean_training_nonoverlap':x not in e.T,
       'original_suite_sha256':sha(base/'json_testcases'/f'{sid}.json'),
       'buggy_source_sha256':sha(base/'python_programs'/f'{sid}.py'),
       'golden_source_sha256':sha(base/'correct_python_programs'/f'{sid}.py'),
       'repeated_records':records,
       'original_failing_validation_input':list(fail_x),
       'original_failing_validation_repeated_records':fail_records,
       'original_failing_validation_stable':all(z['buggy_outcome']=='returned' and z['golden_outcome']=='returned' and
                                                z['buggy_value']!=z['golden_value'] for z in fail_records),
       'stable_pass':all(z=={'buggy_outcome':'returned','buggy_value':expected,
                            'golden_outcome':'returned','golden_value':expected} for z in records),
       'status':'assessment-derived data candidate; prospective final data policy not approved'}
 (OUT/'levenshtein_pass_validation_candidate.json').write_text(json.dumps(body,indent=2)+'\n')
 print(body['stable_pass'],expected)
if __name__=='__main__':main()
