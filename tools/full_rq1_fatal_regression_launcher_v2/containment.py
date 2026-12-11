"""Occupied-child containment proof, distinct from supervisor empty-leaf checks."""
import os
import resource
import subprocess
from pathlib import Path
from tools.full_rq1_campaign_v3.common import require

FIELDS = 'ControlGroup,Delegate,DelegateSubgroup,User,Group,MainPID,KillMode,SendSIGKILL,TimeoutStopUSec,RuntimeMaxUSec,NoNewPrivileges'


def process_identity(pid):
    # comm may contain spaces or parentheses; fields following final ')' start at field 3.
    fields = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
    return {'pid': pid, 'ppid': int(fields[1]), 'start_time': int(fields[19])}


def validate(s, binding, policy, interpreter):
    """Pure snapshot checks, also exercised by separately authorized fixtures."""
    require(s['identity_before'] == s['identity_after'] and s['identity_before']['pid'] == s['pid'] and
            s['pid'] > 0 and s['identity_before']['start_time'] > 0, 'Child PID identity contradictory')
    require(s['uid'] == s['gid'] == binding['service_uid'] == 1000, 'Child UID/GID mismatch')
    expected_group = binding['control_group']+'/fixture/worker'
    require(s['membership_before'] == s['membership_after'] == ['0::'+expected_group], 'Child cgroup membership mismatch')
    require(s['mounts'] == [{'root': '/', 'target': '/sys/fs/cgroup', 'rw': True}] and
            s['cgroup_namespace'] == s['controller_cgroup_namespace'], 'Ambiguous cgroup mount/namespace')
    ident = s['systemd']
    require(ident['ControlGroup'] == binding['control_group'] and ident['Delegate'] == 'yes' and
            ident['DelegateSubgroup'] == 'controller' and ident['User'] == ident['Group'] == 'thilina-jayaranga' and
            ident['KillMode'] == 'control-group' and ident['SendSIGKILL'] == 'yes' and
            ident['NoNewPrivileges'] == 'yes' and ident['RuntimeMaxUSec'] == '5min' and
            ident['TimeoutStopUSec'] == '2s', 'Child service identity/safety mismatch')
    main = int(ident['MainPID'])
    require(main > 0 and s['identity_before']['ppid'] == main and s['controller_identity']['pid'] == main and
            s['controller_membership'] == ['0::'+binding['control_group']+'/controller'], 'Controller identity mismatch')
    require(s['interpreter'] == str(Path(interpreter).resolve()) and s['argv_scope'] is True and
            s['environment_ok'] is True and s['no_new_privileges'] == '1', 'Child interpreter/environment/command mismatch')
    require(s['delegate_xattr'] == '1' and set(s['service_dirs']) == {'controller', 'fixture'} and
            set(s['fixture_dirs']) == {'worker', 'call', 'evaluation'}, 'Private service layout mismatch')
    required = {'cpu', 'memory', 'pids'}
    for key in ('service_controllers', 'service_enabled', 'fixture_controllers', 'fixture_enabled'):
        require(required.issubset(s[key]), 'Delegation missing')
    require(s['service_procs'] == [] and s['controller_procs'] == [main] and
            s['worker_procs_before'] == s['worker_procs_after'] == [s['pid']], 'Unexpected private process membership')
    require(s['other_leaf_procs'] == {'call': [], 'evaluation': []} and s['fixture_procs'] == [], 'Unisolated fixture')
    expected_limits = {'memory.max': policy['aggregate_fixture_memory_bytes'],
                       'memory.swap.max': policy['aggregate_fixture_swap_bytes'],
                       'pids.max': policy['aggregate_fixture_max_pids']}
    require(set(s['groups']) == {'service', 'controller', 'fixture', 'worker', 'call', 'evaluation'}, 'Missing private groups')
    for name, g in s['groups'].items():
        require(g['uid'] == 1000 and g['safe_path'] and g['kill_available'], 'Unsafe cgroup ownership/path/cleanup')
        if name in ('fixture', 'worker', 'call', 'evaluation'):
            require(g['mode'] == 0o700 and g['limits'] == expected_limits, 'Private limits/mode mismatch')
        if name in ('worker', 'call', 'evaluation'):
            require(g['directories'] == [], 'Unexpected nested leaf')
    require(s['rlimits'] == {'AS': [policy['per_process_address_space_bytes']]*2,
                            'CPU': [120, 121], 'FSIZE': [min(policy['file_cap_bytes'], policy['output_cap_bytes'])]*2},
            'Effective process limits mismatch')
    return s


def capture(binding, policy, interpreter, command_ok):
    pid = os.getpid(); before = process_identity(pid)
    membership = Path('/proc/self/cgroup').read_text().splitlines()
    result = subprocess.run(['/usr/bin/systemctl', 'show', binding['service_unit'], '--property='+FIELDS, '--no-pager'],
                            capture_output=True, text=True, timeout=5)
    require(result.returncode == 0, 'Cannot read child service identity')
    rows = result.stdout.splitlines(); require(len(rows) == len(FIELDS.split(',')) and all('=' in x for x in rows), 'Incomplete service identity')
    ident = dict(x.split('=', 1) for x in rows); require(len(ident) == len(rows), 'Duplicate service properties')
    main = int(ident['MainPID']); mounts = []
    for row in Path('/proc/self/mountinfo').read_text().splitlines():
        left, right = row.split(' - ', 1); f = left.split(); kind = right.split()[0]
        if kind == 'cgroup2': mounts.append({'root': f[3], 'target': f[4], 'rw': 'rw' in f[5].split(',')})
    service = Path(binding['service_cgroup']); fixture = Path(binding['fixture_cgroup'])
    paths = {'service': service, 'controller': Path(binding['controller_cgroup']), 'fixture': fixture,
             **{k: Path(v) for k,v in binding['leaf_cgroups'].items()}}
    groups = {}
    for name, path in paths.items():
        safe = path.is_dir() and path.resolve() == path and not any(x.is_symlink() for x in [path, *path.parents])
        groups[name] = {'uid': path.stat().st_uid, 'mode': path.stat().st_mode & 0o777, 'safe_path': safe,
            'kill_available': (path/'cgroup.kill').is_file(), 'directories': sorted(x.name for x in path.iterdir() if x.is_dir()),
            'limits': {k: int((path/k).read_text()) for k in ('memory.max','memory.swap.max','pids.max')} if name not in ('service','controller') else {}}
    def procs(path): return [int(x) for x in (path/'cgroup.procs').read_text().split()]
    s = {'pid': pid, 'uid': os.getuid(), 'gid': os.getgid(), 'identity_before': before,
        'membership_before': membership, 'mounts': mounts, 'systemd': ident,
        'cgroup_namespace': os.readlink('/proc/self/ns/cgroup'), 'controller_cgroup_namespace': os.readlink(f'/proc/{main}/ns/cgroup'),
        'controller_identity': process_identity(main), 'controller_membership': Path(f'/proc/{main}/cgroup').read_text().splitlines(),
        'interpreter': os.readlink('/proc/self/exe'), 'argv_scope': command_ok,
        'no_new_privileges': dict(line.split(':',1) for line in Path('/proc/self/status').read_text().splitlines() if ':' in line)['NoNewPrivs'].strip(),
        'environment_ok': all(os.environ.get(k) == v for k,v in dict(policy['thread_environment'], PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1', LC_ALL='C').items()),
        'delegate_xattr': os.getxattr(service, 'user.delegate').decode(), 'groups': groups,
        'service_dirs': groups['service']['directories'], 'fixture_dirs': groups['fixture']['directories'],
        'service_procs': procs(service), 'controller_procs': procs(paths['controller']), 'fixture_procs': procs(fixture),
        'worker_procs_before': procs(paths['worker']), 'other_leaf_procs': {k: procs(paths[k]) for k in ('call','evaluation')},
        'rlimits': {k: list(resource.getrlimit(v)) for k,v in {'AS': resource.RLIMIT_AS, 'CPU': resource.RLIMIT_CPU, 'FSIZE': resource.RLIMIT_FSIZE}.items()}}
    s.update({key: (path/field).read_text().split() for key,path,field in (
        ('service_controllers',service,'cgroup.controllers'),('service_enabled',service,'cgroup.subtree_control'),
        ('fixture_controllers',fixture,'cgroup.controllers'),('fixture_enabled',fixture,'cgroup.subtree_control'))})
    s.update(identity_after=process_identity(pid), membership_after=Path('/proc/self/cgroup').read_text().splitlines(), worker_procs_after=procs(paths['worker']))
    return validate(s, binding, policy, interpreter)
