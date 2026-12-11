"""One bounded generation stage in a fresh child. No final-condition entry point."""
import shutil
import traceback
from .common import *
from .resources import limits


def validate_request(request):
    root=Path(request['output']).resolve()
    if request['scope']==DISPOSABLE:safe_disposable(root)
    elif request['scope']==CANDIDATE:
        from .authorization import require_generation
        a,plan=require_generation(request['authorization'])
        if sha(request['authorization'])!=request['authorization_sha256']:raise ValueError('Generation authorization changed')
        if not root.is_relative_to(Path(plan['output']).resolve()/'subjects'):raise ValueError('Unsafe candidate subject path')
        subjects,splits=inventory();mapping={key(s):s for s in subjects};identity=key(request['subject'])
        if identity not in mapping or request['subject']!=mapping[identity] or request['split']!=splits[identity]:
            raise ValueError('Request differs from exact authorized subject/split')
    else:raise ValueError('Unsupported generation scope')
    return root


def learn(r):
    from tools.expanded_v7.packaging import verify_mirror,validate_generated_evidence,source_input
    from string_isonoise.grammar2fix.dfa_adapter import upstream_root,verify_upstream
    from .runtime import RawExecutions,UnlabelledExecution
    output=Path(r['output']);receipt=read(output/'source_receipt.json');verify_mirror(receipt)
    build=read(output/'build_receipt.json');evidence=output/'evidence';evidence.mkdir(exist_ok=False)
    phase=['INITIAL_TRAINING_PRECHECK']
    def sink(row):append(evidence/'program_executions.jsonl',dict(row,stage=phase[0]))
    backend=RawExecutions(r['subject'],receipt,build,r['resources'],sink,heldout=receipt['validation_inputs'])
    for case in r['split']['training']:
        x=source_input(case);bug=backend.execute('buggy',x);gold=backend.execute('golden',x)
        observed='PASS' if bug==gold else 'FAIL'
        append(evidence/'initial_training_checks.jsonl',dict(input=list(x),recorded_label=case['label'],observed_label=observed))
        if observed!=case['label'].upper():raise ValueError('Approved original training label disagrees with independent behaviour')
    upstream=upstream_root();verify_upstream(upstream)
    work=output/'upstream_work'
    shutil.copytree(upstream,work,ignore=shutil.ignore_patterns('.git','__pycache__','results'))
    settings=dict(subject=r['subject']['subject_identifier'],benchmark_type='QuixBugs' if r['subject']['benchmark_family']=='QuixBugs' else family_type(r['subject']),
        benchmark=receipt['mirror_root'],output=str(evidence),seed=r['resources']['clean_generation_seed'],
        run_id=r['run_id'],timeout=r['resources']['learning_seconds'],oracle_timeout=r['resources']['direct_oracle_seconds'],
        c_kill_grace_seconds=r['resources']['c_kill_grace_seconds'],c_build_root=build.get('build_root'),
        f=receipt['protected_seed'],online_rate=0.0,noise_seed=None,allowed_characters=None,working_copy=str(work),
        generation_scope=r['scope'],generation_resources_sha256=digest(r['resources']))
    create(evidence/'generation_request.json',{k:v for k,v in settings.items() if k!='working_copy'})
    phase[0]='CLEAN_LEARNING'
    if r['subject']['benchmark_family']=='QuixBugs':
        import string_isonoise.grammar2fix.baseline_worker as original
        previous=original.QuixBugsOracle
        class PythonOracle:
            def __init__(self,*a,**kw):self.subject=r['subject']['subject_identifier']
            def run(self,role,value):return 'returned',backend.execute(role,tuple(value))
        original.QuixBugsOracle=PythonOracle
        try:original.run(settings)
        finally:original.QuixBugsOracle=previous
    else:
        import string_isonoise.grammar2fix.c_baseline_worker as original
        previous=original.CProgramTrustedOracle
        class COracle:
            def __init__(self,*a,**kw):pass
            def run(self,role,value):return backend.execute(role,tuple(value))
        original.CProgramTrustedOracle=COracle
        try:original.run(settings)
        finally:original.CProgramTrustedOracle=previous
    if backend.failed:raise ValueError('A program failure occurred; generation cannot be complete')
    return validate_generated_evidence(evidence,receipt)


def main(path,stage):
    r=strict_read(path);limits(r['stage_seconds'],r['resources']);output=validate_request(r)
    result_root=Path(r['audit_output']) if stage=='external_verify' else output
    try:
        if stage=='prepare':
            from .mirror import prepare
            receipt=prepare(r['subject'],r['split'],output/'sources')
            create(output/'source_receipt.json',receipt)
            from tools.expanded_v7.packaging import source_input
            from string_isonoise.models import Label
            val=[dict(input=list(source_input(x)),label=Label.PASS.value if x['label'].upper()=='PASS' else Label.FAIL.value) for x in r['split']['validation']]
            create(output/'validation.json',val);result=dict(status='PREPARED',training_count=len(receipt['training_inputs']),validation_count=len(val))
        elif stage=='build':
            from .build import build
            result=build(r['subject'],read(output/'source_receipt.json'),output/'build',r['resources'])
            create(output/'build_receipt.json',result)
        elif stage=='learn':result=learn(r)
        elif stage=='verify':
            from .verifier import inspect,execute_independently
            package=inspect(output,allow_incomplete_publication=True,expected_scope=r['scope'])
            result=execute_independently(package,output/'verification',r['resources'])
        elif stage=='external_verify':
            from .verifier import inspect,execute_independently
            package=inspect(output,expected_scope=r['scope'])
            result=execute_independently(package,result_root/'executions',r['resources'])
        else:raise ValueError('Unknown stage')
        create(result_root/(stage+'_worker_result.json'),dict(status='COMPLETED',result=result))
    except BaseException as exc:
        from .runtime import UnlabelledExecution
        detail=getattr(exc,'record',{})
        status='TIMEOUT' if detail.get('status')=='TIMEOUT' else 'INTERRUPTED' if isinstance(exc,KeyboardInterrupt) else 'UNLABELLED_GENERATION_FAILURE'
        (result_root/(stage+'_traceback.log')).write_text(traceback.format_exc())
        create(result_root/(stage+'_worker_result.json'),dict(status=status,label=None,metrics=None,error_type=type(exc).__name__,reason=str(exc),execution=detail))
        raise


if __name__=='__main__':main(sys.argv[1],sys.argv[2])
