"""P3 diagnostics, independent arithmetic and execution gates; no benchmark runs."""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

import pytest

from string_isonoise.configuration import load_config
from string_isonoise.core.context import Grammar2FixContext
from string_isonoise.experiment import runner, audited_unit
from string_isonoise.experiment.noise_injection import plan_noise, save_manifest
from string_isonoise.io import read_json, write_json, evidence_digest
from string_isonoise.models import Label
from string_isonoise.stage4.common import digest
from string_isonoise.stage5 import noise_policy as p3
from tools.stage5 import preflight_noise_rates as preflight, revised_timeout_900 as revised


def test_scoped_researcher_approval_is_bound_and_diagnostic_only(tmp_path, monkeypatch):
    record = read_json(p3.P3_APPROVAL)
    p3.validate_p3_approval(record)
    assert p3.load_policy()['supplementary_checksum_nd_ranking_sensitivity'] == 'diagnostic_only'
    assert record['bindings'] == p3.p3_approval_bindings()
    # A P3-only record cannot masquerade as the still-unapproved full protocol.
    with pytest.raises(ConfigurationError):
        p3.validate_approval(record, {}, '0'*64)
    monkeypatch.setattr(p3, 'APPROVAL', tmp_path/'missing-full-approval.json')
    monkeypatch.setattr(revised, 'require_p2_approval', lambda: {})  # Current source edit intentionally stales P2.
    with pytest.raises(ConfigurationError, match='PENDING_RESEARCHER_APPROVAL'):
        p3.require_approved_preflight()


@pytest.mark.parametrize('change', ['policy_hash', 'document_hash', 'allocation_hash',
                                    'scope', 'status', 'statement', 'extra_scope'])
def test_scoped_approval_rejects_forged_or_stale_terms(change):
    record = deepcopy(read_json(p3.P3_APPROVAL))
    if change == 'policy_hash': record['bindings']['policy'] = 'forged'
    if change == 'document_hash': record['bindings']['policy_document'] = 'forged'
    if change == 'allocation_hash': record['bindings']['development_subjects'] = 'forged'
    if change == 'scope': record['scopes'] = ['P3.1']
    if change == 'status': record['status'] = 'PENDING_RESEARCHER_APPROVAL'
    if change == 'statement': record['statement'] = ''
    if change == 'extra_scope': record['scopes'].append('revised_selection_policy')
    with pytest.raises(ConfigurationError):
        p3.validate_p3_approval(record)


def training(n):
    context = Grammar2FixContext.from_input(('seed',), 'min')
    T = {context.f: Label.FAIL, ('min',): Label.FAIL}
    T.update({(f'case{i}',): Label.PASS for i in range(n)})
    return T, context


@pytest.mark.parametrize('n,expected', [(4,[1,1,1]),(15,[1,2,3]),(20,[1,2,4]),
    (23,[1,2,5]),(26,[1,3,5]),(102,[5,10,20]),(165,[8,16,33]),(189,[9,19,38])])
def test_arithmetic_matches_unchanged_injector(n, expected):
    T, context = training(n)
    rows, _ = preflight.analyse_run(T,context,[.05,.1,.2],[101])
    assert [r['planned_flips'] for r in rows] == expected
    for row in rows:
        manifest = plan_noise(T,context,subject='fixture',run_id='r',rate=row['requested_rate'],seed=101)
        assert manifest.number_applied == row['planned_flips']
        assert row['projected_realized_rate'] == manifest.number_applied/n
        assert row['projected_full_training_fraction'] == manifest.number_applied/(n+2)
        assert context.f not in manifest.eligible and ('min',) not in manifest.eligible
    assert p3.classify([(m,n) for m in expected]) == ('ONE_REALIZED_LEVEL' if n==4 else 'THREE_DISTINCT_REALIZED_LEVELS')


def test_exact_classification_no_minimum_twenty_or_display_rounding():
    assert p3.classify([(1,15),(2,15),(3,15)]) == 'THREE_DISTINCT_REALIZED_LEVELS'
    assert p3.classify([(1,4),(2,8),(3,12)]) == 'ONE_REALIZED_LEVEL'
    assert p3.classify([(1,100000),(2,100000),(3,100000)]) == 'THREE_DISTINCT_REALIZED_LEVELS'
    assert p3.classify([(1,4),(1,4),(2,4)]) == 'TWO_DISTINCT_REALIZED_LEVELS'
    assert p3.classify([(None,4),(1,4)]) == 'UNVERIFIABLE'
    assert p3.classify([(1,0)]) == 'UNVERIFIABLE'
    assert p3.classify([(1,None)]) == 'UNVERIFIABLE'
    assert p3.classify([]) == 'UNVERIFIABLE'


@pytest.mark.parametrize('change', ['count','duplicate','protected','seed','subject','digest','rate','label','missing'])
def test_invalid_saved_manifest_is_not_observed(tmp_path, change):
    T,context=training(20)
    m=plan_noise(T,context,subject='fixture',run_id='r',rate=.1,seed=101)
    path=tmp_path/'manifest.json'; save_manifest(path,m)
    kw=dict(T=T,context=context,subject='fixture',run_id='r',rate=.1,seed=101)
    assert preflight.verify_saved_manifest(path,digest(path),**kw)['observed_applied_flips']==2
    row=read_json(path)
    if change=='missing':
        assert preflight.verify_saved_manifest(tmp_path/'absent','none',**kw) is None
        return
    if change=='count': row['number_applied']=1
    if change=='duplicate': row['selected'][1]=row['selected'][0]
    if change=='protected': row['selected'][0]['input']=list(context.f)
    if change=='seed': row['seed']=202
    if change=='subject': row['subject']='wrong'
    if change=='digest': row['evidence_sha256']='wrong'
    if change=='rate': row['rate']=.2
    if change=='label': row['selected'][0]['new']=row['selected'][0]['old']
    write_json(path,row)
    with pytest.raises(ValueError):
        preflight.verify_saved_manifest(path,digest(path),**kw)


@pytest.fixture(scope='module')
def baseline():
    return preflight.build_report(include_inventory=False)


def test_real_historical_regression_and_groups_are_count_based(baseline):
    rows=p3.records_from_baseline(baseline)
    assert len(rows)==108
    primary={r['subject_key'] for r in rows if r['primary_analysis_eligible']}
    secondary={r['subject_key'] for r in rows if r['secondary_analysis']}
    assert len(primary)==7 and len(secondary)==5
    assert len(primary|secondary)==12 and not primary&secondary
    assert all(r['actual_flips']==1 and r['eligible_fraction']==[1,4] for r in rows if r['subject_key'] in secondary)
    changed=deepcopy(baseline)
    for s in changed['subjects']: s['benchmark_family']='UnrelatedSyntheticFamily'
    assert [(r['subject_key'],r['primary_analysis_eligible']) for r in p3.records_from_baseline(changed)] == [(r['subject_key'],r['primary_analysis_eligible']) for r in rows]
    changed['seed_instances'][0]['manifest_verified']=False
    missing=p3.records_from_baseline(changed)[0]
    assert missing['verification_outcome']=='UNVERIFIABLE' and missing['actual_flips'] is None
    assert p3.records_from_baseline(baseline)==rows


@pytest.fixture
def revised_package(tmp_path, monkeypatch, baseline):
    policy=revised.load_policy()
    base=tmp_path/'revised'
    monkeypatch.setattr(revised,'REVISED_OUTPUT',base)
    monkeypatch.setattr(revised,'load_policy',lambda *_args:policy)
    original_config = revised.effective_config
    monkeypatch.setattr(revised, 'effective_config', lambda cfg, pol: {
        **original_config(cfg, pol), 'output': str(base)})
    monkeypatch.setattr(p3,'APPROVAL',tmp_path/'approval.json')
    monkeypatch.setattr(revised,'require_p2_approval',lambda: {})  # Synthetic gate checks are separate from P2 rebinding.
    # Baseline was independently validated once from frozen real artifacts.
    monkeypatch.setattr(preflight,'build_report',lambda **kw:deepcopy(baseline))
    config=load_config(revised.HISTORICAL_CONFIG)
    units=list(revised.planned_units(load_config(revised.HISTORICAL_SUBJECTS),config,policy,config['ND_candidates']))
    write_json(base/'experiment-plan.json',dict(planned=2700,configurations=25,per_configuration=108,units=units))
    noise=[]
    for item in baseline['seed_instances']:
        path=base/'noise-manifests'/Path(item['manifest_path']).name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(Path(item['manifest_path']).read_bytes())
        noise.append(dict(subject=item['subject'],rate=item['requested_rate'],seed=item['experiment_seed'],path=str(path),sha256=digest(path)))
    write_json(base/'noise-preflight.json',dict(verdict='PASS',instances=108,rows=noise))
    report=p3.build_revised_preflight()
    sidecar=base/'noise-rate-preflight.json';write_json(sidecar,report)
    write_json(base/'preparation-freeze.json',{'synthetic_test_only': True})
    freeze_sha256=digest(base/'preparation-freeze.json')
    bindings=p3.approval_bindings(dict(plan=base/'experiment-plan.json',noise_index=base/'noise-preflight.json',preflight=sidecar))
    approval=dict(status='APPROVED_REVISED_STAGE5_PROTOCOL',approved_by='researcher',
                  source='direct user message in this chat',
                  statement=('I approve the frozen revised Stage 5 development campaign identified by '
                             f'preparation-freeze SHA-256 {freeze_sha256} for a separately requested future launch.'),
                  scopes=['noise_rate_policy_v1','revised_selection_policy','benchmark_timeout_900'],
                  bindings=bindings,preparation_freeze_sha256=freeze_sha256)
    return base,units,report,approval


def synthetic_combined_decision():
    """A controlled contract fixture; this is not a researcher approval record."""
    freeze = 'a'*64
    bindings = {'plan':'plan-sha256', 'policy':'policy-sha256', 'source_identity':'source-sha256'}
    record = dict(status='APPROVED_REVISED_STAGE5_PROTOCOL',approved_by='researcher',
                  source='direct user message in this chat',
                  statement=('I approve the frozen revised Stage 5 development campaign identified by '
                             f'preparation-freeze SHA-256 {freeze} for a separately requested future launch.'),
                  scopes=['noise_rate_policy_v1','revised_selection_policy','benchmark_timeout_900'],
                  bindings=deepcopy(bindings),preparation_freeze_sha256=freeze)
    return record, bindings, freeze


def test_combined_validator_accepts_only_consistent_affirmative_decision():
    record, bindings, freeze = synthetic_combined_decision()
    p3.validate_approval(record, bindings, freeze)


@pytest.mark.parametrize('statement', [
    'I reject this package.', '', 'Decision pending.', 'Please change the package first.',
    'I approve the package, but I reject this package.', 'I approve a different campaign.',
    'I approve the frozen revised Stage 5 development campaign identified by preparation-freeze SHA-256 bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb for a separately requested future launch.',
])
def test_combined_validator_rejects_nonaffirmative_or_unrelated_statement(statement):
    record, bindings, freeze = synthetic_combined_decision()
    record['statement'] = statement
    with pytest.raises(ConfigurationError, match='canonical affirmative statement'):
        p3.validate_approval(record, bindings, freeze)


@pytest.mark.parametrize('change,reason', [
    ('missing_statement','structure'), ('extra_decision','structure'),
    ('wrong_status','explicit researcher approval'), ('wrong_researcher','explicit researcher approval'),
    ('wrong_source','explicit researcher approval'), ('wrong_scope','all pending revised scientific policies'),
    ('wrong_freeze','preparation-freeze identity'), ('wrong_source_identity','approval identity'),
    ('wrong_policy_identity','approval identity'), ('missing_binding','approval identity'),
])
def test_combined_validator_rejects_inconsistent_record(change, reason):
    record, bindings, freeze = synthetic_combined_decision()
    if change == 'missing_statement': record.pop('statement')
    if change == 'extra_decision': record['decision'] = 'REJECTED'
    if change == 'wrong_status': record['status'] = 'PENDING_RESEARCHER_APPROVAL'
    if change == 'wrong_researcher': record['approved_by'] = 'unknown'
    if change == 'wrong_source': record['source'] = 'fabricated'
    if change == 'wrong_scope': record['scopes'] = ['revised_selection_policy']
    if change == 'wrong_freeze': record['preparation_freeze_sha256'] = 'b'*64
    if change == 'wrong_source_identity': record['bindings']['source_identity'] = 'forged'
    if change == 'wrong_policy_identity': record['bindings']['policy'] = 'forged'
    if change == 'missing_binding': record['bindings'].pop('plan')
    with pytest.raises(ConfigurationError, match=reason):
        p3.validate_approval(record, bindings, freeze)


@pytest.mark.parametrize('bad_record', [None, [], 'approved', {'status':'APPROVED_REVISED_STAGE5_PROTOCOL'}])
def test_combined_validator_rejects_malformed_record(bad_record):
    _, bindings, freeze = synthetic_combined_decision()
    with pytest.raises(ConfigurationError, match='structure'):
        p3.validate_approval(bad_record, bindings, freeze)


def test_combined_validator_rejects_other_frozen_campaign_and_bad_expected_digest():
    record, bindings, freeze = synthetic_combined_decision()
    with pytest.raises(ConfigurationError, match='preparation-freeze identity'):
        p3.validate_approval(record, bindings, 'b'*64)
    with pytest.raises(ConfigurationError, match='verified preparation-freeze identity'):
        p3.validate_approval(record, bindings, 'not-a-digest')


def test_production_combined_gate_rejects_original_statement_tampering(revised_package,monkeypatch):
    base,units,report,approval=revised_package
    monkeypatch.setattr(audited_unit.subprocess,'Popen',lambda *a,**kw:pytest.fail('worker launched'))
    write_json(p3.APPROVAL,approval)
    assert p3.require_approved_preflight(units[0])['noise_rate_preflight_sha256'] == digest(base/'noise-rate-preflight.json')
    approval['statement']='I reject this package.'
    write_json(p3.APPROVAL,approval)
    with pytest.raises(ConfigurationError,match='canonical affirmative statement'):
        p3.require_approved_preflight(units[0])
    assert not (base/'raw').exists()


def test_pending_policy_blocks_all_entry_paths_without_outputs(tmp_path,monkeypatch):
    monkeypatch.setattr(p3,'APPROVAL',tmp_path/'absent.json')
    monkeypatch.setattr(revised,'require_p2_approval',lambda: {})  # Isolate the absent combined record.
    settings=dict(execution_identity=runner.REVISED_TIMEOUT_EXECUTION_IDENTITY,unit_output=str(tmp_path/'unit'))
    monkeypatch.setattr(audited_unit.subprocess,'Popen',lambda *a,**kw:pytest.fail('benchmark launched'))
    for entry in (lambda:runner.run_unit(settings,900),lambda:audited_unit.run(settings,900),lambda:runner.execute_unit(settings)):
        with pytest.raises(ConfigurationError,match='PENDING_RESEARCHER_APPROVAL'): entry()
    assert not Path(settings['unit_output']).exists()
    from tools.stage5.revised_selection import select_official
    from tools.stage5.audit_revised_selection import audit_official
    for entry in (select_official,lambda:audit_official({})):
        with pytest.raises(ConfigurationError,match='PENDING_RESEARCHER_APPROVAL'): entry()


from string_isonoise.exceptions import ConfigurationError


def test_approved_synthetic_package_before_mocked_revised_launch(revised_package,monkeypatch):
    base,units,report,approval=revised_package
    write_json(p3.APPROVAL,approval)
    provenance=p3.require_approved_preflight(units[0])
    assert provenance['noise_rate_preflight_sha256']==digest(base/'noise-rate-preflight.json')
    called=[]
    monkeypatch.setattr(revised,'run_unit',lambda settings,timeout:called.append(timeout) or {'outcome':'synthetic'})
    assert revised.run_revised_unit(units[0],revised.load_policy())=={'outcome':'synthetic'}
    assert called==[900]
    assert not (base/'raw').exists()


@pytest.mark.parametrize('field', ['primary_analysis_eligible','eligible_fraction','realized_full_training_rate',
    'noise_level_classification','secondary_analysis','expected_flips','policy_sha256','selected_input_ids'])
def test_independent_audit_rejects_material_record_tampering(revised_package,field):
    base,units,report,approval=revised_package
    write_json(p3.APPROVAL,approval)
    report['records'][0][field]='fabricated'
    write_json(base/'noise-rate-preflight.json',report)
    # Even rehashing the approval cannot excuse unsupported derived explanations.
    approval['bindings']['preflight']=digest(base/'noise-rate-preflight.json')
    write_json(p3.APPROVAL,approval)
    with pytest.raises(ConfigurationError,match='independent reconstruction'):
        p3.require_approved_preflight(units[0])


@pytest.mark.parametrize('change',['pending','wrong_policy','missing_manifest','alter_manifest','incomplete_plan','unplanned_unit','wrong_scopes','historical_report'])
def test_stale_or_invalid_package_blocks_launch(revised_package,change):
    base,units,report,approval=revised_package
    if change=='pending': approval['status']='PENDING_RESEARCHER_APPROVAL'
    if change=='wrong_policy': approval['bindings']['policy']='forged'
    if change=='wrong_scopes': approval['scopes']=['noise_rate_policy_v1']
    if change in {'missing_manifest','alter_manifest'}:
        path=Path(report['records'][0]['manifest_path'])
        if change=='missing_manifest': path.unlink()
        else: path.write_text('{}')
    if change=='incomplete_plan':
        plan=read_json(base/'experiment-plan.json');plan['units'].pop();write_json(base/'experiment-plan.json',plan)
    if change=='historical_report':
        report['mode']='historical_proposal_only';write_json(base/'noise-rate-preflight.json',report)
    write_json(p3.APPROVAL,approval)
    unit=deepcopy(units[0])
    if change=='unplanned_unit': unit['N']=999
    with pytest.raises(ConfigurationError): p3.require_approved_preflight(unit)
    assert not (base/'raw').exists()


def test_historical_protocol_does_not_require_new_approval(monkeypatch):
    monkeypatch.setattr(p3,'require_approved_preflight',lambda *a:pytest.fail('retroactive gate'))
    assert p3.check_if_revised({'protocol_version':'uncapped-query-matched-v1'}) is None


def test_no_substituted_twenty_label_policy(tmp_path, monkeypatch):
    policy = deepcopy(p3.EXPECTED_POLICY)
    policy['minimum_eligible_labels'] = 20
    path = tmp_path/'policy.json'; write_json(path, policy)
    monkeypatch.setattr(p3, 'POLICY', path)
    with pytest.raises(ConfigurationError, match='substituted scientific rule'):
        p3.load_policy()


def test_distinct_bound_runs_remain_separate_in_diagnostic(baseline):
    changed = deepcopy(baseline)
    small = next(s for s in changed['subjects'] if s['eligible_count'] == 4)
    large = next(s for s in changed['subjects'] if s['eligible_count'] == 26)
    old_name, new_name = large['subject'], small['subject']
    large['subject'] = new_name
    for rows in (changed['calculations'], changed['seed_instances']):
        for row in rows:
            if row['subject'] == old_name:
                row['subject'] = new_name
    records = [r for r in p3.records_from_baseline(changed) if r['subject_key'] == new_name]
    assert len(records) == 18
    assert {r['noise_level_classification'] for r in records} == {
        'ONE_REALIZED_LEVEL', 'THREE_DISTINCT_REALIZED_LEVELS'}


def test_manifest_disappearing_after_preflight_is_not_regenerated(tmp_path, monkeypatch):
    from types import SimpleNamespace
    T, context = training(4)
    evidence = SimpleNamespace(T=T, metadata={'run_id':'synthetic'})
    settings = dict(unit_output=str(tmp_path/'unit'), seed=101, subject='synthetic',
                    noise_rate_policy_sha256='synthetic-policy', oracle_execution_timeout_seconds=2,
                    predicted_set='union_suspicious', mode='pilot', rate=.05,
                    noise_manifests=str(tmp_path/'missing-noise'))
    monkeypatch.setattr(p3, 'require_approved_preflight', lambda *a: {})
    monkeypatch.setattr(runner, 'load_unit', lambda *a: (evidence, context, {}))
    monkeypatch.setattr(runner, 'validate_clean', lambda *a, **kw: ({'accepted':True}, {}))
    monkeypatch.setattr(runner, 'plan_noise', lambda *a, **kw: pytest.fail('regenerated missing manifest'))
    result = runner.execute_unit(settings)
    assert result['outcome'] == 'InfeasibleNoise'
    assert 'preflighted saved' in result['reason']
    assert not Path(settings['noise_manifests']).exists()


def test_revised_namespace_cannot_bypass_gate_by_omitting_tags(tmp_path, monkeypatch):
    assert p3.REVISED_NAMESPACE == revised.REVISED_OUTPUT
    monkeypatch.setattr(revised, 'REVISED_OUTPUT', tmp_path/'revised')
    monkeypatch.setattr(p3, 'REVISED_NAMESPACE', revised.REVISED_OUTPUT)
    monkeypatch.setattr(p3, 'APPROVAL', tmp_path/'absent-approval.json')
    # Isolate stripped-tag routing from the separately tested scoped P2 gate.
    monkeypatch.setattr(revised, 'require_p2_approval', lambda: {'p2_approval_sha256': 'synthetic'})
    settings = dict(protocol_version='uncapped-query-matched-v1',
                    unit_output=str(revised.REVISED_OUTPUT/'raw'/'stripped-tags'))
    for entry in (lambda: runner.run_unit(settings,900),
                  lambda: audited_unit.run(settings,900), lambda: runner.execute_unit(settings)):
        with pytest.raises(ConfigurationError, match='PENDING_RESEARCHER_APPROVAL'):
            entry()
    assert not revised.REVISED_OUTPUT.exists()


def test_historical_entry_does_not_depend_on_repository_tools(tmp_path):
    import os
    import subprocess
    import sys
    result = subprocess.run([sys.executable, '-c',
        'from string_isonoise.stage5.noise_policy import check_if_revised; '
        'check_if_revised({"protocol_version":"uncapped-query-matched-v1"})'],
        cwd=tmp_path, env={**os.environ, 'PYTHONPATH':str(p3.ROOT/'src'),
                          'PYTHONDONTWRITEBYTECODE':'1'}, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
