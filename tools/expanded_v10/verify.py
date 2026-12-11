"""Independent read-only preservation and inventory checks, then a new receipt."""
from pathlib import Path
from .common import *


def main():
    before=read(OUT/'protected_before.json');changed=[];missing=[]
    for relative,expected in before.items():
        path=ROOT/relative
        if not path.is_file():missing.append(relative)
        elif sha(path)!=expected:changed.append(relative)
    added=[]
    for directory in ['src','docs','config','tools','tests','assessments','results/stage5']:
        for path in (ROOT/directory).rglob('*'):
            if not path.is_file() or '__pycache__' in path.parts:continue
            if path.is_relative_to(OUT) or path.is_relative_to(ROOT/'tools/expanded_v10') or path==ROOT/'tests/unit/test_expanded_v10.py':continue
            if str(path.relative_to(ROOT)) not in before:added.append(str(path.relative_to(ROOT)))
    omissions=[]
    if 'results/stage5/uncapped-revision/preserved-inputs.json' in added:
        investigation=read(OUT/'preservation_baseline_omission_investigation.json')
        path=ROOT/'results/stage5/uncapped-revision/preserved-inputs.json'
        assert investigation['metadata_predates_current_assessment'] is True
        assert path.stat().st_ctime<(OUT/'protected_before.json').stat().st_mtime
        assert sha(path)==investigation['current_sha256']
        assert all(not x['contains_file'] for x in investigation['earlier_inventories'])
        omissions.append(investigation);added.remove('results/stage5/uncapped-revision/preserved-inputs.json')
    historical=read(ROOT/'assessments/grammar2fix-expanded-readiness-v3-20261103/previous_seven_preservation_audit.json')
    checked=[]
    for unit in historical['units']:
        root=Path(unit['canonical_path']);values=[]
        for f in unit['files']:
            p=root/f['relative_path'];values.append(dict(path=str(p),sha256=sha(p),matches=sha(p)==f['expected_sha256']))
        assert all(v['matches'] for v in values)
        assert {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}=={f['relative_path'] for f in unit['files']}
        checked.append(dict(unit_id=unit['unit_id'],files=values))
    assert len(checked)==7
    requests=[read(p) for p in (OUT/'deadline_cases').glob('*/request.json')]
    proposed={r['unit_id'] for r in read(V9/'proposed_unit_manifest_18000.json')['units']}
    assert len(requests)==7 and all(r['scope']=='DISPOSABLE_NONFINAL_SMOKE' and r['seed']==7601 and r['unit_id'] not in proposed for r in requests)
    controls=[read(p) for p in (OUT/'diagnostic_recheck').glob('*/request.json')]
    assert len(controls)==3 and all(r['scope']=='DISPOSABLE_NONFINAL_SMOKE' and r['seed']==7601 and r['unit_id'] not in proposed for r in controls)
    status='PASS' if not changed and not missing and not added else 'FAIL'
    receipt=dict(status=status,protected_files_checked=len(before),changed=changed,missing=missing,unexpected_additions=added,
        baseline_omissions_with_no_before_content_hash=omissions,
        previous_seven_preserved=True,historical_units=checked,new_reserved_final_units_executed=0,
        disposable_requests=len(requests)+len(controls),frozen_algorithms_modified=False,
        namespace_scope='All preexisting source/docs/config/tools/tests/assessment evidence and results/stage5; V10 additions explicitly separated')
    create(OUT/'independent_preservation_and_consistency_verification_CORRECTED.json',receipt)
    assert status=='PASS',receipt
    print('PASS:',len(before),'protected files; seven units;',sum(len(u['files']) for u in checked),'historical unit files; zero final execution IDs')


if __name__=='__main__':main()
