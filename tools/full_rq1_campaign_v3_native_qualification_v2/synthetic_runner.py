"""One separately authorized synthetic invocation inside a dedicated systemd unit.

Never run during implementation preparation. Does not create cgroups or services.
"""
import argparse
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import sys
import time
from tools.full_rq1_campaign_v3_native_qualification_v1.core import (checked_ref, load, new_json, read_ref, require, sha, unlinked)
from tools.full_rq1_campaign_v3_native_qualification_v1.evidence import inventory


def authorize(path):
    auth = load(path)
    manifest_path = checked_ref(auth['manifest'])
    m = load(manifest_path)
    require(auth.get('status') == 'APPROVED_SYNTHETIC_VERIFICATION_ONLY' and
            auth.get('researcher_name') and auth.get('review_date') and
            auth.get('host_setup_authorized') is True and
            auth.get('confirmation') == m['required_confirmation'], 'Separate synthetic approval pending')
    require(m['kind'] == 'SYNTHETIC_TESTS_ONLY' and len(m['case_names']) == 4 and
            len(set(m['case_names'])) == 4, 'Exact four-regression scope required')
    for ref in m['files']:
        checked_ref(ref)
    policy = read_ref(m['resource_policy'])
    require(m['python_path'] == sys.executable and sha(sys.executable) == m['python_sha256'],
            'Interpreter changed')
    require(str(Path(sys.executable).resolve()) == m['python_resolved_path'],
            'Interpreter link target changed')
    root = Path(m['repository_root'])
    test_file = checked_ref(m['test_file'])
    require(test_file == root/'tests/unit/test_full_rq1_native_qualification_v2.py', 'Test module changed')
    output = unlinked(m['output_root'])
    require(not output.exists() and output.parent.is_dir() and
            output == root/'data/native-qualification-synthetic-evidence/attempt-v2-001',
            'Create-only synthetic evidence path unavailable')
    expected = [m['python_path'], '-B', '-m', 'pytest', '--noconftest', '-o', 'addopts=',
                '-p', 'no:cacheprovider', str(test_file), '-q', '--basetemp='+str(output/'pytest-temp'),
                '--junitxml='+str(output/'junit.xml')]
    require(m['command'] == expected, 'Authorized command changed')
    return m, policy, output


def host_readback(m, policy):
    require(os.getuid() == m['uid'] and os.getuid() != 0, 'Designated non-root UID required')
    props = ('ControlGroup', 'User', 'MemoryMax', 'MemorySwapMax', 'TasksMax',
             'KillMode', 'SendSIGKILL', 'ProtectControlGroups', 'NoNewPrivileges')
    values = subprocess.check_output(['systemctl', 'show', m['service_unit'],
              *['--property='+p for p in props]], text=True, timeout=5)
    values = dict(line.split('=', 1) for line in values.splitlines() if '=' in line)
    group = values['ControlGroup']
    require(group == '/system.slice/'+m['service_unit'], 'Dedicated service identity mismatch')
    require(values['User'] in {str(m['uid']), m['user']} and
            values['KillMode'] == 'control-group' and values['SendSIGKILL'] == 'yes' and
            values['ProtectControlGroups'] == 'yes' and values['NoNewPrivileges'] == 'yes',
            'Service isolation/cleanup properties missing')
    require(Path('/proc/self/cgroup').read_text().strip() == '0::'+group, 'Not in dedicated service')
    cg = Path('/sys/fs/cgroup'+group)
    for filename, key, prop in [('memory.max', 'aggregate_memory_bytes', 'MemoryMax'),
                              ('memory.swap.max', 'aggregate_swap_bytes', 'MemorySwapMax'),
                              ('pids.max', 'maximum_processes', 'TasksMax')]:
        require((cg/filename).read_text().strip() == str(policy[key]) and
                values[prop] == str(policy[key]), 'Live resource readback mismatch: '+filename)
    for limit, expected in [(resource.RLIMIT_AS, (policy['address_space_bytes'],)*2),
                            (resource.RLIMIT_CPU, (policy['cpu_soft_seconds'], policy['cpu_hard_seconds'])),
                            (resource.RLIMIT_FSIZE, (policy['file_cap_bytes'],)*2)]:
        require(resource.getrlimit(limit) == expected, 'Process resource limit mismatch')
    require((cg/'cgroup.procs').read_text().split() == [str(os.getpid())],
            'Dedicated service contains unrelated/controller children before invocation')
    return {'service_properties': values, 'controller_pid': os.getpid(), 'control_group': group,
            'cgroup_events_before': (cg/'cgroup.events').read_text()}


def run(authorization_path):
    m, policy, output = authorize(authorization_path)
    require(policy['wall_seconds'] == 900 and policy['concurrency'] == 1, 'Unexpected synthetic policy')
    require(os.statvfs(output.parent).f_bavail * os.statvfs(output.parent).f_frsize >=
            policy['minimum_free_disk_bytes'], 'Insufficient free disk')
    readback = host_readback(m, policy)  # no output creation if prerequisites fail
    output.mkdir(exist_ok=False)
    new_json(output/'authorization_binding.json', {'path': str(Path(authorization_path).resolve()),
                                                 'sha256': sha(authorization_path)})
    new_json(output/'host_readback.json', readback)
    tmp = output/'tmp'; tmp.mkdir()
    env = dict(PATH='/usr/bin:/bin', HOME=str(tmp), LANG='C.UTF-8',
               PYTEST_DISABLE_PLUGIN_AUTOLOAD='1', PYTHONDONTWRITEBYTECODE='1',
               PYTHONHASHSEED='0', TMPDIR=str(tmp), PYTEST_ADDOPTS='')
    started = time.monotonic()
    child = None
    streams = {}
    status, reason = 'FAILED', None
    try:
        child = subprocess.Popen(m['command'], cwd=m['repository_root'], env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        sel = selectors.DefaultSelector()
        for pipe, name in ((child.stdout, 'stdout.bin'), (child.stderr, 'stderr.bin')):
            streams[pipe.fileno()] = (output/name).open('xb')
            sel.register(pipe, selectors.EVENT_READ)
        counts = {key: 0 for key in streams}
        while sel.get_map():
            if time.monotonic() - started > policy['wall_seconds'] - 5:
                raise TimeoutError('Synthetic invocation wall deadline')
            for key, _ in sel.select(.1):
                data = os.read(key.fd, 65536)
                if not data:
                    sel.unregister(key.fileobj)
                    continue
                counts[key.fd] += len(data)
                require(counts[key.fd] <= policy['stream_cap_bytes'], 'Captured stream cap exceeded')
                streams[key.fd].write(data)
        code = child.wait(timeout=2)
        status = 'TEST_PROCESS_EXITED_ZERO_REQUIRES_INDEPENDENT_REVIEW' if code == 0 else 'FAILED_TESTS'
    except BaseException as error:
        reason = type(error).__name__+': '+str(error)
        code = None
    finally:
        if child is not None:
            # Only our own newly created process group; systemd cleans any remaining descendants.
            members = (Path('/sys/fs/cgroup'+readback['control_group'])/'cgroup.procs').read_text().split()
            for pid in members:
                try:
                    if int(pid) != os.getpid() and os.getpgid(int(pid)) == child.pid:
                        os.killpg(child.pid, signal.SIGKILL)
                        break
                except ProcessLookupError:
                    continue
            try:
                child.wait(timeout=policy['cleanup_grace_seconds'])
            except subprocess.TimeoutExpired:
                status, reason = 'FAILED_CONTAINMENT', 'Owned child did not reap within cleanup grace'
        for stream in streams.values():
            stream.close()
        group = Path('/sys/fs/cgroup'+readback['control_group'])
        remaining = (group/'cgroup.procs').read_text().split()
        cleanup = remaining == [str(os.getpid())]
        if not cleanup:
            status, reason = 'FAILED_CONTAINMENT', 'Processes remain; systemd must clean private unit'
        total = sum(p.stat().st_size for p in output.rglob('*') if p.is_file())
        if total > policy['evidence_cap_bytes']:
            status, reason = 'FAILED_EVIDENCE_CAP', 'Evidence size ceiling exceeded'
        new_json(output/'terminal.json', {'status': status, 'reason': reason, 'exit_code': code,
                 'elapsed_seconds': time.monotonic()-started, 'remaining_cgroup_pids': remaining,
                 'cleanup_verified_before_service_exit': cleanup, 'command': m['command']})
        new_json(output/'file_inventory.json', inventory(output))
    return 0 if status == 'TEST_PROCESS_EXITED_ZERO_REQUIRES_INDEPENDENT_REVIEW' else 2


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorization', required=True)
    args = parser.parse_args(argv)
    try:
        return run(args.authorization)
    except Exception as error:
        print(json.dumps({'status': 'FAIL_CLOSED', 'reason': str(error)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
