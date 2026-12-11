from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

from tools.expanded_v7.common import create_json, read, sha
from tools.expanded_v7.packaging import verify_mirror
from tools.expanded_v7.readiness import inspect
from .audit_run import ROOT, OUT


def main():
    v7 = ROOT/'assessments/expanded-experiment-preparation-v7-20261104'
    manifest = read(v7/'implementation_manifest.json')
    mismatches = [x['path'] for x in manifest if sha(x['path'])!=x['sha256']]
    cohort = read(v7/'exact_cohort_manifest_PROPOSED.json')
    configs = {(s['buggy_sha256'],s['golden_sha256'],s['original_suite_sha256']) for s in cohort['subjects']}
    source_errors=[]
    for s in cohort['subjects']:
        for p,h in [('buggy_program_path','buggy_sha256'),('golden_program_path','golden_sha256')]:
            if sha(s[p])!=s[h]: source_errors.append(s[p])
    mirrors = read(v7/'provisional_package_manifests_200.json')['subjects']
    for m in mirrors: verify_mirror(m)
    historical_tests={}
    for name in ['runtime_complete_tests.xml','existing_regression.xml']:
        root = ET.parse(v7/name)
        cases = root.findall('.//testcase')
        historical_tests[name]={'cases':len(cases), 'failures':sum(c.find('failure') is not None or c.find('error') is not None for c in cases)}
    splits = read(ROOT/'assessments/grammar2fix-final-cohort-readiness-v4-20261103/validated_training_heldout_split_plan_200.json')
    readiness=inspect(cohort,splits,read(v7/'researcher_approval_record_DRAFT.json'))
    report=dict(status='PASS' if not mismatches+source_errors else 'FAIL', implementation_hash_errors=mismatches,
        source_errors=source_errors, implementation_files=len(manifest), cohort=len(cohort['subjects']),
        configurations=len(configs), families=dict(Counter(s['benchmark_family'] for s in cohort['subjects'])),
        disposable_mirrors_rechecked=len(mirrors), historical_junit=historical_tests,
        readiness_recomputed=readiness['status'])
    create_json(OUT/'v7_implementation_verification.json',report)
    print(report)
    if report['status']!='PASS':raise SystemExit(1)


if __name__=='__main__':main()
