"""Thin new transport bridge; unchanged V9 claim/result and frozen unit/worker."""
import sys
from pathlib import Path
from .common import require, sha, digest, read
from .evidence_store import create
from .authorization import authorize_unit
from .supervision import run

def perform(settings, *, study, controls, new_bytes_before=0):
    from tools.expanded_v9 import controller as legacy, schema
    from tools.expanded_v10.verification import validate_record
    from tools.final_95.authorization import OUTPUT, authorize
    c = settings['campaign']
    uid = settings['unit_id']
    authorize_unit(c, uid, settings)
    old = legacy.OUT, legacy.run, legacy.authorize, schema.validate
    admin = Path(c['epoch_root'])/'units'/uid
    def execute(command, log, seconds):
        require(seconds == controls['whole_unit_seconds'] == 900, 'Scientific timer override')
        request = Path(settings['output'])/'request.json'
        create(admin/'ticket.json', dict(request_sha256=sha(request), campaign_sha256=digest(c)))
        group = study.unit('unit-'+uid)
        outcome = run([sys.executable, '-m', 'tools.final_grid_v1.worker_guard', str(request), str(admin/'owner.json')],
                      log, seconds, group=group, controls=controls, handshake=admin/'owner.json', new_bytes_before=new_bytes_before)
        outcome['observed_status'] = outcome['status']
        if outcome['status'] not in {'COMPLETED', 'TIMEOUT', 'PROCESS_FAILED', 'INTERRUPTED'}:
            outcome['status'] = 'PROCESS_FAILED'
        return outcome
    legacy.OUT, legacy.run, legacy.authorize, schema.validate = OUTPUT, execute, authorize, validate_record
    try:
        return legacy.perform(settings, timeout=900)
    finally:
        legacy.OUT, legacy.run, legacy.authorize, schema.validate = old

def perform_disposable(settings, command, timeout):
    """Explicit non-final bridge qualification; never exposed by production CLI."""
    from tools.expanded_v9 import controller as legacy, schema
    from tools.expanded_v10.verification import validate_record
    require(settings.get('scope') == 'SYNTHETIC_TEST_DATA' and settings['unit_id'].startswith('fixture-'), 'Not a disposable identity')
    require(Path(settings['output']).resolve().is_relative_to(Path('/tmp')) and 0 < timeout <= 2, 'Unsafe disposable execution')
    require(not any('tools.final_95.worker' in x or 'tools.final_grid_v1.worker_guard' in x for x in command), 'Final worker forbidden in fixtures')
    old = legacy.run, schema.validate
    def execute(unused, log, seconds):
        return run(command, log, seconds, fixture=True)
    legacy.run, schema.validate = execute, validate_record
    try:
        return legacy.perform(settings, timeout=timeout, fixture=True)
    finally:
        legacy.run, schema.validate = old
