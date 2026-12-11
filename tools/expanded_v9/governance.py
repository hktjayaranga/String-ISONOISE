"""Verify campaign inputs in the pinned learner runtime, never start an experiment."""
import argparse
import json
import subprocess
import sys
from .common import ROOT,read,sha,env


def check(campaign_path):
    campaign=read(campaign_path)
    record=read(campaign['approval']);binding=record.get('bindings',{}).get('environment') or {}
    if binding.get('path')!=campaign.get('environment') or not binding.get('path') or sha(binding['path'])!=binding.get('sha256'):
        raise ValueError('Analysis lacks an approved learner-environment binding')
    learner=ROOT/'.venv/bin/python'
    if read(binding['path'])['executable']!=str(learner):raise ValueError('Unexpected learner executable')
    result=subprocess.run([str(learner),'-m','tools.expanded_v9.governance','--verify-in-learning-runtime',str(campaign_path)],
        env=env(),capture_output=True,text=True,timeout=90)
    if result.returncode:raise ValueError('Approved-input verification failed: '+result.stderr[-2000:])
    return json.loads(result.stdout)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--verify-in-learning-runtime',required=True);a=p.parse_args()
    from .controller import authorize
    authorize(read(a.verify_in_learning_runtime))
    print(json.dumps(dict(status='APPROVED_INPUTS_VERIFIED',scientific_units_started=0)))
