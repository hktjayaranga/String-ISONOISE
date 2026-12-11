"""Bounded campaign phases. Failure records are never successful placeholders."""
import json
import sys
import traceback
from pathlib import Path
from ..exceptions import ConfigurationError, InvalidEvidence, OracleExecutionTimeout, UpstreamError
from ..grammar2fix.baseline import export_evidence
from ..oracle.c_trusted_oracle import resolve_c_subject, build_c_subject, CProgramTrustedOracle, c_validation_inputs
from ..oracle.trusted_oracle import QuixBugsOracle
from .common import atomic, now
from .inventory import FAMILIES
from .verification import raw_label, verify_clean, verify_repeat


def execute(request, phase):
    row, cfg = request['row'], request['config']
    family, subject = FAMILIES[row['benchmark']], row['subject_id']
    root = Path(row['root'])
    attempt = Path(request['attempt'])
    build_root = attempt / 'build'
    oracle_timeout = cfg['oracle_timeout']
    spec = None
    if family != 'QuixBugs':
        spec = resolve_c_subject(family, root, subject, require_binaries=phase != 'compile', build_root=build_root,
                                 kill_grace_seconds=cfg.get('c_kill_grace_seconds', 0.1))
    if phase == 'compile':
        return build_c_subject(spec, timeout_seconds=cfg['compile_timeout']) if spec else {'compilation': 'not_applicable'}
    if phase in {'learning', 'repeat'}:
        destination = attempt / ('evidence' if phase == 'learning' else 'repeat')
        export_evidence(subject=subject, benchmark=root, benchmark_type=family, output=destination,
                        seed=cfg['seed'], run_id=request['run_id'], timeout=cfg['learning_timeout'],
                        oracle_timeout=oracle_timeout, c_build_root=build_root,
                        c_kill_grace_seconds=cfg.get('c_kill_grace_seconds', 0.1))
        if phase == 'repeat':
            verify_repeat(attempt / 'evidence', destination)
        return {'output': str(destination), 'seeded_replay': phase == 'repeat'}
    oracle = (CProgramTrustedOracle(spec, timeout_seconds=oracle_timeout) if spec else
              QuixBugsOracle(root, subject, timeout_seconds=oracle_timeout))
    if phase == 'execution':
        inputs = c_validation_inputs(spec) if spec else [tuple(json.loads(line)[0]) for line in (root / 'json_testcases' / (subject + '.json')).read_text().splitlines() if line.strip()]
        labels = [raw_label(oracle, x, family, cfg['execution_repeats']).value for x in inputs]
        if 'Fail' not in labels:
            raise ConfigurationError('No trusted failing seed in benchmark tests')
        return dict(inputs=len(inputs), failing=labels.count('Fail'), passing=labels.count('Pass'))
    return verify_clean(attempt / 'evidence', family=family, subject=subject, seed=cfg['seed'],
                        oracle=oracle, repeats=cfg['execution_repeats'])


def main():
    request_path, phase = sys.argv[1:]
    request = json.loads(Path(request_path).read_text())
    output = Path(request['attempt']) / (phase + '.json')
    result = dict(phase=phase, started=now())
    try:
        result.update(outcome='ok', details=execute(request, phase))
    except Exception as exc:
        # Process boundary: retain traceback and explicit errors, never continue as success.
        traceback.print_exc()
        status = {'compile': 'COMPILE_FAILED', 'execution': 'EXECUTION_FAILED',
                  'learning': 'GRAMMAR2FIX_FAILED', 'repeat': 'EVIDENCE_INVALID', 'verification': 'EVIDENCE_INVALID'}[phase]
        if isinstance(exc, OracleExecutionTimeout):
            status = 'EXECUTION_TIMEOUT'
        elif isinstance(exc, ConfigurationError):
            status = 'BLOCKED' if phase == 'execution' else status
        elif not isinstance(exc, (UpstreamError, InvalidEvidence, ValueError, OSError, ConfigurationError)):
            status = 'INFRASTRUCTURE_ERROR'
        failure = Path(request['attempt']) / ('repeat' if phase == 'repeat' else 'evidence') / 'failure.json'
        if phase in {'learning', 'repeat'} and failure.exists():
            result['upstream_failure'] = json.loads(failure.read_text())
            if result['upstream_failure'].get('outcome') == 'timeout':
                status = 'GRAMMAR2FIX_TIMEOUT'
        result.update(outcome='error', status=status, reason=f'{type(exc).__name__}: {exc}')
    result['completed'] = now()
    atomic(output, result)
    if result['outcome'] != 'ok':
        sys.exit(1)


if __name__ == '__main__':
    main()
