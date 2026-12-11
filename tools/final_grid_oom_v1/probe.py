"""Restrict only a fresh disposable OOM cgroup. Never used in production."""
from tools.final_grid_v2.common import require
from tools.final_grid_v2.resources import CgroupUnit,counters,compare_health

class ProbeGroup(CgroupUnit):
    def snapshot(self):
        result=super().snapshot()
        result['memory.swap.max']=(self.root/'memory.swap.max').read_text().strip()
        result['parent_swap_max']=(self.root.parent/'memory.swap.max').read_text().strip()
        return result

def restrict_probe(group,study):
    root=group.root
    require(study.qualification and root.parent==study.root and root.name=='probe-local_oom', 'Only disposable local OOM probe may restrict swap')
    require((root/'memory.max').read_text().strip()==str(64*1024**2), 'Wrong disposable RAM cap')
    require(not (root/'cgroup.procs').read_text().strip() and counters(root/'cgroup.events')['populated']==0, 'Probe already populated')
    parent_before=(root.parent/'memory.swap.max').read_text().strip()
    (root/'memory.swap.max').write_text('0')
    require((root/'memory.swap.max').read_text().strip()=='0', 'No effective probe swap restriction')
    require((root.parent/'memory.swap.max').read_text().strip()==parent_before, 'Parent swap policy changed')
    return ProbeGroup(root)

def prove_oom(result):
    reasons=[]
    def check(ok,message):
        if not ok:reasons.append(message)
    before=result['resource_before'];after=result['resource_after']
    check(before['memory.swap.max']==after['memory.swap.max']=='0','swap cap must be zero before and after')
    check(before['parent_swap_max']==after['parent_swap_max'],'parent swap policy changed')
    check(before['memory.max']==after['memory.max']==str(64*1024**2),'wrong probe RAM cap')
    check(result['status']=='PROCESS_FAILED' and result['returncode']==-9,'expected unsuccessful OOM SIGKILL')
    check(result['cleanup_confirmed'] and result['reap_confirmed'] and after['cgroup_events']['populated']==0,'cleanup/reaping incomplete')
    kills=after['events']['oom_kill']-before['events']['oom_kill']
    check(kills>0 and after['events']['oom']>before['events']['oom'],'missing genuine OOM/OOM-kill events')
    check(int(before['memory.swap.current'])==int(after['memory.swap.current'])==0,'probe swapped')
    try:compare_health(result['host_before'],result['host_after'],kills)
    except Exception as exc:reasons.append('host OOM/boot safety: '+str(exc))
    # Linux host oom_kill includes cgroup-local kills: require no unattributed
    # increase, rather than incorrectly requiring a zero host counter delta.
    return dict(passed=not reasons,reasons=reasons,local_oom_kill_delta=kills,
                host_oom_kill_delta=result['host_after']['global_oom_kill']-result['host_before']['global_oom_kill'],
                meaning='NO_UNATTRIBUTED_HOST_OOM; host counter includes local kills')
