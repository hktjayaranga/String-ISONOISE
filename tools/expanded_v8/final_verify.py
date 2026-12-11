"""Independent V8 consistency and content-preservation audit; never starts learning."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

from tools.expanded_v7.common import create_json, read, sha
from tools.expanded_v7.readiness import inspect
from .audit_run import ROOT, OUT
from .verify_integration import verify


REQUIRED=['scientific_scope_reconciliation.md','RQ1_full_grammar2fix_protocol_DRAFT.md',
    'RQ1_to_RQ4_experiment_coverage_matrix.md','full_grammar2fix_integration_test_report.json',
    'query_budget_integration_test_report.json','researcher_D1_D7_approval_package.md',
    'revised_final_protocol_APPROVAL_DRAFT.md','implementation_and_regression_verification.md',
    'remaining_blockers.md','next_researcher_action.md']


def checks():
    before=read(OUT/'protected_before.json')
    changed=[p for p,h in before.items() if not (ROOT/p).is_file() or sha(ROOT/p)!=h]
    protected_assessments={Path(p).parts[1] for p in before if p.startswith('assessments/')}
    additions=[]
    for dirname in protected_assessments:
        additions.extend(str(p.relative_to(ROOT)) for p in (ROOT/'assessments'/dirname).rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and str(p.relative_to(ROOT)) not in before)
    for base in (ROOT/'results/stage5/g2f600').glob('revised-reserved-final*'):
        additions.extend(str(p.relative_to(ROOT)) for p in base.rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and str(p.relative_to(ROOT)) not in before)
    historic=read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/previous_seven_preservation_audit.json')
    old_errors=[]; old_files=0
    for unit in historic['units']:
        for f in unit['files']:
            path=Path(unit['canonical_path'])/f['relative_path'];old_files+=1
            if not path.is_file() or sha(path)!=f['expected_sha256']:old_errors.append(str(path))
    assert len(historic['units'])==7
    tests={}
    for name,expected in [('v7_new_tests_rerun.xml',64),('existing_tests_rerun.xml',61),('v8_integration_audit_tests_final.xml',14)]:
        cases=ET.parse(OUT/name).findall('.//testcase')
        failures=sum(c.find('failure') is not None or c.find('error') is not None for c in cases)
        skipped=sum(c.find('skipped') is not None for c in cases)
        tests[name]=dict(tests=len(cases),failures=failures,skipped=skipped)
        assert len(cases)==expected and not failures and not skipped
    v7=ROOT/'assessments/expanded-experiment-preparation-v7-20261104'
    cohort=read(v7/'exact_cohort_manifest_PROPOSED.json')
    split=read(ROOT/'assessments/grammar2fix-final-cohort-readiness-v4-20261103/validated_training_heldout_split_plan_200.json')
    record=read(OUT/'researcher_approval_record_DRAFT.json')
    assert len(record['decisions'])==7 and all(d['researcher_approval_status']=='PENDING_RESEARCHER_APPROVAL'
        and d['human_authorization_evidence'] is None and d['chosen_option'] is None for d in record['decisions'])
    assert not any(record.get(k) for k in ['signature','approval_timestamp','researcher_identity','final_execution_authorized'])
    readiness=inspect(cohort,split,record,protocol=(OUT/'revised_final_protocol_APPROVAL_DRAFT.md').read_text())
    assert readiness['status']=='BLOCKED_PENDING_APPROVAL' and not readiness['errors']
    assert readiness['checks']['cohort_sources_split_labels']=='PASS'
    full=verify()
    assert full['status']=='PASS'
    queries=read(OUT/'query_budget_integration_test_report.json')
    assert queries['status']=='PASS'
    assert read(OUT/'validation_collision_guard_test.json')['status']=='PASS'
    for entry in read(OUT/'scientific_source_bindings.json')['files']:
        assert sha(entry['path'])==entry['sha256'],entry['path']
    for entry in read(OUT/'implementation_manifest.json'):
        assert sha(entry['path'])==entry['sha256'],entry['path']
    missing=[name for name in REQUIRED if not (OUT/name).is_file()]
    assert not missing and not changed and not additions and not old_errors
    processes=subprocess.run(['ps','-eo','pid,args'],check=True,capture_output=True,text=True).stdout
    workers=[r for r in processes.splitlines() if ('-m tools.expanded_v8.full_worker' in r or
        '-m tools.expanded_v7.quix_worker' in r or '-m tools.expanded_v8.query_integration --worker' in r)
        and not any(x in r for x in ['bash -','timeout '])]
    assert not workers,workers
    counts=dict(Counter(s['benchmark_family'] for s in cohort['subjects']))
    assert len(cohort['subjects'])==200 and len({(s['buggy_sha256'],s['golden_sha256'],s['original_suite_sha256']) for s in cohort['subjects']})==132
    return dict(status='PASS',protected_files_rehashed=len(before),protected_files_changed=changed,
        historical_namespace_additions=additions,previous_seven_count=7,previous_seven_files_rehashed=old_files,
        previous_seven_hash_errors=old_errors,previous_seven_preserved=True,tests=tests,
        cohort_identities=200,distinct_configurations=132,family_counts=counts,independent_readiness=readiness,
        required_artifacts=REQUIRED,missing_artifacts=missing,active_integration_workers=workers,
        full_learning_development_integration='PASS',actual_query_development_integration='PASS',
        production_runtime='NOT_TESTED',new_reserved_final_units_executed=0,
        frozen_scientific_algorithms_modified=False,researcher_decisions_open=7,
        final_protocol_approved=False,final_execution_authorized=False)


def main():
    v7=ROOT/'assessments/expanded-experiment-preparation-v7-20261104'
    files={x['path']:x['sha256'] for x in read(v7/'implementation_manifest.json')}
    for p in list((ROOT/'tools/expanded_v8').glob('*.py'))+[ROOT/'tests/integration/test_expanded_v8.py']:
        files[str(p)]=sha(p)
    create_json(OUT/'implementation_manifest.json',[dict(path=p,sha256=h) for p,h in sorted(files.items())])
    path=OUT/'researcher_approval_record_DRAFT.json';record=read(path)
    for name,p in [('protocol',OUT/'revised_final_protocol_APPROVAL_DRAFT.md'),('implementation',OUT/'implementation_manifest.json')]:
        record['bindings'][name]=dict(path=str(p),sha256=sha(p),approval_status='PENDING_RESEARCHER_APPROVAL')
    # Bind proposed artifacts, never mark the pending record approved.
    path.write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    result=checks()
    create_json(OUT/'independent_consistency_and_preservation.json',result)
    create_json(OUT/'expanded_readiness_recomputed.json',result['independent_readiness'])
    print(json.dumps({k:v for k,v in result.items() if k!='independent_readiness'},indent=2))


if __name__=='__main__':main()
