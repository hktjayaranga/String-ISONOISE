"""Only governed production entry point. No fixture or retry command."""
import argparse
import json
from .common import read
from .authorization import inspect, authorize_campaign, preflight_absence

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('command', choices=['inspect', 'check', 'run'])
    ap.add_argument('campaign')
    a = ap.parse_args()
    c = read(a.campaign)
    if a.command == 'inspect':
        manifest = inspect(c)
        print(json.dumps(dict(status='STATIC_ONLY_NO_EXECUTION_AUTHORITY', unit_count=manifest['unit_count'])))
    elif a.command == 'check':
        authorize_campaign(c)
        preflight_absence(c)
        print('Exact authorization and absence PASS; no unit started')
    else:
        from .controller import install_signals, run_campaign
        install_signals()
        status = run_campaign(a.campaign)
        print(status)
        raise SystemExit(0 if status=='FINITE_CAMPAIGN_ACCOUNTED' else 1)

if __name__ == '__main__':
    main()
