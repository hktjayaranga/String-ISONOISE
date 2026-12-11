"""Fail-closed launcher checks for either immutable consent or a runtime projection.

The underlying V3 controller remains sealed.  This additive entry point makes the
context at the launcher boundary explicit: a consent campaign is checked as
immutable consent, while a runtime campaign is checked as a strict projection
and then through the complete V3 execution gate.
"""
import argparse
import json
import os
from pathlib import Path

from tools.final_grid_v2.common import read, require
from tools.final_grid_v3_routes_v1.domain import VERSION, VERIFIER, disposable


def routes():
    """Reuse the independently accepted V3 production route table verbatim."""
    from tools.final_grid_v3_routes_v1.route_check import routes as sealed_routes
    table = sealed_routes()
    table['launcher_route_check'] = __name__ + '.check'
    table['launcher_runtime_gate'] = 'tools.final_grid_v3_routes_v1.authorization.execution_gate'
    return table


def check(c, *, allow_disposable=False):
    """Validate the correct authorization object without conflating the two forms."""
    is_disposable = disposable(c)
    require(is_disposable == allow_disposable,
            'Disposable launcher mode must exactly match the campaign namespace')
    from tools.final_grid_v3_routes_v1.authorization import (
        authorize_campaign, inspect, preflight_absence, validate_projection,
    )
    from tools.final_grid_v3_routes_v1.consent import validate_consent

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
    """Keep the sealed V3 host-process exclusion unchanged."""
    if os.environ.get('FINAL_GRID_DISPOSABLE_HOST_IDLE') == '1':
        return 'DISPOSABLE_HOST_IDLE_ASSERTION'
    from tools.final_grid_v3_routes_v1.route_check import host_idle as sealed_idle
    return sealed_idle()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('campaign')
    parser.add_argument('--disposable', action='store_true')
    args = parser.parse_args()
    print(json.dumps(check(read(args.campaign), allow_disposable=args.disposable), sort_keys=True))


if __name__ == '__main__':
    main()
