"""Synthetic execution contract and saved-noise gate checks; no final runs."""
import dataclasses
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.expanded_v7.common import InvalidEvidence, sha
from tools.expanded_v7.runtime_checks import contract, noise_on_evidence, validate_runtime


def row():
    return dict(N=30, D=22, predicted_set='union_suspicious', rate=.05, repetition=1, seed=101,
                whole_unit_timeout_seconds=900, conditions=['NC','RND','SISON','FULL'],
                performance_screening=False, benchmark_family='QuixBugs', subject_identifier='levenshtein',
                oracle_timeout_seconds=2, supervised=True)


@pytest.mark.parametrize('field,value', [('N', 29), ('D', 23), ('seed', 102),
    ('oracle_timeout_seconds', None), ('performance_screening', True), ('supervised', False)])
def test_invalid_execution_contract(field, value):
    data = row()
    data[field] = value
    with pytest.raises(InvalidEvidence): contract(data)


def test_bounded_policies_valid():
    assert contract(row()) == 'PASS'
    assert contract({**row(), 'subject_identifier': 'lcs_length', 'oracle_timeout_seconds': None}) == 'PASS'
    assert contract({**row(), 'benchmark_family': 'Codeflaws', 'kill_grace_seconds': 2}) == 'PASS'


def test_actual_saved_noise_provenance():
    from string_isonoise.models import Label
    from string_isonoise.core.context import Grammar2FixContext
    from string_isonoise.experiment.noise_injection import plan_noise
    from string_isonoise.io import evidence_digest
    from string_isonoise.randomness import derive_seed
    context = Grammar2FixContext.from_input(('ff',), 'f')
    e = SimpleNamespace(T={('ff',):Label.FAIL, ('f',):Label.FAIL, ('a',):Label.PASS},
                        context=context, metadata={'run_id':'fixture'})
    seed = derive_seed(101, 'noise', evidence_digest(e.T), .05)
    manifest = plan_noise(e.T, context, subject='fixture', run_id='fixture', rate=.05, seed=seed)
    assert noise_on_evidence(e, manifest, seed=101, rate=.05, subject='fixture') == 1
    for bad in [dataclasses.replace(manifest, seed=1), dataclasses.replace(manifest, run_id='other')]:
        with pytest.raises(InvalidEvidence):
            noise_on_evidence(e, bad, seed=101, rate=.05, subject='fixture')
    e.metadata['subject'] = 'other-subject'
    with pytest.raises(InvalidEvidence, match='identity'):
        noise_on_evidence(e, manifest, seed=101, rate=.05, subject='fixture')


def runtime_fixture(tmp_path):
    clean = [{'input':['f'],'label':'FAIL'},{'input':['a'],'label':'PASS'}]
    noisy = [{'input':['f'],'label':'FAIL'},{'input':['a'],'label':'FAIL'}]
    v = [{'input':['v'],'label':'FAIL'}, {'input':['w'],'label':'PASS'}]
    bundle = {'status':'COMPLETED','clean_training':clean,'validation':v,
              'corruption_manifest':{'number_applied':1,'selected':[{'input':['a'],'old':'PASS','new':'FAIL'}]},
              'queries':{'SISON':[['a']], 'RND':[['a']]}, 'eligible':[['a']], 'predicted_noisy':[['a']],
              'conditions':{'NC':noisy,'RND':clean,'SISON':clean,'FULL':clean},
              'validation_predictions':{name:v for name in ['NC','RND','SISON','FULL']}}
    path = tmp_path/'bundle.json'
    path.write_text(json.dumps(bundle))
    source = Path(__file__)
    query = [{'input':['a'],'status':'LABELLED','label':'Pass'}]
    return {'implementation_files':[{'path':str(source),'sha256':sha(source)}],
            'fixture_bundle':{'path':str(path),'sha256':sha(path)},
            'query_fixture':{'SISON':query,'RND':query,'reported_sison':1,'reported_rnd':1},
            'contracts':[row()], 'noise_records':[]}


def test_valid_disposable_runtime_and_invalid_content(tmp_path):
    data = runtime_fixture(tmp_path)
    result = validate_runtime(data, subject_keys={('QuixBugs','levenshtein')}, fixture=True)
    assert result['fixture_query_and_reporting'] == 'PASS'
    data['query_fixture']['reported_rnd'] = 2
    with pytest.raises(InvalidEvidence):
        validate_runtime(data, subject_keys={('QuixBugs','levenshtein')}, fixture=True)


def test_changed_runtime_fingerprint_and_incomplete_production(tmp_path):
    data = runtime_fixture(tmp_path)
    with pytest.raises(InvalidEvidence, match='incomplete'):
        validate_runtime(data, subject_keys={('QuixBugs','levenshtein')}, fixture=False)
    data['implementation_files'][0]['sha256'] = 'wrong'
    with pytest.raises(InvalidEvidence, match='changed'):
        validate_runtime(data, subject_keys={('QuixBugs','levenshtein')}, fixture=True)
