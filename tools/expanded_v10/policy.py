"""Fail-closed governance for newly identified undefined-input boundaries."""
from pathlib import Path
import re
from collections import Counter
from math import isqrt
from .common import read,sha

CODE='123-A-bug-1869815-1869826'
CHECKSUM='checksum/a0e3fdae706d528dcf146cbad986ba9fd834440a7b500e32f04fad073e955a46e481c713ee118432f3fd5dfa1a63fc1caefd648a56a389e40e6362dfd51625b0/005'


def source_defined(value,subject_id):
    """Candidate source-safety predicate, not a new semantic-label oracle."""
    if subject_id not in (CODE,CHECKSUM):return True
    if not isinstance(value,(list,tuple)) or len(value)!=1 or type(value[0]) is not str:return False
    # Preserve the pinned historical GNU-echo transport; reject an argument it
    # would interpret solely as options rather than a successful scanf token.
    if re.fullmatch(r'-[nEe]+',value[0]):return False
    words=value[0].encode('utf-8').split()
    if subject_id==CODE:
        for token in words:
            size=len(token)
            if size>1000 or not all(97<=b<=122 for b in token):return False
            primes=sum(n>=2 and all(n%d for d in range(2,isqrt(n)+1)) for n in range(size//2+1,size+1))
            # In the buggy YES branch only num-1 characters remain for num+1
            # special positions. It reaches b[26]; reject that known unsafe branch.
            if max(Counter(token).values())>=size-primes+1:return False
        return True  # zero tokens exits the source's guarded scanf loop normally
    return bool(words) and len(words[0])<=999


def approved_policy(record):
    binding=record.get('bindings',{}).get('label_policy',{})
    if binding.get('approval_status')!='APPROVED' or not binding.get('path') or sha(binding['path'])!=binding.get('sha256'):
        raise ValueError('V10 input-domain choices lack explicit researcher approval')
    policy=read(binding['path'])
    if policy.get('status')!='APPROVED' or policy.get('mode')!='REJECT_UNDEFINED_INPUTS':raise ValueError('Unsupported/unapproved label-domain policy')
    if set(policy.get('subject_ids',[]))!={CODE,CHECKSUM}:raise ValueError('Incomplete label-domain identities')
    if policy.get('invalid_outcome')!='UNLABELLED_ABORT':raise ValueError('Unsafe implicit semantic label')
    if policy.get('generation_policy')!='STOP_ON_UNDEFINED_INPUT':raise ValueError('Different generation policy requires separate engineering verification')
    return policy


def verify_dataset_domains(campaign,record):
    approved_policy(record)
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    for row in read(campaign['production_dataset'])['subjects']:
        sid=row['subject_id']
        if sid in (CODE,CHECKSUM):
            values=list(load_evidence(Path(row['evidence'])).T)+[r['input'] for r in row['validation']]
            if not all(source_defined(x,sid) for x in values):raise ValueError('Production evidence contains undefined-input domain observations')
