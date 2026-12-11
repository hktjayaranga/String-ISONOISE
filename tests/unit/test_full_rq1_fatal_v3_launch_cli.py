"""Three frozen parsing-only groups. No workflow/main/source/learner dispatch."""
import ast
import contextlib
import hashlib
import io
import json
from pathlib import Path
import pytest
from tools.full_rq1_campaign_v3.common import CampaignFatal
from tools.full_rq1_seven_subject_fatal_v3.__main__ import parse_only
from tools.full_rq1_seven_subject_fatal_v3.controller import build_session_argv,validate_session_argv

ROOT=Path(__file__).resolve().parents[2]
R=ROOT/'assessments/full-rq1-final-114-cli-launch-recovery-v1-20261122'
M=ROOT/'assessments/full-rq1-seven-subject-implementation-v1-20261120/LEARNING_MANIFEST_PENDING.json'
A=R/'release-001/FULL_CONTINUATION_AUTHORIZATION_PENDING.json'
U=R/'release-001/RESUME_AUTHORIZATION_PENDING.json'
PY=str(ROOT/'.venv/bin/python')

def test_exact_generated_child_argv():
    argv=build_session_argv(PY,M,A,U)
    parsed=parse_only(argv[4:])
    assert parsed.command=='session' and parsed.phase=='FULL'
    assert validate_session_argv(argv,PY,M,A,U)['status']=='CHILD_ARGV_COMPATIBLE'
    assert argv[3]=='tools.full_rq1_seven_subject_fatal_v3'

def test_malformed_arguments_fail_before_dispatch():
    argv=build_session_argv(PY,M,A,U)
    variants=[argv+['--unsupported','x'],argv+['--phase','FULL'],
              [x if x!='FULL' else 'PILOT' for x in argv],argv[:-2],
              argv[:4]+['workflow']+argv[5:],
              [x if x!=str(A) else str(A)+'.other' for x in argv]]
    for bad in variants:
        with pytest.raises(CampaignFatal,match='Child argv incompatible|Child command/phase/path binding mismatch|Noncanonical'):
            validate_session_argv(bad,PY,M,A,U)
    for bad in [['session','--manifest=x'],['inspect','--manifest',str(M)]]:
        with contextlib.redirect_stderr(io.StringIO()),pytest.raises(SystemExit) as error:
            parse_only(bad)
        assert error.value.code==2

def test_fresh_namespace_and_frozen_scientific_wiring():
    scope=json.loads((R/'MINIMAL_ADDITIVE_LAUNCH_CORRECTION_SCOPE.json').read_text())
    inputs=json.loads((R/'LAUNCH_CORRECTION_INPUT_BINDINGS.json').read_text())
    assert scope['fresh_session']=='session-seven-full-classifier-v3-001'
    for path,h in inputs['frozen_v2_sources'].items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==h
    for name in ['worker','executor','verification']:
        source=(ROOT/f'tools/full_rq1_seven_subject_fatal_v3/{name}.py').read_text()
        ast.parse(source)
        assert 'full_rq1_seven_subject_fatal_v2.worker' not in source
    worker=(ROOT/'tools/full_rq1_seven_subject_fatal_v3/worker.py').read_text()
    assert 'from tools.full_rq1_seven_subject_v1.replay_worker import run as native_run' in worker
    assert 'native_run(settings_path)' in worker
