"""Reuse unchanged source mirror/build/learning/label checking in a fresh child."""
import traceback
from .common import *
from .authorization import require_generation
from . import VERSION
from tools.expanded_v13.resources import limits


def validate_request(r,stage):
    root=Path(r['output']).resolve()
    if r['scope']==DISPOSABLE:
        safe_disposable(root)
        if r['generator_version']!=VERSION:raise ValueError('Wrong disposable producer')
    elif r['scope']==CANDIDATE:
        auth=r.get('continuation_authorization',r.get('authorization'))
        _,plan=require_generation(auth)
        subjects,splits=inventory();indexed={key(s):s for s in subjects};identity=key(r['subject'])
        if identity not in indexed or r['subject']!=indexed[identity] or r['split']!=splits[identity]:
            raise ValueError('Unapproved/deferred subject or changed retained split')
        if r['generator_version'] in ('14.0.0','15.0.0'):
            if stage!='external_verify':raise ValueError('Preserved producer is read-only')
            from .verifier import inspect
            inspect(root,authorization=auth)
        elif r['generator_version']==VERSION:
            from .continue_generation import subject_folder
            if root!=subject_folder(plan,subjects.index(indexed[identity]),indexed[identity]) or list(identity) not in plan['remaining']:
                raise ValueError('Wrong new package namespace or reused subject regeneration')
            if sha(r['authorization'])!=r['authorization_sha256']:raise ValueError('Authorization changed')
        else:raise ValueError('Unsupported producer')
    else:raise ValueError('Unsupported evidence scope')
    return root


def main(path,stage):
    r=strict_read(path);limits(r['stage_seconds'],r['resources']);output=validate_request(r,stage)
    target=Path(r['audit_output']) if stage=='external_verify' else output
    try:
        if stage=='prepare':
            from tools.expanded_v13.mirror import prepare
            from tools.expanded_v7.packaging import source_input
            receipt=prepare(r['subject'],r['split'],output/'sources');create(output/'source_receipt.json',receipt)
            create(output/'validation.json',[dict(input=list(source_input(x)),label=x['label'].capitalize()) for x in r['split']['validation']])
            result=dict(status='PREPARED',training_count=len(receipt['training_inputs']),validation_count=len(receipt['validation_inputs']))
        elif stage=='build':
            from tools.expanded_v13.build import build
            result=build(r['subject'],read(output/'source_receipt.json'),output/'build',r['resources']);create(output/'build_receipt.json',result)
        elif stage=='learn':
            from tools.expanded_v13.worker import learn
            from .domain_guard import guarded_executions
            with guarded_executions():result=learn(r)
        elif stage in ('verify','external_verify'):
            from .verifier import inspect
            from tools.expanded_v13.verifier import execute_independently
            from tools.expanded_v16.noise_recording import record_noise
            from .domain_guard import guarded_executions
            package=inspect(output,allow_incomplete_publication=stage=='verify',expected_scope=r['scope'],authorization=r.get('continuation_authorization'))
            destination=output/'verification' if stage=='verify' else target/'executions'
            with record_noise(destination),guarded_executions():
                result=execute_independently(package,destination,r['resources'])
        else:raise ValueError('Unknown stage')
        create(target/(stage+'_worker_result.json'),dict(status='COMPLETED',result=result))
    except BaseException as exc:
        detail=getattr(exc,'record',{})
        status='TIMEOUT' if detail.get('status')=='TIMEOUT' else 'INTERRUPTED' if isinstance(exc,KeyboardInterrupt) else 'UNLABELLED_GENERATION_FAILURE'
        (target/(stage+'_traceback.log')).write_text(traceback.format_exc())
        noise_path=(output/'verification' if stage=='verify' else target/'executions')/'noise_replay_status.json'
        noise=read(noise_path) if stage in ('verify','external_verify') and noise_path.exists() else dict(status='NOT_STARTED_DUE_TO_EARLIER_FAILURE',planned=90,verified=0,remaining=90)
        create(target/(stage+'_worker_result.json'),dict(status=status,label=None,metrics=None,error_type=type(exc).__name__,reason=str(exc),execution=detail,noise_verification=noise))
        raise


if __name__=='__main__':main(__import__('sys').argv[1],__import__('sys').argv[2])
