"""Delegated cgroup-v2 ownership, strict host guards and qualification binding."""
import os
import re
import time
from pathlib import Path
from .common import SafetyError, identity, read, sha, require

CGROOT = Path('/sys/fs/cgroup')

def counters(path):
    return {k: int(v) for k, v in (line.split() for line in Path(path).read_text().splitlines())}

def own_cgroup():
    line = next(v for v in Path('/proc/self/cgroup').read_text().splitlines() if v.startswith('0::'))
    return CGROOT / line[3:].lstrip('/')

def host_snapshot(path):
    mem = {r.split(':')[0]: int(r.split()[1])*1024 for r in Path('/proc/meminfo').read_text().splitlines()
           if r.startswith(('MemAvailable:', 'MemTotal:'))}
    vm = counters('/proc/vmstat')
    st = os.statvfs(path)
    return dict(boot_id=identity()['boot_id'], available_memory_bytes=mem['MemAvailable'],
                total_memory_bytes=mem['MemTotal'], global_oom_kill=vm['oom_kill'],
                free_disk_bytes=st.f_bavail*st.f_frsize, free_inodes=st.f_favail)

def check_health(snapshot, controls, initial=False):
    minimum = controls['start_available_memory_bytes'] if initial else controls['run_available_memory_bytes']
    if snapshot['available_memory_bytes'] < minimum or snapshot['free_disk_bytes'] < controls['min_free_disk_bytes'] or snapshot['free_inodes'] < controls['min_free_inodes']:
        raise SafetyError('Unsafe host memory/disk/inode reserve')

def compare_health(before, after, local_kills):
    if before['boot_id'] != after['boot_id']:
        raise SafetyError('Host boot changed')
    delta = after['global_oom_kill'] - before['global_oom_kill']
    if delta < 0 or delta > local_kills:
        raise SafetyError('Global/unattributed OOM activity')

class CgroupUnit:
    def __init__(self, root):
        self.root = Path(root)
        require(self.root.resolve().is_relative_to(CGROOT.resolve()), 'Not a kernel cgroup')
    def join(self):
        # Child preexec: no imports, locks or user code after fork.
        fd = os.open(self.root/'cgroup.procs', os.O_WRONLY)
        try:
            os.write(fd, str(os.getpid()).encode())
        finally:
            os.close(fd)
    def snapshot(self):
        result = dict(path=str(self.root), events=counters(self.root/'memory.events.local'),
                      cgroup_events=counters(self.root/'cgroup.events'))
        for f in ['memory.max', 'memory.current', 'memory.peak', 'memory.swap.current',
                  'pids.max', 'pids.current', 'memory.oom.group']:
            result[f] = (self.root/f).read_text().strip()
        return result
    def kill_and_wait(self, seconds):
        (self.root/'cgroup.kill').write_text('1')
        end = time.monotonic()+seconds
        while counters(self.root/'cgroup.events')['populated']:
            if time.monotonic() >= end:
                return False
            time.sleep(.02)
        return True

class CgroupStudy:
    def __init__(self, controls, *, qualification=False):
        root = own_cgroup()
        service = os.environ.get('FINAL_GRID_SERVICE', '')
        require(service.startswith('string-isonoise-grid-') and service.endswith('.service')
                and root.name == service, 'Run only in an owned delegated user service')
        require(os.access(root/'cgroup.subtree_control', os.W_OK), 'Cgroup delegation unavailable')
        require((root/'memory.max').read_text().strip() == str(controls['study_memory_bytes']), 'Wrong parent memory limit')
        require((root/'pids.max').read_text().strip() == str(controls['study_pids']), 'Wrong parent PID limit')
        require((root/'memory.high').read_text().strip() == 'max', 'Unexpected memory throttling')
        ancestor = root.parent
        while ancestor.is_relative_to(CGROOT) and ancestor != CGROOT:
            limit = (ancestor/'memory.max').read_text().strip()
            require(limit=='max' or int(limit)>=controls['study_memory_bytes'], 'Ancestor memory cap stricter than approved')
            ancestor = ancestor.parent
        self.root = root
        self.controls = controls
        self.qualification = qualification
        controller = root/'controller'
        controller.mkdir(exist_ok=False)
        (controller/'cgroup.procs').write_text(str(os.getpid()))
        available = set((root/'cgroup.controllers').read_text().split())
        require({'memory', 'pids'} <= available, 'Missing delegated controllers')
        (root/'cgroup.subtree_control').write_text('+memory +pids')
        (controller/'memory.max').write_text(str(controls['controller_memory_bytes']))
        (controller/'pids.max').write_text(str(controls['controller_pids']))
        self.controller = controller
    def unit(self, name, *, fixture_memory=None):
        require(re.fullmatch(r'[A-Za-z0-9_-]{1,100}', name) is not None, 'Invalid cgroup name')
        require(fixture_memory is None or self.qualification, 'Resource override forbidden')
        folder = self.root/name
        folder.mkdir(exist_ok=False)
        (folder/'memory.max').write_text(str(fixture_memory or self.controls['unit_memory_bytes']))
        (folder/'memory.oom.group').write_text('1')
        (folder/'pids.max').write_text(str(self.controls['unit_pids']))
        return CgroupUnit(folder)
    def snapshot(self):
        return dict(root=str(self.root), parent_events=counters(self.root/'memory.events.local'),
                    controller_events=counters(self.controller/'memory.events.local'),
                    parent_memory_max=(self.root/'memory.max').read_text().strip(),
                    controller_memory_max=(self.controller/'memory.max').read_text().strip())

def validate_qualification(campaign, controls):
    q = read(campaign['host_qualification'])
    require(q['status'] == 'PASS' and q['scope'] == 'DISPOSABLE_HOST_QUALIFICATION', 'Host qualification pending/failed')
    require(q['boot_id'] == identity()['boot_id'], 'Qualification from another boot')
    require(q['implementation_sha256'] == sha(campaign['implementation']), 'Qualification implementation changed')
    require(q['controls_sha256'] == sha(campaign['execution_controls']), 'Qualification controls changed')
    require(q['environment_sha256'] == campaign['environment_sha256'], 'Qualification environment changed')
    mandatory = {'normal','timeout','local_oom','nested_setsid_cleanup','systemd_main_death_cleanup','service_policy','detached_service_completion'}
    require(mandatory <= {v['test'] for v in q['tests']} and all(v['passed'] for v in q['tests']), 'Qualification test missing/failing')
    for test in q['tests']:
        require(sha(test['receipt_path']) == test['receipt_sha256'], 'Qualification raw receipt changed')
    require(controls['containment'] == 'DELEGATED_CGROUP_V2', 'No containment fallback')

def host_idle():
    """One host snapshot. Never kill or infer liveness from journal silence."""
    require(Path('/proc/1/comm').read_text().strip() == 'systemd', 'Host PID namespace unavailable')
    found = []
    for path in Path('/proc').iterdir():
        if not path.name.isdigit() or int(path.name) == os.getpid():
            continue
        try:
            if path.stat().st_uid != os.getuid():
                continue
            argv = [v.decode(errors='replace') for v in (path/'cmdline').read_bytes().split(b'\0') if v]
            if not argv or 'python' not in Path(argv[0]).name:
                continue
            modules = ['tools.final_grid_v1.worker_guard', 'tools.final_grid_v1.cli', 'tools.final_95.worker', 'tools.final_95.controller', 'tools.expanded_v11.execution_worker',
                       'tools.final_grid_v2.worker_guard', 'tools.final_grid_v2.cli']
            if any(v in modules or Path(v).name in {'continuation_controller.py', 'remaining_controller.py'} for v in argv[1:]):
                found.append(dict(pid=int(path.name), argv=argv))
        except (FileNotFoundError, ProcessLookupError):
            continue
    require(not found, 'Existing experiment process: '+str(found))
    return dict(status='PASS', boot_id=identity()['boot_id'], matching_processes=found)
