"""Separately authorized phases. No resume/retry, compiler, learner or campaign route."""
import argparse
import json
from pathlib import Path
from tools.full_rq1_campaign_v3.common import load, new_json, require, sha
from .gate import authorize, inspect, paths


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('static-check', 'session', 'verify'))
    parser.add_argument('--kind', choices=('SYNTHETIC', 'COLLECTION'), required=True)
    a = parser.parse_args(argv)
    try:
        if a.command == 'static-check':
            m, _, _ = authorize(a.kind)
            result = {'status': 'STATIC_AUTHORIZATION_PASS', 'kind': a.kind, 'jobs': 1,
                      'manifest_sha256': sha(paths(a.kind)[0])}
        elif a.command == 'session':
            from .collection import execute
            terminal = execute(a.kind)
            result = {'status': 'SESSION_FINISHED_REQUIRES_VERIFICATION', 'result': terminal}
            print(json.dumps(result, sort_keys=True))
            return main(['verify', '--kind', a.kind])
        else:
            from .verify import verify_synthetic, verify_collection
            result = verify_synthetic() if a.kind == 'SYNTHETIC' else verify_collection()
            m, _ = inspect(a.kind)
            target = Path(m['verification_path'])
            # Verification is repeatable read-only; the first exact receipt is create-only.
            if target.exists(): require(load(target) == result, 'Existing verification receipt differs')
            else: new_json(target, result)
            print(json.dumps(result, sort_keys=True))
            return 0 if result['status'] in {'FROZEN_256_SYNTHETIC_CASES_RECONCILED', 'INDEPENDENT_COLLECTION_RECONCILED'} else 2
        print(json.dumps(result, sort_keys=True)); return 0
    except Exception as exc:
        print(json.dumps({'status': 'FAIL_CLOSED', 'reason': str(exc), 'type': type(exc).__name__})); return 2


if __name__ == '__main__': raise SystemExit(main())
