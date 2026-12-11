#!/usr/bin/env python3
"""Recheck v1 source/test fingerprints without adopting v1 status decisions."""

import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
V1=HERE.parent/'grammar2fix-feasibility-v1-20261103'
rows=json.loads((V1/'candidate_identity_inventory.json').read_text())

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def suite_sha(row):
    family=row['benchmark_family']
    t=Path(row['original_test_suite_path'])
    if family=='QuixBugs':return sha(t)
    if family.startswith('IntroClass'):
        ins=[p for p in t.iterdir() if p.is_file() and p.name.endswith('in') and '_' not in p.name]
        pairs=[(p,p.with_name(p.name.replace('in','out'))) for p in ins]
    else:
        ins=[p for p in t.iterdir() if p.is_file() and 'input-' in p.name]
        pairs=[(p,p.with_name(p.name.replace('input','output'))) for p in ins]
    h=hashlib.sha256()
    for p,q in sorted(pairs):
        for f in (p,q):
            h.update(str(f).encode());h.update(b'\0')
            h.update(bytes.fromhex(sha(f)) if f.is_file() else b'MISSING')
    return h.hexdigest() if pairs else None

bad=[]
for row in rows:
    for field,path in [('buggy_sha256',row['buggy_program_path']),('golden_sha256',row['golden_program_path'])]:
        if sha(Path(path))!=row[field]:bad.append([row['benchmark_family'],row['subject_identifier'],field])
    if suite_sha(row)!=row['original_test_suite_sha256']:
        bad.append([row['benchmark_family'],row['subject_identifier'],'original_test_suite_sha256'])
result=dict(candidate_count=len(rows),unique_count=len({(r['benchmark_family'],r['subject_identifier']) for r in rows}),
            family_counts={f:sum(r['benchmark_family']==f for r in rows) for f in sorted({x['benchmark_family'] for x in rows})},
            mismatches=bad,v1_file_sha256={p.name:sha(p) for p in sorted(V1.iterdir()) if p.is_file()})
(HERE/'v1_fingerprint_recheck.json').write_text(json.dumps(result,indent=2)+'\n')
print(len(rows),'candidates',len(bad),'fingerprint mismatches')
