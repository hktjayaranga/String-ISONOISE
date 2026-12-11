#!/usr/bin/env python3
"""Restore public pilot collections or duplicate RQ1 tables to a fresh workspace."""
import argparse,hashlib,json,sys,tarfile,stat
from pathlib import Path,PurePosixPath
from saved_artifacts import read_input
ROOT=Path(__file__).resolve().parents[1]
def digest(data):return hashlib.sha256(data).hexdigest()
def safe_relative(name):
    p=PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts:raise ValueError('Unsafe restoration path: '+name)
    return p

def restore(root,out,collection):
    if out.exists():raise ValueError('Restoration output exists; choose a fresh directory.')
    if out.is_relative_to(root) and not out.is_relative_to(root/'reproduction-output'):raise ValueError('Inside the repository restore only below reproduction-output/.')
    if root.is_relative_to(out):raise ValueError('Output cannot contain the repository.')
    for blocked in [root.with_name('string-isonoise'),root.with_name('string-isonoise-publication-preparation')]:
        if out.is_relative_to(blocked) or blocked.is_relative_to(out):raise ValueError('Cannot restore into original/private evidence.')
    manifest=json.loads((root/'reproduction/inputs.json').read_text());inputs={e['path']:e for e in manifest['files']};mapping=json.loads((root/'reproduction/restoration.json').read_text());index=json.loads((root/'results/pilots/index.json').read_text());records=[]
    out.mkdir(parents=True,exist_ok=False)
    def write(name,blob,expected,mode=0o644):
        safe_relative(name);p=out/name
        if len(blob)!=expected['bytes'] or digest(blob)!=expected['sha256']:raise ValueError('Restored bytes differ: '+name)
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:f.write(blob)
        p.chmod(mode);records.append({'path':name,'bytes':len(blob),'sha256':digest(p.read_bytes())})
    if collection in ('all','rq1'):
        for e in mapping['duplicate_results']:write(e['destination'],read_input(root,inputs[e['canonical']]),e)
    if collection in ('all','pilots'):
        for e in index['collections']:
            p=root/e['path'];safe_relative(e['path'])
            if p.stat().st_size!=e['bytes'] or digest(p.read_bytes())!=e['sha256']:raise ValueError('Pilot bundle integrity differs: '+e['path'])
            expected={m['path']:m for m in e['members']};seen=set()
            with tarfile.open(p,'r:gz') as tar:
                for member in tar:
                    if not member.isfile() or member.name not in expected or member.name in seen:raise ValueError('Unexpected/unsafe bundle member')
                    m=expected[member.name];seen.add(member.name);write(member.name,tar.extractfile(member).read(m['bytes']+1),m,m['mode'])
            if seen!=set(expected):raise ValueError('Bundle member missing')
    (out/'RESTORED_EVIDENCE.json').write_text(json.dumps({'scope':'Byte-exact public evidence restored; scientific execution/external data not supplied.','files':records},indent=2)+'\n')
    return records

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--collection',choices=['all','pilots','rq1'],default='all');p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    try:r=restore(ROOT,a.output.expanduser().resolve(),a.collection);print(f'Restored {len(r)} files with original hashes; scientific experiments were not run.');return 0
    except (OSError,ValueError,KeyError,tarfile.TarError) as e:print('Evidence restoration failed: '+str(e),file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
