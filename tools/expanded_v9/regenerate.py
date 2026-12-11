"""One genuine-results command, requiring approvals, complete campaign and raw evidence."""
import argparse
from pathlib import Path
from .results_index import build
from .analysis import produce


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--campaign',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    from .governance import check
    check(a.campaign)
    output=Path(a.output);output.mkdir(parents=True,exist_ok=False)
    build(a.campaign,output/'verified_index.json')
    produce(output/'verified_index.json',output/'figures_and_tables')
