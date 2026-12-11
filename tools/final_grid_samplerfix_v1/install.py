"""Install additive gates in this process; route unchanged supervisor children."""
from pathlib import Path
import os
from tools.final_grid_v2.common import read, require, sha, digest
from . import policy

_installed=False

def install():
    global _installed
    if _installed:return
    from tools.final_grid_resumable_v1 import authorization as auth, safety
    original_terms=auth.validate_terms
    original_consent=auth.validate_consent
    original_runtime=auth.validate_runtime
    original_settings=auth.settings_check
    def terms(c):
        plan,parent=policy.inspect(c)
        original_terms(parent)
        return read(parent['consent_terms'])
    def consent(c):
        result=original_consent(c)
        policy.authority(c)
        return result
    def settings(c,uid,s):
        plan,_=policy.authority(c)
        require(uid in plan['remaining_ids'],'Identity outside exact recovery scope')
        return original_settings(c,uid,s)
    auth.validate_terms=terms
    auth.validate_consent=consent
    def runtime(c):
        plan,_=policy.authority(c)
        binding=read(c['runtime_binding'])
        require(binding.get('sampler_recovery_sha256')==sha(policy.base(c)[policy.KEY])
                and binding.get('sampler_decision_sha256')==sha(plan['decision_path'])
                and binding.get('sampler_implementation_sha256')==digest(plan['implementation']),
                'Runtime not bound to the exact approved sampler recovery')
        return original_runtime(c)
    auth.validate_runtime=runtime
    auth.settings_check=settings
    auth.prior_sessions=safety.prior_sessions=policy.prior_sessions
    from tools.final_grid_resumable_v1 import controller, runtime_binding, dispatch
    controller.prior_sessions=runtime_binding.prior_sessions=policy.prior_sessions
    runtime_binding.validate_consent=consent
    controller.validate_runtime=runtime
    original_create=runtime_binding.create
    def bound_create(path,value):
        if value.get('schema')=='resumable-runtime-binding-v1':
            campaign=read(Path(path).parent/'RUNTIME_CAMPAIGN.json')
            plan,_=policy.authority(campaign)
            value=dict(value,sampler_recovery_sha256=sha(policy.base(campaign)[policy.KEY]),
                       sampler_decision_sha256=sha(plan['decision_path']),
                       sampler_implementation_sha256=digest(plan['implementation']))
        return original_create(path,value)
    runtime_binding.create=bound_create
    original_idle=safety.idle
    def idle(c,study=None):
        original_idle(c,study)
        # The inherited absence check names the old -m worker/verifier modules.
        # Extend it to their additive entry points; orphan children must still block.
        for proc in Path('/proc').iterdir():
            if not proc.name.isdigit() or int(proc.name)==os.getpid():continue
            try:
                if proc.stat().st_uid!=os.getuid():continue
                argv=(proc/'cmdline').read_bytes().split(b'\0')
                name=b'tools.final_grid_samplerfix_v1.entry'
                if name in argv:
                    i=argv.index(name)
                    require(argv[i+1:i+2] not in ([b'worker'],[b'verify']),
                            'Existing additive worker/auditor remains active')
            except (FileNotFoundError,ProcessLookupError):pass
    safety.idle=controller.idle=idle
    original_bytes=controller._bytes
    def cumulative_bytes(c):
        # Count both old and new binding namespaces without resetting the allowance.
        _,parent=policy.inspect(c)
        current=Path(c['runtime_bindings_root']).resolve()
        historical=Path(parent['runtime_bindings_root']).resolve()
        return original_bytes(c)+sum(p.stat().st_size for p in historical.rglob('*')
                                     if p.is_file() and not p.resolve().is_relative_to(current))
    controller._bytes=cumulative_bytes
    from tools.final_grid_resourcewait_v1.transport import supervise
    def routed(c,command,*args,**kwargs):
        command=list(command)
        if '-m' in command:
            i=command.index('-m')+1
            roles={'tools.final_grid_resumable_v1.worker_guard':'worker',
                   'tools.final_grid_resumable_v1.verification':'verify'}
            if command[i] in roles:
                command[i:i+1]=['tools.final_grid_samplerfix_v1.entry',roles[command[i]]]
        return supervise(c,command,*args,**kwargs)
    controller.supervise=dispatch.supervise=routed
    _installed=True
