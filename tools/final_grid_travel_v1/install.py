"""Narrow control hooks around the sealed autowait/controller execution path."""
import time
from pathlib import Path
from tools.final_grid_v2.common import read,require
from tools.final_grid_v2.resources import compare_health
from . import policy,control

_installed=False

def install():
    global _installed
    if _installed:return
    from tools.final_grid_autowait_v1 import policy as waiting_policy
    # One consolidated decision replaces only the pending, unapproved resource
    # decision. The independently approved sampler decision remains required.
    for name in ('source_inventory','inspect','inherited_view','wording','authority','record'):
        setattr(waiting_policy,name,getattr(policy,name))
    from tools.final_grid_autowait_v1.install import install as inherit
    inherit()
    from tools.final_grid_autowait_v1 import install as waiting
    from tools.final_grid_resumable_v1 import controller,dispatch,safety
    original_bytes=controller._bytes
    def total_bytes(c):
        directory=control.root(c)
        return original_bytes(c)+sum(p.stat().st_size for p in directory.rglob('*') if p.is_file())
    controller._bytes=total_bytes
    original_transition=controller.transition
    def transition(root,**kwargs):
        c=waiting._controller_campaign
        if c and kwargs['kind'] in {'UNIT_INTENT','STAGE_START'}:
            with control.boundary(c):
                control.check(c)
                result=original_transition(root,**kwargs)
                if kwargs['kind']=='UNIT_INTENT':control.append(c,'CLAIM_ADMITTED',unit_id=kwargs['unit_id'],ledger_sequence=result['sequence'],ledger_event_sha256=result['event_sha256'])
                return result
        return original_transition(root,**kwargs)
    controller.transition=transition
    original_wait=waiting.wait_ready
    def wait_ready(**kwargs):
        c=waiting._controller_campaign
        # Startup live() does not yet set _controller_campaign; its canonical
        # campaign is carried by the executing entry's context below.
        c=c or current_campaign
        require(c is not None,'Unbound travel resource wait')
        original_authorize=kwargs['authorize'];original_sleep=kwargs.get('sleep',time.sleep)
        def pause_guard():
            if control.pending(c):
                # Pausing must not bypass the same boot/OOM/deadline/integrity
                # gates that the next idle observation would have enforced.
                original_authorize();kwargs['reserve']();kwargs['idle']()
                compare_health(kwargs['reference'],kwargs['sample'](),0)
                control.check(c)
        def authorize():
            result=original_authorize();pause_guard();return result
        kwargs['authorize']=authorize
        kwargs['sleep']=lambda seconds:control.resource_sleep(c,original_sleep,seconds,clock=kwargs.get('clock',time.monotonic),pause_guard=pause_guard)
        try:return original_wait(**kwargs)
        except Exception as exc:
            # Only this exact startup-only safety failure has an evidence-based
            # administrative recovery route. Never catch TravelPause or science.
            if waiting._controller_campaign is None:
                from .startup_recovery import record_wait_failure
                record_wait_failure(c,exc,kwargs)
            raise
    waiting.wait_ready=wait_ready
    original_publish=waiting.publish
    def publish(c,**value):
        result=original_publish(c,**value)
        if value['status']=='WAITING_FOR_RESOURCES':control.phase(c,'WAITING_FOR_RESOURCES')
        return result
    waiting.publish=publish
    original_audit=controller.audit
    def audit(c,*args,**kwargs):
        control.phase(c,'VERIFYING')
        # A pause never raises here or in its subprocess authorization path.
        return original_audit(c,*args,**kwargs)
    controller.audit=audit
    original_perform=controller.perform
    def perform(settings,**kwargs):
        control.phase(settings['campaign'],'RUNNING',unit_id=settings['unit_id'])
        return original_perform(settings,**kwargs)
    controller.perform=perform
    original_check=controller.check_running_boundary
    def after_audit(sample,controls,event,uid):
        result=original_check(sample,controls,event,uid)
        # Genuine failure/audit/safety errors have already won before this point.
        c=waiting._controller_campaign
        if control.pending(c):
            require(controller._bytes(c)<controls['max_new_output_bytes'],'Cumulative output allowance exhausted')
            safety.reserve(c,0,controller.stage_of(c,uid))
            compare_health(sample,controller.snapshot(c),0)
            control.check(c)
        return result
    controller.check_running_boundary=after_audit
    original_supervise=controller.supervise
    def supervise(c,command,*args,**kwargs):
        command=list(command)
        if '-m' in command:
            i=command.index('-m')+1
            roles={'tools.final_grid_resumable_v1.worker_guard':'worker','tools.final_grid_resumable_v1.verification':'verify'}
            if command[i] in roles:command[i:i+1]=['tools.final_grid_travel_v1.entry',roles[command[i]]]
        return original_supervise(c,command,*args,**kwargs)
    controller.supervise=dispatch.supervise=supervise
    original_idle=safety.idle
    def idle(c,study=None):
        original_idle(c,study)
        import os
        for proc in Path('/proc').iterdir():
            if not proc.name.isdigit() or int(proc.name)==os.getpid():continue
            try:
                argv=(proc/'cmdline').read_bytes().split(b'\0');m=b'tools.final_grid_travel_v1.entry'
                if m in argv:
                    i=argv.index(m)
                    require(argv[i+1:i+2] not in ([b'worker'],[b'verify']),'Travel worker/auditor still active')
            except (FileNotFoundError,ProcessLookupError):pass
    safety.idle=controller.idle=idle
    from .startup_recovery import bind_runtime
    bind_runtime()
    _installed=True

current_campaign=None
