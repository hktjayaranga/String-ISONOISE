"""Approval-gated, create-only continuation. Never executes final conditions."""
import argparse
import json
import contextlib
import fcntl
import os
import time
from .common import *
from . import VERSION
from .authorization import require_generation,implementation_snapshot,snapshot
from .supervision import phase
from .verifier import inspect,dataset_entry,reused_entries
from tools.expanded_v13.resources import POLICY


def subject_folder(plan,index,subject):
    return Path(plan['output'])/'subjects'/('%03d-'%index+digest(key(subject))[:20])


def run_subject(subject,split,output,*,scope,authorization=None,resume=False):
    started=time.monotonic();output=Path(output).resolve()
    if scope==DISPOSABLE:safe_disposable(output)
    elif scope==CANDIDATE:
        _,plan=require_generation(authorization);subjects,splits=inventory()
        if subject not in subjects or split!=splits[key(subject)] or list(key(subject)) not in plan['remaining']:
            raise ValueError('Only the 74 approved unattempted subjects may be generated')
        if output!=subject_folder(plan,subjects.index(subject),subject):raise ValueError('Wrong exact subject destination')
    else:raise ValueError('Unknown scope')
    if output.exists():
        if not resume:raise FileExistsError('Create-only package; no silent retry')
        package=inspect(output,expected_scope=scope)
        if package['request']['subject']!=subject or package['request']['split']!=split:raise ValueError('Changed resume identity')
        return dict(status='VERIFIED_EXISTING_NO_REEXECUTION',output=str(output),semantic_fingerprint=package['semantic_fingerprint'])
    output.mkdir(parents=True,exist_ok=False)
    stage='request';reports=[]
    try:
        identity=digest(dict(subject=subject,split=split,scope=scope,seed=17,producer=VERSION,cohort_sha256=sha(COHORT)))[:24]
        request=dict(schema_version=13,generator_version=VERSION,scope=scope,subject=subject,split=split,output=str(output),
            resources=POLICY,runtime_dependencies=snapshot(),implementation=implementation_snapshot(),
            run_id=('v11-production-candidate-v13-' if scope==CANDIDATE else 'v13-disposable-generator-')+identity)
        if authorization:request.update(authorization=str(Path(authorization).resolve()),authorization_sha256=sha(authorization))
        create(output/'subject_request.json',request)
        for stage in ('prepare','build','learn','verify'):
            result=phase(request,stage,remaining=POLICY['whole_subject_seconds']-(time.monotonic()-started))
            reports.append(dict(stage=stage,**result))
            if result['status']!='COMPLETED':
                failure=dict(status=result['status'],failed_stage=stage,label=None,metrics=None,
                    stages=reports,automatic_retry=False,output=str(output))
                create(output/'generation_failure.json',failure);return failure
        stage='publication'
        if time.monotonic()-started>POLICY['whole_subject_seconds']:raise TimeoutError('Whole-subject deadline exhausted')
        package=inspect(output,allow_incomplete_publication=True,expected_scope=scope)
        create(output/'package_manifest.json',dict(schema_version=13,generator_version=VERSION,scope=scope,
            status='CANDIDATE_NOT_APPROVED',subject=key(subject),semantic_fingerprint=package['semantic_fingerprint'],
            source_receipt_sha256=sha(output/'source_receipt.json'),split_sha256=digest(split),
            generation_resources_sha256=digest(POLICY),artifacts=files(output),stages=reports,
            generation_runtime_seconds=time.monotonic()-started))
        create(output/'package_completion.json',dict(status='VERIFIED_CANDIDATE_NOT_APPROVED',scope=scope,
            manifest_sha256=sha(output/'package_manifest.json'),production_dataset_approved=False))
        inspect(output,expected_scope=scope)
        return dict(status='COMPLETED_CANDIDATE_NOT_APPROVED',output=str(output),semantic_fingerprint=package['semantic_fingerprint'])
    except (Exception,KeyboardInterrupt) as exc:
        failure=dict(status='INTERRUPTED' if isinstance(exc,KeyboardInterrupt) else 'TIMEOUT' if isinstance(exc,TimeoutError)
            else 'UNLABELLED_GENERATION_FAILURE',failed_stage=stage,reason=str(exc),label=None,metrics=None,
            stages=reports,automatic_retry=False,output=str(output))
        # A publication failure must not leave an apparently valid package.
        create(output/'generation_failure.json',failure)
        return failure


@contextlib.contextmanager
def campaign_lock(output):
    p=Path(output)/'campaign.lock'
    fd=os.open(p,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as exc:raise ValueError('Continuation already running') from exc
        yield
    finally:os.close(fd)


def checkpoint(output,entry):
    p=Path(output)/'checkpoints'/(digest((entry['family'],entry['subject_id']))+'.json')
    value=dict(subject=[entry['family'],entry['subject_id']],status='VERIFIED_CANDIDATE_NOT_APPROVED',
        receipt_path=entry['receipt_path'],producer=entry['producer_provenance'])
    if p.exists():
        if strict_read(p)!=value:raise ValueError('Checkpoint changed; no repair or overwrite')
    else:create(p,value)


def generate(authorization,*,resume=False):
    _,plan=require_generation(authorization)  # Before output, even on resume.
    subjects,splits=inventory()
    preserved=reused_entries(plan)  # Full label/noise/hash verification, no file writes.
    output=Path(plan['output']);claim=dict(generator_version=VERSION,
        authorization_sha256=sha(authorization),plan_sha256=digest(plan))
    if output.exists():
        if not resume or strict_read(output/'campaign_claim.json')!=claim:raise ValueError('Existing campaign; no implicit retry')
        if (output/'campaign_failure.json').exists():raise ValueError('Terminal failed continuation requires separate researcher review; no retry')
    else:
        output.mkdir(parents=True,exist_ok=False);create(output/'campaign_claim.json',claim)
    with campaign_lock(output):
        allowed_names={subject_folder(plan,i,s).name for i,s in enumerate(subjects) if list(key(s)) in plan['remaining']}
        if (output/'subjects').exists() and any(p.name not in allowed_names or not p.is_dir() or p.is_symlink() for p in (output/'subjects').iterdir()):
            raise ValueError('Extra/duplicated/symlinked subject output')
        entries={(e['family'],e['subject_id']):e for e in preserved}
        for e in preserved:checkpoint(output,e)
        allowed={tuple(x) for x in plan['remaining']}
        for i,subject in enumerate(subjects):
            if sha(authorization)!=claim['authorization_sha256']:raise ValueError('Authorization record changed during continuation')
            identity=key(subject)
            if identity in entries:continue
            if identity not in allowed:raise ValueError('Undeclared subject in continuation')
            folder=subject_folder(plan,i,subject)
            result=run_subject(subject,splits[identity],folder,scope=CANDIDATE,authorization=authorization,resume=resume)
            if sha(authorization)!=claim['authorization_sha256']:raise ValueError('Authorization record changed during continuation')
            if result['status'] not in ('COMPLETED_CANDIDATE_NOT_APPROVED','VERIFIED_EXISTING_NO_REEXECUTION'):
                terminal=dict(status='STOPPED_UNLABELLED_NO_RETRY',subject=list(identity),result=result,
                    generated_complete=sum(e['producer_provenance']['origin']=='FRESH_V18_CONTINUATION' for e in entries.values()),
                    reused=REUSED,automatic_retry=False,final_execution_authorized=False)
                create(output/'campaign_failure.json',terminal);return terminal
            inspect(folder)
            entry=dataset_entry(folder);entries[identity]=entry;checkpoint(output,entry)
        if len(entries)!=TOTAL or set(entries)&derive_science()[2]:raise ValueError('Incomplete or wrong candidate population')
        if sha(authorization)!=claim['authorization_sha256']:raise ValueError('Authorization record changed before publication')
        dataset=dict(schema_version=18,generator_version=VERSION,scope=CANDIDATE,
            status='INDEPENDENTLY_VERIFIED_CANDIDATES_NOT_APPROVED',subject_count=TOTAL,
            cohort_sha256=sha(COHORT),authorization=str(Path(authorization).resolve()),authorization_sha256=sha(authorization),
            preserved_subjects=REUSED,fresh_subjects=FRESH,subjects=[entries[key(s)] for s in subjects],
            production_dataset_approved=False,final_execution_authorized=False)
        dest=output/plan['dataset_manifest']
        if dest.exists():
            if not resume or strict_read(dest)!=dataset:raise ValueError('Dataset changed; no overwrite')
        else:create(dest,dataset)
        return dict(status='CANDIDATES_COMPLETE_NOT_APPROVED',subject_count=TOTAL,reused=REUSED,fresh=FRESH,manifest=str(dest))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--authorization',required=True)
    parser.add_argument('--check',action='store_true');parser.add_argument('--resume',action='store_true');a=parser.parse_args()
    try:
        if a.check:
            _,plan=require_generation(a.authorization)
            entries=reused_entries(plan)
            print(json.dumps(dict(status='AUTHORIZATION_CHECKED_NO_GENERATION',reused_verified=len(entries),remaining=len(plan['remaining']))));return
        r=generate(a.authorization,resume=a.resume);print(json.dumps(r))
        if r['status']!='CANDIDATES_COMPLETE_NOT_APPROVED':raise SystemExit(2)
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print(json.dumps(dict(status='BLOCKED_OR_INVALID_INPUT',reason=str(exc),production_dataset_approved=False,final_execution_authorized=False)))
        raise SystemExit(2)


if __name__=='__main__':main()
