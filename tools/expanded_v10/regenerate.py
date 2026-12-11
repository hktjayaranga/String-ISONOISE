"""Single genuine-results command; no learner execution and no plot redesign."""
import argparse
from pathlib import Path
from .analysis import approved_campaign_check,produce


def regenerate(campaign,output):
    approved_campaign_check(campaign)
    from tools.expanded_v9.results_index import build
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    build(campaign,output/'verified_index.json')
    return produce(output/'verified_index.json',output/'figures_and_tables')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--campaign',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    print(regenerate(a.campaign,a.output))
