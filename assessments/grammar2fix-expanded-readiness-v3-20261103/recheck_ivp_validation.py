#!/usr/bin/env python3
"""Independently repeat the assessment-derived parenthesization validation case."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.oracle.trusted_oracle import QuixBugsOracle
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 base=Path('/home/thilina-jayaranga/Documents/QuixBugs');sid='is_valid_parenthesization'
 inp='(((((((((((('
 assert len(inp)==12 and set(inp)=={'('}
 oracle=QuixBugsOracle(base,sid,timeout_seconds=2)
 records=[]
 for _ in range(3):
  buggy=oracle.run('buggy',(inp,));golden=oracle.run('golden',(inp,))
  records.append({'buggy_outcome':buggy[0],'buggy_value':buggy[1],
                  'golden_outcome':golden[0],'golden_value':golden[1]})
 body={'subject_identifier':sid,'input_components':[inp],
       'original_suite_path':str(base/'json_testcases'/f'{sid}.json'),
       'original_suite_sha256':sha(base/'json_testcases'/f'{sid}.json'),
       'buggy_source_sha256':sha(base/'python_programs'/f'{sid}.py'),
       'golden_source_sha256':sha(base/'correct_python_programs'/f'{sid}.py'),
       'independent_expected_value':False,'basis':'Twelve unmatched opening parentheses; unmatched opens invalidate the string.',
       'repeated_records':records,
       'stable_label_fail':all(x=={'buggy_outcome':'returned','buggy_value':True,
                                  'golden_outcome':'returned','golden_value':False} for x in records)}
 (OUT/'ivp_independent_validation_recheck.json').write_text(json.dumps(body,indent=2)+'\n')
 print(body['stable_label_fail'])
if __name__=='__main__':main()
