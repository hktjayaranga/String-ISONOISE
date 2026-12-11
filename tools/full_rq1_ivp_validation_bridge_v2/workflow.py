"""Administrator-reviewed Ubuntu launcher; individually approved phases only.

Never invoked during preparation. Never starts a service whose phase approval
fails. An existing attempt is verified, never executed again. No automatic retry.
"""
import argparse
import json
import subprocess
from pathlib import Path
from tools.full_rq1_campaign_v3.common import ROOT, load, new_json, require, sha
from .gate import paths, inspect, authorize


def command(m, p):
    args = ['sudo', '/usr/bin/systemd-run', '--unit=' + m['host_binding']['service_unit'],
            '--wait', '--collect', '--pipe', '--uid=thilina-jayaranga', '--gid=thilina-jayaranga',
            '--property=Delegate=cpu memory pids', '--property=DelegateSubgroup=controller',
            '--property=KillMode=control-group', '--property=SendSIGKILL=yes',
            '--property=TimeoutStopSec=2s', '--property=RuntimeMaxSec=' + str(p['service_seconds_per_job']) + 's',
            '--property=NoNewPrivileges=yes', '--working-directory=' + str(ROOT)]
    for key, value in dict(p['thread_environment'], PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1', LC_ALL='C').items():
        args.append('--setenv=' + key + '=' + value)
    return args + [m['python_path'], '-B', '-m', 'tools.full_rq1_ivp_validation_bridge_v2.cli',
                   'session', '--kind', m['kind']]


def phase(kind):
    m, p = inspect(kind)
    receipt = Path(m['launch_receipt_path'])
    if Path(m['output_root']).exists() or receipt.exists():
        require(receipt.exists() and load(receipt)['exit_code'] == 0, 'Prior attempt failed/interrupted; no retry')
    else:
        authorize(kind)
        # Missing unit is required; never stop/reset/reuse any existing unit.
        state = subprocess.run(['/usr/bin/systemctl', 'show', m['host_binding']['service_unit'],
                                '--property=LoadState', '--value'], capture_output=True, text=True, timeout=10)
        require(state.stdout.strip() == 'not-found', 'Dedicated service already exists or availability unknown')
        require(not receipt.is_symlink(), 'Linked launch receipt')
        receipt.parent.mkdir(parents=True, exist_ok=True)
        # Reserve the one launch durably before invoking sudo; interruption cannot cause an implicit retry.
        reservation = receipt.with_suffix('.reserved.json')
        new_json(reservation, {'kind': kind, 'manifest_sha256': sha(paths(kind)[0]), 'automatic_retry': False})
        argv = command(m, p)
        result = subprocess.run(argv, cwd=ROOT)  # interactive sudo belongs to the Ubuntu terminal
        new_json(receipt, {'kind': kind, 'manifest_sha256': sha(paths(kind)[0]),
                           'command': argv, 'exit_code': result.returncode})
        require(result.returncode == 0, 'Service failed; preserve evidence, no retry')
    result = subprocess.run([m['python_path'], '-B', '-m', 'tools.full_rq1_ivp_validation_bridge_v2.cli',
                             'verify', '--kind', kind], cwd=ROOT)
    require(result.returncode == 0, 'Independent verification failed; stop subsequent phases')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through', choices=('SYNTHETIC', 'COLLECTION'), required=True)
    a = parser.parse_args(argv)
    try:
        phase('SYNTHETIC')
        if a.through == 'COLLECTION': phase('COLLECTION')
        print(json.dumps({'status': 'AUTHORIZED_PHASES_FINISHED_AND_INDEPENDENTLY_VERIFIED',
                          'through': a.through})); return 0
    except Exception as exc:
        print(json.dumps({'status': 'STOPPED_NO_RETRY', 'reason': str(exc)})); return 2


if __name__ == '__main__': raise SystemExit(main())
