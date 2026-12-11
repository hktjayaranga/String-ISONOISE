"""Read-only prospective preparation gate. Never generates or approves evidence."""
import argparse
from pathlib import Path
from .common import read,sha


def check(plan):
    from tools.expanded_v7.approval import require_approval
    from tools.expanded_v10.policy import approved_policy
    from tools.expanded_v9.controller import verify_source
    from tools.expanded_v7.packaging import verify_split
    record=read(plan['approval'])
    require_approval(record,cohort_path=plan['cohort'],split_path=plan['split'],protocol_path=plan['protocol'])
    approved_policy(record)
    for name in ['parameters','runtime_policy','implementation']:
        binding=record.get('bindings',{}).get(name,{})
        if binding.get('approval_status')!='APPROVED' or binding.get('path')!=plan[name] or sha(plan[name])!=binding.get('sha256'):
            raise ValueError('Unapproved preparation binding: '+name)
    cohort=read(plan['cohort'])['subjects'];split=read(plan['split'])['subjects']
    mapping={(s['benchmark_family'],s['subject_identifier']):s for s in split}
    if len(cohort)!=200 or len(mapping)!=200:raise ValueError('Wrong preparation population')
    for subject in cohort:
        verify_source(subject)
        verify_split(subject,mapping[subject['benchmark_family'],subject['subject_identifier']])
    # Current V7 generation cannot enforce the new source-defined input rejection in
    # its isolated C query worker. Do not promote a success flag to readiness.
    raise ValueError('BLOCKED: approved input-domain clean-generation bridge and independent regression audit still required; no production generation started')


def main():
    p=argparse.ArgumentParser();p.add_argument('plan');args=p.parse_args()
    check(read(args.plan))


if __name__=='__main__':main()
