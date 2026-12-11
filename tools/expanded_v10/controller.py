"""V9 orchestration reused with V10 containment, profiling and structured failures."""
from contextlib import contextmanager
from pathlib import Path
import sys
import time

from .common import *


def final_destination(path):
    destination=Path(path).resolve()
    if not destination.is_relative_to(ROOT/'results/expanded-fixed-v9'):
        raise ValueError('Unsafe final output namespace')
    return destination


def authorize(campaign,subject_key=None):
    from tools.expanded_v9.controller import authorize as original
    from .policy import verify_dataset_domains
    record=original(campaign,subject_key)
    verify_dataset_domains(campaign,record)
    final_destination(campaign['output'])
    return record


def approved_batch(record,path,units):
    binding=record.get('bindings',{}).get('batch',{})
    if binding.get('approval_status')!='APPROVED' or binding.get('path')!=str(Path(path).resolve()) or sha(path)!=binding.get('sha256'):
        raise ValueError('First batch requires exact separate researcher approval')
    ids=read(path)['unit_ids']
    if not ids or len(ids)!=len(set(ids)) or not set(ids)<={u['unit_id'] for u in units}:raise ValueError('Bad batch identity list')
    return [next(u for u in units if u['unit_id']==i) for i in ids]


def perform(settings,*,timeout,resume=False,fixture=False):
    from tools.expanded_v9 import controller as legacy
    from tools.expanded_v9 import schema
    from .verification import validate_record
    old_out,old_run,old_authorize=legacy.OUT,legacy.run,legacy.authorize
    old_validate=schema.validate
    def supervised(command,log,seconds):
        from tools.expanded_v9.common import run
        worker_hash=sha(Path(__file__).with_name('worker.py'))
        if not fixture:
            command=[sys.executable,'-m','tools.expanded_v10.worker',str(Path(settings['output'])/'request.json')]
        result=run(command,log,seconds)
        result['v10_worker_sha256']=worker_hash
        if sha(Path(__file__).with_name('worker.py'))!=worker_hash:
            result.update(status='PROCESS_FAILED',implementation_changed_during_execution=True)
        failure=Path(settings['output'])/'execution_failure.json'
        if failure.is_file():
            record=read(failure);result['worker_failure']=record;result['transport_status']=result['status']
            if result['status']=='PROCESS_FAILED' and record['status']=='TIMEOUT':result['status']='TIMEOUT'
        return result
    def with_policy(campaign,subject_key=None):
        from .policy import verify_dataset_domains
        record=old_authorize(campaign,subject_key)
        verify_dataset_domains(campaign,record)
        final_destination(campaign['output'])
        return record
    legacy.OUT,legacy.run,legacy.authorize,schema.validate=OUT,supervised,with_policy,validate_record
    try:return legacy.perform(settings,timeout=timeout,resume=resume,fixture=fixture)
    finally:legacy.OUT,legacy.run,legacy.authorize,schema.validate=old_out,old_run,old_authorize,old_validate


def main():
    import argparse
    from tools.expanded_v9.controller import append,enumerate_units
    p=argparse.ArgumentParser();p.add_argument('command',choices=['check','run']);p.add_argument('campaign');p.add_argument('--batch');p.add_argument('--resume',action='store_true');a=p.parse_args()
    campaign=read(a.campaign);record=authorize(campaign)
    units=read(campaign['unit_manifest'])['units']
    if a.batch:
        units=approved_batch(record,a.batch,units)
    if a.command=='check':print('INPUTS VERIFIED; no scientific unit started');return
    cohort={(s['benchmark_family'],s['subject_identifier']):s for s in read(campaign['cohort'])['subjects']}
    data={(s['family'],s['subject_id']):s for s in read(campaign['production_dataset'])['subjects']}
    for u in units:
        s=cohort[u['family'],u['subject_id']];d=data[u['family'],u['subject_id']]
        settings=dict(scope='APPROVED_FINAL',campaign=campaign,subject=s,receipt=d['receipt'],evidence=d['evidence'],validation=d['validation'],build=d['build'],
            seed=u['seed'],rate=u['rate'],unit_id=u['unit_id'],output=str(Path(campaign['output'])/u['unit_id']),unit_timeout=900,
            algorithm_sha256=campaign['algorithm_sha256'],environment_sha256=campaign['environment_sha256'])
        result=perform(settings,timeout=900,resume=a.resume)
        append(Path(campaign['output'])/'campaign_checkpoints.jsonl',result)
        if result['status']!='COMPLETED':print('STOPPED WITHOUT RETRY:',result['status']);break


if __name__=='__main__':main()
