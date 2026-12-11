"""Create-only preparation of pending scientific records, never approvals."""
from .common import *
from .authorization import implementation_snapshot,snapshot,expected_configuration


def prepare():
    OUT.mkdir(exist_ok=False)
    for name,value in expected_science().items():create(OUT/SCIENCE_FILES[name],value)
    create(OUT/'deferrals_PENDING.json',expected_deferrals())
    plan=expected_plan();create(OUT/'continuation_plan_PENDING.json',plan)
    snapshot_files={str(PRIOR_AUTH):sha(PRIOR_AUTH)}
    old_files=files(PRIOR_ROOT)
    snapshot_files.update({str(PRIOR_ROOT/p):h for p,h in old_files.items()})
    snapshot_files.update({str(p):sha(p) for p in PRIOR_RUN.rglob('*') if p.is_file()})
    snapshot_files.update({str(p):sha(p) for p in (ROOT/'src').rglob('*.py')})
    from tools.expanded_v13.dependencies import implementation_snapshot as old
    snapshot_files.update({r['path']:r['sha256'] for r in old()})
    snapshot_files.update(read(PRIOR_RUN/'protected_before.json'))
    create(OUT/'prior_state_snapshot.json',dict(files=snapshot_files,campaign_files=old_files,
        preserved_complete_packages=7,preserved_incomplete_attempts=1,unattempted_identities=plan['remaining']))
    amendment='''# 195-subject scientific amendment — PENDING researcher approval

The only new deferral is Codeflaws:118-A-bug-18282023-18282195. Its archived
100-character validation cases overflow both buggy/reference char[100] buffers;
the Latin-only alternative conflicts with 15 of 42 recorded Grammar2Fix queries.
No new program-domain restriction, filtering, label change or fuzzer change is made.
The source-defined printable-ASCII alternative is not selected by this proposal.

D1: retain 195 ARCHIVE_DERIVED identities and the original four deferrals plus
this fifth deferral. Counts: 77 Codeflaws, 80 Syllables, 34 Checksum, 4 QuixBugs;
127 exact source/reference/original-suite configurations. Historical 329-subject
paper membership remains unresolved. Selection is unrelated to model accuracy.
The exact original unit list is filtered by identity, preserving all retained unit
IDs, N=30 mutation trials, D=22, seeds 101..3030 (step 101), rates .05/.10/.20,
and four paired NC/RND/SISON/FULL conditions: 17,550 conditional final units.

D2: remove only the deferred subject from ACTIVE cohort, source, split and input
bindings. All retained subject rows, labels, trusted seeds and validation identities
remain identical to the old approved versions. No inputs are truncated or moved.
The failed eighth attempt, its original labels and diagnostics remain historical
evidence. Invalid execution outcomes stay unlabelled. C diagnostics do not prove
absence of all undefined behaviour. Existing parenthesization and two-second
Levenshtein choices remain unchanged. Disposable evidence is never promoted.

D6: retain analysis estimators/metric definitions and change only population
denominators from 196/128 to 195/127. Preserve the seven producer-14.0.0 packages
by immutable references, original approval and producer provenance. Generate ONLY
188 previously unattempted identities with the new approved version and output
namespace. Exact production-generation resources remain unchanged and separate
from the 900-second final-unit policy. All 90 noise assignments per subject must
verify, with requested/realized rates, protected-label checks and aliases recorded.
Stop on the first unlabelled/incomplete generation, with no automatic retry.
Explicit resume can only reuse completed verified packages; it cannot rerun an
incomplete package, bypass a terminal failure, overwrite evidence or replace a
subject. A new lock prevents concurrent controllers using the same namespace.

D3/D4/D5/D7 and other policies are inherited from the explicit original V15
approval, with no scientific-method change. The old 44-subject campaign remains
blocked; all historical results and its seven final units remain unchanged.

All new amendment, implementation and continuation approvals remain PENDING.
Approval of this proposal authorizes candidate data generation only, never
dataset acceptance, final protocol freezing or any reserved-final unit.
Full Grammar2Fix RQ1 is outside this campaign.

Primary supporting evidence is preserved in:
assessments/simplified-local-approval-v15-20261105/production_generation_run_001/
production_generation_report.md and blocker_118A_review_001/.
'''
    (OUT/'SCIENTIFIC_AMENDMENT_PENDING.md').write_text(amendment)
    from tools.expanded_v13.resources import POLICY
    create(OUT/'generation_resources_UNCHANGED.json',POLICY)
    refresh_fingerprints()


def refresh_fingerprints():
    """Preparation only: refuses any existing approval or production output."""
    if OUTPUT.exists():raise ValueError('Cannot refresh after continuation namespace exists')
    if REVIEW.exists():
        a=strict_read(REVIEW)
        if a['generation_approval']!=PENDING or any(d['status']!=PENDING for d in a['decisions']) or a['researcher']!=dict(name=None,reviewed_on=None,confirmation='PENDING'):
            raise ValueError('Cannot rewrite a researcher-reviewed/approved record')
    values={'generator_implementation_15_0_0.json':implementation_snapshot(),
            'runtime_dependencies_15_0_0.json':snapshot()}
    import json
    for name,value in values.items():
        (OUT/name).write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n')
    c=expected_configuration()
    record=dict(schema_version=15,configuration=c,configuration_sha256=digest(c),
        decisions=[dict(d,status=PENDING) for d in decisions()],generation_approval=PENDING,
        researcher=dict(name=None,reviewed_on=None,confirmation='PENDING'))
    REVIEW.write_text(json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+'\n')


if __name__=='__main__':prepare()
