"""Saved-evidence recovery only. No dispatcher, learner, fit or host qualification."""
import argparse
from pathlib import Path

from tools.final_grid_v2.common import read, sha, require, artifact_list, check_artifacts, utc
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_v3.consent import validate_consent

ROOT = Path('/home/thilina-jayaranga/Documents/string-isonoise')
PACKAGE = ROOT/'assessments/rq2-rq4-v3-verifier-representation-amendment-v1-20261126'
CAMPAIGN = PACKAGE/'continuation-v3-release3/CONSENT_CAMPAIGN_V3.json'
UID = 'a330b6c6f92785edd58bb992ce864bd6536cd77703b88e15347508d340b7178d'
REQUEST_SHA = '898abede9b414d03a7ab985b5d7e1d02d937fb39b2e4799f102582b9ac673282'
AUTHORIZATION = ('I authorize an additive V3 recovery record for '+UID+
    ' only if the original saved result and completion hashes still match CURRENT_8550_RECONCILIATION.json and a fresh V3 direct audit passes. The recovery record must preserve and reference the original failed audit evidence and must not alter historical files.\nResearcher: H.K.T.Jayaranga')

def validate_saved(candidate, folder, admin):
    require(candidate['unit_id'] == UID, 'Wrong recovery identity')
    for name in ('result', 'completion'):
        require(sha(folder/(name+'.json')) == candidate[name+'_sha256'], 'Changed saved '+name)
    require(sha(folder/'request.json') == REQUEST_SHA, 'Changed historical request')
    require(sha(admin/'audit_process.json') == candidate['previous_audit_process_sha256'], 'Changed failed audit evidence')
    require(not (admin/'disposition.json').exists(), 'Historical disposition already exists')

def run(evidence, output, record=False):
    evidence, output = Path(evidence).resolve(), Path(output).resolve()
    require(evidence.read_text().strip() == AUTHORIZATION, 'Missing exact external researcher recovery authorization')
    require(not output.exists(), 'Create-only output already exists')
    c = read(CAMPAIGN); validate_consent(c)
    reconciliation = Path(c['history_inventory']); candidate = read(reconciliation)['attempted_unit']
    folder, admin = Path(candidate['output']), Path(candidate['admin'])
    validate_saved(candidate, folder, admin)
    preserved = artifact_list(folder)+artifact_list(admin)
    preserved += [dict(path=str(p), sha256=sha(p)) for p in (CAMPAIGN, reconciliation, Path(c['researcher_consent']), Path(c['consent_terms']), evidence)]
    request = read(folder/'request.json')

    def historical_saved_authorization(campaign, uid, settings):
        # Recovery checks historical consent and signed scientific bindings; a
        # live boot gate has no role in read-only verification of an old result.
        require(uid == UID and settings == request and campaign == request['campaign'], 'Unbound recovery request')
        validate_saved(candidate, folder, admin)
        from tools.final_grid_v2.runtime_binding import validate_projection
        from tools.final_grid_v2.authorization import inspect
        from tools.final_95.authorization import authorize
        from tools.expanded_v9.controller import verify_final_settings
        validate_projection(campaign); inspect(campaign); authorize(campaign)
        require(uid in read(campaign['remaining_manifest'])['unit_ids'], 'Not historically authorized')
        verify_final_settings(settings)

    # Isolated saved-audit invocation only: production entry points/files remain
    # untouched. Never used to dispatch an excluded historical identity.
    from tools.final_grid_v3 import authorization, verification
    original = authorization.authorize_unit
    try:
        authorization.authorize_unit = historical_saved_authorization
        audit = verification.success(folder)
    finally:
        authorization.authorize_unit = original
    require(audit['status'] == 'PASS' and audit['scratch'] is False, 'Fresh direct audit failed')
    check_artifacts(preserved)
    validate_consent(c)
    create(output, dict(status='RECOVERED_VERIFIED_SUCCESS' if record else 'RECOVERY_CHECK_PASS_NOT_RECORDED',
        unit_id=UID, utc=utc(), authorization=dict(path=str(evidence),sha256=sha(evidence)),
        procedure=dict(path=str(Path(__file__).resolve()),sha256=sha(__file__)),
        reconciliation=dict(path=str(reconciliation),sha256=sha(reconciliation)),
        audit=audit, preserved_files=preserved,
        historical_status='COMPLETED_UNVERIFIED', historical_records_modified=False,
        consent_modified=False, remaining_unit_count=8485, final_units_executed=0, learner_fits=0,
        audit_authorization_mode='EXACT_SAVED_RECOVERY_HISTORICAL_CONSENT_AND_SIGNED_BINDINGS_NO_RUNTIME_AUTHORITY'))
    print(output)

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--authorization',required=True); parser.add_argument('--output',required=True)
    parser.add_argument('--record',action='store_true',help='Publish additive recovery; default is check only')
    args=parser.parse_args(); run(args.authorization,args.output,args.record)
