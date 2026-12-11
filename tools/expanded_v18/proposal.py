"""Create pending review artifacts, never approval or production evidence."""
import json
from .common import *
from .authorization import expected_configuration,implementation_snapshot,snapshot


def prepare():
    if REVIEW.exists() or OUTPUT.exists():raise ValueError('Create-only preparation; existing review/output')
    subjects,splits,deferred,domains=derive_science()
    from collections import Counter
    create(COHORT,dict(status=PENDING,subject_count=TOTAL,configurations=CONFIGURATIONS,
        population_rule='ARCHIVE_DERIVED_SOURCE_AND_GROUND_TRUTH_VALIDITY_NO_MODEL_PERFORMANCE_SELECTION',
        original_paper_membership='NOT_EXACTLY_RECONSTRUCTED',subjects=subjects,
        family_counts=dict(Counter(s['benchmark_family'] for s in subjects))))
    create(SPLIT,dict(status=PENDING,subjects=splits,rule='Only 13 documented validation restrictions; all retained original training inputs and protected seeds unchanged'))
    create(OUT/SCIENCE_FILES['domains'],dict(status=PENDING,subjects=domains,
        semantics='Program-reference output comparison on source-defined strings, including characters outside contest specifications where explicitly approved; not contest-validator correctness.',
        invalid_action='ABORT_UNLABELLED_NO_SKIP_NO_RETRY',fuzzer_altered=False))
    prior=previous.OUT
    analysis=dict(strict_read(prior/previous.SCIENCE_FILES['analysis_policy']),population=TOTAL,configurations=CONFIGURATIONS)
    create(OUT/SCIENCE_FILES['analysis_policy'],analysis)
    original=strict_read(prior/previous.SCIENCE_FILES['unit_manifest'])
    units=[u for u in original['units'] if (u['family'],u['subject_id']) not in deferred]
    create(OUT/SCIENCE_FILES['unit_manifest'],dict(original,population=TOTAL,units=units))
    noise=dict(strict_read(prior/previous.SCIENCE_FILES['noise_plan']),subject_count=TOTAL,planned_assignments=TOTAL*90,
        reused_subjects=REUSED,fresh_subjects=FRESH)
    create(OUT/SCIENCE_FILES['noise_plan'],noise)
    original_subjects={key(s):s for s in previous.inventory()[0]}
    create(OUT/SCIENCE_FILES['deferrals'],dict(status=PENDING,prior_five_preserved=strict_read(prior/'deferrals_PENDING.json'),
        newly_proposed=[original_subjects[k] for k in sorted(deferred)],newly_proposed_count=112,
        evidence=dict(unsafe_queries='24_subject_adjudication.json',uninitialized_values='initialization_identity_checks.json',failed_124C=str(prior/'production_continuation_run_001/partial_production_verification_report.json'))))
    risk_rows=strict_read(ROOT/'assessments/source-domain-closure-v17-20261105/final_remaining_185_domain_inventory.json')['subjects']
    initialization={tuple(r['subject']) for r in strict_read(OUT/'initialization_identity_checks.json')['subjects']}
    blank={tuple(r['subject']) for r in strict_read(OUT/'blank_query_identity_checks.json')['subjects']}
    result=[]
    for row in risk_rows:
        if row['classification']!='POTENTIAL_RISK_REQUIRING_VERIFICATION':continue
        s=row['subject_source']
        for role in ('buggy','golden'):
            if sha(s[role+'_program_path'])!=s[role+'_sha256']:raise ValueError('Source changed during risk review')
        if tuple(row['subject']) in initialization:status='CONFIRMED_UNINITIALIZED_VALUE_USE_PROPOSED_DEFERRAL'
        elif tuple(row['subject']) in blank:status='CONFIRMED_BLANK_QUERY_UNINITIALIZED_VALUE_PROPOSED_DEFERRAL'
        elif s['buggy_sha256'].startswith('94a270165dcb34'):status='CLEARED_FALSE_POSITIVE_READ_INITIALIZED_BY_SCAN_DATA'
        else:status='UNRESOLVED_POTENTIAL_RISK_NOT_EXCLUDED'
        result.append(dict(subject=row['subject'],status=status,source_fingerprints={r:s[r+'_sha256'] for r in ('buggy','golden')},
            findings=row['findings'],saved_query_path=row['saved_query_path'],saved_query_sha256=sha(row['saved_query_path']),
            limitation='Existing finite observations do not prove future safety; unbounded reads remain risks, not measured failures or automatic exclusions.'))
    create(OUT/SCIENCE_FILES['risk_review'],dict(status='FOCUSED_REVIEW_COMPLETED_NOT_FUTURE_SAFETY_CERTIFICATION',subjects=result,
        counts=dict(Counter(r['status'] for r in result))))
    plan=expected_plan();assert len(plan['reuse'])==REUSED and len(plan['remaining'])==FRESH
    create(OUT/'continuation_plan_PENDING.json',plan)
    snapshots=strict_read(prior/'prior_state_snapshot.json')['files'].copy()
    snapshots.update({str(PRIOR_AUTH):sha(PRIOR_AUTH)})
    snapshots.update({str(p):sha(p) for p in (ROOT/'assessments/source-domain-closure-v17-20261105').rglob('*') if p.is_file()})
    # Bind scientific diagnostic raw evidence without importing it as production.
    snapshots.update({str(p):sha(p) for p in (OUT/'disposable').rglob('*') if p.is_file()})
    campaigns={str(p):files(p) for p in (PRIOR_ROOT,SECOND_ROOT)}
    for root,entries in campaigns.items():snapshots.update({str(Path(root)/p):h for p,h in entries.items()})
    create(OUT/'prior_state_snapshot.json',dict(files=snapshots,campaigns=campaigns,
        complete_packages=9,incomplete_attempts=2))
    amendment='''# V18 scientific amendment — PENDING researcher approval

D1: Recommend 83 archive-derived identities, 78 exact source/reference/original-suite
configurations and 7,470 conditional future experimental units. Relative to V17's
170 proposal, retain 13 buffer-only subjects through explicit prospective split
amendments and defer 29 individually source-matched, protected-input-confirmed
uninitialized-value cases plus 71 individually diagnosed whitespace-query cases. The 11 unsafe generated-query subjects and failed 124C
are deferred. Preserve the five earlier approved deferrals. Counts: 63 Codeflaws,
9 Syllables, seven Checksum, four QuixBugs. Exact original-paper-329 membership remains
unresolved. No model performance or final comparison was used in selection.

D2: Preserve all retained original training inputs, labels and protected seeds.
For exactly 13 subjects, remove only the documented unsafe 100-character heldout
cases. Remaining heldout PASS/FAIL support and original labels were independently
rechecked with ordinary and diagnostic executables, twice. Do not move removed
validation identities into training. Their original files/labels remain immutable.
Approve each 1..99-byte ASCII 33..126 source domain and the explicit reference-output
extrapolation outside original contest alphabets. Any invalid future learning query
aborts unlabelled; no query is skipped, replaced, truncated or relabelled. Existing
echo-option rejection is retained. Other C string readers enforce the exact recorded buffer capacities before
execution, with scanf token presence required because failed conversions can
leave local arrays uninitialized. The policy covers 61 C identities; invalid
queries abort unlabelled, rather than being skipped or assigned a label. Saved observations do not prove all future safety.
43 unresolved potential risks remain included; one initialization warning heuristic
was cleared by source data flow. Compiler warnings alone did not cause exclusion:
100 identities have MemorySanitizer use-of-uninitialized-value diagnostics on their
actual protected inputs (29) or saved whitespace queries (71), plus matching source hashes. Diagnostic output is never a
semantic label. Original programs are unchanged. Ordinary production execution and
its existing UBSan/repetition requirements remain unchanged behind the new boundary.

D6: Reuse exactly nine immutable producer-14.0.0/15.0.0 packages, each with original
approval/hash provenance, and generate only the 74 remaining identities under the
new implementation/output binding. Preserve both incomplete attempts and terminal
campaigns; do not resume or retry them. Keep exact generation resources: one subject,
seed 17, 1500 s whole-subject, prepare/build/learn/verify 60/180/600/600 s within the
remaining time, per-oracle 2 s, compiler 30 s, 1536 MiB per-process virtual address
space, existing file/process limits. Final-unit limits are a separate later policy.
N=30 mutation trials, D=22, requested noise .05/.10/.20 and seeds 101..3030 step101,
all 90 assignments, protected-label exclusion, requested/realized doses, aliases,
metrics, actual equal-query comparison and statistical estimators are unchanged;
only population/configuration denominators and exact input fingerprints change.
Stop on any new unexplained/unsafe/incomplete execution with no automatic retry,
substitution or overwrite. Explicit resume can revalidate completed packages only.

D3/D4/D5/D7 remain inherited, including parenthesization provenance/limitations,
two-second Levenshtein with unlabelled timeouts, frozen noise and the blocked old
44-subject campaign. Nine candidate packages and seven historical final units are
distinct. Full Grammar2Fix RQ1 remains outside this campaign. No final execution,
dataset acceptance or protocol freezing is authorized by candidate preparation.

Selection limitation: removing generated-input-incompatible/indeterminate-state
programs favours programs with broader defined input behaviour and changes family
coverage. Fixed curated validation sets estimate their own performance, not original
contest input distributions. Report all deferrals and configuration dependence.
This amendment does not guarantee an interruption-free generation campaign.
'''
    (OUT/'SCIENTIFIC_AMENDMENT_PENDING.md').write_text(amendment)
    from tools.expanded_v13.resources import POLICY
    create(OUT/'generation_resources_UNCHANGED.json',POLICY)
    refresh_fingerprints()


def refresh_fingerprints():
    if OUTPUT.exists():raise ValueError('Cannot refresh after production output exists')
    if REVIEW.exists():
        r=strict_read(REVIEW)
        if r['generation_approval']!=PENDING or any(d['status']!=PENDING for d in r['decisions']) or r['researcher']!=dict(name=None,reviewed_on=None,confirmation='PENDING'):raise ValueError('Cannot rewrite researcher-reviewed record')
    for name,value in {'generator_implementation_16_1_0.json':implementation_snapshot(),'runtime_dependencies_16_1_0.json':snapshot()}.items():
        (OUT/name).write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n')
    cfg=expected_configuration()
    r=dict(schema_version=18,configuration=cfg,configuration_sha256=digest(cfg),
        decisions=[dict(d,status=PENDING) for d in decisions()],generation_approval=PENDING,
        researcher=dict(name=None,reviewed_on=None,confirmation='PENDING'))
    REVIEW.write_text(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':prepare()
