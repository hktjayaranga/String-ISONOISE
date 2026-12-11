import json
import subprocess
import sys
from pathlib import Path
import pytest
from string_isonoise.experiment import audited_unit as audit, runner
from string_isonoise.exceptions import ConfigurationError


def settings(tmp_path):
    return dict(unit_output=str(tmp_path/'unit'), seed=101, audited_unit=True,
                source_sha256=runner.source_identity())


def substitute(monkeypatch, code):
    real = subprocess.Popen
    monkeypatch.setattr(audit.subprocess, 'Popen', lambda args, **kw: real([sys.executable, '-c', code, args[-1]], **kw))


def test_receipted_resume_and_corruption(tmp_path, monkeypatch):
    s=settings(tmp_path)
    substitute(monkeypatch, "import sys,json,pathlib; from string_isonoise.experiment.runner import fingerprint; p=pathlib.Path(sys.argv[1]); s=json.loads(p.read_text()); (p.parent/'result.json').write_text(json.dumps(dict(settings=s, configuration_sha256=fingerprint(s),outcome='completed')))")
    first=runner.run_unit(s,10)
    monkeypatch.setattr(audit.subprocess,'Popen',lambda *a,**k:pytest.fail('resumed unit executed'))
    assert runner.run_unit(s,10)==first
    (Path(s['unit_output'])/'worker.log').write_text('tampered')
    with pytest.raises(ConfigurationError,match='changed'):runner.run_unit(s,10)


def test_timeout_is_terminal_and_reused(tmp_path,monkeypatch):
    s=settings(tmp_path);substitute(monkeypatch,'import time; time.sleep(30)')
    assert runner.run_unit(s,.1)['outcome']=='timeout'
    assert runner.run_unit(s,.1)['outcome']=='timeout'
    with pytest.raises(ConfigurationError,match='changed'):runner.run_unit(s,600)


def test_worker_failure_recorded(tmp_path,monkeypatch):
    s=settings(tmp_path);substitute(monkeypatch,'raise RuntimeError("test failure")')
    result=runner.run_unit(s,10)
    assert result['outcome']=='worker_failure' and result['worker_exit_code']!=0
    assert 'test failure' in (Path(s['unit_output'])/'worker.log').read_text()


def test_audited_c_like_worker_receives_parent_guard(tmp_path, monkeypatch):
    s=settings(tmp_path)
    s['oracle_execution_timeout_seconds']=2
    substitute(monkeypatch, "import sys,json,pathlib; from string_isonoise.experiment.audited_unit import worker_supervisor; from string_isonoise.experiment.runner import fingerprint; worker_supervisor(); p=pathlib.Path(sys.argv[1]); s=json.loads(p.read_text()); (p.parent/'result.json').write_text(json.dumps(dict(settings=s, configuration_sha256=fingerprint(s),outcome='completed')))")
    assert runner.run_unit(s,10)['outcome']=='completed'


def test_partial_and_source_changes_refused(tmp_path):
    s=settings(tmp_path);p=Path(s['unit_output']);p.mkdir();(p/'worker.log').write_text('partial')
    with pytest.raises(ConfigurationError,match='interrupted'):runner.run_unit(s,600)
    s['source_sha256']='changed'
    with pytest.raises(ConfigurationError,match='Implementation changed'):runner.run_unit(s,600)
