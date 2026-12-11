"""Synthetic C programs exercise the same completion chain as real Stage 4 data."""
from copy import deepcopy
from pathlib import Path
import runpy
import pytest
from test_stage4 import clean_run  # reuse existing bounded compilation/export fixture
from string_isonoise.stage4.worker import execute
from string_isonoise.stage4.campaign import artifacts
from string_isonoise.stage4.common import atomic, digest
from string_isonoise.stage5.handoff import verify_entry
from string_isonoise.exceptions import ConfigurationError


@pytest.fixture
def accepted_entry(clean_run):
    attempt = Path(clean_run['attempt'])
    atomic(attempt/'request.json',clean_run)
    verification=execute(clean_run,'verification')
    execute(clean_run,'repeat')
    atomic(attempt/'status.json',dict(status='EVIDENCE_VERIFIED',benchmark='introclass',
                                    subject_id=clean_run['row']['subject_id']))
    atomic(attempt/'completion.json',dict(campaign_identity='synthetic',artifacts=artifacts(attempt),
                                          verification={'outcome':'ok','result':verification}))
    e=runpy.run_path('tools/stage4/audit_campaign.py')['explicit_handoff'](attempt)
    audit=attempt.parent/'independent-audit';audit.mkdir()
    atomic(audit/'result.json',dict(outcome='PASS',details={'handoff':deepcopy(e)}))
    (audit/'execution.log').write_text('synthetic independent verification')
    atomic(audit/'receipt.json',dict(result_sha256=digest(audit/'result.json'),log_sha256=digest(audit/'execution.log')))
    e['independent_audit']=str(audit/'result.json')
    return e


@pytest.mark.parametrize("clean_run", [0.1, 2], indirect=True)
def test_full_c_handoff_and_no_validation_queries(accepted_entry,monkeypatch):
    from string_isonoise.experiment import runner
    monkeypatch.setattr(runner,'validation_suite',lambda *a,**k:pytest.fail('Unexpected validation execution'))
    result=verify_entry(accepted_entry,'synthetic')
    assert result['outcome']=='HANDOFF_VALID'
    assert result['training_labels']['Fail']>0
    assert result['arity']==1


@pytest.mark.parametrize('mutation',['binary','evidence','receipt','build','family','source','missing_root','arity'])
def test_invalid_handoff_rejected(accepted_entry,mutation):
    e=accepted_entry
    if mutation=='binary': Path(e['build']['buggy_executable']).write_bytes(b'changed')
    elif mutation=='evidence': (Path(e['evidence'])/'evidence.jsonl').write_text('')
    elif mutation=='receipt': Path(e['independent_audit']).write_text('{}')
    elif mutation=='build': e['settings']['c_build_root']='wrong'
    elif mutation=='family': e['settings']['benchmark_type']='Codeflaws'
    elif mutation=='source': Path(e['build']['buggy_source']).write_text('changed')
    elif mutation=='missing_root': e['settings']['benchmark']='missing'
    elif mutation=='arity': e['settings']['representation']['arity']=2
    with pytest.raises((ConfigurationError,ValueError,OSError)):
        verify_entry(e,'synthetic')


@pytest.mark.parametrize("clean_run", [0.1, 2], indirect=True)
def test_validation_executes_with_audited_grace(accepted_entry, monkeypatch):
    from string_isonoise.experiment.runner import load_unit
    from string_isonoise.oracle import c_trusted_oracle as c
    original = c.bounded_run
    observed = []
    def tracked(*args, **kwargs):
        if kwargs.get('program'):
            observed.append(kwargs.get('kill_grace_seconds'))
        return original(*args, **kwargs)
    monkeypatch.setattr(c, 'bounded_run', tracked)
    evidence, context, validation = load_unit(accepted_entry['settings'])
    assert validation and evidence.T
    assert observed and set(observed) == {accepted_entry['settings']['c_kill_grace_seconds']}


@pytest.mark.parametrize("clean_run", [2], indirect=True)
def test_new_grace_evidence_rejects_old_default(accepted_entry):
    from string_isonoise.experiment.runner import load_training
    settings = dict(accepted_entry['settings'])
    settings.pop('c_kill_grace_seconds')
    with pytest.raises(ConfigurationError, match='execution environment'):
        load_training(settings)


@pytest.mark.parametrize("clean_run", [0.1, 2], indirect=True)
def test_pilot_units_preserve_audited_grace(accepted_entry, tmp_path):
    from string_isonoise.stage5.handoff import mixed_subjects, subject_key
    from string_isonoise.experiment.runner import _units
    handoff = tmp_path / 'handoff.json'
    atomic(handoff, [accepted_entry])
    subjects = mixed_subjects(handoff, [subject_key(accepted_entry)], [])
    config = dict(output=str(tmp_path/'units'), seeds=[101], noise_rates=[0.05],
                  oracle_execution_timeout_seconds=2, clean_acceptance=None,
                  predicted_set='first_suspicious')
    units = list(_units(subjects, config, 'pilot', [(20, 0)]))
    assert len(units) == 1
    assert units[0]['c_kill_grace_seconds'] == accepted_entry['settings']['c_kill_grace_seconds']
    assert units[0]['oracle_execution_timeout_seconds'] == 2
