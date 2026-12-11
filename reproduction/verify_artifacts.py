#!/usr/bin/env python3
"""Verify compact public source, vendor and saved-artifact identities."""
import argparse,hashlib,json,sys
from pathlib import Path
from saved_artifacts import read_input

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify(root):
    manifest=json.loads((root/'ARTIFACTS.json').read_text())
    for r in manifest['files']:
        p=root/r['path']
        if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()) or not p.is_file() or p.stat().st_size!=r['bytes'] or sha(p)!=r['sha256']:raise ValueError('Artifact mismatch: '+r['path'])
    sources=sorted((root/'src').rglob('*.py'));digest=hashlib.sha256(json.dumps({p.relative_to(root).as_posix():sha(p) for p in sources},sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
    if len(sources)!=63 or digest!=manifest['scientific_source_sha256']:raise ValueError('Scientific source identity mismatch')
    vendor=json.loads((root/'external/grammar2fix.sha256.json').read_text());checked=0
    for name,h in vendor.items():
        if name.endswith('.pyc'):continue
        if sha(root/'external/grammar2fix'/name)!=h:raise ValueError('Vendor mismatch: '+name)
        checked+=1
    for e in json.loads((root/'reproduction/inputs.json').read_text())['files']:read_input(root,e)
    return {'status':'PASS','manifest_files':len(manifest['files']),'scientific_source_files':63,'scientific_source_sha256':digest,'vendor_nonbytecode_files':checked,'scope':'Byte identities only; not scientific execution or raw-evidence validation.'}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo-root',type=Path,default=Path(__file__).resolve().parents[1]);a=p.parse_args()
    try:print(json.dumps(verify(a.repo_root.resolve()),indent=2));return 0
    except (OSError,ValueError,KeyError) as e:print('Artifact verification failed: '+str(e),file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
