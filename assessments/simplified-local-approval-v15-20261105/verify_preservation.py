"""Read-only preservation and current-fingerprint verification; never approval."""
from tools.expanded_v13.common import *
from tools.expanded_v13.authorization import verify_baseline,verify_generation_bindings


def main():
    before=read(LOCAL_REVIEW/'protected_before.json')
    failures=[name for name,value in before.items() if not (ROOT/name).is_file() or sha(ROOT/name)!=value]
    current=set()
    for folder in ('assessments','src','results','tools/expanded_v7','tools/expanded_v9','tools/expanded_v11','tools/expanded_v12'):
        for p in (ROOT/folder).rglob('*'):
            if p.is_file() and not p.is_relative_to(LOCAL_REVIEW) and '__pycache__' not in p.parts:
                current.add(str(p.relative_to(ROOT)))
    added=sorted(current-set(before));removed=sorted(set(before)-current)
    audit=read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/previous_seven_preservation_audit.json')
    seven=[]
    for unit in audit['units']:
        root=Path(unit['canonical_path']);expected={r['relative_path']:r['expected_sha256'] for r in unit['files']}
        actual=files(root)
        seven.append(dict(unit_id=unit['unit_id'],file_count=len(expected),unchanged=actual==expected))
    archived=LOCAL_REVIEW/'original_generator_13_1_0'
    historical=read(LOCAL_REVIEW/'generator_implementation_manifest_13_1_0_HISTORICAL.json')
    archived_rows=[r for r in historical if Path(r['path']).parent==ROOT/'tools/expanded_v13']
    original_ok=all(sha(archived/Path(r['path']).name)==r['sha256'] for r in archived_rows)
    canonical,checked=verify_baseline()
    a=read(LOCAL_REVIEW/'RESEARCHER_APPROVAL.json');verify_generation_bindings(a['configuration'])
    from collections import Counter
    subjects,_=inventory()
    configs={(s['buggy_sha256'],s['golden_sha256'],s['original_suite_sha256']) for s in subjects}
    output=Path(read(a['configuration']['generation_bindings']['generation_plan']['path'])['output'])
    result=dict(status='PASS' if not failures and not added and not removed and original_ok and all(u['unchanged'] for u in seven) else 'FAIL',
        protected_files=len(before),changed=failures,added_in_protected_namespaces=added,removed=removed,
        archived_v13_1_0_files=len(archived_rows),archived_bytes_match_original=original_ok,
        previous_seven=seven,previous_seven_files=sum(u['file_count'] for u in seven),
        subjects=len(subjects),family_counts=dict(Counter(s['benchmark_family'] for s in subjects)),configurations=len(configs),
        scientific_bindings_verified=checked,all_decisions_pending=all(d['status']=='PENDING_RESEARCHER_APPROVAL' for d in a['decisions']),
        generation_pending=a['generation_approval']=='PENDING_RESEARCHER_APPROVAL',production_output_absent=not output.exists(),
        production_packages_generated=0,new_reserved_units_executed=0)
    assert result['status']=='PASS' and result['production_output_absent'] and len(subjects)==196 and len(configs)==128,result
    (LOCAL_REVIEW/'preservation_and_configuration_verification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result))


if __name__=='__main__':main()
