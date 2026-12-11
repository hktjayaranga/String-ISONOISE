"""One guarded batch, unchanged V3 journal/containment, generic replay backend.

No current manifest can pass admission. Qualification imports are metadata-only;
there is no fresh subject preflight or source call hidden behind an import.
"""
import argparse
import os
import signal
import time
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3 import host, runner
from tools.full_rq1_campaign_v3.host_session import controller_limit
from .admission import authorize
from .qualification import original_scope


class Backend:
    def __init__(self, m, p, root):
        from .replay_executor import RealExecutor
        self.m, self.p, self.root = m, p, root
        self.real = RealExecutor(m, p, root)

    def __call__(self, job, folder):
        if job['phase'] == 'LEARNING':
            result = self.real(job, folder)
            first = Path(folder) / 'worker_output/first_failed_query.json'
            if first.is_file():
                from tools.full_rq1_campaign_v3_native_qualification_v1.support import contains
                cert = load(bound(self.m['qualification_bindings'][job['subject']]['certificate']))
                require(contains(load(first)['input'], cert['language']),
                        'Observed failed query contradicts global support/separation certificate')
            return result
        require(job in self.m['plan']['preflight'], 'Unknown metadata qualification unit')
        from tools.full_rq1_campaign_v3.ledger import audit_ledger
        from tools.full_rq1_campaign_v3.executor import copy_exact
        old, _ = original_scope(); original = Path(old['output_root']) / 'runs' / job['job_id']
        audit = audit_ledger(old, old['output_root'])
        require(audit['terminal'][job['job_id']]['status'] == 'VERIFIED_PREFLIGHT', 'Original training truth not intact')
        copy_exact(original / 'preflight_truth.json', Path(folder) / 'preflight_truth.json', sha(original / 'preflight_truth.json'))
        new_json(Path(folder) / 'qualification_import.json', {'original_truth_sha256': sha(original / 'preflight_truth.json'),
                 'qualification_sha256': digest(self.m['qualification_bindings'][job['subject']]),
                 'new_source_calls': 0, 'historical_learning_reuse': False})
        return {'status': 'VERIFIED_PREFLIGHT', 'metrics': None, 'metadata_import_only': True, 'new_source_calls': 0}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['static-check', 'host-session'])
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--authorization', type=Path, required=True)
    parser.add_argument('--phase', choices=['PREFLIGHT', 'PILOT', 'FULL'], required=True)
    parser.add_argument('--resume-authorization', type=Path)
    args = parser.parse_args(argv)
    try:
        m, a, p = authorize(args.manifest, args.authorization, args.phase)
        m = dict(m, _manifest_sha256=sha(args.manifest), _manifest_path=str(args.manifest),
                 _authorization_path=str(args.authorization))
        a = dict(a, _authorization_sha256=sha(args.authorization), _authorization_path=str(args.authorization))
        resume = load(args.resume_authorization) if args.resume_authorization else None
        if resume is not None: runner.validate_resume(m, a, resume)
        if args.command == 'static-check':
            print({'status': 'STATIC_AUTHORIZATION_PASS', 'jobs': len(a['permitted_job_ids']), 'phase': args.phase}); return 0
        expected = dict(p['thread_environment'], PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1', LC_ALL='C')
        require(all(os.environ.get(k) == v for k, v in expected.items()), 'Host environment changed')
        controller_limit(p); host.checked._service_only(m['host_binding'])
        receipt = Path(m['host_readiness_root']) / (a['session_id'] + '.json')
        require(not receipt.exists() and not receipt.is_symlink() and receipt.resolve() == receipt,
                'Create-only readiness consumed/linked')
        before = host.prepare(m['host_binding'], p); host.verify_snapshot(before, m['host_binding'], p)
        host.finish(m['host_binding'], p)
        new_json(receipt, {'status': 'HOST_READY_ONLY', 'manifest_sha256': sha(args.manifest),
                 'authorization_sha256': sha(args.authorization), 'session_id': a['session_id'],
                 'unix_time': time.time(), 'snapshot': before, 'workloads_executed': 0})
        host.verify_readiness(receipt, args.manifest, args.authorization, m, p)
        # V3 run_core supplies locking, START-before-call, immutable terminal/raw
        # inventories, fail-closed global failures and checkpoint-bound resume.
        def interrupted(*_): raise KeyboardInterrupt()
        previous = signal.signal(signal.SIGTERM, interrupted)
        try:
            result = runner.run_core(m, a, p, m['output_root'], Backend(m, p, m['output_root']), resume_record=resume)
        finally: signal.signal(signal.SIGTERM, previous)
        print(result); return 0 if result['status'] == 'SESSION_FINISHED' else 2
    except Exception as exc:
        print({'status': 'FAIL_CLOSED', 'reason': str(exc), 'type': type(exc).__name__}); return 2


if __name__ == '__main__': raise SystemExit(main())
