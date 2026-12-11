"""Descriptive analysis is strictly restricted to allocated development subjects."""
import runpy
import pytest


@pytest.fixture
def analyse():
    return runpy.run_path('tools/stage5/threshold_sensitivity.py')['analyse']


@pytest.fixture
def data():
    specs=[('d1','development'),('d2','development'),('d3','development'),('f','reserved_final')]
    allocation={'proposal':{'subjects':[dict(subject_key=k,allocation=a,group_id=k) for k,a in specs]}}
    rows=[dict(subject_key=k,allocation=a,benchmark='codeflaws',subject_id=k,
               outcome='DEVELOPMENT_METRICS_RECORDED' if a=='development' else 'NOT_SCREENED') for k,a in specs]
    for r,p,f in zip(rows,[0,.25,1],[.5,.25,0]):
        r['metrics']=dict(one_class_collapse=False,validation_size=10,
                          Pass={'f1':p,'support':5},Fail={'f1':f,'support':5})
    return {'subjects':rows},allocation


def test_quartiles_and_inclusive_thresholds(analyse,data):
    summary,allocation=data;r=analyse(summary,allocation,[.1,.25,.5])
    assert r['distributions']['Pass']['q1']==.125 and r['distributions']['Pass']['q3']==.625
    assert r['distributions']['Pass']['median']==.25 and len(r['zero_f1_subjects'])==2
    symmetric={x['Pass_min_f1']:x['total'] for x in r['sensitivity'] if x['Pass_min_f1']==x['Fail_min_f1']}
    assert symmetric=={.1:1,.25:1,.5:0}
    assert r['approval'] is None and not r['thresholds_frozen']


@pytest.mark.parametrize('change',['final_scores','allocation','duplicate','interrupted'])
def test_analysis_refuses_leakage_or_incomplete_data(analyse,data,change):
    summary,allocation=data
    if change=='final_scores':summary['subjects'][-1]['metrics']={'forbidden':True}
    elif change=='allocation':summary['subjects'][-1]['allocation']='development'
    elif change=='duplicate':summary['subjects'].append(summary['subjects'][0])
    else:summary['subjects'][0]['outcome']='INTERRUPTED'
    with pytest.raises(ValueError):analyse(summary,allocation,[.1,.25,.5])
