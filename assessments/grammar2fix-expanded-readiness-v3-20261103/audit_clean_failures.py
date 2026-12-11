#!/usr/bin/env python3
"""Categorize bounded clean-evidence failures without making semantic labels."""
import hashlib,json
from collections import Counter
from pathlib import Path
OUT=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 records=[]
 for line in (OUT/'expanded_clean_preflight_results.jsonl').read_text().splitlines():
  x=json.loads(line)
  if x['outcome']!='PREFLIGHT_FAILED':continue
  root=Path(x['output']);failure=root/'failure.json';execution=root/'execution_failure.json';log=root/'upstream.log'
  fr=json.loads(failure.read_text()) if failure.is_file() else None
  er=json.loads(execution.read_text()) if execution.is_file() else None
  txt=log.read_text(errors='replace') if log.is_file() else ''
  msg=' '.join([x.get('exception',''),str(fr or ''),str(er or ''),txt[-2500:]])
  if 'timed out' in x.get('exception','').lower() and not er:category='WHOLE_CLEAN_RUN_TIMEOUT'
  elif er and er.get('outcome')=='OracleExecutionTimeout':category='ORACLE_EXECUTION_TIMEOUT'
  elif 'Non-UTF-8 output' in msg or 'Non-UTF-8' in msg:category='INVALID_UTF8_GENERATED_OUTPUT'
  elif 'without NUL' in msg:category='GENERATED_NUL_INPUT_SERIALIZATION'
  elif ' exited -' in msg or 'Nonzero exit' in msg or 'nonzero' in msg.lower():category='GENERATED_INPUT_NONZERO_EXIT'
  else:category='OTHER_UPSTREAM_FAILURE'
  records.append({'benchmark_family':x['benchmark_family'],'subject_identifier':x['subject_identifier'],
                  'category':category,'elapsed_seconds':x['elapsed_seconds'],
                  'exception_type':x['exception_type'],'exception':x['exception'],
                  'failure':fr,'execution_failure':er,
                  'upstream_log_sha256':sha(log) if log.is_file() else None,
                  'upstream_log_last_lines':txt.splitlines()[-18:]})
 (OUT/'clean_preflight_failure_diagnostics.json').write_text(json.dumps(records,indent=2)+'\n')
 print('failures',len(records),dict(Counter(x['category'] for x in records)))
if __name__=='__main__':main()
