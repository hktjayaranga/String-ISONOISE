"""Terminal-only operator workflow: two approved, separate services; no automatic retry."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

def load(path):
    return json.loads(Path(path).read_text())

def bound(ref):
    path = Path(ref['path'])
    if hashlib.sha256(path.read_bytes()).hexdigest() != ref['sha256']:
        raise RuntimeError('Binding changed: '+str(path))
    return load(path)

def main():
    if Path.cwd() != ROOT or not sys.stdin.isatty():
        raise RuntimeError('Run from repository root in an interactive Ubuntu terminal')
    regression = load(HERE/'REGRESSION_COMMANDS_PENDING.json')
    static = load(HERE/'STATIC_COMMANDS_PENDING.json')
    phases = [
        ('regression', HERE/'REGRESSION_AUTHORIZATION_PENDING.json',
         shlex.split(regression['launch']), shlex.split(regression['independent_verification'])),
        ('static', HERE/'STATIC_AUTHORIZATION_PENDING.json',
         static['launch_argv'], [str(ROOT/'.venv/bin/python'), '-B',
         str(ROOT/'assessments/full-rq1-native-qualification-verification-v1-20261117/run_read_only_static_review.py'),
         '--authorization', str(HERE/'STATIC_AUTHORIZATION_PENDING.json'), '--verify'])]
    # Check both permissions and all immutable inputs before either phase.
    for name, auth_path, launch, verifier in phases:
        a = load(auth_path); m = bound(a['manifest'])
        status = 'APPROVED_SYNTHETIC_VERIFICATION_ONLY' if name == 'regression' else 'APPROVED_READ_ONLY_STATIC_ONLY'
        expected = m['required_confirmation'] if name == 'regression' else a['proposed_confirmation']
        if not (a['status'] == status and a['confirmation'] == expected and
                a['researcher_name'] and a['review_date'] and a['host_setup_authorized'] is True):
            raise RuntimeError('Separate approval invalid: '+name)
        for ref in m['files']:
            bound_file = Path(ref['path'])
            if hashlib.sha256(bound_file.read_bytes()).hexdigest() != ref['sha256']:
                raise RuntimeError('Dependency changed: '+str(bound_file))
        bound(m['resource_policy'])
        if name == 'static':
            receipt = bound(a['synthetic_verification_receipt'])
            if not (receipt['passed'] == 20 and receipt['failed'] == receipt['errored'] == receipt['skipped'] == 0):
                raise RuntimeError('Original20 verification prerequisite invalid')
            context = bound(a['session_binding'])
            unit = context['service_unit']
        else:
            unit = m['service_unit']
        output = Path(m['output_root'])
        parent = output.parent
        if output.exists() or output.is_symlink():
            raise RuntimeError('Attempt already exists; no retry: '+str(output))
        if not parent.is_dir() or parent.is_symlink() or parent.stat().st_uid != os.getuid() or parent.stat().st_mode & 0o077:
            raise RuntimeError('Owner-only evidence parent required: '+str(parent))
        state = subprocess.check_output(['systemctl','show','--property=LoadState','--value',unit], text=True).strip()
        if state != 'not-found':
            raise RuntimeError('Service already exists; do not stop/reuse it: '+unit)
    logs = HERE/'authorized-session-evidence/manual-host-workflow-001'
    logs.mkdir(mode=0o700, exist_ok=False)
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
    for name, auth_path, launch, verifier in phases:
        print('AUTHORIZED_PHASE: '+name, flush=True)
        # Inherit the terminal so sudo can prompt there. Never receive passwords in files.
        executed = subprocess.run(launch, cwd=ROOT, env=env, check=False)
        (logs/(name+'-launch.json')).write_text(json.dumps({'command':launch,'exit_code':executed.returncode})+'\n')
        if executed.returncode != 0:
            raise RuntimeError('Phase launch/execution failed; evidence retained, no retry: '+name)
        checked = subprocess.run(verifier, cwd=ROOT, env=env, text=True, capture_output=True, check=False)
        (logs/(name+'-verification.json')).write_text(json.dumps({'command':verifier,'exit_code':checked.returncode,'stdout':checked.stdout,'stderr':checked.stderr},indent=2)+'\n')
        print(checked.stdout, end='', flush=True)
        if checked.returncode != 0:
            raise RuntimeError('Independent verification failed; no next phase or retry: '+name)
    print('BOTH_AUTHORIZED_PHASES_EXECUTED_AND_INDEPENDENTLY_VERIFIED')

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('FAIL_CLOSED: '+str(exc), file=sys.stderr)
        raise SystemExit(2)
