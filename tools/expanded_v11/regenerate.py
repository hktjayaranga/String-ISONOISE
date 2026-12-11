"""Genuine-results command using V11 governance and unchanged V9/V10 figures."""
import argparse
import subprocess
from pathlib import Path
from .common import ROOT,env


def check(campaign):
    result=subprocess.run([str(ROOT/'.venv/bin/python'),'-m','tools.expanded_v11.execution_controller','check',str(campaign)],
        env=env(),capture_output=True,text=True,timeout=90)
    if result.returncode:raise ValueError('V11 approval check rejected: '+result.stderr[-2000:])


def regenerate(campaign,output):
    check(campaign)
    from tools.expanded_v9 import governance,results_index
    from tools.expanded_v10 import analysis
    old=governance.check,analysis.approved_campaign_check
    governance.check=analysis.approved_campaign_check=check
    try:
        output=Path(output);output.mkdir(parents=True,exist_ok=False)
        results_index.build(campaign,output/'verified_index.json')
        return analysis.produce(output/'verified_index.json',output/'figures_and_tables')
    finally:governance.check,analysis.approved_campaign_check=old


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--campaign',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    print(regenerate(a.campaign,a.output))
