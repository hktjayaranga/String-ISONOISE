"""Strict local approval, exact subset deltas and preserved producer bindings."""
import datetime
from .common import *
from . import VERSION
from tools.expanded_v13.authorization import require_generation as prior_require_generation
from tools.expanded_v13.dependencies import implementation_snapshot as old_implementation_snapshot
from tools.expanded_v13.dependencies import snapshot


def implementation_snapshot():
    rows=old_implementation_snapshot()
    rows += [dict(path=str(p.resolve()),sha256=sha(p)) for p in sorted(Path(__file__).parent.glob('*.py'))]
    return sorted(rows,key=lambda r:r['path'])


def keys(value,names,where):
    if not isinstance(value,dict) or set(value)!=set(names):raise ValueError('Malformed '+where)


def scientific_bindings():
    names=dict(SCIENCE_FILES,amendment='SCIENTIFIC_AMENDMENT_PENDING.md',
        preservation='prior_state_snapshot.json',continuation='continuation_plan_PENDING.json',deferrals='deferrals_PENDING.json')
    return {name:dict(path=str(OUT/file),sha256=sha(OUT/file)) for name,file in names.items()}


def expected_configuration():
    return dict(authorization_mode='LOCAL_RESEARCHER_REVIEW',generator_version=VERSION,
        subject_count=195,scientific_bindings=scientific_bindings(),
        prior_approval=dict(path=str(PRIOR_AUTH),sha256=sha(PRIOR_AUTH)),
        generation_bindings={name:dict(path=str(OUT/file),sha256=sha(OUT/file)) for name,file in
            dict(implementation='generator_implementation_15_0_0.json',
                 dependencies='runtime_dependencies_15_0_0.json',
                 resources='generation_resources_UNCHANGED.json').items()},
        final_execution_authorized=False)


def validate_review(a):
    keys(a,('schema_version','configuration','configuration_sha256','decisions',
            'generation_approval','researcher'),'approval record')
    if type(a['schema_version']) is not int or a['schema_version']!=15:raise ValueError('Wrong approval schema')
    if a['configuration']!=expected_configuration() or a['configuration_sha256']!=digest(a['configuration']):
        raise ValueError('Different exact amendment, implementation or output bindings')
    if type(a['configuration']['subject_count']) is not int or a['configuration']['final_execution_authorized'] is not False:
        raise ValueError('Candidate approval cannot authorize final execution')
    if not isinstance(a['decisions'],list) or len(a['decisions'])!=3:raise ValueError('Exactly D1/D2/D6 amendments required')
    for actual,expected in zip(a['decisions'],decisions()):
        keys(actual,('id','choice','status'),'amendment decision')
        if any(actual[k]!=expected[k] for k in ('id','choice')):raise ValueError('Different amendment choice or duplicate decision')
        if actual['status']!='APPROVED':raise ValueError(actual['id']+' amendment is pending')
    if a['generation_approval']!='APPROVED':raise ValueError('New implementation/resources/output approval pending')
    r=a['researcher'];keys(r,('name','reviewed_on','confirmation'),'researcher')
    if not isinstance(r['name'],str) or not r['name'].strip():raise ValueError('Researcher name missing')
    if not isinstance(r['reviewed_on'],str):raise ValueError('Researcher review date missing')
    try:day=datetime.date.fromisoformat(r['reviewed_on'])
    except ValueError as e:raise ValueError('Invalid review date') from e
    if day.isoformat()!=r['reviewed_on'] or r['confirmation']!=CONFIRMATION:raise ValueError('Explicit researcher confirmation missing')


def verify_preservation():
    saved=strict_read(OUT/'prior_state_snapshot.json')
    for path,value in saved['files'].items():
        if not Path(path).is_file() or sha(path)!=value:raise ValueError('Prior evidence changed: '+path)
    if files(PRIOR_ROOT)!=saved['campaign_files']:raise ValueError('Prior campaign membership/hash changed')
    # No input or source from the formally deferred subject may be generated.
    plan=strict_read(OUT/'continuation_plan_PENDING.json')
    if plan!=expected_plan():raise ValueError('Changed reuse/remaining/output/continuation policy')
    if Path(plan['output']).resolve()!=OUTPUT:raise ValueError('Symlinked/changed output namespace')
    return plan


def verify_inputs():
    from tools.expanded_v7.packaging import verify_split
    for name,expected in expected_science().items():
        if strict_read(OUT/SCIENCE_FILES[name])!=expected:
            raise ValueError('Amendment is not the exact single-subject deferral: '+name)
    if strict_read(OUT/'deferrals_PENDING.json')!=expected_deferrals():raise ValueError('Wrong deferral evidence/reason')
    subjects,splits=inventory()
    configurations={(s['buggy_sha256'],s['golden_sha256'],s['original_suite_sha256']) for s in subjects}
    if len(configurations)!=127:raise ValueError('Wrong configuration count')
    for subject in subjects:verify_split(subject,splits[key(subject)])
    units=strict_read(OUT/SCIENCE_FILES['unit_manifest'])['units']
    if len(units)!=17550 or len({u['unit_id'] for u in units})!=17550:raise ValueError('Incomplete/duplicate planned units')
    expected={(key(s),rate,101*i) for s in subjects for rate in (.05,.1,.2) for i in range(1,31)}
    actual={((u['family'],u['subject_id']),u['rate'],u['seed']) for u in units}
    if expected!=actual or any(u['N']!=30 or u['D']!=22 or u['conditions']!=['NC','RND','SISON','FULL'] for u in units):
        raise ValueError('Changed unit parameters or rate/seed grid')
    return subjects,splits


def require_generation(path):
    a=strict_read(path);validate_review(a)  # No output or approval writes.
    prior,_=prior_require_generation(PRIOR_AUTH)  # Original implementation remains intact.
    verify_inputs();plan=verify_preservation()
    bindings=a['configuration']['generation_bindings']
    if strict_read(bindings['implementation']['path'])!=implementation_snapshot():raise ValueError('Continuation implementation changed')
    if strict_read(bindings['dependencies']['path'])!=snapshot():raise ValueError('Generation dependencies changed')
    from tools.expanded_v13.resources import validate
    validate(strict_read(bindings['resources']['path']))
    if bindings['resources']['sha256']!=prior['configuration']['generation_bindings']['generation_resources']['sha256']:
        raise ValueError('Exact original generation resource fingerprint required')
    return a,plan
