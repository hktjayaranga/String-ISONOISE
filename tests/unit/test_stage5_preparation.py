"""Stage 5 engineering tests; allocations and parameters here are synthetic."""
from copy import deepcopy
from pathlib import Path

import pytest

from string_isonoise.configuration import validate_subjects
from string_isonoise.exceptions import ConfigurationError
from string_isonoise.experiment import runner
from string_isonoise.stage4.common import atomic, digest
from string_isonoise.stage5.handoff import read_handoff, mixed_subjects, subject_key
from string_isonoise.stage5.allocation import proposal, historical_exposure


def entry(tmp_path, family, sid, content=None):
    root = tmp_path / family / sid
    root.mkdir(parents=True)
    evidence = root / 'evidence'; evidence.mkdir()
    (evidence / 'context.json').write_text('{}')
    source = root / 'buggy.c'; source.write_text(content or sid)
    settings = dict(subject=sid, benchmark_type={'quixbugs':'QuixBugs','introclass':'IntroClass',
                    'codeflaws':'Codeflaws'}[family], benchmark=str(root), evidence=str(evidence),
                    oracle_execution_timeout_seconds=2, seed=17,
                    representation=dict(arity=2 if family=='quixbugs' else 1))
    build = None if family=='quixbugs' else dict(buggy_source=str(source))
    if build:
        settings['c_build_root'] = str(root / 'separate-build')
    return dict(benchmark=family, subject_id=sid, settings=settings, evidence=str(evidence), build=build)


@pytest.fixture
def mixed_fixture(tmp_path):
    rows = [entry(tmp_path,'quixbugs','lcs_length'),
            entry(tmp_path,'introclass','checksum/'+'a'*128+'/001'),
            entry(tmp_path,'codeflaws','113-A-bug-1-2')]
    path = tmp_path / 'handoff.json'; atomic(path, rows)
    keys = [subject_key(e) for e in rows]
    return path, rows, mixed_subjects(path, keys, [])


def test_mixed_units_preserve_each_binding(mixed_fixture, tmp_path):
    path, rows, subjects = mixed_fixture
    config = dict(output=str(tmp_path/'out'), seeds=[17], noise_rates=[.05,.10,.20],
                  predicted_set='first_suspicious', oracle_execution_timeout_seconds=99)
    units = list(runner._units(subjects, config, 'pilot', [(2,0)]))
    assert len(units)==9 and len({u['unit_output'] for u in units})==9
    for row in rows:
        selected = [u for u in units if u['subject_key']==subject_key(row)]
        assert len(selected)==3
        for unit in selected:
            assert unit['benchmark_type']==row['settings']['benchmark_type']
            assert unit['c_build_root']==row['settings'].get('c_build_root')
            assert unit['benchmark']==row['settings']['benchmark']
            assert unit['oracle_execution_timeout_seconds']==2
            assert unit['stage4_handoff_sha256']==digest(path)
    validate_subjects(subjects, 'pilot')


@pytest.mark.parametrize('field', ['c_build_root','benchmark','benchmark_type','subject','representation'])
def test_binding_changes_rejected(mixed_fixture, field):
    _, _, subjects = mixed_fixture
    key=subjects['pilot_subjects'][1]
    subjects['subject_bindings'][key][field]='wrong'
    with pytest.raises(ConfigurationError, match='Binding'):
        validate_subjects(subjects)


@pytest.mark.parametrize('mutation', ['duplicate','overlap','unknown','evidence','extra_run','membership','hash'])
def test_configuration_integrity(mixed_fixture, mutation):
    path, _, subjects = mixed_fixture
    key=subjects['pilot_subjects'][0]
    if mutation=='duplicate': subjects['pilot_subjects'].append(key)
    elif mutation=='overlap': subjects['final_subjects']=[key]
    elif mutation=='unknown': subjects['pilot_subjects']=['quixbugs:missing']
    elif mutation=='evidence': subjects['runs'][key][0]['evidence']='wrong'
    elif mutation=='extra_run': subjects['runs'][key]*=2
    elif mutation=='membership': del subjects['candidate_subjects'][key]
    else: path.write_text('[]')
    with pytest.raises(ConfigurationError): validate_subjects(subjects)


def test_handoff_duplicates_and_malformed_ids(mixed_fixture):
    path, rows, _ = mixed_fixture
    atomic(path, rows+[rows[0]])
    with pytest.raises(ConfigurationError, match='Duplicate'): read_handoff(path)
    rows[0]['subject_id']='../../escape'; atomic(path,rows)
    with pytest.raises(ConfigurationError, match='Malformed'): read_handoff(path)


def test_group_allocation_history_reproducible(tmp_path):
    rows = [entry(tmp_path,'introclass','checksum/'+'a'*128+'/001','duplicate'),
            entry(tmp_path,'introclass','syllables/'+'a'*128+'/002'),
            entry(tmp_path,'introclass','checksum/'+'b'*128+'/001','duplicate'),
            entry(tmp_path,'introclass','checksum/'+'c'*128+'/001'),
            entry(tmp_path,'introclass','syllables/'+'d'*128+'/001'),
            entry(tmp_path,'codeflaws','113-A-bug-1-2'),
            entry(tmp_path,'codeflaws','113-A-bug-3-4')]
    history = {subject_key(rows[0]): [{'reason':'synthetic history'}], subject_key(rows[-1]): []}
    p = proposal(rows,history,'hash',additional_groups={'introclass':1},seed=17)
    assert p == proposal(list(reversed(rows)),history,'hash',additional_groups={'introclass':1},seed=17)
    bykey = {s['subject_key']:s for s in p['subjects']}
    assert len({bykey[subject_key(e)]['group_id'] for e in rows[:3]})==1
    assert all(bykey[subject_key(e)]['allocation']=='development' for e in rows[:3]+rows[-2:])
    assert p['approval'] is None and p['status']=='PROPOSED_REQUIRES_RESEARCHER_APPROVAL'
    assert p['counts']=={'development':6,'reserved_final':1}


def test_allocation_never_uses_scores(mixed_fixture):
    _, rows, _ = mixed_fixture
    original=proposal(rows,{},'hash')
    altered=deepcopy(rows)
    for e in altered:e['final_detection_f1']=1.0
    assert proposal(altered,{},'hash')==original


def test_history_excludes_stage4_and_never_reads_metrics(tmp_path):
    for directory in ['stage4','stage5','historical']:
        atomic(tmp_path/directory/'context.json',dict(subject='lcs_length',benchmark_type='QuixBugs'))
        (tmp_path/directory/'metrics.json').write_text('NOT VALID JSON: must not read')
    found=historical_exposure(tmp_path)
    assert list(found)==['quixbugs:lcs_length']
    assert len(found['quixbugs:lcs_length'])==1
    assert 'historical' in found['quixbugs:lcs_length'][0]['path']
