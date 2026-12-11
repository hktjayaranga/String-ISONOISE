#!/usr/bin/env python3
"""Independent current-file fingerprint check of the 348 v2 archive identities."""
import hashlib
import json
from collections import Counter
from pathlib import Path

HERE=Path(__file__).resolve().parent
V2=HERE.parent/'grammar2fix-feasibility-v2-20261103'
rows=json.loads((V2/'subject_feasibility_inventory.json').read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def suite_sha(r):
    t=Path(r['original_test_suite_path']); f=r['benchmark_family']
    if f=='QuixBugs':return sha(t)
    if f.startswith('IntroClass'):
        ins=[p for p in t.iterdir() if p.is_file() and p.name.endswith('in') and '_' not in p.name]
        pairs=[(p,p.with_name(p.name.replace('in','out'))) for p in ins]
    else:
        ins=[p for p in t.iterdir() if p.is_file() and 'input-' in p.name]
        pairs=[(p,p.with_name(p.name.replace('input','output'))) for p in ins]
    h=hashlib.sha256()
    for p,q in sorted(pairs):
        for x in (p,q):
            h.update(str(x).encode());h.update(b'\0')
            h.update(bytes.fromhex(sha(x)) if x.is_file() else b'MISSING')
    return h.hexdigest() if pairs else None
checks=[]
for r in rows:
    observed={}
    for key,path in [('buggy_sha256',r['buggy_program_path']),('golden_sha256',r['golden_program_path']),
                     ('metadata_sha256',r.get('metadata_path'))]:
        observed[key]=sha(path) if path and Path(path).is_file() else None
    observed['original_test_suite_sha256']=suite_sha(r)
    checks.append({'benchmark_family':r['benchmark_family'],'subject_identifier':r['subject_identifier'],
                   'observed':observed,'mismatched_fields':[key for key,val in observed.items() if val!=r.get(key)]})
result={'candidate_count':len(rows),'unique_count':len({(r['benchmark_family'],r['subject_identifier']) for r in rows}),
        'family_counts':dict(Counter(r['benchmark_family'] for r in rows)),
        'mismatches':[x for x in checks if x['mismatched_fields']], 'checks':checks}
(HERE/'all_348_fingerprint_recheck.json').write_text(json.dumps(result,indent=2)+'\n')
print(result['candidate_count'],result['unique_count'],len(result['mismatches']))
