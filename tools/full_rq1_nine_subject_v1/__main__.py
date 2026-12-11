"""Only read-only inspection/reconstruction is exposed; no executable launch path."""
import argparse
import json
from .audit import reconstruct
from .verification import verify as verify_intent

parser = argparse.ArgumentParser(description=__doc__)
sub = parser.add_subparsers(dest='command', required=True)
sub.add_parser('inspect')
verify = sub.add_parser('verify'); verify.add_argument('intent'); verify.add_argument('--audit', required=True)
args = parser.parse_args()
print(json.dumps(reconstruct() if args.command == 'inspect' else verify_intent(args.intent, args.audit),
                 indent=2, sort_keys=True))
