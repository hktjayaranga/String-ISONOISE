#!/usr/bin/env python3
"""Classify observed golden/expected disagreements without changing labels."""

import json
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.oracle.c_trusted_oracle import bounded_run  # noqa: E402

builds={(x['benchmark_family'],x['subject_identifier']):x for x in
        (json.loads(y) for y in (OUT/'c_build_records.jsonl').read_text().splitlines())}
cases=[json.loads(x) for x in (OUT/'c_case_probe_records.jsonl').read_text().splitlines()]
for filename in ('c_case_cap_extensions.json', 'c_heldout_extension_probes.json'):
    cases.extend(record for item in json.loads((OUT/filename).read_text()) for record in item['records'])
cases=list({(x['benchmark_family'],x['subject_identifier'],x['input_path'],x['repeat_index']):x for x in cases}.values())
records=[]
for case in cases:
    if case['repeat_index']!=0 or case.get('golden_matches_expected') is not False:
        continue
    family,sid=case['benchmark_family'],case['subject_identifier']
    binary=Path(builds[(family,sid)]['build_dir'])/'golden'
    inp=Path(case['input_path']).read_text(encoding='utf-8').rstrip('\n')
    expected=Path(case['expected_path']).read_text(encoding='utf-8')
    echo=bounded_run(['echo',inp],timeout=.5)
    with tempfile.TemporaryDirectory(prefix='g2f-feas-v2-review-') as cwd:
        run=bounded_run([str(binary)],input=echo.stdout,timeout=.5,program=True,cwd=cwd,kill_grace_seconds=.1)
    got=run.stdout.decode('utf-8').replace('\r\n','\n').replace('\r','\n')
    exp=expected.replace('\r\n','\n').replace('\r','\n')
    kind=('TRAILING_WHITESPACE_ONLY' if got.rstrip()==exp.rstrip() else
          'WHITESPACE_TOKEN_EQUIVALENT' if got.split()==exp.split() else 'SUBSTANTIVE_DISAGREEMENT')
    if sid == '208-A-bug-18102368-18102377':
        kind = 'NONDETERMINISTIC_SUBJECT'
    records.append(dict(benchmark_family=family,subject_identifier=sid,input_path=case['input_path'],
                        golden_stdout_sha256=case['golden']['stdout_sha256'],
                        golden_review_stdout_sha256=hashlib.sha256(run.stdout).hexdigest(),
                        golden_repeat_output_stable=hashlib.sha256(run.stdout).hexdigest()==case['golden']['stdout_sha256'],
                        expected_sha256=case['expected_sha256'],kind=kind,
                        golden_excerpt=repr(got[:120]),expected_excerpt=repr(exp[:120])))
(OUT/'golden_expected_disagreement_review.json').write_text(json.dumps(records,indent=2)+'\n')
from collections import Counter
print(len(records),Counter(r['kind'] for r in records))
