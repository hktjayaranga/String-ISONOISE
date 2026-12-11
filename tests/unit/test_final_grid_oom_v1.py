"""Inert cgroup filesystem tests; no OOM allocation, learner or experiment."""
import copy
from pathlib import Path
import pytest
from tools.final_grid_oom_v1.probe import restrict_probe,prove_oom
from tools.final_grid_v2.common import IntegrityError
from tools.final_grid_v2 import resources

@pytest.fixture
def group(tmp_path,monkeypatch):
    monkeypatch.setattr(resources,'CGROOT',tmp_path)
    root=tmp_path/'service';root.mkdir();(root/'memory.swap.max').write_text('max')
    p=root/'probe-local_oom';p.mkdir()
    for name,value in {'memory.max':str(64*1024**2),'memory.swap.max':'max','cgroup.procs':'','cgroup.events':'populated 0\nfrozen 0\n'}.items():(p/name).write_text(value)
    from types import SimpleNamespace
    return SimpleNamespace(root=p),SimpleNamespace(root=root,qualification=True)

def test_only_probe_swap_changed_before_start(group):
    g,s=group;wrapped=restrict_probe(g,s)
    assert (g.root/'memory.swap.max').read_text()=='0'
    assert (s.root/'memory.swap.max').read_text()=='max'
    assert wrapped.root==g.root

@pytest.mark.parametrize('case',['production','populated','wrong_memory','wrong_name','no_write'])
def test_restriction_fail_closed(group,monkeypatch,case):
    g,s=group
    if case=='production':s.qualification=False
    if case=='populated':(g.root/'cgroup.procs').write_text('123');(g.root/'cgroup.events').write_text('populated 1\n')
    if case=='wrong_memory':(g.root/'memory.max').write_text('123')
    if case=='wrong_name':s.root=g.root
    if case=='no_write':
        original=Path.write_text
        def reject(p,*a,**kw):
            if p==g.root/'memory.swap.max':raise PermissionError('fixture')
            return original(p,*a,**kw)
        monkeypatch.setattr(Path,'write_text',reject)
    with pytest.raises((IntegrityError,PermissionError)):restrict_probe(g,s)

def result():
    before=dict(**{'memory.swap.max':'0','parent_swap_max':'max','memory.max':str(64*1024**2),'memory.swap.current':'0'},events=dict(oom=0,oom_kill=0),cgroup_events={'populated':0})
    after=copy.deepcopy(before);after['events'].update(oom=1,oom_kill=1)
    return dict(status='PROCESS_FAILED',returncode=-9,cleanup_confirmed=True,reap_confirmed=True,resource_before=before,resource_after=after,host_before=dict(boot_id='fixture',global_oom_kill=7),host_after=dict(boot_id='fixture',global_oom_kill=8))

def test_genuine_local_oom_with_host_counter_attribution():assert prove_oom(result())['passed']

@pytest.mark.parametrize('case',['swap_enabled','swapped','completed','no_oom','no_kill','no_reap','not_clean','populated','global_oom','reboot','parent_policy','wrong_cap','timeout','non_sigkill'])
def test_reject_false_success(case):
    r=result();a=r['resource_after']
    if case=='swap_enabled':r['resource_before']['memory.swap.max']='max'
    if case=='swapped':a['memory.swap.current']='100'
    if case=='completed':r.update(status='COMPLETED',returncode=0)
    if case=='no_oom':a['events']['oom']=0
    if case=='no_kill':a['events']['oom_kill']=0
    if case=='no_reap':r['reap_confirmed']=False
    if case=='not_clean':r['cleanup_confirmed']=False
    if case=='populated':a['cgroup_events']['populated']=1
    if case=='global_oom':r['host_after']['global_oom_kill']=9
    if case=='reboot':r['host_after']['boot_id']='different'
    if case=='parent_policy':a['parent_swap_max']='0'
    if case=='wrong_cap':a['memory.max']='128'
    if case=='timeout':r['status']='TIMEOUT'
    if case=='non_sigkill':r['returncode']=1
    assert not prove_oom(r)['passed']

def test_saved_swap_avoiding_failure_is_rejected():
    r=result();r.update(status='COMPLETED',returncode=0)
    r['resource_after']['events'].update(oom=0,oom_kill=0)
    for key in ['resource_before','resource_after']:r[key]['memory.swap.max']='max'
    assert not prove_oom(r)['passed']

def test_binding_verifies_before_official_call(monkeypatch):
    from tools.final_grid_oom_v1 import runtime_binding as b
    calls=[];monkeypatch.setattr(b,'read',lambda p:{})
    monkeypatch.setattr(b,'validate_consent',lambda c:calls.append('consent'))
    def reject(*a):calls.append('verify');raise IntegrityError('bad OOM proof')
    monkeypatch.setattr(b,'verify',reject);monkeypatch.setattr(b,'official_bind',lambda *a:calls.append('BYPASS'))
    with pytest.raises(IntegrityError):b.bind('c','q','out')
    assert calls==['consent','verify']
