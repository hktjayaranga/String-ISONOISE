"""Independent failure classifier. Unknown or contradictory evidence stops."""
import json
from pathlib import Path
from tools.final_grid_v2.common import read, require, check_artifacts

STOP_STATUSES = {'UNSAFE_SYSTEM', 'SUPERVISOR_ERROR', 'UNCLEAN_PROCESS_TREE', 'INTERRUPTED'}

def classify(folder, completion):
    folder = Path(folder)
    execution = completion['execution']
    observed = execution.get('observed_status', execution['status'])
    if observed in STOP_STATUSES:
        return observed
    if completion['status'] == 'COMPLETED':
        return 'NOT_A_FAILURE'
    if completion['status'] == 'FAILED':
        return 'RESULT_SCHEMA_OR_TRANSPORT_INTEGRITY_FAILURE'
    if not execution.get('cleanup_confirmed'):
        return 'UNCLEAN_PROCESS_TREE'
    if observed == 'TIMEOUT' and execution['runtime_seconds'] >= execution['timeout_seconds']:
        return 'UNIT_WALL_TIMEOUT'
    before, after = execution.get('resource_before'), execution.get('resource_after')
    if before and after:
        b, a = before['events'], after['events']
        # oom_kill alone includes global OOM. Require a limit-local oom event and no unsafe host receipt.
        if a['oom'] > b['oom'] and a['oom_kill'] > b['oom_kill']:
            return 'UNIT_RESOURCE_LIMIT_WITH_LOCAL_ATTRIBUTION'
    failure = folder/'guard_failure.json'
    if failure.exists():
        error = read(failure)
        learner = any(f['file'].endswith('/src/string_isonoise/core/detection_oracle.py') and f['function']=='build_detection_oracle' for f in error['traceback'])
        if error['error_type']=='MemoryError' and learner and error.get('address_space_limit')==[1536*1024**2]*2:
            return 'UNIT_RESOURCE_LIMIT_WITH_LOCAL_ATTRIBUTION'
        if error['error_type']=='InvalidEvidence' and error['error_module']=='string_isonoise.exceptions' and error['reason']=='DETECTION_ORACLE_EMPTY_TRAINING_SET' and learner and any(f['file'].endswith('/src/string_isonoise/core/algorithm.py') and f['function']=='string_isonoise' for f in error['traceback']):
            return 'ALGORITHM_EMPTY_REDUCED_TRAINING_WHITELISTED'
        if error['error_type'] == 'MutationSpaceExhausted' and error['error_module'] == 'string_isonoise.exceptions':
            return 'ALGORITHM_MUTATION_SPACE_EXHAUSTED'
        if error['error_type'] == 'UnlabelledExecution' and error['error_module'] == 'tools.expanded_v7.bounded_quix':
            r = error.get('record') or {}
            if r.get('implementation_role') in {'buggy', 'golden'} and r.get('source'):
                if r.get('status') == 'CRASH' and isinstance(r.get('returncode'), int):
                    return 'SUBJECT_CRASH_WITH_ROLE_AND_RETURN_CODE'
                if r.get('status') == 'EXCEPTION':
                    return 'SUBJECT_EXCEPTION_OR_UNSUPPORTED_RETURN_UNLABELLED'
                if r.get('status') == 'TIMEOUT' and r.get('elapsed_seconds', 0) >= r.get('timeout_seconds', float('inf')):
                    return 'ORACLE_TIMEOUT_WITH_UNAMBIGUOUS_TIMER_PROOF'
    events = folder/'c_execution_events.jsonl'
    if events.exists():
        rows = [json.loads(s) for s in events.read_text().splitlines()]
        for row in rows:
            if row.get('kind') == 'C_INVALID_UTF8' and row.get('role') in {'buggy', 'golden'}:
                from tools.final_grid_v2.common import sha
                require(sha(row['binary']) == row['binary_sha256'], 'C binary changed')
                return 'SUBJECT_EXCEPTION_OR_UNSUPPORTED_RETURN_UNLABELLED'
            if row.get('kind') == 'C_PROGRAM_EXIT' and row.get('role') in {'buggy', 'golden'} and row.get('returncode'):
                from tools.final_grid_v2.common import sha
                require(sha(row['binary']) == row['binary_sha256'], 'C binary changed')
                return 'SUBJECT_CRASH_WITH_ROLE_AND_RETURN_CODE'
    return 'UNKNOWN_WORKER_FAILURE'

def audit(folder, policy, recovery_campaign=None):
    folder = Path(folder)
    c = read(folder/'completion.json')
    require(c['status'] != 'COMPLETED' and c.get('metrics_available') is False, 'Failure has completed metrics')
    check_artifacts(c['artifacts'], root=folder)
    request = read(folder/'request.json')
    require(request['unit_id'] == c['unit_id'], 'Request/completion identity mismatch')
    def authorize_saved():
        if recovery_campaign:
            from .authorization import authorize_historical_output
            authorize_historical_output(read(recovery_campaign), request, c['unit_id'], completed=False)
        else:
            from .authorization import authorize_unit
            authorize_unit(request['campaign'], c['unit_id'], request)
    if request.get('scope') == 'SYNTHETIC_TEST_DATA':
        authorize_saved()
    if request.get('scope') == 'APPROVED_FINAL':
        from .authorization import authorize_unit
        from tools.final_grid_v2.resources import compare_health, check_health
        authorize_saved()
        controls = read(request['campaign']['execution_controls'])
        ex = c['execution']
        require(ex['containment']=='DELEGATED_CGROUP_V2' and ex['timeout_seconds']==900, 'Wrong production resource proof')
        require(ex['host_before'] and ex['host_after'] and ex['resource_before'] and ex['resource_after'], 'Missing host/resource evidence')
        check_health(ex['host_after'], controls)
        compare_health(ex['host_before'], ex['host_after'], ex['resource_after']['events']['oom_kill']-ex['resource_before']['events']['oom_kill'])
    failed = read(folder/'failed_result.json')
    require(failed['unit_id'] == c['unit_id'] and failed.get('metrics') is None, 'Invalid failure identity/metrics')
    require(all(v.get('metrics') is None for v in failed['conditions'].values()), 'Invented partial quality')
    e = c['execution']
    kind = classify(folder, c)
    clean = e.get('cleanup_confirmed') is True and e.get('reap_confirmed') is True
    allowed = clean and kind in policy.get('eligible_only_after_independent_failure_audit', [])
    return dict(status='PASS_CONTINUE' if allowed else 'STOP', unit_id=c['unit_id'], policy_class=kind,
                observed_status=c['status'], metrics=None, cleanup_confirmed=clean)
