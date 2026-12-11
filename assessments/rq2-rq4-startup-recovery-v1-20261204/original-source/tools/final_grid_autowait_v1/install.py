"""Add only resource authorization and idle waiting to the existing controller."""
from contextlib import ExitStack
import json,os,tempfile,uuid
from pathlib import Path
from tools.final_grid_v2.common import read,sha,digest,require,identity,utc
from . import policy
from .wait import wait_ready

_installed=False
_controller_campaign=None

def publish(c,**value):
    p=read(policy.base(c)[policy.KEY])
    target=Path(p['status_path']);target.parent.mkdir(parents=True,exist_ok=True)
    value.update(utc=utc(),owner=identity(),campaign_sha256=digest(policy.base(c)),
                 required_ram_bytes=read(c['execution_controls'])['start_available_memory_bytes'],
                 current_ram_bytes=value['sample']['available_memory_bytes'])
    fd,path=tempfile.mkstemp(prefix='.status-',dir=target.parent)
    with os.fdopen(fd,'w') as f:json.dump(value,f,sort_keys=True);f.flush();os.fsync(f.fileno())
    os.replace(path,target)

def install():
    global _installed
    if _installed:return
    from tools.final_grid_samplerfix_v1 import policy as sampler
    original_base=sampler.base
    def sampler_view(c):
        if policy.KEY in policy.base(c):return policy.inherited_view(c)
        return original_base(c)
    sampler.base=sampler_view
    from tools.final_grid_samplerfix_v1.install import install as inherit
    inherit()
    from tools.final_grid_resumable_v1 import authorization as auth,safety,controller,runtime_binding,dispatch
    original_terms=auth.validate_terms;original_consent=auth.validate_consent
    original_runtime=auth.validate_runtime;original_settings=auth.settings_check
    def terms(c):policy.inspect(c);return original_terms(c)
    def consent(c):
        result=original_consent(c);policy.authority(c);return result
    def runtime(c):
        p,_=policy.authority(c);b=read(c['runtime_binding'])
        require(b.get('resource_amendment_sha256')==sha(policy.base(c)[policy.KEY])
                and b.get('resource_decision_sha256')==sha(p['decision_path'])
                and b.get('resource_implementation_sha256')==digest(p['implementation']),
                'Runtime lacks exact resource amendment authority')
        return original_runtime(c)
    def settings(c,uid,s):
        p,_=policy.authority(c);require(uid in p['remaining_ids'],'Identity outside resource continuation scope')
        return original_settings(c,uid,s)
    auth.validate_terms=terms;auth.validate_consent=runtime_binding.validate_consent=consent
    auth.validate_runtime=controller.validate_runtime=runtime;auth.settings_check=settings
    previous_prior=safety.prior_sessions
    def prior(c):policy.authority(c);return previous_prior(c)
    auth.prior_sessions=safety.prior_sessions=controller.prior_sessions=runtime_binding.prior_sessions=prior
    original_create=runtime_binding.create
    def create(path,value):
        if value.get('schema')=='resumable-runtime-binding-v1':
            c=read(Path(path).parent/'RUNTIME_CAMPAIGN.json');p,_=policy.authority(c)
            value=dict(value,resource_amendment_sha256=sha(policy.base(c)[policy.KEY]),resource_decision_sha256=sha(p['decision_path']),resource_implementation_sha256=digest(p['implementation']))
        return original_create(path,value)
    runtime_binding.create=create
    original_idle=safety.idle
    def idle(c,study=None):
        original_idle(c,study)
        for proc in Path('/proc').iterdir():
            if not proc.name.isdigit() or int(proc.name)==os.getpid():continue
            try:
                if proc.stat().st_uid!=os.getuid():continue
                argv=(proc/'cmdline').read_bytes().split(b'\0');name=b'tools.final_grid_autowait_v1.entry'
                if name in argv:
                    i=argv.index(name)
                    require(argv[i+1:i+2] not in ([b'worker'],[b'verify']),'Existing resource-amended worker/auditor active')
            except (FileNotFoundError,ProcessLookupError):pass
    safety.idle=controller.idle=idle
    original_bytes=controller._bytes
    def total_bytes(c):
        _,parent=policy.inspect(c);historical=Path(parent['runtime_bindings_root'])
        return original_bytes(c)+sum(f.stat().st_size for f in historical.rglob('*') if f.is_file())
    controller._bytes=total_bytes
    def sleep_reserve(c,uid,seconds):
        controls=read(c['execution_controls'])
        reserve=controls['whole_unit_seconds']+controls['verifier_seconds']+2*controls['cleanup_seconds']+controls['administrative_seconds']+controls['final_reconciliation_seconds']
        safety.reserve(c,reserve+seconds,controller.stage_of(c,uid) if uid else None)
    def ready(**kwargs):
        c=_controller_campaign;require(c is not None,'Resource boundary outside existing controller')
        # Calling the old callback without extra preserves its deadline check.
        # Only its obsolete per-identity wait allowance is replaced by a direct,
        # identical absolute deadline reservation for the next poll.
        return wait_ready(**kwargs,reserve_sleep=lambda n:sleep_reserve(c,kwargs['unit_id'],n),publish=lambda **v:publish(c,**v))
    controller.wait_ready=ready
    original_live=auth.live
    def live(c,initial=False):
        if not initial:return original_live(c,initial=initial)
        from tools.final_grid_resourcewait_v1.transport import snapshot
        from tools.final_grid_resourcewait_v1.resource_wait import shortages
        controls=read(c['execution_controls'])
        if not shortages(snapshot(c),controls):return original_live(c,initial=True)
        from tools.final_grid_resumable_v1.ledger import locked,replay,next_unattempted,transition
        from tools.final_grid_v2.evidence_store import study_lock
        # The controller already owns both locks. Binding/check gates own neither.
        with ExitStack() as stack:
            if _controller_campaign is None:
                stack.enter_context(study_lock(c['study_lock']));stack.enter_context(locked(Path(c['ledger_root'])))
            # bind() temporarily replaces the historical qualification field
            # before publishing a runtime consent pointer. Validate the exact
            # canonical consent, permitting only that existing binder operation.
            canonical=c
            if 'consent_campaign' not in c:
                p=read(c[policy.KEY]);parent=read(p['parent_campaign'])
                canonical=dict(parent,**{policy.KEY:c[policy.KEY],'runtime_bindings_root':p['runtime_bindings_root']})
                require({k:v for k,v in c.items() if k!='host_qualification'}=={k:v for k,v in canonical.items() if k!='host_qualification'},'Startup trial changed consent')
            consent(canonical);prior(canonical);idle(c);safety.static(c)
            row=next_unattempted(c['ledger_root']);uid=row['unit_id'] if row else None
            state=dict(wait_seconds=sum(e['evidence'].get('seconds',0) for e in replay(c['ledger_root'])['events'] if e['kind'] in {'RESOURCE_WAIT','RESOURCE_WAIT_ELAPSED_ADJUSTMENT'}))
            sid=c.get('session_id') or uuid.uuid4().hex
            def event(kind,**payload):return transition(c['ledger_root'],session_id=sid,kind=kind,evidence=dict(payload,startup_gate=True))
            wait_ready(sample=lambda:snapshot(c),authorize=lambda:consent(canonical),reserve=lambda:sleep_reserve(c,uid,0),idle=lambda:idle(c),event=event,controls=controls,policy=read(c['resource_wait_policy']),state=state,unit_id=uid,reference=snapshot(c),reserve_sleep=lambda n:sleep_reserve(c,uid,n),publish=lambda **v:publish(canonical,**v))
        return original_live(c,initial=True)
    auth.live=runtime_binding.live=live
    original_run=controller.run
    def run(path):
        global _controller_campaign
        _controller_campaign=read(path)
        try:return original_run(path)
        finally:_controller_campaign=None
    controller.run=run
    original_supervise=controller.supervise
    def supervise(c,command,*args,**kwargs):
        command=list(command)
        if '-m' in command:
            i=command.index('-m')+1
            roles={'tools.final_grid_resumable_v1.worker_guard':'worker','tools.final_grid_resumable_v1.verification':'verify'}
            if command[i] in roles:command[i:i+1]=['tools.final_grid_autowait_v1.entry',roles[command[i]]]
        return original_supervise(c,command,*args,**kwargs)
    controller.supervise=dispatch.supervise=supervise
    _installed=True
