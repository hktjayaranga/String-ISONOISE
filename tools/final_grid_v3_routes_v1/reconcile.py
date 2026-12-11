"""Unchanged saved-epoch reconciliation with an explicit routing static gate."""
import argparse
from .authorization import inspect
from tools.final_grid_v2.common import read
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_v2.reconcile import audit_epoch as inherited_audit,forensic_epoch

def audit_epoch(c,require_terminal=True):
    inspect(c)
    return inherited_audit(c,require_terminal=require_terminal)

def main():
    p=argparse.ArgumentParser();p.add_argument('campaign');p.add_argument('receipt');p.add_argument('--forensic',action='store_true');a=p.parse_args()
    c=read(a.campaign)
    result=forensic_epoch(c) if a.forensic else audit_epoch(c)
    create(a.receipt,result)
    raise SystemExit(0 if result['status']=='PASS' else 1)

if __name__=='__main__':main()
