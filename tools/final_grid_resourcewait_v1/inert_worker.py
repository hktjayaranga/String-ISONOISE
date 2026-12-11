"""Replay copied saved evidence only. This module cannot execute a learner."""
import shutil
from pathlib import Path
from tools.final_grid_v2.common import read,sha,require
from tools.final_grid_v2.evidence_store import create
from .domain import disposable

def main(request):
    settings=read(request); c=settings['campaign']
    require(disposable(c),'Inert worker forbidden in production')
    folder=Path(settings['output']); uid=settings['unit_id']
    source=Path(c['fixture_sources'][uid]); row=read(source/'result.json')
    require(sha(source/'result.json')==c['fixture_source_hashes'][uid],'Saved fixture source changed')
    create(folder/'inert_worker_entry.json',dict(unit_id=uid,scientific_worker_called=False,learner_fits=0))
    if c.get('fixture_crash_unit')==uid:
        raise RuntimeError('INTENTIONAL_DISPOSABLE_WORKER_CRASH')
    for f in source.iterdir():
        if f.is_file() and f.name not in {'request.json','claim.json','completion.json','result.json','worker.log'}:
            shutil.copyfile(f,folder/f.name)
    row['raw_evidence']['path']=str(folder/Path(row['raw_evidence']['path']).name)
    row.update(unit_id=uid,scope='SYNTHETIC_TEST_DATA',algorithm_sha256=settings['algorithm_sha256'],environment_sha256=settings['environment_sha256'])
    if c.get('fixture_corrupt_unit')==uid:
        artifact=read(folder/'NC.condition.json');artifact['summary']['status']='CORRUPTED'
        (folder/'NC.condition.json').write_text(__import__('json').dumps(artifact))
    create(folder/'result.json',row)
