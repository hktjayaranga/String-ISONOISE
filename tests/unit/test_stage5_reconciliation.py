import copy
import runpy
import pytest
from string_isonoise.exceptions import ConfigurationError

@pytest.fixture
def aggregate():
    return runpy.run_path('tools/stage5/reconcile_screening.py')['aggregate']

@pytest.fixture
def data():
    rows=[dict(subject_key='d',allocation='development',group_id='g1',category='checksum',
               outcome='CLEAN_VALIDATION_ACCEPTED',accepted=True,validation_support={'Pass':1,'Fail':4},noise_eligible_count=2),
          dict(subject_key='f1',allocation='reserved_final',group_id='g2',category='codeflaws',
               outcome='INSUFFICIENT_VALIDATION',accepted=None,one_class_training=True),
          dict(subject_key='f2',allocation='reserved_final',group_id='g2',category='codeflaws',
               outcome='CLEAN_F1_BELOW_THRESHOLD',accepted=False)]
    return rows, {'proposal':{'subjects':copy.deepcopy(rows)}}

def test_accounting_preserves_related_groups_and_support(aggregate,data):
    result=aggregate(*data)
    assert result['total']==3 and len(result['groups'])==2
    assert result['by_allocation']['development']['accepted']==1
    assert result['by_allocation']['development']['accepted_class_support_one']==1
    assert result['by_allocation']['reserved_final']['one_class_training']==1
    assert result['by_allocation']['reserved_final']['distinct_groups']==1
    assert result['by_allocation']['reserved_final']['groups_with_accepted_subjects']==0

@pytest.mark.parametrize('change',['duplicate','missing','pending','group','allocation','acceptance'])
def test_rejects_invalid_accounting(aggregate,data,change):
    rows,allocation=data
    if change=='duplicate':rows[1]=copy.deepcopy(rows[0])
    elif change=='missing':rows.pop()
    elif change=='pending':rows[1]['outcome']='NOT_SCREENED'
    elif change=='group':rows[1]['group_id']='wrong'
    elif change=='allocation':rows[1]['allocation']='development'
    elif change=='acceptance':rows[1]['accepted']=True
    with pytest.raises(ConfigurationError):aggregate(rows,allocation)
