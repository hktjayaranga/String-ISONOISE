"""Versioned final dispatcher with manifest-derived population and exact approvals.

Reuses the existing create-only store and frozen four-condition kernel. All real
final execution remains blocked without the external D1-D7/dataset/batch evidence.
"""
import argparse
import sys
from .common import *
from .campaign_authorization import authorize


def perform(settings,*,timeout,resume=False,fixture=False):
    from tools.expanded_v9 import controller as legacy,schema
    from tools.expanded_v10.verification import validate_record
    from .supervision import run
    old=(legacy.OUT,legacy.run,legacy.authorize,schema.validate)
    names=['execution_worker.py','execution_controller.py','campaign_authorization.py','count_cache.py',
           'memory.py','fit_metadata.py','supervision.py','worker.py','worker_counted.py','resource_policy.py']
    binding={str(Path(__file__).with_name(n)):sha(Path(__file__).with_name(n)) for n in names}
    def execute(command,log,seconds):
        if not fixture:command=[sys.executable,'-m','tools.expanded_v11.execution_worker',str(Path(settings['output'])/'request.json')]
        result=run(command,log,seconds);result['v11_execution_implementation']=binding
        if any(sha(p)!=h for p,h in binding.items()):result['status']='PROCESS_FAILED'
        failure=Path(settings['output'])/'execution_failure.json'
        if failure.exists():
            result['worker_failure']=read(failure)
            if result['status']=='PROCESS_FAILED' and result['worker_failure']['status']=='TIMEOUT':result['status']='TIMEOUT'
        return result
    legacy.OUT,legacy.run,legacy.authorize,schema.validate=OUT,execute,authorize,validate_record
    try:return legacy.perform(settings,timeout=timeout,resume=resume,fixture=fixture)
    finally:legacy.OUT,legacy.run,legacy.authorize,schema.validate=old


def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['check','run']);p.add_argument('campaign');p.add_argument('--batch');p.add_argument('--resume',action='store_true');a=p.parse_args()
    campaign=read(a.campaign);record=authorize(campaign)
    if a.command=='check':print('V11 APPROVAL/INPUT CHECKS PASS; no unit started');return
    if not a.batch:raise ValueError('An exactly approved batch is required; no implicit full-campaign execution')
    from tools.expanded_v10.controller import approved_batch
    units=approved_batch(record,a.batch,read(campaign['unit_manifest'])['units'])
    subjects={(s['benchmark_family'],s['subject_identifier']):s for s in read(campaign['cohort'])['subjects']}
    data={(s['family'],s['subject_id']):s for s in read(campaign['production_dataset'])['subjects']}
    for u in units:
        key=(u['family'],u['subject_id']);d=data[key]
        settings=dict(scope='APPROVED_FINAL',campaign=campaign,subject=subjects[key],receipt=d['receipt'],evidence=d['evidence'],validation=d['validation'],build=d['build'],
            seed=u['seed'],rate=u['rate'],unit_id=u['unit_id'],output=str(Path(campaign['output'])/u['unit_id']),unit_timeout=900,
            algorithm_sha256=campaign['algorithm_sha256'],environment_sha256=campaign['environment_sha256'])
        result=perform(settings,timeout=900,resume=a.resume)
        append(Path(campaign['output'])/'campaign_checkpoints.jsonl',result)
        if result['status']!='COMPLETED':print('STOPPED WITHOUT RETRY:',result['status']);break


if __name__=='__main__':main()
