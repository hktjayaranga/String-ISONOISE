#!/usr/bin/env python3
"""Independently repeat all 29 original QuixBugs cases with finite oracle bounds."""
import hashlib,json,sys,time
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
QUIX=Path('/home/thilina-jayaranga/Documents/QuixBugs')
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.oracle.trusted_oracle import QuixBugsOracle
from string_isonoise.grammar2fix.serialization import Serialization
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def one(oracle,role,args):
 start=time.monotonic()
 try:
  kind,value=oracle.run(role,args)
  return {'outcome':kind,'value':value if kind=='returned' else None,
          'value_sha256':hashlib.sha256(repr(value).encode()).hexdigest(),
          'elapsed_seconds':round(time.monotonic()-start,5)}
 except Exception as exc:
  return {'outcome':type(exc).__name__,'message':str(exc),
          'elapsed_seconds':round(time.monotonic()-start,5)}
def main():
 result=[]
 for sid in ('lcs_length','longest_common_subsequence','levenshtein','is_valid_parenthesization'):
  suite=QUIX/'json_testcases'/f'{sid}.json';oracle=QuixBugsOracle(QUIX,sid,timeout_seconds=2)
  for i,line in enumerate(suite.read_text().splitlines()):
   raw,expected=json.loads(line);args=tuple(raw) if isinstance(raw,list) else (raw,)
   codec=Serialization(len(args));serialized=codec.serialize(args);roundtrip=codec.deserialize(serialized)==args
   repeats=[]
   for _ in range(2):
    b=one(oracle,'buggy',args);g=one(oracle,'golden',args)
    label=('PASS' if b['value']==g['value'] else 'FAIL') if b['outcome']==g['outcome']=='returned' else None
    repeats.append({'buggy':b,'golden':g,'label':label,
                    'golden_matches_expected':g['outcome']=='returned' and g['value']==expected})
   stable=(repeats[0]['label']==repeats[1]['label'] and
           repeats[0]['buggy']['outcome']==repeats[1]['buggy']['outcome'] and
           repeats[0]['golden']['outcome']==repeats[1]['golden']['outcome'] and
           repeats[0]['buggy'].get('value_sha256')==repeats[1]['buggy'].get('value_sha256') and
           repeats[0]['golden'].get('value_sha256')==repeats[1]['golden'].get('value_sha256') and
           repeats[0]['golden_matches_expected']==repeats[1]['golden_matches_expected'])
   result.append({'benchmark_family':'QuixBugs','subject_identifier':sid,'input_index':i,
                  'input_components':list(args),'input_line_sha256':hashlib.sha256(line.encode()).hexdigest(),
                  'serialized_sha256':hashlib.sha256(serialized.encode()).hexdigest(),
                  'serialization_roundtrip':roundtrip,'expected_value':expected,
                  'buggy_source_sha256':sha(QUIX/'python_programs'/f'{sid}.py'),
                  'golden_source_sha256':sha(QUIX/'correct_python_programs'/f'{sid}.py'),
                  'original_suite_sha256':sha(suite),'repeats':repeats,'stable':stable})
 (OUT/'quix_original_full_recheck.json').write_text(json.dumps(result,indent=2)+'\n')
 print('cases',len(result),'labels',dict(Counter(x['repeats'][0]['label'] or 'UNLABELLED' for x in result)),
       'unstable',sum(not x['stable'] for x in result))
if __name__=='__main__':main()
