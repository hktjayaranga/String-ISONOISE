"""Same supervisor/cgroup policy in production; inert /tmp-only test transport."""
from tools.final_grid_v2.supervision import run
from tools.final_grid_v2.resources import CgroupStudy, host_snapshot
from .domain import disposable
from tools.final_grid_v2.common import read

class DisposableStudy:
    def snapshot(self): return {'scope':'INERT_PROCESS_GROUP_TEST_NOT_CGROUP_QUALIFICATION'}
    def unit(self,name): return None

def make_study(c,controls):
    return DisposableStudy() if disposable(c) else CgroupStudy(controls)

def snapshot(c):
    return read(c['fixture_host_snapshot']) if disposable(c) else host_snapshot(c['output'])

def supervise(c,command,log,timeout,**kwargs):
    if disposable(c):
        # Exact same Popen/start gate/wait4/process-group cleanup code; no claim
        # that this tests kernel cgroup or systemd behaviour.
        return run(command,log,2,fixture=True,handshake=kwargs.get('handshake'))
    return run(command,log,timeout,**kwargs)
