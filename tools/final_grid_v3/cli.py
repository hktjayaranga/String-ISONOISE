"""The V3 entry point retains V2 authorization and dispatches the V3 auditor."""
import argparse
import json

from tools.final_grid_v2.common import read, require
from tools.final_grid_v2.authorization import inspect
from tools.final_grid_v3.authorization import execution_gate


def _v3_binding(c):
    require(c.get('verifier_module') == 'tools.final_grid_v3.verification', 'Missing V3 verifier binding')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('command', choices=['inspect', 'check', 'run'])
    ap.add_argument('campaign')
    a = ap.parse_args(); c = read(a.campaign); _v3_binding(c)
    if a.command == 'inspect':
        manifest = inspect(c)
        print(json.dumps(dict(status='STATIC_ONLY_NO_EXECUTION_AUTHORITY', unit_count=manifest['unit_count'])))
    elif a.command == 'check':
        execution_gate(c)
        print('Exact authorization and absence PASS; no unit started')
    else:
        from .controller import install_signals, run_campaign
        install_signals(); status = run_campaign(a.campaign)
        print(status); raise SystemExit(0 if status == 'FINITE_CAMPAIGN_ACCOUNTED' else 1)


if __name__ == '__main__':
    main()
