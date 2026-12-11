"""The V3 saved-evidence verifier under resumable authorization routes."""
import argparse
from pathlib import Path
from tools.final_grid_v2.common import read, sha, check_artifacts, require
from tools.final_grid_v2.evidence_store import create

def _serialized(training):
    from string_isonoise.io import evidence_rows, json_value
    return json_value(evidence_rows(training))

def success(folder, recovery_campaign=None):
    from tools.expanded_v10.verification import audit_completed
    from .authorization import authorize_unit
    folder=Path(folder); c=read(folder/'completion.json')
    require(c['status']=='COMPLETED' and c['metrics_available'] is True,'Not completed')
    require(c['execution']['cleanup_confirmed'] is True,'Cleanup unresolved')
    check_artifacts(c['artifacts'],root=folder)
    request=read(folder/'request.json')
    # A recovery audit never treats the saved request's historical campaign as
    # current authority.  Its bytes remain immutable provenance, while the
    # fresh recovery session authorizes the audit against its own projection.
    if recovery_campaign:
        current=read(recovery_campaign)
        from .authorization import authorize_historical_output
        authorize_historical_output(current, request, c['unit_id'])
    else:
        authorize_unit(request['campaign'],c['unit_id'],request)
    row=read(folder/'result.json')
    require(row['unit_id']==request['unit_id'] and row['seed']==request['seed'] and row['requested_rate']==request['rate'],'Result coordinates differ')
    require(row['algorithm_sha256']==request['algorithm_sha256'] and row['environment_sha256']==request['environment_sha256'],'Result fingerprints differ')
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    expected=_serialized(load_evidence(Path(request['evidence'])).T)
    raw=read(row['raw_evidence']['path'])
    require(raw.get('clean_training')==expected,'Saved raw truth differs from frozen serialized dataset')
    require(raw.get('validation')==request['validation'],'Saved validation differs from frozen dataset')
    subject=request['subject']
    require(row['family']==subject['benchmark_family'] and row['subject_id']==subject['subject_identifier'] and row['source_sha256']==subject['buggy_sha256'] and row['reference_sha256']==subject['golden_sha256'] and row['suite_sha256']==subject['original_suite_sha256'],'Result source identity differs')
    gate=audit_completed(folder);require(gate['status']=='PASS','Independent arithmetic rejected')
    return dict(status='PASS',unit_id=c['unit_id'],completion_sha256=sha(folder/'completion.json'),gate=gate,verifier_version='resumable-serialized-evidence-v1', request_sha256=sha(folder/'request.json'), recovery_runtime_sha256=sha(recovery_campaign) if recovery_campaign else None)

def main():
    p=argparse.ArgumentParser();p.add_argument('folder');p.add_argument('receipt');p.add_argument('--recovery-campaign');p.add_argument('--failure',action='store_true');a=p.parse_args()
    if a.failure:
        from .failure_audit import audit
        request=read(Path(a.folder)/'request.json')
        result=audit(a.folder,read(request['campaign']['failure_policy']),a.recovery_campaign)
        result['completion_sha256']=sha(Path(a.folder)/'completion.json')
    else:result=success(a.folder,a.recovery_campaign)
    create(a.receipt,result);print(result['status'])
if __name__=='__main__': main()
