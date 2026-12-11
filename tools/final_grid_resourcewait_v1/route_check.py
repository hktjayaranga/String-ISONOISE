"""Fail-closed launcher checks for either immutable consent or a runtime projection.

The underlying V3 controller remains sealed.  This additive entry point makes the
context at the launcher boundary explicit: a consent campaign is checked as
immutable consent, while a runtime campaign is checked as a strict projection
and then through the complete V3 execution gate.
"""
import ast
import argparse
import json
import os
from pathlib import Path

from tools.final_grid_v2.common import read, require
from tools.final_grid_resourcewait_v1.domain import VERSION, VERIFIER, disposable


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
    require(all(value.startswith('tools.final_grid_resourcewait_v1.') for value in result.values()),'Incompatible authorization dependency')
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
    result['failure_verifier']='tools.final_grid_resourcewait_v1.failure_audit.audit'
    from . import qualification
    require(qualification.verify.__module__=='tools.final_grid_oom_v1.verify','Wrong OOM qualification validator')
    require('tools/final_grid_oom_v1/qualify_host.sh' in Path(__file__).with_name('qualify_host.sh').read_text(),'Legacy OOM qualifier route')
    result['host_qualification']='tools.final_grid_oom_v1.qualify_host.main'
    result['runtime_qualification']='tools.final_grid_resourcewait_v1.qualification.validate -> tools.final_grid_oom_v1.verify.verify'
    result['scientific_worker']='tools.final_95.worker.main -> unchanged V11/V10 GC_ONLY wrappers -> expanded_v9.unit.execute'
    return result


def check(c, *, allow_disposable=False):
    """Validate the correct authorization object without conflating the two forms."""
    is_disposable = disposable(c)
    from .deadlines import check_start
    check_start(c)
    require(is_disposable == allow_disposable,
            'Disposable launcher mode must exactly match the campaign namespace')
    from tools.final_grid_resourcewait_v1.authorization import (
        authorize_campaign, inspect, preflight_absence, validate_projection,
    )
    from tools.final_grid_resourcewait_v1.consent import validate_consent

    if 'consent_campaign' in c:
        # A runtime campaign necessarily differs in its approval and host receipt.
        # validate_projection retains exact equality for every immutable term;
        # authorize_campaign validates consent, current boot, qualification, and
        # all V3 execution authorization bindings.  The following real CLI
        # `check` owns the live resource/absence gate, avoiding a redundant
        # host-health check before that explicit execution boundary.
        base = validate_projection(c)
        authorize_campaign(c)
        context = 'RUNTIME_PROJECTION'
    else:
        # This path is intentionally usable before host qualification.
        base = c
        validate_consent(c)
        inspect(c)
        preflight_absence(c)
        context = 'IMMUTABLE_CONSENT'

    require(base.get('routing_version') == VERSION and
            base.get('verifier_module') == VERIFIER, 'Wrong route binding')
    receipt = read(base['acceptance_receipt'])
    from tools.final_grid_v2.common import sha
    if is_disposable:
        require(receipt.get('evidence_kind') == 'SYNTHETIC_NOT_PRODUCTION_ACCEPTANCE',
                'Wrong disposable acceptance receipt')
    else:
        require(receipt.get('route_compatibility') == 'PASS' and
                receipt.get('multi_unit_disposable_status') == 'FINITE_CAMPAIGN_ACCOUNTED',
                'Complete production-path compatibility not accepted')
    require(receipt['implementation_sha256'] == sha(base['implementation']),
            'Stale route acceptance')
    table = routes()
    table['context'] = context
    return table


def host_idle():
    from tools.final_grid_v3_routes_v1.route_check import host_idle as inherited
    result=inherited();found=[]
    for p in Path('/proc').iterdir():
        if not p.name.isdigit() or int(p.name)==os.getpid():continue
        try:
            if p.stat().st_uid!=os.getuid():continue
            argv=(p/'cmdline').read_bytes().split(b'\0')
            if any(n.encode() in argv for n in ('tools.final_grid_resourcewait_v1.cli','tools.final_grid_resourcewait_v1.worker_guard')):found.append(int(p.name))
        except (FileNotFoundError,ProcessLookupError):pass
    require(not found,'Existing resource-wait campaign process: '+str(found))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('campaign')
    parser.add_argument('--disposable', action='store_true')
    args = parser.parse_args()
    print(json.dumps(check(read(args.campaign), allow_disposable=args.disposable), sort_keys=True))


if __name__ == '__main__':
    main()
