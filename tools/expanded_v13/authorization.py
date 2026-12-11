"""Read-only local researcher approval gate; the canonical proposal stays pending.

Protects against accidental execution and stale inputs, not malicious local edits
or impersonation. Only the researcher may complete the real approval record.
"""
from .common import *


def verify_baseline():
    if sha(CANONICAL)!=CANONICAL_SHA:raise ValueError('Canonical V12 approval record changed')
    record=read(CANONICAL);checked=[]
    for name,b in record['bindings'].items():
        if b.get('path'):
            if sha(b['path'])!=b['sha256']:raise ValueError('Changed V12 policy: '+name)
            checked.append(name)
    for row in read(record['bindings']['implementation']['path']):
        if sha(row['path'])!=row['sha256']:raise ValueError('Frozen implementation changed')
    for d in record['decisions']:
        for e in d.get('supporting_artifacts',[])+d.get('v11_supporting_artifacts',[]):
            if sha(e['path'])!=e['sha256']:raise ValueError('Scientific supporting evidence changed')
    from tools.expanded_v9.controller import verify_source
    from tools.expanded_v7.packaging import verify_split,source_input
    from string_isonoise.grammar2fix.serialization import Serialization
    subjects,splits=inventory()
    bound=read(record['bindings']['input_fingerprints']['path'])['subjects']
    indexed={(r['family'],r['subject_id']):r for r in bound}
    if len(indexed)!=196 or set(indexed)!={key(s) for s in subjects}:raise ValueError('Input fingerprint population differs')
    for s in subjects:
        verify_source(s);verify_split(s,splits[key(s)])
        codec=Serialization(len(source_input(splits[key(s)]['protected_failing_input'])))
        for row in indexed[key(s)]['input_observations']:
            x=source_input(row['source_row'])
            if list(x)!=row['input'] or digest(list(x))!=row['identity_sha256'] or codec.serialize(x)!=row['serialized_input'] or digest(row['source_row'])!=row['source_row_sha256']:
                raise ValueError('Changed original input/serialization/provenance')
    return record,checked


# This is a local review convention, not an identity-authentication boundary.
# No command here creates approvals, enrolls keys, or edits the review record.
CONFIRMATION='I approve D1-D7 and candidate generation only.'
PENDING='PENDING_RESEARCHER_APPROVAL'


def _exact_keys(value, expected, name):
    if not isinstance(value,dict) or set(value)!=set(expected):
        raise ValueError('Malformed '+name+' fields')


def validate_review(a,canonical):
    """Check the human-edited decisions without modifying their stored values."""
    import datetime
    _exact_keys(a,('schema_version','configuration','configuration_sha256','decisions',
        'generation_approval','researcher'),'local approval record')
    if type(a['schema_version']) is not int or a['schema_version']!=14:
        raise ValueError('Wrong local approval schema')
    c=a['configuration']
    _exact_keys(c,('authorization_mode','canonical_scientific_record_sha256','generator_version',
        'subject_count','cohort_sha256','scientific_bindings','generation_bindings',
        'final_execution_authorized'),'approval configuration')
    if c['authorization_mode']!='LOCAL_RESEARCHER_REVIEW':raise ValueError('Wrong approval mode')
    if c['canonical_scientific_record_sha256']!=CANONICAL_SHA:raise ValueError('Wrong scientific proposal identity')
    if a['configuration_sha256']!=digest(c):raise ValueError('Approval configuration fingerprint changed')
    from . import VERSION
    if c['generator_version']!=VERSION:raise ValueError('Wrong generator version')
    if type(c['subject_count']) is not int or c['subject_count']!=196 or c['cohort_sha256']!=sha(COHORT):
        raise ValueError('Different generation population')
    if c['final_execution_authorized'] is not False:raise ValueError('Generation approval cannot authorize final units')
    expected={name:dict(path=b['path'],sha256=b['sha256']) for name,b in canonical['bindings'].items() if b.get('path')}
    if c['scientific_bindings']!=expected:raise ValueError('Scientific bindings differ from the exact canonical proposal')
    decisions=a['decisions']
    if not isinstance(decisions,list) or len(decisions)!=7:raise ValueError('Exactly D1-D7 are required')
    for actual,proposed in zip(decisions,canonical['decisions']):
        _exact_keys(actual,('id','choice','status'),'scientific decision')
        if actual['id']!=proposed['id'] or actual['choice']!=proposed['recommended_option']:
            raise ValueError('Different, missing or duplicate scientific decision')
        if actual['status']!='APPROVED':raise ValueError(actual['id']+' is pending or not approved')
    if a['generation_approval']!='APPROVED':raise ValueError('Candidate generation is pending or not approved')
    researcher=a['researcher']
    _exact_keys(researcher,('name','reviewed_on','confirmation'),'researcher review')
    if not isinstance(researcher['name'],str) or not researcher['name'].strip():
        raise ValueError('Researcher must record their name')
    day=researcher['reviewed_on']
    if not isinstance(day,str):raise ValueError('Researcher must record review date as YYYY-MM-DD')
    try:date=datetime.date.fromisoformat(day)
    except ValueError as exc:raise ValueError('Invalid researcher review date') from exc
    if date.isoformat()!=day:raise ValueError('Use YYYY-MM-DD review date')
    if researcher['confirmation']!=CONFIRMATION:raise ValueError('Explicit researcher confirmation is pending')
    return c


def verify_generation_bindings(c):
    """Reconstruct implementation/dependency identities rather than trust flags."""
    bindings=c['generation_bindings']
    _exact_keys(bindings,('generator_implementation','generation_resources','dependencies','generation_plan'),'generation bindings')
    for name,b in bindings.items():
        _exact_keys(b,('path','sha256'),name)
        if not b['path'] or sha(b['path'])!=b['sha256']:raise ValueError('Changed or missing '+name)
    from .dependencies import implementation_snapshot,snapshot
    if strict_read(bindings['generator_implementation']['path'])!=implementation_snapshot():
        raise ValueError('Generator implementation or reused dependency files changed')
    from .resources import validate,POLICY
    validate(strict_read(bindings['generation_resources']['path']))
    if strict_read(bindings['dependencies']['path'])!=snapshot():raise ValueError('Generation runtime/dependencies changed')
    plan=strict_read(bindings['generation_plan']['path'])
    expected_keys=('schema_version','scope','status','subject_count','cohort','cohort_sha256',
        'split','split_sha256','output','seed','max_concurrent_subjects','order','resume',
        'expected_dataset_manifest','final_execution_authorized')
    _exact_keys(plan,expected_keys,'generation plan')
    expected=dict(schema_version=14,scope=CANDIDATE,status='PROPOSED_PENDING_RESEARCHER_APPROVAL',
        subject_count=196,cohort=str(COHORT),cohort_sha256=sha(COHORT),split=str(SPLIT),split_sha256=sha(SPLIT),
        output=plan['output'],seed=POLICY['clean_generation_seed'],max_concurrent_subjects=POLICY['max_concurrent_subjects'],
        order='Exact cohort manifest order',resume='Only verified complete packages; incomplete/failed claim stops without replay',
        expected_dataset_manifest='dataset_candidates_NOT_APPROVED.json',final_execution_authorized=False)
    if plan!=expected or type(plan['subject_count']) is not int or type(plan['seed']) is not int:
        raise ValueError('Different complete generation plan or input/split/resource policy')
    output=Path(plan['output']).resolve()
    base=ROOT/'data/expanded-production-candidates-v11'
    if not output.is_relative_to(base) or output==base or str(output)!=plan['output']:
        raise ValueError('Unsafe candidate production destination')
    return plan


def require_generation(path):
    canonical,_=verify_baseline()
    a=strict_read(path)
    c=validate_review(a,canonical)
    return a,verify_generation_bindings(c)
