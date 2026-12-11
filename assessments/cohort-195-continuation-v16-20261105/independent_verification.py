"""Independent read-only checks; writes only this new assessment's receipts."""
from collections import Counter
import json
import subprocess
import xml.etree.ElementTree as ET
from tools.expanded_v16.common import *
from tools.expanded_v16.authorization import (
    verify_inputs,verify_preservation,implementation_snapshot,snapshot,prior_require_generation,
)
from tools.expanded_v16.verifier import reused_entries,inspect


def main():
    prior_require_generation(PRIOR_AUTH)
    subjects,splits=verify_inputs();plan=verify_preservation()
    review=read(REVIEW)
    assert all(d['status']==PENDING for d in review['decisions'])
    assert review['generation_approval']==PENDING and review['researcher']==dict(name=None,reviewed_on=None,confirmation='PENDING')
    assert review['configuration_sha256']==digest(review['configuration'])
    for section in ('scientific_bindings','generation_bindings'):
        for value in review['configuration'][section].values():assert sha(value['path'])==value['sha256']
    b=review['configuration']['generation_bindings']
    assert read(b['implementation']['path'])==implementation_snapshot()
    assert read(b['dependencies']['path'])==snapshot()
    from tools.expanded_v13.resources import POLICY
    assert read(b['resources']['path'])==POLICY
    assert b['resources']['sha256']==read(PRIOR_AUTH)['configuration']['generation_bindings']['generation_resources']['sha256']
    from tools.expanded_v9.controller import enumerate_units
    units=read(OUT/SCIENCE_FILES['unit_manifest'])['units']
    assert units==enumerate_units(read(COHORT))
    preserved=reused_entries(plan)
    assert len(preserved)==7 and len(plan['remaining'])==188
    saved=read(LOCAL_REVIEW/'protected_before.json')
    altered=[p for p,h in saved.items() if sha(ROOT/p)!=h]
    assert not altered
    audit=read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/previous_seven_preservation_audit.json')
    assert len(audit['units'])==7
    assert all(files(Path(u['canonical_path']))=={r['relative_path']:r['expected_sha256'] for r in u['files']} for u in audit['units'])
    fresh=[]
    for index in (0,1):
        p=inspect(OUT/'disposable'/('approval-ready-fresh-%d'%index),expected_scope=DISPOSABLE)
        fresh.append(dict(subject=key(p['request']['subject']),semantic_fingerprint=p['semantic_fingerprint'],
            clean_inputs=len(p['evidence'].T),validation_inputs=len(p['validation']),noise_assignments=90))
    from tools.expanded_v10.verification import audit_completed
    four=OUT/'disposable/approval-ready-four-condition-ENGINEERING-NOT-FINAL'
    calls=audit_completed(four)
    assert read(four/'result.json')['scope']=='DISPOSABLE_NONFINAL_SMOKE'
    assert calls['actual_queries']['SISON']==calls['actual_queries']['RND']==1
    xml=ET.parse(OUT/'approval_ready_targeted_tests.xml').getroot()
    testcases=xml.findall('.//testcase')
    assert not xml.findall('.//failure') and not xml.findall('.//error') and not xml.findall('.//skipped')
    identities=[r.attrib['classname']+'::'+r.attrib['name'] for r in testcases]
    assert len(set(identities))==len(identities)
    command=[str(ROOT/'.venv/bin/python'),'-m','tools.expanded_v16.continue_generation','--authorization',str(REVIEW),'--check']
    checked=subprocess.run(command,capture_output=True,text=True,timeout=15)
    assert checked.returncode==2 and json.loads(checked.stdout)['reason']=='D1 amendment is pending' and not OUTPUT.exists()
    create(OUT/'approval_ready_pending_authorization_precheck.json',dict(argv=command,exit_code=checked.returncode,
        stdout=checked.stdout,stderr=checked.stderr,expected_result='BLOCKED_PENDING_AMENDMENT_APPROVAL',output_created=False))
    result=dict(engineering_verification='PASS',new_approval_status=PENDING,
        amended_cohort=195,families=dict(Counter(s['benchmark_family'] for s in subjects)),
        configurations=len({(s['buggy_sha256'],s['golden_sha256'],s['original_suite_sha256']) for s in subjects}),
        planned_units=len(units),unique_planned_unit_ids=len({r['unit_id'] for r in units}),
        retained_splits_unchanged=True,original_four_deferrals_preserved=True,new_deferral=list(DEFERRED),
        seven_existing_packages_valid=True,old_campaign_files_verified=len(read(OUT/'prior_state_snapshot.json')['campaign_files']),
        failed_attempt_unchanged=True,unattempted_identities_unchanged=188,
        historical_files_checked=len(saved),historical_changes=altered,
        previous_seven_final_units_preserved=True,previous_seven_final_files=sum(len(u['files']) for u in audit['units']),
        generator_14_0_0_unchanged=True,frozen_scientific_algorithms_modified=False,
        tests=len(testcases),passing_test_identities=identities,test_xml_sha256=sha(OUT/'approval_ready_targeted_tests.xml'),
        disposable_packages=fresh,disposable_four_condition_audit=calls,
        current_generator_version='15.0.0',implementation_sha256=b['implementation']['sha256'],
        dependencies_sha256=b['dependencies']['sha256'],resources_sha256=b['resources']['sha256'],
        configuration_sha256=review['configuration_sha256'],
        real_continuation_output_absent=True,new_real_candidate_packages_generated=0,
        new_reserved_final_units=0,production_dataset_approved=False,final_execution_authorized=False)
    create(OUT/'approval_ready_independent_verification_report.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('passing_test_identities','disposable_packages')},indent=2))


if __name__=='__main__':main()
