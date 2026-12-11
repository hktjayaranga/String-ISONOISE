"""Stage 4 boundary tests; synthetic fixtures are not research subjects."""
import json
from pathlib import Path
import pytest
from string_isonoise.exceptions import ConfigurationError, InvalidEvidence, UpstreamError
from string_isonoise.grammar2fix.candidate_inventory import extract_candidates
from string_isonoise.oracle.c_trusted_oracle import codeflaws_metadata
from string_isonoise.stage4.common import atomic, fingerprint
from string_isonoise.stage4 import campaign as c
from string_isonoise.stage4.inventory import inspect_subject, make_inventory, validate_inventory
from string_isonoise.stage4.verification import structural, raw_label, verify_clean
from string_isonoise.stage4.worker import execute


def fixture_subject(tmp_path):
    root = tmp_path / 'data'
    sid = 'checksum/' + 'a' * 128 + '/001'
    source = root / sid / 'checksum.c'
    source.parent.mkdir(parents=True)
    source.write_text('#include <stdio.h>\nint main(void){puts(getchar()==97?"bad":"ok");return 0;}')
    reference = root / 'checksum/tests/checksum.c'
    reference.parent.mkdir(parents=True)
    reference.write_text('#include <stdio.h>\nint main(void){puts("ok");return 0;}')
    tests = reference.parent / 'whitebox'
    tests.mkdir()
    for i, value in enumerate(['a\n', 'b\n', 'aa\n']):
        (tests / f'{i}.in').write_text(value)
        (tests / f'{i}.out').write_text('ok\n')
    row = dict(benchmark='introclass', subject_id=sid, archive_records=['results/GI/results_introclass.csv'])
    roots = {k: str(root) for k in c.FAMILIES}
    row.update(inspect_subject(row, roots))
    return row, roots


def test_all_script_and_conflicts(tmp_path):
    p = tmp_path / 'all-script/codeflaws-defect-detail-info.txt'
    p.parent.mkdir()
    p.write_text('113-A-bug-1-2 WRONG_ANSWER\n')
    assert codeflaws_metadata(tmp_path) == p
    alternate = tmp_path / p.name
    alternate.write_bytes(p.read_bytes())
    assert codeflaws_metadata(tmp_path) == p
    alternate.write_text('conflict')
    with pytest.raises(ConfigurationError, match='Conflicting'):
        codeflaws_metadata(tmp_path)


@pytest.mark.parametrize('kind,data,expected', [
    ('quixbugs', b'lcs_length,1\nlcs_length,2\nis_valid_parenthesization,3', ['is_valid_parenthesization', 'lcs_length']),
    ('codeflaws', b'113-A-bug-1-2,1\n113-A-bug-1-2,2', ['113-A-bug-1-2']),
    ('introclass', b'checksum,abc,001,1\nchecksum,abc,001,2', ['checksum/abc/001'])])
def test_archive_identity_dedup(kind, data, expected):
    assert [r['subject_id'] for r in extract_candidates(data, kind)] == expected


def test_missing_and_unsafe_metadata(tmp_path):
    roots = {k: str(tmp_path) for k in c.FAMILIES}
    for kind, sid in [('quixbugs', '../../etc/passwd'), ('introclass', 'checksum/bad/001'), ('codeflaws', '113-A-bug-1-1')]:
        assert inspect_subject(dict(benchmark=kind, subject_id=sid), roots)['status'] != 'DISCOVERED'
    assert inspect_subject(dict(benchmark='quixbugs', subject_id='lcs_length'), roots)['status'] == 'MISSING_DATA'


def test_deterministic_inventory(tmp_path):
    row, roots = fixture_subject(tmp_path)
    archive = tmp_path / 'archive'
    for stage in ['GI', 'BG', 'HSC', 'CCF', 'GE', 'codeflaws_repair']:
        for kind in c.FAMILIES:
            p = archive / f'results/{stage}/results_{kind}.csv'
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(row['subject_id'].replace('/', ',') + ',1\n' if kind == 'introclass' else '')
    one = make_inventory(archive, roots)
    assert one == make_inventory(archive, roots)
    assert len(one['candidates']) == one['union_count'] == 1
    assert len(one['candidates'][0]['archive_records']) == 5
    validate_inventory(one)
    one['candidates'].append(one['candidates'][0])
    with pytest.raises(ValueError):
        validate_inventory(one)


@pytest.fixture
def clean_run(tmp_path, request):
    row, roots = fixture_subject(tmp_path)
    cfg = dict(seed=17, oracle_timeout=2, compile_timeout=10, learning_timeout=30, execution_repeats=2, c_kill_grace_seconds=getattr(request, "param", 0.1))
    attempt = tmp_path / 'attempt'
    attempt.mkdir()
    req = dict(row=row, config=cfg, attempt=str(attempt), run_id='synthetic')
    for phase in ['compile', 'execution', 'learning']:
        execute(req, phase)
    return req


def test_independent_clean_verification_and_repeat(clean_run):
    result = execute(clean_run, 'verification')
    assert result['trusted_labels'] > 0 and result['structural_validation']
    assert execute(clean_run, 'repeat')['seeded_replay']


@pytest.mark.parametrize('mutation', ['missing', 'seed', 'identity', 'provenance', 'conflict', 'duplicate', 'hash'])
def test_reject_corrupt_evidence(clean_run, mutation):
    evidence = Path(clean_run['attempt']) / 'evidence'
    if mutation == 'missing':
        (evidence / 'complete_oracle.json').unlink()
    elif mutation in {'seed', 'identity'}:
        p = evidence / 'context.json'
        obj = json.loads(p.read_text())
        obj['run_seed' if mutation == 'seed' else 'subject'] = 'wrong'
        atomic(p, obj)
    elif mutation == 'provenance':
        (evidence / 'provenance.jsonl').write_text('')
    elif mutation in {'conflict', 'duplicate'}:
        p = evidence / 'online_noise.jsonl'
        rows = [json.loads(line) for line in p.read_text().splitlines()]
        if mutation == 'conflict':
            rows[0]['true_label'] = 'bogus'
        else:
            rows.append(rows[-1])
        p.write_text(''.join(json.dumps(r) + '\n' for r in rows))
    else:
        p = evidence / 'manifest.json'
        obj = json.loads(p.read_text()); obj['evidence_sha256'] = 'wrong'; atomic(p, obj)
    with pytest.raises((InvalidEvidence, IndexError)):
        structural(evidence, 'IntroClass', clean_run['row']['subject_id'], 17)


def test_exceptions_and_nondeterminism_are_not_labels():
    class Broken:
        def run(self, role, x):
            return ('program_exception', None)
    with pytest.raises(UpstreamError):
        raw_label(Broken(), ('x',), 'QuixBugs')
    class Flaky:
        n = 0
        def run(self, role, x):
            self.n += 1
            return str(self.n)
    with pytest.raises(UpstreamError):
        raw_label(Flaky(), ('x',), 'IntroClass')


@pytest.fixture
def campaign_fixture(tmp_path, monkeypatch):
    row, roots = fixture_subject(tmp_path)
    inv = dict(population='archived_GI_unique_identities', candidates=[row])
    inv['inventory_sha256'] = fingerprint(inv)
    cfg = dict(roots=roots, seed=17)
    monkeypatch.setattr(c, 'source_identity', lambda: {'commit': 'test'})
    def phase(attempt, phase, cfg):
        result = dict(outcome='ok', details={'synthetic': True})
        atomic(attempt / (phase + '.json'), result)
        return result
    return cfg, inv, tmp_path / 'campaign', [row], phase


def test_resume_and_hash_tampering(campaign_fixture):
    cfg, inv, path, rows, phase = campaign_fixture
    result = c.run_campaign(cfg, inv, path, rows, phase_runner=phase)
    assert result['verified'] == 1
    assert c.run_campaign(cfg, inv, path, rows, resume=True, phase_runner=phase)['verified'] == 1
    attempt, _ = c.latest(path, rows[0])
    assert len(list(attempt.parent.iterdir())) == 1
    (attempt / 'verification.json').write_text('{}')
    assert c.summarize(path)['verified'] == 0
    with pytest.raises(ValueError, match='Corrupt'):
        c.run_campaign(cfg, inv, path, rows, resume=True, phase_runner=phase)
    assert c.run_campaign(cfg, inv, path, rows, resume=True, retry=True, phase_runner=phase)['verified'] == 1
    assert (attempt / 'verification.json').read_text() == '{}'


def test_interruption_retry_preserves_partial(campaign_fixture):
    cfg, inv, path, rows, phase = campaign_fixture
    def interrupted(attempt, step, cfg):
        (attempt / 'partial.log').write_text('interrupted')
        raise KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        c.run_campaign(cfg, inv, path, rows, phase_runner=interrupted)
    old, status = c.latest(path, rows[0]); assert status['status'] == 'DISCOVERED'
    assert c.run_campaign(cfg, inv, path, rows, resume=True, phase_runner=phase)['verified'] == 1
    assert (old / 'partial.log').read_text() == 'interrupted'


def test_failures_retained_until_explicit_retry(campaign_fixture):
    cfg, inv, path, rows, phase = campaign_fixture
    def failed(attempt, step, cfg):
        return dict(outcome='error', status='COMPILE_FAILED', reason='synthetic compiler failure')
    assert c.run_campaign(cfg, inv, path, rows, phase_runner=failed)['counts'] == {'COMPILE_FAILED': 1}
    assert c.run_campaign(cfg, inv, path, rows, resume=True, phase_runner=phase)['verified'] == 0
    assert c.run_campaign(cfg, inv, path, rows, resume=True, retry=True, phase_runner=phase)['verified'] == 1


def test_changed_config_rejected(campaign_fixture):
    cfg, inv, path, rows, phase = campaign_fixture
    c.run_campaign(cfg, inv, path, rows, phase_runner=phase)
    with pytest.raises(ValueError, match='changed'):
        c.run_campaign(dict(cfg, seed=18), inv, path, rows, resume=True, phase_runner=phase)


def test_mixed_accounting_and_selection(campaign_fixture):
    cfg, inv, path, rows, phase = campaign_fixture
    missing = dict(benchmark='quixbugs', subject_id='lcs_length', archive_records=[])
    missing.update(inspect_subject(missing, cfg['roots']))
    inv['candidates'].append(missing)
    inv.pop('inventory_sha256'); inv['inventory_sha256'] = fingerprint(inv)
    result = c.run_campaign(cfg, inv, path, inv['candidates'], phase_runner=phase)
    assert result['candidate_count'] == result['attempted'] == 2
    assert result['counts'] == {'EVIDENCE_VERIFIED': 1, 'MISSING_DATA': 1}
    assert c.selected_rows(inv, benchmark='quixbugs') == [missing]
    assert c.selected_rows(inv, limit=1) == rows


def test_quixbugs_json_lines_not_document(tmp_path):
    root = tmp_path / 'quix'
    for folder in ['python_programs', 'correct_python_programs', 'json_testcases']:
        (root / folder).mkdir(parents=True)
    for folder in ['python_programs', 'correct_python_programs']:
        (root / folder / 'lcs_length.py').write_text('def lcs_length(a,b): return 0\n')
    cases = root / 'json_testcases/lcs_length.json'
    cases.write_text('[["a","b"],0]\n[["ab","bc"],1]\n')
    row = dict(benchmark='quixbugs', subject_id='lcs_length')
    roots = {k: str(root) for k in c.FAMILIES}
    result = inspect_subject(row, roots)
    assert result['status'] == 'DISCOVERED' and len(result['files']) == 3
    cases.write_text('[[1,2],0]\n')
    assert inspect_subject(row, roots)['status'] == 'BLOCKED'


@pytest.mark.parametrize('key,value', [('seed', True), ('seed', -1), ('seed', 2**32),
                                      ('oracle_timeout', 0), ('learning_timeout', float('inf')),
                                      ('compile_timeout', True), ('execution_repeats', 1),
                                      ('repeat_learning', False), ('roots', {}), ('inventory', '$UNSET_STAGE4/inventory')])
def test_configuration_rejects_invalid(tmp_path, key, value):
    import yaml
    cfg = yaml.safe_load(Path('config/stage4_campaign.yaml').read_text())
    cfg[key] = value
    path = tmp_path / 'config.yaml'
    path.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError):
        c.load_config(path)


def test_source_change_requires_new_campaign(campaign_fixture, monkeypatch):
    cfg, inv, path, rows, phase = campaign_fixture
    c.run_campaign(cfg, inv, path, rows, phase_runner=phase)
    monkeypatch.setattr(c, 'source_identity', lambda: {'commit': 'changed'})
    with pytest.raises(ValueError, match='changed'):
        c.run_campaign(cfg, inv, path, rows, resume=True, phase_runner=phase)


def test_benchmark_change_invalidates_success(campaign_fixture):
    cfg, inv, path, rows, phase = campaign_fixture
    c.run_campaign(cfg, inv, path, rows, phase_runner=phase)
    old, _ = c.latest(path, rows[0])
    source = Path(rows[0]['root']) / rows[0]['subject_id'] / 'checksum.c'
    source.write_text(source.read_text() + '\n/* changed */\n')
    result = c.run_campaign(cfg, inv, path, rows, resume=True, phase_runner=phase)
    assert result['counts'] == {'BLOCKED': 1}
    assert (old / 'completion.json').exists()


def test_phase_timeout_record(tmp_path):
    # A real bounded phase subprocess; a tiny bound prevents any compilation.
    from string_isonoise.stage4.common import atomic
    attempt = tmp_path / 'phase'; attempt.mkdir()
    atomic(attempt / 'request.json', {})
    cfg = dict(seed=17, compile_timeout=1, execution_timeout=0.001,
               learning_timeout=1, verification_timeout=1)
    result = c.run_phase(attempt, 'execution', cfg)
    assert result['status'] == 'EXECUTION_TIMEOUT'
    assert 'bound' in result['reason']


@pytest.fixture
def auditor():
    import runpy
    return runpy.run_path('tools/stage4/audit_campaign.py')


def test_explicit_handoff_preserves_c_build(clean_run, auditor):
    attempt = Path(clean_run['attempt'])
    atomic(attempt / 'request.json', clean_run)
    atomic(attempt / 'completion.json', {'synthetic_fixture': True})
    result = auditor['explicit_handoff'](attempt)
    assert result['settings']['c_build_root'] == str(attempt / 'build')
    assert Path(result['build']['buggy_executable']).is_file()
    assert Path(result['build']['reference_executable']).is_file()
    assert result['clean_detection_screening'] == 'not_performed'
    assert result['settings']['representation']['arity'] == 1


def test_explicit_handoff_rejects_wrong_build_root(clean_run, auditor):
    attempt = Path(clean_run['attempt'])
    atomic(attempt / 'request.json', clean_run)
    request = attempt / 'evidence/request.json'
    settings = json.loads(request.read_text())
    settings['c_build_root'] = str(attempt / 'wrong-build')
    atomic(request, settings)
    with pytest.raises(ValueError, match='Wrong C build root'):
        auditor['explicit_handoff'](attempt)


@pytest.mark.parametrize('status,reason,category', [
    ('BLOCKED', 'No trusted failing seed in benchmark tests', 'A'),
    ('GRAMMAR2FIX_FAILED', 'C Grammar2Fix subject expects one string without NUL (echo argv)', 'A'),
    ('EXECUTION_FAILED', 'Non-UTF-8 output', 'B'),
    ('EVIDENCE_INVALID', 'Independent trusted label mismatch', 'B'),
    ('GRAMMAR2FIX_FAILED', 'maximum recursion depth exceeded', 'C'),
    ('GRAMMAR2FIX_TIMEOUT', 'timeout', 'C'),
    ('COMPILE_FAILED', 'error: implicit declaration of function', 'D')])
def test_audit_failure_classification(tmp_path, auditor, status, reason, category):
    atomic(tmp_path / 'status.json', {'phase': 'execution'})
    (tmp_path / 'execution.log').write_text(reason)
    row = dict(benchmark='fixture',subject_id='fixture',status=status,reason=reason,attempt=str(tmp_path))
    result = auditor['classify_failure'](row)
    assert result['category'] == category and result['log_sha256']


def test_audit_unknown_failure_requires_investigation(tmp_path, auditor):
    atomic(tmp_path / 'status.json', {'phase': 'execution'})
    (tmp_path / 'execution.log').write_text('unknown')
    with pytest.raises(ValueError, match='Unclassified'):
        auditor['classify_failure'](dict(status='INFRASTRUCTURE_ERROR',reason='unknown',attempt=str(tmp_path),subject_id='fixture'))
