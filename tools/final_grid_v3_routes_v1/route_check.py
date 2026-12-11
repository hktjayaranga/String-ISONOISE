"""Fail-closed inspection of bound routes, supported by complete inert runs."""
import ast
import inspect as pyinspect
from pathlib import Path
from tools.final_grid_v2.common import read,sha,require
from .domain import VERSION,VERIFIER,disposable

def routes():
    from . import controller,dispatch,worker_guard,authorization,runtime_binding,consent,verification,failure_audit,reconcile,cli
    table={
        'controller.execution_gate':controller.execution_gate,
        'controller.authorize_campaign':controller.authorize_campaign,
        'controller.preflight_absence':controller.preflight_absence,
        'controller.perform':controller.perform,
        'dispatcher.authorize_unit':dispatch.authorize_unit,
        'worker_guard.authorize_unit':worker_guard.authorize_unit,
        'runtime_binding.validate_consent':runtime_binding.validate_consent,
        'cli.execution_gate':cli.execution_gate,
        'reconciliation.inspect':reconcile.inspect,
    }
    result={name:fn.__module__+'.'+fn.__name__ for name,fn in table.items()}
    require(all(value.startswith('tools.final_grid_v3_routes_v1.') for value in result.values()),'Incompatible authorization dependency')
    for module in (controller,dispatch,worker_guard,verification,failure_audit,authorization,runtime_binding):
        source=Path(module.__file__).read_text();tree=ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node,ast.ImportFrom) and node.module:
                allowed_static=(module is authorization and node.module=='tools.final_grid_v2.authorization'
                                and all(n.name in {'inspect','preflight_absence'} for n in node.names))
                require(allowed_static or node.module not in {'tools.final_grid_v1.authorization','tools.final_grid_v2.authorization','tools.final_grid_v3.authorization'},'Inherited authorization import in '+module.__name__)
        if module in (verification,failure_audit):
            require('from .authorization import authorize_unit' in source,'Verifier lacks explicit local unit gate')
    result['success_verifier']=VERIFIER+'.success'
    result['failure_verifier']='tools.final_grid_v3_routes_v1.failure_audit.audit'
    from . import qualification
    require(qualification.verify.__module__=='tools.final_grid_oom_v1.verify','Wrong OOM qualification validator')
    require('tools/final_grid_oom_v1/qualify_host.sh' in Path(__file__).with_name('qualify_host.sh').read_text(),'Legacy OOM qualifier route')
    result['host_qualification']='tools.final_grid_oom_v1.qualify_host.main'
    result['runtime_qualification']='tools.final_grid_v3_routes_v1.qualification.validate -> tools.final_grid_oom_v1.verify.verify'
    result['scientific_worker']='tools.final_95.worker.main -> unchanged V11/V10 GC_ONLY wrappers -> expanded_v9.unit.execute'
    return result

def check(c):
    from .consent import validate_consent
    from .authorization import inspect,preflight_absence
    require(not disposable(c),'Standalone launcher rejects disposable campaigns')
    validate_consent(c);inspect(c);preflight_absence(c)
    require(c.get('routing_version')==VERSION and c.get('verifier_module')==VERIFIER,'Wrong route binding')
    receipt=read(c['acceptance_receipt'])
    require(receipt.get('route_compatibility')=='PASS' and receipt.get('multi_unit_disposable_status')=='FINITE_CAMPAIGN_ACCOUNTED','Complete production-path compatibility not accepted')
    require(receipt['implementation_sha256']==sha(c['implementation']),'Stale route acceptance')
    return routes()

def host_idle():
    import os
    from tools.final_grid_v2.resources import host_idle as inherited
    result=inherited();found=[]
    names={'tools.final_grid_v3.cli','tools.final_grid_v3_routes_v1.cli','tools.final_grid_v3_routes_v1.worker_guard'}
    for p in Path('/proc').iterdir():
        if not p.name.isdigit() or int(p.name)==os.getpid():continue
        try:
            if p.stat().st_uid!=os.getuid():continue
            argv=(p/'cmdline').read_bytes().split(b'\0')
            if any(n.encode() in argv for n in names):found.append(int(p.name))
        except (FileNotFoundError,ProcessLookupError):pass
    require(not found,'Existing V3 experiment process: '+str(found))
    return result

if __name__=='__main__':
    import sys,json
    print(json.dumps(check(read(sys.argv[1])),sort_keys=True))
