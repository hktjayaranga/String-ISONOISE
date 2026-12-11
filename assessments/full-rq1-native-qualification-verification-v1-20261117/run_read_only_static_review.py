"""Pending one-session read-only static review. No candidate import/compile/execution.

An additive assessment entry point; does not modify the frozen implementation.
Requires successful synthetic receipt and separate static/host authorization.
"""
import argparse
import json
from pathlib import Path
import signal
import time
from tools.full_rq1_campaign_v3_native_qualification_v1.core import (
    CampaignFatal, checked_ref, inventory, load, new_json, read_ref, require, sha, unlinked,
)
from tools.full_rq1_campaign_v3_native_qualification_v1.evidence import verify_manifest
from tools.full_rq1_campaign_v3_native_qualification_v1.review import ranked_rows, review_candidate
from tools.full_rq1_campaign_v3_native_qualification_v1.synthetic_runner import host_readback


class CandidateBudgetExceeded(Exception):
    pass


def authorized(path):
    a = load(path)
    m = read_ref(a['manifest'])
    verify_manifest(m)
    require(a.get('status') == 'APPROVED_READ_ONLY_STATIC_ONLY' and a.get('researcher_name') and
            a.get('review_date') and a.get('host_setup_authorized') is True and
            a.get('confirmation') == a['proposed_confirmation'], 'Separate static authorization pending')
    success = read_ref(a['synthetic_verification_receipt'])
    require(success['status'] == 'TWENTY_SYNTHETIC_CASES_AND_RAW_EVIDENCE_RECONCILED' and
            success['passed'] == 20 and success['failed'] == success['errored'] == success['skipped'] == 0 and
            success['manifest_sha256'] == '28212401700f01e22830ad4172e9eb17f53e8a7007d35bdd3de6e4489b8998d8',
            'Successful exact frozen synthetic verification prerequisite absent')
    context = read_ref(a['session_binding'])
    require(context['entrypoint'] == {'path': str(Path(__file__).resolve()), 'sha256': sha(__file__)},
            'Static entrypoint changed')
    output = unlinked(m['output_root'])
    require(str(output) == context['output_root'], 'Output scope changed')
    return a, m, context, output


def run(path):
    a, m, context, output = authorized(path)
    require(not output.exists() and output.parent.is_dir(), 'Create-only output unavailable')
    policy = read_ref(m['resource_policy'])
    import os
    disk = os.statvfs(output.parent)
    require(disk.f_bavail * disk.f_frsize >= policy['minimum_free_disk_bytes'], 'Insufficient disk')
    host = host_readback(context, policy)
    output.mkdir(exist_ok=False)
    new_json(output/'authorization_binding.json', {'path': str(Path(path).resolve()), 'sha256': sha(path)})
    new_json(output/'host_readback.json', host)
    rows = ranked_rows(read_ref(m['roster'])['candidate_rows'])
    started = time.monotonic()
    results = []
    failure = None
    previous = signal.getsignal(signal.SIGALRM)
    def timeout(*unused):
        raise CandidateBudgetExceeded('Read-only candidate analysis exceeded 10 seconds')
    signal.signal(signal.SIGALRM, timeout)
    try:
        for row in rows:
            require(time.monotonic() - started < policy['wall_seconds'] - 5, 'Static whole-session deadline')
            try:
                signal.setitimer(signal.ITIMER_REAL, policy['per_candidate_wall_seconds'])
                result = review_candidate(row)
                result['lexical_findings_are_not_source_eligibility'] = True
                result['historical_dispositions_not_reopened'] = True
            except (CandidateBudgetExceeded, UnicodeError, ValueError) as error:
                result = {'canonical_identity': row['canonical_identity'], 'rank_in_family': row['rank_in_family'],
                          'status': 'PENDING_EVIDENCE', 'reason': str(error), 'execution_eligible': False}
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
            results.append(result)
            new_json(output/(f'candidate-{len(results):03d}.json'), result)
    except BaseException as error:
        failure = {'type': type(error).__name__, 'reason': str(error)}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        remaining = rows[len(results):]
        new_json(output/'summary.json', {'status': 'READ_ONLY_STATIC_PASS_COMPLETE' if failure is None else 'INCOMPLETE',
            'failure': failure, 'planned': len(rows), 'reviewed': len(results),
            'unattempted': [r['canonical_identity'] for r in remaining], 'source_executions': 0,
            'compilations': 0, 'labels_generated': 0, 'subjects_declared_eligible': 0,
            'elapsed_seconds': time.monotonic()-started,
            'note': 'Ranked lexical/source-binding findings only. Existing dispositions preserved; no promotion or cohort selection.'})
        new_json(output/'file_inventory.json', inventory(output))
    return 0 if failure is None else 2


def verify(path):
    a, m, context, output = authorized(path)
    require(load(output/'authorization_binding.json') == {'path': str(Path(path).resolve()), 'sha256': sha(path)},
            'Run authorization changed')
    require(load(output/'file_inventory.json') == inventory(output), 'Raw static evidence changed')
    summary = load(output/'summary.json')
    require(summary['status'] == 'READ_ONLY_STATIC_PASS_COMPLETE' and summary['failure'] is None and
            summary['reviewed'] == summary['planned'] == 348 and not summary['unattempted'] and
            summary['source_executions'] == summary['labels_generated'] == summary['compilations'] == 0,
            'Static review incomplete or outside scope')
    rows = ranked_rows(read_ref(m['roster'])['candidate_rows'])
    for i, row in enumerate(rows, 1):
        result = load(output/f'candidate-{i:03d}.json')
        require(result['canonical_identity'] == row['canonical_identity'] and
                result['rank_in_family'] == row['rank_in_family'] and result['execution_eligible'] is False,
                'Candidate identity/promotion mismatch')
    return {'status': 'READ_ONLY_STATIC_REVIEW_RECONCILED', 'reviewed': 348, 'source_eligibility_demonstrated': False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--authorization', required=True)
    p.add_argument('--verify', action='store_true')
    a = p.parse_args()
    try:
        if a.verify:
            print(json.dumps(verify(a.authorization), sort_keys=True))
            return 0
        return run(a.authorization)
    except Exception as error:
        print(json.dumps({'status': 'FAIL_CLOSED', 'reason': str(error)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
