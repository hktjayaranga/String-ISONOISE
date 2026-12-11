"""Sequential, immutable-cohort Stage 4 campaigns with atomic attempt journals."""
import argparse
from collections import Counter
import csv
import fcntl
import json
import math
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import time
import yaml
from ..grammar2fix.dfa_adapter import verify_upstream
from ..runtime_environment import current_environment
from .common import atomic, digest, fingerprint, hashes, now, subject_key
from .inventory import FAMILIES, inspect_subject, make_inventory, validate_inventory, write_inventory

REPO = Path(__file__).resolve().parents[3]
TIMEOUTS = ['compile_timeout', 'oracle_timeout', 'execution_timeout', 'learning_timeout', 'verification_timeout']
STATUSES = {'DISCOVERED', 'MISSING_DATA', 'UNSUPPORTED', 'BLOCKED', 'COMPILE_FAILED', 'EXECUTION_FAILED',
            'EXECUTION_TIMEOUT', 'GRAMMAR2FIX_FAILED', 'GRAMMAR2FIX_TIMEOUT', 'EVIDENCE_INVALID',
            'EVIDENCE_VERIFIED', 'INFRASTRUCTURE_ERROR'}


def load_config(path):
    cfg = yaml.safe_load(Path(path).read_text())
    keys = {'inventory', 'archive', 'roots', 'output', 'seed', 'execution_repeats', 'repeat_learning', *TIMEOUTS}
    if isinstance(cfg, dict):
        cfg.setdefault('c_kill_grace_seconds', 0.1)
    keys.add('c_kill_grace_seconds')
    if not isinstance(cfg, dict) or set(cfg) != keys:
        raise ValueError(f'Stage 4 configuration requires exactly: {sorted(keys)}')
    def expand(value):
        value = os.path.expandvars(os.path.expanduser(value))
        if '$' in value:
            raise ValueError(f'Unresolved environment variable: {value}')
        return str(Path(value).resolve())
    for key in ['inventory', 'archive', 'output']:
        cfg[key] = expand(cfg[key])
    if set(cfg['roots']) != set(FAMILIES):
        raise ValueError('All three benchmark roots must be configured')
    cfg['roots'] = {k: expand(v) for k, v in cfg['roots'].items()}
    for key in [*TIMEOUTS, 'c_kill_grace_seconds']:
        if type(cfg[key]) not in (int, float) or not math.isfinite(cfg[key]) or cfg[key] <= 0:
            raise ValueError(f'{key} must be finite and positive')
    if type(cfg['seed']) is not int or not 0 <= cfg['seed'] < 2**32:
        raise ValueError('seed must be uint32; use separate campaigns for additional seeds')
    if type(cfg['execution_repeats']) is not int or cfg['execution_repeats'] < 2:
        raise ValueError('At least two independent raw executions are required')
    if cfg['repeat_learning'] is not True:
        raise ValueError('Stage 4 admission requires seeded learning replay')
    return cfg


def source_identity():
    paths = sorted((REPO / 'src').rglob('*.py')) + sorted((REPO / 'tools').glob('*.py'))
    paths += [REPO / 'pyproject.toml', REPO / 'external/grammar2fix.sha256.json']
    rev = subprocess.run(['git', '-C', str(REPO), 'rev-parse', 'HEAD'], text=True, capture_output=True, check=True)
    compiler = shutil.which('gcc')
    return dict(commit=rev.stdout.strip(), files={str(p.relative_to(REPO)): digest(p) for p in paths},
                environment=current_environment(), platform=platform.platform(),
                compiler_sha256=digest(compiler) if compiler else None,
                timeout_sha256=digest(shutil.which('timeout')) if shutil.which('timeout') else None)


def selected_rows(inventory, benchmark=None, subject=None, limit=None):
    rows = [r for r in inventory['candidates'] if (not benchmark or r['benchmark'] == benchmark)
            and (not subject or r['subject_id'] == subject)]
    if limit is not None:
        if limit < 1:
            raise ValueError('limit must be positive')
        rows = rows[:limit]
    if not rows:
        raise ValueError('Selection contains no declared GI identities')
    return rows


def artifacts(attempt):
    return {name: value for name, value in hashes(attempt).items() if name not in {'status.json', 'completion.json'}}


def check_completion(attempt, identity):
    completion = json.loads((attempt / 'completion.json').read_text())
    if completion['campaign_identity'] != identity or completion['artifacts'] != artifacts(attempt):
        raise ValueError(f'Invalid completed attempt: {attempt}')
    if not completion['artifacts'] or completion['verification']['outcome'] != 'ok':
        raise ValueError('Incomplete verification manifest')
    return completion


def latest(directory, row):
    attempts = directory / 'subjects' / subject_key(row) / 'attempts'
    entries = sorted(attempts.glob('*/status.json'))
    return (entries[-1].parent, json.loads(entries[-1].read_text())) if entries else (None, None)


def summarize(directory):
    frozen = json.loads((directory / 'campaign-manifest.json').read_text())
    report = []
    for row in frozen['inventory']['candidates']:
        attempt, status = latest(directory, row)
        result = dict(benchmark=row['benchmark'], subject_id=row['subject_id'], status='DISCOVERED',
                      reason='Not attempted in this campaign', attempt=None)
        if status:
            result.update(status=status['status'], reason=status.get('reason'), attempt=str(attempt))
            if result['status'] == 'EVIDENCE_VERIFIED':
                try:
                    check_completion(attempt, frozen['identity'])
                except (ValueError, OSError, KeyError) as exc:
                    result.update(status='EVIDENCE_INVALID', reason=str(exc))
            result['evidence'] = str(attempt / 'evidence') if result['status'] == 'EVIDENCE_VERIFIED' else None
        report.append(result)
    counts = dict(sorted(Counter(r['status'] for r in report).items()))
    summary = dict(candidate_count=len(report), attempted=sum(r['attempt'] is not None for r in report),
                   verified=counts.get('EVIDENCE_VERIFIED', 0), unattempted=sum(r['attempt'] is None for r in report),
                   counts=counts, subjects=report, campaign_identity=frozen['identity'],
                   selected_count=len(frozen['selection']), population=frozen['inventory']['population'])
    assert sum(counts.values()) == len(report)
    atomic(directory / 'campaign-summary.json', summary)
    atomic(directory / 'stage5-ready.json', [r for r in report if r['status'] == 'EVIDENCE_VERIFIED'])
    with (directory / 'campaign-summary.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['benchmark', 'subject_id', 'status', 'reason', 'attempt', 'evidence'])
        writer.writeheader()
        writer.writerows(report)
    lines = ['# Stage 4 campaign', '', f"Population: {summary['population']}; {len(report)} candidates; "
             f"{summary['attempted']} attempted; {summary['verified']} verified; {summary['unattempted']} unattempted.", '',
             'No detection learner was trained. No artificial noise was injected.', '',
             '| Status | Count |', '|---|---:|']
    lines += [f'| {key} | {value} |' for key, value in counts.items()]
    lines += ['', 'See campaign-summary.csv for every exact identity, reason, evidence path and attempt log.',
              'stage5-ready.json contains only independently verified evidence. Paper-result parity is not claimed.']
    (directory / 'campaign-report.md').write_text('\n'.join(lines) + '\n')
    return summary


def run_phase(attempt, phase, cfg):
    bound = {'compile': 4 * cfg['compile_timeout'] + 10, 'execution': cfg['execution_timeout'],
             'learning': cfg['learning_timeout'] + 10, 'repeat': cfg['learning_timeout'] + 10,
             'verification': cfg['verification_timeout']}[phase]
    command = ['timeout', '--kill-after=2s', str(bound), sys.executable, '-m', 'string_isonoise.stage4.worker',
               str(attempt / 'request.json'), phase]
    environment = dict(os.environ, PYTHONHASHSEED=str(cfg['seed']), PYTHONDONTWRITEBYTECODE='1')
    environment['PYTHONPATH'] = str(REPO / 'src') + os.pathsep + environment.get('PYTHONPATH', '')
    started = now()
    tick = time.monotonic()
    with (attempt / (phase + '.log')).open('w') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, env=environment, start_new_session=True)
        try:
            code = process.wait(timeout=bound + 5)
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
    atomic(attempt / (phase + '-supervisor.json'), dict(
        started=started, completed=now(), elapsed_seconds=time.monotonic() - tick,
        phase=phase, bound_seconds=bound, kill_grace_seconds=2, exit_code=code, argv=command))
    result_path = attempt / (phase + '.json')
    if result_path.exists():
        return json.loads(result_path.read_text())
    timeout = code in {124, 137, -9}
    status = ('GRAMMAR2FIX_TIMEOUT' if phase in {'learning', 'repeat'} else
              'EXECUTION_TIMEOUT' if phase == 'execution' else
              'COMPILE_FAILED' if phase == 'compile' else 'EVIDENCE_INVALID') if timeout else 'INFRASTRUCTURE_ERROR'
    result = dict(outcome='error', status=status, phase=phase,
                  reason=f'{phase} process exited {code}; bound {bound}s; see {phase}.log')
    atomic(result_path, result)
    return result


def run_campaign(cfg, inventory, directory, rows, *, resume=False, retry=False, phase_runner=run_phase):
    validate_inventory(inventory)
    if 'archive_sha256' in inventory:
        from ..grammar2fix.candidate_inventory import read_from_source
        import hashlib
        for name, expected in inventory['archive_sha256'].items():
            if hashlib.sha256(read_from_source(Path(cfg['archive']), name)).hexdigest() != expected:
                raise ValueError(f'Archive changed since inventory: {name}')
    verify_upstream()
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return _run_locked(cfg, inventory, directory, rows, resume, retry, phase_runner)


def _run_locked(cfg, inventory, directory, rows, resume, retry, phase_runner):
    frozen = dict(config=cfg, inventory=inventory, source=source_identity(),
                  selection=[[r['benchmark'], r['subject_id']] for r in rows])
    identity = fingerprint(frozen)
    path = directory / 'campaign-manifest.json'
    if path.exists():
        if not resume:
            raise FileExistsError('Campaign exists; use --resume')
        previous = json.loads(path.read_text())
        if previous['identity'] != identity:
            raise ValueError('Configuration, cohort, code, or environment changed; use a new campaign ID')
    else:
        if any(p.name != '.lock' for p in directory.iterdir()):
            raise FileExistsError('Nonempty campaign directory without frozen manifest')
        atomic(path, dict(frozen, identity=identity, created=now()))
        atomic(directory / 'campaign-config.json', cfg)
    for index, row in enumerate(rows, 1):
        old_path, old = latest(directory, row)
        availability = inspect_subject(row, cfg['roots'])
        changed = availability != {k: row[k] for k in availability}
        if old and old['status'] == 'EVIDENCE_VERIFIED' and not changed:
            try:
                check_completion(old_path, identity)
                print(f"{index}/{len(rows)} {row['benchmark']} {row['subject_id']} REUSED", flush=True)
                continue
            except (OSError, ValueError, KeyError):
                if not retry:
                    raise ValueError(f'Corrupt verified artifacts: {old_path}; use --retry-failed to preserve and retry')
        elif old and old['status'] != 'DISCOVERED' and not retry and not changed:
            print(f"{index}/{len(rows)} {row['benchmark']} {row['subject_id']} PRESERVED {old['status']}", flush=True)
            continue
        parent = directory / 'subjects' / subject_key(row) / 'attempts'
        parent.mkdir(parents=True, exist_ok=True)
        number = max([int(p.name) for p in parent.iterdir() if p.is_dir()] or [0]) + 1
        attempt = parent / f'{number:04d}'
        attempt.mkdir()
        status = dict(benchmark=row['benchmark'], subject_id=row['subject_id'], status='DISCOVERED', started=now())
        atomic(attempt / 'status.json', status)
        request = dict(config=cfg, row=row, attempt=str(attempt.resolve()), run_id=f"stage4-seed-{cfg['seed']}")
        atomic(attempt / 'request.json', request)
        if changed:
            status.update(status='BLOCKED', reason='Benchmark files/metadata changed since frozen inventory; regenerate inventory and use a new campaign')
        elif row['status'] != 'DISCOVERED':
            status.update(status=row['status'], reason=row['reason'])
        else:
            for phase in ['compile', 'execution', 'learning', 'verification', 'repeat']:
                status['phase'] = phase
                atomic(attempt / 'status.json', status)
                print(f"{index}/{len(rows)} {row['benchmark']} {row['subject_id']} {phase}", flush=True)
                result = phase_runner(attempt, phase, cfg)
                if result['outcome'] != 'ok':
                    status.update(status=result['status'], reason=result['reason'])
                    break
            else:
                if inspect_subject(row, cfg['roots']) != availability:
                    status.update(status='BLOCKED', reason='Benchmark data changed during run')
                else:
                    verification = json.loads((attempt / 'verification.json').read_text())
                    atomic(attempt / 'completion.json', dict(campaign_identity=identity, artifacts=artifacts(attempt), verification=verification))
                    status.update(status='EVIDENCE_VERIFIED', reason=None)
        status['completed'] = now()
        atomic(attempt / 'status.json', status)
        summarize(directory)
        print(f"{index}/{len(rows)} {row['benchmark']} {row['subject_id']} {status['status']}", flush=True)
    verify_upstream()
    return summarize(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['inventory', 'dry-run', 'run', 'summary', 'check'])
    parser.add_argument('--config', default='config/stage4_campaign.yaml')
    parser.add_argument('--campaign', default='pilot')
    parser.add_argument('--benchmark', choices=list(FAMILIES))
    parser.add_argument('--subject')
    parser.add_argument('--subjects-file', type=Path, help='JSON array of declared benchmark/subject_id objects')
    parser.add_argument('--limit', type=int)
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--retry-failed', action='store_true')
    args = parser.parse_args()
    if Path(args.campaign).name != args.campaign or args.campaign in {'.', '..'}:
        parser.error('Campaign ID must be one filesystem-safe name')
    cfg = load_config(args.config)
    directory = Path(cfg['output']) / args.campaign
    if args.action == 'inventory':
        report = make_inventory(cfg['archive'], cfg['roots'])
        write_inventory(report, Path(cfg['inventory']).parent)
        print(json.dumps(dict(count=len(report['candidates']), stages=report['stage_counts'], union=report['union_count']), indent=2))
        return
    if args.action in {'summary', 'check'}:
        if args.action == 'check':
            verify_upstream()
            frozen = json.loads((directory / 'campaign-manifest.json').read_text())
            if frozen['source'] != source_identity():
                raise ValueError('Source/environment changed since campaign')
            for row in frozen['inventory']['candidates']:
                attempt, status = latest(directory, row)
                if status and status['status'] == 'EVIDENCE_VERIFIED':
                    if inspect_subject(row, frozen['config']['roots']) != {k: row[k] for k in inspect_subject(row, frozen['config']['roots'])}:
                        raise ValueError(f'Benchmark changed: {row["subject_id"]}')
                    check_completion(attempt, frozen['identity'])
        summary = summarize(directory)
    else:
        inventory = json.loads(Path(cfg['inventory']).read_text())
        validate_inventory(inventory)
        rows = selected_rows(inventory, args.benchmark, args.subject, args.limit)
        if args.subjects_file:
            wanted = json.loads(args.subjects_file.read_text())
            identities = {(r['benchmark'], r['subject_id']) for r in wanted}
            rows = [r for r in rows if (r['benchmark'], r['subject_id']) in identities]
            if len(identities) != len(wanted) or len(rows) != len(wanted) or not rows:
                raise ValueError('Subject file contains duplicate, undeclared, or filtered-out identities')
        if args.action == 'dry-run':
            for row in rows:
                print(json.dumps(dict(benchmark=row['benchmark'], subject_id=row['subject_id'], **inspect_subject(row, cfg['roots']))))
            print(f'{len(rows)} selected / {len(inventory["candidates"])} GI candidates. No compilation or learning.')
            return
        if args.retry_failed and not args.resume:
            parser.error('--retry-failed requires --resume')
        summary = run_campaign(cfg, inventory, directory, rows, resume=args.resume, retry=args.retry_failed)
    print(json.dumps({k: v for k, v in summary.items() if k != 'subjects'}, indent=2))


if __name__ == '__main__':
    main()
