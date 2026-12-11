#!/usr/bin/env python3
"""Construct 348-row v3 inventory and conditional prospective cohort; no science runs."""
import csv
import hashlib
import json
from collections import Counter,defaultdict
from pathlib import Path

OUT=Path(__file__).resolve().parent
V2=OUT.parent/'grammar2fix-feasibility-v2-20261103'
ROOT=OUT.parents[1]
def read(name):return json.loads((OUT/name).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def key(f,s):return (f,s)

def main():
    v2=json.loads((V2/'subject_feasibility_inventory.json').read_text())
    fingerprints={key(x['benchmark_family'],x['subject_identifier']):x for x in read('all_348_fingerprint_recheck.json')['checks']}
    splits={key(x['benchmark_family'],x['subject_identifier']):x for x in read('prospective_train_validation_splits.json')['subjects']}
    old={key(x['benchmark_family'],x['subject_identifier']):x for x in read('old_44_identity_crosswalk.json')}
    full={key(x['benchmark_family'],x['subject_identifier']):x for name in ('full_original_suite_summaries.jsonl','legacy_compiler_suite_summaries.jsonl') for x in (json.loads(s) for s in (OUT/name).read_text().splitlines())}
    review=defaultdict(Counter)
    for x in read('full_expected_disagreement_review.json'):review[key(x['benchmark_family'],x['subject_identifier'])][x['kind']]+=1
    unstable=set()
    for x in read('nonlabel_repeat_review.json'):
        hashes=set()
        for role in ('buggy','golden'):
            hashes={z.get('stdout_sha256') for z in x['repeat_results'][role] if z.get('stdout_sha256')}
            if len(hashes)>1:unstable.add(key(x['benchmark_family'],x['subject_identifier']))
    legacy={key(x['benchmark_family'],x['subject_identifier']):x for x in read('legacy_compiler_compatibility.json')}
    noise={key(x['benchmark_family'],x['subject_identifier']):x for x in read('expanded_noise_preflight_audit.json')}
    collision={key(x['benchmark_family'],x['subject_identifier']):x for x in read('collision_free_validation_options.json')}
    conditional_quix={x['subject_identifier']:x for x in read('conditional_quix_noise_audit.json')}
    clean_failures={key(x['benchmark_family'],x['subject_identifier']):x for x in read('clean_preflight_failure_diagnostics.json')}
    lcs_alt=read('quix_lcs_historical_seed_result.json')
    ivp_amend=read('quix_ivp_prospective_split_amendment.json')
    lev_filtered=read('levenshtein_filtered_suite_result.json')
    rows=[]
    for original in v2:
        family,sid=original['benchmark_family'],original['subject_identifier'];k=key(family,sid)
        v2status=original['technical_feasibility']
        issue=[]
        if v2status=='READY':
            if family=='Codeflaws' and review[k] and all(z in {'TRAILING_WHITESPACE_ONLY','WHITESPACE_TOKEN_EQUIVALENT'} for z in review[k]):
                status='REQUIRES_PROTOCOL_DECISION';issue.append('Golden and original expected outputs differ on full-suite cases only by whitespace; choose and justify output equivalence before semantic labelling.')
            else:status='TECHNICALLY_READY'
        elif v2status=='DATA_GAP' and sid in {
            'lcs_length',
            'checksum/3b2376ab97bb5d1a5dbbf2b45cf062db320757549c761936d19df05e856de894e45695014cd8063cdc22148b13fa1803b3c9e77356931d66f4fbec0efacf7829/006'}:
            status='TECHNICALLY_READY';issue.append('Full-suite labels and disjoint split plus completed non-final clean evidence close the v2 data gap.')
        elif v2status=='ENGINEERING_GAP' and k in unstable:
            status='INELIGIBLE';issue.append('Same original input produced different raw stdout hashes in repeated bounded execution; paper excludes nondeterministic programs.')
        elif v2status=='INELIGIBLE' and sid=='118-A-bug-18103516-18103560':
            status='REQUIRES_PROTOCOL_DECISION';issue.append('Active numeric scanf but unused integer and all 57 original inputs begin with nondigits; syntactic versus effective-domain interpretation conflicts with frozen cohort.')
        else:status=v2status
        if sid=='is_valid_parenthesization':issue.append('Assessment-derived validation FAIL is independently repeated and disjoint, but adoption as new held-out data requires protocol approval.')
        if sid=='levenshtein':issue.append('Full original QuixBugs suite contains two unbounded slow cases; filtered-suite prototype and new independently verified PASS remain protocol-conditional.')
        fp=fingerprints[k];assert not fp['mismatched_fields']
        split=ivp_amend if sid=='is_valid_parenthesization' else splits[k]
        e=noise.get(k)
        if sid=='longest_common_subsequence' and lcs_alt['outcome']=='EVIDENCE_LOADED':
            q=conditional_quix[sid]
            e={'clean_run_outcome':'EVIDENCE_LOADED','evidence_path':q['evidence_path'],
               'evidence_jsonl_sha256':q['evidence_sha256'],
               'training_count':q['training_count'],'mutable_count':q['mutable_count'],
               'clean_pass_count':q['clean_pass_count'],'clean_fail_count':q['clean_fail_count'],
               'validation_overlap_count':lcs_alt['validation_overlap_count'],
               'protected_f_matches_plan':lcs_alt['protected_f_matches_plan'],
               'noise_outcome':'PLAN_AND_APPLY_SUCCEEDED','rates':q['rates'],
               'three_distinct_flip_counts':q['three_distinct_flip_counts']}
        if sid=='levenshtein' and lev_filtered['outcome']=='EVIDENCE_LOADED':
            q=conditional_quix[sid]
            e={'clean_run_outcome':'EVIDENCE_LOADED','evidence_path':q['evidence_path'],
               'evidence_jsonl_sha256':q['evidence_sha256'],
               'training_count':q['training_count'],'mutable_count':q['mutable_count'],
               'clean_pass_count':q['clean_pass_count'],'clean_fail_count':q['clean_fail_count'],
               'validation_overlap_count':lev_filtered['validation_overlap_count'],
               'protected_f_matches_plan':True,'noise_outcome':'PLAN_AND_APPLY_SUCCEEDED',
               'rates':q['rates'],'three_distinct_flip_counts':q['three_distinct_flip_counts']}
        technical=status=='TECHNICALLY_READY'
        clean=bool(technical and e and e.get('clean_run_outcome')=='EVIDENCE_LOADED' and
                   e.get('protected_f_matches_plan') and e.get('validation_overlap_count')==0 and
                   e.get('clean_pass_count',0)>0 and e.get('clean_fail_count',0)>0 and
                   split['validation_labels'].get('PASS',0)>0 and split['validation_labels'].get('FAIL',0)>0)
        rate_rows=e.get('rates',[]) if e else []
        noise_ready=bool(clean and e.get('noise_outcome')=='PLAN_AND_APPLY_SUCCEEDED' and
                         e.get('three_distinct_flip_counts') and len(rate_rows)==3 and
                         all(z.get('deterministic_replay') and z.get('protected_inputs_unchanged') and
                             z.get('fixed_training_identity') for z in rate_rows))
        coll=collision.get(k)
        conditional_collision=bool(family=='Codeflaws' and status=='TECHNICALLY_READY' and e and
                                   e.get('clean_run_outcome')=='EVIDENCE_LOADED' and
                                   (e.get('validation_overlap_count') or 0)>0 and
                                   e.get('clean_pass_count',0)>0 and e.get('clean_fail_count',0)>0 and
                                   e.get('three_distinct_flip_counts') and coll and
                                   coll['two_class_after_collision_exclusion'])
        if noise_ready:tier='FIXED_SPLIT_NOISE_PREFLIGHT_READY';conditional=[]
        elif conditional_collision:
            tier='CONDITIONAL_COLLISION_FILTER'
            conditional=['Approve the identity-only validation-collision exclusion rule before final clean evidence generation; rerun and freeze resulting held-out identities.']
        elif sid=='is_valid_parenthesization' and e and e.get('clean_run_outcome')=='EVIDENCE_LOADED' and e.get('three_distinct_flip_counts') and e.get('validation_overlap_count')==0:
            tier='CONDITIONAL_NEW_VALIDATION_DATA';conditional=['Approve the independently verified assessment-derived failing validation input and amended prospective split.']
        elif sid=='levenshtein' and lev_filtered['outcome']=='EVIDENCE_LOADED' and conditional_quix[sid]['three_distinct_flip_counts'] and read('levenshtein_pass_validation_candidate.json')['stable_pass']:
            tier='CONDITIONAL_FILTER_AND_NEW_DATA';conditional=['Approve train-only filtering of original slow test cases during clean evidence generation and the independently verified new PASS held-out input; preserve original source hashes.']
        else:tier=None;conditional=[]
        if tier is None:
            if status=='INELIGIBLE':reason='Demonstrable original benchmark criterion violation: '+original['technical_reason']
            elif status=='REQUIRES_PROTOCOL_DECISION':reason='Oracle or mixed-input interpretation requires a researcher decision.'
            elif status in ('ENGINEERING_GAP','DATA_GAP'):reason=original['technical_reason']
            elif not split.get('protected_failing_input'):reason='No protected original training FAIL under the prospective split.'
            elif not split['validation_labels'].get('PASS',0) or not split['validation_labels'].get('FAIL',0):reason='No disjoint two-class held-out validation support under the prospective split.'
            elif not e or e.get('clean_run_outcome')!='EVIDENCE_LOADED':reason='Bounded Grammar2Fix clean-evidence preflight did not complete.'
            elif (e.get('validation_overlap_count') or 0)>0:reason='Clean training evidence contains a planned held-out input; no approved collision-free validation rule.'
            elif e.get('clean_pass_count',0)==0 or e.get('clean_fail_count',0)==0:reason='Clean training evidence has zero PASS or FAIL class support.'
            elif not e.get('three_distinct_flip_counts'):reason='5%, 10%, and 20% requested rates collapse to fewer than three realized flip counts.'
            else:reason='No approved prospective final protocol.'
        else:reason=None
        fr=full.get(k)
        row={'benchmark_family':family,'subject_identifier':sid,'language':original['language'],
             'buggy_program_path':original['buggy_program_path'],'golden_program_path':original['golden_program_path'],
             'original_test_suite_path':original['original_test_suite_path'],'input_representation':original['input_representation'],
             'provenance':original['provenance'],'buggy_sha256':original['buggy_sha256'],
             'golden_sha256':original['golden_sha256'],'original_test_suite_sha256':original['original_test_suite_sha256'],
             'metadata_sha256':original.get('metadata_sha256'),'fingerprints_verified':True,
             'original_paper_membership':original['original_paper_membership'],
             'paper_membership_basis':original['paper_membership_basis'],
             'v2_technical_feasibility':v2status,'v3_assessment_status':status,
             'v3_assessment_notes':issue,'technically_ready':technical,
             'full_original_suite_case_count':fr['total_original_cases'] if fr else original['original_test_case_count'],
             'full_original_suite_labels':fr['labels'] if fr else {'PASS':original['probe_pass_count'],'FAIL':original['probe_fail_count'],'UNLABELLED':original['probe_nonlabel_count']},
             'full_original_suite_nonlabel_outcomes':fr['nonlabel_outcomes'] if fr else original['probe_outcomes'],
             'golden_expected_disagreement_kinds':dict(review[k]),
             'legacy_compiler_compatibility':legacy.get(k,{}).get('status')=='COMPILED',
             'legacy_compiler_record':legacy[k]['build_dir'] if k in legacy else None,
             'observed_raw_stdout_nondeterminism':k in unstable,
             'prospective_split_rule':split.get('split_rule','IVP amendment recorded separately'),
             'prospective_split_sha256':sha(OUT/'quix_ivp_prospective_split_amendment.json') if sid=='is_valid_parenthesization' else sha(OUT/'prospective_train_validation_splits.json'),
             'training_case_count':len(split['training']),'validation_case_count':len(split['validation']),
             'training_labels':split['training_labels'],'validation_labels':split['validation_labels'],
             'protected_failing_input_sha256':split['protected_failing_input']['input_sha256'] if split.get('protected_failing_input') else None,
             'clean_preflight_outcome':e.get('clean_run_outcome') if e else None,
             'clean_preflight_failure':e.get('failure_reason') if e else None,
             'clean_preflight_failure_category':clean_failures[k]['category'] if k in clean_failures and not (sid=='longest_common_subsequence' and lcs_alt['outcome']=='EVIDENCE_LOADED') else None,
             'clean_evidence_path':e.get('evidence_path') if e and e.get('clean_run_outcome')=='EVIDENCE_LOADED' else None,
             'clean_evidence_sha256':e.get('evidence_jsonl_sha256') if e else None,
             'clean_training_count':e.get('training_count') if e else None,
             'clean_pass_count':e.get('clean_pass_count') if e else None,
             'clean_fail_count':e.get('clean_fail_count') if e else None,
             'mutable_training_count':e.get('mutable_count') if e else None,
             'validation_overlap_count':e.get('validation_overlap_count') if e else None,
             'clean_evidence_ready':clean,'noise_ready':noise_ready,
             'requested_realized_noise_rates':rate_rows,'distinct_realized_flip_counts':e.get('three_distinct_flip_counts') if e else None,
             'collision_free_validation_option':coll,
             'final_protocol_ready':False,'proposed_cohort_tier':tier,
             'proposed_final_cohort':tier is not None,
             'conditional_requirements':conditional,'not_proposed_reason':reason,
             'conditional_validation_draft_path':str(OUT/'quix_levenshtein_conditional_split_draft.json') if sid=='levenshtein' else
                 str(OUT/'quix_ivp_prospective_split_amendment.json') if sid=='is_valid_parenthesization' else None,
             'old_frozen_44_member':k in old,
             'old_frozen_44_conflict':old[k]['frozen_vs_v2_conflict'] if k in old else False,
             'old_reserved_final_units_executed':old[k]['reserved_final_units_executed'] if k in old else 0}
        rows.append(row)
    assert len(rows)==348 and len({key(x['benchmark_family'],x['subject_identifier']) for x in rows})==348
    jsonpath=OUT/'subject_readiness_inventory_348.json';jsonpath.write_text(json.dumps(rows,indent=2)+'\n')
    csv_fields=['benchmark_family','subject_identifier','language','buggy_program_path','golden_program_path','original_test_suite_path',
                'input_representation','provenance','buggy_sha256','golden_sha256','original_test_suite_sha256','metadata_sha256',
                'original_paper_membership','v2_technical_feasibility','v3_assessment_status','v3_assessment_notes',
                'legacy_compiler_compatibility','full_original_suite_case_count','full_original_suite_labels',
                'full_original_suite_nonlabel_outcomes','golden_expected_disagreement_kinds','observed_raw_stdout_nondeterminism',
                'training_case_count','validation_case_count','training_labels','validation_labels','protected_failing_input_sha256',
                'clean_preflight_outcome','clean_preflight_failure','clean_preflight_failure_category','clean_evidence_path','clean_evidence_sha256','clean_training_count',
                'clean_pass_count','clean_fail_count','mutable_training_count','validation_overlap_count','clean_evidence_ready',
                'noise_ready','requested_realized_noise_rates','distinct_realized_flip_counts','collision_free_validation_option','conditional_validation_draft_path','proposed_cohort_tier',
                'proposed_final_cohort','conditional_requirements','not_proposed_reason','old_frozen_44_member',
                'old_frozen_44_conflict','old_reserved_final_units_executed']
    with (OUT/'subject_readiness_inventory_348.csv').open('w',newline='') as fh:
        writer=csv.DictWriter(fh,fieldnames=csv_fields);writer.writeheader()
        for row in rows:
            writer.writerow({f:json.dumps(row[f],sort_keys=True) if isinstance(row[f],(list,dict)) else row[f] for f in csv_fields})
    manifest=[];exclusions=[]
    for r in rows:
        if r['proposed_final_cohort']:
            manifest.append({k:r[k] for k in ('benchmark_family','subject_identifier','language','original_paper_membership',
                        'buggy_program_path','golden_program_path','buggy_sha256','golden_sha256','original_test_suite_sha256',
                        'proposed_cohort_tier','conditional_requirements','clean_evidence_path','clean_evidence_sha256',
                        'clean_training_count','mutable_training_count','requested_realized_noise_rates','training_labels','validation_labels',
                        'protected_failing_input_sha256','collision_free_validation_option','conditional_validation_draft_path')})
        else:
            exclusions.append({'benchmark_family':r['benchmark_family'],'subject_identifier':r['subject_identifier'],
                               'v3_assessment_status':r['v3_assessment_status'],'reason':r['not_proposed_reason']})
    cohort={'schema_version':1,'status':'PROSPECTIVE_DRAFT_NOT_APPROVED','provenance':'ARCHIVE_DERIVED',
            'subject_count':len(manifest),'noise_rates':[.05,.10,.20],
            'repetitions_per_subject_rate':30,'conditional_planned_units':len(manifest)*3*30,
            'selection_rule':'No model-accuracy threshold; core has disjoint two-class evidence and distinct realized flip counts; conditional additions require the listed protocol decisions and repeat audit.',
            'subjects':manifest}
    (OUT/'proposed_expanded_cohort_manifest.json').write_text(json.dumps(cohort,indent=2)+'\n')
    (OUT/'exact_exclusions_and_reasons.json').write_text(json.dumps(exclusions,indent=2)+'\n')
    summary={'archived_subjects':len(rows),'v3_status_counts':dict(Counter(r['v3_assessment_status'] for r in rows)),
             'technically_ready':sum(r['technically_ready'] for r in rows),
             'clean_evidence_ready':sum(r['clean_evidence_ready'] for r in rows),
             'noise_ready':sum(r['noise_ready'] for r in rows),
             'final_protocol_ready':sum(r['final_protocol_ready'] for r in rows),
             'family_technical_ready':dict(Counter(r['benchmark_family'] for r in rows if r['technically_ready'])),
             'family_clean_ready':dict(Counter(r['benchmark_family'] for r in rows if r['clean_evidence_ready'])),
             'family_noise_ready':dict(Counter(r['benchmark_family'] for r in rows if r['noise_ready'])),
             'proposed_cohort_count':len(manifest),'proposed_cohort_tiers':dict(Counter(r['proposed_cohort_tier'] for r in rows if r['proposed_final_cohort'])),
             'proposed_family_counts':dict(Counter(r['benchmark_family'] for r in rows if r['proposed_final_cohort'])),
             'excluded_count':len(exclusions),
             'v2_gap_dispositions':{'resolved_to_technically_ready':sum(r['v2_technical_feasibility'] in ('ENGINEERING_GAP','DATA_GAP') and r['technically_ready'] for r in rows),
                                    'resolved_to_ineligible':sum(r['v2_technical_feasibility'] in ('ENGINEERING_GAP','DATA_GAP') and r['v3_assessment_status']=='INELIGIBLE' for r in rows)},
             'remaining_technical_data_policy_blockers':sum(r['v3_assessment_status'] in ('ENGINEERING_GAP','DATA_GAP','REQUIRES_PROTOCOL_DECISION') for r in rows),
             'old_frozen_cohort_conflicts':sum(r['old_frozen_44_conflict'] for r in rows),
             'old_reserved_final_units_executed':sum(r['old_reserved_final_units_executed'] for r in rows),
             'old_execution_campaign_status':'BLOCKED_PENDING_RESEARCHER_DECISION',
             'previous_seven_preserved':read('previous_seven_preservation_audit.json')['all_preserved'],
             'frozen_science_modified':False,'new_reserved_final_units_executed':0,
             'proposed_final_units_conditional':len(manifest)*3*30}
    (OUT/'coverage_and_readiness_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
