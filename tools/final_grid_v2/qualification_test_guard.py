"""Opt-in pytest plugin: forbid scientific kernels during disposable acceptance."""
import os
from pathlib import Path
import pytest

ATTEMPTS=[]

def forbidden(name):
    def fail(*args,**kwargs):
        ATTEMPTS.append(name)
        raise AssertionError('Scientific execution forbidden in architecture tests: '+name)
    return fail

@pytest.fixture(autouse=True)
def no_scientific_execution(monkeypatch):
    import string_isonoise.core.algorithm as algorithm
    import string_isonoise.core.detection_oracle as detector
    from sklearn.tree import DecisionTreeClassifier
    import tools.final_grid_v2.controller as controller
    monkeypatch.setattr(algorithm,'string_isonoise',forbidden('StringISONOISE'))
    monkeypatch.setattr(detector,'build_detection_oracle',forbidden('OD learner'))
    monkeypatch.setattr(DecisionTreeClassifier,'fit',forbidden('tree fit'))
    monkeypatch.setattr(controller,'run_campaign',forbidden('final campaign'))

def pytest_sessionfinish(session,exitstatus):
    from .evidence_store import create
    path=os.environ.get('FINAL_GRID_TEST_GUARD_REPORT')
    if path:
        create(Path(path),dict(scope='DISPOSABLE_PYTEST_PROCESS_ONLY',attempts=ATTEMPTS,
                              executed_learner_fits=0,final_campaign_calls=0,pytest_exitstatus=int(exitstatus)))
