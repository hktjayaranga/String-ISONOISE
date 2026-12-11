"""Additional exact policy bindings before the existing V11 preparation/final gate."""
import argparse
from .common import *


def check_inputs(plan_path):
    plan=read(plan_path);record=read(plan['approval'])
    from tools.expanded_v7.approval import require_approval
    require_approval(record,cohort_path=plan['cohort'],split_path=plan['split'],protocol_path=plan['protocol'])
    for name in ('cohort','split','protocol','parameters','runtime_policy','implementation','preparation_plan',
                 'source_fingerprints','input_fingerprints','analysis_policy','label_policy'):
        b=record.get('bindings',{}).get(name,{})
        if b.get('approval_status')!='APPROVED' or not b.get('path') or sha(b['path'])!=b.get('sha256'):
            raise ValueError('Missing or mismatched approved '+name)
    from tools.expanded_v11.preparation import check
    result=check(plan)
    cohort=read(plan['cohort'])['subjects']
    if len(cohort)!=196 or len({configuration(s) for s in cohort})!=128:
        raise ValueError('Different prospective population requires a revised approval package')
    source=read(record['bindings']['source_fingerprints']['path'])['subjects']
    key=lambda s:(s['benchmark_family'],s['subject_identifier'])
    actual={key(s):s for s in cohort};bound={key(s):s for s in source}
    if len(bound)!=len(source) or set(actual)!=set(bound):raise ValueError('Source-policy identities differ')
    for identity,s in actual.items():
        for name,value in bound[identity].items():
            if s.get(name)!=value:raise ValueError('Source-policy field differs: '+name)
    analysis=read(record['bindings']['analysis_policy']['path'])
    for code in analysis['implementation']:
        if sha(code['path'])!=code['sha256']:raise ValueError('Analysis implementation changed')
    return dict(status='INPUT_POLICY_BINDINGS_PASS',subjects=196,source_preparation_only=True,
        production_evidence_approved=False,final_execution_authorized=False,preparation=result)


def check_final(campaign_path):
    campaign=read(campaign_path);record=read(campaign['approval'])
    check_inputs(record['bindings']['preparation_plan']['path'])
    freeze=record.get('protocol_freeze') or {}
    if freeze.get('status')!='FROZEN' or freeze.get('protocol_sha256')!=sha(campaign['protocol']):
        raise ValueError('Exact externally approved frozen protocol is required')
    human=freeze.get('human_authorization_evidence') or {}
    if not human.get('path') or sha(human['path'])!=human.get('sha256'):
        raise ValueError('Protocol freeze lacks external researcher evidence')
    from tools.expanded_v11.campaign_authorization import authorize
    authorize(campaign)
    return dict(status='PRE_BATCH_INPUT_AND_EXECUTION_BINDINGS_PASS',
        independent_production_label_audit='REQUIRED_AND_BOUND_IN_APPROVED_DATASET',
        reserved_units_executed=0,first_batch='REQUIRES_SEPARATE_EXACT_EXTERNAL_AUTHORIZATION')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['inputs','final']);parser.add_argument('path');a=parser.parse_args()
    try:print(json.dumps(check_inputs(a.path) if a.mode=='inputs' else check_final(a.path)))
    except (ValueError,OSError,KeyError) as exc:
        print(json.dumps(dict(status='BLOCKED',reason=str(exc),final_execution_authorized=False)))
        raise SystemExit(2)


if __name__=='__main__':main()
