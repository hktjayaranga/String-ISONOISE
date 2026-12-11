"""Targeted disposable tests of the real wait gate; time is virtual, never science."""
import argparse
from tools.final_grid_v2.common import read,require,IntegrityError,SafetyError
from tools.final_grid_v2.evidence_store import create
from .resource_wait import POLICY,VirtualBoundary,wait_ready,shortages,check_running_boundary

def main():
    p=argparse.ArgumentParser();p.add_argument('controls');p.add_argument('receipt');a=p.parse_args()
    controls=read(a.controls)
    healthy=dict(boot_id='fixture',global_oom_kill=0,available_memory_bytes=10*1024**3,free_disk_bytes=100*1024**3,free_inodes=10000000)
    low=dict(healthy,available_memory_bytes=1024**3);results={}
    def run(name,samples,*,expect=None,budget=0,policy=POLICY,auth=None,deadline=None,oversleep=0,administrative_delay=0):
        virtual=VirtualBoundary(samples);events=[];state=dict(wait_seconds=budget)
        def reserve(extra=0):
            if deadline is not None and virtual.time+extra>=deadline:raise SafetyError('Deadline fixture exhausted')
        def authorize():
            virtual.time+=administrative_delay
            if auth:auth()
        def sleep(seconds):virtual.time+=seconds+oversleep
        try:
            wait_ready(sample=virtual.sample,authorize=authorize,reserve=reserve,idle=lambda:None,
                       event=lambda kind,**payload:events.append(dict(kind=kind,payload=payload)),
                       controls=controls,policy=policy,state=state,unit_id='routing-fixture-id',reference=healthy,
                       clock=virtual.clock,sleep=sleep)
        except (IntegrityError,SafetyError) as exc:
            require(expect is not None and expect in str(exc),'Unexpected wait rejection '+name+': '+str(exc))
            results[name]=dict(status='PASS_EXPECTED_REJECTION',error=str(exc),events=events,wait_seconds=state['wait_seconds']);return
        require(expect is None,'Expected rejection missing '+name)
        results[name]=dict(status='PASS_RECOVERED',events=events,wait_seconds=state['wait_seconds'])
    run('transient',[low,healthy])
    run('persistent',[low],expect='allowance exhausted')
    run('total_allowance',[low],budget=POLICY['total_campaign_seconds'],expect='allowance exhausted')
    run('deadline',[low],expect='Deadline fixture exhausted',deadline=100)
    run('oom',[dict(low,global_oom_kill=1)],expect='OOM')
    run('boot',[dict(low,boot_id='other')],expect='boot changed')
    run('critical_reserve',[dict(low,available_memory_bytes=1)],expect='Runtime reserve violated')
    def bad_auth():raise IntegrityError('Consent changed')
    run('integrity',[low],auth=bad_auth,expect='Consent changed')
    run('unapproved_policy',[low],policy=dict(POLICY,interval_seconds=1),expect='Unapproved')
    run('overslept_recovery',[low,healthy],oversleep=2000,expect='allowance exhausted')
    run('slow_authorization',[low],administrative_delay=61,expect='Administrative resource gate deadline exceeded')
    run('long_recovery',[low]*15+[healthy],administrative_delay=5)
    try:check_running_boundary(dict(low,available_memory_bytes=1),controls,lambda *a,**k:None,'fixture')
    except SafetyError:results['after_audit_fail_closed']=dict(status='PASS_EXPECTED_REJECTION')
    else:raise AssertionError('After-audit ongoing safety violation did not stop')
    require(shortages(low,controls)[0]['required']==3221225472 and not shortages(low,controls,initial=False),'Startup and running thresholds conflated')
    create(a.receipt,dict(status='PASS',cases=results,thresholds_unchanged=True,real_sleeps=0,learner_fits=0,final_units_executed=0))
    print('PASS',len(results),'wait cases')

if __name__=='__main__':main()
