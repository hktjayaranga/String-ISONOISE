#!/usr/bin/env python3
"""Independent read-only corpus audit and explicit Stage 5 screening handoff.

Uses the frozen campaign's existing verification and oracle adapters. This auditor
is versioned separately from the learning runtime; its own digest is recorded.
No training, noisy experiments, compilation, or new learning runs occur here.
"""
import argparse
from collections import Counter
import csv
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import traceback

from string_isonoise.grammar2fix.dfa_adapter import verify_upstream
from string_isonoise.grammar2fix.evidence_loader import load_evidence
from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject
from string_isonoise.stage4.campaign import source_identity, latest, check_completion, STATUSES
from string_isonoise.stage4.common import atomic, digest, fingerprint, now, subject_key
from string_isonoise.stage4.inventory import FAMILIES, make_inventory, validate_inventory
from string_isonoise.stage4.verification import verify_repeat
from string_isonoise.stage4.worker import execute


def read(path):
    return json.loads(Path(path).read_text())


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def validate_campaign(campaign):
    frozen = read(campaign / 'campaign-manifest.json')
    identity = {k: frozen[k] for k in ('config', 'inventory', 'source', 'selection')}
    require(fingerprint(identity) == frozen['identity'], 'Frozen campaign identity mismatch')
    require(frozen['source'] == source_identity(), 'Learning runtime/environment differs from frozen campaign')
    require(read(campaign / 'campaign-config.json') == frozen['config'], 'Resolved configuration mismatch')
    validate_inventory(frozen['inventory'])
    require(make_inventory(frozen['config']['archive'], frozen['config']['roots']) == frozen['inventory'],
            'Archive membership, benchmark data, or source identities changed')
    rows = frozen['inventory']['candidates']
    identities = [[r['benchmark'], r['subject_id']] for r in rows]
    require(frozen['selection'] == identities, 'Not a full-cohort campaign')
    expected_keys = {subject_key(r) for r in rows}
    require({p.name for p in (campaign / 'subjects').iterdir() if p.is_dir()} == expected_keys,
            'Missing or undeclared subject directories')
    results = []
    for row in rows:
        attempt, status = latest(campaign, row)
        require(attempt is not None and status['status'] in STATUSES - {'DISCOVERED'},
                f'Unfinished subject: {row["subject_id"]}')
        require([status['benchmark'], status['subject_id']] == [row['benchmark'], row['subject_id']],
                'Status identity mismatch')
        require(bool(status.get('completed')), 'Terminal status missing completion timestamp')
        # A partially created newer attempt must not be hidden by latest(status).
        attempts = sorted(p for p in attempt.parent.iterdir() if p.is_dir())
        require(attempt == attempts[-1], f'Unjournalled newer attempt: {attempt.parent}')
        request = read(attempt / 'request.json')
        require(request['row'] == row and request['config'] == frozen['config'], 'Attempt configuration drift')
        require(Path(request['attempt']).resolve() == attempt.resolve(), 'Attempt path mismatch')
        if status['status'] == 'EVIDENCE_VERIFIED':
            completion = check_completion(attempt, frozen['identity'])
            for phase in ('compile', 'execution', 'learning', 'verification', 'repeat'):
                require(read(attempt / f'{phase}.json')['outcome'] == 'ok', f'Incomplete phase: {phase}')
            require(completion['verification'] == read(attempt / 'verification.json'), 'Verification receipt mismatch')
        results.append(dict(benchmark=row['benchmark'], subject_id=row['subject_id'],
                            status=status['status'], reason=status.get('reason'), attempt=str(attempt)))
    ready = read(campaign / 'stage5-ready.json')
    accepted = [(r['benchmark'], r['subject_id']) for r in results if r['status'] == 'EVIDENCE_VERIFIED']
    require([(r['benchmark'], r['subject_id']) for r in ready] == accepted, 'Stale/duplicate handoff membership')
    return frozen, results


def explicit_handoff(attempt):
    request = read(attempt / 'request.json')
    evidence_path = attempt / 'evidence'
    clean = load_evidence(evidence_path)
    row, cfg = request['row'], request['config']
    family = FAMILIES[row['benchmark']]
    export_request = read(evidence_path / 'request.json')
    require(export_request['subject'] == row['subject_id'] and export_request['benchmark_type'] == family,
            'Export request identity mismatch')
    require(export_request['seed'] == cfg['seed'] and export_request['oracle_timeout'] == cfg['oracle_timeout']
            and export_request['timeout'] == cfg['learning_timeout'], 'Export settings differ from campaign')
    settings = dict(subject=row['subject_id'], benchmark_type=family, benchmark=row['root'],
                    evidence=str(evidence_path), seed=cfg['seed'],
                    oracle_execution_timeout_seconds=cfg['oracle_timeout'],
                    representation=dict(arity=len(clean.context.f), fixed_f=list(clean.context.f),
                                        allowed_characters=clean.metadata.get('allowed_characters')))
    build = None
    if family != 'QuixBugs':
        build_root = attempt / 'build'
        require(Path(export_request['c_build_root']).resolve() == build_root.resolve(), 'Wrong C build root')
        grace = cfg.get('c_kill_grace_seconds', 0.1)
        require(export_request.get('c_kill_grace_seconds', 0.1) == grace, 'C termination grace mismatch')
        settings['c_kill_grace_seconds'] = grace
        spec = resolve_c_subject(family, Path(row['root']), row['subject_id'], build_root=build_root,
                                 kill_grace_seconds=grace)
        identity = spec.identity()
        for key in ('build', 'execution', 'sha256'):
            require(identity[key] == clean.metadata['benchmark_identity'][key], f'C identity mismatch: {key}')
        settings['c_build_root'] = str(build_root)
        build = dict(build_root=str(build_root), build_manifest=str(spec.build_dir / 'build.json'),
                     buggy_source=str(spec.buggy_source), reference_source=str(spec.golden_source),
                     buggy_executable=str(spec.buggy_binary), reference_executable=str(spec.golden_binary),
                     binary_sha256=identity['build']['binary_sha256'])
    else:
        require(export_request['c_build_root'] is None, 'QuixBugs must not use a C build')
    return dict(benchmark=row['benchmark'], subject_id=row['subject_id'], settings=settings, build=build,
                evidence=str(evidence_path), context=str(evidence_path / 'context.json'),
                provenance=str(evidence_path / 'provenance.jsonl'),
                source_reference_identity=clean.metadata['benchmark_identity'],
                completion_manifest=str(attempt / 'completion.json'),
                completion_sha256=digest(attempt / 'completion.json'),
                clean_detection_screening='not_performed', final_evaluation_eligibility='not_established')


def classify_failure(row):
    attempt = Path(row['attempt'])
    diagnostics = {}
    for path in sorted(attempt.rglob('*.json')):
        if path.name in {'failure.json', 'execution_failure.json'}:
            diagnostics[str(path)] = read(path)
    phase = read(attempt / 'status.json').get('phase')
    if phase and (attempt / f'{phase}.json').exists():
        diagnostics[str(attempt / f'{phase}.json')] = read(attempt / f'{phase}.json')
    logs = {str(p): digest(p) for p in sorted(attempt.rglob('*.log'))}
    text = json.dumps(diagnostics) + (row.get('reason') or '')
    status = row['status']
    if status == 'COMPILE_FAILED':
        category, cause = 'D', 'legacy_source_compiler_incompatibility'
        require('error:' in text and any(s in text for s in ('implicit', 'undeclared', 'incompatible', 'return')),
                f'Unclassified compiler failure: {row["subject_id"]}')
    elif 'No trusted failing seed' in text:
        category, cause = 'A', 'no_failing_seed_in_available_suite'
    elif 'expects one string without NUL' in text:
        category, cause = 'A', 'unsupported_upstream_single_string_representation'
    elif 'recursion depth' in text:
        category, cause = 'C', 'upstream_recursion_limit'
    elif status == 'GRAMMAR2FIX_TIMEOUT':
        category, cause = 'C', 'learning_timeout_under_frozen_policy'
    elif status in {'EXECUTION_TIMEOUT', 'EXECUTION_FAILED', 'EVIDENCE_INVALID'} or any(
            s in text for s in ('exited -', 'Non-UTF-8', 'Nonrepeatable', 'trusted label mismatch')):
        category, cause = 'B', ('program_execution_timeout' if status == 'EXECUTION_TIMEOUT' else
                                'unreliable_or_failed_trusted_execution')
    else:
        raise ValueError(f'Unclassified failure requires investigation: {row["subject_id"]}: {text}')
    require(bool(logs), 'Failure lacks preserved logs')
    return dict(row, category=category, cause=cause, diagnostics=diagnostics, log_sha256=logs,
                retry='not_attempted; no correction to frozen execution policy justified')


def audit_one(attempt, identity):
    completion = check_completion(attempt, identity)
    before = fingerprint(completion)
    request = read(attempt / 'request.json')
    handoff = explicit_handoff(attempt)
    verification = execute(request, 'verification')  # actual fresh repeated raw executions and OG replay
    verify_repeat(attempt / 'evidence', attempt / 'repeat')
    require(fingerprint(check_completion(attempt, identity)) == before, 'Attempt changed during audit')
    return dict(verification=verification, seeded_replay='saved_independent_full_runs_match', handoff=handoff)


def worker(args):
    result = dict(attempt=str(args.worker), started=now())
    try:
        result.update(outcome='PASS', details=audit_one(args.worker, args.identity))
    except Exception as exc:
        traceback.print_exc()  # Process boundary: explicit failure, not a success fallback.
        result.update(outcome='FAIL', reason=f'{type(exc).__name__}: {exc}')
    result['completed'] = now()
    atomic(args.result, result)
    return 0 if result['outcome'] == 'PASS' else 1


def bounded_audit(attempt, output, identity, cfg):
    command = ['timeout', '--kill-after=2s', str(cfg['verification_timeout']), sys.executable,
               str(Path(__file__).resolve()), '--worker', str(attempt), '--identity', identity,
               '--result', str(output / 'result.json')]
    env = dict(os.environ, PYTHONHASHSEED=str(cfg['seed']), PYTHONDONTWRITEBYTECODE='1')
    with (output / 'execution.log').open('w') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True)
        try:
            code = process.wait(timeout=cfg['verification_timeout'] + 5)
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
    if not (output / 'result.json').exists():
        atomic(output / 'result.json', dict(outcome='FAIL', attempt=str(attempt),
               reason=f'Audit subprocess exit {code}; verification bound {cfg["verification_timeout"]}s'))
    result = read(output / 'result.json')
    require(code == 0 or result['outcome'] == 'FAIL', 'Worker failed after writing a successful result')
    return result


def run(args):
    campaign, output = args.campaign.resolve(), args.output.resolve()
    verify_upstream()
    with (campaign / '.lock').open() as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        frozen, rows = validate_campaign(campaign)
        identity = dict(campaign_identity=frozen['identity'], auditor_sha256=digest(__file__),
                        attempts={subject_key(r): digest(Path(r['attempt']) / 'status.json') for r in rows})
        output.mkdir(parents=True, exist_ok=True)
        meta_path = output / 'audit-manifest.json'
        if meta_path.exists():
            require(args.resume and read(meta_path)['identity'] == identity, 'Use a fresh audit output or matching --resume')
        else:
            require(not any(output.iterdir()), 'Audit output must be empty')
            atomic(meta_path, dict(identity=identity, started=now(), policy='all_accepted_once; no selective retries'))
        failures = [classify_failure(r) for r in rows if r['status'] != 'EVIDENCE_VERIFIED']
        atomic(output / 'failure-classification.json', failures)
        accepted = [r for r in rows if r['status'] == 'EVIDENCE_VERIFIED']
        results = []
        for index, row in enumerate(accepted, 1):
            destination = output / 'subjects' / subject_key(row)
            destination.mkdir(parents=True, exist_ok=True)
            receipt = destination / 'receipt.json'
            if receipt.exists():
                saved = read(receipt)
                require(args.resume and saved['result_sha256'] == digest(destination / 'result.json')
                        and saved['log_sha256'] == digest(destination / 'execution.log'), 'Audit receipt changed')
                check_completion(Path(row['attempt']), frozen['identity'])
                result = read(destination / 'result.json')
            else:
                require(not any(destination.iterdir()), 'Partial audit preserved; use a new output for a new complete audit')
                result = bounded_audit(Path(row['attempt']), destination, frozen['identity'], frozen['config'])
                atomic(receipt, dict(result_sha256=digest(destination / 'result.json'),
                                     log_sha256=digest(destination / 'execution.log')))
            results.append(dict(benchmark=row['benchmark'], subject_id=row['subject_id'],
                                result=str(destination / 'result.json'), outcome=result['outcome'],
                                reason=result.get('reason')))
            atomic(output / 'audit-progress.json', results)
            print(f'{index}/{len(accepted)} {row["benchmark"]} {row["subject_id"]} {result["outcome"]}', flush=True)
        passed = [r for r in results if r['outcome'] == 'PASS']
        handoff = [read(r['result'])['details']['handoff'] | {'independent_audit': r['result']} for r in passed]
        atomic(output / 'stage5-handoff.json', handoff)
        summary = dict(candidate_count=len(rows), originally_accepted=len(accepted), audited_pass=len(passed),
                       audited_fail=len(results)-len(passed), unsuccessful=len(failures), pending=0,
                       initial_status_counts=dict(Counter(r['status'] for r in rows)),
                       failure_categories=dict(Counter(r['category'] for r in failures)),
                       audit_results=results, completed=now(), original_paper_metric_parity='not_claimed')
        atomic(output / 'audit-summary.json', summary)
        with (output / 'failure-classification.csv').open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=['benchmark','subject_id','status','category','cause','reason','attempt'])
            w.writeheader(); w.writerows({k:r.get(k) for k in w.fieldnames} for r in failures)
        verify_upstream()
        print(json.dumps({k:v for k,v in summary.items() if k!='audit_results'}, indent=2))
        return 0 if not summary['audited_fail'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign', type=Path, default=Path('results/stage4/campaigns/full-gi-seed17'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--worker', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--identity', help=argparse.SUPPRESS)
    parser.add_argument('--result', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return worker(args)
    if args.output is None:
        parser.error('--output is required')
    return run(args)


if __name__ == '__main__':
    sys.exit(main())
