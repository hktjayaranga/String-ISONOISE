"""Opt-in reclamation of unreachable Python objects, without learner substitution.

The fitting arguments, estimator, features, RNG and returned estimator are untouched.
This wrapper is scoped to disposable V11 tests until a resource policy is approved.
"""
from contextlib import contextmanager
import gc
import time


def proc_memory():
    from pathlib import Path
    status = Path('/proc/self/status').read_text().splitlines()
    return {row.split(':')[0]: int(row.split()[1]) for row in status
            if row.startswith(('VmRSS:', 'VmSize:', 'VmHWM:'))}


@contextmanager
def reclaim_between_fits(*, interval=100, record=None):
    if type(interval) is not int or interval < 1:
        raise ValueError('Invalid reclamation interval')
    from sklearn.tree import DecisionTreeClassifier
    original = DecisionTreeClassifier.fit
    stats = dict(fits=0, collections=0, collected=0, collection_seconds=0.0)

    def fit(self, *args, **kwargs):
        stats['fits'] += 1
        if stats['fits'] % interval == 0:
            before = proc_memory()
            start = time.monotonic()
            collected = gc.collect(2)
            stats['collections'] += 1
            stats['collected'] += collected
            stats['collection_seconds'] += time.monotonic() - start
            if record is not None:
                record(dict(**stats, before=before, after=proc_memory()))
        return original(self, *args, **kwargs)

    DecisionTreeClassifier.fit = fit
    try:
        yield stats
    finally:
        DecisionTreeClassifier.fit = original

