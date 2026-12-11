"""Disposable test of the exact standalone launcher path through service submission.

The fake service runner is confined to a fresh /tmp fixture and executes only
the V3 inert worker supplied by the existing routing fixture builder.
"""
import argparse
import json
import os
import subprocess
import sys
import tarfile
from contextlib import contextmanager
from pathlib import Path

from tools.final_grid_v2.common import IntegrityError, SafetyError, read, require, sha
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_v3_routes_v1 import runtime_binding as binding
from tools.final_grid_v3_routes_v1.disposable import build
from .route_check import check


@contextmanager
def altered(path, mutate):
    path = Path(path)
    original = path.read_text()
    value = json.loads(original)
    mutate(value)
    path.write_text(json.dumps(value))
    try:
        yield
    finally:
        path.write_text(original)


def reject(cases, name, action):
    try:
        action()
    except (IntegrityError, SafetyError, ValueError, FileNotFoundError, FileExistsError) as exc:
        cases[name] = dict(status='REJECTED', error=type(exc).__name__ + ': ' + str(exc))
        return
    raise AssertionError('Invalid launcher state accepted: ' + name)


def fake_runner(path):
    path.write_text('''#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
Path(os.environ["FAKE_SYSTEMD_LOG"]).write_text(json.dumps(sys.argv[1:]))
for index, value in enumerate(sys.argv):
    if value.endswith("/.venv/bin/python"):
        raise SystemExit(subprocess.run(sys.argv[index:]).returncode)
raise SystemExit("missing service python command")
''')
    path.chmod(0o700)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root')
    parser.add_argument('receipt')
    parser.add_argument('archive')
    args = parser.parse_args()
    root = Path(args.root).resolve()
    require(root.is_relative_to(Path('/tmp')) and not root.exists(), 'Fresh disposable /tmp root required')
    root.mkdir()
    base_path = build(root / 'fixture')
    base = read(base_path)
    runtime_path = binding.bind(base_path, base['host_qualification'], Path(base['runtime_bindings_root']) / 'one')
    runtime = read(runtime_path)
    negatives = {}

    require(check(base, allow_disposable=True)['context'] == 'IMMUTABLE_CONSENT', 'Consent context not exercised')
    require(check(runtime, allow_disposable=True)['context'] == 'RUNTIME_PROJECTION', 'Runtime context not exercised')
    with altered(base['researcher_consent'], lambda x: x.__setitem__('status', 'MISSING')):
        reject(negatives, 'missing-consent', lambda: check(runtime, allow_disposable=True))
    altered_science = dict(runtime, algorithm_sha256='CHANGED')
    reject(negatives, 'altered-scientific-terms', lambda: check(altered_science, allow_disposable=True))
    unauthorized_field = dict(runtime, launcher_capability='UNAUTHORIZED')
    reject(negatives, 'unauthorized-runtime-field', lambda: check(unauthorized_field, allow_disposable=True))
    with altered(runtime['approval'], lambda x: x['runtime_binding'].__setitem__('boot_id', 'STALE')):
        reject(negatives, 'stale-qualification-binding', lambda: check(runtime, allow_disposable=True))

    launcher = Path(__file__).with_name('launch.sh').resolve()
    runner = root / 'fake-systemd-run'
    fake_runner(runner)
    env = dict(os.environ, FINAL_GRID_SYSTEMD_RUN=str(runner), FAKE_SYSTEMD_LOG=str(root / 'submission.json'),
               PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(Path.cwd() / 'src') + ':' + str(Path.cwd()))
    # This is the actual shell launcher invocation.  It performs the new runtime
    # route check, the real V3 CLI gate, constructs a service command, and asks
    # the inert substitute to submit/execute the V3 multi-unit fixture.
    completed = subprocess.run(['bash', str(launcher), '--disposable', str(runtime_path)],
                               capture_output=True, text=True, env=env, timeout=180)
    require(completed.returncode == 0, 'Disposable standalone launch failed: ' + completed.stderr[-2000:])
    submitted = json.loads((root / 'submission.json').read_text())
    require(any(x.endswith('/.venv/bin/python') for x in submitted), 'No service command submitted')
    require('tools.final_grid_v3_routes_v1.cli' in submitted and 'run' in submitted and '--disposable' in submitted,
            'Wrong inert service command')
    epoch = Path(runtime['epoch_root'])
    recon = read(epoch / 'final_reconciliation.json')
    require(recon['status'] == 'PASS' and recon['counts'] == {'VERIFIED_SUCCESS': 4}, 'Launcher did not reconcile all inert units')

    # The actual launch path's subsequent CLI gate rejects resource exhaustion
    # before service submission.  A separate fresh fixture avoids consumed IDs.
    unsafe_base_path = build(root / 'unsafe')
    unsafe_base = read(unsafe_base_path)
    unsafe_runtime_path = binding.bind(unsafe_base_path, unsafe_base['host_qualification'], Path(unsafe_base['runtime_bindings_root']) / 'one')
    with altered(unsafe_base['fixture_host_snapshot'], lambda x: x.__setitem__('available_memory_bytes', 0)):
        failed = subprocess.run(['bash', str(launcher), '--disposable', str(unsafe_runtime_path)],
                                capture_output=True, text=True, env=env, timeout=60)
        require(failed.returncode != 0 and not (root / 'unsafe' / 'submission.json').exists(),
                'Unsafe host reached service submission')
        negatives['unsafe-live-resources'] = dict(status='REJECTED', error=failed.stderr[-1000:])

    require(all(v['status'] == 'REJECTED' for v in negatives.values()), 'Negative route coverage incomplete')
    with tarfile.open(args.archive, 'x:gz') as archive:
        archive.add(root, arcname='launcher-disposable', recursive=True)
    report = dict(status='PASS', scope='DISPOSABLE_STANDALONE_LAUNCHER_THROUGH_INERT_SERVICE_SUBMISSION',
                  tested_launcher=str(launcher), tested_launcher_sha256=sha(launcher),
                  route_check_sha256=sha(Path(__file__).with_name('route_check.py')),
                  consent_context='PASS', runtime_projection_context='PASS', negative_cases=negatives,
                  service_submission='PASS', submitted_command=submitted,
                  reconciliation=recon, successful_inert_units=4, production_identities_consumed=0,
                  scientific_worker_called=False, learner_fits=0,
                  archive=dict(path=str(Path(args.archive).resolve()), sha256=sha(args.archive)))
    create(args.receipt, report)
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
