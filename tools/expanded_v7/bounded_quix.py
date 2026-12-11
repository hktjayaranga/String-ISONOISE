"""Opt-in non-final Python adapter. No connection to the historical final launcher."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

from .common import components, finite_positive

SUBJECTS = {'lcs_length': 2, 'longest_common_subsequence': 2, 'levenshtein': 2,
            'is_valid_parenthesization': 1}
ROOT = Path(__file__).resolve().parents[2]


def run_python(path, subject, value, *, timeout):
    timeout = finite_positive(timeout)
    value = components(value)
    if subject not in SUBJECTS or len(value) != SUBJECTS[subject]:
        raise ValueError('Unsupported subject or input arity')
    with tempfile.TemporaryDirectory(prefix='expanded-v7-oracle-') as tmp:
        request, output, log = [Path(tmp) / name for name in ('request.json', 'result.json', 'worker.log')]
        request.write_text(json.dumps({'path': str(Path(path).resolve()), 'subject': subject,
                                       'input': value, 'parent_pid': os.getpid()}))
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        env['PYTHONPATH'] = str(ROOT / 'src') + os.pathsep + str(ROOT) + os.pathsep + env.get('PYTHONPATH', '')
        started = time.monotonic()
        with log.open('wb') as stream:
            child = subprocess.Popen([sys.executable, '-m', 'tools.expanded_v7.quix_worker', str(request), str(output)],
                                     stdout=stream, stderr=stream, env=env, start_new_session=True)
            try:
                child.wait(timeout=timeout)
                if child.returncode:
                    result = {'status': 'CRASH', 'returncode': child.returncode}
                elif not output.is_file() or output.stat().st_size > 1_000_000:
                    result = {'status': 'TRANSPORT_ERROR', 'reason': 'Missing or excessive output'}
                else:
                    result = json.loads(output.read_text())
                    if result.get('status') not in ('RETURNED', 'EXCEPTION'):
                        result = {'status': 'TRANSPORT_ERROR', 'reason': 'Unknown worker status'}
            except subprocess.TimeoutExpired:
                result = {'status': 'TIMEOUT', 'timeout_seconds': timeout}
            except Exception as exc:
                result = {'status': 'TRANSPORT_ERROR', 'reason': str(exc)}
            finally:
                # Kill the entire worker session even after normal return, including descendants.
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.wait()
        result.update(pid=child.pid, elapsed_seconds=time.monotonic() - started,
                      timeout_seconds=timeout, input=list(value), source=str(path),
                      worker_log=log.read_text(errors='replace')[:4000])
        return result


def probe(benchmark, subject, value, *, timeout):
    results = {role: run_python(Path(benchmark) / folder / (subject + '.py'), subject, value, timeout=timeout)
               for role, folder in [('buggy', 'python_programs'), ('golden', 'correct_python_programs')]}
    if all(r['status'] == 'RETURNED' for r in results.values()):
        semantic = 'PASS' if results['buggy']['value'] == results['golden']['value'] else 'FAIL'
        return {'status': 'LABELLED', 'label': semantic, 'executions': results}
    return {'status': 'UNLABELLED_EXECUTION', 'label': None, 'executions': results}


class UnlabelledExecution(RuntimeError):
    def __init__(self, record):
        self.record = record
        super().__init__('Unlabelled Python execution: ' + record['status'])


class StrictQuixOracle:
    """Optional finite direct timeout or existing supervised finite unit deadline."""
    def __init__(self, benchmark, subject, *, timeout_seconds, unit_deadline=None):
        if subject not in SUBJECTS:
            raise ValueError('Unsupported QuixBugs subject')
        if timeout_seconds is None:
            from string_isonoise.oracle.trusted_oracle import UnitDeadline
            if not isinstance(unit_deadline, UnitDeadline):
                raise ValueError('A supervised finite unit deadline is required')
        else:
            finite_positive(timeout_seconds)
        self.benchmark, self.subject = Path(benchmark), subject
        self.timeout, self.deadline = timeout_seconds, unit_deadline
        self.records = []

    def run(self, role, value):
        if role not in ('buggy', 'golden'):
            raise ValueError('Unknown implementation role')
        folder = 'python_programs' if role == 'buggy' else 'correct_python_programs'
        timeout = self.timeout
        if self.deadline is not None:
            remaining = self.deadline.remaining()
            timeout = remaining if timeout is None else min(timeout, remaining)
        row = run_python(self.benchmark / folder / (self.subject + '.py'), self.subject, value, timeout=timeout)
        row['implementation_role'] = role
        self.records.append(row)
        if row['status'] != 'RETURNED':
            raise UnlabelledExecution(row)
        return 'returned', row['value']

    def __call__(self, value):
        from string_isonoise.models import Label
        buggy, golden = self.run('buggy', value), self.run('golden', value)
        return Label.PASS if buggy[1] == golden[1] else Label.FAIL
