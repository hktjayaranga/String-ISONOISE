#!/usr/bin/env python3
"""Read-only verification of seven published unit artifacts against frozen inventory."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
invpath=ROOT/'results/stage5/g2f600/revised-reserved-final-campaign-readiness/initial-seven-inventory.json'
inv=json.loads(invpath.read_text());units=inv['first_six']['units']+[inv['pilot']]
out=[]
for u in units:
 root=Path(u['canonical_path']);checks=[]
 for name,expected in u['canonical_files_sha256'].items():
  path=root/name;observed=hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
  checks.append({'relative_path':name,'expected_sha256':expected,'observed_sha256':observed,'matches':observed==expected})
 out.append({'unit_id':u['unit_id'],'canonical_path':str(root),'files':checks,
             'all_files_match':all(x['matches'] for x in checks)})
body={'inventory_path':str(invpath),'inventory_sha256':hashlib.sha256(invpath.read_bytes()).hexdigest(),
      'published_unit_count':len(out),'all_preserved':all(x['all_files_match'] for x in out),'units':out}
(HERE/'previous_seven_preservation_audit.json').write_text(json.dumps(body,indent=2)+'\n')
print(body['published_unit_count'],body['all_preserved'])
