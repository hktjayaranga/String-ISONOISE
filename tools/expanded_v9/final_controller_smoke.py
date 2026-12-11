"""Exercise final controller revision on every saved disposable fresh evidence set."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from .common import *


def one(row):
    from .controller import perform
    out=Path(row['output']);request_path=out/'unit_request.json'
    if not request_path.is_file():return dict(subject_id=row['subject_id'],status='NOT_TESTED',reason='Earlier preparation failed')
    settings=read(request_path);settings['output']=str(out/'final_controller_revision_check')
    settings['environment_sha256']=digest(read(OUT/'environment_snapshot.json'))
    settings['unit_id']=digest(['FINAL_CONTROLLER_DEVELOPMENT_CHECK',settings['unit_id']])
    settings['execution_files']={str(ROOT/'tools/expanded_v9'/name):sha(ROOT/'tools/expanded_v9'/name)
        for name in ['common.py','controller.py','unit.py','schema.py','packaging.py']}
    report=perform(settings,timeout=65)
    result=dict(subject_id=row['subject_id'],family=row['family'],status=report['status'],
        output=settings['output'],code_fingerprints=settings['execution_files'],scope='DISPOSABLE_NONFINAL_RECHECK',
        note='Independent controller integration; first outcomes are retained, never replaced')
    create(out/'final_controller_revision_check.json',result);return result


def main():
    rows=read(OUT/'compatibility_matrix_200.json')['subjects'];results=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for f in as_completed([pool.submit(one,r) for r in rows]):
            r=f.result();results.append(r);print(len(results),r['subject_id'],r['status'],flush=True)
    create(OUT/'final_controller_all_subject_integration.json',dict(scope='DISPOSABLE_NONFINAL',subjects=results))


if __name__=='__main__':main()
