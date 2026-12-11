"""Approval-gated fresh SOURCE preparation only; no learning or final units.

The exact input policy must be settled first. This does not promote disposable
learning evidence or mark a production dataset approved.
"""
import argparse
from .common import *


def check(plan):
    from tools.expanded_v7.approval import require_approval
    from tools.expanded_v7.packaging import verify_split
    from tools.expanded_v9.controller import verify_source
    from tools.expanded_v10.policy import CODE,CHECKSUM
    record=read(plan['approval'])
    require_approval(record,cohort_path=plan['cohort'],split_path=plan['split'],protocol_path=plan['protocol'])
    for name in ['parameters','runtime_policy','implementation','preparation_plan']:
        binding=record.get('bindings',{}).get(name,{})
        path=plan[name] if name!='preparation_plan' else plan['plan_path']
        if binding.get('approval_status')!='APPROVED' or binding.get('path')!=str(Path(path).resolve()) or sha(path)!=binding.get('sha256'):
            raise ValueError('Unapproved preparation binding: '+name)
    if read(plan['plan_path'])!=plan:raise ValueError('Preparation plan content mismatch')
    subjects=read(plan['cohort'])['subjects'];splits=read(plan['split'])['subjects']
    keys={(s['benchmark_family'],s['subject_identifier']) for s in subjects}
    mapping={(s['benchmark_family'],s['subject_identifier']):s for s in splits}
    original={(s['benchmark_family'],s['subject_identifier']):s for s in read(COHORT)['subjects']}
    if not subjects or len(keys)!=len(subjects) or len(mapping)!=len(splits) or keys!=set(mapping) or not keys<=set(original):
        raise ValueError('Invalid or mismatched population identities')
    for s in subjects:
        old=original[s['benchmark_family'],s['subject_identifier']]
        for name in ['buggy_sha256','golden_sha256','original_suite_sha256']:
            if old[name]!=s[name]:raise ValueError('Altered benchmark identity')
        verify_source(s);verify_split(s,mapping[s['benchmark_family'],s['subject_identifier']])
    disputed=keys&{('Codeflaws',CODE),('IntroClass Checksum',CHECKSUM)}
    if disputed:
        raise ValueError('No complete source-safe clean-generation path is verified for the included V11 label cases; scientific policy and a successful generation control are required')
    output=Path(plan['output']).resolve()
    if not output.is_relative_to(ROOT/'data/expanded-production-candidates-v11'):
        raise ValueError('Unsafe production-candidate source namespace')
    return dict(status='INPUT_APPROVAL_AND_SOURCE_CHECKS_PASS',subjects=len(subjects),
                source_preparation_only=True,production_dataset_approved=False,final_execution_authorized=False)


def prepare(plan):
    checked=check(plan)  # All approval checks happen before any output creation.
    from tools.expanded_v7 import packaging
    output=Path(plan['output']).resolve();output.mkdir(parents=True,exist_ok=False)
    create(output/'source_preparation_claim.json',dict(plan_sha256=sha(plan['plan_path']),status='CLAIMED_NO_AUTOMATIC_RETRY'))
    mapping={(s['benchmark_family'],s['subject_identifier']):s for s in read(plan['split'])['subjects']}
    original=packaging.disposable_destination
    def destination(path):
        p=Path(path).resolve()
        if not p.is_relative_to(output/'train_only_sources'):raise ValueError('Unsafe mirror destination')
        return p
    packaging.disposable_destination=destination
    receipts=[]
    try:
        for index,s in enumerate(read(plan['cohort'])['subjects']):
            receipt=packaging.prepare_subject(s,mapping[s['benchmark_family'],s['subject_identifier']],output/'train_only_sources'/str(index))
            packaging.verify_mirror(receipt);receipts.append(receipt)
    finally:packaging.disposable_destination=original
    result={**checked,'status':'FRESH_TRAIN_ONLY_SOURCE_CANDIDATES_NOT_A_DATASET',
            'subjects':receipts,'subject_count':len(receipts),'approval_sha256':sha(plan['approval']),
            'plan_sha256':sha(plan['plan_path']),
            'note':'Legacy receipt construction status is retained. No old learning evidence is copied or promoted.'}
    create(output/'candidate_sources.json',result)
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['check','prepare-sources']);p.add_argument('plan');a=p.parse_args()
    try:
        result=check(read(a.plan)) if a.command=='check' else prepare(read(a.plan))
        print(__import__('json').dumps(result,sort_keys=True))
    except (ValueError,OSError) as exc:
        print(__import__('json').dumps(dict(status='BLOCKED',reason=str(exc),production_dataset_approved=False,final_execution_authorized=False)))
        raise SystemExit(2)


if __name__=='__main__':main()
