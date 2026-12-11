"""Independent schema/hash/label verification. Never repairs evidence or trains OD."""
import argparse
from .common import *

MANDATORY=('context.json','manifest.json','evidence.jsonl','provenance.jsonl','online_noise.jsonl',
    'complete_oracle.json','instrumentation.json','upstream_predictions.jsonl','program_executions.jsonl','generation_request.json')


def semantic_fingerprint(e):
    from string_isonoise.io import evidence_rows,json_value
    return digest(dict(T=json_value(evidence_rows(e.T)),f=list(e.context.f),fmin=e.context.fmin,
        allowed_characters=e.metadata.get('allowed_characters'),provenance=json_value(e.provenance),
        generator_commit=e.metadata['grammar2fix_commit']))


def inspect(directory,*,allow_incomplete_publication=False,expected_scope=CANDIDATE):
    root=Path(directory).resolve();request=strict_read(root/'subject_request.json')
    if request['scope']!=expected_scope:raise ValueError('Disposable/synthetic evidence cannot be production evidence')
    if expected_scope not in (CANDIDATE,DISPOSABLE):raise ValueError('Unsupported evidence scope')
    if expected_scope==DISPOSABLE:safe_disposable(root)
    else:
        from .authorization import require_generation
        a,plan=require_generation(request['authorization'])
        if sha(request['authorization'])!=request['authorization_sha256']:raise ValueError('Authorization fingerprint changed')
        if root!=Path(request['output']).resolve():raise ValueError('A copied package is not fresh production provenance')
        if not root.is_relative_to(Path(plan['output'])/'subjects'):raise ValueError('Wrong production provenance namespace')
        subjects,splits=inventory();mapping={key(s):s for s in subjects};identity=key(request['subject'])
        if request['subject']!=mapping.get(identity) or request['split']!=splits[identity]:raise ValueError('Unapproved subject/source/split')
    from .resources import validate
    validate(request['resources'])
    from tools.expanded_v7.packaging import verify_split,verify_mirror,validate_generated_evidence,source_input
    checked=verify_split(request['subject'],request['split'])
    receipt=strict_read(root/'source_receipt.json');verify_mirror(receipt)
    if receipt['subject_source']!=request['subject'] or receipt['subject_identifier']!=request['subject']['subject_identifier']:
        raise ValueError('Mirror belongs to another subject')
    if set(checked['training'])!={tuple(x) for x in receipt['training_inputs']} or tuple(receipt['protected_seed'])!=checked['protected_seed']:
        raise ValueError('Wrong protected seed/training identities')
    if set(checked['validation'])!={tuple(x) for x in receipt['validation_inputs']}:raise ValueError('Wrong held-out identities')
    evidence=root/'evidence'
    for name in MANDATORY:
        if not (evidence/name).is_file():raise ValueError('Missing evidence artifact '+name)
    for name in MANDATORY:
        if name.endswith('.json'):strict_read(evidence/name)
        else:rows(evidence/name)
    observations=rows(evidence/'evidence.jsonl')
    identities=[tuple(x['input']) for x in observations]
    if len(identities)!=len(set(identities)):raise ValueError('Duplicate evidence observations')
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    from string_isonoise.models import Label
    e=load_evidence(evidence)
    validate_generated_evidence(evidence,receipt)
    if e.metadata['run_id']!=request['run_id']:raise ValueError('Wrong generation run identity')
    prefix='v11-production-candidate-v13-' if expected_scope==CANDIDATE else 'v13-disposable-generator-'
    if not e.metadata['run_id'].startswith(prefix):raise ValueError('Old/disposable provenance is not fresh candidate evidence')
    if e.manifest['online_rate']!=0 or e.manifest['injected_mistakes']!=0:raise ValueError('Training evidence is not clean')
    if any(row['injected_now'] or row['returned_mistake'] or row['true_label']!=row['recorded_label'] for row in rows(evidence/'online_noise.jsonl')):
        raise ValueError('Corrupted or inconsistent recorded learning label')
    programs=rows(evidence/'program_executions.jsonl')
    if any(row['status']!='RETURNED' or tuple(row['input']) in set(checked['validation']) for row in programs):
        raise ValueError('Unlabelled generation outcome or training/validation query collision')
    values={}
    for row in programs:
        if row['value_sha256']!=digest(row['value']):raise ValueError('Raw output fingerprint mismatch')
        values.setdefault((tuple(row['input']),row['role']),[]).append(row['value'])
    for x,truth in e.T.items():
        buggy=values.get((x,'buggy'));golden=values.get((x,'golden'))
        if not buggy or not golden:raise ValueError('No raw buggy/reference evidence for a clean label')
        if any(v!=buggy[0] for v in buggy) or any(v!=golden[0] for v in golden):raise ValueError('Nondeterministic generation output')
        observed=Label.PASS if buggy[0]==golden[0] else Label.FAIL
        if observed is not truth:raise ValueError('Clean label contradicts saved raw behaviour')
    validation=strict_read(root/'validation.json')
    actual={tuple(row['input']):row['label'] for row in validation}
    expected={source_input(row):Label.PASS.value if row['label'].upper()=='PASS' else Label.FAIL.value for row in request['split']['validation']}
    if actual!=expected or len(actual)!=len(validation) or set(actual)&set(e.T):raise ValueError('Invalid validation labels/membership/leakage')
    if set(actual.values())!={Label.PASS.value,Label.FAIL.value}:raise ValueError('Validation class support missing')
    if not allow_incomplete_publication:
        completion=strict_read(root/'package_completion.json');manifest=strict_read(root/'package_manifest.json')
        if completion['status']!='VERIFIED_CANDIDATE_NOT_APPROVED' or completion['scope']!=expected_scope:raise ValueError('Incomplete or failed package')
        if completion['manifest_sha256']!=sha(root/'package_manifest.json'):raise ValueError('Package manifest changed')
        observed_files=files(root);observed_files.pop('package_completion.json');observed_files.pop('package_manifest.json')
        if observed_files!=manifest['artifacts']:raise ValueError('Package files/hash/membership changed')
        if manifest['semantic_fingerprint']!=semantic_fingerprint(e):raise ValueError('Evidence reconstruction fingerprint mismatch')
        from .noise_contract import verify_noise
        verify_noise(e,subject=request['subject']['subject_identifier'],saved=strict_read(root/'verification/all_90_noise_replay.json'))
        audit=rows(root/'verification/clean_reference_evidence.jsonl')
        if len(audit)!=len(e.T) or len({tuple(x['input']) for x in audit})!=len(audit):raise ValueError('Incomplete independent audit')
        for row in audit:
            x=tuple(row['input'])
            if row['recorded_label']!=e.T[x].value:raise ValueError('Independent audit label mismatch')
            pairs=row['independent_executions']
            if len(pairs)!=request['resources']['independent_repeats']:raise ValueError('Independent repeats missing')
            first=pairs[0]
            if any(p['buggy']!=first['buggy'] or p['golden']!=first['golden'] for p in pairs):raise ValueError('Unstable independent outcomes')
            reconstructed=Label.PASS.value if first['buggy']==first['golden'] else Label.FAIL.value
            if reconstructed!=e.T[x].value or row['observed_label']!=reconstructed:raise ValueError('Independent raw outcomes do not establish label')
    return dict(root=root,request=request,receipt=receipt,evidence=e,validation=validation,
        build=strict_read(root/'build_receipt.json'),semantic_fingerprint=semantic_fingerprint(e))


def execute_independently(package,destination,policy):
    """Fresh raw executions; compares outputs independently of generation status flags."""
    from .runtime import RawExecutions
    from tools.expanded_v7.packaging import source_input
    from string_isonoise.models import Label
    destination=Path(destination);destination.mkdir(parents=True,exist_ok=False)
    # All labels are rechecked using fresh program processes. No learner is called.
    backend=RawExecutions(package['request']['subject'],package['receipt'],package['build'],policy,
        lambda row:append(destination/'raw_independent_executions.jsonl',row))
    evidence=package['evidence'];initial={source_input(x):x['label'].upper() for x in package['request']['split']['training']}
    validation={tuple(x['input']):x['label'] for x in package['validation']}
    values=sorted(set(evidence.T)|set(initial)|set(validation));labels={};outcomes={}
    for x in values:
        executions=[]
        for _ in range(policy['independent_repeats']):
            buggy=backend.execute('buggy',x);golden=backend.execute('golden',x)
            executions.append(dict(buggy=buggy,golden=golden))
        first=executions[0]
        if any(p!=first for p in executions):raise ValueError('Independent repeated outputs are unstable')
        label=Label.PASS if first['buggy']==first['golden'] else Label.FAIL
        if x in initial and label.value.upper()!=initial[x]:raise ValueError('Original training-label disagreement')
        if x in validation and label.value!=validation[x]:raise ValueError('Independent held-out label disagreement')
        if x in evidence.T and label is not evidence.T[x]:raise ValueError('Independent clean-label disagreement')
        row=dict(input=list(x),input_sha256=digest(list(x)),status='MATCH',observed_label=label.value,
            recorded_label=evidence.T[x].value if x in evidence.T else validation.get(x,label.value),
            independent_executions=executions)
        append(destination/'all_input_checks.jsonl',row)
        if x in evidence.T:append(destination/'clean_reference_evidence.jsonl',row)
        labels[x]=label;outcomes[x]=executions
    if labels[evidence.context.f] is not Label.FAIL:raise ValueError('Protected seed does not independently fail')
    from .noise_contract import verify_noise
    noise=verify_noise(evidence,subject=package['request']['subject']['subject_identifier'])
    create(destination/'all_90_noise_replay.json',noise)
    result=dict(status='INDEPENDENT_EXECUTION_VERIFIED',evidence_count=len(evidence.T),
        validation_count=len(validation),source_training_count=len(initial),
        semantic_fingerprint=package['semantic_fingerprint'],raw_execution_log_sha256=sha(destination/'raw_independent_executions.jsonl'),
        noise_manifests_checked=noise['units_checked'],production_dataset_approved=False)
    create(destination/'verification_receipt.json',result)
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('directory');parser.add_argument('--disposable',action='store_true')
    parser.add_argument('--reexecute-output',required=True);a=parser.parse_args()
    try:
        package=inspect(a.directory,expected_scope=DISPOSABLE if a.disposable else CANDIDATE)
        from .supervision import phase
        report=phase(package['request'],'external_verify',Path(a.reexecute_output))
        print(json.dumps(report))
        if report['status']!='COMPLETED':raise SystemExit(2)
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print(json.dumps(dict(status='FAIL_CLOSED',reason=str(exc),production_dataset_approved=False)))
        raise SystemExit(2)


if __name__=='__main__':main()
