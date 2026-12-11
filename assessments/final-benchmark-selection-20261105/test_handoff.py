import json,sys
from pathlib import Path
import pytest
OUT=Path(__file__).resolve().parent;sys.path.insert(0,str(OUT))
import production

def test_pending_new_approval_blocks_before_output():
 assert not production.OUTPUT.exists()
 with pytest.raises(ValueError,match='D1 is pending'):production.authorize(OUT/'RESEARCHER_APPROVAL_PENDING.json')
 assert not production.OUTPUT.exists()

def test_disposable_request_cannot_be_production():
 with pytest.raises(ValueError,match='Disposable'):production.validate_request(dict(scope='DISPOSABLE_NONFINAL'))

def test_exact_grid_and_selection_reconciliation():
 s=json.loads((OUT/'summary.json').read_text());u=json.loads((OUT/'conditional_unit_manifest_NOT_AUTHORIZED.json').read_text())
 assert s['TOTAL_DISCOVERED_CANDIDATES']==s['FINAL_SELECTED_SUBJECTS']+s['SUBJECTS_EXCLUDED']+s['UNRESOLVED_SUBJECTS']==390
 assert len(u['units'])==98*3*30 and len({r['unit_id'] for r in u['units']})==8820
 assert u['N']==30 and u['D']==22 and u['seeds']==list(range(101,3031,101))
 assert u['status']=='NOT_AUTHORIZED' and all(r['conditions']==['NC','RND','SISON','FULL'] for r in u['units'])

def test_production_plan_never_promotes_disposable_evidence():
 p=json.loads((OUT/'production_plan.json').read_text())
 assert len(p['fresh'])==89 and len(p['reuse'])==9
 assert p['disposable_evidence_promotion'] is False and p['final_execution_authorized'] is False
 assert all(Path(r['output']).is_relative_to(production.OUTPUT/'subjects') for r in p['fresh'])
 assert all(r['compiler'] in ('gcc','gcc-13') for r in p['fresh'])

def test_manifest_matches_existing_final_controller_enumerator():
 from tools.expanded_v9.controller import enumerate_units
 cohort=json.loads((OUT/'controller_cohort_PENDING.json').read_text())
 units=json.loads((OUT/'conditional_unit_manifest_NOT_AUTHORIZED.json').read_text())['units']
 assert units==enumerate_units(cohort)
 assert production.OUTPUT.is_relative_to(production.ROOT/'data/expanded-production-candidates-v11')
