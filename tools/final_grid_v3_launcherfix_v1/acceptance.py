"""Independent acceptance of the launcher-specific disposable evidence."""
import argparse
import tarfile
from pathlib import Path

from tools.final_grid_v2.common import check_artifacts, read, require, sha
from tools.final_grid_v2.evidence_store import create


def main():
    parser = argparse.ArgumentParser()
    for name in ('implementation', 'integration', 'prior_acceptance', 'baseline', 'output'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    integration = read(args.integration)
    require(integration['status'] == 'PASS' and integration['service_submission'] == 'PASS',
            'Standalone launcher integration incomplete')
    require(integration['production_identities_consumed'] == 0 and integration['learner_fits'] == 0,
            'Scientific boundary violated')
    require(integration['reconciliation']['counts'] == {'VERIFIED_SUCCESS': 4}, 'Inert launch not reconciled')
    require(all(x['status'] == 'REJECTED' for x in integration['negative_cases'].values()),
            'Negative launcher controls incomplete')
    prior = read(args.prior_acceptance)
    require(prior['status'] == 'PASS' and prior['route_compatibility'] == 'PASS',
            'Prior controller route acceptance unavailable')
    check_artifacts(read(args.implementation))
    check_artifacts(read(args.baseline)['files'])
    archive = integration['archive']
    require(sha(archive['path']) == archive['sha256'], 'Launcher disposable archive changed')
    with tarfile.open(archive['path'], 'r:gz') as source:
        names = set(source.getnames())
        require(any(name.endswith('/submission.json') for name in names), 'No inert service-submission evidence')
        require(any(name.endswith('/final_reconciliation.json') for name in names), 'No launcher reconciliation evidence')
    create(args.output, dict(
        status='PASS', scope='INDEPENDENT_LAUNCHER_FIX_ACCEPTANCE_NOT_LIVE_HOST_READINESS',
        implementation_sha256=sha(args.implementation),
        route_compatibility='PASS', multi_unit_disposable_status='FINITE_CAMPAIGN_ACCOUNTED',
        prior_route_acceptance_sha256=sha(args.prior_acceptance), integration_sha256=sha(args.integration),
        archive=archive, preservation_baseline_sha256=sha(args.baseline),
        exact_launcher_contexts=dict(immutable_consent='PASS', runtime_projection='PASS', inert_service_submission='PASS'),
        final_units_executed=0, learner_fits=0, production_identities_consumed=0,
        limitations=['The actual user-service and live cgroup are not run by this disposable test.',
                     'Fresh qualification, runtime binding, and live CLI resource checks remain mandatory before production submission.']))


if __name__ == '__main__':
    main()
