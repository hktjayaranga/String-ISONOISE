"""Produce pending decision artifacts from read-only source evidence."""
import copy
import csv
import json
from collections import Counter
from pathlib import Path

from tools.expanded_v16.common import OUT, OUTPUT, REVIEW, inventory, key, read, sha, digest, create, files
from tools.expanded_v16.authorization import require_generation, verify_preservation
from tools.expanded_v16.verifier import inspect, check_raw_audit
from tools.expanded_v7.packaging import source_input

D=Path(__file__).resolve().parent
TARGET=('Codeflaws','124-C-bug-5745829-5746012')


def main():
    subjects,splits=inventory()
    raw=read(D/'verified_remaining_185_domain_inventory.json')['subjects']
    # Manual review catches patterns outside the deliberately limited scanf/gets extractor.
    for row in raw:
        sid=row['subject'][1]
        if sid in ('353-D-bug-6175754-6175760','41-C-bug-187321-187384'):
            row['findings'].append(dict(kind='MANUALLY_REVIEWED_UNBOUNDED_CHARACTER_ARRAY_WRITES',
                role='both',interpretation='Array receives repeated scanf %c/getchar writes without a size guard. Existing finite observations do not establish future safety. Not a demonstrated new overflow.'))
            row['classification']='POTENTIAL_RISK_REQUIRING_VERIFICATION'
        if sid=='is_valid_parenthesization':
            events=[json.loads(l) for l in Path(row['saved_query_path']).read_text().splitlines()]
            bad=[r for r in events if any(c not in '()' for c in r['input'][0])]
            row['findings'].append(dict(kind='PYTHON_DECLARED_PRECONDITION_EXTRAPOLATION',
                counterexample_query_count=len(bad),example=bad[0] if bad else None,
                interpretation='Source docstring requires parentheses only, but implementation defines other characters via its else branch. This is not C undefined behaviour; inherited approval must be interpreted explicitly for outside-precondition queries. Do not automatically defer or relabel.'))
            row['classification']='POTENTIAL_RISK_REQUIRING_VERIFICATION'
        row['original_problem_constraints_status']='PRIMARY_SOURCE_REVIEWED_CURRENT_PAGE' if sid.split('-bug-')[0] in ('131-A','133-A','137-A','236-A','276-B','316-A2','393-A','411-A','505-A') else 'SOURCE_AND_ARCHIVED_EVIDENCE_ONLY_NOT_FULL_HISTORICAL_SPEC_VERIFICATION'
    assert len(raw)==185 and len({tuple(r['subject']) for r in raw})==185
    counts=dict(Counter(r['classification'] for r in raw))
    counts.setdefault('INSUFFICIENT_EVIDENCE',0)
    create(D/'final_remaining_185_domain_inventory.json',dict(scope='FOCUSED_READ_ONLY_NOT_PRODUCTION',counts=counts,subjects=raw))
    with (D/'final_remaining_185_domain_inventory.csv').open('x',newline='') as f:
        w=csv.writer(f);w.writerow(['family','subject_id','classification','findings','observed_input_count','maximum_observed_component_bytes'])
        for row in raw:w.writerow(row['subject']+[row['classification'],json.dumps(row['findings']),row['distinct_observed_inputs'],row['maximum_observed_component_bytes']])
    conflicts={tuple(r['subject']) for r in raw if r['classification']=='CONFIRMED_DOMAIN_CONFLICT'}
    assert len(conflicts)==24 and all(fam=='Codeflaws' for fam,_ in conflicts)
    proposals=[]
    for name,excluded in [('124C_only_194', {TARGET}),('consolidated_170', conflicts|{TARGET})]:
        retained=[s for s in subjects if key(s) not in excluded]
        config_count=len({(s['buggy_sha256'],s['golden_sha256'],s['original_suite_sha256']) for s in retained})
        manifest=dict(status='PENDING_RESEARCHER_APPROVAL_NOT_EXECUTABLE',scope='PROPOSED_ARCHIVE_DERIVED_COHORT_ONLY',
            original_approved_cohort=dict(path=str(OUT/'exact_cohort_195_PENDING.json'),sha256=sha(OUT/'exact_cohort_195_PENDING.json')),
            subject_count=len(retained),configurations=config_count,family_counts=dict(Counter(s['benchmark_family'] for s in retained)),
            newly_proposed_deferrals=[list(key(s)) for s in subjects if key(s) in excluded],
            previously_approved_deferrals=read(OUT/'deferrals_PENDING.json'),
            conditional_unit_count=len(retained)*90,subjects=retained,final_execution_authorized=False)
        path=D/('cohort_'+name+'_PROPOSED.json');create(path,manifest)
        split=dict(status='PENDING_RESEARCHER_APPROVAL_NOT_EXECUTABLE',cohort_sha256=sha(path),
                   subjects=[splits[key(s)] for s in retained],rule='Only remove proposed deferrals; retained subject-level splits are byte-value identical.')
        split_path=D/('split_'+name+'_PROPOSED.json');create(split_path,split)
        proposals.append(dict(name=name,manifest=str(path),sha256=sha(path),split=str(split_path),split_sha256=sha(split_path),
                              subjects=len(retained),configurations=config_count,units=len(retained)*90,families=manifest['family_counts']))
    target=next(s for s in subjects if key(s)==TARGET);split=splits[TARGET]
    input_review=[]
    for partition in ('training','validation'):
        for row in split[partition]:
            x=source_input(row)[0];lower=bool(x) and len(x)<=1000 and all('a'<=c<='z' for c in x)
            # k==1 returns before the unchecked array indexing; domain violation need not itself mean UB.
            unsafe_index=len(x)>1 and any(not 0<=ord(c)-97<26 for c in x)
            input_review.append(dict(partition=partition,input=x,input_identity_sha256=digest([x]),
                original_record=row,official_lowercase_domain=lower,unchecked_index_counterexample=unsafe_index))
    old_queries=Path(split['clean_evidence_path'])/'provenance.jsonl'
    create(D/'124C_root_cause_and_input_review.json',dict(status='PROPOSED_DEFERRAL_PENDING',subject=target,
        original_problem_url='https://codeforces.com/problemset/problem/124/C',
        official_domain='Lowercase Latin letters, 1 <= length <= 1000',
        exact_failure=read(OUT/'production_continuation_run_001/partial_production_verification_report.json')['failed_execution'],
        statements={'17':'char_to_int=s[i]-97;', '18':'a[char_to_int]++;'},both_sources_same_unchecked_index=True,
        raw_input_review=input_review,protected_seed=list(source_input(split['protected_failing_input'])),
        saved_queries=dict(path=str(old_queries),sha256=sha(old_queries),rows=len(old_queries.read_text().splitlines())),
        frozen_fuzzer_paths=[dict(path=str(p),sha256=sha(p)) for p in (
            Path('/home/thilina-jayaranga/Documents/grammar2fix/Utils/HSCFuzzer.py'),
            Path('/home/thilina-jayaranga/Documents/grammar2fix/Utils/CharacterFuzz.py'))],
        precise_stage='HSCFuzzer prefix_fuzz / handling_special_cases; CharacterFuzz later also permits nonlowercase characters',
        recommendation='Prospective deferral, not silent domain restriction or a semantic FAIL label.'))
    # Verify existing evidence without compiling or re-executing failed attempts.
    _,plan=require_generation(REVIEW)
    prior=read(OUT/'production_continuation_run_001/partial_production_verification_report.json')
    packages=[]
    for row in prior['packages']:
        package=inspect(row['package'])
        assert sha(Path(row['package'])/'package_manifest.json')==row['manifest_sha256']
        packages.append(dict(subject=row['subject'],package=row['package'],manifest_sha256=row['manifest_sha256'],
                             raw_labels_reconstructed=check_raw_audit(package)))
    verify_preservation()
    expected=read(OUT/'production_continuation_run_001/production_output_artifact_hashes.json')
    assert files(OUTPUT)==expected,'Continuation output changed since stopped-run audit'
    assert len(packages)==9
    old_final=Path('assessments/grammar2fix-expanded-readiness-v3-20261103/previous_seven_preservation_audit.json')
    create(D/'preservation_verification.json',dict(status='PASS',nine_packages=packages,
        original_run_001_all_files='PASS_USING_BOUND_V16_SNAPSHOT',
        continuation_run_001_all_files='PASS_EXACT_MEMBERSHIP_AND_HASHES',
        incomplete_118A='UNCHANGED',incomplete_124C='UNCHANGED',
        unattempted_identities=[r['subject'] for r in raw],unattempted_count=185,
        historical_and_frozen_files='PASS_USING_BOUND_V16_SNAPSHOT',historical_final_seven_source=str(old_final.resolve()),
        no_new_production_packages=True,no_final_units=True))
    create(D/'decision_summary_PENDING.json',dict(status='PENDING_RESEARCHER_APPROVAL',classification_counts=counts,
        confirmed_additional_conflicts=24,proposals=proposals,recommended='consolidated_170',
        remaining_unattempted_after_recommended_deferrals=161,nine_packages_reusable_unchanged=True,
        warning='170 is a proposed population, not a new compatibility certification. Potential risks stay in the proposal and require explicit handling; no guarantee of interruption-free future generation.',
        approval_required=['D1 population/configurations/deferrals/analysis denominators',
            'D2 removal of entire deferred split/input/source bindings; retain other data unchanged',
            'D6 reuse nine mixed-producer packages, preserve both terminal attempts, approve separate continuation namespace',
            'Next version implementation/dependency/resources/output fingerprints after focused continuation implementation'],
        production_continuation_authorized=False,final_execution_authorized=False))
    print(json.dumps(dict(counts=counts,proposals=proposals,preservation='PASS'),indent=2))


if __name__=='__main__':main()
