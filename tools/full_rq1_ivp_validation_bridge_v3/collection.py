"""One authorized finite collection. No learner, compiler, pre-scan or retry route."""
import os
import shutil
import signal
import time
from pathlib import Path
from tools.full_rq1_campaign_v3.common import new_json, load, sha, inventory, require
from tools.full_rq1_campaign_v3 import host
from tools.full_rq1_campaign_v3.host_session import controller_limit
from tools.full_rq1_campaign_v3.executor import resources, copy_exact
from tools.full_rq1_campaign_v3.adapters import SourcePair
from tools.full_rq1_validation_v4.execution import run_process
from .gate import paths, authorize
from .planning import make_plan, outcome


def prepare_controller(m, p):
    expected = dict(p['thread_environment'], PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1', LC_ALL='C')
    require(all(os.environ.get(k) == v for k, v in expected.items()), 'Host reproducibility environment differs')
    controller_limit(p)
    # MainPID, UID, delegation, unrelated-process exclusion and empty paths verified before any output.
    host.checked._service_only(m['host_binding'])


def bounded_pairs(planned, pair, record, deadline, disk_check):
    labels, failed = [], False
    for index, row in enumerate(planned):
        require(time.monotonic() < deadline, 'Whole-attempt deadline')
        disk_check()
        result = pair(tuple(row['input']))
        record(index, row, result)
        if result['outcome'] not in {'DEFINED_PASS', 'DEFINED_FAIL'}:
            failed = True
            break
        labels.append(result['outcome'].removeprefix('DEFINED_'))
    return labels, failed


def execute(kind):
    m, a, p = authorize(kind)
    prepare_controller(m, p)
    root = Path(m['output_root'])
    require(shutil.disk_usage(root.parent).free >= p['minimum_free_disk_bytes'], 'Disk reserve insufficient')
    root.mkdir(exist_ok=False)
    mp, ap = paths(kind)
    new_json(root / 'request.json', {'manifest_sha256': sha(mp), 'authorization_sha256': sha(ap),
                                   'kind': kind, 'attempt_id': m['attempt_id']})
    # Preserve exact executed snapshots, not only paths to later mutable approvals.
    copy_exact(mp, root / 'manifest.json', sha(mp))
    copy_exact(ap, root / 'authorization.json', sha(ap))
    before, after, cleanup, error, result = None, None, False, None, None
    start = time.monotonic()
    previous = signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        before = host.prepare(m['host_binding'], p)
        host.verify_snapshot(before, m['host_binding'], p)
        new_json(root / 'host_readiness.json', {'status': 'HOST_READY_ONLY', 'snapshot': before,
                                              'unix_time': time.time(), 'workloads_executed': 0})
        if kind == 'SYNTHETIC':
            rec = run_process(m['command'], Path(m['repository_root']), root / 'pytest-process',
                              resources(p, m['host_binding'], 'worker'), p['run_wall_seconds'], 120, 121)
            new_json(root / 'pytest_process.json', rec)
            # The child has exited; verify all fixture leaves empty before editing only
            # pytest's recognised convenience links in this new attempt's scratch tree.
            empty = host.readback(m['host_binding'], p, require_empty=True)
            host.verify_snapshot(empty, m['host_binding'], p)
            new_json(root / 'pytest_artifact_cleanup_host.json', empty)
            from .pytest_artifacts import remove_current_links
            remove_current_links(root / 'pytest-temp', m['pytest_current_links'], m['host_binding']['service_uid'])
            result = {'status': 'TEST_PROCESS_FINISHED_REQUIRES_VERIFICATION', 'exit_code': rec['returncode']}
        else:
            plan = make_plan(m)
            new_json(root / 'proposal_plan.json', plan)
            plan_hash = sha(root / 'proposal_plan.json')
            plan_frozen = time.monotonic()
            new_json(root / 'plan_frozen.json', {'plan_sha256': plan_hash, 'planned': 256,
                'monotonic_seconds': plan_frozen, 'unix_time': time.time(), 'source_calls_started': 0})
            source = root / 'source'; source.mkdir()
            for role in ('buggy', 'golden'):
                copy_exact(m['subject'][role + '_program_path'], source / (role + '.py'),
                           m['subject'][role + '_sha256'])
            pair = SourcePair(m['subject'], source, resources(p, m['host_binding'], 'call'),
                              start + p['run_wall_seconds'])
            def record(i, row, raw):
                require(sha(root / 'proposal_plan.json') == plan_hash, 'Frozen plan changed')
                new_json(root / f'event-{i:03d}.json', {'proposal': row, 'execution': raw,
                    'plan_sha256': plan_hash, 'call_started_monotonic': pair_started[0]})
            def disk_check():
                require(shutil.disk_usage(root).free >= p['minimum_free_disk_bytes'] and
                        sum(v.stat().st_size for v in root.rglob('*') if v.is_file()) <= p['maximum_run_evidence_bytes'],
                        'Shared disk/evidence ceiling')
            pair_started = [None]
            def timed_pair(value):
                require(sha(root / 'proposal_plan.json') == plan_hash, 'Frozen plan changed before source call')
                pair_started[0] = time.monotonic()
                require(pair_started[0] >= plan_frozen, 'Source call precedes frozen identities')
                return pair(value)
            labels, undefined = bounded_pairs(plan['planned'], timed_pair, record,
                                               start + p['run_wall_seconds'], disk_check)
            result = outcome(plan['planned'], labels, undefined)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'reason': str(exc)}
        result = {'status': 'INCOMPLETE', 'reason': 'CONTROLLER_OR_INTERRUPTION', 'evaluation_metrics': None}
    finally:
        try:
            if before is not None:
                try: after = host.readback(m['host_binding'], p, require_empty=True)
                except BaseException:
                    host.abort_private(m['host_binding'], p)
                    after = host.readback(m['host_binding'], p, require_empty=True)
                    result = {'status': 'INCOMPLETE', 'reason': 'CLEANUP_REQUIRED_ABORT', 'evaluation_metrics': None}
                host.verify_snapshot(after, m['host_binding'], p)
                host.finish(m['host_binding'], p)
                cleanup = True
            else:
                # Partial setup must never lead to source execution or optimistic cleanup.
                error = error or {'type': 'HOST_SETUP', 'reason': 'Host setup did not finish; service cleanup required'}
        except BaseException as exc:
            error = {'type': 'CONTAINMENT_CLEANUP_FAILURE', 'reason': str(exc)}
            result = {'status': 'INCOMPLETE', 'reason': 'CONTAINMENT_CLEANUP_FAILURE', 'evaluation_metrics': None}
        if sum(v.stat().st_size for v in root.rglob('*') if v.is_file()) > p['maximum_run_evidence_bytes']:
            result = {'status': 'INCOMPLETE', 'reason': 'EVIDENCE_CAP_EXCEEDED', 'evaluation_metrics': None}
            error = {'type': 'EVIDENCE_CAP', 'reason': 'Preserved evidence exceeds authorized ceiling'}
        signal.signal(signal.SIGTERM, previous)
        new_json(root / 'host_receipt.json', {'before': before, 'after': after, 'cleanup_verified': cleanup})
        new_json(root / 'terminal.json', {'result': result, 'error': error,
                                         'elapsed_seconds': time.monotonic() - start})
        try: new_json(root / 'file_inventory.json', inventory(root))
        except BaseException as exc:
            new_json(root / 'terminal_finalize_failure.json',
                     {'status': 'INCOMPLETE', 'reason': str(exc), 'strict_no_symlink_inventory': True})
            raise
    return result
