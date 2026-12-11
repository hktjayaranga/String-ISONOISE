"""Fail-closed local researcher review; never creates approval evidence."""
import datetime
from .common import *
from tools.expanded_v16.authorization import require_generation as inherited_generation, implementation_snapshot as previous_implementation
from tools.expanded_v13.dependencies import snapshot


def implementation_snapshot():
    return sorted(previous_implementation()+[dict(path=str(p.resolve()),sha256=sha(p))
        for p in sorted(Path(__file__).parent.glob('*.py'))],key=lambda r:r['path'])


def expected_configuration():
    return dict(authorization_mode='LOCAL_RESEARCHER_REVIEW',generator_version=VERSION,subject_count=TOTAL,
        scientific_bindings={k:dict(path=str(OUT/v),sha256=sha(OUT/v)) for k,v in SCIENCE_FILES.items()},
        generation_bindings={k:dict(path=str(OUT/v),sha256=sha(OUT/v)) for k,v in dict(
            implementation='generator_implementation_16_1_0.json',dependencies='runtime_dependencies_16_1_0.json',
            resources='generation_resources_UNCHANGED.json').items()},
        prior_approval=dict(path=str(PRIOR_AUTH),sha256=sha(PRIOR_AUTH)),final_execution_authorized=False)


def validate_review(record):
    required={'schema_version','configuration','configuration_sha256','decisions','generation_approval','researcher'}
    if set(record)!=required or type(record['schema_version']) is not int or record['schema_version']!=18:raise ValueError('Malformed approval schema')
    if record['configuration']!=expected_configuration() or record['configuration_sha256']!=digest(record['configuration']):raise ValueError('Changed exact scientific/generator bindings')
    if type(record['configuration']['subject_count']) is not int or record['configuration']['final_execution_authorized'] is not False:raise ValueError('Invalid cohort/final authorization types')
    if not isinstance(record['decisions'],list) or len(record['decisions'])!=3:raise ValueError('Exactly D1/D2/D6 required')
    for row,expected in zip(record['decisions'],decisions()):
        if set(row)!={'id','choice','status'} or any(row[k]!=expected[k] for k in ('id','choice')):raise ValueError('Different decision')
        if row['status']!='APPROVED':raise ValueError(row['id']+' amendment is pending')
    if record['generation_approval']!='APPROVED':raise ValueError('Generator/resources/output approval pending')
    r=record['researcher']
    if not isinstance(r,dict) or set(r)!={'name','reviewed_on','confirmation'}:raise ValueError('Malformed researcher review')
    if not isinstance(r['name'],str) or not r['name'].strip() or r['confirmation']!=CONFIRMATION:raise ValueError('Explicit researcher review missing')
    if not isinstance(r['reviewed_on'],str) or datetime.date.fromisoformat(r['reviewed_on']).isoformat()!=r['reviewed_on']:raise ValueError('Invalid review date')


def verify_inputs():
    subjects,splits,deferred,domains=derive_science()
    actual,actual_splits=inventory()
    if actual!=subjects or [actual_splits[key(s)] for s in subjects]!=splits:raise ValueError('Not the exact adjudicated cohort/split amendment')
    if strict_read(OUT/SCIENCE_FILES['domains'])['subjects']!=domains:raise ValueError('Source-domain policy drift')
    if len({(s['buggy_sha256'],s['golden_sha256'],s['original_suite_sha256']) for s in subjects})!=CONFIGURATIONS:raise ValueError('Configuration count changed')
    from tools.expanded_v7.packaging import verify_split,source_input
    for s,split in zip(subjects,splits):
        verify_split(s,split)
        if s['subject_identifier'] in domains:
            if any(not source_domain(source_input(r),domains[s['subject_identifier']]) for r in split['training']+split['validation']):raise ValueError('Unsafe approved input in retained buffer case')
    original=strict_read(previous.OUT/previous.SCIENCE_FILES['unit_manifest'])['units']
    expected=[u for u in original if (u['family'],u['subject_id']) not in deferred]
    units=strict_read(OUT/SCIENCE_FILES['unit_manifest'])['units']
    if units!=expected or len(units)!=TOTAL*90 or len({u['unit_id'] for u in units})!=TOTAL*90:raise ValueError('Changed seed/rate/parameter/unit plan')
    if strict_read(OUT/SCIENCE_FILES['analysis_policy'])!=dict(strict_read(previous.OUT/previous.SCIENCE_FILES['analysis_policy']),population=TOTAL,configurations=CONFIGURATIONS):raise ValueError('Analysis policy changed beyond denominators')
    noise=strict_read(OUT/SCIENCE_FILES['noise_plan'])
    if noise['base_seeds']!=[101*i for i in range(1,31)] or noise['requested_rates']!=[.05,.1,.2] or noise['planned_assignments']!=TOTAL*90:raise ValueError('Noise grid changed')
    return subjects,actual_splits


def verify_preservation():
    saved=strict_read(OUT/'prior_state_snapshot.json')
    for path,value in saved['files'].items():
        if not Path(path).is_file() or sha(path)!=value:raise ValueError('Preserved evidence changed: '+path)
    for path,expected in saved['campaigns'].items():
        if files(path)!=expected:raise ValueError('Prior campaign membership/hash changed')
    if strict_read(OUT/'continuation_plan_PENDING.json')!=expected_plan():raise ValueError('Continuation plan changed')
    return expected_plan()


def require_generation(path):
    record=strict_read(path);validate_review(record)
    inherited_generation(PRIOR_AUTH)
    verify_inputs();plan=verify_preservation()
    bindings=record['configuration']['generation_bindings']
    if strict_read(bindings['implementation']['path'])!=implementation_snapshot():raise ValueError('Implementation changed')
    if strict_read(bindings['dependencies']['path'])!=snapshot():raise ValueError('Dependencies changed')
    from tools.expanded_v13.resources import validate
    validate(strict_read(bindings['resources']['path']))
    old=strict_read(PRIOR_AUTH)['configuration']['generation_bindings']['resources']
    if bindings['resources']['sha256']!=old['sha256']:raise ValueError('Generation resources changed')
    return record,plan
