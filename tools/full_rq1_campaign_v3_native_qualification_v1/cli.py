"""Read-only verifier commands only. No subject/batch/test execution entry point."""
import argparse
import json
from .core import CampaignFatal, load
from .evidence import verify_manifest, verify_report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('verify-manifest'); p.add_argument('--manifest', required=True)
    p = sub.add_parser('verify-report'); p.add_argument('--output', required=True); p.add_argument('--manifest-ref', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'verify-manifest':
            result = verify_manifest(load(args.manifest))
        else:
            result = verify_report(args.output, load(args.manifest_ref))
        print(json.dumps(result, sort_keys=True))
        return 0
    except (CampaignFatal, OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({'status': 'FAIL_CLOSED', 'reason': str(error)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
