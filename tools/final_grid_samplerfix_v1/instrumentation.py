"""Suppress only timed background traceback scheduling around the sealed worker."""
from contextlib import contextmanager
import faulthandler
from pathlib import Path
from tools.final_grid_v2.common import utc
from tools.final_grid_v2.evidence_store import create

@contextmanager
def without_timed_sampler(output):
    original = faulthandler.dump_traceback_later
    # A fresh worker must not inherit an already scheduled watchdog.
    faulthandler.cancel_dump_traceback_later()
    calls = []
    def suppressed(*args, **kwargs):
        calls.append(dict(timeout=args[0] if args else kwargs.get('timeout'),
                          repeat=kwargs.get('repeat', False)))
        return None
    create(Path(output)/'sampler_amendment.json', dict(
        policy='TIMED_BACKGROUND_TRACEBACK_DISABLED', utc=utc(),
        fatal_signal_handler='UNCHANGED', scientific_arguments='UNCHANGED'))
    faulthandler.dump_traceback_later = suppressed
    try:
        yield calls
    finally:
        faulthandler.dump_traceback_later = original
        create(Path(output)/'sampler_amendment_summary.json', dict(
            timed_sampler_activated=False, suppressed_requests=calls))
