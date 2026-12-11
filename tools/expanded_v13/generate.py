"""Approval-gated fresh clean evidence. No experimental-unit execution."""
import argparse
import time
from . import VERSION
from .common import *
from .resources import POLICY


def run_subject(subject,split,output,*,scope,authorization=None,resume=False):
    started=time.monotonic()
    output=Path(output).resolve()
    if scope==DISPOSABLE:safe_disposable(output)
    elif scope==CANDIDATE:
        from .authorization import require_generation
        _,plan=require_generation(authorization)
        subjects,splits=inventory()
        if subject not in subjects or split!=splits[key(subject)]:raise ValueError('Subject/split not authorized')
        if not output.is_relative_to(Path(plan['output'])/'subjects'):raise ValueError('Wrong candidate namespace')
    else:raise ValueError('Unknown generation scope')
    if output.exists():
        if not resume:raise FileExistsError('Create-only output; use explicit resume')
        from .verifier import inspect
        package=inspect(output,expected_scope=scope)
        request=package['request']
        if request['subject']!=subject or request['split']!=split:raise ValueError('Resume request changed')
        return dict(status='VERIFIED_EXISTING_NO_REEXECUTION',output=str(output),semantic_fingerprint=package['semantic_fingerprint'])
    output.mkdir(parents=True,exist_ok=False)
    from .dependencies import snapshot,implementation_snapshot
    identity=digest(dict(subject=subject,split=split,scope=scope,seed=POLICY['clean_generation_seed']))[:24]
    request=dict(schema_version=13,generator_version=VERSION,scope=scope,subject=subject,split=split,output=str(output),resources=POLICY,
        runtime_dependencies=snapshot(),implementation=implementation_snapshot(),
        run_id=('v11-production-candidate-v13-' if scope==CANDIDATE else 'v13-disposable-generator-')+identity)
    if authorization:request.update(authorization=str(Path(authorization).resolve()),authorization_sha256=sha(authorization))
    create(output/'subject_request.json',request)
    from .supervision import phase
    reports=[]
    for stage in ('prepare','build','learn','verify'):
        try:result=phase(request,stage,remaining=POLICY['whole_subject_seconds']-(time.monotonic()-started))
        except KeyboardInterrupt:result=dict(status='INTERRUPTED',label=None,metrics=None)
        except Exception as exc:result=dict(status='UNLABELLED_GENERATION_FAILURE',reason=str(exc),label=None,metrics=None)
        reports.append(dict(stage=stage,**result))
        if result['status']!='COMPLETED':
            failure=dict(status=result['status'],failed_stage=stage,label=None,metrics=None,stages=reports,
                automatic_retry=False,output=str(output))
            create(output/'generation_failure.json',failure)
            return failure
    from .verifier import inspect
    if time.monotonic()-started>POLICY['whole_subject_seconds']:
        failure=dict(status='TIMEOUT',failed_stage='publication',label=None,metrics=None,automatic_retry=False)
        create(output/'generation_failure.json',failure);return failure
    package=inspect(output,allow_incomplete_publication=True,expected_scope=scope)
    manifest=dict(schema_version=13,generator_version=VERSION,scope=scope,status='CANDIDATE_NOT_APPROVED',
        subject=key(subject),semantic_fingerprint=package['semantic_fingerprint'],
        source_receipt_sha256=sha(output/'source_receipt.json'),split_sha256=digest(split),
        generation_resources_sha256=digest(POLICY),artifacts=files(output),stages=reports,
        generation_runtime_seconds=time.monotonic()-started)
    create(output/'package_manifest.json',manifest)
    create(output/'package_completion.json',dict(status='VERIFIED_CANDIDATE_NOT_APPROVED',scope=scope,
        manifest_sha256=sha(output/'package_manifest.json'),production_dataset_approved=False))
    inspect(output,expected_scope=scope)
    return dict(status='COMPLETED_CANDIDATE_NOT_APPROVED',output=str(output),semantic_fingerprint=package['semantic_fingerprint'])


def dataset_entry(root):
    request=read(root/'subject_request.json');subject=request['subject'];build=read(root/'build_receipt.json')
    validation=read(root/'validation.json')
    return dict(family=subject['benchmark_family'],subject_id=subject['subject_identifier'],
        receipt=read(root/'source_receipt.json'),receipt_path=str(root/'source_receipt.json'),evidence=str(root/'evidence'),build=build.get('build_root'),
        validation=validation,validation_sha256=digest(validation),
        clean_reference_evidence=str(root/'verification/clean_reference_evidence.jsonl'),
        clean_reference_sha256=sha(root/'verification/clean_reference_evidence.jsonl'),
        artifacts=[dict(path=str(root/name),sha256=value) for name,value in files(root).items()])


def generate(authorization,*,resume=False):
    from .authorization import require_generation
    a,plan=require_generation(authorization)  # Before any output, even when resuming.
    output=Path(plan['output']).resolve();binding=dict(authorization_sha256=sha(authorization),plan_sha256=digest(plan))
    if output.exists():
        if not resume or read(output/'campaign_claim.json')!=binding:raise ValueError('Existing campaign differs; no silent retry')
    else:
        output.mkdir(parents=True,exist_ok=False);create(output/'campaign_claim.json',binding)
    subjects,splits=inventory();entries=[]
    for i,subject in enumerate(subjects):
        folder=output/'subjects'/('%03d-'%i+digest(key(subject))[:20])
        result=run_subject(subject,splits[key(subject)],folder,scope=CANDIDATE,authorization=authorization,resume=resume)
        append(output/'campaign_checkpoints.jsonl',dict(subject=key(subject),**result))
        if result['status'] not in ('COMPLETED_CANDIDATE_NOT_APPROVED','VERIFIED_EXISTING_NO_REEXECUTION'):
            return dict(status='STOPPED_UNLABELLED_NO_RETRY',subject=key(subject),result=result)
        entries.append(dataset_entry(folder))
    destination=output/'dataset_candidates_NOT_APPROVED.json'
    dataset=dict(schema_version=13,generator_version=VERSION,scope=CANDIDATE,status='INDEPENDENTLY_VERIFIED_CANDIDATES_NOT_APPROVED',
        subject_count=196,cohort_sha256=sha(COHORT),subjects=entries,production_dataset_approved=False,
        final_execution_authorized=False)
    if destination.exists():
        if not resume or read(destination)!=dataset:raise ValueError('Dataset changed')
    else:create(destination,dataset)
    return dict(status='CANDIDATES_COMPLETE_NOT_APPROVED',subject_count=196,manifest=str(destination))


def _main():
    parser=argparse.ArgumentParser();parser.add_argument('--authorization',required=True);parser.add_argument('--resume',action='store_true');parser.add_argument('--check',action='store_true')
    a=parser.parse_args()
    if a.check:
        from .authorization import require_generation
        _,plan=require_generation(a.authorization)
        print(json.dumps(dict(status='GENERATION_AUTHORIZATION_CHECKED_NO_OUTPUT_CREATED',plan=plan)));return
    result=generate(a.authorization,resume=a.resume);print(json.dumps(result))
    if result['status']!='CANDIDATES_COMPLETE_NOT_APPROVED':raise SystemExit(2)


def main():
    try:_main()
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print(json.dumps(dict(status='BLOCKED_OR_INVALID_INPUT',reason=str(exc),production_dataset_approved=False,final_execution_authorized=False)))
        raise SystemExit(2)


if __name__=='__main__':main()
